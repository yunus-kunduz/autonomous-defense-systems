from __future__ import annotations

import math

import pytest
from timing_integrity.core.measurement import (
    MeasurementConfig,
    MeasurementGateResult,
    RejectedTimingMeasurement,
    SourceHealthConfig,
    SourceHealthMonitor,
    SourceSpec,
    TimingMeasurementGate,
    TimingSample,
    TimingSourceKind,
    validate_source_registry,
)


def test_source_spec_validates_id_and_kind() -> None:
    spec = SourceSpec("PPS", TimingSourceKind.REFERENCE)
    assert spec.source_id == "PPS"
    assert spec.kind is TimingSourceKind.REFERENCE
    with pytest.raises(ValueError, match="source_id"):
        SourceSpec("", TimingSourceKind.REFERENCE)
    with pytest.raises(ValueError, match="source_id"):
        SourceSpec("   ", TimingSourceKind.REFERENCE)
    with pytest.raises(ValueError, match="kind"):
        SourceSpec("PPS", "reference")  # type: ignore[arg-type]


def test_timing_sample_defaults_and_coerces_finite_numbers() -> None:
    sample = TimingSample("PPS", TimingSourceKind.REFERENCE, 1, 2, 0.5)
    assert sample.timestamp_s == 1.0
    assert sample.offset_s == 2.0
    assert sample.uncertainty_s == 0.5
    assert sample.quality == 1.0
    sample = TimingSample("PPS", TimingSourceKind.REFERENCE, 1, 2, 1, 1)
    for value in (sample.timestamp_s, sample.offset_s, sample.uncertainty_s, sample.quality):
        assert isinstance(value, float)


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"source_id": ""}, "source_id"),
        ({"source_id": " "}, "source_id"),
        ({"kind": "reference"}, "kind"),
        ({"timestamp_s": math.nan}, "timestamp_s"),
        ({"offset_s": math.inf}, "offset_s"),
        ({"uncertainty_s": math.nan}, "uncertainty_s"),
        ({"uncertainty_s": 0.0}, "uncertainty_s"),
        ({"uncertainty_s": -1.0}, "uncertainty_s"),
        ({"quality": math.inf}, "quality"),
        ({"quality": 0.0}, "quality"),
        ({"quality": -0.1}, "quality"),
        ({"quality": 1.01}, "quality"),
    ],
)
def test_timing_sample_rejects_invalid_fields(kwargs: dict[str, object], message: str) -> None:
    defaults: dict[str, object] = {
        "source_id": "PPS",
        "kind": TimingSourceKind.REFERENCE,
        "timestamp_s": 0.0,
        "offset_s": 0.0,
        "uncertainty_s": 0.1,
        "quality": 1.0,
    }
    defaults.update(kwargs)
    with pytest.raises(ValueError, match=message):
        TimingSample(**defaults)  # type: ignore[arg-type]


def test_measurement_config_defaults_and_custom() -> None:
    config = MeasurementConfig()
    assert config.stale_after_s == 0.75
    assert config.future_tolerance_s == 0.0
    assert config.max_uncertainty_s == 0.01
    assert config.min_quality == 0.25
    custom = MeasurementConfig(1, 0.1, 0.2, 0.5)
    assert (custom.stale_after_s, custom.future_tolerance_s) == (1.0, 0.1)
    assert (custom.max_uncertainty_s, custom.min_quality) == (0.2, 0.5)
    coerced = MeasurementConfig(1, 0, 1, 1)
    for value in (
        coerced.stale_after_s,
        coerced.future_tolerance_s,
        coerced.max_uncertainty_s,
        coerced.min_quality,
    ):
        assert isinstance(value, float)


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"stale_after_s": 0.0}, "stale_after_s"),
        ({"stale_after_s": -1.0}, "stale_after_s"),
        ({"stale_after_s": math.nan}, "stale_after_s"),
        ({"future_tolerance_s": -0.1}, "future_tolerance_s"),
        ({"future_tolerance_s": math.inf}, "future_tolerance_s"),
        ({"max_uncertainty_s": 0.0}, "max_uncertainty_s"),
        ({"max_uncertainty_s": -1.0}, "max_uncertainty_s"),
        ({"max_uncertainty_s": math.nan}, "max_uncertainty_s"),
        ({"min_quality": 0.0}, "min_quality"),
        ({"min_quality": -0.1}, "min_quality"),
        ({"min_quality": 1.01}, "min_quality"),
        ({"min_quality": math.nan}, "min_quality"),
    ],
)
def test_measurement_config_rejects_invalid_fields(kwargs: dict[str, object], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        MeasurementConfig(**kwargs)  # type: ignore[arg-type]


def _sample(**kwargs: object) -> TimingSample:
    values: dict[str, object] = {
        "source_id": "PPS",
        "kind": TimingSourceKind.REFERENCE,
        "timestamp_s": 10.0,
        "offset_s": 0.001,
        "uncertainty_s": 0.0004,
        "quality": 1.0,
    }
    values.update(kwargs)
    return TimingSample(**values)  # type: ignore[arg-type]


def test_gate_accepts_valid_sample_and_exposes_properties() -> None:
    sources = {
        "PPS": SourceSpec("PPS", TimingSourceKind.REFERENCE),
        "TOD": SourceSpec("TOD", TimingSourceKind.BACKUP),
    }
    config = MeasurementConfig()
    gate = TimingMeasurementGate(sources, config)
    sample = _sample()
    result = gate.filter([sample], 10.0)
    assert result == MeasurementGateResult((sample,), ())
    assert gate.sources == sources
    assert gate.config is config
    assert gate.sources is not sources


def test_gate_rejects_empty_source_registry() -> None:
    with pytest.raises(ValueError, match="at least one"):
        TimingMeasurementGate({})


def test_gate_uses_default_config() -> None:
    gate = TimingMeasurementGate({"PPS": SourceSpec("PPS", TimingSourceKind.REFERENCE)})
    assert gate.config == MeasurementConfig()


def test_gate_accepts_quality_one_at_max_quality_threshold() -> None:
    gate = TimingMeasurementGate(
        {"PPS": SourceSpec("PPS", TimingSourceKind.REFERENCE)},
        MeasurementConfig(min_quality=1.0),
    )
    sample = _sample(quality=1.0)
    result = gate.filter([sample], 10.0)
    assert result.accepted == (sample,)
    assert result.rejected == ()


def test_gate_accepts_boundaries() -> None:
    sources = {
        "PPS": SourceSpec("PPS", TimingSourceKind.REFERENCE),
        "TOD": SourceSpec("TOD", TimingSourceKind.BACKUP),
    }
    gate = TimingMeasurementGate(
        sources,
        MeasurementConfig(
            stale_after_s=0.75, future_tolerance_s=0.1, max_uncertainty_s=0.01, min_quality=0.25
        ),
    )
    samples = [
        _sample(timestamp_s=9.25),
        _sample(timestamp_s=10.1),
        _sample(uncertainty_s=0.01),
        _sample(quality=0.25),
    ]
    result = gate.filter(samples, 10.0)
    assert result.accepted == tuple(samples)
    assert result.rejected == ()


@pytest.mark.parametrize(
    ("sample_kwargs", "reason"),
    [
        ({"source_id": "UNKNOWN"}, "source-unknown"),
        ({"kind": TimingSourceKind.BACKUP}, "kind-mismatch"),
        ({"timestamp_s": 10.11}, "timestamp-in-future"),
        ({"timestamp_s": 9.24}, "measurement-stale"),
        ({"uncertainty_s": 0.0101}, "uncertainty-too-large"),
        ({"quality": 0.24}, "quality-too-low"),
    ],
)
def test_gate_rejects_with_stable_reason(sample_kwargs: dict[str, object], reason: str) -> None:
    sources = {
        "PPS": SourceSpec("PPS", TimingSourceKind.REFERENCE),
        "TOD": SourceSpec("TOD", TimingSourceKind.BACKUP),
    }
    gate = TimingMeasurementGate(
        sources,
        MeasurementConfig(
            stale_after_s=0.75, future_tolerance_s=0.1, max_uncertainty_s=0.01, min_quality=0.25
        ),
    )
    sample = _sample(**sample_kwargs)
    result = gate.filter([sample], 10.0)
    assert result.accepted == ()
    assert result.rejected == (RejectedTimingMeasurement(sample, reason),)


def test_gate_reason_priority_is_ordered() -> None:
    gate = TimingMeasurementGate({"PPS": SourceSpec("PPS", TimingSourceKind.REFERENCE)})
    sample = _sample(
        kind=TimingSourceKind.BACKUP,
        timestamp_s=20.0,
        uncertainty_s=1.0,
    )
    result = gate.filter([sample], 10.0)
    assert result.rejected[0].reason == "kind-mismatch"


@pytest.mark.parametrize("now_s", [math.nan, math.inf, -math.inf])
def test_gate_rejects_all_samples_when_clock_invalid(now_s: float) -> None:
    gate = TimingMeasurementGate({"PPS": SourceSpec("PPS", TimingSourceKind.REFERENCE)})
    samples = [_sample(), _sample(timestamp_s=0.0)]
    result = gate.filter(samples, now_s)
    assert result.accepted == ()
    assert result.rejected == tuple(
        RejectedTimingMeasurement(sample, "clock-invalid") for sample in samples
    )


def test_gate_mixed_result_preserves_input_order() -> None:
    gate = TimingMeasurementGate({"PPS": SourceSpec("PPS", TimingSourceKind.REFERENCE)})
    good = _sample()
    bad = _sample(source_id="UNKNOWN")
    good2 = _sample(offset_s=0.002)
    result = gate.filter([good, bad, good2], 10.0)
    assert result.accepted == (good, good2)
    assert len(result.rejected) == 1
    assert result.rejected[0].sample == bad


def test_validate_source_registry() -> None:
    reference = SourceSpec("PPS", TimingSourceKind.REFERENCE)
    backup = SourceSpec("TOD", TimingSourceKind.BACKUP)
    registry = validate_source_registry([reference, backup])
    assert registry == {"PPS": reference, "TOD": backup}
    with pytest.raises(ValueError, match="duplicate"):
        validate_source_registry([reference, reference])
    with pytest.raises(ValueError, match="at least one"):
        validate_source_registry([])
    with pytest.raises(ValueError, match="REFERENCE"):
        validate_source_registry([backup])


def test_source_health_config_defaults_and_validation() -> None:
    config = SourceHealthConfig()
    assert config.source_timeout_s == 2.0
    assert SourceHealthConfig(3).source_timeout_s == 3.0
    one_second = SourceHealthConfig(1)
    assert one_second.source_timeout_s == 1.0
    assert isinstance(one_second.source_timeout_s, float)
    for value in (0.0, -1.0, math.nan, math.inf):
        with pytest.raises(ValueError, match="source_timeout_s"):
            SourceHealthConfig(value)


def test_source_health_monitor_lifecycle_and_boundaries() -> None:
    sources = {
        "PPS": SourceSpec("PPS", TimingSourceKind.REFERENCE),
        "TOD": SourceSpec("TOD", TimingSourceKind.BACKUP),
    }
    monitor = SourceHealthMonitor(sources, SourceHealthConfig(2.0))
    assert monitor.status(0.0) == {"PPS": "unknown", "TOD": "unknown"}
    assert monitor.online_ids(0.0) == ()
    assert monitor.online_count(0.0) == 0
    monitor.observe("PPS", 1.0)
    assert monitor.status(1.0) == {"PPS": "online", "TOD": "unknown"}
    assert monitor.status(3.0) == {"PPS": "online", "TOD": "unknown"}
    assert monitor.online_ids(3.0) == ("PPS",)
    assert monitor.online_count(3.0) == 1
    assert monitor.status(3.001) == {"PPS": "stale", "TOD": "unknown"}
    assert monitor.online_ids(3.001) == ()
    monitor.observe("PPS", 4.0)
    monitor.observe("PPS", 4.0)
    assert monitor.status(4.0)["PPS"] == "online"
    assert monitor.status(6.0)["PPS"] == "online"
    assert monitor.status(6.001)["PPS"] == "stale"
    monitor.observe("TOD", 0.0)
    assert monitor.online_ids(4.0) == ("PPS",)
    with pytest.raises(ValueError, match="unknown"):
        monitor.observe("NOPE", 0.0)
    with pytest.raises(ValueError, match="backwards"):
        monitor.observe("PPS", 3.999)
    with pytest.raises(ValueError, match="now_s"):
        monitor.status(math.nan)
    with pytest.raises(ValueError, match="now_s"):
        monitor.observe("PPS", math.inf)


def test_source_health_monitor_uses_default_config() -> None:
    monitor = SourceHealthMonitor({"PPS": SourceSpec("PPS", TimingSourceKind.REFERENCE)})
    assert monitor.config == SourceHealthConfig()
