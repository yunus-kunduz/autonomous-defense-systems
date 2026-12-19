from __future__ import annotations

import math

import pytest
from magnetic_heading.adapters import (
    ScriptedMagneticSource,
    SimulatedMagneticEnvironment,
    default_channel_ids,
)
from magnetic_heading.core.heading import horizontal_field_vector
from magnetic_heading.core.measurement import MagneticObservation


def test_default_channel_ids_are_deterministic() -> None:
    assert default_channel_ids() == ("MAG0", "MAG1", "MAG2", "MAG3")


def test_scripted_magnetic_source_replays_scans_then_returns_empty() -> None:
    first = [MagneticObservation("MAG0", 0.0, 20.0, 0.0, 0.2)]
    second = [MagneticObservation("MAG1", 1.0, 20.0, 0.0, 0.2)]
    source = ScriptedMagneticSource([first, second])
    result1 = source.scan(99.0)
    assert result1 == tuple(first)
    assert source.scan(100.0) == tuple(second)
    assert source.scan(101.0) == ()


def test_simulated_environment_validates_and_normalizes_inputs() -> None:
    environment = SimulatedMagneticEnvironment(
        channels=(" M0 ", "M1", "M2"),
        initial_heading_deg=10,
        heading_rate_deg_per_s=0,
        declination_deg=0,
        field_strength_ut=25,
        noise_sigma_ut=0,
        observation_uncertainty_ut=0.5,
        seed=1,
        timestamp_offset_s=0,
        outage_channel_id="M0",
        outage_steps=(3, 1, 3),
        faulty_channel_id="M1",
        step_fault_start_step=2,
        step_fault_duration_steps=3,
        step_fault_bias_bx_ut=1,
        step_fault_bias_by_ut=-1,
    )
    assert environment.channels == ("M0", "M1", "M2")
    assert environment.initial_heading_deg == 10.0
    assert environment.heading_rate_deg_per_s == 0.0
    assert environment.declination_deg == 0.0
    assert environment.field_strength_ut == 25.0
    assert environment.noise_sigma_ut == 0.0
    assert environment.observation_uncertainty_ut == 0.5
    assert environment.timestamp_offset_s == 0.0
    assert environment.outage_steps == (1, 3)
    assert environment.step_fault_start_step == 2
    assert environment.step_fault_duration_steps == 3
    assert environment.step_fault_bias_bx_ut == 1.0
    assert environment.step_fault_bias_by_ut == -1.0


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"channels": ("MAG0", "MAG1")}, "at least 3"),
        ({"channels": ("MAG0", "MAG0", "MAG1")}, "duplicate"),
        ({"initial_heading_deg": math.nan}, "initial_heading_deg"),
        ({"heading_rate_deg_per_s": math.inf}, "heading_rate_deg_per_s"),
        ({"declination_deg": math.nan}, "declination_deg"),
        ({"field_strength_ut": 0.0}, "field_strength_ut"),
        ({"field_strength_ut": -1.0}, "field_strength_ut"),
        ({"noise_sigma_ut": -0.1}, "noise_sigma_ut"),
        ({"noise_sigma_ut": math.nan}, "noise_sigma_ut"),
        ({"observation_uncertainty_ut": 0.0}, "observation_uncertainty_ut"),
        ({"observation_uncertainty_ut": math.inf}, "observation_uncertainty_ut"),
        ({"seed": True}, "seed"),
        ({"seed": 1.5}, "seed"),
        ({"timestamp_offset_s": math.nan}, "timestamp_offset_s"),
        ({"timestamp_offset_s": math.inf}, "timestamp_offset_s"),
        ({"step_fault_bias_bx_ut": math.nan}, "step_fault_bias_bx_ut"),
        ({"step_fault_bias_by_ut": math.inf}, "step_fault_bias_by_ut"),
        ({"outage_channel_id": "BAD"}, "outage_channel_id"),
        ({"outage_steps": (1,)}, "requires outage_channel_id"),
        ({"outage_channel_id": "MAG0", "outage_steps": (-1,)}, "outage steps"),
        ({"outage_channel_id": "MAG0", "outage_steps": (True,)}, "outage steps"),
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
        SimulatedMagneticEnvironment(**kwargs)  # type: ignore[arg-type]


def test_true_heading_deg_wraps_and_validates() -> None:
    environment = SimulatedMagneticEnvironment(
        initial_heading_deg=350.0, heading_rate_deg_per_s=20.0
    )
    assert environment.true_heading_deg(0.0) == pytest.approx(350.0)
    assert environment.true_heading_deg(1.0) == pytest.approx(10.0)
    assert environment.true_heading_deg(2.0) == pytest.approx(30.0)
    with pytest.raises(ValueError, match="now_s"):
        environment.true_heading_deg(math.nan)
    with pytest.raises(ValueError, match="now_s"):
        environment.scan(math.inf)


def test_scan_produces_clean_deterministic_horizontal_field_samples() -> None:
    environment = SimulatedMagneticEnvironment(
        initial_heading_deg=35.0,
        heading_rate_deg_per_s=1.0,
        declination_deg=4.0,
        field_strength_ut=20.0,
        noise_sigma_ut=0.0,
        observation_uncertainty_ut=0.22,
        timestamp_offset_s=0.05,
    )
    samples = environment.scan(0.25)
    assert len(samples) == 4
    expected_bx, expected_by = horizontal_field_vector(35.25, 4.0, 20.0)
    for channel, sample in zip(default_channel_ids(), samples, strict=True):
        assert sample.node_id == channel
        assert sample.timestamp_s == pytest.approx(0.3)
        assert sample.bx_ut == pytest.approx(expected_bx)
        assert sample.by_ut == pytest.approx(expected_by)
        assert sample.uncertainty_ut == 0.22
        assert sample.quality == 0.99
    first_run = SimulatedMagneticEnvironment(seed=9, noise_sigma_ut=0.15)
    second_run = SimulatedMagneticEnvironment(seed=9, noise_sigma_ut=0.15)
    assert first_run.scan(0.0) == second_run.scan(0.0)


def test_scan_applies_outage_only_on_selected_steps_and_channel() -> None:
    environment = SimulatedMagneticEnvironment(
        noise_sigma_ut=0.0,
        outage_channel_id="MAG1",
        outage_steps=(1, 3),
    )
    step0 = environment.scan(0.0)
    assert [sample.node_id for sample in step0] == list(default_channel_ids())
    step1 = environment.scan(0.25)
    assert [sample.node_id for sample in step1] == ["MAG0", "MAG2", "MAG3"]
    step2 = environment.scan(0.5)
    assert [sample.node_id for sample in step2] == list(default_channel_ids())
    step3 = environment.scan(0.75)
    assert [sample.node_id for sample in step3] == ["MAG0", "MAG2", "MAG3"]


def test_scan_applies_step_fault_only_to_faulty_channel_and_window() -> None:
    environment = SimulatedMagneticEnvironment(
        noise_sigma_ut=0.0,
        heading_rate_deg_per_s=0.0,
        faulty_channel_id="MAG2",
        step_fault_start_step=1,
        step_fault_duration_steps=2,
        step_fault_bias_bx_ut=7.0,
        step_fault_bias_by_ut=-5.0,
    )
    clean = {sample.node_id: sample for sample in environment.scan(0.0)}
    affected = {sample.node_id: sample for sample in environment.scan(0.25)}
    affected_last = {sample.node_id: sample for sample in environment.scan(0.5)}
    recovered = {sample.node_id: sample for sample in environment.scan(0.75)}
    assert affected["MAG2"].bx_ut == pytest.approx(clean["MAG2"].bx_ut + 7.0)
    assert affected["MAG2"].by_ut == pytest.approx(clean["MAG2"].by_ut - 5.0)
    assert affected_last["MAG2"].bx_ut == pytest.approx(clean["MAG2"].bx_ut + 7.0)
    for healthy in ("MAG0", "MAG1", "MAG3"):
        assert affected[healthy].bx_ut == pytest.approx(clean[healthy].bx_ut)
        assert affected[healthy].by_ut == pytest.approx(clean[healthy].by_ut)
    assert recovered["MAG2"].bx_ut == pytest.approx(clean["MAG2"].bx_ut)
    assert recovered["MAG2"].by_ut == pytest.approx(clean["MAG2"].by_ut)


def test_scan_zero_duration_or_missing_start_never_applies_fault() -> None:
    environment = SimulatedMagneticEnvironment(
        noise_sigma_ut=0.0,
        step_fault_start_step=None,
        step_fault_duration_steps=0,
    )
    baseline = {sample.node_id: sample for sample in environment.scan(0.0)}
    no_duration = SimulatedMagneticEnvironment(
        noise_sigma_ut=0.0,
        step_fault_start_step=0,
        step_fault_duration_steps=0,
        step_fault_bias_bx_ut=10.0,
    )
    assert {sample.node_id: sample for sample in no_duration.scan(0.0)} == baseline
