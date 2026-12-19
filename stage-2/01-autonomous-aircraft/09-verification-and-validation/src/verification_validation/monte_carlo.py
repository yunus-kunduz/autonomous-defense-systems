"""Deterministic reduced-order weather/fault Monte Carlo screening for P9.

The campaign reuses P6 guidance, envelope, energy, geofence, and DAA managers on a
kinematic point-mass plant. It is intentionally a screening harness: it is not a P3
6-DOF Monte Carlo campaign, not HIL, and not a flight test.
"""

from __future__ import annotations

import math
import random

import numpy as np
from gnc_fms import (
    DAAManager,
    DAAStatus,
    EnergyManager,
    EnergyStatus,
    EnvelopeProtector,
    FlightEnvelope,
    GeofenceConfig,
    GeofenceMonitor,
    GeofenceStatus,
    GuidanceCommand,
    NavSolution,
    RouteGuidance,
    SituationalPicture,
    TrafficIntruder,
    Waypoint,
    clamp,
    wrap_angle,
)
from numpy.typing import NDArray

from .models import (
    MONTE_CARLO_CATEGORIES,
    CampaignSummary,
    CategorySummary,
    MonteCarloConfig,
    MonteCarloRecord,
)

Vec3 = NDArray[np.float64]
HOME_NED = np.array([0.0, 0.0, 0.0], dtype=np.float64)
ROUTE_NORMAL: tuple[Waypoint, ...] = (
    Waypoint("WP1", 600.0, 0.0, 60.0, 22.0),
    Waypoint("WP2", 900.0, 450.0, 60.0, 22.0),
    Waypoint("WP3", 450.0, 800.0, 60.0, 22.0),
)
ROUTE_GEOFENCE: tuple[Waypoint, ...] = (
    Waypoint("WP1", 900.0, 0.0, 60.0, 22.0),
    Waypoint("WP2", 1600.0, 0.0, 60.0, 22.0),
)
GEOFENCE = GeofenceConfig(
    polygon_ned_m=((-200.0, -200.0), (1300.0, -200.0), (1300.0, 1300.0), (-200.0, 1300.0)),
    min_altitude_m=20.0,
    max_altitude_m=120.0,
    warning_margin_m=80.0,
    prediction_horizon_s=8.0,
    containment_target_ned_m=(450.0, 300.0),
)
ENERGY_CONFIG_CAPACITY_WH = 1600.0
ENERGY_RESERVE_WH = ENERGY_CONFIG_CAPACITY_WH * 0.15


def _norm_xy(vector: Vec3) -> float:
    return float(math.hypot(float(vector[0]), float(vector[1])))


def _direction_to_home(position: Vec3) -> float:
    return math.atan2(-float(position[1]), -float(position[0]))


def _resolve_desired_command(
    guide: GuidanceCommand,
    geo: GeofenceStatus,
    daa_status: DAAStatus,
    energy_status: EnergyStatus,
    position: Vec3,
    altitude_m: float,
    heading_rad: float,
    mission_complete: bool,
) -> tuple[float, float, float]:
    """Return desired altitude/speed/heading under the documented safety priority.

    Geofence containment outranks energy RTB/DIVERT, which outranks DAA avoidance.
    """

    desired_altitude = guide.desired_altitude_m if guide.valid else altitude_m
    desired_speed = guide.desired_speed_mps if guide.valid else 0.0
    desired_heading = guide.desired_heading_rad if guide.valid else heading_rad
    if geo.action in {"CONTAINMENT", "CONTAINMENT_REQUIRED"}:
        desired_heading = geo.containment_heading_rad
        desired_speed = max(desired_speed, 16.0)
    elif energy_status.action in {"RTB", "DIVERT"} and not mission_complete:
        desired_heading = _direction_to_home(position)
        desired_speed = 22.0
        desired_altitude = 60.0
    elif daa_status.action == "AVOID":
        desired_heading = daa_status.recommended_heading_rad
        desired_speed = max(desired_speed, 18.0)
    return desired_altitude, desired_speed, desired_heading


def _draw_parameters(
    category: str, rng: random.Random
) -> tuple[float, float, float, tuple[Waypoint, ...], float | None, float | None, float | None]:
    """Draw category-specific wind, gust, energy, route, and fault timing."""

    if category == "nominal":
        wind = rng.uniform(0.0, 2.0)
        gust = rng.uniform(0.0, 0.5)
        energy = rng.uniform(1400.0, 1600.0)
        route = ROUTE_NORMAL
        outage_start = outage_duration = traffic_start = None
    elif category == "wind":
        wind = rng.uniform(2.0, 8.0)
        gust = rng.uniform(0.0, 3.0)
        energy = rng.uniform(1200.0, 1600.0)
        route = ROUTE_NORMAL
        outage_start = outage_duration = traffic_start = None
    elif category == "low_energy":
        wind = rng.uniform(0.0, 4.0)
        gust = rng.uniform(0.0, 1.0)
        energy = rng.uniform(260.0, 520.0)
        route = ROUTE_NORMAL
        outage_start = outage_duration = traffic_start = None
    elif category == "gnss_outage":
        wind = rng.uniform(0.0, 3.0)
        gust = rng.uniform(0.0, 1.0)
        energy = rng.uniform(1300.0, 1600.0)
        route = ROUTE_NORMAL
        outage_start = rng.uniform(12.0, 36.0)
        outage_duration = rng.uniform(4.0, 10.0)
        traffic_start = None
    elif category == "geofence_intrusion":
        wind = rng.uniform(0.0, 3.0)
        gust = rng.uniform(0.0, 1.0)
        energy = rng.uniform(1400.0, 1600.0)
        route = ROUTE_GEOFENCE
        outage_start = outage_duration = traffic_start = None
    elif category == "traffic_conflict":
        wind = rng.uniform(0.0, 3.0)
        gust = rng.uniform(0.0, 1.0)
        energy = rng.uniform(1300.0, 1600.0)
        route = ROUTE_NORMAL
        outage_start = outage_duration = None
        traffic_start = rng.uniform(10.0, 22.0)
    else:
        raise ValueError(f"Unknown Monte Carlo category: {category}")
    return wind, gust, energy, route, outage_start, outage_duration, traffic_start


def simulate_trial(
    trial_id: int,
    config: MonteCarloConfig,
) -> MonteCarloRecord:
    """Run one deterministic reduced-order trial and evaluate its pass/fail rules."""

    category = MONTE_CARLO_CATEGORIES[trial_id % len(MONTE_CARLO_CATEGORIES)]
    trial_seed = config.seed + 7919 * trial_id
    rng = random.Random(trial_seed)
    (
        wind_mps,
        gust_mps,
        initial_energy_wh,
        route,
        outage_start,
        outage_duration,
        traffic_start,
    ) = _draw_parameters(category, rng)
    wind_direction = rng.uniform(0.0, 2.0 * math.pi)
    base_wind = np.array(
        [wind_mps * math.cos(wind_direction), wind_mps * math.sin(wind_direction), 0.0],
        dtype=np.float64,
    )
    gust_frequency = rng.uniform(0.12, 0.28)
    gust_phase = rng.uniform(0.0, 2.0 * math.pi)

    position = np.array([0.0, 0.0, -60.0], dtype=np.float64)
    heading = rng.uniform(-0.08, 0.08)
    airspeed = 20.0
    energy_wh = initial_energy_wh
    time_s = 0.0
    dt = config.dt_s
    guidance = RouteGuidance(route)
    envelope = EnvelopeProtector(FlightEnvelope())
    energy_manager = EnergyManager()
    geofence = GeofenceMonitor(GEOFENCE)
    daa_manager = DAAManager()

    mission_complete = False
    gnss_detected = False
    rtb_triggered = False
    geofence_triggered = False
    geofence_breaches = 0
    reserve_breach = False
    daa_triggered = False
    returned_home = False
    distance_m = 0.0
    max_cross_track_m = 0.0
    min_energy_margin_m = math.inf
    min_intruder_separation_m: float | None = None
    intruder: TrafficIntruder | None = None
    intruder_window_end = math.inf

    while time_s <= config.max_time_s + 1.0e-9:
        alt = -float(position[2])
        wind = np.array(
            [
                float(base_wind[0])
                + gust_mps * math.sin(2.0 * math.pi * gust_frequency * time_s + gust_phase),
                float(base_wind[1])
                + gust_mps * math.cos(2.0 * math.pi * gust_frequency * time_s + gust_phase),
                0.0,
            ],
            dtype=np.float64,
        )
        ground_velocity = np.array(
            [
                airspeed * math.cos(heading) + float(wind[0]),
                airspeed * math.sin(heading) + float(wind[1]),
                0.0,
            ],
            dtype=np.float64,
        )
        gnss_out = (
            category == "gnss_outage"
            and outage_start is not None
            and outage_duration is not None
            and outage_start <= time_s < outage_start + outage_duration
        )
        nav_valid = not gnss_out
        nav = NavSolution(
            position_ned_m=position.copy(),
            velocity_ned_mps=ground_velocity,
            heading_rad=heading,
            valid=nav_valid,
            timestamp_s=time_s,
        )
        guide = guidance.update(nav, time_s)
        geo = geofence.update(nav)
        if not guide.valid or not geo.valid:
            gnss_detected = True
        if guide.mission_complete and nav_valid:
            mission_complete = True
            break

        energy_status = energy_manager.update(energy_wh, position, HOME_NED, wind, alt)
        min_energy_margin_m = min(min_energy_margin_m, float(energy_status.margin_m))
        if energy_status.action in {"RTB", "DIVERT"}:
            rtb_triggered = True
        if geo.valid and geo.action in {"CONTAINMENT", "CONTAINMENT_REQUIRED"}:
            geofence_triggered = True
        if geo.valid and (not geo.inside or not geo.altitude_ok):
            geofence_breaches += 1
        if energy_wh < ENERGY_RESERVE_WH:
            reserve_breach = True
            break
        if rtb_triggered and _norm_xy(position) <= 40.0:
            returned_home = True
            break
        if abs(float(guide.cross_track_error_m)) > max_cross_track_m and nav_valid:
            max_cross_track_m = abs(float(guide.cross_track_error_m))

        if gnss_out:
            # Hold the reduced-order state while navigation is invalid; the fault
            # detection path is what is being screened here, not GNSS recovery physics.
            time_s += dt
            continue

        if category == "traffic_conflict" and traffic_start is not None:
            if intruder is None and time_s >= traffic_start:
                speed_xy = max(_norm_xy(ground_velocity), 1.0)
                perpendicular = np.array(
                    [-ground_velocity[1] / speed_xy, ground_velocity[0] / speed_xy, 0.0],
                    dtype=np.float64,
                )
                offset = rng.uniform(12.0, 35.0)
                intruder_position = position + ground_velocity * 5.0 + perpendicular * offset
                intruder = TrafficIntruder(
                    track_id="MC-TRAFFIC",
                    position_ned_m=intruder_position,
                    velocity_ned_mps=np.zeros(3, dtype=np.float64),
                    radius_m=5.0,
                )
                intruder_window_end = time_s + 25.0
            if intruder is not None and time_s > intruder_window_end:
                intruder = None

        active_intruder = intruder if intruder is not None else None
        picture = SituationalPicture(
            ownship=nav,
            intruders=(active_intruder,) if active_intruder is not None else (),
            timestamp_s=time_s,
            latency_s=0.05,
            update_rate_hz=10.0,
            geofence_status=geo.status,
        )
        daa_status = daa_manager.update(picture)
        if daa_status.alert in {"ADVISORY", "CORRECTIVE", "WARNING"}:
            daa_triggered = True
        if active_intruder is not None:
            separation = float(np.linalg.norm(position - active_intruder.position_ned_m))
            if min_intruder_separation_m is None or separation < min_intruder_separation_m:
                min_intruder_separation_m = separation

        desired_altitude, desired_speed, desired_heading = _resolve_desired_command(
            guide, geo, daa_status, energy_status, position, alt, heading, mission_complete
        )
        if returned_home or rtb_triggered and _norm_xy(position) <= 40.0:
            desired_speed = 0.0

        env = envelope.limit(nav, desired_altitude, desired_speed, desired_heading)
        if not env.valid:
            time_s += dt
            continue
        turn_limit = math.radians(35.0) * dt
        heading = wrap_angle(
            heading + clamp(wrap_angle(env.limited_heading_rad - heading), -turn_limit, turn_limit)
        )
        altitude_target = env.limited_altitude_m
        vertical_speed = clamp((altitude_target - alt) / dt, -4.0, 3.0)
        airspeed = clamp(env.limited_speed_mps, 8.0, 28.0)
        ground_velocity = np.array(
            [
                airspeed * math.cos(heading) + float(wind[0]),
                airspeed * math.sin(heading) + float(wind[1]),
                -vertical_speed,
            ],
            dtype=np.float64,
        )
        horizontal_velocity = np.array(
            [float(ground_velocity[0]), float(ground_velocity[1]), 0.0], dtype=np.float64
        )
        ground_distance = _norm_xy(horizontal_velocity) * dt
        if ground_distance > 1.0e-6:
            unit_ground = horizontal_velocity / max(_norm_xy(horizontal_velocity), 1.0e-9)
            headwind = max(
                -(float(wind[0]) * float(unit_ground[0]) + float(wind[1]) * float(unit_ground[1])),
                0.0,
            )
            energy_wh -= energy_manager.energy_used_wh(ground_distance, alt, headwind)
        position = position + ground_velocity * dt
        distance_m += ground_distance
        time_s += dt

    if min_energy_margin_m is math.inf:
        min_energy_margin_m = 0.0
    if energy_wh < ENERGY_RESERVE_WH:
        reserve_breach = True
    safe_outcome = not reserve_breach and geofence_breaches == 0

    failure_reasons: list[str] = []
    if geofence_breaches > 0:
        failure_reasons.append("geofence_breach")
    if reserve_breach:
        failure_reasons.append("reserve_breach")
    if category in {"nominal", "wind"} and not mission_complete:
        failure_reasons.append("mission_incomplete")
    if category == "low_energy" and not (rtb_triggered or mission_complete):
        failure_reasons.append("no_energy_action")
    if category == "gnss_outage":
        if not gnss_detected:
            failure_reasons.append("gnss_fault_not_detected")
        if not mission_complete:
            failure_reasons.append("mission_incomplete")
    if category == "geofence_intrusion" and not geofence_triggered:
        failure_reasons.append("geofence_not_triggered")
    if category == "traffic_conflict":
        if not daa_triggered:
            failure_reasons.append("daa_not_triggered")
        if min_intruder_separation_m is None or min_intruder_separation_m < 20.0:
            failure_reasons.append("intruder_separation")
    if category == "nominal" and not safe_outcome:
        # Specific breach reasons are already recorded above.
        pass

    return MonteCarloRecord(
        trial_id=trial_id,
        seed=trial_seed,
        category=category,
        passed=not failure_reasons,
        mission_complete=mission_complete,
        safe_outcome=safe_outcome,
        duration_s=time_s,
        distance_m=distance_m,
        final_energy_wh=energy_wh,
        min_energy_margin_m=min_energy_margin_m,
        reserve_breach=reserve_breach,
        geofence_breaches=geofence_breaches,
        geofence_triggered=geofence_triggered,
        max_cross_track_m=max_cross_track_m,
        rtb_triggered=rtb_triggered,
        gnss_detected=gnss_detected,
        daa_triggered=daa_triggered,
        min_intruder_separation_m=min_intruder_separation_m,
        wind_mps=wind_mps,
        gust_mps=gust_mps,
        initial_energy_wh=initial_energy_wh,
        failure_reasons=tuple(failure_reasons),
    )


def _summarize_category(category: str, records: list[MonteCarloRecord]) -> CategorySummary:
    count = len(records)
    passed = sum(1 for record in records if record.passed)
    separations = [
        record.min_intruder_separation_m
        for record in records
        if record.min_intruder_separation_m is not None
    ]
    return CategorySummary(
        category=category,
        trials=count,
        passed=passed,
        success_rate=passed / count if count else 0.0,
        mean_final_energy_wh=sum(record.final_energy_wh for record in records) / count
        if count
        else 0.0,
        worst_energy_margin_m=min((record.min_energy_margin_m for record in records), default=0.0),
        mean_max_cross_track_m=sum(record.max_cross_track_m for record in records) / count
        if count
        else 0.0,
        geofence_breaches=sum(record.geofence_breaches for record in records),
        geofence_triggered=sum(1 for record in records if record.geofence_triggered),
        rtb_triggered=sum(1 for record in records if record.rtb_triggered),
        gnss_detected=sum(1 for record in records if record.gnss_detected),
        daa_triggered=sum(1 for record in records if record.daa_triggered),
        min_intruder_separation_m=min(separations) if separations else None,
    )


def run_monte_carlo(config: MonteCarloConfig | None = None) -> CampaignSummary:
    """Execute the deterministic stratified Monte Carlo campaign."""

    cfg = config or MonteCarloConfig()
    records = tuple(simulate_trial(index, cfg) for index in range(cfg.trials))
    grouped: dict[str, list[MonteCarloRecord]] = {
        category: [] for category in MONTE_CARLO_CATEGORIES
    }
    for record in records:
        grouped[record.category].append(record)
    summaries = tuple(
        _summarize_category(category, grouped[category])
        for category in MONTE_CARLO_CATEGORIES
        if grouped[category]
    )
    return CampaignSummary(config=cfg, records=records, categories=summaries)
