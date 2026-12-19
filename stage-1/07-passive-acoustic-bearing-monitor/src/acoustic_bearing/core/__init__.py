"""Pure Python passive acoustic-bearing core.

The core exposes finite scalar helpers, planar microphone-array geometry and robust TDOA
bearing solving, gated TDOA measurement and channel health, and a fail-closed
integrity/channel monitor. It has no audio-capture, actuator, network, RF, or hardware
interface.
"""

from __future__ import annotations

from .clock_math import age_seconds, require_finite
from .geometry import (
    BearingError,
    BearingSolution,
    BearingSolverConfig,
    MicrophoneSpec,
    angular_difference_deg,
    predict_tdoa_s,
    solve_bearing,
    validate_microphone_array,
)
from .integrity import (
    AcousticBearingMonitor,
    AcousticEvent,
    AcousticSnapshot,
    AcousticUpdate,
    IntegrityConfig,
    IntegrityMode,
    higher_mode,
)
from .measurement import (
    MeasurementConfig,
    MeasurementGateResult,
    RejectedTdoaMeasurement,
    SourceHealthConfig,
    SourceHealthMonitor,
    TdoaMeasurementGate,
    TdoaObservation,
)

__all__ = [
    "AcousticBearingMonitor",
    "AcousticEvent",
    "AcousticSnapshot",
    "AcousticUpdate",
    "BearingError",
    "BearingSolution",
    "BearingSolverConfig",
    "IntegrityConfig",
    "IntegrityMode",
    "MeasurementConfig",
    "MeasurementGateResult",
    "MicrophoneSpec",
    "RejectedTdoaMeasurement",
    "SourceHealthConfig",
    "SourceHealthMonitor",
    "TdoaMeasurementGate",
    "TdoaObservation",
    "age_seconds",
    "angular_difference_deg",
    "higher_mode",
    "predict_tdoa_s",
    "require_finite",
    "solve_bearing",
    "validate_microphone_array",
]
