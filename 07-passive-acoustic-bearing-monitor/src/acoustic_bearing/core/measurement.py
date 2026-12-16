"""Microphone-channel validation, gated TDOA observations, and channel health.

The module is read-only: it validates local time-difference-of-arrival observations and
reports microphone-channel health. It never captures or stores raw audio, accesses network
services, or commands hardware. It has no actuator or control output.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Protocol

from .clock_math import require_finite
from .geometry import MicrophoneSpec, validate_microphone_array


@dataclass(frozen=True)
class TdoaObservation:
    """One local TDOA observation for a microphone channel relative to a reference mic.

    ``tdoa_s`` is the arrival time at ``node_id`` minus the arrival time at
    ``reference_id`` in seconds. ``uncertainty_s`` is the positive one-sigma uncertainty of
    that observation. No raw waveform or audio content is part of the observation.
    """

    node_id: str
    reference_id: str
    timestamp_s: float
    tdoa_s: float
    uncertainty_s: float
    quality: float = 1.0

    def __post_init__(self) -> None:
        if not isinstance(self.node_id, str) or not self.node_id.strip():
            raise ValueError("node_id must not be empty")
        if not isinstance(self.reference_id, str) or not self.reference_id.strip():
            raise ValueError("reference_id must not be empty")
        if self.node_id == self.reference_id:
            raise ValueError("node_id and reference_id must differ")
        timestamp = require_finite(self.timestamp_s, "timestamp_s")
        tdoa = require_finite(self.tdoa_s, "tdoa_s")
        uncertainty = require_finite(self.uncertainty_s, "uncertainty_s")
        quality = require_finite(self.quality, "quality")
        if uncertainty <= 0.0:
            raise ValueError("uncertainty_s must be positive")
        if not 0.0 < quality <= 1.0:
            raise ValueError("quality must be in (0, 1]")
        object.__setattr__(self, "timestamp_s", timestamp)
        object.__setattr__(self, "tdoa_s", tdoa)
        object.__setattr__(self, "uncertainty_s", uncertainty)
        object.__setattr__(self, "quality", quality)


@dataclass(frozen=True)
class MeasurementConfig:
    """Validation limits applied before a TDOA sample reaches the bearing solver."""

    stale_after_s: float = 0.75
    future_tolerance_s: float = 0.0
    max_uncertainty_s: float = 0.0005
    min_quality: float = 0.25

    def __post_init__(self) -> None:
        stale = require_finite(self.stale_after_s, "stale_after_s")
        future = require_finite(self.future_tolerance_s, "future_tolerance_s")
        max_uncertainty = require_finite(self.max_uncertainty_s, "max_uncertainty_s")
        quality = require_finite(self.min_quality, "min_quality")
        if stale <= 0.0:
            raise ValueError("stale_after_s must be positive")
        if future < 0.0:
            raise ValueError("future_tolerance_s must be non-negative")
        if max_uncertainty <= 0.0:
            raise ValueError("max_uncertainty_s must be positive")
        if not 0.0 < quality <= 1.0:
            raise ValueError("min_quality must be in (0, 1]")
        object.__setattr__(self, "stale_after_s", stale)
        object.__setattr__(self, "future_tolerance_s", future)
        object.__setattr__(self, "max_uncertainty_s", max_uncertainty)
        object.__setattr__(self, "min_quality", quality)


@dataclass(frozen=True)
class RejectedTdoaMeasurement:
    """A TDOA observation rejected by the gate or monitor with a stable reason code."""

    sample: TdoaObservation
    reason: str

    def __post_init__(self) -> None:
        if not self.reason.strip():
            raise ValueError("reason must not be empty")


@dataclass(frozen=True)
class MeasurementGateResult:
    """Accepted and rejected TDOA observations for one scan."""

    accepted: tuple[TdoaObservation, ...]
    rejected: tuple[RejectedTdoaMeasurement, ...]


class TdoaMeasurementGate:
    """Filter TDOA samples by array membership, freshness, uncertainty, and quality."""

    def __init__(
        self,
        microphones: Iterable[MicrophoneSpec],
        reference_id: str,
        config: MeasurementConfig | None = None,
    ) -> None:
        array = validate_microphone_array(microphones, reference_id)
        self._microphones = array
        self._reference_id = reference_id.strip()
        self._node_ids = frozenset(
            mic.node_id for mic in array if mic.node_id != self._reference_id
        )
        self._config = config if config is not None else MeasurementConfig()

    @property
    def microphones(self) -> tuple[MicrophoneSpec, ...]:
        return self._microphones

    @property
    def reference_id(self) -> str:
        return self._reference_id

    @property
    def node_ids(self) -> frozenset[str]:
        return self._node_ids

    @property
    def config(self) -> MeasurementConfig:
        return self._config

    def filter(
        self,
        observations: Iterable[TdoaObservation],
        now_s: float,
    ) -> MeasurementGateResult:
        accepted: list[TdoaObservation] = []
        rejected: list[RejectedTdoaMeasurement] = []
        samples = tuple(observations)
        try:
            now = require_finite(now_s, "now_s")
        except ValueError:
            for sample in samples:
                rejected.append(RejectedTdoaMeasurement(sample, "clock-invalid"))
            return MeasurementGateResult((), tuple(rejected))

        seen_nodes: set[str] = set()
        for sample in samples:
            reason: str | None = None
            if sample.reference_id != self._reference_id:
                reason = "reference-mismatch"
            elif sample.node_id not in self._node_ids:
                reason = "node-unknown"
            elif sample.node_id in seen_nodes:
                reason = "duplicate-node"
            else:
                seen_nodes.add(sample.node_id)
                if sample.timestamp_s - now > self._config.future_tolerance_s:
                    reason = "measurement-future"
                elif now - sample.timestamp_s > self._config.stale_after_s:
                    reason = "measurement-stale"
                elif sample.uncertainty_s > self._config.max_uncertainty_s:
                    reason = "uncertainty-too-large"
                elif sample.quality < self._config.min_quality:
                    reason = "quality-too-low"
            if reason is None:
                accepted.append(sample)
            else:
                rejected.append(RejectedTdoaMeasurement(sample, reason))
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
    """Track the last accepted TDOA observation time per microphone channel."""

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
