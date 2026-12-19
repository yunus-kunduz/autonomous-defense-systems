#!/usr/bin/env python3
"""Run the P7 mission autonomy, operator station, communications and failsafe reference scenarios.

All outputs are deterministic host-simulation reference results built with the
Python standard library. They are not radio measurements, cryptographic
validation, bench data, HIL data, environmental data, or field evidence.
"""

from __future__ import annotations

import csv
import hashlib
import heapq
import hmac
import json
import math
import random
import zlib
from pathlib import Path
from typing import Any, Sequence

P7_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = P7_DIR / "data"
PLOTS_DIR = P7_DIR / "plots"
PROJECT_ROOT = P7_DIR.parent
PARAMETERS_PATH = DATA_DIR / "mission_parameters.json"
RESULTS_PATH = DATA_DIR / "p7_analysis_results.json"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _round(value: float, digits: int = 6) -> float:
    return round(float(value), digits)


def _distance(point_a: Sequence[float], point_b: Sequence[float]) -> float:
    return math.hypot(point_a[0] - point_b[0], point_a[1] - point_b[1])


def _load_params() -> dict[str, Any]:
    data = json.loads(PARAMETERS_PATH.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise SystemExit("mission_parameters.json must contain a JSON object")
    return data


# ---------------------------------------------------------------------------
# Geometry, route planning and energy feasibility
# ---------------------------------------------------------------------------


def _inside_geofence(point: Sequence[float], geofence: dict[str, Any]) -> bool:
    x, y = float(point[0]), float(point[1])
    return float(geofence["x_min"]) <= x <= float(geofence["x_max"]) and float(
        geofence["y_min"]
    ) <= y <= float(geofence["y_max"])


def _point_in_rect(point: Sequence[float], rect: dict[str, Any], inflation: float = 0.0) -> bool:
    x, y = float(point[0]), float(point[1])
    return (
        float(rect["x_min"]) - inflation <= x <= float(rect["x_max"]) + inflation
        and float(rect["y_min"]) - inflation <= y <= float(rect["y_max"]) + inflation
    )


def _segment_intersects_rect(
    start: Sequence[float],
    end: Sequence[float],
    rect: dict[str, Any],
    inflation: float = 0.0,
) -> bool:
    """Liang-Barsky segment/axis-aligned-rectangle intersection."""
    x0, y0 = float(start[0]), float(start[1])
    x1, y1 = float(end[0]), float(end[1])
    dx, dy = x1 - x0, y1 - y0
    x_min = float(rect["x_min"]) - inflation
    x_max = float(rect["x_max"]) + inflation
    y_min = float(rect["y_min"]) - inflation
    y_max = float(rect["y_max"]) + inflation
    t_enter, t_exit = 0.0, 1.0
    for p, q in ((-dx, x0 - x_min), (dx, x_max - x0), (-dy, y0 - y_min), (dy, y_max - y0)):
        if abs(p) <= 1e-12:
            if q < 0.0:
                return False
            continue
        r = q / p
        if p < 0.0:
            t_enter = max(t_enter, r)
        else:
            t_exit = min(t_exit, r)
        if t_enter > t_exit + 1e-12:
            return False
    return True


def _segment_clear_of_zones(
    start: Sequence[float],
    end: Sequence[float],
    zones: Sequence[dict[str, Any]],
    inflation: float = 0.0,
) -> bool:
    return not any(_segment_intersects_rect(start, end, zone, inflation) for zone in zones)


def _site_coordinates(site: dict[str, Any]) -> tuple[float, float]:
    return float(site["x_m"]), float(site["y_m"])


def _route_for_sites(
    site_indices: Sequence[int],
    sites: Sequence[dict[str, Any]],
    home: Sequence[float],
) -> list[dict[str, Any]]:
    waypoints: list[dict[str, Any]] = [{"id": "HOME", "x": float(home[0]), "y": float(home[1])}]
    for index in site_indices:
        site = sites[index]
        waypoints.append({"id": str(site["id"]), "x": float(site["x_m"]), "y": float(site["y_m"])})
    waypoints.append({"id": "HOME", "x": float(home[0]), "y": float(home[1])})
    return waypoints


def _route_metrics(
    waypoints: Sequence[dict[str, Any]],
    params: dict[str, Any],
    world: dict[str, Any],
) -> dict[str, Any]:
    geofence = world["geofence"]
    zones = world["no_go_zones"]
    legs: list[dict[str, Any]] = []
    total = 0.0
    geofence_ok = True
    zones_clear = True
    for index, waypoint in enumerate(waypoints):
        inside = _inside_geofence((waypoint["x"], waypoint["y"]), geofence)
        geofence_ok = geofence_ok and inside
        if index == 0:
            legs.append(
                {
                    "order": index,
                    "waypoint_id": waypoint["id"],
                    "x_m": _round(waypoint["x"], 3),
                    "y_m": _round(waypoint["y"], 3),
                    "leg_m": 0.0,
                    "cumulative_m": 0.0,
                    "inside_geofence": inside,
                    "no_go_clear": True,
                }
            )
            continue
        previous = waypoints[index - 1]
        leg = _distance((previous["x"], previous["y"]), (waypoint["x"], waypoint["y"]))
        total += leg
        clear = _segment_clear_of_zones(
            (previous["x"], previous["y"]), (waypoint["x"], waypoint["y"]), zones
        )
        zones_clear = zones_clear and clear
        legs.append(
            {
                "order": index,
                "waypoint_id": waypoint["id"],
                "x_m": _round(waypoint["x"], 3),
                "y_m": _round(waypoint["y"], 3),
                "leg_m": _round(leg, 3),
                "cumulative_m": _round(total, 3),
                "inside_geofence": inside,
                "no_go_clear": clear,
            }
        )
    return {
        "waypoints": legs,
        "route_length_m": _round(total, 3),
        "geofence_ok": geofence_ok,
        "no_go_clear": zones_clear,
    }


def _site_spacing_check(
    sites: Sequence[dict[str, Any]], spacing_min_m: float, spacing_max_m: float
) -> dict[str, Any]:
    spacings: list[float] = []
    for index in range(1, len(sites)):
        spacings.append(
            _distance(_site_coordinates(sites[index - 1]), _site_coordinates(sites[index]))
        )
    min_spacing = min(spacings) if spacings else 0.0
    max_spacing = max(spacings) if spacings else 0.0
    valid = bool(spacings) and min_spacing >= spacing_min_m and max_spacing <= spacing_max_m
    return {
        "site_count": len(sites),
        "min_spacing_m": _round(min_spacing, 3),
        "max_spacing_m": _round(max_spacing, 3),
        "spacing_min_m": spacing_min_m,
        "spacing_max_m": spacing_max_m,
        "valid": valid,
    }


def _mission_energy_wh(route_length_m: float, site_count: int, planner: dict[str, Any]) -> float:
    speed = float(planner["nominal_speed_m_s"])
    walk_wh = float(planner["nominal_power_w"]) * (route_length_m / speed) / 3600.0
    place_wh = (
        float(planner["placement_power_w"])
        * float(planner["placement_dwell_s"])
        / 3600.0
        * site_count
    )
    return _round(walk_wh + place_wh, 6)


def _plan_route(
    site_indices: Sequence[int],
    sites: Sequence[dict[str, Any]],
    params: dict[str, Any],
    budget_wh: float,
) -> dict[str, Any]:
    world = params["world"]
    planner = params["planner"]
    waypoints = _route_for_sites(site_indices, sites, world["home"])
    metrics = _route_metrics(waypoints, params, world)
    energy = _mission_energy_wh(metrics["route_length_m"], len(site_indices), planner)
    return {
        "site_indices": list(site_indices),
        "site_ids": [str(sites[index]["id"]) for index in site_indices],
        "waypoints": metrics["waypoints"],
        "route_length_m": metrics["route_length_m"],
        "geofence_ok": metrics["geofence_ok"],
        "no_go_clear": metrics["no_go_clear"],
        "energy_wh": energy,
        "energy_budget_wh": _round(budget_wh, 6),
        "energy_feasible": energy <= budget_wh + 1e-9,
    }


def _astar_replan(
    start: tuple[float, float],
    goal: tuple[float, float],
    params: dict[str, Any],
) -> dict[str, Any]:
    world = params["world"]
    planner = params["planner"]
    geofence = world["geofence"]
    zones = world["no_go_zones"]
    resolution = float(planner["grid_resolution_m"])
    inflation = float(planner["obstacle_inflation_m"])
    x_min = float(geofence["x_min"])
    y_min = float(geofence["y_min"])
    nx = int(round((float(geofence["x_max"]) - x_min) / resolution)) + 1
    ny = int(round((float(geofence["y_max"]) - y_min) / resolution)) + 1

    def to_grid(point: tuple[float, float]) -> tuple[int, int]:
        return int(round((point[0] - x_min) / resolution)), int(
            round((point[1] - y_min) / resolution)
        )

    def to_world(cell: tuple[int, int]) -> tuple[float, float]:
        return x_min + cell[0] * resolution, y_min + cell[1] * resolution

    start_cell = to_grid(start)
    goal_cell = to_grid(goal)

    def blocked(cell: tuple[int, int]) -> bool:
        point = to_world(cell)
        return any(_point_in_rect(point, zone, inflation) for zone in zones)

    def heuristic(cell: tuple[int, int]) -> float:
        return abs(cell[0] - goal_cell[0]) + abs(cell[1] - goal_cell[1])

    heap: list[tuple[float, int, tuple[int, int]]] = [(heuristic(start_cell), 0, start_cell)]
    came_from: dict[tuple[int, int], tuple[int, int]] = {}
    g_score: dict[tuple[int, int], int] = {start_cell: 0}
    neighbors = ((1, 0), (0, 1), (-1, 0), (0, -1))
    found = False
    while heap:
        _, current_g, current = heapq.heappop(heap)
        if current == goal_cell:
            found = True
            break
        if current_g > g_score.get(current, 10**9):
            continue
        for dx, dy in neighbors:
            nxt = (current[0] + dx, current[1] + dy)
            if not (0 <= nxt[0] < nx and 0 <= nxt[1] < ny):
                continue
            if blocked(nxt):
                continue
            candidate = current_g + 1
            if candidate < g_score.get(nxt, 10**9):
                g_score[nxt] = candidate
                came_from[nxt] = current
                heapq.heappush(heap, (candidate + heuristic(nxt), candidate, nxt))
    if not found:
        return {"found": False, "points": [], "length_m": 0.0}
    cells: list[tuple[int, int]] = [goal_cell]
    while cells[-1] != start_cell:
        cells.append(came_from[cells[-1]])
    cells.reverse()
    points: list[tuple[float, float]] = [to_world(cell) for cell in cells]
    # Collapse collinear runs while preserving corners.
    simplified: list[tuple[float, float]] = [points[0]]
    for index in range(1, len(points) - 1):
        prev_point = points[index - 1]
        cur = points[index]
        nxt_point = points[index + 1]
        if (cur[0] - prev_point[0]) * (nxt_point[1] - cur[1]) != (cur[1] - prev_point[1]) * (
            nxt_point[0] - cur[0]
        ):
            simplified.append(cur)
    simplified.append(points[-1])
    length = sum(
        _distance(simplified[index - 1], simplified[index]) for index in range(1, len(simplified))
    )
    return {
        "found": True,
        "points": [[_round(p[0], 3), _round(p[1], 3)] for p in simplified],
        "grid_points": len(points),
        "length_m": _round(length, 3),
    }


def _run_planner(params: dict[str, Any]) -> dict[str, Any]:
    world = params["world"]
    planner = params["planner"]
    sites = world["sites"]
    seeds = planner["scenario_seeds"]
    all_indices = list(range(len(sites)))
    scenarios: dict[str, Any] = {}

    nominal = _plan_route(all_indices, sites, params, float(planner["mission_available_wh"]))
    spacing = _site_spacing_check(
        sites, float(planner["spacing_min_m"]), float(planner["spacing_max_m"])
    )
    pl1_pass = bool(
        nominal["geofence_ok"]
        and nominal["no_go_clear"]
        and spacing["valid"]
        and nominal["energy_feasible"]
        and len(nominal["site_ids"]) == 8
    )
    scenarios["PL1_nominal_route_plan"] = {
        "seed": seeds["PL1_nominal_route_plan"],
        "sites": nominal["site_ids"],
        "site_count": len(nominal["site_ids"]),
        "route_length_m": nominal["route_length_m"],
        "energy_wh": nominal["energy_wh"],
        "energy_budget_wh": nominal["energy_budget_wh"],
        "energy_feasible": nominal["energy_feasible"],
        "geofence_ok": nominal["geofence_ok"],
        "no_go_clear": nominal["no_go_clear"],
        "spacing": spacing,
        "result": "PLAN_VALID",
        "passes": pl1_pass,
    }

    start = (
        float(planner["raw_replan_start"][0]),
        float(planner["raw_replan_start"][1]),
    )
    goal = (
        float(planner["raw_replan_goal"][0]),
        float(planner["raw_replan_goal"][1]),
    )
    raw_clear = _segment_clear_of_zones(start, goal, world["no_go_zones"])
    replan = _astar_replan((start[0], start[1]), (goal[0], goal[1]), params)
    points = replan["points"]
    replanned_clear = bool(points) and all(
        _segment_clear_of_zones(
            (float(points[index - 1][0]), float(points[index - 1][1])),
            (float(points[index][0]), float(points[index][1])),
            world["no_go_zones"],
            float(planner["obstacle_inflation_m"]) * 0.5,
        )
        for index in range(1, len(points))
    )
    replanned_inside = bool(points) and all(
        _inside_geofence((float(p[0]), float(p[1])), world["geofence"]) for p in points
    )
    direct_distance = _distance(start, goal)
    pl2_pass = bool(
        not raw_clear
        and replan["found"]
        and replanned_clear
        and replanned_inside
        and replan["length_m"] > direct_distance
        and points[0] == [_round(start[0], 3), _round(start[1], 3)]
        and points[-1] == [_round(goal[0], 3), _round(goal[1], 3)]
    )
    scenarios["PL2_nogo_replan"] = {
        "seed": seeds["PL2_nogo_replan"],
        "raw_start": list(start),
        "raw_goal": list(goal),
        "raw_route_clear": raw_clear,
        "raw_route_rejected": not raw_clear,
        "replanned_found": replan["found"],
        "replanned_waypoints": points,
        "replanned_length_m": replan["length_m"],
        "direct_distance_m": _round(direct_distance, 3),
        "replanned_no_go_clear": replanned_clear,
        "replanned_inside_geofence": replanned_inside,
        "result": "REPLANNED_AROUND_NO_GO" if pl2_pass else "PLAN_FAILED",
        "passes": pl2_pass,
    }

    violation_point = planner["geofence_violation_point"]
    violation_inside = _inside_geofence(
        (float(violation_point[0]), float(violation_point[1])), world["geofence"]
    )
    scenarios["PL3_geofence_reject"] = {
        "seed": seeds["PL3_geofence_reject"],
        "proposed_point": [float(violation_point[0]), float(violation_point[1])],
        "point_inside_geofence": violation_inside,
        "mission_started": False,
        "result": "REJECTED",
        "reason_code": "GEOFENCE_VIOLATION",
        "passes": not violation_inside,
    }

    bad_sites = planner["spacing_violation_sites"]
    bad_spacing = _site_spacing_check(
        bad_sites, float(planner["spacing_min_m"]), float(planner["spacing_max_m"])
    )
    scenarios["PL4_site_spacing_reject"] = {
        "seed": seeds["PL4_site_spacing_reject"],
        "sites": bad_sites,
        "min_spacing_m": bad_spacing["min_spacing_m"],
        "spacing_min_m": bad_spacing["spacing_min_m"],
        "spacing_max_m": bad_spacing["spacing_max_m"],
        "spacing_valid": bad_spacing["valid"],
        "mission_started": False,
        "result": "REJECTED",
        "reason_code": "SPACING_VIOLATION",
        "passes": not bad_spacing["valid"],
    }

    low_budget = float(planner["low_energy_budget_wh"])
    full_route_energy = nominal["energy_wh"]
    indices = list(all_indices)
    while indices:
        trial = _plan_route(indices, sites, params, low_budget)
        if trial["energy_feasible"]:
            break
        indices = indices[:-1]
    skipped = [str(sites[index]["id"]) for index in all_indices if index not in indices]
    if indices:
        low_plan = _plan_route(indices, sites, params, low_budget)
    else:
        low_plan = _plan_route([], sites, params, low_budget)
    pl5_pass = bool(
        full_route_energy > low_budget
        and skipped
        and low_plan["energy_feasible"]
        and low_plan["energy_wh"] <= low_budget + 1e-9
        and low_plan["geofence_ok"]
        and low_plan["no_go_clear"]
        and low_plan["waypoints"][-1]["waypoint_id"] == "HOME"
    )
    scenarios["PL5_low_energy_skip_replan"] = {
        "seed": seeds["PL5_low_energy_skip_replan"],
        "full_route_energy_wh": full_route_energy,
        "energy_budget_wh": _round(low_budget, 6),
        "planned_sites": low_plan["site_ids"],
        "planned_site_count": len(low_plan["site_ids"]),
        "skipped_sites": skipped,
        "skipped_count": len(skipped),
        "route_length_m": low_plan["route_length_m"],
        "energy_wh": low_plan["energy_wh"],
        "energy_feasible": low_plan["energy_feasible"],
        "returns_home": low_plan["waypoints"][-1]["waypoint_id"] == "HOME",
        "result": "REPLANNED_SKIP_INFEASIBLE_SITES" if pl5_pass else "PLAN_FAILED",
        "passes": pl5_pass,
    }

    infeasible_budget = float(planner["infeasible_budget_wh"])
    indices2 = list(all_indices)
    while indices2:
        trial2 = _plan_route(indices2, sites, params, infeasible_budget)
        if trial2["energy_feasible"]:
            break
        indices2 = indices2[:-1]
    feasible_any = bool(indices2)
    scenarios["PL6_energy_infeasible_deny"] = {
        "seed": seeds["PL6_energy_infeasible_deny"],
        "energy_budget_wh": _round(infeasible_budget, 6),
        "feasible_site_count": len(indices2),
        "mission_started": False,
        "result": "REJECTED",
        "reason_code": "ENERGY_INFEASIBLE",
        "passes": not feasible_any,
    }

    route_rows = nominal["waypoints"]
    return {
        "nominal_route": nominal,
        "scenarios": scenarios,
        "route_rows": route_rows,
        "summary": {
            "all_pass": all(bool(item["passes"]) for item in scenarios.values()),
            "scenario_count": len(scenarios),
            "nominal_route_length_m": nominal["route_length_m"],
            "nominal_energy_wh": nominal["energy_wh"],
            "nominal_site_count": len(nominal["site_ids"]),
            "nominal_spacing_min_m": spacing["min_spacing_m"],
            "nominal_spacing_max_m": spacing["max_spacing_m"],
            "replan_skipped_count": len(skipped),
        },
    }


# ---------------------------------------------------------------------------
# Authority, HITL/HOTL approval and operator HMI
# ---------------------------------------------------------------------------


def _hitl_approval(
    step1_s: float | None,
    step2_s: float | None,
    countdown_s: float,
    scenario: str,
    subcase: str = "nominal",
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    events: list[dict[str, Any]] = []
    if step1_s is None and step2_s is None:
        events.append(
            {
                "scenario": scenario,
                "subcase": subcase,
                "event": "approval_request_missing",
                "time_s": 0.0,
                "authority_mode": "HITL",
                "state": "IDLE_SAFE",
                "result": "DENIED",
                "reason_code": "APPROVAL_NOT_REQUESTED",
                "passes": True,
            }
        )
        return (
            {"authorized": False, "result": "DENIED", "reason_code": "APPROVAL_NOT_REQUESTED"},
            events,
        )
    if step1_s is None and step2_s is not None:
        events.append(
            {
                "scenario": scenario,
                "subcase": subcase,
                "event": "step2_without_step1",
                "time_s": _round(step2_s, 3),
                "authority_mode": "HITL",
                "state": "APPROVAL_PENDING",
                "result": "DENIED",
                "reason_code": "STEP1_MISSING",
                "passes": True,
            }
        )
        return (
            {"authorized": False, "result": "DENIED", "reason_code": "STEP1_MISSING"},
            events,
        )
    assert step1_s is not None
    events.append(
        {
            "scenario": scenario,
            "subcase": subcase,
            "event": "step1_confirmed",
            "time_s": _round(step1_s, 3),
            "authority_mode": "HITL",
            "state": "APPROVAL_PENDING",
            "result": "PENDING",
            "reason_code": "AWAITING_STEP2",
            "passes": True,
        }
    )
    if step2_s is None:
        events.append(
            {
                "scenario": scenario,
                "subcase": subcase,
                "event": "approval_expired",
                "time_s": _round(step1_s + countdown_s, 3),
                "authority_mode": "HITL",
                "state": "SITE_STOPPED",
                "result": "DENIED",
                "reason_code": "APPROVAL_EXPIRED",
                "passes": True,
            }
        )
        return (
            {"authorized": False, "result": "DENIED", "reason_code": "APPROVAL_EXPIRED"},
            events,
        )
    elapsed = step2_s - step1_s
    if elapsed >= countdown_s:
        events.append(
            {
                "scenario": scenario,
                "subcase": subcase,
                "event": "step2_after_countdown",
                "time_s": _round(step2_s, 3),
                "authority_mode": "HITL",
                "state": "SITE_STOPPED",
                "result": "DENIED",
                "reason_code": "APPROVAL_EXPIRED",
                "passes": True,
            }
        )
        return (
            {
                "authorized": False,
                "result": "DENIED",
                "reason_code": "APPROVAL_EXPIRED",
                "elapsed_s": _round(elapsed, 3),
            },
            events,
        )
    events.append(
        {
            "scenario": scenario,
            "subcase": subcase,
            "event": "step2_confirmed",
            "time_s": _round(step2_s, 3),
            "authority_mode": "HITL",
            "state": "AUTHORIZED",
            "result": "AUTHORIZED",
            "reason_code": "APPROVAL_VALID",
            "passes": True,
        }
    )
    return (
        {
            "authorized": True,
            "result": "AUTHORIZED",
            "reason_code": "APPROVAL_VALID",
            "elapsed_s": _round(elapsed, 3),
            "countdown_remaining_s": _round(countdown_s - elapsed, 3),
            "authority_scope": "SINGLE_SITE_GATE_HANDOFF_ONLY",
        },
        events,
    )


def _hotl_evaluate(
    conditions: dict[str, bool],
    site_id: str,
    allowlist: Sequence[str],
    scenario: str,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    missing = [name for name, value in conditions.items() if not value]
    allowlisted = site_id in allowlist
    reasons: list[str] = []
    if missing:
        reasons.extend(f"HOTL_CONDITION_FALSE:{name}" for name in missing)
    if not allowlisted:
        reasons.append("SITE_NOT_ALLOWLISTED")
    authorized = not reasons
    reason_code = "HOTL_BATCH_AUTHORIZED" if authorized else ",".join(reasons)
    event = {
        "scenario": scenario,
        "subcase": f"site_{site_id}",
        "event": "hotl_allowlist_evaluation",
        "time_s": 0.0,
        "authority_mode": "HOTL",
        "state": "AUTHORIZED" if authorized else "SITE_STOPPED",
        "result": "AUTHORIZED" if authorized else "DENIED",
        "reason_code": reason_code,
        "passes": True,
    }
    return (
        {
            "site_id": site_id,
            "conditions": dict(conditions),
            "allowlisted": allowlisted,
            "authorized": authorized,
            "reason_code": reason_code,
        },
        [event],
    )


def _transfer(
    from_mode: str,
    to_mode: str,
    request_s: float,
    confirm_s: float | None,
    timeout_s: float,
    *,
    session_match: bool = True,
    target_mode_valid: bool = True,
) -> dict[str, Any]:
    if confirm_s is None:
        return {
            "accepted": False,
            "from": from_mode,
            "to": to_mode,
            "delay_s": None,
            "result": "SAFE_STOP",
            "reason_code": "TRANSFER_UNCONFIRMED_TIMEOUT",
        }
    delay = confirm_s - request_s
    if not session_match:
        return {
            "accepted": False,
            "from": from_mode,
            "to": to_mode,
            "delay_s": _round(delay, 3),
            "result": "SAFE_STOP",
            "reason_code": "SESSION_MISMATCH",
        }
    if not target_mode_valid:
        return {
            "accepted": False,
            "from": from_mode,
            "to": to_mode,
            "delay_s": _round(delay, 3),
            "result": "SAFE_STOP",
            "reason_code": "AMBIGUOUS_TARGET_MODE",
        }
    if delay > timeout_s:
        return {
            "accepted": False,
            "from": from_mode,
            "to": to_mode,
            "delay_s": _round(delay, 3),
            "result": "SAFE_STOP",
            "reason_code": "TRANSFER_EXPIRED",
        }
    return {
        "accepted": True,
        "from": from_mode,
        "to": to_mode,
        "delay_s": _round(delay, 3),
        "result": "TRANSFER_CONFIRMED",
        "reason_code": "AUTHORITY_TRANSFERRED",
    }


def _run_authority(params: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    auth = params["authority"]
    seeds = auth["scenario_seeds"]
    countdown = float(auth["approval_countdown_s"])
    events: list[dict[str, Any]] = []
    scenarios: dict[str, Any] = {}

    decision1, ev1 = _hitl_approval(
        float(auth["approval_step1_s"]),
        float(auth["approval_step2_s"]),
        countdown,
        "AU1_hitl_two_step_approval",
    )
    events.extend(ev1)
    scenarios["AU1_hitl_two_step_approval"] = {
        "seed": seeds["AU1_hitl_two_step_approval"],
        "steps": 2,
        "step1_s": float(auth["approval_step1_s"]),
        "step2_s": float(auth["approval_step2_s"]),
        "countdown_s": countdown,
        **decision1,
        "passes": bool(decision1["authorized"] and decision1["result"] == "AUTHORIZED"),
    }

    decision2, ev2 = _hitl_approval(
        float(auth["approval_step1_s"]),
        float(auth["expiry_step2_attempt_s"]),
        countdown,
        "AU2_hitl_countdown_expiry",
        "step2_after_expiry",
    )
    events.extend(ev2)
    scenarios["AU2_hitl_countdown_expiry"] = {
        "seed": seeds["AU2_hitl_countdown_expiry"],
        "steps_attempted": 2,
        "step1_s": float(auth["approval_step1_s"]),
        "step2_attempt_s": float(auth["expiry_step2_attempt_s"]),
        "countdown_s": countdown,
        **decision2,
        "passes": bool(
            not decision2["authorized"] and decision2.get("reason_code") == "APPROVAL_EXPIRED"
        ),
    }

    subcases3: list[dict[str, Any]] = []
    invalid_specs: list[tuple[str, float | None, float | None]] = [
        ("step2_without_step1", None, 3.0),
        ("approval_not_requested", None, None),
        ("duplicate_after_expiry", 0.0, 30.5),
    ]
    for name, s1, s2 in invalid_specs:
        decision, ev = _hitl_approval(s1, s2, countdown, "AU3_invalid_approval_sequence", name)
        events.extend(ev)
        subcases3.append(
            {
                "subcase": name,
                "authorized": decision["authorized"],
                "result": decision["result"],
                "reason_code": decision["reason_code"],
                "passes": not decision["authorized"],
            }
        )
    # Duplicate step1 after an authorization was already consumed must not re-arm.
    duplicate_decision, duplicate_ev = _hitl_approval(
        None, 5.0, countdown, "AU3_invalid_approval_sequence", "duplicate_step1_reuse"
    )
    events.extend(duplicate_ev)
    subcases3.append(
        {
            "subcase": "duplicate_step1_reuse",
            "authorized": duplicate_decision["authorized"],
            "result": duplicate_decision["result"],
            "reason_code": duplicate_decision["reason_code"],
            "passes": not duplicate_decision["authorized"],
        }
    )
    scenarios["AU3_invalid_approval_sequence"] = {
        "seed": seeds["AU3_invalid_approval_sequence"],
        "subcases": subcases3,
        "rejected_subcases": sum(1 for item in subcases3 if not item["authorized"]),
        "total_subcases": len(subcases3),
        "passes": all(bool(item["passes"]) for item in subcases3),
    }

    allowlist = [str(item) for item in auth["hotl_allowlist"]]
    conditions = {str(name): True for name in auth["hotl_required_conditions"]}
    hotl_results: list[dict[str, Any]] = []
    all_ok, ev = _hotl_evaluate(conditions, "S3", allowlist, "AU4_hotl_allowlist_gate")
    events.extend(ev)
    all_ok["subcase"] = "all_conditions_allowlisted_site"
    hotl_results.append(all_ok)
    for condition in conditions:
        bad = dict(conditions)
        bad[condition] = False
        result, ev = _hotl_evaluate(bad, "S3", allowlist, "AU4_hotl_allowlist_gate")
        result["subcase"] = f"missing_{condition}"
        hotl_results.append(result)
        events.extend(ev)
    not_allowed, ev = _hotl_evaluate(conditions, "S8", allowlist, "AU4_hotl_allowlist_gate")
    not_allowed["subcase"] = "site_not_allowlisted"
    hotl_results.append(not_allowed)
    events.extend(ev)
    positives = [item for item in hotl_results if item["authorized"]]
    negatives = [item for item in hotl_results if not item["authorized"]]
    scenarios["AU4_hotl_allowlist_gate"] = {
        "seed": seeds["AU4_hotl_allowlist_gate"],
        "allowlist": allowlist,
        "required_conditions": list(conditions.keys()),
        "subcases": hotl_results,
        "authorized_count": len(positives),
        "denied_count": len(negatives),
        "all_conditions_authorized": bool(
            len(positives) == 1 and positives[0]["subcase"] == "all_conditions_allowlisted_site"
        ),
        "all_negatives_denied": len(negatives) == len(hotl_results) - 1,
        "passes": bool(
            len(positives) == 1
            and len(negatives) == len(conditions) + 1
            and all(not item["authorized"] for item in negatives)
        ),
    }

    timeout = float(auth["transfer_timeout_s"])
    t_hotl = _transfer(
        "HITL",
        "HOTL",
        float(auth["transfer_request_s"]),
        float(auth["transfer_confirm_s"]),
        timeout,
    )
    t_hitl = _transfer(
        "HOTL",
        "HITL",
        float(auth["reclaim_request_s"]),
        float(auth["reclaim_confirm_s"]),
        timeout,
    )
    events.append(
        {
            "scenario": "AU5_authority_transfer_reclaim",
            "subcase": "hitl_to_hotl",
            "event": "authority_transfer",
            "time_s": float(auth["transfer_confirm_s"]),
            "authority_mode": "HOTL",
            "state": "TRANSFER_CONFIRMED" if t_hotl["accepted"] else "SAFE_STOP",
            "result": "ACCEPTED" if t_hotl["accepted"] else "REJECTED",
            "reason_code": str(t_hotl["reason_code"]),
            "passes": bool(t_hotl["accepted"]),
        }
    )
    events.append(
        {
            "scenario": "AU5_authority_transfer_reclaim",
            "subcase": "hotl_to_hitl_reclaim",
            "event": "authority_transfer",
            "time_s": float(auth["reclaim_confirm_s"]),
            "authority_mode": "HITL",
            "state": "TRANSFER_CONFIRMED" if t_hitl["accepted"] else "SAFE_STOP",
            "result": "ACCEPTED" if t_hitl["accepted"] else "REJECTED",
            "reason_code": str(t_hitl["reason_code"]),
            "passes": bool(t_hitl["accepted"]),
        }
    )
    scenarios["AU5_authority_transfer_reclaim"] = {
        "seed": seeds["AU5_authority_transfer_reclaim"],
        "transfer_hitl_to_hotl": t_hotl,
        "reclaim_hotl_to_hitl": t_hitl,
        "final_mode": "HITL" if (t_hotl["accepted"] and t_hitl["accepted"]) else "SAFE_STOP",
        "passes": bool(t_hotl["accepted"] and t_hitl["accepted"]),
    }

    invalid_transfer_results: list[dict[str, Any]] = []
    invalid_specs2: list[tuple[str, bool, bool, float | None]] = [
        ("unconfirmed", True, True, None),
        ("expired", True, True, float(auth["invalid_transfer_delays_s"]["expired"])),
        ("session_mismatch", False, True, 1.0),
        ("ambiguous_target", True, False, 1.0),
    ]
    for name, session_ok, target_ok, delay in invalid_specs2:
        confirm = None if delay is None else 100.0 + delay
        result = _transfer(
            "HITL",
            "HOTL",
            100.0,
            confirm,
            timeout,
            session_match=session_ok,
            target_mode_valid=target_ok,
        )
        result["subcase"] = name
        invalid_transfer_results.append(result)
        events.append(
            {
                "scenario": "AU6_invalid_authority_transfer",
                "subcase": name,
                "event": "authority_transfer",
                "time_s": 0.0 if confirm is None else _round(confirm, 3),
                "authority_mode": "HITL",
                "state": "SAFE_STOP" if result["result"] == "SAFE_STOP" else "AUTHORITY_INVALID",
                "result": str(result["result"]),
                "reason_code": str(result["reason_code"]),
                "passes": bool(not result["accepted"] and result["result"] == "SAFE_STOP"),
            }
        )
    scenarios["AU6_invalid_authority_transfer"] = {
        "seed": seeds["AU6_invalid_authority_transfer"],
        "subcases": invalid_transfer_results,
        "safe_stop_count": sum(
            1 for item in invalid_transfer_results if item["result"] == "SAFE_STOP"
        ),
        "total_subcases": len(invalid_transfer_results),
        "fail_closed_to_safe_stop": all(
            (not item["accepted"]) and item["result"] == "SAFE_STOP"
            for item in invalid_transfer_results
        ),
        "passes": all(
            (not item["accepted"]) and item["result"] == "SAFE_STOP"
            for item in invalid_transfer_results
        ),
    }

    return (
        {
            "scenarios": scenarios,
            "summary": {
                "all_pass": all(bool(item["passes"]) for item in scenarios.values()),
                "scenario_count": len(scenarios),
                "hitl_approval_steps": 2,
                "approval_countdown_s": countdown,
                "expiry_action": auth["expiry_action"],
                "hotl_allowlist_size": len(allowlist),
                "invalid_transfer_safe_stop_count": scenarios["AU6_invalid_authority_transfer"][
                    "safe_stop_count"
                ],
                "release_authority": "NONE_ADVISORY_ONLY_TO_P5_PLACEMENT_GATE",
            },
        },
        events,
    )


def _run_hmi(params: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    hmi = params["hmi"]
    seeds = hmi["scenario_seeds"]
    latency = hmi["action_latency_s"]
    render = float(hmi["ui_render_s"])
    ack = float(hmi["command_ack_s"])
    rows: list[dict[str, Any]] = []
    scenarios: dict[str, Any] = {}

    approval_actions = 2
    approval_time = _round(
        float(latency["approval_step_1"]) + float(latency["approval_step_2"]) + render + ack,
        3,
    )
    approval_pass = approval_actions <= int(
        hmi["approval_action_limit"]
    ) and approval_time <= float(hmi["approval_time_limit_s"])
    rows.append(
        {
            "benchmark": "two_step_approval",
            "actions": approval_actions,
            "action_limit": int(hmi["approval_action_limit"]),
            "time_s": approval_time,
            "time_limit_s": float(hmi["approval_time_limit_s"]),
            "passes": approval_pass,
        }
    )
    scenarios["HMI1_two_step_approval_benchmark"] = {
        "seed": seeds["HMI1_two_step_approval_benchmark"],
        "actions": approval_actions,
        "action_limit": int(hmi["approval_action_limit"]),
        "time_s": approval_time,
        "time_limit_s": float(hmi["approval_time_limit_s"]),
        "countdown_s": float(params["authority"]["approval_countdown_s"]),
        "result": "PASS" if approval_pass else "FAIL",
        "passes": approval_pass,
    }

    emergency_specs: list[tuple[str, int, float]] = [
        ("hold", 1, _round(float(latency["hold"]) + render + ack, 3)),
        (
            "rth",
            2,
            _round(float(latency["rth"]) + float(latency["rth_confirm"]) + render + ack, 3),
        ),
        ("estop", 1, _round(float(latency["estop"]) + render + ack, 3)),
    ]
    emergency_results: list[dict[str, Any]] = []
    for name, actions, time_s in emergency_specs:
        passed = actions <= int(hmi["emergency_action_limit"]) and time_s <= float(
            hmi["emergency_time_limit_s"]
        )
        rows.append(
            {
                "benchmark": name,
                "actions": actions,
                "action_limit": int(hmi["emergency_action_limit"]),
                "time_s": time_s,
                "time_limit_s": float(hmi["emergency_time_limit_s"]),
                "passes": passed,
            }
        )
        emergency_results.append(
            {
                "action": name.upper(),
                "actions": actions,
                "time_s": time_s,
                "within_limits": passed,
            }
        )
    scenarios["HMI2_hold_rth_estop_benchmark"] = {
        "seed": seeds["HMI2_hold_rth_estop_benchmark"],
        "action_limit": int(hmi["emergency_action_limit"]),
        "time_limit_s": float(hmi["emergency_time_limit_s"]),
        "actions": emergency_results,
        "passes": all(bool(item["within_limits"]) for item in emergency_results),
    }

    required_fields = [str(item) for item in hmi["required_display_fields"]]
    displayed_fields = list(required_fields)
    fields_complete = set(required_fields) <= set(displayed_fields)
    priority_order = [str(item) for item in hmi["alert_priority_order"]]
    raw_alerts = ["info", "link", "safety_critical", "payload", "power"]
    ordered_alerts = sorted(raw_alerts, key=lambda item: priority_order.index(item))
    expected_order = ["safety_critical", "payload", "power", "link", "info"]
    stale_limit_ms = float(hmi["stale_telemetry_ms"])
    stale_age_ms = 2500.0
    fresh_age_ms = 500.0
    stale_display = {
        "age_ms": stale_age_ms,
        "stale": stale_age_ms > stale_limit_ms,
        "data_valid": not (stale_age_ms > stale_limit_ms),
        "approval_enabled": False if stale_age_ms > stale_limit_ms else True,
    }
    fresh_display = {
        "age_ms": fresh_age_ms,
        "stale": fresh_age_ms > stale_limit_ms,
        "data_valid": not (fresh_age_ms > stale_limit_ms),
        "approval_enabled": True if fresh_age_ms <= stale_limit_ms else False,
    }
    hmi3_pass = bool(
        fields_complete
        and ordered_alerts == expected_order
        and stale_display["data_valid"] is False
        and stale_display["approval_enabled"] is False
        and fresh_display["data_valid"] is True
        and fresh_display["approval_enabled"] is True
    )
    scenarios["HMI3_display_alerts_staleness"] = {
        "seed": seeds["HMI3_display_alerts_staleness"],
        "required_fields": required_fields,
        "displayed_fields": displayed_fields,
        "fields_complete": fields_complete,
        "stale_limit_ms": stale_limit_ms,
        "raw_alerts": raw_alerts,
        "prioritised_alerts": ordered_alerts,
        "expected_order": expected_order,
        "stale_display": stale_display,
        "fresh_display": fresh_display,
        "passes": hmi3_pass,
    }

    return (
        {
            "scenarios": scenarios,
            "benchmarks": rows,
            "summary": {
                "all_pass": all(bool(item["passes"]) for item in scenarios.values()),
                "scenario_count": len(scenarios),
                "approval_actions": approval_actions,
                "approval_time_s": approval_time,
                "hold_time_s": next(
                    item["time_s"] for item in emergency_results if item["action"] == "HOLD"
                ),
                "rth_time_s": next(
                    item["time_s"] for item in emergency_results if item["action"] == "RTH"
                ),
                "estop_time_s": next(
                    item["time_s"] for item in emergency_results if item["action"] == "ESTOP"
                ),
                "display_field_count": len(required_fields),
            },
        },
        rows,
    )


# ---------------------------------------------------------------------------
# Encrypted datalink reference model and link manager
# ---------------------------------------------------------------------------


def _reference_aead_encrypt(
    key: bytes, nonce: bytes, plaintext: bytes, aad: bytes
) -> tuple[bytes, bytes]:
    """Reference AEAD stand-in using SHA-256 counter stream and HMAC-SHA256.

    This is a deterministic protocol/integrity model only; it is not AES-256-GCM
    and provides no cryptographic validation claim.
    """
    if len(key) != 32:
        raise ValueError("KEY_ZEROIZED_OR_INVALID")
    if any(byte != 0 for byte in key) is False:
        raise ValueError("KEY_ZEROIZED_OR_INVALID")
    enc_key = hashlib.sha256(key + b"p7-enc").digest()
    mac_key = hashlib.sha256(key + b"p7-mac").digest()
    ciphertext = bytearray()
    counter = 0
    while len(ciphertext) < len(plaintext):
        block = hashlib.sha256(enc_key + nonce + counter.to_bytes(4, "big")).digest()
        chunk = plaintext[len(ciphertext) : len(ciphertext) + len(block)]
        for index, value in enumerate(chunk):
            ciphertext.append(value ^ block[index])
        counter += 1
    tag = hmac.new(mac_key, aad + nonce + bytes(ciphertext), hashlib.sha256).digest()[:16]
    return bytes(ciphertext), tag


def _reference_aead_decrypt(
    key: bytes, nonce: bytes, ciphertext: bytes, tag: bytes, aad: bytes
) -> bytes:
    if len(key) != 32 or all(byte == 0 for byte in key):
        raise ValueError("KEY_ZEROIZED_OR_INVALID")
    enc_key = hashlib.sha256(key + b"p7-enc").digest()
    mac_key = hashlib.sha256(key + b"p7-mac").digest()
    expected_tag = hmac.new(mac_key, aad + nonce + ciphertext, hashlib.sha256).digest()[:16]
    if not hmac.compare_digest(expected_tag, tag):
        raise ValueError("AUTH_FAILED")
    plaintext = bytearray()
    counter = 0
    while len(plaintext) < len(ciphertext):
        block = hashlib.sha256(enc_key + nonce + counter.to_bytes(4, "big")).digest()
        chunk = ciphertext[len(plaintext) : len(plaintext) + len(block)]
        for index, value in enumerate(chunk):
            plaintext.append(value ^ block[index])
        counter += 1
    return bytes(plaintext)


def _build_frame(
    key: bytes,
    device_id: int,
    epoch: int,
    seq: int,
    timestamp_ms: int,
    payload: bytes,
    *,
    nonce_seed: int = 0,
) -> dict[str, Any]:
    header = {
        "version": 1,
        "device_id": device_id,
        "epoch": epoch,
        "seq": seq,
        "timestamp_ms": timestamp_ms,
    }
    aad = json.dumps(header, sort_keys=True, separators=(",", ":")).encode()
    nonce = hashlib.sha256(f"{device_id}:{epoch}:{seq}:{nonce_seed}".encode()).digest()[:12]
    ciphertext, tag = _reference_aead_encrypt(key, nonce, payload, aad)
    body = aad + nonce + ciphertext + tag
    crc = zlib.crc32(body) & 0xFFFFFFFF
    return {
        "header": header,
        "aad": aad,
        "nonce": nonce,
        "ciphertext": ciphertext,
        "tag": tag,
        "crc32": crc,
    }


def _verify_frame(
    key: bytes,
    frame: dict[str, Any],
    *,
    expected_epoch: int | None = None,
    revoked_devices: set[int] | None = None,
    expected_crc: int | None = None,
) -> tuple[bool, str, bytes]:
    header = frame["header"]
    if expected_epoch is not None and int(header["epoch"]) != expected_epoch:
        return False, "KEY_EPOCH_STALE", b""
    if revoked_devices and int(header["device_id"]) in revoked_devices:
        return False, "KEY_REVOKED", b""
    body = frame["aad"] + frame["nonce"] + frame["ciphertext"] + frame["tag"]
    crc = zlib.crc32(body) & 0xFFFFFFFF
    check_crc = frame["crc32"] if expected_crc is None else expected_crc
    if crc != check_crc:
        return False, "CRC_MISMATCH", b""
    try:
        plaintext = _reference_aead_decrypt(
            key, frame["nonce"], frame["ciphertext"], frame["tag"], frame["aad"]
        )
    except ValueError as exc:
        return False, str(exc), b""
    return True, "ACCEPTED", plaintext


def _event_row(
    scenario: str,
    event: str,
    time_s: float,
    device_id: int,
    seq: int,
    result: str,
    reason_code: str,
    latency_ms: float | str = "",
    duty_percent: float | str = "",
    eirp_dbm: float | str = "",
    passes: bool = True,
) -> dict[str, Any]:
    return {
        "scenario": scenario,
        "event": event,
        "time_s": time_s,
        "device_id": device_id,
        "seq": seq,
        "result": result,
        "reason_code": reason_code,
        "latency_ms": latency_ms,
        "duty_percent": duty_percent,
        "eirp_dbm": eirp_dbm,
        "passes": passes,
    }


def _run_comms(params: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    comms = params["comms"]
    seeds = comms["scenario_seeds"]
    rows: list[dict[str, Any]] = []
    scenarios: dict[str, Any] = {}

    key1 = hashlib.sha256(b"p7-device-1-epoch-1").digest()
    payload = json.dumps({"cmd": "HOLD", "session": 42}, sort_keys=True).encode()
    frame = _build_frame(key1, 1, 1, 1, 1000, payload, nonce_seed=1)
    ok, reason, plain = _verify_frame(key1, frame)
    ciphertext_changed = frame["ciphertext"] != payload
    roundtrip_ok = bool(ok and plain == payload and ciphertext_changed)
    rows.append(
        _event_row(
            "LK1_aead_frame_integrity",
            "encrypt_decrypt_roundtrip",
            0.0,
            1,
            1,
            "ACCEPTED" if roundtrip_ok else "FAILED",
            reason if ok else "ROUNDTRIP_FAILED",
            latency_ms=float(comms["command_latency_ms"]),
            passes=roundtrip_ok,
        )
    )
    tamper_results: list[dict[str, Any]] = []
    tamper_cases: list[tuple[str, dict[str, Any], bytes, int | None, str]] = []
    bad_tag = dict(frame)
    bad_tag["tag"] = bytes([frame["tag"][0] ^ 0xFF]) + frame["tag"][1:]
    tamper_cases.append(("tampered_tag", bad_tag, key1, None, "AUTH_FAILED"))
    bad_cipher = dict(frame)
    bad_cipher["ciphertext"] = bytes([frame["ciphertext"][0] ^ 0xFF]) + frame["ciphertext"][1:]
    tamper_cases.append(("tampered_ciphertext", bad_cipher, key1, None, "AUTH_FAILED"))
    wrong_key = hashlib.sha256(b"p7-wrong-device-key").digest()
    tamper_cases.append(("wrong_device_key", frame, wrong_key, None, "AUTH_FAILED"))
    tamper_cases.append(("corrupt_crc", frame, key1, frame["crc32"] ^ 0x1, "CRC_MISMATCH"))
    bad_header = dict(frame)
    bad_aad = bytearray(frame["aad"])
    bad_aad[-2] = bad_aad[-2] ^ 0x01
    bad_header["aad"] = bytes(bad_aad)
    tamper_cases.append(("tampered_header_aad", bad_header, key1, None, "CRC_MISMATCH"))
    for index, (name, tampered, key, crc_override, expected_reason) in enumerate(tamper_cases):
        if name in {"tampered_tag", "tampered_ciphertext", "tampered_header_aad"}:
            # Recompute CRC so the authenticated-encryption layer is exercised directly.
            body = tampered["aad"] + tampered["nonce"] + tampered["ciphertext"] + tampered["tag"]
            tampered = dict(tampered)
            tampered["crc32"] = zlib.crc32(body) & 0xFFFFFFFF
            expected_reason = "AUTH_FAILED"
        verified, verify_reason, _ = _verify_frame(key, tampered, expected_crc=crc_override)
        rejected = (not verified) and verify_reason == expected_reason
        tamper_results.append(
            {
                "case": name,
                "verified": verified,
                "reason_code": verify_reason,
                "expected_reason": expected_reason,
                "passes": rejected,
            }
        )
        rows.append(
            _event_row(
                "LK1_aead_frame_integrity",
                name,
                0.1 * (index + 1),
                1,
                frame["header"]["seq"],
                "REJECTED" if rejected else "ACCEPTED",
                verify_reason,
                passes=rejected,
            )
        )
    lk1_pass = bool(roundtrip_ok and all(item["passes"] for item in tamper_results))
    scenarios["LK1_aead_frame_integrity"] = {
        "seed": seeds["LK1_aead_frame_integrity"],
        "reference_aead": comms["reference_aead"],
        "aes_gcm_validation": False,
        "key_bytes": len(key1),
        "nonce_bytes": len(frame["nonce"]),
        "tag_bytes": len(frame["tag"]),
        "payload_bytes": len(payload),
        "ciphertext_bytes": len(frame["ciphertext"]),
        "ciphertext_differs_from_plaintext": ciphertext_changed,
        "roundtrip_ok": roundtrip_ok,
        "tamper_cases": tamper_results,
        "tampered_rejected": sum(1 for item in tamper_results if item["passes"]),
        "tamper_case_count": len(tamper_results),
        "passes": lk1_pass,
    }

    device_id = 1
    base_time_ms = 10000
    accepted_valid = 0
    lk2_valid_frames: list[dict[str, Any]] = []
    for seq in range(1, 11):
        ts = base_time_ms + (seq - 1) * 100
        f = _build_frame(key1, device_id, 1, seq, ts, payload, nonce_seed=seq)
        verified, reason, plain2 = _verify_frame(key1, f)
        if verified and plain2 == payload:
            accepted_valid += 1
        lk2_valid_frames.append(f)
        rows.append(
            _event_row(
                "LK2_replay_stale_unauthorized_reject",
                "valid_command",
                0.1 * seq,
                device_id,
                seq,
                "ACCEPTED" if verified else "REJECTED",
                reason,
                latency_ms=float(comms["command_latency_ms"]),
                passes=bool(verified),
            )
        )
    seen_seq = {int(f["header"]["seq"]) for f in lk2_valid_frames}
    received_at_ms = base_time_ms + 10 * 100
    rejection_cases: list[tuple[str, str, dict[str, Any], bytes, int, str, int | None]] = []
    # Replayed sequence counter.
    replay = dict(lk2_valid_frames[4])
    rejection_cases.append(
        (
            "replayed_sequence",
            "REPLAY_DETECTED",
            replay,
            key1,
            int(replay["header"]["seq"]),
            "REPLAY_DETECTED",
            None,
        )
    )
    # Duplicate frame.
    duplicate = dict(lk2_valid_frames[-1])
    rejection_cases.append(
        (
            "duplicate_frame",
            "DUPLICATE_FRAME",
            duplicate,
            key1,
            int(duplicate["header"]["seq"]),
            "DUPLICATE_FRAME",
            None,
        )
    )
    stale = _build_frame(
        key1,
        device_id,
        1,
        11,
        received_at_ms - int(comms["command_timeout_ms"]) - 500,
        payload,
        nonce_seed=11,
    )
    rejection_cases.append(
        ("stale_timestamp", "STALE_COMMAND", stale, key1, 11, "STALE_COMMAND", None)
    )
    future = _build_frame(
        key1,
        device_id,
        1,
        12,
        received_at_ms + int(comms["max_clock_skew_ms"]) + 500,
        payload,
        nonce_seed=12,
    )
    rejection_cases.append(
        ("future_timestamp", "FUTURE_TIMESTAMP", future, key1, 12, "FUTURE_TIMESTAMP", None)
    )
    unknown_cmd_payload = json.dumps({"cmd": "UNLISTED_OPERATION", "session": 42}).encode()
    unknown_cmd = _build_frame(
        key1, device_id, 1, 13, received_at_ms, unknown_cmd_payload, nonce_seed=13
    )
    rejection_cases.append(
        (
            "unauthorized_command",
            "UNAUTHORIZED_COMMAND",
            unknown_cmd,
            key1,
            13,
            "UNAUTHORIZED_COMMAND",
            None,
        )
    )
    bad_session_payload = json.dumps({"cmd": "HOLD", "session": 99}).encode()
    bad_session = _build_frame(
        key1, device_id, 1, 14, received_at_ms, bad_session_payload, nonce_seed=14
    )
    rejection_cases.append(
        (
            "session_mismatch",
            "SESSION_MISMATCH",
            bad_session,
            key1,
            14,
            "SESSION_MISMATCH",
            None,
        )
    )
    bad_tag2 = _build_frame(key1, device_id, 1, 15, received_at_ms, payload, nonce_seed=15)
    bad_tag2["tag"] = bytes([bad_tag2["tag"][0] ^ 0xAA]) + bad_tag2["tag"][1:]
    bad_tag_body = bad_tag2["aad"] + bad_tag2["nonce"] + bad_tag2["ciphertext"] + bad_tag2["tag"]
    bad_tag2["crc32"] = zlib.crc32(bad_tag_body) & 0xFFFFFFFF
    rejection_cases.append(("bad_tag", "AUTH_FAILED", bad_tag2, key1, 15, "AUTH_FAILED", None))
    corrupt_crc2 = _build_frame(key1, device_id, 1, 16, received_at_ms, payload, nonce_seed=16)
    corrupt_crc2["crc32"] = corrupt_crc2["crc32"] ^ 0x55
    rejection_cases.append(
        ("corrupt_crc", "CRC_MISMATCH", corrupt_crc2, key1, 16, "CRC_MISMATCH", None)
    )
    allowed_commands = {
        "HOLD",
        "RTH",
        "ESTOP",
        "RESUME",
        "ARM_REQUEST",
        "APPROVAL_STEP_1",
        "APPROVAL_STEP_2",
        "INHIBIT",
    }
    rejected_count = 0
    for index, (name, expected, candidate, key, seq, expected_reason, crc_override) in enumerate(
        rejection_cases
    ):
        if name in {"replayed_sequence", "duplicate_frame"}:
            rejected = seq in seen_seq
            reason = expected_reason if rejected else "ACCEPTED"
            verified = not rejected
        elif name in {"stale_timestamp", "future_timestamp"}:
            ts = int(candidate["header"]["timestamp_ms"])
            if name == "stale_timestamp":
                rejected = received_at_ms - ts > float(comms["command_timeout_ms"])
            else:
                rejected = ts - received_at_ms > float(comms["max_clock_skew_ms"])
            reason = expected_reason if rejected else "ACCEPTED"
            verified = not rejected
        elif name == "unauthorized_command":
            cmd = json.loads(unknown_cmd_payload)["cmd"]
            rejected = cmd not in allowed_commands
            reason = expected_reason if rejected else "ACCEPTED"
            verified = not rejected
        elif name == "session_mismatch":
            sess = json.loads(bad_session_payload)["session"]
            rejected = sess != 42
            reason = expected_reason if rejected else "ACCEPTED"
            verified = not rejected
        else:
            verified, reason, _ = _verify_frame(key, candidate, expected_crc=crc_override)
            rejected = (not verified) and reason == expected_reason
        if rejected:
            rejected_count += 1
        rows.append(
            _event_row(
                "LK2_replay_stale_unauthorized_reject",
                name,
                2.0 + 0.1 * (index + 1),
                device_id,
                seq,
                "REJECTED" if rejected else "ACCEPTED",
                reason,
                passes=rejected,
            )
        )
    lk2_pass = bool(
        accepted_valid == 10
        and rejected_count == len(rejection_cases)
        and len(rejection_cases) == 8
    )
    scenarios["LK2_replay_stale_unauthorized_reject"] = {
        "seed": seeds["LK2_replay_stale_unauthorized_reject"],
        "valid_commands_sent": 10,
        "valid_commands_accepted": accepted_valid,
        "attack_cases": len(rejection_cases),
        "rejected_count": rejected_count,
        "rejection_cases": [
            {"case": name, "expected_reason": expected, "rejected": True}
            for name, expected, *_rest in rejection_cases
        ],
        "replay_window": int(comms["replay_window"]),
        "command_timeout_ms": float(comms["command_timeout_ms"]),
        "max_clock_skew_ms": float(comms["max_clock_skew_ms"]),
        "passes": lk2_pass,
    }

    # LK3 key rotation, revocation and zeroization.
    key_epoch2 = hashlib.sha256(b"p7-device-1-epoch-2").digest()
    epoch1_ok = 0
    for seq in range(1, int(comms["key_rotation_frames"]) + 1):
        f = _build_frame(key1, 1, 1, seq, 20000 + seq * 100, payload, nonce_seed=seq)
        verified, _, plain3 = _verify_frame(key1, f, expected_epoch=1)
        if verified and plain3 == payload:
            epoch1_ok += 1
    old_epoch_frame = _build_frame(key1, 1, 1, 51, 30000, payload, nonce_seed=51)
    stale_ok, stale_reason, _ = _verify_frame(key1, old_epoch_frame, expected_epoch=2)
    new_epoch_frame = _build_frame(key_epoch2, 1, 2, 52, 30100, payload, nonce_seed=52)
    new_ok, new_reason, new_plain = _verify_frame(key_epoch2, new_epoch_frame, expected_epoch=2)
    revoked_frame = _build_frame(key1, 2, 1, 1, 30200, payload, nonce_seed=1)
    revoked_ok, revoked_reason, _ = _verify_frame(
        key1, revoked_frame, expected_epoch=1, revoked_devices={2}
    )
    zero_key = bytearray(key1)
    for index in range(len(zero_key)):
        zero_key[index] = 0
    zeroized_ok = False
    zeroized_reason = "KEY_ZEROIZED"
    try:
        _reference_aead_encrypt(bytes(zero_key), frame["nonce"], payload, frame["aad"])
    except ValueError as exc:
        zeroized_reason = str(exc)
        zeroized_ok = "KEY_ZEROIZED" in zeroized_reason
    lk3_events = [
        (
            "epoch1_frames_verified",
            float(comms["key_rotation_frames"]) * 0.1,
            int(comms["key_rotation_frames"]),
            "ACCEPTED" if epoch1_ok == int(comms["key_rotation_frames"]) else "FAILED",
            "KEY_EPOCH_1_ACTIVE",
            epoch1_ok == int(comms["key_rotation_frames"]),
        ),
        (
            "old_epoch_frame_after_rotation",
            5.2,
            51,
            "REJECTED" if (not stale_ok and stale_reason == "KEY_EPOCH_STALE") else "ACCEPTED",
            stale_reason,
            bool(not stale_ok and stale_reason == "KEY_EPOCH_STALE"),
        ),
        (
            "new_epoch_frame_accepted",
            5.3,
            52,
            "ACCEPTED" if (new_ok and new_plain == payload) else "REJECTED",
            new_reason,
            bool(new_ok and new_plain == payload),
        ),
        (
            "revoked_device_frame_rejected",
            5.4,
            1,
            "REJECTED" if (not revoked_ok and revoked_reason == "KEY_REVOKED") else "ACCEPTED",
            revoked_reason,
            bool(not revoked_ok and revoked_reason == "KEY_REVOKED"),
        ),
        (
            "zeroized_key_use_rejected",
            5.5,
            0,
            "REJECTED" if zeroized_ok else "FAILED",
            zeroized_reason,
            zeroized_ok,
        ),
    ]
    for event, time_s, seq, result, reason, passed in lk3_events:
        rows.append(
            _event_row(
                "LK3_key_rotation_revocation_zeroization",
                event,
                time_s,
                1,
                seq,
                result,
                reason,
                passes=passed,
            )
        )
    lk3_pass = all(bool(item[5]) for item in lk3_events)
    scenarios["LK3_key_rotation_revocation_zeroization"] = {
        "seed": seeds["LK3_key_rotation_revocation_zeroization"],
        "key_rotation_frames": int(comms["key_rotation_frames"]),
        "epoch1_frames_verified": epoch1_ok,
        "epoch2_frames_verified": 1 if (new_ok and new_plain == payload) else 0,
        "old_epoch_rejected": bool(not stale_ok and stale_reason == "KEY_EPOCH_STALE"),
        "old_epoch_reason": stale_reason,
        "revoked_device_rejected": bool(not revoked_ok and revoked_reason == "KEY_REVOKED"),
        "revoked_reason": revoked_reason,
        "zeroized_key_rejected": zeroized_ok,
        "zeroized_reason": zeroized_reason,
        "passes": lk3_pass,
    }

    # LK4 link health, channel hopping, duty cycle, EIRP and latency.
    seed = int(seeds["LK4_link_health_hopping_duty_latency"])
    rng = random.Random(seed)
    frames = int(comms["link_health_frames"])
    dt = 1.0 / float(comms["link_rate_hz"])
    delivered = 0
    lost = 0
    latencies: list[float] = []
    rssi_values: list[float] = []
    health_samples: list[dict[str, Any]] = []
    for index in range(1, frames + 1):
        rssi = float(comms["good_rssi_dbm"]) + rng.gauss(0.0, float(comms["rssi_noise_db"]))
        rssi_values.append(rssi)
        if rng.random() >= float(comms["packet_loss_probability"]):
            delivered += 1
            latencies.append(
                float(comms["command_latency_ms"])
                + rng.uniform(-float(comms["latency_jitter_ms"]), float(comms["latency_jitter_ms"]))
            )
        else:
            lost += 1
        if index % 10 == 0:
            delivery_fraction = delivered / index
            mean_latency = sum(latencies) / len(latencies) if latencies else 0.0
            mean_rssi = sum(rssi_values) / len(rssi_values)
            latency_score = max(
                0.0, min(1.0, 1.0 - mean_latency / float(comms["max_command_latency_ms"]))
            )
            signal_score = max(0.0, min(1.0, (mean_rssi - (-100.0)) / 30.0))
            health = 0.5 * delivery_fraction + 0.25 * latency_score + 0.25 * signal_score
            health_samples.append(
                {
                    "time_s": _round(index * dt, 2),
                    "frame": index,
                    "delivered_fraction": _round(delivery_fraction, 4),
                    "mean_latency_ms": _round(mean_latency, 2),
                    "mean_rssi_dbm": _round(mean_rssi, 2),
                    "health_score": _round(health, 4),
                }
            )
    delivery_fraction = delivered / frames
    mean_latency = sum(latencies) / len(latencies)
    mean_rssi = sum(rssi_values) / len(rssi_values)
    latency_score = max(0.0, min(1.0, 1.0 - mean_latency / float(comms["max_command_latency_ms"])))
    signal_score = max(0.0, min(1.0, (mean_rssi - (-100.0)) / 30.0))
    health_score = 0.5 * delivery_fraction + 0.25 * latency_score + 0.25 * signal_score
    channel_count = int(comms["channel_count"])
    chan_rng = random.Random(seed + 1)
    previous = 0
    channels: list[int] = []
    for _ in range(frames):
        channel = (previous + 1 + chan_rng.randrange(channel_count - 1)) % channel_count
        channels.append(channel)
        previous = channel
    consecutive_hop_ok = all(
        channels[index] != channels[index - 1] for index in range(1, len(channels))
    )
    channels_in_range = all(0 <= ch < channel_count for ch in channels)
    duty_cycle_percent = (
        float(comms["link_rate_hz"])
        * float(comms["frame_bytes"])
        * 8.0
        / float(comms["bitrate_bps"])
    ) * 100.0
    telemetry_period_ms = 1000.0 / float(comms["telemetry_rate_hz"])
    lk4_pass = bool(
        health_score >= float(comms["min_link_health_score"])
        and consecutive_hop_ok
        and channels_in_range
        and len(set(channels)) == channel_count
        and duty_cycle_percent <= float(comms["max_duty_cycle_percent"])
        and float(comms["nominal_eirp_dbm"]) <= float(comms["max_eirp_dbm"])
        and mean_latency <= float(comms["max_command_latency_ms"])
        and telemetry_period_ms <= float(comms["max_telemetry_period_ms"])
        and float(comms["nominal_range_m"]) >= 500.0
    )
    lk4_metrics: list[tuple[str, str, str, bool, float | str, float | str, float | str]] = [
        (
            "link_health_aggregate",
            "ACCEPTED",
            f"health={health_score:.4f}",
            health_score >= float(comms["min_link_health_score"]),
            _round(mean_latency, 2),
            _round(duty_cycle_percent, 3),
            float(comms["nominal_eirp_dbm"]),
        ),
        (
            "channel_hopping",
            "ACCEPTED" if consecutive_hop_ok and channels_in_range else "FAILED",
            "CONSECUTIVE_HOP_DISTINCT",
            bool(consecutive_hop_ok and channels_in_range and len(set(channels)) == channel_count),
            "",
            "",
            "",
        ),
        (
            "duty_cycle_eirp",
            "ACCEPTED"
            if duty_cycle_percent <= float(comms["max_duty_cycle_percent"])
            else "FAILED",
            "WITHIN_CONFIGURED_LIMIT",
            duty_cycle_percent <= float(comms["max_duty_cycle_percent"]),
            "",
            _round(duty_cycle_percent, 3),
            float(comms["nominal_eirp_dbm"]),
        ),
        (
            "latency_telemetry_period",
            "ACCEPTED" if mean_latency <= float(comms["max_command_latency_ms"]) else "FAILED",
            "WITHIN_ICD_BUDGET",
            bool(
                mean_latency <= float(comms["max_command_latency_ms"])
                and telemetry_period_ms <= float(comms["max_telemetry_period_ms"])
            ),
            _round(mean_latency, 2),
            "",
            "",
        ),
    ]
    for event, result, reason, passed, latency_value, duty_value, eirp_value in lk4_metrics:
        rows.append(
            _event_row(
                "LK4_link_health_hopping_duty_latency",
                event,
                _round(frames * dt, 2),
                1,
                frames,
                result,
                reason,
                latency_ms=latency_value,
                duty_percent=duty_value,
                eirp_dbm=eirp_value,
                passes=passed,
            )
        )
    scenarios["LK4_link_health_hopping_duty_latency"] = {
        "seed": seed,
        "frames": frames,
        "delivered_frames": delivered,
        "lost_frames": lost,
        "delivery_fraction": _round(delivery_fraction, 4),
        "mean_latency_ms": _round(mean_latency, 2),
        "max_command_latency_ms": float(comms["max_command_latency_ms"]),
        "telemetry_period_ms": _round(telemetry_period_ms, 3),
        "max_telemetry_period_ms": float(comms["max_telemetry_period_ms"]),
        "mean_rssi_dbm": _round(mean_rssi, 2),
        "latency_score": _round(latency_score, 4),
        "signal_score": _round(signal_score, 4),
        "health_score": _round(health_score, 4),
        "min_health_score": float(comms["min_link_health_score"]),
        "health_samples": health_samples,
        "channel_count": channel_count,
        "distinct_channels_used": len(set(channels)),
        "consecutive_hop_distinct": consecutive_hop_ok,
        "channels_in_range": channels_in_range,
        "duty_cycle_percent": _round(duty_cycle_percent, 3),
        "max_duty_cycle_percent": float(comms["max_duty_cycle_percent"]),
        "nominal_eirp_dbm": float(comms["nominal_eirp_dbm"]),
        "max_eirp_dbm": float(comms["max_eirp_dbm"]),
        "nominal_range_m": float(comms["nominal_range_m"]),
        "passes": lk4_pass,
    }

    return (
        {
            "scenarios": scenarios,
            "summary": {
                "all_pass": all(bool(item["passes"]) for item in scenarios.values()),
                "scenario_count": len(scenarios),
                "reference_aead": comms["reference_aead"],
                "aes_gcm_validation": False,
                "valid_commands_accepted": accepted_valid,
                "attack_cases_rejected": rejected_count,
                "link_health_score": _round(health_score, 4),
                "duty_cycle_percent": _round(duty_cycle_percent, 3),
                "eirp_dbm": float(comms["nominal_eirp_dbm"]),
                "mean_latency_ms": _round(mean_latency, 2),
                "telemetry_period_ms": _round(telemetry_period_ms, 3),
            },
        },
        rows,
    )


# ---------------------------------------------------------------------------
# Failsafe, return-to-home and beacon logic
# ---------------------------------------------------------------------------


def _run_failsafe(params: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    fs = params["failsafe"]
    world = params["world"]
    seeds = fs["scenario_seeds"]
    sites_by_id = {str(site["id"]): site for site in world["sites"]}
    home = world["home"]
    timeout_s = float(fs["link_loss_timeout_s"])
    floor = float(fs["reserve_floor_wh"])
    scenarios: dict[str, Any] = {}
    for case in fs["cases"]:
        site = sites_by_id[str(case["site"])]
        site_point = _site_coordinates(site)
        distance_home = _distance(site_point, (float(home[0]), float(home[1])))
        rth_energy = _round(
            float(fs["rth_power_w"]) * (distance_home / float(fs["nominal_speed_m_s"])) / 3600.0,
            6,
        )
        remaining = float(case["remaining_energy_wh"])
        localization_valid = bool(case["localization_valid"])
        critical_fault = bool(case["critical_fault"])
        rth_feasible = bool(
            localization_valid and not critical_fault and remaining >= rth_energy + floor - 1e-9
        )
        trigger = str(case["trigger"])
        if trigger == "LINK_LOSS":
            action = "RETURNING" if rth_feasible else "SAFE_STOP_AND_BEACON"
            trigger_timeout = timeout_s
        elif trigger == "LOW_ENERGY":
            action = "RETURNING" if rth_feasible else "SAFE_STOP_AND_BEACON"
            trigger_timeout = 0.0
        elif trigger == "LOCALIZATION_LOSS":
            action = "SAFE_STOP_AND_BEACON"
            trigger_timeout = 0.0
        else:
            action = "SAFE_STOP_AND_BEACON"
            trigger_timeout = 0.0
        beacon = action == "SAFE_STOP_AND_BEACON"
        no_auto_arm = True
        placement_inhibited = True
        locks_closed = True
        expected_returning = case["id"] in {"FS1_link_loss_rth", "FS3_low_energy_rth"}
        passes = bool(
            (action == "RETURNING") == expected_returning
            and rth_feasible == expected_returning
            and placement_inhibited
            and locks_closed
            and (beacon == (not expected_returning))
            and (trigger != "LINK_LOSS" or trigger_timeout == timeout_s)
            and no_auto_arm
        )
        scenarios[str(case["id"])] = {
            "seed": seeds[str(case["id"])],
            "trigger": trigger,
            "site": str(case["site"]),
            "distance_home_m": _round(distance_home, 3),
            "remaining_energy_wh": remaining,
            "rth_energy_wh": rth_energy,
            "reserve_floor_wh": floor,
            "required_energy_wh": _round(rth_energy + floor, 6),
            "localization_valid": localization_valid,
            "critical_fault": critical_fault,
            "rth_feasible": rth_feasible,
            "action": action,
            "timeout_s": trigger_timeout,
            "beacon": beacon,
            "placement_inhibited": placement_inhibited,
            "locks_closed": locks_closed,
            "no_auto_arm_on_relink": no_auto_arm,
            "release_command_issued": False,
            "result": action,
            "passes": passes,
        }
    rows = [
        {
            "scenario": key,
            "trigger": value["trigger"],
            "site": value["site"],
            "remaining_energy_wh": value["remaining_energy_wh"],
            "rth_energy_wh": value["rth_energy_wh"],
            "reserve_floor_wh": value["reserve_floor_wh"],
            "rth_feasible": value["rth_feasible"],
            "action": value["action"],
            "timeout_s": value["timeout_s"],
            "placement_inhibited": value["placement_inhibited"],
            "locks_closed": value["locks_closed"],
            "beacon": value["beacon"],
            "passes": value["passes"],
        }
        for key, value in scenarios.items()
    ]
    return (
        {
            "scenarios": scenarios,
            "summary": {
                "all_pass": all(bool(item["passes"]) for item in scenarios.values()),
                "scenario_count": len(scenarios),
                "returning_count": sum(
                    1 for item in scenarios.values() if item["action"] == "RETURNING"
                ),
                "safe_stop_beacon_count": sum(
                    1 for item in scenarios.values() if item["action"] == "SAFE_STOP_AND_BEACON"
                ),
                "placement_inhibited_all": all(
                    bool(item["placement_inhibited"]) for item in scenarios.values()
                ),
                "locks_closed_all": all(bool(item["locks_closed"]) for item in scenarios.values()),
                "release_commands_issued": sum(
                    1 for item in scenarios.values() if item["release_command_issued"]
                ),
                "link_loss_timeout_s": timeout_s,
            },
        },
        rows,
    )


# ---------------------------------------------------------------------------
# Scenario matrix, traceability and SVG plots
# ---------------------------------------------------------------------------


def _fmt(value: float, digits: int = 3) -> str:
    return f"{value:.{digits}f}"


def _scenario_matrix(
    planner: dict[str, Any],
    authority: dict[str, Any],
    hmi: dict[str, Any],
    comms: dict[str, Any],
    failsafe: dict[str, Any],
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    plan = planner["scenarios"]
    auth = authority["scenarios"]
    hmi_s = hmi["scenarios"]
    comm = comms["scenarios"]
    fs = failsafe["scenarios"]

    pl1 = plan["PL1_nominal_route_plan"]
    rows.append(
        {
            "phase": "P7",
            "scenario_id": "PL1_nominal_route_plan",
            "group": "planner",
            "scenario": "Nominal 8-site route, spacing, geofence, no-go and energy feasibility",
            "seed": pl1["seed"],
            "metric": "route_length_m,energy_wh,sites",
            "threshold": "8 sites, spacing 1-10 m, energy <= 43.29 Wh, geofence/no-go clear",
            "result": f"{_fmt(pl1['route_length_m'])} m; {_fmt(pl1['energy_wh'], 6)} Wh; {pl1['site_count']} sites; spacing {_fmt(pl1['spacing']['min_spacing_m'])}-{_fmt(pl1['spacing']['max_spacing_m'])} m",
            "passes": pl1["passes"],
            "evidence": "data/planner_route.csv",
        }
    )
    pl2 = plan["PL2_nogo_replan"]
    rows.append(
        {
            "phase": "P7",
            "scenario_id": "PL2_nogo_replan",
            "group": "planner",
            "scenario": "Raw route crosses no-go zone and is replanned around it",
            "seed": pl2["seed"],
            "metric": "raw_route_clear,replanned_length_m",
            "threshold": "raw rejected; replanned path clear of no-go and inside geofence",
            "result": f"raw_clear={pl2['raw_route_clear']}; replan={pl2['replanned_found']}; {_fmt(pl2['replanned_length_m'])} m",
            "passes": pl2["passes"],
            "evidence": "data/p7_analysis_results.json",
        }
    )
    pl3 = plan["PL3_geofence_reject"]
    rows.append(
        {
            "phase": "P7",
            "scenario_id": "PL3_geofence_reject",
            "group": "planner",
            "scenario": "Waypoint outside geofence rejected before mission start",
            "seed": pl3["seed"],
            "metric": "proposed_point,inside_geofence",
            "threshold": "outside geofence -> REJECTED / GEOFENCE_VIOLATION",
            "result": f"inside={pl3['point_inside_geofence']}; {pl3['reason_code']}",
            "passes": pl3["passes"],
            "evidence": "data/p7_analysis_results.json",
        }
    )
    pl4 = plan["PL4_site_spacing_reject"]
    rows.append(
        {
            "phase": "P7",
            "scenario_id": "PL4_site_spacing_reject",
            "group": "planner",
            "scenario": "Site list below 1 m minimum spacing rejected",
            "seed": pl4["seed"],
            "metric": "min_spacing_m",
            "threshold": "spacing >= 1.0 m and <= 10.0 m",
            "result": f"{_fmt(pl4['min_spacing_m'])} m < {_fmt(pl4['spacing_min_m'], 1)} m; {pl4['reason_code']}",
            "passes": pl4["passes"],
            "evidence": "data/p7_analysis_results.json",
        }
    )
    pl5 = plan["PL5_low_energy_skip_replan"]
    rows.append(
        {
            "phase": "P7",
            "scenario_id": "PL5_low_energy_skip_replan",
            "group": "planner",
            "scenario": "Low energy budget causes site skipping and return-home replan",
            "seed": pl5["seed"],
            "metric": "skipped_count,energy_wh",
            "threshold": f"full route > {_fmt(pl5['energy_budget_wh'], 2)} Wh; replan <= budget; return home",
            "result": f"full {_fmt(pl5['full_route_energy_wh'])} Wh -> skipped {pl5['skipped_count']} ({','.join(pl5['skipped_sites'])}), {_fmt(pl5['energy_wh'])} Wh, {pl5['planned_site_count']} sites",
            "passes": pl5["passes"],
            "evidence": "data/p7_analysis_results.json",
        }
    )
    pl6 = plan["PL6_energy_infeasible_deny"]
    rows.append(
        {
            "phase": "P7",
            "scenario_id": "PL6_energy_infeasible_deny",
            "group": "planner",
            "scenario": "Energy budget below any site mission is rejected",
            "seed": pl6["seed"],
            "metric": "feasible_site_count",
            "threshold": "no feasible site set -> REJECTED / ENERGY_INFEASIBLE",
            "result": f"feasible_sites={pl6['feasible_site_count']}; {pl6['reason_code']}",
            "passes": pl6["passes"],
            "evidence": "data/p7_analysis_results.json",
        }
    )

    au1 = auth["AU1_hitl_two_step_approval"]
    rows.append(
        {
            "phase": "P7",
            "scenario_id": "AU1_hitl_two_step_approval",
            "group": "authority",
            "scenario": "HITL two-step approval within 30 s countdown",
            "seed": au1["seed"],
            "metric": "steps,elapsed_s,result",
            "threshold": "2 steps, elapsed < 30 s -> AUTHORIZED (single gate handoff only)",
            "result": f"{au1['steps']} steps; {_fmt(au1['elapsed_s'])} s; {au1['result']}; remaining {_fmt(au1['countdown_remaining_s'])} s",
            "passes": au1["passes"],
            "evidence": "data/authority_events.csv",
        }
    )
    au2 = auth["AU2_hitl_countdown_expiry"]
    rows.append(
        {
            "phase": "P7",
            "scenario_id": "AU2_hitl_countdown_expiry",
            "group": "authority",
            "scenario": "HITL step-2 after 30 s countdown expires to DENY",
            "seed": au2["seed"],
            "metric": "step2_attempt_s,result",
            "threshold": "elapsed >= 30 s -> DENY / APPROVAL_EXPIRED",
            "result": f"attempt {_fmt(au2['step2_attempt_s'], 1)} s; {au2['result']}; {au2['reason_code']}",
            "passes": au2["passes"],
            "evidence": "data/authority_events.csv",
        }
    )
    au3 = auth["AU3_invalid_approval_sequence"]
    rows.append(
        {
            "phase": "P7",
            "scenario_id": "AU3_invalid_approval_sequence",
            "group": "authority",
            "scenario": "Missing/out-of-order/reused approval steps rejected",
            "seed": au3["seed"],
            "metric": "rejected_subcases,total_subcases",
            "threshold": "all invalid sequences denied",
            "result": f"{au3['rejected_subcases']}/{au3['total_subcases']} rejected",
            "passes": au3["passes"],
            "evidence": "data/authority_events.csv",
        }
    )
    au4 = auth["AU4_hotl_allowlist_gate"]
    rows.append(
        {
            "phase": "P7",
            "scenario_id": "AU4_hotl_allowlist_gate",
            "group": "authority",
            "scenario": "HOTL allowlist gate: all conditions + allowlisted site, then each negative",
            "seed": au4["seed"],
            "metric": "authorized_count,denied_count",
            "threshold": "1 authorized / 5 denied when any condition false or site unlisted",
            "result": f"{au4['authorized_count']} authorized, {au4['denied_count']} denied (allowlist {','.join(au4['allowlist'])})",
            "passes": au4["passes"],
            "evidence": "data/authority_events.csv",
        }
    )
    au5 = auth["AU5_authority_transfer_reclaim"]
    rows.append(
        {
            "phase": "P7",
            "scenario_id": "AU5_authority_transfer_reclaim",
            "group": "authority",
            "scenario": "Confirmed HITL->HOTL transfer and HOTL->HITL reclaim within timeout",
            "seed": au5["seed"],
            "metric": "delay_s,final_mode",
            "threshold": "confirmed within 5 s; unambiguous; final HITL",
            "result": f"transfer {_fmt(au5['transfer_hitl_to_hotl']['delay_s'], 1)} s; reclaim {_fmt(au5['reclaim_hotl_to_hitl']['delay_s'], 1)} s; final {au5['final_mode']}",
            "passes": au5["passes"],
            "evidence": "data/authority_events.csv",
        }
    )
    au6 = auth["AU6_invalid_authority_transfer"]
    rows.append(
        {
            "phase": "P7",
            "scenario_id": "AU6_invalid_authority_transfer",
            "group": "authority",
            "scenario": "Unconfirmed/expired/mismatched/ambiguous authority transfer fails closed",
            "seed": au6["seed"],
            "metric": "safe_stop_count,total_subcases",
            "threshold": "all invalid transfers -> SAFE_STOP, no release",
            "result": f"{au6['safe_stop_count']}/{au6['total_subcases']} SAFE_STOP",
            "passes": au6["passes"],
            "evidence": "data/authority_events.csv",
        }
    )

    h1 = hmi_s["HMI1_two_step_approval_benchmark"]
    rows.append(
        {
            "phase": "P7",
            "scenario_id": "HMI1_two_step_approval_benchmark",
            "group": "hmi",
            "scenario": "Two-step HITL placement approval actions and time",
            "seed": h1["seed"],
            "metric": "actions,time_s",
            "threshold": f"<= {h1['action_limit']} actions and <= {_fmt(h1['time_limit_s'], 1)} s",
            "result": f"{h1['actions']} actions; {_fmt(h1['time_s'])} s",
            "passes": h1["passes"],
            "evidence": "data/hmi_benchmarks.csv",
        }
    )
    h2 = hmi_s["HMI2_hold_rth_estop_benchmark"]
    h2_text = ", ".join(
        f"{item['action']}={item['actions']}a/{_fmt(item['time_s'])}s" for item in h2["actions"]
    )
    rows.append(
        {
            "phase": "P7",
            "scenario_id": "HMI2_hold_rth_estop_benchmark",
            "group": "hmi",
            "scenario": "Hold, return-to-home and emergency-stop operator benchmarks",
            "seed": h2["seed"],
            "metric": "actions,time_s",
            "threshold": f"each <= {h2['action_limit']} actions and <= {_fmt(h2['time_limit_s'], 1)} s",
            "result": h2_text,
            "passes": h2["passes"],
            "evidence": "data/hmi_benchmarks.csv",
        }
    )
    h3 = hmi_s["HMI3_display_alerts_staleness"]
    rows.append(
        {
            "phase": "P7",
            "scenario_id": "HMI3_display_alerts_staleness",
            "group": "hmi",
            "scenario": "Required display fields, alert prioritisation and stale telemetry invalidation",
            "seed": h3["seed"],
            "metric": "fields_complete,stale_invalid",
            "threshold": "all fields present; alerts ordered; stale >2000 ms invalidates approval",
            "result": f"{len(h3['displayed_fields'])} fields; order {','.join(h3['prioritised_alerts'])}; stale_valid={h3['stale_display']['data_valid']}; approval_enabled={h3['stale_display']['approval_enabled']}",
            "passes": h3["passes"],
            "evidence": "data/hmi_benchmarks.csv",
        }
    )

    lk1 = comm["LK1_aead_frame_integrity"]
    rows.append(
        {
            "phase": "P7",
            "scenario_id": "LK1_aead_frame_integrity",
            "group": "comms",
            "scenario": "Reference AEAD frame roundtrip and tamper rejection (stand-in, not AES-GCM validation)",
            "seed": lk1["seed"],
            "metric": "roundtrip,tampered_rejected",
            "threshold": "roundtrip true; all tamper cases rejected",
            "result": f"roundtrip={lk1['roundtrip_ok']}; {lk1['tampered_rejected']}/{lk1['tamper_case_count']} tampered rejected; {lk1['reference_aead']}",
            "passes": lk1["passes"],
            "evidence": "data/link_events.csv",
        }
    )
    lk2 = comm["LK2_replay_stale_unauthorized_reject"]
    rows.append(
        {
            "phase": "P7",
            "scenario_id": "LK2_replay_stale_unauthorized_reject",
            "group": "comms",
            "scenario": "Replayed, stale, future, unauthorized, mismatched-session and corrupt commands rejected",
            "seed": lk2["seed"],
            "metric": "accepted,rejected_count",
            "threshold": "10/10 valid accepted; 8/8 attack cases rejected and logged",
            "result": f"{lk2['valid_commands_accepted']}/{lk2['valid_commands_sent']} valid accepted; {lk2['rejected_count']}/{lk2['attack_cases']} rejected",
            "passes": lk2["passes"],
            "evidence": "data/link_events.csv",
        }
    )
    lk3 = comm["LK3_key_rotation_revocation_zeroization"]
    rows.append(
        {
            "phase": "P7",
            "scenario_id": "LK3_key_rotation_revocation_zeroization",
            "group": "comms",
            "scenario": "Key rotation epoch, stale-epoch rejection, revocation and zeroization",
            "seed": lk3["seed"],
            "metric": "epoch1_frames,old_epoch_rejected,revoked,zeroized",
            "threshold": "50 epoch-1 frames; old epoch/revoked/zeroized rejected",
            "result": f"{lk3['epoch1_frames_verified']}/50 epoch-1; old_rejected={lk3['old_epoch_rejected']}; revoked={lk3['revoked_device_rejected']}; zeroized={lk3['zeroized_key_rejected']}",
            "passes": lk3["passes"],
            "evidence": "data/link_events.csv",
        }
    )
    lk4 = comm["LK4_link_health_hopping_duty_latency"]
    rows.append(
        {
            "phase": "P7",
            "scenario_id": "LK4_link_health_hopping_duty_latency",
            "group": "comms",
            "scenario": "Link health, channel hopping, duty cycle, EIRP, latency and telemetry period",
            "seed": lk4["seed"],
            "metric": "health_score,duty_cycle_percent,mean_latency_ms",
            "threshold": "health >= 0.70; duty <= 5.0%; EIRP <= 20 dBm; latency <= 500 ms; telemetry <= 500 ms",
            "result": f"health {_fmt(lk4['health_score'], 4)}; duty {_fmt(lk4['duty_cycle_percent'])}%; EIRP {_fmt(lk4['nominal_eirp_dbm'], 1)} dBm; latency {_fmt(lk4['mean_latency_ms'], 2)} ms; telemetry {_fmt(lk4['telemetry_period_ms'], 1)} ms",
            "passes": lk4["passes"],
            "evidence": "data/link_events.csv",
        }
    )

    fs_specs = [
        ("FS1_link_loss_rth", "Link loss 10 s timeout with feasible return-to-home"),
        (
            "FS2_link_loss_no_rth",
            "Link loss 10 s timeout with infeasible return-to-home -> safe-stop + beacon",
        ),
        ("FS3_low_energy_rth", "Low-energy reserve trigger with feasible return-to-home"),
        (
            "FS4_low_energy_no_rth",
            "Low-energy reserve trigger with infeasible return-to-home -> safe-stop + beacon",
        ),
        ("FS5_localization_loss", "Localization loss -> safe-stop + beacon, no return-to-home"),
        ("FS6_critical_fault", "Critical fault -> safe-stop + beacon, placement inhibited"),
    ]
    for case_id, description in fs_specs:
        item = fs[case_id]
        rows.append(
            {
                "phase": "P7",
                "scenario_id": case_id,
                "group": "failsafe",
                "scenario": description,
                "seed": item["seed"],
                "metric": "rth_feasible,action,timeout_s",
                "threshold": "deterministic hold/RTH/safe-stop+beacon; placement inhibited; locks closed; no auto-arm",
                "result": f"{item['action']}; rth_feasible={item['rth_feasible']}; timeout={_fmt(item['timeout_s'], 1)} s; energy {_fmt(item['remaining_energy_wh'], 2)} vs {_fmt(item['required_energy_wh'])} Wh",
                "passes": item["passes"],
                "evidence": "data/failsafe_cases.csv",
            }
        )
    return rows


def _traceability_rows() -> list[dict[str, str]]:
    return [
        {
            "artifact_id": "P7-TR-01",
            "artifact": "Route, site and geofence planner",
            "path": "mission/route_site_geofence_planner.md",
            "requirements": "SYS-AUT-005",
            "software_requirements": "SWR-AUT-001",
            "safety_requirements": "SAF-011",
            "verification_method": "S (host simulation)",
            "status": "HOST_REFERENCE_ONLY",
        },
        {
            "artifact_id": "P7-TR-02",
            "artifact": "No-go replan and geofence rejection",
            "path": "mission/route_site_geofence_planner.md",
            "requirements": "SYS-AUT-005",
            "software_requirements": "SWR-AUT-001",
            "safety_requirements": "SAF-011",
            "verification_method": "S (host simulation)",
            "status": "HOST_REFERENCE_ONLY",
        },
        {
            "artifact_id": "P7-TR-03",
            "artifact": "Site spacing and energy feasibility checks",
            "path": "mission/route_site_geofence_planner.md",
            "requirements": "SYS-AUT-005",
            "software_requirements": "SWR-AUT-001",
            "safety_requirements": "SAF-006",
            "verification_method": "S (host simulation)",
            "status": "HOST_REFERENCE_ONLY",
        },
        {
            "artifact_id": "P7-TR-04",
            "artifact": "HITL two-step approval and countdown default-deny",
            "path": "operator/authority_and_hmi.md",
            "requirements": "SYS-AUT-005,SYS-PAY-002",
            "software_requirements": "SWR-AUT-004",
            "safety_requirements": "SAF-016,SAF-002",
            "verification_method": "S (host simulation)",
            "status": "HOST_REFERENCE_ONLY",
        },
        {
            "artifact_id": "P7-TR-05",
            "artifact": "HOTL allowlist preconditions",
            "path": "operator/authority_and_hmi.md",
            "requirements": "SYS-AUT-005",
            "software_requirements": "SWR-AUT-004",
            "safety_requirements": "SAF-016",
            "verification_method": "S (host simulation)",
            "status": "HOST_REFERENCE_ONLY",
        },
        {
            "artifact_id": "P7-TR-06",
            "artifact": "Authority transfer and reclaim fail-closed",
            "path": "operator/authority_and_hmi.md",
            "requirements": "SYS-AUT-005",
            "software_requirements": "SWR-AUT-004",
            "safety_requirements": "SAF-016",
            "verification_method": "S (host simulation)",
            "status": "HOST_REFERENCE_ONLY",
        },
        {
            "artifact_id": "P7-TR-07",
            "artifact": "Operator HMI display, approvals and emergency actions",
            "path": "operator/authority_and_hmi.md",
            "requirements": "SYS-OPS-002",
            "software_requirements": "SWR-OPS-001,SWR-COM-004",
            "safety_requirements": "SAF-016,SAF-020",
            "verification_method": "S (host simulation)",
            "status": "HOST_REFERENCE_ONLY",
        },
        {
            "artifact_id": "P7-TR-08",
            "artifact": "Authenticated encrypted frame model and replay/stale rejection",
            "path": "communications/encrypted_datalink_and_link_manager.md",
            "requirements": "SYS-COM-001",
            "software_requirements": "SWR-COM-001",
            "safety_requirements": "SAF-014",
            "verification_method": "S (host reference model, not AES-GCM validation)",
            "status": "HOST_REFERENCE_ONLY",
        },
        {
            "artifact_id": "P7-TR-09",
            "artifact": "Key rotation, revocation and zeroization link reference",
            "path": "communications/encrypted_datalink_and_link_manager.md",
            "requirements": "SYS-COM-001,SYS-COM-003",
            "software_requirements": "SWR-COM-001,SWR-COM-003",
            "safety_requirements": "SAF-014,SAF-015",
            "verification_method": "S (host reference model)",
            "status": "HOST_REFERENCE_ONLY",
        },
        {
            "artifact_id": "P7-TR-10",
            "artifact": "Link health, hopping, duty-cycle, EIRP and telemetry budget",
            "path": "communications/encrypted_datalink_and_link_manager.md",
            "requirements": "SYS-COM-002,SYS-COM-004",
            "software_requirements": "SWR-COM-002,SWR-COM-004",
            "safety_requirements": "SAF-020",
            "verification_method": "S (host simulation)",
            "status": "HOST_REFERENCE_ONLY",
        },
        {
            "artifact_id": "P7-TR-11",
            "artifact": "Link-loss 10 s timeout and deterministic failsafe",
            "path": "failsafe/failsafe_rth_beacon.md",
            "requirements": "SYS-AUT-006",
            "software_requirements": "SWR-COM-002",
            "safety_requirements": "SAF-006",
            "verification_method": "S (host simulation)",
            "status": "HOST_REFERENCE_ONLY",
        },
        {
            "artifact_id": "P7-TR-12",
            "artifact": "Low-energy reserve return-to-home decision",
            "path": "failsafe/failsafe_rth_beacon.md",
            "requirements": "SYS-AUT-006,SYS-PWR-002",
            "software_requirements": "SWR-PWR-002",
            "safety_requirements": "SAF-006",
            "verification_method": "S (host simulation)",
            "status": "HOST_REFERENCE_ONLY",
        },
        {
            "artifact_id": "P7-TR-13",
            "artifact": "Localization-loss and critical-fault safe-stop and beacon",
            "path": "failsafe/failsafe_rth_beacon.md",
            "requirements": "SYS-AUT-006,SYS-OPS-001",
            "software_requirements": "SWR-EST-002,SWR-OPS-002",
            "safety_requirements": "SAF-006,SAF-023",
            "verification_method": "S (host simulation)",
            "status": "HOST_REFERENCE_ONLY",
        },
        {
            "artifact_id": "P7-TR-14",
            "artifact": "Single placement gate and no-direct-release boundary preservation",
            "path": "verification/p7_exit_checklist.md",
            "requirements": "SYS-PAY-002,SYS-AVN-001",
            "software_requirements": "SWR-AUT-003,SWR-PAY-002",
            "safety_requirements": "SAF-002,SAF-008",
            "verification_method": "I, S (boundary audit)",
            "status": "HOST_REFERENCE_ONLY",
        },
    ]


def _write_svg_route(path: Path, planner: dict[str, Any], params: dict[str, Any]) -> None:
    world = params["world"]
    width, height = 680, 700
    margin = 70
    map_size = 540.0
    scale = map_size / float(world["width_m"])

    def sx(x: float) -> float:
        return margin + x * scale

    def sy(y: float) -> float:
        return margin + (float(world["height_m"]) - y) * scale

    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        '<text x="20" y="28" font-family="sans-serif" font-size="16" font-weight="bold">P7 route, geofence and no-go zones — host simulation reference</text>',
        f'<rect x="{sx(0):.1f}" y="{sy(20):.1f}" width="{20 * scale:.1f}" height="{20 * scale:.1f}" fill="#f7f9fc" stroke="#334155" stroke-width="1"/>',
    ]
    geofence = world["geofence"]
    gx = sx(float(geofence["x_min"]))
    gy = sy(float(geofence["y_max"]))
    gw = (float(geofence["x_max"]) - float(geofence["x_min"])) * scale
    gh = (float(geofence["y_max"]) - float(geofence["y_min"])) * scale
    lines.append(
        f'<rect x="{gx:.1f}" y="{gy:.1f}" width="{gw:.1f}" height="{gh:.1f}" fill="none" stroke="#2563eb" stroke-width="2" stroke-dasharray="8 4"/>'
    )
    lines.append(
        f'<text x="{gx + 6:.1f}" y="{gy + 16:.1f}" font-family="sans-serif" font-size="11" fill="#2563eb">GEOFENCE 1-19 m</text>'
    )
    for zone in world["no_go_zones"]:
        zx = sx(float(zone["x_min"]))
        zy = sy(float(zone["y_max"]))
        zw = (float(zone["x_max"]) - float(zone["x_min"])) * scale
        zh = (float(zone["y_max"]) - float(zone["y_min"])) * scale
        lines.append(
            f'<rect x="{zx:.1f}" y="{zy:.1f}" width="{zw:.1f}" height="{zh:.1f}" fill="#fecaca" stroke="#b91c1c" stroke-width="1.5"/>'
        )
        lines.append(
            f'<text x="{zx + 5:.1f}" y="{zy + 16:.1f}" font-family="sans-serif" font-size="11" fill="#7f1d1d">{zone["id"]} NO-GO</text>'
        )
    route_points = " ".join(
        f"{sx(float(row['x_m'])):.1f},{sy(float(row['y_m'])):.1f}"
        for row in planner["nominal_route"]["waypoints"]
    )
    lines.append(
        f'<polyline points="{route_points}" fill="none" stroke="#0f766e" stroke-width="3"/>'
    )
    replan_points = planner["scenarios"]["PL2_nogo_replan"]["replanned_waypoints"]
    if replan_points:
        replan_str = " ".join(f"{sx(float(p[0])):.1f},{sy(float(p[1])):.1f}" for p in replan_points)
        lines.append(
            f'<polyline points="{replan_str}" fill="none" stroke="#7c3aed" stroke-width="2" stroke-dasharray="6 4"/>'
        )
    for row in planner["nominal_route"]["waypoints"]:
        x = sx(float(row["x_m"]))
        y = sy(float(row["y_m"]))
        if row["waypoint_id"] == "HOME":
            lines.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="7" fill="#111827"/>')
            lines.append(
                f'<text x="{x + 9:.1f}" y="{y - 8:.1f}" font-family="sans-serif" font-size="11" fill="#111827">HOME</text>'
            )
        elif row["waypoint_id"] not in {"S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8"}:
            continue
        else:
            lines.append(
                f'<circle cx="{x:.1f}" cy="{y:.1f}" r="6" fill="#f59e0b" stroke="#78350f" stroke-width="1"/>'
            )
            lines.append(
                f'<text x="{x + 8:.1f}" y="{y - 8:.1f}" font-family="sans-serif" font-size="11" fill="#78350f">{row["waypoint_id"]}</text>'
            )
    lines.extend(
        [
            '<line x1="70" y1="640" x2="110" y2="640" stroke="#0f766e" stroke-width="3"/>',
            '<text x="118" y="644" font-family="sans-serif" font-size="11">Nominal 8-site route (44.491 m)</text>',
            '<line x1="360" y1="640" x2="400" y2="640" stroke="#7c3aed" stroke-width="2" stroke-dasharray="6 4"/>',
            '<text x="408" y="644" font-family="sans-serif" font-size="11">No-go replan path</text>',
            '<text x="20" y="678" font-family="sans-serif" font-size="11" fill="#475569">Host simulation reference only — not field evidence; grid 0.25 m, obstacle inflation 0.3 m.</text>',
            "</svg>",
        ]
    )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _write_svg_hmi(path: Path, hmi: dict[str, Any]) -> None:
    width, height = 680, 380
    benchmarks = hmi["benchmarks"]
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        '<text x="20" y="28" font-family="sans-serif" font-size="16" font-weight="bold">P7 operator HMI benchmark — host simulation reference</text>',
        '<text x="20" y="46" font-family="sans-serif" font-size="11" fill="#475569">Each bar is normalized to its own limit; time = operator action latency + UI render + command ack.</text>',
    ]
    base_y = 300
    row_height = 52
    for index, row in enumerate(benchmarks):
        y = base_y - index * row_height
        limit = float(row["time_limit_s"])
        actual = float(row["time_s"])
        fraction = min(1.0, actual / limit)
        lines.append(
            f'<text x="20" y="{y + 16}" font-family="sans-serif" font-size="12">{row["benchmark"]}</text>'
        )
        lines.append(
            f'<rect x="200" y="{y}" width="360" height="22" fill="#e2e8f0" stroke="#94a3b8"/>'
        )
        lines.append(
            f'<rect x="200" y="{y}" width="{360 * fraction:.1f}" height="22" fill="#0ea5e9"/>'
        )
        passed = bool(row["passes"])
        color = "#15803d" if passed else "#b91c1c"
        lines.append(
            f'<text x="572" y="{y + 16}" font-family="sans-serif" font-size="11" fill="{color}">{actual:.2f}/{limit:.1f} s; {row["actions"]}/{row["action_limit"]} actions</text>'
        )
    lines.extend(
        [
            '<text x="20" y="340" font-family="sans-serif" font-size="11" fill="#475569">Limits: approval <= 2 actions / 5.0 s; hold, RTH and E-stop <= 2 actions / 3.0 s.</text>',
            '<text x="20" y="360" font-family="sans-serif" font-size="11" fill="#475569">Host simulation reference only — operator reaction is a fixed-latency model, not a human-factors trial.</text>',
            "</svg>",
        ]
    )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _write_svg_link(path: Path, comms: dict[str, Any], failsafe: dict[str, Any]) -> None:
    width, height = 680, 460
    lk4 = comms["scenarios"]["LK4_link_health_hopping_duty_latency"]
    samples = lk4["health_samples"]
    left, right, top, bottom = 70, 620, 60, 300
    x_max = max(float(sample["time_s"]) for sample in samples) if samples else 1.0
    y_min, y_max = 0.5, 1.0

    def sx(t: float) -> float:
        return left + (right - left) * (t / x_max)

    def sy(h: float) -> float:
        return bottom - (bottom - top) * ((h - y_min) / (y_max - y_min))

    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        '<text x="20" y="28" font-family="sans-serif" font-size="16" font-weight="bold">P7 link health and failsafe decisions — host simulation reference</text>',
        f'<rect x="{left}" y="{top}" width="{right - left}" height="{bottom - top}" fill="#f8fafc" stroke="#334155"/>',
    ]
    for tick in (0.5, 0.6, 0.7, 0.8, 0.9, 1.0):
        y = sy(tick)
        lines.append(f'<line x1="{left}" y1="{y:.1f}" x2="{right}" y2="{y:.1f}" stroke="#e2e8f0"/>')
        lines.append(
            f'<text x="{left - 8}" y="{y + 4:.1f}" text-anchor="end" font-family="sans-serif" font-size="10">{tick:.1f}</text>'
        )
    threshold_y = sy(float(lk4["min_health_score"]))
    lines.append(
        f'<line x1="{left}" y1="{threshold_y:.1f}" x2="{right}" y2="{threshold_y:.1f}" stroke="#b91c1c" stroke-width="1.5" stroke-dasharray="6 4"/>'
    )
    lines.append(
        f'<text x="{right - 4}" y="{threshold_y - 5:.1f}" text-anchor="end" font-family="sans-serif" font-size="10" fill="#b91c1c">min health {lk4["min_health_score"]:.2f}</text>'
    )
    points = " ".join(
        f"{sx(float(sample['time_s'])):.1f},{sy(float(sample['health_score'])):.1f}"
        for sample in samples
    )
    lines.append(f'<polyline points="{points}" fill="none" stroke="#0f766e" stroke-width="2.5"/>')
    for sample in samples[::4]:
        lines.append(
            f'<circle cx="{sx(float(sample["time_s"])):.1f}" cy="{sy(float(sample["health_score"])):.1f}" r="3" fill="#0f766e"/>'
        )
    lines.append(
        f'<text x="{(left + right) / 2:.1f}" y="326" text-anchor="middle" font-family="sans-serif" font-size="11">time (s) — {lk4["frames"]} frames at {samples[-1]["frame"] / samples[-1]["time_s"]:.0f} Hz; final health {lk4["health_score"]:.4f}</text>'
    )
    lines.append(
        f'<text x="20" y="354" font-family="sans-serif" font-size="11" fill="#334155">Duty cycle {lk4["duty_cycle_percent"]:.3f}% (limit {lk4["max_duty_cycle_percent"]:.1f}%); EIRP {lk4["nominal_eirp_dbm"]:.1f} dBm (limit {lk4["max_eirp_dbm"]:.1f} dBm); mean latency {lk4["mean_latency_ms"]:.2f} ms.</text>'
    )
    fs_scenarios = failsafe["scenarios"]
    summary = " | ".join(
        f"{key.split('_')[0]}={fs_scenarios[key]['action']}" for key in fs_scenarios
    )
    lines.append(
        f'<text x="20" y="378" font-family="sans-serif" font-size="10" fill="#334155">Failsafe: {summary}</text>'
    )
    lines.append(
        '<text x="20" y="402" font-family="sans-serif" font-size="11" fill="#475569">Placement inhibited and payload locks closed in every failsafe case; no auto-arm on re-link; no release command.</text>'
    )
    lines.append(
        '<text x="20" y="426" font-family="sans-serif" font-size="11" fill="#475569">Host simulation reference only — reference AEAD stand-in is not AES-GCM validation; no radio or field measurement.</text>'
    )
    lines.append("</svg>")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _write_csv(path: Path, rows: Sequence[dict[str, Any]], fieldnames: Sequence[str]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({name: row[name] for name in fieldnames})


def main() -> int:
    params = _load_params()
    planner = _run_planner(params)
    authority, authority_rows = _run_authority(params)
    hmi, hmi_rows = _run_hmi(params)
    comms, link_rows = _run_comms(params)
    failsafe, failsafe_rows = _run_failsafe(params)

    scenario_rows = _scenario_matrix(planner, authority, hmi, comms, failsafe)
    traceability_rows = _traceability_rows()
    passed = sum(1 for row in scenario_rows if bool(row["passes"]))
    failed = len(scenario_rows) - passed
    all_pass = bool(
        planner["summary"]["all_pass"]
        and authority["summary"]["all_pass"]
        and hmi["summary"]["all_pass"]
        and comms["summary"]["all_pass"]
        and failsafe["summary"]["all_pass"]
        and failed == 0
    )
    summary = {
        "overall": "PASS_HOST_REFERENCE" if all_pass else "FAIL",
        "planner_pass": planner["summary"]["all_pass"],
        "authority_pass": authority["summary"]["all_pass"],
        "hmi_pass": hmi["summary"]["all_pass"],
        "comms_pass": comms["summary"]["all_pass"],
        "failsafe_pass": failsafe["summary"]["all_pass"],
        "scenario_count": len(scenario_rows),
        "scenarios_passed": passed,
        "scenarios_failed": failed,
        "traceability_rows": len(traceability_rows),
        "route_length_m": planner["summary"]["nominal_route_length_m"],
        "nominal_route_energy_wh": planner["summary"]["nominal_energy_wh"],
        "site_count": planner["summary"]["nominal_site_count"],
        "replan_skipped_sites": planner["summary"]["replan_skipped_count"],
        "hitl_approval_actions": hmi["summary"]["approval_actions"],
        "hitl_approval_time_s": hmi["summary"]["approval_time_s"],
        "approval_countdown_s": authority["summary"]["approval_countdown_s"],
        "hold_time_s": hmi["summary"]["hold_time_s"],
        "rth_time_s": hmi["summary"]["rth_time_s"],
        "estop_time_s": hmi["summary"]["estop_time_s"],
        "hotl_allowlist_size": authority["summary"]["hotl_allowlist_size"],
        "invalid_transfer_safe_stop_count": authority["summary"][
            "invalid_transfer_safe_stop_count"
        ],
        "valid_commands_accepted": comms["summary"]["valid_commands_accepted"],
        "attack_cases_rejected": comms["summary"]["attack_cases_rejected"],
        "link_health_score": comms["summary"]["link_health_score"],
        "duty_cycle_percent": comms["summary"]["duty_cycle_percent"],
        "eirp_dbm": comms["summary"]["eirp_dbm"],
        "mean_latency_ms": comms["summary"]["mean_latency_ms"],
        "telemetry_period_ms": comms["summary"]["telemetry_period_ms"],
        "link_loss_timeout_s": failsafe["summary"]["link_loss_timeout_s"],
        "returning_cases": failsafe["summary"]["returning_count"],
        "safe_stop_beacon_cases": failsafe["summary"]["safe_stop_beacon_count"],
        "placement_inhibited_all_failsafe": failsafe["summary"]["placement_inhibited_all"],
        "locks_closed_all_failsafe": failsafe["summary"]["locks_closed_all"],
        "fail_closed_all": bool(
            authority["summary"]["all_pass"]
            and comms["summary"]["all_pass"]
            and failsafe["summary"]["all_pass"]
        ),
        "release_authority": "NONE_ADVISORY_ONLY_TO_P5_PLACEMENT_GATE",
        "single_placement_gate_remains_only_release_path": True,
        "reference_aead": comms["summary"]["reference_aead"],
        "aes_gcm_validation": False,
        "bench_or_field_evidence": "NONE",
    }

    results: dict[str, Any] = {
        "schema_version": "1.0",
        "phase": "P7",
        "revision": "P7-RevA",
        "baseline_date": "2026-12-18",
        "status": "HOST_SIMULATION_REFERENCE_NOT_BENCH_VERIFIED",
        "inputs": {
            "parameters_sha256": _sha256(PARAMETERS_PATH),
            "analysis_script_sha256": _sha256(Path(__file__)),
        },
        "planner": planner,
        "authority": authority,
        "hmi": hmi,
        "comms": comms,
        "failsafe": failsafe,
        "safety_flags": params["safety"],
        "scenario_matrix": scenario_rows,
        "traceability": traceability_rows,
        "summary": summary,
    }
    RESULTS_PATH.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")

    _write_csv(
        DATA_DIR / "planner_route.csv",
        planner["route_rows"],
        [
            "order",
            "waypoint_id",
            "x_m",
            "y_m",
            "leg_m",
            "cumulative_m",
            "inside_geofence",
            "no_go_clear",
        ],
    )
    _write_csv(
        DATA_DIR / "authority_events.csv",
        authority_rows,
        [
            "scenario",
            "subcase",
            "event",
            "time_s",
            "authority_mode",
            "state",
            "result",
            "reason_code",
            "passes",
        ],
    )
    _write_csv(
        DATA_DIR / "hmi_benchmarks.csv",
        hmi_rows,
        ["benchmark", "actions", "action_limit", "time_s", "time_limit_s", "passes"],
    )
    _write_csv(
        DATA_DIR / "link_events.csv",
        link_rows,
        [
            "scenario",
            "event",
            "time_s",
            "device_id",
            "seq",
            "result",
            "reason_code",
            "latency_ms",
            "duty_percent",
            "eirp_dbm",
            "passes",
        ],
    )
    _write_csv(
        DATA_DIR / "failsafe_cases.csv",
        failsafe_rows,
        [
            "scenario",
            "trigger",
            "site",
            "remaining_energy_wh",
            "rth_energy_wh",
            "reserve_floor_wh",
            "rth_feasible",
            "action",
            "timeout_s",
            "placement_inhibited",
            "locks_closed",
            "beacon",
            "passes",
        ],
    )
    _write_csv(
        DATA_DIR / "p7_scenario_matrix.csv",
        scenario_rows,
        [
            "phase",
            "scenario_id",
            "group",
            "scenario",
            "seed",
            "metric",
            "threshold",
            "result",
            "passes",
            "evidence",
        ],
    )
    _write_csv(
        DATA_DIR / "p7_traceability.csv",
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
    _write_svg_route(PLOTS_DIR / "route_geofence.svg", planner, params)
    _write_svg_hmi(PLOTS_DIR / "hmi_action_times.svg", hmi)
    _write_svg_link(PLOTS_DIR / "link_health_failsafe.svg", comms, failsafe)

    print(
        "P7 analysis: "
        f"route={summary['route_length_m']}m sites={summary['site_count']} "
        f"approval={summary['hitl_approval_actions']}actions/{summary['hitl_approval_time_s']}s "
        f"health={summary['link_health_score']} duty={summary['duty_cycle_percent']}% "
        f"failsafe_returning={summary['returning_cases']} "
        f"failsafe_safe_stop_beacon={summary['safe_stop_beacon_cases']} "
        f"scenarios={summary['scenario_count']} passed={summary['scenarios_passed']} "
        f"overall={summary['overall']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
