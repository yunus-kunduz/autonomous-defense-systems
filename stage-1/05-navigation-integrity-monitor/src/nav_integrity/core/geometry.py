"""Planar navigation geometry in local north/east metres.

Coordinates are local tangent-plane metres. The monitor only consumes passive position and
velocity measurements; it has no actuator or control-command interface.
"""

from __future__ import annotations

import math
from dataclasses import dataclass


def require_finite(value: float, name: str) -> float:
    """Validate and convert a finite numeric scalar."""

    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number")
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f"{name} must be finite")
    return result


@dataclass(frozen=True)
class Vector2:
    """A local north/east vector in metres or metres per second."""

    north: float
    east: float

    def __post_init__(self) -> None:
        object.__setattr__(self, "north", require_finite(self.north, "north"))
        object.__setattr__(self, "east", require_finite(self.east, "east"))

    def __add__(self, other: Vector2) -> Vector2:
        return Vector2(self.north + other.north, self.east + other.east)

    def __sub__(self, other: Vector2) -> Vector2:
        return Vector2(self.north - other.north, self.east - other.east)

    def __mul__(self, scalar: float) -> Vector2:
        factor = require_finite(scalar, "scalar")
        return Vector2(self.north * factor, self.east * factor)

    def norm(self) -> float:
        return math.hypot(self.north, self.east)

    def distance_to(self, other: Vector2) -> float:
        return (self - other).norm()
