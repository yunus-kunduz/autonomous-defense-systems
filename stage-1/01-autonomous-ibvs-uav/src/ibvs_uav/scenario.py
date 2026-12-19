"""Deterministic mission scenario over the pure core and injectable adapters.

This is a software integration harness, not a flight simulator. It exercises the same
geometry, guidance, payload policy, supervisor, and event log that a future SITL/live
adapter loop will use.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .adapters import PayloadActuator, TelemetrySource
from .core.geometry import Projection, body_frame_offsets, project_target
from .core.guidance import (
    GuidanceConfig,
    VelocityCommand,
    is_terminal,
    scan_command,
    tracking_command,
)
from .core.payload import PayloadPolicy, PayloadState
from .core.state import MissionState, MissionStateMachine
from .runtime import EventLevel, EventLog, Supervisor


@dataclass(frozen=True)
class ScenarioReport:
    """Summary of one deterministic mission run."""

    steps: int
    armed_steps: int
    terminal: bool
    final_state: MissionState
    safe_reason: str | None
    commands: tuple[VelocityCommand, ...]


def _command_data(command: VelocityCommand) -> dict[str, object]:
    return {
        "vx_mps": command.vx_mps,
        "vy_mps": command.vy_mps,
        "vz_mps": command.vz_mps,
        "yaw_rate_deg_s": command.yaw_rate_deg_s,
    }


def run_scenario(
    target_north_m: float,
    target_east_m: float,
    telemetry: TelemetrySource,
    payload: PayloadActuator,
    supervisor: Supervisor,
    events: EventLog,
    *,
    guidance: GuidanceConfig = GuidanceConfig(),
    payload_policy: PayloadPolicy = PayloadPolicy(),
    max_steps: int = 10_000,
) -> ScenarioReport:
    """Run a finite telemetry sequence through the safe mission loop."""

    if max_steps <= 0:
        raise ValueError("max_steps must be positive")
    if not all(math.isfinite(value) for value in (target_north_m, target_east_m)):
        raise ValueError("target coordinates must be finite")

    mission = MissionStateMachine(MissionState.SEARCH)
    commands: list[VelocityCommand] = []
    armed_steps = 0
    terminal = False
    safe_reason: str | None = None
    steps = 0

    supervisor.heartbeat()
    for index in range(max_steps):
        sample = telemetry.poll()
        if sample is None:
            payload.set_armed(False)
            events.emit(
                "mission.end",
                component="scenario",
                data={"steps": steps, "reason": "telemetry-exhausted"},
            )
            break

        if not all(
            math.isfinite(value)
            for value in (
                sample.north_m,
                sample.east_m,
                sample.altitude_m,
                sample.yaw_rad,
            )
        ):
            safe_reason = "invalid-telemetry"
            payload.set_armed(False)
            events.emit(
                "mission.safe",
                component="scenario",
                level=EventLevel.WARNING,
                data={"step": index, "reason": safe_reason},
            )
            break

        # Detect a source that took too long before accepting its sample as fresh.
        if not supervisor.is_ok():
            safe_reason = supervisor.state.value
            payload.set_armed(False)
            events.emit(
                "mission.safe",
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

        steps += 1
        dx = target_north_m - sample.north_m
        dy = target_east_m - sample.east_m
        bx, by = body_frame_offsets(dx, dy, sample.yaw_rad)
        projection: Projection | None = project_target(
            bx,
            by,
            sample.altitude_m,
        )
        visible = projection is not None and projection.in_frame
        command = (
            tracking_command(projection, guidance)
            if projection is not None and visible
            else scan_command(guidance)
        )
        commands.append(command)

        horizontal_error = (
            projection.errors()[0] if projection is not None and visible else math.inf
        )
        desired = payload_policy.desired_state(
            sample.altitude_m,
            horizontal_error,
            has_target=visible,
            altitude_valid=math.isfinite(sample.altitude_m),
        )
        payload.set_armed(desired is PayloadState.ARMED)
        if desired is PayloadState.ARMED:
            armed_steps += 1

        if visible and mission.state is MissionState.SEARCH:
            mission.transition(MissionState.TRACK)
        elif not visible and mission.state is MissionState.TRACK:
            mission.transition(MissionState.SEARCH)

        terminal = bool(
            visible
            and projection is not None
            and is_terminal(sample.altitude_m, projection.distance_m, guidance)
        )
        events.emit(
            "mission.step",
            component="scenario",
            data={
                "step": index,
                "north_m": sample.north_m,
                "east_m": sample.east_m,
                "altitude_m": sample.altitude_m,
                "visible": visible,
                "payload": desired.value,
                "terminal": terminal,
                "command": _command_data(command),
            },
        )

        if terminal:
            # A visible target has just promoted SEARCH to TRACK, so TERMINAL is allowed by
            # the mission graph. Let an invalid transition fail closed if that invariant
            # ever changes instead of emitting a terminal event in the wrong state.
            mission.transition(MissionState.TERMINAL)
            events.emit(
                "mission.terminal",
                component="scenario",
                level=EventLevel.WARNING,
                data={"step": index, "state": mission.state.value},
            )
            payload.set_armed(False)
            break
    else:
        safe_reason = "max-steps"
        payload.set_armed(False)
        events.emit(
            "mission.safe",
            component="scenario",
            level=EventLevel.WARNING,
            data={"step": steps, "reason": safe_reason},
        )

    return ScenarioReport(
        steps=steps,
        armed_steps=armed_steps,
        terminal=terminal,
        final_state=mission.state,
        safe_reason=safe_reason,
        commands=tuple(commands),
    )
