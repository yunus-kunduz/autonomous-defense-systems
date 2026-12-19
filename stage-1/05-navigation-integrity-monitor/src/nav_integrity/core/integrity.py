"""Innovation-gated navigation integrity monitor with fault detection and exclusion.

The monitor fuses absolute GNSS position and odometry velocity samples only after gating,
detects inconsistent measurements with a Mahalanobis innovation test, quarantines a faulty
source after repeated rejections, and reports whether navigation state may be trusted. It
never produces a control command or actuator output.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from enum import Enum

from .filter import FilterConfig, FilterError, FilterState, Innovation, NavigationFilter
from .geometry import Vector2, require_finite
from .measurement import (
    MeasurementConfig,
    MeasurementGate,
    NavigationSample,
    RejectedMeasurement,
    SensorKind,
    SensorSpec,
    validate_sensor_registry,
)


class IntegrityMode(str, Enum):
    """Trust state of the fused navigation solution."""

    INITIALIZING = "INITIALIZING"
    NOMINAL = "NOMINAL"
    DEGRADED = "DEGRADED"
    UNTRUSTED = "UNTRUSTED"


_MODE_RANK = {
    IntegrityMode.INITIALIZING: 0,
    IntegrityMode.NOMINAL: 1,
    IntegrityMode.DEGRADED: 2,
    IntegrityMode.UNTRUSTED: 3,
}


def higher_mode(first: IntegrityMode, second: IntegrityMode) -> IntegrityMode:
    """Return the more severe of two integrity modes."""

    return first if _MODE_RANK[first] >= _MODE_RANK[second] else second


@dataclass(frozen=True)
class IntegrityConfig:
    """Thresholds for innovation gating, source exclusion, and trust limits."""

    position_gate_chi2: float = 13.8155
    velocity_gate_chi2: float = 13.8155
    protection_level_factor: float = 3.0
    alert_limit_m: float = 10.0
    untrusted_position_std_m: float = 20.0
    absolute_stale_after_s: float = 1.5
    fault_declare_after_rejects: int = 2
    recovery_hits: int = 3

    def __post_init__(self) -> None:
        position_gate = require_finite(self.position_gate_chi2, "position_gate_chi2")
        velocity_gate = require_finite(self.velocity_gate_chi2, "velocity_gate_chi2")
        factor = require_finite(self.protection_level_factor, "protection_level_factor")
        alert_limit = require_finite(self.alert_limit_m, "alert_limit_m")
        untrusted_std = require_finite(self.untrusted_position_std_m, "untrusted_position_std_m")
        stale_after = require_finite(self.absolute_stale_after_s, "absolute_stale_after_s")
        if position_gate <= 0.0:
            raise ValueError("position_gate_chi2 must be positive")
        if velocity_gate <= 0.0:
            raise ValueError("velocity_gate_chi2 must be positive")
        if factor <= 0.0:
            raise ValueError("protection_level_factor must be positive")
        if alert_limit <= 0.0:
            raise ValueError("alert_limit_m must be positive")
        if untrusted_std <= 0.0:
            raise ValueError("untrusted_position_std_m must be positive")
        if stale_after <= 0.0:
            raise ValueError("absolute_stale_after_s must be positive")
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
        object.__setattr__(self, "position_gate_chi2", position_gate)
        object.__setattr__(self, "velocity_gate_chi2", velocity_gate)
        object.__setattr__(self, "protection_level_factor", factor)
        object.__setattr__(self, "alert_limit_m", alert_limit)
        object.__setattr__(self, "untrusted_position_std_m", untrusted_std)
        object.__setattr__(self, "absolute_stale_after_s", stale_after)


@dataclass(frozen=True)
class IntegritySnapshot:
    """One immutable navigation-trust snapshot."""

    timestamp_s: float
    initialized: bool
    mode: IntegrityMode
    reason: str
    position: Vector2 | None
    velocity: Vector2 | None
    position_std_m: float
    velocity_std_mps: float
    protection_level_m: float
    faulted_sensors: tuple[str, ...]
    gnss_fault: bool
    dead_reckoning: bool
    absolute_age_s: float | None
    odometry_age_s: float | None

    def __post_init__(self) -> None:
        timestamp = require_finite(self.timestamp_s, "timestamp_s")
        position_std = require_finite(self.position_std_m, "position_std_m")
        velocity_std = require_finite(self.velocity_std_mps, "velocity_std_mps")
        protection_level = require_finite(self.protection_level_m, "protection_level_m")
        if position_std < 0.0 or velocity_std < 0.0 or protection_level < 0.0:
            raise ValueError("uncertainty values must be non-negative")
        if not self.reason.strip():
            raise ValueError("reason must not be empty")
        object.__setattr__(self, "timestamp_s", timestamp)
        object.__setattr__(self, "position_std_m", position_std)
        object.__setattr__(self, "velocity_std_mps", velocity_std)
        object.__setattr__(self, "protection_level_m", protection_level)


@dataclass(frozen=True)
class IntegrityEvent:
    """A trust-state transition emitted by the monitor."""

    kind: str
    snapshot: IntegritySnapshot
    sensor_id: str | None = None
    previous_mode: IntegrityMode | None = None


@dataclass(frozen=True)
class IntegrityUpdate:
    """One monitor update, including only measurements actually applied to the filter."""

    snapshot: IntegritySnapshot
    accepted: tuple[NavigationSample, ...]
    rejected: tuple[RejectedMeasurement, ...]
    events: tuple[IntegrityEvent, ...]


@dataclass
class _SensorFaultState:
    reject_streak: int = 0
    recovery_hits: int = 0
    active: bool = False


class NavigationIntegrityMonitor:
    """Gate, fuse, and assess the trustworthiness of planar navigation measurements."""

    def __init__(
        self,
        sensors: Iterable[SensorSpec],
        *,
        measurement_config: MeasurementConfig | None = None,
        filter_config: FilterConfig | None = None,
        integrity_config: IntegrityConfig | None = None,
    ) -> None:
        self._sensors = validate_sensor_registry(sensors)
        self._gate = MeasurementGate(self._sensors, measurement_config)
        self._filter = NavigationFilter(filter_config)
        self._config = integrity_config if integrity_config is not None else IntegrityConfig()
        self._faults = {sensor_id: _SensorFaultState() for sensor_id in self._sensors}
        self._last_accept_s: dict[str, float] = {}
        self._latched_untrusted = False
        self._last_timestamp_s = 0.0
        self._last_mode = IntegrityMode.INITIALIZING

    @property
    def sensors(self) -> dict[str, SensorSpec]:
        return dict(self._sensors)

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
        samples: Iterable[NavigationSample],
        now_s: float,
    ) -> IntegrityUpdate:
        """Gate and process one deterministic measurement scan."""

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
                RejectedMeasurement(sample, "monitor-untrusted") for sample in gate_result.accepted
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
                    RejectedMeasurement(sample, f"filter-{exc.reason}")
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

        accepted: list[NavigationSample] = []
        rejected = list(gate_result.rejected)
        pending: list[tuple[str, str | None]] = []
        ordered = sorted(
            gate_result.accepted,
            key=lambda sample: (
                0 if sample.kind is SensorKind.GNSS_POSITION else 1,
                sample.sensor_id,
            ),
        )
        for sample in ordered:
            if sample.kind is SensorKind.GNSS_POSITION:
                self._process_position(sample, now, accepted, rejected, pending)
            else:
                self._process_velocity(sample, now, accepted, rejected, pending)

        has_recent_absolute = self._has_recent_absolute(now)
        active_faults = tuple(
            sorted(sensor_id for sensor_id, fault in self._faults.items() if fault.active)
        )
        position_faults = tuple(
            sensor_id
            for sensor_id in active_faults
            if self._sensors[sensor_id].kind is SensorKind.GNSS_POSITION
        )
        velocity_faults = tuple(
            sensor_id
            for sensor_id in active_faults
            if self._sensors[sensor_id].kind is SensorKind.ODOMETRY_VELOCITY
        )
        state = self._filter.state
        if state is None:
            mode = IntegrityMode.INITIALIZING
            reason = "awaiting-position"
        else:
            if state.position_std_m > self._config.untrusted_position_std_m:
                self._latched_untrusted = True
                mode = IntegrityMode.UNTRUSTED
                reason = "covariance-exceeded"
                pending.append(("untrusted-latched", None))
            else:
                if position_faults:
                    reason = "gnss-excluded"
                elif velocity_faults:
                    reason = "odometry-excluded"
                elif not has_recent_absolute:
                    reason = "absolute-stale"
                elif (
                    self._config.protection_level_factor * state.position_std_m
                    > self._config.alert_limit_m
                ):
                    reason = "protection-level"
                elif rejected:
                    reason = "measurement-rejected"
                else:
                    reason = "nominal"
                mode = IntegrityMode.NOMINAL if reason == "nominal" else IntegrityMode.DEGRADED
        snapshot = self._make_snapshot(now, mode=mode, reason=reason)
        if mode is not self._last_mode:
            pending.append(("mode-changed", None))
        events = tuple(
            IntegrityEvent(
                kind,
                snapshot,
                sensor_id=sensor_id,
                previous_mode=self._last_mode if kind == "mode-changed" else None,
            )
            for kind, sensor_id in pending
        )
        self._last_mode = mode
        self._last_timestamp_s = now
        return IntegrityUpdate(snapshot, tuple(accepted), tuple(rejected), events)

    def _process_position(
        self,
        sample: NavigationSample,
        now: float,
        accepted: list[NavigationSample],
        rejected: list[RejectedMeasurement],
        pending: list[tuple[str, str | None]],
    ) -> None:
        if not self._filter.is_initialized:
            self._filter.initialize(sample.vector(), now)
            self._last_accept_s[sample.sensor_id] = now
            accepted.append(sample)
            pending.append(("initialized", sample.sensor_id))
            return
        try:
            innovation = self._filter.position_innovation(sample.vector(), sample.sigma)
        except FilterError:
            rejected.append(RejectedMeasurement(sample, "filter-error"))
            return
        self._apply_sample(
            sample,
            now,
            innovation,
            self._config.position_gate_chi2,
            lambda: self._filter.update_position(sample.vector(), sample.sigma),
            accepted,
            rejected,
            pending,
        )

    def _process_velocity(
        self,
        sample: NavigationSample,
        now: float,
        accepted: list[NavigationSample],
        rejected: list[RejectedMeasurement],
        pending: list[tuple[str, str | None]],
    ) -> None:
        if not self._filter.is_initialized:
            rejected.append(RejectedMeasurement(sample, "filter-not-initialized"))
            return
        try:
            innovation = self._filter.velocity_innovation(sample.vector(), sample.sigma)
        except FilterError:
            rejected.append(RejectedMeasurement(sample, "filter-error"))
            return
        self._apply_sample(
            sample,
            now,
            innovation,
            self._config.velocity_gate_chi2,
            lambda: self._filter.update_velocity(sample.vector(), sample.sigma),
            accepted,
            rejected,
            pending,
        )

    def _apply_sample(
        self,
        sample: NavigationSample,
        now: float,
        innovation: Innovation,
        gate_chi2: float,
        update: Callable[[], FilterState],
        accepted: list[NavigationSample],
        rejected: list[RejectedMeasurement],
        pending: list[tuple[str, str | None]],
    ) -> None:
        fault = self._faults[sample.sensor_id]
        if fault.active:
            if innovation.mahalanobis_sq <= gate_chi2:
                fault.recovery_hits += 1
                if fault.recovery_hits >= self._config.recovery_hits:
                    update()
                    fault.active = False
                    fault.reject_streak = 0
                    fault.recovery_hits = 0
                    self._last_accept_s[sample.sensor_id] = now
                    accepted.append(sample)
                    pending.append(("fault-cleared", sample.sensor_id))
                else:
                    rejected.append(RejectedMeasurement(sample, "fault-quarantine"))
            else:
                fault.recovery_hits = 0
                rejected.append(RejectedMeasurement(sample, "innovation-gate"))
            return

        if innovation.mahalanobis_sq <= gate_chi2:
            update()
            fault.reject_streak = 0
            fault.recovery_hits = 0
            self._last_accept_s[sample.sensor_id] = now
            accepted.append(sample)
            return

        fault.reject_streak += 1
        fault.recovery_hits = 0
        rejected.append(RejectedMeasurement(sample, "innovation-gate"))
        if fault.reject_streak >= self._config.fault_declare_after_rejects:
            fault.active = True
            pending.append(("fault-declared", sample.sensor_id))

    def _has_recent_absolute(self, now: float) -> bool:
        position_ids = [
            sensor_id
            for sensor_id, spec in self._sensors.items()
            if spec.kind is SensorKind.GNSS_POSITION
        ]
        accepted_times = [
            self._last_accept_s[sensor_id]
            for sensor_id in position_ids
            if sensor_id in self._last_accept_s
        ]
        if not accepted_times:
            return False
        return now - max(accepted_times) <= self._config.absolute_stale_after_s

    def _make_snapshot(
        self,
        timestamp_s: float,
        *,
        mode: IntegrityMode,
        reason: str,
    ) -> IntegritySnapshot:
        state = self._filter.state
        active_faults = tuple(
            sorted(sensor_id for sensor_id, fault in self._faults.items() if fault.active)
        )
        position_ids = [
            sensor_id
            for sensor_id, spec in self._sensors.items()
            if spec.kind is SensorKind.GNSS_POSITION
        ]
        velocity_ids = [
            sensor_id
            for sensor_id, spec in self._sensors.items()
            if spec.kind is SensorKind.ODOMETRY_VELOCITY
        ]
        absolute_age = self._age(position_ids, timestamp_s)
        odometry_age = self._age(velocity_ids, timestamp_s)
        position_faults = [
            sensor_id
            for sensor_id in active_faults
            if self._sensors[sensor_id].kind is SensorKind.GNSS_POSITION
        ]
        if state is None:
            return IntegritySnapshot(
                timestamp_s=timestamp_s,
                initialized=False,
                mode=mode,
                reason=reason,
                position=None,
                velocity=None,
                position_std_m=0.0,
                velocity_std_mps=0.0,
                protection_level_m=0.0,
                faulted_sensors=active_faults,
                gnss_fault=bool(position_faults),
                dead_reckoning=False,
                absolute_age_s=absolute_age,
                odometry_age_s=odometry_age,
            )
        return IntegritySnapshot(
            timestamp_s=timestamp_s,
            initialized=True,
            mode=mode,
            reason=reason,
            position=state.position,
            velocity=state.velocity,
            position_std_m=state.position_std_m,
            velocity_std_mps=state.velocity_std_mps,
            protection_level_m=self._config.protection_level_factor * state.position_std_m,
            faulted_sensors=active_faults,
            gnss_fault=bool(position_faults),
            dead_reckoning=(
                mode is not IntegrityMode.UNTRUSTED and not self._has_recent_absolute(timestamp_s)
            ),
            absolute_age_s=absolute_age,
            odometry_age_s=odometry_age,
        )

    def _age(self, sensor_ids: Iterable[str], now: float) -> float | None:
        times = [
            self._last_accept_s[sensor_id]
            for sensor_id in sensor_ids
            if sensor_id in self._last_accept_s
        ]
        if not times:
            return None
        age = now - max(times)
        return max(0.0, age)
