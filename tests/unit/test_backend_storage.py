"""Repository/migration control flow and PostgreSQL SQL parsing without a server."""

import copy
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import Mock

import pytest
from pglast import parse_plpgsql, parse_sql

from backend.app.db import Database
from backend.app.repository import Problem, Repository, connectivity
from contracts.models import AssignmentWrite, ProductWrite
from scripts.mqtt_acl import acl

ROOT = Path(__file__).resolve().parents[2]
NOW = datetime(2026, 11, 27, tzinfo=UTC)


def test_postgresql_migrations_parse_with_postgresql_parser():
    for path in sorted((ROOT / "backend/migrations").glob("*.sql")):
        assert parse_sql(path.read_text(encoding="utf-8"))
    initial = (ROOT / "backend/migrations/001_initial.sql").read_text(encoding="utf-8")
    assert parse_plpgsql(
        initial[initial.index("CREATE FUNCTION") : initial.index("CREATE TRIGGER")]
    )


def test_migrator_applies_once_and_rejects_changed_history():
    class MigrationDB(Database):
        def __init__(self):
            self.applied = {}
            self.statements = []

        @contextmanager
        def transaction(self):
            before = copy.deepcopy(self.applied)
            try:
                yield self
            except Exception:
                self.applied = before
                raise

        def execute(self, sql, params=(), **kwargs):
            self.statements.append(sql)
            if "SELECT checksum" in sql:
                return Mock(fetchone=lambda: self.applied.get(params[0]))
            if "INSERT INTO schema_migrations" in sql:
                self.applied[params[0]] = {"checksum": params[1]}
            return Mock()

    db = MigrationDB()
    db.migrate()
    assert len(db.applied) == 3
    count = db.statements.count("SELECT pg_advisory_xact_lock(1937007475)")
    db.migrate()
    assert len(db.applied) == 3
    assert db.statements.count("SELECT pg_advisory_xact_lock(1937007475)") == count + 1
    assert sum("CREATE TABLE workspaces" in sql for sql in db.statements) == 1
    db.applied["001_initial.sql"]["checksum"] = "changed"
    with pytest.raises(ValueError, match="applied migration"):
        db.migrate()


@pytest.mark.parametrize(
    "age,status",
    [
        (None, "never_seen"),
        (0, "online"),
        (2.9, "online"),
        (3, "stale"),
        (9.9, "stale"),
        (10, "offline"),
    ],
)
def test_contact_age_boundaries(age, status):
    device = {
        "last_seen_at": NOW - timedelta(seconds=age) if age is not None else None,
        "expected_interval_s": 1,
    }
    assert connectivity(device, NOW) == status


def repo_for_assignment():
    conn = Mock()
    conn.execute.return_value.fetchone.return_value = None
    repo = Repository(conn, "workspace1", NOW)
    records = {
        "bins": {"id": "b", "revision": 1, "capacity_g": 5000},
        "products": {"id": "p", "archived_at": None, "unit_mass_g": 20},
        "devices": {"id": "d", "calibration_status": "verified", "calibration_revision": 1},
    }
    repo.raw = Mock(side_effect=lambda table, id: records[table])
    repo.insert, repo.update, repo.get = Mock(), Mock(), Mock(return_value="bin dto")
    body = AssignmentWrite(
        expected_revision=1,
        product_id="p",
        device_id="d",
        tare_g=100,
        minimum=5,
        reason="New product setup",
    )
    return repo, records, body


@pytest.mark.parametrize(
    "change,code", [({"revision": 2}, "stale_revision"), ({"capacity_g": 100}, "invalid_tare")]
)
def test_assignment_preconditions_make_no_partial_writes(change, code):
    repo, records, body = repo_for_assignment()
    records["bins"].update(change)
    with pytest.raises(Problem) as exc:
        repo.assign("b", body)
    assert exc.value.code == code
    repo.insert.assert_not_called()
    repo.update.assert_not_called()


def test_assignment_requires_actual_calibration_and_exclusive_binding():
    repo, records, body = repo_for_assignment()
    records["devices"]["calibration_status"] = "uncalibrated"
    with pytest.raises(Problem) as exc:
        repo.assign("b", body)
    assert exc.value.code == "uncalibrated"
    repo.insert.assert_not_called()
    records["devices"]["calibration_status"] = "verified"
    repo.conn.execute.return_value.fetchone.return_value = {"bin_id": "other"}
    with pytest.raises(Problem) as exc:
        repo.assign("b", body)
    assert exc.value.code == "device_assigned"
    repo.insert.assert_not_called()


def test_assignment_snapshots_configuration_and_clears_stock_without_movement():
    repo, records, body = repo_for_assignment()
    assert repo.assign("b", body) == "bin dto"
    table, snapshot = repo.insert.call_args.args
    assert table == "assignments"
    assert snapshot["unit_mass_g"] == 20 and snapshot["calibration_revision"] == 1
    assert snapshot["revision"] == 2 and snapshot["reason"] == body.reason
    table, id, cleared = repo.update.call_args.args
    assert table == "bins" and id == "b"
    assert cleared["quantity"] is None and cleared["candidate"] is None
    assert cleared["consecutive"] == 0 and cleared["measured_at"] is None
    assert all(call.args[0] != "movements" for call in repo.insert.call_args_list)


def test_product_revision_and_active_assignment_protect_history():
    conn = Mock()
    conn.execute.return_value.fetchone.return_value = {"id": "active assignment"}
    repo = Repository(conn, "workspace1", NOW)
    repo.raw = Mock(return_value={"revision": 4, "unit_mass_g": 20, "archived_at": None})
    repo.update = Mock()
    body = ProductWrite(sku="P", name="Product", unit_mass_g=25, minimum=5)
    for expected, archive, code in [
        (3, False, "stale_revision"),
        (4, True, "active_assignment"),
        (4, False, "active_assignment"),
    ]:
        with pytest.raises(Problem) as exc:
            repo.change_product("p", body, expected, archive=archive)
        assert exc.value.code == code
    repo.update.assert_not_called()


def test_acl_only_authorizes_each_device_topic_and_read_only_worker():
    text = acl("ingestor", [("team1", "device1", "device-login")])
    assert "topic read smartstock/v1/+/devices/+/telemetry" in text
    device_rules = text.split("user device-login")[1]
    assert "topic write smartstock/v1/team1/devices/device1/telemetry" in device_rules
    assert "+" not in device_rules and "#" not in device_rules and "topic read" not in device_rules
    for devices in [[("team/evil", "d", "u")], [("team", "d", "ingestor")]]:
        with pytest.raises(ValueError):
            acl("ingestor", devices)


def test_foreign_filter_ids_fail_before_querying_history():
    conn = Mock()
    repo = Repository(conn, "workspace1", NOW)
    repo.raw = Mock(side_effect=Problem(404, "not_found", "Resource was not found"))
    with pytest.raises(Problem) as exc:
        repo.page("measurements", {"bin_id": "foreign-bin"})
    assert exc.value.status == 404
    repo.raw.assert_called_once_with("bins", "foreign-bin")
    conn.execute.assert_not_called()
