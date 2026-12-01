"""SmartStock agent API: Noyau contract endpoints and v1 workspace API."""

import json
import secrets
import time
from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException, Path
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from psycopg import Error as PostgreSQLError
from pydantic import BaseModel, ConfigDict, Field

from .api import install_api
from .config import Settings
from .db import Database
from .noyau import CONFIG_SCHEMA, provision_tenant, purge_tenant

TENANT_PATTERN = r"^[a-zA-Z0-9][a-zA-Z0-9_-]*$"


class Activation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    config: dict = Field(default_factory=dict)


def create_app(settings: Settings | None = None, database=None) -> FastAPI:
    settings = settings if settings is not None else Settings.from_env()
    app = FastAPI(title="SmartStock Agent", version="1.0.0")
    database = database if database is not None else Database(settings.database_url)
    install_api(app, settings, database)
    started_at = time.monotonic()
    # Runtime tenant state; PostgreSQL persists full workspaces when configured.
    app.state.tenant_configs = {}
    app.state.noyau_keys = {}
    bearer = HTTPBearer(auto_error=False)

    def authorize_tenant(
        credentials: HTTPAuthorizationCredentials | None,
        tenant_id: str | None = None,
        *,
        for_activation: bool = False,
        optional_if_unauthenticated: bool = False,
    ) -> str:
        if settings.admin_token is None and settings.noyau_url is None:
            raise HTTPException(
                503, "Agent administration is disabled; configure server credentials or Noyau URL"
            )
        if credentials is None or not credentials.credentials.strip():
            if optional_if_unauthenticated:
                return ""
            raise HTTPException(
                401, "Missing or invalid Bearer credentials", headers={"WWW-Authenticate": "Bearer"}
            )
        token = credentials.credentials.strip()
        if settings.admin_token is not None and secrets.compare_digest(
            token.encode("utf-8"), settings.admin_token.encode("utf-8")
        ):
            return token
        if settings.noyau_url is not None:
            if len(token) < 8 or any(c.isspace() for c in token):
                raise HTTPException(
                    401, "Invalid tenant API key", headers={"WWW-Authenticate": "Bearer"}
                )
            if for_activation:
                return token
            stored_key = app.state.noyau_keys.get(tenant_id) if tenant_id else None
            if stored_key is None and tenant_id and getattr(database, "url", None):
                with database.transaction() as conn:
                    row = conn.execute(
                        """SELECT api_key FROM noyau_subscriptions
                        WHERE workspace_id=%s AND active=true""",
                        (tenant_id,),
                    ).fetchone()
                    if row:
                        stored_key = row["api_key"]
            if stored_key is not None and secrets.compare_digest(
                token.encode("utf-8"), stored_key.encode("utf-8")
            ):
                return token
            if stored_key is None and optional_if_unauthenticated:
                return token
        raise HTTPException(
            401,
            "Invalid administrator or tenant credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    @app.get("/health")
    def health():
        return {
            "status": "ok",
            "data": {"uptime_seconds": int(time.monotonic() - started_at)},
            "error": None,
        }

    @app.get("/ready")
    def ready():
        states = {"database": "unavailable", "ingestion": "unavailable"}
        try:
            with database.transaction() as conn:
                schema = conn.execute(
                    "SELECT version FROM schema_migrations ORDER BY version DESC LIMIT 1"
                ).fetchone()
                if schema and schema["version"] in (
                    "002_registry_constraints.sql",
                    "003_noyau_integration.sql",
                ):
                    states["database"] = "healthy"
                    worker = conn.execute("SELECT * FROM worker_status WHERE id='mqtt'").fetchone()
                    if (
                        worker
                        and worker["broker_connected"]
                        and (datetime.now(UTC) - worker["heartbeat_at"]).total_seconds() < 15
                    ):
                        states["ingestion"] = "healthy"
        except PostgreSQLError:
            pass
        healthy = all(value == "healthy" for value in states.values())
        return JSONResponse(
            status_code=200 if healthy else 503,
            content={
                "status": "ok" if healthy else "unavailable",
                "data": states,
                "error": None if healthy else "Persistent stock services are unavailable",
            },
        )

    @app.post("/tenant/activate")
    def activate(
        body: Activation,
        credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
        x_tenant_id: Annotated[
            str,
            Header(
                alias="X-Tenant-Id",
                min_length=1,
                max_length=64,
                pattern=TENANT_PATTERN,
            ),
        ],
    ):
        token = authorize_tenant(credentials, x_tenant_id, for_activation=True)
        if len(json.dumps(body.config, ensure_ascii=True).encode("utf-8")) > 16_384:
            raise HTTPException(422, "Configuration exceeds 16 KiB")
        # Keep tenant_configs credential-free; webhook bearer keys stay isolated.
        app.state.tenant_configs[x_tenant_id] = {
            "config": body.config,
            "derniere_mesure": None,
        }
        if settings.noyau_url is not None:
            app.state.noyau_keys[x_tenant_id] = token
        if getattr(database, "url", None):
            with database.transaction() as conn:
                provision_tenant(conn, x_tenant_id, token, body.config)
        return {"status": "ok", "data": {"activated": True}, "error": None}

    @app.post("/tenant/deactivate")
    def deactivate(
        credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
        x_tenant_id: Annotated[
            str,
            Header(
                alias="X-Tenant-Id",
                min_length=1,
                max_length=64,
                pattern=TENANT_PATTERN,
            ),
        ],
    ):
        authorize_tenant(credentials, x_tenant_id)
        app.state.tenant_configs.pop(x_tenant_id, None)
        app.state.noyau_keys.pop(x_tenant_id, None)
        if getattr(database, "url", None):
            with database.transaction() as conn:
                purge_tenant(conn, x_tenant_id)
        return {
            "status": "ok",
            "data": {"deactivated": True, "data_purged": True},
            "error": None,
        }

    @app.get("/tenant/{tenant_id}/status")
    def tenant_status(
        credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
        tenant_id: Annotated[
            str,
            Path(min_length=1, max_length=64, pattern=TENANT_PATTERN),
        ],
        x_tenant_id: Annotated[
            str | None,
            Header(alias="X-Tenant-Id"),
        ] = None,
    ):
        if x_tenant_id is not None and x_tenant_id != tenant_id:
            raise HTTPException(422, "X-Tenant-Id header must match path tenant_id")
        authorize_tenant(credentials, tenant_id, optional_if_unauthenticated=True)
        active = tenant_id in app.state.tenant_configs
        if not active and getattr(database, "url", None):
            with database.transaction() as conn:
                row = conn.execute(
                    "SELECT active FROM noyau_subscriptions WHERE workspace_id=%s",
                    (tenant_id,),
                ).fetchone()
                active = bool(row and row["active"])
        return {
            "status": "ok",
            "data": {"state": "running" if active else "inactive"},
            "error": None,
        }

    @app.get("/config-schema")
    def config_schema():
        return {"status": "ok", "data": CONFIG_SCHEMA, "error": None}

    default_openapi = app.openapi

    def openapi():
        from copy import deepcopy

        from contracts.build_contract import contract

        schema = default_openapi()
        for path, methods in contract["paths"].items():
            for verb, proposed in methods.items():
                actual = schema["paths"][path][verb]
                for key in ("parameters", "security", "x-minimum-role"):
                    if key in proposed:
                        actual[key] = deepcopy(proposed[key])
                for code, response in proposed["responses"].items():
                    if not code.startswith("2"):
                        actual["responses"][code] = deepcopy(response)
        schema["components"]["securitySchemes"] = deepcopy(
            contract["components"]["securitySchemes"]
        )
        schema["components"]["schemas"]["ApiError"] = deepcopy(
            contract["components"]["schemas"]["ApiError"]
        )
        schema["components"]["schemas"]["ApiErrorDetail"] = deepcopy(
            contract["components"]["schemas"]["ApiErrorDetail"]
        )
        return schema

    app.openapi = openapi

    return app


app = create_app()
