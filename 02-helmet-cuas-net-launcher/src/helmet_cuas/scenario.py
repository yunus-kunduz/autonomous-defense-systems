"""Deterministic C-UAS intercept scenario over the pure core and injectable adapters.

This is a software integration harness, not a launcher or field test. It exercises the same
looming, distance, trigger, fire-once state machine, supervisor, and event log that a future
SITL/bench adapter loop will use.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .adapters import FrameSource, LauncherActuator, RangeSource
from .core.distance import DistanceConfig, DistanceTracker
from .core.looming import LoomingConfig, LoomingTracker
from .core.state import LauncherStateMachine
from .core.trigger import TriggerConfig, TriggerInputs, evaluate_trigger
from .runtime import EventLevel, EventLog, Supervisor, SupervisorState


@dataclass(frozen=True)
class InterceptReport:
    """Summary of one deterministic intercept run."""

    steps: int
    fired: bool
    fire_step: int | None
    reasons: tuple[str, ...]
    safe_reason: str | None


def run_intercept(
    frames: FrameSource,
    ranges: RangeSource,
    launcher: LauncherActuator,
    supervisor: Supervisor,
    events: EventLog,
    *,
    trigger_config: TriggerConfig = TriggerConfig(),
    looming_config: LoomingConfig = LoomingConfig(),
    distance_config: DistanceConfig = DistanceConfig(),
    max_steps: int = 10_000,
) -> InterceptReport:
    """Run a finite frame/range sequence through the safe trigger loop."""

    if max_steps <= 0:
        raise ValueError("max_steps must be positive")

    launcher_state = LauncherStateMachine()
    looming = LoomingTracker(looming_config)
    distance = DistanceTracker(distance_config)
    reasons: list[str] = []
    steps = 0
    fire_step: int | None = None
    safe_reason: str | None = None

    supervisor.heartbeat()
    for index in range(max_steps):
        frame = frames.poll()
        if frame is None:
            break

        driver_state = supervisor.check()
        if driver_state is not SupervisorState.OK:
            safe_reason = driver_state.value
            launcher_state.fault()
            events.emit(
                "cuas.safe",
                component="scenario",
                level=EventLevel.WARNING,
                data={
                    "step": index,
                    "reason": safe_reason,
                    "detail": supervisor.reason,
                },
            )
            break
        supervisor.heartbeat()

        if not math.isfinite(frame.timestamp_s):
            safe_reason = "invalid-frame-timestamp"
            launcher_state.fault()
            events.emit(
                "cuas.safe",
                component="scenario",
                level=EventLevel.WARNING,
                data={"step": index, "reason": safe_reason},
            )
            break

        steps += 1
        area_px = frame.area_px
        if area_px is not None and not math.isfinite(area_px):
            area_px = None

        if area_px is None:
            distance.clear()
        else:
            distance.update(ranges.poll(frame.timestamp_s), frame.timestamp_s)

        snapshot = distance.snapshot(frame.timestamp_s)
        is_looming = looming.update(area_px)
        decision = evaluate_trigger(
            TriggerInputs(
                looming=is_looming,
                fired=launcher_state.fired,
                distance=snapshot,
            ),
            trigger_config,
        )
        reasons.append(decision.reason)

        if decision.fire:
            if launcher_state.fire():
                if launcher.pulse():
                    launcher_state.mark_fired()
                    fire_step = index
                else:
                    launcher_state.fault()
                    safe_reason = "launcher-failed"

        events.emit(
            "cuas.step",
            component="scenario",
            level=EventLevel.WARNING if decision.fire else EventLevel.INFO,
            data={
                "step": index,
                "timestamp_s": frame.timestamp_s,
                "area_px": area_px,
                "looming": is_looming,
                "distance_m": snapshot.distance_m,
                "closing_speed_mps": snapshot.closing_speed_mps,
                "ttc_s": snapshot.ttc_s,
                "fresh": snapshot.fresh,
                "fire": decision.fire,
                "reason": decision.reason,
                "fired_after": launcher_state.fired,
            },
        )

        if fire_step is not None:
            events.emit(
                "cuas.fire",
                component="scenario",
                level=EventLevel.WARNING,
                data={"step": index, "reason": decision.reason},
            )
            break
        if safe_reason == "launcher-failed":
            events.emit(
                "cuas.launcher-fault",
                component="scenario",
                level=EventLevel.ERROR,
                data={"step": index, "reason": safe_reason},
            )
            break
    else:
        safe_reason = "max-steps"
        launcher_state.fault()
        events.emit(
            "cuas.safe",
            component="scenario",
            level=EventLevel.WARNING,
            data={"step": steps, "reason": safe_reason},
        )

    if safe_reason is None:
        events.emit(
            "cuas.end",
            component="scenario",
            data={
                "steps": steps,
                "fired": fire_step is not None,
                "fire_step": fire_step,
            },
        )

    return InterceptReport(
        steps=steps,
        fired=fire_step is not None,
        fire_step=fire_step,
        reasons=tuple(reasons),
        safe_reason=safe_reason,
    )
