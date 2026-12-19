"""Pure Python timing-integrity core.

The core exposes finite timing helpers, offset-measurement gating and source health, a
two-state clock-offset filter, and a fail-closed integrity/holdover monitor. It has no
actuator, network, system-clock, RF, or hardware interface.
"""

from __future__ import annotations

from .clock_math import age_seconds, require_finite
from .filter import ClockFilter, FilterConfig, FilterError, FilterState, Innovation, Matrix2
from .integrity import (
    IntegrityConfig,
    IntegrityEvent,
    IntegrityMode,
    IntegritySnapshot,
    IntegrityUpdate,
    TimingIntegrityMonitor,
    higher_mode,
)
from .measurement import (
    MeasurementConfig,
    MeasurementGateResult,
    RejectedTimingMeasurement,
    SourceHealthConfig,
    SourceHealthMonitor,
    SourceSpec,
    TimingMeasurementGate,
    TimingSample,
    TimingSourceKind,
    validate_source_registry,
)

__all__ = [
    "ClockFilter",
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
    "MeasurementConfig",
    "MeasurementGateResult",
    "RejectedTimingMeasurement",
    "SourceHealthConfig",
    "SourceHealthMonitor",
    "SourceSpec",
    "TimingIntegrityMonitor",
    "TimingMeasurementGate",
    "TimingSample",
    "TimingSourceKind",
    "age_seconds",
    "higher_mode",
    "require_finite",
    "validate_source_registry",
]
