"""P3 plant, trim, environment, and closed-loop scenario tests."""

from __future__ import annotations

import numpy as np
from numpy.testing import assert_allclose

from hybrid_vtol import (
    AircraftState,
    ControlInputs,
    VehicleParams,
    WindEnvironment,
    derivatives,
    hover_trim,
    rotation_body_to_ned,
    scenario_metrics,
    simulate,
    wing_trim,
)


def test_rotation_body_to_ned_is_orthonormal() -> None:
    euler = np.array([0.2, -0.15, 0.7], dtype=float)
    rotation = rotation_body_to_ned(euler)
    assert_allclose(rotation.T @ rotation, np.eye(3), atol=1e-12)
    assert np.linalg.det(rotation) > 0.999999


def test_hover_trim_and_equilibrium_derivative() -> None:
    params = VehicleParams()
    trim = hover_trim(params)
    assert_allclose(trim.weight_n, params.total_mass_kg * params.gravity_mps2)
    assert_allclose(trim.vtol_thrust_n, trim.weight_n)
    assert trim.thrust_margin_n > 0.0
    assert 0.0 < trim.thrust_fraction < 1.0

    state = AircraftState(mass_kg=params.total_mass_kg)
    controls = ControlInputs(thrust_vtol_n=trim.vtol_thrust_n)
    deriv = derivatives(state, controls, params, np.zeros(3))
    assert_allclose(deriv.velocity_body_mps2, np.zeros(3), atol=1e-10)
    assert_allclose(deriv.position_ned_mps, np.zeros(3), atol=1e-12)
    assert_allclose(deriv.euler_radps, np.zeros(3), atol=1e-12)
    assert_allclose(deriv.omega_body_radps2, np.zeros(3), atol=1e-12)


def test_wing_trim_balances_weight_and_reports_controls() -> None:
    params = VehicleParams()
    trim = wing_trim(params, airspeed_mps=22.0, altitude_m=60.0)
    weight = params.total_mass_kg * params.gravity_mps2
    assert_allclose(trim.lift_n, weight, rtol=1e-12)
    assert_allclose(trim.required_forward_thrust_n, trim.drag_n)
    assert trim.lift_to_drag > 5.0
    assert (
        -params.max_surface_deflection_rad
        <= np.radians(trim.elevator_trim_deg)
        <= params.max_surface_deflection_rad
    )
    assert trim.vtol_thrust_n == 0.0


def test_hover_hold_altitude() -> None:
    params = VehicleParams()
    result = simulate(params, duration_s=30.0, dt_s=0.01)
    metrics = scenario_metrics(result, target_altitude_m=50.0)
    assert metrics.max_altitude_deviation_from_target_m < 1e-6
    assert abs(metrics.final_altitude_m - 50.0) < 1e-6
    assert abs(metrics.final_forward_speed_mps) < 1e-9
    assert not result.released


def test_cargo_release_mass_step_and_altitude_recovery() -> None:
    params = VehicleParams()
    result = simulate(
        params,
        duration_s=30.0,
        dt_s=0.01,
        release_time_s=10.0,
        release_mass_kg=params.cargo_mass_kg,
    )
    metrics = scenario_metrics(result, target_altitude_m=50.0)
    assert result.released
    assert result.release_time_applied_s == 10.0
    assert_allclose(result.mass_kg[999], 105.0)
    assert_allclose(result.mass_kg[1000], 95.0)
    assert_allclose(result.mass_kg[-1], params.mass_empty_kg)
    assert metrics.post_release_max_altitude_deviation_m is not None
    assert metrics.post_release_max_altitude_deviation_m < 0.25
    assert metrics.post_release_final_altitude_deviation_m is not None
    assert abs(metrics.post_release_final_altitude_deviation_m) < 0.01
    assert metrics.max_abs_pitch_deg < 1e-3
    assert metrics.max_abs_roll_deg < 1e-3


def test_release_simulation_is_deterministic() -> None:
    params = VehicleParams()
    first = simulate(params, duration_s=6.0, dt_s=0.01, release_time_s=2.0, release_mass_kg=10.0)
    second = simulate(params, duration_s=6.0, dt_s=0.01, release_time_s=2.0, release_mass_kg=10.0)
    assert_allclose(first.altitude_m, second.altitude_m, atol=1e-15)
    assert_allclose(first.velocity_body_mps, second.velocity_body_mps, atol=1e-15)
    assert_allclose(first.mass_kg, second.mass_kg, atol=0.0)


def test_transition_reaches_wing_borne_flight() -> None:
    params = VehicleParams()

    def eta_schedule(time_s: float) -> float:
        return float(np.clip((time_s - 12.0) / 10.0, 0.0, 1.0))

    def target_speed(time_s: float) -> float:
        return float(np.clip((time_s - 3.0) * (22.0 / 12.0), 0.0, 22.0))

    result = simulate(
        params,
        duration_s=45.0,
        dt_s=0.01,
        eta_schedule=eta_schedule,
        target_speed_schedule=target_speed,
        target_altitude_schedule=lambda _t: 60.0,
        initial_altitude_m=60.0,
    )
    metrics = scenario_metrics(result, target_altitude_m=60.0)
    assert_allclose(result.eta[-1], 1.0, atol=1e-3)
    assert 21.8 <= metrics.final_forward_speed_mps <= 22.2
    assert abs(metrics.final_altitude_m - 60.0) < 0.2
    assert metrics.max_altitude_deviation_from_target_m < 0.5
    assert metrics.max_abs_pitch_deg < 6.0
    assert metrics.max_abs_roll_deg < 0.5
    assert metrics.final_vtol_thrust_n > 0.0
    assert metrics.final_forward_thrust_n > 0.0


def test_wind_environment_is_deterministic_and_bounded() -> None:
    wind = WindEnvironment(
        base_wind_ned_mps=(3.0, -1.0, 0.0), gust_amplitude_mps=1.5, gust_frequency_hz=0.2
    )
    assert_allclose(wind.wind_ned(0.0), wind.wind_ned(0.0))
    assert_allclose(wind.wind_ned(0.0), np.array([3.0, -1.0, 0.0]))
    speeds = [wind.wind_speed_mps(t) for t in np.linspace(0.0, 20.0, 201)]
    assert max(speeds) <= float(np.hypot(3.0, -1.0)) + 1.5 * np.sqrt(1.0 + 0.35**2) + 1e-9


def test_hover_release_with_wind_holds_altitude() -> None:
    params = VehicleParams()
    wind = WindEnvironment(
        base_wind_ned_mps=(4.0, 0.0, 0.0), gust_amplitude_mps=1.0, gust_frequency_hz=0.2
    )
    result = simulate(
        params, duration_s=20.0, dt_s=0.01, wind=wind, release_time_s=10.0, release_mass_kg=10.0
    )
    metrics = scenario_metrics(result, target_altitude_m=50.0)
    assert metrics.max_altitude_deviation_from_target_m < 0.25
    assert metrics.post_release_max_altitude_deviation_m is not None
    assert metrics.post_release_max_altitude_deviation_m < 0.25
    assert metrics.max_abs_roll_deg < 1.0


def test_inertia_scales_with_mass() -> None:
    params = VehicleParams()
    full = params.inertia_for_mass(params.total_mass_kg)
    empty = params.inertia_for_mass(params.mass_empty_kg)
    assert_allclose(
        np.array(empty) / np.array(full), params.mass_empty_kg / params.total_mass_kg, rtol=1e-12
    )
    assert_allclose(full, np.array(params.inertia_ref_kgm2), rtol=1e-12)
