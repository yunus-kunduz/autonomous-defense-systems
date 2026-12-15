"""Sensor-node configuration and gated bearing measurements."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field

from .geometry import Point2D, require_finite, wrap_angle


@dataclass(frozen=True)
class SensorNode:
    """A configured passive bearing sensor node."""

    sensor_id: str
    position: Point2D
    max_range_m: float = 120.0

    def __post_init__(self) -> None:
        if not self.sensor_id.strip():
            raise ValueError("sensor_id must not be empty")
        range_m = require_finite(self.max_range_m, "max_range_m")
        if range_m <= 0.0:
            raise ValueError("max_range_m must be positive")
        object.__setattr__(self, "max_range_m", range_m)


@dataclass(frozen=True)
class BearingSample:
    """One timestamped bearing measurement from a configured sensor node."""

    sensor_id: str
    bearing_rad: float
    timestamp_s: float
    sigma_rad: float = 0.05
    quality: float = 1.0

    def __post_init__(self) -> None:
        if not self.sensor_id.strip():
            raise ValueError("sensor_id must not be empty")
        bearing = wrap_angle(self.bearing_rad)
        timestamp = require_finite(self.timestamp_s, "timestamp_s")
        sigma = require_finite(self.sigma_rad, "sigma_rad")
        quality = require_finite(self.quality, "quality")
        if sigma <= 0.0:
            raise ValueError("sigma_rad must be positive")
        if not 0.0 < quality <= 1.0:
            raise ValueError("quality must be in (0, 1]")
        object.__setattr__(self, "bearing_rad", bearing)
        object.__setattr__(self, "timestamp_s", timestamp)
        object.__setattr__(self, "sigma_rad", sigma)
        object.__setattr__(self, "quality", quality)


@dataclass(frozen=True)
class MeasurementConfig:
    """Validation limits applied before a bearing is allowed into fusion."""

    stale_after_s: float = 1.0
    max_sigma_rad: float = 0.35
    min_quality: float = 0.25

    def __post_init__(self) -> None:
        stale = require_finite(self.stale_after_s, "stale_after_s")
        max_sigma = require_finite(self.max_sigma_rad, "max_sigma_rad")
        min_quality = require_finite(self.min_quality, "min_quality")
        if stale <= 0.0:
            raise ValueError("stale_after_s must be positive")
        if max_sigma <= 0.0:
            raise ValueError("max_sigma_rad must be positive")
        if not 0.0 < min_quality <= 1.0:
            raise ValueError("min_quality must be in (0, 1]")
        object.__setattr__(self, "stale_after_s", stale)
        object.__setattr__(self, "max_sigma_rad", max_sigma)
        object.__setattr__(self, "min_quality", min_quality)


@dataclass(frozen=True)
class RejectedMeasurement:
    """A measurement rejected with a deterministic reason code."""

    sample: BearingSample
    reason: str


@dataclass(frozen=True)
class GateResult:
    """Accepted and rejected measurements for one scan."""

    accepted: tuple[BearingSample, ...]
    rejected: tuple[RejectedMeasurement, ...]


class MeasurementGate:
    """Filter measurements by node registry, freshness, uncertainty, and quality."""

    def __init__(
        self,
        nodes: Mapping[str, SensorNode],
        config: MeasurementConfig | None = None,
    ) -> None:
        if not nodes:
            raise ValueError("at least one sensor node must be configured")
        self._nodes = dict(nodes)
        self._config = config if config is not None else MeasurementConfig()

    @property
    def nodes(self) -> Mapping[str, SensorNode]:
        return self._nodes

    @property
    def config(self) -> MeasurementConfig:
        return self._config

    def filter(self, samples: Iterable[BearingSample], now_s: float) -> GateResult:
        """Accept fresh, well-formed samples from configured nodes."""

        accepted: list[BearingSample] = []
        rejected: list[RejectedMeasurement] = []
        try:
            now = require_finite(now_s, "now_s")
        except ValueError:
            for sample in samples:
                rejected.append(RejectedMeasurement(sample, "clock-invalid"))
            return GateResult(tuple(accepted), tuple(rejected))

        for sample in samples:
            reason: str | None = None
            if sample.sensor_id not in self._nodes:
                reason = "sensor-unknown"
            elif sample.timestamp_s > now:
                reason = "timestamp-in-future"
            elif now - sample.timestamp_s > self._config.stale_after_s:
                reason = "measurement-stale"
            elif sample.sigma_rad > self._config.max_sigma_rad:
                reason = "sigma-too-large"
            elif sample.quality < self._config.min_quality:
                reason = "quality-too-low"
            if reason is None:
                accepted.append(sample)
            else:
                rejected.append(RejectedMeasurement(sample, reason))
        return GateResult(tuple(accepted), tuple(rejected))


def validate_node_registry(nodes: Iterable[SensorNode]) -> dict[str, SensorNode]:
    """Build a sensor mapping and reject duplicate node IDs."""

    registry: dict[str, SensorNode] = {}
    for node in nodes:
        if node.sensor_id in registry:
            raise ValueError(f"duplicate sensor_id: {node.sensor_id}")
        registry[node.sensor_id] = node
    if not registry:
        raise ValueError("at least one sensor node is required")
    return registry


@dataclass(frozen=True)
class SensorHealthConfig:
    """Per-node timeout for online/stale reporting."""

    node_timeout_s: float = 2.5

    def __post_init__(self) -> None:
        timeout = require_finite(self.node_timeout_s, "node_timeout_s")
        if timeout <= 0.0:
            raise ValueError("node_timeout_s must be positive")
        object.__setattr__(self, "node_timeout_s", timeout)


@dataclass
class SensorHealthMonitor:
    """Track the last accepted measurement time for every configured sensor."""

    nodes: Mapping[str, SensorNode]
    config: SensorHealthConfig = field(default_factory=SensorHealthConfig)
    _last_seen_s: dict[str, float] = field(init=False, default_factory=dict)

    def observe(self, sensor_id: str, now_s: float) -> None:
        """Record a successful accepted measurement from a configured node."""

        if sensor_id not in self.nodes:
            raise ValueError(f"unknown sensor_id: {sensor_id}")
        now = require_finite(now_s, "now_s")
        previous = self._last_seen_s.get(sensor_id)
        if previous is not None and now < previous:
            raise ValueError("sensor timestamp moved backwards")
        self._last_seen_s[sensor_id] = now

    def status(self, now_s: float) -> dict[str, str]:
        """Return ``online``, ``stale``, or ``unknown`` for each configured node."""

        now = require_finite(now_s, "now_s")
        result: dict[str, str] = {}
        for sensor_id in self.nodes:
            last_seen = self._last_seen_s.get(sensor_id)
            if last_seen is None:
                result[sensor_id] = "unknown"
            elif now - last_seen > self.config.node_timeout_s:
                result[sensor_id] = "stale"
            else:
                result[sensor_id] = "online"
        return result

    def online_ids(self, now_s: float) -> tuple[str, ...]:
        """Return online node IDs in deterministic order."""

        status = self.status(now_s)
        return tuple(sensor_id for sensor_id, state in status.items() if state == "online")

    def online_count(self, now_s: float) -> int:
        return len(self.online_ids(now_s))
