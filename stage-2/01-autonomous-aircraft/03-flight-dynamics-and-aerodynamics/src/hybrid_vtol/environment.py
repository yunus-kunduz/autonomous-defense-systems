"""Deterministic wind/gust environment for reproducible P3 simulation runs."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

Vec3 = NDArray[np.float64]


@dataclass(frozen=True)
class WindEnvironment:
    """Base wind plus deterministic gust components; all values in NED m/s."""

    base_wind_ned_mps: tuple[float, float, float] = (0.0, 0.0, 0.0)
    gust_amplitude_mps: float = 0.0
    gust_frequency_hz: float = 0.2
    gust_phase_rad: float = 0.0

    def wind_ned(self, time_s: float) -> Vec3:
        gust = float(
            self.gust_amplitude_mps
            * np.sin(2.0 * np.pi * self.gust_frequency_hz * time_s + self.gust_phase_rad)
        )
        base: Vec3 = np.array(self.base_wind_ned_mps, dtype=float)
        gust_vec: Vec3 = np.array([gust, 0.0, 0.35 * gust], dtype=float)
        # Gust enters mainly along north and vertical axes; no random process in P3 baseline.
        result: Vec3 = base + gust_vec
        return result

    def wind_speed_mps(self, time_s: float) -> float:
        return float(np.linalg.norm(self.wind_ned(time_s)))
