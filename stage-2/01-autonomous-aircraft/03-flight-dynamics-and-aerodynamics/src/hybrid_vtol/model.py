"""Nonlinear 6-DOF hybrid VTOL plant with body-axis force/moment inputs."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from numpy.typing import NDArray

from .aero import aero_forces_moments, air_data, rotation_body_to_ned
from .params import VehicleParams

Vec3 = NDArray[np.float64]


def _vec3(values: Vec3 | tuple[float, float, float]) -> Vec3:
    return np.array(values, dtype=float)


@dataclass
class AircraftState:
    """6-DOF rigid-body state plus current mass."""

    position_ned_m: Vec3 = field(default_factory=lambda: _vec3((0.0, 0.0, -50.0)))
    velocity_body_mps: Vec3 = field(default_factory=lambda: _vec3((0.0, 0.0, 0.0)))
    euler_rad: Vec3 = field(default_factory=lambda: _vec3((0.0, 0.0, 0.0)))
    omega_body_rps: Vec3 = field(default_factory=lambda: _vec3((0.0, 0.0, 0.0)))
    mass_kg: float = 105.0

    def copy(self) -> AircraftState:
        return AircraftState(
            position_ned_m=self.position_ned_m.copy(),
            velocity_body_mps=self.velocity_body_mps.copy(),
            euler_rad=self.euler_rad.copy(),
            omega_body_rps=self.omega_body_rps.copy(),
            mass_kg=float(self.mass_kg),
        )

    @property
    def altitude_m(self) -> float:
        return float(-self.position_ned_m[2])


@dataclass
class ControlInputs:
    """Propulsion thrusts and body-axis moments plus surface deflections."""

    thrust_forward_n: float = 0.0
    thrust_vtol_n: float = 0.0
    moment_body_nm: Vec3 = field(default_factory=lambda: _vec3((0.0, 0.0, 0.0)))
    surface_deflections_rad: Vec3 = field(default_factory=lambda: _vec3((0.0, 0.0, 0.0)))
    eta: float = 0.0


@dataclass(frozen=True)
class StateDerivative:
    position_ned_mps: Vec3
    velocity_body_mps2: Vec3
    euler_radps: Vec3
    omega_body_radps2: Vec3
    mass_kgps: float


def derivatives(
    state: AircraftState,
    controls: ControlInputs,
    params: VehicleParams,
    wind_ned_mps: Vec3,
) -> StateDerivative:
    """Nonlinear rigid-body equations in body axes with NED position kinematics."""
    rotation = rotation_body_to_ned(state.euler_rad)
    velocity_ned = rotation @ state.velocity_body_mps
    altitude = float(-state.position_ned_m[2])

    air = air_data(state.velocity_body_mps, state.euler_rad, altitude, wind_ned_mps, params)
    aero_force, aero_moment = aero_forces_moments(
        air,
        controls.surface_deflections_rad,
        state.omega_body_rps,
        controls.eta,
        params,
    )

    gravity_body = rotation.T @ _vec3((0.0, 0.0, state.mass_kg * params.gravity_mps2))
    propulsion_force = _vec3((controls.thrust_forward_n, 0.0, -controls.thrust_vtol_n))
    total_force = aero_force + gravity_body + propulsion_force
    velocity_dot = total_force / state.mass_kg - np.cross(
        state.omega_body_rps, state.velocity_body_mps
    )

    phi, theta, _psi = (float(v) for v in state.euler_rad)
    p, q, r = (float(v) for v in state.omega_body_rps)
    cos_theta = max(abs(float(np.cos(theta))), 0.05)
    euler_dot = _vec3(
        (
            p + np.tan(theta) * (q * np.sin(phi) + r * np.cos(phi)),
            q * np.cos(phi) - r * np.sin(phi),
            (q * np.sin(phi) + r * np.cos(phi)) / cos_theta,
        )
    )

    inertia = _vec3(params.inertia_for_mass(state.mass_kg))
    total_moment = aero_moment + controls.moment_body_nm
    omega_dot = (
        total_moment - np.cross(state.omega_body_rps, inertia * state.omega_body_rps)
    ) / inertia

    return StateDerivative(
        position_ned_mps=velocity_ned,
        velocity_body_mps2=velocity_dot,
        euler_radps=euler_dot,
        omega_body_radps2=omega_dot,
        mass_kgps=0.0,
    )
