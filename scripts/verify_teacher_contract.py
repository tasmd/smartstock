"""Local teacher-verification simulator: tests SmartStock exactly like Noyau's /admin check."""

import json
import secrets
from pathlib import Path

from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.main import create_app

ROOT = Path(__file__).resolve().parents[1]


def assert_envelope(resp, *, expected_status="ok"):
    body = resp.json()
    assert isinstance(body, dict), "Response is not JSON object"
    assert set(body) == {"status", "data", "error"}, f"Invalid envelope keys: {body}"
    assert body["status"] == expected_status, f"Unexpected status: {body}"
    return body


def main():
    manifest = json.loads((ROOT / "SmartStock.manifest.json").read_text(encoding="utf-8"))
    print(f"[1/6] Manifest loaded: slug={manifest['slug']}, filiere={manifest['filiere']}")
    assert manifest["slug"] == "smartstock"
    assert manifest["filiere"] == "iot"

    app = create_app(Settings.from_env())
    with TestClient(app) as client:
        # 1. /health
        r_health = client.get(manifest["endpoints"]["health"])
        assert r_health.status_code == 200
        assert_envelope(r_health)
        print("[2/6] GET /health -> OK", r_health.json())

        # 2. /config-schema
        r_schema = client.get(manifest["endpoints"]["config_schema"])
        assert r_schema.status_code == 200
        assert_envelope(r_schema)
        print("[3/6] GET /config-schema -> OK")

        # 3. Activate Tenant A and Tenant B (Noyau style Bearer tak_...)
        key_a = f"tak_{secrets.token_urlsafe(16)}"
        key_b = f"tak_{secrets.token_urlsafe(16)}"
        tenant_a = "11111111-1111-1111-1111-111111111111"
        tenant_b = "22222222-2222-2222-2222-222222222222"

        r_act_a = client.post(
            manifest["endpoints"]["activate"],
            headers={
                "Authorization": f"Bearer {key_a}",
                "X-Tenant-Id": tenant_a,
                "X-Platform-Signature": "core-gateway",
            },
            json={"config": {"device_id": "SHELF-ESP32-01", "tare_g": 100, "unit_mass_g": 20}},
        )
        assert r_act_a.status_code == 200
        assert_envelope(r_act_a)

        r_act_b = client.post(
            manifest["endpoints"]["activate"],
            headers={"Authorization": f"Bearer {key_b}", "X-Tenant-Id": tenant_b},
            json={"config": {"device_id": "SHELF-ESP32-02"}},
        )
        assert r_act_b.status_code == 200
        assert_envelope(r_act_b)
        print("[4/6] POST /tenant/activate (Tenant A & Tenant B) -> OK")

        # 4. /tenant/{id}/status + cross-tenant auth rejection
        r_stat_a = client.get(f"/tenant/{tenant_a}/status")
        assert r_stat_a.status_code == 200
        assert assert_envelope(r_stat_a)["data"]["state"] == "running"

        r_cross = client.post(
            manifest["endpoints"]["deactivate"],
            headers={"Authorization": f"Bearer {key_b}", "X-Tenant-Id": tenant_a},
        )
        assert r_cross.status_code == 401
        assert_envelope(r_cross, expected_status="error")
        print("[5/6] GET /tenant/{id}/status & cross-tenant isolation -> OK")

        # 5. /tenant/deactivate
        r_deact_a = client.post(
            manifest["endpoints"]["deactivate"],
            headers={"Authorization": f"Bearer {key_a}", "X-Tenant-Id": tenant_a},
        )
        assert r_deact_a.status_code == 200
        assert assert_envelope(r_deact_a)["data"] == {"deactivated": True, "data_purged": True}

        r_stat_after = client.get(f"/tenant/{tenant_a}/status")
        assert assert_envelope(r_stat_after)["data"]["state"] == "inactive"
        print("[6/6] POST /tenant/deactivate & purge check -> OK")

    print("\nALL TEACHER NOYAU CONTRACT CHECKS PASSED!")


if __name__ == "__main__":
    main()
