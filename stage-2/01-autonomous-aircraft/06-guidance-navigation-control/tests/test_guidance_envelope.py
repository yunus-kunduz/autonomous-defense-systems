"""P6 guidance, envelope protection, and inner-loop/control-allocation tests."""

from __future__ import annotations

import math

import numpy as np
import pytest
from hybrid_vtol.model import AircraftState, ControlInputs
from hybrid_vtol.params import VehicleParams
from numpy.typing import NDArray

from gnc_fms import (
    ControlAllocator,
    EnvelopeProtector,
    FlightEnvelope,
    GuidanceConfig,
    HoverController,
    NavSolution,
    RouteGuidance,
    Waypoint,
    WingController,
    blend_thrust,
    leg_errors,
    position_hold_command,
    trajectory_errors,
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


def test_leg_errors_and_nearest_leg_trajectory_error() -> None:
    start = _vec((0.0, 0.0, 0.0))
    end = _vec((300.0, 400.0, 0.0))
    along, cross = leg_errors(_vec((120.0, 100.0, 0.0)), start, end)
    # Leg unit vector is (0.6, 0.8): along = 120*0.6 + 100*0.8 = 152,
    # cross = 0.6*100 - 0.8*120 = -36 (left of leg).
    assert along == pytest.approx(152.0)
    assert cross == pytest.approx(-36.0)
    assert leg_errors(_vec((1.0, 2.0, 0.0)), start, start) == (0.0, 0.0)

    waypoints = (
        Waypoint("WP1", 300.0, 0.0, 60.0, 20.0),
        Waypoint("WP2", 300.0, 400.0, 60.0, 20.0),
    )
    positions = np.array(
        [[312.0, 12.0, -60.0], [300.0, 200.0, -60.0], [280.0, 400.0, -60.0]],
        dtype=np.float64,
    )
    errors = trajectory_errors(positions, waypoints)
    assert errors.shape == (3,)
    assert errors[0] == pytest.approx(12.0)
    assert errors[1] == pytest.approx(0.0)
    assert errors[2] == pytest.approx(20.0)
    with pytest.raises(ValueError):
        trajectory_errors(np.zeros((3, 2)), waypoints)


def test_route_guidance_cross_track_correction_and_sequencing() -> None:
    waypoints = (
        Waypoint("WP1", 300.0, 0.0, 60.0, 20.0),
        Waypoint("WP2", 300.0, 300.0, 80.0, 18.0),
    )
    guidance = RouteGuidance(waypoints)
    guidance.update(_nav((0.0, 0.0, -60.0), heading=0.0), 0.0)
    command = guidance.update(_nav((100.0, 20.0, -60.0), heading=0.0), 1.0)
    assert command.valid
    assert command.active_waypoint_id == "WP1"
    assert command.active_leg_index == 0
    # cross-track +20 m, gain 0.02, speed 20 -> correction atan(0.4/20).
    correction = math.atan2(0.02 * 20.0, 20.0)
    assert command.cross_track_error_m == pytest.approx(20.0)
    assert command.desired_heading_rad == pytest.approx(-correction)
    assert command.heading_error_rad == pytest.approx(-correction)
    assert command.desired_altitude_m == pytest.approx(60.0)
    assert command.desired_speed_mps == pytest.approx(20.0)
    assert command.mission_complete is False
    assert command.replan_required is False

    # Entering the 120 m waypoint radius sequences to WP2.
    sequencing = guidance.update(_nav((200.0, 0.0, -60.0), heading=0.0), 5.0)
    assert sequencing.waypoint_reached is True
    assert sequencing.active_waypoint_id == "WP2"
    assert sequencing.active_leg_index == 1
    assert sequencing.desired_altitude_m == pytest.approx(80.0)

    complete = guidance.update(_nav((300.0, 290.0, -60.0), heading=math.pi / 2), 20.0)
    assert complete.waypoint_reached is True
    assert complete.mission_complete is True
    assert complete.desired_speed_mps == 0.0


def test_route_guidance_nav_invalid_and_flags() -> None:
    waypoints = (Waypoint("WP1", 500.0, 0.0, 60.0, 20.0),)
    guidance = RouteGuidance(waypoints)
    invalid = guidance.update(_nav((100.0, 200.0, -60.0), valid=False), 1.0)
    assert invalid.valid is False
    assert invalid.desired_speed_mps == 0.0
    assert invalid.replan_required is True
    assert invalid.flags == ("NAV_INVALID",)

    # Heading error beyond 65 deg and large cross-track both flag replanning.
    guidance.reset()
    guidance.update(_nav((0.0, 0.0, -60.0), heading=0.0), 0.0)
    flagged = guidance.update(_nav((100.0, 200.0, -60.0), heading=math.pi), 1.0)
    assert "CROSS_TRACK_EXCEEDED" in flagged.flags
    assert "HEADING_ERROR_EXCEEDED" in flagged.flags
    assert flagged.replan_required is True


def test_route_guidance_eta_and_required_speed_flags() -> None:
    waypoint = Waypoint("WP1", 0.0, 400.0, 60.0, 20.0, required_time_s=30.0)
    guidance = RouteGuidance((waypoint,), GuidanceConfig(cross_track_limit_m=500.0))
    # t=5, distance 400, remaining 25 s -> required speed 16 m/s (in bounds).
    on_time = guidance.update(_nav((0.0, 0.0, -60.0), velocity=(0.0, 16.0, 0.0)), 5.0)
    assert on_time.required_speed_mps == pytest.approx(16.0)
    assert on_time.eta_deviation_s == pytest.approx(0.0, abs=1e-9)
    assert "ETA_DEVIATION_EXCEEDED" not in on_time.flags
    assert "REQUIRED_SPEED_OUT_OF_BOUNDS" not in on_time.flags

    # Slower ground speed misses ETA and required speed stays in bounds.
    guidance.reset()
    late = guidance.update(_nav((0.0, 0.0, -60.0), velocity=(0.0, 5.0, 0.0)), 5.0)
    assert late.required_speed_mps == pytest.approx(16.0)
    # Current speed is floored at GuidanceConfig.min_speed_mps = 6 m/s for ETA:
    # 5 + 400/6 - 30 = 41.6667 s.
    assert late.eta_deviation_s == pytest.approx(5.0 + 400.0 / 6.0 - 30.0)
    assert "ETA_DEVIATION_EXCEEDED" in late.flags

    # Tight required time makes the required speed exceed 30 m/s.
    guidance = RouteGuidance(
        (Waypoint("WP1", 0.0, 400.0, 60.0, 20.0, required_time_s=10.0),),
        GuidanceConfig(cross_track_limit_m=500.0),
    )
    too_fast = guidance.update(_nav((0.0, 0.0, -60.0)), 5.0)
    assert too_fast.required_speed_mps == pytest.approx(80.0)
    assert "REQUIRED_SPEED_OUT_OF_BOUNDS" in too_fast.flags


def test_position_hold_command_modes() -> None:
    target = _vec((30.0, 40.0, -40.0))
    invalid = position_hold_command(_nav(valid=False), target)
    assert invalid.valid is False
    assert invalid.desired_speed_mps == 0.0
    assert invalid.flags == ("NAV_INVALID",)

    far = position_hold_command(_nav((0.0, 0.0, -40.0)), target)
    assert far.valid is True
    assert far.horizontal_error_m == pytest.approx(50.0)
    # 0.25 * 50 = 12.5 m/s, clipped to max_speed 5 m/s.
    assert far.desired_speed_mps == pytest.approx(5.0)
    assert far.desired_heading_rad == pytest.approx(math.atan2(40.0, 30.0))

    near = position_hold_command(_nav((29.9, 40.0, -40.0)), target, heading_hold_rad=1.25)
    assert near.valid is True
    assert near.desired_speed_mps == 0.0
    assert near.desired_heading_rad == pytest.approx(1.25)
    assert near.horizontal_error_m == pytest.approx(0.1)


def test_envelope_clamps_commands_and_reports_corridor_flags() -> None:
    protector = EnvelopeProtector()
    limited = protector.limit(_nav(), 200.0, 50.0, 4.0 * math.pi)
    assert limited.active is True
    assert limited.valid is True
    assert limited.limited_altitude_m == pytest.approx(120.0)
    assert limited.limited_speed_mps == pytest.approx(30.0)
    assert limited.limited_heading_rad == pytest.approx(0.0)
    assert "ALTITUDE_LIMITED" in limited.flags
    assert "SPEED_LIMITED" in limited.flags

    corridor = protector.limit(_nav(), 5.0, 10.0, 0.0, altitude_corridor=(20.0, 80.0))
    assert corridor.limited_altitude_m == pytest.approx(20.0)
    assert corridor.active is True

    landing_corridor = protector.limit(_nav(), 0.5, 0.0, 0.0, altitude_corridor=(0.0, 120.0))
    assert landing_corridor.limited_altitude_m == pytest.approx(0.5)
    assert landing_corridor.active is False

    invalid_corridor = protector.limit(_nav(), 50.0, 10.0, 0.0, altitude_corridor=(80.0, 20.0))
    assert "CORRIDOR_INVALID" in invalid_corridor.flags
    assert invalid_corridor.limited_altitude_m == pytest.approx(80.0)

    invalid_nav = protector.limit(_nav(valid=False), 60.0, 10.0, 0.0)
    assert invalid_nav.valid is False
    assert invalid_nav.active is True
    assert invalid_nav.limited_speed_mps == 0.0
    assert "NAV_INVALID" in invalid_nav.flags


def test_envelope_state_violation_flags() -> None:
    protector = EnvelopeProtector(FlightEnvelope())
    low_fast = protector.limit(
        _nav(
            position=(0.0, 0.0, -5.0),
            velocity=(35.0, 0.0, -5.0),
            uncertainty=30.0,
        ),
        50.0,
        10.0,
        0.0,
    )
    assert "ALTITUDE_LOW" in low_fast.flags
    assert "OVERSPEED" in low_fast.flags
    assert "CLIMB_RATE_EXCEEDED" in low_fast.flags
    assert "POSITION_UNCERTAINTY_HIGH" in low_fast.flags
    assert low_fast.active is True

    high_slow = protector.limit(
        _nav(position=(0.0, 0.0, -130.0), velocity=(0.0, 0.0, 4.0), heading=4.0),
        60.0,
        10.0,
        0.0,
    )
    assert "ALTITUDE_HIGH" in high_slow.flags
    assert "DESCENT_RATE_EXCEEDED" in high_slow.flags
    assert "HEADING_INVALID" in high_slow.flags


def test_transition_corridor_checks() -> None:
    protector = EnvelopeProtector()
    ok, flags = protector.transition_corridor(60.0, 20.0, 0.8)
    assert ok is True
    assert flags == ()
    ok_low, low_flags = protector.transition_corridor(60.0, 8.0, 0.8)
    assert ok_low is False
    assert low_flags == ("TRANSITION_AIRSPEED_LOW",)
    ok_high, high_flags = protector.transition_corridor(60.0, 35.0, 0.8)
    assert ok_high is False
    assert high_flags == ("TRANSITION_AIRSPEED_HIGH",)
    # Early transition (eta <= 0.60) is allowed to be below wing-borne speed.
    early_ok, early_flags = protector.transition_corridor(60.0, 8.0, 0.3)
    assert early_ok is True
    assert early_flags == ()
    low_alt_ok, low_alt_flags = protector.transition_corridor(20.0, 20.0, 0.8)
    assert low_alt_ok is False
    assert low_alt_flags == ("TRANSITION_ALTITUDE_LOW",)


def test_control_allocator_saturation_and_virtual_residual() -> None:
    allocator = ControlAllocator(max_surface_deflection_rad=0.35)
    params = VehicleParams()
    hover = allocator.allocate(_vec((20.0, -30.0, 15.0)), 0.0, 60.0, 0.0, params)
    np.testing.assert_allclose(hover.surface_deflections_rad, np.zeros(3))
    np.testing.assert_allclose(hover.virtual_moment_nm, _vec((20.0, -30.0, 15.0)))
    assert hover.saturation_flags == ()
    assert hover.surface_utilization == pytest.approx(0.0)

    large = allocator.allocate(_vec((400.0, -300.0, 2000.0)), 20.0, 60.0, 1.0, params)
    np.testing.assert_allclose(np.abs(large.surface_deflections_rad), np.full(3, 0.35))
    assert large.surface_utilization == pytest.approx(1.0)
    assert set(large.saturation_flags) == {
        "AILERON_SATURATED",
        "ELEVATOR_SATURATED",
        "RUDDER_SATURATED",
    }
    achieved = _vec((400.0, -300.0, 2000.0)) - large.virtual_moment_nm
    assert np.linalg.norm(achieved) > 0.0


def test_wing_and_hover_controllers_produce_bounded_finite_outputs() -> None:
    params = VehicleParams()
    state = AircraftState(
        position_ned_m=_vec((0.0, 0.0, -60.0)),
        velocity_body_mps=_vec((0.0, 0.0, 0.0)),
        euler_rad=np.zeros(3, dtype=np.float64),
        omega_body_rps=np.zeros(3, dtype=np.float64),
        mass_kg=params.total_mass_kg,
    )
    wing = WingController().compute(state, params, np.zeros(3), 0.0, 60.0, 22.0, 0.5)
    assert np.all(np.isfinite(wing.moment_body_nm))
    assert np.all(np.isfinite(wing.surface_deflections_rad))
    assert np.all(np.abs(wing.surface_deflections_rad) <= 0.35 + 1e-12)
    assert 0.0 <= wing.thrust_vtol_n <= params.max_thrust_vtol_n
    assert 0.0 <= wing.thrust_forward_n <= params.max_thrust_forward_n

    hover = HoverController().compute(state, params, np.zeros(3), _vec((20.0, 10.0, -40.0)), 0.0)
    assert np.all(np.isfinite(hover.moment_body_nm))
    assert np.all(np.isfinite(hover.surface_deflections_rad))
    assert 0.0 <= hover.thrust_vtol_n <= params.max_thrust_vtol_n
    assert hover.thrust_forward_n == 0.0

    previous = ControlInputs(
        thrust_forward_n=0.0,
        thrust_vtol_n=0.0,
        moment_body_nm=np.zeros(3, dtype=np.float64),
        surface_deflections_rad=np.zeros(3, dtype=np.float64),
        eta=0.0,
    )
    desired = wing
    blended = blend_thrust(previous, desired, params, 0.02)
    assert 0.0 < blended.thrust_vtol_n < desired.thrust_vtol_n
    assert blended.surface_deflections_rad is not None
    immediate_params = VehicleParams(thrust_tau_s=0.0)
    immediate = blend_thrust(previous, desired, immediate_params, 0.02)
    assert immediate.thrust_vtol_n == pytest.approx(desired.thrust_vtol_n)
    assert immediate.thrust_forward_n == pytest.approx(desired.thrust_forward_n)
