"""Versioned wire validation; registry authorization and persistence are separate gates."""

import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Annotated, Literal, Self

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    FiniteFloat,
    StrictInt,
    StringConstraints,
    model_validator,
)

Identifier = Annotated[
    str, StringConstraints(strict=True, min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
]
Mass = Annotated[FiniteFloat, Field(strict=True, ge=-1_000_000_000, le=1_000_000_000)]
Revision = Annotated[StrictInt, Field(ge=1, le=2_147_483_647)]


class Telemetry(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    schema_version: Literal[1]
    tenant_id: Identifier
    device_id: Identifier
    boot_id: Identifier
    sequence: Annotated[StrictInt, Field(ge=0, le=9_223_372_036_854_775_807)]
    measured_at: AwareDatetime
    weight_basis: Literal["gross", "net"]
    gross_weight_g: Mass | None = None
    net_weight_g: Mass | None = None
    calibration_revision: Revision
    assignment_revision: Revision
    status: Literal["ok", "overload", "sensor_error"]

    @model_validator(mode="after")
    def require_basis_mass(self) -> Self:
        if self.status == "ok" and (
            (self.weight_basis == "gross" and self.gross_weight_g is None)
            or (self.weight_basis == "net" and self.net_weight_g is None)
        ):
            raise ValueError("Valid measurements require mass matching their explicit basis")
        return self


@dataclass(frozen=True)
class AssignmentIdentity:
    """Loaded from the authorized registry, never constructed from incoming telemetry."""

    tenant_id: str
    device_id: str
    calibration_revision: int
    assignment_revision: int


def _unique_keys(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON keys are not allowed")
        result[key] = value
    return result


def _reject_nonfinite(value: str) -> None:
    raise ValueError("Non-finite JSON numbers are not allowed")


def parse_telemetry(
    topic: str,
    payload: bytes,
    assignment: AssignmentIdentity,
    *,
    received_at: datetime,
    retained: bool = False,
) -> Telemetry:
    """Reject ambiguous/old identity before calculation; this does not authorize a device.

    The worker must already have matched topic credentials to an active registry entry.
    Retained telemetry cannot establish new stock. Historical/late ordering and unique
    identity are enforced by the future transactional ingest service, not this parser.
    """
    if received_at.tzinfo is None or received_at.utcoffset() is None:
        raise ValueError("Receive time must be timezone-aware")
    if retained:
        raise ValueError("Retained telemetry cannot advance stock")
    if len(payload) > 8192:
        raise ValueError("Telemetry payload exceeds 8 KiB")
    try:
        data = json.loads(
            payload.decode("utf-8"),
            object_pairs_hook=_unique_keys,
            parse_constant=_reject_nonfinite,
        )
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("Malformed telemetry JSON") from exc
    if not isinstance(data, dict):
        raise ValueError("Telemetry must be a JSON object")

    canonical = f"smartstock/v1/{assignment.tenant_id}/devices/{assignment.device_id}/telemetry"
    legacy = f"smartstock/{assignment.tenant_id}/shelves/{assignment.device_id}/weight"
    if topic == legacy:
        # Legacy weights are grams and already include an explicit net value.
        # Missing identity/revisions are rejected, never synthesized from timestamps.
        if data.get("unite") != "g":
            raise ValueError("Legacy telemetry must explicitly declare grams")
        data = {
            "schema_version": 1,
            "tenant_id": data.get("tenant_id"),
            "device_id": data.get("capteur_id"),
            "boot_id": data.get("boot_id"),
            "sequence": data.get("sequence"),
            "measured_at": data.get("timestamp"),
            "weight_basis": "net",
            "gross_weight_g": data.get("poids_brut"),
            "net_weight_g": data.get("poids_net"),
            "calibration_revision": data.get("calibration_revision"),
            "assignment_revision": data.get("assignment_revision"),
            "status": data.get("status"),
        }
    elif topic != canonical:
        raise ValueError("Telemetry topic does not match the registered assignment")

    # bool/float are otherwise equal to integer literal 1 in Python.
    if type(data.get("schema_version")) is not int or data["schema_version"] != 1:
        raise ValueError("Unsupported telemetry schema version")
    if not isinstance(data.get("measured_at"), str):
        raise ValueError("Measurement timestamp must be an ISO 8601 string with timezone")
    result = Telemetry.model_validate(data)
    if (result.tenant_id, result.device_id) != (assignment.tenant_id, assignment.device_id):
        raise ValueError("Topic/payload identity mismatch")
    if (result.calibration_revision, result.assignment_revision) != (
        assignment.calibration_revision,
        assignment.assignment_revision,
    ):
        raise ValueError("Telemetry references an inactive configuration revision")
    if result.measured_at > received_at + timedelta(seconds=30):
        raise ValueError("Device clock is more than 30 seconds in the future")
    return result
