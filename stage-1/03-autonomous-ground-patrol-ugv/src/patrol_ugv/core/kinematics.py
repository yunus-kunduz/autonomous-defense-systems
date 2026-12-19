"""Differential-drive kinematics and pose integration for the patrol UGV."""

from __future__ import annotations

import math
from dataclasses import dataclass


def _finite(value: float, name: str) -> float:
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite")
    return float(value)


def clamp(value: float, minimum: float, maximum: float) -> float:
    """Clamp a finite value into the inclusive range ``[minimum, maximum]``."""

    _finite(value, "value")
    if minimum > maximum:
        raise ValueError("minimum must not exceed maximum")
    return max(minimum, min(maximum, value))


def wrap_angle(angle_rad: float) -> float:
    """Wrap an angle into ``[-pi, pi)``."""

    angle = _finite(angle_rad, "angle_rad")
    return (angle + math.pi) % (2.0 * math.pi) - math.pi


@dataclass(frozen=True)
class Point2D:
    """Local north/east position in metres."""

    north_m: float
    east_m: float

    def __post_init__(self) -> None:
        _finite(self.north_m, "north_m")
        _finite(self.east_m, "east_m")


@dataclass(frozen=True)
class Pose:
    """Planar pose in the local north/east frame.

    ``yaw_rad`` is a compass heading: zero points north and the angle increases
    clockwise toward east. A positive body angular rate is counter-clockwise (a left
    turn), which decreases a compass heading.
    """

    north_m: float
    east_m: float
    yaw_rad: float = 0.0

    def __post_init__(self) -> None:
        _finite(self.north_m, "north_m")
        _finite(self.east_m, "east_m")
        _finite(self.yaw_rad, "yaw_rad")

    @property
    def point(self) -> Point2D:
        return Point2D(self.north_m, self.east_m)


@dataclass(frozen=True)
class DriveConfig:
    """Physical and command limits for the differential drive."""

    wheel_base_m: float = 0.36
    wheel_radius_m: float = 0.06
    max_wheel_speed_mps: float = 0.6

    def __post_init__(self) -> None:
        if _finite(self.wheel_base_m, "wheel_base_m") <= 0.0:
            raise ValueError("wheel_base_m must be positive")
        if _finite(self.wheel_radius_m, "wheel_radius_m") <= 0.0:
            raise ValueError("wheel_radius_m must be positive")
        if _finite(self.max_wheel_speed_mps, "max_wheel_speed_mps") <= 0.0:
            raise ValueError("max_wheel_speed_mps must be positive")


@dataclass(frozen=True)
class WheelSpeeds:
    """Left/right wheel surface speeds in metres per second."""

    left_mps: float
    right_mps: float

    def __post_init__(self) -> None:
        _finite(self.left_mps, "left_mps")
        _finite(self.right_mps, "right_mps")

    @property
    def is_zero(self) -> bool:
        return self.left_mps == 0.0 and self.right_mps == 0.0


def mix_velocity(linear_mps: float, angular_rad_s: float, config: DriveConfig) -> WheelSpeeds:
    """Convert a body twist into clamped left/right wheel speeds.

    Positive angular velocity is counter-clockwise (a left turn), so it speeds up the
    right wheel and slows the left wheel.
    """

    linear = _finite(linear_mps, "linear_mps")
    angular = _finite(angular_rad_s, "angular_rad_s")
    half_track = angular * config.wheel_base_m / 2.0
    left = clamp(linear - half_track, -config.max_wheel_speed_mps, config.max_wheel_speed_mps)
    right = clamp(linear + half_track, -config.max_wheel_speed_mps, config.max_wheel_speed_mps)
    return WheelSpeeds(left, right)


def twist_from_wheels(
    left_mps: float, right_mps: float, config: DriveConfig
) -> tuple[float, float]:
    """Return ``(linear_mps, angular_rad_s)`` for a left/right wheel pair.

    The angular rate is counter-clockwise positive: a faster right wheel is a left turn.
    """

    left = _finite(left_mps, "left_mps")
    right = _finite(right_mps, "right_mps")
    return (right + left) / 2.0, (right - left) / config.wheel_base_m


def wheel_rpm(wheels: WheelSpeeds, config: DriveConfig) -> tuple[float, float]:
    """Convert wheel surface speeds to wheel rotational speed in RPM."""

    scale = 60.0 / (2.0 * math.pi * config.wheel_radius_m)
    return wheels.left_mps * scale, wheels.right_mps * scale


def distance_between(a: Point2D, b: Point2D) -> float:
    """Euclidean distance in metres between two local points."""

    return math.hypot(b.north_m - a.north_m, b.east_m - a.east_m)


def integrate_pose(
    pose: Pose, left_mps: float, right_mps: float, config: DriveConfig, dt_s: float
) -> Pose:
    """Integrate one differential-drive step using midpoint yaw.

    The midpoint-yaw update is exact for constant body twist and avoids the heading bias of
    a simple Euler step. ``pose.yaw_rad`` is a compass heading while ``angular`` is
    counter-clockwise positive, so a left turn subtracts from the heading.
    """

    dt = _finite(dt_s, "dt_s")
    if dt <= 0.0:
        raise ValueError("dt_s must be positive")
    linear, angular = twist_from_wheels(left_mps, right_mps, config)
    midpoint_yaw = pose.yaw_rad - 0.5 * angular * dt
    return Pose(
        north_m=pose.north_m + linear * math.cos(midpoint_yaw) * dt,
        east_m=pose.east_m + linear * math.sin(midpoint_yaw) * dt,
        yaw_rad=wrap_angle(pose.yaw_rad - angular * dt),
    )
