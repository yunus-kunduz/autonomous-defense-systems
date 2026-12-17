"""Inner-loop attitude/thrust control and control allocation on the P3 6-DOF plant."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from hybrid_vtol.aero import aero_forces_moments, air_data, density, rotation_body_to_ned
from hybrid_vtol.model import AircraftState, ControlInputs
from hybrid_vtol.params import VehicleParams

from .models import Vec3, clamp, wrap_angle, zeros3


@dataclass(frozen=True)
class AllocationResult:
    """Surface/virtual-moment split with saturation indication."""

    surface_deflections_rad: Vec3
    virtual_moment_nm: Vec3
    saturation_flags: tuple[str, ...]
    surface_utilization: float


class ControlAllocator:
    """Map desired body moments to control surfaces and virtual-moment residual.

    The reference simulation uses virtual body moments when aerodynamic control
    authority is low (hover/transition) and prioritises surfaces in wing-borne
    flight. The split is explicit so actuator saturation is observable.
    """

    def __init__(self, max_surface_deflection_rad: float = 0.35) -> None:
        self.max_surface_deflection_rad = max_surface_deflection_rad

    def allocate(
        self,
        moment_command_nm: Vec3,
        airspeed_mps: float,
        altitude_m: float,
        eta: float,
        params: VehicleParams,
    ) -> AllocationResult:
        rho = density(altitude_m, params)
        qbar_s = 0.5 * rho * max(airspeed_mps, 0.5) ** 2 * params.wing_area_m2
        eta_clamped = clamp(eta, 0.0, 1.0)
        b_roll = eta_clamped * qbar_s * params.wing_span_m * params.cl_da
        b_pitch = eta_clamped * qbar_s * params.chord_m * (-params.cm_de)
        b_yaw = eta_clamped * qbar_s * params.wing_span_m * (-params.cn_dr)
        raw = zeros3()
        if b_roll > 1e-6:
            raw[0] = float(moment_command_nm[0]) / b_roll
        if b_pitch > 1e-6:
            raw[1] = -float(moment_command_nm[1]) / b_pitch
        if b_yaw > 1e-6:
            raw[2] = -float(moment_command_nm[2]) / b_yaw
        surfaces = np.clip(raw, -self.max_surface_deflection_rad, self.max_surface_deflection_rad)
        achieved = np.array(
            [
                b_roll * float(surfaces[0]),
                -b_pitch * float(surfaces[1]),
                -b_yaw * float(surfaces[2]),
            ],
            dtype=np.float64,
        )
        residual = np.asarray(moment_command_nm, dtype=np.float64) - achieved
        flags: list[str] = []
        for name, value in zip(("aileron", "elevator", "rudder"), raw, strict=True):
            if abs(float(value)) > self.max_surface_deflection_rad + 1e-12:
                flags.append(f"{name.upper()}_SATURATED")
        utilization = float(np.max(np.abs(surfaces)) / max(self.max_surface_deflection_rad, 1e-9))
        return AllocationResult(
            surface_deflections_rad=surfaces,
            virtual_moment_nm=residual,
            saturation_flags=tuple(flags),
            surface_utilization=utilization,
        )


class WingController:
    """Altitude/speed/heading controller with coordinated-turn feedforward."""

    def __init__(self) -> None:
        self.kp_alt = 0.8
        self.kd_alt = 2.2
        self.kp_speed = 0.8
        self.k_theta = 0.03
        self.max_pitch = 0.18
        self.kp_theta = 900.0
        self.kd_theta = 260.0
        self.kp_phi = 500.0
        self.kd_phi = 180.0
        self.k_heading = 0.8
        self.max_bank = 0.43
        self.kp_yaw = 260.0
        self.max_moment = 600.0
        self.allocator = ControlAllocator()

    def compute(
        self,
        state: AircraftState,
        params: VehicleParams,
        wind_ned: Vec3,
        eta: float,
        altitude_cmd_m: float,
        speed_cmd_mps: float,
        heading_cmd_rad: float,
    ) -> ControlInputs:
        rotation = rotation_body_to_ned(state.euler_rad)
        velocity_ned = rotation @ state.velocity_body_mps
        altitude = float(-state.position_ned_m[2])
        vz_down = float(velocity_ned[2])
        u = float(state.velocity_body_mps[0])
        phi, theta, psi = (float(v) for v in state.euler_rad)
        p, q, r = (float(v) for v in state.omega_body_rps)

        altitude_error = altitude_cmd_m - altitude
        a_up = clamp(self.kp_alt * altitude_error + self.kd_alt * vz_down, -4.0, 4.0)
        air = air_data(state.velocity_body_mps, state.euler_rad, altitude, wind_ned, params)
        zero = zeros3()
        aero_force, aero_moment = aero_forces_moments(air, zero, state.omega_body_rps, eta, params)
        lift = float(max(-aero_force[2], 0.0))
        attitude_factor = max(float(np.cos(theta) * np.cos(phi)), 0.4)
        required_up = state.mass_kg * (params.gravity_mps2 + a_up) / attitude_factor
        vtol_thrust = clamp(required_up - lift, 0.0, params.max_thrust_vtol_n)

        speed_error = speed_cmd_mps - u
        theta_cmd = clamp(-self.k_theta * speed_error, -self.max_pitch, self.max_pitch)
        drag = float(max(-aero_force[0], 0.0))
        forward_thrust = clamp(
            drag + state.mass_kg * self.kp_speed * speed_error,
            0.0,
            params.max_thrust_forward_n,
        )

        heading_error = wrap_angle(heading_cmd_rad - psi)
        phi_cmd = clamp(self.k_heading * heading_error, -self.max_bank, self.max_bank)
        ground_speed = max(float(np.linalg.norm(velocity_ned)), 3.0)
        r_cmd = params.gravity_mps2 * math.tan(phi_cmd) / ground_speed
        roll_moment = self.kp_phi * (phi_cmd - phi) - self.kd_phi * p
        pitch_moment = (
            self.kp_theta * (theta_cmd - theta) - self.kd_theta * q - float(aero_moment[1])
        )
        yaw_moment = self.kp_yaw * (r_cmd - r) - float(aero_moment[2])
        moments = np.clip(
            np.array([roll_moment, pitch_moment, yaw_moment], dtype=np.float64),
            -self.max_moment,
            self.max_moment,
        )
        allocation = self.allocator.allocate(
            moments, float(air.airspeed_mps), altitude, eta, params
        )
        return ControlInputs(
            thrust_forward_n=forward_thrust,
            thrust_vtol_n=vtol_thrust,
            moment_body_nm=allocation.virtual_moment_nm,
            surface_deflections_rad=allocation.surface_deflections_rad,
            eta=clamp(eta, 0.0, 1.0),
        )


class HoverController:
    """Position/velocity-hold controller used for hover and precision landing."""

    def __init__(self) -> None:
        self.kp_pos = 0.25
        self.kd_pos = 0.8
        self.max_accel = 1.5
        self.kp_alt = 1.2
        self.kd_alt = 2.8
        self.max_att = 0.18
        self.kp_att = 900.0
        self.kd_att = 260.0
        self.kp_yaw = 300.0
        self.kd_yaw = 120.0
        self.max_moment = 600.0
        self.allocator = ControlAllocator()

    def compute(
        self,
        state: AircraftState,
        params: VehicleParams,
        wind_ned: Vec3,
        target_position_ned_m: Vec3,
        heading_cmd_rad: float = 0.0,
    ) -> ControlInputs:
        rotation = rotation_body_to_ned(state.euler_rad)
        velocity_ned = rotation @ state.velocity_body_mps
        position = state.position_ned_m
        altitude = float(-position[2])
        phi, theta, psi = (float(v) for v in state.euler_rad)
        p, q, r = (float(v) for v in state.omega_body_rps)

        error_n = float(target_position_ned_m[0] - position[0])
        error_e = float(target_position_ned_m[1] - position[1])
        accel_n = clamp(
            self.kp_pos * error_n - self.kd_pos * float(velocity_ned[0]),
            -self.max_accel,
            self.max_accel,
        )
        accel_e = clamp(
            self.kp_pos * error_e - self.kd_pos * float(velocity_ned[1]),
            -self.max_accel,
            self.max_accel,
        )
        cpsi, spsi = math.cos(psi), math.sin(psi)
        accel_x = cpsi * accel_n + spsi * accel_e
        accel_y = -spsi * accel_n + cpsi * accel_e
        theta_cmd = clamp(-math.atan2(accel_x, params.gravity_mps2), -self.max_att, self.max_att)
        phi_cmd = clamp(math.atan2(accel_y, params.gravity_mps2), -self.max_att, self.max_att)

        altitude_error = float(-target_position_ned_m[2]) - altitude
        vz_down = float(velocity_ned[2])
        a_up = clamp(self.kp_alt * altitude_error + self.kd_alt * vz_down, -2.5, 2.5)
        air = air_data(state.velocity_body_mps, state.euler_rad, altitude, wind_ned, params)
        zero = zeros3()
        aero_force, aero_moment = aero_forces_moments(air, zero, state.omega_body_rps, 0.0, params)
        lift = float(max(-aero_force[2], 0.0))
        attitude_factor = max(float(np.cos(theta) * np.cos(phi)), 0.4)
        required_up = state.mass_kg * (params.gravity_mps2 + a_up) / attitude_factor
        vtol_thrust = clamp(required_up - lift, 0.0, params.max_thrust_vtol_n)

        roll_moment = self.kp_att * (phi_cmd - phi) - self.kd_att * p
        pitch_moment = self.kp_att * (theta_cmd - theta) - self.kd_att * q - float(aero_moment[1])
        heading_error = wrap_angle(heading_cmd_rad - psi)
        yaw_moment = self.kp_yaw * heading_error - self.kd_yaw * r - float(aero_moment[2])
        moments = np.clip(
            np.array([roll_moment, pitch_moment, yaw_moment], dtype=np.float64),
            -self.max_moment,
            self.max_moment,
        )
        allocation = self.allocator.allocate(
            moments, float(air.airspeed_mps), altitude, 0.0, params
        )
        return ControlInputs(
            thrust_forward_n=0.0,
            thrust_vtol_n=vtol_thrust,
            moment_body_nm=allocation.virtual_moment_nm,
            surface_deflections_rad=allocation.surface_deflections_rad,
            eta=0.0,
        )


def blend_thrust(
    previous: ControlInputs, desired: ControlInputs, params: VehicleParams, dt_s: float
) -> ControlInputs:
    """First-order thrust lag; moments/surfaces remain direct commands."""

    if params.thrust_tau_s <= 0.0:
        alpha = 1.0
    else:
        alpha = float(1.0 - math.exp(-dt_s / params.thrust_tau_s))
    return ControlInputs(
        thrust_forward_n=previous.thrust_forward_n
        + alpha * (desired.thrust_forward_n - previous.thrust_forward_n),
        thrust_vtol_n=previous.thrust_vtol_n
        + alpha * (desired.thrust_vtol_n - previous.thrust_vtol_n),
        moment_body_nm=desired.moment_body_nm,
        surface_deflections_rad=desired.surface_deflections_rad,
        eta=desired.eta,
    )
