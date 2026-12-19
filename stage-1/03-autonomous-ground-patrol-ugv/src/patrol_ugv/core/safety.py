"""Pure safety gate for telemetry freshness, battery, tilt, geofence, and obstacles."""

from __future__ import annotations

import math
from dataclasses import dataclass

from .geofence import CircleGeofence
from .kinematics import Point2D


@dataclass(frozen=True)
class SafetyTelemetry:
    """Minimal vehicle state needed by the patrol safety gate."""

    timestamp_s: float
    north_m: float
    east_m: float
    yaw_rad: float
    battery_v: float
    tilt_rad: float

    def __post_init__(self) -> None:
        for name in ("timestamp_s", "north_m", "east_m", "yaw_rad", "battery_v", "tilt_rad"):
            if not math.isfinite(float(getattr(self, name))):
                raise ValueError(f"{name} must be finite")
        if self.battery_v < 0.0:
            raise ValueError("battery_v must be non-negative")
        if self.tilt_rad < 0.0:
            raise ValueError("tilt_rad must be non-negative")

    @property
    def point(self) -> Point2D:
        return Point2D(self.north_m, self.east_m)


@dataclass(frozen=True)
class SafetyConfig:
    """Battery, tilt, and telemetry-age limits."""

    min_battery_v: float = 11.1
    max_tilt_rad: float = 0.5
    stale_after_s: float = 0.5

    def __post_init__(self) -> None:
        for name in ("min_battery_v", "max_tilt_rad", "stale_after_s"):
            value = float(getattr(self, name))
            if not math.isfinite(value) or value <= 0.0:
                raise ValueError(f"{name} must be finite and positive")


@dataclass(frozen=True)
class SafetyDecision:
    """Result of the safety gate."""

    safe: bool
    reason: str


def evaluate_safety(
    telemetry: SafetyTelemetry | None,
    *,
    now_s: float,
    geofence: CircleGeofence,
    obstacle_reason: str | None,
    config: SafetyConfig,
) -> SafetyDecision:
    """Evaluate all stop conditions in a deterministic order.

    ``obstacle_reason`` is ``None`` only when the obstacle guard reports a clear path.
    """

    if not math.isfinite(now_s):
        return SafetyDecision(False, "clock-invalid")
    if telemetry is None:
        return SafetyDecision(False, "telemetry-missing")
    age = now_s - telemetry.timestamp_s
    if age < 0.0:
        return SafetyDecision(False, "telemetry-timestamp-in-future")
    if age > config.stale_after_s:
        return SafetyDecision(False, "telemetry-stale")
    if telemetry.battery_v < config.min_battery_v:
        return SafetyDecision(False, "battery-low")
    if telemetry.tilt_rad > config.max_tilt_rad:
        return SafetyDecision(False, "tilt-limit")
    if not geofence.contains(telemetry.point):
        return SafetyDecision(False, "geofence-breach")
    if obstacle_reason is not None:
        return SafetyDecision(False, obstacle_reason)
    return SafetyDecision(True, "ok")
