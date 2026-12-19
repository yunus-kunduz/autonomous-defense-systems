"""Pure Python passive altitude-integrity core.

The core exposes finite scalar helpers, vertical kinematics and robust multi-channel
altitude solving, gated altitude measurement and channel health, and a fail-closed
integrity/channel monitor. It has no barometer-hardware, pressure-sensor, flight-controller,
actuator, network, or hardware interface.
"""

from __future__ import annotations

from .altitude import (
    AltitudeError,
    AltitudeSolution,
    AltitudeSolverConfig,
    altitude_difference_m,
    solve_altitude,
    vertical_rate_mps,
)
from .clock_math import age_seconds, require_finite
from .integrity import (
    AltitudeEvent,
    AltitudeIntegrityMonitor,
    AltitudeSnapshot,
    AltitudeUpdate,
    IntegrityConfig,
    IntegrityMode,
    higher_mode,
)
from .measurement import (
    AltitudeMeasurementGate,
    AltitudeObservation,
    MeasurementConfig,
    MeasurementGateResult,
    RejectedAltitudeMeasurement,
    SourceHealthConfig,
    SourceHealthMonitor,
    validate_channel_ids,
)

__all__ = [
    "AltitudeError",
    "AltitudeEvent",
    "AltitudeIntegrityMonitor",
    "AltitudeMeasurementGate",
    "AltitudeObservation",
    "AltitudeSnapshot",
    "AltitudeSolution",
    "AltitudeSolverConfig",
    "AltitudeUpdate",
    "IntegrityConfig",
    "IntegrityMode",
    "MeasurementConfig",
    "MeasurementGateResult",
    "RejectedAltitudeMeasurement",
    "SourceHealthConfig",
    "SourceHealthMonitor",
    "age_seconds",
    "altitude_difference_m",
    "higher_mode",
    "require_finite",
    "solve_altitude",
    "validate_channel_ids",
    "vertical_rate_mps",
]
