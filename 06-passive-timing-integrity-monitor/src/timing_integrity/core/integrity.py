"""Innovation-gated timing-integrity monitor with holdover and fail-closed latching.

The monitor fuses gated reference/backup offset observations only after a Mahalanobis
innovation test, excludes a source after repeated rejections, reports bounded holdover when
the primary reference is unavailable, and latches ``UNTRUSTED`` on covariance or holdover
limit exceedance. It is read-only and never adjusts a system clock or network service, and
it has no actuator or control output.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from enum import Enum

from .clock_math import require_finite
from .filter import ClockFilter, FilterConfig, FilterError, FilterState, Innovation
from .measurement import (
    MeasurementConfig,
    RejectedTimingMeasurement,
    SourceSpec,
    TimingMeasurementGate,
    TimingSample,
    TimingSourceKind,
    validate_source_registry,
)


class IntegrityMode(str, Enum):
    """Trust state of the local timing estimate."""

    INITIALIZING = "INITIALIZING"
    LOCKED = "LOCKED"
    HOLDOVER = "HOLDOVER"
    UNTRUSTED = "UNTRUSTED"


_MODE_RANK = {
    IntegrityMode.INITIALIZING: 0,
    IntegrityMode.LOCKED: 1,
    IntegrityMode.HOLDOVER: 2,
    IntegrityMode.UNTRUSTED: 3,
}


def higher_mode(first: IntegrityMode, second: IntegrityMode) -> IntegrityMode:
    """Return the more severe of two integrity modes."""

    return first if _MODE_RANK[first] >= _MODE_RANK[second] else second


@dataclass(frozen=True)
class IntegrityConfig:
    """Thresholds for innovation gating, source exclusion, holdover, and trust limits."""

    offset_gate_chi2: float = 10.8276
    protection_level_factor: float = 3.0
    alert_limit_s: float = 0.005
    untrusted_offset_std_s: float = 0.01
    holdover_after_s: float = 0.75
    max_holdover_s: float = 10.0
    fault_declare_after_rejects: int = 2
    recovery_hits: int = 3

    def __post_init__(self) -> None:
        gate = require_finite(self.offset_gate_chi2, "offset_gate_chi2")
        factor = require_finite(self.protection_level_factor, "protection_level_factor")
        alert = require_finite(self.alert_limit_s, "alert_limit_s")
        untrusted_std = require_finite(self.untrusted_offset_std_s, "untrusted_offset_std_s")
        holdover_after = require_finite(self.holdover_after_s, "holdover_after_s")
        max_holdover = require_finite(self.max_holdover_s, "max_holdover_s")
        if gate <= 0.0:
            raise ValueError("offset_gate_chi2 must be positive")
        if factor <= 0.0:
            raise ValueError("protection_level_factor must be positive")
        if alert <= 0.0:
            raise ValueError("alert_limit_s must be positive")
        if untrusted_std <= 0.0:
            raise ValueError("untrusted_offset_std_s must be positive")
        if holdover_after <= 0.0:
            raise ValueError("holdover_after_s must be positive")
        if max_holdover <= 0.0:
            raise ValueError("max_holdover_s must be positive")
        if max_holdover < holdover_after:
            raise ValueError("max_holdover_s must be greater than or equal to holdover_after_s")
        if (
            isinstance(self.fault_declare_after_rejects, bool)
            or not isinstance(self.fault_declare_after_rejects, int)
            or self.fault_declare_after_rejects <= 0
        ):
            raise ValueError("fault_declare_after_rejects must be a positive integer")
        if (
            isinstance(self.recovery_hits, bool)
            or not isinstance(self.recovery_hits, int)
            or self.recovery_hits <= 0
        ):
            raise ValueError("recovery_hits must be a positive integer")
        object.__setattr__(self, "offset_gate_chi2", gate)
        object.__setattr__(self, "protection_level_factor", factor)
        object.__setattr__(self, "alert_limit_s", alert)
        object.__setattr__(self, "untrusted_offset_std_s", untrusted_std)
        object.__setattr__(self, "holdover_after_s", holdover_after)
        object.__setattr__(self, "max_holdover_s", max_holdover)


@dataclass(frozen=True)
class IntegritySnapshot:
    """One immutable timing-trust snapshot."""

    timestamp_s: float
    initialized: bool
    mode: IntegrityMode
    reason: str
    offset_s: float | None
    drift_s_per_s: float | None
    offset_std_s: float
    drift_std_s_per_s: float
    protection_level_s: float
    faulted_sources: tuple[str, ...]
    reference_fault: bool
    holdover_active: bool
    reference_age_s: float | None
    backup_age_s: float | None

    def __post_init__(self) -> None:
        timestamp = require_finite(self.timestamp_s, "timestamp_s")
        offset_std = require_finite(self.offset_std_s, "offset_std_s")
        drift_std = require_finite(self.drift_std_s_per_s, "drift_std_s_per_s")
        protection = require_finite(self.protection_level_s, "protection_level_s")
        if offset_std < 0.0 or drift_std < 0.0 or protection < 0.0:
            raise ValueError("uncertainty values must be non-negative")
        if not self.reason.strip():
            raise ValueError("reason must not be empty")
        object.__setattr__(self, "timestamp_s", timestamp)
        object.__setattr__(self, "offset_std_s", offset_std)
        object.__setattr__(self, "drift_std_s_per_s", drift_std)
        object.__setattr__(self, "protection_level_s", protection)


@dataclass(frozen=True)
class IntegrityEvent:
    """A timing-trust transition emitted by the monitor."""

    kind: str
    snapshot: IntegritySnapshot
    source_id: str | None = None
    previous_mode: IntegrityMode | None = None


@dataclass(frozen=True)
class IntegrityUpdate:
    """One monitor update, including only timing samples applied to the filter."""

    snapshot: IntegritySnapshot
    accepted: tuple[TimingSample, ...]
    rejected: tuple[RejectedTimingMeasurement, ...]
    events: tuple[IntegrityEvent, ...]


@dataclass
class _SourceFaultState:
    reject_streak: int = 0
    recovery_hits: int = 0
    active: bool = False


class TimingIntegrityMonitor:
    """Gate, fuse, and assess the trustworthiness of local timing measurements."""

    def __init__(
        self,
        sources: Iterable[SourceSpec],
        *,
        measurement_config: MeasurementConfig | None = None,
        filter_config: FilterConfig | None = None,
        integrity_config: IntegrityConfig | None = None,
    ) -> None:
        self._sources = validate_source_registry(sources)
        self._gate = TimingMeasurementGate(self._sources, measurement_config)
        self._filter = ClockFilter(filter_config)
        self._config = integrity_config if integrity_config is not None else IntegrityConfig()
        self._faults = {source_id: _SourceFaultState() for source_id in self._sources}
        self._last_accept_s: dict[str, float] = {}
        self._latched_untrusted = False
        self._last_timestamp_s = 0.0
        self._last_mode = IntegrityMode.INITIALIZING

    @property
    def sources(self) -> dict[str, SourceSpec]:
        return dict(self._sources)

    @property
    def config(self) -> IntegrityConfig:
        return self._config

    @property
    def filter_config(self) -> FilterConfig:
        return self._filter.config

    def reset(self) -> None:
        """Clear filter, exclusion, and latch state after an explicit safety review."""

        self._filter.reset()
        for fault in self._faults.values():
            fault.reject_streak = 0
            fault.recovery_hits = 0
            fault.active = False
        self._last_accept_s.clear()
        self._latched_untrusted = False
        self._last_timestamp_s = 0.0
        self._last_mode = IntegrityMode.INITIALIZING

    def process(
        self,
        samples: Iterable[TimingSample],
        now_s: float,
    ) -> IntegrityUpdate:
        """Gate and process one deterministic timing-observation scan."""

        scan = tuple(samples)
        try:
            now = require_finite(now_s, "now_s")
        except ValueError:
            gate_result = self._gate.filter(scan, now_s)
            self._latched_untrusted = True
            snapshot = self._make_snapshot(
                self._last_timestamp_s,
                mode=IntegrityMode.UNTRUSTED,
                reason="clock-invalid",
            )
            event = IntegrityEvent("untrusted-latched", snapshot, previous_mode=self._last_mode)
            self._last_mode = IntegrityMode.UNTRUSTED
            return IntegrityUpdate(snapshot, (), gate_result.rejected, (event,))

        gate_result = self._gate.filter(scan, now)
        if self._latched_untrusted:
            rejected = list(gate_result.rejected)
            rejected.extend(
                RejectedTimingMeasurement(sample, "monitor-untrusted")
                for sample in gate_result.accepted
            )
            snapshot = self._make_snapshot(
                now,
                mode=IntegrityMode.UNTRUSTED,
                reason="untrusted-latched",
            )
            return IntegrityUpdate(snapshot, (), tuple(rejected), ())

        if self._filter.is_initialized:
            try:
                self._filter.predict(now)
            except FilterError as exc:
                self._latched_untrusted = True
                rejected = list(gate_result.rejected)
                rejected.extend(
                    RejectedTimingMeasurement(sample, f"filter-{exc.reason}")
                    for sample in gate_result.accepted
                )
                snapshot = self._make_snapshot(
                    now,
                    mode=IntegrityMode.UNTRUSTED,
                    reason=f"filter-{exc.reason}",
                )
                event = IntegrityEvent("untrusted-latched", snapshot, previous_mode=self._last_mode)
                self._last_mode = IntegrityMode.UNTRUSTED
                self._last_timestamp_s = now
                return IntegrityUpdate(snapshot, (), tuple(rejected), (event,))

        accepted: list[TimingSample] = []
        rejected = list(gate_result.rejected)
        pending: list[tuple[str, str | None]] = []
        ordered = sorted(
            gate_result.accepted,
            key=lambda sample: (
                0 if sample.kind is TimingSourceKind.REFERENCE else 1,
                sample.source_id,
            ),
        )
        for sample in ordered:
            if sample.kind is TimingSourceKind.REFERENCE:
                self._process_reference(sample, now, accepted, rejected, pending)
            else:
                self._process_backup(sample, now, accepted, rejected, pending)

        active_faults = tuple(
            sorted(source_id for source_id, fault in self._faults.items() if fault.active)
        )
        reference_faults = tuple(
            source_id
            for source_id in active_faults
            if self._sources[source_id].kind is TimingSourceKind.REFERENCE
        )
        backup_faults = tuple(
            source_id
            for source_id in active_faults
            if self._sources[source_id].kind is TimingSourceKind.BACKUP
        )
        state = self._filter.state
        reference_ids = [
            source_id
            for source_id, spec in self._sources.items()
            if spec.kind is TimingSourceKind.REFERENCE
        ]
        reference_age = self._age(reference_ids, now)
        if state is None:
            mode = IntegrityMode.INITIALIZING
            reason = "awaiting-reference"
        else:
            if state.offset_std_s > self._config.untrusted_offset_std_s:
                self._latched_untrusted = True
                mode = IntegrityMode.UNTRUSTED
                reason = "covariance-exceeded"
                pending.append(("untrusted-latched", None))
            elif reference_age is None or reference_age > self._config.max_holdover_s:
                self._latched_untrusted = True
                mode = IntegrityMode.UNTRUSTED
                reason = "holdover-exceeded"
                pending.append(("untrusted-latched", None))
            else:
                if reference_faults:
                    reason = "reference-excluded"
                elif backup_faults:
                    reason = "backup-excluded"
                elif reference_age > self._config.holdover_after_s:
                    reason = "holdover-stale"
                elif (
                    self._config.protection_level_factor * state.offset_std_s
                    > self._config.alert_limit_s
                ):
                    reason = "protection-level"
                elif rejected:
                    reason = "measurement-rejected"
                else:
                    reason = "locked"
                mode = IntegrityMode.LOCKED if reason == "locked" else IntegrityMode.HOLDOVER
        snapshot = self._make_snapshot(now, mode=mode, reason=reason)
        if mode is not self._last_mode:
            pending.append(("mode-changed", None))
        events = tuple(
            IntegrityEvent(
                kind,
                snapshot,
                source_id=source_id,
                previous_mode=self._last_mode if kind == "mode-changed" else None,
            )
            for kind, source_id in pending
        )
        self._last_mode = mode
        self._last_timestamp_s = now
        return IntegrityUpdate(snapshot, tuple(accepted), tuple(rejected), events)

    def _process_reference(
        self,
        sample: TimingSample,
        now: float,
        accepted: list[TimingSample],
        rejected: list[RejectedTimingMeasurement],
        pending: list[tuple[str, str | None]],
    ) -> None:
        if not self._filter.is_initialized:
            self._filter.initialize(sample.offset_s, now)
            self._last_accept_s[sample.source_id] = now
            accepted.append(sample)
            pending.append(("initialized", sample.source_id))
            return
        try:
            innovation = self._filter.offset_innovation(sample.offset_s, sample.uncertainty_s)
        except FilterError:
            rejected.append(RejectedTimingMeasurement(sample, "filter-error"))
            return
        self._apply_sample(
            sample,
            now,
            innovation,
            self._config.offset_gate_chi2,
            lambda: self._filter.update_offset(sample.offset_s, sample.uncertainty_s),
            accepted,
            rejected,
            pending,
        )

    def _process_backup(
        self,
        sample: TimingSample,
        now: float,
        accepted: list[TimingSample],
        rejected: list[RejectedTimingMeasurement],
        pending: list[tuple[str, str | None]],
    ) -> None:
        if not self._filter.is_initialized:
            rejected.append(RejectedTimingMeasurement(sample, "filter-not-initialized"))
            return
        try:
            innovation = self._filter.offset_innovation(sample.offset_s, sample.uncertainty_s)
        except FilterError:
            rejected.append(RejectedTimingMeasurement(sample, "filter-error"))
            return
        self._apply_sample(
            sample,
            now,
            innovation,
            self._config.offset_gate_chi2,
            lambda: self._filter.update_offset(sample.offset_s, sample.uncertainty_s),
            accepted,
            rejected,
            pending,
        )

    def _apply_sample(
        self,
        sample: TimingSample,
        now: float,
        innovation: Innovation,
        gate_chi2: float,
        update: Callable[[], FilterState],
        accepted: list[TimingSample],
        rejected: list[RejectedTimingMeasurement],
        pending: list[tuple[str, str | None]],
    ) -> None:
        fault = self._faults[sample.source_id]
        if fault.active:
            if innovation.mahalanobis_sq <= gate_chi2:
                fault.recovery_hits += 1
                if fault.recovery_hits >= self._config.recovery_hits:
                    update()
                    fault.active = False
                    fault.reject_streak = 0
                    fault.recovery_hits = 0
                    self._last_accept_s[sample.source_id] = now
                    accepted.append(sample)
                    pending.append(("fault-cleared", sample.source_id))
                else:
                    rejected.append(RejectedTimingMeasurement(sample, "fault-quarantine"))
            else:
                fault.recovery_hits = 0
                rejected.append(RejectedTimingMeasurement(sample, "innovation-gate"))
            return

        if innovation.mahalanobis_sq <= gate_chi2:
            update()
            fault.reject_streak = 0
            fault.recovery_hits = 0
            self._last_accept_s[sample.source_id] = now
            accepted.append(sample)
            return

        fault.reject_streak += 1
        fault.recovery_hits = 0
        rejected.append(RejectedTimingMeasurement(sample, "innovation-gate"))
        if fault.reject_streak >= self._config.fault_declare_after_rejects:
            fault.active = True
            pending.append(("fault-declared", sample.source_id))

    def _make_snapshot(
        self,
        timestamp_s: float,
        *,
        mode: IntegrityMode,
        reason: str,
    ) -> IntegritySnapshot:
        state = self._filter.state
        active_faults = tuple(
            sorted(source_id for source_id, fault in self._faults.items() if fault.active)
        )
        reference_ids = [
            source_id
            for source_id, spec in self._sources.items()
            if spec.kind is TimingSourceKind.REFERENCE
        ]
        backup_ids = [
            source_id
            for source_id, spec in self._sources.items()
            if spec.kind is TimingSourceKind.BACKUP
        ]
        reference_age = self._age(reference_ids, timestamp_s)
        backup_age = self._age(backup_ids, timestamp_s)
        reference_fault = any(
            self._sources[source_id].kind is TimingSourceKind.REFERENCE
            for source_id in active_faults
        )
        if state is None:
            return IntegritySnapshot(
                timestamp_s=timestamp_s,
                initialized=False,
                mode=mode,
                reason=reason,
                offset_s=None,
                drift_s_per_s=None,
                offset_std_s=0.0,
                drift_std_s_per_s=0.0,
                protection_level_s=0.0,
                faulted_sources=active_faults,
                reference_fault=reference_fault,
                holdover_active=False,
                reference_age_s=reference_age,
                backup_age_s=backup_age,
            )
        return IntegritySnapshot(
            timestamp_s=timestamp_s,
            initialized=True,
            mode=mode,
            reason=reason,
            offset_s=state.offset_s,
            drift_s_per_s=state.drift_s_per_s,
            offset_std_s=state.offset_std_s,
            drift_std_s_per_s=state.drift_std_s_per_s,
            protection_level_s=self._config.protection_level_factor * state.offset_std_s,
            faulted_sources=active_faults,
            reference_fault=reference_fault,
            holdover_active=(
                mode is not IntegrityMode.UNTRUSTED
                and (reference_age is None or reference_age > self._config.holdover_after_s)
            ),
            reference_age_s=reference_age,
            backup_age_s=backup_age,
        )

    def _age(self, source_ids: Iterable[str], now: float) -> float | None:
        times = [
            self._last_accept_s[source_id]
            for source_id in source_ids
            if source_id in self._last_accept_s
        ]
        if not times:
            return None
        return max(0.0, now - max(times))
