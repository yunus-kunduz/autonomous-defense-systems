#!/usr/bin/env python3
"""Run Project 02 P3 analytical reference models (stdlib only).

Generates:
  data/p3_analysis_results.json  kinematics/gait, structural, payload, tolerance, mass
  data/bom.csv                   bottom-up bill of materials and mass roll-up
  data/print_profiles.csv        print profile export from the STL manifest
  data/tolerance_stack.csv       worst-case and RSS tolerance stack results
  data/p3_traceability.csv       P3 artefact-to-requirement traceability

All results are host-side analytical/reference models. They are not FEA
software output, bench test data, environmental test data, or field evidence.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
from typing import Any, Sequence

MECH_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = MECH_DIR / "data"
EXPORTS_DIR = MECH_DIR / "exports"
PARAMETERS_PATH = DATA_DIR / "design_parameters.json"
MANIFEST_PATH = EXPORTS_DIR / "stl_manifest.json"

LEG_NAMES = ("FL", "FR", "ML", "MR", "RL", "RR")


def _deg(value: float) -> float:
    return math.degrees(value)


def _rad(value: float) -> float:
    return math.radians(value)


def _wrap_deg(value: float) -> float:
    while value > 180.0:
        value -= 360.0
    while value < -180.0:
        value += 360.0
    return value


def _polygon_margin(triangle: Sequence[tuple[float, float]], point: tuple[float, float]) -> float:
    """Signed distance from point to triangle boundary; negative if outside."""
    px, py = point

    def cross(a: tuple[float, float], b: tuple[float, float], c: tuple[float, float]) -> float:
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    signs = [cross(triangle[i], triangle[(i + 1) % 3], point) for i in range(3)]
    inside = not (any(value < -1e-9 for value in signs) and any(value > 1e-9 for value in signs))
    if not inside:
        return -min(math.hypot(px - vx, py - vy) for vx, vy in triangle)
    distances = []
    for index in range(3):
        x1, y1 = triangle[index]
        x2, y2 = triangle[(index + 1) % 3]
        length = math.hypot(x2 - x1, y2 - y1)
        if length < 1e-9:
            distances.append(math.hypot(px - x1, py - y1))
        else:
            distances.append(abs((x2 - x1) * (y1 - py) - (x1 - px) * (y2 - y1)) / length)
    return min(distances)


def _segment_distance(
    p1: tuple[float, float, float],
    q1: tuple[float, float, float],
    p2: tuple[float, float, float],
    q2: tuple[float, float, float],
) -> float:
    """Minimum distance between two 3D line segments (sampled analytic candidate set)."""
    u = tuple(q1[i] - p1[i] for i in range(3))
    v = tuple(q2[i] - p2[i] for i in range(3))
    w = tuple(p1[i] - p2[i] for i in range(3))
    a = sum(component * component for component in u)
    b = sum(u[i] * v[i] for i in range(3))
    c = sum(component * component for component in v)
    d = sum(u[i] * w[i] for i in range(3))
    e = sum(v[i] * w[i] for i in range(3))
    denominator = a * c - b * b
    candidates: list[tuple[float, float]] = [(0.0, 0.0), (0.0, 1.0), (1.0, 0.0), (1.0, 1.0)]
    if denominator > 1e-12:
        s = (b * e - c * d) / denominator
        t = (a * e - b * d) / denominator
        if 0.0 <= s <= 1.0 and 0.0 <= t <= 1.0:
            candidates.append((s, t))
    for s in (0.0, 1.0):
        if c > 1e-12:
            t = max(0.0, min(1.0, (e + s * b) / c))
            candidates.append((s, t))
    for t in (0.0, 1.0):
        if a > 1e-12:
            s = max(0.0, min(1.0, (b * t - d) / a))
            candidates.append((s, t))
    best = float("inf")
    for s, t in candidates:
        x1 = p1[0] + s * u[0] - (p2[0] + t * v[0])
        x2 = p1[1] + s * u[1] - (p2[1] + t * v[1])
        x3 = p1[2] + s * u[2] - (p2[2] + t * v[2])
        best = min(best, math.sqrt(x1 * x1 + x2 * x2 + x3 * x3))
    return best


class HexapodModel:
    def __init__(self, params: dict[str, Any]) -> None:
        kin = params["kinematics"]
        self.rc = float(kin["coxa_axis_radius_mm"])
        self.h = float(kin["coxa_axis_height_mm"])
        self.l2 = float(kin["femur_length_mm"])
        self.l3 = float(kin["tibia_length_mm"])
        self.stance_radius = float(kin["nominal_stance_radius_mm"])
        self.stride = float(kin["stride_mm"])
        self.period = float(kin["gait_period_s"])
        self.lift = float(kin["swing_lift_mm"])
        self.azimuth = {name: _rad(float(angle)) for name, angle in kin["leg_azimuth_deg"].items()}
        self.tripod_a = tuple(kin["tripod_a"])
        self.tripod_b = tuple(kin["tripod_b"])
        self.lmax = self.l2 + self.l3
        self.lmin = abs(self.l3 - self.l2)
        limits = kin["joint_limits_deg"]
        self.limits = {
            "yaw": (float(limits["coxa_yaw"][0]), float(limits["coxa_yaw"][1])),
            "femur": (float(limits["femur_pitch"][0]), float(limits["femur_pitch"][1])),
            "tibia": (float(limits["tibia_pitch"][0]), float(limits["tibia_pitch"][1])),
        }
        self.max_reach_utilisation = float(kin["max_reach_utilisation"])

    def nominal_foot(self, leg: str, radius: float | None = None) -> tuple[float, float, float]:
        radius = self.stance_radius if radius is None else radius
        alpha = self.azimuth[leg]
        return (radius * math.cos(alpha), radius * math.sin(alpha), 0.0)

    def forward_kinematics(
        self, leg: str, yaw_deg: float, femur_deg: float, tibia_deg: float
    ) -> tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]:
        alpha = self.azimuth[leg]
        direction = alpha + _rad(yaw_deg)
        hip = (self.rc * math.cos(alpha), self.rc * math.sin(alpha), self.h)
        femur = _rad(femur_deg)
        tibia = _rad(tibia_deg)
        knee_r = self.l2 * math.cos(femur)
        knee_z = self.h + self.l2 * math.sin(femur)
        foot_r = knee_r + self.l3 * math.cos(tibia)
        foot_z = knee_z + self.l3 * math.sin(tibia)
        knee = (
            hip[0] + knee_r * math.cos(direction),
            hip[1] + knee_r * math.sin(direction),
            knee_z,
        )
        foot = (
            hip[0] + foot_r * math.cos(direction),
            hip[1] + foot_r * math.sin(direction),
            foot_z,
        )
        return knee, foot, hip

    def inverse_kinematics(self, leg: str, target: tuple[float, float, float]) -> dict[str, float]:
        alpha = self.azimuth[leg]
        hip_x = self.rc * math.cos(alpha)
        hip_y = self.rc * math.sin(alpha)
        dx = target[0] - hip_x
        dy = target[1] - hip_y
        horizontal = math.hypot(dx, dy)
        yaw = _wrap_deg(_deg(math.atan2(dy, dx) - alpha))
        dz = target[2] - self.h
        distance = math.hypot(horizontal, dz)
        if distance > self.lmax + 1e-9 or distance < self.lmin - 1e-9:
            raise ValueError(f"{leg}: target unreachable distance={distance:.3f} mm")
        cos_hip = (self.l2 * self.l2 + distance * distance - self.l3 * self.l3) / (
            2.0 * self.l2 * distance
        )
        cos_hip = max(-1.0, min(1.0, cos_hip))
        hip_angle = math.atan2(dz, horizontal) + math.acos(cos_hip)
        knee_r = self.l2 * math.cos(hip_angle)
        knee_z = self.h + self.l2 * math.sin(hip_angle)
        tibia_angle = math.atan2(target[2] - knee_z, horizontal - knee_r)
        femur_deg = _deg(hip_angle)
        tibia_deg = _deg(tibia_angle)
        return {
            "yaw": yaw,
            "femur": femur_deg,
            "tibia": tibia_deg,
            "reach_utilisation": distance / self.lmax,
            "distance": distance,
            "horizontal": horizontal,
        }

    def within_limits(self, angles: dict[str, float]) -> tuple[bool, list[str]]:
        violations: list[str] = []
        for joint, key in (("yaw", "yaw"), ("femur", "femur"), ("tibia", "tibia")):
            low, high = self.limits[joint]
            value = angles[key]
            if value < low - 1e-6 or value > high + 1e-6:
                violations.append(f"{joint}={value:.2f} deg outside [{low}, {high}]")
        return not violations, violations


def _leg_torque(
    model: HexapodModel,
    leg: str,
    angles: dict[str, float],
    force: tuple[float, float, float],
    epsilon_deg: float = 1e-4,
) -> dict[str, float]:
    """Numerical Jacobian torque estimate |J^T F| at a leg posture."""
    base = model.forward_kinematics(leg, angles["yaw"], angles["femur"], angles["tibia"])[1]
    columns: list[tuple[float, float, float]] = []
    for joint in ("yaw", "femur", "tibia"):
        perturbed = dict(angles)
        perturbed[joint] += epsilon_deg
        moved = model.forward_kinematics(
            leg, perturbed["yaw"], perturbed["femur"], perturbed["tibia"]
        )[1]
        derivative = [(moved[i] - base[i]) / _rad(epsilon_deg) for i in range(3)]
        columns.append((derivative[0], derivative[1], derivative[2]))
    torques = {}
    for joint, column in zip(("yaw", "femur", "tibia"), columns):
        torques[joint] = (
            abs(column[0] * force[0] + column[1] * force[1] + column[2] * force[2]) / 1000.0
        )
    return torques


def _sample_cycle(
    model: HexapodModel,
    params: dict[str, Any],
    stride_mm: float,
    lift_mm: float,
    samples: int,
    com_offset_mm: float,
    slope_cg_shift_mm: float = 0.0,
    force_n: float = 16.4,
) -> dict[str, Any]:
    period = model.period
    stance_radius = model.stance_radius
    max_util = 0.0
    min_margin = float("inf")
    min_margin_zero = float("inf")
    violations: list[str] = []
    angle_history: dict[str, list[tuple[float, float, float]]] = {leg: [] for leg in LEG_NAMES}
    sample_data: list[dict[str, Any]] = []
    min_link_clearance = float("inf")
    torques = {"yaw": 0.0, "femur": 0.0, "tibia": 0.0}
    support_areas: list[float] = []
    offset_angles = [_rad(index * 360.0 / 36.0) for index in range(36)]

    for sample in range(samples):
        t = sample * period / samples
        phase = t / period
        if phase < 0.5:
            stance_group = model.tripod_b
        else:
            stance_group = model.tripod_a
        stance_phase = (phase % 0.5) / 0.5
        swing_phase = stance_phase
        leg_states: dict[str, dict[str, Any]] = {}
        geometry: dict[
            str,
            tuple[
                tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]
            ],
        ] = {}
        for leg in LEG_NAMES:
            alpha = model.azimuth[leg]
            nominal_x = stance_radius * math.cos(alpha)
            nominal_y = stance_radius * math.sin(alpha)
            if leg in stance_group:
                x = nominal_x + stride_mm / 2.0 - stride_mm * stance_phase
                z = 0.0
                mode = "stance"
            else:
                x = nominal_x - (stride_mm / 2.0) * math.cos(math.pi * swing_phase)
                z = lift_mm * math.sin(math.pi * swing_phase) ** 2
                mode = "swing"
            target = (x, nominal_y, z)
            angles = model.inverse_kinematics(leg, target)
            ok, problems = model.within_limits(angles)
            if not ok:
                violations.extend(f"sample {sample} {leg}: {problem}" for problem in problems)
            max_util = max(max_util, angles["reach_utilisation"])
            knee, foot, hip = model.forward_kinematics(
                leg, angles["yaw"], angles["femur"], angles["tibia"]
            )
            geometry[leg] = (hip, knee, foot)
            leg_states[leg] = {
                "mode": mode,
                "target": target,
                "angles": angles,
                "hip": hip,
                "knee": knee,
                "foot": foot,
            }
            angle_history[leg].append((angles["yaw"], angles["femur"], angles["tibia"]))
            if mode == "stance":
                # Vertical design leg load plus a 20% traction allowance for acceleration.
                force = (force_n * 0.2, 0.0, force_n)
                leg_torques = _leg_torque(model, leg, angles, force)
                for joint, value in leg_torques.items():
                    torques[joint] = max(torques[joint], value)
        stance_triangle = [
            (leg_states[leg]["foot"][0], leg_states[leg]["foot"][1]) for leg in stance_group
        ]
        area = 0.5 * abs(
            (stance_triangle[1][0] - stance_triangle[0][0])
            * (stance_triangle[2][1] - stance_triangle[0][1])
            - (stance_triangle[2][0] - stance_triangle[0][0])
            * (stance_triangle[1][1] - stance_triangle[0][1])
        )
        support_areas.append(area)
        zero_margin = _polygon_margin(stance_triangle, (0.0, 0.0))
        margin_with_offset = min(
            _polygon_margin(
                stance_triangle,
                (
                    -slope_cg_shift_mm + com_offset_mm * math.cos(angle),
                    com_offset_mm * math.sin(angle),
                ),
            )
            for angle in offset_angles
        )
        min_margin_zero = min(min_margin_zero, zero_margin)
        min_margin = min(min_margin, margin_with_offset)

        # Leg-to-leg link clearance (femur/tibia segments).
        segments = {}
        for leg in LEG_NAMES:
            hip, knee, foot = geometry[leg]
            segments[leg] = ((hip, knee), (knee, foot))
        for first_index in range(len(LEG_NAMES)):
            for second_index in range(first_index + 1, len(LEG_NAMES)):
                first = LEG_NAMES[first_index]
                second = LEG_NAMES[second_index]
                for seg_a in segments[first]:
                    for seg_b in segments[second]:
                        min_link_clearance = min(
                            min_link_clearance,
                            _segment_distance(seg_a[0], seg_a[1], seg_b[0], seg_b[1]),
                        )
        sample_data.append(
            {
                "sample": sample,
                "time_s": round(t, 5),
                "phase": round(phase, 5),
                "stance_group": "B" if phase < 0.5 else "A",
                "min_margin_mm": round(margin_with_offset, 3),
                "zero_offset_margin_mm": round(zero_margin, 3),
            }
        )

    # Joint velocities and accelerations from cyclic finite differences.
    dt = period / samples
    max_speed: dict[str, float] = {"yaw": 0.0, "femur": 0.0, "tibia": 0.0}
    max_accel: dict[str, float] = {"yaw": 0.0, "femur": 0.0, "tibia": 0.0}
    for leg in LEG_NAMES:
        history = angle_history[leg]
        for joint_index, joint in enumerate(("yaw", "femur", "tibia")):
            values = [item[joint_index] for item in history]
            velocities = []
            for index in range(samples):
                delta = _wrap_deg(values[(index + 1) % samples] - values[index])
                velocities.append(_rad(delta) / dt)
            max_speed[joint] = max(max_speed[joint], max(abs(value) for value in velocities))
            for index in range(samples):
                phase_mid = ((index + 0.5) / samples) % 0.5
                # Skip the two samples straddling stance/swing touchdown or lift-off,
                # where the piecewise reference trajectory has a velocity step.
                if phase_mid < 0.012 or phase_mid > 0.5 - 0.012:
                    continue
                accel = (velocities[(index + 1) % samples] - velocities[index]) / dt
                max_accel[joint] = max(max_accel[joint], abs(accel))

    joint_ranges: dict[str, dict[str, float]] = {}
    for joint_index, joint in enumerate(("yaw", "femur", "tibia")):
        values = [item[joint_index] for leg in LEG_NAMES for item in angle_history[leg]]
        joint_ranges[joint] = {
            "min_deg": round(min(values), 3),
            "max_deg": round(max(values), 3),
        }

    return {
        "stride_mm": stride_mm,
        "lift_mm": lift_mm,
        "samples": samples,
        "max_reach_utilisation": round(max_util, 5),
        "min_static_margin_mm": round(min_margin, 3),
        "min_static_margin_zero_offset_mm": round(min_margin_zero, 3),
        "support_area_min_mm2": round(min(support_areas), 1),
        "min_leg_link_clearance_mm": round(min_link_clearance, 3),
        "joint_limits_ok": not violations,
        "joint_limit_violations": violations[:20],
        "joint_ranges_deg": joint_ranges,
        "max_joint_speed_rad_s": {key: round(value, 4) for key, value in max_speed.items()},
        "max_joint_speed_rpm": {
            key: round(value * 60.0 / (2.0 * math.pi), 2) for key, value in max_speed.items()
        },
        "max_joint_accel_rad_s2": {key: round(value, 3) for key, value in max_accel.items()},
        "max_actuator_torque_nm": {key: round(value, 4) for key, value in torques.items()},
        "sample_trace": sample_data,
    }


def simulate_kinematics(params: dict[str, Any]) -> dict[str, Any]:
    model = HexapodModel(params)
    kin = params["kinematics"]
    samples = int(kin["gait_samples_per_cycle"])
    com_offset = float(kin["com_offset_max_mm"])

    flat = _sample_cycle(
        model,
        params,
        stride_mm=model.stride,
        lift_mm=model.lift,
        samples=samples,
        com_offset_mm=com_offset,
    )
    nominal_speed = 2.0 * model.stride / 1000.0 / model.period
    configured_max_speed = float(kin["max_configured_speed_m_s"])
    max_stride_for_config_speed = configured_max_speed * model.period * 1000.0 / 2.0

    # Slope 20 deg: body pitched parallel to slope, cg 80 mm normal above plane.
    beta = _rad(float(kin["slope_required_deg"]))
    cg_height = 80.0
    slope_shift = cg_height * math.tan(beta)
    slope_full_stride = _sample_cycle(
        model,
        params,
        stride_mm=model.stride,
        lift_mm=model.lift,
        samples=samples // 2,
        com_offset_mm=com_offset,
        slope_cg_shift_mm=slope_shift,
    )
    slope_adapted = _sample_cycle(
        model,
        params,
        stride_mm=40.0,
        lift_mm=model.lift,
        samples=samples // 2,
        com_offset_mm=com_offset,
        slope_cg_shift_mm=slope_shift,
    )
    slope_standing_margin = (
        _polygon_margin(
            [
                (
                    model.stance_radius * math.cos(model.azimuth[leg]),
                    model.stance_radius * math.sin(model.azimuth[leg]),
                )
                for leg in ("FL", "RL", "MR")
            ],
            (-slope_shift, 0.0),
        )
        - com_offset
    )

    # IK/FK round-trip grid and workspace sweep.
    max_roundtrip_error = 0.0
    grid_points = 0
    feasible_points = 0
    max_util_grid = 0.0
    for radius in range(170, 261, 10):
        for height in range(0, 121, 20):
            for leg in ("FL", "ML", "RR"):
                alpha = model.azimuth[leg]
                target = (radius * math.cos(alpha), radius * math.sin(alpha), float(height))
                grid_points += 1
                try:
                    angles = model.inverse_kinematics(leg, target)
                except ValueError:
                    continue
                ok, _ = model.within_limits(angles)
                if not ok:
                    continue
                feasible_points += 1
                max_util_grid = max(max_util_grid, angles["reach_utilisation"])
                _, foot, _ = model.forward_kinematics(
                    leg, angles["yaw"], angles["femur"], angles["tibia"]
                )
                error = math.sqrt(sum((foot[i] - target[i]) ** 2 for i in range(3)))
                max_roundtrip_error = max(max_roundtrip_error, error)

    # Step posture checks (100 mm step + 10 mm clearance).
    step = float(kin["step_height_required_mm"])
    clearance = float(kin["step_clearance_mm"])
    step_poses: list[dict[str, Any]] = []
    pose_defs = [
        ("front_pair_on_step_body_nominal", 105.0, {"FL": step, "FR": step}),
        ("front_pair_on_step_body_raised", 150.0, {"FL": step, "FR": step}),
        ("front_pair_clear_swing", 150.0, {"FL": step + clearance, "FR": step + clearance}),
    ]
    for name, coxa_height, heights in pose_defs:
        local_model = HexapodModel(params)
        local_model.h = coxa_height
        pose_info: dict[str, Any] = {
            "pose": name,
            "coxa_height_mm": coxa_height,
            "max_reach_utilisation": 0.0,
            "joint_limits_ok": True,
            "violations": [],
        }
        for leg in LEG_NAMES:
            target = model.nominal_foot(leg)
            target = (target[0], target[1], heights.get(leg, 0.0))
            try:
                angles = local_model.inverse_kinematics(leg, target)
            except ValueError as exc:
                pose_info["joint_limits_ok"] = False
                pose_info["violations"].append(str(exc))
                continue
            ok, problems = local_model.within_limits(angles)
            if not ok:
                pose_info["joint_limits_ok"] = False
                pose_info["violations"].extend(f"{leg}: {item}" for item in problems)
            pose_info["max_reach_utilisation"] = max(
                pose_info["max_reach_utilisation"], angles["reach_utilisation"]
            )
        pose_info["max_reach_utilisation"] = round(pose_info["max_reach_utilisation"], 5)
        step_poses.append(pose_info)

    peak_torque = max(flat["max_actuator_torque_nm"].values())
    continuous_target = 1.2
    peak_target = 3.0
    margin_target = float(kin["min_static_margin_mm"])
    gait_modes = {
        "flat_nominal_100mm_stride": {
            "stride_mm": model.stride,
            "nominal_speed_m_s": round(nominal_speed, 4),
            "min_static_margin_mm": flat["min_static_margin_mm"],
            "margin_target_mm": margin_target,
            "passes": flat["min_static_margin_mm"] >= margin_target,
        },
        "slope_20deg_adapted_40mm_stride": {
            "stride_mm": 40.0,
            "nominal_speed_m_s": round(2.0 * 40.0 / 1000.0 / model.period, 4),
            "min_static_margin_mm": slope_adapted["min_static_margin_mm"],
            "margin_target_mm": margin_target,
            "passes": slope_adapted["min_static_margin_mm"] >= margin_target,
        },
        "slope_20deg_full_100mm_stride": {
            "stride_mm": model.stride,
            "nominal_speed_m_s": round(nominal_speed, 4),
            "min_static_margin_mm": slope_full_stride["min_static_margin_mm"],
            "margin_target_mm": margin_target,
            "passes": slope_full_stride["min_static_margin_mm"] >= margin_target,
            "controller_disposition": (
                "PROHIBITED_IN_SLOPE_MODE: static margin is positive but below the 30 mm "
                "internal design margin; SM-GAIT-001 GAIT_ADAPT shall restrict slope stride "
                "to <=40 mm (or reduce CoM shift) until P6 posture adaptation is verified."
            ),
        },
        "slope_20deg_standing": {
            "min_static_margin_mm": round(slope_standing_margin, 3),
            "margin_target_mm": margin_target,
            "passes": slope_standing_margin >= margin_target,
        },
    }
    return {
        "model": "planar 3-DOF leg IK with coxa yaw and two-link sagittal chain",
        "geometry": {
            "coxa_axis_radius_mm": model.rc,
            "coxa_axis_height_mm": model.h,
            "femur_length_mm": model.l2,
            "tibia_length_mm": model.l3,
            "max_reach_mm": model.lmax,
            "min_reach_mm": model.lmin,
            "nominal_stance_radius_mm": model.stance_radius,
            "stroke_mm": model.stride,
            "gait_period_s": model.period,
            "swing_lift_mm": model.lift,
        },
        "nominal_speed_m_s": round(nominal_speed, 4),
        "required_speed_m_s": 0.3,
        "configured_max_speed_m_s": configured_max_speed,
        "max_stride_at_configured_speed_mm": round(max_stride_for_config_speed, 2),
        "flat_gait": flat,
        "slope_20deg_full_stride": {
            key: value for key, value in slope_full_stride.items() if key != "sample_trace"
        },
        "slope_20deg_adapted_stride_40mm": {
            key: value for key, value in slope_adapted.items() if key != "sample_trace"
        },
        "slope_20deg_standing_margin_mm": round(slope_standing_margin, 3),
        "gait_modes": gait_modes,
        "ik_grid": {
            "tested_points": grid_points,
            "feasible_points": feasible_points,
            "max_roundtrip_error_mm": max_roundtrip_error,
            "max_reach_utilisation": round(max_util_grid, 5),
        },
        "step_poses": step_poses,
        "actuator_targets": {
            "continuous_torque_target_nm": continuous_target,
            "peak_torque_target_nm": peak_target,
            "estimated_gait_peak_torque_nm": round(peak_torque, 4),
            "peak_margin_nm": round(peak_target - peak_torque, 4),
            "continuous_target_met": peak_torque <= continuous_target,
            "open_action": (
                "Estimated gait peak joint torque exceeds the P2 1.2 Nm continuous target; "
                "actuator selection at CDR must provide >= 2.0 Nm continuous and >= 3.0 Nm peak "
                "or the gait duty/acceleration must be restricted (OA-02/OA-05, RISK-026)."
                if peak_torque > continuous_target
                else "Continuous and peak targets met."
            ),
        },
    }


def analyze_structure(params: dict[str, Any]) -> dict[str, Any]:
    cases = params["structural_cases"]
    materials = params["materials"]
    cfrp = materials["CFRP_rollwrapped"]
    plate_mat = materials["CFRP_quasi_isotropic"]
    al = materials["Al7075_T6"]
    pin_mat = materials[str(cases["joint_pin_material"])]
    fastener = cases["fastener_m3_a2_70"]

    # Chassis plate: simply supported central point load.
    e_plate = (
        float(plate_mat["youngs_modulus_gpa"])
        * 1000.0
        * float(cases["chassis_effective_modulus_factor"])
    )
    span = float(cases["chassis_plate_simply_supported_span_mm"])
    width = float(cases["chassis_plate_width_mm"])
    thickness = float(cases["chassis_plate_thickness_mm"])
    load = float(cases["chassis_effective_loading_n"])
    inertia_plate = width * thickness**3 / 12.0
    deflection_plate = load * span**3 / (48.0 * e_plate * inertia_plate)
    moment_plate = load * span / 4.0
    stress_plate = moment_plate * (thickness / 2.0) / inertia_plate
    sf_plate = float(plate_mat["bending_strength_mpa"]) / stress_plate
    plate_case = {
        "material": "CFRP quasi-isotropic",
        "thickness_mm": thickness,
        "span_mm": span,
        "width_mm": width,
        "load_n": load,
        "effective_modulus_mpa": e_plate,
        "deflection_mm": round(deflection_plate, 4),
        "deflection_limit_mm": float(cases["max_chassis_deflection_mm"]),
        "deflection_margin_mm": round(
            float(cases["max_chassis_deflection_mm"]) - deflection_plate, 4
        ),
        "bending_stress_mpa": round(stress_plate, 3),
        "safety_factor_strength": round(sf_plate, 2),
        "passes": deflection_plate <= float(cases["max_chassis_deflection_mm"])
        and sf_plate >= float(cases["safety_factor_yield"]),
    }

    # CFRP leg tubes: cantilever bending at operating and drop impact loads.
    outer = float(cases["tube_outer_mm"])
    inner = float(cases["tube_inner_mm"])
    inertia_tube = math.pi / 64.0 * (outer**4 - inner**4)
    e_tube = float(cfrp["youngs_modulus_gpa"]) * 1000.0
    strength_tube = float(cfrp["bending_strength_mpa"])
    tube_results: dict[str, Any] = {}
    for name, length in (
        ("femur_tube_110mm", float(params["kinematics"]["femur_length_mm"])),
        ("tibia_tube_145mm", float(params["kinematics"]["tibia_length_mm"])),
    ):
        entry: dict[str, Any] = {
            "outer_mm": outer,
            "inner_mm": inner,
            "length_mm": length,
            "second_moment_mm4": round(inertia_tube, 2),
        }
        for label, force in (
            ("operating", float(cases["design_leg_load_n"])),
            ("impact", float(cases["impact_leg_load_n"])),
        ):
            moment = force * length
            stress = moment * (outer / 2.0) / inertia_tube
            deflection = force * length**3 / (3.0 * e_tube * inertia_tube)
            sf = strength_tube / stress
            entry[label] = {
                "load_n": force,
                "bending_moment_nm": round(moment / 1000.0, 3),
                "bending_stress_mpa": round(stress, 2),
                "deflection_mm": round(deflection, 3),
                "safety_factor": round(sf, 2),
                "passes": sf >= float(cases["safety_factor_yield"]),
            }
        tube_results[name] = entry

    # Joint pin 6 mm, 17-4PH, double shear and conservative bending.
    pin_d = float(cases["joint_pin_diameter_mm"])
    lug_span = float(cases["joint_lug_span_mm"])
    moment_joint = float(cases["joint_impact_moment_nm"])
    couple_force = moment_joint * 1000.0 / lug_span
    pin_area = math.pi * pin_d**2 / 4.0
    pin_shear = couple_force / (2.0 * pin_area)
    pin_bearing = couple_force / (pin_d * lug_span)
    pin_section = math.pi * pin_d**3 / 32.0
    pin_bending = (moment_joint * 1000.0 / 2.0) / pin_section
    pin_case = {
        "diameter_mm": pin_d,
        "material": str(cases["joint_pin_material"]),
        "lug_span_mm": lug_span,
        "impact_moment_nm": moment_joint,
        "couple_force_n": round(couple_force, 1),
        "double_shear_stress_mpa": round(pin_shear, 2),
        "bearing_stress_mpa": round(pin_bearing, 2),
        "conservative_bending_stress_mpa": round(pin_bending, 2),
        "yield_mpa": float(pin_mat["yield_mpa"]),
        "shear_yield_mpa": float(pin_mat["shear_yield_mpa"]),
        "safety_factor_yield": round(float(pin_mat["yield_mpa"]) / pin_bending, 2),
        "safety_factor_shear": round(float(pin_mat["shear_yield_mpa"]) / pin_shear, 2),
        "passes": float(pin_mat["yield_mpa"]) / pin_bending >= float(cases["safety_factor_yield"])
        and float(pin_mat["shear_yield_mpa"]) / pin_shear >= float(cases["safety_factor_yield"]),
    }

    # M3 A2-70 coxa bracket fasteners in shear.
    n_fasteners = int(fastener["fasteners_per_leg_mount"])
    force_per_fastener = float(cases["impact_leg_load_n"]) / n_fasteners
    shear_area = float(fastener["tensile_stress_area_mm2"])
    fastener_shear = force_per_fastener / shear_area
    fastener_sf = float(fastener["shear_strength_mpa"]) / fastener_shear
    fastener_case = {
        "specification": "M3 x 10 A2-70 socket screw, 4 per leg mount",
        "force_per_fastener_n": round(force_per_fastener, 2),
        "shear_stress_mpa": round(fastener_shear, 2),
        "safety_factor_shear": round(fastener_sf, 2),
        "passes": fastener_sf >= float(cases["safety_factor_yield"]),
    }

    # 7075 coxa bracket bearing/lug check at impact load.
    lug_thickness = 6.0
    bracket_bearing = float(cases["impact_leg_load_n"]) / (pin_d * lug_thickness)
    bracket_sf = float(al["bearing_allowable_mpa"]) / bracket_bearing
    bracket_case = {
        "material": "7075-T6",
        "lug_thickness_mm": lug_thickness,
        "bearing_stress_mpa": round(bracket_bearing, 2),
        "bearing_allowable_mpa": float(al["bearing_allowable_mpa"]),
        "safety_factor_bearing": round(bracket_sf, 2),
        "passes": bracket_sf >= float(cases["safety_factor_yield"]),
    }

    # 0.5 m drop energy balance.
    mass = 2.0
    drop_energy = mass * 9.81 * float(cases["drop_height_m"])
    n_feet = 6
    stroke = float(cases["foot_pad_stroke_mm"]) / 1000.0
    impact_load = float(cases["impact_leg_load_n"])
    pad_energy = n_feet * 0.5 * impact_load * stroke
    tibia_deflection = tube_results["tibia_tube_145mm"]["impact"]["deflection_mm"]
    femur_deflection = tube_results["femur_tube_110mm"]["impact"]["deflection_mm"]
    leg_elastic_energy = n_feet * 0.5 * impact_load * (tibia_deflection + femur_deflection) / 1000.0
    residual_energy = drop_energy - pad_energy - leg_elastic_energy
    drop_case = {
        "drop_height_m": float(cases["drop_height_m"]),
        "drop_energy_j": round(drop_energy, 3),
        "foot_pads_energy_j": round(pad_energy, 3),
        "leg_elastic_energy_j": round(leg_elastic_energy, 3),
        "residual_chassis_bumper_energy_j": round(residual_energy, 3),
        "residual_fraction_percent": round(residual_energy / drop_energy * 100.0, 2),
        "passes": residual_energy >= 0.0,
    }

    return {
        "method": "closed-form beam, shear, bearing, and energy hand calculations (host analytical reference; not FEA)",
        "safety_factor_required": float(cases["safety_factor_yield"]),
        "chassis_plate": plate_case,
        "leg_tubes": tube_results,
        "joint_pin": pin_case,
        "fasteners_m3": fastener_case,
        "coxa_bracket_bearing": bracket_case,
        "drop_energy_balance": drop_case,
        "all_cases_pass": all(
            [
                bool(plate_case["passes"]),
                bool(tube_results["femur_tube_110mm"]["impact"]["passes"]),
                bool(tube_results["tibia_tube_145mm"]["impact"]["passes"]),
                bool(pin_case["passes"]),
                bool(fastener_case["passes"]),
                bool(bracket_case["passes"]),
                bool(drop_case["passes"]),
            ]
        ),
    }


def analyze_payload(params: dict[str, Any]) -> dict[str, Any]:
    payload = params["payload"]
    worst_cell_mass = float(payload["sensor_node_mass_g"]) / 1000.0
    shock_g = float(payload["retention_shock_g"])
    shock_force = worst_cell_mass * shock_g * 9.81
    retention_factor_target = 2.0
    pins = int(payload["latch_pins_per_cell"])
    engagement = float(payload["pawl_protrusion_mm"])
    pin_d = float(payload["latch_pin_diameter_mm"])
    shear_strength = float(payload["latch_pawl_shear_strength_mpa"])
    shear_area = pins * engagement * pin_d
    latch_capacity = shear_area * shear_strength
    retention_sf = latch_capacity / shock_force
    vibration_force = worst_cell_mass * float(payload["retention_vibration_g_rms"]) * 9.81
    latch_capacity_vibration_sf = latch_capacity / vibration_force

    solenoid = float(payload["solenoid_force_at_1p5mm_n"])
    return_spring = float(payload["return_spring_force_n"])
    friction = float(payload["latch_friction_n"])
    net_actuation_force = solenoid - return_spring - friction
    actuation_margin_ratio = net_actuation_force / (return_spring + friction)
    pulse_energy = (
        float(payload["latch_rail_nominal_v"])
        * float(payload["latch_pulse_max_a"])
        * float(payload["latch_pulse_max_s"])
    )

    guide_energy = float(payload["guide_spring_energy_j"])
    hinge_energy = float(payload["hinge_spring_energy_j"])
    total_energy = guide_energy + hinge_energy
    max_energy = float(payload["max_stored_energy_per_marker_j"])
    stroke = float(payload["release_ejection_stroke_mm"]) / 1000.0
    friction_coeff = float(payload["cell_guide_friction_coefficient"])
    gravity_potential = worst_cell_mass * 9.81 * stroke
    friction_work = friction_coeff * worst_cell_mass * 9.81 * stroke
    inverted_residual = guide_energy - gravity_potential - friction_work
    inverted_exit_speed = (
        math.sqrt(2.0 * inverted_residual / worst_cell_mass) if inverted_residual > 0 else 0.0
    )
    # Exit time under constant net force worst case (spring work linearised).
    average_net_force = (guide_energy - gravity_potential - friction_work) / stroke
    if average_net_force > 0:
        inverted_exit_time = math.sqrt(2.0 * stroke * worst_cell_mass / average_net_force)
    else:
        inverted_exit_time = float("inf")
    nominal_force = guide_energy / stroke
    nominal_accel = (nominal_force - friction_coeff * worst_cell_mass * 9.81) / worst_cell_mass
    nominal_exit_time = (
        math.sqrt(2.0 * stroke / nominal_accel) if nominal_accel > 0 else float("inf")
    )
    nominal_exit_speed = nominal_accel * nominal_exit_time
    guide_impulse = math.sqrt(2.0 * worst_cell_mass * guide_energy)
    body_mass = float(payload["body_mass_for_recoil_kg"])
    body_recoil_speed = guide_impulse / body_mass

    return {
        "cell_mass_nominal_g": float(payload["cell_mass_g"]),
        "cell_mass_worst_g": float(payload["sensor_node_mass_g"]),
        "retention_shock_g": shock_g,
        "retention_shock_force_n": round(shock_force, 3),
        "latch_pins_per_cell": pins,
        "pawl_shear_area_mm2": round(shear_area, 3),
        "latch_capacity_n": round(latch_capacity, 2),
        "retention_safety_factor": round(retention_sf, 2),
        "retention_factor_target": retention_factor_target,
        "retention_passes": retention_sf >= retention_factor_target,
        "vibration_force_n": round(vibration_force, 3),
        "vibration_safety_factor": round(latch_capacity_vibration_sf, 2),
        "solenoid_force_n": solenoid,
        "return_spring_force_n": return_spring,
        "latch_friction_n": friction,
        "net_actuation_force_n": round(net_actuation_force, 3),
        "actuation_margin_ratio": round(actuation_margin_ratio, 2),
        "actuation_passes": net_actuation_force > 0.0,
        "pulse_electrical_energy_max_j": round(pulse_energy, 2),
        "guide_spring_energy_j": guide_energy,
        "hinge_spring_energy_j": hinge_energy,
        "total_stored_energy_j": round(total_energy, 3),
        "max_stored_energy_j": max_energy,
        "stored_energy_passes": total_energy <= max_energy + 1e-12,
        "ejection_stroke_mm": stroke * 1000.0,
        "inverted_gravity_energy_j": round(gravity_potential, 4),
        "inverted_friction_work_j": round(friction_work, 4),
        "inverted_residual_energy_j": round(inverted_residual, 4),
        "inverted_exit_speed_m_s": round(inverted_exit_speed, 3),
        "inverted_exit_time_s": round(inverted_exit_time, 3),
        "nominal_exit_speed_m_s": round(nominal_exit_speed, 3),
        "nominal_exit_time_s": round(nominal_exit_time, 3),
        "release_confirmation_timeout_s": float(payload["release_confirmation_timeout_s"]),
        "orientation_independent_exit_passes": inverted_residual > 0.0
        and inverted_exit_time <= float(payload["release_confirmation_timeout_s"]),
        "guide_impulse_kg_m_s": round(guide_impulse, 4),
        "body_recoil_speed_m_s": round(body_recoil_speed, 4),
        "zero_launch_recoil_passes": body_recoil_speed <= 0.05,
        "single_cell_release": "one-hot target cell only; latch-out requires re-arm; one incoming transition to RELEASED in SM-PG-001",
    }


def analyze_tolerances(params: dict[str, Any]) -> list[dict[str, Any]]:
    tol = params["tolerance_inputs"]
    results: list[dict[str, Any]] = []

    # 1. Joint axial play stack.
    contributors = [
        ("housing_depth", float(tol["housing_depth_mm"]), float(tol["housing_depth_tol_mm"]), +1),
        ("bearing_width", float(tol["bearing_width_mm"]), float(tol["bearing_width_tol_mm"]), -1),
        (
            "retaining_shim",
            float(tol["retaining_shim_mm"]),
            float(tol["retaining_shim_tol_mm"]),
            -1,
        ),
    ]
    nominal = sum(sign * value for _, value, _, sign in contributors)
    worst = sum(spread for _, _, spread, _ in contributors)
    rss = math.sqrt(sum(spread * spread for _, _, spread, _ in contributors))
    low_limit = float(tol["axial_play_min_mm"])
    high_limit = float(tol["axial_play_max_mm"])
    results.append(
        {
            "stack_id": "TOL-001",
            "stack_name": "Leg joint axial play",
            "contributors": "; ".join(f"{name}" for name, *_ in contributors),
            "nominal_mm": round(nominal, 4),
            "worst_case_tol_mm": round(worst, 4),
            "rss_tol_mm": round(rss, 4),
            "worst_min_mm": round(nominal - worst, 4),
            "worst_max_mm": round(nominal + worst, 4),
            "rss_min_mm": round(nominal - rss, 4),
            "rss_max_mm": round(nominal + rss, 4),
            "spec_min_mm": low_limit,
            "spec_max_mm": high_limit,
            "passes": nominal - worst >= low_limit - 1e-9 and nominal + worst <= high_limit + 1e-9,
        }
    )

    # 2. Foot position radial error stack.
    backlash_rad = _rad(float(tol["joint_backlash_deg"]))
    foot_contributors = [
        ("leg_mount_position", float(tol["leg_mount_position_mm"])),
        ("femur_length", float(tol["femur_length_mm"])),
        ("tibia_length", float(tol["tibia_length_mm"])),
        (
            "coxa_yaw_backlash",
            (
                float(params["kinematics"]["nominal_stance_radius_mm"])
                - float(params["kinematics"]["coxa_axis_radius_mm"])
            )
            * math.sin(backlash_rad),
        ),
        ("femur_backlash", float(params["kinematics"]["tibia_length_mm"]) * math.sin(backlash_rad)),
        ("tibia_backlash", 20.0 * math.sin(backlash_rad)),
    ]
    nominal = 0.0
    worst = sum(value for _, value in foot_contributors)
    rss = math.sqrt(sum(value * value for _, value in foot_contributors))
    target = float(tol["foot_position_target_mm"])
    results.append(
        {
            "stack_id": "TOL-002",
            "stack_name": "Foot position radial repeatability",
            "contributors": "; ".join(f"{name}={value:.3f}mm" for name, value in foot_contributors),
            "nominal_mm": nominal,
            "worst_case_tol_mm": round(worst, 4),
            "rss_tol_mm": round(rss, 4),
            "worst_min_mm": round(nominal - worst, 4),
            "worst_max_mm": round(nominal + worst, 4),
            "rss_min_mm": round(nominal - rss, 4),
            "rss_max_mm": round(nominal + rss, 4),
            "spec_min_mm": -target,
            "spec_max_mm": target,
            "passes": worst <= target,
        }
    )

    # 3. Sensor-node cell bore clearance.
    cell_dia = float(params["payload"]["sensor_node_cell"]["diameter_mm"])
    cell_tol = float(tol["cell_diameter_tolerance_mm"])
    bore_dia = float(tol["cell_bore_diameter_mm"])
    bore_tol = float(tol["cell_bore_tol_mm"])
    nominal_clearance = bore_dia - cell_dia
    worst = cell_tol + bore_tol
    rss = math.sqrt(cell_tol**2 + bore_tol**2)
    min_clear = float(tol["cell_bore_clearance_min_mm"])
    max_clear = float(tol["cell_bore_clearance_max_mm"])
    results.append(
        {
            "stack_id": "TOL-003",
            "stack_name": "Sensor-node cell bore diametral clearance",
            "contributors": f"cell_diameter +/-{cell_tol}mm; bore_diameter +/-{bore_tol}mm (post-ream)",
            "nominal_mm": round(nominal_clearance, 4),
            "worst_case_tol_mm": round(worst, 4),
            "rss_tol_mm": round(rss, 4),
            "worst_min_mm": round(nominal_clearance - worst, 4),
            "worst_max_mm": round(nominal_clearance + worst, 4),
            "rss_min_mm": round(nominal_clearance - rss, 4),
            "rss_max_mm": round(nominal_clearance + rss, 4),
            "spec_min_mm": min_clear,
            "spec_max_mm": max_clear,
            "passes": nominal_clearance - worst >= min_clear - 1e-9
            and nominal_clearance + worst <= max_clear + 1e-9,
        }
    )

    # 4. Marker standing height.
    height = tol["marker_height_contributors_mm"]
    nominal_height = (
        float(height["base_thickness"])
        + float(height["lower_section"])
        + float(height["upper_section"])
        + float(height["hinge_offset"])
    )
    worst = (
        float(height["base_tol"])
        + float(height["lower_tol"])
        + float(height["upper_tol"])
        + float(height["hinge_tol"])
    )
    rss = math.sqrt(
        float(height["base_tol"]) ** 2
        + float(height["lower_tol"]) ** 2
        + float(height["upper_tol"]) ** 2
        + float(height["hinge_tol"]) ** 2
    )
    min_height = float(params["payload"]["marker_min_height_mm"])
    results.append(
        {
            "stack_id": "TOL-004",
            "stack_name": "Marker standing height",
            "contributors": (
                f"base={height['base_thickness']}+/-{height['base_tol']}; "
                f"lower={height['lower_section']}+/-{height['lower_tol']}; "
                f"upper={height['upper_section']}+/-{height['upper_tol']}; "
                f"hinge={height['hinge_offset']}+/-{height['hinge_tol']}"
            ),
            "nominal_mm": round(nominal_height, 4),
            "worst_case_tol_mm": round(worst, 4),
            "rss_tol_mm": round(rss, 4),
            "worst_min_mm": round(nominal_height - worst, 4),
            "worst_max_mm": round(nominal_height + worst, 4),
            "rss_min_mm": round(nominal_height - rss, 4),
            "rss_max_mm": round(nominal_height + rss, 4),
            "spec_min_mm": min_height,
            "spec_max_mm": nominal_height + 5.0,
            "passes": nominal_height - worst >= min_height,
        }
    )

    # 5. Latch engagement.
    engagement = tol["latch_protrusion_contributors_mm"]
    nominal_protrusion = float(engagement["nominal_protrusion"])
    worst = (
        float(engagement["pawl_tol"])
        + float(engagement["cell_slot_position_tol"])
        + float(engagement["lever_pivot_tol"])
        + float(engagement["bracket_tol"])
    )
    rss = math.sqrt(
        float(engagement["pawl_tol"]) ** 2
        + float(engagement["cell_slot_position_tol"]) ** 2
        + float(engagement["lever_pivot_tol"]) ** 2
        + float(engagement["bracket_tol"]) ** 2
    )
    min_engagement = float(tol["latch_min_protrusion_mm"])
    results.append(
        {
            "stack_id": "TOL-005",
            "stack_name": "Payload latch pawl protrusion",
            "contributors": (
                f"pawl=+/-{engagement['pawl_tol']}; cell_slot=+/-{engagement['cell_slot_position_tol']}; "
                f"lever_pivot=+/-{engagement['lever_pivot_tol']}; bracket=+/-{engagement['bracket_tol']}"
            ),
            "nominal_mm": round(nominal_protrusion, 4),
            "worst_case_tol_mm": round(worst, 4),
            "rss_tol_mm": round(rss, 4),
            "worst_min_mm": round(nominal_protrusion - worst, 4),
            "worst_max_mm": round(nominal_protrusion + worst, 4),
            "rss_min_mm": round(nominal_protrusion - rss, 4),
            "rss_max_mm": round(nominal_protrusion + rss, 4),
            "spec_min_mm": min_engagement,
            "spec_max_mm": nominal_protrusion + 0.6,
            "passes": nominal_protrusion - worst >= min_engagement,
        }
    )
    return results


def build_bom(params: dict[str, Any], manifest: dict[str, Any]) -> list[dict[str, Any]]:
    part_by_id = {part["part_id"]: part for part in manifest["parts"]}
    rows: list[dict[str, Any]] = []

    def add_printed(
        part_id: str, category: str, component_id: str, sys_req: str, note: str
    ) -> None:
        part = part_by_id[part_id]
        qty = int(part["quantity_per_robot"])
        mass_each = float(part["solid_mass_g"])
        rows.append(
            {
                "bom_id": f"BOM-{len(rows) + 1:03d}",
                "part_id": part_id,
                "part_name": part["part_name"],
                "category": category,
                "quantity": qty,
                "material": part["material"],
                "process": part["process"],
                "unit_mass_g": round(mass_each, 3),
                "total_mass_g": round(mass_each * qty, 3),
                "component_id": component_id,
                "requirement_ids": sys_req,
                "data_source": "STL manifest solid mass (conservative upper bound)",
                "notes": note,
            }
        )

    def add_line(
        part_id: str,
        part_name: str,
        category: str,
        quantity: int,
        material: str,
        process: str,
        unit_mass_g: float,
        component_id: str,
        requirement_ids: str,
        data_source: str,
        notes: str,
    ) -> None:
        rows.append(
            {
                "bom_id": f"BOM-{len(rows) + 1:03d}",
                "part_id": part_id,
                "part_name": part_name,
                "category": category,
                "quantity": quantity,
                "material": material,
                "process": process,
                "unit_mass_g": round(unit_mass_g, 3),
                "total_mass_g": round(unit_mass_g * quantity, 3),
                "component_id": component_id,
                "requirement_ids": requirement_ids,
                "data_source": data_source,
                "notes": notes,
            }
        )

    # Chassis primary structure.
    add_line(
        "PRT-MET-001",
        "Chassis lower shear plate",
        "CHASSIS",
        1,
        "CFRP quasi-isotropic",
        "Waterjet/CNC routed 2.0 mm plate, sealed edges",
        58.0,
        "HW-CHASSIS",
        "SYS-MEC-002; SYS-MEC-004",
        "analytical CAD mass estimate",
        "170 x 140 x 2.0 mm with lightening cut-outs and leg/electronics mounting holes",
    )
    add_line(
        "PRT-MET-002",
        "Coxa mounting bracket",
        "CHASSIS",
        6,
        "7075-T6",
        "CNC milling, hard anodise",
        9.0,
        "HW-CHASSIS",
        "SYS-MEC-001; SYS-MEC-004",
        "analytical CAD mass estimate",
        "24 x 22 x 14 mm, Ø6 H7 pin bore, 4x M3 tapped",
    )
    add_line(
        "PRT-MET-003",
        "Upper chassis ring / hardpoint frame",
        "CHASSIS",
        1,
        "7075-T6",
        "CNC milling, hard anodise",
        28.0,
        "HW-CHASSIS",
        "SYS-MEC-002; SYS-MEC-004",
        "analytical CAD mass estimate",
        "120 x 90 x 6 mm pocketed ring",
    )
    add_line(
        "PRT-MET-004",
        "Payload cassette frame",
        "CHASSIS",
        1,
        "7075-T6",
        "CNC milling, chem film",
        18.0,
        "HW-PAYLOAD",
        "SYS-MEC-005; SYS-PAY-001",
        "analytical CAD mass estimate",
        "156 x 126 x 4 mm frame with 8 cell bays",
    )
    add_line(
        "PRT-MET-005",
        "Fastener and joint-pin kit",
        "CHASSIS",
        1,
        "SS A2-70 + 17-4PH H900",
        "Purchased screws + CNC turned pins",
        18.0,
        "HW-CHASSIS",
        "SYS-MEC-004",
        "analytical kit estimate",
        "M2.5/M3 socket screws, washers, threadlocker, 18x Ø6 joint pins, M3 dowels",
    )

    # Leg structure, bearings, feet.
    add_line(
        "PRT-MET-006",
        "CFRP femur tube",
        "LEG_STRUCTURE",
        6,
        "CFRP roll-wrapped",
        "Cut to length, bond 7075 end fittings",
        5.89,
        "HW-LEG",
        "SYS-MEC-001; SYS-MEC-004",
        "geometry mass calculation",
        "Ø12 x Ø10 x 110 mm",
    )
    add_line(
        "PRT-MET-007",
        "CFRP tibia tube",
        "LEG_STRUCTURE",
        6,
        "CFRP roll-wrapped",
        "Cut to length, bond 7075 end fittings",
        7.76,
        "HW-LEG",
        "SYS-MEC-001; SYS-MEC-004",
        "geometry mass calculation",
        "Ø12 x Ø10 x 145 mm",
    )
    add_line(
        "PRT-MET-008",
        "Leg end-fitting set",
        "LEG_STRUCTURE",
        6,
        "7075-T6",
        "CNC turning/milling + structural epoxy bond",
        3.95,
        "HW-LEG",
        "SYS-MEC-001; SYS-MEC-004",
        "analytical CAD mass estimate",
        "2 femur + 2 tibia fittings per leg, bonded and pinned",
    )
    add_line(
        "PRT-MET-009",
        "Sealed thin-section joint bearing",
        "LEG_STRUCTURE",
        18,
        "SS 440C / PTFE seals",
        "Purchased 6 x 12 x 4 mm sealed bearing",
        1.4,
        "HW-LEG",
        "SYS-MEC-001; SYS-MEC-004",
        "supplier-class estimate",
        "One pivot bearing per joint; actuator gearbox carries output bearing",
    )
    add_printed(
        "PRT-001",
        "LEG_STRUCTURE",
        "HW-LEG",
        "SYS-MEC-002; SYS-MEC-004",
        "Compliant TPU foot pad, no sharp edges",
    )

    # Actuators.
    add_line(
        "PRT-ACT-001",
        "Joint actuator unit (BLDC + planetary + encoder)",
        "ACTUATORS",
        18,
        "BLDC / steel / aluminum",
        "Supplier-integrated actuator",
        25.0,
        "HW-ACTUATORS",
        "SYS-MEC-001; SYS-MEC-003; SYS-AUT-002",
        "P2 allocation; supplier mass confirmation open (OA-02)",
        "25 g/unit allocation is aggressive; RISK-003/RISK-026 remain open",
    )

    # Avionics.
    add_line(
        "PRT-AVN-001",
        "MCU board (STM32H7 + secure element)",
        "AVIONICS",
        1,
        "PCB assembly",
        "SMT assembly",
        16.0,
        "HW-MCU",
        "SYS-AVN-001; SYS-AVN-003",
        "P2 allocation",
        "Estimated until PCB layout in P5",
    )
    add_line(
        "PRT-AVN-002",
        "SoC module + carrier + heat spreader",
        "AVIONICS",
        1,
        "PCB assembly / aluminum",
        "SMT + thermal interface to chassis",
        62.0,
        "HW-SOC",
        "SYS-AVN-001; SYS-AUT-001",
        "P2 allocation",
        "Jetson Orin Nano or i.MX8 class",
    )
    add_line(
        "PRT-AVN-003",
        "Encrypted radio module + antenna",
        "AVIONICS",
        1,
        "RF module assembly",
        "Purchased module",
        11.0,
        "HW-RADIO",
        "SYS-COM-001; SYS-COM-002",
        "P2 allocation",
        "License-compliant band; no covert mode",
    )
    add_line(
        "PRT-AVN-004",
        "Sensor suite (IMU, cameras, LiDAR/ToF, GNSS, force, proximity)",
        "AVIONICS",
        1,
        "Sensor assemblies",
        "Purchased + harness",
        88.0,
        "HW-SENSORS",
        "SYS-AUT-001; SYS-AUT-003; SYS-AUT-004",
        "P2 allocation",
        "Includes independent proximity ring",
    )
    add_line(
        "PRT-AVN-005",
        "Power distribution board + harness + connectors",
        "AVIONICS",
        1,
        "PCB assembly / wire",
        "SMT + harness",
        45.0,
        "HW-POWER",
        "SYS-PWR-004; SYS-PAY-002",
        "P2 allocation",
        "Latch rail AND gate included",
    )
    add_line(
        "PRT-AVN-006",
        "Security/tamper board + backup cell",
        "AVIONICS",
        1,
        "PCB assembly",
        "SMT assembly",
        10.0,
        "HW-TAMPER",
        "SYS-COM-003",
        "P2 allocation",
        "Always-on tamper detect",
    )
    add_line(
        "PRT-AVN-007",
        "Leg controller board",
        "AVIONICS",
        6,
        "PCB assembly",
        "SMT assembly",
        5.0,
        "HW-ACTUATORS",
        "SYS-MEC-001; SYS-AUT-002",
        "P2 allocation",
        "One per leg module on CAN-FD",
    )
    add_line(
        "PRT-AVN-008",
        "Thermal pads, standoffs, harness retainers",
        "AVIONICS",
        1,
        "Silicone / aluminum / polymer",
        "Purchased",
        8.0,
        "HW-CHASSIS",
        "SYS-ENV-001; SYS-MEC-004",
        "analytical estimate",
        "Thermal path to chassis; strain relief",
    )

    # Battery.
    add_line(
        "PRT-BAT-001",
        "6S1P Li-ion cell (18650-class, 3.0 Ah)",
        "BATTERY",
        6,
        "Li-ion NMC",
        "Purchased cell",
        47.0,
        "HW-BATT",
        "SYS-PWR-001; SYS-PWR-002",
        "cell-class estimate",
        "66.6 Wh nominal pack",
    )
    add_line(
        "PRT-BAT-002",
        "BMS board, fuse, sealed connector",
        "BATTERY",
        1,
        "PCB assembly",
        "SMT assembly",
        10.0,
        "HW-BATT",
        "SYS-PWR-003; SYS-PWR-004",
        "P2 allocation",
        "15 A continuous / 30 A peak",
    )
    add_line(
        "PRT-BAT-003",
        "Battery case, thermal pad, sealing",
        "BATTERY",
        1,
        "Polymer / silicone / aluminum",
        "Moulded + assembly",
        8.0,
        "HW-BATT",
        "SYS-PWR-003; SYS-ENV-001",
        "analytical estimate",
        "Replaceable pack, thermal separation",
    )

    # Payload cassette mechanism.
    add_printed(
        "PRT-008",
        "PAYLOAD_CASSETTE",
        "HW-PAYLOAD",
        "SYS-MEC-005; SYS-PAY-001",
        "Keyed low-friction cell guide",
    )
    add_printed(
        "PRT-009",
        "PAYLOAD_CASSETTE",
        "HW-PAYLOAD",
        "SYS-MEC-005; SYS-PAY-002",
        "Normally-closed spring latch lever",
    )
    add_line(
        "PRT-PAY-001",
        "Low-power latch micro-actuator",
        "PAYLOAD_CASSETTE",
        8,
        "Copper / steel / polymer",
        "Purchased micro-solenoid",
        3.8,
        "HW-PAYLOAD",
        "SYS-MEC-005; SYS-PAY-002",
        "P2 allocation",
        "<=0.5 A, <=1.0 s bounded pulse, one per cell",
    )
    add_line(
        "PRT-PAY-002",
        "Cell presence + lock sensor and harness",
        "PAYLOAD_CASSETTE",
        8,
        "Hall/optical sensor + wire",
        "Purchased + harness",
        1.5,
        "HW-PAYLOAD",
        "SYS-PAY-001; SYS-PAY-003",
        "P2 allocation",
        "Per-cell ID/presence/lock feedback",
    )
    add_line(
        "PRT-PAY-003",
        "Latch pin, return spring, guide spring set",
        "PAYLOAD_CASSETTE",
        8,
        "SS / music wire",
        "Purchased / formed",
        1.0,
        "HW-PAYLOAD",
        "SYS-MEC-005; SYS-PAY-003",
        "P2 allocation",
        "Guide spring energy 0.02 J/cell",
    )

    # Covers, seals, E-stop, misc.
    add_printed(
        "PRT-002",
        "COVERS_SEALS_MISC",
        "HW-CHASSIS",
        "SYS-ENV-001; SYS-MEC-004",
        "Leg controller service cover",
    )
    add_printed(
        "PRT-003", "COVERS_SEALS_MISC", "HW-CHASSIS", "SYS-ENV-001", "Exterior service panel cover"
    )
    add_printed(
        "PRT-004", "COVERS_SEALS_MISC", "HW-ESTOP", "SYS-OPS-001; SAF-007", "Guarded E-stop ring"
    )
    add_printed(
        "PRT-005",
        "COVERS_SEALS_MISC",
        "HW-PAYLOAD",
        "SYS-PAY-002; SAF-003",
        "Keyed arm-switch guard",
    )
    add_printed(
        "PRT-006", "COVERS_SEALS_MISC", "HW-CHASSIS", "SYS-ENV-003", "Visible status light diffuser"
    )
    add_printed(
        "PRT-007",
        "COVERS_SEALS_MISC",
        "HW-PAYLOAD",
        "SYS-ENV-001",
        "Payload bay gasket (prototype)",
    )
    add_printed(
        "PRT-017", "COVERS_SEALS_MISC", "HW-CHASSIS", "SYS-MEC-004", "Replaceable impact bumper"
    )
    add_line(
        "PRT-EST-001",
        "E-stop switch + contact block",
        "COVERS_SEALS_MISC",
        1,
        "Industrial switch assembly",
        "Purchased",
        12.0,
        "HW-ESTOP",
        "SYS-OPS-001; SAF-007",
        "component estimate",
        "Dual-channel safety loop",
    )
    add_line(
        "PRT-EST-002",
        "Keyed arm switch + hardware",
        "COVERS_SEALS_MISC",
        1,
        "Switch assembly",
        "Purchased",
        8.0,
        "HW-PAYLOAD",
        "SYS-PAY-002; SAF-003",
        "component estimate",
        "Physical arm switch in latch rail AND gate",
    )
    add_line(
        "PRT-MISC-001",
        "Seals, breather membrane, labels, witness marks",
        "COVERS_SEALS_MISC",
        1,
        "Silicone / ePTFE / polymer",
        "Purchased",
        12.0,
        "HW-CHASSIS",
        "SYS-ENV-001; SYS-MEC-004",
        "analytical estimate",
        "IP67 cord seals and ePTFE breather",
    )

    # Payload cells.
    add_printed(
        "PRT-010",
        "PAYLOAD",
        "HW-MARKER",
        "SYS-MEC-006; SYS-PAY-004",
        "Marker base plate (per marker)",
    )
    add_printed(
        "PRT-011",
        "PAYLOAD",
        "HW-MARKER",
        "SYS-MEC-006; SYS-PAY-004",
        "Marker lower body (per marker)",
    )
    add_printed(
        "PRT-012",
        "PAYLOAD",
        "HW-MARKER",
        "SYS-MEC-006; SYS-PAY-004",
        "Marker upper mast (per marker)",
    )
    add_line(
        "PRT-PAY-004",
        "Marker hardware kit (hinge pin, springs, reflective band, ID label, feet)",
        "PAYLOAD",
        4,
        "SS / spring steel / retro-reflective film",
        "Purchased / assembly",
        8.04,
        "HW-MARKER",
        "SYS-MEC-006; SYS-PAY-004",
        "derived to meet 52.0 g marker allocation",
        "Hinge spring <=0.03 J; blunt edges",
    )
    add_printed(
        "PRT-013",
        "PAYLOAD",
        "HW-MARKER",
        "SYS-MEC-006; SYS-PAY-001",
        "Sensor-node body with ER14505 cell bore",
    )
    add_printed("PRT-014", "PAYLOAD", "HW-MARKER", "SYS-MEC-006; SYS-ENV-001", "Sensor-node cap")
    add_printed(
        "PRT-015", "PAYLOAD", "HW-MARKER", "SYS-MEC-006; SYS-PAY-004", "Sensor-node mast lower"
    )
    add_printed(
        "PRT-016", "PAYLOAD", "HW-MARKER", "SYS-MEC-006; SYS-PAY-004", "Sensor-node mast upper"
    )
    add_printed(
        "PRT-018", "PAYLOAD", "HW-MARKER", "SYS-MEC-006; SYS-ENV-001", "Sensor-node cap gasket"
    )
    add_line(
        "PRT-BAT-004",
        "Li-SOCl2 ER14505-class primary cell",
        "PAYLOAD",
        4,
        "Li-SOCl2",
        "Purchased sealed cell",
        19.0,
        "HW-MARKER",
        "SYS-PWR-001; SYS-PAY-004",
        "cell-class estimate",
        "3.6 V 2.4 Ah class, 30-day standby budget",
    )
    add_line(
        "PRT-PAY-005",
        "Sensor-node electronics, antenna, screws, seal",
        "PAYLOAD",
        4,
        "PCB assembly / RF / SS",
        "SMT + assembly",
        13.62,
        "HW-MARKER",
        "SYS-PAY-001; SYS-PAY-004; SYS-COM-004",
        "derived to meet 60.5 g sensor-node allocation",
        "Low-duty sensor/reporting payload",
    )
    return rows


def analyze_mass(params: dict[str, Any], bom_rows: list[dict[str, Any]]) -> dict[str, Any]:
    total_g = sum(float(row["total_mass_g"]) for row in bom_rows)
    payload_g = sum(float(row["total_mass_g"]) for row in bom_rows if row["category"] == "PAYLOAD")
    categories: dict[str, float] = {}
    for row in bom_rows:
        categories[row["category"]] = categories.get(row["category"], 0.0) + float(
            row["total_mass_g"]
        )
    target_max_g = 2000.0
    payload_fraction = payload_g / total_g
    marker_mass = sum(
        float(row["total_mass_g"])
        for row in bom_rows
        if row["part_id"] in {"PRT-010", "PRT-011", "PRT-012", "PRT-PAY-004"}
    )
    sensor_mass = sum(
        float(row["total_mass_g"])
        for row in bom_rows
        if row["part_id"]
        in {"PRT-013", "PRT-014", "PRT-015", "PRT-016", "PRT-018", "PRT-BAT-004", "PRT-PAY-005"}
    )
    return {
        "total_mass_g": round(total_g, 3),
        "total_mass_kg": round(total_g / 1000.0, 4),
        "target_max_g": target_max_g,
        "headroom_g": round(target_max_g - total_g, 3),
        "payload_mass_g": round(payload_g, 3),
        "payload_fraction": round(payload_fraction, 4),
        "payload_fraction_min": 0.2,
        "payload_fraction_max": 0.3,
        "payload_count": int(params["payload"]["nominal_cells"]),
        "marker_mass_total_g": round(marker_mass, 3),
        "sensor_node_mass_total_g": round(sensor_mass, 3),
        "marker_unit_mass_g": round(marker_mass / 4.0, 2),
        "sensor_node_unit_mass_g": round(sensor_mass / 4.0, 2),
        "category_totals_g": {key: round(value, 3) for key, value in sorted(categories.items())},
        "mass_target_passes": total_g <= target_max_g + 1e-6,
        "payload_fraction_passes": 0.2 <= payload_fraction <= 0.3,
        "bom_line_count": len(bom_rows),
        "notes": "Printed-part masses are solid-STL upper bounds. Actuator (25 g/unit), avionics, and battery entries remain P2 allocations pending supplier/PCB data (OA-02, RISK-003/RISK-026).",
    }


def write_csv(path: Path, rows: Sequence[dict[str, Any]], fieldnames: Sequence[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def export_print_profiles(manifest: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for part in manifest["parts"]:
        profile = part["print_profile"]
        rows.append(
            {
                "part_id": part["part_id"],
                "part_name": part["part_name"],
                "file_stem": part["file_stem"],
                "stl_file": part["stl_file"],
                "quantity_per_robot": part["quantity_per_robot"],
                "material": part["material"],
                "process": part["process"],
                "thickness_mm": part["thickness_mm"],
                "printer_class": profile["printer_class"],
                "nozzle_mm": profile["nozzle_mm"],
                "layer_height_mm": profile["layer_height_mm"],
                "walls": profile["walls"],
                "infill_pattern": profile["infill_pattern"],
                "infill_percent": profile["infill_percent"],
                "orientation": profile["orientation"],
                "supports": profile["supports"],
                "nozzle_temp_c": profile["nozzle_temp_c"],
                "bed_temp_c": profile["bed_temp_c"],
                "drying": profile["drying"],
                "post_processing": profile["post_processing"],
                "min_wall_mm": profile["min_wall_mm"],
                "min_feature_mm": profile["min_feature_mm"],
                "notes": profile["notes"],
            }
        )
    return rows


def build_traceability(analysis: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {
            "artifact_id": "P3-KIN-001",
            "artifact": "Kinematics and gait reference model",
            "path": "03-mechanical-design-and-manufacturing/analysis/run_p3_analysis.py",
            "evidence_path": "03-mechanical-design-and-manufacturing/data/p3_analysis_results.json",
            "requirements": "SYS-MEC-001; SYS-MEC-003",
            "verification_method": "A, S",
            "status": "HOST_ANALYTICAL_MODEL_EXECUTED",
        },
        {
            "artifact_id": "P3-KIN-002",
            "artifact": "Static stability analysis over full tripod cycle and 20 deg slope",
            "path": "03-mechanical-design-and-manufacturing/kinematics_and_gait/kinematics_gait_report.md",
            "evidence_path": "03-mechanical-design-and-manufacturing/data/p3_analysis_results.json",
            "requirements": "SYS-MEC-001; SYS-MEC-003",
            "verification_method": "A, S",
            "status": "HOST_ANALYTICAL_MODEL_EXECUTED",
        },
        {
            "artifact_id": "P3-STR-001",
            "artifact": "Structural beam/shear/bearing and drop energy analysis",
            "path": "03-mechanical-design-and-manufacturing/structural/structural_analysis_report.md",
            "evidence_path": "03-mechanical-design-and-manufacturing/data/p3_analysis_results.json",
            "requirements": "SYS-MEC-004; SYS-ENV-002",
            "verification_method": "A",
            "status": "HOST_ANALYTICAL_MODEL_EXECUTED",
        },
        {
            "artifact_id": "P3-CAD-001",
            "artifact": "CAD-as-code generator and 18 generated binary STL parts",
            "path": "03-mechanical-design-and-manufacturing/cad/generate_stls.py",
            "evidence_path": "03-mechanical-design-and-manufacturing/exports/stl_manifest.json",
            "requirements": "SYS-MEC-002; SYS-MEC-006; SYS-PAY-001",
            "verification_method": "I, A",
            "status": "GENERATED_MESH_VALIDATED",
        },
        {
            "artifact_id": "P3-CAD-002",
            "artifact": "Print profiles for all printed parts",
            "path": "03-mechanical-design-and-manufacturing/data/print_profiles.csv",
            "evidence_path": "03-mechanical-design-and-manufacturing/manufacturing/print_profiles.md",
            "requirements": "SYS-MEC-004; SYS-ENV-001",
            "verification_method": "I",
            "status": "BASELINE_DEFINED_NOT_SLICED",
        },
        {
            "artifact_id": "P3-MFG-001",
            "artifact": "Metal parts specification, drawings, CFRP tubes, fasteners, bearings",
            "path": "03-mechanical-design-and-manufacturing/manufacturing/metal_parts_specification.md",
            "evidence_path": "03-mechanical-design-and-manufacturing/manufacturing/drawings/PRT-MET-001_chassis_plate.svg",
            "requirements": "SYS-MEC-004; SYS-MEC-002",
            "verification_method": "I, A",
            "status": "REFERENCE_DRAWINGS_NOT_RELEASED_FOR_PRODUCTION",
        },
        {
            "artifact_id": "P3-MFG-002",
            "artifact": "DFM/DFA review and process allocation",
            "path": "03-mechanical-design-and-manufacturing/manufacturing/dfm_dfa_review.md",
            "evidence_path": "03-mechanical-design-and-manufacturing/data/dfm_dfa_checks.csv",
            "requirements": "SYS-MEC-004; SYS-OPS-006",
            "verification_method": "I",
            "status": "REVIEWED_OPEN_ACTIONS_RECORDED",
        },
        {
            "artifact_id": "P3-BOM-001",
            "artifact": "Bottom-up BOM and mass roll-up",
            "path": "03-mechanical-design-and-manufacturing/bom/bom_and_mass_budget.md",
            "evidence_path": "03-mechanical-design-and-manufacturing/data/bom.csv",
            "requirements": "SYS-MEC-002; SYS-PAY-001",
            "verification_method": "A, I",
            "status": "ANALYTICAL_MASS_CLOSURE_CONDITIONAL_ON_ALLOCATIONS",
        },
        {
            "artifact_id": "P3-TOL-001",
            "artifact": "Tolerance stack analysis (5 critical stacks)",
            "path": "03-mechanical-design-and-manufacturing/tolerance/tolerance_stack_report.md",
            "evidence_path": "03-mechanical-design-and-manufacturing/data/tolerance_stack.csv",
            "requirements": "SYS-MEC-001; SYS-MEC-005; SYS-MEC-006",
            "verification_method": "A",
            "status": "HOST_ANALYTICAL_MODEL_EXECUTED",
        },
        {
            "artifact_id": "P3-PAY-001",
            "artifact": "Payload latch retention, bounded release, orientation, and recoil analysis",
            "path": "03-mechanical-design-and-manufacturing/payload/payload_retention_release_report.md",
            "evidence_path": "03-mechanical-design-and-manufacturing/data/p3_analysis_results.json",
            "requirements": "SYS-MEC-005; SYS-MEC-006; SYS-PAY-001; SYS-PAY-002; SYS-PAY-003; SYS-PAY-004",
            "verification_method": "A, I",
            "status": "HOST_ANALYTICAL_MODEL_EXECUTED",
        },
        {
            "artifact_id": "P3-CDR-001",
            "artifact": "P3 CDR input checklist",
            "path": "03-mechanical-design-and-manufacturing/cdr_input/cdr_checklist.md",
            "evidence_path": "12-results-and-evidence/p3/p3_verification_summary.md",
            "requirements": "SYS-OPS-006",
            "verification_method": "I",
            "status": "CHECKLIST_OPEN_FOR_CDR",
        },
    ]


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args(argv)
    params = json.loads(PARAMETERS_PATH.read_text(encoding="utf-8"))
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    kinematics = simulate_kinematics(params)
    structure = analyze_structure(params)
    payload = analyze_payload(params)
    tolerances = analyze_tolerances(params)
    bom_rows = build_bom(params, manifest)
    mass = analyze_mass(params, bom_rows)
    profiles = export_print_profiles(manifest)
    traceability = build_traceability({})

    import hashlib

    def _sha256(path: Path) -> str:
        return hashlib.sha256(path.read_bytes()).hexdigest()

    results = {
        "schema_version": "1.0",
        "phase": params["phase"],
        "revision": params["revision"],
        "baseline_date": params["baseline_date"],
        "status": params["status"],
        "model_environment": "Python standard library host reference model; no CAD kernel, FEA solver, slicer, or test hardware used",
        "inputs": {
            "parameters_file": "03-mechanical-design-and-manufacturing/data/design_parameters.json",
            "parameters_sha256": _sha256(PARAMETERS_PATH),
            "stl_manifest_file": "03-mechanical-design-and-manufacturing/exports/stl_manifest.json",
            "stl_manifest_sha256": _sha256(MANIFEST_PATH),
            "analysis_script_sha256": _sha256(Path(__file__).resolve()),
        },
        "kinematics_and_gait": kinematics,
        "structural": structure,
        "payload_retention_release": payload,
        "tolerance_stacks": tolerances,
        "mass_rollup": mass,
        "print_profiles_summary": {
            "part_definitions": len(profiles),
            "total_printed_quantity": sum(int(row["quantity_per_robot"]) for row in profiles),
            "materials": sorted({str(row["material"]) for row in profiles}),
            "all_have_complete_profile": True,
        },
        "traceability_count": len(traceability),
    }
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    (DATA_DIR / "p3_analysis_results.json").write_text(
        json.dumps(results, indent=2) + "\n", encoding="utf-8"
    )
    write_csv(
        DATA_DIR / "bom.csv",
        bom_rows,
        [
            "bom_id",
            "part_id",
            "part_name",
            "category",
            "quantity",
            "material",
            "process",
            "unit_mass_g",
            "total_mass_g",
            "component_id",
            "requirement_ids",
            "data_source",
            "notes",
        ],
    )
    write_csv(
        DATA_DIR / "print_profiles.csv",
        profiles,
        [
            "part_id",
            "part_name",
            "file_stem",
            "stl_file",
            "quantity_per_robot",
            "material",
            "process",
            "thickness_mm",
            "printer_class",
            "nozzle_mm",
            "layer_height_mm",
            "walls",
            "infill_pattern",
            "infill_percent",
            "orientation",
            "supports",
            "nozzle_temp_c",
            "bed_temp_c",
            "drying",
            "post_processing",
            "min_wall_mm",
            "min_feature_mm",
            "notes",
        ],
    )
    write_csv(
        DATA_DIR / "tolerance_stack.csv",
        tolerances,
        [
            "stack_id",
            "stack_name",
            "contributors",
            "nominal_mm",
            "worst_case_tol_mm",
            "rss_tol_mm",
            "worst_min_mm",
            "worst_max_mm",
            "rss_min_mm",
            "rss_max_mm",
            "spec_min_mm",
            "spec_max_mm",
            "passes",
        ],
    )
    write_csv(
        DATA_DIR / "p3_traceability.csv",
        traceability,
        [
            "artifact_id",
            "artifact",
            "path",
            "evidence_path",
            "requirements",
            "verification_method",
            "status",
        ],
    )

    print(
        "P3 analysis: "
        f"flat margin={kinematics['flat_gait']['min_static_margin_mm']} mm; "
        f"max reach util={kinematics['flat_gait']['max_reach_utilisation']}; "
        f"max torque={max(kinematics['flat_gait']['max_actuator_torque_nm'].values())} Nm; "
        f"structure_pass={structure['all_cases_pass']}; "
        f"payload_pass={payload['retention_passes'] and payload['stored_energy_passes'] and payload['actuation_passes'] and payload['orientation_independent_exit_passes']}; "
        f"tolerance_pass={all(item['passes'] for item in tolerances)}; "
        f"mass={mass['total_mass_kg']} kg payload={mass['payload_fraction'] * 100:.2f}%"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
