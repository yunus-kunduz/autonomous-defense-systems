"""Pure IBVS guidance law and command limits."""

from __future__ import annotations

import math
from dataclasses import dataclass

from .geometry import Projection


def clamp(value: float, minimum: float, maximum: float) -> float:
    """Clamp ``value`` to the inclusive range ``[minimum, maximum]``."""

    if minimum > maximum:
        raise ValueError("minimum must not exceed maximum")
    return max(minimum, min(maximum, value))


@dataclass(frozen=True)
class GuidanceConfig:
    """Guidance limits in SI units and degrees per second."""

    forward_speed_mps: float = 14.0
    min_descent_mps: float = 1.5
    max_descent_mps: float = 10.0
    base_descent_mps: float = 4.0
    vertical_gain_mps_per_px: float = 0.02
    yaw_gain_deg_s_per_px: float = 0.12
    max_yaw_rate_deg_s: float = 60.0
    scan_forward_speed_mps: float = 1.0
    scan_yaw_rate_deg_s: float = 18.0
    terminal_altitude_m: float = 3.0
    terminal_distance_m: float = 4.0


@dataclass(frozen=True)
class VelocityCommand:
    """Body-frame velocity and yaw-rate command built from image errors."""

    vx_mps: float
    vy_mps: float
    vz_mps: float
    yaw_rate_deg_s: float


def tracking_command(
    projection: Projection,
    config: GuidanceConfig = GuidanceConfig(),
) -> VelocityCommand:
    """Compute the tracking command for a visible target.

    Positive vertical image error means the target is below the aim point, so the UAV
    descends faster. Positive horizontal error means the target is right of center, so the
    commanded yaw rate is positive (clockwise).
    """

    if not all(
        math.isfinite(value) for value in (projection.u, projection.v, projection.distance_m)
    ):
        # A malformed detection must never become an aggressive command.
        return scan_command(config)

    error_u, error_v = projection.errors()
    yaw_rate = clamp(
        config.yaw_gain_deg_s_per_px * error_u,
        -config.max_yaw_rate_deg_s,
        config.max_yaw_rate_deg_s,
    )
    descent = clamp(
        config.base_descent_mps + config.vertical_gain_mps_per_px * error_v,
        config.min_descent_mps,
        config.max_descent_mps,
    )
    return VelocityCommand(
        vx_mps=config.forward_speed_mps,
        vy_mps=0.0,
        vz_mps=descent,
        yaw_rate_deg_s=yaw_rate,
    )


def scan_command(config: GuidanceConfig = GuidanceConfig()) -> VelocityCommand:
    """Return the slow search command used when no target is visible."""

    return VelocityCommand(
        vx_mps=config.scan_forward_speed_mps,
        vy_mps=0.0,
        vz_mps=0.0,
        yaw_rate_deg_s=config.scan_yaw_rate_deg_s,
    )


def is_terminal(
    altitude_m: float,
    distance_m: float,
    config: GuidanceConfig = GuidanceConfig(),
) -> bool:
    """Return true when either terminal-guidance threshold has been reached."""

    return altitude_m <= config.terminal_altitude_m or distance_m <= config.terminal_distance_m
