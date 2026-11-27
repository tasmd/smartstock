"""A single PostgreSQL transaction commits the entire effect of a telemetry message."""

import re
from datetime import UTC, datetime
from decimal import Decimal

from .domain.ingest import Current, transition
from .domain.measurement import StabilityState, WeighingConfig, stock_condition
from .domain.telemetry import AssignmentIdentity, parse_telemetry
from .repository import Repository, connectivity

CANONICAL = re.compile(
    r"^smartstock/v1/([A-Za-z0-9_-]{1,64})/devices/([A-Za-z0-9_-]{1,64})/telemetry$"
)
LEGACY = re.compile(r"^smartstock/([A-Za-z0-9_-]{1,64})/shelves/([A-Za-z0-9_-]{1,64})/weight$")


def incident(repo, *, type, bin_id, device_id, active, severity="warning", message=""):
    field, value = ("bin_id", bin_id) if type == "stock" else ("device_id", device_id)
    # field is selected exclusively from constants, not user input.
    row = repo.conn.execute(
        f"""SELECT * FROM alerts WHERE workspace_id=%s AND {field}=%s
        AND type=%s AND state='active'""",
        (repo.workspace, value, type),
    ).fetchone()
    if not active:
        if row:
            repo.update("alerts", row["id"], {"state": "resolved", "resolved_at": repo.now})
        return
    title = {
        "stock": "Stock requires attention",
        "offline": "Device offline",
        "quality": "Measurement quality fault",
    }[type]
    if row:
        repo.update("alerts", row["id"], {"severity": severity, "message": message})
    else:
        repo.insert(
            "alerts",
            {
                "bin_id": bin_id,
                "device_id": device_id,
                "type": type,
                "severity": severity,
                "message": message,
                "title": title,
                "opened_at": repo.now,
            },
        )


def ingest(database, topic, payload, *, retained=False, now=None):
    now = now or datetime.now(UTC)
    match = CANONICAL.fullmatch(topic) or LEGACY.fullmatch(topic)
    if not match:
        raise ValueError("Unsupported telemetry topic")
    workspace, external_id = match.groups()
    with database.transaction() as conn:
        repo = Repository(conn, workspace, now)
        repo.lock()
        device = conn.execute(
            """SELECT * FROM devices WHERE workspace_id=%s AND external_id=%s""",
            (workspace, external_id),
        ).fetchone()
        if not device:
            raise ValueError("Unregistered device")
        assignment = conn.execute(
            """SELECT * FROM assignments WHERE workspace_id=%s
            AND device_id=%s AND closed_at IS NULL""",
            (workspace, device["id"]),
        ).fetchone()
        if not assignment:
            raise ValueError("Device is not assigned")
        bin_row = repo.raw("bins", assignment["bin_id"])
        identity = AssignmentIdentity(
            workspace, external_id, assignment["calibration_revision"], assignment["revision"]
        )
        message = parse_telemetry(topic, payload, identity, received_at=now, retained=retained)
        exists = conn.execute(
            """SELECT id FROM measurements WHERE device_id=%s AND boot_id=%s
            AND sequence=%s""",
            (device["id"], message.boot_id, message.sequence),
        ).fetchone()
        if exists:
            return "duplicate"
        boot = conn.execute(
            "SELECT * FROM device_boots WHERE device_id=%s AND boot_id=%s",
            (device["id"], message.boot_id),
        ).fetchone()
        current = Current(
            StabilityState(bin_row["candidate"], bin_row["consecutive"], bin_row["quantity"]),
            bin_row["current_boot"],
            bin_row["last_sequence"],
            bin_row["last_order_at"],
        )
        config = WeighingConfig(
            Decimal(assignment["unit_mass_g"]),
            Decimal(assignment["tare_g"]),
            Decimal(bin_row["capacity_g"]),
            device["calibration_status"] == "verified"
            and device["calibration_revision"] == assignment["calibration_revision"],
            assignment["minimum"],
        )
        result = transition(current, message, config, retired_boot=bool(boot and boot["retired"]))
        repo.insert(
            "measurements",
            {
                "bin_id": bin_row["id"],
                "device_id": device["id"],
                "assignment_id": assignment["id"],
                "boot_id": message.boot_id,
                "sequence": message.sequence,
                "measured_at": message.measured_at,
                "received_at": now,
                "gross_weight_g": message.gross_weight_g,
                "net_weight_g": result.net_weight_g,
                "quantity": result.sample_quantity,
                "quality": result.quality,
                "source": device["source"],
            },
        )
        repo.update("devices", device["id"], {"last_seen_at": now})
        incident(repo, type="offline", bin_id=bin_row["id"], device_id=device["id"], active=False)
        if result.advances:
            if not boot:
                conn.execute(
                    "UPDATE device_boots SET retired=true WHERE device_id=%s", (device["id"],)
                )
                conn.execute(
                    """INSERT INTO device_boots(device_id,boot_id,first_seen_at)
                    VALUES (%s,%s,%s)""",
                    (device["id"], message.boot_id, now),
                )
            state = result.current.stability
            values = {
                "candidate": state.candidate,
                "consecutive": state.consecutive,
                "quantity": state.accepted,
                "quality": result.quality,
                "current_boot": message.boot_id,
                "last_sequence": message.sequence,
                "last_order_at": message.measured_at,
            }
            if result.quality == "valid":
                values.update(
                    gross_weight_g=message.gross_weight_g,
                    net_weight_g=result.net_weight_g,
                    measured_at=message.measured_at,
                )
                repo.update("devices", device["id"], {"last_valid_at": now})
            repo.update("bins", bin_row["id"], values)
            repo.update("devices", device["id"], {"quality": result.quality})
            fault = result.quality not in ("valid", "unstable")
            incident(
                repo,
                type="quality",
                bin_id=bin_row["id"],
                device_id=device["id"],
                active=fault,
                message=result.quality,
            )
            if result.changed:
                kind = result.kind
                if kind == "baseline":
                    previous = conn.execute(
                        "SELECT id FROM movements WHERE bin_id=%s LIMIT 1", (bin_row["id"],)
                    ).fetchone()
                    kind = "rebaseline" if previous else "baseline"
                repo.insert(
                    "movements",
                    {
                        "bin_id": bin_row["id"],
                        "product_id": assignment["product_id"],
                        "assignment_id": assignment["id"],
                        "kind": kind,
                        "previous_quantity": current.stability.accepted
                        if result.delta is not None
                        else None,
                        "quantity": state.accepted,
                        "delta": result.delta,
                        "source": device["source"],
                        "occurred_at": message.measured_at,
                        "reason": assignment["reason"],
                    },
                )
                condition = stock_condition(state.accepted, assignment["minimum"])
                incident(
                    repo,
                    type="stock",
                    bin_id=bin_row["id"],
                    device_id=device["id"],
                    active=condition in ("low", "out"),
                    severity="critical" if condition == "out" else "warning",
                    message=condition,
                )
        conn.execute("""UPDATE worker_status SET last_ingest_at=%s WHERE id='mqtt'""", (now,))
        return "accepted" if result.advances else "late"


def sweep(database, now=None):
    now = now or datetime.now(UTC)
    with database.transaction() as conn:
        workspaces = conn.execute("SELECT id FROM workspaces ORDER BY id").fetchall()
    for workspace in workspaces:
        with database.transaction() as conn:
            repo = Repository(conn, workspace["id"], now)
            repo.lock()
            for device in repo.rows("devices"):
                assigned = conn.execute(
                    """SELECT bin_id FROM assignments WHERE workspace_id=%s
                    AND device_id=%s AND closed_at IS NULL""",
                    (repo.workspace, device["id"]),
                ).fetchone()
                if not assigned:
                    continue
                # A never-seen registered device is unknown, not a fabricated lost contact.
                incident(
                    repo,
                    type="offline",
                    bin_id=assigned["bin_id"],
                    device_id=device["id"],
                    active=connectivity(device, now) == "offline",
                    message="No recent telemetry",
                )
