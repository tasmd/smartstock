"""Pure ordered-sample transition. SQL handles unique identity and atomic persistence."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from .measurement import StabilityState, WeighingConfig, advance_stability, estimate_quantity
from .telemetry import Telemetry


@dataclass(frozen=True)
class Current:
    stability: StabilityState = StabilityState()
    boot_id: str | None = None
    sequence: int | None = None
    ordered_at: datetime | None = None


@dataclass(frozen=True)
class Transition:
    current: Current
    quality: str
    sample_quantity: int | None
    net_weight_g: Decimal | None
    advances: bool
    changed: bool = False
    kind: str | None = None
    delta: int | None = None


def transition(current: Current, message: Telemetry, config: WeighingConfig, *, retired_boot=False):
    same_boot = current.boot_id == message.boot_id
    if (
        retired_boot
        or (same_boot and current.sequence is not None and message.sequence <= current.sequence)
        or (current.ordered_at is not None and message.measured_at <= current.ordered_at)
    ):
        return Transition(current, "late", None, None, False)
    state = current.stability if same_boot else StabilityState(accepted=current.stability.accepted)
    estimate = estimate_quantity(
        config,
        basis=message.weight_basis,
        gross_weight_g=Decimal(str(message.gross_weight_g))
        if message.gross_weight_g is not None
        else None,
        net_weight_g=Decimal(str(message.net_weight_g))
        if message.net_weight_g is not None
        else None,
        status=message.status,
    )
    updated = advance_stability(state, estimate)
    changed = updated.accepted is not None and updated.accepted != state.accepted
    quality = estimate.quality
    if quality == "valid" and updated.consecutive < 2:
        quality = "unstable"
    kind = None
    delta = None
    if changed:
        if state.accepted is None:
            kind = "baseline"
        else:
            delta = updated.accepted - state.accepted
            kind = "stock_in" if delta > 0 else "stock_out"
    return Transition(
        Current(updated, message.boot_id, message.sequence, message.measured_at),
        quality,
        updated.accepted if quality == "valid" else None,
        estimate.net_weight_g,
        True,
        changed,
        kind,
        delta,
    )
