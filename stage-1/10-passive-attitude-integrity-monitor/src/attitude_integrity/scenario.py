"""Deterministic attitude-integrity scenario over core, runtime, and an attitude source."""

from __future__ import annotations

import math
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass

from .adapters import AttitudeObservationSource, default_channel_ids
from .core.attitude import AttitudeSolverConfig
from .core.integrity import (
    AttitudeEvent,
    AttitudeIntegrityMonitor,
    AttitudeSnapshot,
    AttitudeUpdate,
    IntegrityConfig,
    IntegrityMode,
    higher_mode,
)
from .core.measurement import MeasurementConfig, SourceHealthConfig, SourceHealthMonitor
from .runtime import EventLevel, EventLog, Supervisor
from .runtime.clock import Clock


@dataclass(frozen=True)
class AttitudeReport:
    """Summary of one finite attitude-integrity monitor run."""

    steps: int
    final_state: str
    degraded_reason: str | None
    accepted_measurements: int
    rejected_measurements: int
    mode_events: int
    fault_events: int
    recovery_events: int
    highest_mode: IntegrityMode
    final_snapshot: AttitudeSnapshot


def _snapshot_data(snapshot: AttitudeSnapshot) -> dict[str, object]:
    return {
        "mode": snapshot.mode.value,
        "reason": snapshot.reason,
        "initialized": snapshot.initialized,
        "roll_rad": snapshot.roll_rad,
        "pitch_rad": snapshot.pitch_rad,
        "yaw_rad": snapshot.yaw_rad,
        "attitude_std_rad": snapshot.attitude_std_rad,
        "residual_rms_rad": snapshot.residual_rms_rad,
        "inlier_count": snapshot.inlier_count,
        "total_count": snapshot.total_count,
        "active_channels": list(snapshot.active_channels),
        "faulted_channels": list(snapshot.faulted_channels),
        "channel_ages_s": {channel_id: age for channel_id, age in snapshot.channel_ages_s},
    }


def _emit_attitude_event(
    events: EventLog,
    event: AttitudeEvent,
    step: int,
) -> None:
    snapshot = event.snapshot
    if event.kind in {"channel-fault-declared", "untrusted-latched"}:
        level = EventLevel.ERROR
    elif event.kind in {"channel-fault-cleared", "mode-changed"}:
        level = EventLevel.WARNING
    else:
        level = EventLevel.INFO
    data = {"step": step, **_snapshot_data(snapshot)}
    if event.channel_id is not None:
        data["channel_id"] = event.channel_id
    if event.previous_mode is not None:
        data["previous_mode"] = event.previous_mode.value
    events.emit(f"attitude.{event.kind}", component="scenario", level=level, data=data)


def run_attitude(
    source: AttitudeObservationSource,
    supervisor: Supervisor,
    events: EventLog,
    clock: Clock,
    channels: Iterable[str] | None = None,
    *,
    measurement_config: MeasurementConfig | None = None,
    solver_config: AttitudeSolverConfig | None = None,
    integrity_config: IntegrityConfig | None = None,
    health_config: SourceHealthConfig | None = None,
    dt_s: float = 0.25,
    max_steps: int = 100,
    wait_fn: Callable[[float], object] | None = None,
    inject_supervisor_fault_at_step: int | None = None,
) -> AttitudeReport:
    """Run a finite read-only passive attitude-integrity watch loop.

    The loop consumes local attitude observations and only publishes attitude/trust state.
    It never accesses IMU or inertial-sensor hardware, a flight controller, or an actuator.
    A stale/faulted supervisor, a latched ``UNTRUSTED`` result, or an invalid clock fails
    closed. ``wait_fn`` owns scan timing.
    """

    if not math.isfinite(dt_s) or dt_s <= 0.0:
        raise ValueError("dt_s must be finite and positive")
    if isinstance(max_steps, bool) or not isinstance(max_steps, int) or max_steps <= 0:
        raise ValueError("max_steps must be a positive integer")
    if inject_supervisor_fault_at_step is not None:
        if (
            isinstance(inject_supervisor_fault_at_step, bool)
            or not isinstance(inject_supervisor_fault_at_step, int)
            or inject_supervisor_fault_at_step < 0
        ):
            raise ValueError("inject_supervisor_fault_at_step must be a non-negative integer")
    wait = wait_fn if wait_fn is not None else time.sleep
    channel_ids = tuple(channels) if channels is not None else default_channel_ids()
    monitor = AttitudeIntegrityMonitor(
        channel_ids,
        measurement_config=measurement_config,
        solver_config=solver_config,
        integrity_config=integrity_config,
    )
    health = SourceHealthMonitor(monitor.channel_ids, health_config or SourceHealthConfig())

    accepted_total = 0
    rejected_total = 0
    mode_events = 0
    fault_events = 0
    recovery_events = 0
    highest_mode = IntegrityMode.INITIALIZING
    steps = 0
    degraded_reason: str | None = None
    last_snapshot = monitor.process((), clock.monotonic()).snapshot

    for index in range(max_steps):
        steps = index + 1
        if index == inject_supervisor_fault_at_step:
            supervisor.fault("injected-test-fault")
        if not supervisor.is_ok():
            degraded_reason = f"supervisor-{supervisor.state.value.lower()}"
            events.emit(
                "attitude.degraded",
                component="scenario",
                level=EventLevel.WARNING,
                data={
                    **_snapshot_data(last_snapshot),
                    "step": index,
                    "reason": degraded_reason,
                    "detail": supervisor.reason or "unknown",
                },
            )
            break

        now_s = clock.monotonic()
        raw_samples = source.scan(now_s)
        update: AttitudeUpdate = monitor.process(raw_samples, now_s)
        last_snapshot = update.snapshot
        accepted_total += len(update.accepted_observations)
        rejected_total += len(update.rejected_observations)
        highest_mode = higher_mode(highest_mode, update.snapshot.mode)
        for observation in update.accepted_observations:
            health.observe(observation.node_id, now_s)
        for rejected in update.rejected_observations:
            events.emit(
                "measurement.rejected",
                component="scenario",
                level=EventLevel.WARNING,
                data={
                    "step": index,
                    "node_id": rejected.sample.node_id,
                    "roll_rad": rejected.sample.roll_rad,
                    "pitch_rad": rejected.sample.pitch_rad,
                    "yaw_rad": rejected.sample.yaw_rad,
                    "uncertainty_rad": rejected.sample.uncertainty_rad,
                    "reason": rejected.reason,
                },
            )
        for event in update.events:
            if event.kind == "mode-changed":
                mode_events += 1
            elif event.kind == "channel-fault-declared":
                fault_events += 1
            elif event.kind == "channel-fault-cleared":
                recovery_events += 1
        for event in update.events:
            _emit_attitude_event(events, event, index)
        events.emit(
            "attitude.scan",
            component="scenario",
            data={
                "step": index,
                "accepted_measurements": len(update.accepted_observations),
                "rejected_measurements": len(update.rejected_observations),
                "online_channels": sorted(health.online_ids(now_s)),
                "channel_status": health.status(now_s),
                **_snapshot_data(update.snapshot),
            },
        )
        if update.snapshot.mode is IntegrityMode.UNTRUSTED:
            degraded_reason = "integrity-untrusted"
            break

        wait(dt_s)
        supervisor.heartbeat()

    if last_snapshot.mode is IntegrityMode.UNTRUSTED:
        final_state = "UNTRUSTED"
    elif degraded_reason is not None:
        final_state = "DEGRADED"
    elif last_snapshot.mode is IntegrityMode.DEGRADED:
        final_state = "DEGRADED"
    elif last_snapshot.mode is IntegrityMode.INITIALIZING:
        final_state = "INITIALIZING"
    else:
        final_state = "COMPLETE"
    events.emit(
        "attitude.end",
        component="scenario",
        level=EventLevel.WARNING if final_state != "COMPLETE" else EventLevel.INFO,
        data={
            "steps": steps,
            "final_state": final_state,
            "degraded_reason": degraded_reason or "completed",
            "accepted_measurements": accepted_total,
            "rejected_measurements": rejected_total,
            "mode_events": mode_events,
            "fault_events": fault_events,
            "recovery_events": recovery_events,
            "highest_mode": highest_mode.value,
            "final_mode": last_snapshot.mode.value,
            "final_reason": last_snapshot.reason,
            "final_roll_rad": last_snapshot.roll_rad,
            "final_pitch_rad": last_snapshot.pitch_rad,
            "final_yaw_rad": last_snapshot.yaw_rad,
            "final_attitude_std_rad": last_snapshot.attitude_std_rad,
            "final_residual_rms_rad": last_snapshot.residual_rms_rad,
            "final_inlier_count": last_snapshot.inlier_count,
            "final_total_count": last_snapshot.total_count,
            "final_faulted_channels": list(last_snapshot.faulted_channels),
        },
    )
    return AttitudeReport(
        steps=steps,
        final_state=final_state,
        degraded_reason=degraded_reason,
        accepted_measurements=accepted_total,
        rejected_measurements=rejected_total,
        mode_events=mode_events,
        fault_events=fault_events,
        recovery_events=recovery_events,
        highest_mode=highest_mode,
        final_snapshot=last_snapshot,
    )
