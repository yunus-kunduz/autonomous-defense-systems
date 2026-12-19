"""Deterministic timing-integrity scenario over core, runtime, and a source feed."""

from __future__ import annotations

import math
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass

from .adapters import TimingSensorSource
from .core.filter import FilterConfig
from .core.integrity import (
    IntegrityConfig,
    IntegrityMode,
    IntegritySnapshot,
    IntegrityUpdate,
    TimingIntegrityMonitor,
    higher_mode,
)
from .core.measurement import (
    MeasurementConfig,
    SourceHealthConfig,
    SourceHealthMonitor,
    SourceSpec,
)
from .runtime import EventLevel, EventLog, Supervisor
from .runtime.clock import Clock


@dataclass(frozen=True)
class TimingReport:
    """Summary of one finite timing-integrity run."""

    steps: int
    final_state: str
    degraded_reason: str | None
    accepted_measurements: int
    rejected_measurements: int
    mode_events: int
    fault_events: int
    recovery_events: int
    holdover_events: int
    highest_mode: IntegrityMode
    final_snapshot: IntegritySnapshot


def _snapshot_data(snapshot: IntegritySnapshot) -> dict[str, object]:
    return {
        "mode": snapshot.mode.value,
        "reason": snapshot.reason,
        "initialized": snapshot.initialized,
        "offset_s": snapshot.offset_s,
        "drift_s_per_s": snapshot.drift_s_per_s,
        "offset_std_s": snapshot.offset_std_s,
        "drift_std_s_per_s": snapshot.drift_std_s_per_s,
        "protection_level_s": snapshot.protection_level_s,
        "faulted_sources": list(snapshot.faulted_sources),
        "reference_fault": snapshot.reference_fault,
        "holdover_active": snapshot.holdover_active,
        "reference_age_s": snapshot.reference_age_s,
        "backup_age_s": snapshot.backup_age_s,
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
        if event.source_id is not None:
            data["source_id"] = event.source_id
        if event.previous_mode is not None:
            data["previous_mode"] = event.previous_mode.value
        events.emit(f"timing.{event.kind}", component="scenario", level=level, data=data)


def run_timing(
    source: TimingSensorSource,
    supervisor: Supervisor,
    events: EventLog,
    clock: Clock,
    sources: Mapping[str, SourceSpec],
    *,
    measurement_config: MeasurementConfig | None = None,
    filter_config: FilterConfig | None = None,
    integrity_config: IntegrityConfig | None = None,
    health_config: SourceHealthConfig | None = None,
    dt_s: float = 0.5,
    max_steps: int = 100,
    wait_fn: Callable[[float], object] | None = None,
    inject_supervisor_fault_at_step: int | None = None,
) -> TimingReport:
    """Run a finite read-only timing-integrity watch loop.

    The loop consumes passive offset observations and only publishes trust/holdover state;
    it never changes a clock or network service. A stale/faulted supervisor, a latched
    ``UNTRUSTED`` result, a backward/invalid clock, or an exceeded holdover horizon fails
    closed. ``wait_fn`` owns scan timing: simulation advances a fake clock and a live
    source would use wall time.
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
    monitor = TimingIntegrityMonitor(
        sources.values(),
        measurement_config=measurement_config,
        filter_config=filter_config,
        integrity_config=integrity_config,
    )
    health = SourceHealthMonitor(monitor.sources, health_config or SourceHealthConfig())

    accepted_total = 0
    rejected_total = 0
    mode_events = 0
    fault_events = 0
    recovery_events = 0
    holdover_events = 0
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
                "timing.degraded",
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
        update = monitor.process(raw_samples, now_s)
        last_snapshot = update.snapshot
        accepted_total += len(update.accepted)
        rejected_total += len(update.rejected)
        highest_mode = higher_mode(highest_mode, update.snapshot.mode)
        for sample in update.accepted:
            health.observe(sample.source_id, now_s)
        for rejected in update.rejected:
            events.emit(
                "measurement.rejected",
                component="scenario",
                level=EventLevel.WARNING,
                data={
                    "step": index,
                    "source_id": rejected.sample.source_id,
                    "kind": rejected.sample.kind.value,
                    "reason": rejected.reason,
                },
            )
        for event in update.events:
            if event.kind == "mode-changed":
                mode_events += 1
                if event.snapshot.mode is IntegrityMode.HOLDOVER:
                    holdover_events += 1
            elif event.kind == "fault-declared":
                fault_events += 1
            elif event.kind == "fault-cleared":
                recovery_events += 1
        _emit_integrity_event(events, update, index)
        events.emit(
            "timing.scan",
            component="scenario",
            data={
                "step": index,
                "accepted_measurements": len(update.accepted),
                "rejected_measurements": len(update.rejected),
                "online_sources": sorted(health.online_ids(now_s)),
                "source_status": health.status(now_s),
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
    elif last_snapshot.mode is IntegrityMode.HOLDOVER:
        final_state = "HOLDOVER"
    elif last_snapshot.mode is IntegrityMode.INITIALIZING:
        final_state = "INITIALIZING"
    else:
        final_state = "COMPLETE"
    events.emit(
        "timing.end",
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
            "holdover_events": holdover_events,
            "highest_mode": highest_mode.value,
            "final_mode": last_snapshot.mode.value,
            "final_reason": last_snapshot.reason,
            "final_reference_fault": last_snapshot.reference_fault,
            "final_holdover_active": last_snapshot.holdover_active,
            "final_offset_std_s": last_snapshot.offset_std_s,
            "final_protection_level_s": last_snapshot.protection_level_s,
        },
    )
    return TimingReport(
        steps=steps,
        final_state=final_state,
        degraded_reason=degraded_reason,
        accepted_measurements=accepted_total,
        rejected_measurements=rejected_total,
        mode_events=mode_events,
        fault_events=fault_events,
        recovery_events=recovery_events,
        holdover_events=holdover_events,
        highest_mode=highest_mode,
        final_snapshot=last_snapshot,
    )
