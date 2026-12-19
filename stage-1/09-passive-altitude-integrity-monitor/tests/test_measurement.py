from __future__ import annotations

import math

import pytest
from altitude_integrity.adapters import default_channel_ids
from altitude_integrity.core.measurement import (
    AltitudeMeasurementGate,
    AltitudeObservation,
    MeasurementConfig,
    RejectedAltitudeMeasurement,
    SourceHealthConfig,
    SourceHealthMonitor,
    validate_channel_ids,
)


def _sample(**kwargs: object) -> AltitudeObservation:
    values: dict[str, object] = {
        "node_id": "BAR1",
        "timestamp_s": 10.0,
        "altitude_m": 120.0,
        "uncertainty_m": 0.4,
        "quality": 0.99,
    }
    values.update(kwargs)
    return AltitudeObservation(**values)  # type: ignore[arg-type]


def _gate(config: MeasurementConfig | None = None) -> AltitudeMeasurementGate:
    return AltitudeMeasurementGate(default_channel_ids(), config)


def test_altitude_observation_defaults_and_coerces_finite_numbers() -> None:
    sample = AltitudeObservation(" BAR1 ", 1, 120, 0.5, 1)
    assert sample.node_id == "BAR1"
    assert sample.timestamp_s == 1.0
    assert sample.altitude_m == 120.0
    assert sample.uncertainty_m == 0.5
    assert sample.quality == 1.0
    assert isinstance(sample.timestamp_s, float)
    assert isinstance(sample.altitude_m, float)
    assert isinstance(sample.uncertainty_m, float)
    default_quality = AltitudeObservation("BAR1", 0.0, 120.0, 0.5)
    assert default_quality.quality == 1.0


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"node_id": ""}, "node_id"),
        ({"node_id": "  "}, "node_id"),
        ({"node_id": 1}, "node_id"),
        ({"timestamp_s": math.inf}, "timestamp_s"),
        ({"timestamp_s": math.nan}, "timestamp_s"),
        ({"timestamp_s": True}, "timestamp_s"),
        ({"altitude_m": math.inf}, "altitude_m"),
        ({"altitude_m": "120.0"}, "altitude_m"),
        ({"altitude_m": math.nan}, "altitude_m"),
        ({"altitude_m": True}, "altitude_m"),
        ({"uncertainty_m": math.nan}, "uncertainty_m"),
        ({"uncertainty_m": 0.0}, "uncertainty_m"),
        ({"uncertainty_m": -1.0}, "uncertainty_m"),
        ({"uncertainty_m": "0.5"}, "uncertainty_m"),
        ({"quality": math.nan}, "quality"),
        ({"quality": 0.0}, "quality"),
        ({"quality": 1.01}, "quality"),
    ],
)
def test_altitude_observation_rejects_invalid_fields(
    kwargs: dict[str, object], message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        _sample(**kwargs)


def test_measurement_config_validates() -> None:
    config = MeasurementConfig(
        stale_after_s=1,
        future_tolerance_s=0,
        max_uncertainty_m=2.5,
        min_quality=1,
        min_altitude_m=-20,
        max_altitude_m=500,
    )
    assert config.stale_after_s == 1.0
    assert config.future_tolerance_s == 0.0
    assert config.max_uncertainty_m == 2.5
    assert config.min_quality == 1.0
    assert config.min_altitude_m == -20.0
    assert config.max_altitude_m == 500.0
    for kwargs, message in (
        ({"stale_after_s": 0.0}, "stale_after_s"),
        ({"stale_after_s": math.nan}, "stale_after_s"),
        ({"future_tolerance_s": -0.1}, "future_tolerance_s"),
        ({"future_tolerance_s": math.inf}, "future_tolerance_s"),
        ({"max_uncertainty_m": 0.0}, "max_uncertainty_m"),
        ({"max_uncertainty_m": math.inf}, "max_uncertainty_m"),
        ({"min_quality": 0.0}, "min_quality"),
        ({"min_quality": 1.1}, "min_quality"),
        ({"min_quality": math.nan}, "min_quality"),
        ({"min_altitude_m": math.nan}, "min_altitude_m"),
        ({"min_altitude_m": math.inf}, "min_altitude_m"),
        ({"max_altitude_m": math.nan}, "max_altitude_m"),
        ({"max_altitude_m": math.inf}, "max_altitude_m"),
        ({"min_altitude_m": 0.0, "max_altitude_m": 0.0}, "max_altitude_m"),
        ({"min_altitude_m": 10.0, "max_altitude_m": 5.0}, "max_altitude_m"),
    ):
        with pytest.raises(ValueError, match=message):
            MeasurementConfig(**kwargs)


def test_rejected_measurement_rejects_empty_reason() -> None:
    with pytest.raises(ValueError, match="reason"):
        RejectedAltitudeMeasurement(_sample(), "  ")


def test_validate_channel_ids() -> None:
    assert validate_channel_ids(["BAR1", " BAR2 "]) == ("BAR1", "BAR2")
    assert validate_channel_ids(("BAR0", "BAR1", "BAR2"), minimum=3) == (
        "BAR0",
        "BAR1",
        "BAR2",
    )
    with pytest.raises(ValueError, match="minimum"):
        validate_channel_ids(["BAR0"], minimum=0)
    with pytest.raises(ValueError, match="minimum"):
        validate_channel_ids(["BAR0"], minimum=True)
    with pytest.raises(ValueError, match="empty"):
        validate_channel_ids(["BAR0", " "])
    with pytest.raises(ValueError, match="empty"):
        validate_channel_ids([1])  # type: ignore[list-item]
    with pytest.raises(ValueError, match="duplicate"):
        validate_channel_ids(["BAR0", "BAR0"])
    with pytest.raises(ValueError, match="at least 3"):
        validate_channel_ids(["BAR0", "BAR1"], minimum=3)


def test_gate_properties_and_validation() -> None:
    gate = _gate()
    assert gate.channel_ids == default_channel_ids()
    assert gate.config == MeasurementConfig()
    with pytest.raises(ValueError, match="at least 3"):
        AltitudeMeasurementGate(("BAR0", "BAR1"))


def test_gate_accepts_healthy_observation_and_boundaries() -> None:
    config = MeasurementConfig(
        stale_after_s=1.0,
        future_tolerance_s=0.1,
        max_uncertainty_m=0.5,
        min_quality=0.25,
        min_altitude_m=0.0,
        max_altitude_m=500.0,
    )
    gate = _gate(config)
    healthy = _sample(timestamp_s=10.0, uncertainty_m=0.5, quality=0.25)
    result = gate.filter([healthy], 10.0)
    assert result.accepted == (healthy,)
    assert result.rejected == ()
    stale_boundary = gate.filter([_sample(timestamp_s=9.0)], 10.0)
    assert stale_boundary.accepted == (_sample(timestamp_s=9.0),)
    future_boundary = gate.filter([_sample(timestamp_s=10.1)], 10.0)
    assert future_boundary.accepted == (_sample(timestamp_s=10.1),)
    min_altitude = gate.filter([_sample(altitude_m=0.0)], 10.0)
    assert min_altitude.accepted == (_sample(altitude_m=0.0),)
    max_altitude = gate.filter([_sample(altitude_m=500.0)], 10.0)
    assert max_altitude.accepted == (_sample(altitude_m=500.0),)


@pytest.mark.parametrize(
    ("sample", "reason"),
    [
        (_sample(timestamp_s=11.0), "measurement-future"),
        (_sample(timestamp_s=8.99), "measurement-stale"),
        (_sample(uncertainty_m=0.51), "uncertainty-too-large"),
        (_sample(quality=0.24), "quality-too-low"),
        (_sample(node_id="BAR9"), "channel-unknown"),
        (_sample(altitude_m=-0.1), "altitude-out-of-range"),
        (_sample(altitude_m=500.1), "altitude-out-of-range"),
    ],
)
def test_gate_rejects_samples_with_stable_reasons(sample: AltitudeObservation, reason: str) -> None:
    config = MeasurementConfig(
        stale_after_s=1.0,
        future_tolerance_s=0.0,
        max_uncertainty_m=0.5,
        min_quality=0.25,
        min_altitude_m=0.0,
        max_altitude_m=500.0,
    )
    gate = _gate(config)
    result = gate.filter([sample], 10.0)
    assert result.accepted == ()
    assert result.rejected == (RejectedAltitudeMeasurement(sample, reason),)


def test_gate_rejects_duplicate_channels_after_membership() -> None:
    gate = _gate(MeasurementConfig(stale_after_s=0.5))
    first = _sample(node_id="BAR1", timestamp_s=1.0)
    duplicate = _sample(node_id="BAR1", timestamp_s=10.0)
    result = gate.filter([first, duplicate], 10.0)
    assert result.accepted == ()
    assert [item.reason for item in result.rejected] == [
        "measurement-stale",
        "duplicate-channel",
    ]
    unknown = _sample(node_id="BAD")
    unknown_result = gate.filter([unknown, unknown], 10.0)
    assert [item.reason for item in unknown_result.rejected] == [
        "channel-unknown",
        "channel-unknown",
    ]


def test_gate_rejects_all_samples_when_clock_is_invalid() -> None:
    gate = _gate()
    samples = [_sample(node_id="BAR0"), _sample(node_id="BAR1")]
    for now_s in (math.nan, math.inf, True, "now"):
        result = gate.filter(samples, now_s)  # type: ignore[arg-type]
        assert result.accepted == ()
        assert result.rejected == tuple(
            RejectedAltitudeMeasurement(sample, "clock-invalid") for sample in samples
        )


def test_gate_preserves_order_and_splits_mixed_batch() -> None:
    gate = _gate()
    good1 = _sample(node_id="BAR0")
    bad = _sample(node_id="BAR1", quality=0.1)
    good2 = _sample(node_id="BAR2")
    result = gate.filter([good1, bad, good2], 10.0)
    assert result.accepted == (good1, good2)
    assert result.rejected == (RejectedAltitudeMeasurement(bad, "quality-too-low"),)


def test_source_health_config_and_channel_validation() -> None:
    config = SourceHealthConfig(source_timeout_s=1)
    assert config.source_timeout_s == 1.0
    for kwargs, message in (
        ({"source_timeout_s": 0.0}, "positive"),
        ({"source_timeout_s": math.nan}, "finite"),
        ({"source_timeout_s": math.inf}, "finite"),
    ):
        with pytest.raises(ValueError, match=message):
            SourceHealthConfig(**kwargs)
    with pytest.raises(ValueError, match="at least one channel"):
        SourceHealthMonitor([])
    with pytest.raises(ValueError, match="duplicate"):
        SourceHealthMonitor(["BAR1", "BAR1"])
    with pytest.raises(ValueError, match="empty"):
        SourceHealthMonitor([""])


def test_source_health_monitor_accepts_strings_and_named_objects() -> None:
    class Channel:
        def __init__(self, node_id: str) -> None:
            self.node_id = node_id

    monitor = SourceHealthMonitor(
        [Channel("BAR1"), Channel("BAR2")],
        SourceHealthConfig(source_timeout_s=1.0),
    )
    assert monitor.channel_ids == ("BAR1", "BAR2")
    assert monitor.status(0.0) == {"BAR1": "unknown", "BAR2": "unknown"}
    assert monitor.online_ids(0.0) == ()
    assert monitor.online_count(0.0) == 0


def test_source_health_monitor_tracks_online_stale_and_order() -> None:
    monitor = SourceHealthMonitor(
        ["BAR0", "BAR1", "BAR2"], SourceHealthConfig(source_timeout_s=1.0)
    )
    monitor.observe("BAR0", 2.0)
    monitor.observe("BAR1", 1.5)
    monitor.observe("BAR0", 2.0)
    with pytest.raises(ValueError, match="backwards"):
        monitor.observe("BAR0", 1.9)
    assert monitor.status(2.0) == {"BAR0": "online", "BAR1": "online", "BAR2": "unknown"}
    assert monitor.online_ids(2.0) == ("BAR0", "BAR1")
    assert monitor.online_count(2.0) == 2
    assert monitor.status(2.5)["BAR1"] == "online"
    assert monitor.status(2.5001)["BAR1"] == "stale"
    assert monitor.status(3.0)["BAR0"] == "online"
    assert monitor.status(3.0001)["BAR0"] == "stale"
    with pytest.raises(ValueError, match="unknown"):
        monitor.observe("BAD", 2.0)
    with pytest.raises(ValueError, match="now_s"):
        monitor.status(math.nan)
    with pytest.raises(ValueError, match="now_s"):
        monitor.observe("BAR0", math.nan)
