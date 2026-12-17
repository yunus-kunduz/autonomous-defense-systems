"""Deterministic P6 closed-loop scenarios, metrics, and evidence-friendly results."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

import numpy as np
from hybrid_vtol.aero import rotation_body_to_ned
from hybrid_vtol.environment import WindEnvironment
from hybrid_vtol.model import AircraftState, ControlInputs
from hybrid_vtol.params import VehicleParams
from hybrid_vtol.simulation import rk4_step
from numpy.typing import NDArray

from .adapters import nav_from_truth
from .control import HoverController, WingController, blend_thrust
from .envelope import FlightEnvelope
from .fms import FlightManager, FmsConfig, FmsInputs
from .guidance import GuidanceConfig
from .landing import LandingConfig
from .models import (
    LandingSiteStatus,
    NavSolution,
    TrafficIntruder,
    Vec3,
    Waypoint,
    bearing_ned,
    clamp,
    horizontal_distance,
    wrap_angle,
    zeros3,
)
from .safety import DAAConfig, EnergyConfig, GeofenceConfig

ScenarioKind = Literal["route", "transition", "landing"]


@dataclass(frozen=True)
class IntruderScript:
    """Time-windowed deterministic traffic track."""

    track_id: str
    start_position_ned_m: tuple[float, float, float]
    velocity_ned_mps: tuple[float, float, float]
    start_s: float
    end_s: float
    radius_m: float = 5.0

    def __post_init__(self) -> None:
        if self.start_s < 0.0 or self.end_s <= self.start_s:
            raise ValueError("Intruder time window must satisfy 0 <= start_s < end_s")

    def position_at(self, time_s: float) -> Vec3:
        elapsed = max(time_s - self.start_s, 0.0)
        return np.array(
            [
                self.start_position_ned_m[0] + self.velocity_ned_mps[0] * elapsed,
                self.start_position_ned_m[1] + self.velocity_ned_mps[1] * elapsed,
                self.start_position_ned_m[2] + self.velocity_ned_mps[2] * elapsed,
            ],
            dtype=np.float64,
        )


@dataclass(frozen=True)
class ScenarioDefinition:
    """One deterministic closed-loop P6 scenario."""

    name: str
    description: str
    kind: ScenarioKind
    duration_s: float = 120.0
    dt_s: float = 0.02
    seed: int = 20261217
    initial_position_ned_m: tuple[float, float, float] = (0.0, 0.0, -60.0)
    route: tuple[Waypoint, ...] = ()
    wind_ned_mps: tuple[float, float, float] = (0.0, 0.0, 0.0)
    gust_mps: float = 0.0
    gust_frequency_hz: float = 0.2
    geofence: GeofenceConfig | None = None
    energy_initial_wh: float = 1600.0
    energy_capacity_wh: float = 1600.0
    specific_range_m_per_wh: float = 12.0
    landing_site: LandingSiteStatus | None = None
    landing_config: LandingConfig | None = None
    intruders: tuple[IntruderScript, ...] = ()
    transition_start_s: float = 5.0
    transition_hover_s: float = 40.0
    health_fail_time_s: float | None = None
    nav_fail_time_s: float | None = None
    alternate_ned_m: tuple[float, float] | None = None
    divert_available: bool = False
    cruise_altitude_m: float = 60.0
    cruise_speed_mps: float = 22.0
    terrain_clearance_m: float = 100.0
    expected_abort: bool = False
    expected_go_around: bool = False
    expected_divert: bool = False
    expected_touchdown: bool = False

    def __post_init__(self) -> None:
        if self.duration_s <= 0.0 or self.dt_s <= 0.0:
            raise ValueError("duration_s and dt_s must be positive")
        if self.kind == "route" and not self.route:
            raise ValueError("Route scenarios require at least one waypoint")
        if self.kind == "landing" and self.landing_config is None:
            raise ValueError("Landing scenarios require a landing config")


@dataclass(frozen=True)
class ScenarioResult:
    """Time histories, event log, and scalar metrics for one P6 scenario."""

    definition: ScenarioDefinition
    time_s: NDArray[np.float64]
    position_ned_m: NDArray[np.float64]
    velocity_ned_mps: NDArray[np.float64]
    euler_rad: NDArray[np.float64]
    eta: NDArray[np.float64]
    thrust_forward_n: NDArray[np.float64]
    thrust_vtol_n: NDArray[np.float64]
    surface_deflections_rad: NDArray[np.float64]
    virtual_moment_nm: NDArray[np.float64]
    desired_altitude_m: NDArray[np.float64]
    desired_speed_mps: NDArray[np.float64]
    desired_heading_rad: NDArray[np.float64]
    cross_track_error_m: NDArray[np.float64]
    envelope_active: NDArray[np.bool_]
    geofence_status: tuple[str, ...]
    daa_alert: tuple[str, ...]
    energy_status: tuple[str, ...]
    landing_decision: tuple[str, ...]
    transition_state: tuple[str, ...]
    events: tuple[dict[str, object], ...]
    metrics: dict[str, object]

    @property
    def altitude_m(self) -> NDArray[np.float64]:
        return -self.position_ned_m[:, 2]

    @property
    def horizontal_speed_mps(self) -> NDArray[np.float64]:
        return np.hypot(self.velocity_ned_mps[:, 0], self.velocity_ned_mps[:, 1])

    def as_summary_dict(self) -> dict[str, object]:
        return {
            "scenario": self.definition.name,
            "description": self.definition.description,
            "kind": self.definition.kind,
            "seed": self.definition.seed,
            "duration_s": self.definition.duration_s,
            "dt_s": self.definition.dt_s,
            "steps": int(self.time_s.size),
            "metrics": self.metrics,
            "event_count": len(self.events),
        }


def _event(events: list[dict[str, object]], time_s: float, kind: str, detail: str) -> None:
    events.append({"time_s": round(float(time_s), 6), "kind": kind, "detail": detail})


def _active_intruders(definition: ScenarioDefinition, time_s: float) -> tuple[TrafficIntruder, ...]:
    active: list[TrafficIntruder] = []
    for script in definition.intruders:
        if script.start_s <= time_s <= script.end_s:
            active.append(
                TrafficIntruder(
                    track_id=script.track_id,
                    position_ned_m=script.position_at(time_s),
                    velocity_ned_mps=np.array(script.velocity_ned_mps, dtype=np.float64),
                    radius_m=script.radius_m,
                )
            )
    return tuple(active)


def _make_fms(definition: ScenarioDefinition) -> FlightManager:
    geofence = definition.geofence
    landing = definition.landing_config
    config = FmsConfig(
        envelope=FlightEnvelope(),
        guidance=GuidanceConfig(),
        energy=EnergyConfig(
            battery_capacity_wh=definition.energy_capacity_wh,
            specific_range_m_per_wh=definition.specific_range_m_per_wh,
        ),
        geofence=geofence,
        daa=DAAConfig(),
        home_ned_m=(0.0, 0.0),
        alternate_ned_m=definition.alternate_ned_m,
        landing=landing,
        cruise_altitude_m=definition.cruise_altitude_m,
        cruise_speed_mps=definition.cruise_speed_mps,
    )
    return FlightManager(config, definition.route)


def _landing_target(
    definition: ScenarioDefinition,
    nav: NavSolution,
    decision: str,
    precision_lock: bool,
    horizontal_distance_m: float,
    descent_start_s: float | None,
    descent_start_altitude_m: float | None,
    time_s: float,
) -> tuple[Vec3, float | None, float | None]:
    assert definition.landing_config is not None
    cfg = definition.landing_config
    pad = np.array([cfg.pad_ned_m[0], cfg.pad_ned_m[1], -cfg.pad_altitude_m], dtype=np.float64)
    if decision in {"GO_AROUND", "DIVERT"}:
        target_altitude = max(nav.altitude_m, 50.0)
        if decision == "DIVERT" and definition.alternate_ned_m is not None:
            target_n = definition.alternate_ned_m[0]
            target_e = definition.alternate_ned_m[1]
        else:
            target_n = float(nav.position_ned_m[0])
            target_e = float(nav.position_ned_m[1])
        return (
            np.array([target_n, target_e, -target_altitude], dtype=np.float64),
            descent_start_s,
            descent_start_altitude_m,
        )
    if precision_lock and horizontal_distance_m < 4.0:
        if descent_start_s is None:
            descent_start_s = time_s
            descent_start_altitude_m = nav.altitude_m
        assert descent_start_altitude_m is not None
        target_altitude = max(0.4, descent_start_altitude_m - 1.2 * (time_s - descent_start_s))
    else:
        target_altitude = nav.altitude_m
    return (
        np.array([pad[0], pad[1], -target_altitude], dtype=np.float64),
        descent_start_s,
        descent_start_altitude_m,
    )


def run_scenario(definition: ScenarioDefinition) -> ScenarioResult:
    """Execute one deterministic closed-loop P6 scenario on the P3 plant."""

    params = VehicleParams()
    wind = WindEnvironment(
        base_wind_ned_mps=definition.wind_ned_mps,
        gust_amplitude_mps=definition.gust_mps,
        gust_frequency_hz=definition.gust_frequency_hz,
    )
    state = AircraftState(
        position_ned_m=np.array(definition.initial_position_ned_m, dtype=np.float64),
        velocity_body_mps=zeros3(),
        euler_rad=zeros3(),
        omega_body_rps=zeros3(),
        mass_kg=params.total_mass_kg,
    )
    wing_controller = WingController()
    hover_controller = HoverController()
    fms = _make_fms(definition)
    previous_controls = ControlInputs(
        thrust_forward_n=0.0,
        thrust_vtol_n=state.mass_kg * params.gravity_mps2,
        moment_body_nm=zeros3(),
        surface_deflections_rad=zeros3(),
        eta=0.0,
    )
    eta = 0.0
    energy_wh = definition.energy_initial_wh
    min_energy_wh = energy_wh
    previous_position = np.array(state.position_ned_m, dtype=np.float64)
    descent_start_s: float | None = None
    descent_start_altitude_m: float | None = None
    transition_wing_requested = False
    transition_hover_requested = False
    events: list[dict[str, object]] = []
    last_action = ""
    last_geofence = ""
    last_daa = ""
    last_energy = ""
    last_transition = ""
    last_landing = ""
    last_envelope = False
    min_daa_separation_m = math.inf
    steps = round(definition.duration_s / definition.dt_s)
    times = np.arange(steps + 1, dtype=np.float64) * definition.dt_s
    arrays: dict[str, list[object]] = {
        "position": [],
        "velocity": [],
        "euler": [],
        "eta": [],
        "thrust_forward": [],
        "thrust_vtol": [],
        "surfaces": [],
        "virtual_moment": [],
        "desired_altitude": [],
        "desired_speed": [],
        "desired_heading": [],
        "cross_track": [],
        "envelope_active": [],
        "geofence": [],
        "daa": [],
        "energy": [],
        "landing": [],
        "transition": [],
        "nav_invalid": [],
        "precision_lock": [],
    }

    for index in range(steps + 1):
        time_s = float(times[index])
        if (
            definition.kind in {"route", "transition"}
            and not transition_wing_requested
            and time_s >= definition.transition_start_s
        ):
            fms.request_transition("WING")
            transition_wing_requested = True
            _event(events, time_s, "TRANSITION_REQUEST", "WING")
        if (
            definition.kind == "transition"
            and not transition_hover_requested
            and time_s >= definition.transition_hover_s
        ):
            fms.request_transition("HOVER")
            transition_hover_requested = True
            _event(events, time_s, "TRANSITION_REQUEST", "HOVER")

        nav_valid = definition.nav_fail_time_s is None or time_s < definition.nav_fail_time_s
        health_ok = definition.health_fail_time_s is None or time_s < definition.health_fail_time_s
        rotation = rotation_body_to_ned(state.euler_rad)
        velocity_ned = rotation @ state.velocity_body_mps
        nav = nav_from_truth(
            state.position_ned_m,
            velocity_ned,
            float(state.euler_rad[2]),
            time_s,
            valid=nav_valid,
            position_uncertainty_m=0.10 if nav_valid else 50.0,
            confidence=0.99 if nav_valid else 0.0,
            mode="NOMINAL" if nav_valid else "INVALID",
        )
        intruders = _active_intruders(definition, time_s)
        inputs = FmsInputs(
            nav=nav,
            time_s=time_s,
            energy_remaining_wh=energy_wh,
            eta=eta,
            intruders=intruders,
            health_ok=health_ok,
            health_flags=("HEALTH_FAULT_INJECTED",) if not health_ok else (),
            landing_site=definition.landing_site,
            landing_mode=definition.kind == "landing",
            wind_ned_mps=wind.wind_ned(time_s),
            wind_speed_mps=wind.wind_speed_mps(time_s),
            gust_mps=definition.gust_mps,
            weather_ok=True,
            terrain_clearance_m=definition.terrain_clearance_m,
            divert_available=definition.divert_available,
            situational_latency_s=0.05,
            situational_rate_hz=10.0,
        )
        command = fms.update(inputs)
        target_eta = command.transition.target_eta
        eta = eta + clamp(target_eta - eta, -definition.dt_s / 15.0, definition.dt_s / 15.0)
        eta = clamp(eta, 0.0, 1.0)

        if definition.kind == "landing":
            landing = command.landing
            assert landing is not None
            assert definition.landing_config is not None
            target, descent_start_s, descent_start_altitude_m = _landing_target(
                definition,
                nav,
                landing.decision,
                landing.precision_lock,
                landing.horizontal_distance_m,
                descent_start_s,
                descent_start_altitude_m,
                time_s,
            )
            heading_cmd = (
                bearing_ned(nav.position_ned_m, target)
                if landing.decision == "DIVERT"
                else definition.landing_config.approach_course_rad
            )
            controls_desired = hover_controller.compute(
                state, params, wind.wind_ned(time_s), target, heading_cmd
            )
            desired_altitude = float(-target[2])
            desired_speed = 0.0
            desired_heading = heading_cmd
            cross_track = 0.0
        else:
            desired_altitude = command.desired_altitude_m
            desired_speed = command.desired_speed_mps
            desired_heading = command.desired_heading_rad
            if command.action == "TRACK_ROUTE":
                speed_blend = min(1.0, eta / 0.70) if eta > 0.0 else 0.0
                desired_speed = command.desired_speed_mps * speed_blend
                if definition.kind == "transition":
                    desired_altitude = definition.cruise_altitude_m
                    desired_speed = definition.cruise_speed_mps * speed_blend
                    desired_heading = 0.0
                wind_now = wind.wind_ned(time_s)
                if desired_speed > 5.0:
                    track_heading = desired_heading
                    wind_perp = -math.sin(track_heading) * float(wind_now[0]) + math.cos(
                        track_heading
                    ) * float(wind_now[1])
                    crab_angle = math.asin(clamp(wind_perp / max(desired_speed, 8.0), -0.35, 0.35))
                    desired_heading = wrap_angle(track_heading - crab_angle)
            controls_desired = wing_controller.compute(
                state,
                params,
                wind.wind_ned(time_s),
                eta,
                desired_altitude,
                desired_speed,
                desired_heading,
            )
            cross_track = command.guidance.cross_track_error_m
        controls = blend_thrust(previous_controls, controls_desired, params, definition.dt_s)
        previous_controls = controls

        arrays["position"].append(np.array(state.position_ned_m, dtype=np.float64))
        arrays["velocity"].append(velocity_ned)
        arrays["euler"].append(np.array(state.euler_rad, dtype=np.float64))
        arrays["eta"].append(eta)
        arrays["thrust_forward"].append(controls.thrust_forward_n)
        arrays["thrust_vtol"].append(controls.thrust_vtol_n)
        arrays["surfaces"].append(np.array(controls.surface_deflections_rad, dtype=np.float64))
        arrays["virtual_moment"].append(np.array(controls.moment_body_nm, dtype=np.float64))
        arrays["desired_altitude"].append(desired_altitude)
        arrays["desired_speed"].append(desired_speed)
        arrays["desired_heading"].append(desired_heading)
        arrays["cross_track"].append(cross_track)
        arrays["envelope_active"].append(command.envelope.active)
        arrays["geofence"].append("NONE" if command.geofence is None else command.geofence.status)
        arrays["daa"].append(command.daa.alert)
        arrays["energy"].append(command.energy.status)
        arrays["landing"].append("NONE" if command.landing is None else command.landing.decision)
        arrays["transition"].append(command.transition.state)
        arrays["nav_invalid"].append(not nav_valid)
        arrays["precision_lock"].append(
            bool(command.landing.precision_lock) if command.landing is not None else False
        )
        if command.daa.alert != "NONE" and command.daa.min_separation_m > 0.0:
            min_daa_separation_m = min(min_daa_separation_m, command.daa.min_separation_m)

        if command.action != last_action:
            _event(events, time_s, "FMS_ACTION", command.action)
            last_action = command.action
        geofence_status = "NONE" if command.geofence is None else command.geofence.status
        if geofence_status != last_geofence:
            _event(events, time_s, "GEOFENCE", geofence_status)
            last_geofence = geofence_status
        if command.daa.alert != last_daa:
            _event(events, time_s, "DAA", command.daa.alert)
            last_daa = command.daa.alert
        if command.energy.status != last_energy:
            _event(events, time_s, "ENERGY", command.energy.status)
            last_energy = command.energy.status
        if command.transition.state != last_transition:
            _event(events, time_s, "TRANSITION", command.transition.state)
            last_transition = command.transition.state
        landing_decision = "NONE" if command.landing is None else command.landing.decision
        if landing_decision != last_landing:
            _event(events, time_s, "LANDING", landing_decision)
            last_landing = landing_decision
        if command.envelope.active != last_envelope:
            _event(
                events,
                time_s,
                "ENVELOPE",
                "ACTIVE" if command.envelope.active else "CLEAR",
            )
            last_envelope = command.envelope.active
        if (
            not nav_valid
            and definition.nav_fail_time_s is not None
            and time_s >= definition.nav_fail_time_s
            and not any(event["kind"] == "NAV_INVALID" for event in events)
        ):
            _event(events, time_s, "NAV_INVALID", "P5-style navigation invalid input")

        if index == steps:
            break
        state = rk4_step(state, controls, params, wind, time_s, definition.dt_s)
        moved = horizontal_distance(state.position_ned_m, previous_position)
        speed_for_wind = max(float(np.linalg.norm(velocity_ned)), 1.0)
        direction = velocity_ned / speed_for_wind
        headwind = max(
            -(
                float(wind.wind_ned(time_s)[0]) * float(direction[0])
                + float(wind.wind_ned(time_s)[1]) * float(direction[1])
            ),
            0.0,
        )
        energy_wh = max(
            0.0,
            energy_wh - fms.energy.energy_used_wh(moved, float(-state.position_ned_m[2]), headwind),
        )
        min_energy_wh = min(min_energy_wh, energy_wh)
        previous_position = np.array(state.position_ned_m, dtype=np.float64)
        if (
            definition.kind == "landing"
            and command.landing is not None
            and command.landing.telemetry.touchdown
        ):
            break

    positions = np.array(arrays["position"], dtype=np.float64)
    velocities = np.array(arrays["velocity"], dtype=np.float64)
    eulers = np.array(arrays["euler"], dtype=np.float64)
    eta_array = np.array(arrays["eta"], dtype=np.float64)
    thrust_forward = np.array(arrays["thrust_forward"], dtype=np.float64)
    thrust_vtol = np.array(arrays["thrust_vtol"], dtype=np.float64)
    surfaces = np.array(arrays["surfaces"], dtype=np.float64)
    virtual_moment = np.array(arrays["virtual_moment"], dtype=np.float64)
    desired_altitude_hist = np.array(arrays["desired_altitude"], dtype=np.float64)
    desired_speed_hist = np.array(arrays["desired_speed"], dtype=np.float64)
    desired_heading_hist = np.array(arrays["desired_heading"], dtype=np.float64)
    cross_track_hist = np.array(arrays["cross_track"], dtype=np.float64)
    envelope_active = np.array(arrays["envelope_active"], dtype=np.bool_)
    geofence_status_hist = tuple(str(value) for value in arrays["geofence"])
    daa_alert_hist = tuple(str(value) for value in arrays["daa"])
    energy_status_hist = tuple(str(value) for value in arrays["energy"])
    landing_decision_hist = tuple(str(value) for value in arrays["landing"])
    transition_state_hist = tuple(str(value) for value in arrays["transition"])
    nav_invalid = np.array(arrays["nav_invalid"], dtype=np.bool_)
    precision_lock = np.array(arrays["precision_lock"], dtype=np.bool_)
    times = times[: positions.shape[0]]
    altitude = -positions[:, 2]
    horizontal_speed = np.hypot(velocities[:, 0], velocities[:, 1])
    max_altitude = float(np.max(altitude))
    min_altitude = float(np.min(altitude))
    max_speed = float(np.max(horizontal_speed))
    max_bank = float(np.max(np.abs(eulers[:, 0])))
    max_pitch = float(np.max(np.abs(eulers[:, 1])))
    max_cross_track = float(np.max(np.abs(cross_track_hist))) if cross_track_hist.size else 0.0
    final_cross_track = float(cross_track_hist[-1]) if cross_track_hist.size else 0.0
    max_surface = float(np.max(np.abs(surfaces))) if surfaces.size else 0.0
    saturation_steps = int(np.count_nonzero(np.max(np.abs(surfaces), axis=1) >= 0.35 - 1e-9))
    landing_config = definition.landing_config
    touchdown_events = [
        event for event in events if event["kind"] == "LANDING" and event["detail"] == "LAND"
    ]
    touchdown = bool(
        definition.kind == "landing"
        and landing_config is not None
        and any(event["kind"] == "LANDING" and event["detail"] == "LAND" for event in events)
        and altitude[-1] <= landing_config.touchdown_altitude_m + 1.0
    )
    final_landing = landing_decision_hist[-1] if landing_decision_hist else "NONE"
    geofence_warning_steps = sum(1 for value in geofence_status_hist if value == "WARNING")
    geofence_breach_steps = sum(1 for value in geofence_status_hist if value == "BREACH")
    transition_abort_steps = sum(1 for value in transition_state_hist if value == "ABORT_TO_HOVER")
    transition_recovery_steps = sum(
        1 for value in transition_state_hist if value == "SAFE_WING_RECOVERY"
    )
    landing_go_around_steps = sum(1 for value in landing_decision_hist if value == "GO_AROUND")
    landing_divert_steps = sum(1 for value in landing_decision_hist if value == "DIVERT")
    metrics: dict[str, object] = {
        "max_altitude_m": round(max_altitude, 6),
        "min_altitude_m": round(min_altitude, 6),
        "max_horizontal_speed_mps": round(max_speed, 6),
        "max_bank_rad": round(max_bank, 9),
        "max_pitch_rad": round(max_pitch, 9),
        "max_cross_track_error_m": round(max_cross_track, 6),
        "final_cross_track_error_m": round(final_cross_track, 6),
        "max_surface_deflection_rad": round(max_surface, 6),
        "surface_saturation_steps": saturation_steps,
        "envelope_active_steps": int(np.count_nonzero(envelope_active)),
        "geofence_warning_steps": geofence_warning_steps,
        "geofence_breach_steps": geofence_breach_steps,
        "daa_advisory_steps": sum(1 for value in daa_alert_hist if value == "ADVISORY"),
        "daa_corrective_steps": sum(1 for value in daa_alert_hist if value == "CORRECTIVE"),
        "daa_warning_steps": sum(1 for value in daa_alert_hist if value == "WARNING"),
        "energy_rtb_steps": sum(1 for value in energy_status_hist if value == "RTB_REQUIRED"),
        "nav_invalid_steps": int(np.count_nonzero(nav_invalid)),
        "transition_abort_steps": transition_abort_steps,
        "transition_safe_recovery_steps": transition_recovery_steps,
        "landing_go_around_steps": landing_go_around_steps,
        "landing_divert_steps": landing_divert_steps,
        "precision_lock_steps": int(np.count_nonzero(precision_lock)),
        "final_landing_decision": final_landing,
        "touchdown": touchdown,
        "touchdown_events": len(touchdown_events),
        "touchdown_vertical_mps": None
        if command.landing is None
        else command.landing.telemetry.vertical_speed_mps,
        "touchdown_horizontal_mps": None
        if command.landing is None
        else command.landing.telemetry.horizontal_speed_mps,
        "touchdown_position_error_m": None
        if command.landing is None
        else command.landing.telemetry.position_error_m,
        "touchdown_confidence": None
        if command.landing is None
        else command.landing.telemetry.confidence,
        "min_daa_separation_m": None
        if not math.isfinite(min_daa_separation_m)
        else round(float(min_daa_separation_m), 6),
        "final_position_ned_m": [round(float(value), 6) for value in positions[-1]],
        "final_altitude_m": round(float(altitude[-1]), 6),
        "final_horizontal_speed_mps": round(float(horizontal_speed[-1]), 6),
        "route_complete": bool(command.guidance.mission_complete),
        "actions": sorted(
            {str(event["detail"]) for event in events if event["kind"] == "FMS_ACTION"}
        ),
        "transition_states": sorted(set(transition_state_hist)),
        "geofence_statuses": sorted(set(geofence_status_hist)),
        "daa_alerts": sorted(set(daa_alert_hist)),
        "energy_statuses": sorted(set(energy_status_hist)),
        "landing_decisions": sorted(set(landing_decision_hist)),
        "min_energy_wh": round(float(min_energy_wh), 6),
        "max_altitude_loss_m": round(
            float(max(definition.initial_position_ned_m[2] * -1.0 - min_altitude, 0.0)), 6
        ),
        "event_count": len(events),
    }
    checks: dict[str, bool] = {
        "altitude_within_envelope": bool(
            min_altitude
            >= (0.0 if definition.kind == "landing" else FlightEnvelope().min_altitude_m) - 1.0
            and max_altitude <= FlightEnvelope().max_altitude_m + 5.0
        ),
        "speed_within_envelope": bool(max_speed <= FlightEnvelope().max_speed_mps + 2.0),
        "bank_within_limit": bool(max_bank <= FlightEnvelope().max_bank_rad + math.radians(2.0)),
        "pitch_within_limit": bool(max_pitch <= FlightEnvelope().max_pitch_rad + math.radians(2.0)),
        "geofence_contained": geofence_breach_steps == 0,
        "abort_expected": (not definition.expected_abort) or transition_abort_steps > 0,
        "go_around_expected": (not definition.expected_go_around) or landing_go_around_steps > 0,
        "divert_expected": (not definition.expected_divert) or landing_divert_steps > 0,
        "touchdown_expected": (not definition.expected_touchdown) or touchdown,
    }
    metrics["checks"] = checks
    metrics["all_checks_pass"] = all(checks.values())
    return ScenarioResult(
        definition=definition,
        time_s=times,
        position_ned_m=positions,
        velocity_ned_mps=velocities,
        euler_rad=eulers,
        eta=eta_array,
        thrust_forward_n=thrust_forward,
        thrust_vtol_n=thrust_vtol,
        surface_deflections_rad=surfaces,
        virtual_moment_nm=virtual_moment,
        desired_altitude_m=desired_altitude_hist,
        desired_speed_mps=desired_speed_hist,
        desired_heading_rad=desired_heading_hist,
        cross_track_error_m=cross_track_hist,
        envelope_active=envelope_active,
        geofence_status=geofence_status_hist,
        daa_alert=daa_alert_hist,
        energy_status=energy_status_hist,
        landing_decision=landing_decision_hist,
        transition_state=transition_state_hist,
        events=tuple(events),
        metrics=metrics,
    )
