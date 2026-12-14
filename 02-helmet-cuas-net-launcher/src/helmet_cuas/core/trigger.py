"""Pure, ordered trigger gate for the CO2 net launcher."""

from __future__ import annotations

import math
from dataclasses import dataclass

from .distance import DistanceSnapshot


@dataclass(frozen=True)
class TriggerConfig:
    """Range, speed, and time-to-collision limits."""

    min_distance_m: float = 0.40
    max_distance_m: float = 3.80
    min_closing_speed_mps: float = 6.0
    max_ttc_s: float = 0.35

    def __post_init__(self) -> None:
        if self.min_distance_m < 0.0:
            raise ValueError("min_distance_m must be non-negative")
        if self.max_distance_m <= self.min_distance_m:
            raise ValueError("max_distance_m must exceed min_distance_m")
        if self.min_closing_speed_mps <= 0.0:
            raise ValueError("min_closing_speed_mps must be positive")
        if self.max_ttc_s <= 0.0:
            raise ValueError("max_ttc_s must be positive")


@dataclass(frozen=True)
class TriggerInputs:
    """Inputs from the perception and ranging layers."""

    looming: bool
    fired: bool
    distance: DistanceSnapshot


@dataclass(frozen=True)
class TriggerDecision:
    """Decision plus a stable reason string for logging and replay tests."""

    fire: bool
    reason: str


def evaluate_trigger(
    inputs: TriggerInputs,
    config: TriggerConfig = TriggerConfig(),
) -> TriggerDecision:
    """Evaluate every gate in a deterministic order.

    The order is intentional: already-fired and no-looming are the cheapest and most
    important blocks; freshness is checked before distance/speed/TTC so stale data cannot
    produce a plausible-looking trigger.
    """

    if inputs.fired:
        return TriggerDecision(False, "already-fired")
    if not inputs.looming:
        return TriggerDecision(False, "no-looming")

    distance = inputs.distance
    if not distance.fresh:
        return TriggerDecision(False, "stale-distance")
    if distance.distance_m is None:
        return TriggerDecision(False, "no-distance")
    if not math.isfinite(distance.distance_m):
        return TriggerDecision(False, "invalid-distance")
    if not config.min_distance_m <= distance.distance_m <= config.max_distance_m:
        return TriggerDecision(False, "distance-out-of-range")
    if not math.isfinite(distance.closing_speed_mps):
        return TriggerDecision(False, "invalid-closing-speed")
    if distance.closing_speed_mps < config.min_closing_speed_mps:
        return TriggerDecision(False, "closing-speed-too-low")
    if distance.ttc_s is None or not math.isfinite(distance.ttc_s):
        return TriggerDecision(False, "invalid-ttc")
    if distance.ttc_s > config.max_ttc_s:
        return TriggerDecision(False, "ttc-too-high")

    return TriggerDecision(True, "all-gates-passed")
