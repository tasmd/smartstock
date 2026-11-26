# -*- coding: utf-8 -*-
"""
SmartStock — Écouteur MQTT & Passerelle HTTP vers FastAPI (Subscriber)
Responsable : Manadi Tasnime (IoT / MQTT)

Ce service :
1. Écoute en continu les topics MQTT : smartstock/+/shelves/+/weight
2. Réceptionne et valide les payloads de pesée émis par l'ESP32 ou le simulateur
3. Transfère automatiquement les relevés vers l'API FastAPI d'Alicia via HTTP POST
"""

import sys
import json
import time
import urllib.request
import urllib.error

try:
    import paho.mqtt.client as mqtt
except ImportError:
    print("=" * 60)
    print("ERREUR : La bibliothèque paho-mqtt n'est pas installée.")
    print("Installez-la avec la commande : pip install paho-mqtt")
    print("=" * 60)
    sys.exit(1)

# ==============================================================================
# CONFIGURATION
# ==============================================================================
BROKER_HOST = "localhost"   # Même broker que le simulateur
BROKER_PORT = 1883
TOPIC_SUBSCRIBE = "smartstock/+/shelves/+/weight"  # '+' = joker pour tout tenant et capteur

# URL de l'API FastAPI d'Alicia
BACKEND_TELEMETRY_URL = "http://localhost:8000/internal/telemetry"

# ==============================================================================
# FONCTION DE TRANSFERT HTTP VERS FASTAPI
# ==============================================================================
def forward_to_fastapi(payload_dict):
    """Transfère la mesure vers le backend via un appel HTTP POST standard."""
    data_bytes = json.dumps(payload_dict).encode("utf-8")
    req = urllib.request.Request(
        BACKEND_TELEMETRY_URL,
        data=data_bytes,
        headers={
            "Content-Type": "application/json",
            "X-Tenant-Id": payload_dict.get("tenant_id", "default"),
            "User-Agent": "SmartStock-MQTT-Subscriber"
        },
        method="POST"
    )

    try:
        with urllib.request.urlopen(req, timeout=2.0) as res:
            status_code = res.getcode()
            print(f"  └── [HTTP FORWARD] ✓ Transmis avec succès à FastAPI (Code {status_code})")
    except urllib.error.HTTPError as e:
        print(f"  └── [HTTP FORWARD] ✗ Erreur HTTP FastAPI (Code {e.code}) : {e.reason}")
    except urllib.error.URLError:
        # Cas normal tant qu'Alicia n'a pas encore lancé son serveur uvicorn
        print("  └── [HTTP FORWARD] ⏳ Backend FastAPI non démarré sur http://localhost:8000 (Mesure ignorée côté serveur)")
    except Exception as e:
        print(f"  └── [HTTP FORWARD] ✗ Erreur inattendue : {e}")

# ==============================================================================
# CALLBACKS MQTT
# ==============================================================================
def on_connect(client, userdata, flags, rc, properties=None):
    if rc == 0:
        print("\n" + "=" * 65)
        print("✓ Connecté avec succès au Broker Mosquitto MQTT !")
        print(f"  Abonnement au Topic : {TOPIC_SUBSCRIBE}")
        print(f"  Passerelle HTTP vers : {BACKEND_TELEMETRY_URL}")
        print("=" * 65)
        print("En attente de messages de pesée...\n")
        client.subscribe(TOPIC_SUBSCRIBE, qos=1)
    else:
        print(f"✗ Échec de connexion au Broker MQTT, code retour : {rc}")

def on_message(client, userdata, msg):
    raw_payload = msg.payload.decode("utf-8")
    topic = msg.topic
    
    try:
        data = json.loads(raw_payload)
        capteur_id = data.get("capteur_id", "INCONNU")
        tenant_id = data.get("tenant_id", "INCONNU")
        poids_brut = data.get("poids_brut", 0.0)
        poids_net = data.get("poids_net", 0.0)
        status = data.get("status", "inconnu")
        ts = data.get("timestamp", "")

        # Affichage structuré dans le terminal de Tasnime
        print("-" * 65)
        print(f"[REÇU MQTT] {ts} | Topic: {topic}")
        print(f"  Capteur: {capteur_id} | Entreprise: {tenant_id}")
        print(f"  Poids Brut: {poids_brut}g | Poids Net: {poids_net}g | Statut: {status}")

        # Détection visuelle d'alerte
        if status == "overload":
            print("  ⚠️  ATTENTION : Surcharge matérielle détectée sur l'étagère !")
        elif status == "sensor_error":
            print("  ⚠️  ATTENTION : Anomalie de lecture capteur FSR402 !")

        # Transfert automatique vers le Backend FastAPI
        forward_to_fastapi(data)

    except json.JSONDecodeError:
        print(f"[ERREUR] Message non-JSON reçu sur {topic} : {raw_payload}")
    except Exception as e:
        print(f"[ERREUR] Traitement impossible : {e}")

# ==============================================================================
# POINT D'ENTRÉE PRINCIPAL
# ==============================================================================
def main():
    global BROKER_HOST, BROKER_PORT

    print("\n" + "=" * 65)
    print("  SMARTSTOCK — SERVICE D'ÉCOUTE MQTT (SUBSCRIBER)")
    print("=" * 65)
    
    custom_host = input(f"Broker MQTT [{BROKER_HOST}] : ").strip()
    if custom_host:
        BROKER_HOST = custom_host

    # Compatibilité paho-mqtt v1 et v2
    try:
        sub_client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="SmartStock-Backend-Bridge")
    except AttributeError:
        sub_client = mqtt.Client(client_id="SmartStock-Backend-Bridge")

    sub_client.on_connect = on_connect
    sub_client.on_message = on_message

    try:
        sub_client.connect(BROKER_HOST, BROKER_PORT, keepalive=60)
        sub_client.loop_forever()
    except KeyboardInterrupt:
        print("\nArrêt du service d'écoute MQTT.")
        sub_client.disconnect()
    except Exception as e:
        print(f"\n✗ Erreur de connexion à {BROKER_HOST}:{BROKER_PORT} : {e}")
        print("Astuce : Si Docker n'est pas encore installé, tapez 'broker.emqx.io' au lancement.")
        sys.exit(1)

if __name__ == "__main__":
    main()
