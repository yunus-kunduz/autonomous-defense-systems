"""ToF distance history, freshness, closing speed, and time-to-collision."""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass, field


@dataclass(frozen=True)
class DistanceConfig:
    """Distance filter and freshness limits."""

    history_size: int = 5
    stale_after_s: float = 0.30
    min_dt_s: float = 0.01

    def __post_init__(self) -> None:
        if self.history_size < 2:
            raise ValueError("history_size must be at least 2")
        if not math.isfinite(self.stale_after_s) or self.stale_after_s <= 0.0:
            raise ValueError("stale_after_s must be finite and positive")
        if not math.isfinite(self.min_dt_s) or self.min_dt_s <= 0.0:
            raise ValueError("min_dt_s must be finite and positive")


@dataclass(frozen=True)
class DistanceSnapshot:
    """A consistent view of the latest distance sample for trigger evaluation."""

    distance_m: float | None
    closing_speed_mps: float
    ttc_s: float | None
    fresh: bool
    age_s: float | None


@dataclass
class DistanceTracker:
    """Keep a short ToF history and derive closing speed from it."""

    config: DistanceConfig = field(default_factory=DistanceConfig)
    _samples: deque[tuple[float, float]] = field(init=False, repr=False)
    last_distance_m: float | None = field(default=None, init=False)
    last_timestamp_s: float | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        self._samples = deque(maxlen=self.config.history_size)

    @property
    def samples(self) -> tuple[tuple[float, float], ...]:
        return tuple(self._samples)

    def clear(self) -> None:
        self._samples.clear()
        self.last_distance_m = None
        self.last_timestamp_s = None

    def update(self, distance_m: float | None, timestamp_s: float) -> None:
        """Add a valid distance sample; ignore missing/invalid readings."""

        if distance_m is None or distance_m <= 0.0:
            return
        if not math.isfinite(distance_m) or not math.isfinite(timestamp_s):
            return
        if self.last_timestamp_s is not None and timestamp_s < self.last_timestamp_s:
            # A clock reset or reordered message must not create a negative dt.
            self._samples.clear()
        self.last_distance_m = float(distance_m)
        self.last_timestamp_s = float(timestamp_s)
        self._samples.append((float(timestamp_s), float(distance_m)))

    def closing_speed_mps(self) -> float:
        """Return positive closing speed (m/s), or zero with insufficient history."""

        if len(self._samples) < 2:
            return 0.0
        first_t, first_distance = self._samples[0]
        last_t, last_distance = self._samples[-1]
        dt = last_t - first_t
        if dt <= self.config.min_dt_s:
            return 0.0
        return (first_distance - last_distance) / dt

    def is_fresh(self, now_s: float) -> bool:
        if not math.isfinite(now_s) or self.last_timestamp_s is None:
            return False
        age = now_s - self.last_timestamp_s
        return 0.0 <= age <= self.config.stale_after_s

    def snapshot(self, now_s: float) -> DistanceSnapshot:
        """Return the values a trigger evaluator may safely use at ``now_s``."""

        fresh = self.is_fresh(now_s)
        age = None
        if self.last_timestamp_s is not None and math.isfinite(now_s):
            delta = now_s - self.last_timestamp_s
            age = delta if delta >= 0.0 else None
        closing_speed = self.closing_speed_mps() if fresh else 0.0
        ttc = None
        if fresh and self.last_distance_m is not None and closing_speed > 0.0:
            ttc = self.last_distance_m / closing_speed
        return DistanceSnapshot(
            distance_m=self.last_distance_m,
            closing_speed_mps=closing_speed,
            ttc_s=ttc,
            fresh=fresh,
            age_s=age,
        )
