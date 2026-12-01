# 📡 Contrat de Données MQTT — Payload de Télémétrie SmartStock (Version Unifiée)

Ce document unifie la spécification MQTT pour le microcontrôleur **ESP32 + FSR402**, le simulateur (`simulator/producer.py`), et le worker d'ingestion PostgreSQL (`backend/app/worker.py`). Voir aussi [mqtt-contract.md](mqtt-contract.md) pour les règles de validation avancées.

---

## 1. Topics MQTT Supportés (Multi-Tenant)

Le worker (`backend/app/worker.py`) écoute en **QoS 1** les deux formats suivants, isolés par `tenant_id` :

1. **Format Canonique v1 (Recommandé pour ESP32 & Simulateur) :**
   ```text
   smartstock/v1/{tenant_id}/devices/{device_id}/telemetry
   ```
2. **Format Legacy Adapté (Rétrocompatible) :**
   ```text
   smartstock/{tenant_id}/shelves/{capteur_id}/weight
   ```

---

## 2. Payloads JSON Validés par `backend/app/domain/telemetry.py`

### Option A — Payload Canonique v1
```json
{
  "schema_version": 1,
  "tenant_id": "company_alpha",
  "device_id": "SHELF-ESP32-01",
  "boot_id": "esp32-boot-001",
  "sequence": 42,
  "measured_at": "2026-12-01T14:00:00Z",
  "weight_basis": "gross",
  "gross_weight_g": 520.5,
  "calibration_revision": 1,
  "assignment_revision": 1,
  "status": "ok"
}
```

### Option B — Payload Legacy Adapté
```json
{
  "capteur_id": "SHELF-ESP32-01",
  "tenant_id": "company_alpha",
  "boot_id": "esp32-boot-001",
  "sequence": 42,
  "poids_brut": 520.5,
  "poids_net": 420.5,
  "tare": 100.0,
  "unite": "g",
  "calibration_revision": 1,
  "assignment_revision": 1,
  "status": "ok",
  "timestamp": "2026-12-01T14:00:00Z"
}
```

---

## 3. Règles Obligatoires pour l'ESP32 (Yassine) & Broker Mosquitto

1. **Identité de message anti-doublon :** Chaque démarrage de l'ESP32 génère un `boot_id` unique et incrémente `sequence` (`0, 1, 2, ...`).
2. **Synchronisation NTP :** `measured_at` / `timestamp` doit être au format **ISO 8601 UTC** avec fuseau (`Z` ou `+00:00`) et ne pas dépasser l'heure serveur de plus de 30 secondes.
3. **Révisions de configuration :** `calibration_revision` et `assignment_revision` (entiers $\ge 1$) doivent correspondre à la configuration active dans PostgreSQL.
4. **Authentification Mosquitto :** Le broker (`mosquitto.conf`) exige un nom d'utilisateur et mot de passe (`SMARTSTOCK_MQTT_USERNAME` / `SMARTSTOCK_MQTT_PASSWORD`) générés via `scripts/mqtt_acl.py` et `mosquitto_passwd`.
5. **Exposition réseau labo :** Pour connecter un ESP32 réel sur Wi-Fi local, définir `SMARTSTOCK_MQTT_BIND=0.0.0.0` dans `.env`.
