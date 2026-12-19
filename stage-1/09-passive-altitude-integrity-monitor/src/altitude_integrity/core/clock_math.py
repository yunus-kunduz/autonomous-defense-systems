"""Finite scalar helpers for local altitude-integrity calculations.

All values are local altitude, rate, timestamp, or age quantities. The module has no
barometer-hardware, pressure-sensor, flight-controller, network, or actuator interface and
produces no control output.
"""

from __future__ import annotations

import math


def require_finite(value: float, name: str) -> float:
    """Validate and convert a finite numeric scalar."""

    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number")
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f"{name} must be finite")
    return result


def age_seconds(now_s: float, then_s: float) -> float:
    """Return a non-negative age between two finite timestamps."""

    now = require_finite(now_s, "now_s")
    then = require_finite(then_s, "then_s")
    return max(0.0, now - then)
