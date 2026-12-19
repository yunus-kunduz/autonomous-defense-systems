"""Pure patrol safety core."""

from __future__ import annotations

from .geofence import CircleGeofence
from .guidance import PatrolConfig, VelocityCommand, patrol_command, stop_command
from .kinematics import (
    DriveConfig,
    Point2D,
    Pose,
    WheelSpeeds,
    clamp,
    distance_between,
    integrate_pose,
    mix_velocity,
    twist_from_wheels,
    wheel_rpm,
    wrap_angle,
)
from .mission import InvalidTransition, MissionState, PatrolStateMachine
from .obstacle import ObstacleConfig, ObstacleGuard, RangeSample
from .route import PatrolRoute, Waypoint
from .safety import SafetyConfig, SafetyDecision, SafetyTelemetry, evaluate_safety

__all__ = [
    "CircleGeofence",
    "DriveConfig",
    "InvalidTransition",
    "MissionState",
    "ObstacleConfig",
    "ObstacleGuard",
    "PatrolConfig",
    "PatrolRoute",
    "PatrolStateMachine",
    "Point2D",
    "Pose",
    "RangeSample",
    "SafetyConfig",
    "SafetyDecision",
    "SafetyTelemetry",
    "VelocityCommand",
    "Waypoint",
    "WheelSpeeds",
    "clamp",
    "distance_between",
    "evaluate_safety",
    "integrate_pose",
    "mix_velocity",
    "patrol_command",
    "stop_command",
    "twist_from_wheels",
    "wheel_rpm",
    "wrap_angle",
]
