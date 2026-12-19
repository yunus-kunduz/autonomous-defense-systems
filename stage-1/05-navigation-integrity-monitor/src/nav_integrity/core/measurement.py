"""Sensor registry, gated navigation measurements, and source health monitoring.

The module is read-only: it validates measurements and reports source health, with no
control command, actuator output, radio interface, or hardware access.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from enum import Enum

from .geometry import Vector2, require_finite


class SensorKind(str, Enum):
    """Supported passive navigation measurement kinds."""

    GNSS_POSITION = "gnss_position"
    ODOMETRY_VELOCITY = "odometry_velocity"


@dataclass(frozen=True)
class SensorSpec:
    """A configured navigation source and the kind of measurement it may publish."""

    sensor_id: str
    kind: SensorKind

    def __post_init__(self) -> None:
        if not self.sensor_id.strip():
            raise ValueError("sensor_id must not be empty")
        if not isinstance(self.kind, SensorKind):
            raise ValueError("kind must be a SensorKind")


@dataclass(frozen=True)
class NavigationSample:
    """One timestamped planar position or velocity measurement.

    For ``GNSS_POSITION`` the vector is north/east position in metres and ``sigma`` is in
    metres. For ``ODOMETRY_VELOCITY`` the vector is north/east velocity in metres per
    second and ``sigma`` is in metres per second.
    """

    sensor_id: str
    kind: SensorKind
    timestamp_s: float
    north: float
    east: float
    sigma: float
    quality: float = 1.0

    def __post_init__(self) -> None:
        if not self.sensor_id.strip():
            raise ValueError("sensor_id must not be empty")
        if not isinstance(self.kind, SensorKind):
            raise ValueError("kind must be a SensorKind")
        timestamp = require_finite(self.timestamp_s, "timestamp_s")
        north = require_finite(self.north, "north")
        east = require_finite(self.east, "east")
        sigma = require_finite(self.sigma, "sigma")
        quality = require_finite(self.quality, "quality")
        if sigma <= 0.0:
            raise ValueError("sigma must be positive")
        if not 0.0 < quality <= 1.0:
            raise ValueError("quality must be in (0, 1]")
        object.__setattr__(self, "timestamp_s", timestamp)
        object.__setattr__(self, "north", north)
        object.__setattr__(self, "east", east)
        object.__setattr__(self, "sigma", sigma)
        object.__setattr__(self, "quality", quality)

    def vector(self) -> Vector2:
        return Vector2(self.north, self.east)


@dataclass(frozen=True)
class MeasurementConfig:
    """Validation limits applied before a navigation measurement reaches the filter."""

    stale_after_s: float = 0.75
    future_tolerance_s: float = 0.0
    max_position_sigma_m: float = 8.0
    max_velocity_sigma_mps: float = 1.0
    min_quality: float = 0.25

    def __post_init__(self) -> None:
        stale = require_finite(self.stale_after_s, "stale_after_s")
        future = require_finite(self.future_tolerance_s, "future_tolerance_s")
        max_pos = require_finite(self.max_position_sigma_m, "max_position_sigma_m")
        max_vel = require_finite(self.max_velocity_sigma_mps, "max_velocity_sigma_mps")
        quality = require_finite(self.min_quality, "min_quality")
        if stale <= 0.0:
            raise ValueError("stale_after_s must be positive")
        if future < 0.0:
            raise ValueError("future_tolerance_s must be non-negative")
        if max_pos <= 0.0:
            raise ValueError("max_position_sigma_m must be positive")
        if max_vel <= 0.0:
            raise ValueError("max_velocity_sigma_mps must be positive")
        if not 0.0 < quality <= 1.0:
            raise ValueError("min_quality must be in (0, 1]")
        object.__setattr__(self, "stale_after_s", stale)
        object.__setattr__(self, "future_tolerance_s", future)
        object.__setattr__(self, "max_position_sigma_m", max_pos)
        object.__setattr__(self, "max_velocity_sigma_mps", max_vel)
        object.__setattr__(self, "min_quality", quality)


@dataclass(frozen=True)
class RejectedMeasurement:
    """A sample rejected by the gate or integrity monitor with a stable reason code."""

    sample: NavigationSample
    reason: str


@dataclass(frozen=True)
class MeasurementGateResult:
    """Accepted and rejected samples for one scan."""

    accepted: tuple[NavigationSample, ...]
    rejected: tuple[RejectedMeasurement, ...]


class MeasurementGate:
    """Filter samples by sensor registry, kind, freshness, sigma, and quality."""

    def __init__(
        self,
        sensors: Mapping[str, SensorSpec],
        config: MeasurementConfig | None = None,
    ) -> None:
        if not sensors:
            raise ValueError("at least one sensor must be configured")
        self._sensors = dict(sensors)
        self._config = config if config is not None else MeasurementConfig()

    @property
    def sensors(self) -> Mapping[str, SensorSpec]:
        return self._sensors

    @property
    def config(self) -> MeasurementConfig:
        return self._config

    def filter(self, samples: Iterable[NavigationSample], now_s: float) -> MeasurementGateResult:
        accepted: list[NavigationSample] = []
        rejected: list[RejectedMeasurement] = []
        try:
            now = require_finite(now_s, "now_s")
        except ValueError:
            for sample in samples:
                rejected.append(RejectedMeasurement(sample, "clock-invalid"))
            return MeasurementGateResult(tuple(accepted), tuple(rejected))

        for sample in samples:
            spec = self._sensors.get(sample.sensor_id)
            reason: str | None = None
            if spec is None:
                reason = "sensor-unknown"
            elif sample.kind is not spec.kind:
                reason = "kind-mismatch"
            elif sample.timestamp_s > now + self._config.future_tolerance_s:
                reason = "timestamp-in-future"
            elif now - sample.timestamp_s > self._config.stale_after_s:
                reason = "measurement-stale"
            elif (
                spec.kind is SensorKind.GNSS_POSITION
                and sample.sigma > self._config.max_position_sigma_m
            ) or (
                spec.kind is SensorKind.ODOMETRY_VELOCITY
                and sample.sigma > self._config.max_velocity_sigma_mps
            ):
                reason = "sigma-too-large"
            elif sample.quality < self._config.min_quality:
                reason = "quality-too-low"
            if reason is None:
                accepted.append(sample)
            else:
                rejected.append(RejectedMeasurement(sample, reason))
        return MeasurementGateResult(tuple(accepted), tuple(rejected))


def validate_sensor_registry(sensors: Iterable[SensorSpec]) -> dict[str, SensorSpec]:
    """Build a sensor mapping and reject duplicate IDs or missing position sources."""

    registry: dict[str, SensorSpec] = {}
    for sensor in sensors:
        if sensor.sensor_id in registry:
            raise ValueError(f"duplicate sensor_id: {sensor.sensor_id}")
        registry[sensor.sensor_id] = sensor
    if not registry:
        raise ValueError("at least one sensor is required")
    if not any(spec.kind is SensorKind.GNSS_POSITION for spec in registry.values()):
        raise ValueError("at least one GNSS_POSITION sensor is required")
    return registry


@dataclass(frozen=True)
class SensorHealthConfig:
    """Per-sensor timeout for online/stale reporting."""

    sensor_timeout_s: float = 2.0

    def __post_init__(self) -> None:
        timeout = require_finite(self.sensor_timeout_s, "sensor_timeout_s")
        if timeout <= 0.0:
            raise ValueError("sensor_timeout_s must be positive")
        object.__setattr__(self, "sensor_timeout_s", timeout)


@dataclass
class SensorHealthMonitor:
    """Track the last accepted/accepted-by-monitor measurement time per configured source."""

    sensors: Mapping[str, SensorSpec]
    config: SensorHealthConfig = field(default_factory=SensorHealthConfig)
    _last_seen_s: dict[str, float] = field(init=False, default_factory=dict)

    def observe(self, sensor_id: str, now_s: float) -> None:
        if sensor_id not in self.sensors:
            raise ValueError(f"unknown sensor_id: {sensor_id}")
        now = require_finite(now_s, "now_s")
        previous = self._last_seen_s.get(sensor_id)
        if previous is not None and now < previous:
            raise ValueError("sensor timestamp moved backwards")
        self._last_seen_s[sensor_id] = now

    def status(self, now_s: float) -> dict[str, str]:
        now = require_finite(now_s, "now_s")
        result: dict[str, str] = {}
        for sensor_id in self.sensors:
            last_seen = self._last_seen_s.get(sensor_id)
            if last_seen is None:
                result[sensor_id] = "unknown"
            elif now - last_seen > self.config.sensor_timeout_s:
                result[sensor_id] = "stale"
            else:
                result[sensor_id] = "online"
        return result

    def online_ids(self, now_s: float) -> tuple[str, ...]:
        status = self.status(now_s)
        return tuple(sensor_id for sensor_id, state in status.items() if state == "online")

    def online_count(self, now_s: float) -> int:
        return len(self.online_ids(now_s))
