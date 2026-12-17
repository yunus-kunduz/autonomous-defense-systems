"""Shared P6 types, navigation inputs, mission waypoints, and safety statuses."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field

import numpy as np
from numpy.typing import NDArray

FloatArray = NDArray[np.float64]
Vec3 = NDArray[np.float64]


def vec3(values: Sequence[float] | Vec3) -> Vec3:
    """Return a finite float64 3-vector."""

    array = np.asarray(values, dtype=np.float64)
    if array.shape != (3,):
        raise ValueError("Expected a 3-element vector")
    if not np.all(np.isfinite(array)):
        raise ValueError("Vector contains non-finite values")
    return array


def zeros3() -> Vec3:
    return np.zeros(3, dtype=np.float64)


def clamp(value: float, low: float, high: float) -> float:
    return float(min(max(value, low), high))


def wrap_angle(angle_rad: float) -> float:
    """Wrap an angle to [-pi, pi)."""

    return float((angle_rad + math.pi) % (2.0 * math.pi) - math.pi)


def horizontal_norm(vector: Vec3) -> float:
    return float(math.hypot(float(vector[0]), float(vector[1])))


def unit_horizontal(vector: Vec3) -> Vec3:
    norm = horizontal_norm(vector)
    if norm < 1e-9:
        return zeros3()
    return np.array([float(vector[0]) / norm, float(vector[1]) / norm, 0.0], dtype=np.float64)


def horizontal_distance(a: Vec3, b: Vec3) -> float:
    return float(math.hypot(float(a[0] - b[0]), float(a[1] - b[1])))


def bearing_ned(start: Vec3, end: Vec3) -> float:
    return float(math.atan2(float(end[1] - start[1]), float(end[0] - start[0])))


def exponential_density(
    altitude_m: float, rho0: float = 1.225, scale_height_m: float = 8500.0
) -> float:
    """ISA-like exponential density used for first-order wind/density compensation."""

    return float(rho0 * math.exp(-max(altitude_m, -500.0) / scale_height_m))


@dataclass(frozen=True)
class NavSolution:
    """Read-only navigation solution consumed from P5 or a truth/reference source."""

    position_ned_m: Vec3 = field(default_factory=zeros3)
    velocity_ned_mps: Vec3 = field(default_factory=zeros3)
    heading_rad: float = 0.0
    mode: str = "NOMINAL"
    position_uncertainty_m: float = 0.0
    confidence: float = 1.0
    gnss_age_s: float = 0.0
    valid: bool = True
    timestamp_s: float = 0.0

    @property
    def altitude_m(self) -> float:
        return float(-self.position_ned_m[2])

    @property
    def horizontal_speed_mps(self) -> float:
        return horizontal_norm(self.velocity_ned_mps)

    def as_dict(self) -> dict[str, object]:
        return {
            "position_ned_m": [float(v) for v in self.position_ned_m],
            "velocity_ned_mps": [float(v) for v in self.velocity_ned_mps],
            "heading_rad": round(float(self.heading_rad), 9),
            "mode": self.mode,
            "position_uncertainty_m": round(float(self.position_uncertainty_m), 6),
            "confidence": round(float(self.confidence), 6),
            "gnss_age_s": round(float(self.gnss_age_s), 6),
            "valid": bool(self.valid),
            "timestamp_s": round(float(self.timestamp_s), 6),
        }


@dataclass(frozen=True)
class Waypoint:
    """4D mission waypoint; altitude is positive-up metres and time is absolute seconds."""

    waypoint_id: str
    north_m: float
    east_m: float
    altitude_m: float
    speed_mps: float
    required_time_s: float | None = None

    def __post_init__(self) -> None:
        values = (self.north_m, self.east_m, self.altitude_m, self.speed_mps)
        if not all(math.isfinite(value) for value in values):
            raise ValueError("Waypoint values must be finite")
        if self.speed_mps < 0.0:
            raise ValueError("Waypoint speed must be non-negative")
        if self.required_time_s is not None and self.required_time_s <= 0.0:
            raise ValueError("Waypoint required time must be positive")

    @property
    def position_ned_m(self) -> Vec3:
        return np.array([self.north_m, self.east_m, -self.altitude_m], dtype=np.float64)


@dataclass(frozen=True)
class LandingSiteStatus:
    """Landing-pad status derived from P4 cues and independent wind/obstacle checks."""

    site_id: str
    friendly: bool
    rtk_ok: bool
    marker_ok: bool
    occupancy_clear: bool
    obstacle_clear: bool
    wind_ok: bool
    gust_ok: bool
    operator_confirmed: bool
    confidence: float
    rtk_distance_m: float | None = None
    marker_quality: float | None = None
    reasons: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, object]:
        return {
            "site_id": self.site_id,
            "friendly": bool(self.friendly),
            "rtk_ok": bool(self.rtk_ok),
            "marker_ok": bool(self.marker_ok),
            "occupancy_clear": bool(self.occupancy_clear),
            "obstacle_clear": bool(self.obstacle_clear),
            "wind_ok": bool(self.wind_ok),
            "gust_ok": bool(self.gust_ok),
            "operator_confirmed": bool(self.operator_confirmed),
            "confidence": round(float(self.confidence), 6),
            "rtk_distance_m": None
            if self.rtk_distance_m is None
            else round(self.rtk_distance_m, 6),
            "marker_quality": None
            if self.marker_quality is None
            else round(self.marker_quality, 6),
            "reasons": list(self.reasons),
        }


@dataclass(frozen=True)
class TrafficIntruder:
    """Cooperative/non-cooperative traffic track used for DAA separation vectors."""

    track_id: str
    position_ned_m: Vec3
    velocity_ned_mps: Vec3
    radius_m: float = 5.0

    def __post_init__(self) -> None:
        if self.radius_m < 0.0:
            raise ValueError("Intruder radius must be non-negative")
