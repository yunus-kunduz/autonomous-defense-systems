"""Deterministic acoustic-bearing scenario over core, runtime, and a TDOA source feed."""

from __future__ import annotations

import math
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass

from .adapters import AcousticObservationSource, default_microphone_array
from .core.geometry import BearingSolverConfig, MicrophoneSpec
from .core.integrity import (
    AcousticBearingMonitor,
    AcousticEvent,
    AcousticSnapshot,
    AcousticUpdate,
    IntegrityConfig,
    IntegrityMode,
    higher_mode,
)
from .core.measurement import MeasurementConfig, SourceHealthConfig, SourceHealthMonitor
from .runtime import EventLevel, EventLog, Supervisor
from .runtime.clock import Clock


@dataclass(frozen=True)
class AcousticReport:
    """Summary of one finite acoustic-bearing monitor run."""

    steps: int
    final_state: str
    degraded_reason: str | None
    accepted_measurements: int
    rejected_measurements: int
    mode_events: int
    fault_events: int
    recovery_events: int
    highest_mode: IntegrityMode
    final_snapshot: AcousticSnapshot


def _snapshot_data(snapshot: AcousticSnapshot) -> dict[str, object]:
    return {
        "mode": snapshot.mode.value,
        "reason": snapshot.reason,
        "initialized": snapshot.initialized,
        "bearing_deg": snapshot.bearing_deg,
        "bearing_std_deg": snapshot.bearing_std_deg,
        "residual_rms_s": snapshot.residual_rms_s,
        "inlier_count": snapshot.inlier_count,
        "active_channels": list(snapshot.active_channels),
        "faulted_channels": list(snapshot.faulted_channels),
        "channel_ages_s": {channel_id: age for channel_id, age in snapshot.channel_ages_s},
    }


def _emit_acoustic_event(
    events: EventLog,
    event: AcousticEvent,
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
    events.emit(f"acoustic.{event.kind}", component="scenario", level=level, data=data)


def run_acoustic(
    source: AcousticObservationSource,
    supervisor: Supervisor,
    events: EventLog,
    clock: Clock,
    microphones: Iterable[MicrophoneSpec] | None = None,
    reference_id: str = "MIC0",
    *,
    measurement_config: MeasurementConfig | None = None,
    solver_config: BearingSolverConfig | None = None,
    integrity_config: IntegrityConfig | None = None,
    health_config: SourceHealthConfig | None = None,
    dt_s: float = 0.25,
    max_steps: int = 100,
    wait_fn: Callable[[float], object] | None = None,
    inject_supervisor_fault_at_step: int | None = None,
) -> AcousticReport:
    """Run a finite read-only passive acoustic-bearing watch loop.

    The loop consumes local TDOA observations and only publishes bearing/trust state. It
    never captures audio or drives an effector. A stale/faulted supervisor, a latched
    ``UNTRUSTED`` result, or an invalid clock fails closed. ``wait_fn`` owns scan timing.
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
    array = tuple(microphones) if microphones is not None else default_microphone_array()
    monitor = AcousticBearingMonitor(
        array,
        reference_id,
        measurement_config=measurement_config,
        solver_config=solver_config,
        integrity_config=integrity_config,
    )
    health = SourceHealthMonitor(monitor.node_ids, health_config or SourceHealthConfig())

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
                "acoustic.degraded",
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
        update: AcousticUpdate = monitor.process(raw_samples, now_s)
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
                    "reference_id": rejected.sample.reference_id,
                    "tdoa_s": rejected.sample.tdoa_s,
                    "uncertainty_s": rejected.sample.uncertainty_s,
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
            _emit_acoustic_event(events, event, index)
        events.emit(
            "acoustic.scan",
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
        "acoustic.end",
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
            "final_bearing_deg": last_snapshot.bearing_deg,
            "final_bearing_std_deg": last_snapshot.bearing_std_deg,
            "final_residual_rms_s": last_snapshot.residual_rms_s,
            "final_inlier_count": last_snapshot.inlier_count,
            "final_faulted_channels": list(last_snapshot.faulted_channels),
        },
    )
    return AcousticReport(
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
