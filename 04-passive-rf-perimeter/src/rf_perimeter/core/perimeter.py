"""Non-kinetic perimeter zone assessment with uncertainty-aware alerting.

This module classifies confirmed, fresh tracks as ``CLEAR``, ``WARNING``, ``ALERT``, or
``UNKNOWN``. It only produces situational-awareness states; it has no effector, jamming,
or interception interface.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from .geometry import Point2D, distance_between, require_finite
from .tracker import TrackSnapshot, TrackState


class AlertLevel(str, Enum):
    """Perimeter assessment level."""

    UNKNOWN = "unknown"
    CLEAR = "clear"
    WARNING = "warning"
    ALERT = "alert"


_LEVEL_ORDER = {
    AlertLevel.UNKNOWN: 0,
    AlertLevel.CLEAR: 0,
    AlertLevel.WARNING: 1,
    AlertLevel.ALERT: 2,
}


def higher_alert(first: AlertLevel, second: AlertLevel) -> AlertLevel:
    """Return the more severe of two alert levels."""

    return first if _LEVEL_ORDER[first] >= _LEVEL_ORDER[second] else second


@dataclass(frozen=True)
class PerimeterConfig:
    """Protected circular zones and uncertainty limits."""

    center: Point2D = Point2D(0.0, 0.0)
    alert_radius_m: float = 10.0
    warning_radius_m: float = 20.0
    uncertainty_margin_sigmas: float = 2.0
    max_position_sigma_m: float = 3.0
    clear_hysteresis_m: float = 1.5

    def __post_init__(self) -> None:
        alert = require_finite(self.alert_radius_m, "alert_radius_m")
        warning = require_finite(self.warning_radius_m, "warning_radius_m")
        sigmas = require_finite(self.uncertainty_margin_sigmas, "uncertainty_margin_sigmas")
        max_sigma = require_finite(self.max_position_sigma_m, "max_position_sigma_m")
        hysteresis = require_finite(self.clear_hysteresis_m, "clear_hysteresis_m")
        if alert <= 0.0 or warning <= 0.0:
            raise ValueError("zone radii must be positive")
        if alert >= warning:
            raise ValueError("alert_radius_m must be smaller than warning_radius_m")
        if sigmas < 0.0:
            raise ValueError("uncertainty_margin_sigmas must be non-negative")
        if max_sigma <= 0.0:
            raise ValueError("max_position_sigma_m must be positive")
        if hysteresis < 0.0:
            raise ValueError("clear_hysteresis_m must be non-negative")
        object.__setattr__(self, "alert_radius_m", alert)
        object.__setattr__(self, "warning_radius_m", warning)
        object.__setattr__(self, "uncertainty_margin_sigmas", sigmas)
        object.__setattr__(self, "max_position_sigma_m", max_sigma)
        object.__setattr__(self, "clear_hysteresis_m", hysteresis)


@dataclass(frozen=True)
class ZoneAssessment:
    """One track's zone classification with diagnostics."""

    track_id: str
    level: AlertLevel
    reason: str
    distance_m: float | None
    uncertainty_margin_m: float | None


def evaluate_perimeter(
    track: TrackSnapshot,
    config: PerimeterConfig | None = None,
    *,
    previous_level: AlertLevel = AlertLevel.UNKNOWN,
) -> ZoneAssessment:
    """Evaluate a track without ever alerting on stale, tentative, or uncertain data.

    ``previous_level`` applies clear-side hysteresis so a noisy boundary track does not
    chatter between adjacent states. Escalation is never delayed by hysteresis.
    """

    cfg = config if config is not None else PerimeterConfig()
    distance = distance_between(cfg.center, track.position)
    margin = cfg.uncertainty_margin_sigmas * track.covariance.max_std_m

    if track.state in {TrackState.TENTATIVE, TrackState.LOST} or not track.confirmed_once:
        return ZoneAssessment(
            track.track_id, AlertLevel.UNKNOWN, "track-not-confirmed", distance, margin
        )
    if track.state is not TrackState.CONFIRMED or track.misses != 0:
        return ZoneAssessment(
            track.track_id, AlertLevel.UNKNOWN, "track-coasting", distance, margin
        )
    if track.covariance.max_std_m > cfg.max_position_sigma_m:
        return ZoneAssessment(
            track.track_id, AlertLevel.UNKNOWN, "uncertainty-too-large", distance, margin
        )

    alert_limit = cfg.alert_radius_m + (
        cfg.clear_hysteresis_m if previous_level is AlertLevel.ALERT else 0.0
    )
    if distance + margin <= alert_limit:
        return ZoneAssessment(
            track.track_id, AlertLevel.ALERT, "inside-alert-zone", distance, margin
        )
    warning_limit = cfg.warning_radius_m + (
        cfg.clear_hysteresis_m if previous_level in {AlertLevel.WARNING, AlertLevel.ALERT} else 0.0
    )
    if max(0.0, distance - margin) <= warning_limit:
        return ZoneAssessment(
            track.track_id, AlertLevel.WARNING, "inside-warning-zone", distance, margin
        )
    return ZoneAssessment(
        track.track_id, AlertLevel.CLEAR, "outside-warning-zone", distance, margin
    )
