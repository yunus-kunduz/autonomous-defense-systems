"""Magnetometer-channel validation, gated field observations, and channel health.

The module is read-only: it validates local horizontal magnetic-field vector scalars and
reports magnetometer-channel health. It never accesses a magnetometer driver, generates a
magnetic field, transmits RF, accesses a network service, or commands hardware. It has no
actuator or control output.
"""

from __future__ import annotations

import math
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
class MagneticObservation:
    """One local horizontal magnetic-field vector observation from a channel.

    ``bx_ut`` is the body-forward component and ``by_ut`` the body-right component of the
    local horizontal magnetic field in microtesla. ``uncertainty_ut`` is the positive
    one-sigma isotropic component uncertainty in microtesla. No raw magnetometer sample,
    field generation, or anomaly-target information is part of the observation.
    """

    node_id: str
    timestamp_s: float
    bx_ut: float
    by_ut: float
    uncertainty_ut: float
    quality: float = 1.0

    def __post_init__(self) -> None:
        if not isinstance(self.node_id, str) or not self.node_id.strip():
            raise ValueError("node_id must not be empty")
        timestamp = require_finite(self.timestamp_s, "timestamp_s")
        bx = require_finite(self.bx_ut, "bx_ut")
        by = require_finite(self.by_ut, "by_ut")
        uncertainty = require_finite(self.uncertainty_ut, "uncertainty_ut")
        quality = require_finite(self.quality, "quality")
        if uncertainty <= 0.0:
            raise ValueError("uncertainty_ut must be positive")
        if not 0.0 < quality <= 1.0:
            raise ValueError("quality must be in (0, 1]")
        object.__setattr__(self, "node_id", self.node_id.strip())
        object.__setattr__(self, "timestamp_s", timestamp)
        object.__setattr__(self, "bx_ut", bx)
        object.__setattr__(self, "by_ut", by)
        object.__setattr__(self, "uncertainty_ut", uncertainty)
        object.__setattr__(self, "quality", quality)


@dataclass(frozen=True)
class MeasurementConfig:
    """Validation limits applied before a field observation reaches the heading solver."""

    stale_after_s: float = 0.75
    future_tolerance_s: float = 0.0
    max_uncertainty_ut: float = 1.0
    min_quality: float = 0.25
    min_field_ut: float = 5.0
    max_field_ut: float = 100.0

    def __post_init__(self) -> None:
        stale = require_finite(self.stale_after_s, "stale_after_s")
        future = require_finite(self.future_tolerance_s, "future_tolerance_s")
        max_uncertainty = require_finite(self.max_uncertainty_ut, "max_uncertainty_ut")
        quality = require_finite(self.min_quality, "min_quality")
        min_field = require_finite(self.min_field_ut, "min_field_ut")
        max_field = require_finite(self.max_field_ut, "max_field_ut")
        if stale <= 0.0:
            raise ValueError("stale_after_s must be positive")
        if future < 0.0:
            raise ValueError("future_tolerance_s must be non-negative")
        if max_uncertainty <= 0.0:
            raise ValueError("max_uncertainty_ut must be positive")
        if not 0.0 < quality <= 1.0:
            raise ValueError("min_quality must be in (0, 1]")
        if min_field <= 0.0:
            raise ValueError("min_field_ut must be positive")
        if max_field <= min_field:
            raise ValueError("max_field_ut must exceed min_field_ut")
        object.__setattr__(self, "stale_after_s", stale)
        object.__setattr__(self, "future_tolerance_s", future)
        object.__setattr__(self, "max_uncertainty_ut", max_uncertainty)
        object.__setattr__(self, "min_quality", quality)
        object.__setattr__(self, "min_field_ut", min_field)
        object.__setattr__(self, "max_field_ut", max_field)


@dataclass(frozen=True)
class RejectedMagneticMeasurement:
    """A field observation rejected by the gate or monitor with a stable reason code."""

    sample: MagneticObservation
    reason: str

    def __post_init__(self) -> None:
        if not isinstance(self.reason, str) or not self.reason.strip():
            raise ValueError("reason must not be empty")


@dataclass(frozen=True)
class MeasurementGateResult:
    """Accepted and rejected field observations for one scan."""

    accepted: tuple[MagneticObservation, ...]
    rejected: tuple[RejectedMagneticMeasurement, ...]


class MagneticMeasurementGate:
    """Filter field observations by channel membership, freshness, uncertainty, and quality."""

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
        observations: Iterable[MagneticObservation],
        now_s: float,
    ) -> MeasurementGateResult:
        accepted: list[MagneticObservation] = []
        rejected: list[RejectedMagneticMeasurement] = []
        samples = tuple(observations)
        try:
            now = require_finite(now_s, "now_s")
        except ValueError:
            for sample in samples:
                rejected.append(RejectedMagneticMeasurement(sample, "clock-invalid"))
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
                elif sample.uncertainty_ut > self._config.max_uncertainty_ut:
                    reason = "uncertainty-too-large"
                elif sample.quality < self._config.min_quality:
                    reason = "quality-too-low"
                else:
                    magnitude = math.hypot(sample.bx_ut, sample.by_ut)
                    if (
                        not math.isfinite(magnitude)
                        or magnitude < self._config.min_field_ut
                        or magnitude > self._config.max_field_ut
                    ):
                        reason = "field-magnitude-invalid"
            if reason is None:
                accepted.append(sample)
            else:
                rejected.append(RejectedMagneticMeasurement(sample, reason))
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
    """Track the last accepted field-observation time per magnetometer channel."""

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
