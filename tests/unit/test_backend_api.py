"""HTTP handlers with a fake connection: no sockets, PostgreSQL or MQTT integration."""

from contextlib import contextmanager
from datetime import UTC, datetime

import psycopg
import pytest
from fastapi.testclient import TestClient

from backend.app.api import parse_query, revision
from backend.app.config import Settings
from backend.app.main import create_app
from backend.app.repository import Problem
from backend.app.security import password_hash
from contracts.build_contract import contract

ORIGIN = "http://localhost:5173"
CSRF = "unit-csrf-token"
TOKEN = "unit-session-token-" + "a" * 40
NOW = datetime(2026, 11, 27, tzinfo=UTC)
HASH = password_hash("a long unit test password")


class Result:
    def __init__(self, value):
        self.value = value

    def fetchone(self):
        return self.value


class FakeDatabase:
    def __init__(self, role="admin"):
        self.user = {
            "id": "u1",
            "workspace_id": "w1",
            "name": "Unit user",
            "email": "unit@test.local",
            "role": role,
            "disabled": False,
            "password_hash": HASH,
            "csrf_token": CSRF,
        }
        self.statements = []
        self.commits = 0
        self.rollbacks = 0
        self.attempts = 1
        self.expired = False

    @contextmanager
    def transaction(self, **kwargs):
        try:
            yield self
        except Exception:
            self.rollbacks += 1
            raise
        else:
            self.commits += 1

    def execute(self, statement, params=()):
        text = statement.as_string() if hasattr(statement, "as_string") else str(statement)
        self.statements.append((text, params))
        if "FROM sessions s JOIN users" in text:
            return Result(None if self.expired else dict(self.user))
        if "FROM users WHERE lower(email)" in text:
            return Result(dict(self.user) if params[0] == self.user["email"] else None)
        if "INSERT INTO login_limits" in text:
            return Result({"attempts": self.attempts})
        if "FROM products" in text:
            return Result(None)
        return Result(None)


def client_for(db):
    return TestClient(create_app(Settings(allowed_origin=ORIGIN, secure_cookie=False), database=db))


def signed_in(client):
    client.cookies.set("smartstock_session", TOKEN)
    return {"Origin": ORIGIN, "X-CSRF-Token": CSRF}


def test_live_routes_cover_proposed_contract_and_responses():
    actual = create_app(Settings()).openapi()["paths"]
    for path, methods in contract["paths"].items():
        assert set(methods) <= set(actual[path]), path
        for verb, operation in methods.items():
            success = next(code for code in operation["responses"] if code.startswith("2"))
            assert success in actual[path][verb]["responses"]


def test_session_cookie_rotation_and_logout_are_server_owned():
    db = FakeDatabase()
    with client_for(db) as client:
        signed_in(client)
        response = client.post(
            "/api/v1/auth/login",
            headers={"Origin": ORIGIN},
            json={"email": "UNIT@test.local", "password": "a long unit test password"},
        )
        assert response.status_code == 200
        cookie = response.headers["set-cookie"]
        assert "HttpOnly" in cookie and "SameSite=lax" in cookie and "Path=/" in cookie
        assert "Domain=" not in cookie
        csrf = response.json()["csrf_token"]
        assert csrf != CSRF
        insert = next(params for sql, params in db.statements if "INSERT INTO sessions" in sql)
        assert len(insert[0]) == 64 and insert[0] not in cookie
        assert response.json()["user"]["workspace_id"] == "w1"
        assert HASH not in response.text
        assert any("DELETE FROM sessions WHERE token_hash" in sql for sql, _ in db.statements)
        # Fake session lookup still returns the original CSRF. This is a handler unit test.
        response = client.post(
            "/api/v1/auth/logout", headers={"Origin": ORIGIN, "X-CSRF-Token": CSRF}
        )
        assert response.status_code == 204 and not response.content
        assert "Max-Age=0" in response.headers["set-cookie"]


@pytest.mark.parametrize(
    "email,password", [("missing@test.local", "x"), ("unit@test.local", "wrong")]
)
def test_sign_in_errors_do_not_enumerate_accounts(email, password):
    db = FakeDatabase()
    with client_for(db) as client:
        result = client.post(
            "/api/v1/auth/login",
            headers={"Origin": ORIGIN},
            json={"email": email, "password": password},
        )
        assert result.status_code == 401
        assert result.json()["error"]["message"] == "Email or password is incorrect"
        assert db.commits == 1  # Failed password does not roll back rate-limit attempts.


def test_rate_limit_commits_before_returning_error():
    db = FakeDatabase()
    db.attempts = 100
    with client_for(db) as client:
        result = client.post(
            "/api/v1/auth/login",
            headers={"Origin": ORIGIN},
            json={"email": "unit@test.local", "password": "wrong"},
        )
        assert result.status_code == 429
        assert result.headers["retry-after"] == "60"
        assert db.commits == 1
        assert not any("FROM users WHERE lower" in sql for sql, _ in db.statements)


@pytest.mark.parametrize("origin", [None, "null", "http://evil.local", ORIGIN + "/"])
def test_login_requires_exact_origin_before_accessing_database(origin):
    db = FakeDatabase()
    with client_for(db) as client:
        response = client.post(
            "/api/v1/auth/login",
            headers={"Origin": origin} if origin else {},
            json={"email": "unit@test.local", "password": "password"},
        )
        assert response.status_code == 403
        assert not db.statements


@pytest.mark.parametrize("role", ["admin", "operator", "viewer"])
def test_me_uses_session_workspace_and_returns_no_password(role):
    db = FakeDatabase(role)
    with client_for(db) as client:
        signed_in(client)
        result = client.get("/api/v1/me", headers={"X-Tenant-Id": "attacker"})
        assert result.status_code == 200
        assert result.json()["user"]["workspace_id"] == "w1"
        assert "password" not in result.text and HASH not in result.text
        assert result.headers["cache-control"] == "no-store"
        assert result.headers["x-request-id"]


@pytest.mark.parametrize("role", ["viewer", "operator"])
def test_config_mutations_enforce_role(role):
    db = FakeDatabase(role)
    with client_for(db) as client:
        headers = signed_in(client)
        response = client.post(
            "/api/v1/locations", headers=headers, json={"code": "A", "name": "A"}
        )
        assert response.status_code == 403
        assert db.rollbacks == 1
        assert not any("INSERT INTO locations" in sql for sql, _ in db.statements)


@pytest.mark.parametrize(
    "headers", [{}, {"Origin": ORIGIN}, {"Origin": "http://evil.local", "X-CSRF-Token": CSRF}]
)
def test_unsafe_session_requests_require_csrf_and_origin(headers):
    db = FakeDatabase()
    with client_for(db) as client:
        signed_in(client)
        assert client.post("/api/v1/auth/logout", headers=headers).status_code == 403
        assert not any("DELETE FROM sessions" in sql for sql, _ in db.statements)


def test_missing_and_expired_session_return_structured_401():
    db = FakeDatabase()
    with client_for(db) as client:
        result = client.get("/api/v1/products")
        assert result.status_code == 401 and result.json()["error"]["code"] == "unauthenticated"
        assert not db.statements
        signed_in(client)
        db.expired = True
        assert client.get("/api/v1/me").status_code == 401


def test_missing_scoped_resource_and_unavailable_storage_are_safe():
    db = FakeDatabase()
    with client_for(db) as client:
        signed_in(client)
        result = client.get("/api/v1/products/other-workspace-product")
        assert result.status_code == 404
        statement, params = next((s, p) for s, p in db.statements if "products" in s)
        assert params == ("w1", "other-workspace-product")
        assert "workspace_id" in statement

    class Broken(FakeDatabase):
        def execute(self, *args):
            raise psycopg.OperationalError("private database password")

    with client_for(Broken()) as client:
        signed_in(client)
        result = client.get("/api/v1/me")
        assert result.status_code == 503
        assert "password" not in result.text


def test_commit_failure_is_reported_before_success_response_is_sent():
    class FailedCommit(FakeDatabase):
        @contextmanager
        def transaction(self, **kwargs):
            yield self
            raise psycopg.OperationalError("commit failed")

    with client_for(FailedCommit()) as client:
        signed_in(client)
        result = client.get("/api/v1/me")
        assert result.status_code == 503
        assert result.json()["error"]["code"] == "unavailable"


@pytest.mark.parametrize(
    "pairs",
    [
        [("oops", "x")],
        [("page", "0")],
        [("page_size", "101")],
        [("page", "1"), ("page", "2")],
        [("from", "2026-01-01")],
        [("from", "2026-01-01T00:00:00Z"), ("to", "2026-03-01T00:00:00Z")],
        [("from", "2027-01-01T00:00:00Z")],
        [("search", "x" * 161)],
        [("bin_id", "")],
    ],
)
def test_query_validation(pairs):
    with pytest.raises(Problem) as exc:
        parse_query("measurements", pairs, NOW)
    assert exc.value.status == 422


def test_query_dates_and_defaults():
    query = parse_query("measurements", [], NOW)
    assert query["page_size"] == 20
    assert (query["to"] - query["from"]).total_seconds() == 86400
    assert parse_query("products", [], NOW)["status"] == "active"
    assert parse_query("alerts", [], NOW)["state"] == "all"
    with pytest.raises(Problem):
        parse_query("devices", [("status", "current")], NOW)


@pytest.mark.parametrize(
    "value", [None, "1", 'W/"1"', '"0"', '"-1"', '"1.0"', '"1", "2"', '"2147483648"']
)
def test_revision_preconditions_are_strict(value):
    with pytest.raises(Problem):
        revision(value)
    assert revision('"1"') == 1


@pytest.mark.parametrize("mass", [True, "20", float("inf")])
def test_catalog_requires_finite_json_numbers_for_mass(mass):
    from pydantic import ValidationError

    from contracts.models import ProductWrite

    with pytest.raises(ValidationError):
        ProductWrite(sku="P", name="Product", unit_mass_g=mass, minimum=5)
