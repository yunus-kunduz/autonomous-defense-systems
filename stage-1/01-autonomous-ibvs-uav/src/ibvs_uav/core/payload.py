"""Two-stage payload Safe/Arm policy."""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum


class PayloadState(str, Enum):
    """Software payload state. The physical servo also has a safe endpoint."""

    SAFE = "SAFE"
    ARMED = "ARMED"


@dataclass(frozen=True)
class PayloadPolicy:
    """Decide whether the inert payload may move to the armed endpoint."""

    arm_altitude_m: float = 5.0
    center_tolerance_px: float = 80.0

    def desired_state(
        self,
        altitude_m: float,
        horizontal_error_px: float,
        *,
        has_target: bool,
        altitude_valid: bool,
    ) -> PayloadState:
        """Return ``ARMED`` only when every arming gate is satisfied.

        A missing target, invalid/stale altitude, or off-center target always wins over an
        otherwise valid altitude. This makes the policy fail safe by construction.
        """

        if not has_target or not altitude_valid:
            return PayloadState.SAFE
        if not math.isfinite(altitude_m) or not math.isfinite(horizontal_error_px):
            return PayloadState.SAFE
        if altitude_m < 0.0:
            return PayloadState.SAFE
        if altitude_m > self.arm_altitude_m:
            return PayloadState.SAFE
        if abs(horizontal_error_px) >= self.center_tolerance_px:
            return PayloadState.SAFE
        return PayloadState.ARMED
