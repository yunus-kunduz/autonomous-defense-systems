from __future__ import annotations

import math

import pytest
from acoustic_bearing.adapters import default_microphone_array
from acoustic_bearing.core.geometry import MicrophoneSpec
from acoustic_bearing.core.measurement import (
    MeasurementConfig,
    RejectedTdoaMeasurement,
    SourceHealthConfig,
    SourceHealthMonitor,
    TdoaMeasurementGate,
    TdoaObservation,
)


def _sample(**kwargs: object) -> TdoaObservation:
    values: dict[str, object] = {
        "node_id": "MIC1",
        "reference_id": "MIC0",
        "timestamp_s": 10.0,
        "tdoa_s": -0.0005,
        "uncertainty_s": 40.0e-6,
        "quality": 0.99,
    }
    values.update(kwargs)
    return TdoaObservation(**values)  # type: ignore[arg-type]


def _gate(config: MeasurementConfig | None = None) -> TdoaMeasurementGate:
    return TdoaMeasurementGate(default_microphone_array(), "MIC0", config)


def test_tdoa_observation_defaults_and_coerces_finite_numbers() -> None:
    sample = TdoaObservation("MIC1", "MIC0", 1, -2, 0.0004, 1)
    assert sample.node_id == "MIC1"
    assert sample.reference_id == "MIC0"
    assert sample.timestamp_s == 1.0
    assert sample.tdoa_s == -2.0
    assert sample.uncertainty_s == 0.0004
    assert sample.quality == 1.0
    assert isinstance(sample.timestamp_s, float)
    default_quality = TdoaObservation("MIC1", "MIC0", 0.0, 0.0, 0.001)
    assert default_quality.quality == 1.0


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"node_id": ""}, "node_id"),
        ({"node_id": "  "}, "node_id"),
        ({"node_id": 1}, "node_id"),
        ({"reference_id": ""}, "reference_id"),
        ({"reference_id": 1}, "reference_id"),
        ({"node_id": "MIC0", "reference_id": "MIC0"}, "differ"),
        ({"timestamp_s": math.inf}, "timestamp_s"),
        ({"timestamp_s": math.nan}, "timestamp_s"),
        ({"timestamp_s": True}, "timestamp_s"),
        ({"tdoa_s": math.inf}, "tdoa_s"),
        ({"tdoa_s": "0.0"}, "tdoa_s"),
        ({"uncertainty_s": math.nan}, "uncertainty_s"),
        ({"uncertainty_s": 0.0}, "uncertainty_s"),
        ({"uncertainty_s": -1.0}, "uncertainty_s"),
        ({"quality": math.nan}, "quality"),
        ({"quality": 0.0}, "quality"),
        ({"quality": 1.01}, "quality"),
    ],
)
def test_tdoa_observation_rejects_invalid_fields(kwargs: dict[str, object], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        _sample(**kwargs)


def test_measurement_config_validates() -> None:
    config = MeasurementConfig(
        stale_after_s=1,
        future_tolerance_s=0,
        max_uncertainty_s=0.001,
        min_quality=1,
    )
    assert config.stale_after_s == 1.0
    assert config.future_tolerance_s == 0.0
    assert config.max_uncertainty_s == 0.001
    assert config.min_quality == 1.0
    for kwargs, message in (
        ({"stale_after_s": 0.0}, "stale_after_s"),
        ({"stale_after_s": math.nan}, "stale_after_s"),
        ({"future_tolerance_s": -0.1}, "future_tolerance_s"),
        ({"future_tolerance_s": math.inf}, "future_tolerance_s"),
        ({"max_uncertainty_s": 0.0}, "max_uncertainty_s"),
        ({"min_quality": 0.0}, "min_quality"),
        ({"min_quality": 1.1}, "min_quality"),
        ({"min_quality": math.nan}, "min_quality"),
    ):
        with pytest.raises(ValueError, match=message):
            MeasurementConfig(**kwargs)  # type: ignore[arg-type]


def test_rejected_tdoa_measurement_rejects_empty_reason() -> None:
    with pytest.raises(ValueError, match="reason"):
        RejectedTdoaMeasurement(_sample(), "  ")


def test_gate_properties_and_validation() -> None:
    gate = _gate()
    assert gate.microphones == default_microphone_array()
    assert gate.reference_id == "MIC0"
    assert gate.node_ids == frozenset({"MIC1", "MIC2", "MIC3"})
    assert gate.config == MeasurementConfig()
    with pytest.raises(ValueError, match="at least three"):
        TdoaMeasurementGate(default_microphone_array()[:2], "MIC0")


def test_gate_accepts_healthy_observation_and_boundaries() -> None:
    config = MeasurementConfig(
        stale_after_s=1.0,
        future_tolerance_s=0.1,
        max_uncertainty_s=0.0005,
        min_quality=0.25,
    )
    gate = _gate(config)
    healthy = _sample(timestamp_s=10.0, uncertainty_s=0.0005, quality=0.25)
    result = gate.filter([healthy], 10.0)
    assert result.accepted == (healthy,)
    assert result.rejected == ()
    # Exact stale boundary (age == stale_after_s) and future tolerance boundary pass.
    stale_boundary = gate.filter([_sample(timestamp_s=9.0)], 10.0)
    assert stale_boundary.accepted == (_sample(timestamp_s=9.0),)
    future_boundary = gate.filter([_sample(timestamp_s=10.1)], 10.0)
    assert future_boundary.accepted == (_sample(timestamp_s=10.1),)


@pytest.mark.parametrize(
    ("sample", "reason"),
    [
        (_sample(timestamp_s=11.0), "measurement-future"),
        (_sample(timestamp_s=8.99), "measurement-stale"),
        (_sample(uncertainty_s=0.00051), "uncertainty-too-large"),
        (_sample(quality=0.24), "quality-too-low"),
        (_sample(reference_id="MIC9"), "reference-mismatch"),
        (_sample(node_id="MIC9"), "node-unknown"),
    ],
)
def test_gate_rejects_samples_with_stable_reasons(sample: TdoaObservation, reason: str) -> None:
    config = MeasurementConfig(
        stale_after_s=1.0,
        future_tolerance_s=0.0,
        max_uncertainty_s=0.0005,
        min_quality=0.25,
    )
    gate = _gate(config)
    result = gate.filter([sample], 10.0)
    assert result.accepted == ()
    assert result.rejected == (RejectedTdoaMeasurement(sample, reason),)


def test_gate_rejects_duplicate_nodes_after_first_valid_membership() -> None:
    gate = _gate(MeasurementConfig(stale_after_s=0.5))
    first = _sample(node_id="MIC1", timestamp_s=1.0)
    duplicate = _sample(node_id="MIC1", timestamp_s=10.0)
    result = gate.filter([first, duplicate], 10.0)
    assert result.accepted == ()
    assert [item.reason for item in result.rejected] == [
        "measurement-stale",
        "duplicate-node",
    ]
    # A repeated unknown node is still rejected as unknown, not duplicate.
    unknown = _sample(node_id="BAD")
    unknown_result = gate.filter([unknown, unknown], 10.0)
    assert [item.reason for item in unknown_result.rejected] == [
        "node-unknown",
        "node-unknown",
    ]


def test_gate_rejects_all_samples_when_clock_is_invalid() -> None:
    gate = _gate()
    samples = [_sample(node_id="MIC1"), _sample(node_id="MIC2")]
    for now_s in (math.nan, math.inf, True, "now"):  # type: ignore[arg-type]
        result = gate.filter(samples, now_s)  # type: ignore[arg-type]
        assert result.accepted == ()
        assert result.rejected == tuple(
            RejectedTdoaMeasurement(sample, "clock-invalid") for sample in samples
        )


def test_gate_preserves_order_and_splits_mixed_batch() -> None:
    gate = _gate()
    good1 = _sample(node_id="MIC1")
    bad = _sample(node_id="MIC2", quality=0.1)
    good2 = _sample(node_id="MIC3")
    result = gate.filter([good1, bad, good2], 10.0)
    assert result.accepted == (good1, good2)
    assert result.rejected == (RejectedTdoaMeasurement(bad, "quality-too-low"),)


def test_source_health_config_and_channel_validation() -> None:
    config = SourceHealthConfig(source_timeout_s=1)
    assert config.source_timeout_s == 1.0
    for kwargs, message in (
        ({"source_timeout_s": 0.0}, "positive"),
        ({"source_timeout_s": math.nan}, "finite"),
        ({"source_timeout_s": math.inf}, "finite"),
    ):
        with pytest.raises(ValueError, match=message):
            SourceHealthConfig(**kwargs)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="at least one channel"):
        SourceHealthMonitor([])
    with pytest.raises(ValueError, match="duplicate"):
        SourceHealthMonitor(["MIC1", "MIC1"])
    with pytest.raises(ValueError, match="empty"):
        SourceHealthMonitor([""])


def test_source_health_monitor_accepts_strings_and_specs() -> None:
    monitor = SourceHealthMonitor(
        [MicrophoneSpec("MIC1", 0.0, 0.0), MicrophoneSpec("MIC2", 1.0, 0.0)],
        SourceHealthConfig(source_timeout_s=1.0),
    )
    assert monitor.channel_ids == ("MIC1", "MIC2")
    assert monitor.status(0.0) == {"MIC1": "unknown", "MIC2": "unknown"}
    assert monitor.online_ids(0.0) == ()
    assert monitor.online_count(0.0) == 0


def test_source_health_monitor_tracks_online_stale_and_order() -> None:
    monitor = SourceHealthMonitor(
        ["MIC1", "MIC2", "MIC3"], SourceHealthConfig(source_timeout_s=1.0)
    )
    monitor.observe("MIC1", 2.0)
    monitor.observe("MIC2", 1.5)
    # Timestamp equal to previous is allowed; backwards is rejected.
    monitor.observe("MIC1", 2.0)
    with pytest.raises(ValueError, match="backwards"):
        monitor.observe("MIC1", 1.9)
    assert monitor.status(2.0) == {"MIC1": "online", "MIC2": "online", "MIC3": "unknown"}
    assert monitor.online_ids(2.0) == ("MIC1", "MIC2")
    assert monitor.online_count(2.0) == 2
    # Exact timeout boundary is still online; strictly older becomes stale.
    assert monitor.status(2.5)["MIC2"] == "online"
    assert monitor.status(2.5001)["MIC2"] == "stale"
    assert monitor.status(3.0)["MIC1"] == "online"
    assert monitor.status(3.0001)["MIC1"] == "stale"
    with pytest.raises(ValueError, match="unknown"):
        monitor.observe("BAD", 2.0)
    with pytest.raises(ValueError, match="now_s"):
        monitor.status(math.nan)
    with pytest.raises(ValueError, match="now_s"):
        monitor.observe("MIC1", math.nan)
