"""Planar geometry with a compass-style bearing convention.

All coordinates are local tangent-plane metres: ``north_m`` and ``east_m``. Bearings are
radians clockwise from north, so 0 points north and ``pi/2`` points east. This matches a
compass/heading sensor and avoids mixing image and navigation conventions.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

TAU = 2.0 * math.pi


def require_finite(value: float, name: str) -> float:
    """Validate and convert a finite numeric scalar."""

    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number")
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f"{name} must be finite")
    return result


def wrap_angle(angle_rad: float) -> float:
    """Wrap an angle to ``[-pi, pi)``."""

    value = require_finite(angle_rad, "angle_rad")
    wrapped = (value + math.pi) % TAU - math.pi
    # Avoid returning precisely +pi for a value that rounds to pi after wrapping.
    return -math.pi if wrapped == math.pi else wrapped


@dataclass(frozen=True)
class Point2D:
    """A local tangent-plane point in metres."""

    north_m: float
    east_m: float

    def __post_init__(self) -> None:
        object.__setattr__(self, "north_m", require_finite(self.north_m, "north_m"))
        object.__setattr__(self, "east_m", require_finite(self.east_m, "east_m"))


def distance_between(first: Point2D, second: Point2D) -> float:
    """Euclidean distance in metres."""

    return math.hypot(second.north_m - first.north_m, second.east_m - first.east_m)


def bearing_between(observer: Point2D, target: Point2D) -> float:
    """Bearing in radians clockwise from north from ``observer`` to ``target``."""

    north_delta = target.north_m - observer.north_m
    east_delta = target.east_m - observer.east_m
    if math.hypot(north_delta, east_delta) < 1e-12:
        raise ValueError("bearing is undefined for coincident points")
    return wrap_angle(math.atan2(east_delta, north_delta))


def angular_difference(first_rad: float, second_rad: float) -> float:
    """Signed shortest angular difference ``first - second`` in radians."""

    return wrap_angle(
        require_finite(first_rad, "first_rad") - require_finite(second_rad, "second_rad")
    )


def offset_point(origin: Point2D, north_m: float, east_m: float) -> Point2D:
    """Return a point translated by a north/east offset."""

    return Point2D(
        origin.north_m + require_finite(north_m, "north_m"),
        origin.east_m + require_finite(east_m, "east_m"),
    )
