import pytest

from backend.app.config import Settings
from backend.app.manage import validate_evidence
from backend.app.security import digest, password_hash, verify_password


def test_salted_passwords_verify_without_plaintext_storage():
    password = "a sufficiently long password"
    one, two = password_hash(password), password_hash(password)
    assert one != two
    assert password not in one
    assert verify_password(password, one)
    assert not verify_password(password + "!", one)
    assert not verify_password(password, "broken")
    assert not verify_password(password, one.replace("16384", "1048576"))
    assert len(digest("opaque token")) == 64


@pytest.mark.parametrize("value", ["short", "x" * 257])
def test_password_creation_has_bounds(value):
    with pytest.raises(ValueError):
        password_hash(value)


@pytest.mark.parametrize(
    "origin", ["https://host/path", "https://user@host", "file://host", "null"]
)
def test_configuration_rejects_ambiguous_origins(origin):
    with pytest.raises(ValueError):
        Settings(allowed_origin=origin)


def test_no_sqlite_substitute():
    with pytest.raises(ValueError):
        Settings(database_url="sqlite:///data.db")


def test_calibration_evidence_cannot_turn_simulation_into_hardware():
    evidence = {
        "source": "simulator",
        "reference_mass_g": 100,
        "observed_net_g": 100.1,
        "tolerance_g": 0.2,
        "recorded_at": "2026-01-01T00:00:00Z",
        "procedure": "Known synthetic mass verification",
    }
    validate_evidence(evidence, "simulator")
    with pytest.raises(ValueError):
        validate_evidence(evidence, "hardware")
    with pytest.raises(ValueError):
        validate_evidence({**evidence, "observed_net_g": 102}, "simulator")
