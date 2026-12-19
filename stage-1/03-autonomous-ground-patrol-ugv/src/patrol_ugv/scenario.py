"""Deterministic closed-loop patrol scenario over core, runtime, and a plant adapter."""

from __future__ import annotations

import math
import time
from collections.abc import Callable
from dataclasses import dataclass

from .adapters import RoverPlant
from .core.geofence import CircleGeofence
from .core.guidance import PatrolConfig, patrol_command
from .core.kinematics import DriveConfig, Pose, WheelSpeeds, distance_between, mix_velocity
from .core.mission import MissionState, PatrolStateMachine
from .core.obstacle import ObstacleConfig, ObstacleGuard
from .core.route import PatrolRoute
from .core.safety import SafetyConfig, evaluate_safety
from .runtime import EventLevel, EventLog, Supervisor
from .runtime.clock import Clock


@dataclass(frozen=True)
class PatrolReport:
    """Summary returned by one patrol scenario run."""

    steps: int
    final_state: str
    safe_reason: str | None
    route_complete: bool
    returned_home: bool
    commands: tuple[WheelSpeeds, ...]


def run_patrol(
    route: PatrolRoute,
    plant: RoverPlant,
    supervisor: Supervisor,
    events: EventLog,
    clock: Clock,
    *,
    geofence: CircleGeofence | None = None,
    safety_config: SafetyConfig | None = None,
    obstacle_config: ObstacleConfig | None = None,
    patrol_config: PatrolConfig | None = None,
    drive_config: DriveConfig | None = None,
    dt_s: float = 0.1,
    max_steps: int = 500,
    return_tolerance_m: float = 0.5,
    wait_fn: Callable[[float], object] | None = None,
) -> PatrolReport:
    """Run a finite waypoint patrol and return home.

    The loop stops on the first safety violation and always leaves the plant with a stop
    command. A missing or stale supervisor never produces a motor command.

    ``wait_fn`` owns control-period timing. Simulation passes ``FakeClock.advance`` for
    deterministic non-blocking time; hardware entry points pass ``time.sleep`` (the default)
    so the monotonic clock advances in real time.
    """

    if not math.isfinite(dt_s) or dt_s <= 0.0:
        raise ValueError("dt_s must be finite and positive")
    if max_steps <= 0:
        raise ValueError("max_steps must be positive")
    if not math.isfinite(return_tolerance_m) or return_tolerance_m <= 0.0:
        raise ValueError("return_tolerance_m must be finite and positive")

    fence = geofence if geofence is not None else CircleGeofence()
    safety = safety_config if safety_config is not None else SafetyConfig()
    obstacle_cfg = obstacle_config if obstacle_config is not None else ObstacleConfig()
    guidance_cfg = patrol_config if patrol_config is not None else PatrolConfig()
    drive_cfg = drive_config if drive_config is not None else DriveConfig()
    wait = wait_fn if wait_fn is not None else time.sleep

    mission = PatrolStateMachine()
    obstacle = ObstacleGuard(obstacle_cfg)
    commands: list[WheelSpeeds] = []
    safe_reason: str | None = None
    returned_home = False
    steps = 0

    for index in range(max_steps):
        steps = index + 1
        if not supervisor.is_ok():
            mission.safe()
            plant.stop()
            safe_reason = f"supervisor-{supervisor.state.value.lower()}"
            events.emit(
                "patrol.safe",
                component="scenario",
                level=EventLevel.WARNING,
                data={
                    "step": index,
                    "reason": safe_reason,
                    "detail": supervisor.reason or "unknown",
                },
            )
            break

        now_s = clock.monotonic()
        telemetry = plant.read_telemetry(now_s)
        range_sample = plant.read_range(now_s)
        blocked = obstacle.update(range_sample, now_s)
        decision = evaluate_safety(
            telemetry,
            now_s=now_s,
            geofence=fence,
            obstacle_reason=obstacle.reason if blocked else None,
            config=safety,
        )
        if not decision.safe:
            mission.safe()
            plant.stop()
            safe_reason = decision.reason
            events.emit(
                "patrol.safe",
                component="scenario",
                level=EventLevel.WARNING,
                data={"step": index, "reason": safe_reason, "state": mission.state.value},
            )
            break

        # Safe telemetry cannot be None after evaluate_safety returned safe.
        assert telemetry is not None
        pose = Pose(telemetry.north_m, telemetry.east_m, telemetry.yaw_rad)
        if mission.state is MissionState.INIT:
            mission.transition(MissionState.IDLE)
        if mission.state is MissionState.IDLE:
            mission.transition(MissionState.PATROL)
            events.emit(
                "patrol.start",
                component="scenario",
                data={"step": index, "route_waypoints": len(route.waypoints)},
            )

        route.update(pose, dt_s)
        if route.complete and mission.state is MissionState.PATROL:
            mission.transition(MissionState.RETURN)
            events.emit(
                "patrol.return",
                component="scenario",
                data={
                    "step": index,
                    "home_north_m": route.home.north_m,
                    "home_east_m": route.home.east_m,
                },
            )

        if mission.state is MissionState.RETURN:
            home_distance = distance_between(pose.point, route.home)
            if home_distance <= return_tolerance_m:
                mission.transition(MissionState.IDLE)
                plant.stop()
                returned_home = True
                events.emit(
                    "patrol.complete",
                    component="scenario",
                    data={
                        "step": index,
                        "home_distance_m": home_distance,
                        "steps": steps,
                    },
                )
                break
            target = route.home
            tolerance_m = return_tolerance_m
        else:
            waypoint = route.current
            assert waypoint is not None
            target = waypoint.point
            tolerance_m = waypoint.tolerance_m

        command = patrol_command(pose, target, tolerance_m, guidance_cfg)
        wheels = mix_velocity(command.linear_mps, command.angular_rad_s, drive_cfg)
        commands.append(wheels)
        plant.apply_wheels(wheels)
        events.emit(
            "patrol.step",
            component="scenario",
            data={
                "step": index,
                "state": mission.state.value,
                "north_m": pose.north_m,
                "east_m": pose.east_m,
                "yaw_rad": pose.yaw_rad,
                "battery_v": telemetry.battery_v,
                "tilt_rad": telemetry.tilt_rad,
                "range_clear": not blocked,
                "linear_mps": command.linear_mps,
                "angular_rad_s": command.angular_rad_s,
                "left_mps": wheels.left_mps,
                "right_mps": wheels.right_mps,
                "target_north_m": target.north_m,
                "target_east_m": target.east_m,
                "route_index": route.index,
                "route_complete": route.complete,
            },
        )

        plant.step(dt_s)
        wait(dt_s)
        supervisor.heartbeat()

    if not returned_home and safe_reason is None:
        mission.safe()
        plant.stop()
        safe_reason = "max-steps"
        events.emit(
            "patrol.safe",
            component="scenario",
            level=EventLevel.WARNING,
            data={"step": steps - 1, "reason": safe_reason, "state": mission.state.value},
        )

    events.emit(
        "patrol.end",
        component="scenario",
        data={
            "steps": steps,
            "state": mission.state.value,
            "reason": safe_reason or "returned-home",
            "route_complete": route.complete,
            "returned_home": returned_home,
        },
    )
    return PatrolReport(
        steps=steps,
        final_state=mission.state.value,
        safe_reason=safe_reason,
        route_complete=route.complete,
        returned_home=returned_home,
        commands=tuple(commands),
    )
