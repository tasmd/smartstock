"""Helper MQTT partagé pour les scripts de validation réseau (Tasnime Manadi)."""

import os
import sys

try:
    import paho.mqtt.client as mqtt
except ImportError:
    print("ERREUR : paho-mqtt non installé. Tapez : pip install paho-mqtt")
    sys.exit(1)


def resolve_broker_config() -> tuple[str, int, str, str, bool]:
    """Charge la configuration MQTT depuis l'environnement ou demande l'hôte."""
    host = os.getenv("SMARTSTOCK_MQTT_HOST", "localhost")
    port = int(os.getenv("SMARTSTOCK_MQTT_PORT", "1883"))
    username = os.getenv("SMARTSTOCK_MQTT_USERNAME", "")
    password = os.getenv("SMARTSTOCK_MQTT_PASSWORD", "")
    tls = os.getenv("SMARTSTOCK_MQTT_TLS", "0") == "1"

    if sys.stdin.isatty() and not os.getenv("SMARTSTOCK_MQTT_HOST"):
        custom_host = input(f"Broker MQTT [{host}] : ").strip()
        if custom_host:
            host = custom_host
    if sys.stdin.isatty() and not username and host in ("localhost", "127.0.0.1"):
        user_input = input("Utilisateur MQTT (Entrée si anonyme) : ").strip()
        if user_input:
            username = user_input
            password = input("Mot de passe MQTT : ").strip()

    return host, port, username, password, tls


def create_mqtt_client(client_id: str, username: str = "", password: str = "", tls: bool = False):
    """Crée un client paho-mqtt configuré (authentification & TLS optionnels)."""
    try:
        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=client_id)
    except AttributeError:
        client = mqtt.Client(client_id=client_id)

    if username:
        client.username_pw_set(username, password)
    if tls:
        client.tls_set(ca_certs=os.getenv("SMARTSTOCK_MQTT_CA") or None)
    return client
