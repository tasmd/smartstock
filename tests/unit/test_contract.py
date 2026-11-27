import json
from pathlib import Path

from contracts.build_contract import contract

ROOT = Path(__file__).resolve().parents[2]


def test_proposed_contract_is_regenerated_without_drift():
    assert (
        json.loads((ROOT / "contracts/api-v1.openapi.json").read_text(encoding="utf-8")) == contract
    )


def test_contract_references_are_resolvable_and_operations_unique():
    ids = []

    def visit(value):
        if isinstance(value, dict):
            if "$ref" in value:
                current = contract
                for part in value["$ref"].split("/")[1:]:
                    current = current[part]
            for nested in value.values():
                visit(nested)
        elif isinstance(value, list):
            for nested in value:
                visit(nested)

    visit(contract)
    for item in contract["paths"].values():
        ids.extend(operation["operationId"] for operation in item.values())
    assert len(ids) == len(set(ids))


def test_inventory_contract_requires_sessions_and_mutation_permissions():
    for path, methods in contract["paths"].items():
        for verb, operation in methods.items():
            if path == "/api/v1/auth/login":
                continue
            assert operation["security"] == [{"sessionCookie": []}]
            if verb != "get":
                assert any(
                    p["name"] == "X-CSRF-Token" and p["required"] for p in operation["parameters"]
                )
                if path.endswith("/acknowledge"):
                    assert operation["x-minimum-role"] == "operator"
                elif not path.endswith("/logout"):
                    assert operation["x-minimum-role"] == "admin"


def test_frontend_preview_records_match_backend_wire_models():
    from contracts import models

    fixtures = json.loads(
        (ROOT / "frontend/src/lib/server/preview/fixtures.json").read_text(encoding="utf-8")
    )
    mapping = {
        "products": models.Product,
        "bins": models.Bin,
        "devices": models.Device,
        "locations": models.Location,
        "movements": models.Movement,
        "alerts": models.Alert,
        "measurements": models.Measurement,
    }
    for name, model in mapping.items():
        for record in fixtures[name]:
            model.model_validate(record)
    for bin in fixtures["bins"]:
        if bin["quantity"] is not None:
            assert abs(bin["quantity"] * bin["unit_mass_g"] - bin["net_weight_g"]) < 0.001
            assert abs(bin["net_weight_g"] + bin["tare_g"] - bin["gross_weight_g"]) < 0.001
