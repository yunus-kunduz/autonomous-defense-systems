"""Route/leg guidance with cross-track correction, ETA management, and replanning flags."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from .models import (
    FloatArray,
    NavSolution,
    Vec3,
    Waypoint,
    bearing_ned,
    clamp,
    horizontal_distance,
    wrap_angle,
)


@dataclass(frozen=True)
class GuidanceConfig:
    """Reference guidance thresholds and bounds."""

    waypoint_radius_m: float = 120.0
    cross_track_limit_m: float = 80.0
    heading_error_limit_rad: float = math.radians(65.0)
    eta_deviation_limit_s: float = 20.0
    cross_track_gain: float = 0.020
    min_speed_mps: float = 6.0
    max_speed_mps: float = 30.0
    max_lookahead_correction_rad: float = math.radians(45.0)


@dataclass(frozen=True)
class GuidanceCommand:
    """Guidance output consumed by the flight manager and inner-loop controller."""

    valid: bool
    active_waypoint_id: str
    active_leg_index: int
    desired_heading_rad: float
    desired_altitude_m: float
    desired_speed_mps: float
    cross_track_error_m: float
    heading_error_rad: float
    along_track_m: float
    distance_to_waypoint_m: float
    eta_deviation_s: float | None
    required_speed_mps: float | None
    waypoint_reached: bool
    mission_complete: bool
    replan_required: bool
    flags: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, object]:
        return {
            "valid": bool(self.valid),
            "active_waypoint_id": self.active_waypoint_id,
            "active_leg_index": self.active_leg_index,
            "desired_heading_rad": round(float(self.desired_heading_rad), 9),
            "desired_altitude_m": round(float(self.desired_altitude_m), 6),
            "desired_speed_mps": round(float(self.desired_speed_mps), 6),
            "cross_track_error_m": round(float(self.cross_track_error_m), 6),
            "heading_error_rad": round(float(self.heading_error_rad), 9),
            "along_track_m": round(float(self.along_track_m), 6),
            "distance_to_waypoint_m": round(float(self.distance_to_waypoint_m), 6),
            "eta_deviation_s": None
            if self.eta_deviation_s is None
            else round(float(self.eta_deviation_s), 6),
            "required_speed_mps": None
            if self.required_speed_mps is None
            else round(float(self.required_speed_mps), 6),
            "waypoint_reached": bool(self.waypoint_reached),
            "mission_complete": bool(self.mission_complete),
            "replan_required": bool(self.replan_required),
            "flags": list(self.flags),
        }


def leg_errors(position_ned_m: Vec3, start_ned_m: Vec3, end_ned_m: Vec3) -> tuple[float, float]:
    """Return signed along-track and cross-track errors for a horizontal leg.

    Along-track is positive toward the leg end. Cross-track is positive to the
    right of the leg direction (north/east NED convention).
    """

    leg_n = float(end_ned_m[0] - start_ned_m[0])
    leg_e = float(end_ned_m[1] - start_ned_m[1])
    leg_length = math.hypot(leg_n, leg_e)
    rel_n = float(position_ned_m[0] - start_ned_m[0])
    rel_e = float(position_ned_m[1] - start_ned_m[1])
    if leg_length < 1e-9:
        return 0.0, 0.0
    unit_n = leg_n / leg_length
    unit_e = leg_e / leg_length
    along = rel_n * unit_n + rel_e * unit_e
    cross = unit_n * rel_e - unit_e * rel_n
    return float(along), float(cross)


class RouteGuidance:
    """Deterministic waypoint sequencing and leg guidance."""

    def __init__(
        self,
        waypoints: Sequence[Waypoint],
        config: GuidanceConfig | None = None,
    ) -> None:
        if not waypoints:
            raise ValueError("At least one waypoint is required")
        self.waypoints = tuple(waypoints)
        self.config = config or GuidanceConfig()
        self.active_index = 0
        self._initial_position: Vec3 | None = None
        self._previous_active_index = 0
        self._complete = False

    def reset(self) -> None:
        self.active_index = 0
        self._initial_position = None
        self._previous_active_index = 0
        self._complete = False

    def _leg_start(self, position: Vec3) -> Vec3:
        if self.active_index == 0:
            return position if self._initial_position is None else self._initial_position
        return self.waypoints[self.active_index - 1].position_ned_m

    def _advance(self, position: Vec3) -> bool:
        reached = False
        while self.active_index < len(self.waypoints):
            waypoint = self.waypoints[self.active_index]
            distance = horizontal_distance(position, waypoint.position_ned_m)
            start = self._leg_start(position)
            end = waypoint.position_ned_m
            along, _cross = leg_errors(position, start, end)
            leg_length = horizontal_distance(start, end)
            passed = leg_length > 2.0 * self.config.waypoint_radius_m and (
                along > leg_length - self.config.waypoint_radius_m
            )
            if distance <= self.config.waypoint_radius_m or passed:
                reached = True
                if self.active_index == len(self.waypoints) - 1:
                    self._complete = True
                    return True
                self.active_index += 1
                continue
            break
        return reached

    def update(self, nav: NavSolution, time_s: float) -> GuidanceCommand:
        position = nav.position_ned_m
        if self._initial_position is None:
            self._initial_position = np.array(position, dtype=np.float64)
        waypoint_reached = self._advance(position)
        mission_complete = self._complete or (
            self.active_index == len(self.waypoints) - 1
            and horizontal_distance(position, self.waypoints[-1].position_ned_m)
            <= self.config.waypoint_radius_m
        )
        if mission_complete:
            self._complete = True
        waypoint = self.waypoints[self.active_index]
        start = self._leg_start(position)
        end = waypoint.position_ned_m
        along, cross = leg_errors(position, start, end)
        leg_length = horizontal_distance(start, end)
        distance = horizontal_distance(position, end)
        bearing = bearing_ned(position, end)
        if leg_length < 1.0 or along < 0.0:
            course_command = bearing
        else:
            speed_for_correction = clamp(waypoint.speed_mps, self.config.min_speed_mps, 40.0)
            correction = math.atan2(self.config.cross_track_gain * cross, speed_for_correction)
            correction = clamp(
                correction,
                -self.config.max_lookahead_correction_rad,
                self.config.max_lookahead_correction_rad,
            )
            course_command = wrap_angle(
                math.atan2(float(end[1] - start[1]), float(end[0] - start[0])) - correction
            )
        heading_error = wrap_angle(course_command - nav.heading_rad)

        required_speed: float | None = None
        eta_deviation: float | None = None
        if waypoint.required_time_s is not None:
            remaining_time = max(waypoint.required_time_s - time_s, 1.0)
            required_speed = distance / remaining_time
            current_speed = max(nav.horizontal_speed_mps, self.config.min_speed_mps)
            eta_now = time_s + distance / current_speed
            eta_deviation = eta_now - waypoint.required_time_s

        flags: list[str] = []
        if not nav.valid:
            flags.append("NAV_INVALID")
        if abs(cross) > self.config.cross_track_limit_m:
            flags.append("CROSS_TRACK_EXCEEDED")
        if abs(heading_error) > self.config.heading_error_limit_rad:
            flags.append("HEADING_ERROR_EXCEEDED")
        if eta_deviation is not None and abs(eta_deviation) > self.config.eta_deviation_limit_s:
            flags.append("ETA_DEVIATION_EXCEEDED")
        if required_speed is not None and not (
            self.config.min_speed_mps <= required_speed <= self.config.max_speed_mps
        ):
            flags.append("REQUIRED_SPEED_OUT_OF_BOUNDS")

        desired_speed = waypoint.speed_mps
        if mission_complete:
            desired_speed = 0.0
        if not nav.valid:
            return GuidanceCommand(
                valid=False,
                active_waypoint_id=waypoint.waypoint_id,
                active_leg_index=self.active_index,
                desired_heading_rad=nav.heading_rad,
                desired_altitude_m=nav.altitude_m,
                desired_speed_mps=0.0,
                cross_track_error_m=cross,
                heading_error_rad=heading_error,
                along_track_m=along,
                distance_to_waypoint_m=distance,
                eta_deviation_s=eta_deviation,
                required_speed_mps=required_speed,
                waypoint_reached=waypoint_reached,
                mission_complete=False,
                replan_required=True,
                flags=tuple(flags),
            )

        if mission_complete:
            return GuidanceCommand(
                valid=True,
                active_waypoint_id=waypoint.waypoint_id,
                active_leg_index=self.active_index,
                desired_heading_rad=nav.heading_rad,
                desired_altitude_m=waypoint.altitude_m,
                desired_speed_mps=0.0,
                cross_track_error_m=0.0,
                heading_error_rad=0.0,
                along_track_m=along,
                distance_to_waypoint_m=distance,
                eta_deviation_s=None,
                required_speed_mps=None,
                waypoint_reached=True,
                mission_complete=True,
                replan_required=False,
                flags=("MISSION_COMPLETE",),
            )
        return GuidanceCommand(
            valid=True,
            active_waypoint_id=waypoint.waypoint_id,
            active_leg_index=self.active_index,
            desired_heading_rad=course_command,
            desired_altitude_m=waypoint.altitude_m,
            desired_speed_mps=desired_speed,
            cross_track_error_m=cross,
            heading_error_rad=heading_error,
            along_track_m=along,
            distance_to_waypoint_m=distance,
            eta_deviation_s=eta_deviation,
            required_speed_mps=required_speed,
            waypoint_reached=waypoint_reached,
            mission_complete=mission_complete,
            replan_required=bool(flags),
            flags=tuple(flags),
        )


@dataclass(frozen=True)
class PositionHoldCommand:
    """Position/velocity-hold command used for hover and landing reference tests."""

    target_position_ned_m: Vec3
    desired_heading_rad: float
    desired_speed_mps: float
    horizontal_error_m: float
    valid: bool
    flags: tuple[str, ...] = ()


def position_hold_command(
    nav: NavSolution,
    target_position_ned_m: Vec3,
    heading_hold_rad: float = 0.0,
    max_speed_mps: float = 5.0,
    position_gain: float = 0.25,
    velocity_gain: float = 0.8,
) -> PositionHoldCommand:
    """Compute a heading/speed command for hover position hold."""

    error_n = float(target_position_ned_m[0] - nav.position_ned_m[0])
    error_e = float(target_position_ned_m[1] - nav.position_ned_m[1])
    horizontal_error = math.hypot(error_n, error_e)
    if not nav.valid:
        return PositionHoldCommand(
            target_position_ned_m=target_position_ned_m,
            desired_heading_rad=nav.heading_rad,
            desired_speed_mps=0.0,
            horizontal_error_m=horizontal_error,
            valid=False,
            flags=("NAV_INVALID",),
        )
    if horizontal_error < 0.5:
        return PositionHoldCommand(
            target_position_ned_m=target_position_ned_m,
            desired_heading_rad=heading_hold_rad,
            desired_speed_mps=0.0,
            horizontal_error_m=horizontal_error,
            valid=True,
        )
    unit_n = error_n / horizontal_error
    unit_e = error_e / horizontal_error
    closing_speed = unit_n * float(nav.velocity_ned_mps[0]) + unit_e * float(
        nav.velocity_ned_mps[1]
    )
    speed = clamp(
        position_gain * horizontal_error - velocity_gain * closing_speed,
        0.0,
        max_speed_mps,
    )
    return PositionHoldCommand(
        target_position_ned_m=target_position_ned_m,
        desired_heading_rad=math.atan2(error_e, error_n),
        desired_speed_mps=speed,
        horizontal_error_m=horizontal_error,
        valid=True,
    )


def trajectory_errors(
    positions_ned_m: NDArray[np.float64], waypoints: Sequence[Waypoint]
) -> FloatArray:
    """Compute cross-track error against the nearest route leg for plotting/metrics."""

    if positions_ned_m.ndim != 2 or positions_ned_m.shape[1] != 3:
        raise ValueError("positions_ned_m must be (N,3)")
    if len(waypoints) < 2:
        return np.zeros(positions_ned_m.shape[0], dtype=np.float64)
    result = np.zeros(positions_ned_m.shape[0], dtype=np.float64)
    for index, position in enumerate(positions_ned_m):
        best = math.inf
        for leg_index in range(len(waypoints) - 1):
            start = waypoints[leg_index].position_ned_m
            end = waypoints[leg_index + 1].position_ned_m
            _along, cross = leg_errors(position, start, end)
            best = min(best, abs(cross))
        result[index] = best if math.isfinite(best) else 0.0
    return result
