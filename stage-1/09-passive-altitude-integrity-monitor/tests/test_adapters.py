from __future__ import annotations

import math

import pytest
from altitude_integrity.adapters import (
    ScriptedAltitudeSource,
    SimulatedAltitudeEnvironment,
    default_channel_ids,
)
from altitude_integrity.core.measurement import AltitudeObservation


def test_default_channel_ids_are_deterministic() -> None:
    assert default_channel_ids() == ("BAR0", "BAR1", "BAR2", "BAR3")


def test_scripted_altitude_source_replays_scans_then_returns_empty() -> None:
    first = [AltitudeObservation("BAR0", 0.0, 120.0, 0.5)]
    second = [AltitudeObservation("BAR1", 1.0, 121.0, 0.5)]
    source = ScriptedAltitudeSource([first, second])
    result1 = source.scan(99.0)
    assert result1 == tuple(first)
    assert source.scan(100.0) == tuple(second)
    assert source.scan(101.0) == ()


def test_simulated_environment_validates_and_normalizes_inputs() -> None:
    environment = SimulatedAltitudeEnvironment(
        channels=(" B0 ", "B1", "B2"),
        initial_altitude_m=10,
        vertical_rate_mps=0,
        noise_sigma_m=0,
        observation_uncertainty_m=0.5,
        seed=1,
        timestamp_offset_s=0,
        outage_channel_id="B0",
        outage_steps=(3, 1, 3),
        faulty_channel_id="B1",
        step_fault_start_step=2,
        step_fault_duration_steps=3,
        step_fault_bias_m=1,
    )
    assert environment.channels == ("B0", "B1", "B2")
    assert environment.initial_altitude_m == 10.0
    assert environment.vertical_rate_mps == 0.0
    assert environment.noise_sigma_m == 0.0
    assert environment.observation_uncertainty_m == 0.5
    assert environment.timestamp_offset_s == 0.0
    assert environment.outage_steps == (1, 3)
    assert environment.step_fault_start_step == 2
    assert environment.step_fault_duration_steps == 3
    assert environment.step_fault_bias_m == 1.0


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"channels": ("BAR0", "BAR1")}, "at least 3"),
        ({"channels": ("BAR0", "BAR0", "BAR1")}, "duplicate"),
        ({"initial_altitude_m": math.nan}, "initial_altitude_m"),
        ({"initial_altitude_m": math.inf}, "initial_altitude_m"),
        ({"vertical_rate_mps": math.inf}, "vertical_rate_mps"),
        ({"noise_sigma_m": -0.1}, "noise_sigma_m"),
        ({"noise_sigma_m": math.nan}, "noise_sigma_m"),
        ({"observation_uncertainty_m": 0.0}, "observation_uncertainty_m"),
        ({"observation_uncertainty_m": math.inf}, "observation_uncertainty_m"),
        ({"seed": True}, "seed"),
        ({"seed": 1.5}, "seed"),
        ({"timestamp_offset_s": math.nan}, "timestamp_offset_s"),
        ({"timestamp_offset_s": math.inf}, "timestamp_offset_s"),
        ({"step_fault_bias_m": math.nan}, "step_fault_bias_m"),
        ({"step_fault_bias_m": math.inf}, "step_fault_bias_m"),
        ({"outage_channel_id": "BAD"}, "outage_channel_id"),
        ({"outage_steps": (1,)}, "requires outage_channel_id"),
        ({"outage_channel_id": "BAR0", "outage_steps": (-1,)}, "outage steps"),
        ({"outage_channel_id": "BAR0", "outage_steps": (True,)}, "outage steps"),
        ({"faulty_channel_id": "BAD"}, "faulty_channel_id"),
        ({"step_fault_start_step": -1}, "step_fault_start_step"),
        ({"step_fault_start_step": True}, "step_fault_start_step"),
        ({"step_fault_start_step": 1.5}, "step_fault_start_step"),
        ({"step_fault_duration_steps": -1}, "duration_steps"),
        ({"step_fault_duration_steps": True}, "duration_steps"),
        ({"step_fault_duration_steps": 1.5}, "duration_steps"),
        ({"step_fault_duration_steps": 2}, "requires a start step"),
        ({"faulty_channel_id": None, "step_fault_start_step": 2}, "requires faulty_channel_id"),
    ],
)
def test_simulated_environment_rejects_invalid_configuration(
    kwargs: dict[str, object], message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        SimulatedAltitudeEnvironment(**kwargs)  # type: ignore[arg-type]


def test_true_altitude_linear_motion_overflow_and_validation() -> None:
    environment = SimulatedAltitudeEnvironment(initial_altitude_m=120.0, vertical_rate_mps=0.8)
    assert environment.true_altitude_m(0.0) == pytest.approx(120.0)
    assert environment.true_altitude_m(1.0) == pytest.approx(120.8)
    assert environment.true_altitude_m(12.5) == pytest.approx(130.0)
    with pytest.raises(ValueError, match="now_s"):
        environment.true_altitude_m(math.nan)
    with pytest.raises(ValueError, match="now_s"):
        environment.scan(math.inf)
    overflow = SimulatedAltitudeEnvironment(initial_altitude_m=1e308, vertical_rate_mps=1e308)
    with pytest.raises(ValueError, match="true altitude must be finite"):
        overflow.true_altitude_m(1.0)


def test_scan_produces_clean_deterministic_altitude_samples() -> None:
    environment = SimulatedAltitudeEnvironment(
        initial_altitude_m=120.0,
        vertical_rate_mps=0.8,
        noise_sigma_m=0.0,
        observation_uncertainty_m=0.6,
        timestamp_offset_s=0.05,
    )
    samples = environment.scan(0.25)
    assert len(samples) == 4
    expected_altitude = 120.0 + 0.8 * 0.25
    for channel, sample in zip(default_channel_ids(), samples, strict=True):
        assert sample.node_id == channel
        assert sample.timestamp_s == pytest.approx(0.3)
        assert sample.altitude_m == pytest.approx(expected_altitude)
        assert sample.uncertainty_m == 0.6
        assert sample.quality == 0.99
    first_run = SimulatedAltitudeEnvironment(seed=9, noise_sigma_m=0.4)
    second_run = SimulatedAltitudeEnvironment(seed=9, noise_sigma_m=0.4)
    assert first_run.scan(0.0) == second_run.scan(0.0)


def test_scan_applies_outage_only_on_selected_steps_and_channel() -> None:
    environment = SimulatedAltitudeEnvironment(
        noise_sigma_m=0.0,
        outage_channel_id="BAR1",
        outage_steps=(1, 3),
    )
    step0 = environment.scan(0.0)
    assert [sample.node_id for sample in step0] == list(default_channel_ids())
    step1 = environment.scan(0.25)
    assert [sample.node_id for sample in step1] == ["BAR0", "BAR2", "BAR3"]
    step2 = environment.scan(0.5)
    assert [sample.node_id for sample in step2] == list(default_channel_ids())
    step3 = environment.scan(0.75)
    assert [sample.node_id for sample in step3] == ["BAR0", "BAR2", "BAR3"]


def test_scan_applies_step_fault_only_to_faulty_channel_and_window() -> None:
    environment = SimulatedAltitudeEnvironment(
        noise_sigma_m=0.0,
        vertical_rate_mps=0.0,
        faulty_channel_id="BAR2",
        step_fault_start_step=1,
        step_fault_duration_steps=2,
        step_fault_bias_m=18.0,
    )
    clean = {sample.node_id: sample for sample in environment.scan(0.0)}
    affected = {sample.node_id: sample for sample in environment.scan(0.25)}
    affected_last = {sample.node_id: sample for sample in environment.scan(0.5)}
    recovered = {sample.node_id: sample for sample in environment.scan(0.75)}
    assert affected["BAR2"].altitude_m == pytest.approx(clean["BAR2"].altitude_m + 18.0)
    assert affected_last["BAR2"].altitude_m == pytest.approx(clean["BAR2"].altitude_m + 18.0)
    for healthy in ("BAR0", "BAR1", "BAR3"):
        assert affected[healthy].altitude_m == pytest.approx(clean[healthy].altitude_m)
    assert recovered["BAR2"].altitude_m == pytest.approx(clean["BAR2"].altitude_m)


def test_scan_zero_duration_or_missing_start_never_applies_fault() -> None:
    environment = SimulatedAltitudeEnvironment(
        noise_sigma_m=0.0,
        step_fault_start_step=None,
        step_fault_duration_steps=0,
    )
    baseline = {sample.node_id: sample for sample in environment.scan(0.0)}
    no_duration = SimulatedAltitudeEnvironment(
        noise_sigma_m=0.0,
        step_fault_start_step=0,
        step_fault_duration_steps=0,
        step_fault_bias_m=10.0,
    )
    assert {sample.node_id: sample for sample in no_duration.scan(0.0)} == baseline
    no_channel = SimulatedAltitudeEnvironment(
        noise_sigma_m=0.0,
        faulty_channel_id=None,
        step_fault_start_step=None,
        step_fault_duration_steps=0,
        step_fault_bias_m=10.0,
    )
    assert {sample.node_id: sample for sample in no_channel.scan(0.0)} == baseline
