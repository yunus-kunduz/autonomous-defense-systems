"""Fail-closed passive magnetic-heading integrity and channel monitor.

The monitor is read-only: it consumes gated local horizontal-field observations, solves a
robust planar heading, quarantines inconsistent magnetometer channels, and reports trust
state. It does not access magnetometer hardware, generate or cancel magnetic fields, transmit
RF, access a network, command hardware, or drive an actuator.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from enum import Enum

from .clock_math import age_seconds, require_finite
from .heading import (
    HeadingError,
    HeadingSolution,
    HeadingSolverConfig,
    angular_difference_deg,
    solve_heading,
)
from .measurement import (
    MagneticMeasurementGate,
    MagneticObservation,
    MeasurementConfig,
    RejectedMagneticMeasurement,
    SourceHealthConfig,
    SourceHealthMonitor,
)


class IntegrityMode(str, Enum):
    """Fail-closed monitor trust modes."""

    INITIALIZING = "INITIALIZING"
    MONITORING = "MONITORING"
    DEGRADED = "DEGRADED"
    UNTRUSTED = "UNTRUSTED"


_MODE_RANK = {
    IntegrityMode.INITIALIZING: 0,
    IntegrityMode.MONITORING: 1,
    IntegrityMode.DEGRADED: 2,
    IntegrityMode.UNTRUSTED: 3,
}


def higher_mode(first: IntegrityMode, second: IntegrityMode) -> IntegrityMode:
    """Return the higher-severity of two monitor modes."""

    if not isinstance(first, IntegrityMode) or not isinstance(second, IntegrityMode):
        raise ValueError("modes must be IntegrityMode values")
    return first if _MODE_RANK[first] >= _MODE_RANK[second] else second


def _require_positive_int(value: int, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{name} must be a positive integer")
    return value


@dataclass(frozen=True)
class IntegrityConfig:
    """Channel-fault, recovery, and heading-integrity thresholds."""

    fault_declare_after_rejects: int = 2
    recovery_hits: int = 2
    fault_residual_ut: float = 1.5
    recovery_residual_ut: float = 1.2
    max_heading_std_deg: float = 5.0
    alert_heading_std_deg: float = 1.0
    heading_jump_gate_deg: float = 30.0

    def __post_init__(self) -> None:
        reject_count = _require_positive_int(
            self.fault_declare_after_rejects, "fault_declare_after_rejects"
        )
        recovery_count = _require_positive_int(self.recovery_hits, "recovery_hits")
        fault_residual = require_finite(self.fault_residual_ut, "fault_residual_ut")
        recovery_residual = require_finite(self.recovery_residual_ut, "recovery_residual_ut")
        max_std = require_finite(self.max_heading_std_deg, "max_heading_std_deg")
        alert_std = require_finite(self.alert_heading_std_deg, "alert_heading_std_deg")
        jump_gate = require_finite(self.heading_jump_gate_deg, "heading_jump_gate_deg")
        if fault_residual <= 0.0:
            raise ValueError("fault_residual_ut must be positive")
        if recovery_residual <= 0.0:
            raise ValueError("recovery_residual_ut must be positive")
        if recovery_residual > fault_residual:
            raise ValueError("recovery_residual_ut must not exceed fault_residual_ut")
        if max_std <= 0.0:
            raise ValueError("max_heading_std_deg must be positive")
        if alert_std < 0.0:
            raise ValueError("alert_heading_std_deg must be non-negative")
        if alert_std > max_std:
            raise ValueError("alert_heading_std_deg must not exceed max_heading_std_deg")
        if jump_gate <= 0.0 or jump_gate > 180.0:
            raise ValueError("heading_jump_gate_deg must be in (0, 180]")
        object.__setattr__(self, "fault_declare_after_rejects", reject_count)
        object.__setattr__(self, "recovery_hits", recovery_count)
        object.__setattr__(self, "fault_residual_ut", fault_residual)
        object.__setattr__(self, "recovery_residual_ut", recovery_residual)
        object.__setattr__(self, "max_heading_std_deg", max_std)
        object.__setattr__(self, "alert_heading_std_deg", alert_std)
        object.__setattr__(self, "heading_jump_gate_deg", jump_gate)


def _validate_channel_tuple(values: tuple[str, ...], name: str) -> None:
    if any(not isinstance(value, str) or not value.strip() for value in values):
        raise ValueError(f"{name} must contain non-empty channel IDs")
    if len(set(values)) != len(values):
        raise ValueError(f"{name} must not contain duplicates")


@dataclass(frozen=True)
class MagneticSnapshot:
    """Immutable monitor state at one update."""

    timestamp_s: float
    initialized: bool
    mode: IntegrityMode
    reason: str
    heading_deg: float | None
    heading_std_deg: float | None
    residual_rms_ut: float | None
    field_strength_ut: float | None
    inlier_count: int
    total_count: int
    active_channels: tuple[str, ...]
    faulted_channels: tuple[str, ...]
    channel_ages_s: tuple[tuple[str, float | None], ...]

    def __post_init__(self) -> None:
        timestamp = require_finite(self.timestamp_s, "timestamp_s")
        if not isinstance(self.initialized, bool):
            raise ValueError("initialized must be a boolean")
        if not isinstance(self.mode, IntegrityMode):
            raise ValueError("mode must be an IntegrityMode")
        if not isinstance(self.reason, str) or not self.reason.strip():
            raise ValueError("reason must not be empty")
        if self.initialized:
            if self.heading_deg is None or self.heading_std_deg is None:
                raise ValueError("initialized snapshot requires heading and std")
            if self.residual_rms_ut is None or self.field_strength_ut is None:
                raise ValueError("initialized snapshot requires residual and field strength")
            heading = require_finite(self.heading_deg, "heading_deg")
            std = require_finite(self.heading_std_deg, "heading_std_deg")
            residual = require_finite(self.residual_rms_ut, "residual_rms_ut")
            strength = require_finite(self.field_strength_ut, "field_strength_ut")
            if not 0.0 <= heading < 360.0:
                raise ValueError("heading_deg must be in [0, 360)")
            if std < 0.0:
                raise ValueError("heading_std_deg must be non-negative")
            if residual < 0.0:
                raise ValueError("residual_rms_ut must be non-negative")
            if strength <= 0.0:
                raise ValueError("field_strength_ut must be positive")
            object.__setattr__(self, "heading_deg", heading)
            object.__setattr__(self, "heading_std_deg", std)
            object.__setattr__(self, "residual_rms_ut", residual)
            object.__setattr__(self, "field_strength_ut", strength)
        else:
            if (
                self.heading_deg is not None
                or self.heading_std_deg is not None
                or self.residual_rms_ut is not None
                or self.field_strength_ut is not None
            ):
                raise ValueError("uninitialized snapshot must not contain heading metrics")
            if self.inlier_count != 0 or self.total_count != 0:
                raise ValueError("uninitialized snapshot must have zero inliers and total")
        if isinstance(self.inlier_count, bool) or not isinstance(self.inlier_count, int):
            raise ValueError("inlier_count must be an integer")
        if isinstance(self.total_count, bool) or not isinstance(self.total_count, int):
            raise ValueError("total_count must be an integer")
        if self.inlier_count < 0 or self.total_count < 0:
            raise ValueError("snapshot counts must be non-negative")
        if self.initialized and self.total_count < 1:
            raise ValueError("initialized snapshot requires positive total_count")
        if self.inlier_count > self.total_count:
            raise ValueError("inlier_count must not exceed total_count")
        _validate_channel_tuple(self.active_channels, "active_channels")
        _validate_channel_tuple(self.faulted_channels, "faulted_channels")
        ages: list[tuple[str, float | None]] = []
        seen: set[str] = set()
        for channel_id, age_value in self.channel_ages_s:
            if not isinstance(channel_id, str) or not channel_id.strip():
                raise ValueError("channel age ID must not be empty")
            if channel_id in seen:
                raise ValueError("duplicate channel age ID")
            seen.add(channel_id)
            if age_value is None:
                ages.append((channel_id, None))
            else:
                age = require_finite(age_value, "channel age")
                if age < 0.0:
                    raise ValueError("channel age must be non-negative")
                ages.append((channel_id, age))
        object.__setattr__(self, "timestamp_s", timestamp)
        object.__setattr__(self, "channel_ages_s", tuple(ages))


@dataclass(frozen=True)
class MagneticEvent:
    """A stable monitor event tied to an immutable snapshot."""

    kind: str
    snapshot: MagneticSnapshot
    previous_mode: IntegrityMode | None = None
    channel_id: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.kind, str) or not self.kind.strip():
            raise ValueError("kind must not be empty")
        if not isinstance(self.snapshot, MagneticSnapshot):
            raise ValueError("snapshot must be a MagneticSnapshot")
        if self.previous_mode is not None and not isinstance(self.previous_mode, IntegrityMode):
            raise ValueError("previous_mode must be an IntegrityMode or None")
        if self.channel_id is not None and (
            not isinstance(self.channel_id, str) or not self.channel_id.strip()
        ):
            raise ValueError("channel_id must be a non-empty string or None")


@dataclass(frozen=True)
class MagneticUpdate:
    """Accepted/rejected observations and events from one monitor processing call."""

    snapshot: MagneticSnapshot
    accepted_observations: tuple[MagneticObservation, ...]
    rejected_observations: tuple[RejectedMagneticMeasurement, ...]
    events: tuple[MagneticEvent, ...]


@dataclass
class _ChannelFaultState:
    reject_streak: int = 0
    recovery_hits: int = 0
    active: bool = False


class MagneticHeadingMonitor:
    """Monitor redundant horizontal-field channels and fail closed on heading anomalies."""

    def __init__(
        self,
        channels: Iterable[str],
        *,
        measurement_config: MeasurementConfig | None = None,
        solver_config: HeadingSolverConfig | None = None,
        integrity_config: IntegrityConfig | None = None,
    ) -> None:
        self._gate = MagneticMeasurementGate(
            channels,
            measurement_config if measurement_config is not None else MeasurementConfig(),
        )
        self._channel_ids = self._gate.channel_ids
        self._measurement_config = self._gate.config
        self._solver_config = solver_config if solver_config is not None else HeadingSolverConfig()
        self._integrity_config = (
            integrity_config if integrity_config is not None else IntegrityConfig()
        )
        self._health = SourceHealthMonitor(self._channel_ids, SourceHealthConfig())
        self._faults = {channel_id: _ChannelFaultState() for channel_id in self._channel_ids}
        self._last_accept_s: dict[str, float] = {}
        self._solution: HeadingSolution | None = None
        self._latched_untrusted = False
        self._last_mode = IntegrityMode.INITIALIZING
        self._last_timestamp_s = 0.0

    @property
    def channel_ids(self) -> tuple[str, ...]:
        return self._channel_ids

    @property
    def measurement_config(self) -> MeasurementConfig:
        return self._measurement_config

    @property
    def solver_config(self) -> HeadingSolverConfig:
        return self._solver_config

    @property
    def integrity_config(self) -> IntegrityConfig:
        return self._integrity_config

    @property
    def health(self) -> SourceHealthMonitor:
        return self._health

    @property
    def latched_untrusted(self) -> bool:
        return self._latched_untrusted

    @property
    def initialized(self) -> bool:
        return self._solution is not None

    def reset(self) -> None:
        """Clear heading state, latched fault state, and per-channel counters."""

        self._faults = {channel_id: _ChannelFaultState() for channel_id in self._channel_ids}
        self._last_accept_s = {}
        self._solution = None
        self._latched_untrusted = False
        self._last_mode = IntegrityMode.INITIALIZING
        self._last_timestamp_s = 0.0
        self._health = SourceHealthMonitor(self._channel_ids, SourceHealthConfig())

    def _channel_ages(self, now_s: float) -> tuple[tuple[str, float | None], ...]:
        ages: list[tuple[str, float | None]] = []
        for channel_id in self._channel_ids:
            previous = self._last_accept_s.get(channel_id)
            ages.append((channel_id, None if previous is None else age_seconds(now_s, previous)))
        return tuple(ages)

    def _snapshot(
        self,
        timestamp_s: float,
        mode: IntegrityMode,
        reason: str,
        *,
        solution: HeadingSolution | None = None,
    ) -> MagneticSnapshot:
        faulted = tuple(
            channel_id for channel_id in self._channel_ids if self._faults[channel_id].active
        )
        ages = self._channel_ages(timestamp_s)
        if solution is None:
            return MagneticSnapshot(
                timestamp_s=timestamp_s,
                initialized=False,
                mode=mode,
                reason=reason,
                heading_deg=None,
                heading_std_deg=None,
                residual_rms_ut=None,
                field_strength_ut=None,
                inlier_count=0,
                total_count=0,
                active_channels=(),
                faulted_channels=faulted,
                channel_ages_s=ages,
            )
        return MagneticSnapshot(
            timestamp_s=timestamp_s,
            initialized=True,
            mode=mode,
            reason=reason,
            heading_deg=solution.heading_deg,
            heading_std_deg=solution.heading_std_deg,
            residual_rms_ut=solution.residual_rms_ut,
            field_strength_ut=solution.field_strength_ut,
            inlier_count=solution.inlier_count,
            total_count=solution.total_count,
            active_channels=tuple(
                channel_id for channel_id in self._channel_ids if channel_id not in faulted
            ),
            faulted_channels=faulted,
            channel_ages_s=ages,
        )

    def _events_for(
        self,
        snapshot: MagneticSnapshot,
        pending: Sequence[tuple[str, str | None]],
        previous_mode: IntegrityMode | None,
    ) -> tuple[MagneticEvent, ...]:
        events: list[MagneticEvent] = []
        for kind, channel_id in pending:
            prior = previous_mode if kind == "mode-changed" else None
            events.append(
                MagneticEvent(
                    kind=kind,
                    snapshot=snapshot,
                    previous_mode=prior,
                    channel_id=channel_id,
                )
            )
        return tuple(events)

    def _latch(
        self,
        now_s: float,
        reason: str,
        gate_rejected: tuple[RejectedMagneticMeasurement, ...],
        gate_accepted: tuple[MagneticObservation, ...],
    ) -> MagneticUpdate:
        self._latched_untrusted = True
        self._last_timestamp_s = now_s
        previous_mode = self._last_mode
        snapshot = self._snapshot(now_s, IntegrityMode.UNTRUSTED, reason, solution=None)
        self._last_mode = IntegrityMode.UNTRUSTED
        rejected = list(gate_rejected)
        rejected.extend(
            RejectedMagneticMeasurement(observation, reason) for observation in gate_accepted
        )
        event = MagneticEvent(
            kind="untrusted-latched",
            snapshot=snapshot,
            previous_mode=previous_mode,
            channel_id=None,
        )
        return MagneticUpdate(
            snapshot=snapshot,
            accepted_observations=(),
            rejected_observations=tuple(rejected),
            events=(event,),
        )

    def process(
        self,
        observations: Iterable[MagneticObservation],
        now_s: float,
    ) -> MagneticUpdate:
        """Process one local magnetometer scan and return a fail-closed snapshot and events."""

        samples = tuple(observations)
        try:
            now = require_finite(now_s, "now_s")
        except ValueError:
            gate_result = self._gate.filter(samples, now_s)
            self._latched_untrusted = True
            previous_mode = self._last_mode
            snapshot = self._snapshot(
                self._last_timestamp_s,
                IntegrityMode.UNTRUSTED,
                "clock-invalid",
                solution=None,
            )
            self._last_mode = IntegrityMode.UNTRUSTED
            event = MagneticEvent(
                kind="untrusted-latched",
                snapshot=snapshot,
                previous_mode=previous_mode,
                channel_id=None,
            )
            return MagneticUpdate(
                snapshot=snapshot,
                accepted_observations=(),
                rejected_observations=gate_result.rejected,
                events=(event,),
            )

        gate_result = self._gate.filter(samples, now)
        gate_accepted = gate_result.accepted
        gate_rejected = gate_result.rejected

        if self._latched_untrusted:
            snapshot = self._snapshot(
                now, IntegrityMode.UNTRUSTED, "untrusted-latched", solution=None
            )
            self._last_timestamp_s = now
            latched_rejected = list(gate_rejected)
            latched_rejected.extend(
                RejectedMagneticMeasurement(observation, "monitor-untrusted")
                for observation in gate_accepted
            )
            return MagneticUpdate(
                snapshot=snapshot,
                accepted_observations=(),
                rejected_observations=tuple(latched_rejected),
                events=(),
            )

        pending: list[tuple[str, str | None]] = []
        rejected: list[RejectedMagneticMeasurement] = list(gate_rejected)

        # First initialization path.
        if self._solution is None:
            try:
                solution = solve_heading(gate_accepted, self._solver_config)
            except HeadingError as exc:
                if exc.reason in {"insufficient-observations", "insufficient-inliers"}:
                    rejected.extend(
                        RejectedMagneticMeasurement(observation, "solver-not-ready")
                        for observation in gate_accepted
                    )
                    snapshot = self._snapshot(
                        now,
                        IntegrityMode.INITIALIZING,
                        "awaiting-observations",
                        solution=None,
                    )
                    self._last_timestamp_s = now
                    return MagneticUpdate(
                        snapshot=snapshot,
                        accepted_observations=(),
                        rejected_observations=tuple(rejected),
                        events=(),
                    )
                return self._latch(now, f"solver-{exc.reason}", gate_rejected, gate_accepted)
            if solution.heading_std_deg > self._integrity_config.max_heading_std_deg:
                return self._latch(
                    now,
                    "heading-uncertainty-exceeded",
                    gate_rejected,
                    gate_accepted,
                )
            pending.append(("initialized", None))
            accepted_init: list[MagneticObservation] = []
            for observation in gate_accepted:
                fault = self._faults[observation.node_id]
                residual = math.hypot(
                    observation.bx_ut - solution.bx_ut,
                    observation.by_ut - solution.by_ut,
                )
                if residual > self._integrity_config.fault_residual_ut:
                    fault.reject_streak += 1
                    rejected.append(RejectedMagneticMeasurement(observation, "residual-gate"))
                    if (
                        fault.reject_streak >= self._integrity_config.fault_declare_after_rejects
                        and not fault.active
                    ):
                        fault.active = True
                        pending.append(("channel-fault-declared", observation.node_id))
                else:
                    fault.reject_streak = 0
                    fault.recovery_hits = 0
                    accepted_init.append(observation)
                    self._last_accept_s[observation.node_id] = now
            if not accepted_init:
                return self._latch(now, "residual-gate", gate_rejected, gate_accepted)
            self._solution = solution
            mode = self._healthy_mode(solution, rejected)
            reason = self._mode_reason(solution, rejected, mode)
            snapshot = self._snapshot(now, mode, reason, solution=solution)
            if mode is not self._last_mode:
                pending.append(("mode-changed", None))
            events = self._events_for(snapshot, pending, self._last_mode)
            self._last_mode = mode
            self._last_timestamp_s = now
            return MagneticUpdate(
                snapshot=snapshot,
                accepted_observations=tuple(accepted_init),
                rejected_observations=tuple(rejected),
                events=events,
            )

        assert self._solution is not None
        previous = self._solution

        # Steady-state path: handle quarantined channels and recovery hysteresis.
        candidates: list[MagneticObservation] = []
        for observation in gate_accepted:
            fault = self._faults[observation.node_id]
            if fault.active:
                residual = math.hypot(
                    observation.bx_ut - previous.bx_ut,
                    observation.by_ut - previous.by_ut,
                )
                if residual <= self._integrity_config.recovery_residual_ut:
                    fault.recovery_hits += 1
                    if fault.recovery_hits >= self._integrity_config.recovery_hits:
                        fault.active = False
                        fault.reject_streak = 0
                        fault.recovery_hits = 0
                        pending.append(("channel-fault-cleared", observation.node_id))
                        candidates.append(observation)
                    else:
                        rejected.append(
                            RejectedMagneticMeasurement(observation, "fault-quarantine")
                        )
                else:
                    fault.recovery_hits = 0
                    rejected.append(RejectedMagneticMeasurement(observation, "residual-gate"))
            else:
                candidates.append(observation)

        try:
            solution = solve_heading(candidates, self._solver_config)
        except HeadingError as exc:
            reason = f"solver-{exc.reason}"
            return self._latch(now, reason, gate_rejected, gate_accepted)

        if solution.heading_std_deg > self._integrity_config.max_heading_std_deg:
            self._solution = solution
            return self._latch(
                now,
                "heading-uncertainty-exceeded",
                gate_rejected,
                gate_accepted,
            )
        if (
            angular_difference_deg(solution.heading_deg, previous.heading_deg)
            > self._integrity_config.heading_jump_gate_deg
        ):
            self._solution = solution
            return self._latch(now, "heading-jump", gate_rejected, gate_accepted)

        accepted: list[MagneticObservation] = []
        for observation in candidates:
            fault = self._faults[observation.node_id]
            residual = math.hypot(
                observation.bx_ut - solution.bx_ut,
                observation.by_ut - solution.by_ut,
            )
            if residual > self._integrity_config.fault_residual_ut:
                fault.reject_streak += 1
                fault.recovery_hits = 0
                rejected.append(RejectedMagneticMeasurement(observation, "residual-gate"))
                if (
                    fault.reject_streak >= self._integrity_config.fault_declare_after_rejects
                    and not fault.active
                ):
                    fault.active = True
                    pending.append(("channel-fault-declared", observation.node_id))
            else:
                fault.reject_streak = 0
                fault.recovery_hits = 0
                accepted.append(observation)
                self._last_accept_s[observation.node_id] = now

        self._solution = solution
        mode = self._healthy_mode(solution, rejected)
        reason = self._mode_reason(solution, rejected, mode)
        snapshot = self._snapshot(now, mode, reason, solution=solution)
        if mode is not self._last_mode:
            pending.append(("mode-changed", None))
        events = self._events_for(snapshot, pending, self._last_mode)
        self._last_mode = mode
        self._last_timestamp_s = now
        return MagneticUpdate(
            snapshot=snapshot,
            accepted_observations=tuple(accepted),
            rejected_observations=tuple(rejected),
            events=events,
        )

    def _healthy_mode(
        self,
        solution: HeadingSolution,
        rejected: Sequence[RejectedMagneticMeasurement],
    ) -> IntegrityMode:
        if any(fault.active for fault in self._faults.values()):
            return IntegrityMode.DEGRADED
        if solution.heading_std_deg > self._integrity_config.alert_heading_std_deg:
            return IntegrityMode.DEGRADED
        if rejected:
            return IntegrityMode.DEGRADED
        return IntegrityMode.MONITORING

    def _mode_reason(
        self,
        solution: HeadingSolution,
        rejected: Sequence[RejectedMagneticMeasurement],
        mode: IntegrityMode,
    ) -> str:
        if mode is IntegrityMode.MONITORING:
            return "monitoring"
        if any(fault.active for fault in self._faults.values()):
            return "channel-excluded"
        if solution.heading_std_deg > self._integrity_config.alert_heading_std_deg:
            return "heading-uncertainty-high"
        if rejected:
            return "measurement-rejected"
        return "degraded"
