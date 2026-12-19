"""Altitude-channel validation, gated altitude observations, and channel health.

The module is read-only: it validates local scalar altitude observations and reports
barometric-channel health. It never accesses a barometer or pressure sensor, a hardware bus,
an autopilot, a network service, or hardware. It has no actuator or control output.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Protocol

from .clock_math import require_finite


def validate_channel_ids(channels: Iterable[str], minimum: int = 1) -> tuple[str, ...]:
    """Validate unique non-empty channel IDs and a minimum channel count."""

    if isinstance(minimum, bool) or not isinstance(minimum, int) or minimum < 1:
        raise ValueError("minimum must be a positive integer")
    result: list[str] = []
    for channel in channels:
        if not isinstance(channel, str) or not channel.strip():
            raise ValueError("channel id must not be empty")
        name = channel.strip()
        if name in result:
            raise ValueError(f"duplicate channel id: {name}")
        result.append(name)
    if len(result) < minimum:
        raise ValueError(f"at least {minimum} channels are required")
    return tuple(result)


@dataclass(frozen=True)
class AltitudeObservation:
    """One local scalar altitude observation from a logical channel.

    ``altitude_m`` is the altitude above the configured local vertical reference in metres.
    ``uncertainty_m`` is the positive one-sigma altitude uncertainty in metres. No raw
    pressure sample, temperature trace, terrain database, GNSS data, or channel-calibration
    record is part of the observation.
    """

    node_id: str
    timestamp_s: float
    altitude_m: float
    uncertainty_m: float
    quality: float = 1.0

    def __post_init__(self) -> None:
        if not isinstance(self.node_id, str) or not self.node_id.strip():
            raise ValueError("node_id must not be empty")
        timestamp = require_finite(self.timestamp_s, "timestamp_s")
        altitude = require_finite(self.altitude_m, "altitude_m")
        uncertainty = require_finite(self.uncertainty_m, "uncertainty_m")
        quality = require_finite(self.quality, "quality")
        if uncertainty <= 0.0:
            raise ValueError("uncertainty_m must be positive")
        if not 0.0 < quality <= 1.0:
            raise ValueError("quality must be in (0, 1]")
        object.__setattr__(self, "node_id", self.node_id.strip())
        object.__setattr__(self, "timestamp_s", timestamp)
        object.__setattr__(self, "altitude_m", altitude)
        object.__setattr__(self, "uncertainty_m", uncertainty)
        object.__setattr__(self, "quality", quality)


@dataclass(frozen=True)
class MeasurementConfig:
    """Validation limits applied before an altitude observation reaches the solver."""

    stale_after_s: float = 0.75
    future_tolerance_s: float = 0.0
    max_uncertainty_m: float = 5.0
    min_quality: float = 0.25
    min_altitude_m: float = -100.0
    max_altitude_m: float = 1000.0

    def __post_init__(self) -> None:
        stale = require_finite(self.stale_after_s, "stale_after_s")
        future = require_finite(self.future_tolerance_s, "future_tolerance_s")
        max_uncertainty = require_finite(self.max_uncertainty_m, "max_uncertainty_m")
        quality = require_finite(self.min_quality, "min_quality")
        min_altitude = require_finite(self.min_altitude_m, "min_altitude_m")
        max_altitude = require_finite(self.max_altitude_m, "max_altitude_m")
        if stale <= 0.0:
            raise ValueError("stale_after_s must be positive")
        if future < 0.0:
            raise ValueError("future_tolerance_s must be non-negative")
        if max_uncertainty <= 0.0:
            raise ValueError("max_uncertainty_m must be positive")
        if not 0.0 < quality <= 1.0:
            raise ValueError("min_quality must be in (0, 1]")
        if max_altitude <= min_altitude:
            raise ValueError("max_altitude_m must exceed min_altitude_m")
        object.__setattr__(self, "stale_after_s", stale)
        object.__setattr__(self, "future_tolerance_s", future)
        object.__setattr__(self, "max_uncertainty_m", max_uncertainty)
        object.__setattr__(self, "min_quality", quality)
        object.__setattr__(self, "min_altitude_m", min_altitude)
        object.__setattr__(self, "max_altitude_m", max_altitude)


@dataclass(frozen=True)
class RejectedAltitudeMeasurement:
    """An altitude observation rejected by the gate or monitor with a stable reason code."""

    sample: AltitudeObservation
    reason: str

    def __post_init__(self) -> None:
        if not isinstance(self.reason, str) or not self.reason.strip():
            raise ValueError("reason must not be empty")


@dataclass(frozen=True)
class MeasurementGateResult:
    """Accepted and rejected altitude observations for one scan."""

    accepted: tuple[AltitudeObservation, ...]
    rejected: tuple[RejectedAltitudeMeasurement, ...]


class AltitudeMeasurementGate:
    """Filter altitude observations by channel membership, freshness, uncertainty, and quality."""

    def __init__(
        self,
        channels: Iterable[str],
        config: MeasurementConfig | None = None,
    ) -> None:
        self._channel_ids = validate_channel_ids(channels, minimum=3)
        self._channel_set = frozenset(self._channel_ids)
        self._config = config if config is not None else MeasurementConfig()

    @property
    def channel_ids(self) -> tuple[str, ...]:
        return self._channel_ids

    @property
    def config(self) -> MeasurementConfig:
        return self._config

    def filter(
        self,
        observations: Iterable[AltitudeObservation],
        now_s: float,
    ) -> MeasurementGateResult:
        accepted: list[AltitudeObservation] = []
        rejected: list[RejectedAltitudeMeasurement] = []
        samples = tuple(observations)
        try:
            now = require_finite(now_s, "now_s")
        except ValueError:
            for sample in samples:
                rejected.append(RejectedAltitudeMeasurement(sample, "clock-invalid"))
            return MeasurementGateResult((), tuple(rejected))

        seen_nodes: set[str] = set()
        for sample in samples:
            reason: str | None = None
            if sample.node_id not in self._channel_set:
                reason = "channel-unknown"
            elif sample.node_id in seen_nodes:
                reason = "duplicate-channel"
            else:
                seen_nodes.add(sample.node_id)
                if sample.timestamp_s - now > self._config.future_tolerance_s:
                    reason = "measurement-future"
                elif now - sample.timestamp_s > self._config.stale_after_s:
                    reason = "measurement-stale"
                elif sample.uncertainty_m > self._config.max_uncertainty_m:
                    reason = "uncertainty-too-large"
                elif sample.quality < self._config.min_quality:
                    reason = "quality-too-low"
                elif (
                    sample.altitude_m < self._config.min_altitude_m
                    or sample.altitude_m > self._config.max_altitude_m
                ):
                    reason = "altitude-out-of-range"
            if reason is None:
                accepted.append(sample)
            else:
                rejected.append(RejectedAltitudeMeasurement(sample, reason))
        return MeasurementGateResult(tuple(accepted), tuple(rejected))


@dataclass(frozen=True)
class SourceHealthConfig:
    """Per-channel timeout for online/stale reporting."""

    source_timeout_s: float = 2.0

    def __post_init__(self) -> None:
        timeout = require_finite(self.source_timeout_s, "source_timeout_s")
        if timeout <= 0.0:
            raise ValueError("source_timeout_s must be positive")
        object.__setattr__(self, "source_timeout_s", timeout)


class _NamedChannel(Protocol):
    @property
    def node_id(self) -> str: ...


def _channel_ids(channels: Iterable[str] | Iterable[_NamedChannel]) -> tuple[str, ...]:
    result: list[str] = []
    for channel in channels:
        name = channel if isinstance(channel, str) else channel.node_id
        if not isinstance(name, str) or not name.strip():
            raise ValueError("channel id must not be empty")
        if name in result:
            raise ValueError(f"duplicate channel id: {name}")
        result.append(name)
    if not result:
        raise ValueError("at least one channel is required")
    return tuple(result)


@dataclass
class SourceHealthMonitor:
    """Track the last accepted altitude-observation time per barometric channel."""

    channels: Iterable[str] | Iterable[_NamedChannel]
    config: SourceHealthConfig = field(default_factory=SourceHealthConfig)
    _channel_ids: tuple[str, ...] = field(init=False)
    _last_seen_s: dict[str, float] = field(init=False, default_factory=dict)

    def __post_init__(self) -> None:
        self._channel_ids = _channel_ids(self.channels)
        self._last_seen_s = {}

    @property
    def channel_ids(self) -> tuple[str, ...]:
        return self._channel_ids

    def observe(self, source_id: str, now_s: float) -> None:
        if source_id not in self._channel_ids:
            raise ValueError(f"unknown source_id: {source_id}")
        now = require_finite(now_s, "now_s")
        previous = self._last_seen_s.get(source_id)
        if previous is not None and now < previous:
            raise ValueError("source timestamp moved backwards")
        self._last_seen_s[source_id] = now

    def status(self, now_s: float) -> dict[str, str]:
        now = require_finite(now_s, "now_s")
        result: dict[str, str] = {}
        for source_id in self._channel_ids:
            last_seen = self._last_seen_s.get(source_id)
            if last_seen is None:
                result[source_id] = "unknown"
            elif now - last_seen > self.config.source_timeout_s:
                result[source_id] = "stale"
            else:
                result[source_id] = "online"
        return result

    def online_ids(self, now_s: float) -> tuple[str, ...]:
        status = self.status(now_s)
        return tuple(source_id for source_id, state in status.items() if state == "online")

    def online_count(self, now_s: float) -> int:
        return len(self.online_ids(now_s))
