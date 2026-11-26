# -*- coding: utf-8 -*-
"""
SmartStock — Simulateur Interactif IoT (ESP32 + FSR402)
Responsable : Manadi Tasnime (IoT / MQTT)

Ce script simule le comportement physique de l'étagère connectée :
- Émission de pesées en temps réel sur le Broker MQTT Mosquitto
- Menu interactif pour ajouter/retirer des articles et déclencher des alertes
- Format JSON 100% conforme au contrat docs/MQTT_DATA_CONTRACT.md
"""

import sys
import json
import time
from datetime import datetime, timezone

try:
    import paho.mqtt.client as mqtt
except ImportError:
    print("=" * 60)
    print("ERREUR : La bibliothèque paho-mqtt n'est pas installée.")
    print("Installez-la avec la commande : pip install paho-mqtt")
    print("=" * 60)
    sys.exit(1)

# ==============================================================================
# CONFIGURATION PAR DÉFAUT
# ==============================================================================
BROKER_HOST = "localhost"   # Remplacez par "broker.emqx.io" si vous n'avez pas encore Docker
BROKER_PORT = 1883
TENANT_ID = "company_alpha"
CAPTEUR_ID = "SHELF-ESP32-01"
TOPIC = f"smartstock/{TENANT_ID}/shelves/{CAPTEUR_ID}/weight"

# Paramètres physiques de l'étagère
TARE_WEIGHT = 100.0         # Poids du bac vide en grammes
UNIT_WEIGHT = 20.0          # Poids d'un article unitaire en grammes
INITIAL_ITEMS = 20          # 20 articles au départ (400g net, 500g brut)
ALERT_THRESHOLD_ITEMS = 5   # Seuil critique (<= 5 articles)

# ==============================================================================
# INITIALISATION DU CLIENT MQTT
# ==============================================================================
try:
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="SmartStock-Interactive-Simulator")
except AttributeError:
    client = mqtt.Client(client_id="SmartStock-Interactive-Simulator")

# ==============================================================================
# CLASSE DE GESTION DU STOCK PHYSIQUE SIMULÉ
# ==============================================================================
class VirtualShelf:
    def __init__(self, items=INITIAL_ITEMS, tare=TARE_WEIGHT, unit_w=UNIT_WEIGHT):
        self.items = items
        self.tare = tare
        self.unit_weight = unit_w
        self.status = "ok"
        self.force_error = False
        self.force_overload = False

    def get_net_weight(self):
        if self.force_overload:
            return 12000.0  # > 10kg
        if self.force_error:
            return -999.0
        return round(self.items * self.unit_weight, 2)

    def get_gross_weight(self):
        if self.force_overload:
            return 12000.0 + self.tare
        if self.force_error:
            return -999.0
        return round(self.get_net_weight() + self.tare, 2)

    def get_adc_reading(self):
        # Simulation d'une valeur ADC 12 bits proportionnelle (0 - 4095)
        # 10000g max -> 4095 ADC
        gross = self.get_gross_weight()
        if gross < 0:
            return 0
        adc = int((gross / 5000.0) * 4095)
        return min(max(adc, 0), 4095)

    def generate_payload(self):
        status = "ok"
        if self.force_overload:
            status = "overload"
        elif self.force_error:
            status = "sensor_error"

        return {
            "capteur_id": CAPTEUR_ID,
            "tenant_id": TENANT_ID,
            "poids_brut": self.get_gross_weight(),
            "poids_net": self.get_net_weight(),
            "tare": self.tare,
            "unite": "g",
            "adc_raw": self.get_adc_reading(),
            "status": status,
            "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        }

# ==============================================================================
# FONCTIONS D'AFFICHAGE ET PUBLICATION
# ==============================================================================
def publish_reading(shelf):
    payload = shelf.generate_payload()
    payload_str = json.dumps(payload)
    
    try:
        client.publish(TOPIC, payload_str, qos=1)
        print(f"\n[MQTT EMIT] -> Topic: {TOPIC}")
        print(f"            Données: {payload_str}")
    except Exception as e:
        print(f"\n[ERREUR MQTT] Impossible de publier : {e}")

def display_dashboard(shelf):
    net_w = shelf.get_net_weight()
    gross_w = shelf.get_gross_weight()
    
    # Indicateur visuel d'alerte
    if shelf.items <= ALERT_THRESHOLD_ITEMS and not shelf.force_error and not shelf.force_overload:
        alert_badge = "\033[91m[!! ALERTE SEUIL BAS !!]\033[0m"
    elif shelf.force_overload:
        alert_badge = "\033[91m[!! SURCHARGE DETECTEE !!]\033[0m"
    elif shelf.force_error:
        alert_badge = "\033[91m[!! PANNE CAPTEUR !!]\033[0m"
    else:
        alert_badge = "\033[92m[STOCK NORMAL]\033[0m"

    print("\n" + "=" * 65)
    print("    SMARTSTOCK — SIMULATEUR INTERACTIF IoT (ESP32)")
    print(f"    Broker: {BROKER_HOST}:{BROKER_PORT} | Capteur: {CAPTEUR_ID}")
    print("=" * 65)
    print(f"  Entreprise (Tenant)  : {TENANT_ID}")
    print(f"  Tare (Bac vide)      : {shelf.tare} g | Poids unitaire : {shelf.unit_weight} g")
    print(f"  Articles restants    : {shelf.items} unites {alert_badge}")
    print(f"  Poids Net (Articles) : {net_w} g")
    print(f"  Poids Brut Total     : {gross_w} g (Valeur ADC: {shelf.get_adc_reading()})")
    print("-" * 65)
    print("  COMMANDES INTERACTIVES :")
    print("  [1] Retirer 1 article  (-20g)     [3] Ajouter 1 article  (+20g)")
    print("  [2] Retirer 5 articles (-100g)    [4] Ajouter 5 articles (+100g)")
    print("  [5] DECLENCHER ALERTE RUPTURE (Régler à 2 articles)")
    print("  [6] Simuler Surcharge (> 10 kg)   [7] Simuler Erreur Capteur")
    print("  [8] Reinitialiser le stock normal (20 articles)")
    print("  [Q] Quitter")
    print("=" * 65)

# ==============================================================================
# POINT D'ENTRÉE PRINCIPAL
# ==============================================================================
def main():
    global BROKER_HOST, BROKER_PORT

    print("\nConnexion au Broker MQTT...")
    print(f"Hôte configuré : {BROKER_HOST}:{BROKER_PORT}")
    print("(Si Docker n'est pas encore lancé, vous pouvez taper 'broker.emqx.io' pour tester sans installation)")
    
    custom_host = input(f"Appuyez sur Entrée pour '{BROKER_HOST}', ou entrez un autre hôte : ").strip()
    if custom_host:
        BROKER_HOST = custom_host

    try:
        client.connect(BROKER_HOST, BROKER_PORT, keepalive=60)
        client.loop_start()
        print("✓ Connecté avec succès au Broker MQTT !")
    except Exception as e:
        print(f"\n✗ Impossible de se connecter à {BROKER_HOST}:{BROKER_PORT} : {e}")
        print("\nAstuce : Si Docker n'est pas lancé, relancez le script et entrez 'broker.emqx.io' comme hôte.")
        sys.exit(1)

    shelf = VirtualShelf()
    
    # Émission initiale
    publish_reading(shelf)

    while True:
        display_dashboard(shelf)
        choice = input("Votre action > ").strip().upper()

        if choice == "1":
            shelf.force_error = False
            shelf.force_overload = False
            if shelf.items > 0:
                shelf.items -= 1
            publish_reading(shelf)
        elif choice == "2":
            shelf.force_error = False
            shelf.force_overload = False
            shelf.items = max(0, shelf.items - 5)
            publish_reading(shelf)
        elif choice == "3":
            shelf.force_error = False
            shelf.force_overload = False
            shelf.items += 1
            publish_reading(shelf)
        elif choice == "4":
            shelf.force_error = False
            shelf.force_overload = False
            shelf.items += 5
            publish_reading(shelf)
        elif choice == "5":
            shelf.force_error = False
            shelf.force_overload = False
            shelf.items = 2
            print("\n>>> ALERTE : Le stock passe sous le seuil critique !")
            publish_reading(shelf)
        elif choice == "6":
            shelf.force_overload = True
            shelf.force_error = False
            publish_reading(shelf)
        elif choice == "7":
            shelf.force_error = True
            shelf.force_overload = False
            publish_reading(shelf)
        elif choice == "8":
            shelf.items = INITIAL_ITEMS
            shelf.force_error = False
            shelf.force_overload = False
            publish_reading(shelf)
        elif choice == "Q":
            print("\nArrêt du simulateur. Au revoir !")
            client.loop_stop()
            client.disconnect()
            break
        else:
            print("\nOption invalide, réessayez.")
            time.sleep(1)

if __name__ == "__main__":
    main()
