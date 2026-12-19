from __future__ import annotations

import math
from dataclasses import replace

import pytest
from attitude_integrity.adapters import (
    ScriptedAttitudeSource,
    SimulatedAttitudeEnvironment,
    default_channel_ids,
)
from attitude_integrity.core.measurement import AttitudeObservation


def test_default_channel_ids_are_deterministic() -> None:
    assert default_channel_ids() == ("IMU0", "IMU1", "IMU2", "IMU3")


def test_scripted_attitude_source_replays_scans_then_returns_empty() -> None:
    first = [AttitudeObservation("IMU0", 0.0, 0.1, -0.05, 0.2, 0.02)]
    second = [AttitudeObservation("IMU1", 1.0, 0.1, -0.05, 0.2, 0.02)]
    source = ScriptedAttitudeSource([first, second])
    result1 = source.scan(99.0)
    assert result1 == tuple(first)
    assert source.scan(100.0) == tuple(second)
    assert source.scan(101.0) == ()


def test_simulated_environment_validates_and_normalizes_inputs() -> None:
    environment = SimulatedAttitudeEnvironment(
        channels=(" I0 ", "I1", "I2"),
        initial_roll_rad=0,
        initial_pitch_rad=0,
        initial_yaw_rad=0,
        roll_rate_rad_s=0,
        pitch_rate_rad_s=0,
        yaw_rate_rad_s=0,
        noise_sigma_rad=0,
        observation_uncertainty_rad=0.5,
        seed=3,
        timestamp_offset_s=0,
        outage_channel_id="I1",
        outage_steps=(2, 1, 2),
        faulty_channel_id=None,
        step_fault_bias_rad=0,
    )
    assert environment.channels == ("I0", "I1", "I2")
    assert environment.initial_roll_rad == 0.0
    assert environment.initial_pitch_rad == 0.0
    assert environment.initial_yaw_rad == 0.0
    assert environment.roll_rate_rad_s == 0.0
    assert environment.pitch_rate_rad_s == 0.0
    assert environment.yaw_rate_rad_s == 0.0
    assert environment.noise_sigma_rad == 0.0
    assert environment.observation_uncertainty_rad == 0.5
    assert environment.timestamp_offset_s == 0.0
    assert environment.outage_steps == (1, 2)
    assert environment.step_fault_bias_rad == 0.0
    assert environment.step_fault_start_step is None
    assert environment.step_fault_duration_steps == 0


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"channels": ("IMU0", "IMU1")}, "at least 3"),
        ({"initial_roll_rad": math.nan}, "initial_roll_rad"),
        ({"initial_pitch_rad": math.inf}, "initial_pitch_rad"),
        ({"initial_yaw_rad": math.nan}, "initial_yaw_rad"),
        ({"initial_pitch_rad": 1.6}, "initial_pitch_rad must be within"),
        ({"initial_pitch_rad": -1.6}, "initial_pitch_rad must be within"),
        ({"roll_rate_rad_s": math.nan}, "roll_rate_rad_s"),
        ({"pitch_rate_rad_s": math.inf}, "pitch_rate_rad_s"),
        ({"yaw_rate_rad_s": math.nan}, "yaw_rate_rad_s"),
        ({"noise_sigma_rad": math.nan}, "noise_sigma_rad"),
        ({"noise_sigma_rad": -0.1}, "noise_sigma_rad"),
        ({"observation_uncertainty_rad": math.inf}, "observation_uncertainty_rad"),
        ({"observation_uncertainty_rad": 0.0}, "observation_uncertainty_rad"),
        ({"timestamp_offset_s": math.nan}, "timestamp_offset_s"),
        ({"step_fault_bias_rad": math.inf}, "step_fault_bias_rad"),
        ({"seed": True}, "seed must be an integer"),
        ({"seed": 1.0}, "seed must be an integer"),
        ({"outage_steps": [True]}, "outage steps"),
        ({"outage_steps": [1.0]}, "outage steps"),
        ({"outage_steps": [-1]}, "outage steps"),
        ({"outage_steps": [1]}, "outage_steps requires"),
        (
            {"outage_channel_id": "BAD", "outage_steps": [1]},
            "outage_channel_id must name",
        ),
        ({"outage_channel_id": "IMU2", "outage_steps": [-1]}, "outage steps"),
        ({"faulty_channel_id": "BAD"}, "faulty_channel_id must name"),
        ({"step_fault_start_step": True}, "step_fault_start_step"),
        ({"step_fault_start_step": 1.0}, "step_fault_start_step"),
        ({"step_fault_start_step": -1}, "step_fault_start_step"),
        ({"step_fault_duration_steps": True}, "step_fault_duration_steps"),
        ({"step_fault_duration_steps": -1}, "step_fault_duration_steps"),
        ({"step_fault_duration_steps": 1}, "requires a start step"),
        (
            {"step_fault_start_step": 1, "faulty_channel_id": None},
            "requires faulty_channel_id",
        ),
    ],
)
def test_simulated_environment_rejects_invalid_configuration(
    kwargs: dict[str, object], message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        SimulatedAttitudeEnvironment(**kwargs)  # type: ignore[arg-type]


def test_simulated_environment_true_attitude_and_errors() -> None:
    environment = SimulatedAttitudeEnvironment(
        initial_roll_rad=3.0,
        initial_pitch_rad=0.2,
        initial_yaw_rad=-3.0,
        roll_rate_rad_s=0.5,
        pitch_rate_rad_s=0.1,
        yaw_rate_rad_s=-0.5,
        seed=5,
    )
    roll, pitch, yaw = environment.true_attitude_rad(2.0)
    assert roll == pytest.approx(4.0 - 2.0 * math.pi)
    assert pitch == pytest.approx(0.4)
    assert yaw == pytest.approx(-4.0 + 2.0 * math.pi)
    with pytest.raises(ValueError, match="now_s"):
        environment.true_attitude_rad(math.nan)
    with pytest.raises(ValueError, match="now_s"):
        environment.scan(math.inf)

    overflowing = replace(environment, initial_roll_rad=1e308, roll_rate_rad_s=1e308)
    with pytest.raises(ValueError, match="true attitude must be finite"):
        overflowing.true_attitude_rad(1e308)

    pitching = replace(
        environment,
        initial_pitch_rad=0.2,
        pitch_rate_rad_s=1.0,
        initial_roll_rad=0.0,
        initial_yaw_rad=0.0,
        roll_rate_rad_s=0.0,
        yaw_rate_rad_s=0.0,
    )
    with pytest.raises(ValueError, match="true pitch"):
        pitching.true_attitude_rad(2.0)
    with pytest.raises(ValueError, match="true pitch"):
        pitching.scan(2.0)


def test_simulated_scan_without_noise_matches_truth_and_metadata() -> None:
    environment = SimulatedAttitudeEnvironment(
        channels=("A", "B", "C"),
        initial_roll_rad=0.1,
        initial_pitch_rad=-0.05,
        initial_yaw_rad=0.2,
        roll_rate_rad_s=0.02,
        pitch_rate_rad_s=0.01,
        yaw_rate_rad_s=0.03,
        noise_sigma_rad=0.0,
        observation_uncertainty_rad=0.02,
        seed=11,
        timestamp_offset_s=-0.5,
        faulty_channel_id=None,
    )
    scan = environment.scan(1.0)
    assert [sample.node_id for sample in scan] == ["A", "B", "C"]
    for index, sample in enumerate(scan):
        assert sample.timestamp_s == pytest.approx(0.5)
        assert sample.roll_rad == pytest.approx(0.12)
        assert sample.pitch_rad == pytest.approx(-0.04)
        assert sample.yaw_rad == pytest.approx(0.23)
        assert sample.uncertainty_rad == 0.02
        assert sample.quality == 0.99
    assert environment.scan(2.0) != scan
    assert environment.scan(2.0) == environment.scan(2.0)


def test_simulated_environment_outage_skips_channel_and_step() -> None:
    environment = SimulatedAttitudeEnvironment(
        channels=("IMU0", "IMU1", "IMU2"),
        noise_sigma_rad=0.0,
        outage_channel_id="IMU1",
        outage_steps=(1, 2),
        faulty_channel_id=None,
    )
    first = environment.scan(0.0)
    assert [sample.node_id for sample in first] == ["IMU0", "IMU1", "IMU2"]
    second = environment.scan(0.25)
    assert [sample.node_id for sample in second] == ["IMU0", "IMU2"]
    third = environment.scan(0.5)
    assert [sample.node_id for sample in third] == ["IMU0", "IMU2"]
    fourth = environment.scan(0.75)
    assert [sample.node_id for sample in fourth] == ["IMU0", "IMU1", "IMU2"]
    assert environment.scan(1.0)[1].timestamp_s == pytest.approx(1.0)


def test_simulated_environment_outage_channel_without_steps_keeps_all() -> None:
    environment = SimulatedAttitudeEnvironment(
        outage_channel_id="IMU2", outage_steps=(), faulty_channel_id=None
    )
    assert [sample.node_id for sample in environment.scan(0.0)] == list(default_channel_ids())


def test_simulated_environment_yaw_step_fault_window_and_duration_zero() -> None:
    environment = SimulatedAttitudeEnvironment(
        initial_roll_rad=0.0,
        initial_pitch_rad=0.0,
        initial_yaw_rad=0.0,
        roll_rate_rad_s=0.0,
        pitch_rate_rad_s=0.0,
        yaw_rate_rad_s=0.0,
        noise_sigma_rad=0.0,
        faulty_channel_id="IMU2",
        step_fault_start_step=1,
        step_fault_duration_steps=2,
        step_fault_bias_rad=0.5,
    )
    scans = [environment.scan(float(step)) for step in range(5)]
    assert scans[0][2].yaw_rad == pytest.approx(0.0)
    assert scans[1][2].yaw_rad == pytest.approx(0.5)
    assert scans[2][2].yaw_rad == pytest.approx(0.5)
    assert scans[3][2].yaw_rad == pytest.approx(0.0)
    assert all(scan[0].yaw_rad == pytest.approx(0.0) for scan in scans)
    assert all(scan[1].yaw_rad == pytest.approx(0.0) for scan in scans)
    assert all(scan[3].yaw_rad == pytest.approx(0.0) for scan in scans)

    zero_duration = SimulatedAttitudeEnvironment(
        initial_roll_rad=0.0,
        initial_pitch_rad=0.0,
        initial_yaw_rad=0.0,
        noise_sigma_rad=0.0,
        faulty_channel_id="IMU2",
        step_fault_start_step=0,
        step_fault_duration_steps=0,
        step_fault_bias_rad=0.5,
    )
    assert zero_duration.scan(0.0)[2].yaw_rad == pytest.approx(0.0)


def test_simulated_environment_noise_is_seed_deterministic() -> None:
    first = SimulatedAttitudeEnvironment(seed=7)
    second = SimulatedAttitudeEnvironment(seed=7)
    different = SimulatedAttitudeEnvironment(seed=8)
    first_scans = [first.scan(t) for t in (0.0, 0.25, 0.5, 0.75)]
    second_scans = [second.scan(t) for t in (0.0, 0.25, 0.5, 0.75)]
    assert first_scans == second_scans
    assert different.scan(0.0) != first_scans[0]


def test_simulated_environment_fault_bias_wraps_yaw() -> None:
    environment = SimulatedAttitudeEnvironment(
        initial_roll_rad=0.0,
        initial_pitch_rad=0.0,
        initial_yaw_rad=math.pi - 0.1,
        roll_rate_rad_s=0.0,
        pitch_rate_rad_s=0.0,
        yaw_rate_rad_s=0.0,
        noise_sigma_rad=0.0,
        faulty_channel_id="IMU2",
        step_fault_start_step=0,
        step_fault_duration_steps=1,
        step_fault_bias_rad=0.5,
    )
    scan = environment.scan(0.0)
    assert scan[2].yaw_rad == pytest.approx(-math.pi + 0.4)
    assert scan[0].yaw_rad == pytest.approx(math.pi - 0.1)
