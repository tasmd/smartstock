"""Pure stock rules; persistence and transactional deduplication belong to ingestion."""

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

Quality = Literal[
    "valid", "uncalibrated", "sensor_error", "overload", "negative", "inconsistent", "unstable"
]


@dataclass(frozen=True)
class WeighingConfig:
    unit_mass_g: Decimal
    tare_g: Decimal
    capacity_g: Decimal
    calibrated: bool
    minimum: int
    residual_ratio: Decimal = Decimal("0.25")
    negative_ratio: Decimal = Decimal("0.1")
    consistency_tolerance_g: Decimal = Decimal("0.01")

    def __post_init__(self) -> None:
        values = (
            self.unit_mass_g,
            self.tare_g,
            self.capacity_g,
            self.residual_ratio,
            self.negative_ratio,
            self.consistency_tolerance_g,
        )
        if any(not isinstance(v, Decimal) or not v.is_finite() for v in values):
            raise ValueError("Configuration masses and tolerances must be finite Decimals")
        if self.unit_mass_g <= 0 or self.tare_g < 0 or self.capacity_g <= self.tare_g:
            raise ValueError("Invalid unit mass, tare or gross sensor capacity")
        if not 0 <= self.residual_ratio < Decimal("0.5"):
            raise ValueError("Residual ratio must be in [0, 0.5)")
        if not 0 <= self.negative_ratio < Decimal("0.5"):
            raise ValueError("Negative tolerance ratio must be in [0, 0.5)")
        if self.consistency_tolerance_g < 0:
            raise ValueError("Consistency tolerance must be nonnegative")
        if type(self.minimum) is not int or self.minimum < 0:
            raise ValueError("Minimum must be a nonnegative integer")
        if type(self.calibrated) is not bool:
            raise ValueError("Calibration status must be explicit")


@dataclass(frozen=True)
class Estimate:
    quality: Quality
    quantity: int | None = None
    net_weight_g: Decimal | None = None


def estimate_quantity(
    config: WeighingConfig,
    *,
    basis: Literal["gross", "net"],
    gross_weight_g: Decimal | None = None,
    net_weight_g: Decimal | None = None,
    status: Literal["ok", "overload", "sensor_error"] = "ok",
) -> Estimate:
    """Calculate a candidate only; never substitute zero for bad measurement data."""
    if basis not in ("gross", "net") or status not in ("ok", "overload", "sensor_error"):
        raise ValueError("Unknown measurement basis or status")
    for value in (gross_weight_g, net_weight_g):
        if value is not None and (not isinstance(value, Decimal) or not value.is_finite()):
            raise ValueError("Measurements must be finite Decimals")
    if status != "ok":
        return Estimate(status)
    if not config.calibrated:
        return Estimate("uncalibrated")
    if basis == "gross":
        if gross_weight_g is None:
            raise ValueError("Gross basis requires gross_weight_g")
        net = gross_weight_g - config.tare_g
    else:
        if net_weight_g is None:
            raise ValueError("Net basis requires net_weight_g")
        net = net_weight_g
    if gross_weight_g is not None and net_weight_g is not None:
        if abs(gross_weight_g - config.tare_g - net_weight_g) > config.consistency_tolerance_g:
            return Estimate("inconsistent")
    gross = gross_weight_g if gross_weight_g is not None else net + config.tare_g
    if gross > config.capacity_g:
        return Estimate("overload")
    if net < -config.unit_mass_g * config.negative_ratio:
        return Estimate("negative")
    net = max(Decimal(0), net)
    quantity = int((net / config.unit_mass_g).to_integral_value(rounding=ROUND_HALF_UP))
    if quantity > 2_147_483_647:
        # Reject an implausible/misconfigured count before it can overflow persisted integers.
        return Estimate("overload", net_weight_g=net)
    if abs(net - quantity * config.unit_mass_g) > config.unit_mass_g * config.residual_ratio:
        return Estimate("unstable", net_weight_g=net)
    return Estimate("valid", quantity=quantity, net_weight_g=net)


def stock_condition(
    quantity: int | None, minimum: int
) -> Literal["unknown", "normal", "low", "out"]:
    """Condition only: incident creation, escalation and acknowledgement are persisted later."""
    if type(minimum) is not int or minimum < 0:
        raise ValueError("Minimum must be a nonnegative integer")
    if quantity is None:
        return "unknown"
    if type(quantity) is not int or quantity < 0:
        raise ValueError("Quantity must be a nonnegative integer or unknown")
    if quantity == 0:
        return "out"
    return "low" if quantity <= minimum else "normal"


@dataclass(frozen=True)
class StabilityState:
    candidate: int | None = None
    consecutive: int = 0
    accepted: int | None = None


def advance_stability(state: StabilityState, estimate: Estimate) -> StabilityState:
    """Two distinct, ordered, validated samples establish or change a stable estimate.

    The caller MUST enforce unique identity, ordering and assignment revision first.
    Invalid/noisy readings interrupt consecutive samples and preserve last known stock.
    A new assignment/calibration MUST start with a fresh state (accepted=None).
    """
    if estimate.quality != "valid" or estimate.quantity is None:
        return StabilityState(accepted=state.accepted)
    consecutive = min(state.consecutive + 1, 2) if state.candidate == estimate.quantity else 1
    return StabilityState(
        candidate=estimate.quantity,
        consecutive=consecutive,
        accepted=estimate.quantity if consecutive == 2 else state.accepted,
    )
