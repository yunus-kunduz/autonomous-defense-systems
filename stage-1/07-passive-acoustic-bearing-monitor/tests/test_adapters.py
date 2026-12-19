from __future__ import annotations

import math

import pytest
from acoustic_bearing.adapters import (
    ScriptedAcousticSource,
    SimulatedAcousticEnvironment,
    default_microphone_array,
)
from acoustic_bearing.core.geometry import MicrophoneSpec, predict_tdoa_s
from acoustic_bearing.core.measurement import TdoaObservation


def test_default_microphone_array_layout() -> None:
    array = default_microphone_array()
    assert [(mic.node_id, mic.east_m, mic.north_m) for mic in array] == [
        ("MIC0", 0.0, 0.0),
        ("MIC1", 0.5, 0.0),
        ("MIC2", 0.5, 0.5),
        ("MIC3", 0.0, 0.5),
    ]
    assert array == default_microphone_array()


def test_scripted_source_returns_scans_then_empty() -> None:
    sample1 = TdoaObservation("MIC1", "MIC0", 0.0, 0.0, 40.0e-6)
    sample2 = TdoaObservation("MIC2", "MIC0", 0.0, 0.0, 40.0e-6)
    source = ScriptedAcousticSource([[sample1], [sample2], []])
    assert source.scan(0.0) == (sample1,)
    assert source.scan(1.0) == (sample2,)
    assert source.scan(2.0) == ()
    assert source.scan(3.0) == ()


def test_environment_truth_wrapping_and_default_scan() -> None:
    environment = SimulatedAcousticEnvironment(
        initial_bearing_deg=359.0,
        bearing_rate_deg_per_s=2.0,
        noise_sigma_tdoa_s=0.0,
        observation_uncertainty_s=40.0e-6,
    )
    assert environment.true_bearing_deg(0.0) == pytest.approx(359.0)
    assert environment.true_bearing_deg(1.0) == pytest.approx(1.0)
    assert environment.true_bearing_deg(2.0) == pytest.approx(3.0)
    with pytest.raises(ValueError, match="now_s"):
        environment.true_bearing_deg(math.nan)
    samples = environment.scan(1.0)
    assert [sample.node_id for sample in samples] == ["MIC1", "MIC2", "MIC3"]
    assert all(sample.reference_id == "MIC0" for sample in samples)
    assert all(sample.timestamp_s == 1.0 for sample in samples)
    assert all(sample.uncertainty_s == 40.0e-6 for sample in samples)
    assert all(sample.quality == 0.99 for sample in samples)
    truth_angle = math.radians(1.0)
    unit_east = math.sin(truth_angle)
    unit_north = math.cos(truth_angle)
    mics = {mic.node_id: mic for mic in default_microphone_array()}
    for sample in samples:
        expected = predict_tdoa_s(mics["MIC0"], mics[sample.node_id], unit_east, unit_north, 343.0)
        assert sample.tdoa_s == pytest.approx(expected)
    with pytest.raises(ValueError, match="now_s"):
        environment.scan(math.inf)


def test_environment_seed_is_reproducible_and_consumes_steps() -> None:
    first = SimulatedAcousticEnvironment(seed=11, noise_sigma_tdoa_s=0.0001)
    second = SimulatedAcousticEnvironment(seed=11, noise_sigma_tdoa_s=0.0001)
    third = SimulatedAcousticEnvironment(seed=12, noise_sigma_tdoa_s=0.0001)
    first_scan = first.scan(0.0)
    second_scan = second.scan(0.0)
    third_scan = third.scan(0.0)
    assert [sample.tdoa_s for sample in first_scan] == [sample.tdoa_s for sample in second_scan]
    assert [sample.tdoa_s for sample in first_scan] != [sample.tdoa_s for sample in third_scan]
    next_scan = first.scan(0.25)
    assert next_scan[0].timestamp_s == 0.25
    replay = SimulatedAcousticEnvironment(seed=11, noise_sigma_tdoa_s=0.0001)
    replay.scan(0.0)
    assert [sample.tdoa_s for sample in replay.scan(0.25)] == [
        sample.tdoa_s for sample in next_scan
    ]


def test_environment_outage_and_fault_windows_and_timestamp_offset() -> None:
    base = SimulatedAcousticEnvironment(
        noise_sigma_tdoa_s=0.0,
        outage_channel_id="MIC1",
        outage_steps=(1, 2, 2),
        faulty_channel_id="MIC2",
        step_fault_start_step=1,
        step_fault_duration_steps=2,
        step_fault_bias_s=0.003,
        timestamp_offset_s=-0.25,
    )
    assert base.outage_steps == (1, 2)
    step0 = {sample.node_id: sample for sample in base.scan(0.0)}
    step1 = {sample.node_id: sample for sample in base.scan(0.25)}
    step2 = {sample.node_id: sample for sample in base.scan(0.5)}
    step3 = {sample.node_id: sample for sample in base.scan(0.75)}
    assert set(step0) == {"MIC1", "MIC2", "MIC3"}
    assert set(step1) == {"MIC2", "MIC3"}
    assert set(step2) == {"MIC2", "MIC3"}
    assert set(step3) == {"MIC1", "MIC2", "MIC3"}
    assert step0["MIC2"].timestamp_s == pytest.approx(-0.25)
    assert step1["MIC2"].timestamp_s == pytest.approx(0.0)
    assert step0["MIC2"].tdoa_s == pytest.approx(step0["MIC2"].tdoa_s)
    # Compare faulted channel against the clean model at the same bearing/step.
    expected = SimulatedAcousticEnvironment(
        noise_sigma_tdoa_s=0.0,
        outage_channel_id="MIC1",
        outage_steps=(1, 2),
    )
    clean1 = {sample.node_id: sample for sample in expected.scan(0.25)}
    clean3 = {sample.node_id: sample for sample in expected.scan(0.75)}
    assert step1["MIC2"].tdoa_s - clean1["MIC2"].tdoa_s == pytest.approx(0.003)
    assert step2["MIC2"].tdoa_s - clean1["MIC2"].tdoa_s != pytest.approx(0.0)
    assert step3["MIC2"].tdoa_s == pytest.approx(clean3["MIC2"].tdoa_s)


def test_environment_zero_duration_fault_is_inactive() -> None:
    environment = SimulatedAcousticEnvironment(
        noise_sigma_tdoa_s=0.0,
        step_fault_start_step=0,
        step_fault_duration_steps=0,
        step_fault_bias_s=1.0,
    )
    faulted = {sample.node_id: sample for sample in environment.scan(0.0)}
    clean = {
        sample.node_id: sample
        for sample in SimulatedAcousticEnvironment(noise_sigma_tdoa_s=0.0).scan(0.0)
    }
    for node_id in ("MIC1", "MIC2", "MIC3"):
        assert faulted[node_id].tdoa_s == pytest.approx(clean[node_id].tdoa_s)


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"microphones": default_microphone_array()[:2]}, "at least three"),
        ({"reference_id": " "}, "reference_id"),
        ({"reference_id": "MIC9"}, "reference microphone"),
        ({"initial_bearing_deg": math.nan}, "initial_bearing_deg"),
        ({"bearing_rate_deg_per_s": math.inf}, "bearing_rate_deg_per_s"),
        ({"speed_of_sound_m_per_s": 0.0}, "speed_of_sound_m_per_s"),
        ({"noise_sigma_tdoa_s": -1.0}, "noise_sigma_tdoa_s"),
        ({"noise_sigma_tdoa_s": math.nan}, "noise_sigma_tdoa_s"),
        ({"observation_uncertainty_s": 0.0}, "observation_uncertainty_s"),
        ({"observation_uncertainty_s": math.inf}, "observation_uncertainty_s"),
        ({"seed": True}, "seed"),
        ({"seed": 1.5}, "seed"),
        ({"timestamp_offset_s": math.nan}, "timestamp_offset_s"),
        ({"outage_channel_id": "NOPE"}, "outage_channel_id"),
        ({"outage_channel_id": "MIC0"}, "outage_channel_id"),
        ({"outage_steps": (1,)}, "outage_steps requires"),
        ({"outage_steps": (-1,), "outage_channel_id": "MIC1"}, "outage steps"),
        ({"outage_steps": (True,), "outage_channel_id": "MIC1"}, "outage steps"),
        ({"faulty_channel_id": "NOPE"}, "faulty_channel_id"),
        ({"faulty_channel_id": "MIC0"}, "faulty_channel_id"),
        ({"step_fault_start_step": -1}, "step_fault_start_step"),
        ({"step_fault_start_step": True}, "step_fault_start_step"),
        (
            {"step_fault_duration_steps": -1, "step_fault_start_step": 0},
            "step_fault_duration_steps",
        ),
        (
            {"step_fault_duration_steps": True, "step_fault_start_step": 0},
            "step_fault_duration_steps",
        ),
        ({"step_fault_duration_steps": 2}, "requires a start"),
        (
            {"faulty_channel_id": None, "step_fault_start_step": 0},
            "requires faulty_channel_id",
        ),
        ({"step_fault_bias_s": math.nan}, "step_fault_bias_s"),
    ],
)
def test_environment_rejects_invalid_configuration(kwargs: dict[str, object], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        SimulatedAcousticEnvironment(**kwargs)  # type: ignore[arg-type]


def test_environment_accepts_custom_array_and_no_fault_channel() -> None:
    custom = (
        MicrophoneSpec("A0", 0.0, 0.0),
        MicrophoneSpec("A1", 1.0, 0.0),
        MicrophoneSpec("A2", 0.0, 1.0),
    )
    environment = SimulatedAcousticEnvironment(
        microphones=custom,
        reference_id="A0",
        faulty_channel_id=None,
        outage_channel_id="A1",
        outage_steps=(0,),
    )
    assert environment.microphones == custom
    samples = environment.scan(0.0)
    assert [sample.node_id for sample in samples] == ["A2"]
    assert samples[0].reference_id == "A0"
