"""
SmartStock — Benchmark de Latence Bout-en-Bout (Sprint 4)
Responsable : Manadi Tasnime (IoT / MQTT)
"""

import json
import os
import sys
import time

from tests.mqtt_helper import create_mqtt_client, resolve_broker_config

NUM_SAMPLES = 20
latencies_ms = []


def on_message(client, userdata, msg):
    receive_ts = time.time()
    try:
        data = json.loads(msg.payload.decode("utf-8"))
        send_ts = data.get("send_timestamp")
        if send_ts:
            latencies_ms.append((receive_ts - send_ts) * 1000.0)
    except Exception:
        pass


def main():
    tenant = os.getenv("SMARTSTOCK_TEST_TENANT", "benchmark")
    device = os.getenv("SMARTSTOCK_TEST_DEVICE", "latency-test")
    topic = f"smartstock/{tenant}/shelves/{device}/weight"

    print("=" * 65)
    print("  SMARTSTOCK — BENCHMARK DE LATENCE BOUT-EN-BOUT (TEMPS RÉEL)")
    print("  Exigence du Projet : Latence d'alerte < 2.0 secondes (2000 ms)")
    print("=" * 65)

    host, port, username, password, tls = resolve_broker_config()
    sub_client = create_mqtt_client("Latency-Subscriber", username, password, tls)
    pub_client = create_mqtt_client("Latency-Publisher", username, password, tls)
    sub_client.on_message = on_message

    try:
        sub_client.connect(host, port, keepalive=60)
        sub_client.subscribe(topic, qos=1)
        sub_client.loop_start()

        pub_client.connect(host, port, keepalive=60)
        pub_client.loop_start()
    except Exception as e:
        print(f"✗ Erreur de connexion au Broker ({host}:{port}) : {e}")
        sys.exit(1)

    time.sleep(1.0)
    print(f"\n[MESURE EN COURS] Échantillonnage de {NUM_SAMPLES} impulsions sur {topic}...")

    for i in range(1, NUM_SAMPLES + 1):
        payload = {
            "sample_id": i,
            "send_timestamp": time.time(),
            "event": "stock_change",
            "poids_net": 100.0 - (i * 2),
        }
        pub_client.publish(topic, json.dumps(payload), qos=1)
        time.sleep(0.15)

    time.sleep(1.0)
    sub_client.loop_stop()
    pub_client.loop_stop()
    sub_client.disconnect()
    pub_client.disconnect()

    if not latencies_ms:
        print("✗ Aucune mesure reçue. Vérifiez la connexion ou les identifiants MQTT.")
        return

    avg_lat = sum(latencies_ms) / len(latencies_ms)
    min_lat = min(latencies_ms)
    max_lat = max(latencies_ms)

    print("\n" + "=" * 65)
    print("  RAPPORT OFFICIEL DE LATENCE BOUT-EN-BOUT")
    print("=" * 65)
    print(f"  • Nombre d'échantillons   : {len(latencies_ms)}")
    print(f"  • Latence Minimale        : {min_lat:.1f} ms")
    print(f"  • Latence Moyenne         : {avg_lat:.1f} ms")
    print(f"  • Latence Maximale        : {max_lat:.1f} ms")
    print("  • Seuil Contractuel       : 2000.0 ms (2.0 secondes)")
    print("-" * 65)

    if max_lat < 2000.0:
        print(f"  ✓ CONFORME AU CONTRAT : Latence max ({max_lat:.1f} ms) < 2000 ms !")
        print("    Critère de validation pour la soutenance (L8) : 100% VALIDÉ !")
    else:
        print("  ✗ NON CONFORME : Dépassement du seuil de 2000 ms.")
    print("=" * 65)


if __name__ == "__main__":
    main()
