"""Fail-closed passive attitude integrity and channel monitor.

The monitor is read-only: it consumes gated local roll/pitch/yaw observations, solves a
robust consensus orientation, quarantines inconsistent inertial channels, and reports
trust state. It does not access an IMU, gyroscope, accelerometer, magnetometer, flight
controller, hardware bus, network service, or actuator. It has no control or effector
output.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from enum import Enum

from .attitude import (
    AttitudeError,
    AttitudeSolution,
    AttitudeSolverConfig,
    quaternion_angle_rad,
    quaternion_from_euler,
    solve_attitude,
)
from .clock_math import age_seconds, require_finite
from .measurement import (
    AttitudeMeasurementGate,
    AttitudeObservation,
    MeasurementConfig,
    RejectedAttitudeMeasurement,
    SourceHealthConfig,
    SourceHealthMonitor,
)

_HALF_PI = math.pi / 2.0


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
    """Channel-fault, recovery, and attitude-integrity thresholds."""

    fault_declare_after_rejects: int = 2
    recovery_hits: int = 2
    fault_residual_rad: float = 0.12
    recovery_residual_rad: float = 0.08
    max_attitude_std_rad: float = 0.20
    alert_attitude_std_rad: float = 0.05
    attitude_jump_gate_rad: float = 0.75

    def __post_init__(self) -> None:
        reject_count = _require_positive_int(
            self.fault_declare_after_rejects, "fault_declare_after_rejects"
        )
        recovery_count = _require_positive_int(self.recovery_hits, "recovery_hits")
        fault_residual = require_finite(self.fault_residual_rad, "fault_residual_rad")
        recovery_residual = require_finite(self.recovery_residual_rad, "recovery_residual_rad")
        max_std = require_finite(self.max_attitude_std_rad, "max_attitude_std_rad")
        alert_std = require_finite(self.alert_attitude_std_rad, "alert_attitude_std_rad")
        jump_gate = require_finite(self.attitude_jump_gate_rad, "attitude_jump_gate_rad")
        if fault_residual <= 0.0:
            raise ValueError("fault_residual_rad must be positive")
        if recovery_residual <= 0.0:
            raise ValueError("recovery_residual_rad must be positive")
        if recovery_residual > fault_residual:
            raise ValueError("recovery_residual_rad must not exceed fault_residual_rad")
        if max_std <= 0.0:
            raise ValueError("max_attitude_std_rad must be positive")
        if alert_std < 0.0:
            raise ValueError("alert_attitude_std_rad must be non-negative")
        if alert_std > max_std:
            raise ValueError("alert_attitude_std_rad must not exceed max_attitude_std_rad")
        if jump_gate <= 0.0:
            raise ValueError("attitude_jump_gate_rad must be positive")
        object.__setattr__(self, "fault_declare_after_rejects", reject_count)
        object.__setattr__(self, "recovery_hits", recovery_count)
        object.__setattr__(self, "fault_residual_rad", fault_residual)
        object.__setattr__(self, "recovery_residual_rad", recovery_residual)
        object.__setattr__(self, "max_attitude_std_rad", max_std)
        object.__setattr__(self, "alert_attitude_std_rad", alert_std)
        object.__setattr__(self, "attitude_jump_gate_rad", jump_gate)


def _validate_channel_tuple(values: tuple[str, ...], name: str) -> None:
    if any(not isinstance(value, str) or not value.strip() for value in values):
        raise ValueError(f"{name} must contain non-empty channel IDs")
    if len(set(values)) != len(values):
        raise ValueError(f"{name} must not contain duplicates")


@dataclass(frozen=True)
class AttitudeSnapshot:
    """Immutable monitor state at one update."""

    timestamp_s: float
    initialized: bool
    mode: IntegrityMode
    reason: str
    roll_rad: float | None
    pitch_rad: float | None
    yaw_rad: float | None
    attitude_std_rad: float | None
    residual_rms_rad: float | None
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
            if (
                self.roll_rad is None
                or self.pitch_rad is None
                or self.yaw_rad is None
                or self.attitude_std_rad is None
            ):
                raise ValueError("initialized snapshot requires attitude and std")
            if self.residual_rms_rad is None:
                raise ValueError("initialized snapshot requires residual RMS")
            roll = require_finite(self.roll_rad, "roll_rad")
            pitch = require_finite(self.pitch_rad, "pitch_rad")
            yaw = require_finite(self.yaw_rad, "yaw_rad")
            std = require_finite(self.attitude_std_rad, "attitude_std_rad")
            residual = require_finite(self.residual_rms_rad, "residual_rms_rad")
            if roll < -math.pi or roll > math.pi:
                raise ValueError("roll_rad must be within [-pi, pi]")
            if pitch < -_HALF_PI or pitch > _HALF_PI:
                raise ValueError("pitch_rad must be within [-pi/2, pi/2]")
            if yaw < -math.pi or yaw > math.pi:
                raise ValueError("yaw_rad must be within [-pi, pi]")
            if std < 0.0:
                raise ValueError("attitude_std_rad must be non-negative")
            if residual < 0.0:
                raise ValueError("residual_rms_rad must be non-negative")
            object.__setattr__(self, "roll_rad", roll)
            object.__setattr__(self, "pitch_rad", pitch)
            object.__setattr__(self, "yaw_rad", yaw)
            object.__setattr__(self, "attitude_std_rad", std)
            object.__setattr__(self, "residual_rms_rad", residual)
        else:
            if (
                self.roll_rad is not None
                or self.pitch_rad is not None
                or self.yaw_rad is not None
                or self.attitude_std_rad is not None
                or self.residual_rms_rad is not None
            ):
                raise ValueError("uninitialized snapshot must not contain attitude metrics")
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
class AttitudeEvent:
    """A stable monitor event tied to an immutable snapshot."""

    kind: str
    snapshot: AttitudeSnapshot
    previous_mode: IntegrityMode | None = None
    channel_id: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.kind, str) or not self.kind.strip():
            raise ValueError("kind must not be empty")
        if not isinstance(self.snapshot, AttitudeSnapshot):
            raise ValueError("snapshot must be an AttitudeSnapshot")
        if self.previous_mode is not None and not isinstance(self.previous_mode, IntegrityMode):
            raise ValueError("previous_mode must be an IntegrityMode or None")
        if self.channel_id is not None and (
            not isinstance(self.channel_id, str) or not self.channel_id.strip()
        ):
            raise ValueError("channel_id must be a non-empty string or None")


@dataclass(frozen=True)
class AttitudeUpdate:
    """Accepted/rejected observations and events from one monitor processing call."""

    snapshot: AttitudeSnapshot
    accepted_observations: tuple[AttitudeObservation, ...]
    rejected_observations: tuple[RejectedAttitudeMeasurement, ...]
    events: tuple[AttitudeEvent, ...]


@dataclass
class _ChannelFaultState:
    reject_streak: int = 0
    recovery_hits: int = 0
    active: bool = False


def _residual_rad(observation: AttitudeObservation, solution: AttitudeSolution) -> float:
    observation_quaternion = quaternion_from_euler(
        observation.roll_rad,
        observation.pitch_rad,
        observation.yaw_rad,
    )
    return quaternion_angle_rad(observation_quaternion, solution.quaternion)


class AttitudeIntegrityMonitor:
    """Monitor redundant inertial attitude channels and fail closed on attitude anomalies."""

    def __init__(
        self,
        channels: Iterable[str],
        *,
        measurement_config: MeasurementConfig | None = None,
        solver_config: AttitudeSolverConfig | None = None,
        integrity_config: IntegrityConfig | None = None,
    ) -> None:
        self._gate = AttitudeMeasurementGate(
            channels,
            measurement_config if measurement_config is not None else MeasurementConfig(),
        )
        self._channel_ids = self._gate.channel_ids
        self._measurement_config = self._gate.config
        self._solver_config = solver_config if solver_config is not None else AttitudeSolverConfig()
        self._integrity_config = (
            integrity_config if integrity_config is not None else IntegrityConfig()
        )
        self._health = SourceHealthMonitor(self._channel_ids, SourceHealthConfig())
        self._faults = {channel_id: _ChannelFaultState() for channel_id in self._channel_ids}
        self._last_accept_s: dict[str, float] = {}
        self._solution: AttitudeSolution | None = None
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
    def solver_config(self) -> AttitudeSolverConfig:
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
        """Clear attitude state, latched fault state, and per-channel counters."""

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
        solution: AttitudeSolution | None = None,
    ) -> AttitudeSnapshot:
        faulted = tuple(
            channel_id for channel_id in self._channel_ids if self._faults[channel_id].active
        )
        ages = self._channel_ages(timestamp_s)
        if solution is None:
            return AttitudeSnapshot(
                timestamp_s=timestamp_s,
                initialized=False,
                mode=mode,
                reason=reason,
                roll_rad=None,
                pitch_rad=None,
                yaw_rad=None,
                attitude_std_rad=None,
                residual_rms_rad=None,
                inlier_count=0,
                total_count=0,
                active_channels=(),
                faulted_channels=faulted,
                channel_ages_s=ages,
            )
        return AttitudeSnapshot(
            timestamp_s=timestamp_s,
            initialized=True,
            mode=mode,
            reason=reason,
            roll_rad=solution.roll_rad,
            pitch_rad=solution.pitch_rad,
            yaw_rad=solution.yaw_rad,
            attitude_std_rad=solution.attitude_std_rad,
            residual_rms_rad=solution.residual_rms_rad,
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
        snapshot: AttitudeSnapshot,
        pending: Sequence[tuple[str, str | None]],
        previous_mode: IntegrityMode | None,
    ) -> tuple[AttitudeEvent, ...]:
        events: list[AttitudeEvent] = []
        for kind, channel_id in pending:
            prior = previous_mode if kind == "mode-changed" else None
            events.append(
                AttitudeEvent(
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
        gate_rejected: tuple[RejectedAttitudeMeasurement, ...],
        gate_accepted: tuple[AttitudeObservation, ...],
    ) -> AttitudeUpdate:
        self._latched_untrusted = True
        self._solution = None
        self._last_timestamp_s = now_s
        previous_mode = self._last_mode
        snapshot = self._snapshot(now_s, IntegrityMode.UNTRUSTED, reason, solution=None)
        self._last_mode = IntegrityMode.UNTRUSTED
        rejected = list(gate_rejected)
        rejected.extend(
            RejectedAttitudeMeasurement(observation, reason) for observation in gate_accepted
        )
        event = AttitudeEvent(
            kind="untrusted-latched",
            snapshot=snapshot,
            previous_mode=previous_mode,
            channel_id=None,
        )
        return AttitudeUpdate(
            snapshot=snapshot,
            accepted_observations=(),
            rejected_observations=tuple(rejected),
            events=(event,),
        )

    def process(
        self,
        observations: Iterable[AttitudeObservation],
        now_s: float,
    ) -> AttitudeUpdate:
        """Process one local attitude scan and return a fail-closed snapshot and events."""

        samples = tuple(observations)
        try:
            now = require_finite(now_s, "now_s")
        except ValueError:
            gate_result = self._gate.filter(samples, now_s)
            self._latched_untrusted = True
            self._solution = None
            previous_mode = self._last_mode
            snapshot = self._snapshot(
                self._last_timestamp_s,
                IntegrityMode.UNTRUSTED,
                "clock-invalid",
                solution=None,
            )
            self._last_mode = IntegrityMode.UNTRUSTED
            event = AttitudeEvent(
                kind="untrusted-latched",
                snapshot=snapshot,
                previous_mode=previous_mode,
                channel_id=None,
            )
            return AttitudeUpdate(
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
                RejectedAttitudeMeasurement(observation, "monitor-untrusted")
                for observation in gate_accepted
            )
            return AttitudeUpdate(
                snapshot=snapshot,
                accepted_observations=(),
                rejected_observations=tuple(latched_rejected),
                events=(),
            )

        pending: list[tuple[str, str | None]] = []
        rejected: list[RejectedAttitudeMeasurement] = list(gate_rejected)

        # First initialization path.
        if self._solution is None:
            try:
                solution = solve_attitude(gate_accepted, self._solver_config)
            except AttitudeError as exc:
                if exc.reason in {"insufficient-observations", "insufficient-inliers"}:
                    rejected.extend(
                        RejectedAttitudeMeasurement(observation, "solver-not-ready")
                        for observation in gate_accepted
                    )
                    snapshot = self._snapshot(
                        now,
                        IntegrityMode.INITIALIZING,
                        "awaiting-observations",
                        solution=None,
                    )
                    self._last_timestamp_s = now
                    return AttitudeUpdate(
                        snapshot=snapshot,
                        accepted_observations=(),
                        rejected_observations=tuple(rejected),
                        events=(),
                    )
                return self._latch(now, f"solver-{exc.reason}", gate_rejected, gate_accepted)
            if solution.attitude_std_rad > self._integrity_config.max_attitude_std_rad:
                return self._latch(
                    now,
                    "attitude-uncertainty-exceeded",
                    gate_rejected,
                    gate_accepted,
                )
            pending.append(("initialized", None))
            accepted_init: list[AttitudeObservation] = []
            for observation in gate_accepted:
                fault = self._faults[observation.node_id]
                residual = _residual_rad(observation, solution)
                if residual > self._integrity_config.fault_residual_rad:
                    fault.reject_streak += 1
                    rejected.append(RejectedAttitudeMeasurement(observation, "residual-gate"))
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
            pending.append(("mode-changed", None))
            events = self._events_for(snapshot, pending, self._last_mode)
            self._last_mode = mode
            self._last_timestamp_s = now
            return AttitudeUpdate(
                snapshot=snapshot,
                accepted_observations=tuple(accepted_init),
                rejected_observations=tuple(rejected),
                events=events,
            )

        assert self._solution is not None
        previous = self._solution

        # Steady-state path: handle quarantined channels and recovery hysteresis.
        candidates: list[AttitudeObservation] = []
        for observation in gate_accepted:
            fault = self._faults[observation.node_id]
            if fault.active:
                residual = _residual_rad(observation, previous)
                if residual <= self._integrity_config.recovery_residual_rad:
                    fault.recovery_hits += 1
                    if fault.recovery_hits >= self._integrity_config.recovery_hits:
                        fault.active = False
                        fault.reject_streak = 0
                        fault.recovery_hits = 0
                        pending.append(("channel-fault-cleared", observation.node_id))
                        candidates.append(observation)
                    else:
                        rejected.append(
                            RejectedAttitudeMeasurement(observation, "fault-quarantine")
                        )
                else:
                    fault.recovery_hits = 0
                    rejected.append(RejectedAttitudeMeasurement(observation, "residual-gate"))
            else:
                candidates.append(observation)

        try:
            solution = solve_attitude(candidates, self._solver_config)
        except AttitudeError as exc:
            reason = f"solver-{exc.reason}"
            return self._latch(now, reason, gate_rejected, gate_accepted)

        if solution.attitude_std_rad > self._integrity_config.max_attitude_std_rad:
            return self._latch(
                now,
                "attitude-uncertainty-exceeded",
                gate_rejected,
                gate_accepted,
            )
        if (
            quaternion_angle_rad(solution.quaternion, previous.quaternion)
            > self._integrity_config.attitude_jump_gate_rad
        ):
            return self._latch(now, "attitude-jump", gate_rejected, gate_accepted)

        accepted: list[AttitudeObservation] = []
        for observation in candidates:
            fault = self._faults[observation.node_id]
            residual = _residual_rad(observation, solution)
            if residual > self._integrity_config.fault_residual_rad:
                fault.reject_streak += 1
                fault.recovery_hits = 0
                rejected.append(RejectedAttitudeMeasurement(observation, "residual-gate"))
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
        return AttitudeUpdate(
            snapshot=snapshot,
            accepted_observations=tuple(accepted),
            rejected_observations=tuple(rejected),
            events=events,
        )

    def _healthy_mode(
        self,
        solution: AttitudeSolution,
        rejected: Sequence[RejectedAttitudeMeasurement],
    ) -> IntegrityMode:
        if any(fault.active for fault in self._faults.values()):
            return IntegrityMode.DEGRADED
        if solution.attitude_std_rad > self._integrity_config.alert_attitude_std_rad:
            return IntegrityMode.DEGRADED
        if rejected:
            return IntegrityMode.DEGRADED
        return IntegrityMode.MONITORING

    def _mode_reason(
        self,
        solution: AttitudeSolution,
        rejected: Sequence[RejectedAttitudeMeasurement],
        mode: IntegrityMode,
    ) -> str:
        if mode is IntegrityMode.MONITORING:
            return "monitoring"
        if any(fault.active for fault in self._faults.values()):
            return "channel-excluded"
        if solution.attitude_std_rad > self._integrity_config.alert_attitude_std_rad:
            return "attitude-uncertainty-high"
        if rejected:
            return "measurement-rejected"
        return "degraded"
