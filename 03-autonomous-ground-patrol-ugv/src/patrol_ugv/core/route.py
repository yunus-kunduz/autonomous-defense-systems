"""Finite waypoint route with arrival tolerance and optional dwell time."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

from .kinematics import Point2D, Pose, distance_between


@dataclass(frozen=True)
class Waypoint:
    """One route point with arrival radius and dwell requirement."""

    north_m: float
    east_m: float
    tolerance_m: float = 0.5
    dwell_s: float = 0.0

    def __post_init__(self) -> None:
        if not math.isfinite(self.north_m):
            raise ValueError("north_m must be finite")
        if not math.isfinite(self.east_m):
            raise ValueError("east_m must be finite")
        if not math.isfinite(self.tolerance_m) or self.tolerance_m <= 0.0:
            raise ValueError("tolerance_m must be finite and positive")
        if not math.isfinite(self.dwell_s) or self.dwell_s < 0.0:
            raise ValueError("dwell_s must be finite and non-negative")

    @property
    def point(self) -> Point2D:
        return Point2D(self.north_m, self.east_m)


class PatrolRoute:
    """Track route progress against successive poses.

    ``update`` is monotonic: a waypoint is only advanced when the pose is inside its
    tolerance long enough to satisfy its dwell time. The route never moves backwards unless
    ``reset`` is called explicitly.
    """

    def __init__(self, waypoints: Sequence[Waypoint], home: Point2D | None = None) -> None:
        items = tuple(waypoints)
        if not items:
            raise ValueError("route must contain at least one waypoint")
        self._waypoints = items
        self._home = Point2D(0.0, 0.0) if home is None else home
        self._index = 0
        self._dwell_s = 0.0

    @property
    def home(self) -> Point2D:
        return self._home

    @property
    def waypoints(self) -> tuple[Waypoint, ...]:
        return self._waypoints

    @property
    def index(self) -> int:
        return self._index

    @property
    def complete(self) -> bool:
        return self._index >= len(self._waypoints)

    @property
    def remaining(self) -> int:
        return len(self._waypoints) - self._index

    @property
    def current(self) -> Waypoint | None:
        if self.complete:
            return None
        return self._waypoints[self._index]

    def update(self, pose: Pose, dt_s: float) -> bool:
        """Advance the route if the pose has arrived and dwelled; return completion."""

        if not math.isfinite(dt_s) or dt_s < 0.0:
            raise ValueError("dt_s must be finite and non-negative")
        if self.complete:
            return True
        waypoint = self._waypoints[self._index]
        if distance_between(pose.point, waypoint.point) <= waypoint.tolerance_m:
            self._dwell_s += dt_s
            if self._dwell_s >= waypoint.dwell_s:
                self._index += 1
                self._dwell_s = 0.0
        else:
            self._dwell_s = 0.0
        return self.complete

    def reset(self) -> None:
        """Restart the route from its first waypoint."""

        self._index = 0
        self._dwell_s = 0.0
