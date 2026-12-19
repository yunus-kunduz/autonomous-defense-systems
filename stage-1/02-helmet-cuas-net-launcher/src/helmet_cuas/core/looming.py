"""Sustained target-growth (looming) detection."""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass, field


@dataclass(frozen=True)
class LoomingConfig:
    """Thresholds for the contour-area growth window."""

    window_frames: int = 4
    growth_ratio: float = 1.32
    min_area_px: float = 350.0
    max_area_px: float = 21_504.0

    def __post_init__(self) -> None:
        if self.window_frames < 2:
            raise ValueError("window_frames must be at least 2")
        if self.growth_ratio <= 1.0:
            raise ValueError("growth_ratio must be greater than 1")


@dataclass
class LoomingTracker:
    """Track whether a target has grown consistently over a fixed frame window.

    A single-frame spike is not enough: the window must be full and the ratio of the
    newest area to the oldest area must meet the configured threshold.
    """

    config: LoomingConfig = field(default_factory=LoomingConfig)
    _areas: deque[float] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self._areas = deque(maxlen=self.config.window_frames)

    @property
    def areas(self) -> tuple[float, ...]:
        return tuple(self._areas)

    @property
    def growth_ratio(self) -> float:
        if not self._areas:
            return 0.0
        if len(self._areas) == 1:
            return 1.0
        return self._areas[-1] / max(1.0, self._areas[0])

    def reset(self) -> None:
        self._areas.clear()

    def update(self, area_px: float | None) -> bool:
        """Add an area sample and return true only when the looming gate is satisfied.

        ``None`` or an out-of-bounds area means the target disappeared or is not a valid
        drone candidate; in that case history is cleared so an old track cannot trigger.
        """

        if area_px is None:
            self.reset()
            return False
        if not math.isfinite(area_px):
            self.reset()
            return False
        if area_px < self.config.min_area_px or area_px > self.config.max_area_px:
            self.reset()
            return False

        self._areas.append(float(area_px))
        if len(self._areas) < self.config.window_frames:
            return False
        return self.growth_ratio >= self.config.growth_ratio
