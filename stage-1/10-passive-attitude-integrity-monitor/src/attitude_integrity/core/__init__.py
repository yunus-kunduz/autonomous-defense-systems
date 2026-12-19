"""Pure Python passive attitude-integrity core.

The core exposes finite scalar helpers, quaternion/Euler kinematics and robust
multi-channel attitude solving, gated attitude measurement and channel health, and a
fail-closed integrity/channel monitor. It has no IMU, gyroscope/accelerometer,
magnetometer, flight-controller, actuator, network, or hardware interface.
"""

from __future__ import annotations

from .attitude import (
    AttitudeError,
    AttitudeSolution,
    AttitudeSolverConfig,
    Quaternion,
    angle_difference_rad,
    euler_from_quaternion,
    quaternion_angle_rad,
    quaternion_from_euler,
    solve_attitude,
    wrap_angle_rad,
)
from .clock_math import age_seconds, require_finite
from .integrity import (
    AttitudeEvent,
    AttitudeIntegrityMonitor,
    AttitudeSnapshot,
    AttitudeUpdate,
    IntegrityConfig,
    IntegrityMode,
    higher_mode,
)
from .measurement import (
    AttitudeMeasurementGate,
    AttitudeObservation,
    MeasurementConfig,
    MeasurementGateResult,
    RejectedAttitudeMeasurement,
    SourceHealthConfig,
    SourceHealthMonitor,
    validate_channel_ids,
)

__all__ = [
    "AttitudeError",
    "AttitudeEvent",
    "AttitudeIntegrityMonitor",
    "AttitudeMeasurementGate",
    "AttitudeObservation",
    "AttitudeSnapshot",
    "AttitudeSolution",
    "AttitudeSolverConfig",
    "AttitudeUpdate",
    "IntegrityConfig",
    "IntegrityMode",
    "MeasurementConfig",
    "MeasurementGateResult",
    "Quaternion",
    "RejectedAttitudeMeasurement",
    "SourceHealthConfig",
    "SourceHealthMonitor",
    "age_seconds",
    "angle_difference_rad",
    "euler_from_quaternion",
    "higher_mode",
    "quaternion_angle_rad",
    "quaternion_from_euler",
    "require_finite",
    "solve_attitude",
    "validate_channel_ids",
    "wrap_angle_rad",
]
