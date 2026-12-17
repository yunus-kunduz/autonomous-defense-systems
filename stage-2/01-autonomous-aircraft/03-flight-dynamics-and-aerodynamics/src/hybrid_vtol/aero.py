"""Atmosphere, frame transformations, and simplified hybrid-VTOL aerodynamics."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from .params import VehicleParams

Vec3 = NDArray[np.float64]
Mat3 = NDArray[np.float64]


@dataclass(frozen=True)
class AirData:
    """Air-relative flow quantities used by the aerodynamic build-up."""

    airspeed_mps: float
    alpha_rad: float
    beta_rad: float
    qbar_pa: float
    rho_kgpm3: float
    relative_velocity_body_mps: Vec3


def density(altitude_m: float, params: VehicleParams) -> float:
    """Exponential ISA-like density approximation for the P3 altitude range."""
    altitude = max(altitude_m, -500.0)
    return float(params.rho0_kgpm3 * np.exp(-altitude / params.scale_height_m))


def rotation_body_to_ned(euler_rad: Vec3) -> Mat3:
    """Rotation matrix from body (x-forward, y-right, z-down) to NED."""
    phi, theta, psi = (float(v) for v in euler_rad)
    c_phi, s_phi = np.cos(phi), np.sin(phi)
    c_th, s_th = np.cos(theta), np.sin(theta)
    c_psi, s_psi = np.cos(psi), np.sin(psi)
    return np.array(
        [
            [
                c_th * c_psi,
                s_phi * s_th * c_psi - c_phi * s_psi,
                c_phi * s_th * c_psi + s_phi * s_psi,
            ],
            [
                c_th * s_psi,
                s_phi * s_th * s_psi + c_phi * c_psi,
                c_phi * s_th * s_psi - s_phi * c_psi,
            ],
            [-s_th, s_phi * c_th, c_phi * c_th],
        ],
        dtype=float,
    )


def air_data(
    velocity_body_mps: Vec3,
    euler_rad: Vec3,
    altitude_m: float,
    wind_ned_mps: Vec3,
    params: VehicleParams,
) -> AirData:
    """Compute air-relative velocity, alpha, beta, dynamic pressure, and density."""
    rotation = rotation_body_to_ned(euler_rad)
    wind_body = rotation.T @ wind_ned_mps
    relative_velocity = velocity_body_mps - wind_body
    airspeed = float(np.linalg.norm(relative_velocity))
    u, v, w = (float(component) for component in relative_velocity)
    safe_speed = max(airspeed, 1e-3)
    alpha = float(np.arctan2(w, max(u, 1e-3)))
    beta = float(np.arcsin(np.clip(v / safe_speed, -1.0, 1.0)))
    rho = density(altitude_m, params)
    qbar = 0.5 * rho * airspeed * airspeed
    return AirData(
        airspeed_mps=airspeed,
        alpha_rad=alpha,
        beta_rad=beta,
        qbar_pa=qbar,
        rho_kgpm3=rho,
        relative_velocity_body_mps=relative_velocity,
    )


def aero_forces_moments(
    air: AirData,
    surface_deflections_rad: Vec3,
    omega_body_rps: Vec3,
    eta: float,
    params: VehicleParams,
) -> tuple[Vec3, Vec3]:
    """Blended wing/body aerodynamic force and moment in body axes.

    ``eta`` blends hover (0, negligible wing lift) to wing-borne (1, full wing).
    The P3 model is a first-order engineering build-up intended for trim and
    sensitivity studies, not a wind-tunnel-validated aerodynamic database.
    """
    aileron, elevator, rudder = (float(v) for v in surface_deflections_rad)
    eta_clamped = float(np.clip(eta, 0.0, 1.0))
    lift_coeff = eta_clamped * (
        params.cl0 + params.cl_alpha * air.alpha_rad + params.cl_elevator * elevator
    )
    drag_coeff = (
        eta_clamped * (params.cd0 + params.cd_k * lift_coeff * lift_coeff)
        + (1.0 - eta_clamped) * 1e-4
    )
    side_coeff = eta_clamped * (params.cy_beta * air.beta_rad + params.cy_rudder * rudder)

    qbar_s = air.qbar_pa * params.wing_area_m2
    aero_force = np.array(
        [-qbar_s * drag_coeff, qbar_s * side_coeff, -qbar_s * lift_coeff], dtype=float
    )

    body_drag = (
        -0.5
        * air.rho_kgpm3
        * params.body_cd
        * params.body_drag_area_m2
        * air.airspeed_mps
        * air.relative_velocity_body_mps
    )
    aero_force = aero_force + body_drag

    p, q, r = (float(component) for component in omega_body_rps)
    speed_ref = max(air.airspeed_mps, 1.0)
    qbar_s = air.qbar_pa * params.wing_area_m2
    roll_moment = (
        eta_clamped
        * qbar_s
        * params.wing_span_m
        * (
            params.cl_beta * air.beta_rad
            + params.cl_p * p * params.wing_span_m / (2.0 * speed_ref)
            + params.cl_da * aileron
        )
    )
    pitch_moment = (
        eta_clamped
        * qbar_s
        * params.chord_m
        * (
            params.cm0
            + params.cm_alpha * air.alpha_rad
            + params.cm_q * q * params.chord_m / (2.0 * speed_ref)
            + params.cm_de * elevator
        )
    )
    yaw_moment = (
        eta_clamped
        * qbar_s
        * params.wing_span_m
        * (
            params.cn_beta * air.beta_rad
            + params.cn_r * r * params.wing_span_m / (2.0 * speed_ref)
            + params.cn_dr * rudder
        )
    )
    aero_moment = np.array([roll_moment, pitch_moment, yaw_moment], dtype=float)
    return aero_force, aero_moment
