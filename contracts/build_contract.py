"""Generate the versioned frontend contract, separate from full backend OpenAPI."""

import json
from pathlib import Path
from contracts import models as m

schemas = {}


def ref(model):
    schema = model.model_json_schema(ref_template="#/components/schemas/{model}")
    schemas.update(schema.pop("$defs", {}))
    name = model.__name__.replace("[", "_").replace("]", "")
    schemas[name] = schema
    return {"$ref": f"#/components/schemas/{name}"}


def response(model, description="Success"):
    return {"description": description, "content": {"application/json": {"schema": ref(model)}}}


paths = {}


def operation(
    path,
    verb,
    operation_id,
    output=None,
    body=None,
    public=False,
    paged=False,
    filters=(),
    role="viewer",
    status="200",
):
    op = {
        "operationId": operation_id,
        "tags": [path.split("/")[3]],
        "summary": operation_id,
        "security": [] if public else [{"sessionCookie": []}],
        "x-minimum-role": role,
        "responses": {status: response(output) if output else {"description": "No content"}},
    }
    for code in ["401", "403", "404", "409", "422", "429", "503"]:
        op["responses"][code] = response(m.ApiError, "Structured error")
    params = []
    if "{id}" in path:
        params.append({"in": "path", "name": "id", "required": True, "schema": {"type": "string"}})
    if paged:
        for name, default, maximum in [("page", 1, 1000000), ("page_size", 20, 100)]:
            params.append(
                {
                    "in": "query",
                    "name": name,
                    "schema": {
                        "type": "integer",
                        "minimum": 1,
                        "maximum": maximum,
                        "default": default,
                    },
                }
            )
    for name in filters:
        schema = {"type": "string"}
        if name in ("from", "to"):
            schema["format"] = "date-time"
        if name == "search":
            schema["maxLength"] = 160
        if name == "state":
            schema.update(enum=["active", "resolved", "all"], default="all")
        if name == "status":
            if path.endswith("/products"):
                schema.update(enum=["active", "archived", "all"], default="active")
            elif path.endswith("/devices"):
                schema["enum"] = ["online", "stale", "offline", "fault", "never_seen", "all"]
            else:
                schema["enum"] = ["normal", "low", "out", "unknown", "all"]
        params.append({"in": "query", "name": name, "schema": schema})
    if verb in ("post", "patch", "delete"):
        params.append(
            {
                "in": "header",
                "name": "X-CSRF-Token",
                "required": not public,
                "schema": {"type": "string"},
            }
        )
    if verb == "patch" or path.endswith("/archive"):
        params.append(
            {
                "in": "header",
                "name": "If-Match",
                "required": True,
                "schema": {"type": "string"},
                "description": 'Quoted current resource revision, e.g. "3"; reject stale with 409',
            }
        )
    if body:
        op["requestBody"] = {
            "required": True,
            "content": {"application/json": {"schema": ref(body)}},
        }
    if params:
        op["parameters"] = params
    paths.setdefault(path, {})[verb] = op


operation("/api/v1/auth/login", "post", "login", m.Session, m.Login, public=True)
operation("/api/v1/auth/logout", "post", "logout", status="204")
operation("/api/v1/me", "get", "getSession", m.Session)
operation("/api/v1/dashboard/overview", "get", "getOverview", m.Overview)
for name, model, write in [
    ("products", m.Product, m.ProductWrite),
    ("locations", m.Location, m.LocationWrite),
    ("bins", m.Bin, m.BinWrite),
    ("devices", m.Device, m.DeviceWrite),
]:
    operation(
        "/api/v1/" + name,
        "get",
        "list" + name.title(),
        m.Page[model],
        paged=True,
        filters={
            "products": ("search", "status"),
            "locations": ("search",),
            "bins": ("search", "status", "location_id"),
            "devices": ("search", "status"),
        }[name],
    )
    operation(
        "/api/v1/" + name, "post", "create" + name.title(), model, write, role="admin", status="201"
    )
    operation("/api/v1/" + name + "/{id}", "get", "get" + name.title(), model)
operation(
    "/api/v1/products/{id}", "patch", "updateProduct", m.Product, m.ProductWrite, role="admin"
)
operation("/api/v1/products/{id}/archive", "post", "archiveProduct", m.Product, role="admin")
operation(
    "/api/v1/bins/{id}/assignment",
    "post",
    "configureAssignment",
    m.Bin,
    m.AssignmentWrite,
    role="admin",
)
for name, model in [
    ("movements", m.Movement),
    ("measurements", m.Measurement),
    ("alerts", m.Alert),
]:
    operation(
        "/api/v1/" + name,
        "get",
        "list" + name.title(),
        m.Page[model],
        paged=True,
        filters={
            "movements": ("bin_id", "product_id", "from", "to", "search"),
            "measurements": ("bin_id", "device_id", "from", "to", "search"),
            "alerts": ("bin_id", "device_id", "from", "to", "state", "search"),
        }[name],
    )
operation("/api/v1/alerts/{id}/acknowledge", "post", "acknowledgeAlert", m.Alert, role="operator")
operation("/api/v1/settings", "get", "getSettings", m.Settings)

contract = {
    "openapi": "3.1.0",
    "info": {
        "title": "SmartStock frontend/backend API contract",
        "version": "1.0.0-draft.1",
        "description": "Versioned wire contract. Backend routes are authored; live service integration is unverified. See docs/openapi.json for the full registered API.",
    },
    "servers": [{"url": "/", "description": "Same-origin frontend proxy"}],
    "paths": paths,
    "components": {
        "schemas": schemas,
        "securitySchemes": {
            "sessionCookie": {"type": "apiKey", "in": "cookie", "name": "smartstock_session"}
        },
    },
}
if __name__ == "__main__":
    destination = Path(__file__).with_name("api-v1.openapi.json")
    destination.write_text(
        json.dumps(contract, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(destination)
