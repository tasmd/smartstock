"""Noyau SaaS integration helpers: schema, tenant provisioning/purge, and webhooks."""

import json
import logging
import urllib.error
import urllib.request
from datetime import UTC, datetime
from uuid import uuid4

LOG = logging.getLogger("smartstock.noyau")

CONFIG_SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "type": "object",
    "title": "Configuration SmartStock (Pesée IoT FSR402)",
    "properties": {
        "device_id": {
            "type": "string",
            "title": "Identifiant du nœud ESP32",
            "default": "SHELF-ESP32-01",
            "pattern": "^[A-Za-z0-9_-]{1,64}$",
        },
        "sku": {
            "type": "string",
            "title": "Code SKU du produit",
            "default": "SKU-001",
        },
        "product_name": {
            "type": "string",
            "title": "Nom du produit surveillé",
            "default": "Article standard",
        },
        "tare_g": {
            "type": "number",
            "title": "Tare du contenant vide (grammes)",
            "minimum": 0,
            "default": 100.0,
        },
        "unit_mass_g": {
            "type": "number",
            "title": "Poids unitaire d'un article (grammes)",
            "exclusiveMinimum": 0,
            "default": 20.0,
        },
        "capacity_g": {
            "type": "number",
            "title": "Capacité maximale du capteur FSR402 (grammes)",
            "exclusiveMinimum": 0,
            "maximum": 10000,
            "default": 10000.0,
        },
        "minimum": {
            "type": "integer",
            "title": "Seuil minimal d'alerte (unités)",
            "minimum": 0,
            "default": 5,
        },
    },
    "additionalProperties": True,
}


def provision_tenant(conn, tenant_id: str, api_key: str, config: dict, now: datetime | None = None):
    """Create or update a tenant workspace and optional default shelf assignment."""
    now = now or datetime.now(UTC)
    workspace_name = str(config.get("label") or config.get("company_name") or tenant_id)[:120]
    conn.execute(
        """INSERT INTO workspaces(id, name) VALUES (%s, %s)
        ON CONFLICT (id) DO UPDATE SET name = EXCLUDED.name""",
        (tenant_id, workspace_name),
    )
    conn.execute(
        """INSERT INTO noyau_subscriptions(
            workspace_id, api_key, config, active, activated_at, deactivated_at
        )
        VALUES (%s, %s, %s::jsonb, true, %s, NULL)
        ON CONFLICT (workspace_id) DO UPDATE SET
            api_key = EXCLUDED.api_key,
            config = EXCLUDED.config,
            active = true,
            activated_at = EXCLUDED.activated_at,
            deactivated_at = NULL""",
        (tenant_id, api_key, json.dumps(config), now),
    )

    device_ext = config.get("device_id")
    if not isinstance(device_ext, str) or not device_ext:
        return

    existing_device = conn.execute(
        "SELECT id FROM devices WHERE workspace_id=%s AND external_id=%s",
        (tenant_id, device_ext),
    ).fetchone()
    if existing_device:
        return

    loc_id = f"{tenant_id}-loc-1"
    prod_id = f"{tenant_id}-prod-1"
    dev_id = uuid4().hex
    bin_id = f"{tenant_id}-bin-1"
    cal_id = uuid4().hex
    assign_id = uuid4().hex

    sku = str(config.get("sku") or "SKU-001")
    prod_name = str(config.get("product_name") or "Article standard")
    unit_mass_g = float(config.get("unit_mass_g") or 20.0)
    tare_g = float(config.get("tare_g") or 100.0)
    capacity_g = float(config.get("capacity_g") or 10000.0)
    minimum = int(config.get("minimum") if config.get("minimum") is not None else 5)

    conn.execute(
        """INSERT INTO locations(id, workspace_id, code, name)
        VALUES (%s, %s, 'LOC-01', 'Zone Principale')
        ON CONFLICT (workspace_id, lower(code)) DO NOTHING""",
        (loc_id, tenant_id),
    )
    loc_row = conn.execute(
        "SELECT id FROM locations WHERE workspace_id=%s AND lower(code)='loc-01'",
        (tenant_id,),
    ).fetchone()
    if loc_row:
        loc_id = loc_row["id"]

    conn.execute(
        """INSERT INTO products(id, workspace_id, sku, name, unit_mass_g, minimum)
        VALUES (%s, %s, %s, %s, %s, %s)
        ON CONFLICT (workspace_id, lower(sku)) DO NOTHING""",
        (prod_id, tenant_id, sku, prod_name, unit_mass_g, minimum),
    )
    prod_row = conn.execute(
        "SELECT id FROM products WHERE workspace_id=%s AND lower(sku)=lower(%s)",
        (tenant_id, sku),
    ).fetchone()
    if prod_row:
        prod_id = prod_row["id"]

    conn.execute(
        """INSERT INTO devices(id, workspace_id, external_id, label, source, sensor_type,
        expected_interval_s, calibration_status, calibration_revision)
        VALUES (%s, %s, %s, %s, 'hardware', 'fsr', 5, 'verified', 1)""",
        (dev_id, tenant_id, device_ext, f"Capteur {device_ext}"),
    )
    sys_user = conn.execute(
        "SELECT id FROM users WHERE workspace_id=%s LIMIT 1",
        (tenant_id,),
    ).fetchone()
    if not sys_user:
        sys_user_id = f"{tenant_id}-noyau-system"
        conn.execute(
            """INSERT INTO users(id, workspace_id, name, email, password_hash, role, disabled)
            VALUES (%s, %s, 'Noyau Provisioner', %s, 'disabled-system-account', 'admin', true)
            ON CONFLICT (lower(email)) DO NOTHING""",
            (sys_user_id, tenant_id, f"noyau+{tenant_id}@smartstock.local"),
        )
    else:
        sys_user_id = sys_user["id"]

    conn.execute(
        """INSERT INTO calibrations(
            id, workspace_id, device_id, revision, evidence, recorded_at, recorded_by
        )
        VALUES (%s, %s, %s, 1, '{"source": "noyau_activation"}'::jsonb, %s, %s)""",
        (cal_id, tenant_id, dev_id, now, sys_user_id),
    )
    conn.execute(
        """INSERT INTO bins(id, workspace_id, code, name, location_id, capacity_g)
        VALUES (%s, %s, %s, %s, %s, %s)
        ON CONFLICT (workspace_id, lower(code)) DO NOTHING""",
        (bin_id, tenant_id, f"BIN-{device_ext}", f"Bac {device_ext}", loc_id, capacity_g),
    )
    bin_row = conn.execute(
        "SELECT id FROM bins WHERE workspace_id=%s AND lower(code)=lower(%s)",
        (tenant_id, f"BIN-{device_ext}"),
    ).fetchone()
    if bin_row:
        bin_id = bin_row["id"]

    conn.execute(
        """INSERT INTO assignments(id, workspace_id, bin_id, product_id, device_id, revision,
        calibration_revision, unit_mass_g, tare_g, minimum, reason, opened_at)
        VALUES (%s, %s, %s, %s, %s, 1, 1, %s, %s, %s, 'noyau_activation', %s)""",
        (assign_id, tenant_id, bin_id, prod_id, dev_id, unit_mass_g, tare_g, minimum, now),
    )


def purge_tenant(conn, tenant_id: str) -> None:
    """Strictly delete all tenant-scoped data in PostgreSQL on /tenant/deactivate."""
    conn.execute("SELECT id FROM workspaces WHERE id=%s FOR UPDATE", (tenant_id,))
    conn.execute("SET LOCAL smartstock.allow_tenant_purge = 'on'")
    conn.execute("DELETE FROM alerts WHERE workspace_id=%s", (tenant_id,))
    conn.execute("DELETE FROM movements WHERE workspace_id=%s", (tenant_id,))
    conn.execute("DELETE FROM measurements WHERE workspace_id=%s", (tenant_id,))
    conn.execute(
        """DELETE FROM device_boots
        WHERE device_id IN (SELECT id FROM devices WHERE workspace_id=%s)""",
        (tenant_id,),
    )
    conn.execute("DELETE FROM assignments WHERE workspace_id=%s", (tenant_id,))
    conn.execute("DELETE FROM calibrations WHERE workspace_id=%s", (tenant_id,))
    conn.execute("DELETE FROM bins WHERE workspace_id=%s", (tenant_id,))
    conn.execute("DELETE FROM devices WHERE workspace_id=%s", (tenant_id,))
    conn.execute("DELETE FROM products WHERE workspace_id=%s", (tenant_id,))
    conn.execute("DELETE FROM locations WHERE workspace_id=%s", (tenant_id,))
    conn.execute(
        "DELETE FROM sessions WHERE user_id IN (SELECT id FROM users WHERE workspace_id=%s)",
        (tenant_id,),
    )
    conn.execute("DELETE FROM users WHERE workspace_id=%s", (tenant_id,))
    conn.execute("DELETE FROM noyau_subscriptions WHERE workspace_id=%s", (tenant_id,))
    conn.execute("DELETE FROM workspaces WHERE id=%s", (tenant_id,))


def send_agent_event(
    noyau_url: str | None,
    tenant_id: str,
    api_key: str | None,
    event_type: str,
    severity: str,
    data: dict,
    *,
    timeout: float = 2.0,
) -> bool:
    """Emit a contract-compliant webhook alert to the Noyau SaaS platform."""
    if not noyau_url or not api_key:
        return False
    url = f"{noyau_url.rstrip('/')}/webhooks/agent-events"
    body = json.dumps(
        {
            "event_type": event_type,
            "severity": severity,
            "data": data,
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "Authorization": f"Bearer {api_key}",
            "X-Tenant-Id": tenant_id,
            "Content-Type": "application/json",
            "User-Agent": "SmartStock-Agent/1.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return 200 <= resp.status < 300
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError) as exc:
        LOG.warning("Failed to deliver Noyau webhook (%s): %s", event_type, type(exc).__name__)
        return False
