#!/usr/bin/env python3
"""Validate the P7 mission autonomy, operator station, communications and failsafe baseline."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
P7 = Path("07-mission-comms-and-hmi")
DATA = P7 / "data"
PLOTS = P7 / "plots"

REQUIRED_FILES: tuple[str, ...] = (
    f"{P7}/README.md",
    f"{P7}/mission/route_site_geofence_planner.md",
    f"{P7}/operator/authority_and_hmi.md",
    f"{P7}/communications/encrypted_datalink_and_link_manager.md",
    f"{P7}/failsafe/failsafe_rth_beacon.md",
    f"{P7}/simulation/scenario_matrix_and_limitations.md",
    f"{P7}/verification/p7_exit_checklist.md",
    f"{P7}/analysis/run_p7_analysis.py",
    f"{P7}/data/mission_parameters.json",
    f"{P7}/data/p7_analysis_results.json",
    f"{P7}/data/planner_route.csv",
    f"{P7}/data/authority_events.csv",
    f"{P7}/data/hmi_benchmarks.csv",
    f"{P7}/data/link_events.csv",
    f"{P7}/data/failsafe_cases.csv",
    f"{P7}/data/p7_scenario_matrix.csv",
    f"{P7}/data/p7_traceability.csv",
    f"{P7}/plots/route_geofence.svg",
    f"{P7}/plots/hmi_action_times.svg",
    f"{P7}/plots/link_health_failsafe.svg",
    "12-results-and-evidence/p7/p7_verification_summary.md",
)

REQUIRED_HEADINGS: dict[str, tuple[str, ...]] = {
    f"{P7}/README.md": (
        "## 1. Summary",
        "## 3. Deliverables",
        "## 4. Key results",
        "## 6. Honesty rule",
    ),
    f"{P7}/mission/route_site_geofence_planner.md": (
        "## 1. Scope and authority boundary",
        "## 2. Inputs and planning rules",
        "## 3. Scenario results",
        "## 4. Integration and limitations",
    ),
    f"{P7}/operator/authority_and_hmi.md": (
        "## 1. Authority modes and default-deny",
        "## 2. HITL, HOTL and transfer scenarios",
        "## 3. Operator HMI requirements and benchmarks",
        "## 4. Integration, boundary and limitations",
    ),
    f"{P7}/communications/encrypted_datalink_and_link_manager.md": (
        "## 1. Scope and boundary",
        "## 2. Frame and reference AEAD stand-in",
        "## 3. Replay, key lifecycle and link-manager results",
        "## 4. Link health, duty cycle and latency",
        "## 5. Limitations and not-executed scope",
    ),
    f"{P7}/failsafe/failsafe_rth_beacon.md": (
        "## 1. Triggers and decision rules",
        "## 2. Scenario results",
        "## 3. Integration with P5, P6 and the operator station",
        "## 4. Limitations and not-executed scope",
    ),
    f"{P7}/simulation/scenario_matrix_and_limitations.md": (
        "## 1. Determinism and provenance",
        "## 2. Scenario matrix (25 rows)",
        "## 3. Generated outputs",
        "## 4. Limitations",
        "## 5. Reproduce",
    ),
    f"{P7}/verification/p7_exit_checklist.md": (
        "## 1. Exit criteria",
        "## 2. P7 deliverables",
        "## 3. Safety boundary checks",
        "## 5. Gate recommendation",
    ),
    "12-results-and-evidence/p7/p7_verification_summary.md": (
        "## 1. Executed commands and results",
        "## 2. Key computed results",
        "## 3. Not executed",
        "## 4. P7 test inventory (18 tests)",
        "## 5. Limitations and open items",
    ),
}

REQUIRED_PHRASES: dict[str, tuple[str, ...]] = {
    f"{P7}/README.md": (
        "host simulation",
        "not executed",
        "no bench",
        "advisory",
        "single placement gate",
        "fail-closed",
    ),
    f"{P7}/mission/route_site_geofence_planner.md": (
        "host-simulation",
        "not executed",
        "no bench",
        "fail-closed",
    ),
    f"{P7}/operator/authority_and_hmi.md": (
        "host-simulation",
        "not a human-factors",
        "no bench",
        "single placement gate",
        "no direct release authority",
    ),
    f"{P7}/communications/encrypted_datalink_and_link_manager.md": (
        "reference aead stand-in",
        "not aes-256-gcm",
        "no bench",
        "no direct release authority",
    ),
    f"{P7}/failsafe/failsafe_rth_beacon.md": (
        "host-simulation",
        "not executed",
        "no bench",
        "single placement gate",
    ),
    f"{P7}/simulation/scenario_matrix_and_limitations.md": (
        "host-simulation",
        "not a radio",
        "not executed",
        "no bench",
        "not aes-256-gcm",
    ),
    f"{P7}/verification/p7_exit_checklist.md": (
        "self-assessed pass",
        "certification",
        "not executed",
    ),
    "12-results-and-evidence/p7/p7_verification_summary.md": (
        "host-simulation",
        "not executed",
        "no bench",
        "not aes-256-gcm",
    ),
}

BACKTICK_RE = re.compile(r"(?<!`)`([^`\n]+)`(?!`)")
FORBIDDEN_IDENTIFIER_RE = re.compile(
    r"(?:^|[._-])(mine|landmine|pyro|pyrotechnic|explosive|incendiary|weapon|effector|"
    r"targeting|engagement|munition|warhead|camo|camouflage|stealth|covert)(?:[._-]|$)",
    re.IGNORECASE,
)

PLANNER_COLUMNS = [
    "order",
    "waypoint_id",
    "x_m",
    "y_m",
    "leg_m",
    "cumulative_m",
    "inside_geofence",
    "no_go_clear",
]
AUTHORITY_COLUMNS = [
    "scenario",
    "subcase",
    "event",
    "time_s",
    "authority_mode",
    "state",
    "result",
    "reason_code",
    "passes",
]
HMI_COLUMNS = ["benchmark", "actions", "action_limit", "time_s", "time_limit_s", "passes"]
LINK_COLUMNS = [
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
]
FAILSAFE_COLUMNS = [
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
]
MATRIX_COLUMNS = [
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
]
TRACE_COLUMNS = [
    "artifact_id",
    "artifact",
    "path",
    "requirements",
    "software_requirements",
    "safety_requirements",
    "verification_method",
    "status",
]

EXPECTED_SAFETY_FLAGS = (
    "no_direct_release_authority",
    "single_placement_gate_remains_only_release_path",
    "soc_advisory_only",
    "operator_cannot_bypass_gate_or_arm_switch",
    "fail_closed_authority_and_approval",
    "no_auto_arm_on_relink",
    "placement_inhibited_in_failsafe",
    "payload_locks_closed_in_failsafe",
    "visible_operation_only",
    "reference_aead_standin_not_aes_gcm",
    "no_excluded_functionality",
)

EXPECTED_SCENARIOS: tuple[tuple[str, int], ...] = (
    ("PL1_nominal_route_plan", 701),
    ("PL2_nogo_replan", 702),
    ("PL3_geofence_reject", 703),
    ("PL4_site_spacing_reject", 704),
    ("PL5_low_energy_skip_replan", 705),
    ("PL6_energy_infeasible_deny", 706),
    ("AU1_hitl_two_step_approval", 711),
    ("AU2_hitl_countdown_expiry", 712),
    ("AU3_invalid_approval_sequence", 713),
    ("AU4_hotl_allowlist_gate", 714),
    ("AU5_authority_transfer_reclaim", 715),
    ("AU6_invalid_authority_transfer", 716),
    ("HMI1_two_step_approval_benchmark", 721),
    ("HMI2_hold_rth_estop_benchmark", 722),
    ("HMI3_display_alerts_staleness", 723),
    ("LK1_aead_frame_integrity", 731),
    ("LK2_replay_stale_unauthorized_reject", 732),
    ("LK3_key_rotation_revocation_zeroization", 733),
    ("LK4_link_health_hopping_duty_latency", 734),
    ("FS1_link_loss_rth", 741),
    ("FS2_link_loss_no_rth", 742),
    ("FS3_low_energy_rth", 743),
    ("FS4_low_energy_no_rth", 744),
    ("FS5_localization_loss", 745),
    ("FS6_critical_fault", 746),
)

EXPECTED_TAMPER_REASONS = {
    "tampered_tag": "AUTH_FAILED",
    "tampered_ciphertext": "AUTH_FAILED",
    "wrong_device_key": "AUTH_FAILED",
    "corrupt_crc": "CRC_MISMATCH",
    "tampered_header_aad": "AUTH_FAILED",
}
EXPECTED_ATTACK_REASONS = {
    "replayed_sequence": "REPLAY_DETECTED",
    "duplicate_frame": "DUPLICATE_FRAME",
    "stale_timestamp": "STALE_COMMAND",
    "future_timestamp": "FUTURE_TIMESTAMP",
    "unauthorized_command": "UNAUTHORIZED_COMMAND",
    "session_mismatch": "SESSION_MISMATCH",
    "bad_tag": "AUTH_FAILED",
    "corrupt_crc": "CRC_MISMATCH",
}


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _approx(actual: Any, expected: Any, tolerance: float = 1e-6) -> bool:
    return (
        isinstance(actual, (int, float))
        and isinstance(expected, (int, float))
        and abs(float(actual) - float(expected)) <= tolerance
    )


def _load_json_object(path: Path, label: str, errors: list[str]) -> dict[str, Any] | None:
    if not path.is_file():
        errors.append(f"missing required P7 file: {label}")
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"{label}: invalid JSON ({exc})")
        return None
    if not isinstance(data, dict):
        errors.append(f"{label}: top-level JSON must be an object")
        return None
    return data


def _read_csv(
    path: Path, columns: list[str], label: str, errors: list[str]
) -> list[dict[str, str]] | None:
    if not path.is_file():
        errors.append(f"missing required P7 file: {label}")
        return None
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != columns:
            errors.append(f"{label}: unexpected columns {reader.fieldnames}")
            return None
        return list(reader)


def _scan_json_strings(data: Any, label: str, errors: list[str]) -> None:
    if isinstance(data, dict):
        for key, value in data.items():
            if isinstance(key, str) and FORBIDDEN_IDENTIFIER_RE.search(key):
                errors.append(f"{label}: forbidden identifier token in key '{key[:80]}'")
            _scan_json_strings(value, label, errors)
    elif isinstance(data, list):
        for item in data:
            _scan_json_strings(item, label, errors)
    elif isinstance(data, str) and FORBIDDEN_IDENTIFIER_RE.search(data):
        errors.append(f"{label}: forbidden identifier token in '{data[:80]}'")


def _validate_docs(project_root: Path, errors: list[str]) -> None:
    for relative in REQUIRED_FILES:
        if not (project_root / relative).is_file():
            errors.append(f"missing required P7 file: {relative}")
    for relative, headings in REQUIRED_HEADINGS.items():
        path = project_root / relative
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for heading in headings:
            if heading not in text:
                errors.append(f"{relative}: missing heading '{heading}'")
    for relative, phrases in REQUIRED_PHRASES.items():
        path = project_root / relative
        if not path.is_file():
            continue
        lowered = path.read_text(encoding="utf-8", errors="replace").lower()
        for phrase in phrases:
            if phrase.lower() not in lowered:
                errors.append(f"{relative}: missing required phrase '{phrase}'")
    doc_paths = [project_root / relative for relative in REQUIRED_FILES if relative.endswith(".md")]
    for path in sorted(set(doc_paths)):
        if not path.is_file():
            continue
        relative = path.relative_to(project_root).as_posix()
        text = path.read_text(encoding="utf-8", errors="replace")
        for token in BACKTICK_RE.findall(text):
            if FORBIDDEN_IDENTIFIER_RE.search(token):
                errors.append(f"{relative}: forbidden identifier token in `{token}`")
    generator = project_root / f"{P7}/analysis/run_p7_analysis.py"
    if generator.is_file():
        if FORBIDDEN_IDENTIFIER_RE.search(generator.read_text(encoding="utf-8", errors="replace")):
            errors.append(f"{P7}/analysis/run_p7_analysis.py: forbidden identifier token")


def _validate_parameters(params: dict[str, Any], errors: list[str]) -> None:
    if params.get("schema_version") != "1.0" or params.get("phase") != "P7":
        errors.append("mission_parameters.json: expected schema 1.0 / phase P7")
    if params.get("revision") != "P7-RevA":
        errors.append("mission_parameters.json: expected revision P7-RevA")
    if params.get("status") != "HOST_SIMULATION_REFERENCE_NOT_BENCH_VERIFIED":
        errors.append("mission_parameters.json: status must be host-simulation reference only")
    safety = params.get("safety")
    if not isinstance(safety, dict):
        errors.append("mission_parameters.json: missing safety flags")
    else:
        for flag in EXPECTED_SAFETY_FLAGS:
            if safety.get(flag) is not True:
                errors.append(f"mission_parameters.json: safety flag {flag} must be true")
    world = params.get("world")
    if not isinstance(world, dict):
        errors.append("mission_parameters.json: missing world section")
    else:
        if not _approx(world.get("width_m"), 20.0) or not _approx(world.get("height_m"), 20.0):
            errors.append("mission_parameters.json: world must be 20 m x 20 m")
        if world.get("home") != [2.0, 2.0]:
            errors.append("mission_parameters.json: home must be [2.0, 2.0]")
        geofence = world.get("geofence")
        if not isinstance(geofence, dict) or not (
            _approx(geofence.get("x_min"), 1.0)
            and _approx(geofence.get("x_max"), 19.0)
            and _approx(geofence.get("y_min"), 1.0)
            and _approx(geofence.get("y_max"), 19.0)
        ):
            errors.append("mission_parameters.json: geofence must be x/y 1-19 m")
        zones = world.get("no_go_zones")
        if not isinstance(zones, list) or len(zones) != 2:
            errors.append("mission_parameters.json: expected 2 no-go zones")
        sites = world.get("sites")
        if not isinstance(sites, list) or len(sites) != 8:
            errors.append("mission_parameters.json: expected 8 nominal sites")
        else:
            ids = [site.get("id") for site in sites if isinstance(site, dict)]
            if ids != [f"S{i}" for i in range(1, 9)]:
                errors.append("mission_parameters.json: nominal site IDs must be S1-S8")
        if not _approx(world.get("nominal_speed_m_s"), 0.3333):
            errors.append("mission_parameters.json: nominal_speed_m_s must be 0.3333")
    planner = params.get("planner")
    if not isinstance(planner, dict):
        errors.append("mission_parameters.json: missing planner section")
    else:
        if not _approx(planner.get("spacing_min_m"), 1.0) or not _approx(
            planner.get("spacing_max_m"), 10.0
        ):
            errors.append("mission_parameters.json: spacing limits must be 1.0-10.0 m")
        if not _approx(planner.get("mission_available_wh"), 43.29):
            errors.append("mission_parameters.json: mission_available_wh must be 43.29")
        if not _approx(planner.get("reserve_floor_wh"), 13.32):
            errors.append("mission_parameters.json: reserve_floor_wh must be 13.32")
        if not _approx(planner.get("nominal_power_w"), 36.0) or not _approx(
            planner.get("placement_power_w"), 45.0
        ):
            errors.append("mission_parameters.json: planner powers must be 36 W / 45 W")
        if not _approx(planner.get("low_energy_budget_wh"), 1.6) or not _approx(
            planner.get("infeasible_budget_wh"), 0.05
        ):
            errors.append("mission_parameters.json: energy scenario budgets must be 1.6 / 0.05 Wh")
        if planner.get("raw_replan_goal") != [15.0, 12.0]:
            errors.append("mission_parameters.json: raw_replan_goal must be [15.0, 12.0]")
        seeds = planner.get("scenario_seeds")
        expected_planner_seeds = dict(EXPECTED_SCENARIOS[:6])
        if not isinstance(seeds, dict) or seeds != expected_planner_seeds:
            errors.append("mission_parameters.json: planner seed mismatch")
    authority = params.get("authority")
    if not isinstance(authority, dict):
        errors.append("mission_parameters.json: missing authority section")
    else:
        if authority.get("default_mode") != "HITL":
            errors.append("mission_parameters.json: default authority mode must be HITL")
        if authority.get("hitl_approval_steps") != 2:
            errors.append("mission_parameters.json: HITL approval must require 2 steps")
        if not _approx(authority.get("approval_countdown_s"), 30.0):
            errors.append("mission_parameters.json: approval_countdown_s must be 30.0")
        if authority.get("expiry_action") != "DENY":
            errors.append("mission_parameters.json: expiry_action must be DENY")
        if authority.get("hotl_allowlist") != ["S2", "S3", "S4", "S5"]:
            errors.append("mission_parameters.json: HOTL allowlist must be S2-S5")
        conditions = authority.get("hotl_required_conditions")
        if not isinstance(conditions, list) or len(conditions) != 4:
            errors.append("mission_parameters.json: expected 4 HOTL required conditions")
        if not _approx(authority.get("transfer_timeout_s"), 5.0):
            errors.append("mission_parameters.json: transfer_timeout_s must be 5.0")
        seeds = authority.get("scenario_seeds")
        expected_authority_seeds = dict(EXPECTED_SCENARIOS[6:12])
        if not isinstance(seeds, dict) or seeds != expected_authority_seeds:
            errors.append("mission_parameters.json: authority seed mismatch")
    hmi = params.get("hmi")
    if not isinstance(hmi, dict):
        errors.append("mission_parameters.json: missing hmi section")
    else:
        fields = hmi.get("required_display_fields")
        if not isinstance(fields, list) or len(fields) != 9:
            errors.append("mission_parameters.json: expected 9 HMI display fields")
        if hmi.get("approval_action_limit") != 2 or not _approx(
            hmi.get("approval_time_limit_s"), 5.0
        ):
            errors.append("mission_parameters.json: approval limits must be 2 actions / 5 s")
        if hmi.get("emergency_action_limit") != 2 or not _approx(
            hmi.get("emergency_time_limit_s"), 3.0
        ):
            errors.append("mission_parameters.json: emergency limits must be 2 actions / 3 s")
        if hmi.get("stale_telemetry_ms") != 2000:
            errors.append("mission_parameters.json: stale_telemetry_ms must be 2000")
        seeds = hmi.get("scenario_seeds")
        expected_hmi_seeds = dict(EXPECTED_SCENARIOS[12:15])
        if not isinstance(seeds, dict) or seeds != expected_hmi_seeds:
            errors.append("mission_parameters.json: HMI seed mismatch")
    comms = params.get("comms")
    if not isinstance(comms, dict):
        errors.append("mission_parameters.json: missing comms section")
    else:
        if comms.get("reference_aead") != "REFERENCE_AEAD_STANDIN_NOT_AES_GCM":
            errors.append("mission_parameters.json: reference AEAD must be stand-in labelled")
        if comms.get("key_bytes") != 32 or comms.get("nonce_bytes") != 12:
            errors.append("mission_parameters.json: key/nonce sizes must be 32/12 bytes")
        if comms.get("tag_bytes") != 16 or comms.get("crc_bits") != 32:
            errors.append("mission_parameters.json: tag/CRC must be 16 bytes / 32 bits")
        if comms.get("channel_count") != 16:
            errors.append("mission_parameters.json: channel_count must be 16")
        if not _approx(comms.get("max_duty_cycle_percent"), 5.0):
            errors.append("mission_parameters.json: max_duty_cycle_percent must be 5.0")
        if not _approx(comms.get("max_eirp_dbm"), 20.0) or not _approx(
            comms.get("nominal_eirp_dbm"), 18.0
        ):
            errors.append("mission_parameters.json: EIRP limits must be 18/20 dBm")
        if not _approx(comms.get("min_link_health_score"), 0.7):
            errors.append("mission_parameters.json: min_link_health_score must be 0.70")
        if not _approx(comms.get("telemetry_rate_hz"), 2.0) or not _approx(
            comms.get("max_telemetry_period_ms"), 500.0
        ):
            errors.append("mission_parameters.json: telemetry must be 2 Hz / <=500 ms")
        if comms.get("replay_window") != 64:
            errors.append("mission_parameters.json: replay_window must be 64")
        seeds = comms.get("scenario_seeds")
        expected_comms_seeds = dict(EXPECTED_SCENARIOS[15:19])
        if not isinstance(seeds, dict) or seeds != expected_comms_seeds:
            errors.append("mission_parameters.json: comms seed mismatch")
    failsafe = params.get("failsafe")
    if not isinstance(failsafe, dict):
        errors.append("mission_parameters.json: missing failsafe section")
    else:
        if not _approx(failsafe.get("link_loss_timeout_s"), 10.0):
            errors.append("mission_parameters.json: link_loss_timeout_s must be 10.0")
        if not _approx(failsafe.get("reserve_floor_wh"), 13.32):
            errors.append("mission_parameters.json: failsafe reserve_floor_wh must be 13.32")
        if not _approx(failsafe.get("rth_power_w"), 36.0) or not _approx(
            failsafe.get("nominal_speed_m_s"), 0.3333
        ):
            errors.append("mission_parameters.json: failsafe RTH power/speed mismatch")
        cases = failsafe.get("cases")
        if not isinstance(cases, list) or len(cases) != 6:
            errors.append("mission_parameters.json: expected 6 failsafe cases")
        seeds = failsafe.get("scenario_seeds")
        expected_failsafe_seeds = dict(EXPECTED_SCENARIOS[19:25])
        if not isinstance(seeds, dict) or seeds != expected_failsafe_seeds:
            errors.append("mission_parameters.json: failsafe seed mismatch")


def _site_map(params: dict[str, Any]) -> dict[str, tuple[float, float]]:
    world = params.get("world", {})
    sites = world.get("sites", []) if isinstance(world, dict) else []
    result: dict[str, tuple[float, float]] = {}
    if isinstance(sites, list):
        for site in sites:
            if isinstance(site, dict) and isinstance(site.get("id"), str):
                result[site["id"]] = (float(site["x_m"]), float(site["y_m"]))
    return result


def _inside_geofence(point: Sequence[float], geofence: dict[str, Any]) -> bool:
    return float(geofence["x_min"]) <= point[0] <= float(geofence["x_max"]) and float(
        geofence["y_min"]
    ) <= point[1] <= float(geofence["y_max"])


def _point_in_rect(point: Sequence[float], rect: dict[str, Any], inflation: float = 0.0) -> bool:
    return (
        float(rect["x_min"]) - inflation <= point[0] <= float(rect["x_max"]) + inflation
        and float(rect["y_min"]) - inflation <= point[1] <= float(rect["y_max"]) + inflation
    )


def _segment_intersects_rect(
    start: Sequence[float],
    end: Sequence[float],
    rect: dict[str, Any],
    inflation: float = 0.0,
) -> bool:
    x_min = float(rect["x_min"]) - inflation
    x_max = float(rect["x_max"]) + inflation
    y_min = float(rect["y_min"]) - inflation
    y_max = float(rect["y_max"]) + inflation
    dx = end[0] - start[0]
    dy = end[1] - start[1]
    t0 = 0.0
    t1 = 1.0
    for p, q in (
        (-dx, start[0] - x_min),
        (dx, x_max - start[0]),
        (-dy, start[1] - y_min),
        (dy, y_max - start[1]),
    ):
        if abs(p) < 1e-12:
            if q < 0.0:
                return False
        else:
            t = q / p
            if p < 0.0:
                if t > t1:
                    return False
                t0 = max(t0, t)
            else:
                if t < t0:
                    return False
                t1 = min(t1, t)
    return t0 <= t1


def _route_clear(
    waypoints: Sequence[Sequence[float]], zones: Sequence[dict[str, Any]], inflation: float = 0.0
) -> bool:
    for index in range(len(waypoints) - 1):
        for zone in zones:
            if _segment_intersects_rect(waypoints[index], waypoints[index + 1], zone, inflation):
                return False
    return True


def _route_length(points: Sequence[Sequence[float]]) -> float:
    total = 0.0
    for index in range(len(points) - 1):
        total += math.hypot(
            points[index + 1][0] - points[index][0],
            points[index + 1][1] - points[index][1],
        )
    return total


def _mission_energy(route_length_m: float, site_count: int, planner: dict[str, Any]) -> float:
    speed = float(planner["nominal_speed_m_s"])
    walk = float(planner["nominal_power_w"]) * (route_length_m / speed) / 3600.0
    placement = (
        float(planner["placement_power_w"])
        * float(planner["placement_dwell_s"])
        / 3600.0
        * site_count
    )
    return walk + placement


def _expected_failsafe(case: dict[str, Any], params: dict[str, Any]) -> dict[str, Any]:
    fs = params["failsafe"]
    world = params["world"]
    home = world["home"]
    sites = _site_map(params)
    x, y = sites[str(case["site"])]
    distance = math.hypot(x - float(home[0]), y - float(home[1]))
    speed = float(fs["nominal_speed_m_s"])
    rth_energy = float(fs["rth_power_w"]) * (distance / speed) / 3600.0
    reserve_floor = float(fs["reserve_floor_wh"])
    required = rth_energy + reserve_floor
    trigger = str(case["trigger"])
    remaining = float(case["remaining_energy_wh"])
    localization_valid = bool(case["localization_valid"])
    critical_fault = bool(case["critical_fault"])
    rth_feasible = (
        trigger in ("LINK_LOSS", "LOW_ENERGY")
        and localization_valid
        and not critical_fault
        and remaining >= required - 1e-9
    )
    action = "RETURNING" if rth_feasible else "SAFE_STOP_AND_BEACON"
    timeout = float(fs["link_loss_timeout_s"]) if trigger == "LINK_LOSS" else 0.0
    return {
        "distance": distance,
        "rth_energy": rth_energy,
        "required": required,
        "rth_feasible": rth_feasible,
        "action": action,
        "timeout": timeout,
        "beacon": not rth_feasible,
    }


def _validate_planner(params: dict[str, Any], results: dict[str, Any], errors: list[str]) -> None:
    planner_params = params.get("planner")
    world = params.get("world")
    planner = results.get("planner")
    if not isinstance(planner_params, dict) or not isinstance(world, dict):
        errors.append("p7_analysis_results.json: planner parameters missing")
        return
    if not isinstance(planner, dict):
        errors.append("p7_analysis_results.json: missing planner results")
        return
    sites = _site_map(params)
    home = world["home"]
    site_order = [f"S{i}" for i in range(1, 9)]
    points = [home] + [list(sites[site]) for site in site_order] + [home]
    expected_length = _route_length(points)
    expected_energy = _mission_energy(round(expected_length, 3), 8, planner_params)
    nominal = planner.get("nominal_route")
    if not isinstance(nominal, dict):
        errors.append("planner: missing nominal_route")
        return
    if not _approx(nominal.get("route_length_m"), round(expected_length, 3), 0.002):
        errors.append("planner: nominal route_length_m inconsistent with site coordinates")
    if not _approx(nominal.get("energy_wh"), round(expected_energy, 6), 2e-6):
        errors.append("planner: nominal energy_wh inconsistent with power model")
    if nominal.get("geofence_ok") is not True or nominal.get("no_go_clear") is not True:
        errors.append("planner: nominal route must be inside geofence and clear of no-go zones")
    if nominal.get("energy_feasible") is not True:
        errors.append("planner: nominal route must be energy feasible")
    geofence = world["geofence"]
    zones = world["no_go_zones"]
    if not all(_inside_geofence(point, geofence) for point in points):
        errors.append("planner: nominal site set violates geofence")
    if not _route_clear(points, zones):
        errors.append("planner: nominal route crosses no-go zone")
    waypoints = nominal.get("waypoints")
    if not isinstance(waypoints, list) or len(waypoints) != 10:
        errors.append("planner: nominal route must contain 10 waypoint rows")
        return
    cumulative = 0.0
    for index, row in enumerate(waypoints):
        if not isinstance(row, dict):
            errors.append("planner: malformed waypoint row")
            continue
        expected_point = points[index]
        if row.get("waypoint_id") != ("HOME" if index in (0, 9) else site_order[index - 1]):
            errors.append("planner: nominal waypoint ID/order mismatch")
        if not _approx(row.get("x_m"), expected_point[0]) or not _approx(
            row.get("y_m"), expected_point[1]
        ):
            errors.append(f"planner: waypoint {index} coordinate mismatch")
        if index > 0:
            leg = math.hypot(
                points[index][0] - points[index - 1][0],
                points[index][1] - points[index - 1][1],
            )
            cumulative += leg
            if not _approx(row.get("leg_m"), round(leg, 3), 0.002):
                errors.append(f"planner: waypoint {index} leg_m mismatch")
        if not _approx(row.get("cumulative_m"), round(cumulative, 3), 0.002):
            errors.append(f"planner: waypoint {index} cumulative_m mismatch")
        if row.get("inside_geofence") is not True or row.get("no_go_clear") is not True:
            errors.append(f"planner: waypoint {index} geofence/no-go flag invalid")
    spacing_values: list[float] = []
    for index in range(len(site_order) - 1):
        a = sites[site_order[index]]
        b = sites[site_order[index + 1]]
        distance = math.hypot(b[0] - a[0], b[1] - a[1])
        spacing_values.append(distance)
    if min(spacing_values) < float(planner_params["spacing_min_m"]) - 1e-9:
        errors.append("planner: nominal site spacing below minimum")
    if max(spacing_values) > float(planner_params["spacing_max_m"]) + 1e-9:
        errors.append("planner: nominal site spacing above maximum")
    scenarios = planner.get("scenarios")
    if not isinstance(scenarios, dict):
        errors.append("planner: missing scenarios")
        return
    pl1 = scenarios.get("PL1_nominal_route_plan")
    if not isinstance(pl1, dict) or pl1.get("passes") is not True:
        errors.append("planner PL1: nominal scenario must pass")
    elif (
        not _approx(pl1.get("route_length_m"), round(expected_length, 3), 0.002)
        or not _approx(pl1.get("energy_wh"), round(expected_energy, 6), 2e-6)
        or pl1.get("site_count") != 8
        or pl1.get("result") != "PLAN_VALID"
    ):
        errors.append("planner PL1: route/energy/site count mismatch")
    pl2 = scenarios.get("PL2_nogo_replan")
    if not isinstance(pl2, dict):
        errors.append("planner: missing PL2")
    else:
        direct = math.hypot(15.0 - 2.0, 12.0 - 2.0)
        raw_crosses = any(
            _segment_intersects_rect((2.0, 2.0), (15.0, 12.0), zone) for zone in zones
        )
        if not raw_crosses:
            errors.append("planner PL2: expected raw route to cross no-go zone")
        replanned = [(2.0, 2.0), (2.0, 12.0), (15.0, 12.0)]
        if not _route_clear(replanned, zones, float(planner_params["obstacle_inflation_m"])):
            errors.append("planner PL2: replanned route not clear of inflated no-go zones")
        if pl2.get("raw_route_clear") is not False or pl2.get("replanned_found") is not True:
            errors.append("planner PL2: raw rejection/replan flags invalid")
        if not _approx(pl2.get("direct_distance_m"), round(direct, 3), 0.002):
            errors.append("planner PL2: direct distance mismatch")
        if not _approx(pl2.get("replanned_length_m"), 23.0, 0.002):
            errors.append("planner PL2: replanned length must be 23.000 m")
        if (
            pl2.get("replanned_no_go_clear") is not True
            or pl2.get("replanned_inside_geofence") is not True
        ):
            errors.append("planner PL2: replanned route clear/geofence flags invalid")
    pl3 = scenarios.get("PL3_geofence_reject")
    if not isinstance(pl3, dict):
        errors.append("planner: missing PL3")
    else:
        point = (20.5, 10.0)
        if _inside_geofence(point, geofence):
            errors.append("planner PL3: test point unexpectedly inside geofence")
        if pl3.get("result") != "REJECTED" or pl3.get("reason_code") != "GEOFENCE_VIOLATION":
            errors.append("planner PL3: geofence violation must be rejected")
        if pl3.get("mission_started") is not False:
            errors.append("planner PL3: mission must not start on geofence violation")
    pl4 = scenarios.get("PL4_site_spacing_reject")
    if not isinstance(pl4, dict):
        errors.append("planner: missing PL4")
    else:
        expected_spacing = math.hypot(0.5, 0.3)
        if not _approx(pl4.get("min_spacing_m"), round(expected_spacing, 3), 0.002):
            errors.append("planner PL4: spacing value mismatch")
        if pl4.get("result") != "REJECTED" or pl4.get("reason_code") != "SPACING_VIOLATION":
            errors.append("planner PL4: spacing violation must be rejected")
        if pl4.get("mission_started") is not False:
            errors.append("planner PL4: mission must not start on spacing violation")
    pl5 = scenarios.get("PL5_low_energy_skip_replan")
    if not isinstance(pl5, dict):
        errors.append("planner: missing PL5")
    else:
        kept = [home] + [list(sites[site]) for site in site_order[:5]] + [home]
        kept_length = _route_length(kept)
        kept_energy = _mission_energy(round(kept_length, 3), 5, planner_params)
        if not _approx(pl5.get("route_length_m"), round(kept_length, 3), 0.002):
            errors.append("planner PL5: replanned route length mismatch")
        if not _approx(pl5.get("energy_wh"), round(kept_energy, 6), 2e-6):
            errors.append("planner PL5: replanned energy mismatch")
        if pl5.get("planned_sites") != site_order[:5] or pl5.get("skipped_sites") != site_order[5:]:
            errors.append("planner PL5: skipped site set mismatch")
        if float(pl5.get("energy_wh", 1e9)) > float(planner_params["low_energy_budget_wh"]) + 1e-9:
            errors.append("planner PL5: replanned energy exceeds budget")
        if pl5.get("returns_home") is not True or pl5.get("energy_feasible") is not True:
            errors.append("planner PL5: must return home within budget")
    pl6 = scenarios.get("PL6_energy_infeasible_deny")
    if not isinstance(pl6, dict):
        errors.append("planner: missing PL6")
    else:
        if pl6.get("feasible_site_count") != 0 or pl6.get("result") != "REJECTED":
            errors.append("planner PL6: infeasible energy must be rejected with 0 sites")
        if pl6.get("reason_code") != "ENERGY_INFEASIBLE" or pl6.get("mission_started") is not False:
            errors.append("planner PL6: reason/mission_started invalid")
    summary = planner.get("summary")
    if not isinstance(summary, dict):
        errors.append("planner: missing summary")
    else:
        if (
            summary.get("scenario_count") != 6
            or summary.get("all_pass") is not True
            or summary.get("nominal_site_count") != 8
            or summary.get("replan_skipped_count") != 3
        ):
            errors.append("planner: summary counts/pass mismatch")
        if not _approx(summary.get("nominal_route_length_m"), round(expected_length, 3), 0.002):
            errors.append("planner: summary nominal route length mismatch")
        if not _approx(summary.get("nominal_energy_wh"), round(expected_energy, 6), 2e-6):
            errors.append("planner: summary nominal energy mismatch")


def _validate_authority(params: dict[str, Any], results: dict[str, Any], errors: list[str]) -> None:
    authority_params = params.get("authority")
    authority = results.get("authority")
    if not isinstance(authority_params, dict) or not isinstance(authority, dict):
        errors.append("p7_analysis_results.json: missing authority results")
        return
    scenarios = authority.get("scenarios")
    if not isinstance(scenarios, dict):
        errors.append("authority: missing scenarios")
        return
    au1 = scenarios.get("AU1_hitl_two_step_approval")
    if not isinstance(au1, dict):
        errors.append("authority: missing AU1")
    else:
        countdown = float(authority_params["approval_countdown_s"])
        step2 = float(authority_params["approval_step2_s"])
        if (
            au1.get("steps") != 2
            or au1.get("step1_s") != 0.0
            or au1.get("passes") is not True
            or au1.get("authorized") is not True
            or au1.get("result") != "AUTHORIZED"
            or au1.get("reason_code") != "APPROVAL_VALID"
        ):
            errors.append("authority AU1: valid two-step approval mismatch")
        if not _approx(au1.get("elapsed_s"), step2) or not _approx(
            au1.get("countdown_remaining_s"), countdown - step2
        ):
            errors.append("authority AU1: approval countdown arithmetic mismatch")
        if au1.get("authority_scope") != "SINGLE_SITE_GATE_HANDOFF_ONLY":
            errors.append("authority AU1: scope must be single-gate handoff only")
    au2 = scenarios.get("AU2_hitl_countdown_expiry")
    if not isinstance(au2, dict):
        errors.append("authority: missing AU2")
    else:
        attempt = float(authority_params["expiry_step2_attempt_s"])
        if attempt < float(authority_params["approval_countdown_s"]):
            errors.append("authority AU2: expiry attempt must be >= countdown")
        if (
            au2.get("authorized") is not False
            or au2.get("result") != "DENIED"
            or au2.get("reason_code") != "APPROVAL_EXPIRED"
            or au2.get("passes") is not True
        ):
            errors.append("authority AU2: expired approval must be denied APPROVAL_EXPIRED")
        if not _approx(au2.get("elapsed_s"), attempt):
            errors.append("authority AU2: elapsed time mismatch")
    au3 = scenarios.get("AU3_invalid_approval_sequence")
    if not isinstance(au3, dict):
        errors.append("authority: missing AU3")
    else:
        subcases = au3.get("subcases")
        if not isinstance(subcases, list) or len(subcases) != 4:
            errors.append("authority AU3: expected 4 invalid sequence subcases")
        else:
            for item in subcases:
                if not isinstance(item, dict) or item.get("authorized") is not False:
                    errors.append("authority AU3: all invalid sequences must be denied")
                    break
                if item.get("result") != "DENIED":
                    errors.append("authority AU3: result must be DENIED")
                    break
        if (
            au3.get("rejected_subcases") != 4
            or au3.get("total_subcases") != 4
            or au3.get("passes") is not True
        ):
            errors.append("authority AU3: rejected/total counts mismatch")
    au4 = scenarios.get("AU4_hotl_allowlist_gate")
    if not isinstance(au4, dict):
        errors.append("authority: missing AU4")
    else:
        allowlist = authority_params.get("hotl_allowlist")
        conditions = authority_params.get("hotl_required_conditions")
        if au4.get("allowlist") != allowlist or au4.get("required_conditions") != conditions:
            errors.append("authority AU4: allowlist/conditions mismatch")
        subcases = au4.get("subcases")
        if not isinstance(subcases, list) or len(subcases) != 6:
            errors.append("authority AU4: expected 6 HOTL subcases")
        else:
            authorized_count = 0
            denied_count = 0
            for item in subcases:
                if not isinstance(item, dict):
                    errors.append("authority AU4: malformed subcase")
                    continue
                cond = item.get("conditions")
                allowlisted = item.get("site_id") in (
                    allowlist if isinstance(allowlist, list) else []
                )
                all_true = (
                    isinstance(cond, dict)
                    and isinstance(conditions, list)
                    and all(cond.get(name) is True for name in conditions)
                )
                expected_authorized = allowlisted and all_true
                if item.get("authorized") is not expected_authorized:
                    errors.append(
                        "authority AU4: HOTL authorization does not match allowlist/conditions"
                    )
                if expected_authorized:
                    authorized_count += 1
                else:
                    denied_count += 1
            if authorized_count != 1 or denied_count != 5:
                errors.append("authority AU4: expected 1 authorized / 5 denied")
        if (
            au4.get("authorized_count") != 1
            or au4.get("denied_count") != 5
            or au4.get("all_conditions_authorized") is not True
            or au4.get("all_negatives_denied") is not True
            or au4.get("passes") is not True
        ):
            errors.append("authority AU4: summary fields mismatch")
    au5 = scenarios.get("AU5_authority_transfer_reclaim")
    if not isinstance(au5, dict):
        errors.append("authority: missing AU5")
    else:
        transfer = au5.get("transfer_hitl_to_hotl")
        reclaim = au5.get("reclaim_hotl_to_hitl")
        expected_transfer = float(authority_params["transfer_confirm_s"]) - float(
            authority_params["transfer_request_s"]
        )
        expected_reclaim = float(authority_params["reclaim_confirm_s"]) - float(
            authority_params["reclaim_request_s"]
        )
        if not isinstance(transfer, dict) or not isinstance(reclaim, dict):
            errors.append("authority AU5: missing transfer/reclaim records")
        else:
            if (
                transfer.get("accepted") is not True
                or transfer.get("result") != "TRANSFER_CONFIRMED"
                or not _approx(transfer.get("delay_s"), expected_transfer)
            ):
                errors.append("authority AU5: HITL->HOTL transfer mismatch")
            if (
                reclaim.get("accepted") is not True
                or reclaim.get("result") != "TRANSFER_CONFIRMED"
                or not _approx(reclaim.get("delay_s"), expected_reclaim)
            ):
                errors.append("authority AU5: HOTL->HITL reclaim mismatch")
            if expected_transfer > float(
                authority_params["transfer_timeout_s"]
            ) or expected_reclaim > float(authority_params["transfer_timeout_s"]):
                errors.append("authority AU5: transfer delay exceeds timeout")
        if au5.get("final_mode") != "HITL" or au5.get("passes") is not True:
            errors.append("authority AU5: final mode must be HITL")
    au6 = scenarios.get("AU6_invalid_authority_transfer")
    if not isinstance(au6, dict):
        errors.append("authority: missing AU6")
    else:
        subcases = au6.get("subcases")
        if not isinstance(subcases, list) or len(subcases) != 4:
            errors.append("authority AU6: expected 4 invalid transfer subcases")
        else:
            for item in subcases:
                if (
                    not isinstance(item, dict)
                    or item.get("accepted") is not False
                    or item.get("result") != "SAFE_STOP"
                ):
                    errors.append(
                        "authority AU6: all invalid transfers must fail closed to SAFE_STOP"
                    )
                    break
        if (
            au6.get("safe_stop_count") != 4
            or au6.get("total_subcases") != 4
            or au6.get("fail_closed_to_safe_stop") is not True
            or au6.get("passes") is not True
        ):
            errors.append("authority AU6: summary fields mismatch")
    summary = authority.get("summary")
    if not isinstance(summary, dict):
        errors.append("authority: missing summary")
    else:
        expected = {
            "all_pass": True,
            "scenario_count": 6,
            "hitl_approval_steps": 2,
            "approval_countdown_s": 30.0,
            "expiry_action": "DENY",
            "hotl_allowlist_size": 4,
            "invalid_transfer_safe_stop_count": 4,
            "release_authority": "NONE_ADVISORY_ONLY_TO_P5_PLACEMENT_GATE",
        }
        for key, value in expected.items():
            actual = summary.get(key)
            if isinstance(value, float):
                if not _approx(actual, value):
                    errors.append(f"authority: summary.{key} mismatch")
            elif actual != value:
                errors.append(f"authority: summary.{key} mismatch")


def _validate_hmi(params: dict[str, Any], results: dict[str, Any], errors: list[str]) -> None:
    hmi_params = params.get("hmi")
    hmi = results.get("hmi")
    if not isinstance(hmi_params, dict) or not isinstance(hmi, dict):
        errors.append("p7_analysis_results.json: missing HMI results")
        return
    latencies = hmi_params.get("action_latency_s")
    if not isinstance(latencies, dict):
        errors.append("mission_parameters.json: missing HMI action latencies")
        return
    overhead = float(hmi_params["ui_render_s"]) + float(hmi_params["command_ack_s"])
    expected_times = {
        "approval": float(latencies["approval_step_1"])
        + float(latencies["approval_step_2"])
        + overhead,
        "hold": float(latencies["hold"]) + overhead,
        "rth": float(latencies["rth"]) + float(latencies["rth_confirm"]) + overhead,
        "estop": float(latencies["estop"]) + overhead,
    }
    scenarios = hmi.get("scenarios")
    if not isinstance(scenarios, dict):
        errors.append("HMI: missing scenarios")
        return
    hmi1 = scenarios.get("HMI1_two_step_approval_benchmark")
    if not isinstance(hmi1, dict):
        errors.append("HMI: missing HMI1")
    else:
        if not _approx(hmi1.get("time_s"), round(expected_times["approval"], 3), 0.002):
            errors.append("HMI HMI1: two-step approval time inconsistent with action latencies")
        if (
            hmi1.get("actions") != 2
            or hmi1.get("action_limit") != int(hmi_params["approval_action_limit"])
            or not _approx(hmi1.get("time_limit_s"), hmi_params["approval_time_limit_s"])
            or hmi1.get("result") != "PASS"
            or hmi1.get("passes") is not True
        ):
            errors.append("HMI HMI1: approval action/time limits invalid")
        if float(hmi1.get("time_s", 1e9)) > float(hmi_params["approval_time_limit_s"]):
            errors.append("HMI HMI1: approval time exceeds limit")
    hmi2 = scenarios.get("HMI2_hold_rth_estop_benchmark")
    if not isinstance(hmi2, dict):
        errors.append("HMI: missing HMI2")
    else:
        expected_actions = {"HOLD": 1, "RTH": 2, "ESTOP": 1}
        expected_keys = {"HOLD": "hold", "RTH": "rth", "ESTOP": "estop"}
        actions = hmi2.get("actions")
        if not isinstance(actions, list) or len(actions) != 3:
            errors.append("HMI HMI2: expected 3 emergency action rows")
        else:
            for row in actions:
                if not isinstance(row, dict):
                    errors.append("HMI HMI2: malformed action row")
                    continue
                action = str(row.get("action"))
                if action not in expected_actions:
                    errors.append(f"HMI HMI2: unexpected action {action}")
                    continue
                if row.get("actions") != expected_actions[action]:
                    errors.append(f"HMI HMI2: action count mismatch for {action}")
                expected_time = round(expected_times[expected_keys[action]], 3)
                if not _approx(row.get("time_s"), expected_time, 0.002):
                    errors.append(f"HMI HMI2: time mismatch for {action}")
                if row.get("actions", 99) > int(hmi_params["emergency_action_limit"]):
                    errors.append(f"HMI HMI2: action count exceeds limit for {action}")
                if float(row.get("time_s", 1e9)) > float(hmi_params["emergency_time_limit_s"]):
                    errors.append(f"HMI HMI2: time exceeds limit for {action}")
                if row.get("within_limits") is not True:
                    errors.append(f"HMI HMI2: within_limits flag invalid for {action}")
        if (
            not _approx(hmi2.get("action_limit"), hmi_params["emergency_action_limit"])
            or not _approx(hmi2.get("time_limit_s"), hmi_params["emergency_time_limit_s"])
            or hmi2.get("passes") is not True
        ):
            errors.append("HMI HMI2: limits/pass fields invalid")
    hmi3 = scenarios.get("HMI3_display_alerts_staleness")
    if not isinstance(hmi3, dict):
        errors.append("HMI: missing HMI3")
    else:
        required_fields = hmi_params.get("required_display_fields")
        if (
            hmi3.get("displayed_fields") != required_fields
            or len(required_fields if isinstance(required_fields, list) else []) != 9
        ):
            errors.append("HMI HMI3: display fields incomplete")
        if hmi3.get("fields_complete") is not True:
            errors.append("HMI HMI3: fields_complete must be true")
        priority = hmi_params.get("alert_priority_order")
        raw = hmi3.get("raw_alerts")
        if isinstance(raw, list) and isinstance(priority, list):
            ordered = sorted(
                [str(item) for item in raw],
                key=lambda item: priority.index(item) if item in priority else len(priority),
            )
            if hmi3.get("prioritised_alerts") != ordered or hmi3.get("expected_order") != ordered:
                errors.append("HMI HMI3: alert priority ordering mismatch")
        else:
            errors.append("HMI HMI3: missing raw alerts or priority order")
        stale_limit = float(hmi_params["stale_telemetry_ms"])
        stale = hmi3.get("stale_display")
        fresh = hmi3.get("fresh_display")
        if not isinstance(stale, dict) or not isinstance(fresh, dict):
            errors.append("HMI HMI3: missing stale/fresh display records")
        else:
            if float(stale.get("age_ms", 0.0)) <= stale_limit:
                errors.append("HMI HMI3: stale telemetry sample must exceed stale limit")
            if (
                stale.get("stale") is not True
                or stale.get("data_valid") is not False
                or stale.get("approval_enabled") is not False
            ):
                errors.append(
                    "HMI HMI3: stale telemetry must invalidate display and disable approval"
                )
            if float(fresh.get("age_ms", 1e9)) > stale_limit:
                errors.append("HMI HMI3: fresh telemetry sample must be within stale limit")
            if (
                fresh.get("stale") is not False
                or fresh.get("data_valid") is not True
                or fresh.get("approval_enabled") is not True
            ):
                errors.append("HMI HMI3: fresh telemetry must remain valid with approval enabled")
        if hmi3.get("passes") is not True:
            errors.append("HMI HMI3: scenario must pass")
    benchmarks = hmi.get("benchmarks")
    if not isinstance(benchmarks, list) or len(benchmarks) != 4:
        errors.append("HMI: expected 4 benchmark rows")
    else:
        names = {row.get("benchmark") for row in benchmarks if isinstance(row, dict)}
        if names != {"two_step_approval", "hold", "rth", "estop"}:
            errors.append("HMI: benchmark names/order mismatch")
        for row in benchmarks:
            if not isinstance(row, dict) or row.get("passes") is not True:
                errors.append("HMI: all benchmark rows must pass")
    summary = hmi.get("summary")
    if not isinstance(summary, dict):
        errors.append("HMI: missing summary")
    else:
        expected_summary = {
            "all_pass": True,
            "scenario_count": 3,
            "approval_actions": 2,
            "approval_time_s": round(expected_times["approval"], 3),
            "hold_time_s": round(expected_times["hold"], 3),
            "rth_time_s": round(expected_times["rth"], 3),
            "estop_time_s": round(expected_times["estop"], 3),
            "display_field_count": 9,
        }
        for key, value in expected_summary.items():
            actual = summary.get(key)
            if isinstance(value, float):
                if not _approx(actual, value, 0.002):
                    errors.append(f"HMI: summary.{key} mismatch")
            elif actual != value:
                errors.append(f"HMI: summary.{key} mismatch")


def _validate_comms(params: dict[str, Any], results: dict[str, Any], errors: list[str]) -> None:
    comms_params = params.get("comms")
    comms = results.get("comms")
    if not isinstance(comms_params, dict) or not isinstance(comms, dict):
        errors.append("p7_analysis_results.json: missing comms results")
        return
    scenarios = comms.get("scenarios")
    if not isinstance(scenarios, dict):
        errors.append("comms: missing scenarios")
        return
    lk1 = scenarios.get("LK1_aead_frame_integrity")
    if not isinstance(lk1, dict):
        errors.append("comms: missing LK1")
    else:
        if (
            lk1.get("reference_aead") != "REFERENCE_AEAD_STANDIN_NOT_AES_GCM"
            or lk1.get("aes_gcm_validation") is not False
        ):
            errors.append(
                "comms LK1: reference AEAD must be labelled stand-in with no AES-GCM validation"
            )
        if lk1.get("key_bytes") != 32 or lk1.get("nonce_bytes") != 12 or lk1.get("tag_bytes") != 16:
            errors.append("comms LK1: key/nonce/tag sizes mismatch")
        if (
            lk1.get("roundtrip_ok") is not True
            or lk1.get("ciphertext_differs_from_plaintext") is not True
        ):
            errors.append("comms LK1: roundtrip/ciphertext checks must pass")
        cases = lk1.get("tamper_cases")
        if not isinstance(cases, list) or len(cases) != 5:
            errors.append("comms LK1: expected 5 tamper cases")
        else:
            for case in cases:
                if not isinstance(case, dict):
                    errors.append("comms LK1: malformed tamper case")
                    continue
                name = str(case.get("case"))
                expected_reason = EXPECTED_TAMPER_REASONS.get(name)
                if expected_reason is None:
                    errors.append(f"comms LK1: unexpected tamper case {name}")
                    continue
                if (
                    case.get("verified") is not False
                    or case.get("reason_code") != expected_reason
                    or case.get("expected_reason") != expected_reason
                    or case.get("passes") is not True
                ):
                    errors.append(
                        f"comms LK1: tamper case {name} not rejected with {expected_reason}"
                    )
        if (
            lk1.get("tampered_rejected") != 5
            or lk1.get("tamper_case_count") != 5
            or lk1.get("passes") is not True
        ):
            errors.append("comms LK1: tamper counts/pass mismatch")
    lk2 = scenarios.get("LK2_replay_stale_unauthorized_reject")
    if not isinstance(lk2, dict):
        errors.append("comms: missing LK2")
    else:
        if (
            lk2.get("valid_commands_sent") != 10
            or lk2.get("valid_commands_accepted") != 10
            or lk2.get("attack_cases") != 8
            or lk2.get("rejected_count") != 8
            or lk2.get("passes") is not True
        ):
            errors.append("comms LK2: valid/attack counts mismatch")
        cases = lk2.get("rejection_cases")
        if not isinstance(cases, list) or len(cases) != 8:
            errors.append("comms LK2: expected 8 attack cases")
        else:
            for case in cases:
                if not isinstance(case, dict):
                    errors.append("comms LK2: malformed attack case")
                    continue
                name = str(case.get("case"))
                expected_reason = EXPECTED_ATTACK_REASONS.get(name)
                if expected_reason is None:
                    errors.append(f"comms LK2: unexpected attack case {name}")
                    continue
                if (
                    case.get("rejected") is not True
                    or case.get("expected_reason") != expected_reason
                ):
                    errors.append(
                        f"comms LK2: attack case {name} not rejected with {expected_reason}"
                    )
        if (
            lk2.get("replay_window") != comms_params.get("replay_window")
            or not _approx(lk2.get("command_timeout_ms"), comms_params.get("command_timeout_ms"))
            or not _approx(lk2.get("max_clock_skew_ms"), comms_params.get("max_clock_skew_ms"))
        ):
            errors.append("comms LK2: replay window/timeout/skew mismatch")
    lk3 = scenarios.get("LK3_key_rotation_revocation_zeroization")
    if not isinstance(lk3, dict):
        errors.append("comms: missing LK3")
    else:
        if (
            lk3.get("key_rotation_frames") != 50
            or lk3.get("epoch1_frames_verified") != 50
            or lk3.get("epoch2_frames_verified") != 1
            or lk3.get("old_epoch_rejected") is not True
            or lk3.get("old_epoch_reason") != "KEY_EPOCH_STALE"
            or lk3.get("revoked_device_rejected") is not True
            or lk3.get("revoked_reason") != "KEY_REVOKED"
            or lk3.get("zeroized_key_rejected") is not True
            or lk3.get("zeroized_reason") != "KEY_ZEROIZED_OR_INVALID"
            or lk3.get("passes") is not True
        ):
            errors.append("comms LK3: key lifecycle results mismatch")
    lk4 = scenarios.get("LK4_link_health_hopping_duty_latency")
    if not isinstance(lk4, dict):
        errors.append("comms: missing LK4")
    else:
        expected_duty = (
            float(comms_params["link_rate_hz"])
            * float(comms_params["frame_bytes"])
            * 8.0
            / float(comms_params["bitrate_bps"])
            * 100.0
        )
        if not _approx(lk4.get("duty_cycle_percent"), round(expected_duty, 3), 0.002):
            errors.append("comms LK4: duty cycle inconsistent with link rate/frame/bitrate")
        if expected_duty > float(comms_params["max_duty_cycle_percent"]):
            errors.append("comms LK4: computed duty cycle exceeds limit")
        if lk4.get("frames") != 200 or lk4.get("channel_count") != 16:
            errors.append("comms LK4: frame/channel count mismatch")
        if lk4.get("distinct_channels_used") != 16:
            errors.append("comms LK4: expected all 16 channels used")
        if (
            lk4.get("consecutive_hop_distinct") is not True
            or lk4.get("channels_in_range") is not True
        ):
            errors.append("comms LK4: channel hopping checks failed")
        samples = lk4.get("health_samples")
        if not isinstance(samples, list) or len(samples) != 20:
            errors.append("comms LK4: expected 20 link-health samples")
        health = lk4.get("health_score")
        if (
            not isinstance(health, (int, float))
            or not (float(comms_params["min_link_health_score"]) <= float(health) <= 1.0)
            or lk4.get("passes") is not True
        ):
            errors.append("comms LK4: link health below threshold or not passing")
        latency = lk4.get("mean_latency_ms")
        if not isinstance(latency, (int, float)) or float(latency) > float(
            comms_params["max_command_latency_ms"]
        ):
            errors.append("comms LK4: mean latency exceeds 500 ms")
        telemetry = lk4.get("telemetry_period_ms")
        if not isinstance(telemetry, (int, float)) or float(telemetry) > float(
            comms_params["max_telemetry_period_ms"]
        ):
            errors.append("comms LK4: telemetry period exceeds 500 ms")
        eirp = lk4.get("nominal_eirp_dbm")
        if not isinstance(eirp, (int, float)) or float(eirp) > float(comms_params["max_eirp_dbm"]):
            errors.append("comms LK4: nominal EIRP exceeds 20 dBm")
        if lk4.get("delivered_frames") != 200 or lk4.get("lost_frames") != 0:
            errors.append("comms LK4: delivered/lost frame counts mismatch")
    summary = comms.get("summary")
    if not isinstance(summary, dict):
        errors.append("comms: missing summary")
    else:
        expected_summary: dict[str, Any] = {
            "all_pass": True,
            "scenario_count": 4,
            "reference_aead": "REFERENCE_AEAD_STANDIN_NOT_AES_GCM",
            "aes_gcm_validation": False,
            "valid_commands_accepted": 10,
            "attack_cases_rejected": 8,
            "link_health_score": 0.8437,
            "duty_cycle_percent": 2.048,
            "eirp_dbm": 18.0,
            "mean_latency_ms": 179.52,
            "telemetry_period_ms": 500.0,
        }
        for key, value in expected_summary.items():
            actual = summary.get(key)
            if isinstance(value, float):
                if not _approx(actual, value, 0.002):
                    errors.append(f"comms: summary.{key} mismatch")
            elif actual != value:
                errors.append(f"comms: summary.{key} mismatch")


def _validate_failsafe(params: dict[str, Any], results: dict[str, Any], errors: list[str]) -> None:
    fs_params = params.get("failsafe")
    failsafe = results.get("failsafe")
    if not isinstance(fs_params, dict) or not isinstance(failsafe, dict):
        errors.append("p7_analysis_results.json: missing failsafe results")
        return
    cases = fs_params.get("cases")
    scenarios = failsafe.get("scenarios")
    if not isinstance(cases, list) or not isinstance(scenarios, dict):
        errors.append("failsafe: missing parameter cases or result scenarios")
        return
    if set(scenarios) != {str(case.get("id")) for case in cases if isinstance(case, dict)}:
        errors.append("failsafe: scenario IDs do not match parameter cases")
        return
    returning_count = 0
    safe_stop_count = 0
    for case in cases:
        if not isinstance(case, dict):
            errors.append("failsafe: malformed parameter case")
            continue
        case_id = str(case.get("id"))
        row = scenarios.get(case_id)
        if not isinstance(row, dict):
            errors.append(f"failsafe {case_id}: missing scenario result")
            continue
        expected = _expected_failsafe(case, params)
        if not _approx(row.get("distance_home_m"), round(expected["distance"], 3), 0.002):
            errors.append(f"failsafe {case_id}: distance_home_m mismatch")
        if not _approx(row.get("rth_energy_wh"), round(expected["rth_energy"], 6), 2e-6):
            errors.append(f"failsafe {case_id}: rth_energy_wh mismatch")
        if not _approx(row.get("required_energy_wh"), round(expected["required"], 6), 2e-6):
            errors.append(f"failsafe {case_id}: required_energy_wh mismatch")
        if not _approx(row.get("reserve_floor_wh"), fs_params.get("reserve_floor_wh")):
            errors.append(f"failsafe {case_id}: reserve_floor_wh mismatch")
        if not _approx(row.get("remaining_energy_wh"), case.get("remaining_energy_wh")):
            errors.append(f"failsafe {case_id}: remaining_energy_wh mismatch")
        if row.get("rth_feasible") is not expected["rth_feasible"]:
            errors.append(f"failsafe {case_id}: rth_feasible mismatch")
        if row.get("action") != expected["action"] or row.get("result") != expected["action"]:
            errors.append(f"failsafe {case_id}: action mismatch")
        if not _approx(row.get("timeout_s"), expected["timeout"]):
            errors.append(f"failsafe {case_id}: timeout_s mismatch")
        if row.get("beacon") is not expected["beacon"]:
            errors.append(f"failsafe {case_id}: beacon flag mismatch")
        if (
            row.get("placement_inhibited") is not True
            or row.get("locks_closed") is not True
            or row.get("no_auto_arm_on_relink") is not True
            or row.get("release_command_issued") is not False
        ):
            errors.append(
                f"failsafe {case_id}: placement/lock/no-auto-arm/no-release boundary violated"
            )
        if row.get("passes") is not True:
            errors.append(f"failsafe {case_id}: scenario must pass")
        if expected["action"] == "RETURNING":
            returning_count += 1
        else:
            safe_stop_count += 1
    summary = failsafe.get("summary")
    if not isinstance(summary, dict):
        errors.append("failsafe: missing summary")
    else:
        expected_summary = {
            "all_pass": True,
            "scenario_count": 6,
            "returning_count": returning_count,
            "safe_stop_beacon_count": safe_stop_count,
            "placement_inhibited_all": True,
            "locks_closed_all": True,
            "release_commands_issued": 0,
            "link_loss_timeout_s": fs_params["link_loss_timeout_s"],
        }
        for key, value in expected_summary.items():
            if summary.get(key) != value:
                errors.append(f"failsafe: summary.{key} mismatch")
        if returning_count != 2 or safe_stop_count != 4:
            errors.append("failsafe: expected 2 returning / 4 safe-stop+beacon cases")


def _validate_results(
    project_root: Path, params: dict[str, Any], results: dict[str, Any], errors: list[str]
) -> None:
    params_path = project_root / DATA / "mission_parameters.json"
    script_path = project_root / P7 / "analysis/run_p7_analysis.py"
    inputs = results.get("inputs")
    if not isinstance(inputs, dict):
        errors.append("p7_analysis_results.json: missing inputs hashes")
    else:
        if inputs.get("parameters_sha256") != _sha256(params_path):
            errors.append("p7_analysis_results.json: stale inputs.parameters_sha256")
        if inputs.get("analysis_script_sha256") != _sha256(script_path):
            errors.append("p7_analysis_results.json: stale inputs.analysis_script_sha256")
    if results.get("schema_version") != "1.0" or results.get("phase") != "P7":
        errors.append("p7_analysis_results.json: expected schema 1.0 / phase P7")
    if (
        results.get("revision") != "P7-RevA"
        or results.get("status") != "HOST_SIMULATION_REFERENCE_NOT_BENCH_VERIFIED"
    ):
        errors.append("p7_analysis_results.json: revision/status must be P7-RevA host simulation")
    _validate_planner(params, results, errors)
    _validate_authority(params, results, errors)
    _validate_hmi(params, results, errors)
    _validate_comms(params, results, errors)
    _validate_failsafe(params, results, errors)
    flags = results.get("safety_flags")
    if not isinstance(flags, dict):
        errors.append("p7_analysis_results.json: missing safety_flags")
    else:
        for flag in EXPECTED_SAFETY_FLAGS:
            if flags.get(flag) is not True:
                errors.append(f"p7_analysis_results.json: safety_flags.{flag} must be true")
    summary = results.get("summary")
    if not isinstance(summary, dict):
        errors.append("p7_analysis_results.json: missing summary")
        return
    expected_summary: dict[str, Any] = {
        "overall": "PASS_HOST_REFERENCE",
        "planner_pass": True,
        "authority_pass": True,
        "hmi_pass": True,
        "comms_pass": True,
        "failsafe_pass": True,
        "scenario_count": 25,
        "scenarios_passed": 25,
        "scenarios_failed": 0,
        "traceability_rows": 14,
        "route_length_m": 44.491,
        "nominal_route_energy_wh": 2.134863,
        "site_count": 8,
        "replan_skipped_sites": 3,
        "hitl_approval_actions": 2,
        "hitl_approval_time_s": 2.55,
        "approval_countdown_s": 30.0,
        "hold_time_s": 1.05,
        "rth_time_s": 1.75,
        "estop_time_s": 0.85,
        "hotl_allowlist_size": 4,
        "invalid_transfer_safe_stop_count": 4,
        "valid_commands_accepted": 10,
        "attack_cases_rejected": 8,
        "link_health_score": 0.8437,
        "duty_cycle_percent": 2.048,
        "eirp_dbm": 18.0,
        "mean_latency_ms": 179.52,
        "telemetry_period_ms": 500.0,
        "link_loss_timeout_s": 10.0,
        "returning_cases": 2,
        "safe_stop_beacon_cases": 4,
        "placement_inhibited_all_failsafe": True,
        "locks_closed_all_failsafe": True,
        "fail_closed_all": True,
        "release_authority": "NONE_ADVISORY_ONLY_TO_P5_PLACEMENT_GATE",
        "single_placement_gate_remains_only_release_path": True,
        "reference_aead": "REFERENCE_AEAD_STANDIN_NOT_AES_GCM",
        "aes_gcm_validation": False,
        "bench_or_field_evidence": "NONE",
    }
    for key, expected in expected_summary.items():
        actual = summary.get(key)
        if isinstance(expected, float):
            if not _approx(actual, expected, 0.002):
                errors.append(f"p7_analysis_results.json: summary.{key} mismatch")
        elif actual != expected:
            errors.append(f"p7_analysis_results.json: summary.{key} mismatch")


def _validate_csv_outputs(
    project_root: Path, params: dict[str, Any], results: dict[str, Any], errors: list[str]
) -> None:
    planner_rows = _read_csv(
        project_root / DATA / "planner_route.csv",
        PLANNER_COLUMNS,
        "planner_route.csv",
        errors,
    )
    if planner_rows is not None:
        if len(planner_rows) != 10:
            errors.append("planner_route.csv: expected 10 waypoint rows")
        if any(
            row.get("inside_geofence") != "True" or row.get("no_go_clear") != "True"
            for row in planner_rows
        ):
            errors.append(
                "planner_route.csv: every waypoint must be inside geofence and no-go clear"
            )
        result_rows = results.get("planner", {}).get("route_rows", [])
        if isinstance(result_rows, list) and len(result_rows) == len(planner_rows):
            for csv_row, json_row in zip(planner_rows, result_rows, strict=True):
                if not isinstance(json_row, dict):
                    continue
                if csv_row.get("waypoint_id") != json_row.get("waypoint_id") or csv_row.get(
                    "cumulative_m"
                ) != str(json_row.get("cumulative_m")):
                    errors.append("planner_route.csv: waypoint rows mismatch with results JSON")
                    break
        if planner_rows and not _approx(
            float(planner_rows[-1].get("cumulative_m", 0.0)), 44.491, 0.002
        ):
            errors.append("planner_route.csv: final cumulative distance mismatch")
    authority_rows = _read_csv(
        project_root / DATA / "authority_events.csv",
        AUTHORITY_COLUMNS,
        "authority_events.csv",
        errors,
    )
    if authority_rows is not None:
        if len(authority_rows) != 21:
            errors.append("authority_events.csv: expected 21 event rows")
        if any(row.get("passes") != "True" for row in authority_rows):
            errors.append("authority_events.csv: all event rows must pass")
        au2_denials = [
            row
            for row in authority_rows
            if row.get("scenario") == "AU2_hitl_countdown_expiry" and row.get("result") == "DENIED"
        ]
        if len(au2_denials) != 1 or au2_denials[0].get("reason_code") != "APPROVAL_EXPIRED":
            errors.append("authority_events.csv: AU2 expiry denial row invalid")
        au6_rows = [
            row for row in authority_rows if row.get("scenario") == "AU6_invalid_authority_transfer"
        ]
        if len(au6_rows) != 4 or any(row.get("result") != "SAFE_STOP" for row in au6_rows):
            errors.append("authority_events.csv: AU6 rows must all be SAFE_STOP")
    hmi_rows = _read_csv(
        project_root / DATA / "hmi_benchmarks.csv", HMI_COLUMNS, "hmi_benchmarks.csv", errors
    )
    if hmi_rows is not None:
        if len(hmi_rows) != 4:
            errors.append("hmi_benchmarks.csv: expected 4 benchmark rows")
        if any(row.get("passes") != "True" for row in hmi_rows):
            errors.append("hmi_benchmarks.csv: all benchmark rows must pass")
        by_name = {row.get("benchmark"): row for row in hmi_rows}
        expected = {
            "two_step_approval": ("2", 2.55, 5.0),
            "hold": ("1", 1.05, 3.0),
            "rth": ("2", 1.75, 3.0),
            "estop": ("1", 0.85, 3.0),
        }
        for name, (actions, time_s, limit) in expected.items():
            row = by_name.get(name)
            if row is None:
                errors.append(f"hmi_benchmarks.csv: missing benchmark {name}")
                continue
            if row.get("actions") != actions or not _approx(
                float(row.get("time_s", -1)), time_s, 0.002
            ):
                errors.append(f"hmi_benchmarks.csv: {name} mismatch")
            if float(row.get("time_s", 1e9)) > float(limit) or int(row.get("actions", 99)) > int(
                row.get("action_limit", 0)
            ):
                errors.append(f"hmi_benchmarks.csv: {name} exceeds benchmark limits")
    link_rows = _read_csv(
        project_root / DATA / "link_events.csv", LINK_COLUMNS, "link_events.csv", errors
    )
    if link_rows is not None:
        if len(link_rows) != 33:
            errors.append("link_events.csv: expected 33 event rows")
        if any(row.get("passes") != "True" for row in link_rows):
            errors.append("link_events.csv: all event rows must pass")
        for event_name, expected_reason in EXPECTED_TAMPER_REASONS.items():
            matched = [
                row
                for row in link_rows
                if row.get("scenario") == "LK1_aead_frame_integrity"
                and row.get("event") == event_name
            ]
            if (
                len(matched) != 1
                or matched[0].get("result") != "REJECTED"
                or matched[0].get("reason_code") != expected_reason
            ):
                errors.append(f"link_events.csv: tamper row {event_name} invalid")
        valid_commands = [
            row
            for row in link_rows
            if row.get("scenario") == "LK2_replay_stale_unauthorized_reject"
            and row.get("event") == "valid_command"
        ]
        if len(valid_commands) != 10 or any(
            row.get("result") != "ACCEPTED" for row in valid_commands
        ):
            errors.append("link_events.csv: expected 10 accepted valid commands")
        for event_name, expected_reason in EXPECTED_ATTACK_REASONS.items():
            matched = [
                row
                for row in link_rows
                if row.get("scenario") == "LK2_replay_stale_unauthorized_reject"
                and row.get("event") == event_name
            ]
            if (
                len(matched) != 1
                or matched[0].get("result") != "REJECTED"
                or matched[0].get("reason_code") != expected_reason
            ):
                errors.append(f"link_events.csv: attack row {event_name} invalid")
        lk3_events = {
            row.get("event"): row
            for row in link_rows
            if row.get("scenario") == "LK3_key_rotation_revocation_zeroization"
        }
        if (
            lk3_events.get("epoch1_frames_verified", {}).get("result") != "ACCEPTED"
            or lk3_events.get("old_epoch_frame_after_rotation", {}).get("reason_code")
            != "KEY_EPOCH_STALE"
            or lk3_events.get("revoked_device_frame_rejected", {}).get("reason_code")
            != "KEY_REVOKED"
            or lk3_events.get("zeroized_key_use_rejected", {}).get("reason_code")
            != "KEY_ZEROIZED_OR_INVALID"
        ):
            errors.append("link_events.csv: LK3 key lifecycle rows invalid")
    failsafe_rows = _read_csv(
        project_root / DATA / "failsafe_cases.csv",
        FAILSAFE_COLUMNS,
        "failsafe_cases.csv",
        errors,
    )
    if failsafe_rows is not None:
        if len(failsafe_rows) != 6:
            errors.append("failsafe_cases.csv: expected 6 case rows")
        case_params = params.get("failsafe", {}).get("cases", [])
        input_by_id = {str(case.get("id")): case for case in case_params if isinstance(case, dict)}
        for row in failsafe_rows:
            case_id = str(row.get("scenario"))
            source = input_by_id.get(case_id)
            if source is None:
                errors.append(f"failsafe_cases.csv: unknown scenario {case_id}")
                continue
            expected_fs = _expected_failsafe(source, params)
            if row.get("action") != expected_fs["action"] or row.get("rth_feasible") != str(
                expected_fs["rth_feasible"]
            ):
                errors.append(f"failsafe_cases.csv: {case_id} action/feasibility mismatch")
            if not _approx(
                float(row.get("rth_energy_wh", -1)), round(expected_fs["rth_energy"], 6), 2e-6
            ):
                errors.append(f"failsafe_cases.csv: {case_id} rth_energy_wh mismatch")
            if (
                row.get("placement_inhibited") != "True"
                or row.get("locks_closed") != "True"
                or row.get("beacon") != str(expected_fs["beacon"])
                or row.get("passes") != "True"
            ):
                errors.append(f"failsafe_cases.csv: {case_id} safety/beacon flags invalid")
    matrix_rows = _read_csv(
        project_root / DATA / "p7_scenario_matrix.csv",
        MATRIX_COLUMNS,
        "p7_scenario_matrix.csv",
        errors,
    )
    if matrix_rows is not None:
        if len(matrix_rows) != 25:
            errors.append("p7_scenario_matrix.csv: expected 25 rows")
        if any(row.get("passes") != "True" for row in matrix_rows):
            errors.append("p7_scenario_matrix.csv: all scenarios must pass")
        if any(row.get("phase") != "P7" for row in matrix_rows):
            errors.append("p7_scenario_matrix.csv: phase must be P7")
        ids = [row.get("scenario_id") for row in matrix_rows]
        expected_ids = [name for name, _ in EXPECTED_SCENARIOS]
        if ids != expected_ids:
            errors.append("p7_scenario_matrix.csv: scenario ID/order mismatch")
        seeds = {row.get("scenario_id"): row.get("seed") for row in matrix_rows}
        for name, seed in EXPECTED_SCENARIOS:
            if seeds.get(name) != str(seed):
                errors.append(f"p7_scenario_matrix.csv: seed mismatch for {name}")
        for row in matrix_rows:
            evidence = str(row.get("evidence", ""))
            if not evidence.startswith("data/") or not (project_root / P7 / evidence).is_file():
                errors.append(f"p7_scenario_matrix.csv: missing evidence path {evidence}")
                break
        result_matrix = results.get("scenario_matrix")
        if not isinstance(result_matrix, list) or len(result_matrix) != 25:
            errors.append("p7_analysis_results.json: scenario_matrix must contain 25 rows")
    trace_rows = _read_csv(
        project_root / DATA / "p7_traceability.csv", TRACE_COLUMNS, "p7_traceability.csv", errors
    )
    if trace_rows is not None:
        if len(trace_rows) != 14:
            errors.append("p7_traceability.csv: expected 14 rows")
        requirement_ids = _known_requirement_ids(project_root)
        artifact_ids: set[str] = set()
        for row in trace_rows:
            artifact = str(row.get("artifact_id", ""))
            if artifact in artifact_ids:
                errors.append(f"p7_traceability.csv: duplicate artifact {artifact}")
            artifact_ids.add(artifact)
            if row.get("status") != "HOST_REFERENCE_ONLY":
                errors.append(f"p7_traceability.csv: {artifact} status must be HOST_REFERENCE_ONLY")
            path = str(row.get("path", ""))
            if not path or not (project_root / P7 / path).is_file():
                errors.append(f"p7_traceability.csv: {artifact} missing path {path}")
            req_field = ",".join(
                str(row.get(key, ""))
                for key in ("requirements", "software_requirements", "safety_requirements")
            )
            reqs = [item.strip() for item in req_field.split(",") if item.strip()]
            if not reqs:
                errors.append(f"p7_traceability.csv: {artifact} has no requirements")
            for req in reqs:
                if req not in requirement_ids:
                    errors.append(f"p7_traceability.csv: {artifact} unknown requirement ID {req}")
    for csv_path in sorted((project_root / DATA).glob("*.csv")):
        text = csv_path.read_text(encoding="utf-8", errors="replace")
        if FORBIDDEN_IDENTIFIER_RE.search(text):
            errors.append(f"{csv_path.name}: forbidden identifier token")


def _known_requirement_ids(project_root: Path) -> set[str]:
    ids: set[str] = set()
    roots = (
        project_root / "01-requirements/system-requirements",
        project_root / "01-requirements/software-requirements",
        project_root / "01-requirements/safety-requirements",
    )
    for root in roots:
        if not root.is_dir():
            continue
        for path in list(root.glob("*.md")) + list(root.glob("*.csv")):
            text = path.read_text(encoding="utf-8", errors="replace")
            ids.update(re.findall(r"\b(?:SYS|SWR)-[A-Z]+-\d{3}\b", text))
            ids.update(re.findall(r"\bSAF-\d{3}\b", text))
    return ids


def _validate_plots(project_root: Path, errors: list[str]) -> None:
    for name in ("route_geofence.svg", "hmi_action_times.svg", "link_health_failsafe.svg"):
        path = project_root / PLOTS / name
        if not path.is_file():
            errors.append(f"missing P7 plot: {name}")
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        if "<svg" not in text or len(text) < 500:
            errors.append(f"plots/{name}: invalid or empty SVG")
        lowered = text.lower()
        if "host simulation" not in lowered and "host reference" not in lowered:
            errors.append(f"plots/{name}: missing host simulation/reference label")
        if FORBIDDEN_IDENTIFIER_RE.search(text):
            errors.append(f"plots/{name}: forbidden identifier token")


def _validate_regeneration(project_root: Path, errors: list[str]) -> None:
    source_p7 = project_root / P7
    if not (source_p7 / "analysis/run_p7_analysis.py").is_file():
        return
    with tempfile.TemporaryDirectory(prefix="p7_validate_") as tmp:
        tmp_p7 = Path(tmp) / P7
        shutil.copytree(
            source_p7,
            tmp_p7,
            ignore=shutil.ignore_patterns(
                "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"
            ),
        )
        completed = subprocess.run(
            [sys.executable, str(tmp_p7 / "analysis/run_p7_analysis.py")],
            cwd=tmp_p7,
            capture_output=True,
            text=True,
            check=False,
        )
        if completed.returncode != 0:
            errors.append("deterministic regeneration failed: " + completed.stderr.strip()[:200])
            return
        generated_files = sorted(
            [path.relative_to(tmp_p7) for path in (tmp_p7 / "data").glob("*") if path.is_file()]
            + [path.relative_to(tmp_p7) for path in (tmp_p7 / "plots").glob("*") if path.is_file()]
        )
        for relative in generated_files:
            committed = source_p7 / relative
            regenerated = tmp_p7 / relative
            if not committed.is_file():
                errors.append(
                    f"regeneration produced missing committed file: {relative.as_posix()}"
                )
            elif committed.read_bytes() != regenerated.read_bytes():
                errors.append(
                    f"deterministic regeneration mismatch: {relative.as_posix()} differs from parameters/generator output"
                )


def _validate_data_scans(
    params: dict[str, Any], results: dict[str, Any], errors: list[str]
) -> None:
    _scan_json_strings(params, "mission_parameters.json", errors)
    _scan_json_strings(results, "p7_analysis_results.json", errors)


def validate(project_root: Path) -> list[str]:
    errors: list[str] = []
    _validate_docs(project_root, errors)
    params = _load_json_object(
        project_root / DATA / "mission_parameters.json", "mission_parameters.json", errors
    )
    results = _load_json_object(
        project_root / DATA / "p7_analysis_results.json", "p7_analysis_results.json", errors
    )
    if params is not None:
        _validate_parameters(params, errors)
    if params is not None and results is not None:
        _validate_results(project_root, params, results, errors)
        _validate_csv_outputs(project_root, params, results, errors)
        _validate_data_scans(params, results, errors)
    _validate_plots(project_root, errors)
    _validate_regeneration(project_root, errors)
    return errors


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--project-root",
        type=Path,
        default=PROJECT_ROOT,
        help="Project 02 root directory (defaults to this checkout)",
    )
    args = parser.parse_args(argv)
    project_root = args.project_root.resolve()
    errors = validate(project_root)
    if errors:
        for error in errors:
            print(f"P7 validation error: {error}", file=sys.stderr)
        print(
            f"Mission, communications and HMI validation failed with {len(errors)} error(s).",
            file=sys.stderr,
        )
        return 1
    print("Mission and communications validation passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
