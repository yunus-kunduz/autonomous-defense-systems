from __future__ import annotations

import math

import pytest
from attitude_integrity.adapters import default_channel_ids
from attitude_integrity.core.attitude import (
    euler_from_quaternion,
    quaternion_angle_rad,
    quaternion_from_euler,
    solve_attitude,
    wrap_angle_rad,
)
from attitude_integrity.core.clock_math import age_seconds, require_finite
from attitude_integrity.core.integrity import AttitudeIntegrityMonitor
from attitude_integrity.core.measurement import (
    AttitudeMeasurementGate,
    AttitudeObservation,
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
rolls = st.floats(
    min_value=-math.pi,
    max_value=math.pi,
    allow_nan=False,
    allow_infinity=False,
)
pitches = st.floats(
    min_value=-math.pi / 2.0,
    max_value=math.pi / 2.0,
    allow_nan=False,
    allow_infinity=False,
)
yaws = st.floats(
    min_value=-math.pi,
    max_value=math.pi,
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
@given(finite)
def test_wrap_angle_is_half_open_interval_and_periodic(value: float) -> None:
    wrapped = wrap_angle_rad(value)
    assert -math.pi <= wrapped < math.pi
    assert wrap_angle_rad(value + 2.0 * math.pi) == pytest.approx(wrapped, abs=1e-9)
    assert math.sin(wrapped) == pytest.approx(math.sin(value), abs=1e-9)
    assert math.cos(wrapped) == pytest.approx(math.cos(value), abs=1e-9)


@settings(max_examples=100, deadline=None)
@given(rolls, pitches, yaws)
def test_euler_quaternion_round_trip_is_geodesically_equivalent(
    roll: float, pitch: float, yaw: float
) -> None:
    quaternion = quaternion_from_euler(roll, pitch, yaw)
    norm = math.sqrt(quaternion.x**2 + quaternion.y**2 + quaternion.z**2 + quaternion.w**2)
    assert norm == pytest.approx(1.0)
    recovered = quaternion_from_euler(*euler_from_quaternion(quaternion))
    assert quaternion_angle_rad(quaternion, recovered) == pytest.approx(0.0, abs=1e-6)


@settings(max_examples=100, deadline=None)
@given(
    rolls,
    pitches,
    yaws,
    st.floats(min_value=1.0e-3, max_value=2.0, allow_nan=False),
)
def test_solve_attitude_returns_consensus_and_bounded_metrics(
    roll: float,
    pitch: float,
    yaw: float,
    uncertainty: float,
) -> None:
    observations = [
        AttitudeObservation(channel, 0.0, roll, pitch, yaw, uncertainty)
        for channel in default_channel_ids()
    ]
    solution = solve_attitude(observations)
    truth = quaternion_from_euler(roll, pitch, yaw)
    assert quaternion_angle_rad(solution.quaternion, truth) == pytest.approx(0.0, abs=1e-6)
    assert math.isfinite(solution.attitude_std_rad)
    assert solution.attitude_std_rad == pytest.approx(uncertainty / 2.0)
    assert math.isfinite(solution.residual_rms_rad)
    assert solution.residual_rms_rad >= 0.0
    assert solution.inlier_count == 4
    assert solution.total_count == 4


@settings(max_examples=100, deadline=None)
@given(
    st.floats(min_value=0.0, max_value=0.74, allow_nan=False),
    st.floats(min_value=0.0, max_value=0.5, allow_nan=False),
    st.floats(min_value=1.0e-4, max_value=0.5, allow_nan=False),
    st.floats(min_value=0.25, max_value=1.0, allow_nan=False),
    rolls,
    pitches,
    yaws,
)
def test_gate_accepts_observations_within_all_limits(
    age_s: float,
    future_s: float,
    uncertainty_rad: float,
    quality: float,
    roll: float,
    pitch: float,
    yaw: float,
) -> None:
    gate = AttitudeMeasurementGate(
        default_channel_ids(),
        MeasurementConfig(
            stale_after_s=0.75,
            future_tolerance_s=0.5,
            max_uncertainty_rad=0.5,
            min_quality=0.25,
        ),
    )
    now = 100.0
    observation = AttitudeObservation(
        "IMU1",
        now + future_s - age_s,
        roll,
        pitch,
        yaw,
        uncertainty_rad,
        quality,
    )
    result = gate.filter([observation], now)
    assert result.accepted == (observation,)
    assert result.rejected == ()


@settings(max_examples=60, deadline=None)
@given(
    st.integers(min_value=1, max_value=8),
    st.floats(min_value=-3.0, max_value=3.0, allow_nan=False),
    st.floats(min_value=-1.5, max_value=1.5, allow_nan=False),
    st.floats(min_value=-3.0, max_value=3.0, allow_nan=False),
)
def test_monitor_reinitializes_cleanly_after_reset(
    cycles: int,
    roll: float,
    pitch: float,
    yaw: float,
) -> None:
    monitor = AttitudeIntegrityMonitor(default_channel_ids())
    for _ in range(cycles):
        observations = [
            AttitudeObservation(channel, 0.0, roll, pitch, yaw, 0.02)
            for channel in default_channel_ids()
        ]
        update = monitor.process(observations, 0.0)
        assert update.snapshot.initialized is True
        assert update.snapshot.mode.value == "MONITORING"
        assert update.snapshot.roll_rad == pytest.approx(roll)
        assert update.snapshot.pitch_rad == pytest.approx(pitch)
        assert update.snapshot.yaw_rad == pytest.approx(yaw)
        monitor.reset()
        assert monitor.initialized is False
        assert monitor.latched_untrusted is False
