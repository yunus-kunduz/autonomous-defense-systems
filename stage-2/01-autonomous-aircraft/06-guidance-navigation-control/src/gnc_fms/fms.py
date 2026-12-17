"""Flight management integration of guidance, envelope, energy, DAA, transition, landing."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

import numpy as np

from .envelope import EnvelopeProtector, EnvelopeStatus, FlightEnvelope
from .guidance import GuidanceCommand, GuidanceConfig, RouteGuidance
from .landing import LandingCommand, LandingConfig, LandingManager
from .models import (
    LandingSiteStatus,
    NavSolution,
    TrafficIntruder,
    Vec3,
    Waypoint,
    bearing_ned,
    clamp,
    wrap_angle,
    zeros3,
)
from .safety import (
    DAAConfig,
    DAAManager,
    DAAStatus,
    EnergyConfig,
    EnergyManager,
    EnergyStatus,
    GeofenceConfig,
    GeofenceMonitor,
    GeofenceStatus,
    SituationalPicture,
)
from .transition import TransitionManager, TransitionStatus


@dataclass(frozen=True)
class FmsConfig:
    """Flight-management configuration and safety-priority inputs."""

    envelope: FlightEnvelope = field(default_factory=FlightEnvelope)
    guidance: GuidanceConfig = field(default_factory=GuidanceConfig)
    energy: EnergyConfig = field(default_factory=EnergyConfig)
    geofence: GeofenceConfig | None = None
    daa: DAAConfig = field(default_factory=DAAConfig)
    home_ned_m: tuple[float, float] = (0.0, 0.0)
    alternate_ned_m: tuple[float, float] | None = None
    landing: LandingConfig | None = None
    cruise_altitude_m: float = 60.0
    cruise_speed_mps: float = 22.0


@dataclass(frozen=True)
class FmsInputs:
    """Per-cycle flight-management inputs; all external status is read-only."""

    nav: NavSolution
    time_s: float
    energy_remaining_wh: float
    eta: float = 0.0
    intruders: tuple[TrafficIntruder, ...] = ()
    health_ok: bool = True
    health_flags: tuple[str, ...] = ()
    landing_site: LandingSiteStatus | None = None
    landing_mode: bool = False
    wind_ned_mps: Vec3 = field(default_factory=zeros3)
    wind_speed_mps: float = 0.0
    gust_mps: float = 0.0
    weather_ok: bool = True
    terrain_clearance_m: float = 100.0
    divert_available: bool | None = None
    thrust_available_fraction: float = 1.0
    situational_latency_s: float = 0.05
    situational_rate_hz: float = 10.0


@dataclass(frozen=True)
class FmsCommand:
    """Consolidated command with safety priority and traceable sub-status."""

    valid: bool
    action: str
    priority: str
    desired_altitude_m: float
    desired_speed_mps: float
    desired_heading_rad: float
    replan_required: bool
    guidance: GuidanceCommand
    envelope: EnvelopeStatus
    energy: EnergyStatus
    geofence: GeofenceStatus | None
    daa: DAAStatus
    transition: TransitionStatus
    landing: LandingCommand | None
    flags: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, object]:
        return {
            "valid": bool(self.valid),
            "action": self.action,
            "priority": self.priority,
            "desired_altitude_m": round(float(self.desired_altitude_m), 6),
            "desired_speed_mps": round(float(self.desired_speed_mps), 6),
            "desired_heading_rad": round(float(self.desired_heading_rad), 9),
            "replan_required": bool(self.replan_required),
            "guidance": self.guidance.as_dict(),
            "envelope": self.envelope.as_dict(),
            "energy": self.energy.as_dict(),
            "geofence": None if self.geofence is None else self.geofence.as_dict(),
            "daa": self.daa.as_dict(),
            "transition": self.transition.as_dict(),
            "landing": None if self.landing is None else self.landing.as_dict(),
            "flags": list(self.flags),
        }


class FlightManager:
    """Safety-prioritised flight manager for the P6 reference simulation."""

    def __init__(self, config: FmsConfig, waypoints: Sequence[Waypoint] = ()) -> None:
        self.config = config
        self.guidance = RouteGuidance(waypoints, config.guidance) if waypoints else None
        self.envelope = EnvelopeProtector(config.envelope)
        self.energy = EnergyManager(config.energy)
        self.geofence = GeofenceMonitor(config.geofence) if config.geofence is not None else None
        self.daa = DAAManager(config.daa)
        self.transition = TransitionManager(config.envelope)
        self.landing = LandingManager(config.landing) if config.landing is not None else None

    def request_transition(self, mode: str) -> None:
        self.transition.request(mode)

    def _hold_guidance(self, nav: NavSolution) -> GuidanceCommand:
        return GuidanceCommand(
            valid=nav.valid,
            active_waypoint_id="HOLD",
            active_leg_index=0,
            desired_heading_rad=nav.heading_rad,
            desired_altitude_m=self.config.cruise_altitude_m,
            desired_speed_mps=0.0,
            cross_track_error_m=0.0,
            heading_error_rad=0.0,
            along_track_m=0.0,
            distance_to_waypoint_m=0.0,
            eta_deviation_s=None,
            required_speed_mps=None,
            waypoint_reached=False,
            mission_complete=False,
            replan_required=False,
            flags=("HOLD_REFERENCE",),
        )

    def update(self, inputs: FmsInputs) -> FmsCommand:
        nav = inputs.nav
        guidance = (
            self.guidance.update(nav, inputs.time_s)
            if self.guidance is not None
            else self._hold_guidance(nav)
        )
        energy = self.energy.update(
            inputs.energy_remaining_wh,
            nav.position_ned_m,
            np.array(
                [
                    self.config.home_ned_m[0],
                    self.config.home_ned_m[1],
                    -self.config.cruise_altitude_m,
                ],
                dtype=np.float64,
            ),
            inputs.wind_ned_mps,
            nav.altitude_m,
            None
            if self.config.alternate_ned_m is None
            else np.array(
                [
                    self.config.alternate_ned_m[0],
                    self.config.alternate_ned_m[1],
                    -self.config.cruise_altitude_m,
                ],
                dtype=np.float64,
            ),
        )
        geofence = self.geofence.update(nav) if self.geofence is not None else None
        picture = SituationalPicture(
            ownship=nav,
            intruders=inputs.intruders,
            terrain_clearance_m=inputs.terrain_clearance_m,
            weather_ok=inputs.weather_ok,
            geofence_status="INSIDE" if geofence is None else geofence.status,
            timestamp_s=inputs.time_s,
            latency_s=inputs.situational_latency_s,
            update_rate_hz=inputs.situational_rate_hz,
        )
        daa = self.daa.update(picture)
        transition = self.transition.update(
            nav,
            inputs.time_s,
            inputs.eta,
            health_ok=inputs.health_ok,
            thrust_available_fraction=inputs.thrust_available_fraction,
        )
        landing = (
            self.landing.update(
                nav,
                inputs.landing_site,
                inputs.time_s,
                inputs.wind_speed_mps,
                inputs.gust_mps,
                inputs.divert_available,
            )
            if self.landing is not None and inputs.landing_mode and inputs.landing_site is not None
            else None
        )

        desired_altitude = guidance.desired_altitude_m
        desired_speed = guidance.desired_speed_mps
        desired_heading = guidance.desired_heading_rad
        action = "TRACK_ROUTE"
        priority = "MISSION"
        flags: list[str] = list(guidance.flags)
        replan = guidance.replan_required

        if landing is not None:
            desired_altitude = landing.desired_altitude_m
            desired_speed = landing.desired_speed_mps
            desired_heading = landing.desired_heading_rad
            action = {
                "CONTINUE": "LAND_APPROACH",
                "LAND": "LAND",
                "GO_AROUND": "GO_AROUND",
                "DIVERT": "DIVERT",
            }.get(landing.decision, "LAND_APPROACH")
            priority = (
                "SAFETY" if landing.decision in {"GO_AROUND", "DIVERT", "LAND"} else "MISSION"
            )
            flags.extend(landing.flags)

        if transition.abort:
            action = "TRANSITION_ABORT"
            priority = "SAFETY"
            desired_altitude = nav.altitude_m
            desired_speed = 0.0
            desired_heading = nav.heading_rad
            flags.extend(transition.flags)
        elif transition.safe_recovery:
            action = "SAFE_WING_RECOVERY"
            priority = "SAFETY"
            desired_altitude = max(nav.altitude_m, self.config.cruise_altitude_m)
            desired_speed = self.config.cruise_speed_mps
            desired_heading = nav.heading_rad
            flags.extend(transition.flags)

        if energy.action in {"RTB", "DIVERT"}:
            action = "RTB" if energy.action == "RTB" else "DIVERT"
            priority = "SAFETY"
            target = (
                self.config.alternate_ned_m if energy.action == "DIVERT" else self.config.home_ned_m
            )
            if target is not None:
                target_vec = np.array(
                    [target[0], target[1], -self.config.cruise_altitude_m], dtype=np.float64
                )
                desired_heading = bearing_ned(nav.position_ned_m, target_vec)
            desired_altitude = self.config.cruise_altitude_m
            desired_speed = self.config.cruise_speed_mps
            flags.extend(energy.flags)

        if daa.alert in {"WARNING", "CORRECTIVE"} and daa.action == "AVOID":
            action = "DAA_AVOID"
            priority = "SAFETY"
            desired_heading = daa.recommended_heading_rad
            desired_altitude = daa.recommended_altitude_m
            desired_speed = max(nav.horizontal_speed_mps, 8.0)
            flags.extend(daa.flags)

        if geofence is not None and geofence.status in {"WARNING", "BREACH"}:
            action = "CONTAINMENT" if geofence.status == "WARNING" else "RTB"
            priority = "SAFETY"
            desired_heading = geofence.containment_heading_rad
            low = self.config.envelope.min_altitude_m
            high = self.config.envelope.max_altitude_m
            if self.config.geofence is not None:
                low = max(low, self.config.geofence.min_altitude_m)
                high = min(high, self.config.geofence.max_altitude_m)
            desired_altitude = clamp(nav.altitude_m, low, high)
            desired_speed = 10.0 if geofence.status == "BREACH" else 15.0
            flags.extend(geofence.flags)

        if not inputs.health_ok:
            action = "HOLD"
            priority = "SAFETY"
            desired_altitude = nav.altitude_m
            desired_speed = 0.0
            desired_heading = nav.heading_rad
            flags.append("HEALTH_NOT_OK")
            flags.extend(inputs.health_flags)
        if not nav.valid:
            action = "HOLD"
            priority = "SAFETY"
            desired_altitude = nav.altitude_m
            desired_speed = 0.0
            desired_heading = nav.heading_rad
            flags.append("NAV_INVALID")

        if inputs.landing_mode:
            envelope_corridor: tuple[float, float] | None = (
                0.0,
                self.config.envelope.max_altitude_m,
            )
        elif self.config.geofence is not None:
            envelope_corridor = (
                self.config.geofence.min_altitude_m,
                self.config.geofence.max_altitude_m,
            )
        else:
            envelope_corridor = None
        envelope = self.envelope.limit(
            nav,
            desired_altitude,
            desired_speed,
            desired_heading,
            envelope_corridor,
        )
        if envelope.active:
            flags.extend(envelope.flags)
        if not envelope.valid:
            action = "HOLD"
            priority = "SAFETY"
        flags = list(dict.fromkeys(flags))
        return FmsCommand(
            valid=envelope.valid and nav.valid and inputs.health_ok,
            action=action,
            priority=priority,
            desired_altitude_m=envelope.limited_altitude_m,
            desired_speed_mps=envelope.limited_speed_mps,
            desired_heading_rad=wrap_angle(envelope.limited_heading_rad),
            replan_required=bool(replan or flags),
            guidance=guidance,
            envelope=envelope,
            energy=energy,
            geofence=geofence,
            daa=daa,
            transition=transition,
            landing=landing,
            flags=tuple(flags),
        )
