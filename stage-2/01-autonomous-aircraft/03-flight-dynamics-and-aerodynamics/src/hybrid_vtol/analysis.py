"""Trim calculations and scenario metric extraction for P3 evidence."""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np

from .aero import density
from .params import VehicleParams
from .simulation import SimulationResult


@dataclass(frozen=True)
class HoverTrim:
    mass_kg: float
    weight_n: float
    vtol_thrust_n: float
    thrust_margin_n: float
    thrust_fraction: float


@dataclass(frozen=True)
class WingTrim:
    airspeed_mps: float
    altitude_m: float
    rho_kgpm3: float
    qbar_pa: float
    lift_coefficient: float
    alpha_deg: float
    drag_coefficient: float
    lift_n: float
    drag_n: float
    required_forward_thrust_n: float
    lift_to_drag: float
    elevator_trim_deg: float
    vtol_thrust_n: float


def hover_trim(params: VehicleParams) -> HoverTrim:
    mass = params.total_mass_kg
    weight = mass * params.gravity_mps2
    return HoverTrim(
        mass_kg=mass,
        weight_n=weight,
        vtol_thrust_n=weight,
        thrust_margin_n=params.max_thrust_vtol_n - weight,
        thrust_fraction=weight / params.max_thrust_vtol_n,
    )


def wing_trim(
    params: VehicleParams, airspeed_mps: float = 22.0, altitude_m: float = 60.0
) -> WingTrim:
    rho = density(altitude_m, params)
    qbar = 0.5 * rho * airspeed_mps * airspeed_mps
    weight = params.total_mass_kg * params.gravity_mps2
    cl = weight / (qbar * params.wing_area_m2)
    alpha = (cl - params.cl0) / params.cl_alpha
    cd = params.cd0 + params.cd_k * cl * cl
    lift = qbar * params.wing_area_m2 * cl
    drag = qbar * params.wing_area_m2 * cd
    elevator = -(params.cm0 + params.cm_alpha * alpha) / params.cm_de
    max_deflection = params.max_surface_deflection_rad
    elevator_clamped = float(np.clip(elevator, -max_deflection, max_deflection))
    return WingTrim(
        airspeed_mps=airspeed_mps,
        altitude_m=altitude_m,
        rho_kgpm3=rho,
        qbar_pa=qbar,
        lift_coefficient=cl,
        alpha_deg=float(np.degrees(alpha)),
        drag_coefficient=cd,
        lift_n=lift,
        drag_n=drag,
        required_forward_thrust_n=drag,
        lift_to_drag=cl / cd,
        elevator_trim_deg=float(np.degrees(elevator_clamped)),
        vtol_thrust_n=0.0,
    )


@dataclass(frozen=True)
class ScenarioMetrics:
    duration_s: float
    final_altitude_m: float
    min_altitude_m: float
    max_altitude_m: float
    max_altitude_deviation_from_target_m: float
    final_forward_speed_mps: float
    max_forward_speed_mps: float
    max_abs_pitch_deg: float
    max_abs_roll_deg: float
    final_vtol_thrust_n: float
    final_forward_thrust_n: float
    final_mass_kg: float
    released: bool
    release_time_applied_s: float | None
    post_release_max_altitude_deviation_m: float | None
    post_release_final_altitude_deviation_m: float | None
    horizontal_drift_m: float

    def as_dict(self) -> dict[str, object]:
        return asdict(self)


def scenario_metrics(result: SimulationResult, target_altitude_m: float) -> ScenarioMetrics:
    altitude = result.altitude_m
    post_dev: float | None = None
    post_final: float | None = None
    if result.released and result.release_time_applied_s is not None:
        release_index = int(
            np.searchsorted(result.time_s, result.release_time_applied_s, side="left")
        )
        release_index = min(release_index, len(result.time_s) - 1)
        altitude_at_release = float(altitude[release_index])
        post_dev = float(np.max(np.abs(altitude[release_index:] - altitude_at_release)))
        post_final = float(altitude[-1] - altitude_at_release)
    horizontal = np.hypot(result.position_ned_m[:, 0], result.position_ned_m[:, 1])
    return ScenarioMetrics(
        duration_s=float(result.time_s[-1]),
        final_altitude_m=float(altitude[-1]),
        min_altitude_m=float(altitude.min()),
        max_altitude_m=float(altitude.max()),
        max_altitude_deviation_from_target_m=float(np.max(np.abs(altitude - target_altitude_m))),
        final_forward_speed_mps=float(result.forward_speed_mps[-1]),
        max_forward_speed_mps=float(result.forward_speed_mps.max()),
        max_abs_pitch_deg=float(np.degrees(np.max(np.abs(result.euler_rad[:, 1])))),
        max_abs_roll_deg=float(np.degrees(np.max(np.abs(result.euler_rad[:, 0])))),
        final_vtol_thrust_n=float(result.thrust_vtol_n[-1]),
        final_forward_thrust_n=float(result.thrust_forward_n[-1]),
        final_mass_kg=float(result.mass_kg[-1]),
        released=bool(result.released),
        release_time_applied_s=result.release_time_applied_s,
        post_release_max_altitude_deviation_m=post_dev,
        post_release_final_altitude_deviation_m=post_final,
        horizontal_drift_m=float(horizontal.max()),
    )
