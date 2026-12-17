"""Closed-loop P3 simulation harness with simple altitude/speed/attitude control."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from .aero import aero_forces_moments, air_data, rotation_body_to_ned
from .environment import WindEnvironment
from .model import AircraftState, ControlInputs, StateDerivative, derivatives
from .params import VehicleParams

Vec3 = NDArray[np.float64]


def _add_scaled(state: AircraftState, deriv: StateDerivative, scale: float) -> AircraftState:
    return AircraftState(
        position_ned_m=state.position_ned_m + scale * deriv.position_ned_mps,
        velocity_body_mps=state.velocity_body_mps + scale * deriv.velocity_body_mps2,
        euler_rad=state.euler_rad + scale * deriv.euler_radps,
        omega_body_rps=state.omega_body_rps + scale * deriv.omega_body_radps2,
        mass_kg=state.mass_kg + scale * deriv.mass_kgps,
    )


def rk4_step(
    state: AircraftState,
    controls: ControlInputs,
    params: VehicleParams,
    wind: WindEnvironment,
    time_s: float,
    dt_s: float,
) -> AircraftState:
    """Classical fourth-order Runge-Kutta step for the 6-DOF plant."""
    k1 = derivatives(state, controls, params, wind.wind_ned(time_s))
    s2 = _add_scaled(state, k1, 0.5 * dt_s)
    k2 = derivatives(s2, controls, params, wind.wind_ned(time_s + 0.5 * dt_s))
    s3 = _add_scaled(state, k2, 0.5 * dt_s)
    k3 = derivatives(s3, controls, params, wind.wind_ned(time_s + 0.5 * dt_s))
    s4 = _add_scaled(state, k3, dt_s)
    k4 = derivatives(s4, controls, params, wind.wind_ned(time_s + dt_s))
    return AircraftState(
        position_ned_m=state.position_ned_m
        + (dt_s / 6.0)
        * (
            k1.position_ned_mps
            + 2.0 * k2.position_ned_mps
            + 2.0 * k3.position_ned_mps
            + k4.position_ned_mps
        ),
        velocity_body_mps=state.velocity_body_mps
        + (dt_s / 6.0)
        * (
            k1.velocity_body_mps2
            + 2.0 * k2.velocity_body_mps2
            + 2.0 * k3.velocity_body_mps2
            + k4.velocity_body_mps2
        ),
        euler_rad=state.euler_rad
        + (dt_s / 6.0)
        * (k1.euler_radps + 2.0 * k2.euler_radps + 2.0 * k3.euler_radps + k4.euler_radps),
        omega_body_rps=state.omega_body_rps
        + (dt_s / 6.0)
        * (
            k1.omega_body_radps2
            + 2.0 * k2.omega_body_radps2
            + 2.0 * k3.omega_body_radps2
            + k4.omega_body_radps2
        ),
        mass_kg=state.mass_kg,
    )


@dataclass(frozen=True)
class FlightController:
    """Simple P3 flight controller tracking altitude, forward speed, and wings-level attitude.

    Virtual body moments are used in P3; control-surface allocation is deferred to P6.
    """

    kp_alt: float = 0.8
    kd_alt: float = 2.2
    kp_speed: float = 0.8
    k_theta: float = 0.03
    max_pitch_rad: float = 0.18
    kp_theta: float = 900.0
    kd_theta: float = 260.0
    kp_phi: float = 400.0
    kd_phi: float = 150.0
    kp_psi: float = 250.0
    kd_psi: float = 120.0
    max_moment_nm: float = 600.0

    def compute(
        self,
        state: AircraftState,
        params: VehicleParams,
        wind_ned: Vec3,
        eta: float,
        target_altitude_m: float,
        target_speed_mps: float,
    ) -> ControlInputs:
        rotation = rotation_body_to_ned(state.euler_rad)
        velocity_ned = rotation @ state.velocity_body_mps
        altitude = float(-state.position_ned_m[2])
        vz_down = float(velocity_ned[2])
        u = float(state.velocity_body_mps[0])
        phi, theta, psi = (float(v) for v in state.euler_rad)
        p, q, r = (float(v) for v in state.omega_body_rps)

        altitude_error = target_altitude_m - altitude
        # vz_down is positive downward; when rising it is negative and must damp upward acceleration.
        a_up_cmd = float(np.clip(self.kp_alt * altitude_error + self.kd_alt * vz_down, -4.0, 4.0))

        # Estimate wing lift with zero surface deflections to reduce vertical thrust feedforward.
        air = air_data(state.velocity_body_mps, state.euler_rad, altitude, wind_ned, params)
        zero_surfaces = np.zeros(3, dtype=float)
        aero_force, aero_moment = aero_forces_moments(
            air, zero_surfaces, state.omega_body_rps, eta, params
        )
        lift_estimate = float(max(-aero_force[2], 0.0))

        attitude_factor = max(float(np.cos(theta) * np.cos(phi)), 0.4)
        required_up_body = state.mass_kg * (params.gravity_mps2 + a_up_cmd) / attitude_factor
        vtol_thrust = float(
            np.clip(required_up_body - lift_estimate, 0.0, params.max_thrust_vtol_n)
        )

        speed_error = target_speed_mps - u
        theta_cmd = float(
            np.clip(-self.k_theta * speed_error, -self.max_pitch_rad, self.max_pitch_rad)
        )
        drag_estimate = float(max(-aero_force[0], 0.0))
        forward_thrust = float(
            np.clip(
                drag_estimate + state.mass_kg * self.kp_speed * speed_error,
                0.0,
                params.max_thrust_forward_n,
            )
        )

        # Feed-forward cancellation of zero-surface aero moments keeps virtual-control authority small.
        roll_moment = self.kp_phi * (0.0 - phi) - self.kd_phi * p
        pitch_moment = (
            self.kp_theta * (theta_cmd - theta) - self.kd_theta * q - float(aero_moment[1])
        )
        yaw_moment = self.kp_psi * (0.0 - psi) - self.kd_psi * r - float(aero_moment[2])
        moments = np.array(
            [
                np.clip(roll_moment, -self.max_moment_nm, self.max_moment_nm),
                np.clip(pitch_moment, -self.max_moment_nm, self.max_moment_nm),
                np.clip(yaw_moment, -self.max_moment_nm, self.max_moment_nm),
            ],
            dtype=float,
        )
        return ControlInputs(
            thrust_forward_n=forward_thrust,
            thrust_vtol_n=vtol_thrust,
            moment_body_nm=moments,
            surface_deflections_rad=zero_surfaces,
            eta=float(np.clip(eta, 0.0, 1.0)),
        )


def _blend_controls(
    previous: ControlInputs, desired: ControlInputs, params: VehicleParams, dt_s: float
) -> ControlInputs:
    if params.thrust_tau_s <= 0.0:
        alpha = 1.0
    else:
        alpha = float(1.0 - np.exp(-dt_s / params.thrust_tau_s))
    return ControlInputs(
        thrust_forward_n=previous.thrust_forward_n
        + alpha * (desired.thrust_forward_n - previous.thrust_forward_n),
        thrust_vtol_n=previous.thrust_vtol_n
        + alpha * (desired.thrust_vtol_n - previous.thrust_vtol_n),
        moment_body_nm=desired.moment_body_nm,
        surface_deflections_rad=desired.surface_deflections_rad,
        eta=desired.eta,
    )


@dataclass
class SimulationResult:
    time_s: NDArray[np.float64]
    position_ned_m: NDArray[np.float64]
    velocity_body_mps: NDArray[np.float64]
    euler_rad: NDArray[np.float64]
    omega_body_rps: NDArray[np.float64]
    mass_kg: NDArray[np.float64]
    thrust_forward_n: NDArray[np.float64]
    thrust_vtol_n: NDArray[np.float64]
    eta: NDArray[np.float64]
    release_time_applied_s: float | None
    released: bool

    @property
    def altitude_m(self) -> NDArray[np.float64]:
        return -self.position_ned_m[:, 2]

    @property
    def forward_speed_mps(self) -> NDArray[np.float64]:
        return np.asarray(self.velocity_body_mps[:, 0], dtype=float)


def simulate(
    params: VehicleParams,
    duration_s: float = 40.0,
    dt_s: float = 0.01,
    wind: WindEnvironment | None = None,
    eta_schedule: Callable[[float], float] | None = None,
    target_speed_schedule: Callable[[float], float] | None = None,
    target_altitude_schedule: Callable[[float], float] | None = None,
    release_time_s: float | None = None,
    release_mass_kg: float = 0.0,
    initial_altitude_m: float = 50.0,
    controller: FlightController | None = None,
) -> SimulationResult:
    """Run a deterministic closed-loop simulation with optional cargo release mass step."""
    environment = wind or WindEnvironment()
    controller = controller or FlightController()
    eta_fn = eta_schedule or (lambda _t: 0.0)
    speed_fn = target_speed_schedule or (lambda _t: 0.0)
    altitude_fn = target_altitude_schedule or (lambda _t: initial_altitude_m)

    state = AircraftState(
        position_ned_m=np.array([0.0, 0.0, -initial_altitude_m], dtype=float),
        velocity_body_mps=np.zeros(3, dtype=float),
        euler_rad=np.zeros(3, dtype=float),
        omega_body_rps=np.zeros(3, dtype=float),
        mass_kg=params.total_mass_kg,
    )
    initial_controls = ControlInputs(
        thrust_forward_n=0.0,
        thrust_vtol_n=params.total_mass_kg * params.gravity_mps2,
        moment_body_nm=np.zeros(3, dtype=float),
        surface_deflections_rad=np.zeros(3, dtype=float),
        eta=float(np.clip(eta_fn(0.0), 0.0, 1.0)),
    )

    steps = max(round(duration_s / dt_s), 1)
    times = np.arange(steps + 1, dtype=float) * dt_s
    position = np.zeros((steps + 1, 3), dtype=float)
    velocity = np.zeros((steps + 1, 3), dtype=float)
    euler = np.zeros((steps + 1, 3), dtype=float)
    omega = np.zeros((steps + 1, 3), dtype=float)
    mass = np.zeros(steps + 1, dtype=float)
    thrust_fwd = np.zeros(steps + 1, dtype=float)
    thrust_vtol = np.zeros(steps + 1, dtype=float)
    eta_arr = np.zeros(steps + 1, dtype=float)

    previous_controls = initial_controls
    release_applied: float | None = None
    released = False

    for index in range(steps + 1):
        time_s = float(times[index])
        if (
            release_time_s is not None
            and not released
            and release_mass_kg > 0.0
            and time_s >= release_time_s
        ):
            state.mass_kg = max(state.mass_kg - release_mass_kg, params.mass_empty_kg)
            released = True
            release_applied = time_s
        eta_now = float(np.clip(eta_fn(time_s), 0.0, 1.0))
        if index < steps:
            desired = controller.compute(
                state,
                params,
                environment.wind_ned(time_s),
                eta_now,
                float(altitude_fn(time_s)),
                float(speed_fn(time_s)),
            )
            controls = _blend_controls(previous_controls, desired, params, dt_s)
            previous_controls = controls
        else:
            controls = previous_controls

        position[index] = state.position_ned_m
        velocity[index] = state.velocity_body_mps
        euler[index] = state.euler_rad
        omega[index] = state.omega_body_rps
        mass[index] = state.mass_kg
        thrust_fwd[index] = controls.thrust_forward_n
        thrust_vtol[index] = controls.thrust_vtol_n
        eta_arr[index] = controls.eta

        if index < steps:
            state = rk4_step(state, controls, params, environment, time_s, dt_s)

    return SimulationResult(
        time_s=times,
        position_ned_m=position,
        velocity_body_mps=velocity,
        euler_rad=euler,
        omega_body_rps=omega,
        mass_kg=mass,
        thrust_forward_n=thrust_fwd,
        thrust_vtol_n=thrust_vtol,
        eta=eta_arr,
        release_time_applied_s=release_applied,
        released=released,
    )
