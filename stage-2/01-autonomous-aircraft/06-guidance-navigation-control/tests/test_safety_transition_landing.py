"""P6 energy, geofence, DAA, transition, and precision-landing supervision tests."""

from __future__ import annotations

import math

import numpy as np
import pytest
from numpy.typing import NDArray

from gnc_fms import (
    DAAConfig,
    DAAManager,
    EnergyConfig,
    EnergyManager,
    GeofenceConfig,
    GeofenceMonitor,
    LandingConfig,
    LandingManager,
    LandingSiteStatus,
    NavSolution,
    SituationalPicture,
    TrafficIntruder,
    TransitionManager,
)


def _vec(values: tuple[float, float, float]) -> NDArray[np.float64]:
    return np.array(values, dtype=np.float64)


def _nav(
    position: tuple[float, float, float] = (0.0, 0.0, -60.0),
    velocity: tuple[float, float, float] = (0.0, 0.0, 0.0),
    heading: float = 0.0,
    *,
    valid: bool = True,
    uncertainty: float = 0.1,
    confidence: float = 0.99,
) -> NavSolution:
    return NavSolution(
        position_ned_m=_vec(position),
        velocity_ned_mps=_vec(velocity),
        heading_rad=heading,
        mode="NOMINAL" if valid else "INVALID",
        position_uncertainty_m=uncertainty,
        confidence=confidence,
        valid=valid,
    )


def _good_site() -> LandingSiteStatus:
    return LandingSiteStatus(
        site_id="PAD-A",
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


def test_energy_manager_nominal_reserve_and_rtb_decisions() -> None:
    manager = EnergyManager(EnergyConfig())
    nominal = manager.update(
        1600.0, _vec((0.0, 0.0, -60.0)), _vec((0.0, 0.0, 0.0)), np.zeros(3), 60.0
    )
    assert nominal.valid
    assert nominal.status == "NOMINAL"
    assert nominal.action == "CONTINUE"
    assert nominal.reserve_wh == pytest.approx(240.0)
    assert nominal.usable_wh == pytest.approx(1360.0)
    assert nominal.range_m == pytest.approx(
        1360.0 * 12.0 * nominal.density_factor * nominal.wind_factor
    )
    assert nominal.flags == ()

    reserve_low = manager.update(
        300.0, _vec((0.0, 0.0, -60.0)), _vec((0.0, 0.0, 0.0)), np.zeros(3), 60.0
    )
    # usable = 60 Wh -> range = 720 m; margin 720 is <= 1000 but > 500.
    assert reserve_low.status == "RESERVE_LOW"
    assert reserve_low.action == "CONTINUE_RESERVE_LOW"
    assert reserve_low.range_m == pytest.approx(720.0 * reserve_low.density_factor)
    assert "RESERVE_LOW" in reserve_low.flags

    rtb = manager.update(250.0, _vec((0.0, 0.0, -60.0)), _vec((0.0, 0.0, 0.0)), np.zeros(3), 60.0)
    assert rtb.status == "RTB_REQUIRED"
    assert rtb.action == "RTB"
    assert "RTB_REQUIRED" in rtb.flags

    floor = manager.update(200.0, _vec((0.0, 0.0, -60.0)), _vec((0.0, 0.0, 0.0)), np.zeros(3), 60.0)
    assert floor.status == "RTB_REQUIRED"
    assert "RESERVE_FLOOR_BREACHED" in floor.flags
    assert floor.usable_wh == 0.0

    invalid = manager.update(
        float("nan"), _vec((0.0, 0.0, -60.0)), _vec((0.0, 0.0, 0.0)), np.zeros(3), 60.0
    )
    assert invalid.valid is False
    assert invalid.status == "INVALID"
    assert invalid.action == "HOLD"
    assert invalid.flags == ("ENERGY_INVALID",)


def test_energy_manager_alternate_divert_wind_and_density_compensation() -> None:
    config = EnergyConfig()
    manager = EnergyManager(config)
    position = _vec((1000.0, 0.0, -60.0))
    home = _vec((0.0, 0.0, -60.0))
    # 270 Wh -> usable 30 Wh -> ~360 m range; home is 1000 m away.
    no_alt = manager.update(
        270.0, position, home, np.zeros(3), 60.0, alternate_ned_m=_vec((300.0, 0.0, -60.0))
    )
    assert no_alt.status == "RTB_REQUIRED"
    assert no_alt.action == "RTB"
    assert "DIVERT_AVAILABLE" not in no_alt.flags

    divert = manager.update(
        270.0, position, home, np.zeros(3), 60.0, alternate_ned_m=_vec((800.0, 0.0, -60.0))
    )
    assert divert.status == "RTB_REQUIRED"
    assert divert.action == "DIVERT"
    assert "DIVERT_AVAILABLE" in divert.flags

    # Returning south against a northward 10 m/s wind gives a 10 m/s headwind.
    status = manager.update(1600.0, position, home, _vec((10.0, 0.0, 0.0)), 60.0)
    assert status.headwind_mps == pytest.approx(10.0)
    assert status.wind_factor == pytest.approx((22.0 - 10.0) / 22.0)
    assert "STRONG_HEADWIND" in status.flags

    # Density factor grows with altitude; energy used rises with distance/headwind.
    assert manager.density_factor(5000.0) > manager.density_factor(0.0)
    assert manager.energy_used_wh(1000.0, 0.0, headwind_mps=0.0) == pytest.approx(1000.0 / 12.0)
    assert manager.energy_used_wh(1000.0, 0.0, headwind_mps=6.0) > manager.energy_used_wh(
        1000.0, 0.0, headwind_mps=0.0
    )


def _geofence() -> GeofenceMonitor:
    config = GeofenceConfig(
        polygon_ned_m=((-100.0, -100.0), (500.0, -100.0), (500.0, 500.0), (-100.0, 500.0)),
        min_altitude_m=20.0,
        max_altitude_m=120.0,
        warning_margin_m=60.0,
        prediction_horizon_s=8.0,
    )
    return GeofenceMonitor(config)


def test_geofence_inside_warning_breach_prediction_and_invalid() -> None:
    monitor = _geofence()
    inside = monitor.update(_nav((200.0, 200.0, -60.0)))
    assert inside.status == "INSIDE"
    assert inside.action == "NONE"
    assert inside.inside is True
    assert inside.altitude_ok is True
    assert inside.boundary_margin_m == pytest.approx(300.0)
    assert inside.priority == "SAFETY"

    margin = monitor.update(_nav((470.0, 200.0, -60.0)))
    assert margin.status == "WARNING"
    assert margin.action == "CONTAINMENT"
    assert "BOUNDARY_MARGIN_LOW" in margin.flags
    assert margin.boundary_margin_m == pytest.approx(30.0)

    predicted = monitor.update(_nav((300.0, 200.0, -60.0), velocity=(0.0, 30.0, 0.0)))
    # Predicted east position 200 + 30*8 = 440 m is still inside; use faster motion.
    assert predicted.status == "INSIDE" or predicted.status == "WARNING"
    predicted_out = monitor.update(_nav((300.0, 430.0, -60.0), velocity=(0.0, 30.0, 0.0)))
    assert predicted_out.status == "WARNING"
    assert predicted_out.predicted_breach is True
    assert predicted_out.time_to_breach_s is not None
    assert predicted_out.containment_heading_rad == pytest.approx(
        math.atan2(200.0 - 430.0, 200.0 - 300.0)
    )

    breach = monitor.update(_nav((600.0, 200.0, -60.0)))
    assert breach.status == "BREACH"
    assert breach.action == "CONTAINMENT_REQUIRED"
    assert breach.inside is False
    assert "GEOFENCE_BREACH" in breach.flags

    altitude = monitor.update(_nav((200.0, 200.0, -10.0)))
    assert altitude.status == "BREACH"
    assert altitude.altitude_ok is False
    assert "ALTITUDE_CORRIDOR_BREACH" in altitude.flags
    assert "ALTITUDE_OUTSIDE_CORRIDOR" in altitude.flags

    invalid = monitor.update(_nav(valid=False))
    assert invalid.valid is False
    assert invalid.status == "INVALID"
    assert invalid.action == "HOLD"
    assert invalid.flags == ("NAV_INVALID",)
    assert monitor.point_inside(200.0, 200.0) is True
    assert monitor.point_inside(600.0, 200.0) is False


def test_daa_alert_levels_separation_vector_and_terrain() -> None:
    manager = DAAManager(DAAConfig())
    ownship = _nav((0.0, 0.0, -60.0), velocity=(20.0, 0.0, 0.0))
    no_traffic = manager.update(SituationalPicture(ownship=ownship))
    assert no_traffic.valid is True
    assert no_traffic.alert == "NONE"
    assert no_traffic.action == "MAINTAIN"

    # Head-on intruder at 100 m closure 40 m/s: CPA at 2.5 s, separation 0 -> WARNING.
    head_on = TrafficIntruder(
        track_id="T1",
        position_ned_m=_vec((100.0, 0.0, -60.0)),
        velocity_ned_mps=_vec((-20.0, 0.0, 0.0)),
    )
    warning = manager.update(SituationalPicture(ownship=ownship, intruders=(head_on,)))
    assert warning.alert == "WARNING"
    assert warning.action == "AVOID"
    assert warning.priority == "SAFETY"
    assert warning.min_separation_m == pytest.approx(0.0)
    assert warning.cpa_time_s == pytest.approx(2.5)
    assert warning.intruder_id == "T1"
    # Resolution is away from intruder (-north), horizontal gap 40 + 10 = 50 m,
    # vertical gap 25 m -> resolution = (-50, 0, -25), altitude recommendation +25 m.
    np.testing.assert_allclose(warning.resolution_vector_ned, _vec((-50.0, 0.0, -25.0)))
    # Heading west (pi) is wrapped to [-pi, pi) as -pi.
    assert warning.recommended_heading_rad == pytest.approx(-math.pi)
    assert warning.recommended_altitude_m == pytest.approx(85.0)

    still = _nav((0.0, 0.0, -60.0))
    advisory = manager.update(
        SituationalPicture(
            ownship=still,
            intruders=(TrafficIntruder("A", _vec((0.0, 120.0, -60.0)), np.zeros(3)),),
        )
    )
    assert advisory.alert == "ADVISORY"
    assert advisory.action == "MONITOR"
    assert advisory.min_separation_m == pytest.approx(120.0)

    corrective = manager.update(
        SituationalPicture(
            ownship=still,
            intruders=(TrafficIntruder("C", _vec((0.0, 60.0, -60.0)), np.zeros(3)),),
        )
    )
    assert corrective.alert == "CORRECTIVE"
    assert corrective.action == "AVOID"

    warning_close = manager.update(
        SituationalPicture(
            ownship=still,
            intruders=(TrafficIntruder("W", _vec((20.0, 0.0, -60.0)), np.zeros(3)),),
        )
    )
    assert warning_close.alert == "WARNING"

    # Lookahead: CPA 300 s away with closure 1 m/s is excluded (lookahead 20 s).
    far_slow = manager.update(
        SituationalPicture(
            ownship=still,
            intruders=(TrafficIntruder("F", _vec((300.0, 0.0, -60.0)), _vec((-1.0, 0.0, 0.0))),),
        )
    )
    assert far_slow.alert == "NONE"

    vertically_clear = manager.update(
        SituationalPicture(
            ownship=still,
            intruders=(TrafficIntruder("V", _vec((200.0, 0.0, -90.0)), np.zeros(3)),),
        )
    )
    assert vertically_clear.alert == "NONE"

    terrain = manager.update(
        SituationalPicture(
            ownship=still,
            terrain_clearance_m=10.0,
        )
    )
    assert terrain.alert == "WARNING"
    assert terrain.action == "CLIMB"
    assert terrain.intruder_id == "TERRAIN"
    assert terrain.recommended_altitude_m == pytest.approx(90.0)


def test_daa_degraded_latency_rate_weather_and_invalid_nav() -> None:
    manager = DAAManager(DAAConfig())
    ownship = _nav()
    degraded = manager.update(SituationalPicture(ownship=ownship, latency_s=1.0))
    assert degraded.valid is False
    assert degraded.alert == "DEGRADED"
    assert degraded.action == "HOLD"
    assert "LATENCY_EXCEEDED" in degraded.flags

    slow_rate = manager.update(SituationalPicture(ownship=ownship, update_rate_hz=1.0))
    assert slow_rate.valid is False
    assert "UPDATE_RATE_LOW" in slow_rate.flags

    weather = manager.update(SituationalPicture(ownship=ownship, weather_ok=False))
    assert weather.valid is True
    assert weather.alert == "NONE"
    assert weather.action == "MONITOR"
    assert "WEATHER_DEGRADED" in weather.flags

    invalid = manager.update(SituationalPicture(ownship=_nav(valid=False)))
    assert invalid.valid is False
    assert invalid.alert == "WARNING"
    assert invalid.action == "HOLD"
    assert invalid.flags == ("NAV_INVALID",)


def _transition_nav(
    position: tuple[float, float, float] = (0.0, 0.0, -60.0),
    velocity: tuple[float, float, float] = (20.0, 0.0, 0.0),
    *,
    valid: bool = True,
) -> NavSolution:
    return _nav(position, velocity, valid=valid)


def test_transition_nominal_hover_to_wing_and_back() -> None:
    manager = TransitionManager()
    initial = manager.update(_transition_nav(velocity=(0.0, 0.0, 0.0)), 0.0, 0.0)
    assert initial.state == "HOVER"
    assert initial.target_eta == 0.0

    manager.request("WING")
    start = manager.update(_transition_nav(velocity=(0.0, 0.0, 0.0)), 0.0, 0.0)
    assert start.state == "TRANSITION_TO_WING"
    assert start.target_eta == 1.0
    mid = manager.update(_transition_nav(), 5.0, 0.5)
    assert mid.state == "TRANSITION_TO_WING"
    assert mid.abort is False
    wing = manager.update(_transition_nav(), 14.0, 0.99)
    assert wing.state == "WING"
    assert wing.target_eta == 1.0

    manager.request("HOVER")
    descent = manager.update(_transition_nav(), 20.0, 1.0)
    assert descent.state == "TRANSITION_TO_HOVER"
    assert descent.target_eta == 0.0
    hover = manager.update(_transition_nav(velocity=(0.0, 0.0, 0.0)), 35.0, 0.01)
    assert hover.state == "HOVER"
    assert hover.target_eta == 0.0


def test_transition_abort_conditions() -> None:
    invalid = TransitionManager()
    invalid.request("WING")
    aborted = invalid.update(_transition_nav(valid=False), 0.0, 0.0)
    assert aborted.state == "ABORT_TO_HOVER"
    assert aborted.abort is True
    assert aborted.target_eta == 0.0
    assert "NAV_INVALID_ABORT" in aborted.flags
    recovered = invalid.update(_transition_nav(), 1.0, 0.0)
    assert recovered.state == "HOVER"
    assert recovered.abort is False

    low_alt = TransitionManager()
    low_alt.request("WING")
    blocked = low_alt.update(_transition_nav(position=(0.0, 0.0, -20.0)), 0.0, 0.0)
    assert blocked.state == "HOVER"
    assert blocked.target_eta == 0.0
    assert "TRANSITION_ALTITUDE_LOW" in blocked.flags

    health = TransitionManager()
    health.request("WING")
    start = health.update(_transition_nav(velocity=(0.0, 0.0, 0.0)), 0.0, 0.0)
    assert start.state == "TRANSITION_TO_WING"
    health_abort = health.update(_transition_nav(), 1.0, 0.1, health_ok=False)
    assert health_abort.abort is True
    assert "HEALTH_OR_THRUST_ABORT" in health_abort.flags

    health_hover = TransitionManager()
    health_hover.request("WING")
    hold = health_hover.update(_transition_nav(velocity=(0.0, 0.0, 0.0)), 0.0, 0.0, health_ok=False)
    assert hold.state == "HOVER"
    assert hold.abort is False
    assert hold.target_eta == 0.0
    assert "HEALTH_HOLD" in hold.flags

    altitude_loss = TransitionManager()
    altitude_loss.request("WING")
    altitude_loss.update(_transition_nav(velocity=(0.0, 0.0, 0.0)), 0.0, 0.0)
    loss = altitude_loss.update(_transition_nav(position=(0.0, 0.0, -50.0)), 2.0, 0.2)
    assert loss.abort is True
    assert "TRANSITION_ALTITUDE_LOSS" in loss.flags

    low_speed = TransitionManager()
    low_speed.request("WING")
    low_speed.update(_transition_nav(velocity=(0.0, 0.0, 0.0)), 0.0, 0.0)
    slow = low_speed.update(_transition_nav(velocity=(8.0, 0.0, 0.0)), 2.0, 0.7)
    assert slow.abort is True
    assert "TRANSITION_AIRSPEED_LOW" in slow.flags

    high_speed = TransitionManager()
    high_speed.request("WING")
    high_speed.update(_transition_nav(velocity=(0.0, 0.0, 0.0)), 0.0, 0.0)
    fast = high_speed.update(_transition_nav(velocity=(31.5, 0.0, 0.0)), 2.0, 0.3)
    assert fast.abort is True
    assert "TRANSITION_AIRSPEED_HIGH" in fast.flags

    tolerance = TransitionManager()
    tolerance.request("WING")
    tolerance.update(_transition_nav(velocity=(0.0, 0.0, 0.0)), 0.0, 0.0)
    near_limit = tolerance.update(_transition_nav(velocity=(30.2, 0.0, 0.0)), 2.0, 0.3)
    assert near_limit.abort is False

    vertical = TransitionManager()
    vertical.request("WING")
    vertical.update(_transition_nav(velocity=(0.0, 0.0, 0.0)), 0.0, 0.0)
    rate = vertical.update(_transition_nav(velocity=(20.0, 0.0, -5.0)), 2.0, 0.3)
    assert rate.abort is True
    assert "TRANSITION_VERTICAL_RATE" in rate.flags

    timeout = TransitionManager()
    timeout.request("WING")
    timeout.update(_transition_nav(velocity=(0.0, 0.0, 0.0)), 0.0, 0.0)
    expired = timeout.update(_transition_nav(), 26.0, 0.5)
    assert expired.abort is True
    assert "TRANSITION_TIMEOUT" in expired.flags


def test_transition_wing_to_hover_safe_recovery() -> None:
    def to_wing(manager: TransitionManager) -> None:
        manager.request("WING")
        manager.update(_transition_nav(velocity=(0.0, 0.0, 0.0)), 0.0, 0.0)
        state = manager.update(_transition_nav(), 10.0, 0.99)
        assert state.state == "WING"

    loss = TransitionManager()
    to_wing(loss)
    loss.request("HOVER")
    loss.update(_transition_nav(), 20.0, 1.0)
    recovered = loss.update(_transition_nav(position=(0.0, 0.0, -50.0)), 22.0, 0.9)
    assert recovered.state == "SAFE_WING_RECOVERY"
    assert recovered.safe_recovery is True
    assert recovered.target_eta == 1.0
    assert "WING_TO_HOVER_ALTITUDE_LOSS" in recovered.flags
    wing_again = loss.update(_transition_nav(), 30.0, 0.99)
    assert wing_again.state == "WING"

    slow = TransitionManager()
    to_wing(slow)
    slow.request("HOVER")
    slow.update(_transition_nav(), 20.0, 1.0)
    slow_recovery = slow.update(_transition_nav(velocity=(8.0, 0.0, 0.0)), 22.0, 0.5)
    assert slow_recovery.safe_recovery is True
    assert "WING_TO_HOVER_AIRSPEED_LOW" in slow_recovery.flags

    timeout = TransitionManager()
    to_wing(timeout)
    timeout.request("HOVER")
    timeout.update(_transition_nav(), 20.0, 1.0)
    late = timeout.update(_transition_nav(), 46.0, 0.5)
    assert late.safe_recovery is True
    assert "WING_TO_HOVER_TIMEOUT" in late.flags

    # Invalid nav always aborts even during safe-wing recovery.
    invalid = TransitionManager()
    to_wing(invalid)
    invalid.request("HOVER")
    invalid.update(_transition_nav(), 20.0, 1.0)
    invalid.update(_transition_nav(position=(0.0, 0.0, -50.0)), 22.0, 0.9)
    assert invalid.update(_transition_nav(valid=False), 23.0, 0.9).abort is True


def test_landing_continue_and_touchdown_telemetry() -> None:
    manager = LandingManager(LandingConfig())
    site = _good_site()
    # 250 m before the pad on the 6 deg glide path: desired altitude = 250*tan(6 deg).
    glide_alt = 250.0 * math.tan(math.radians(6.0))
    approach = manager.update(
        _nav((60.0 - 250.0, 30.0, -glide_alt), confidence=0.99),
        site,
        time_s=10.0,
        wind_speed_mps=2.0,
        gust_mps=1.0,
    )
    assert approach.valid is True
    assert approach.decision == "CONTINUE"
    assert approach.precision_lock is True
    assert approach.pad_scan_clear is True
    assert approach.wind_ok is True
    assert approach.gust_ok is True
    assert approach.lateral_deviation_m == pytest.approx(0.0, abs=1e-9)
    assert approach.glide_slope_deviation_m == pytest.approx(0.0, abs=1e-9)
    assert approach.desired_altitude_m == pytest.approx(glide_alt)
    assert approach.desired_speed_mps == pytest.approx(6.0)
    assert approach.gear_command == "DOWN"
    assert approach.flaps_command == "APPROACH"
    assert approach.brake_command == "OFF"
    assert approach.telemetry.touchdown is False

    # At the pad, 0.75 m altitude, gentle descent and near-zero horizontal speed.
    touchdown = manager.update(
        _nav((60.0, 30.0, -0.75), velocity=(0.05, 0.0, -0.5), confidence=0.99),
        site,
        time_s=30.0,
        wind_speed_mps=2.0,
        gust_mps=1.0,
    )
    assert touchdown.decision == "LAND"
    assert touchdown.precision_lock is True
    assert touchdown.brake_command == "ON"
    assert touchdown.telemetry.touchdown is True
    assert touchdown.telemetry.status == "TOUCHDOWN_OK"
    assert touchdown.telemetry.time_s == pytest.approx(30.0)
    assert touchdown.telemetry.vertical_speed_mps == pytest.approx(0.5)
    assert touchdown.telemetry.horizontal_speed_mps == pytest.approx(0.05)
    assert touchdown.telemetry.position_error_m == pytest.approx(0.0, abs=1e-9)
    assert touchdown.telemetry.confidence is not None and touchdown.telemetry.confidence > 0.75
    payload = touchdown.as_dict()
    assert "release_command" not in payload
    assert "cargo_release" not in payload
    assert payload["telemetry"] is not None


def test_landing_hard_touchdown_go_around_wind_occupancy_divert_and_nav_invalid() -> None:
    site = _good_site()
    hard = LandingManager(LandingConfig()).update(
        _nav((60.0, 30.0, -0.75), velocity=(0.0, 0.0, 2.0)),
        site,
        time_s=5.0,
        wind_speed_mps=1.0,
        gust_mps=0.5,
    )
    assert hard.telemetry.touchdown is False
    assert hard.telemetry.status == "HARD_TOUCHDOWN_OR_ABORT"
    assert hard.brake_command == "OFF"

    occupied_site = LandingSiteStatus(
        site_id="PAD-A",
        friendly=True,
        rtk_ok=True,
        marker_ok=True,
        occupancy_clear=False,
        obstacle_clear=True,
        wind_ok=True,
        gust_ok=True,
        operator_confirmed=True,
        confidence=0.95,
    )
    occupied = LandingManager(LandingConfig()).update(
        _nav((60.0, 30.0, -10.0), velocity=(0.0, 0.0, -0.5)),
        occupied_site,
        time_s=5.0,
        wind_speed_mps=1.0,
        gust_mps=0.5,
    )
    assert occupied.pad_scan_clear is False
    assert occupied.precision_lock is False
    assert occupied.decision == "GO_AROUND"
    assert occupied.go_around is True
    assert "PAD_OCCUPIED" in occupied.flags
    assert occupied.desired_altitude_m == pytest.approx(30.0)

    windy = LandingManager(LandingConfig()).update(
        _nav((60.0, 30.0, -10.0), velocity=(0.0, 0.0, -0.5)),
        site,
        time_s=5.0,
        wind_speed_mps=10.0,
        gust_mps=5.0,
    )
    assert windy.wind_ok is False
    assert windy.gust_ok is False
    assert windy.precision_lock is False
    assert windy.decision == "GO_AROUND"
    assert "WIND_LIMIT_EXCEEDED" in windy.flags
    assert "GUST_LIMIT_EXCEEDED" in windy.flags

    unfriendly_site = LandingSiteStatus(
        site_id="PAD-X",
        friendly=False,
        rtk_ok=True,
        marker_ok=True,
        occupancy_clear=True,
        obstacle_clear=True,
        wind_ok=True,
        gust_ok=True,
        operator_confirmed=True,
        confidence=0.4,
    )
    divert_config = LandingConfig(divert_available=True, alternate_ned_m=(120.0, 80.0))
    divert = LandingManager(divert_config).update(
        _nav((60.0, 30.0, -40.0)),
        unfriendly_site,
        time_s=5.0,
        wind_speed_mps=1.0,
        gust_mps=0.5,
    )
    assert divert.decision == "DIVERT"
    assert divert.divert is True
    assert "SITE_NOT_FRIENDLY" in divert.flags
    assert divert.desired_heading_rad == pytest.approx(math.atan2(80.0 - 30.0, 120.0 - 60.0))
    assert divert.desired_altitude_m == pytest.approx(40.0)

    # Divert is not available -> fail closed via go-around rather than landing.
    no_divert = LandingManager(LandingConfig(divert_available=False)).update(
        _nav((60.0, 30.0, -40.0)),
        unfriendly_site,
        time_s=5.0,
        wind_speed_mps=1.0,
        gust_mps=0.5,
    )
    assert no_divert.go_around is True
    assert "SITE_NOT_FRIENDLY" in no_divert.flags

    invalid = LandingManager(LandingConfig()).update(
        _nav(valid=False),
        site,
        time_s=5.0,
        wind_speed_mps=1.0,
        gust_mps=0.5,
    )
    assert invalid.valid is False
    assert invalid.decision == "GO_AROUND"
    assert invalid.precision_lock is False
    assert "NAV_INVALID" in invalid.flags

    lateral = LandingManager(LandingConfig()).update(
        _nav((60.0, 40.0, -10.0)),
        site,
        time_s=5.0,
        wind_speed_mps=1.0,
        gust_mps=0.5,
    )
    assert abs(lateral.lateral_deviation_m) == pytest.approx(10.0)
    assert lateral.decision == "GO_AROUND"
    assert "LATERAL_DEVIATION_HIGH" in lateral.flags

    with pytest.raises(ValueError):
        LandingConfig(commit_altitude_m=0.5, touchdown_altitude_m=0.8)
    with pytest.raises(ValueError):
        LandingConfig(max_wind_mps=-1.0)
    with pytest.raises(ValueError):
        LandingConfig(pad_radius_m=-1.0)


def test_geofence_point_inside_is_winding_order_independent() -> None:
    polygon = ((-42.0, -18.0), (47.0, 7.0), (22.0, 47.0), (-35.0, 13.0))
    inside_point = (0.0, 23.0)
    outside_point = (60.0, 23.0)
    for vertices in (polygon, tuple(reversed(polygon))):
        monitor = GeofenceMonitor(GeofenceConfig(polygon_ned_m=vertices))
        assert monitor.point_inside(*inside_point) is True
        assert monitor.point_inside(*outside_point) is False


def test_daa_vertical_escape_moves_away_from_intruder() -> None:
    manager = DAAManager(DAAConfig())
    ownship = _nav((0.0, 0.0, -60.0))
    above = manager.update(
        SituationalPicture(
            ownship=ownship,
            intruders=(TrafficIntruder("ABOVE", _vec((0.0, 0.0, -70.0)), np.zeros(3)),),
        )
    )
    # Intruder 10 m above: descend (+z in NED) by the 15 m vertical gap.
    assert above.alert == "WARNING"
    assert above.resolution_vector_ned[2] == pytest.approx(15.0)
    assert above.recommended_altitude_m == pytest.approx(45.0)

    below = manager.update(
        SituationalPicture(
            ownship=ownship,
            intruders=(TrafficIntruder("BELOW", _vec((0.0, 0.0, -50.0)), np.zeros(3)),),
        )
    )
    # Intruder 10 m below: climb (-z in NED) by the 15 m vertical gap.
    assert below.alert == "WARNING"
    assert below.resolution_vector_ned[2] == pytest.approx(-15.0)
    assert below.recommended_altitude_m == pytest.approx(75.0)


def test_landing_requires_pad_capture_before_committing() -> None:
    manager = LandingManager(LandingConfig())
    site = _good_site()
    # On the glide path 76 m short of the pad: altitude is below the commit
    # altitude, but the aircraft is not over the pad and must keep approaching.
    glide_alt = 76.0 * math.tan(math.radians(6.0))
    assert glide_alt < 8.0
    far = manager.update(
        _nav((60.0 - 76.0, 30.0, -glide_alt), confidence=0.99),
        site,
        time_s=10.0,
        wind_speed_mps=2.0,
        gust_mps=1.0,
    )
    assert far.horizontal_distance_m == pytest.approx(76.0)
    assert far.decision == "CONTINUE"
    assert far.desired_speed_mps == pytest.approx(6.0)

    over_pad = manager.update(
        _nav((60.0, 30.0, -2.0), confidence=0.99),
        site,
        time_s=20.0,
        wind_speed_mps=2.0,
        gust_mps=1.0,
    )
    assert over_pad.decision == "LAND"
    assert over_pad.desired_speed_mps == 0.0


def test_transition_cross_request_reverses_instead_of_deadlocking() -> None:
    manager = TransitionManager()
    manager.request("WING")
    manager.update(_transition_nav(velocity=(0.0, 0.0, 0.0)), 0.0, 0.0)
    assert manager.update(_transition_nav(), 5.0, 0.5).state == "TRANSITION_TO_WING"

    manager.request("HOVER")
    reversed_to_hover = manager.update(_transition_nav(), 6.0, 0.5)
    assert reversed_to_hover.state == "TRANSITION_TO_HOVER"
    assert reversed_to_hover.target_eta == 0.0
    assert "TRANSITION_REQUEST_REVERSED" in reversed_to_hover.flags
    hover = manager.update(_transition_nav(velocity=(0.0, 0.0, 0.0)), 7.0, 0.01)
    assert hover.state == "HOVER"

    # Reverse a hover transition back to wing; eta still resolves the state.
    manager.request("WING")
    started = manager.update(_transition_nav(velocity=(0.0, 0.0, 0.0)), 8.0, 0.02)
    assert started.state == "TRANSITION_TO_WING"
    manager.update(_transition_nav(), 9.0, 0.3)
    manager.request("HOVER")
    manager.update(_transition_nav(), 10.0, 0.3)
    manager.request("WING")
    resolved = manager.update(_transition_nav(), 11.0, 0.99)
    assert resolved.state == "WING"
    assert resolved.target_eta == 1.0
