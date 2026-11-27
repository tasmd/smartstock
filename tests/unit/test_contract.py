import json
from pathlib import Path

from contracts.build_contract import contract

ROOT = Path(__file__).resolve().parents[2]


def test_proposed_contract_is_regenerated_without_drift():
    assert json.loads((ROOT / "contracts/api-v1.openapi.json").read_text(encoding="utf-8")) == contract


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
                assert any(p["name"] == "X-CSRF-Token" and p["required"] for p in operation["parameters"])
                if path.endswith("/acknowledge"):
                    assert operation["x-minimum-role"] == "operator"
                elif not path.endswith("/logout"):
                    assert operation["x-minimum-role"] == "admin"
