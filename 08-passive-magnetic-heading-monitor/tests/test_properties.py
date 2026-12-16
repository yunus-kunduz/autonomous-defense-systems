from __future__ import annotations

import math

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from magnetic_heading.adapters import default_channel_ids
from magnetic_heading.core.clock_math import age_seconds, require_finite
from magnetic_heading.core.heading import (
    HeadingSolverConfig,
    angular_difference_deg,
    horizontal_field_vector,
    solve_heading,
)
from magnetic_heading.core.integrity import MagneticHeadingMonitor
from magnetic_heading.core.measurement import (
    MagneticMeasurementGate,
    MagneticObservation,
    MeasurementConfig,
)

finite = st.floats(
    min_value=-1.0e4,
    max_value=1.0e4,
    allow_nan=False,
    allow_infinity=False,
)
heading_degrees = st.floats(
    min_value=-720.0,
    max_value=720.0,
    allow_nan=False,
    allow_infinity=False,
)
declination_degrees = st.floats(
    min_value=-180.0,
    max_value=180.0,
    allow_nan=False,
    allow_infinity=False,
)


@settings(max_examples=100, deadline=None)
@given(finite)
def test_require_finite_round_trips_finite_floats(value: float) -> None:
    assert require_finite(value, "value") == value


@settings(max_examples=100, deadline=None)
@given(finite, finite)
def test_age_seconds_is_non_negative(now_s: float, then_s: float) -> None:
    assert age_seconds(now_s, then_s) >= 0.0


@settings(max_examples=100, deadline=None)
@given(heading_degrees, heading_degrees)
def test_angular_difference_is_bounded(first: float, second: float) -> None:
    delta = angular_difference_deg(first, second)
    assert 0.0 <= delta <= 180.0


@settings(max_examples=100, deadline=None)
@given(
    heading_degrees,
    declination_degrees,
    st.floats(min_value=5.1, max_value=80.0, allow_nan=False),
    st.floats(min_value=1.0e-3, max_value=0.5, allow_nan=False),
)
def test_solve_heading_returns_normalized_bounded_heading(
    heading_deg: float,
    declination_deg: float,
    field_strength_ut: float,
    uncertainty_ut: float,
) -> None:
    bx, by = horizontal_field_vector(heading_deg, declination_deg, field_strength_ut)
    observations = [
        MagneticObservation(channel, 0.0, bx, by, uncertainty_ut)
        for channel in default_channel_ids()
    ]
    solution = solve_heading(
        observations,
        HeadingSolverConfig(declination_deg=declination_deg),
    )
    assert 0.0 <= solution.heading_deg < 360.0
    assert math.isfinite(solution.heading_std_deg)
    assert solution.heading_std_deg >= 0.0
    assert math.isfinite(solution.residual_rms_ut)
    assert solution.residual_rms_ut >= 0.0
    assert solution.field_strength_ut == pytest.approx(field_strength_ut)
    assert solution.inlier_count == 4
    assert solution.total_count == 4
    assert angular_difference_deg(solution.heading_deg, heading_deg) < 1.0e-5


@settings(max_examples=100, deadline=None)
@given(
    st.floats(min_value=0.0, max_value=0.74, allow_nan=False),
    st.floats(min_value=0.0, max_value=0.5, allow_nan=False),
    st.floats(min_value=1.0e-4, max_value=0.5, allow_nan=False),
    st.floats(min_value=0.25, max_value=1.0, allow_nan=False),
)
def test_gate_accepts_observations_within_all_limits(
    age_s: float,
    future_s: float,
    uncertainty_ut: float,
    quality: float,
) -> None:
    gate = MagneticMeasurementGate(
        default_channel_ids(),
        MeasurementConfig(
            stale_after_s=0.75,
            future_tolerance_s=0.5,
            max_uncertainty_ut=0.5,
            min_quality=0.25,
        ),
    )
    now = 100.0
    observation = MagneticObservation(
        "MAG1",
        now + future_s - age_s,
        20.0,
        0.0,
        uncertainty_ut,
        quality,
    )
    result = gate.filter([observation], now)
    assert result.accepted == (observation,)
    assert result.rejected == ()


@settings(max_examples=60, deadline=None)
@given(st.integers(min_value=1, max_value=8), heading_degrees)
def test_monitor_reinitializes_cleanly_after_reset(cycles: int, heading_deg: float) -> None:
    monitor = MagneticHeadingMonitor(default_channel_ids())
    for _ in range(cycles):
        bx, by = horizontal_field_vector(heading_deg, 0.0, 20.0)
        observations = [
            MagneticObservation(channel, 0.0, bx, by, 0.2) for channel in default_channel_ids()
        ]
        update = monitor.process(observations, 0.0)
        assert update.snapshot.initialized is True
        assert update.snapshot.mode.value == "MONITORING"
        assert update.snapshot.heading_deg is not None
        assert angular_difference_deg(update.snapshot.heading_deg, heading_deg) < 1.0e-6
        monitor.reset()
        assert monitor.initialized is False
        assert monitor.latched_untrusted is False
