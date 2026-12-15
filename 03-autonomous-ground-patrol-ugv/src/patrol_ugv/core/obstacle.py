"""Range-based obstacle stop with stale-data fail-safe and hysteresis."""

from __future__ import annotations

import math
from dataclasses import dataclass, field


@dataclass(frozen=True)
class ObstacleConfig:
    """Stop/clear thresholds and maximum range-sample age."""

    stop_distance_m: float = 0.8
    clear_distance_m: float = 1.2
    stale_after_s: float = 0.4

    def __post_init__(self) -> None:
        for name in ("stop_distance_m", "clear_distance_m", "stale_after_s"):
            value = float(getattr(self, name))
            if not math.isfinite(value) or value <= 0.0:
                raise ValueError(f"{name} must be finite and positive")
        if self.clear_distance_m < self.stop_distance_m:
            raise ValueError("clear_distance_m must be greater than or equal to stop_distance_m")


@dataclass(frozen=True)
class RangeSample:
    """One finite range measurement."""

    distance_m: float
    timestamp_s: float

    def __post_init__(self) -> None:
        if not math.isfinite(self.distance_m) or self.distance_m < 0.0:
            raise ValueError("distance_m must be finite and non-negative")
        if not math.isfinite(self.timestamp_s):
            raise ValueError("timestamp_s must be finite")


@dataclass
class ObstacleGuard:
    """Fail-safe obstacle gate.

    The guard starts blocked and needs a fresh, sufficiently distant sample to clear. Once
    blocked, it stays blocked until a sample clears the larger clear threshold.
    """

    config: ObstacleConfig = field(default_factory=ObstacleConfig)
    _blocked: bool = field(init=False, default=True)
    _reason: str = field(init=False, default="range-missing")

    @property
    def blocked(self) -> bool:
        return self._blocked

    @property
    def reason(self) -> str:
        return self._reason

    def update(self, sample: RangeSample | None, now_s: float) -> bool:
        """Consume a range sample and return whether motion is blocked."""

        if not math.isfinite(now_s):
            return self._block("clock-invalid")
        if sample is None:
            return self._block("range-missing")
        age = now_s - sample.timestamp_s
        if age < 0.0:
            return self._block("range-timestamp-in-future")
        if age > self.config.stale_after_s:
            return self._block("range-stale")
        if sample.distance_m <= self.config.stop_distance_m:
            return self._block("obstacle-stop")
        if sample.distance_m >= self.config.clear_distance_m:
            self._blocked = False
            self._reason = "clear"
            return self._blocked
        # Hysteresis band: retain the previous decision.
        self._reason = "obstacle-stop" if self._blocked else "clear"
        return self._blocked

    def reset(self) -> None:
        """Return to the fail-safe blocked state."""

        self._blocked = True
        self._reason = "range-missing"

    def _block(self, reason: str) -> bool:
        self._blocked = True
        self._reason = reason
        return self._blocked
