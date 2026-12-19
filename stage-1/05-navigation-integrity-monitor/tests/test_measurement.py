from __future__ import annotations

from typing import cast

import pytest
from nav_integrity.core.measurement import (
    MeasurementConfig,
    MeasurementGate,
    NavigationSample,
    SensorHealthConfig,
    SensorHealthMonitor,
    SensorKind,
    SensorSpec,
    validate_sensor_registry,
)


def _sample(
    *,
    sensor_id: str = "GNSS",
    kind: SensorKind = SensorKind.GNSS_POSITION,
    timestamp_s: float = 10.0,
    north: float = 1.0,
    east: float = 2.0,
    sigma: float = 1.0,
    quality: float = 0.9,
) -> NavigationSample:
    return NavigationSample(
        sensor_id=sensor_id,
        kind=kind,
        timestamp_s=timestamp_s,
        north=north,
        east=east,
        sigma=sigma,
        quality=quality,
    )


def test_navigation_sample_defaults_and_vector() -> None:
    sample = NavigationSample("GNSS", SensorKind.GNSS_POSITION, 5.0, 3.0, 4.0, 1.5)
    assert sample.quality == 1.0
    assert sample.vector().distance_to(sample.vector()) == 0.0


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"sensor_id": "  "}, "sensor_id must not be empty"),
        ({"kind": cast(SensorKind, "gnss_position")}, "kind must be a SensorKind"),
        ({"timestamp_s": float("nan")}, "timestamp_s must be finite"),
        ({"north": float("inf")}, "north must be finite"),
        ({"east": float("-inf")}, "east must be finite"),
        ({"sigma": 0.0}, "sigma must be positive"),
        ({"sigma": float("nan")}, "sigma must be finite"),
        ({"quality": 0.0}, "quality must be in"),
        ({"quality": 1.1}, "quality must be in"),
        ({"quality": float("nan")}, "quality must be finite"),
    ],
)
def test_navigation_sample_rejects_invalid_fields(kwargs: dict[str, object], message: str) -> None:
    arguments: dict[str, object] = {
        "sensor_id": "GNSS",
        "kind": SensorKind.GNSS_POSITION,
        "timestamp_s": 10.0,
        "north": 1.0,
        "east": 2.0,
        "sigma": 1.0,
        "quality": 0.9,
    }
    arguments.update(kwargs)
    with pytest.raises(ValueError, match=message):
        NavigationSample(**arguments)  # type: ignore[arg-type]


def test_sensor_spec_validates_id_and_kind() -> None:
    assert SensorSpec("GNSS", SensorKind.GNSS_POSITION).sensor_id == "GNSS"
    with pytest.raises(ValueError, match="sensor_id must not be empty"):
        SensorSpec(" ", SensorKind.GNSS_POSITION)
    with pytest.raises(ValueError, match="kind must be a SensorKind"):
        SensorSpec("GNSS", cast(SensorKind, "gnss_position"))


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"stale_after_s": 0.0}, "stale_after_s must be positive"),
        ({"stale_after_s": float("nan")}, "stale_after_s must be finite"),
        ({"future_tolerance_s": -0.1}, "future_tolerance_s must be non-negative"),
        ({"max_position_sigma_m": 0.0}, "max_position_sigma_m must be positive"),
        ({"max_velocity_sigma_mps": 0.0}, "max_velocity_sigma_mps must be positive"),
        ({"min_quality": 0.0}, "min_quality must be in"),
        ({"min_quality": 1.5}, "min_quality must be in"),
    ],
)
def test_measurement_config_rejects_invalid_limits(kwargs: dict[str, float], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        MeasurementConfig(**kwargs)


def _gate() -> MeasurementGate:
    return MeasurementGate(
        {
            "GNSS": SensorSpec("GNSS", SensorKind.GNSS_POSITION),
            "ODOM": SensorSpec("ODOM", SensorKind.ODOMETRY_VELOCITY),
        }
    )


def test_gate_accepts_valid_position_and_velocity_samples() -> None:
    result = _gate().filter(
        [
            _sample(timestamp_s=10.0),
            _sample(
                sensor_id="ODOM",
                kind=SensorKind.ODOMETRY_VELOCITY,
                timestamp_s=10.0,
                sigma=0.2,
            ),
        ],
        10.0,
    )
    assert len(result.accepted) == 2
    assert result.rejected == ()


def test_gate_rejection_reasons_and_precedence() -> None:
    result = _gate().filter(
        [
            _sample(sensor_id="UNKNOWN", timestamp_s=100.0, sigma=100.0, quality=0.1),
            _sample(kind=SensorKind.ODOMETRY_VELOCITY),
            _sample(timestamp_s=10.5),
            _sample(timestamp_s=8.0),
            _sample(sigma=9.0),
            _sample(
                sensor_id="ODOM",
                kind=SensorKind.ODOMETRY_VELOCITY,
                sigma=2.0,
            ),
            _sample(quality=0.1),
        ],
        10.0,
    )
    assert result.accepted == ()
    assert [item.reason for item in result.rejected] == [
        "sensor-unknown",
        "kind-mismatch",
        "timestamp-in-future",
        "measurement-stale",
        "sigma-too-large",
        "sigma-too-large",
        "quality-too-low",
    ]


def test_gate_future_tolerance_and_quality_boundary_are_inclusive() -> None:
    gate = MeasurementGate(
        {"GNSS": SensorSpec("GNSS", SensorKind.GNSS_POSITION)},
        MeasurementConfig(future_tolerance_s=0.5, min_quality=0.25),
    )
    result = gate.filter(
        [_sample(timestamp_s=10.5, quality=0.25)],
        10.0,
    )
    assert len(result.accepted) == 1


def test_gate_rejects_everything_when_clock_is_invalid() -> None:
    result = _gate().filter([_sample(), _sample(sensor_id="ODOM")], float("nan"))
    assert result.accepted == ()
    assert [item.reason for item in result.rejected] == ["clock-invalid", "clock-invalid"]


def test_gate_requires_at_least_one_sensor() -> None:
    with pytest.raises(ValueError, match="at least one sensor"):
        MeasurementGate({})


def test_validate_sensor_registry_accepts_unique_sources() -> None:
    registry = validate_sensor_registry(
        [
            SensorSpec("GNSS", SensorKind.GNSS_POSITION),
            SensorSpec("ODOM", SensorKind.ODOMETRY_VELOCITY),
        ]
    )
    assert list(registry) == ["GNSS", "ODOM"]


def test_validate_sensor_registry_rejects_duplicates_empty_and_missing_position() -> None:
    with pytest.raises(ValueError, match="duplicate sensor_id"):
        validate_sensor_registry(
            [
                SensorSpec("GNSS", SensorKind.GNSS_POSITION),
                SensorSpec("GNSS", SensorKind.GNSS_POSITION),
            ]
        )
    with pytest.raises(ValueError, match="at least one sensor"):
        validate_sensor_registry([])
    with pytest.raises(ValueError, match="GNSS_POSITION sensor is required"):
        validate_sensor_registry([SensorSpec("ODOM", SensorKind.ODOMETRY_VELOCITY)])


def test_sensor_health_config_validation() -> None:
    assert SensorHealthConfig(3.0).sensor_timeout_s == 3.0
    with pytest.raises(ValueError, match="sensor_timeout_s must be positive"):
        SensorHealthConfig(0.0)
    with pytest.raises(ValueError, match="sensor_timeout_s must be finite"):
        SensorHealthConfig(float("inf"))


def test_sensor_health_tracks_unknown_online_stale_and_count() -> None:
    health = SensorHealthMonitor(
        {
            "GNSS": SensorSpec("GNSS", SensorKind.GNSS_POSITION),
            "ODOM": SensorSpec("ODOM", SensorKind.ODOMETRY_VELOCITY),
        },
        SensorHealthConfig(sensor_timeout_s=2.0),
    )
    assert health.status(0.0) == {"GNSS": "unknown", "ODOM": "unknown"}
    health.observe("GNSS", 10.0)
    health.observe("ODOM", 10.5)
    assert health.status(11.0) == {"GNSS": "online", "ODOM": "online"}
    assert health.online_ids(11.0) == ("GNSS", "ODOM")
    assert health.online_count(11.0) == 2
    assert health.status(12.1) == {"GNSS": "stale", "ODOM": "online"}
    assert health.online_count(12.1) == 1


def test_sensor_health_rejects_unknown_sensor_movement_and_bad_clock() -> None:
    health = SensorHealthMonitor({"GNSS": SensorSpec("GNSS", SensorKind.GNSS_POSITION)})
    with pytest.raises(ValueError, match="unknown sensor_id"):
        health.observe("ODOM", 1.0)
    health.observe("GNSS", 2.0)
    with pytest.raises(ValueError, match="moved backwards"):
        health.observe("GNSS", 1.0)
    with pytest.raises(ValueError, match="now_s must be finite"):
        health.status(float("nan"))


def test_gate_staleness_and_sigma_limits_are_strict_boundaries() -> None:
    gate = MeasurementGate(
        {
            "GNSS": SensorSpec("GNSS", SensorKind.GNSS_POSITION),
            "ODOM": SensorSpec("ODOM", SensorKind.ODOMETRY_VELOCITY),
        },
        MeasurementConfig(
            stale_after_s=0.75,
            max_position_sigma_m=2.0,
            max_velocity_sigma_mps=0.5,
        ),
    )
    result = gate.filter(
        [
            _sample(timestamp_s=9.25, sigma=2.0),
            _sample(
                sensor_id="ODOM",
                kind=SensorKind.ODOMETRY_VELOCITY,
                timestamp_s=9.25,
                sigma=0.5,
            ),
        ],
        10.0,
    )
    assert len(result.accepted) == 2
    assert result.rejected == ()

    just_over = gate.filter(
        [
            _sample(timestamp_s=9.249, sigma=2.0),
            _sample(timestamp_s=9.25, sigma=2.001),
            _sample(
                sensor_id="ODOM",
                kind=SensorKind.ODOMETRY_VELOCITY,
                timestamp_s=9.25,
                sigma=0.501,
            ),
        ],
        10.0,
    )
    assert just_over.accepted == ()
    assert [item.reason for item in just_over.rejected] == [
        "measurement-stale",
        "sigma-too-large",
        "sigma-too-large",
    ]


def test_gate_preserves_rejected_sample_identity() -> None:
    sample = _sample(sensor_id="UNKNOWN")
    result = _gate().filter([sample], 10.0)
    assert result.rejected[0].sample is sample


def test_sensor_health_allows_equal_timestamps_and_status_ages() -> None:
    health = SensorHealthMonitor(
        {"GNSS": SensorSpec("GNSS", SensorKind.GNSS_POSITION)},
        SensorHealthConfig(sensor_timeout_s=2.0),
    )
    health.observe("GNSS", 2.0)
    health.observe("GNSS", 2.0)
    assert health.status(2.0) == {"GNSS": "online"}
    assert health.status(4.0) == {"GNSS": "online"}
    assert health.status(4.001) == {"GNSS": "stale"}


def test_measurement_config_accepts_inclusive_quality_and_unit_sigma_limits() -> None:
    config = MeasurementConfig(max_position_sigma_m=1.0, min_quality=1.0)
    assert config.max_position_sigma_m == 1.0
    assert config.min_quality == 1.0
