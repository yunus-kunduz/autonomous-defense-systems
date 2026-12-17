"""Read-only adapters from P4 health/drop-zone and P5 navigation outputs."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from estimation_fusion import ScenarioResult
from numpy.typing import NDArray
from sensor_health import DropZoneCueResult, HealthReport, PayloadStatus

from .models import LandingSiteStatus, NavSolution


@dataclass(frozen=True)
class HealthGate:
    """Health view consumed by P6; status only, no command authority."""

    overall: str
    ok: bool
    critical: bool
    flags: tuple[str, ...]


@dataclass(frozen=True)
class PayloadMonitorView:
    """Civil payload monitor view; explicitly monitor-only and never a release command."""

    valid: bool
    health: str
    inhibit_flags: tuple[str, ...]
    monitor_only: bool = True


def nav_from_p5(result: ScenarioResult, index: int) -> NavSolution:
    """Convert one P5 filter sample to a P6 read-only navigation solution."""

    if index < 0 or index >= len(result.time_s):
        raise IndexError("P5 sample index out of range")
    estimate = np.asarray(result.estimates[index], dtype=np.float64)
    if estimate.shape != (8,):
        raise ValueError("P5 estimate must have 8 states")
    mode = result.modes[index]
    mode_value = mode.value if hasattr(mode, "value") else str(mode)
    valid = mode_value != "INVALID" and bool(np.all(np.isfinite(estimate)))
    return NavSolution(
        position_ned_m=np.array(estimate[0:3], dtype=np.float64),
        velocity_ned_mps=np.array(estimate[3:6], dtype=np.float64),
        heading_rad=float(estimate[6]),
        mode=mode_value,
        position_uncertainty_m=float(result.position_uncertainty_m[index]),
        confidence=float(result.confidence_index[index]),
        gnss_age_s=0.0 if mode_value == "NOMINAL" else 2.0,
        valid=valid,
        timestamp_s=float(result.time_s[index]),
    )


def nav_from_truth(
    position_ned_m: NDArray[np.float64],
    velocity_ned_mps: NDArray[np.float64],
    heading_rad: float,
    timestamp_s: float,
    *,
    valid: bool = True,
    position_uncertainty_m: float = 0.10,
    confidence: float = 0.99,
    mode: str = "TRUTH",
) -> NavSolution:
    """Create a navigation solution from the reference truth for closed-loop tests."""

    return NavSolution(
        position_ned_m=np.asarray(position_ned_m, dtype=np.float64),
        velocity_ned_mps=np.asarray(velocity_ned_mps, dtype=np.float64),
        heading_rad=float(heading_rad),
        mode=mode,
        position_uncertainty_m=float(position_uncertainty_m),
        confidence=float(confidence),
        gnss_age_s=0.0,
        valid=valid,
        timestamp_s=float(timestamp_s),
    )


def health_gate(report: HealthReport) -> HealthGate:
    """Read P4 health status; no release/authority command is produced."""

    flags = list(report.active_faults)
    flags.extend(report.invalid_sensors)
    flags.extend(report.degraded_modes)
    return HealthGate(
        overall=report.overall,
        ok=not report.critical,
        critical=report.critical,
        flags=tuple(dict.fromkeys(flags)),
    )


def landing_site_from_p4(
    cue: DropZoneCueResult,
    wind_speed_mps: float,
    gust_mps: float,
    *,
    max_wind_mps: float = 8.0,
    max_gust_mps: float = 4.0,
    obstacle_clear: bool = True,
) -> LandingSiteStatus:
    """Map P4 friendly-zone cues to landing-pad status with independent wind checks."""

    wind_ok = wind_speed_mps <= max_wind_mps
    gust_ok = gust_mps <= max_gust_mps
    reasons = list(cue.reasons)
    if not wind_ok:
        reasons.append("wind_limit_exceeded")
    if not gust_ok:
        reasons.append("gust_limit_exceeded")
    if not obstacle_clear:
        reasons.append("obstacle_not_clear")
    return LandingSiteStatus(
        site_id=cue.site_id,
        friendly=cue.friendly,
        rtk_ok=cue.rtk_ok,
        marker_ok=cue.marker_ok,
        occupancy_clear=cue.occupancy_clear,
        obstacle_clear=obstacle_clear,
        wind_ok=wind_ok,
        gust_ok=gust_ok,
        operator_confirmed=cue.operator_confirmed,
        confidence=float(cue.friendly_confidence),
        rtk_distance_m=cue.rtk_distance_m,
        marker_quality=cue.marker_quality,
        reasons=tuple(dict.fromkeys(reasons)),
    )


def payload_monitor_view(payload: PayloadStatus) -> PayloadMonitorView:
    """Expose P4 payload status as monitor-only; no release command path exists."""

    return PayloadMonitorView(
        valid=payload.valid,
        health=payload.health,
        inhibit_flags=payload.release_inhibit_flags,
        monitor_only=True,
    )
