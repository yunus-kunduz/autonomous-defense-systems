"""Clock abstractions for deterministic runtime tests."""

from __future__ import annotations

import math
import time
from typing import Protocol


class Clock(Protocol):
    """Minimal monotonic clock interface used by runtime components."""

    def monotonic(self) -> float:
        """Return seconds from an arbitrary monotonic origin."""


class SystemClock:
    """Production clock backed by ``time.monotonic``."""

    def monotonic(self) -> float:
        return time.monotonic()


class FakeClock:
    """Controllable clock for unit, replay, and fault-injection tests."""

    def __init__(self, start_s: float = 0.0) -> None:
        if not math.isfinite(start_s):
            raise ValueError("start_s must be finite")
        self._now_s = float(start_s)

    def monotonic(self) -> float:
        return self._now_s

    def advance(self, seconds: float) -> float:
        """Advance the clock by a non-negative finite amount."""

        if not math.isfinite(seconds) or seconds < 0.0:
            raise ValueError("seconds must be finite and non-negative")
        self._now_s += float(seconds)
        return self._now_s

    def set(self, value_s: float) -> float:
        """Set an absolute clock value for fault-injection tests."""

        if not math.isfinite(value_s):
            raise ValueError("value_s must be finite")
        self._now_s = float(value_s)
        return self._now_s

    def rewind(self, seconds: float) -> float:
        """Move the clock backwards for rollback tests."""

        if not math.isfinite(seconds) or seconds < 0.0:
            raise ValueError("seconds must be finite and non-negative")
        self._now_s -= float(seconds)
        return self._now_s
