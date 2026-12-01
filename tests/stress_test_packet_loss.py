"""
SmartStock — Test d'Étanchéité et de Perte de Paquets MQTT (Sprint 2)
Responsable : Manadi Tasnime (IoT / MQTT)
"""

import json
import os
import sys
import time
from datetime import UTC, datetime

from tests.mqtt_helper import create_mqtt_client, resolve_broker_config

NUM_MESSAGES = 100
SEND_INTERVAL = 0.02

received_packets = set()


def on_message(client, userdata, msg):
    try:
        data = json.loads(msg.payload.decode("utf-8"))
        seq = data.get("sequence") if "sequence" in data else data.get("seq")
        if seq is not None:
            received_packets.add(seq)
    except Exception:
        pass


def main():
    tenant = os.getenv("SMARTSTOCK_TEST_TENANT", "stress_test")
    device = os.getenv("SMARTSTOCK_TEST_DEVICE", "SHELF-TEST")
    topic = f"smartstock/{tenant}/shelves/{device}/weight"

    print("=" * 65)
    print("  SMARTSTOCK — TEST DE ROBUSTESSE & PERTE DE PAQUETS MQTT")
    print(f"  Objectif : Émission de {NUM_MESSAGES} messages à haute fréquence")
    print("=" * 65)

    host, port, username, password, tls = resolve_broker_config()
    sub_client = create_mqtt_client("Stress-Subscriber", username, password, tls)
    pub_client = create_mqtt_client("Stress-Publisher", username, password, tls)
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
    print(f"\n[DÉMARRAGE] Envoi de {NUM_MESSAGES} paquets vers {topic}...")
    start_time = time.time()

    for seq in range(1, NUM_MESSAGES + 1):
        payload = {
            "sequence": seq,
            "boot_id": "stress-test-boot",
            "capteur_id": device,
            "tenant_id": tenant,
            "poids_brut": 500.0 + (seq % 10),
            "poids_net": 400.0 + (seq % 10),
            "tare": 100.0,
            "unite": "g",
            "calibration_revision": 1,
            "assignment_revision": 1,
            "status": "ok",
            "timestamp": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        pub_client.publish(topic, json.dumps(payload), qos=1)
        time.sleep(SEND_INTERVAL)

    time.sleep(1.5)
    end_time = time.time()

    sub_client.loop_stop()
    pub_client.loop_stop()
    sub_client.disconnect()
    pub_client.disconnect()

    received_count = len(received_packets)
    lost_count = NUM_MESSAGES - received_count
    loss_rate = (lost_count / NUM_MESSAGES) * 100.0
    duration = end_time - start_time
    throughput = NUM_MESSAGES / duration

    print("\n" + "=" * 65)
    print("  RÉSULTATS DU TEST D'ÉTANCHÉITÉ RÉSEAU MQTT")
    print("=" * 65)
    print(f"  • Messages envoyés         : {NUM_MESSAGES}")
    print(f"  • Messages reçus           : {received_count}")
    print(f"  • Messages perdus          : {lost_count}")
    print(f"  • Taux de perte de paquets : {loss_rate:.2f} %")
    print(f"  • Durée du test            : {duration:.2f} secondes")
    print(f"  • Débit moyen              : {throughput:.1f} messages/sec")
    print("-" * 65)

    if loss_rate == 0.0:
        print("  ✓ TEST RÉUSSI : 100% des paquets transmis sans aucune perte (QoS 1 validé) !")
    elif loss_rate < 2.0:
        print("  ⚠️ TEST ACCEPTABLE : Taux de perte minime (< 2%), conforme aux standards IoT.")
    else:
        print("  ✗ TEST ÉCHOUÉ : Perte de paquets anormale, vérifier la bande passante.")
    print("=" * 65)


if __name__ == "__main__":
    main()
