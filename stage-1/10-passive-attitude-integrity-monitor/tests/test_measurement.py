from __future__ import annotations

import math

import pytest
from attitude_integrity.adapters import default_channel_ids
from attitude_integrity.core.measurement import (
    AttitudeMeasurementGate,
    AttitudeObservation,
    MeasurementConfig,
    RejectedAttitudeMeasurement,
    SourceHealthConfig,
    SourceHealthMonitor,
    validate_channel_ids,
)


def _sample(**kwargs: object) -> AttitudeObservation:
    values: dict[str, object] = {
        "node_id": "IMU1",
        "timestamp_s": 10.0,
        "roll_rad": 0.1,
        "pitch_rad": -0.05,
        "yaw_rad": 0.2,
        "uncertainty_rad": 0.02,
        "quality": 0.99,
    }
    values.update(kwargs)
    return AttitudeObservation(**values)  # type: ignore[arg-type]


def _gate(config: MeasurementConfig | None = None) -> AttitudeMeasurementGate:
    return AttitudeMeasurementGate(default_channel_ids(), config)


def test_attitude_observation_defaults_and_coerces_finite_numbers() -> None:
    sample = AttitudeObservation(" IMU1 ", 1, 0.1, -0.05, 0.2, 0.02, 1)
    assert sample.node_id == "IMU1"
    assert sample.timestamp_s == 1.0
    assert sample.roll_rad == 0.1
    assert sample.pitch_rad == -0.05
    assert sample.yaw_rad == pytest.approx(0.2)
    assert sample.uncertainty_rad == 0.02
    assert sample.quality == 1.0
    assert isinstance(sample.timestamp_s, float)
    assert isinstance(sample.roll_rad, float)
    assert isinstance(sample.pitch_rad, float)
    assert isinstance(sample.yaw_rad, float)
    assert isinstance(sample.uncertainty_rad, float)
    default_quality = AttitudeObservation("IMU1", 0.0, 0.0, 0.0, 0.0, 0.02)
    assert default_quality.quality == 1.0
    assert sample.yaw_rad != 0.0
    wrapped = AttitudeObservation("IMU1", 0.0, 0.0, 0.0, 2.0 * math.pi + 0.3, 0.02)
    assert wrapped.yaw_rad == pytest.approx(0.3)
    boundary = AttitudeObservation("IMU1", 0.0, 0.0, 0.0, math.pi, 0.02)
    assert boundary.yaw_rad == pytest.approx(-math.pi)


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"node_id": ""}, "node_id"),
        ({"node_id": "  "}, "node_id"),
        ({"node_id": 1}, "node_id"),
        ({"timestamp_s": math.inf}, "timestamp_s"),
        ({"timestamp_s": math.nan}, "timestamp_s"),
        ({"timestamp_s": True}, "timestamp_s"),
        ({"roll_rad": math.inf}, "roll_rad"),
        ({"roll_rad": "0.1"}, "roll_rad"),
        ({"roll_rad": math.nan}, "roll_rad"),
        ({"roll_rad": True}, "roll_rad"),
        ({"pitch_rad": math.inf}, "pitch_rad"),
        ({"pitch_rad": "0.0"}, "pitch_rad"),
        ({"pitch_rad": math.nan}, "pitch_rad"),
        ({"yaw_rad": math.inf}, "yaw_rad"),
        ({"yaw_rad": "0.2"}, "yaw_rad"),
        ({"yaw_rad": math.nan}, "yaw_rad"),
        ({"yaw_rad": True}, "yaw_rad"),
        ({"uncertainty_rad": math.nan}, "uncertainty_rad"),
        ({"uncertainty_rad": 0.0}, "uncertainty_rad"),
        ({"uncertainty_rad": -1.0}, "uncertainty_rad"),
        ({"uncertainty_rad": "0.5"}, "uncertainty_rad"),
        ({"quality": math.nan}, "quality"),
        ({"quality": 0.0}, "quality"),
        ({"quality": 1.01}, "quality"),
    ],
)
def test_attitude_observation_rejects_invalid_fields(
    kwargs: dict[str, object], message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        _sample(**kwargs)


def test_measurement_config_validates() -> None:
    config = MeasurementConfig(
        stale_after_s=1,
        future_tolerance_s=0,
        max_uncertainty_rad=0.5,
        min_quality=1,
        min_roll_rad=-2.0,
        max_roll_rad=2.0,
        min_pitch_rad=-1.0,
        max_pitch_rad=1.0,
    )
    assert config.stale_after_s == 1.0
    assert config.future_tolerance_s == 0.0
    assert config.max_uncertainty_rad == 0.5
    assert config.min_quality == 1.0
    assert config.min_roll_rad == -2.0
    assert config.max_roll_rad == 2.0
    assert config.min_pitch_rad == -1.0
    assert config.max_pitch_rad == 1.0
    for kwargs, message in (
        ({"stale_after_s": 0.0}, "stale_after_s"),
        ({"stale_after_s": math.nan}, "stale_after_s"),
        ({"future_tolerance_s": -0.1}, "future_tolerance_s"),
        ({"future_tolerance_s": math.inf}, "future_tolerance_s"),
        ({"max_uncertainty_rad": 0.0}, "max_uncertainty_rad"),
        ({"max_uncertainty_rad": math.inf}, "max_uncertainty_rad"),
        ({"min_quality": 0.0}, "min_quality"),
        ({"min_quality": 1.1}, "min_quality"),
        ({"min_quality": math.nan}, "min_quality"),
        ({"min_roll_rad": math.nan}, "min_roll_rad"),
        ({"max_roll_rad": math.inf}, "max_roll_rad"),
        ({"min_roll_rad": 1.0, "max_roll_rad": 1.0}, "max_roll_rad"),
        ({"min_roll_rad": -4.0}, "roll bounds"),
        ({"max_roll_rad": 4.0}, "roll bounds"),
        ({"min_pitch_rad": math.nan}, "min_pitch_rad"),
        ({"max_pitch_rad": math.inf}, "max_pitch_rad"),
        ({"min_pitch_rad": 0.5, "max_pitch_rad": 0.5}, "max_pitch_rad"),
        ({"min_pitch_rad": -2.0}, "pitch bounds"),
        ({"max_pitch_rad": 2.0}, "pitch bounds"),
    ):
        with pytest.raises(ValueError, match=message):
            MeasurementConfig(**kwargs)


def test_rejected_measurement_rejects_empty_reason() -> None:
    with pytest.raises(ValueError, match="reason"):
        RejectedAttitudeMeasurement(_sample(), "  ")


def test_validate_channel_ids() -> None:
    assert validate_channel_ids(["IMU1", " IMU2 "]) == ("IMU1", "IMU2")
    assert validate_channel_ids(("IMU0", "IMU1", "IMU2"), minimum=3) == (
        "IMU0",
        "IMU1",
        "IMU2",
    )
    with pytest.raises(ValueError, match="minimum"):
        validate_channel_ids(["IMU0"], minimum=0)
    with pytest.raises(ValueError, match="minimum"):
        validate_channel_ids(["IMU0"], minimum=True)
    with pytest.raises(ValueError, match="empty"):
        validate_channel_ids(["IMU0", " "])
    with pytest.raises(ValueError, match="empty"):
        validate_channel_ids([1])  # type: ignore[list-item]
    with pytest.raises(ValueError, match="duplicate"):
        validate_channel_ids(["IMU0", "IMU0"])
    with pytest.raises(ValueError, match="at least 3"):
        validate_channel_ids(["IMU0", "IMU1"], minimum=3)


def test_gate_properties_and_validation() -> None:
    gate = _gate()
    assert gate.channel_ids == default_channel_ids()
    assert gate.config == MeasurementConfig()
    with pytest.raises(ValueError, match="at least 3"):
        AttitudeMeasurementGate(("IMU0", "IMU1"))


def test_gate_accepts_healthy_observation_and_boundaries() -> None:
    config = MeasurementConfig(
        stale_after_s=1.0,
        future_tolerance_s=0.1,
        max_uncertainty_rad=0.5,
        min_quality=0.25,
        min_roll_rad=-1.0,
        max_roll_rad=1.0,
        min_pitch_rad=-0.5,
        max_pitch_rad=0.5,
    )
    gate = _gate(config)
    healthy = _sample(timestamp_s=10.0, uncertainty_rad=0.5, quality=0.25)
    result = gate.filter([healthy], 10.0)
    assert result.accepted == (healthy,)
    assert result.rejected == ()
    stale_boundary = gate.filter([_sample(timestamp_s=9.0)], 10.0)
    assert stale_boundary.accepted == (_sample(timestamp_s=9.0),)
    future_boundary = gate.filter([_sample(timestamp_s=10.1)], 10.0)
    assert future_boundary.accepted == (_sample(timestamp_s=10.1),)
    for roll, pitch in ((-1.0, 0.0), (1.0, 0.0), (0.0, -0.5), (0.0, 0.5)):
        boundary_sample = _sample(roll_rad=roll, pitch_rad=pitch)
        assert gate.filter([boundary_sample], 10.0).accepted == (boundary_sample,)


@pytest.mark.parametrize(
    ("sample", "reason"),
    [
        (_sample(timestamp_s=11.0), "measurement-future"),
        (_sample(timestamp_s=8.99), "measurement-stale"),
        (_sample(uncertainty_rad=0.51), "uncertainty-too-large"),
        (_sample(quality=0.24), "quality-too-low"),
        (_sample(node_id="IMU9"), "channel-unknown"),
        (_sample(roll_rad=-1.01), "attitude-out-of-range"),
        (_sample(roll_rad=1.01), "attitude-out-of-range"),
        (_sample(pitch_rad=-0.51), "attitude-out-of-range"),
        (_sample(pitch_rad=0.51), "attitude-out-of-range"),
    ],
)
def test_gate_rejects_samples_with_stable_reasons(sample: AttitudeObservation, reason: str) -> None:
    config = MeasurementConfig(
        stale_after_s=1.0,
        future_tolerance_s=0.0,
        max_uncertainty_rad=0.5,
        min_quality=0.25,
        min_roll_rad=-1.0,
        max_roll_rad=1.0,
        min_pitch_rad=-0.5,
        max_pitch_rad=0.5,
    )
    gate = _gate(config)
    result = gate.filter([sample], 10.0)
    assert result.accepted == ()
    assert result.rejected == (RejectedAttitudeMeasurement(sample, reason),)


def test_gate_rejects_duplicate_channels_after_membership() -> None:
    gate = _gate(MeasurementConfig(stale_after_s=0.5))
    first = _sample(node_id="IMU1", timestamp_s=1.0)
    duplicate = _sample(node_id="IMU1", timestamp_s=10.0)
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
    samples = [_sample(node_id="IMU0"), _sample(node_id="IMU1")]
    for now_s in (math.nan, math.inf, True, "now"):
        result = gate.filter(samples, now_s)  # type: ignore[arg-type]
        assert result.accepted == ()
        assert result.rejected == tuple(
            RejectedAttitudeMeasurement(sample, "clock-invalid") for sample in samples
        )


def test_gate_preserves_order_and_splits_mixed_batch() -> None:
    gate = _gate()
    good1 = _sample(node_id="IMU0")
    bad = _sample(node_id="IMU1", quality=0.1)
    good2 = _sample(node_id="IMU2")
    result = gate.filter([good1, bad, good2], 10.0)
    assert result.accepted == (good1, good2)
    assert result.rejected == (RejectedAttitudeMeasurement(bad, "quality-too-low"),)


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
        SourceHealthMonitor(["IMU1", "IMU1"])
    with pytest.raises(ValueError, match="empty"):
        SourceHealthMonitor([""])


def test_source_health_monitor_accepts_strings_and_named_objects() -> None:
    class Channel:
        def __init__(self, node_id: str) -> None:
            self.node_id = node_id

    monitor = SourceHealthMonitor(
        [Channel("IMU1"), Channel("IMU2")],
        SourceHealthConfig(source_timeout_s=1.0),
    )
    assert monitor.channel_ids == ("IMU1", "IMU2")
    assert monitor.status(0.0) == {"IMU1": "unknown", "IMU2": "unknown"}
    assert monitor.online_ids(0.0) == ()
    assert monitor.online_count(0.0) == 0


def test_source_health_monitor_tracks_online_stale_and_order() -> None:
    monitor = SourceHealthMonitor(
        ["IMU0", "IMU1", "IMU2"], SourceHealthConfig(source_timeout_s=1.0)
    )
    monitor.observe("IMU0", 2.0)
    monitor.observe("IMU1", 1.5)
    monitor.observe("IMU0", 2.0)
    with pytest.raises(ValueError, match="backwards"):
        monitor.observe("IMU0", 1.9)
    assert monitor.status(2.0) == {"IMU0": "online", "IMU1": "online", "IMU2": "unknown"}
    assert monitor.online_ids(2.0) == ("IMU0", "IMU1")
    assert monitor.online_count(2.0) == 2
    assert monitor.status(2.5)["IMU1"] == "online"
    assert monitor.status(2.5001)["IMU1"] == "stale"
    assert monitor.status(3.0)["IMU0"] == "online"
    assert monitor.status(3.0001)["IMU0"] == "stale"
    with pytest.raises(ValueError, match="unknown"):
        monitor.observe("BAD", 2.0)
    with pytest.raises(ValueError, match="now_s"):
        monitor.status(math.nan)
    with pytest.raises(ValueError, match="now_s"):
        monitor.observe("IMU0", math.nan)
