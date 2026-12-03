"""Tests for teacher Noyau integration contract, 5 mandatory endpoints, purge, and webhooks."""

import json
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import Mock, patch

import pytest
from fastapi.testclient import TestClient

from backend.app import ingestion
from backend.app.config import Settings
from backend.app.main import create_app
from simulator.producer import sample

ROOT = Path(__file__).resolve().parents[2]
NOYAU_URL = "http://localhost:8000"
TENANT_KEY = "tenant-secret-key-123456"


class FakeNoyauDB:
    def __init__(self):
        self.url = "postgresql://unit:test@localhost:5432/smartstock"
        self.executed = []
        self.active_tenants = {}

    @contextmanager
    def transaction(self, **kwargs):
        yield self

    def execute(self, sql, params=(), **kwargs):
        self.executed.append((sql, params))
        if "INSERT INTO noyau_subscriptions" in sql:
            self.active_tenants[params[0]] = {"api_key": params[1], "active": True}
        elif "DELETE FROM noyau_subscriptions" in sql:
            self.active_tenants.pop(params[0], None)
        elif "SELECT api_key FROM noyau_subscriptions" in sql:
            entry = self.active_tenants.get(params[0])
            return Mock(fetchone=lambda: entry)
        elif "SELECT active FROM noyau_subscriptions" in sql:
            entry = self.active_tenants.get(params[0])
            return Mock(fetchone=lambda: entry)
        return Mock(fetchone=lambda: None)


def test_manifest_matches_all_five_mandatory_endpoints():
    manifest = json.loads((ROOT / "SmartStock.manifest.json").read_text(encoding="utf-8"))
    assert manifest["filiere"] == "iot"
    assert manifest["slug"] == "smartstock"
    assert "FSR402" in manifest["description"]
    endpoints = manifest["endpoints"]
    expected = {"base_url", "health", "activate", "deactivate", "status", "config_schema"}
    assert set(endpoints) >= expected
    with TestClient(create_app(Settings(noyau_url=NOYAU_URL))) as client:
        assert client.get(endpoints["health"]).status_code == 200
        assert client.get(endpoints["config_schema"]).status_code == 200


def test_config_schema_uses_standard_envelope():
    with TestClient(create_app(Settings(noyau_url=NOYAU_URL))) as client:
        resp = client.get("/config-schema")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["error"] is None
    props = body["data"]["properties"]
    assert {"device_id", "tare_g", "unit_mass_g", "minimum"} <= set(props)


def test_settings_from_env_defaults_to_noyau_mode_without_admin_token(monkeypatch):
    monkeypatch.delenv("SMARTSTOCK_ADMIN_TOKEN", raising=False)
    monkeypatch.delenv("SMARTSTOCK_NOYAU_URL", raising=False)
    monkeypatch.delenv("NOYAU_URL", raising=False)
    settings = Settings.from_env()
    assert settings.noyau_url == "http://localhost:8000"
    monkeypatch.setenv("NOYAU_URL", "http://host.docker.internal:8000")
    assert Settings.from_env().noyau_url == "http://host.docker.internal:8000"


@pytest.mark.parametrize(
    "method,path,headers,json_body",
    [
        ("POST", "/tenant/activate", {"X-Tenant-Id": "company_a"}, {"config": {}}),
        ("POST", "/tenant/deactivate", {"X-Tenant-Id": "company_a"}, None),
        ("POST", "/tenant/activate", {"Authorization": "Bearer valid-key-123"}, {"config": {}}),
        ("GET", "/tenant/company_a/status", {"X-Tenant-Id": "other_company"}, None),
    ],
)
def test_noyau_errors_always_use_standard_envelope(method, path, headers, json_body):
    with TestClient(create_app(Settings(noyau_url=NOYAU_URL))) as client:
        resp = client.request(method, path, headers=headers, json=json_body)
    assert resp.status_code >= 400
    body = resp.json()
    assert set(body) == {"status", "data", "error"}
    assert body["status"] == "error"
    assert body["data"] is None
    assert isinstance(body["error"], str) and body["error"]


def test_noyau_lifecycle_activate_status_and_deactivate_purge():
    db = FakeNoyauDB()
    headers = {"Authorization": f"Bearer {TENANT_KEY}", "X-Tenant-Id": "company_alpha"}
    with TestClient(create_app(Settings(noyau_url=NOYAU_URL), database=db)) as client:
        before = client.get("/tenant/company_alpha/status")
        assert before.status_code == 200
        assert before.json() == {"status": "ok", "data": {"state": "inactive"}, "error": None}

        act = client.post(
            "/tenant/activate",
            headers=headers,
            json={"config": {"device_id": "SHELF-ESP32-01", "tare_g": 100, "unit_mass_g": 20}},
        )
        assert act.status_code == 200
        assert act.json() == {"status": "ok", "data": {"activated": True}, "error": None}
        assert TENANT_KEY not in str(client.app.state.tenant_configs)

        during = client.get("/tenant/company_alpha/status", headers=headers)
        assert during.status_code == 200
        assert during.json() == {"status": "ok", "data": {"state": "running"}, "error": None}

        wrong = client.post(
            "/tenant/deactivate",
            headers={"Authorization": "Bearer wrong-tenant-key", "X-Tenant-Id": "company_alpha"},
        )
        assert wrong.status_code == 401

        deact = client.post("/tenant/deactivate", headers=headers)
        assert deact.status_code == 200
        assert deact.json() == {
            "status": "ok",
            "data": {"deactivated": True, "data_purged": True},
            "error": None,
        }

        after = client.get("/tenant/company_alpha/status")
        assert after.json() == {"status": "ok", "data": {"state": "inactive"}, "error": None}

    sql_text = "\n".join(sql for sql, _ in db.executed)
    assert "SET LOCAL smartstock.allow_tenant_purge = 'on'" in sql_text
    assert "DELETE FROM measurements WHERE workspace_id=%s" in sql_text
    assert "DELETE FROM workspaces WHERE id=%s" in sql_text


def test_ingestion_dispatches_webhook_to_noyau_on_low_stock():
    now = datetime(2026, 12, 1, 14, 0, tzinfo=UTC)

    class WebhookIngestDB:
        def __init__(self):
            self.bin_row = {
                "id": "b1",
                "workspace_id": "company_alpha",
                "capacity_g": 10000,
                "candidate": 3,
                "consecutive": 1,
                "quantity": 20,
                "current_boot": "boot1",
                "last_sequence": 1,
                "last_order_at": now,
            }
            self.alerts = []

        @contextmanager
        def transaction(self):
            yield self

        def execute(self, sql, params=()):
            sql_text = sql.as_string(None) if hasattr(sql, "as_string") else str(sql)
            if "FROM devices WHERE" in sql_text:
                return Mock(
                    fetchone=lambda: {
                        "id": "d1",
                        "external_id": "SHELF-ESP32-01",
                        "source": "hardware",
                        "calibration_status": "verified",
                        "calibration_revision": 1,
                    }
                )
            if "FROM assignments WHERE" in sql_text:
                return Mock(
                    fetchone=lambda: {
                        "id": "a1",
                        "bin_id": "b1",
                        "product_id": "p1",
                        "revision": 1,
                        "calibration_revision": 1,
                        "unit_mass_g": 20,
                        "tare_g": 100,
                        "minimum": 5,
                        "reason": "noyau_activation",
                    }
                )
            if "FROM bins WHERE" in sql_text or 'FROM "bins" WHERE' in sql_text:
                return Mock(fetchone=lambda: dict(self.bin_row))
            if "FROM measurements WHERE" in sql_text:
                return Mock(fetchone=lambda: None)
            if "FROM device_boots WHERE" in sql_text:
                return Mock(
                    fetchone=lambda: {"device_id": "d1", "boot_id": "boot1", "retired": False}
                )
            if "FROM alerts WHERE" in sql_text:
                return Mock(fetchone=lambda: None)
            if "FROM noyau_subscriptions" in sql_text:
                return Mock(fetchone=lambda: {"api_key": TENANT_KEY})
            return Mock(fetchone=lambda: None)

    topic, payload = sample(
        workspace="company_alpha",
        device="SHELF-ESP32-01",
        boot="boot1",
        sequence=2,
        quantity=3,
        tare=100,
        unit_mass=20,
        assignment_revision=1,
        calibration_revision=1,
        now=now + timedelta(seconds=1),
    )

    sent = []

    class FakeResponse:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    def fake_urlopen(req, timeout=2.0):
        sent.append((req.full_url, dict(req.header_items()), json.loads(req.data.decode("utf-8"))))
        return FakeResponse()

    db = WebhookIngestDB()
    with patch("backend.app.noyau.urllib.request.urlopen", side_effect=fake_urlopen):
        outcome = ingestion.ingest(
            db,
            topic,
            payload.encode("utf-8"),
            now=now + timedelta(seconds=2),
            noyau_url=NOYAU_URL,
        )

    assert outcome == "accepted"
    assert len(sent) == 1
    url, headers, body = sent[0]
    assert url == "http://localhost:8000/webhooks/agent-events"
    assert headers["Authorization"] == f"Bearer {TENANT_KEY}"
    assert headers["X-tenant-id"] == "company_alpha"
    assert body["event_type"] == "stock_low"
    assert body["severity"] == "medium"
    assert body["data"]["quantity"] == 3
