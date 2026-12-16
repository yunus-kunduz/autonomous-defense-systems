from __future__ import annotations

import math

from hypothesis import given, settings
from hypothesis import strategies as st
from nav_integrity.core.filter import FilterConfig, NavigationFilter
from nav_integrity.core.geometry import Vector2, require_finite
from nav_integrity.core.measurement import (
    MeasurementConfig,
    MeasurementGate,
    NavigationSample,
    SensorKind,
    SensorSpec,
)

finite = st.floats(
    min_value=-1.0e4,
    max_value=1.0e4,
    allow_nan=False,
    allow_infinity=False,
)
positive_finite = st.floats(
    min_value=1.0e-3,
    max_value=1.0e3,
    allow_nan=False,
    allow_infinity=False,
)


@settings(max_examples=100, deadline=None)
@given(finite, finite)
def test_vector2_addition_commutes(north: float, east: float) -> None:
    left = Vector2(north, east)
    right = Vector2(east, north)
    assert left + right == right + left


@settings(max_examples=100, deadline=None)
@given(finite, finite, positive_finite, positive_finite, positive_finite)
def test_filter_covariance_stays_symmetric_and_non_negative(
    north: float,
    east: float,
    dt_s: float,
    position_sigma_m: float,
    velocity_sigma_mps: float,
) -> None:
    filter_ = NavigationFilter(FilterConfig(max_dt_s=2.0))
    filter_.initialize(Vector2(0.0, 0.0), 0.0, velocity=Vector2(1.0, -1.0))
    state = filter_.predict(min(dt_s, 2.0))
    state = filter_.update_position(Vector2(north, east), position_sigma_m)
    state = filter_.update_velocity(
        Vector2(velocity_sigma_mps, -velocity_sigma_mps), velocity_sigma_mps
    )

    covariance = state.covariance
    for row in range(4):
        for column in range(4):
            assert covariance[row][column] == covariance[column][row]
            assert math.isfinite(covariance[row][column])
        assert covariance[row][row] >= 0.0
    assert state.position_std_m >= 0.0
    assert state.velocity_std_mps >= 0.0


@settings(max_examples=100, deadline=None)
@given(
    st.floats(min_value=0.0, max_value=0.74, allow_nan=False),
    st.floats(min_value=0.0, max_value=0.5, allow_nan=False),
    positive_finite,
)
def test_gate_accepts_samples_within_all_limits(
    age_s: float, future_s: float, sigma: float
) -> None:
    gate = MeasurementGate(
        {
            "GNSS": SensorSpec("GNSS", SensorKind.GNSS_POSITION),
            "ODOM": SensorSpec("ODOM", SensorKind.ODOMETRY_VELOCITY),
        },
        MeasurementConfig(
            stale_after_s=0.75,
            future_tolerance_s=0.5,
            max_position_sigma_m=1.0e3,
            max_velocity_sigma_mps=1.0e3,
        ),
    )
    now = 100.0
    sample = NavigationSample(
        "GNSS",
        SensorKind.GNSS_POSITION,
        now + future_s - age_s,
        0.0,
        0.0,
        sigma,
        1.0,
    )
    result = gate.filter([sample], now)
    assert result.accepted == (sample,)
    assert result.rejected == ()


@settings(max_examples=100, deadline=None)
@given(finite)
def test_require_finite_round_trips_finite_floats(value: float) -> None:
    assert require_finite(value, "value") == value
