from __future__ import annotations

import math

import pytest
from timing_integrity.adapters import (
    ScriptedTimingSource,
    SimulatedTimingEnvironment,
    _validated_steps,
    default_source_specs,
)
from timing_integrity.core.measurement import TimingSample, TimingSourceKind


def test_default_source_specs_are_reference_and_backup() -> None:
    specs = default_source_specs()
    assert [(spec.source_id, spec.kind) for spec in specs] == [
        ("PPS", TimingSourceKind.REFERENCE),
        ("TOD", TimingSourceKind.BACKUP),
    ]


def test_scripted_source_returns_scans_then_empty() -> None:
    sample = TimingSample("PPS", TimingSourceKind.REFERENCE, 0.0, 0.0, 0.0004)
    source = ScriptedTimingSource([[sample], []])
    assert tuple(source.scan(0.0)) == (sample,)
    assert tuple(source.scan(1.0)) == ()
    assert tuple(source.scan(2.0)) == ()


def test_environment_truth_drift_and_default_scan() -> None:
    environment = SimulatedTimingEnvironment(
        base_offset_s=0.01,
        drift_s_per_s=0.001,
        reference_noise_sigma_s=0.0,
        backup_noise_sigma_s=0.0,
        seed=5,
    )
    assert environment.true_offset(2.0) == pytest.approx(0.012)
    assert environment.true_drift() == 0.001
    samples = environment.scan(2.0)
    assert [sample.source_id for sample in samples] == ["PPS", "TOD"]
    assert samples[0].kind is TimingSourceKind.REFERENCE
    assert samples[1].kind is TimingSourceKind.BACKUP
    assert samples[0].offset_s == pytest.approx(0.012)
    assert samples[1].offset_s == pytest.approx(0.012)
    assert samples[0].timestamp_s == 2.0
    assert samples[0].uncertainty_s == 0.0001
    assert samples[1].uncertainty_s == 0.0001
    assert samples[0].quality == 0.99
    assert samples[1].quality == 0.98


def test_environment_scan_is_deterministic_for_seed() -> None:
    first = SimulatedTimingEnvironment(seed=11, reference_noise_sigma_s=0.001)
    second = SimulatedTimingEnvironment(seed=11, reference_noise_sigma_s=0.001)
    third = SimulatedTimingEnvironment(seed=12, reference_noise_sigma_s=0.001)
    for now_s in (0.0, 0.5, 1.0):
        assert first.scan(now_s) == second.scan(now_s)
    # Recreate first so the comparison uses matching steps.
    first_again = SimulatedTimingEnvironment(seed=11, reference_noise_sigma_s=0.001)
    assert first_again.scan(0.0) != third.scan(0.0)


def test_environment_outages_omit_each_source_and_advance_step() -> None:
    environment = SimulatedTimingEnvironment(
        reference_noise_sigma_s=0.0,
        backup_noise_sigma_s=0.0,
        reference_outage_steps=(1,),
        backup_outage_steps=(0,),
    )
    first = environment.scan(0.0)
    assert [sample.source_id for sample in first] == ["PPS"]
    second = environment.scan(0.5)
    assert [sample.source_id for sample in second] == ["TOD"]
    assert environment.scan(1.0)[0].source_id == "PPS"
    all_out = SimulatedTimingEnvironment(
        reference_outage_steps=(0,),
        backup_outage_steps=(0,),
    )
    assert all_out.scan(0.0) == []


def test_environment_step_fault_window_is_inclusive_exclusive() -> None:
    environment = SimulatedTimingEnvironment(
        base_offset_s=0.01,
        drift_s_per_s=0.001,
        reference_noise_sigma_s=0.0,
        backup_noise_sigma_s=0.0,
        timestamp_offset_s=0.25,
        reference_step_fault_start_step=1,
        reference_step_fault_duration_steps=2,
        reference_step_offset_s=0.03,
    )
    step0 = environment.scan(0.0)
    assert step0[0].offset_s == pytest.approx(0.01)
    assert step0[1].offset_s == pytest.approx(0.01)
    step1 = environment.scan(0.5)
    assert step1[0].offset_s == pytest.approx(0.0105 + 0.03)
    assert step1[1].offset_s == pytest.approx(0.0105)
    assert step1[0].timestamp_s == pytest.approx(0.75)
    step2 = environment.scan(1.0)
    assert step2[0].offset_s == pytest.approx(0.011 + 0.03)
    step3 = environment.scan(1.5)
    assert step3[0].offset_s == pytest.approx(0.0115)


def test_environment_negative_step_fault_and_uncertainty_floor() -> None:
    environment = SimulatedTimingEnvironment(
        reference_noise_sigma_s=0.002,
        backup_noise_sigma_s=0.0,
        reference_step_fault_start_step=0,
        reference_step_fault_duration_steps=1,
        reference_step_offset_s=-0.05,
    )
    samples = environment.scan(0.0)
    assert samples[0].offset_s == pytest.approx(-0.05, abs=0.01)
    assert samples[0].uncertainty_s == 0.002
    assert samples[1].uncertainty_s == 0.0001


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"base_offset_s": math.nan}, "base_offset_s"),
        ({"drift_s_per_s": math.inf}, "drift_s_per_s"),
        ({"reference_noise_sigma_s": -1.0}, "reference_noise_sigma_s"),
        ({"reference_noise_sigma_s": math.nan}, "reference_noise_sigma_s"),
        ({"backup_noise_sigma_s": -1.0}, "backup_noise_sigma_s"),
        ({"backup_noise_sigma_s": math.inf}, "backup_noise_sigma_s"),
        ({"timestamp_offset_s": math.nan}, "timestamp_offset_s"),
        ({"reference_step_offset_s": math.inf}, "reference_step_offset_s"),
        ({"seed": True}, "seed"),
        ({"seed": 1.5}, "seed"),
        ({"reference_outage_steps": (True,)}, "outage"),
        ({"backup_outage_steps": (-1,)}, "outage"),
        ({"reference_outage_steps": (1.5,)}, "outage"),
        ({"reference_step_fault_start_step": -1}, "non-negative"),
        ({"reference_step_fault_start_step": True}, "non-negative"),
        ({"reference_step_fault_start_step": 1.5}, "non-negative"),
        ({"reference_step_fault_duration_steps": -1}, "non-negative"),
        ({"reference_step_fault_duration_steps": True}, "non-negative"),
        ({"reference_step_fault_duration_steps": 1.5}, "non-negative"),
        ({"reference_step_fault_duration_steps": 2}, "requires a start"),
    ],
)
def test_environment_rejects_invalid_fields(kwargs: dict[str, object], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        SimulatedTimingEnvironment(**kwargs)  # type: ignore[arg-type]


def test_environment_validates_scan_time() -> None:
    environment = SimulatedTimingEnvironment()
    with pytest.raises(ValueError, match="now_s"):
        environment.true_offset(math.nan)
    with pytest.raises(ValueError, match="now_s"):
        environment.scan(math.inf)


def test_validated_steps_sorts_and_deduplicates() -> None:
    assert _validated_steps([3, 1, 3, 0]) == (0, 1, 3)
    assert _validated_steps(iter([2, 2])) == (2,)
    assert _validated_steps([]) == ()
    for invalid in (-1, True, 2.0, "1"):
        with pytest.raises(ValueError, match="outage steps"):
            _validated_steps([invalid])  # type: ignore[list-item]
