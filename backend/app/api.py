"""Cookie-authenticated v1 routes. Every data operation uses a scoped transaction."""

import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from psycopg import DatabaseError, IntegrityError
from starlette.exceptions import HTTPException as StarletteHTTPException

from contracts import models as m

from .repository import MODELS, Problem, Repository
from .security import digest, password_hash, verify_password

COOKIE = "smartstock_session"
DUMMY_PASSWORD = password_hash(secrets.token_urlsafe(32))
SAFE = {"GET", "HEAD", "OPTIONS"}
FILTERS = {
    "products": {"status"},
    "locations": set(),
    "bins": {"status", "location_id"},
    "devices": {"status"},
    "movements": {"bin_id", "product_id", "from", "to"},
    "measurements": {"bin_id", "device_id", "from", "to"},
    "alerts": {"bin_id", "device_id", "from", "to", "state"},
}


def parse_query(table, pairs, now):
    allowed = FILTERS[table] | {"page", "page_size", "search"}
    values = {}
    for key, value in pairs:
        if key not in allowed or key in values:
            raise Problem(422, "invalid_query", "Unknown or repeated query parameter")
        values[key] = value
    try:
        for key, default, maximum in (("page", 1, 1000000), ("page_size", 20, 100)):
            text = str(values.get(key, default))
            if not text.isascii() or not text.isdecimal() or not 1 <= int(text) <= maximum:
                raise ValueError()
            values[key] = int(text)
        if len(values.get("search", "")) > 160:
            raise ValueError()
        enums = {
            "products": ("status", "active", {"active", "archived", "all"}),
            "bins": ("status", "all", {"normal", "low", "out", "unknown", "all"}),
            "devices": (
                "status",
                "all",
                {"online", "stale", "offline", "fault", "never_seen", "all"},
            ),
            "alerts": ("state", "all", {"active", "resolved", "all"}),
        }
        if table in enums:
            key, default, options = enums[table]
            values.setdefault(key, default)
            if values[key] not in options:
                raise ValueError()
        if "from" in FILTERS[table]:
            for key, default in (("from", now - timedelta(hours=24)), ("to", now)):
                date = (
                    datetime.fromisoformat(values[key].replace("Z", "+00:00"))
                    if key in values
                    else default
                )
                if date.tzinfo is None or date.utcoffset() is None:
                    raise ValueError()
                values[key] = date.astimezone(UTC)
            if not timedelta(0) < values["to"] - values["from"] <= timedelta(days=31):
                raise ValueError()
        for key in ("bin_id", "product_id", "device_id", "location_id"):
            if key in values and (not values[key] or len(values[key]) > 64):
                raise ValueError()
    except (ValueError, OverflowError):
        raise Problem(422, "invalid_query", "Invalid filter, page or date range") from None
    return values


def revision(value):
    if value is None or len(value) > 12 or not value.startswith('"') or not value.endswith('"'):
        raise Problem(422, "invalid_revision", "If-Match must contain a quoted positive revision")
    number = value[1:-1]
    if not number.isascii() or not number.isdecimal() or not 1 <= int(number) <= 2147483647:
        raise Problem(422, "invalid_revision", "Invalid revision")
    return int(number)


def require_origin(request, settings):
    if request.headers.get("origin") != settings.allowed_origin:
        raise Problem(403, "origin", "Request origin is not allowed")


@dataclass
class Context:
    repo: Repository
    user: m.User
    csrf_token: str


def install_api(app, settings, database):
    router = APIRouter(prefix="/api/v1")

    @app.middleware("http")
    async def request_id(request, call_next):
        request.state.request_id = secrets.token_hex(12)
        response = await call_next(request)
        response.headers["X-Request-Id"] = request.state.request_id
        if request.url.path.startswith("/api/v1"):
            response.headers["Cache-Control"] = "no-store"
        return response

    def error(request, status, code, message, fields=None):
        return JSONResponse(
            status_code=status,
            content={
                "error": {
                    "code": code,
                    "message": message,
                    "field_errors": fields or {},
                    "request_id": getattr(request.state, "request_id", "unavailable"),
                }
            },
            headers={"Retry-After": "60"} if status == 429 else None,
        )

    def is_noyau_path(path: str) -> bool:
        return (
            path in ("/health", "/ready", "/config-schema")
            or path.startswith("/tenant/")
        )

    @app.exception_handler(Problem)
    async def problem(request, exc):
        return error(request, exc.status, exc.code, exc.message, exc.fields)

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request, exc):
        if request.url.path.startswith("/api/v1"):
            return error(request, exc.status_code, "http_error", "Request could not be handled")
        if is_noyau_path(request.url.path):
            return JSONResponse(
                status_code=exc.status_code,
                content={"status": "error", "data": None, "error": str(exc.detail)},
                headers=exc.headers,
            )
        return JSONResponse(
            status_code=exc.status_code, content={"detail": exc.detail}, headers=exc.headers
        )

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        if is_noyau_path(request.url.path):
            return JSONResponse(
                status_code=422,
                content={
                    "status": "error",
                    "data": None,
                    "error": "Validation error: check headers or request payload",
                },
            )
        if not request.url.path.startswith("/api/v1"):
            return JSONResponse(
                status_code=422,
                content={
                    "detail": [
                        {"loc": list(e["loc"]), "msg": e["msg"], "type": e["type"]}
                        for e in exc.errors()
                    ]
                },
            )
        fields = {str(e["loc"][-1]): "Invalid value" for e in exc.errors()}
        return error(request, 422, "validation", "Check the submitted values", fields)

    @app.exception_handler(IntegrityError)
    async def conflict(request, exc):
        return error(request, 409, "conflict", "A duplicate or conflicting reference exists")

    @app.exception_handler(DatabaseError)
    async def unavailable(request, exc):
        return error(request, 503, "unavailable", "Persistent storage is unavailable")

    def context(request: Request):
        token = request.cookies.get(COOKIE, "")
        if not 32 <= len(token) <= 128:
            raise Problem(401, "unauthenticated", "Sign in to continue")
        with database.transaction(snapshot=request.method in SAFE) as conn:
            row = conn.execute(
                """SELECT u.*,s.csrf_token FROM sessions s JOIN users u ON u.id=s.user_id
                WHERE s.token_hash=%s AND s.expires_at>now() AND NOT u.disabled""",
                (digest(token),),
            ).fetchone()
            if not row:
                raise Problem(401, "unauthenticated", "Session expired; sign in again")
            user = m.User.model_validate({key: row[key] for key in m.User.model_fields})
            repo = Repository(conn, user.workspace_id)
            if request.query_params and request.url.path.removeprefix("/api/v1/") not in MODELS:
                raise Problem(
                    422, "invalid_query", "This endpoint does not accept query parameters"
                )
            if request.method not in SAFE:
                require_origin(request, settings)
                csrf = request.headers.get("x-csrf-token", "")
                if not secrets.compare_digest(csrf.encode(), row["csrf_token"].encode()):
                    raise Problem(403, "csrf", "Refresh your session before submitting")
                repo.lock()
            yield Context(repo, user, row["csrf_token"])

    def admin(ctx: Annotated[Context, Depends(context, scope="function")]):
        if ctx.user.role != "admin":
            raise Problem(403, "forbidden", "Administrator permission is required")
        return ctx

    def operator(ctx: Annotated[Context, Depends(context, scope="function")]):
        if ctx.user.role not in ("operator", "admin"):
            raise Problem(403, "forbidden", "Operator permission is required")
        return ctx

    @router.post("/auth/login", response_model=m.Session)
    def login(body: m.Login, request: Request, response: Response):
        require_origin(request, settings)
        email = body.email.strip().casefold()
        # DB-persisted windows shared across API workers. Commit attempts even on failure.
        keys = [
            (digest("ip:" + (request.client.host if request.client else "unknown")), 60, 30),
            (digest("email:" + email), 900, 10),
        ]
        blocked = False
        with database.transaction() as conn:
            for key, seconds, maximum in sorted(keys):
                result = conn.execute(
                    """INSERT INTO login_limits(key,attempts,reset_at)
                    VALUES (%s,1,now()+(%s * interval '1 second')) ON CONFLICT(key) DO UPDATE
                    SET attempts=CASE WHEN login_limits.reset_at<=now() THEN 1
                        ELSE login_limits.attempts+1 END,
                    reset_at=CASE WHEN login_limits.reset_at<=now() THEN EXCLUDED.reset_at
                        ELSE login_limits.reset_at END
                    RETURNING attempts""",
                    (key, seconds),
                ).fetchone()
                blocked |= result["attempts"] > maximum
        if blocked:
            raise Problem(429, "rate_limit", "Too many sign-in attempts; try again later")
        with database.transaction() as conn:
            row = conn.execute("SELECT * FROM users WHERE lower(email)=%s", (email,)).fetchone()
            valid = verify_password(body.password, row["password_hash"] if row else DUMMY_PASSWORD)
            if not valid or not row or row["disabled"]:
                raise Problem(401, "invalid_credentials", "Email or password is incorrect")
            token, csrf = secrets.token_urlsafe(48), secrets.token_urlsafe(32)
            conn.execute("DELETE FROM sessions WHERE expires_at<=now()")
            conn.execute(
                """INSERT INTO sessions(token_hash,user_id,csrf_token,expires_at)
                VALUES (%s,%s,%s,%s)""",
                (
                    digest(token),
                    row["id"],
                    csrf,
                    datetime.now(UTC) + timedelta(hours=settings.session_hours),
                ),
            )
            old = request.cookies.get(COOKIE)
            if old:
                conn.execute("DELETE FROM sessions WHERE token_hash=%s", (digest(old),))
            response.set_cookie(
                COOKIE,
                token,
                httponly=True,
                secure=settings.secure_cookie,
                samesite="lax",
                max_age=settings.session_hours * 3600,
                path="/",
            )
            return m.Session(
                user=m.User.model_validate({key: row[key] for key in m.User.model_fields}),
                csrf_token=csrf,
            )

    @router.get("/me", response_model=m.Session)
    def me(ctx: Annotated[Context, Depends(context, scope="function")]):
        return m.Session(user=ctx.user, csrf_token=ctx.csrf_token)

    @router.post("/auth/logout", status_code=204)
    def logout(request: Request, ctx: Annotated[Context, Depends(context, scope="function")]):
        ctx.repo.conn.execute(
            "DELETE FROM sessions WHERE token_hash=%s", (digest(request.cookies[COOKIE]),)
        )
        response = Response(status_code=204)
        response.delete_cookie(
            COOKIE, path="/", secure=settings.secure_cookie, httponly=True, samesite="lax"
        )
        return response

    def list_endpoint(table):
        def endpoint(request: Request, ctx: Annotated[Context, Depends(context, scope="function")]):
            return ctx.repo.page(
                table, parse_query(table, request.query_params.multi_items(), ctx.repo.now)
            )

        return endpoint

    def detail_endpoint(table):
        def endpoint(id: str, ctx: Annotated[Context, Depends(context, scope="function")]):
            return ctx.repo.get(table, id)

        return endpoint

    def create_endpoint(table, model):
        def endpoint(body, ctx: Annotated[Context, Depends(admin)]):
            return ctx.repo.create(table, body)

        endpoint.__annotations__["body"] = model
        return endpoint

    writes = {
        "products": m.ProductWrite,
        "locations": m.LocationWrite,
        "bins": m.BinWrite,
        "devices": m.DeviceWrite,
    }
    for table, model in MODELS.items():
        router.add_api_route(
            f"/{table}",
            list_endpoint(table),
            methods=["GET"],
            response_model=m.Page[model],
            name=f"list_{table}",
        )
        if table in writes:
            router.add_api_route(
                f"/{table}/{{id}}",
                detail_endpoint(table),
                methods=["GET"],
                response_model=model,
                name=f"get_{table}",
            )
            router.add_api_route(
                f"/{table}",
                create_endpoint(table, writes[table]),
                methods=["POST"],
                status_code=201,
                response_model=model,
                name=f"create_{table}",
            )

    @router.patch("/products/{id}", response_model=m.Product)
    def product_update(
        id: str, body: m.ProductWrite, request: Request, ctx: Annotated[Context, Depends(admin)]
    ):
        return ctx.repo.change_product(id, body, revision(request.headers.get("if-match")))

    @router.post("/products/{id}/archive", response_model=m.Product)
    def product_archive(id: str, request: Request, ctx: Annotated[Context, Depends(admin)]):
        return ctx.repo.change_product(
            id, None, revision(request.headers.get("if-match")), archive=True
        )

    @router.post("/bins/{id}/assignment", response_model=m.Bin)
    def bin_assignment(id: str, body: m.AssignmentWrite, ctx: Annotated[Context, Depends(admin)]):
        return ctx.repo.assign(id, body)

    @router.post("/alerts/{id}/acknowledge", response_model=m.Alert)
    def acknowledge(id: str, ctx: Annotated[Context, Depends(operator)]):
        return ctx.repo.acknowledge(id, ctx.user.id)

    @router.get("/dashboard/overview", response_model=m.Overview)
    def overview(ctx: Annotated[Context, Depends(context, scope="function")]):
        return ctx.repo.overview()

    @router.get("/settings", response_model=m.Settings)
    def workspace_settings(ctx: Annotated[Context, Depends(context, scope="function")]):
        return ctx.repo.service_status()

    app.include_router(router)
