from __future__ import annotations

import math

import pytest
from altitude_integrity.adapters import default_channel_ids
from altitude_integrity.core.altitude import (
    altitude_difference_m,
    solve_altitude,
    vertical_rate_mps,
)
from altitude_integrity.core.clock_math import age_seconds, require_finite
from altitude_integrity.core.integrity import AltitudeIntegrityMonitor
from altitude_integrity.core.measurement import (
    AltitudeMeasurementGate,
    AltitudeObservation,
    MeasurementConfig,
)
from hypothesis import given, settings
from hypothesis import strategies as st

finite = st.floats(
    min_value=-1.0e4,
    max_value=1.0e4,
    allow_nan=False,
    allow_infinity=False,
)
altitudes = st.floats(
    min_value=-50.0,
    max_value=900.0,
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
@given(finite, finite)
def test_altitude_difference_is_antisymmetric(first: float, second: float) -> None:
    assert altitude_difference_m(first, second) == pytest.approx(
        -altitude_difference_m(second, first)
    )


@settings(max_examples=100, deadline=None)
@given(
    altitudes,
    altitudes,
    st.floats(min_value=1.0e-3, max_value=10.0, allow_nan=False),
)
def test_vertical_rate_is_finite_for_increasing_timestamps(
    first: float, second: float, elapsed: float
) -> None:
    rate = vertical_rate_mps(first, 0.0, second, elapsed)
    assert math.isfinite(rate)
    assert rate == pytest.approx((second - first) / elapsed)


@settings(max_examples=100, deadline=None)
@given(
    altitudes,
    st.floats(min_value=1.0e-3, max_value=5.0, allow_nan=False),
)
def test_solve_altitude_returns_consensus_and_bounded_metrics(
    altitude_m: float,
    uncertainty_m: float,
) -> None:
    observations = [
        AltitudeObservation(channel, 0.0, altitude_m, uncertainty_m)
        for channel in default_channel_ids()
    ]
    solution = solve_altitude(observations)
    assert solution.altitude_m == pytest.approx(altitude_m)
    assert math.isfinite(solution.altitude_std_m)
    assert solution.altitude_std_m >= 0.0
    assert math.isfinite(solution.residual_rms_m)
    assert solution.residual_rms_m >= 0.0
    assert solution.inlier_count == 4
    assert solution.total_count == 4


@settings(max_examples=100, deadline=None)
@given(
    st.floats(min_value=0.0, max_value=0.74, allow_nan=False),
    st.floats(min_value=0.0, max_value=0.5, allow_nan=False),
    st.floats(min_value=1.0e-4, max_value=0.5, allow_nan=False),
    st.floats(min_value=0.25, max_value=1.0, allow_nan=False),
    altitudes,
)
def test_gate_accepts_observations_within_all_limits(
    age_s: float,
    future_s: float,
    uncertainty_m: float,
    quality: float,
    altitude_m: float,
) -> None:
    gate = AltitudeMeasurementGate(
        default_channel_ids(),
        MeasurementConfig(
            stale_after_s=0.75,
            future_tolerance_s=0.5,
            max_uncertainty_m=0.5,
            min_quality=0.25,
        ),
    )
    now = 100.0
    observation = AltitudeObservation(
        "BAR1",
        now + future_s - age_s,
        altitude_m,
        uncertainty_m,
        quality,
    )
    result = gate.filter([observation], now)
    assert result.accepted == (observation,)
    assert result.rejected == ()


@settings(max_examples=60, deadline=None)
@given(st.integers(min_value=1, max_value=8), altitudes)
def test_monitor_reinitializes_cleanly_after_reset(cycles: int, altitude_m: float) -> None:
    monitor = AltitudeIntegrityMonitor(default_channel_ids())
    for _ in range(cycles):
        observations = [
            AltitudeObservation(channel, 0.0, altitude_m, 0.5) for channel in default_channel_ids()
        ]
        update = monitor.process(observations, 0.0)
        assert update.snapshot.initialized is True
        assert update.snapshot.mode.value == "MONITORING"
        assert update.snapshot.altitude_m is not None
        assert update.snapshot.altitude_m == pytest.approx(altitude_m)
        monitor.reset()
        assert monitor.initialized is False
        assert monitor.latched_untrusted is False
