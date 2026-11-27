import pytest
from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.main import create_app

TOKEN = "local-test-credential-" + "a" * 32
HEADERS = {"Authorization": f"Bearer {TOKEN}", "X-Tenant-Id": "company_alpha"}


@pytest.fixture
def client():
    with TestClient(create_app(Settings(admin_token=TOKEN))) as client:
        yield client


def test_health_retains_original_envelope(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "data": {"uptime_seconds": 0},
        "error": None,
    }


def test_readiness_does_not_claim_unimplemented_persistence(client):
    response = client.get("/ready")
    assert response.status_code == 503
    assert response.json()["data"] == {
        "database": "not_implemented",
        "ingestion": "not_implemented",
    }


@pytest.mark.parametrize(
    "authorization", [None, "Basic abc", "Bearer arbitrary", "Bearer", "Bearer "]
)
def test_activation_rejects_unverified_credentials(client, authorization):
    headers = {"X-Tenant-Id": "company_alpha"}
    if authorization is not None:
        headers["Authorization"] = authorization
    response = client.post("/tenant/activate", json={"config": {}}, headers=headers)
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
    assert client.app.state.tenant_configs == {}


def test_admin_is_disabled_without_server_secret():
    with TestClient(create_app(Settings())) as client:
        response = client.post("/tenant/activate", json={}, headers=HEADERS)
        assert response.status_code == 503
        assert client.app.state.tenant_configs == {}


def test_valid_activation_preserves_contract_without_storing_credential(client):
    response = client.post("/tenant/activate", json={"config": {"label": "Lab"}}, headers=HEADERS)
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "data": {"activated": True}, "error": None}
    assert client.app.state.tenant_configs["company_alpha"] == {
        "config": {"label": "Lab"},
        "derniere_mesure": None,
    }
    assert TOKEN not in str(client.app.state.tenant_configs)
    assert TOKEN not in response.text


@pytest.mark.parametrize(
    "body", [{"config": None}, {"config": []}, {"config": "bad"}, {"extra": 1}]
)
def test_invalid_config_cannot_mutate_state(client, body):
    assert client.post("/tenant/activate", json=body, headers=HEADERS).status_code == 422
    assert client.app.state.tenant_configs == {}


@pytest.mark.parametrize("tenant", [None, "", "../other", "a/b", "a" * 65])
def test_tenant_identifiers_are_bounded(client, tenant):
    headers = dict(HEADERS)
    if tenant is None:
        del headers["X-Tenant-Id"]
    else:
        headers["X-Tenant-Id"] = tenant
    assert client.post("/tenant/activate", json={}, headers=headers).status_code == 422
    assert client.app.state.tenant_configs == {}


def test_large_config_is_rejected(client):
    response = client.post(
        "/tenant/activate", json={"config": {"large": "x" * 16_384}}, headers=HEADERS
    )
    assert response.status_code == 422
    assert client.app.state.tenant_configs == {}


def test_app_instances_do_not_share_tenant_state(client):
    client.post("/tenant/activate", json={}, headers=HEADERS)
    with TestClient(create_app(Settings(admin_token=TOKEN))) as other:
        assert other.app.state.tenant_configs == {}


@pytest.mark.parametrize("token", ["short", " " * 40, "a" * 257, "a" * 35 + "\n", "é" * 40])
def test_invalid_server_secret_is_rejected_without_echoing_it(token):
    with pytest.raises(ValueError) as error:
        Settings(admin_token=token)
    assert token not in str(error.value)


def test_settings_load_server_environment_and_hide_secret(monkeypatch):
    monkeypatch.setenv("SMARTSTOCK_ADMIN_TOKEN", TOKEN)
    settings = Settings.from_env()
    assert settings.admin_token == TOKEN
    assert TOKEN not in repr(settings)
