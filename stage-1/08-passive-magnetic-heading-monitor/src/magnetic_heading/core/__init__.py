"""Pure Python passive magnetic-heading core.

The core exposes finite scalar helpers, horizontal magnetic-field geometry and robust
multi-channel heading solving, gated field measurement and channel health, and a fail-closed
integrity/channel monitor. It has no magnetometer-hardware, field-generation, actuator,
network, RF, or hardware interface.
"""

from __future__ import annotations

from .clock_math import age_seconds, require_finite
from .heading import (
    HeadingError,
    HeadingSolution,
    HeadingSolverConfig,
    angular_difference_deg,
    heading_deg_from_vector,
    horizontal_field_vector,
    magnetic_heading_deg,
    solve_heading,
)
from .integrity import (
    IntegrityConfig,
    IntegrityMode,
    MagneticEvent,
    MagneticHeadingMonitor,
    MagneticSnapshot,
    MagneticUpdate,
    higher_mode,
)
from .measurement import (
    MagneticMeasurementGate,
    MagneticObservation,
    MeasurementConfig,
    MeasurementGateResult,
    RejectedMagneticMeasurement,
    SourceHealthConfig,
    SourceHealthMonitor,
    validate_channel_ids,
)

__all__ = [
    "HeadingError",
    "HeadingSolution",
    "HeadingSolverConfig",
    "IntegrityConfig",
    "IntegrityMode",
    "MagneticEvent",
    "MagneticHeadingMonitor",
    "MagneticMeasurementGate",
    "MagneticObservation",
    "MagneticSnapshot",
    "MagneticUpdate",
    "MeasurementConfig",
    "MeasurementGateResult",
    "RejectedMagneticMeasurement",
    "SourceHealthConfig",
    "SourceHealthMonitor",
    "age_seconds",
    "angular_difference_deg",
    "heading_deg_from_vector",
    "higher_mode",
    "horizontal_field_vector",
    "magnetic_heading_deg",
    "require_finite",
    "solve_heading",
    "validate_channel_ids",
]
