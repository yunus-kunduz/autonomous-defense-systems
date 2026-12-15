"""Circular local-frame geofence for patrol operations."""

from __future__ import annotations

import math
from dataclasses import dataclass

from .kinematics import Point2D, distance_between


@dataclass(frozen=True)
class CircleGeofence:
    """A circular keep-in region in local north/east metres."""

    center_north_m: float = 0.0
    center_east_m: float = 0.0
    radius_m: float = 50.0

    def __post_init__(self) -> None:
        if not math.isfinite(self.center_north_m) or not math.isfinite(self.center_east_m):
            raise ValueError("geofence center must be finite")
        if not math.isfinite(self.radius_m) or self.radius_m <= 0.0:
            raise ValueError("radius_m must be finite and positive")

    @property
    def center(self) -> Point2D:
        return Point2D(self.center_north_m, self.center_east_m)

    def contains(self, point: Point2D) -> bool:
        """Return ``True`` when the point is inside or on the boundary."""

        # Small epsilon keeps boundary rounding from rejecting a just-clamped point.
        return distance_between(self.center, point) <= self.radius_m + 1e-9

    def distance_to_boundary(self, point: Point2D) -> float:
        """Positive inside the fence, zero on the boundary, negative outside."""

        return self.radius_m - distance_between(self.center, point)

    def clamp(self, point: Point2D) -> Point2D:
        """Project a point onto the nearest point inside the circle."""

        if self.contains(point):
            return point
        dn = point.north_m - self.center_north_m
        de = point.east_m - self.center_east_m
        scale = self.radius_m / math.hypot(dn, de)
        return Point2D(self.center_north_m + dn * scale, self.center_east_m + de * scale)
