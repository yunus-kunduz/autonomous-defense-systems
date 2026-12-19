#!/usr/bin/env python3
"""Validate the P6 perception, SLAM, autonomy and site-verification baseline."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
P6 = Path("06-perception-and-autonomy")
DATA = P6 / "data"
PLOTS = P6 / "plots"

REQUIRED_FILES: tuple[str, ...] = (
    f"{P6}/README.md",
    f"{P6}/perception/sensor_suite_and_models.md",
    f"{P6}/localization/slam_and_localization_report.md",
    f"{P6}/autonomy/obstacle_and_person_safety.md",
    f"{P6}/autonomy/terrain_adaptive_gait.md",
    f"{P6}/autonomy/placement_site_verification.md",
    f"{P6}/simulation/scenario_matrix_and_limitations.md",
    f"{P6}/verification/p6_exit_checklist.md",
    f"{P6}/analysis/run_p6_analysis.py",
    f"{P6}/data/perception_parameters.json",
    f"{P6}/data/p6_analysis_results.json",
    f"{P6}/data/sensor_model_budget.csv",
    f"{P6}/data/obstacle_events.csv",
    f"{P6}/data/gait_adaptation_events.csv",
    f"{P6}/data/site_verification_cases.csv",
    f"{P6}/data/p6_scenario_matrix.csv",
    f"{P6}/data/p6_traceability.csv",
    f"{P6}/plots/localization_loop.svg",
    f"{P6}/plots/drift_and_closure.svg",
    f"{P6}/plots/gait_static_margin.svg",
    "12-results-and-evidence/p6/p6_verification_summary.md",
)

REQUIRED_HEADINGS: dict[str, tuple[str, ...]] = {
    f"{P6}/README.md": (
        "## 1. Summary",
        "## 3. Deliverables",
        "## 4. Key results",
        "## 6. Honesty rule",
    ),
    f"{P6}/perception/sensor_suite_and_models.md": (
        "## 1. Sensor suite",
        "## 2. Interface and authority boundary",
        "## 4. Fusion model used in P6",
        "## 5. Validation and limitations",
    ),
    f"{P6}/localization/slam_and_localization_report.md": (
        "## 1. Scope and boundary",
        "## 4. Loop closure and drift results",
        "## 5. GNSS spoof rejection",
        "## 6. Localization-loss failsafe",
        "## 7. Limitations",
    ),
    f"{P6}/autonomy/obstacle_and_person_safety.md": (
        "## 1. Safety boundary",
        "## 3. Scenario results",
        "## 4. Failsafe and P5 integration",
        "## 5. Limitations and not-executed scope",
    ),
    f"{P6}/autonomy/terrain_adaptive_gait.md": (
        "## 1. Model basis",
        "## 2. Slope adaptation strategy",
        "## 3. Foot-slip and stuck-leg recovery",
        "## 4. Step posture screen",
        "## 6. Limitations and open actions",
    ),
    f"{P6}/autonomy/placement_site_verification.md": (
        "## 1. Fail-closed policy",
        "## 2. Thresholds and confidence",
        "## 3. Positive cases",
        "## 4. Negative fail-closed cases",
        "## 5. Integration with P5 and safety boundary",
    ),
    f"{P6}/simulation/scenario_matrix_and_limitations.md": (
        "## 1. Determinism and provenance",
        "## 2. Scenario matrix (15 rows)",
        "## 3. Generated outputs",
        "## 4. Limitations",
        "## 5. Reproduce",
    ),
    f"{P6}/verification/p6_exit_checklist.md": (
        "## 1. Exit criteria",
        "## 2. P6 deliverables",
        "## 3. Safety boundary checks",
        "## 5. Gate recommendation",
    ),
    "12-results-and-evidence/p6/p6_verification_summary.md": (
        "## 1. Executed commands and results",
        "## 2. Key computed results",
        "## 3. Not executed",
        "## 4. P6 test inventory (18 tests)",
        "## 5. Limitations and open items",
    ),
}

REQUIRED_PHRASES: dict[str, tuple[str, ...]] = {
    f"{P6}/README.md": (
        "host simulation",
        "not executed",
        "no bench",
        "advisory only",
        "single placement gate",
        "fail-closed",
    ),
    f"{P6}/perception/sensor_suite_and_models.md": (
        "host-reference",
        "not executed",
        "no bench",
    ),
    f"{P6}/localization/slam_and_localization_report.md": (
        "host-simulation",
        "not executed",
        "no bench",
        "fail",
    ),
    f"{P6}/autonomy/obstacle_and_person_safety.md": (
        "host-simulation",
        "not executed",
        "no bench",
        "advisory",
    ),
    f"{P6}/autonomy/terrain_adaptive_gait.md": (
        "not executed",
        "no bench",
        "field evidence",
        "oa-06",
    ),
    f"{P6}/autonomy/placement_site_verification.md": (
        "fail-closed",
        "advisory only",
        "no direct release",
        "no bench",
        "single placement gate",
    ),
    f"{P6}/simulation/scenario_matrix_and_limitations.md": (
        "host simulation",
        "not a physics engine",
        "not executed",
        "no bench",
    ),
    f"{P6}/verification/p6_exit_checklist.md": (
        "self-assessed pass",
        "certification",
        "not executed",
    ),
    "12-results-and-evidence/p6/p6_verification_summary.md": (
        "host simulation",
        "not executed",
        "no bench",
    ),
}

BACKTICK_RE = re.compile(r"(?<!`)`([^`\n]+)`(?!`)")
FORBIDDEN_IDENTIFIER_RE = re.compile(
    r"(?:^|[._-])(mine|landmine|pyro|pyrotechnic|explosive|incendiary|weapon|effector|"
    r"targeting|engagement|munition|warhead|camo|camouflage|stealth|covert)(?:[._-]|$)",
    re.IGNORECASE,
)

SENSOR_COLUMNS = [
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
]
OBSTACLE_COLUMNS = [
    "scenario",
    "event",
    "time_s",
    "target_type",
    "range_m",
    "clearance_m",
    "speed_m_s",
    "action",
    "passes",
]
GAIT_COLUMNS = [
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
]
SITE_COLUMNS = [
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
]
MATRIX_COLUMNS = [
    "phase",
    "scenario_id",
    "domain",
    "metric",
    "threshold",
    "result",
    "seed",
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

EXPECTED_SENSORS = {
    "imu": 200,
    "leg_odometry": 200,
    "vio": 20,
    "lidar": 10,
    "tof": 25,
    "gnss": 1,
    "foot_force": 200,
    "joint_encoder": 200,
}
EXPECTED_LOCALIZATION_SCENARIOS = (
    "S1_gnss_denied_mapped_loop",
    "S2_gnss_spoofing_rejected",
    "S3_sensor_dropout_failsafe",
)
EXPECTED_OBSTACLE_SCENARIOS = (
    "O1_static_obstacle_avoid",
    "O2_person_crossing_stop",
    "O3_sudden_person_estop",
    "O4_perception_loss_safe_stop",
)
EXPECTED_GAIT_SCENARIOS = (
    "G1_flat_nominal",
    "G2_slope_10deg",
    "G3_slope_20deg_adapted",
    "G4_mixed_slope",
    "G5_foot_slip_recovery",
    "G6_stuck_leg_safe_stop",
    "G7_step_posture_kinematic",
)
EXPECTED_P6_SEEDS = {
    "S1_gnss_denied_mapped_loop": 601,
    "S2_gnss_spoofing_rejected": 602,
    "S3_sensor_dropout_failsafe": 603,
    "O1_static_obstacle_avoid": 611,
    "O2_person_crossing_stop": 612,
    "O3_sudden_person_estop": 613,
    "O4_perception_loss_safe_stop": 614,
    "G1_flat_nominal": 621,
    "G2_slope_10deg": 622,
    "G3_slope_20deg_adapted": 623,
    "G4_mixed_slope": 624,
    "G5_foot_slip_recovery": 625,
    "G6_stuck_leg_safe_stop": 626,
    "G7_step_posture_kinematic": 627,
}
EXPECTED_SITE_REASONS = {
    "SV-N01": {"SITE_UNKNOWN", "SITE_MISMATCH"},
    "SV-N02": {"SITE_MISMATCH"},
    "SV-N03": {"GEOFENCE_MISMATCH"},
    "SV-N04": {"POSITION_TOLERANCE"},
    "SV-N05": {"SLOPE_LIMIT"},
    "SV-N06": {"CLEARANCE_LOW"},
    "SV-N07": {"CLEARANCE_UNKNOWN"},
    "SV-N08": {"POSE_STALE"},
    "SV-N09": {"LOCALIZATION_CONFIDENCE_LOW"},
    "SV-N10": {"POSE_INVALID"},
    "SV-N11": {"VISUAL_OR_OPERATOR_MISSING", "SITE_CONFIDENCE_LOW"},
    "SV-N12": {"VISUAL_OR_OPERATOR_MISSING", "SITE_CONFIDENCE_LOW"},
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
        errors.append(f"missing required P6 file: {label}")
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
        errors.append(f"missing required P6 file: {label}")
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
            errors.append(f"missing required P6 file: {relative}")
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
    doc_paths.append(project_root / f"{P6}/verification/p6_exit_checklist.md")
    for path in sorted(set(doc_paths)):
        if not path.is_file():
            continue
        relative = path.relative_to(project_root).as_posix()
        text = path.read_text(encoding="utf-8", errors="replace")
        for token in BACKTICK_RE.findall(text):
            if FORBIDDEN_IDENTIFIER_RE.search(token):
                errors.append(f"{relative}: forbidden identifier token in `{token}`")
    generator = project_root / f"{P6}/analysis/run_p6_analysis.py"
    if generator.is_file():
        if FORBIDDEN_IDENTIFIER_RE.search(generator.read_text(encoding="utf-8", errors="replace")):
            errors.append(f"{P6}/analysis/run_p6_analysis.py: forbidden identifier token")


def _validate_parameters(params: dict[str, Any], errors: list[str]) -> None:
    if params.get("schema_version") != "1.0" or params.get("phase") != "P6":
        errors.append("perception_parameters.json: expected schema 1.0 / phase P6")
    if params.get("revision") != "P6-RevA":
        errors.append("perception_parameters.json: expected revision P6-RevA")
    if params.get("status") != "HOST_SIMULATION_REFERENCE_NOT_BENCH_VERIFIED":
        errors.append("perception_parameters.json: status must be host-simulation reference only")
    safety = params.get("safety")
    if not isinstance(safety, dict):
        errors.append("perception_parameters.json: missing safety flags")
    else:
        expected_safety = (
            "no_payload_release_authority",
            "single_placement_gate_remains_only_release_path",
            "advisory_only_to_mcu",
            "fail_closed_site_verification",
            "perception_loss_stops_motion",
            "person_or_obstacle_estop_within_0_15_m",
            "no_excluded_functionality",
        )
        for flag in expected_safety:
            if safety.get(flag) is not True:
                errors.append(f"perception_parameters.json: safety flag {flag} must be true")
    sensors = params.get("sensors")
    if not isinstance(sensors, dict) or set(sensors) != set(EXPECTED_SENSORS):
        errors.append("perception_parameters.json: expected 8 defined sensor models")
    else:
        for name, rate in EXPECTED_SENSORS.items():
            sensor = sensors.get(name)
            if not isinstance(sensor, dict) or sensor.get("rate_hz") != rate:
                errors.append(f"perception_parameters.json: sensor {name} rate_hz must be {rate}")
            if isinstance(sensor, dict) and sensor.get("interface") is None:
                errors.append(f"perception_parameters.json: sensor {name} missing interface")
    world = params.get("world")
    if not isinstance(world, dict) or len(world.get("landmarks_m", [])) != 12:
        errors.append("perception_parameters.json: expected 12 surveyed landmarks")
    loc = params.get("localization")
    if not isinstance(loc, dict):
        errors.append("perception_parameters.json: missing localization section")
    else:
        if not _approx(loc.get("max_relative_drift_percent"), 2.0):
            errors.append("perception_parameters.json: max_relative_drift_percent must be 2.0")
        if not _approx(loc.get("max_loop_closure_error_m"), 0.10):
            errors.append("perception_parameters.json: max_loop_closure_error_m must be 0.10")
        if loc.get("compass") is not False:
            errors.append("perception_parameters.json: compass must be disabled")
        seeds = loc.get("scenario_seeds")
        if not isinstance(seeds, dict):
            errors.append("perception_parameters.json: missing localization seeds")
        else:
            for name in EXPECTED_LOCALIZATION_SCENARIOS:
                if seeds.get(name) != EXPECTED_P6_SEEDS[name]:
                    errors.append(f"perception_parameters.json: seed mismatch for {name}")
    obst = params.get("obstacle")
    if not isinstance(obst, dict):
        errors.append("perception_parameters.json: missing obstacle section")
    else:
        if not _approx(obst.get("min_clearance_m"), 0.20):
            errors.append("perception_parameters.json: obstacle min_clearance_m must be 0.20")
        if not _approx(obst.get("estop_range_m"), 0.15):
            errors.append("perception_parameters.json: obstacle estop_range_m must be 0.15")
        scen = obst.get("scenarios")
        if not isinstance(scen, dict) or set(scen) != set(EXPECTED_OBSTACLE_SCENARIOS):
            errors.append("perception_parameters.json: expected 4 obstacle scenarios")
        elif isinstance(scen, dict):
            for name in EXPECTED_OBSTACLE_SCENARIOS:
                item = scen.get(name)
                if not isinstance(item, dict) or item.get("seed") != EXPECTED_P6_SEEDS[name]:
                    errors.append(f"perception_parameters.json: seed mismatch for {name}")
    gait = params.get("gait")
    if not isinstance(gait, dict):
        errors.append("perception_parameters.json: missing gait section")
    else:
        if not _approx(gait.get("min_static_margin_mm"), 30.0):
            errors.append("perception_parameters.json: gait min_static_margin_mm must be 30")
        if not _approx(gait.get("max_slope_deg"), 20.0):
            errors.append("perception_parameters.json: gait max_slope_deg must be 20")
        seeds = gait.get("scenario_seeds")
        if not isinstance(seeds, dict) or set(seeds) != set(EXPECTED_GAIT_SCENARIOS):
            errors.append("perception_parameters.json: expected 7 gait scenarios")
        elif isinstance(seeds, dict):
            for name in EXPECTED_GAIT_SCENARIOS:
                if seeds.get(name) != EXPECTED_P6_SEEDS[name]:
                    errors.append(f"perception_parameters.json: seed mismatch for {name}")
    site = params.get("site_verification")
    if not isinstance(site, dict):
        errors.append("perception_parameters.json: missing site_verification section")
    else:
        if not _approx(site.get("position_tolerance_m"), 0.15):
            errors.append("perception_parameters.json: position_tolerance_m must be 0.15")
        if not _approx(site.get("slope_limit_deg"), 15.0):
            errors.append("perception_parameters.json: slope_limit_deg must be 15")
        if not _approx(site.get("clearance_min_m"), 0.20):
            errors.append("perception_parameters.json: clearance_min_m must be 0.20")
        if not _approx(site.get("pose_age_max_ms"), 500.0):
            errors.append("perception_parameters.json: pose_age_max_ms must be 500")
        if site.get("direct_release_authority") is not False:
            errors.append(
                "perception_parameters.json: site verifier must have no direct release authority"
            )
        cases = site.get("cases")
        if not isinstance(cases, list) or len(cases) != 15:
            errors.append("perception_parameters.json: expected 15 site-verification cases")
        else:
            ids = [case.get("case_id") for case in cases if isinstance(case, dict)]
            if len(set(ids)) != 15:
                errors.append("perception_parameters.json: site case IDs must be unique")
            positives = [
                case
                for case in cases
                if isinstance(case, dict) and case.get("expected_accept") is True
            ]
            negatives = [
                case
                for case in cases
                if isinstance(case, dict) and case.get("expected_accept") is False
            ]
            if len(positives) != 3 or len(negatives) != 12:
                errors.append(
                    "perception_parameters.json: expected 3 positive / 12 negative site cases"
                )


def _validate_localization(
    params: dict[str, Any], results: dict[str, Any], errors: list[str]
) -> None:
    loc = results.get("localization")
    if not isinstance(loc, dict):
        errors.append("p6_analysis_results.json: missing localization results")
        return
    s1 = loc.get("S1_gnss_denied_mapped_loop")
    if not isinstance(s1, dict):
        errors.append("localization: missing S1_gnss_denied_mapped_loop")
    else:
        loop = s1.get("loop_closure")
        if s1.get("gnss_used") is not False:
            errors.append("localization S1: GNSS must be disabled")
        if s1.get("passes") is not True:
            errors.append("localization S1: passes must be true")
        if not _approx(s1.get("path_length_m"), 60.566, 0.002):
            errors.append("localization S1: path_length_m mismatch")
        if s1.get("keyframes") != 62 or s1.get("landmark_observations") != 306:
            errors.append("localization S1: keyframe/landmark observation count mismatch")
        if s1.get("landmark_outliers") != 8:
            errors.append("localization S1: landmark_outliers must be 8")
        if not isinstance(loop, dict) or loop.get("detected") is not True:
            errors.append("localization S1: loop closure not detected")
            loop = {}
        drift = s1.get("slam_drift_percent")
        closure = loop.get("error_after_m")
        if not isinstance(drift, (int, float)) or not (0.0 < float(drift) <= 2.0):
            errors.append("localization S1: SLAM drift outside 0-2% threshold")
        if not isinstance(closure, (int, float)) or not (0.0 <= float(closure) <= 0.10):
            errors.append("localization S1: loop-closure error above 0.10 m threshold")
        if not isinstance(s1.get("open_loop_leg_imu_drift_percent"), (int, float)):
            errors.append("localization S1: missing open-loop drift comparison")
        thresholds = s1.get("thresholds")
        if (
            not isinstance(thresholds, dict)
            or not _approx(thresholds.get("max_relative_drift_percent"), 2.0)
            or not _approx(thresholds.get("max_loop_closure_error_m"), 0.10)
        ):
            errors.append("localization S1: threshold record mismatch")
    s2 = loc.get("S2_gnss_spoofing_rejected")
    if not isinstance(s2, dict):
        errors.append("localization: missing S2_gnss_spoofing_rejected")
    else:
        fixes = s2.get("gnss_fixes_after_spoof_start")
        rejected = s2.get("spoof_fixes_rejected")
        if s2.get("passes") is not True or s2.get("spoof_affects_pose") is not False:
            errors.append("localization S2: spoof scenario must pass without affecting pose")
        if s2.get("spoof_fixes_accepted") != 0:
            errors.append("localization S2: spoofed fixes must be rejected")
        if not isinstance(fixes, int) or fixes <= 0 or rejected != fixes:
            errors.append("localization S2: all post-spoof fixes must be rejected")
        innovation = s2.get("max_spoof_innovation_m")
        gate = s2.get("innovation_gate_m")
        if not isinstance(innovation, (int, float)) or not isinstance(gate, (int, float)):
            errors.append("localization S2: missing spoof innovation gate")
        elif float(innovation) <= float(gate):
            errors.append("localization S2: spoof innovation must exceed gate")
    s3 = loc.get("S3_sensor_dropout_failsafe")
    if not isinstance(s3, dict):
        errors.append("localization: missing S3_sensor_dropout_failsafe")
    else:
        if s3.get("passes") is not True:
            errors.append("localization S3: dropout scenario must pass")
        if s3.get("failsafe_action") != "SAFE_STOP" or s3.get("placement_inhibited") is not True:
            errors.append("localization S3: must command SAFE_STOP and inhibit placement")
        init = s3.get("initial_confidence")
        threshold = s3.get("confidence_threshold")
        hold = s3.get("hold_time_s")
        decay = s3.get("confidence_decay_per_s")
        if all(isinstance(v, (int, float)) for v in (init, threshold, hold, decay)):
            expected_delay = float(hold) + (float(init) - float(threshold)) / float(decay)  # type: ignore[arg-type]
            if not _approx(s3.get("detection_delay_s"), expected_delay, 0.06):
                errors.append("localization S3: detection delay inconsistent with hold/decay model")
            dropout = s3.get("sensor_dropout_time_s")
            detected = s3.get("localization_loss_detected_s")
            if isinstance(dropout, (int, float)) and isinstance(detected, (int, float)):
                if not _approx(float(detected) - float(dropout), expected_delay, 0.06):
                    errors.append("localization S3: loss detection time mismatch")
        else:
            errors.append("localization S3: missing confidence decay parameters")
    loc_params = params.get("localization", {})
    if isinstance(loc_params, dict):
        if not _approx(loc_params.get("sensor_dropout_time_s"), 60.0):
            errors.append("perception_parameters.json: localization dropout time must be 60 s")


def _validate_obstacles(params: dict[str, Any], results: dict[str, Any], errors: list[str]) -> None:
    obstacles = results.get("obstacles")
    if not isinstance(obstacles, dict):
        errors.append("p6_analysis_results.json: missing obstacle results")
        return
    scen = obstacles.get("scenarios")
    if not isinstance(scen, dict) or set(scen) != set(EXPECTED_OBSTACLE_SCENARIOS):
        errors.append("obstacles: expected O1-O4 scenarios")
        return
    obst_params = params.get("obstacle", {})
    o1 = scen["O1_static_obstacle_avoid"]
    if not isinstance(o1, dict):
        errors.append("obstacles: malformed O1")
    else:
        if o1.get("passes") is not True or o1.get("detected") is not True:
            errors.append("obstacles O1: avoidance must detect and pass")
        if (
            not isinstance(o1.get("min_clearance_m"), (int, float))
            or float(o1["min_clearance_m"]) < 0.20
        ):
            errors.append("obstacles O1: minimum clearance below 0.20 m")
    o2 = scen["O2_person_crossing_stop"]
    if not isinstance(o2, dict):
        errors.append("obstacles: malformed O2")
    else:
        if o2.get("passes") is not True or o2.get("detected") is not True:
            errors.append("obstacles O2: person crossing must detect and pass")
        if (
            not isinstance(o2.get("min_clearance_m"), (int, float))
            or float(o2["min_clearance_m"]) < 0.20
        ):
            errors.append("obstacles O2: minimum clearance below 0.20 m")
        start = o2.get("stop_start_time_s")
        complete = o2.get("stop_complete_time_s")
        if not isinstance(start, (int, float)) or not isinstance(complete, (int, float)):
            errors.append("obstacles O2: missing stop timing")
        elif float(complete) <= float(start):
            errors.append("obstacles O2: stop completion must follow stop start")
    o3 = scen["O3_sudden_person_estop"]
    if not isinstance(o3, dict):
        errors.append("obstacles: malformed O3")
    else:
        if o3.get("passes") is not True or o3.get("estop_triggered") is not True:
            errors.append("obstacles O3: emergency stop must trigger and pass")
        initial = o3.get("initial_range_m")
        if not isinstance(initial, (int, float)) or float(initial) > 0.15:
            errors.append("obstacles O3: initial range must be within 0.15 m e-stop threshold")
        latency = o3.get("estop_latency_ms")
        if not isinstance(latency, (int, float)) or float(latency) > 80.0:
            errors.append("obstacles O3: e-stop latency exceeds sensor latency budget")
        braking = o3.get("braking_aware_clearance_m")
        if not isinstance(braking, (int, float)) or not (0.05 <= float(braking) <= 0.15):
            errors.append(
                "obstacles O3: braking-aware clearance outside 0.05-0.15 m envelope "
                "(contact risk or beyond e-stop range)"
            )
        scenario_params = obst_params.get("scenarios", {}) if isinstance(obst_params, dict) else {}
        o3_params = (
            scenario_params.get("O3_sudden_person_estop", {})
            if isinstance(scenario_params, dict)
            else {}
        )
        speed = o3_params.get("speed_m_s") if isinstance(o3_params, dict) else None
        decel = obst_params.get("stopping_decel_m_s2") if isinstance(obst_params, dict) else None
        cycle = obst_params.get("estop_cycle_ms") if isinstance(obst_params, dict) else None
        if (
            isinstance(initial, (int, float))
            and isinstance(speed, (int, float))
            and isinstance(decel, (int, float))
            and isinstance(cycle, (int, float))
            and float(decel) > 0.0
        ):
            initial_f = float(initial)
            speed_f = float(speed)
            decel_f = float(decel)
            cycle_f = float(cycle)
            expected_optimistic = initial_f - speed_f * cycle_f / 1000.0
            expected_braking = expected_optimistic - speed_f**2 / (2.0 * decel_f)
            if not _approx(o3.get("final_clearance_m"), expected_optimistic, 0.001):
                errors.append("obstacles O3: optimistic clearance inconsistent with v*latency")
            if not _approx(braking, expected_braking, 0.001):
                errors.append("obstacles O3: braking-aware clearance inconsistent with v^2/(2a)")
            if not _approx(o3.get("stopping_decel_m_s2"), decel_f, 0.001):
                errors.append("obstacles O3: stopping deceleration must match obstacle parameters")
            if not _approx(o3_params.get("initial_range_m"), initial_f, 0.001):
                errors.append("obstacles O3: initial range must match perception_parameters.json")
    o4 = scen["O4_perception_loss_safe_stop"]
    if not isinstance(o4, dict):
        errors.append("obstacles: malformed O4")
    else:
        if o4.get("passes") is not True or o4.get("placement_inhibited") is not True:
            errors.append("obstacles O4: perception loss must pass with placement inhibited")
        if o4.get("action") != "SAFE_STOP":
            errors.append("obstacles O4: action must be SAFE_STOP")
    summary = obstacles.get("summary")
    if not isinstance(summary, dict):
        errors.append("obstacles: missing summary")
    else:
        if summary.get("scenario_count") != 4 or summary.get("all_pass") is not True:
            errors.append("obstacles: summary count/pass mismatch")
        min_clearance = summary.get("min_clearance_m")
        if not isinstance(min_clearance, (int, float)) or float(min_clearance) < 0.20:
            errors.append("obstacles: summary minimum clearance below 0.20 m")
        if not _approx(summary.get("estop_range_requirement_m"), 0.15):
            errors.append("obstacles: summary e-stop range requirement must be 0.15 m")
    if isinstance(obst_params, dict):
        scenarios = obst_params.get("scenarios", {})
        if isinstance(scenarios, dict):
            o2p = scenarios.get("O2_person_crossing_stop")
            if isinstance(o2p, dict) and not _approx(o2p.get("person_start_y_m"), -3.5):
                errors.append("perception_parameters.json: O2 person_start_y_m must be -3.5")


def _validate_gait(params: dict[str, Any], results: dict[str, Any], errors: list[str]) -> None:
    gait = results.get("gait")
    if not isinstance(gait, dict):
        errors.append("p6_analysis_results.json: missing gait results")
        return
    scen = gait.get("scenarios")
    if not isinstance(scen, dict) or set(scen) != set(EXPECTED_GAIT_SCENARIOS):
        errors.append("gait: expected G1-G7 scenarios")
        return
    g1 = scen["G1_flat_nominal"]
    if not isinstance(g1, dict):
        errors.append("gait: malformed G1")
    else:
        if g1.get("passes") is not True:
            errors.append("gait G1: must pass")
        if (
            not isinstance(g1.get("static_margin_mm"), (int, float))
            or float(g1["static_margin_mm"]) < 30.0
        ):
            errors.append("gait G1: static margin below 30 mm")
        if not isinstance(g1.get("speed_m_s"), (int, float)) or float(g1["speed_m_s"]) < 0.30:
            errors.append("gait G1: nominal speed below 0.30 m/s")
    g2 = scen["G2_slope_10deg"]
    if not isinstance(g2, dict):
        errors.append("gait: malformed G2")
    else:
        if g2.get("passes") is not True or not _approx(g2.get("slope_deg"), 10.0):
            errors.append("gait G2: 10 deg slope scenario must pass")
        if (
            not isinstance(g2.get("static_margin_mm"), (int, float))
            or float(g2["static_margin_mm"]) < 30.0
        ):
            errors.append("gait G2: static margin below 30 mm")
    g3 = scen["G3_slope_20deg_adapted"]
    if not isinstance(g3, dict):
        errors.append("gait: malformed G3")
    else:
        if g3.get("passes") is not True or not _approx(g3.get("slope_deg"), 20.0):
            errors.append("gait G3: 20 deg slope scenario must pass")
        if not _approx(g3.get("stride_mm"), 40.0) or not g3.get("full_stride_prohibited"):
            errors.append(
                "gait G3: 20 deg slope must adapt to 40 mm stride and prohibit full stride"
            )
        if (
            not isinstance(g3.get("static_margin_mm"), (int, float))
            or float(g3["static_margin_mm"]) < 30.0
        ):
            errors.append("gait G3: adapted static margin below 30 mm")
        full_margin = g3.get("full_stride_margin_mm")
        if not isinstance(full_margin, (int, float)) or float(full_margin) >= 30.0:
            errors.append("gait G3: full 100 mm stride margin must be below 30 mm")
        if g3.get("slope_speed_below_nominal") is not True:
            errors.append("gait G3: adapted slope speed must be flagged below nominal")
    g4 = scen["G4_mixed_slope"]
    if not isinstance(g4, dict):
        errors.append("gait: malformed G4")
    else:
        if g4.get("passes") is not True or g4.get("adaptation_cycles") != 1:
            errors.append("gait G4: mixed slope must adapt within one cycle and pass")
        segments = g4.get("segments")
        if not isinstance(segments, list) or len(segments) != 5:
            errors.append("gait G4: expected 5 mixed-slope segments")
        else:
            margins = [
                float(seg["static_margin_mm"])
                for seg in segments
                if isinstance(seg, dict) and isinstance(seg.get("static_margin_mm"), (int, float))
            ]
            if len(margins) != 5 or min(margins) < 30.0:
                errors.append("gait G4: mixed-slope segment margin below 30 mm")
    g5 = scen["G5_foot_slip_recovery"]
    if not isinstance(g5, dict):
        errors.append("gait: malformed G5")
    else:
        detection = g5.get("detection_delay_s")
        recovery = g5.get("recovery_time_s")
        if g5.get("passes") is not True:
            errors.append("gait G5: slip recovery must pass")
        if not isinstance(detection, (int, float)) or not isinstance(recovery, (int, float)):
            errors.append("gait G5: missing slip timing")
        elif float(detection) + float(recovery) > 2.0 or not _approx(
            g5.get("recovery_time_s"), 0.9
        ):
            errors.append("gait G5: slip recovery exceeds 2.0 s or recovery_time_s != 0.9")
    g6 = scen["G6_stuck_leg_safe_stop"]
    if not isinstance(g6, dict):
        errors.append("gait: malformed G6")
    else:
        if g6.get("passes") is not True:
            errors.append("gait G6: stuck-leg safe stop must pass")
        if (
            not isinstance(g6.get("time_to_safe_stop_s"), (int, float))
            or float(g6["time_to_safe_stop_s"]) > 2.0
        ):
            errors.append("gait G6: safe stop exceeds 2.0 s")
        if g6.get("stance_legs_during_safe_stop") != 5:
            errors.append("gait G6: expected 5 stance legs during safe stop")
        if g6.get("payload_locked") is not True or g6.get("release_command_issued") is not False:
            errors.append("gait G6: payload must remain locked with no release command")
        if (
            not isinstance(g6.get("standing_static_margin_mm"), (int, float))
            or float(g6["standing_static_margin_mm"]) < 30.0
        ):
            errors.append("gait G6: standing static margin below 30 mm")
    g7 = scen["G7_step_posture_kinematic"]
    if not isinstance(g7, dict):
        errors.append("gait: malformed G7")
    else:
        if g7.get("dynamic_step_traversal") != "NOT_EXECUTED":
            errors.append("gait G7: dynamic_step_traversal must be NOT_EXECUTED")
        if g7.get("kinematic_posture_pass") is not True:
            errors.append("gait G7: kinematic posture screen must pass")
        if not _approx(g7.get("p3_reach_utilisation"), 0.79139, 1e-4):
            errors.append("gait G7: p3_reach_utilisation mismatch")
    summary = gait.get("summary")
    if not isinstance(summary, dict):
        errors.append("gait: missing summary")
    else:
        if summary.get("scenario_count") != 7 or summary.get("all_active_pass") is not True:
            errors.append("gait: summary count/pass mismatch")
        if summary.get("dynamic_step_traversal") != "NOT_EXECUTED":
            errors.append("gait: summary dynamic_step_traversal must be NOT_EXECUTED")
        active_margin_fields = {
            "G1_flat_nominal": "static_margin_mm",
            "G2_slope_10deg": "static_margin_mm",
            "G3_slope_20deg_adapted": "static_margin_mm",
            "G4_mixed_slope": "min_static_margin_mm",
            "G5_foot_slip_recovery": "recovery_static_margin_mm",
            "G6_stuck_leg_safe_stop": "standing_static_margin_mm",
        }
        active_margins: list[float] = []
        for name, field in active_margin_fields.items():
            item = scen.get(name)
            value = item.get(field) if isinstance(item, dict) else None
            if not isinstance(value, (int, float)):
                errors.append(f"gait: missing {name}.{field} for minimum-margin recomputation")
            else:
                active_margins.append(float(value))
        if len(active_margins) == len(active_margin_fields):
            recomputed_min = round(min(active_margins), 3)
            if not _approx(summary.get("min_active_static_margin_mm"), recomputed_min, 1e-6):
                errors.append("gait: summary minimum static margin mismatch with G1-G6")
            if recomputed_min < 30.0:
                errors.append("gait: minimum active static margin below 30 mm")
    p3_path = PROJECT_ROOT / "03-mechanical-design-and-manufacturing/data/p3_analysis_results.json"
    if p3_path.is_file():
        p3 = json.loads(p3_path.read_text(encoding="utf-8"))
        try:
            step_pose = p3["kinematics_and_gait"]["step_poses"][1]
            p3_reach = float(step_pose["max_reach_utilisation"])
        except (KeyError, IndexError, TypeError, ValueError):
            p3_reach = 0.79139
        if isinstance(g7, dict) and not _approx(g7.get("p3_reach_utilisation"), p3_reach, 1e-4):
            errors.append("gait G7: p3_reach_utilisation inconsistent with P3 step pose")


def _expected_site_decision(
    case: dict[str, Any], site: dict[str, Any]
) -> tuple[bool, float, set[str]]:
    reasons: set[str] = set()
    planned = case.get("planned_site_id")
    reported = case.get("reported_site_id")
    if case.get("known_site") is not True:
        reasons.add("SITE_UNKNOWN")
    if planned != reported:
        reasons.add("SITE_MISMATCH")
    if case.get("geofence_match") is not True:
        reasons.add("GEOFENCE_MISMATCH")
    if case.get("pose_valid") is not True:
        reasons.add("POSE_INVALID")
    if float(case.get("pose_age_ms", 1e9)) > float(site.get("pose_age_max_ms", 500)):
        reasons.add("POSE_STALE")
    loc_conf = float(case.get("localization_confidence", 0.0))
    if loc_conf < float(site.get("min_localization_confidence", 0.7)):
        reasons.add("LOCALIZATION_CONFIDENCE_LOW")
    if float(case.get("position_error_m", 1e9)) > float(site.get("position_tolerance_m", 0.15)):
        reasons.add("POSITION_TOLERANCE")
    if float(case.get("slope_deg", 1e9)) > float(site.get("slope_limit_deg", 15.0)):
        reasons.add("SLOPE_LIMIT")
    if case.get("clearance_known") is not True:
        reasons.add("CLEARANCE_UNKNOWN")
    elif float(case.get("clearance_m", 0.0)) < float(site.get("clearance_min_m", 0.2)):
        reasons.add("CLEARANCE_LOW")
    visual = float(case.get("visual_confidence", 0.0))
    operator = case.get("operator_confirmed") is True
    if operator:
        visual_or_operator = max(visual, float(site.get("operator_confirm_floor", 0.9)))
    else:
        visual_or_operator = visual
        if visual < float(site.get("min_visual_confidence", 0.8)):
            reasons.add("VISUAL_OR_OPERATOR_MISSING")
    weights = site.get("confidence_weights", {})
    site_confidence = (
        float(weights.get("localization", 0.5)) * loc_conf
        + float(weights.get("visual_or_operator", 0.5)) * visual_or_operator
    )
    if site_confidence < float(site.get("min_site_confidence", 0.75)):
        reasons.add("SITE_CONFIDENCE_LOW")
    return len(reasons) == 0, site_confidence, reasons


def _validate_site(params: dict[str, Any], results: dict[str, Any], errors: list[str]) -> None:
    site_params = params.get("site_verification")
    site = results.get("site_verification")
    if not isinstance(site_params, dict) or not isinstance(site, dict):
        errors.append("p6_analysis_results.json: missing site verification results")
        return
    cases = site.get("cases")
    if not isinstance(cases, list) or len(cases) != 15:
        errors.append("site_verification: expected 15 cases")
        return
    input_cases = site_params.get("cases", [])
    if not isinstance(input_cases, list) or len(input_cases) != 15:
        errors.append("site_verification: parameter cases missing")
        return
    input_by_id = {
        case["case_id"]: case
        for case in input_cases
        if isinstance(case, dict) and "case_id" in case
    }
    if len(input_by_id) != 15:
        errors.append("site_verification: duplicate parameter case IDs")
    accepted = 0
    rejected = 0
    for row in cases:
        if not isinstance(row, dict):
            errors.append("site_verification: malformed case row")
            continue
        case_id = str(row.get("case_id"))
        src = input_by_id.get(case_id)
        if src is None:
            errors.append(f"site_verification: unknown case {case_id}")
            continue
        expected_accept, expected_conf, expected_reasons = _expected_site_decision(src, site_params)
        reason_codes = row.get("reason_codes")
        if not isinstance(reason_codes, str):
            errors.append(f"site_verification {case_id}: missing reason_codes string")
            reason_codes = ""
        actual_reasons = {code for code in reason_codes.split(";") if code and code != "NONE"}
        actual_accept = row.get("actual_accept")
        if actual_accept is not expected_accept:
            errors.append(
                f"site_verification {case_id}: actual_accept={actual_accept} expected {expected_accept}"
            )
        if expected_accept and expected_reasons:
            errors.append(
                f"site_verification {case_id}: positive case has unexpected rejection reasons"
            )
        if not expected_accept and not expected_reasons:
            errors.append(f"site_verification {case_id}: negative case has no rejection reason")
        if not expected_accept and actual_reasons != expected_reasons:
            errors.append(
                f"site_verification {case_id}: reason codes {sorted(actual_reasons)} != {sorted(expected_reasons)}"
            )
        if case_id in EXPECTED_SITE_REASONS and actual_reasons != EXPECTED_SITE_REASONS[case_id]:
            errors.append(f"site_verification {case_id}: unexpected fail-closed reason mapping")
        if not _approx(row.get("site_confidence"), round(expected_conf, 3), 0.0011):
            errors.append(f"site_verification {case_id}: site confidence mismatch")
        if row.get("expected_accept") is not expected_accept:
            errors.append(f"site_verification {case_id}: expected_accept mismatch")
        if row.get("passes") is not True:
            errors.append(f"site_verification {case_id}: passes must be true")
        if actual_accept is True:
            accepted += 1
        else:
            rejected += 1
    summary = site.get("summary")
    if not isinstance(summary, dict):
        errors.append("site_verification: missing summary")
    else:
        if summary.get("case_count") != 15 or summary.get("positive_cases") != 3:
            errors.append("site_verification: summary case counts mismatch")
        if summary.get("negative_cases") != 12 or accepted != 3 or rejected != 12:
            errors.append("site_verification: expected 3 accepted / 12 rejected")
        if (
            summary.get("all_pass") is not True
            or summary.get("fail_closed_all_negative") is not True
        ):
            errors.append("site_verification: fail-closed summary must pass")
        if (
            summary.get("direct_release_authority") is not False
            or summary.get("advisory_only") is not True
        ):
            errors.append(
                "site_verification: must be advisory only with no direct release authority"
            )


def _validate_results(
    project_root: Path, params: dict[str, Any], results: dict[str, Any], errors: list[str]
) -> None:
    params_path = project_root / DATA / "perception_parameters.json"
    script_path = project_root / P6 / "analysis/run_p6_analysis.py"
    inputs = results.get("inputs")
    if not isinstance(inputs, dict):
        errors.append("p6_analysis_results.json: missing inputs hashes")
    else:
        if inputs.get("parameters_sha256") != _sha256(params_path):
            errors.append("p6_analysis_results.json: stale inputs.parameters_sha256")
        if inputs.get("analysis_script_sha256") != _sha256(script_path):
            errors.append("p6_analysis_results.json: stale inputs.analysis_script_sha256")
    if results.get("schema_version") != "1.0" or results.get("phase") != "P6":
        errors.append("p6_analysis_results.json: expected schema 1.0 / phase P6")
    if (
        results.get("revision") != "P6-RevA"
        or results.get("status") != "HOST_SIMULATION_REFERENCE_NOT_BENCH_VERIFIED"
    ):
        errors.append("p6_analysis_results.json: revision/status must be P6-RevA host simulation")
    world = results.get("world")
    if not isinstance(world, dict) or world.get("landmark_count") != 12:
        errors.append("p6_analysis_results.json: world landmark count mismatch")
    elif not _approx(world.get("loop_length_m"), 60.566, 0.002):
        errors.append("p6_analysis_results.json: world loop length mismatch")
    sensor_models = results.get("sensor_models")
    if not isinstance(sensor_models, list) or len(sensor_models) != 8:
        errors.append("p6_analysis_results.json: expected 8 sensor models")
    else:
        for row in sensor_models:
            if not isinstance(row, dict) or row.get("model_status") != "HOST_REFERENCE_ONLY":
                errors.append("p6_analysis_results.json: sensor models must be HOST_REFERENCE_ONLY")
                break
    _validate_localization(params, results, errors)
    _validate_obstacles(params, results, errors)
    _validate_gait(params, results, errors)
    _validate_site(params, results, errors)
    summary = results.get("summary")
    if not isinstance(summary, dict):
        errors.append("p6_analysis_results.json: missing summary")
    else:
        expected_summary = {
            "localization_pass": True,
            "obstacle_pass": True,
            "gait_active_pass": True,
            "site_verification_pass": True,
            "site_fail_closed": True,
            "scenario_count": 15,
            "sensor_model_count": 8,
            "traceability_rows": 14,
            "path_length_m": 60.566,
            "site_cases": 15,
            "negative_site_cases_rejected": 12,
            "release_authority": "NONE_ADVISORY_ONLY_TO_P5_PLACEMENT_GATE",
            "dynamic_step_traversal": "NOT_EXECUTED",
            "bench_or_field_evidence": "NONE",
        }
        for key, expected in expected_summary.items():
            actual = summary.get(key)
            if isinstance(expected, float):
                if not _approx(actual, expected, 0.002):
                    errors.append(f"p6_analysis_results.json: summary.{key} mismatch")
            elif actual != expected:
                errors.append(f"p6_analysis_results.json: summary.{key} mismatch")
        sub_flags = (
            summary.get("localization_pass"),
            summary.get("obstacle_pass"),
            summary.get("gait_active_pass"),
            summary.get("site_verification_pass"),
            summary.get("site_fail_closed"),
        )
        expected_overall = (
            "PASS_HOST_REFERENCE"
            if all(flag is True for flag in sub_flags)
            else "FAIL_HOST_REFERENCE"
        )
        if summary.get("overall") != expected_overall:
            errors.append(
                "p6_analysis_results.json: summary.overall inconsistent with sub-suite pass flags"
            )
        loc = results.get("localization", {})
        s1 = loc.get("S1_gnss_denied_mapped_loop", {}) if isinstance(loc, dict) else {}
        if isinstance(s1, dict):
            if not _approx(summary.get("slam_drift_percent"), s1.get("slam_drift_percent")):
                errors.append("p6_analysis_results.json: summary drift does not match S1")
            loop = s1.get("loop_closure", {})
            if isinstance(loop, dict) and not _approx(
                summary.get("loop_closure_error_m"), loop.get("error_after_m")
            ):
                errors.append("p6_analysis_results.json: summary closure does not match S1")
        obstacles = results.get("obstacles", {})
        if isinstance(obstacles, dict):
            obst_summary = obstacles.get("summary", {})
            if isinstance(obst_summary, dict) and not _approx(
                summary.get("min_obstacle_clearance_m"), obst_summary.get("min_clearance_m")
            ):
                errors.append("p6_analysis_results.json: summary obstacle clearance mismatch")
        gait = results.get("gait", {})
        if isinstance(gait, dict):
            gait_summary = gait.get("summary", {})
            if isinstance(gait_summary, dict) and not _approx(
                summary.get("min_gait_margin_mm"),
                gait_summary.get("min_active_static_margin_mm"),
                1e-3,
            ):
                errors.append("p6_analysis_results.json: summary gait margin mismatch")


def _validate_csv_outputs(
    project_root: Path, params: dict[str, Any], results: dict[str, Any], errors: list[str]
) -> None:
    sensor_rows = _read_csv(
        project_root / DATA / "sensor_model_budget.csv",
        SENSOR_COLUMNS,
        "sensor_model_budget.csv",
        errors,
    )
    if sensor_rows is not None:
        if len(sensor_rows) != 8:
            errors.append("sensor_model_budget.csv: expected 8 rows")
        rates = {row["sensor"]: row["rate_hz"] for row in sensor_rows if "sensor" in row}
        for name, rate in EXPECTED_SENSORS.items():
            if rates.get(name) != str(rate):
                errors.append(f"sensor_model_budget.csv: {name} rate_hz must be {rate}")
        for row in sensor_rows:
            if row.get("model_status") != "HOST_REFERENCE_ONLY":
                errors.append("sensor_model_budget.csv: model_status must be HOST_REFERENCE_ONLY")
            for key, value in row.items():
                if (
                    key not in ("model_status",)
                    and isinstance(value, str)
                    and FORBIDDEN_IDENTIFIER_RE.search(value)
                ):
                    errors.append(f"sensor_model_budget.csv: forbidden identifier token in {key}")
    obstacle_rows = _read_csv(
        project_root / DATA / "obstacle_events.csv", OBSTACLE_COLUMNS, "obstacle_events.csv", errors
    )
    if obstacle_rows is not None:
        if len(obstacle_rows) != 6:
            errors.append("obstacle_events.csv: expected 6 event rows")
        if any(row.get("passes") != "True" for row in obstacle_rows):
            errors.append("obstacle_events.csv: all event rows must pass")
        scenarios = {row.get("scenario") for row in obstacle_rows}
        if scenarios != set(EXPECTED_OBSTACLE_SCENARIOS):
            errors.append("obstacle_events.csv: scenario set mismatch")
    gait_rows = _read_csv(
        project_root / DATA / "gait_adaptation_events.csv",
        GAIT_COLUMNS,
        "gait_adaptation_events.csv",
        errors,
    )
    if gait_rows is not None:
        if len(gait_rows) != 16:
            errors.append("gait_adaptation_events.csv: expected 16 event rows")
        if any(row.get("passes") != "True" for row in gait_rows):
            errors.append("gait_adaptation_events.csv: all event rows must pass")
        scenarios = {row.get("scenario") for row in gait_rows}
        if scenarios != set(EXPECTED_GAIT_SCENARIOS):
            errors.append("gait_adaptation_events.csv: scenario set mismatch")
        prohibitions = [row for row in gait_rows if row.get("action") == "PROHIBIT_FULL_STRIDE"]
        if len(prohibitions) != 1 or float(prohibitions[0]["static_margin_mm"]) >= 30.0:
            errors.append("gait_adaptation_events.csv: full-stride prohibition row invalid")
    site_rows = _read_csv(
        project_root / DATA / "site_verification_cases.csv",
        SITE_COLUMNS,
        "site_verification_cases.csv",
        errors,
    )
    if site_rows is not None:
        if len(site_rows) != 15:
            errors.append("site_verification_cases.csv: expected 15 rows")
        accepted = [row for row in site_rows if row.get("actual_accept") == "True"]
        rejected = [row for row in site_rows if row.get("actual_accept") == "False"]
        if len(accepted) != 3 or len(rejected) != 12:
            errors.append("site_verification_cases.csv: expected 3 accepted / 12 rejected")
        if any(row.get("passes") != "True" for row in site_rows):
            errors.append("site_verification_cases.csv: all case rows must pass")
        result_cases = results.get("site_verification", {}).get("cases", [])
        if isinstance(result_cases, list) and len(result_cases) == len(site_rows):
            for csv_row, json_row in zip(site_rows, result_cases, strict=True):
                if not isinstance(json_row, dict):
                    continue
                if csv_row.get("case_id") != json_row.get("case_id"):
                    errors.append(
                        "site_verification_cases.csv: case order mismatch with results JSON"
                    )
                    break
                if csv_row.get("actual_accept") != str(json_row.get("actual_accept")):
                    errors.append(
                        f"site_verification_cases.csv: {csv_row.get('case_id')} actual_accept mismatch"
                    )
                if csv_row.get("reason_codes") != json_row.get("reason_codes"):
                    errors.append(
                        f"site_verification_cases.csv: {csv_row.get('case_id')} reason_codes mismatch"
                    )
    matrix_rows = _read_csv(
        project_root / DATA / "p6_scenario_matrix.csv",
        MATRIX_COLUMNS,
        "p6_scenario_matrix.csv",
        errors,
    )
    if matrix_rows is not None:
        if len(matrix_rows) != 15:
            errors.append("p6_scenario_matrix.csv: expected 15 rows")
        if any(row.get("passes") != "True" for row in matrix_rows):
            errors.append("p6_scenario_matrix.csv: all scenarios must pass")
        if any(row.get("phase") != "P6" for row in matrix_rows):
            errors.append("p6_scenario_matrix.csv: phase must be P6")
        for row in matrix_rows:
            evidence = str(row.get("evidence", ""))
            if not evidence.startswith("data/") or not (project_root / P6 / evidence).is_file():
                errors.append(f"p6_scenario_matrix.csv: missing evidence path {evidence}")
                break
        ids = [row.get("scenario_id") for row in matrix_rows]
        expected_ids = (
            list(EXPECTED_LOCALIZATION_SCENARIOS)
            + list(EXPECTED_OBSTACLE_SCENARIOS)
            + list(EXPECTED_GAIT_SCENARIOS)
            + ["site_verification_matrix"]
        )
        if ids != expected_ids:
            errors.append("p6_scenario_matrix.csv: scenario ID/order mismatch")
        seeds = {row.get("scenario_id"): row.get("seed") for row in matrix_rows}
        for name, seed in EXPECTED_P6_SEEDS.items():
            if seeds.get(name) != str(seed):
                errors.append(f"p6_scenario_matrix.csv: seed mismatch for {name}")
        if seeds.get("site_verification_matrix") != "0":
            errors.append("p6_scenario_matrix.csv: site matrix seed must be 0")
        g7 = [row for row in matrix_rows if row.get("scenario_id") == "G7_step_posture_kinematic"]
        if len(g7) != 1 or "NOT_EXECUTED" not in g7[0].get("result", ""):
            errors.append("p6_scenario_matrix.csv: G7 must record dynamic step NOT_EXECUTED")
    trace_rows = _read_csv(
        project_root / DATA / "p6_traceability.csv", TRACE_COLUMNS, "p6_traceability.csv", errors
    )
    if trace_rows is not None:
        if len(trace_rows) != 14:
            errors.append("p6_traceability.csv: expected 14 rows")
        requirement_ids = _known_requirement_ids(project_root)
        artifact_ids: set[str] = set()
        for row in trace_rows:
            artifact = str(row.get("artifact_id", ""))
            if artifact in artifact_ids:
                errors.append(f"p6_traceability.csv: duplicate artifact {artifact}")
            artifact_ids.add(artifact)
            if row.get("status") != "HOST_REFERENCE_ONLY":
                errors.append(f"p6_traceability.csv: {artifact} status must be HOST_REFERENCE_ONLY")
            path = str(row.get("path", ""))
            if not path or not (project_root / P6 / path).is_file():
                errors.append(f"p6_traceability.csv: {artifact} missing path {path}")
            req_field = ",".join(
                str(row.get(key, ""))
                for key in ("requirements", "software_requirements", "safety_requirements")
            )
            reqs = [item.strip() for item in req_field.split(",") if item.strip()]
            if not reqs:
                errors.append(f"p6_traceability.csv: {artifact} has no requirements")
            for req in reqs:
                if req not in requirement_ids:
                    errors.append(f"p6_traceability.csv: {artifact} unknown requirement ID {req}")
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
    for name in ("localization_loop.svg", "drift_and_closure.svg", "gait_static_margin.svg"):
        path = project_root / PLOTS / name
        if not path.is_file():
            errors.append(f"missing P6 plot: {name}")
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
    source_p6 = project_root / P6
    if not (source_p6 / "analysis/run_p6_analysis.py").is_file():
        return
    with tempfile.TemporaryDirectory(prefix="p6_validate_") as tmp:
        tmp_p6 = Path(tmp) / P6
        shutil.copytree(
            source_p6,
            tmp_p6,
            ignore=shutil.ignore_patterns(
                "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"
            ),
        )
        completed = subprocess.run(
            [sys.executable, str(tmp_p6 / "analysis/run_p6_analysis.py")],
            cwd=tmp_p6,
            capture_output=True,
            text=True,
            check=False,
        )
        if completed.returncode != 0:
            errors.append("deterministic regeneration failed: " + completed.stderr.strip()[:200])
            return
        generated_files = sorted(
            [path.relative_to(tmp_p6) for path in (tmp_p6 / "data").glob("*") if path.is_file()]
            + [path.relative_to(tmp_p6) for path in (tmp_p6 / "plots").glob("*") if path.is_file()]
        )
        for relative in generated_files:
            committed = source_p6 / relative
            regenerated = tmp_p6 / relative
            if not committed.is_file():
                errors.append(
                    f"regeneration produced missing committed file: {relative.as_posix()}"
                )
            elif committed.read_bytes() != regenerated.read_bytes():
                errors.append(
                    f"deterministic regeneration mismatch: {relative.as_posix()} differs from parameters/generator output"
                )


def _validate_data_scans(
    project_root: Path, params: dict[str, Any], results: dict[str, Any], errors: list[str]
) -> None:
    _scan_json_strings(params, "perception_parameters.json", errors)
    _scan_json_strings(results, "p6_analysis_results.json", errors)


def validate(project_root: Path) -> list[str]:
    errors: list[str] = []
    _validate_docs(project_root, errors)
    params = _load_json_object(
        project_root / DATA / "perception_parameters.json", "perception_parameters.json", errors
    )
    results = _load_json_object(
        project_root / DATA / "p6_analysis_results.json", "p6_analysis_results.json", errors
    )
    if params is not None:
        _validate_parameters(params, errors)
    if params is not None and results is not None:
        _validate_results(project_root, params, results, errors)
        _validate_csv_outputs(project_root, params, results, errors)
        _validate_data_scans(project_root, params, results, errors)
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
            print(f"P6 validation error: {error}", file=sys.stderr)
        print(
            f"Perception and autonomy validation failed with {len(errors)} error(s).",
            file=sys.stderr,
        )
        return 1
    print("Perception and autonomy validation passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
