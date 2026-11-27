"""Existing agent compatibility API, secured before domain routes are added."""

import json
import secrets
import time
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field

from .api import install_api
from .config import Settings
from .db import Database


class Activation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    config: dict = Field(default_factory=dict)


def create_app(settings: Settings | None = None, database=None) -> FastAPI:
    settings = settings if settings is not None else Settings.from_env()
    app = FastAPI(title="SmartStock Agent", version="0.1.0")
    database = database if database is not None else Database(settings.database_url)
    install_api(app, settings, database)
    started_at = time.monotonic()
    # Compatibility only: not a persistent workspace store or an auth database.
    app.state.tenant_configs = {}
    bearer = HTTPBearer(auto_error=False)

    def require_admin(
        credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    ) -> None:
        if settings.admin_token is None:
            raise HTTPException(
                503, "Legacy administration is disabled; configure server credentials"
            )
        if credentials is None or not secrets.compare_digest(
            credentials.credentials.encode("utf-8"), settings.admin_token.encode("utf-8")
        ):
            raise HTTPException(
                401, "Invalid administrator credentials", headers={"WWW-Authenticate": "Bearer"}
            )

    @app.get("/health")
    def health():
        return {
            "status": "ok",
            "data": {"uptime_seconds": int(time.monotonic() - started_at)},
            "error": None,
        }

    @app.get("/ready", status_code=503)
    def ready():
        # Liveness is implemented; durable service readiness is not yet available.
        return JSONResponse(
            status_code=503,
            content={
                "status": "unavailable",
                "data": {"database": "not_implemented", "ingestion": "not_implemented"},
                "error": "Persistent stock services are not configured",
            },
        )

    @app.post("/tenant/activate", dependencies=[Depends(require_admin)])
    def activate(
        body: Activation,
        x_tenant_id: Annotated[
            str,
            Header(
                alias="X-Tenant-Id",
                min_length=1,
                max_length=64,
                pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_-]*$",
            ),
        ],
    ):
        if len(json.dumps(body.config, ensure_ascii=True).encode("utf-8")) > 16_384:
            raise HTTPException(422, "Configuration exceeds 16 KiB")
        # Admin may select a tenant; this header grants no ordinary user access.
        # The administrative token is never copied into tenant state or responses.
        app.state.tenant_configs[x_tenant_id] = {
            "config": body.config,
            "derniere_mesure": None,
        }
        return {"status": "ok", "data": {"activated": True}, "error": None}

    return app


app = create_app()
