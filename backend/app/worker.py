"""Dedicated MQTT consumer. No broker loop runs inside API processes."""

import logging
import os
import signal
import threading
import time

import paho.mqtt.client as mqtt

from .config import Settings
from .db import Database
from .ingestion import ingest, sweep
from .mqtt import BrokerSettings

LOG = logging.getLogger("smartstock.worker")


class Worker:
    def __init__(self, database, client, *, noyau_url=None):
        self.database, self.client, self.noyau_url = database, client, noyau_url
        self.connected = False
        self.retry = False
        client.on_connect = self.on_connect
        client.on_disconnect = self.on_disconnect
        client.on_subscribe = self.on_subscribe
        client.on_message = self.on_message

    def on_connect(self, client, userdata, flags, reason_code, properties):
        self.connected = False
        if reason_code.is_failure:
            LOG.error("Broker rejected worker connection")
            self.retry = True
            return
        result, _ = client.subscribe(
            [("smartstock/v1/+/devices/+/telemetry", 1), ("smartstock/+/shelves/+/weight", 1)]
        )
        if result != mqtt.MQTT_ERR_SUCCESS:
            self.retry = True

    def on_subscribe(self, client, userdata, mid, reason_codes, properties):
        self.connected = len(reason_codes) == 2 and all(code.value == 1 for code in reason_codes)
        if not self.connected:
            LOG.error("Broker denied worker subscription")
            self.retry = True

    def on_disconnect(self, client, userdata, flags, reason_code, properties):
        self.connected = False

    def on_message(self, client, userdata, message):
        if message.qos != 1:
            LOG.warning("Dropped telemetry without required QoS 1")
            return
        try:
            outcome = ingest(
                self.database,
                message.topic,
                message.payload,
                retained=message.retain,
                noyau_url=self.noyau_url,
            )
            LOG.info("Telemetry result: %s", outcome)
        except ValueError:
            # Invalid poison messages are deliberately dropped, not retried indefinitely.
            LOG.warning("Rejected invalid or unauthorized telemetry")
        except Exception as exc:
            LOG.error("Ingest failed (%s); retaining message for retry", type(exc).__name__)
            self.retry = True
            client.disconnect()
            return
        # ingest's connection context has committed before returning. Never ack on DB failure.
        if client.ack(message.mid, message.qos) != mqtt.MQTT_ERR_SUCCESS:
            self.retry = True

    def heartbeat(self):
        with self.database.transaction() as conn:
            conn.execute(
                """INSERT INTO worker_status(id,heartbeat_at,broker_connected)
                VALUES ('mqtt',now(),%s) ON CONFLICT(id) DO UPDATE SET heartbeat_at=now(),
                broker_connected=EXCLUDED.broker_connected""",
                (self.connected,),
            )


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    app_settings = Settings.from_env()
    settings = BrokerSettings.from_env()
    database = Database(app_settings.database_url)
    client = settings.client(
        os.getenv("SMARTSTOCK_MQTT_CLIENT_ID", "smartstock-ingestion"), durable=True
    )
    worker = Worker(database, client, noyau_url=app_settings.noyau_url)
    stop = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    delay, last_maintenance = 1, 0
    try:
        while not stop.is_set():
            try:
                worker.retry = False
                client.connect(settings.host, settings.port, keepalive=60)
                while not stop.is_set() and not worker.retry:
                    if client.loop(timeout=1) != mqtt.MQTT_ERR_SUCCESS:
                        break
                    if time.monotonic() - last_maintenance >= 5:
                        sweep(database, noyau_url=app_settings.noyau_url)
                        worker.heartbeat()
                        last_maintenance = time.monotonic()
                    if worker.connected:
                        delay = 1
            except Exception as exc:
                LOG.error("Worker unavailable (%s)", type(exc).__name__)
            finally:
                worker.connected = False
                client.disconnect()
                try:
                    worker.heartbeat()
                except Exception:
                    LOG.warning("Could not persist disconnected state")
            stop.wait(delay)
            delay = min(delay * 2, 30)
    finally:
        client.disconnect()


if __name__ == "__main__":
    main()
