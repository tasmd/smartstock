import json
from datetime import UTC, datetime

import pytest

from backend.app.domain.telemetry import AssignmentIdentity, parse_telemetry

ASSIGNMENT = AssignmentIdentity("company_alpha", "SHELF-ESP32-01", 1, 2)
TOPIC = "smartstock/v1/company_alpha/devices/SHELF-ESP32-01/telemetry"
NOW = datetime(2026, 11, 27, 18, tzinfo=UTC)
VALID = {
    "schema_version": 1,
    "tenant_id": "company_alpha",
    "device_id": "SHELF-ESP32-01",
    "boot_id": "boot-1",
    "sequence": 42,
    "measured_at": "2026-11-27T18:00:00Z",
    "weight_basis": "gross",
    "gross_weight_g": 600,
    "calibration_revision": 1,
    "assignment_revision": 2,
    "status": "ok",
}


def parse(data, **kwargs):
    return parse_telemetry(TOPIC, json.dumps(data).encode(), ASSIGNMENT, received_at=NOW, **kwargs)


def test_canonical_payload_parses_with_explicit_grams_and_identity():
    result = parse(VALID)
    assert result.device_id == ASSIGNMENT.device_id
    assert result.gross_weight_g == 600
    assert result.net_weight_g is None
    assert result.measured_at == NOW


@pytest.mark.parametrize(
    "change",
    [
        {"schema_version": 2},
        {"schema_version": True},
        {"schema_version": 1.0},
        {"tenant_id": "other"},
        {"device_id": "unknown"},
        {"boot_id": ""},
        {"sequence": -1},
        {"sequence": True},
        {"sequence": "42"},
        {"sequence": 2**63},
        {"gross_weight_g": float("nan")},
        {"gross_weight_g": float("inf")},
        {"gross_weight_g": True},
        {"gross_weight_g": "600"},
        {"gross_weight_g": 1e20},
        {"gross_weight_g": None},
        {"calibration_revision": 0},
        {"calibration_revision": 2},
        {"assignment_revision": 1},
        {"assignment_revision": True},
        {"weight_basis": "adc"},
        {"status": "invented"},
        {"measured_at": "2026-11-27T18:00:00"},
        {"measured_at": 1795802400},
        {"measured_at": "2026-11-27T18:00:31Z"},
        {"extra": "not-allowed"},
    ],
)
def test_unsafe_or_ambiguous_payload_is_rejected(change):
    with pytest.raises(ValueError):
        parse({**VALID, **change})


@pytest.mark.parametrize(
    "raw",
    [b"[]", b"null", b"broken", b"\xff", b"x" * 8193, b'{"schema_version":1,"schema_version":2}'],
)
def test_malformed_duplicate_keys_and_oversized_payloads(raw):
    with pytest.raises(ValueError):
        parse_telemetry(TOPIC, raw, ASSIGNMENT, received_at=NOW)


def test_retained_telemetry_and_unregistered_topic_rejected():
    with pytest.raises(ValueError, match="Retained"):
        parse(VALID, retained=True)
    with pytest.raises(ValueError, match="topic"):
        parse_telemetry(TOPIC + "/other", json.dumps(VALID).encode(), ASSIGNMENT, received_at=NOW)


def test_legacy_adapter_preserves_net_mass_and_requires_new_identity_fields():
    data = {
        "tenant_id": "company_alpha",
        "capteur_id": "SHELF-ESP32-01",
        "unite": "g",
        "poids_brut": 250,
        "poids_net": 150,
        "tare": 100,
        "timestamp": VALID["measured_at"],
        "status": "ok",
        "boot_id": "boot-1",
        "sequence": 42,
        "calibration_revision": 1,
        "assignment_revision": 2,
    }
    topic = "smartstock/company_alpha/shelves/SHELF-ESP32-01/weight"
    result = parse_telemetry(topic, json.dumps(data).encode(), ASSIGNMENT, received_at=NOW)
    assert result.weight_basis == "net"
    assert result.net_weight_g == 150
    for key in ["sequence", "boot_id", "assignment_revision", "calibration_revision", "unite"]:
        incomplete = {k: v for k, v in data.items() if k != key}
        with pytest.raises(ValueError):
            parse_telemetry(topic, json.dumps(incomplete).encode(), ASSIGNMENT, received_at=NOW)


def test_fault_can_be_recorded_without_fabricated_weight():
    result = parse({**VALID, "gross_weight_g": None, "status": "sensor_error"})
    assert result.gross_weight_g is None
    assert result.status == "sensor_error"
