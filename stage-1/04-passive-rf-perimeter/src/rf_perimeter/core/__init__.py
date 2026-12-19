"""Pure Python passive RF perimeter core.

The core exposes bearing geometry, measurement gating, robust triangulation, multi-target
tracking, and non-kinetic perimeter alerting. It does not import sockets, serial, RF, or
actuator libraries, and it has no transmit, jamming, or interception interface.
"""

from __future__ import annotations

from .geometry import (
    Point2D,
    angular_difference,
    bearing_between,
    distance_between,
    offset_point,
    require_finite,
    wrap_angle,
)
from .measurement import (
    BearingSample,
    GateResult,
    MeasurementConfig,
    MeasurementGate,
    RejectedMeasurement,
    SensorHealthConfig,
    SensorHealthMonitor,
    SensorNode,
    validate_node_registry,
)
from .perimeter import (
    AlertLevel,
    PerimeterConfig,
    ZoneAssessment,
    evaluate_perimeter,
    higher_alert,
)
from .tracker import (
    MultiTargetTracker,
    TrackerConfig,
    TrackerUpdate,
    TrackEvent,
    TrackSnapshot,
    TrackState,
)
from .triangulation import Covariance2D, FusionConfig, FusionError, FusionResult, fuse_bearings

__all__ = [
    "AlertLevel",
    "BearingSample",
    "Covariance2D",
    "FusionConfig",
    "FusionError",
    "FusionResult",
    "GateResult",
    "MeasurementConfig",
    "MeasurementGate",
    "MultiTargetTracker",
    "PerimeterConfig",
    "Point2D",
    "RejectedMeasurement",
    "SensorHealthConfig",
    "SensorHealthMonitor",
    "SensorNode",
    "TrackEvent",
    "TrackSnapshot",
    "TrackState",
    "TrackerConfig",
    "TrackerUpdate",
    "ZoneAssessment",
    "angular_difference",
    "bearing_between",
    "distance_between",
    "evaluate_perimeter",
    "fuse_bearings",
    "higher_alert",
    "offset_point",
    "require_finite",
    "validate_node_registry",
    "wrap_angle",
]
