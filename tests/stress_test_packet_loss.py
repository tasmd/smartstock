# -*- coding: utf-8 -*-
"""
SmartStock — Test d'Étanchéité et de Perte de Paquets MQTT (Sprint 2)
Responsable : Manadi Tasnime (IoT / MQTT)

Ce script teste la robustesse de la chaîne de transmission MQTT :
- Émet 100 messages à haute fréquence (intervalle de 20ms)
- Vérifie la réception en temps réel par un client écouteur
- Calcule le taux exact de perte de paquets et le débit (msg/s)
- Valide le critère de fiabilité industrielle pour le Livrable L6 & L2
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
TEST_TOPIC = "smartstock/stress_test/shelves/SHELF-TEST/weight"
NUM_MESSAGES = 100
SEND_INTERVAL = 0.02  # 20 millisecondes (haute fréquence : 50 msg/sec)

received_packets = set()
start_time = None
end_time = None

def on_message(client, userdata, msg):
    try:
        data = json.loads(msg.payload.decode("utf-8"))
        seq = data.get("seq")
        if seq is not None:
            received_packets.add(seq)
    except Exception:
        pass

def main():
    global BROKER_HOST, start_time, end_time

    print("=" * 65)
    print("  SMARTSTOCK — TEST DE ROBUSTESSE & PERTE DE PAQUETS MQTT")
    print(f"  Objectif : Émission de {NUM_MESSAGES} messages à haute fréquence")
    print("=" * 65)

    custom_host = input(f"Broker MQTT [{BROKER_HOST}] : ").strip()
    if custom_host:
        BROKER_HOST = custom_host

    # Client récepteur
    try:
        sub_client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="Stress-Subscriber")
        pub_client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="Stress-Publisher")
    except AttributeError:
        sub_client = mqtt.Client(client_id="Stress-Subscriber")
        pub_client = mqtt.Client(client_id="Stress-Publisher")

    sub_client.on_message = on_message

    try:
        sub_client.connect(BROKER_HOST, BROKER_PORT, keepalive=60)
        sub_client.subscribe(TEST_TOPIC, qos=1)
        sub_client.loop_start()

        pub_client.connect(BROKER_HOST, BROKER_PORT, keepalive=60)
        pub_client.loop_start()
    except Exception as e:
        print(f"✗ Erreur de connexion au Broker ({BROKER_HOST}) : {e}")
        sys.exit(1)

    time.sleep(1.0)  # Attente de stabilisation de la souscription
    print(f"\n[DÉMARRAGE] Envoi de {NUM_MESSAGES} paquets vers {TEST_TOPIC}...")
    start_time = time.time()

    for seq in range(1, NUM_MESSAGES + 1):
        payload = {
            "seq": seq,
            "capteur_id": "SHELF-TEST",
            "tenant_id": "stress_test",
            "poids_brut": 500.0 + (seq % 10),
            "poids_net": 400.0 + (seq % 10),
            "status": "ok",
            "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        }
        pub_client.publish(TEST_TOPIC, json.dumps(payload), qos=1)
        time.sleep(SEND_INTERVAL)

    # Laisser le temps à tous les paquets d'arriver
    time.sleep(1.5)
    end_time = time.time()

    sub_client.loop_stop()
    pub_client.loop_stop()
    sub_client.disconnect()
    pub_client.disconnect()

    # Analyse des résultats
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
        print("  \033[92m✓ TEST RÉUSSI : 100% des paquets transmis sans aucune perte (QoS 1 validé) !\033[0m")
    elif loss_rate < 2.0:
        print("  \033[93m⚠️ TEST ACCEPTABLE : Taux de perte minime (< 2%), conforme aux standards IoT.\033[0m")
    else:
        print("  \033[91m✗ TEST ÉCHOUÉ : Perte de paquets anormale, vérifier la bande passante.\033[0m")
    print("=" * 65)

if __name__ == "__main__":
    main()
