"""Deterministic passive perimeter scenario over core, runtime, and a sensor feed."""

from __future__ import annotations

import math
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field

from .adapters import SensorFeed
from .core.measurement import (
    MeasurementConfig,
    MeasurementGate,
    SensorHealthConfig,
    SensorHealthMonitor,
    SensorNode,
)
from .core.perimeter import (
    AlertLevel,
    PerimeterConfig,
    evaluate_perimeter,
    higher_alert,
)
from .core.tracker import MultiTargetTracker, TrackerConfig, TrackEvent, TrackSnapshot
from .runtime import EventLevel, EventLog, Supervisor
from .runtime.clock import Clock


@dataclass(frozen=True)
class PerimeterReport:
    """Summary of one finite perimeter fusion run."""

    steps: int
    final_state: str
    degraded_reason: str | None
    accepted_measurements: int
    rejected_measurements: int
    tracks_created: int
    tracks_confirmed: int
    tracks_lost: int
    alert_events: int
    highest_alert: AlertLevel
    active_tracks: tuple[TrackSnapshot, ...]


def _emit_track_event(events: EventLog, event: TrackEvent, step: int) -> None:
    track = event.track
    if event.kind == "created":
        level = EventLevel.INFO
    elif event.kind in {"confirmed", "reacquired", "updated"}:
        level = EventLevel.INFO
    elif event.kind == "coasting":
        level = EventLevel.WARNING
    else:
        level = EventLevel.WARNING
    events.emit(
        f"track.{event.kind}",
        component="scenario",
        level=level,
        data={
            "step": step,
            "track_id": track.track_id,
            "state": track.state.value,
            "north_m": track.position.north_m,
            "east_m": track.position.east_m,
            "velocity_north_mps": track.velocity_north_mps,
            "velocity_east_mps": track.velocity_east_mps,
            "max_position_sigma_m": track.covariance.max_std_m,
            "hits": track.hits,
            "misses": track.misses,
            "sensor_ids": list(track.sensor_ids),
            "reason": event.reason,
        },
    )


@dataclass
class _ScenarioState:
    created: int = 0
    confirmed: int = 0
    lost: int = 0
    alert_events: int = 0
    accepted: int = 0
    rejected: int = 0
    highest_alert: AlertLevel = AlertLevel.UNKNOWN
    levels: dict[str, AlertLevel] = field(default_factory=dict)


def run_perimeter(
    feed: SensorFeed,
    supervisor: Supervisor,
    events: EventLog,
    clock: Clock,
    nodes: Mapping[str, SensorNode],
    *,
    measurement_config: MeasurementConfig | None = None,
    health_config: SensorHealthConfig | None = None,
    tracker_config: TrackerConfig | None = None,
    perimeter_config: PerimeterConfig | None = None,
    dt_s: float = 0.5,
    max_steps: int = 80,
    wait_fn: Callable[[float], object] | None = None,
) -> PerimeterReport:
    """Run a finite passive perimeter watch loop.

    The loop never commands an effector: it only processes read-only bearing reports. A
    stale or faulted supervisor degrades the run and suppresses new alerts; invalid or
    stale measurements are rejected before tracking. ``wait_fn`` owns scan-period timing:
    simulation passes ``FakeClock.advance`` and hardware entry points pass ``time.sleep``.
    """

    if not math.isfinite(dt_s) or dt_s <= 0.0:
        raise ValueError("dt_s must be finite and positive")
    if isinstance(max_steps, bool) or not isinstance(max_steps, int) or max_steps <= 0:
        raise ValueError("max_steps must be a positive integer")
    measurement_cfg = measurement_config if measurement_config is not None else MeasurementConfig()
    health_cfg = health_config if health_config is not None else SensorHealthConfig()
    perimeter_cfg = perimeter_config if perimeter_config is not None else PerimeterConfig()
    wait = wait_fn if wait_fn is not None else time.sleep

    gate = MeasurementGate(nodes, measurement_cfg)
    health = SensorHealthMonitor(nodes, health_cfg)
    tracker = MultiTargetTracker(tracker_config)

    state = _ScenarioState()
    steps = 0
    degraded_reason: str | None = None

    for index in range(max_steps):
        steps = index + 1
        if not supervisor.is_ok():
            degraded_reason = f"supervisor-{supervisor.state.value.lower()}"
            events.emit(
                "perimeter.degraded",
                component="scenario",
                level=EventLevel.WARNING,
                data={
                    "step": index,
                    "reason": degraded_reason,
                    "detail": supervisor.reason or "unknown",
                },
            )
            break

        now_s = clock.monotonic()
        raw_samples = feed.scan(now_s)
        gate_result = gate.filter(raw_samples, now_s)
        state.accepted += len(gate_result.accepted)
        state.rejected += len(gate_result.rejected)
        for rejected in gate_result.rejected:
            events.emit(
                "measurement.rejected",
                component="scenario",
                level=EventLevel.WARNING,
                data={
                    "step": index,
                    "sensor_id": rejected.sample.sensor_id,
                    "reason": rejected.reason,
                },
            )
        for sample in gate_result.accepted:
            health.observe(sample.sensor_id, now_s)

        update = tracker.update(gate_result.accepted, nodes, now_s)
        events_this_step = 0
        for track_event in update.events:
            if track_event.kind == "created":
                state.created += 1
            elif track_event.kind == "confirmed":
                state.confirmed += 1
            elif track_event.kind == "lost":
                state.lost += 1
            events_this_step += 1
            _emit_track_event(events, track_event, index)

        step_highest = AlertLevel.UNKNOWN
        active_ids: set[str] = set()
        for track in update.tracks:
            active_ids.add(track.track_id)
            previous = state.levels.get(track.track_id, AlertLevel.UNKNOWN)
            assessment = evaluate_perimeter(track, perimeter_cfg, previous_level=previous)
            state.levels[track.track_id] = assessment.level
            step_highest = higher_alert(step_highest, assessment.level)
            state.highest_alert = higher_alert(state.highest_alert, assessment.level)
            if assessment.level is not previous and assessment.level in {
                AlertLevel.WARNING,
                AlertLevel.ALERT,
            }:
                state.alert_events += 1
                level = (
                    EventLevel.ERROR if assessment.level is AlertLevel.ALERT else EventLevel.WARNING
                )
                events.emit(
                    "perimeter.alert",
                    component="scenario",
                    level=level,
                    data={
                        "step": index,
                        "track_id": track.track_id,
                        "level": assessment.level.value,
                        "reason": assessment.reason,
                        "distance_m": assessment.distance_m,
                        "uncertainty_margin_m": assessment.uncertainty_margin_m,
                        "north_m": track.position.north_m,
                        "east_m": track.position.east_m,
                    },
                )
            elif previous in {AlertLevel.WARNING, AlertLevel.ALERT} and assessment.level in {
                AlertLevel.CLEAR,
                AlertLevel.UNKNOWN,
            }:
                events.emit(
                    "perimeter.clear",
                    component="scenario",
                    data={
                        "step": index,
                        "track_id": track.track_id,
                        "previous_level": previous.value,
                        "level": assessment.level.value,
                        "reason": assessment.reason,
                    },
                )
        for track_id in tuple(state.levels):
            if track_id not in active_ids:
                previous = state.levels.pop(track_id)
                if previous in {AlertLevel.WARNING, AlertLevel.ALERT}:
                    events.emit(
                        "perimeter.clear",
                        component="scenario",
                        data={
                            "step": index,
                            "track_id": track_id,
                            "previous_level": previous.value,
                            "level": "lost",
                            "reason": "track-lost",
                        },
                    )

        node_status = health.status(now_s)
        events.emit(
            "perimeter.scan",
            component="scenario",
            data={
                "step": index,
                "accepted_measurements": len(gate_result.accepted),
                "rejected_measurements": len(gate_result.rejected),
                "used_samples": update.used_samples,
                "online_sensors": sorted(health.online_ids(now_s)),
                "sensor_status": node_status,
                "active_tracks": len(update.tracks),
                "confirmed_tracks": sum(
                    1 for track in update.tracks if track.state.value == "CONFIRMED"
                ),
                "highest_alert": step_highest.value,
                "events_this_step": events_this_step,
            },
        )

        wait(dt_s)
        supervisor.heartbeat()

    active_tracks = tracker.tracks
    final_state = "COMPLETE" if degraded_reason is None else "DEGRADED"
    events.emit(
        "perimeter.end",
        component="scenario",
        data={
            "steps": steps,
            "final_state": final_state,
            "degraded_reason": degraded_reason or "completed",
            "accepted_measurements": state.accepted,
            "rejected_measurements": state.rejected,
            "tracks_created": state.created,
            "tracks_confirmed": state.confirmed,
            "tracks_lost": state.lost,
            "alert_events": state.alert_events,
            "highest_alert": state.highest_alert.value,
            "active_track_count": len(active_tracks),
        },
    )
    return PerimeterReport(
        steps=steps,
        final_state=final_state,
        degraded_reason=degraded_reason,
        accepted_measurements=state.accepted,
        rejected_measurements=state.rejected,
        tracks_created=state.created,
        tracks_confirmed=state.confirmed,
        tracks_lost=state.lost,
        alert_events=state.alert_events,
        highest_alert=state.highest_alert,
        active_tracks=active_tracks,
    )
