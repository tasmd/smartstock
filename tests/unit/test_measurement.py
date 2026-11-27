from dataclasses import replace
from decimal import Decimal

import pytest

from backend.app.domain.measurement import (
    StabilityState,
    WeighingConfig,
    advance_stability,
    estimate_quantity,
    stock_condition,
)

D = Decimal
CONFIG = WeighingConfig(D(50), D(100), D(5000), True, 3)


def test_tiny_unit_mass_cannot_overflow_persisted_stock():
    config = replace(CONFIG, unit_mass_g=D("1e-300"))
    result = estimate_quantity(config, basis="net", net_weight_g=D(100))
    assert result.quality == "overload" and result.quantity is None


@pytest.mark.parametrize("gross,quantity", [(600, 10), (250, 3), (100, 0), (350, 5)])
def test_prd_gross_examples(gross, quantity):
    result = estimate_quantity(CONFIG, basis="gross", gross_weight_g=D(gross))
    assert result.quality == "valid"
    assert result.quantity == quantity
    assert result.net_weight_g == D(gross - 100)


def test_net_basis_never_subtracts_tare_twice():
    result = estimate_quantity(CONFIG, basis="net", net_weight_g=D(150))
    assert result.quantity == 3
    assert result.net_weight_g == D(150)


def test_consistent_gross_and_net_accepted():
    result = estimate_quantity(CONFIG, basis="net", gross_weight_g=D(250), net_weight_g=D(150))
    assert result.quantity == 3


def test_disagreeing_gross_net_does_not_create_false_stock():
    result = estimate_quantity(CONFIG, basis="net", gross_weight_g=D(250), net_weight_g=D(250))
    assert result.quality == "inconsistent"
    assert result.quantity is None


@pytest.mark.parametrize(
    "net,quality,quantity",
    [
        (-2, "valid", 0),
        (-5, "valid", 0),
        (-6, "negative", None),
        (112.5, "valid", 2),
        (113, "unstable", None),
        (125, "unstable", None),
        (137.5, "valid", 3),
        (5000, "overload", None),
    ],
)
def test_noise_residual_and_capacity_boundaries(net, quality, quantity):
    result = estimate_quantity(CONFIG, basis="net", net_weight_g=D(str(net)))
    assert result.quality == quality
    assert result.quantity == quantity


@pytest.mark.parametrize("status", ["overload", "sensor_error"])
def test_hardware_fault_never_becomes_zero(status):
    result = estimate_quantity(CONFIG, basis="net", net_weight_g=D(-999), status=status)
    assert result.quality == status
    assert result.quantity is None


def test_missing_calibration_gates_stock():
    result = estimate_quantity(replace(CONFIG, calibrated=False), basis="net", net_weight_g=D(500))
    assert result.quality == "uncalibrated"
    assert result.quantity is None


@pytest.mark.parametrize("bad", [D("NaN"), D("Infinity"), D("-Infinity"), 150.0, True])
def test_nonfinite_or_nondecimal_input_rejected(bad):
    with pytest.raises(ValueError):
        estimate_quantity(CONFIG, basis="net", net_weight_g=bad)


@pytest.mark.parametrize(
    "change",
    [
        {"unit_mass_g": D(0)},
        {"unit_mass_g": D(-1)},
        {"tare_g": D(-1)},
        {"capacity_g": D(100)},
        {"capacity_g": D("Infinity")},
        {"minimum": -1},
        {"minimum": True},
        {"calibrated": "yes"},
        {"residual_ratio": D("0.5")},
        {"negative_ratio": D(-1)},
        {"consistency_tolerance_g": D(-1)},
    ],
)
def test_unsafe_configuration_is_rejected(change):
    with pytest.raises(ValueError):
        replace(CONFIG, **change)


@pytest.mark.parametrize(
    "quantity,expected",
    [(None, "unknown"), (10, "normal"), (3, "low"), (2, "low"), (0, "out"), (5, "normal")],
)
def test_threshold_equality_zero_and_recovery(quantity, expected):
    assert stock_condition(quantity, 3) == expected


def test_two_samples_required_and_fault_preserves_last_known_stock():
    state = StabilityState()
    for qty in [10, 3, 0, 5]:
        estimate = estimate_quantity(CONFIG, basis="net", net_weight_g=D(qty * 50))
        before = state.accepted
        state = advance_stability(state, estimate)
        assert state.accepted == before
        state = advance_stability(state, estimate)
        assert state.accepted == qty
    state = advance_stability(state, estimate_quantity(CONFIG, basis="net", status="sensor_error"))
    assert state.accepted == 5
    assert state.consecutive == 0


def test_noisy_reading_interrupts_stability_and_reconfiguration_starts_unknown():
    valid = estimate_quantity(CONFIG, basis="net", net_weight_g=D(500))
    state = advance_stability(StabilityState(), valid)
    state = advance_stability(state, estimate_quantity(CONFIG, basis="net", net_weight_g=D(125)))
    assert advance_stability(state, valid).accepted is None
    assert advance_stability(StabilityState(), valid).accepted is None
