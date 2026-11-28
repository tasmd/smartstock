# 📡 Contrat de Données MQTT — Payload de Télémétrie SmartStock

Ce document constitue la **spécification technique officielle** du message JSON transmis par le microcontrôleur ESP32 (ou le simulateur Python) vers le Broker MQTT Mosquitto.

---

## 1. Structure du Topic MQTT

Pour respecter l'exigence d'**isolation stricte multi-tenant** du Noyau SaaS, le topic MQTT doit obligatoirement inclure l'identifiant de l'entreprise (`tenant_id`) :

```text
smartstock/{tenant_id}/shelves/{capteur_id}/weight
```

### Exemple réel :
* `smartstock/company_alpha/shelves/SHELF-ESP32-01/weight`

---

## 2. Exemple Concret du Payload JSON

```json
{
  "capteur_id": "SHELF-ESP32-01",
  "tenant_id": "company_alpha",
  "poids_brut": 520.5,
  "poids_net": 420.5,
  "tare": 100.0,
  "unite": "g",
  "adc_raw": 2180,
  "status": "ok",
  "timestamp": "2026-11-23T21:15:30Z"
}
```

---

## 3. Dictionnaire Détaillé des Données

| Champ | Type | Obligatoire | Description & Règle Métier | Exemple |
| :--- | :---: | :---: | :--- | :--- |
| **`capteur_id`** | `string` | **Oui** | Identifiant unique de l'étagère ou du nœud ESP32. | `"SHELF-ESP32-01"` |
| **`tenant_id`** | `string` | **Oui** | Identifiant de l'entreprise cliente (multi-tenant). | `"company_alpha"` |
| **`poids_brut`** | `float` | **Oui** | Poids total mesuré sur le capteur FSR402 (arrondi à 0.1g). | `520.5` |
| **`poids_net`** | `float` | **Oui** | Poids des articles seuls : `poids_brut - tare`. | `420.5` |
| **`tare`** | `float` | Non | Poids du bac/contenant vide (valeur de tare active). | `100.0` |
| **`unite`** | `string` | **Oui** | Unité de mesure (par défaut `"g"` pour grammes). | `"g"` |
| **`adc_raw`** | `integer` | Non | Valeur brute lue sur l'ADC 12-bits de l'ESP32 (0 à 4095). | `2180` |
| **`status`** | `string` | **Oui** | État opérationnel du nœud matériel (voir section 4). | `"ok"` |
| **`timestamp`** | `string` | **Oui** | Horodatage au format standard ISO 8601 (en UTC). | `"2026-11-23T21:15:30Z"` |

---

## 4. Valeurs Autorisées pour le Statut (`status`)

* **`"ok"`** : Mesure valide et stable.
* **`"tare_in_progress"`** : Réinitialisation de la tare en cours.
* **`"sensor_error"`** : Défaillance de lecture du capteur FSR402 (valeur aberrante).
* **`"overload"`** : Poids dépassant la limite maximale du FSR402 (> 10 kg).
* **`"simulated"`** : Donnée émise par le simulateur Python (environnement de test).

---

## 5. Modèle Pydantic pour l'Équipe Backend (FastAPI)

Alicia peut importer directement ce modèle Pydantic dans l'API FastAPI pour valider automatiquement les messages :

```python
from datetime import datetime
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field

class SensorStatus(str, Enum):
    OK = "ok"
    TARE = "tare_in_progress"
    ERROR = "sensor_error"
    OVERLOAD = "overload"
    SIMULATED = "simulated"

class TelemetryPayload(BaseModel):
    capteur_id: str = Field(..., example="SHELF-ESP32-01")
    tenant_id: str = Field(..., example="company_alpha")
    poids_brut: float = Field(..., ge=0, description="Poids mesuré en grammes")
    poids_net: float = Field(..., description="Poids net après déduction de la tare")
    tare: Optional[float] = Field(default=0.0, description="Poids du bac vide")
    unite: str = Field(default="g")
    adc_raw: Optional[int] = Field(default=None, ge=0, le=4095)
    status: SensorStatus = Field(default=SensorStatus.OK)
    timestamp: datetime = Field(..., description="Horodatage ISO 8601 UTC")
```
