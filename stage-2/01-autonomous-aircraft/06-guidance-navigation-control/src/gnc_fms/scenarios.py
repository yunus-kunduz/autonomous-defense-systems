"""Deterministic P6 scenario catalogue for guidance, transition, and landing evidence."""

from __future__ import annotations

from .landing import LandingConfig
from .models import LandingSiteStatus, Waypoint
from .safety import GeofenceConfig
from .simulation import IntruderScript, ScenarioDefinition

NOMINAL_ROUTE: tuple[Waypoint, ...] = (
    Waypoint("WP1", 600.0, 0.0, 60.0, 22.0),
    Waypoint("WP2", 900.0, 500.0, 60.0, 22.0),
    Waypoint("WP3", 500.0, 900.0, 60.0, 22.0),
)
NOMINAL_GEOFENCE = GeofenceConfig(
    polygon_ned_m=((-300.0, -300.0), (1500.0, -300.0), (1500.0, 1500.0), (-300.0, 1500.0)),
    min_altitude_m=20.0,
    max_altitude_m=120.0,
    warning_margin_m=60.0,
    prediction_horizon_s=8.0,
)
GOOD_SITE = LandingSiteStatus(
    site_id="LANDING-PAD-A",
    friendly=True,
    rtk_ok=True,
    marker_ok=True,
    occupancy_clear=True,
    obstacle_clear=True,
    wind_ok=True,
    gust_ok=True,
    operator_confirmed=True,
    confidence=0.95,
    rtk_distance_m=0.08,
    marker_quality=0.96,
)
NOMINAL_LANDING_CONFIG = LandingConfig(
    pad_ned_m=(60.0, 30.0),
    pad_altitude_m=0.0,
    approach_course_rad=0.0,
    glide_slope_deg=6.0,
    max_lateral_deviation_m=5.0,
    max_glide_slope_deviation_m=60.0,
    min_confidence=0.75,
    max_wind_mps=8.0,
    max_gust_mps=4.0,
    commit_altitude_m=8.0,
    go_around_altitude_m=15.0,
    touchdown_altitude_m=0.8,
    max_touchdown_vertical_mps=1.5,
    max_touchdown_horizontal_mps=1.0,
)


def build_scenario_catalogue() -> tuple[ScenarioDefinition, ...]:
    """Return the deterministic P6 scenario matrix."""

    return (
        ScenarioDefinition(
            name="nominal_route",
            description="Hover-to-wing transition and 4D waypoint route inside geofence.",
            kind="route",
            duration_s=120.0,
            route=NOMINAL_ROUTE,
            geofence=NOMINAL_GEOFENCE,
            cruise_altitude_m=60.0,
            cruise_speed_mps=22.0,
        ),
        ScenarioDefinition(
            name="crosswind_route",
            description="Route tracking with 6 m/s base wind and 2 m/s deterministic gust.",
            kind="route",
            duration_s=140.0,
            route=NOMINAL_ROUTE,
            wind_ned_mps=(6.0, 2.0, 0.0),
            gust_mps=2.0,
            geofence=NOMINAL_GEOFENCE,
        ),
        ScenarioDefinition(
            name="geofence_containment",
            description="Waypoint outside geofence triggers prediction warning and containment.",
            kind="route",
            duration_s=120.0,
            route=(
                Waypoint("WP1", 600.0, 0.0, 60.0, 22.0),
                Waypoint("WP2", 1400.0, 0.0, 60.0, 22.0),
            ),
            geofence=GeofenceConfig(
                polygon_ned_m=((-100.0, -100.0), (900.0, -100.0), (900.0, 900.0), (-100.0, 900.0)),
                min_altitude_m=20.0,
                max_altitude_m=120.0,
                warning_margin_m=60.0,
                prediction_horizon_s=8.0,
            ),
        ),
        ScenarioDefinition(
            name="low_energy_rtb",
            description="Low initial energy triggers reserve floor/RTB before mission completion.",
            kind="route",
            duration_s=100.0,
            route=NOMINAL_ROUTE,
            geofence=NOMINAL_GEOFENCE,
            energy_initial_wh=350.0,
            energy_capacity_wh=1600.0,
        ),
        ScenarioDefinition(
            name="traffic_daa_avoid",
            description="Crossing intruder triggers DAA alert and separation-vector override.",
            kind="route",
            duration_s=80.0,
            route=(
                Waypoint("WP1", 800.0, 0.0, 60.0, 22.0),
                Waypoint("WP2", 800.0, 600.0, 60.0, 22.0),
            ),
            geofence=NOMINAL_GEOFENCE,
            intruders=(
                IntruderScript(
                    track_id="TRAFFIC-01",
                    start_position_ned_m=(300.0, -260.0, -60.0),
                    velocity_ned_mps=(0.0, 20.0, 0.0),
                    start_s=12.0,
                    end_s=45.0,
                ),
            ),
        ),
        ScenarioDefinition(
            name="envelope_limits",
            description="Out-of-envelope altitude/speed waypoint is limited by envelope protection.",
            kind="route",
            duration_s=60.0,
            initial_position_ned_m=(0.0, 0.0, -120.0),
            route=(Waypoint("WP1", 600.0, 0.0, 200.0, 45.0),),
            geofence=GeofenceConfig(
                polygon_ned_m=(
                    (-100.0, -100.0),
                    (1000.0, -100.0),
                    (1000.0, 1000.0),
                    (-100.0, 1000.0),
                ),
                min_altitude_m=20.0,
                max_altitude_m=125.0,
            ),
        ),
        ScenarioDefinition(
            name="nav_invalid_failsafe",
            description="Invalid P5-style navigation input triggers hold/abort and envelope flags.",
            kind="route",
            duration_s=80.0,
            route=NOMINAL_ROUTE[:2],
            geofence=NOMINAL_GEOFENCE,
            nav_fail_time_s=30.0,
        ),
        ScenarioDefinition(
            name="transition_nominal",
            description="Hover-to-wing at 5 s and wing-to-hover at 40 s within transition corridor.",
            kind="transition",
            duration_s=75.0,
            transition_start_s=5.0,
            transition_hover_s=40.0,
            cruise_altitude_m=60.0,
            cruise_speed_mps=22.0,
        ),
        ScenarioDefinition(
            name="transition_abort",
            description="Injected health fault during hover-to-wing triggers abort-to-hover.",
            kind="transition",
            duration_s=55.0,
            transition_start_s=5.0,
            transition_hover_s=40.0,
            health_fail_time_s=12.0,
            expected_abort=True,
        ),
        ScenarioDefinition(
            name="landing_nominal",
            description="RTK/marker/occupancy/wind-clear hover approach, descent and touchdown telemetry.",
            kind="landing",
            duration_s=80.0,
            initial_position_ned_m=(0.0, 0.0, -40.0),
            wind_ned_mps=(1.0, 0.5, 0.0),
            gust_mps=0.5,
            landing_site=GOOD_SITE,
            landing_config=NOMINAL_LANDING_CONFIG,
            expected_touchdown=True,
        ),
        ScenarioDefinition(
            name="landing_go_around_occupied",
            description="Occupied pad cue prevents precision lock and triggers go-around before commit.",
            kind="landing",
            duration_s=50.0,
            initial_position_ned_m=(0.0, 0.0, -40.0),
            wind_ned_mps=(1.0, 0.5, 0.0),
            gust_mps=0.5,
            landing_site=LandingSiteStatus(
                site_id="LANDING-PAD-A",
                friendly=False,
                rtk_ok=True,
                marker_ok=True,
                occupancy_clear=False,
                obstacle_clear=True,
                wind_ok=True,
                gust_ok=True,
                operator_confirmed=True,
                confidence=0.58,
                rtk_distance_m=0.08,
                marker_quality=0.96,
                reasons=("pad_occupied",),
            ),
            landing_config=NOMINAL_LANDING_CONFIG,
            expected_go_around=True,
        ),
        ScenarioDefinition(
            name="landing_go_around_wind",
            description="Wind/gust limit exceedance prevents precision lock and triggers go-around.",
            kind="landing",
            duration_s=50.0,
            initial_position_ned_m=(0.0, 0.0, -40.0),
            wind_ned_mps=(9.0, 2.0, 0.0),
            gust_mps=5.0,
            landing_site=LandingSiteStatus(
                site_id="LANDING-PAD-A",
                friendly=True,
                rtk_ok=True,
                marker_ok=True,
                occupancy_clear=True,
                obstacle_clear=True,
                wind_ok=False,
                gust_ok=False,
                operator_confirmed=True,
                confidence=0.82,
                rtk_distance_m=0.08,
                marker_quality=0.96,
                reasons=("wind_limit_exceeded", "gust_limit_exceeded"),
            ),
            landing_config=NOMINAL_LANDING_CONFIG,
            expected_go_around=True,
        ),
        ScenarioDefinition(
            name="landing_divert_unavailable",
            description="Non-friendly/unavailable pad with alternate available triggers divert.",
            kind="landing",
            duration_s=50.0,
            initial_position_ned_m=(0.0, 0.0, -40.0),
            wind_ned_mps=(1.0, 0.5, 0.0),
            gust_mps=0.5,
            landing_site=LandingSiteStatus(
                site_id="LANDING-PAD-A",
                friendly=False,
                rtk_ok=True,
                marker_ok=True,
                occupancy_clear=True,
                obstacle_clear=True,
                wind_ok=True,
                gust_ok=True,
                operator_confirmed=False,
                confidence=0.30,
                rtk_distance_m=0.08,
                marker_quality=0.96,
                reasons=("site_not_friendly", "operator_not_confirmed"),
            ),
            landing_config=LandingConfig(
                pad_ned_m=(60.0, 30.0),
                pad_altitude_m=0.0,
                approach_course_rad=0.0,
                glide_slope_deg=6.0,
                max_glide_slope_deviation_m=60.0,
                divert_available=True,
                alternate_ned_m=(200.0, 0.0),
            ),
            alternate_ned_m=(200.0, 0.0),
            divert_available=True,
            expected_divert=True,
        ),
    )


def scenario_by_name(name: str) -> ScenarioDefinition:
    for definition in build_scenario_catalogue():
        if definition.name == name:
            return definition
    raise KeyError(f"Unknown P6 scenario: {name}")
