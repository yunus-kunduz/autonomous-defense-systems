"""Timing-source registry, gated offset samples, and source health monitoring.

The module is read-only: it validates local timing observations and reports source health.
It never queries a network time service, changes a system clock, or accesses hardware. It
has no actuator or control output.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from enum import Enum

from .clock_math import require_finite


class TimingSourceKind(str, Enum):
    """Supported local timing-observation kinds."""

    REFERENCE = "reference"
    BACKUP = "backup"


@dataclass(frozen=True)
class SourceSpec:
    """A configured timing source and the kind of observation it may publish."""

    source_id: str
    kind: TimingSourceKind

    def __post_init__(self) -> None:
        if not self.source_id.strip():
            raise ValueError("source_id must not be empty")
        if not isinstance(self.kind, TimingSourceKind):
            raise ValueError("kind must be a TimingSourceKind")


@dataclass(frozen=True)
class TimingSample:
    """One timestamped timing-offset observation.

    ``offset_s`` is the observed source time minus the local monitor clock in seconds.
    ``uncertainty_s`` is the positive one-sigma uncertainty of that offset observation.
    """

    source_id: str
    kind: TimingSourceKind
    timestamp_s: float
    offset_s: float
    uncertainty_s: float
    quality: float = 1.0

    def __post_init__(self) -> None:
        if not self.source_id.strip():
            raise ValueError("source_id must not be empty")
        if not isinstance(self.kind, TimingSourceKind):
            raise ValueError("kind must be a TimingSourceKind")
        timestamp = require_finite(self.timestamp_s, "timestamp_s")
        offset = require_finite(self.offset_s, "offset_s")
        uncertainty = require_finite(self.uncertainty_s, "uncertainty_s")
        quality = require_finite(self.quality, "quality")
        if uncertainty <= 0.0:
            raise ValueError("uncertainty_s must be positive")
        if not 0.0 < quality <= 1.0:
            raise ValueError("quality must be in (0, 1]")
        object.__setattr__(self, "timestamp_s", timestamp)
        object.__setattr__(self, "offset_s", offset)
        object.__setattr__(self, "uncertainty_s", uncertainty)
        object.__setattr__(self, "quality", quality)


@dataclass(frozen=True)
class MeasurementConfig:
    """Validation limits applied before a timing sample reaches the filter."""

    stale_after_s: float = 0.75
    future_tolerance_s: float = 0.0
    max_uncertainty_s: float = 0.01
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
class RejectedTimingMeasurement:
    """A timing sample rejected by the gate or monitor with a stable reason code."""

    sample: TimingSample
    reason: str


@dataclass(frozen=True)
class MeasurementGateResult:
    """Accepted and rejected timing samples for one scan."""

    accepted: tuple[TimingSample, ...]
    rejected: tuple[RejectedTimingMeasurement, ...]


class TimingMeasurementGate:
    """Filter timing samples by source registry, kind, freshness, uncertainty, quality."""

    def __init__(
        self,
        sources: Mapping[str, SourceSpec],
        config: MeasurementConfig | None = None,
    ) -> None:
        if not sources:
            raise ValueError("at least one timing source must be configured")
        self._sources = dict(sources)
        self._config = config if config is not None else MeasurementConfig()

    @property
    def sources(self) -> Mapping[str, SourceSpec]:
        return self._sources

    @property
    def config(self) -> MeasurementConfig:
        return self._config

    def filter(
        self,
        samples: Iterable[TimingSample],
        now_s: float,
    ) -> MeasurementGateResult:
        accepted: list[TimingSample] = []
        rejected: list[RejectedTimingMeasurement] = []
        try:
            now = require_finite(now_s, "now_s")
        except ValueError:
            for sample in samples:
                rejected.append(RejectedTimingMeasurement(sample, "clock-invalid"))
            return MeasurementGateResult(tuple(accepted), tuple(rejected))

        for sample in samples:
            spec = self._sources.get(sample.source_id)
            reason: str | None = None
            if spec is None:
                reason = "source-unknown"
            elif sample.kind is not spec.kind:
                reason = "kind-mismatch"
            elif sample.timestamp_s > now + self._config.future_tolerance_s:
                reason = "timestamp-in-future"
            elif now - sample.timestamp_s > self._config.stale_after_s:
                reason = "measurement-stale"
            elif sample.uncertainty_s > self._config.max_uncertainty_s:
                reason = "uncertainty-too-large"
            elif sample.quality < self._config.min_quality:
                reason = "quality-too-low"
            if reason is None:
                accepted.append(sample)
            else:
                rejected.append(RejectedTimingMeasurement(sample, reason))
        return MeasurementGateResult(tuple(accepted), tuple(rejected))


def validate_source_registry(sources: Iterable[SourceSpec]) -> dict[str, SourceSpec]:
    """Build a source mapping and reject duplicate IDs or missing reference sources."""

    registry: dict[str, SourceSpec] = {}
    for source in sources:
        if source.source_id in registry:
            raise ValueError(f"duplicate source_id: {source.source_id}")
        registry[source.source_id] = source
    if not registry:
        raise ValueError("at least one timing source is required")
    if not any(spec.kind is TimingSourceKind.REFERENCE for spec in registry.values()):
        raise ValueError("at least one REFERENCE timing source is required")
    return registry


@dataclass(frozen=True)
class SourceHealthConfig:
    """Per-source timeout for online/stale reporting."""

    source_timeout_s: float = 2.0

    def __post_init__(self) -> None:
        timeout = require_finite(self.source_timeout_s, "source_timeout_s")
        if timeout <= 0.0:
            raise ValueError("source_timeout_s must be positive")
        object.__setattr__(self, "source_timeout_s", timeout)


@dataclass
class SourceHealthMonitor:
    """Track the last accepted timing observation time per configured source."""

    sources: Mapping[str, SourceSpec]
    config: SourceHealthConfig = field(default_factory=SourceHealthConfig)
    _last_seen_s: dict[str, float] = field(init=False, default_factory=dict)

    def observe(self, source_id: str, now_s: float) -> None:
        if source_id not in self.sources:
            raise ValueError(f"unknown source_id: {source_id}")
        now = require_finite(now_s, "now_s")
        previous = self._last_seen_s.get(source_id)
        if previous is not None and now < previous:
            raise ValueError("source timestamp moved backwards")
        self._last_seen_s[source_id] = now

    def status(self, now_s: float) -> dict[str, str]:
        now = require_finite(now_s, "now_s")
        result: dict[str, str] = {}
        for source_id in self.sources:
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
