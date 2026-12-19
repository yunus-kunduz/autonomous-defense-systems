from __future__ import annotations

import math

import pytest
from acoustic_bearing.adapters import default_microphone_array
from acoustic_bearing.core.clock_math import age_seconds, require_finite
from acoustic_bearing.core.geometry import (
    angular_difference_deg,
    predict_tdoa_s,
    solve_bearing,
)
from acoustic_bearing.core.integrity import AcousticBearingMonitor
from acoustic_bearing.core.measurement import (
    MeasurementConfig,
    TdoaMeasurementGate,
    TdoaObservation,
)
from hypothesis import given, settings
from hypothesis import strategies as st

finite = st.floats(
    min_value=-1.0e4,
    max_value=1.0e4,
    allow_nan=False,
    allow_infinity=False,
)
bearing_degrees = st.floats(
    min_value=-720.0,
    max_value=720.0,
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
@given(bearing_degrees, bearing_degrees)
def test_angular_difference_is_bounded(first: float, second: float) -> None:
    delta = angular_difference_deg(first, second)
    assert 0.0 <= delta <= 180.0


@settings(max_examples=100, deadline=None)
@given(
    bearing_degrees,
    st.floats(min_value=20.0e-6, max_value=0.0005, allow_nan=False),
)
def test_solve_bearing_returns_normalized_bounded_direction(
    bearing_deg: float, uncertainty_s: float
) -> None:
    array = default_microphone_array()
    by_id = {mic.node_id: mic for mic in array}
    reference = by_id["MIC0"]
    angle = math.radians(bearing_deg)
    unit_east = math.sin(angle)
    unit_north = math.cos(angle)
    observations = [
        TdoaObservation(
            mic.node_id,
            "MIC0",
            0.0,
            predict_tdoa_s(reference, mic, unit_east, unit_north, 343.0),
            uncertainty_s,
        )
        for mic in array
        if mic.node_id != "MIC0"
    ]
    solution = solve_bearing(observations, array, "MIC0")
    assert 0.0 <= solution.bearing_deg < 360.0
    assert math.isfinite(solution.bearing_std_deg)
    assert solution.bearing_std_deg >= 0.0
    assert math.isfinite(solution.residual_rms_s)
    assert solution.residual_rms_s >= 0.0
    assert solution.unit_east**2 + solution.unit_north**2 == pytest.approx(1.0)
    assert angular_difference_deg(solution.bearing_deg, bearing_deg) < 1.0e-6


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
    uncertainty_s: float,
    quality: float,
) -> None:
    gate = TdoaMeasurementGate(
        default_microphone_array(),
        "MIC0",
        MeasurementConfig(
            stale_after_s=0.75,
            future_tolerance_s=0.5,
            max_uncertainty_s=0.5,
            min_quality=0.25,
        ),
    )
    now = 100.0
    observation = TdoaObservation(
        "MIC1",
        "MIC0",
        now + future_s - age_s,
        0.0,
        uncertainty_s,
        quality,
    )
    result = gate.filter([observation], now)
    assert result.accepted == (observation,)
    assert result.rejected == ()


@settings(max_examples=60, deadline=None)
@given(st.integers(min_value=1, max_value=8), bearing_degrees)
def test_monitor_reinitializes_cleanly_after_reset(cycles: int, bearing_deg: float) -> None:
    monitor = AcousticBearingMonitor(default_microphone_array(), "MIC0")
    array = default_microphone_array()
    by_id = {mic.node_id: mic for mic in array}
    reference = by_id["MIC0"]
    for _ in range(cycles):
        angle = math.radians(bearing_deg)
        unit_east = math.sin(angle)
        unit_north = math.cos(angle)
        observations = [
            TdoaObservation(
                mic.node_id,
                "MIC0",
                0.0,
                predict_tdoa_s(reference, mic, unit_east, unit_north, 343.0),
                40.0e-6,
            )
            for mic in array
            if mic.node_id != "MIC0"
        ]
        update = monitor.process(observations, 0.0)
        assert update.snapshot.initialized is True
        assert update.snapshot.mode.value == "MONITORING"
        assert update.snapshot.bearing_deg is not None
        assert angular_difference_deg(update.snapshot.bearing_deg, bearing_deg) < 1.0e-6
        monitor.reset()
        assert monitor.initialized is False
        assert monitor.latched_untrusted is False
