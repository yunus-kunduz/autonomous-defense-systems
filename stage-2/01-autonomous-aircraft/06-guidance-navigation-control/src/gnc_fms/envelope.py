"""Flight-envelope protection independent of mission objectives."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from .models import NavSolution, clamp, wrap_angle


@dataclass(frozen=True)
class FlightEnvelope:
    """Configured flight-envelope limits for the P6 reference baseline."""

    min_altitude_m: float = 10.0
    max_altitude_m: float = 120.0
    min_speed_mps: float = 0.0
    max_speed_mps: float = 30.0
    max_climb_mps: float = 4.0
    max_descent_mps: float = 3.0
    max_bank_rad: float = math.radians(35.0)
    max_pitch_rad: float = math.radians(20.0)
    max_yaw_rate_rps: float = math.radians(35.0)
    max_normal_accel_g: float = 2.0
    transition_min_altitude_m: float = 30.0
    transition_min_speed_mps: float = 12.0
    transition_max_speed_mps: float = 30.0
    max_transition_altitude_loss_m: float = 5.0
    max_transition_duration_s: float = 25.0


@dataclass(frozen=True)
class EnvelopeStatus:
    """Result of limiting/rejecting a mission command."""

    active: bool
    valid: bool
    limited_altitude_m: float
    limited_speed_mps: float
    limited_heading_rad: float
    flags: tuple[str, ...] = field(default_factory=tuple)

    def as_dict(self) -> dict[str, object]:
        return {
            "active": bool(self.active),
            "valid": bool(self.valid),
            "limited_altitude_m": round(float(self.limited_altitude_m), 6),
            "limited_speed_mps": round(float(self.limited_speed_mps), 6),
            "limited_heading_rad": round(float(self.limited_heading_rad), 9),
            "flags": list(self.flags),
        }


class EnvelopeProtector:
    """Clamp commands and report current-state envelope violations."""

    def __init__(self, envelope: FlightEnvelope | None = None) -> None:
        self.envelope = envelope or FlightEnvelope()

    def limit(
        self,
        nav: NavSolution,
        desired_altitude_m: float,
        desired_speed_mps: float,
        desired_heading_rad: float,
        altitude_corridor: tuple[float, float] | None = None,
    ) -> EnvelopeStatus:
        flags: list[str] = []
        env = self.envelope
        low_altitude = env.min_altitude_m
        high_altitude = env.max_altitude_m
        if altitude_corridor is not None:
            low_altitude = max(0.0, float(altitude_corridor[0]))
            high_altitude = min(high_altitude, float(altitude_corridor[1]))
            if high_altitude <= low_altitude:
                flags.append("CORRIDOR_INVALID")
                high_altitude = low_altitude

        if not nav.valid or not math.isfinite(nav.position_uncertainty_m):
            flags.append("NAV_INVALID")
            return EnvelopeStatus(
                active=True,
                valid=False,
                limited_altitude_m=clamp(nav.altitude_m, low_altitude, high_altitude),
                limited_speed_mps=0.0,
                limited_heading_rad=nav.heading_rad,
                flags=tuple(flags),
            )

        limited_altitude = clamp(float(desired_altitude_m), low_altitude, high_altitude)
        if abs(limited_altitude - float(desired_altitude_m)) > 1e-9:
            flags.append("ALTITUDE_LIMITED")
        limited_speed = clamp(float(desired_speed_mps), env.min_speed_mps, env.max_speed_mps)
        if abs(limited_speed - float(desired_speed_mps)) > 1e-9:
            flags.append("SPEED_LIMITED")
        limited_heading = wrap_angle(float(desired_heading_rad))

        vertical_speed = float(nav.velocity_ned_mps[2])
        if vertical_speed < -env.max_climb_mps:
            flags.append("CLIMB_RATE_EXCEEDED")
        if vertical_speed > env.max_descent_mps:
            flags.append("DESCENT_RATE_EXCEEDED")
        if abs(nav.heading_rad) > math.pi + 1e-9:
            flags.append("HEADING_INVALID")
        if nav.altitude_m < low_altitude:
            flags.append("ALTITUDE_LOW")
        if nav.altitude_m > high_altitude:
            flags.append("ALTITUDE_HIGH")
        if nav.horizontal_speed_mps > env.max_speed_mps:
            flags.append("OVERSPEED")
        if nav.position_uncertainty_m > 20.0:
            flags.append("POSITION_UNCERTAINTY_HIGH")

        return EnvelopeStatus(
            active=bool(flags),
            valid=True,
            limited_altitude_m=limited_altitude,
            limited_speed_mps=limited_speed,
            limited_heading_rad=limited_heading,
            flags=tuple(flags),
        )

    def transition_corridor(
        self, altitude_m: float, airspeed_mps: float, eta: float
    ) -> tuple[bool, tuple[str, ...]]:
        """Check the configured transition corridor at a given wing-blend eta."""

        flags: list[str] = []
        env = self.envelope
        if altitude_m < env.transition_min_altitude_m:
            flags.append("TRANSITION_ALTITUDE_LOW")
        if eta > 0.60 and airspeed_mps < env.transition_min_speed_mps:
            flags.append("TRANSITION_AIRSPEED_LOW")
        if eta > 0.60 and airspeed_mps > env.transition_max_speed_mps:
            flags.append("TRANSITION_AIRSPEED_HIGH")
        return (not flags, tuple(flags))
