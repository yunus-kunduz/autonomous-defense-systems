#!/usr/bin/env python3
"""Run the P6 perception, SLAM and terrain-adaptive autonomy reference scenarios.

All outputs are deterministic host-simulation reference results built with the
Python standard library. They are not sensor measurements, physics-engine
output, bench data, environmental data, or field evidence.
"""

from __future__ import annotations

import bisect
import csv
import hashlib
import json
import math
import random
from pathlib import Path
from typing import Any, Sequence

P6_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = P6_DIR / "data"
PLOTS_DIR = P6_DIR / "plots"
PROJECT_ROOT = P6_DIR.parent
PARAMETERS_PATH = DATA_DIR / "perception_parameters.json"
RESULTS_PATH = DATA_DIR / "p6_analysis_results.json"

LEG_AZIMUTH_DEG: dict[str, float] = {
    "FL": 30.0,
    "FR": -30.0,
    "ML": 90.0,
    "MR": -90.0,
    "RL": 150.0,
    "RR": -150.0,
}
TRIPOD_A = ("FL", "RL", "MR")
TRIPOD_B = ("FR", "RR", "ML")
LEG_NAMES = ("FL", "FR", "ML", "MR", "RL", "RR")


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _round(value: float, digits: int = 6) -> float:
    return round(float(value), digits)


def _wrap(angle: float) -> float:
    while angle > math.pi:
        angle -= 2.0 * math.pi
    while angle <= -math.pi:
        angle += 2.0 * math.pi
    return angle


def _distance(ax: float, ay: float, bx: float, by: float) -> float:
    return math.hypot(ax - bx, ay - by)


def _load_params() -> dict[str, Any]:
    data = json.loads(PARAMETERS_PATH.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise SystemExit("perception_parameters.json must contain a JSON object")
    return data


# ---------------------------------------------------------------------------
# Closed-loop path and pose helpers
# ---------------------------------------------------------------------------


def _build_loop_path(world: dict[str, Any]) -> tuple[list[tuple[float, float]], list[float], float]:
    """Build the rounded-rectangle 20 m x 20 m loop polyline."""
    half = float(world["loop_half_extent_m"])
    radius = float(world["loop_corner_radius_m"])
    cx = float(world["center_x_m"])
    cy = float(world["center_y_m"])
    left = cx - half
    right = cx + half
    bottom = cy - half
    top = cy + half
    points: list[tuple[float, float]] = [(left, cy)]

    def add_line(end: tuple[float, float], steps: int = 160) -> None:
        x0, y0 = points[-1]
        x1, y1 = end
        for index in range(1, steps + 1):
            u = index / steps
            points.append((x0 + (x1 - x0) * u, y0 + (y1 - y0) * u))

    def add_arc(center_x: float, center_y: float, start_rad: float, end_rad: float) -> None:
        for index in range(1, 101):
            angle = start_rad + (end_rad - start_rad) * index / 100.0
            points.append(
                (center_x + radius * math.cos(angle), center_y + radius * math.sin(angle))
            )

    add_line((left, top - radius))
    add_arc(left + radius, top - radius, math.pi, math.pi / 2.0)
    add_line((right - radius, top))
    add_arc(right - radius, top - radius, math.pi / 2.0, 0.0)
    add_line((right, bottom + radius))
    add_arc(right - radius, bottom + radius, 0.0, -math.pi / 2.0)
    add_line((left + radius, bottom))
    add_arc(left + radius, bottom + radius, -math.pi / 2.0, -math.pi)
    add_line((left, cy))
    cumulative = [0.0]
    for index in range(1, len(points)):
        cumulative.append(
            cumulative[-1]
            + _distance(
                points[index - 1][0], points[index - 1][1], points[index][0], points[index][1]
            )
        )
    return points, cumulative, cumulative[-1]


def _sample_path_pose(
    points: Sequence[tuple[float, float]],
    cumulative: Sequence[float],
    total: float,
    s: float,
) -> tuple[float, float, float]:
    """Sample path position and tangent heading at arc length s (clamped)."""
    s = max(0.0, min(total, s))
    if s >= total - 1e-12:
        dx = points[-1][0] - points[-2][0]
        dy = points[-1][1] - points[-2][1]
        return points[-1][0], points[-1][1], math.atan2(dy, dx)
    index = bisect.bisect_right(cumulative, s) - 1
    index = max(0, min(len(points) - 2, index))
    seg_len = cumulative[index + 1] - cumulative[index]
    u = 0.0 if seg_len <= 1e-12 else (s - cumulative[index]) / seg_len
    x0, y0 = points[index]
    x1, y1 = points[index + 1]
    x = x0 + (x1 - x0) * u
    y = y0 + (y1 - y0) * u
    heading = math.atan2(y1 - y0, x1 - x0)
    return x, y, heading


def _relative_pose(
    from_pose: Sequence[float], to_pose: Sequence[float]
) -> tuple[float, float, float]:
    xi, yi, thi = from_pose[0], from_pose[1], from_pose[2]
    xj, yj, thj = to_pose[0], to_pose[1], to_pose[2]
    c = math.cos(thi)
    s = math.sin(thi)
    dx = xj - xi
    dy = yj - yi
    return c * dx + s * dy, -s * dx + c * dy, _wrap(thj - thi)


def _integrate_pose(
    pose: Sequence[float], body_dx: float, body_dy: float, dtheta: float
) -> list[float]:
    x, y, theta = pose[0], pose[1], pose[2]
    heading_mid = theta + 0.5 * dtheta
    c = math.cos(heading_mid)
    s = math.sin(heading_mid)
    return [x + c * body_dx - s * body_dy, y + s * body_dx + c * body_dy, _wrap(theta + dtheta)]


# ---------------------------------------------------------------------------
# Pose-graph SLAM helpers
# ---------------------------------------------------------------------------


def _solve_linear_system(matrix: list[list[float]], rhs: list[float]) -> list[float]:
    size = len(rhs)
    augmented = [matrix[row][:] + [rhs[row]] for row in range(size)]
    for col in range(size):
        pivot = max(range(col, size), key=lambda row: abs(augmented[row][col]))
        if pivot != col:
            augmented[col], augmented[pivot] = augmented[pivot], augmented[col]
        pivot_value = augmented[col][col]
        if abs(pivot_value) < 1e-12:
            continue
        pivot_row = augmented[col]
        for row in range(col + 1, size):
            target = augmented[row]
            factor = target[col] / pivot_value
            if factor == 0.0:
                continue
            target[col] = 0.0
            for index in range(col + 1, size + 1):
                target[index] -= factor * pivot_row[index]
    solution = [0.0] * size
    for row in range(size - 1, -1, -1):
        value = augmented[row][size]
        for col in range(row + 1, size):
            value -= augmented[row][col] * solution[col]
        diag = augmented[row][row]
        solution[row] = 0.0 if abs(diag) < 1e-12 else value / diag
    return solution


def _edge_factor(
    poses: list[list[float]], edge: dict[str, Any]
) -> tuple[list[tuple[int, list[list[float]]]], list[float]]:
    i = int(edge["i"])
    j = int(edge["j"])
    xi, yi, thi = poses[i][0], poses[i][1], poses[i][2]
    xj, yj, thj = poses[j][0], poses[j][1], poses[j][2]
    c = math.cos(thi)
    s = math.sin(thi)
    dx = xj - xi
    dy = yj - yi
    px = c * dx + s * dy
    py = -s * dx + c * dy
    residual = [
        px - float(edge["mx"]),
        py - float(edge["my"]),
        _wrap(thj - thi - float(edge["mtheta"])),
    ]
    jac_i = [[-c, -s, py], [s, -c, -px], [0.0, 0.0, -1.0]]
    jac_j = [[c, s, 0.0], [-s, c, 0.0], [0.0, 0.0, 1.0]]
    return [(i, jac_i), (j, jac_j)], residual


def _landmark_factor(
    poses: list[list[float]], observation: dict[str, Any], sigma_m: float
) -> tuple[list[tuple[int, list[list[float]]]], list[float], float]:
    i = int(observation["keyframe"])
    x, y, theta = poses[i][0], poses[i][1], poses[i][2]
    lx = float(observation["local_x"])
    ly = float(observation["local_y"])
    c = math.cos(theta)
    s = math.sin(theta)
    residual = [
        x + c * lx - s * ly - float(observation["world_x"]),
        y + s * lx + c * ly - float(observation["world_y"]),
    ]
    jac = [[1.0, 0.0, -s * lx - c * ly], [0.0, 1.0, c * lx - s * ly]]
    norm = math.hypot(residual[0], residual[1])
    huber_delta = 3.0 * sigma_m
    robust_weight = 1.0 if norm <= huber_delta else huber_delta / norm
    info = robust_weight / (sigma_m * sigma_m)
    return [(i, jac)], residual, info


def _optimize_pose_graph(
    initial_poses: list[list[float]],
    edges: Sequence[dict[str, Any]],
    landmark_observations: Sequence[dict[str, Any]],
    loc: dict[str, Any],
) -> tuple[list[list[float]], dict[str, Any]]:
    poses = [pose[:] for pose in initial_poses]
    node_count = len(poses)
    size = 3 * node_count
    iterations = int(loc["solver_iterations"])
    damping = float(loc["solver_damping"])
    odom_sigma_m = float(loc["odom_sigma_m"])
    odom_sigma_rad = float(loc["odom_sigma_rad"])
    closure_sigma_m = float(loc["loop_closure_sigma_m"])
    closure_sigma_rad = float(loc["loop_closure_sigma_rad"])
    landmark_sigma = float(loc["landmark_observation_sigma_m"])
    last_step = 0.0
    for _ in range(iterations):
        hessian = [[0.0] * size for _ in range(size)]
        gradient = [0.0] * size

        def accumulate(
            blocks: list[tuple[int, list[list[float]]]],
            residual: list[float],
            info: list[float],
        ) -> None:
            rows = len(residual)
            for node_a, jac_a in blocks:
                base_a = 3 * node_a
                for r in range(rows):
                    weighted = info[r] * residual[r]
                    for c1 in range(3):
                        gradient[base_a + c1] += jac_a[r][c1] * weighted
                for node_b, jac_b in blocks:
                    base_b = 3 * node_b
                    for r in range(rows):
                        info_r = info[r]
                        for c1 in range(3):
                            a_val = jac_a[r][c1]
                            if a_val == 0.0:
                                continue
                            factor = a_val * info_r
                            row = hessian[base_a + c1]
                            for c2 in range(3):
                                b_val = jac_b[r][c2]
                                if b_val != 0.0:
                                    row[base_b + c2] += factor * b_val

        for edge in edges:
            blocks, residual = _edge_factor(poses, edge)
            if bool(edge.get("closure")):
                info = [
                    1.0 / (closure_sigma_m**2),
                    1.0 / (closure_sigma_m**2),
                    1.0 / (closure_sigma_rad**2),
                ]
            else:
                info = [1.0 / (odom_sigma_m**2), 1.0 / (odom_sigma_m**2), 1.0 / (odom_sigma_rad**2)]
            accumulate(blocks, residual, info)
        for observation in landmark_observations:
            blocks, residual, info_scalar = _landmark_factor(poses, observation, landmark_sigma)
            accumulate(blocks, residual, [info_scalar, info_scalar])

        for diag in range(size):
            hessian[diag][diag] += damping
        delta = _solve_linear_system(hessian, [-value for value in gradient])
        last_step = max(abs(value) for value in delta) if delta else 0.0
        for node in range(node_count):
            poses[node][0] += delta[3 * node]
            poses[node][1] += delta[3 * node + 1]
            poses[node][2] = _wrap(poses[node][2] + delta[3 * node + 2])
        if last_step < 1e-7:
            break
    return poses, {"iterations": iterations, "last_step_max": _round(last_step, 9)}


def _observe_landmarks(
    truth_pose: Sequence[float],
    landmarks: Sequence[Sequence[float]],
    sensors: dict[str, Any],
    rng: random.Random,
) -> list[dict[str, Any]]:
    lidar = sensors["lidar"]
    range_min = float(lidar["range_min_m"])
    range_max = float(lidar["range_max_m"])
    range_noise = float(lidar["range_noise_m"])
    bearing_noise = math.radians(float(lidar["bearing_noise_deg"]))
    outlier_fraction = float(lidar["outlier_fraction"])
    outlier_offset = float(lidar["outlier_offset_m"])
    observations: list[dict[str, Any]] = []
    x, y, theta = truth_pose[0], truth_pose[1], truth_pose[2]
    for index, landmark in enumerate(landmarks):
        lx_world = float(landmark[0])
        ly_world = float(landmark[1])
        dx = lx_world - x
        dy = ly_world - y
        true_range = math.hypot(dx, dy)
        if true_range < range_min or true_range > range_max:
            continue
        bearing = _wrap(math.atan2(dy, dx) - theta)
        measured_range = true_range + rng.gauss(0.0, range_noise)
        measured_bearing = bearing + rng.gauss(0.0, bearing_noise)
        outlier = rng.random() < outlier_fraction
        if outlier:
            measured_range += outlier_offset
        local_x = measured_range * math.cos(measured_bearing)
        local_y = measured_range * math.sin(measured_bearing)
        observations.append(
            {
                "landmark": index,
                "world_x": lx_world,
                "world_y": ly_world,
                "local_x": local_x,
                "local_y": local_y,
                "range_m": measured_range,
                "outlier": outlier,
            }
        )
    return observations


# ---------------------------------------------------------------------------
# Localization and SLAM scenario
# ---------------------------------------------------------------------------


def _simulate_localization(
    params: dict[str, Any], scenario_name: str
) -> tuple[dict[str, Any], dict[str, Any]]:
    world = params["world"]
    loc = params["localization"]
    sensors = params["sensors"]
    gait = params["gait"]
    seed = int(loc["scenario_seeds"][scenario_name])
    rng = random.Random(seed)
    points, cumulative, total = _build_loop_path(world)
    dt = float(loc["dt_s"])
    speed = 2.0 * float(gait["flat_stride_mm"]) / 1000.0 / float(gait["gait_period_s"])
    duration = total / speed
    landmarks = world["landmarks_m"]
    spacing = float(loc["keyframe_spacing_m"])
    target_distances = [index * spacing for index in range(int(total // spacing) + 1)]
    if total - target_distances[-1] > 0.05:
        target_distances.append(total)
    else:
        target_distances[-1] = total

    start_x = float(world["loop_start_x_m"])
    start_y = float(world["loop_start_y_m"])
    start_pose = _sample_path_pose(points, cumulative, total, 0.0)
    fused_pose = [start_pose[0], start_pose[1], start_pose[2]]
    open_pose = [start_pose[0], start_pose[1], start_pose[2]]
    initial_drift = _distance(start_pose[0], start_pose[1], start_x, start_y)
    if initial_drift > 1e-6:
        raise SystemExit("loop start coordinate mismatch")

    imu = sensors["imu"]
    leg = sensors["leg_odometry"]
    vio = sensors["vio"]
    w_leg = float(loc["fused_leg_weight"])
    w_vio = float(loc["fused_vio_weight"])
    slip_pulses = loc["slip_pulses_s"]

    keyframes: list[dict[str, Any]] = []
    landmark_observations: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    preview: list[dict[str, float]] = []

    def add_keyframe(s_value: float, kf_index: int) -> None:
        truth = _sample_path_pose(points, cumulative, total, s_value)
        fused_snapshot = [fused_pose[0], fused_pose[1], fused_pose[2]]
        open_snapshot = [open_pose[0], open_pose[1], open_pose[2]]
        if keyframes:
            previous = keyframes[-1]["fused_pose"]
            mx, my, mtheta = _relative_pose(previous, fused_snapshot)
            edges.append(
                {
                    "i": kf_index - 1,
                    "j": kf_index,
                    "mx": mx,
                    "my": my,
                    "mtheta": mtheta,
                    "closure": False,
                }
            )
        observations = _observe_landmarks(truth, landmarks, sensors, rng)
        for obs in observations:
            obs["keyframe"] = kf_index
            landmark_observations.append(obs)
        keyframes.append(
            {
                "index": kf_index,
                "s_m": s_value,
                "truth_pose": [truth[0], truth[1], truth[2]],
                "fused_pose": fused_snapshot,
                "open_pose": open_snapshot,
                "landmark_count": len(observations),
            }
        )

    add_keyframe(0.0, 0)
    next_target_index = 1
    next_preview_time = 0.0
    t = 0.0
    s_travel = 0.0
    while s_travel < total - 1e-9:
        ds = min(speed * dt, total - s_travel)
        step_dt = ds / speed
        current = _sample_path_pose(points, cumulative, total, s_travel)
        following = _sample_path_pose(points, cumulative, total, s_travel + ds)
        omega_true = _wrap(following[2] - current[2]) / step_dt
        slip = 0.0
        for pulse in slip_pulses:
            if float(pulse[0]) <= t < float(pulse[1]):
                slip -= float(leg["slip_pulse_m_s"])
        leg_speed = (
            speed * (1.0 + float(leg["scale_bias_fraction"]))
            + rng.gauss(0.0, float(leg["speed_noise_m_s"]))
            + slip
        )
        imu_rate = (
            omega_true
            + float(imu["yaw_rate_bias_rad_s"])
            + rng.gauss(0.0, float(imu["yaw_rate_noise_rad_s"]))
        )
        vio_dx = ds * (1.0 + float(vio["scale_bias_fraction"])) + rng.gauss(
            0.0, float(vio["position_noise_m"])
        )
        vio_dy = rng.gauss(0.0, float(vio["position_noise_m"]))
        vio_dtheta = omega_true * step_dt + rng.gauss(0.0, float(vio["yaw_noise_rad"]))
        fused_fwd = w_leg * leg_speed * step_dt + w_vio * vio_dx
        fused_lat = w_vio * vio_dy
        fused_dtheta = w_leg * imu_rate * step_dt + w_vio * vio_dtheta
        fused_pose = _integrate_pose(fused_pose, fused_fwd, fused_lat, fused_dtheta)
        open_pose = _integrate_pose(open_pose, leg_speed * step_dt, 0.0, imu_rate * step_dt)
        t += step_dt
        s_travel += ds
        while (
            next_target_index < len(target_distances)
            and s_travel >= target_distances[next_target_index] - 1e-9
        ):
            add_keyframe(target_distances[next_target_index], next_target_index)
            next_target_index += 1
        if s_travel >= total - 1e-9 and next_target_index < len(target_distances):
            add_keyframe(total, next_target_index)
            next_target_index += 1
        if t >= next_preview_time - 1e-9:
            truth_preview = _sample_path_pose(points, cumulative, total, s_travel)
            preview.append(
                {
                    "t_s": _round(t, 3),
                    "truth_x": _round(truth_preview[0], 4),
                    "truth_y": _round(truth_preview[1], 4),
                    "truth_theta": _round(truth_preview[2], 5),
                    "fused_x": _round(fused_pose[0], 4),
                    "fused_y": _round(fused_pose[1], 4),
                    "open_x": _round(open_pose[0], 4),
                    "open_y": _round(open_pose[1], 4),
                }
            )
            next_preview_time += 1.0
    if len(keyframes) < 2:
        raise SystemExit("not enough keyframes")
    final_truth = keyframes[-1]["truth_pose"]
    final_fused_initial = keyframes[-1]["fused_pose"]
    final_open = keyframes[-1]["open_pose"]
    start_fused = keyframes[0]["fused_pose"]
    loop_gate = float(loc["loop_closure_gate_m"])
    loop_gate_angle = math.radians(float(loc["loop_closure_gate_deg"]))
    estimated_loop_distance = _distance(
        final_fused_initial[0], final_fused_initial[1], start_fused[0], start_fused[1]
    )
    estimated_loop_heading = abs(_wrap(final_fused_initial[2] - start_fused[2]))
    loop_detected = (
        estimated_loop_distance <= loop_gate and estimated_loop_heading <= loop_gate_angle
    )
    if not loop_detected:
        raise SystemExit(
            f"{scenario_name}: loop closure gate not met ({estimated_loop_distance:.3f} m, "
            f"{math.degrees(estimated_loop_heading):.2f} deg)"
        )
    closure_rng = random.Random(seed + 1000)
    closure_measurement = [
        closure_rng.gauss(0.0, 0.01),
        closure_rng.gauss(0.0, 0.01),
        closure_rng.gauss(0.0, 0.003),
    ]
    closure_edge = {
        "i": 0,
        "j": len(keyframes) - 1,
        "mx": closure_measurement[0],
        "my": closure_measurement[1],
        "mtheta": closure_measurement[2],
        "closure": True,
    }
    edges.append(closure_edge)
    initial_poses = [kf["fused_pose"][:] for kf in keyframes]
    closure_residual_before = _distance(
        initial_poses[-1][0], initial_poses[-1][1], initial_poses[0][0], initial_poses[0][1]
    )
    optimized, solver = _optimize_pose_graph(initial_poses, edges, landmark_observations, loc)

    truth_poses = [kf["truth_pose"] for kf in keyframes]
    open_end_error = _distance(final_open[0], final_open[1], final_truth[0], final_truth[1])
    fused_end_error = _distance(
        final_fused_initial[0], final_fused_initial[1], final_truth[0], final_truth[1]
    )
    optimized_errors = [
        _distance(
            optimized[index][0], optimized[index][1], truth_poses[index][0], truth_poses[index][1]
        )
        for index in range(len(keyframes))
    ]
    optimized_end_error = optimized_errors[-1]
    ate_rmse = math.sqrt(sum(value * value for value in optimized_errors) / len(optimized_errors))
    closure_residual_after = _distance(
        optimized[-1][0], optimized[-1][1], optimized[0][0], optimized[0][1]
    )
    loop_closure_error = _distance(
        optimized[-1][0], optimized[-1][1], truth_poses[-1][0], truth_poses[-1][1]
    )
    drift_percent = 100.0 * optimized_end_error / total
    open_loop_drift_percent = 100.0 * open_end_error / total
    fused_open_loop_drift_percent = 100.0 * fused_end_error / total
    max_drift = float(loc["max_relative_drift_percent"])
    max_closure = float(loc["max_loop_closure_error_m"])
    outlier_count = sum(1 for obs in landmark_observations if bool(obs["outlier"]))
    result: dict[str, Any] = {
        "seed": seed,
        "path_length_m": _round(total, 3),
        "duration_s": _round(duration, 2),
        "speed_m_s": _round(speed, 4),
        "keyframes": len(keyframes),
        "landmark_observations": len(landmark_observations),
        "landmark_outliers": outlier_count,
        "gnss_used": False,
        "loop_closure": {
            "detected": loop_detected,
            "gate_m": _round(loop_gate, 3),
            "gate_deg": _round(math.degrees(loop_gate_angle), 2),
            "estimated_distance_before_m": _round(estimated_loop_distance, 4),
            "estimated_heading_before_deg": _round(math.degrees(estimated_loop_heading), 3),
            "residual_before_m": _round(closure_residual_before, 4),
            "residual_after_m": _round(closure_residual_after, 4),
            "error_after_m": _round(loop_closure_error, 4),
        },
        "open_loop_leg_imu_drift_percent": _round(open_loop_drift_percent, 3),
        "fused_open_loop_drift_percent": _round(fused_open_loop_drift_percent, 3),
        "slam_drift_percent": _round(drift_percent, 3),
        "slam_final_error_m": _round(optimized_end_error, 4),
        "slam_ate_rmse_m": _round(ate_rmse, 4),
        "slam_max_error_m": _round(max(optimized_errors), 4),
        "thresholds": {
            "max_relative_drift_percent": max_drift,
            "max_loop_closure_error_m": max_closure,
        },
        "passes": drift_percent <= max_drift and loop_closure_error <= max_closure,
        "solver": solver,
    }
    plot_data = {
        "truth": [
            [
                _round(_sample_path_pose(points, cumulative, total, total * i / 400.0)[0], 3),
                _round(_sample_path_pose(points, cumulative, total, total * i / 400.0)[1], 3),
            ]
            for i in range(401)
        ],
        "open_loop": [
            [_round(item["open_x"], 3), _round(item["open_y"], 3)] for item in preview[::4]
        ],
        "slam": [[_round(pose[0], 3), _round(pose[1], 3)] for pose in optimized[::2]],
        "landmarks": [[float(point[0]), float(point[1])] for point in landmarks],
        "loop_point": [
            _round(optimized[-1][0], 3),
            _round(optimized[-1][1], 3),
        ],
        "preview": preview,
    }
    return result, plot_data


def _run_localization_scenarios(
    params: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any]]:
    loc = params["localization"]
    s1, plot_data = _simulate_localization(params, "S1_gnss_denied_mapped_loop")
    s2_base, s2_plot_data = _simulate_localization(params, "S2_gnss_spoofing_rejected")
    offset_x = float(loc["gnss_spoof_offset_x_m"])
    offset_y = float(loc["gnss_spoof_offset_y_m"])
    gate = float(params["sensors"]["gnss"]["spoof_innovation_gate_m"])
    spoof_start = float(loc["gnss_spoof_start_s"])
    fix_count = 0
    accepted = 0
    rejected = 0
    max_innovation = 0.0
    for sample in s2_plot_data["preview"]:
        if float(sample["t_s"]) < spoof_start:
            continue
        truth_x = float(sample["truth_x"])
        truth_y = float(sample["truth_y"])
        # Publish the spoofed fix while the fused estimator prediction remains autonomous.
        prediction_x = float(sample["fused_x"])
        prediction_y = float(sample["fused_y"])
        measured_x = truth_x + offset_x
        measured_y = truth_y + offset_y
        innovation = _distance(measured_x, measured_y, prediction_x, prediction_y)
        max_innovation = max(max_innovation, innovation)
        fix_count += 1
        if innovation <= gate:
            accepted += 1
        else:
            rejected += 1
    s2: dict[str, Any] = {
        "seed": int(s2_base["seed"]),
        "gnss_fixes_after_spoof_start": fix_count,
        "spoof_fixes_rejected": rejected,
        "spoof_fixes_accepted": accepted,
        "innovation_gate_m": _round(gate, 3),
        "max_spoof_innovation_m": _round(max_innovation, 4),
        "spoof_offset_x_m": _round(offset_x, 2),
        "spoof_offset_y_m": _round(offset_y, 2),
        "slam_drift_percent": s2_base["slam_drift_percent"],
        "slam_final_error_m": s2_base["slam_final_error_m"],
        "spoof_affects_pose": accepted > 0,
        "passes": accepted == 0 and rejected > 0 and bool(s2_base["passes"]),
    }
    initial_conf = float(loc["localization_confidence_initial"])
    hold = float(loc["dropout_hold_s"])
    decay = float(loc["dropout_decay_per_s"])
    threshold = float(loc["min_localization_confidence"])
    loss_time = float(loc["sensor_dropout_time_s"])
    decay_time = max(0.0, (initial_conf - threshold) / decay)
    detection_time = loss_time + hold + decay_time
    s3: dict[str, Any] = {
        "seed": int(loc["scenario_seeds"]["S3_sensor_dropout_failsafe"]),
        "sensor_dropout_time_s": _round(loss_time, 2),
        "hold_time_s": _round(hold, 2),
        "confidence_decay_per_s": _round(decay, 3),
        "initial_confidence": _round(initial_conf, 3),
        "confidence_at_loss_time": _round(initial_conf, 3),
        "confidence_at_detection": _round(threshold, 3),
        "confidence_threshold": _round(threshold, 3),
        "localization_loss_detected_s": _round(detection_time, 2),
        "detection_delay_s": _round(detection_time - loss_time, 2),
        "failsafe_action": "SAFE_STOP",
        "placement_inhibited": True,
        "passes": detection_time - loss_time <= 10.0 and threshold > 0.0,
    }
    summary = {
        "scenario_count": 3,
        "reference_scenario": "S1_gnss_denied_mapped_loop",
        "max_relative_drift_percent": max(
            float(s1["slam_drift_percent"]), float(s2["slam_drift_percent"])
        ),
        "max_loop_closure_error_m": float(s1["loop_closure"]["error_after_m"]),
        "all_pass": bool(s1["passes"]) and bool(s2["passes"]) and bool(s3["passes"]),
        "gnss_used_in_reference": False,
        "limits": "2-D pose-graph SLAM with surveyed landmarks in a mapped 20 m x 20 m loop; no unknown-environment SLAM, no 3-D LiDAR map, no visual place-recognition descriptor and no physics-based sensor degradation.",
    }
    return {
        "S1_gnss_denied_mapped_loop": s1,
        "S2_gnss_spoofing_rejected": s2,
        "S3_sensor_dropout_failsafe": s3,
        "summary": summary,
    }, plot_data


# ---------------------------------------------------------------------------
# Obstacle and person safety scenarios
# ---------------------------------------------------------------------------


def _surface_clearance(
    robot_x: float,
    robot_y: float,
    robot_radius: float,
    target_x: float,
    target_y: float,
    target_radius: float,
) -> float:
    return max(0.0, _distance(robot_x, robot_y, target_x, target_y) - robot_radius - target_radius)


def _braking_distance(speed_m_s: float, decel_m_s2: float) -> float:
    """Distance travelled from speed_m_s to rest at a constant deceleration."""
    if decel_m_s2 <= 0.0:
        return float("inf")
    return speed_m_s * speed_m_s / (2.0 * decel_m_s2)


def _run_obstacle_scenarios(
    params: dict[str, Any],
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    obstacle_params = params["obstacle"]
    scenarios = obstacle_params["scenarios"]
    dt = float(obstacle_params["dt_s"])
    robot_radius = float(obstacle_params["robot_radius_m"])
    detect_range = float(obstacle_params["detect_range_m"])
    min_clearance_req = float(obstacle_params["min_clearance_m"])
    target_clearance = float(obstacle_params["avoid_clearance_target_m"])
    estop_range = float(obstacle_params["estop_range_m"])
    obstacle_radius = float(obstacle_params["obstacle_radius_m"])
    decel = float(obstacle_params["stopping_decel_m_s2"])
    event_rows: list[dict[str, Any]] = []
    results: dict[str, Any] = {}

    # O1: static obstacle avoidance.
    cfg = scenarios["O1_static_obstacle_avoid"]
    rng = random.Random(int(cfg["seed"]))
    speed = float(cfg["speed_m_s"])
    length = float(cfg["corridor_length_m"])
    obstacle_x = float(cfg["obstacle_x_m"])
    obstacle_y = float(cfg["obstacle_y_m"])
    lateral_offset = robot_radius + obstacle_radius + target_clearance
    x = 0.0
    y = 0.0
    t = 0.0
    avoided = False
    detected = False
    detected_range = 0.0
    min_clearance = float("inf")
    min_clearance_x = 0.0
    while x <= length:
        range_surface = _surface_clearance(
            x, y, robot_radius, obstacle_x, obstacle_y, obstacle_radius
        )
        # Measure with LiDAR noise; detection is declared at the first valid return <= 3 m.
        measured_range = max(0.0, range_surface + rng.gauss(0.0, 0.02))
        if not detected and measured_range <= detect_range:
            detected = True
            detected_range = measured_range
            avoided = True
            event_rows.append(
                {
                    "scenario": "O1_static_obstacle_avoid",
                    "event": "obstacle_detected_avoid_start",
                    "time_s": _round(t, 3),
                    "target_type": "static_obstacle",
                    "range_m": _round(measured_range, 3),
                    "clearance_m": _round(range_surface, 3),
                    "speed_m_s": _round(speed, 3),
                    "action": "AVOID_LATERAL",
                    "passes": measured_range <= detect_range,
                }
            )
        desired_y = -lateral_offset if avoided and x < obstacle_x + 1.0 else 0.0
        delta = desired_y - y
        max_step = 0.6 * dt
        y += max(-max_step, min(max_step, delta))
        x += speed * dt
        t += dt
        clearance = _surface_clearance(x, y, robot_radius, obstacle_x, obstacle_y, obstacle_radius)
        if clearance < min_clearance:
            min_clearance = clearance
            min_clearance_x = x
    passes_o1 = (
        detected
        and avoided
        and min_clearance >= min_clearance_req
        and detected_range <= detect_range
    )
    event_rows.append(
        {
            "scenario": "O1_static_obstacle_avoid",
            "event": "closest_approach",
            "time_s": _round(min_clearance_x / speed, 3),
            "target_type": "static_obstacle",
            "range_m": _round(min_clearance, 3),
            "clearance_m": _round(min_clearance, 3),
            "speed_m_s": _round(speed, 3),
            "action": "MAINTAIN_CLEARANCE",
            "passes": min_clearance >= min_clearance_req,
        }
    )
    results["O1_static_obstacle_avoid"] = {
        "seed": int(cfg["seed"]),
        "detected": detected,
        "detected_range_m": _round(detected_range, 3),
        "min_clearance_m": _round(min_clearance, 3),
        "min_clearance_requirement_m": _round(min_clearance_req, 3),
        "lateral_offset_m": _round(lateral_offset, 3),
        "action": "AVOID_LATERAL",
        "passes": passes_o1,
    }

    # O2: dynamic person crossing; stop before the crossing point.
    cfg = scenarios["O2_person_crossing_stop"]
    rng = random.Random(int(cfg["seed"]))
    speed = float(cfg["speed_m_s"])
    length = float(cfg["corridor_length_m"])
    person_x = float(cfg["person_x_m"])
    person_start_y = float(cfg["person_start_y_m"])
    person_speed = float(cfg["person_speed_m_s"])
    person_cross_start = float(cfg["person_cross_start_s"])
    person_radius = float(obstacle_params["person_radius_m"])
    x = 0.0
    v = speed
    t = 0.0
    stopping = False
    detected = False
    detected_range = 0.0
    stop_start_time = 0.0
    stop_complete_time: float | None = None
    min_clearance = float("inf")
    min_clearance_time = 0.0
    while t <= 24.0:
        if t >= person_cross_start:
            person_y = person_start_y + person_speed * (t - person_cross_start)
        else:
            person_y = person_start_y
        clearance = _surface_clearance(x, 0.0, robot_radius, person_x, person_y, person_radius)
        measured_range = max(0.0, clearance + rng.gauss(0.0, 0.02))
        if not detected and measured_range <= detect_range:
            detected = True
            detected_range = measured_range
            stopping = True
            stop_start_time = t
            event_rows.append(
                {
                    "scenario": "O2_person_crossing_stop",
                    "event": "person_detected_stop_start",
                    "time_s": _round(t, 3),
                    "target_type": "person",
                    "range_m": _round(measured_range, 3),
                    "clearance_m": _round(clearance, 3),
                    "speed_m_s": _round(v, 3),
                    "action": "STOP_FOR_PERSON",
                    "passes": measured_range <= detect_range,
                }
            )
        if stopping:
            v = max(0.0, v - decel * dt)
            if v <= 1e-9 and stop_complete_time is None:
                stop_complete_time = t
        x = min(length, x + v * dt)
        t += dt
        clearance = _surface_clearance(x, 0.0, robot_radius, person_x, person_y, person_radius)
        if clearance < min_clearance:
            min_clearance = clearance
            min_clearance_time = t
    passes_o2 = (
        detected
        and stopping
        and min_clearance >= min_clearance_req
        and stop_complete_time is not None
    )
    event_rows.append(
        {
            "scenario": "O2_person_crossing_stop",
            "event": "minimum_clearance",
            "time_s": _round(min_clearance_time, 3),
            "target_type": "person",
            "range_m": _round(min_clearance, 3),
            "clearance_m": _round(min_clearance, 3),
            "speed_m_s": 0.0,
            "action": "STOP_FOR_PERSON",
            "passes": min_clearance >= min_clearance_req,
        }
    )
    results["O2_person_crossing_stop"] = {
        "seed": int(cfg["seed"]),
        "detected": detected,
        "detected_range_m": _round(detected_range, 3),
        "stop_start_time_s": _round(stop_start_time, 2),
        "stop_complete_time_s": _round(stop_complete_time, 2)
        if stop_complete_time is not None
        else None,
        "min_clearance_m": _round(min_clearance, 3),
        "min_clearance_requirement_m": _round(min_clearance_req, 3),
        "action": "STOP_FOR_PERSON",
        "passes": passes_o2,
    }

    # O3: sudden close-range person; emergency stop must command within 0.15 m.
    # The optimistic clearance assumes an instantaneous stop after the latency;
    # the braking-aware clearance also removes the stopping distance v^2/(2a).
    cfg = scenarios["O3_sudden_person_estop"]
    speed = float(cfg["speed_m_s"])
    initial_range = float(cfg["initial_range_m"])
    person_radius = float(cfg["person_radius_m"])
    cycle_ms = int(obstacle_params["estop_cycle_ms"])
    latency_s = cycle_ms / 1000.0
    travel_before_stop = speed * latency_s
    braking_distance = _braking_distance(speed, decel)
    final_clearance = initial_range - travel_before_stop
    braking_aware_clearance = final_clearance - braking_distance
    estop_triggered = initial_range <= estop_range
    passes_o3 = (
        estop_triggered
        and braking_aware_clearance >= 0.0
        and latency_s <= float(obstacle_params["max_sensor_latency_ms"]) / 1000.0
    )
    event_rows.append(
        {
            "scenario": "O3_sudden_person_estop",
            "event": "emergency_stop_commanded",
            "time_s": _round(latency_s, 3),
            "target_type": "person",
            "range_m": _round(initial_range, 3),
            "clearance_m": _round(braking_aware_clearance, 3),
            "speed_m_s": 0.0,
            "action": "EMERGENCY_STOP",
            "passes": passes_o3,
        }
    )
    results["O3_sudden_person_estop"] = {
        "seed": int(cfg["seed"]),
        "initial_range_m": _round(initial_range, 3),
        "estop_range_threshold_m": _round(estop_range, 3),
        "estop_triggered": estop_triggered,
        "estop_latency_ms": cycle_ms,
        "latency_travel_m": _round(travel_before_stop, 4),
        "stopping_decel_m_s2": _round(decel, 3),
        "braking_distance_m": _round(braking_distance, 4),
        "final_clearance_m": _round(final_clearance, 3),
        "braking_aware_clearance_m": _round(braking_aware_clearance, 3),
        "person_radius_m": _round(person_radius, 3),
        "action": "EMERGENCY_STOP",
        "passes": passes_o3,
    }

    # O4: perception loss while moving; safe stop and placement inhibit.
    cfg = scenarios["O4_perception_loss_safe_stop"]
    speed = float(cfg["speed_m_s"])
    loss_time = float(cfg["loss_time_s"])
    detection_latency = cycle_ms / 1000.0
    stop_time = speed / decel
    stopping_distance = _braking_distance(speed, decel)
    safe_stop_time = loss_time + detection_latency + stop_time
    passes_o4 = bool(params["safety"]["perception_loss_stops_motion"]) and detection_latency <= 0.2
    event_rows.append(
        {
            "scenario": "O4_perception_loss_safe_stop",
            "event": "perception_invalid_safe_stop",
            "time_s": _round(safe_stop_time, 3),
            "target_type": "sensor_fault",
            "range_m": 0.0,
            "clearance_m": 0.0,
            "speed_m_s": 0.0,
            "action": "SAFE_STOP_PLACEMENT_INHIBITED",
            "passes": passes_o4,
        }
    )
    results["O4_perception_loss_safe_stop"] = {
        "seed": int(cfg["seed"]),
        "loss_time_s": _round(loss_time, 2),
        "detection_latency_ms": cycle_ms,
        "stopping_distance_m": _round(stopping_distance, 4),
        "safe_stop_time_s": _round(safe_stop_time, 3),
        "placement_inhibited": True,
        "action": "SAFE_STOP",
        "passes": passes_o4,
    }

    summary = {
        "scenario_count": 4,
        "min_clearance_m": _round(
            min(
                float(results["O1_static_obstacle_avoid"]["min_clearance_m"]),
                float(results["O2_person_crossing_stop"]["min_clearance_m"]),
            ),
            3,
        ),
        "clearance_requirement_m": _round(min_clearance_req, 3),
        "estop_range_requirement_m": _round(estop_range, 3),
        "all_pass": all(bool(results[name]["passes"]) for name in results),
    }
    return {"scenarios": results, "summary": summary}, event_rows


# ---------------------------------------------------------------------------
# Terrain-adaptive gait reference scenarios
# ---------------------------------------------------------------------------


def _polygon_margin(triangle: Sequence[tuple[float, float]], point: tuple[float, float]) -> float:
    px, py = point

    def cross(a: tuple[float, float], b: tuple[float, float], c: tuple[float, float]) -> float:
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    signs = [cross(triangle[i], triangle[(i + 1) % 3], point) for i in range(3)]
    inside = not (any(value < -1e-9 for value in signs) and any(value > 1e-9 for value in signs))
    if not inside:
        return -min(math.hypot(px - vx, py - vy) for vx, vy in triangle)
    distances: list[float] = []
    for index in range(3):
        x1, y1 = triangle[index]
        x2, y2 = triangle[(index + 1) % 3]
        length = math.hypot(x2 - x1, y2 - y1)
        if length < 1e-9:
            distances.append(math.hypot(px - x1, py - y1))
        else:
            distances.append(abs((x2 - x1) * (y1 - py) - (x1 - px) * (y2 - y1)) / length)
    return min(distances)


def _static_margin_mm(stride_mm: float, slope_deg: float, gait: dict[str, Any]) -> float:
    radius = float(gait["nominal_stance_radius_mm"])
    com_offset = float(gait["com_offset_mm"])
    samples = int(gait["sample_count"])
    directions = int(gait["com_offset_directions"])
    cg_height = float(gait["cg_height_mm"])
    shift = cg_height * math.tan(math.radians(slope_deg))
    offset_angles = [2.0 * math.pi * index / directions for index in range(directions)]
    azimuths = {leg: math.radians(LEG_AZIMUTH_DEG[leg]) for leg in LEG_NAMES}
    min_margin = float("inf")
    for sample in range(samples):
        phase = sample / samples
        stance_group = TRIPOD_B if phase < 0.5 else TRIPOD_A
        stance_phase = (phase % 0.5) / 0.5
        triangle: list[tuple[float, float]] = []
        for leg in stance_group:
            alpha = azimuths[leg]
            x = radius * math.cos(alpha) + stride_mm / 2.0 - stride_mm * stance_phase
            y = radius * math.sin(alpha)
            triangle.append((x, y))
        margin = min(
            _polygon_margin(
                triangle,
                (
                    -shift + com_offset * math.cos(angle),
                    com_offset * math.sin(angle),
                ),
            )
            for angle in offset_angles
        )
        min_margin = min(min_margin, margin)
    return min_margin


def _stride_for_slope(slope_deg: float, gait: dict[str, Any]) -> float:
    flat = float(gait["flat_stride_mm"])
    minimum = float(gait["min_slope_stride_mm"])
    reduction = float(gait["stride_reduction_mm_per_deg"])
    return max(minimum, min(flat, flat - reduction * slope_deg))


def _run_gait_scenarios(
    params: dict[str, Any],
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    gait = params["gait"]
    margin_target = float(gait["min_static_margin_mm"])
    period = float(gait["gait_period_s"])
    min_stance = int(gait["min_stance_legs"])
    scenario_seeds = gait["scenario_seeds"]
    events: list[dict[str, Any]] = []
    results: dict[str, Any] = {}

    def record(
        scenario: str,
        event: str,
        time_s: float,
        slope: float,
        stride: float,
        margin: float,
        speed: float,
        stance_legs: int,
        action: str,
        passes: bool,
    ) -> None:
        events.append(
            {
                "scenario": scenario,
                "event": event,
                "time_s": _round(time_s, 3),
                "slope_deg": _round(slope, 2),
                "stride_mm": _round(stride, 2),
                "static_margin_mm": _round(margin, 3),
                "speed_m_s": _round(speed, 4),
                "stance_legs": stance_legs,
                "action": action,
                "passes": passes,
            }
        )

    # G1 flat nominal.
    margin_flat = _static_margin_mm(float(gait["flat_stride_mm"]), 0.0, gait)
    speed_flat = 2.0 * float(gait["flat_stride_mm"]) / 1000.0 / period
    passes_g1 = margin_flat >= margin_target and speed_flat >= 0.3 and min_stance >= 3
    record(
        "G1_flat_nominal",
        "nominal_cycle",
        0.3,
        0.0,
        float(gait["flat_stride_mm"]),
        margin_flat,
        speed_flat,
        3,
        "WALK_NOMINAL",
        passes_g1,
    )
    results["G1_flat_nominal"] = {
        "seed": int(scenario_seeds["G1_flat_nominal"]),
        "slope_deg": 0.0,
        "stride_mm": _round(float(gait["flat_stride_mm"]), 2),
        "static_margin_mm": _round(margin_flat, 3),
        "margin_target_mm": _round(margin_target, 3),
        "speed_m_s": _round(speed_flat, 4),
        "swing_lift_mm": _round(float(gait["flat_lift_mm"]), 2),
        "min_stance_legs": 3,
        "passes": passes_g1,
    }

    # G2 10 deg slope.
    stride_10 = _stride_for_slope(10.0, gait)
    margin_10 = _static_margin_mm(stride_10, 10.0, gait)
    speed_10 = 2.0 * stride_10 / 1000.0 / period
    passes_g2 = margin_10 >= margin_target and min_stance >= 3
    record(
        "G2_slope_10deg",
        "slope_adapt",
        0.3,
        10.0,
        stride_10,
        margin_10,
        speed_10,
        3,
        "ADAPT_STRIDE_LIFT_PITCH",
        passes_g2,
    )
    results["G2_slope_10deg"] = {
        "seed": int(scenario_seeds["G2_slope_10deg"]),
        "slope_deg": 10.0,
        "stride_mm": _round(stride_10, 2),
        "static_margin_mm": _round(margin_10, 3),
        "margin_target_mm": _round(margin_target, 3),
        "speed_m_s": _round(speed_10, 4),
        "swing_lift_mm": _round(float(gait["max_lift_mm"]), 2),
        "min_stance_legs": 3,
        "passes": passes_g2,
    }

    # G3 20 deg slope adapted 40 mm stride and full-stride prohibition.
    stride_20 = _stride_for_slope(20.0, gait)
    margin_20 = _static_margin_mm(stride_20, 20.0, gait)
    full_stride_margin_20 = _static_margin_mm(float(gait["flat_stride_mm"]), 20.0, gait)
    speed_20 = 2.0 * stride_20 / 1000.0 / period
    prohibited_full = full_stride_margin_20 < margin_target
    passes_g3 = (
        margin_20 >= margin_target and prohibited_full and stride_20 <= 40.0 and min_stance >= 3
    )
    record(
        "G3_slope_20deg_adapted",
        "slope_adapt",
        0.3,
        20.0,
        stride_20,
        margin_20,
        speed_20,
        3,
        "ADAPT_STRIDE_LIMIT_40MM",
        passes_g3,
    )
    record(
        "G3_slope_20deg_adapted",
        "full_stride_rejected",
        0.3,
        20.0,
        float(gait["flat_stride_mm"]),
        full_stride_margin_20,
        speed_flat,
        3,
        "PROHIBIT_FULL_STRIDE",
        prohibited_full,
    )
    results["G3_slope_20deg_adapted"] = {
        "seed": int(scenario_seeds["G3_slope_20deg_adapted"]),
        "slope_deg": 20.0,
        "stride_mm": _round(stride_20, 2),
        "static_margin_mm": _round(margin_20, 3),
        "full_stride_margin_mm": _round(full_stride_margin_20, 3),
        "full_stride_prohibited": prohibited_full,
        "margin_target_mm": _round(margin_target, 3),
        "speed_m_s": _round(speed_20, 4),
        "speed_requirement_m_s": 0.3,
        "slope_speed_below_nominal": speed_20 < 0.3,
        "swing_lift_mm": _round(float(gait["max_lift_mm"]), 2),
        "min_stance_legs": 3,
        "passes": passes_g3,
    }

    # G4 mixed slope profile.
    mixed_rows: list[dict[str, float]] = []
    for index, slope in enumerate(gait["mixed_slope_profile_deg"]):
        slope_value = float(slope)
        stride = _stride_for_slope(slope_value, gait)
        margin = _static_margin_mm(stride, slope_value, gait)
        speed = 2.0 * stride / 1000.0 / period
        mixed_rows.append(
            {
                "segment": index,
                "slope_deg": slope_value,
                "stride_mm": _round(stride, 2),
                "static_margin_mm": _round(margin, 3),
                "speed_m_s": _round(speed, 4),
            }
        )
        record(
            "G4_mixed_slope",
            f"segment_{index}",
            index * period,
            slope_value,
            stride,
            margin,
            speed,
            3,
            "ADAPT_WITHIN_ONE_CYCLE",
            margin >= margin_target,
        )
    min_mixed_margin = min(row["static_margin_mm"] for row in mixed_rows)
    passes_g4 = min_mixed_margin >= margin_target and min_stance >= 3
    results["G4_mixed_slope"] = {
        "seed": int(scenario_seeds["G4_mixed_slope"]),
        "segments": mixed_rows,
        "min_static_margin_mm": _round(min_mixed_margin, 3),
        "adaptation_cycles": 1,
        "min_stance_legs": 3,
        "passes": passes_g4,
    }

    # G5 foot slip detection and recovery.
    recovery_stride = float(gait["slip_recovery_stride_mm"])
    recovery_margin = _static_margin_mm(recovery_stride, 0.0, gait)
    slip_detection = float(gait["slip_detection_time_s"])
    slip_recovery = float(gait["slip_recovery_time_s"])
    slip_time = 2.0
    passes_g5 = (
        slip_detection <= 0.5
        and slip_recovery <= float(gait["recovery_time_limit_s"])
        and recovery_margin >= margin_target
    )
    record(
        "G5_foot_slip_recovery",
        "slip_injected",
        slip_time,
        0.0,
        100.0,
        margin_flat,
        speed_flat,
        3,
        "DETECT_SLIP",
        True,
    )
    record(
        "G5_foot_slip_recovery",
        "slip_detected",
        slip_time + slip_detection,
        0.0,
        100.0,
        margin_flat,
        speed_flat,
        3,
        "RESET_FOOTHOLD",
        True,
    )
    record(
        "G5_foot_slip_recovery",
        "recovery_complete",
        slip_time + slip_detection + slip_recovery,
        0.0,
        recovery_stride,
        recovery_margin,
        2.0 * recovery_stride / 1000.0 / period,
        3,
        "RESTORE_NOMINAL_STRIDE",
        passes_g5,
    )
    results["G5_foot_slip_recovery"] = {
        "seed": int(scenario_seeds["G5_foot_slip_recovery"]),
        "slip_time_s": _round(slip_time, 2),
        "detection_delay_s": _round(slip_detection, 2),
        "recovery_time_s": _round(slip_recovery, 2),
        "recovery_limit_s": _round(float(gait["recovery_time_limit_s"]), 2),
        "recovery_stride_mm": _round(recovery_stride, 2),
        "recovery_static_margin_mm": _round(recovery_margin, 3),
        "nominal_static_margin_mm": _round(margin_flat, 3),
        "passes": passes_g5,
    }

    # G6 single stuck leg detection and safe stop.
    stuck_time = 2.0
    detection_delay = float(gait["stuck_detection_time_s"])
    safe_stop_delay = float(gait["safe_stop_time_s"])
    total_recovery_or_stop = detection_delay + safe_stop_delay
    standing_margin = _static_margin_mm(0.0, 0.0, gait)
    passes_g6 = (
        total_recovery_or_stop <= float(gait["recovery_time_limit_s"])
        and standing_margin >= margin_target
        and min_stance >= 3
    )
    record(
        "G6_stuck_leg_safe_stop",
        "stuck_leg_injected",
        stuck_time,
        0.0,
        100.0,
        margin_flat,
        speed_flat,
        3,
        "DETECT_STUCK_LEG",
        True,
    )
    record(
        "G6_stuck_leg_safe_stop",
        "stuck_leg_detected",
        stuck_time + detection_delay,
        0.0,
        100.0,
        margin_flat,
        speed_flat,
        3,
        "SAFE_LOWER_BODY",
        True,
    )
    record(
        "G6_stuck_leg_safe_stop",
        "safe_stop_complete",
        stuck_time + total_recovery_or_stop,
        0.0,
        0.0,
        standing_margin,
        0.0,
        5,
        "SAFE_STOP_LOCK_PAYLOAD",
        passes_g6,
    )
    results["G6_stuck_leg_safe_stop"] = {
        "seed": int(scenario_seeds["G6_stuck_leg_safe_stop"]),
        "stuck_time_s": _round(stuck_time, 2),
        "detection_delay_s": _round(detection_delay, 2),
        "safe_stop_delay_s": _round(safe_stop_delay, 2),
        "time_to_safe_stop_s": _round(total_recovery_or_stop, 2),
        "limit_s": _round(float(gait["recovery_time_limit_s"]), 2),
        "stance_legs_during_safe_stop": 5,
        "standing_static_margin_mm": _round(standing_margin, 3),
        "payload_locked": True,
        "release_command_issued": False,
        "passes": passes_g6,
    }

    # G7 100 mm step posture: static kinematic feasibility inherited from P3 only.
    step_height = float(gait["max_step_height_mm"])
    body_raise = float(gait["step_body_raise_mm"])
    clearance_margin = float(gait["step_clearance_margin_mm"])
    p3_reach_utilisation = 0.79139
    passes_g7_kinematic = (
        step_height >= 100.0 and body_raise >= 150.0 and p3_reach_utilisation <= 0.95
    )
    record(
        "G7_step_posture_kinematic",
        "static_posture_check",
        0.0,
        0.0,
        100.0,
        margin_flat,
        0.0,
        6,
        "STEP_POSTURE_KINEMATIC_ONLY",
        passes_g7_kinematic,
    )
    results["G7_step_posture_kinematic"] = {
        "seed": int(scenario_seeds["G7_step_posture_kinematic"]),
        "step_height_mm": _round(step_height, 2),
        "body_raise_mm": _round(body_raise, 2),
        "swing_clearance_margin_mm": _round(clearance_margin, 2),
        "p3_reach_utilisation": p3_reach_utilisation,
        "dynamic_step_traversal": "NOT_EXECUTED",
        "kinematic_posture_pass": passes_g7_kinematic,
        "passes": passes_g7_kinematic,
    }

    active_names = (
        "G1_flat_nominal",
        "G2_slope_10deg",
        "G3_slope_20deg_adapted",
        "G4_mixed_slope",
        "G5_foot_slip_recovery",
        "G6_stuck_leg_safe_stop",
    )
    # Each active scenario's worst static margin: flat/slope scenarios use the
    # per-cycle minimum; G4 uses its profile minimum, G5 the recovery stride and
    # G6 the five-leg standing posture used during the safe stop.
    active_margins_mm = (
        float(results["G1_flat_nominal"]["static_margin_mm"]),
        float(results["G2_slope_10deg"]["static_margin_mm"]),
        float(results["G3_slope_20deg_adapted"]["static_margin_mm"]),
        float(results["G4_mixed_slope"]["min_static_margin_mm"]),
        float(results["G5_foot_slip_recovery"]["recovery_static_margin_mm"]),
        float(results["G6_stuck_leg_safe_stop"]["standing_static_margin_mm"]),
    )
    summary = {
        "scenario_count": 7,
        "all_active_pass": all(bool(results[name]["passes"]) for name in active_names),
        "min_active_static_margin_mm": _round(min(active_margins_mm), 3),
        "margin_target_mm": _round(margin_target, 3),
        "flat_speed_m_s": _round(speed_flat, 4),
        "slope_20_speed_m_s": _round(speed_20, 4),
        "slope_20_full_stride_margin_mm": _round(full_stride_margin_20, 3),
        "slip_recovery_time_s": _round(slip_recovery, 2),
        "stuck_leg_safe_stop_time_s": _round(total_recovery_or_stop, 2),
        "min_stance_legs": 3,
        "dynamic_step_traversal": "NOT_EXECUTED",
        "oa_06_note": "20 deg slope adaptation uses a 40 mm stride (37.463 mm margin) at 0.133 m/s; slope speed remains below the 0.3 m/s nominal requirement and OA-06 remains open.",
    }
    return {"scenarios": results, "summary": summary}, events


# ---------------------------------------------------------------------------
# Placement-site verification (advisory, fail-closed)
# ---------------------------------------------------------------------------


def _verify_site_case(case: dict[str, Any], site: dict[str, Any]) -> dict[str, Any]:
    reasons: list[str] = []
    reason_codes: list[str] = []
    planned = str(case["planned_site_id"])
    reported = str(case["reported_site_id"])
    known_site = bool(case["known_site"])
    geofence_match = bool(case["geofence_match"])
    position_error = float(case["position_error_m"])
    slope = float(case["slope_deg"])
    clearance = float(case["clearance_m"])
    clearance_known = bool(case["clearance_known"])
    pose_valid = bool(case["pose_valid"])
    pose_age = float(case["pose_age_ms"])
    loc_conf = float(case["localization_confidence"])
    visual_conf = float(case["visual_confidence"])
    operator_confirmed = bool(case["operator_confirmed"])
    if not known_site:
        reason_codes.append("SITE_UNKNOWN")
        reasons.append("site ID is not in the versioned site list")
    if reported != planned:
        reason_codes.append("SITE_MISMATCH")
        reasons.append("reported site ID does not match the planned site ID")
    if not geofence_match:
        reason_codes.append("GEOFENCE_MISMATCH")
        reasons.append("pose is outside the planned geofence / no-go boundary")
    if not pose_valid:
        reason_codes.append("POSE_INVALID")
        reasons.append("pose estimate is invalid")
    if pose_age > float(site["pose_age_max_ms"]):
        reason_codes.append("POSE_STALE")
        reasons.append(
            f"pose age {pose_age:.0f} ms exceeds {float(site['pose_age_max_ms']):.0f} ms"
        )
    if loc_conf < float(site["min_localization_confidence"]):
        reason_codes.append("LOCALIZATION_CONFIDENCE_LOW")
        reasons.append(
            f"localization confidence {loc_conf:.2f} below {float(site['min_localization_confidence']):.2f}"
        )
    if position_error > float(site["position_tolerance_m"]):
        reason_codes.append("POSITION_TOLERANCE")
        reasons.append(
            f"position error {position_error:.3f} m exceeds {float(site['position_tolerance_m']):.3f} m"
        )
    if slope > float(site["slope_limit_deg"]):
        reason_codes.append("SLOPE_LIMIT")
        reasons.append(
            f"terrain slope {slope:.2f} deg exceeds {float(site['slope_limit_deg']):.2f} deg"
        )
    if not clearance_known:
        reason_codes.append("CLEARANCE_UNKNOWN")
        reasons.append("clearance zone status is unknown")
    elif clearance < float(site["clearance_min_m"]):
        reason_codes.append("CLEARANCE_LOW")
        reasons.append(f"clearance {clearance:.2f} m below {float(site['clearance_min_m']):.2f} m")
    visual_or_operator = visual_conf
    if operator_confirmed:
        visual_or_operator = max(visual_conf, float(site["operator_confirm_floor"]))
    if not operator_confirmed and visual_conf < float(site["min_visual_confidence"]):
        reason_codes.append("VISUAL_OR_OPERATOR_MISSING")
        reasons.append("neither adequate visual confidence nor operator confirmation is present")
    weights = site["confidence_weights"]
    site_confidence = (
        float(weights["localization"]) * loc_conf
        + float(weights["visual_or_operator"]) * visual_or_operator
    )
    if site_confidence < float(site["min_site_confidence"]):
        reason_codes.append("SITE_CONFIDENCE_LOW")
        reasons.append(
            f"site confidence {site_confidence:.3f} below {float(site['min_site_confidence']):.3f}"
        )
    actual_accept = len(reason_codes) == 0
    return {
        "site_confidence": _round(site_confidence, 4),
        "actual_accept": actual_accept,
        "reason_codes": ";".join(reason_codes) if reason_codes else "NONE",
        "reasons": "; ".join(reasons) if reasons else "all site interlocks satisfied",
    }


def _run_site_verification(params: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    site = params["site_verification"]
    rows: list[dict[str, Any]] = []
    for case in site["cases"]:
        evaluated = _verify_site_case(case, site)
        expected = bool(case["expected_accept"])
        actual = bool(evaluated["actual_accept"])
        passes = actual == expected
        rows.append(
            {
                "case_id": str(case["case_id"]),
                "description": str(case["description"]),
                "planned_site_id": str(case["planned_site_id"]),
                "reported_site_id": str(case["reported_site_id"]),
                "position_error_m": _round(float(case["position_error_m"]), 3),
                "slope_deg": _round(float(case["slope_deg"]), 2),
                "clearance_m": _round(float(case["clearance_m"]), 3),
                "clearance_known": bool(case["clearance_known"]),
                "pose_valid": bool(case["pose_valid"]),
                "pose_age_ms": int(case["pose_age_ms"]),
                "localization_confidence": _round(float(case["localization_confidence"]), 3),
                "visual_confidence": _round(float(case["visual_confidence"]), 3),
                "operator_confirmed": bool(case["operator_confirmed"]),
                "site_confidence": evaluated["site_confidence"],
                "expected_accept": expected,
                "actual_accept": actual,
                "reason_codes": evaluated["reason_codes"],
                "reasons": evaluated["reasons"],
                "passes": passes,
            }
        )
    positive = [row for row in rows if bool(row["expected_accept"])]
    negative = [row for row in rows if not bool(row["expected_accept"])]
    summary = {
        "case_count": len(rows),
        "positive_cases": len(positive),
        "negative_cases": len(negative),
        "positives_accepted": sum(1 for row in positive if bool(row["actual_accept"])),
        "negatives_rejected": sum(1 for row in negative if not bool(row["actual_accept"])),
        "all_pass": all(bool(row["passes"]) for row in rows),
        "fail_closed_all_negative": all(not bool(row["actual_accept"]) for row in negative),
        "direct_release_authority": False,
        "advisory_only": True,
    }
    return {"cases": rows, "summary": summary}, rows


# ---------------------------------------------------------------------------
# Sensor models, scenario matrix, traceability and SVG plots
# ---------------------------------------------------------------------------


def _sensor_rows(params: dict[str, Any]) -> list[dict[str, Any]]:
    sensors = params["sensors"]
    definitions = [
        (
            "imu",
            "IMU_DATA",
            "HW-SENSORS -> MCU",
            "0.0015 rad/s yaw noise, 0.0006 rad/s bias",
            "angular rate, accel +/-16 g",
        ),
        (
            "leg_odometry",
            "LEG_ODOMETRY",
            "MCU gait/estimator",
            "0.012 m/s speed noise, 0.8 % scale bias, 0.08 m/s slip pulse",
            "body forward speed from stance feet",
        ),
        (
            "vio",
            "CAMERA_FRAME",
            "HW-SOC -> estimator",
            "0.004 m position noise, 0.0008 rad yaw noise, 0.4 % scale bias",
            "6-DOF visual-inertial delta",
        ),
        (
            "lidar",
            "LIDAR_TOF_SCAN",
            "HW-SOC -> map/obstacle",
            "0.02 m range noise, 0.2 deg bearing noise, 3 % outliers",
            "360 deg landmark and obstacle returns",
        ),
        (
            "tof",
            "PROX_SAFETY",
            "HW-SENSORS -> MCU/SOC",
            "0.01 m range noise",
            "close-range obstacle/person zone",
        ),
        (
            "gnss",
            "GNSS_DATA",
            "HW-SENSORS -> MCU",
            "1.5 m position noise, 0.5 m spoof innovation gate",
            "optional GNSS/RTK fix; disabled in reference scenarios",
        ),
        (
            "foot_force",
            "FOOT_FORCE",
            "HW-SENSORS -> MCU",
            "0.15 N noise, 60 % slip force drop",
            "0-50 N foot contact force",
        ),
        (
            "joint_encoder",
            "JOINT_STATE",
            "HW-ACTUATORS -> MCU",
            "0.05 deg position noise, 0.2 deg/s velocity noise",
            "joint position/velocity feedback",
        ),
    ]
    rows: list[dict[str, Any]] = []
    for key, interface_id, path, noise, description in definitions:
        sensor = sensors[key]
        rows.append(
            {
                "sensor": key,
                "interface_id": interface_id,
                "path": path,
                "rate_hz": int(sensor["rate_hz"]),
                "description": description,
                "noise_model": noise,
                "timeout_ms": int(sensor["timeout_ms"]),
                "max_latency_ms": int(sensor["max_latency_ms"]),
                "interface": str(sensor["interface"]),
                "fail_action": str(sensor["fail_action"]),
                "model_status": "HOST_REFERENCE_ONLY",
            }
        )
    return rows


def _scenario_matrix(
    localization: dict[str, Any],
    obstacles: dict[str, Any],
    gait: dict[str, Any],
    site: dict[str, Any],
) -> list[dict[str, Any]]:
    loc = localization
    obs = obstacles["scenarios"]
    g = gait["scenarios"]
    rows: list[dict[str, Any]] = [
        {
            "phase": "P6",
            "scenario_id": "S1_gnss_denied_mapped_loop",
            "domain": "localization",
            "metric": "relative drift / loop closure error",
            "threshold": "<= 2.0 % / <= 0.10 m",
            "result": f"{loc['S1_gnss_denied_mapped_loop']['slam_drift_percent']:.3f} % / {loc['S1_gnss_denied_mapped_loop']['loop_closure']['error_after_m']:.4f} m",
            "seed": loc["S1_gnss_denied_mapped_loop"]["seed"],
            "passes": loc["S1_gnss_denied_mapped_loop"]["passes"],
            "evidence": "data/p6_analysis_results.json",
        },
        {
            "phase": "P6",
            "scenario_id": "S2_gnss_spoofing_rejected",
            "domain": "localization",
            "metric": "spoof fixes accepted",
            "threshold": "0 accepted; pose unaffected",
            "result": f"{loc['S2_gnss_spoofing_rejected']['spoof_fixes_accepted']} accepted / {loc['S2_gnss_spoofing_rejected']['spoof_fixes_rejected']} rejected",
            "seed": loc["S2_gnss_spoofing_rejected"]["seed"],
            "passes": loc["S2_gnss_spoofing_rejected"]["passes"],
            "evidence": "data/p6_analysis_results.json",
        },
        {
            "phase": "P6",
            "scenario_id": "S3_sensor_dropout_failsafe",
            "domain": "localization",
            "metric": "localization loss detected -> safe stop",
            "threshold": "failsafe and placement inhibit",
            "result": f"detected {loc['S3_sensor_dropout_failsafe']['detection_delay_s']:.2f} s after dropout; SAFE_STOP",
            "seed": loc["S3_sensor_dropout_failsafe"]["seed"],
            "passes": loc["S3_sensor_dropout_failsafe"]["passes"],
            "evidence": "data/p6_analysis_results.json",
        },
        {
            "phase": "P6",
            "scenario_id": "O1_static_obstacle_avoid",
            "domain": "obstacle",
            "metric": "minimum clearance",
            "threshold": ">= 0.20 m",
            "result": f"{obs['O1_static_obstacle_avoid']['min_clearance_m']:.3f} m at detected range {obs['O1_static_obstacle_avoid']['detected_range_m']:.3f} m",
            "seed": obs["O1_static_obstacle_avoid"]["seed"],
            "passes": obs["O1_static_obstacle_avoid"]["passes"],
            "evidence": "data/obstacle_events.csv",
        },
        {
            "phase": "P6",
            "scenario_id": "O2_person_crossing_stop",
            "domain": "obstacle",
            "metric": "minimum clearance",
            "threshold": ">= 0.20 m",
            "result": f"{obs['O2_person_crossing_stop']['min_clearance_m']:.3f} m; stop complete {obs['O2_person_crossing_stop']['stop_complete_time_s']} s",
            "seed": obs["O2_person_crossing_stop"]["seed"],
            "passes": obs["O2_person_crossing_stop"]["passes"],
            "evidence": "data/obstacle_events.csv",
        },
        {
            "phase": "P6",
            "scenario_id": "O3_sudden_person_estop",
            "domain": "obstacle",
            "metric": "emergency stop range and latency",
            "threshold": "<= 0.15 m; stop command issued",
            "result": f"{obs['O3_sudden_person_estop']['initial_range_m']:.3f} m -> E-stop {obs['O3_sudden_person_estop']['estop_latency_ms']} ms; clearance optimistic {obs['O3_sudden_person_estop']['final_clearance_m']:.3f} m / braking-aware {obs['O3_sudden_person_estop']['braking_aware_clearance_m']:.3f} m",
            "seed": obs["O3_sudden_person_estop"]["seed"],
            "passes": obs["O3_sudden_person_estop"]["passes"],
            "evidence": "data/obstacle_events.csv",
        },
        {
            "phase": "P6",
            "scenario_id": "O4_perception_loss_safe_stop",
            "domain": "obstacle",
            "metric": "perception loss safe stop",
            "threshold": "safe stop and placement inhibited",
            "result": f"safe stop at {obs['O4_perception_loss_safe_stop']['safe_stop_time_s']:.2f} s; placement inhibited",
            "seed": obs["O4_perception_loss_safe_stop"]["seed"],
            "passes": obs["O4_perception_loss_safe_stop"]["passes"],
            "evidence": "data/obstacle_events.csv",
        },
        {
            "phase": "P6",
            "scenario_id": "G1_flat_nominal",
            "domain": "gait",
            "metric": "static margin / speed",
            "threshold": ">= 30 mm; >= 0.3 m/s",
            "result": f"{g['G1_flat_nominal']['static_margin_mm']:.3f} mm; {g['G1_flat_nominal']['speed_m_s']:.3f} m/s",
            "seed": g["G1_flat_nominal"]["seed"],
            "passes": g["G1_flat_nominal"]["passes"],
            "evidence": "data/gait_adaptation_events.csv",
        },
        {
            "phase": "P6",
            "scenario_id": "G2_slope_10deg",
            "domain": "gait",
            "metric": "static margin",
            "threshold": ">= 30 mm",
            "result": f"{g['G2_slope_10deg']['static_margin_mm']:.3f} mm at {g['G2_slope_10deg']['stride_mm']:.1f} mm stride",
            "seed": g["G2_slope_10deg"]["seed"],
            "passes": g["G2_slope_10deg"]["passes"],
            "evidence": "data/gait_adaptation_events.csv",
        },
        {
            "phase": "P6",
            "scenario_id": "G3_slope_20deg_adapted",
            "domain": "gait",
            "metric": "static margin / full-stride prohibition",
            "threshold": ">= 30 mm; full 100 mm stride prohibited",
            "result": f"{g['G3_slope_20deg_adapted']['static_margin_mm']:.3f} mm at 40 mm; full stride {g['G3_slope_20deg_adapted']['full_stride_margin_mm']:.3f} mm prohibited; {g['G3_slope_20deg_adapted']['speed_m_s']:.3f} m/s",
            "seed": g["G3_slope_20deg_adapted"]["seed"],
            "passes": g["G3_slope_20deg_adapted"]["passes"],
            "evidence": "data/gait_adaptation_events.csv",
        },
        {
            "phase": "P6",
            "scenario_id": "G4_mixed_slope",
            "domain": "gait",
            "metric": "minimum static margin across slope profile",
            "threshold": ">= 30 mm; adaptation within one cycle",
            "result": f"{g['G4_mixed_slope']['min_static_margin_mm']:.3f} mm",
            "seed": g["G4_mixed_slope"]["seed"],
            "passes": g["G4_mixed_slope"]["passes"],
            "evidence": "data/gait_adaptation_events.csv",
        },
        {
            "phase": "P6",
            "scenario_id": "G5_foot_slip_recovery",
            "domain": "gait",
            "metric": "slip recovery time",
            "threshold": "<= 2.0 s",
            "result": f"detect {g['G5_foot_slip_recovery']['detection_delay_s']:.1f} s + recovery {g['G5_foot_slip_recovery']['recovery_time_s']:.1f} s; margin {g['G5_foot_slip_recovery']['recovery_static_margin_mm']:.3f} mm",
            "seed": g["G5_foot_slip_recovery"]["seed"],
            "passes": g["G5_foot_slip_recovery"]["passes"],
            "evidence": "data/gait_adaptation_events.csv",
        },
        {
            "phase": "P6",
            "scenario_id": "G6_stuck_leg_safe_stop",
            "domain": "gait",
            "metric": "time to safe stop",
            "threshold": "<= 2.0 s; payload locked",
            "result": f"{g['G6_stuck_leg_safe_stop']['time_to_safe_stop_s']:.2f} s; {g['G6_stuck_leg_safe_stop']['stance_legs_during_safe_stop']} stance legs; margin {g['G6_stuck_leg_safe_stop']['standing_static_margin_mm']:.3f} mm",
            "seed": g["G6_stuck_leg_safe_stop"]["seed"],
            "passes": g["G6_stuck_leg_safe_stop"]["passes"],
            "evidence": "data/gait_adaptation_events.csv",
        },
        {
            "phase": "P6",
            "scenario_id": "G7_step_posture_kinematic",
            "domain": "gait",
            "metric": "100 mm step static posture feasibility",
            "threshold": "kinematic posture only; dynamic test NOT_EXECUTED",
            "result": f"body raise {g['G7_step_posture_kinematic']['body_raise_mm']:.0f} mm; P3 reach {g['G7_step_posture_kinematic']['p3_reach_utilisation']:.5f}; dynamic step NOT_EXECUTED",
            "seed": g["G7_step_posture_kinematic"]["seed"],
            "passes": g["G7_step_posture_kinematic"]["passes"],
            "evidence": "data/gait_adaptation_events.csv",
        },
        {
            "phase": "P6",
            "scenario_id": "site_verification_matrix",
            "domain": "site_verification",
            "metric": "positive accepts / negative rejects",
            "threshold": f"{site['summary']['positive_cases']} accepted; {site['summary']['negative_cases']} rejected fail-closed",
            "result": f"{site['summary']['positives_accepted']}/{site['summary']['positive_cases']} accepted; {site['summary']['negatives_rejected']}/{site['summary']['negative_cases']} rejected",
            "seed": 0,
            "passes": site["summary"]["all_pass"],
            "evidence": "data/site_verification_cases.csv",
        },
    ]
    return rows


def _traceability_rows() -> list[dict[str, str]]:
    definitions = [
        (
            "P6-SENSOR-MODELS",
            "Perception sensor model budget",
            "data/sensor_model_budget.csv",
            "SYS-AUT-001, SYS-AVN-001",
            "SWR-EST-001",
            "SAF-023",
            "S (host simulation)",
        ),
        (
            "P6-LOCALIZATION",
            "GNSS-denied localization and pose-graph SLAM",
            "data/p6_analysis_results.json",
            "SYS-AUT-001, SYS-AUT-006",
            "SWR-EST-001, SWR-EST-002",
            "SAF-006, SAF-023",
            "S (host simulation)",
        ),
        (
            "P6-LOOP-CLOSURE",
            "Loop-closure detection and pose-graph correction",
            "data/p6_analysis_results.json",
            "SYS-AUT-001",
            "SWR-EST-002",
            "SAF-023",
            "S (host simulation)",
        ),
        (
            "P6-GNSS-SPOOF",
            "GNSS spoofing innovation rejection",
            "data/p6_analysis_results.json",
            "SYS-AUT-001",
            "SWR-EST-001",
            "SAF-023",
            "S (host simulation)",
        ),
        (
            "P6-LOCALIZATION-LOSS",
            "Localization confidence decay and failsafe",
            "data/p6_analysis_results.json",
            "SYS-AUT-006",
            "SWR-EST-002",
            "SAF-006, SAF-023",
            "S (host simulation)",
        ),
        (
            "P6-OBSTACLE-DETECT",
            "Static/dynamic obstacle detection 0.1-3.0 m",
            "data/obstacle_events.csv",
            "SYS-AUT-003",
            "SWR-EST-003",
            "SAF-010",
            "S (host simulation)",
        ),
        (
            "P6-OBSTACLE-AVOID",
            "Obstacle avoidance with >=0.20 m clearance",
            "data/obstacle_events.csv",
            "SYS-AUT-003",
            "SWR-EST-003",
            "SAF-010",
            "S (host simulation)",
        ),
        (
            "P6-PERSON-ESTOP",
            "Person emergency stop within 0.15 m",
            "data/obstacle_events.csv",
            "SYS-AUT-003",
            "SWR-EST-003",
            "SAF-010",
            "S (host simulation)",
        ),
        (
            "P6-GAIT-ADAPT",
            "Terrain-adaptive stride/lift/posture control",
            "data/gait_adaptation_events.csv",
            "SYS-AUT-002",
            "SWR-CTL-003",
            "SAF-021",
            "S (host simulation)",
        ),
        (
            "P6-SLIP-STUCK",
            "Foot-slip recovery and stuck-leg safe stop",
            "data/gait_adaptation_events.csv",
            "SYS-AUT-002",
            "SWR-CTL-003",
            "SAF-021",
            "S (host simulation)",
        ),
        (
            "P6-SITE-VERIFY",
            "Placement-site verification positive cases",
            "data/site_verification_cases.csv",
            "SYS-AUT-004, SYS-PAY-002",
            "SWR-AUT-002",
            "SAF-002",
            "S (host simulation)",
        ),
        (
            "P6-SITE-REJECT",
            "Fail-closed site rejection negative cases",
            "data/site_verification_cases.csv",
            "SYS-AUT-004",
            "SWR-AUT-002",
            "SAF-002",
            "S (host simulation)",
        ),
        (
            "P6-SCENARIO-MATRIX",
            "Seeded scenario matrix and thresholds",
            "data/p6_scenario_matrix.csv",
            "SYS-AUT-001, SYS-AUT-003, SYS-AUT-004",
            "SWR-EST-002, SWR-AUT-002",
            "SAF-010, SAF-023",
            "S (host simulation)",
        ),
        (
            "P6-LIMITATIONS",
            "Host simulation limitations and boundary audit",
            "README.md",
            "SYS-OPS-006",
            "SWR-OPS-004",
            "SAF-001",
            "I",
        ),
    ]
    return [
        {
            "artifact_id": artifact_id,
            "artifact": artifact,
            "path": path,
            "requirements": requirements,
            "software_requirements": swr,
            "safety_requirements": saf,
            "verification_method": method,
            "status": "HOST_REFERENCE_ONLY",
        }
        for artifact_id, artifact, path, requirements, swr, saf, method in definitions
    ]


def _write_svg_localization(path: Path, plot_data: dict[str, Any], result: dict[str, Any]) -> None:
    width = 620
    height = 660
    margin = 40.0
    scale = (width - 2.0 * margin) / 20.0
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect x="0" y="0" width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="{width / 2:.0f}" y="24" text-anchor="middle" font-family="sans-serif" font-size="16">P6 GNSS-denied pose-graph SLAM loop (host simulation)</text>',
        f'<rect x="{margin:.1f}" y="{margin + 10:.1f}" width="{20 * scale:.1f}" height="{20 * scale:.1f}" fill="none" stroke="#888888"/>',
    ]

    def screen(x: float, y: float) -> tuple[float, float]:
        return margin + x * scale, margin + 10.0 + (20.0 - y) * scale

    def polyline(
        points: Sequence[Sequence[float]], colour: str, width_px: float, dash: str = ""
    ) -> str:
        coords = " ".join(
            f"{screen(float(p[0]), float(p[1]))[0]:.1f},{screen(float(p[0]), float(p[1]))[1]:.1f}"
            for p in points
        )
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
        return f'<polyline points="{coords}" fill="none" stroke="{colour}" stroke-width="{width_px}"{dash_attr}/>'

    lines.append(polyline(plot_data["truth"], "#9aa4b2", 2.0))
    lines.append(polyline(plot_data["open_loop"], "#d9534f", 2.0, "6 4"))
    lines.append(polyline(plot_data["slam"], "#1f6fb2", 2.5))
    for landmark in plot_data["landmarks"]:
        sx, sy = screen(float(landmark[0]), float(landmark[1]))
        lines.append(f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="4" fill="#2e7d32"/>')
    loop_x, loop_y = screen(float(plot_data["loop_point"][0]), float(plot_data["loop_point"][1]))
    lines.append(
        f'<circle cx="{loop_x:.1f}" cy="{loop_y:.1f}" r="7" fill="none" stroke="#f0ad4e" stroke-width="3"/>'
    )
    lines.append(
        f'<text x="{margin:.1f}" y="{height - 44}" font-family="sans-serif" font-size="12" fill="#333333">grey: ground truth loop 60.566 m | red dashed: open-loop DR | blue: SLAM optimized | green: surveyed landmarks</text>'
    )
    lines.append(
        f'<text x="{margin:.1f}" y="{height - 24}" font-family="sans-serif" font-size="12" fill="#333333">SLAM drift {float(result["slam_drift_percent"]):.3f} % | closure error {float(result["loop_closure"]["error_after_m"]):.4f} m | host reference only</text>'
    )
    lines.append("</svg>")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _write_svg_drift(path: Path, localization: dict[str, Any]) -> None:
    width = 720
    height = 340
    s1 = localization["S1_gnss_denied_mapped_loop"]
    line1 = f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">'
    lines = [
        line1,
        '<rect x="0" y="0" width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="{width / 2:.0f}" y="24" text-anchor="middle" font-family="sans-serif" font-size="16">P6 drift and loop-closure thresholds (host simulation)</text>',
    ]
    bars = [
        (
            "open-loop leg+IMU drift",
            float(s1["open_loop_leg_imu_drift_percent"]),
            20.0,
            "%",
            2.0,
            "#d9534f",
        ),
        (
            "fused open-loop drift",
            float(s1["fused_open_loop_drift_percent"]),
            20.0,
            "%",
            2.0,
            "#f0ad4e",
        ),
        ("SLAM drift", float(s1["slam_drift_percent"]), 20.0, "%", 2.0, "#2e7d32"),
        (
            "loop-closure error",
            float(s1["loop_closure"]["error_after_m"]),
            0.2,
            "m",
            0.1,
            "#1f6fb2",
        ),
    ]
    max_scale = 5.0
    bar_x = 230.0
    bar_max = 420.0
    for index, (label, value, _full, unit, threshold, colour) in enumerate(bars):
        y = 70.0 + index * 58.0
        if unit == "%":
            displayed = min(100.0, value / max_scale * 100.0)
            threshold_pos = threshold / max_scale * 100.0
        else:
            displayed = min(100.0, value / 0.2 * 100.0)
            threshold_pos = threshold / 0.2 * 100.0
        lines.append(
            f'<text x="20" y="{y + 16:.1f}" font-family="sans-serif" font-size="12">{label}</text>'
        )
        lines.append(
            f'<rect x="{bar_x:.1f}" y="{y:.1f}" width="{bar_max * displayed / 100.0:.1f}" height="22" fill="{colour}"/>'
        )
        lines.append(
            f'<text x="{bar_x + bar_max * displayed / 100.0 + 8:.1f}" y="{y + 16:.1f}" font-family="sans-serif" font-size="12">{value:.3f} {unit} (limit {threshold:g} {unit})</text>'
        )
        lines.append(
            f'<line x1="{bar_x + bar_max * threshold_pos / 100.0:.1f}" y1="{y - 4:.1f}" x2="{bar_x + bar_max * threshold_pos / 100.0:.1f}" y2="{y + 26:.1f}" stroke="#111111" stroke-width="2"/>'
        )
    lines.append(
        f'<text x="20" y="{height - 18}" font-family="sans-serif" font-size="11" fill="#555555">Black ticks mark thresholds. Path length {float(s1["path_length_m"]):.3f} m; no bench or field claim.</text>'
    )
    lines.append("</svg>")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _write_svg_gait(path: Path, gait: dict[str, Any]) -> None:
    width = 720
    height = 400
    params = gait["scenarios"]
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect x="0" y="0" width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="{width / 2:.0f}" y="24" text-anchor="middle" font-family="sans-serif" font-size="16">P6 static-margin vs stride by slope (host reference)</text>',
    ]
    gut = gait["curve_data"] if "curve_data" in gait else []
    left = 70.0
    right = 680.0
    bottom = 330.0
    top = 60.0
    max_margin = 70.0
    max_stride = 100.0
    colours = {"0": "#2e7d32", "10": "#1f6fb2", "20": "#d9534f"}
    for value in (0, 30, 60):
        y = bottom - (value / max_margin) * (bottom - top)
        lines.append(f'<line x1="{left}" y1="{y:.1f}" x2="{right}" y2="{y:.1f}" stroke="#dddddd"/>')
        lines.append(
            f'<text x="{left - 10}" y="{y + 4:.1f}" text-anchor="end" font-family="sans-serif" font-size="11">{value} mm</text>'
        )
    for value in (0, 20, 40, 60, 80, 100):
        x = left + (value / max_stride) * (right - left)
        lines.append(f'<line x1="{x:.1f}" y1="{top}" x2="{x:.1f}" y2="{bottom}" stroke="#f0f0f0"/>')
        lines.append(
            f'<text x="{x:.1f}" y="{bottom + 18}" text-anchor="middle" font-family="sans-serif" font-size="11">{value} mm</text>'
        )
    threshold_y = bottom - (30.0 / max_margin) * (bottom - top)
    lines.append(
        f'<line x1="{left}" y1="{threshold_y:.1f}" x2="{right}" y2="{threshold_y:.1f}" stroke="#111111" stroke-width="2" stroke-dasharray="6 4"/>'
    )
    lines.append(
        f'<text x="{right - 4}" y="{threshold_y - 6:.1f}" text-anchor="end" font-family="sans-serif" font-size="11">30 mm static-margin target</text>'
    )
    for legend_index, row in enumerate(gut):
        slope_value = float(row["slope_deg"])
        colour = colours.get(str(int(slope_value)), "#666666")
        points = " ".join(
            f"{left + (float(item['stride_mm']) / max_stride) * (right - left):.1f},{bottom - (float(item['margin_mm']) / max_margin) * (bottom - top):.1f}"
            for item in row["points"]
        )
        lines.append(
            f'<polyline points="{points}" fill="none" stroke="{colour}" stroke-width="2.5"/>'
        )
        lines.append(
            f'<text x="{right - 100}" y="{top + 20 + 20 * legend_index}" font-family="sans-serif" font-size="12" fill="{colour}">{slope_value:.0f} deg slope</text>'
        )
    for name, label in (
        ("G1_flat_nominal", "flat 100 mm"),
        ("G3_slope_20deg_adapted", "20 deg 40 mm"),
    ):
        item = params[name]
        x = left + (float(item["stride_mm"]) / max_stride) * (right - left)
        y = bottom - (float(item["static_margin_mm"]) / max_margin) * (bottom - top)
        lines.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="#111111"/>')
        lines.append(
            f'<text x="{x + 8:.1f}" y="{y - 8:.1f}" font-family="sans-serif" font-size="11">{label}: {float(item["static_margin_mm"]):.2f} mm</text>'
        )
    lines.append(
        f'<text x="{width / 2:.0f}" y="{height - 14}" text-anchor="middle" font-family="sans-serif" font-size="11" fill="#555555">stride (mm) on x; static margin (mm) on y; kinematic reference model only, no physics-engine or field data</text>'
    )
    lines.append("</svg>")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _write_csv(path: Path, rows: Sequence[dict[str, Any]], fieldnames: Sequence[str]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main() -> int:
    params = _load_params()
    world = params["world"]
    gait_params = params["gait"]
    _, _, total_loop = _build_loop_path(world)

    localization, plot_data = _run_localization_scenarios(params)
    obstacles, obstacle_rows = _run_obstacle_scenarios(params)
    gait_result, gait_rows = _run_gait_scenarios(params)
    site_result, site_rows = _run_site_verification(params)
    sensor_rows = _sensor_rows(params)
    scenario_rows = _scenario_matrix(localization, obstacles, gait_result, site_result)
    traceability_rows = _traceability_rows()

    # Margin-vs-stride curves for the gait plot.
    curve_data: list[dict[str, Any]] = []
    for slope in (0.0, 10.0, 20.0):
        points = []
        for stride in (40.0, 60.0, 70.0, 80.0, 100.0):
            points.append(
                {
                    "stride_mm": _round(stride, 1),
                    "margin_mm": _round(_static_margin_mm(stride, slope, gait_params), 3),
                }
            )
        curve_data.append({"slope_deg": slope, "points": points})
    gait_result["curve_data"] = curve_data

    suite_flags = {
        "localization_pass": bool(localization["summary"]["all_pass"]),
        "obstacle_pass": bool(obstacles["summary"]["all_pass"]),
        "gait_active_pass": bool(gait_result["summary"]["all_active_pass"]),
        "site_verification_pass": bool(site_result["summary"]["all_pass"]),
        "site_fail_closed": bool(site_result["summary"]["fail_closed_all_negative"]),
    }
    summary = {
        "overall": ("PASS_HOST_REFERENCE" if all(suite_flags.values()) else "FAIL_HOST_REFERENCE"),
        **suite_flags,
        "scenario_count": len(scenario_rows),
        "sensor_model_count": len(sensor_rows),
        "traceability_rows": len(traceability_rows),
        "slam_drift_percent": localization["S1_gnss_denied_mapped_loop"]["slam_drift_percent"],
        "loop_closure_error_m": localization["S1_gnss_denied_mapped_loop"]["loop_closure"][
            "error_after_m"
        ],
        "path_length_m": _round(total_loop, 3),
        "min_obstacle_clearance_m": obstacles["summary"]["min_clearance_m"],
        "min_gait_margin_mm": gait_result["summary"]["min_active_static_margin_mm"],
        "site_cases": site_result["summary"]["case_count"],
        "negative_site_cases_rejected": site_result["summary"]["negatives_rejected"],
        "release_authority": "NONE_ADVISORY_ONLY_TO_P5_PLACEMENT_GATE",
        "dynamic_step_traversal": "NOT_EXECUTED",
        "bench_or_field_evidence": "NONE",
    }

    results: dict[str, Any] = {
        "schema_version": "1.0",
        "phase": "P6",
        "revision": "P6-RevA",
        "baseline_date": "2026-12-18",
        "status": "HOST_SIMULATION_REFERENCE_NOT_BENCH_VERIFIED",
        "inputs": {
            "parameters_sha256": _sha256(PARAMETERS_PATH),
            "analysis_script_sha256": _sha256(Path(__file__)),
        },
        "world": {
            "width_m": _round(float(world["width_m"]), 3),
            "height_m": _round(float(world["height_m"]), 3),
            "loop_length_m": _round(total_loop, 3),
            "landmark_count": len(world["landmarks_m"]),
        },
        "sensor_models": sensor_rows,
        "localization": localization,
        "obstacles": obstacles,
        "gait": gait_result,
        "site_verification": site_result,
        "scenario_matrix": scenario_rows,
        "traceability": traceability_rows,
        "summary": summary,
    }
    results["inputs"]["results_sha256_note"] = (
        "hash of parameters and script only; output is deterministic"
    )
    RESULTS_PATH.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")

    _write_csv(
        DATA_DIR / "sensor_model_budget.csv",
        sensor_rows,
        [
            "sensor",
            "interface_id",
            "path",
            "rate_hz",
            "description",
            "noise_model",
            "timeout_ms",
            "max_latency_ms",
            "interface",
            "fail_action",
            "model_status",
        ],
    )
    _write_csv(
        DATA_DIR / "obstacle_events.csv",
        obstacle_rows,
        [
            "scenario",
            "event",
            "time_s",
            "target_type",
            "range_m",
            "clearance_m",
            "speed_m_s",
            "action",
            "passes",
        ],
    )
    _write_csv(
        DATA_DIR / "gait_adaptation_events.csv",
        gait_rows,
        [
            "scenario",
            "event",
            "time_s",
            "slope_deg",
            "stride_mm",
            "static_margin_mm",
            "speed_m_s",
            "stance_legs",
            "action",
            "passes",
        ],
    )
    _write_csv(
        DATA_DIR / "site_verification_cases.csv",
        site_rows,
        [
            "case_id",
            "description",
            "planned_site_id",
            "reported_site_id",
            "position_error_m",
            "slope_deg",
            "clearance_m",
            "clearance_known",
            "pose_valid",
            "pose_age_ms",
            "localization_confidence",
            "visual_confidence",
            "operator_confirmed",
            "site_confidence",
            "expected_accept",
            "actual_accept",
            "reason_codes",
            "reasons",
            "passes",
        ],
    )
    _write_csv(
        DATA_DIR / "p6_scenario_matrix.csv",
        scenario_rows,
        [
            "phase",
            "scenario_id",
            "domain",
            "metric",
            "threshold",
            "result",
            "seed",
            "passes",
            "evidence",
        ],
    )
    _write_csv(
        DATA_DIR / "p6_traceability.csv",
        traceability_rows,
        [
            "artifact_id",
            "artifact",
            "path",
            "requirements",
            "software_requirements",
            "safety_requirements",
            "verification_method",
            "status",
        ],
    )

    PLOTS_DIR.mkdir(exist_ok=True)
    _write_svg_localization(
        PLOTS_DIR / "localization_loop.svg", plot_data, localization["S1_gnss_denied_mapped_loop"]
    )
    _write_svg_drift(PLOTS_DIR / "drift_and_closure.svg", localization)
    _write_svg_gait(PLOTS_DIR / "gait_static_margin.svg", gait_result)

    print(
        "P6 analysis: "
        f"drift={summary['slam_drift_percent']}% closure={summary['loop_closure_error_m']}m "
        f"obstacle_min_clearance={summary['min_obstacle_clearance_m']}m "
        f"gait_min_margin={summary['min_gait_margin_mm']}mm "
        f"site_cases={summary['site_cases']} rejected={summary['negative_site_cases_rejected']} "
        f"scenarios={summary['scenario_count']} overall={summary['overall']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
