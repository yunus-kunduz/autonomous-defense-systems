"""Fail-closed passive acoustic-bearing integrity and channel monitor.

The monitor is read-only: it consumes gated local TDOA observations, solves a planar
bearing, quarantines inconsistent microphone channels, and reports trust state. It does
not capture audio, transmit RF, access a network, command hardware, or drive an actuator.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from enum import Enum

from .clock_math import age_seconds, require_finite
from .geometry import (
    BearingError,
    BearingSolution,
    BearingSolverConfig,
    MicrophoneSpec,
    angular_difference_deg,
    predict_tdoa_s,
    solve_bearing,
    validate_microphone_array,
)
from .measurement import (
    MeasurementConfig,
    RejectedTdoaMeasurement,
    SourceHealthConfig,
    SourceHealthMonitor,
    TdoaMeasurementGate,
    TdoaObservation,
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
    """Channel-fault, recovery, and bearing-integrity thresholds."""

    fault_declare_after_rejects: int = 2
    recovery_hits: int = 2
    fault_residual_s: float = 0.0004
    recovery_residual_s: float = 0.00035
    max_bearing_std_deg: float = 15.0
    alert_bearing_std_deg: float = 5.0
    bearing_jump_gate_deg: float = 60.0

    def __post_init__(self) -> None:
        reject_count = _require_positive_int(
            self.fault_declare_after_rejects, "fault_declare_after_rejects"
        )
        recovery_count = _require_positive_int(self.recovery_hits, "recovery_hits")
        fault_residual = require_finite(self.fault_residual_s, "fault_residual_s")
        recovery_residual = require_finite(self.recovery_residual_s, "recovery_residual_s")
        max_std = require_finite(self.max_bearing_std_deg, "max_bearing_std_deg")
        alert_std = require_finite(self.alert_bearing_std_deg, "alert_bearing_std_deg")
        jump_gate = require_finite(self.bearing_jump_gate_deg, "bearing_jump_gate_deg")
        if fault_residual <= 0.0:
            raise ValueError("fault_residual_s must be positive")
        if recovery_residual <= 0.0:
            raise ValueError("recovery_residual_s must be positive")
        if recovery_residual > fault_residual:
            raise ValueError("recovery_residual_s must not exceed fault_residual_s")
        if max_std <= 0.0:
            raise ValueError("max_bearing_std_deg must be positive")
        if alert_std < 0.0:
            raise ValueError("alert_bearing_std_deg must be non-negative")
        if alert_std > max_std:
            raise ValueError("alert_bearing_std_deg must not exceed max_bearing_std_deg")
        if jump_gate <= 0.0 or jump_gate > 180.0:
            raise ValueError("bearing_jump_gate_deg must be in (0, 180]")
        object.__setattr__(self, "fault_declare_after_rejects", reject_count)
        object.__setattr__(self, "recovery_hits", recovery_count)
        object.__setattr__(self, "fault_residual_s", fault_residual)
        object.__setattr__(self, "recovery_residual_s", recovery_residual)
        object.__setattr__(self, "max_bearing_std_deg", max_std)
        object.__setattr__(self, "alert_bearing_std_deg", alert_std)
        object.__setattr__(self, "bearing_jump_gate_deg", jump_gate)


def _validate_channel_tuple(values: tuple[str, ...], name: str) -> None:
    if any(not isinstance(value, str) or not value.strip() for value in values):
        raise ValueError(f"{name} must contain non-empty channel IDs")
    if len(set(values)) != len(values):
        raise ValueError(f"{name} must not contain duplicates")


@dataclass(frozen=True)
class AcousticSnapshot:
    """Immutable monitor state at one update."""

    timestamp_s: float
    initialized: bool
    mode: IntegrityMode
    reason: str
    bearing_deg: float | None
    bearing_std_deg: float | None
    residual_rms_s: float | None
    inlier_count: int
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
            if self.bearing_deg is None or self.bearing_std_deg is None:
                raise ValueError("initialized snapshot requires bearing and std")
            if self.residual_rms_s is None:
                raise ValueError("initialized snapshot requires residual_rms_s")
            bearing = require_finite(self.bearing_deg, "bearing_deg")
            std = require_finite(self.bearing_std_deg, "bearing_std_deg")
            residual = require_finite(self.residual_rms_s, "residual_rms_s")
            if not 0.0 <= bearing < 360.0:
                raise ValueError("bearing_deg must be in [0, 360)")
            if std < 0.0:
                raise ValueError("bearing_std_deg must be non-negative")
            if residual < 0.0:
                raise ValueError("residual_rms_s must be non-negative")
            object.__setattr__(self, "bearing_deg", bearing)
            object.__setattr__(self, "bearing_std_deg", std)
            object.__setattr__(self, "residual_rms_s", residual)
        else:
            if (
                self.bearing_deg is not None
                or self.bearing_std_deg is not None
                or self.residual_rms_s is not None
            ):
                raise ValueError("uninitialized snapshot must not contain bearing metrics")
            if self.inlier_count != 0:
                raise ValueError("uninitialized snapshot must have zero inliers")
        if isinstance(self.inlier_count, bool) or not isinstance(self.inlier_count, int):
            raise ValueError("inlier_count must be an integer")
        if self.inlier_count < 0:
            raise ValueError("inlier_count must be non-negative")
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
class AcousticEvent:
    """A stable monitor event tied to an immutable snapshot."""

    kind: str
    snapshot: AcousticSnapshot
    previous_mode: IntegrityMode | None = None
    channel_id: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.kind, str) or not self.kind.strip():
            raise ValueError("kind must not be empty")
        if not isinstance(self.snapshot, AcousticSnapshot):
            raise ValueError("snapshot must be an AcousticSnapshot")
        if self.previous_mode is not None and not isinstance(self.previous_mode, IntegrityMode):
            raise ValueError("previous_mode must be an IntegrityMode or None")
        if self.channel_id is not None and (
            not isinstance(self.channel_id, str) or not self.channel_id.strip()
        ):
            raise ValueError("channel_id must be a non-empty string or None")


@dataclass(frozen=True)
class AcousticUpdate:
    """Accepted/rejected observations and events from one monitor processing call."""

    snapshot: AcousticSnapshot
    accepted_observations: tuple[TdoaObservation, ...]
    rejected_observations: tuple[RejectedTdoaMeasurement, ...]
    events: tuple[AcousticEvent, ...]


@dataclass
class _ChannelFaultState:
    reject_streak: int = 0
    recovery_hits: int = 0
    active: bool = False


class AcousticBearingMonitor:
    """Monitor a planar microphone array and fail closed on bearing/channel anomalies."""

    def __init__(
        self,
        microphones: Iterable[MicrophoneSpec],
        reference_id: str = "MIC0",
        *,
        measurement_config: MeasurementConfig | None = None,
        solver_config: BearingSolverConfig | None = None,
        integrity_config: IntegrityConfig | None = None,
    ) -> None:
        array = validate_microphone_array(microphones, reference_id)
        self._microphones = array
        self._reference_id = reference_id.strip()
        self._mic_by_id = {mic.node_id: mic for mic in array}
        self._reference = self._mic_by_id[self._reference_id]
        self._node_ids = tuple(mic.node_id for mic in array if mic.node_id != self._reference_id)
        self._measurement_config = (
            measurement_config if measurement_config is not None else MeasurementConfig()
        )
        self._solver_config = solver_config if solver_config is not None else BearingSolverConfig()
        self._integrity_config = (
            integrity_config if integrity_config is not None else IntegrityConfig()
        )
        self._gate = TdoaMeasurementGate(array, self._reference_id, self._measurement_config)
        self._health = SourceHealthMonitor(self._node_ids, SourceHealthConfig())
        self._faults = {node_id: _ChannelFaultState() for node_id in self._node_ids}
        self._last_accept_s: dict[str, float] = {}
        self._solution: BearingSolution | None = None
        self._latched_untrusted = False
        self._last_mode = IntegrityMode.INITIALIZING
        self._last_timestamp_s = 0.0

    @property
    def microphones(self) -> tuple[MicrophoneSpec, ...]:
        return self._microphones

    @property
    def reference_id(self) -> str:
        return self._reference_id

    @property
    def node_ids(self) -> tuple[str, ...]:
        return self._node_ids

    @property
    def measurement_config(self) -> MeasurementConfig:
        return self._measurement_config

    @property
    def solver_config(self) -> BearingSolverConfig:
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
        """Clear bearing state, latched fault state, and per-channel counters."""

        self._faults = {node_id: _ChannelFaultState() for node_id in self._node_ids}
        self._last_accept_s = {}
        self._solution = None
        self._latched_untrusted = False
        self._last_mode = IntegrityMode.INITIALIZING
        self._last_timestamp_s = 0.0
        self._health = SourceHealthMonitor(self._node_ids, SourceHealthConfig())

    def _predict(self, observation: TdoaObservation, solution: BearingSolution) -> float:
        return predict_tdoa_s(
            self._reference,
            self._mic_by_id[observation.node_id],
            solution.unit_east,
            solution.unit_north,
            self._solver_config.speed_of_sound_m_per_s,
        )

    def _channel_ages(self, now_s: float) -> tuple[tuple[str, float | None], ...]:
        ages: list[tuple[str, float | None]] = []
        for node_id in self._node_ids:
            previous = self._last_accept_s.get(node_id)
            ages.append((node_id, None if previous is None else age_seconds(now_s, previous)))
        return tuple(ages)

    def _snapshot(
        self,
        timestamp_s: float,
        mode: IntegrityMode,
        reason: str,
        *,
        solution: BearingSolution | None = None,
    ) -> AcousticSnapshot:
        faulted = tuple(node_id for node_id in self._node_ids if self._faults[node_id].active)
        ages = self._channel_ages(timestamp_s)
        if solution is None:
            return AcousticSnapshot(
                timestamp_s=timestamp_s,
                initialized=False,
                mode=mode,
                reason=reason,
                bearing_deg=None,
                bearing_std_deg=None,
                residual_rms_s=None,
                inlier_count=0,
                active_channels=(),
                faulted_channels=faulted,
                channel_ages_s=ages,
            )
        return AcousticSnapshot(
            timestamp_s=timestamp_s,
            initialized=True,
            mode=mode,
            reason=reason,
            bearing_deg=solution.bearing_deg,
            bearing_std_deg=solution.bearing_std_deg,
            residual_rms_s=solution.residual_rms_s,
            inlier_count=solution.inlier_count,
            active_channels=tuple(node_id for node_id in self._node_ids if node_id not in faulted),
            faulted_channels=faulted,
            channel_ages_s=ages,
        )

    def _events_for(
        self,
        snapshot: AcousticSnapshot,
        pending: Sequence[tuple[str, str | None]],
        previous_mode: IntegrityMode | None,
    ) -> tuple[AcousticEvent, ...]:
        events: list[AcousticEvent] = []
        for kind, channel_id in pending:
            prior = previous_mode if kind == "mode-changed" else None
            events.append(
                AcousticEvent(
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
        gate_rejected: tuple[RejectedTdoaMeasurement, ...],
        gate_accepted: tuple[TdoaObservation, ...],
    ) -> AcousticUpdate:
        self._latched_untrusted = True
        self._last_timestamp_s = now_s
        previous_mode = self._last_mode
        snapshot = self._snapshot(now_s, IntegrityMode.UNTRUSTED, reason, solution=None)
        self._last_mode = IntegrityMode.UNTRUSTED
        rejected = list(gate_rejected)
        rejected.extend(
            RejectedTdoaMeasurement(observation, reason) for observation in gate_accepted
        )
        event = AcousticEvent(
            kind="untrusted-latched",
            snapshot=snapshot,
            previous_mode=previous_mode,
            channel_id=None,
        )
        return AcousticUpdate(
            snapshot=snapshot,
            accepted_observations=(),
            rejected_observations=tuple(rejected),
            events=(event,),
        )

    def process(
        self,
        observations: Iterable[TdoaObservation],
        now_s: float,
    ) -> AcousticUpdate:
        """Process one local TDOA scan and return a fail-closed snapshot and events."""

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
            event = AcousticEvent(
                kind="untrusted-latched",
                snapshot=snapshot,
                previous_mode=previous_mode,
                channel_id=None,
            )
            return AcousticUpdate(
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
                RejectedTdoaMeasurement(observation, "monitor-untrusted")
                for observation in gate_accepted
            )
            return AcousticUpdate(
                snapshot=snapshot,
                accepted_observations=(),
                rejected_observations=tuple(latched_rejected),
                events=(),
            )

        pending: list[tuple[str, str | None]] = []
        rejected: list[RejectedTdoaMeasurement] = list(gate_rejected)

        # First initialization path.
        if self._solution is None:
            try:
                solution = solve_bearing(
                    gate_accepted,
                    self._microphones,
                    self._reference_id,
                    self._solver_config,
                )
            except BearingError as exc:
                if exc.reason in {"insufficient-observations", "insufficient-inliers"}:
                    rejected.extend(
                        RejectedTdoaMeasurement(observation, "solver-not-ready")
                        for observation in gate_accepted
                    )
                    snapshot = self._snapshot(
                        now,
                        IntegrityMode.INITIALIZING,
                        "awaiting-observations",
                        solution=None,
                    )
                    self._last_timestamp_s = now
                    return AcousticUpdate(
                        snapshot=snapshot,
                        accepted_observations=(),
                        rejected_observations=tuple(rejected),
                        events=(),
                    )
                return self._latch(now, f"solver-{exc.reason}", gate_rejected, gate_accepted)
            if solution.bearing_std_deg > self._integrity_config.max_bearing_std_deg:
                return self._latch(
                    now,
                    "bearing-uncertainty-exceeded",
                    gate_rejected,
                    gate_accepted,
                )
            pending.append(("initialized", None))
            accepted_init: list[TdoaObservation] = []
            for observation in gate_accepted:
                fault = self._faults[observation.node_id]
                residual = abs(observation.tdoa_s - self._predict(observation, solution))
                if residual > self._integrity_config.fault_residual_s:
                    fault.reject_streak += 1
                    rejected.append(RejectedTdoaMeasurement(observation, "residual-gate"))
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
            return AcousticUpdate(
                snapshot=snapshot,
                accepted_observations=tuple(accepted_init),
                rejected_observations=tuple(rejected),
                events=events,
            )

        # Steady-state path: handle quarantined channels and recovery hysteresis.
        candidates: list[TdoaObservation] = []
        for observation in gate_accepted:
            fault = self._faults[observation.node_id]
            if fault.active:
                residual = abs(observation.tdoa_s - self._predict(observation, self._solution))
                if residual <= self._integrity_config.recovery_residual_s:
                    fault.recovery_hits += 1
                    if fault.recovery_hits >= self._integrity_config.recovery_hits:
                        fault.active = False
                        fault.reject_streak = 0
                        fault.recovery_hits = 0
                        pending.append(("channel-fault-cleared", observation.node_id))
                        candidates.append(observation)
                    else:
                        rejected.append(RejectedTdoaMeasurement(observation, "fault-quarantine"))
                else:
                    fault.recovery_hits = 0
                    rejected.append(RejectedTdoaMeasurement(observation, "residual-gate"))
            else:
                candidates.append(observation)

        try:
            solution = solve_bearing(
                candidates,
                self._microphones,
                self._reference_id,
                self._solver_config,
            )
        except BearingError as exc:
            reason = f"solver-{exc.reason}"
            return self._latch(now, reason, gate_rejected, gate_accepted)

        assert self._solution is not None
        previous_bearing = self._solution.bearing_deg
        if solution.bearing_std_deg > self._integrity_config.max_bearing_std_deg:
            self._solution = solution
            return self._latch(
                now,
                "bearing-uncertainty-exceeded",
                gate_rejected,
                gate_accepted,
            )
        if (
            angular_difference_deg(solution.bearing_deg, previous_bearing)
            > self._integrity_config.bearing_jump_gate_deg
        ):
            self._solution = solution
            return self._latch(now, "bearing-jump", gate_rejected, gate_accepted)

        accepted: list[TdoaObservation] = []
        for observation in candidates:
            fault = self._faults[observation.node_id]
            residual = abs(observation.tdoa_s - self._predict(observation, solution))
            if residual > self._integrity_config.fault_residual_s:
                fault.reject_streak += 1
                fault.recovery_hits = 0
                rejected.append(RejectedTdoaMeasurement(observation, "residual-gate"))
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
        return AcousticUpdate(
            snapshot=snapshot,
            accepted_observations=tuple(accepted),
            rejected_observations=tuple(rejected),
            events=events,
        )

    def _healthy_mode(
        self,
        solution: BearingSolution,
        rejected: Sequence[RejectedTdoaMeasurement],
    ) -> IntegrityMode:
        if any(fault.active for fault in self._faults.values()):
            return IntegrityMode.DEGRADED
        if solution.bearing_std_deg > self._integrity_config.alert_bearing_std_deg:
            return IntegrityMode.DEGRADED
        if rejected:
            return IntegrityMode.DEGRADED
        return IntegrityMode.MONITORING

    def _mode_reason(
        self,
        solution: BearingSolution,
        rejected: Sequence[RejectedTdoaMeasurement],
        mode: IntegrityMode,
    ) -> str:
        if mode is IntegrityMode.MONITORING:
            return "monitoring"
        if any(fault.active for fault in self._faults.values()):
            return "channel-excluded"
        if solution.bearing_std_deg > self._integrity_config.alert_bearing_std_deg:
            return "uncertainty-high"
        if rejected:
            return "measurement-rejected"
        return "degraded"
