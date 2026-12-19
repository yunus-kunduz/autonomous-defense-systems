"""Waypoint guidance law for the patrol UGV."""

from __future__ import annotations

import math
from dataclasses import dataclass

from .kinematics import Point2D, Pose, clamp, distance_between, wrap_angle


@dataclass(frozen=True)
class PatrolConfig:
    """Speed, turn-rate, and slowdown limits for waypoint guidance."""

    max_linear_mps: float = 0.5
    max_angular_rad_s: float = 1.2
    heading_gain: float = 2.0
    slowdown_radius_m: float = 1.5

    def __post_init__(self) -> None:
        for name in ("max_linear_mps", "max_angular_rad_s", "heading_gain", "slowdown_radius_m"):
            value = float(getattr(self, name))
            if not math.isfinite(value) or value <= 0.0:
                raise ValueError(f"{name} must be finite and positive")


@dataclass(frozen=True)
class VelocityCommand:
    """Body-frame linear and angular velocity command."""

    linear_mps: float
    angular_rad_s: float

    def __post_init__(self) -> None:
        if not math.isfinite(self.linear_mps):
            raise ValueError("linear_mps must be finite")
        if not math.isfinite(self.angular_rad_s):
            raise ValueError("angular_rad_s must be finite")

    @property
    def is_zero(self) -> bool:
        return self.linear_mps == 0.0 and self.angular_rad_s == 0.0


def stop_command() -> VelocityCommand:
    """Return an explicit zero-motion command."""

    return VelocityCommand(0.0, 0.0)


def patrol_command(
    pose: Pose,
    target: Point2D,
    tolerance_m: float,
    config: PatrolConfig,
) -> VelocityCommand:
    """Compute a heading-aligned waypoint command with distance slowdown.

    The rover turns in place when the target is behind it (heading error beyond 90 degrees),
    which prevents a large heading error from becoming a large forward command. Pose yaw is
    a compass heading but the angular command is counter-clockwise positive (left turn), so
    the error is computed as ``yaw - desired`` and a target to the right yields a negative
    command.
    """

    if not math.isfinite(tolerance_m) or tolerance_m <= 0.0:
        raise ValueError("tolerance_m must be finite and positive")
    remaining = distance_between(pose.point, target)
    if remaining <= tolerance_m:
        return stop_command()

    desired_heading = math.atan2(target.east_m - pose.east_m, target.north_m - pose.north_m)
    # Compass headings increase clockwise; a positive angular command turns
    # counter-clockwise, so the CCW-positive error is current minus desired.
    heading_error = wrap_angle(pose.yaw_rad - desired_heading)
    angular = clamp(
        config.heading_gain * heading_error,
        -config.max_angular_rad_s,
        config.max_angular_rad_s,
    )
    alignment = max(0.0, math.cos(heading_error))
    speed_scale = min(1.0, remaining / config.slowdown_radius_m)
    linear = config.max_linear_mps * speed_scale * alignment
    if abs(heading_error) >= math.pi / 2.0:
        linear = 0.0
    return VelocityCommand(linear, angular)
