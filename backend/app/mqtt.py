"""Authenticated MQTT client configuration, shared by worker and simulator."""

import os
from dataclasses import dataclass, field

import paho.mqtt.client as mqtt


@dataclass(frozen=True)
class BrokerSettings:
    host: str
    port: int
    username: str
    password: str = field(repr=False)
    tls: bool = True
    ca_file: str | None = None

    @classmethod
    def from_env(cls):
        host = os.getenv("SMARTSTOCK_MQTT_HOST", "localhost")
        tls = os.getenv("SMARTSTOCK_MQTT_TLS", "1") != "0"
        username = os.getenv("SMARTSTOCK_MQTT_USERNAME", "")
        password = os.getenv("SMARTSTOCK_MQTT_PASSWORD", "")
        if not username or not password:
            raise ValueError("Explicit MQTT credentials are required")
        if not tls and host not in ("localhost", "127.0.0.1", "::1", "mosquitto"):
            raise ValueError("Remote brokers require TLS")
        port = int(os.getenv("SMARTSTOCK_MQTT_PORT", "8883" if tls else "1883"))
        if not 1 <= port <= 65535:
            raise ValueError("Invalid MQTT port")
        return cls(host, port, username, password, tls, os.getenv("SMARTSTOCK_MQTT_CA") or None)

    def client(self, client_id, *, durable=False):
        client = mqtt.Client(
            mqtt.CallbackAPIVersion.VERSION2,
            client_id=client_id,
            clean_session=not durable,
            manual_ack=durable,
            protocol=mqtt.MQTTv311,
        )
        client.username_pw_set(self.username, self.password)
        if self.tls:
            client.tls_set(ca_certs=self.ca_file)
        client.max_inflight_messages_set(20)
        client.max_queued_messages_set(1000)
        return client
