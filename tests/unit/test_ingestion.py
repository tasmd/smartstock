"""Domain and service tests with transactional in-memory doubles, never a database substitute."""

import copy
import json
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import Mock

import psycopg
import pytest

from backend.app import ingestion
from backend.app.domain.ingest import Current, transition
from backend.app.domain.measurement import WeighingConfig
from backend.app.domain.telemetry import AssignmentIdentity, parse_telemetry
from backend.app.worker import Worker
from simulator.producer import sample

NOW = datetime(2026, 11, 27, tzinfo=UTC)
CONFIG = WeighingConfig(Decimal(20), Decimal(100), Decimal(5000), True, 5)
IDENTITY = AssignmentIdentity("w1", "sensor1", 1, 2)


def packet(seq, quantity=20, **kwargs):
    return sample(
        workspace="w1",
        device="sensor1",
        boot=kwargs.pop("boot", "boot1"),
        sequence=seq,
        quantity=quantity,
        tare=100,
        unit_mass=20,
        assignment_revision=2,
        calibration_revision=1,
        now=kwargs.pop("now", NOW + timedelta(seconds=seq)),
        **kwargs,
    )


def wire(seq, quantity=20, **kwargs):
    topic, payload = packet(seq, quantity, **kwargs)
    return parse_telemetry(topic, payload.encode(), IDENTITY, received_at=NOW + timedelta(days=1))


def test_stable_baseline_signed_movements_and_no_duplicate_changes():
    first = transition(Current(), wire(1), CONFIG)
    assert first.quality == "unstable" and first.current.stability.accepted is None
    baseline = transition(first.current, wire(2), CONFIG)
    assert baseline.kind == "baseline" and baseline.delta is None
    assert baseline.current.stability.accepted == 20
    for sequence in range(3, 8):
        unchanged = transition(baseline.current, wire(sequence), CONFIG)
        assert not unchanged.changed and unchanged.kind is None
        baseline = unchanged
    pending = transition(baseline.current, wire(8, 15), CONFIG)
    assert pending.current.stability.accepted == 20 and pending.sample_quantity is None
    out = transition(pending.current, wire(9, 15), CONFIG)
    assert out.kind == "stock_out" and out.delta == -5
    pending = transition(out.current, wire(10, 23), CONFIG)
    inward = transition(pending.current, wire(11, 23), CONFIG)
    assert inward.kind == "stock_in" and inward.delta == 8


@pytest.mark.parametrize("status", ["overload", "sensor_error"])
def test_invalid_reading_preserves_stock_and_interrupts_pending(status):
    one = transition(Current(), wire(1), CONFIG)
    two = transition(one.current, wire(2), CONFIG)
    pending = transition(two.current, wire(3, 0), CONFIG)
    invalid = transition(pending.current, wire(4, 0, status=status), CONFIG)
    assert invalid.current.stability.accepted == 20
    assert invalid.current.stability.consecutive == 0
    assert invalid.sample_quantity is None
    assert not transition(invalid.current, wire(5, 0), CONFIG).changed


@pytest.mark.parametrize(
    "seq,boot,at,retired",
    [
        (2, "boot1", NOW + timedelta(seconds=3), False),
        (1, "boot1", NOW + timedelta(seconds=4), False),
        (3, "boot1", NOW + timedelta(seconds=1), False),
        (10, "retired", NOW + timedelta(seconds=20), True),
    ],
)
def test_late_or_retired_samples_never_rewind_stock(seq, boot, at, retired):
    one = transition(Current(), wire(1), CONFIG)
    two = transition(one.current, wire(2), CONFIG)
    late = transition(two.current, wire(seq, 0, boot=boot, now=at), CONFIG, retired_boot=retired)
    assert late.current == two.current
    assert late.quality == "late" and not late.advances and not late.changed


def test_new_boot_resets_pending_but_retains_last_stock():
    one = transition(Current(), wire(1), CONFIG)
    two = transition(one.current, wire(2), CONFIG)
    pending = transition(two.current, wire(3, 0), CONFIG)
    new = transition(
        pending.current, wire(0, 0, boot="boot2", now=NOW + timedelta(seconds=4)), CONFIG
    )
    assert new.current.stability.accepted == 20 and new.current.stability.consecutive == 1
    next_sample = wire(1, 0, boot="boot2", now=NOW + timedelta(seconds=5))
    assert transition(new.current, next_sample, CONFIG).delta == -20


@pytest.mark.parametrize("legacy", [False, True])
def test_producer_roundtrips_both_supported_wire_formats(legacy):
    topic, payload = packet(1, 5, legacy=legacy)
    parsed = parse_telemetry(
        topic, payload.encode(), IDENTITY, received_at=NOW + timedelta(seconds=2)
    )
    assert parsed.net_weight_g == 100 and parsed.gross_weight_g == 200
    assert parsed.assignment_revision == 2 and parsed.sequence == 1


class Result:
    def __init__(self, value):
        self.value = value

    def fetchone(self):
        return self.value


class MemoryTransaction:
    """Control-flow double only; it does not execute SQL or emulate PostgreSQL locks."""

    def __init__(self):
        self.data = {
            "devices": [
                {
                    "id": "d1",
                    "workspace_id": "w1",
                    "external_id": "sensor1",
                    "source": "simulator",
                    "calibration_status": "verified",
                    "calibration_revision": 1,
                }
            ],
            "assignments": [
                {
                    "id": "a1",
                    "device_id": "d1",
                    "bin_id": "b1",
                    "product_id": "p1",
                    "workspace_id": "w1",
                    "unit_mass_g": 20,
                    "tare_g": 100,
                    "minimum": 5,
                    "reason": "Initial assignment",
                    "revision": 2,
                    "calibration_revision": 1,
                }
            ],
            "bins": [
                {
                    "id": "b1",
                    "capacity_g": 5000,
                    "quantity": None,
                    "candidate": None,
                    "consecutive": 0,
                    "current_boot": None,
                    "last_sequence": None,
                    "last_order_at": None,
                }
            ],
            "measurements": [],
            "movements": [],
            "alerts": [],
            "boots": [],
        }
        self.fail_movement = False
        self.commits = 0

    @contextmanager
    def transaction(self):
        previous = copy.deepcopy(self.data)
        try:
            yield self
        except Exception:
            self.data = previous
            raise
        else:
            self.commits += 1

    def execute(self, statement, params=()):
        normalized = " ".join(str(statement).split())
        if "FROM devices WHERE" in normalized:
            return Result(self.data["devices"][0] if params == ("w1", "sensor1") else None)
        if "FROM assignments WHERE" in normalized:
            return Result(self.data["assignments"][0])
        if "FROM measurements WHERE" in normalized:
            return Result(
                next(
                    (
                        m
                        for m in self.data["measurements"]
                        if (m["device_id"], m["boot_id"], m["sequence"]) == params
                    ),
                    None,
                )
            )
        if "SELECT * FROM device_boots" in normalized:
            return Result(next((b for b in self.data["boots"] if b["boot_id"] == params[1]), None))
        if "UPDATE device_boots SET retired=true" in normalized:
            for boot in self.data["boots"]:
                boot["retired"] = True
        if "INSERT INTO device_boots" in normalized:
            self.data["boots"].append({"boot_id": params[1], "retired": False})
        if "FROM movements WHERE" in normalized:
            return Result(next(iter(self.data["movements"]), None))
        if "FROM alerts WHERE" in normalized:
            return Result(
                next(
                    (
                        a
                        for a in self.data["alerts"]
                        if a["type"] == params[2] and a.get("state", "active") == "active"
                    ),
                    None,
                )
            )
        return Result(None)


class MemoryRepository:
    def __init__(self, conn, workspace, now):
        self.conn, self.workspace, self.now = conn, workspace, now

    def lock(self):
        pass

    def raw(self, table, id):
        return next(row for row in self.conn.data[table] if row["id"] == id)

    def update(self, table, id, values):
        self.raw(table, id).update(values)

    def insert(self, table, values):
        if table == "movements" and self.conn.fail_movement:
            raise psycopg.OperationalError("injected failure")
        self.conn.data[table].append({"id": str(len(self.conn.data[table]) + 1), **values})


def ingest_packet(db, seq, quantity=20, **kwargs):
    topic, payload = packet(seq, quantity, **kwargs)
    return ingestion.ingest(db, topic, payload.encode(), now=NOW + timedelta(seconds=seq + 1))


def test_ingest_duplicate_alert_escalation_ack_and_recovery(monkeypatch):
    monkeypatch.setattr(ingestion, "Repository", MemoryRepository)
    db = MemoryTransaction()
    ingest_packet(db, 1, 5)
    ingest_packet(db, 2, 5)
    assert ingest_packet(db, 2, 5) == "duplicate"
    assert len(db.data["measurements"]) == 2 and len(db.data["movements"]) == 1
    alert = db.data["alerts"][0]
    assert alert["type"] == "stock" and alert["severity"] == "warning"
    alert["acknowledged_by"] = "operator"
    ingest_packet(db, 3, 0)
    ingest_packet(db, 4, 0)
    assert len(db.data["alerts"]) == 1
    assert alert["severity"] == "critical" and alert["acknowledged_by"] == "operator"
    assert db.data["movements"][-1]["delta"] == -5
    ingest_packet(db, 5, 20)
    ingest_packet(db, 6, 20)
    assert alert["state"] == "resolved"
    assert db.data["bins"][0]["quantity"] == 20


def test_ingest_rolls_back_all_effects_if_ledger_write_fails(monkeypatch):
    monkeypatch.setattr(ingestion, "Repository", MemoryRepository)
    db = MemoryTransaction()
    ingest_packet(db, 1)
    before = copy.deepcopy(db.data)
    db.fail_movement = True
    with pytest.raises(psycopg.OperationalError):
        ingest_packet(db, 2)
    assert db.data == before
    db.fail_movement = False
    assert ingest_packet(db, 2) == "accepted"
    assert len(db.data["movements"]) == 1


def test_ingest_rejects_foreign_revision_before_mutation(monkeypatch):
    monkeypatch.setattr(ingestion, "Repository", MemoryRepository)
    db = MemoryTransaction()
    topic, payload = packet(1)
    data = json.loads(payload)
    data["assignment_revision"] = 1
    before = copy.deepcopy(db.data)
    with pytest.raises(ValueError):
        ingestion.ingest(db, topic, json.dumps(data).encode(), now=NOW)
    assert db.data == before


@pytest.mark.parametrize("outcome", ["accepted", "duplicate", "late", ValueError("invalid")])
def test_worker_acks_processed_or_rejected_messages(monkeypatch, outcome):
    client = Mock()
    client.ack.return_value = 0
    events = []

    def process(*args, **kwargs):
        events.append("process_finished")
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    monkeypatch.setattr("backend.app.worker.ingest", process)
    client.ack.side_effect = lambda *args: events.append("ack") or 0
    worker = Worker(object(), client)
    worker.on_message(
        client, None, SimpleNamespace(qos=1, topic="topic", payload=b"{}", retain=False, mid=42)
    )
    assert events == ["process_finished", "ack"]
    assert not worker.retry


def test_worker_never_acks_database_failure(monkeypatch):
    client = Mock()
    monkeypatch.setattr(
        "backend.app.worker.ingest", Mock(side_effect=psycopg.OperationalError("offline"))
    )
    worker = Worker(object(), client)
    worker.on_message(
        client, None, SimpleNamespace(qos=1, topic="topic", payload=b"{}", retain=False, mid=42)
    )
    client.ack.assert_not_called()
    client.disconnect.assert_called_once()
    assert worker.retry


def test_worker_readiness_requires_both_subscriptions_granted_at_qos_one():
    client = Mock()
    worker = Worker(object(), client)
    worker.on_subscribe(client, None, 1, [SimpleNamespace(value=1), SimpleNamespace(value=0)], None)
    assert not worker.connected and worker.retry
    worker.retry = False
    worker.on_subscribe(client, None, 1, [SimpleNamespace(value=1), SimpleNamespace(value=1)], None)
    assert worker.connected and not worker.retry
