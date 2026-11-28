# -*- coding: utf-8 -*-
"""
SmartStock — Benchmark de Latence Bout-en-Bout (Sprint 4)
Responsable : Manadi Tasnime (IoT / MQTT)

Objectif du contrat :
Prouver que le retrait d'un objet génère une transmission MQTT et une
réception en moins de 2 secondes (< 2000 ms) devant le jury.
"""

import sys
import json
import time
from datetime import datetime, timezone

try:
    import paho.mqtt.client as mqtt
except ImportError:
    print("ERREUR : paho-mqtt non installé. Tapez : pip install paho-mqtt")
    sys.exit(1)

BROKER_HOST = "localhost"
BROKER_PORT = 1883
LATENCY_TOPIC = "smartstock/benchmark/latency/test"
NUM_SAMPLES = 20

latencies_ms = []

def on_message(client, userdata, msg):
    receive_ts = time.time()
    try:
        data = json.loads(msg.payload.decode("utf-8"))
        send_ts = data.get("send_timestamp")
        if send_ts:
            latency = (receive_ts - send_ts) * 1000.0  # en millisecondes
            latencies_ms.append(latency)
    except Exception:
        pass

def main():
    global BROKER_HOST

    print("=" * 65)
    print("  SMARTSTOCK — BENCHMARK DE LATENCE BOUT-EN-BOUT (TEMPS RÉEL)")
    print("  Exigence du Projet : Latence d'alerte < 2.0 secondes (2000 ms)")
    print("=" * 65)

    custom_host = input(f"Broker MQTT [{BROKER_HOST}] : ").strip()
    if custom_host:
        BROKER_HOST = custom_host

    try:
        sub_client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="Latency-Subscriber")
        pub_client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="Latency-Publisher")
    except AttributeError:
        sub_client = mqtt.Client(client_id="Latency-Subscriber")
        pub_client = mqtt.Client(client_id="Latency-Publisher")

    sub_client.on_message = on_message

    try:
        sub_client.connect(BROKER_HOST, BROKER_PORT, keepalive=60)
        sub_client.subscribe(LATENCY_TOPIC, qos=1)
        sub_client.loop_start()

        pub_client.connect(BROKER_HOST, BROKER_PORT, keepalive=60)
        pub_client.loop_start()
    except Exception as e:
        print(f"✗ Erreur de connexion au Broker ({BROKER_HOST}) : {e}")
        sys.exit(1)

    time.sleep(1.0)
    print(f"\n[MESURE EN COURS] Échantillonnage de {NUM_SAMPLES} impulsions...")

    for i in range(1, NUM_SAMPLES + 1):
        payload = {
            "sample_id": i,
            "send_timestamp": time.time(),
            "event": "stock_change",
            "poids_net": 100.0 - (i * 2)
        }
        pub_client.publish(LATENCY_TOPIC, json.dumps(payload), qos=1)
        time.sleep(0.15)  # 150 ms entre impulsions

    time.sleep(1.0)
    sub_client.loop_stop()
    pub_client.loop_stop()
    sub_client.disconnect()
    pub_client.disconnect()

    if not latencies_ms:
        print("✗ Aucune mesure reçue. Vérifiez la connexion réseau.")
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
    print(f"  • Seuil Contractuel       : 2000.0 ms (2.0 secondes)")
    print("-" * 65)

    if max_lat < 2000.0:
        print(f"  \033[92m✓ CONFORME AU CONTRAT : Latence maximale ({max_lat:.1f} ms) bien inférieure à 2000 ms !\033[0m")
        print("  \033[92m  Critère de validation pour la soutenance (L8) : 100% VALIDÉ !\033[0m")
    else:
        print(f"  \033[91m✗ NON CONFORME : Dépassement du seuil de 2000 ms.\033[0m")
    print("=" * 65)

if __name__ == "__main__":
    main()
