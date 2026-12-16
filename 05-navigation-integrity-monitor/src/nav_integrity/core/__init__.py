"""Pure Python navigation integrity core.

The core exposes planar geometry, measurement gating and source health, a 4-state Kalman
filter, and a fail-closed integrity/fault-exclusion monitor. It has no actuator, control,
network, or hardware interface.
"""

from __future__ import annotations

from .filter import (
    FilterConfig,
    FilterError,
    FilterState,
    Innovation,
    Matrix2,
    Matrix4,
    NavigationFilter,
)
from .geometry import Vector2, require_finite
from .integrity import (
    IntegrityConfig,
    IntegrityEvent,
    IntegrityMode,
    IntegritySnapshot,
    IntegrityUpdate,
    NavigationIntegrityMonitor,
    higher_mode,
)
from .measurement import (
    MeasurementConfig,
    MeasurementGate,
    MeasurementGateResult,
    NavigationSample,
    RejectedMeasurement,
    SensorHealthConfig,
    SensorHealthMonitor,
    SensorKind,
    SensorSpec,
    validate_sensor_registry,
)

__all__ = [
    "FilterConfig",
    "FilterError",
    "FilterState",
    "Innovation",
    "IntegrityConfig",
    "IntegrityEvent",
    "IntegrityMode",
    "IntegritySnapshot",
    "IntegrityUpdate",
    "Matrix2",
    "Matrix4",
    "MeasurementConfig",
    "MeasurementGate",
    "MeasurementGateResult",
    "NavigationFilter",
    "NavigationIntegrityMonitor",
    "NavigationSample",
    "RejectedMeasurement",
    "SensorHealthConfig",
    "SensorHealthMonitor",
    "SensorKind",
    "SensorSpec",
    "Vector2",
    "higher_mode",
    "require_finite",
    "validate_sensor_registry",
]
