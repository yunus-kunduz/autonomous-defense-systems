"""Deterministic navigation-integrity scenario over core, runtime, and a sensor source."""

from __future__ import annotations

import math
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass

from .adapters import NavigationSensorSource
from .core.filter import FilterConfig
from .core.integrity import (
    IntegrityConfig,
    IntegrityMode,
    IntegritySnapshot,
    IntegrityUpdate,
    NavigationIntegrityMonitor,
    higher_mode,
)
from .core.measurement import (
    MeasurementConfig,
    SensorHealthConfig,
    SensorHealthMonitor,
    SensorSpec,
)
from .runtime import EventLevel, EventLog, Supervisor
from .runtime.clock import Clock


@dataclass(frozen=True)
class NavigationReport:
    """Summary of one finite navigation-integrity run."""

    steps: int
    final_state: str
    degraded_reason: str | None
    accepted_measurements: int
    rejected_measurements: int
    mode_events: int
    fault_events: int
    recovery_events: int
    highest_mode: IntegrityMode
    final_snapshot: IntegritySnapshot


def _snapshot_data(snapshot: IntegritySnapshot) -> dict[str, object]:
    return {
        "mode": snapshot.mode.value,
        "reason": snapshot.reason,
        "initialized": snapshot.initialized,
        "north_m": None if snapshot.position is None else snapshot.position.north,
        "east_m": None if snapshot.position is None else snapshot.position.east,
        "velocity_north_mps": (None if snapshot.velocity is None else snapshot.velocity.north),
        "velocity_east_mps": None if snapshot.velocity is None else snapshot.velocity.east,
        "position_std_m": snapshot.position_std_m,
        "velocity_std_mps": snapshot.velocity_std_mps,
        "protection_level_m": snapshot.protection_level_m,
        "faulted_sensors": list(snapshot.faulted_sensors),
        "gnss_fault": snapshot.gnss_fault,
        "dead_reckoning": snapshot.dead_reckoning,
        "absolute_age_s": snapshot.absolute_age_s,
        "odometry_age_s": snapshot.odometry_age_s,
    }


def _emit_integrity_event(
    events: EventLog,
    update: IntegrityUpdate,
    step: int,
) -> None:
    for event in update.events:
        snapshot = event.snapshot
        if event.kind in {"fault-declared", "untrusted-latched"}:
            level = EventLevel.ERROR
        elif event.kind in {"fault-cleared", "mode-changed"}:
            level = EventLevel.WARNING
        else:
            level = EventLevel.INFO
        data = {"step": step, **_snapshot_data(snapshot)}
        if event.sensor_id is not None:
            data["sensor_id"] = event.sensor_id
        if event.previous_mode is not None:
            data["previous_mode"] = event.previous_mode.value
        events.emit(f"navigation.{event.kind}", component="scenario", level=level, data=data)


def run_navigation(
    source: NavigationSensorSource,
    supervisor: Supervisor,
    events: EventLog,
    clock: Clock,
    sensors: Mapping[str, SensorSpec],
    *,
    measurement_config: MeasurementConfig | None = None,
    filter_config: FilterConfig | None = None,
    integrity_config: IntegrityConfig | None = None,
    health_config: SensorHealthConfig | None = None,
    dt_s: float = 0.5,
    max_steps: int = 100,
    wait_fn: Callable[[float], object] | None = None,
    inject_supervisor_fault_at_step: int | None = None,
) -> NavigationReport:
    """Run a finite read-only navigation-integrity watch loop.

    The loop consumes passive position/velocity measurements and only publishes trust and
    event state; it never commands a vehicle. A stale/faulted supervisor, a latched
    ``UNTRUSTED`` result, or a stale/future measurement fails closed. ``wait_fn`` owns scan
    timing: simulation advances a fake clock and a live source would use wall time.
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
    monitor = NavigationIntegrityMonitor(
        sensors.values(),
        measurement_config=measurement_config,
        filter_config=filter_config,
        integrity_config=integrity_config,
    )
    health = SensorHealthMonitor(monitor.sensors, health_config or SensorHealthConfig())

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
                "navigation.degraded",
                component="scenario",
                level=EventLevel.WARNING,
                data={
                    "step": index,
                    "reason": degraded_reason,
                    "detail": supervisor.reason or "unknown",
                    **_snapshot_data(last_snapshot),
                },
            )
            break

        now_s = clock.monotonic()
        raw_samples = source.scan(now_s)
        update = monitor.process(raw_samples, now_s)
        last_snapshot = update.snapshot
        accepted_total += len(update.accepted)
        rejected_total += len(update.rejected)
        highest_mode = higher_mode(highest_mode, update.snapshot.mode)
        for sample in update.accepted:
            health.observe(sample.sensor_id, now_s)
        for rejected in update.rejected:
            events.emit(
                "measurement.rejected",
                component="scenario",
                level=EventLevel.WARNING,
                data={
                    "step": index,
                    "sensor_id": rejected.sample.sensor_id,
                    "kind": rejected.sample.kind.value,
                    "reason": rejected.reason,
                },
            )
        for event in update.events:
            if event.kind == "mode-changed":
                mode_events += 1
            elif event.kind == "fault-declared":
                fault_events += 1
            elif event.kind == "fault-cleared":
                recovery_events += 1
        _emit_integrity_event(events, update, index)
        events.emit(
            "navigation.scan",
            component="scenario",
            data={
                "step": index,
                "accepted_measurements": len(update.accepted),
                "rejected_measurements": len(update.rejected),
                "online_sensors": sorted(health.online_ids(now_s)),
                "sensor_status": health.status(now_s),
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
    elif last_snapshot.mode is IntegrityMode.INITIALIZING:
        final_state = "INITIALIZING"
    else:
        final_state = "COMPLETE"
    events.emit(
        "navigation.end",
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
            "final_gnss_fault": last_snapshot.gnss_fault,
            "final_dead_reckoning": last_snapshot.dead_reckoning,
            "final_position_std_m": last_snapshot.position_std_m,
            "final_protection_level_m": last_snapshot.protection_level_m,
        },
    )
    return NavigationReport(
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
