"""Perception, SLAM, autonomy and site-verification checks for P6."""

from __future__ import annotations

import csv
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = PROJECT_ROOT / "11-configuration-and-toolchain" / "scripts" / "validate_perception.py"
P6 = Path("06-perception-and-autonomy")
DATA = P6 / "data"


def _run_validator(project_root: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--project-root", str(project_root)],
        capture_output=True,
        text=True,
        check=False,
    )


def _copy_project(tmp_path: Path) -> Path:
    project = tmp_path / "project"
    shutil.copytree(
        PROJECT_ROOT,
        project,
        ignore=shutil.ignore_patterns(
            ".mypy_cache", ".pytest_cache", "__pycache__", ".ruff_cache", "build"
        ),
    )
    return project


def _load_json(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


def _save_json(path: Path, data: dict[str, Any]) -> None:
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _rewrite_csv(path: Path, rows: list[dict[str, str]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _refresh_param_hash(project: Path) -> None:
    params_path = project / DATA / "perception_parameters.json"
    results_path = project / DATA / "p6_analysis_results.json"
    results = _load_json(results_path)
    inputs = results["inputs"]
    assert isinstance(inputs, dict)
    inputs["parameters_sha256"] = hashlib.sha256(params_path.read_bytes()).hexdigest()
    _save_json(results_path, results)


def _results() -> dict[str, Any]:
    return _load_json(PROJECT_ROOT / DATA / "p6_analysis_results.json")


def test_perception_validation_passes() -> None:
    completed = _run_validator(PROJECT_ROOT)
    assert completed.returncode == 0, completed.stderr
    assert "Perception and autonomy validation passed." in completed.stdout


def test_sensor_model_budget() -> None:
    results = _results()
    models = results["sensor_models"]
    by_name = {row["sensor"]: row for row in models}
    assert len(models) == 8
    assert by_name["imu"]["rate_hz"] == 200
    assert by_name["vio"]["rate_hz"] == 20
    assert by_name["lidar"]["rate_hz"] == 10
    assert by_name["tof"]["rate_hz"] == 25
    assert by_name["gnss"]["rate_hz"] == 1
    assert all(row["model_status"] == "HOST_REFERENCE_ONLY" for row in models)
    assert all(row["timeout_ms"] > 0 and row["max_latency_ms"] > 0 for row in models)
    rows = _read_csv(PROJECT_ROOT / DATA / "sensor_model_budget.csv")
    assert len(rows) == 8
    assert all(row["model_status"] == "HOST_REFERENCE_ONLY" for row in rows)


def test_localization_reference_thresholds() -> None:
    results = _results()
    s1 = results["localization"]["S1_gnss_denied_mapped_loop"]
    assert s1["seed"] == 601
    assert s1["gnss_used"] is False
    assert s1["path_length_m"] == 60.566
    assert s1["keyframes"] == 62
    assert s1["landmark_observations"] == 306
    assert s1["landmark_outliers"] == 8
    assert s1["slam_drift_percent"] <= 2.0
    assert s1["loop_closure"]["detected"] is True
    assert s1["loop_closure"]["error_after_m"] <= 0.10
    assert s1["thresholds"]["max_relative_drift_percent"] == 2.0
    assert s1["thresholds"]["max_loop_closure_error_m"] == 0.1
    assert s1["passes"] is True
    assert results["summary"]["slam_drift_percent"] == s1["slam_drift_percent"]
    assert results["summary"]["loop_closure_error_m"] == s1["loop_closure"]["error_after_m"]


def test_gnss_spoof_and_localization_loss() -> None:
    results = _results()
    s2 = results["localization"]["S2_gnss_spoofing_rejected"]
    assert s2["seed"] == 602
    assert s2["gnss_fixes_after_spoof_start"] == 132
    assert s2["spoof_fixes_rejected"] == 132
    assert s2["spoof_fixes_accepted"] == 0
    assert s2["max_spoof_innovation_m"] > s2["innovation_gate_m"]
    assert s2["spoof_affects_pose"] is False
    assert s2["passes"] is True
    s3 = results["localization"]["S3_sensor_dropout_failsafe"]
    assert s3["seed"] == 603
    assert s3["sensor_dropout_time_s"] == 60.0
    assert s3["detection_delay_s"] == 3.5
    assert s3["localization_loss_detected_s"] == 63.5
    assert s3["failsafe_action"] == "SAFE_STOP"
    assert s3["placement_inhibited"] is True
    assert s3["passes"] is True


def test_obstacle_and_person_scenarios() -> None:
    results = _results()
    scenarios = results["obstacles"]["scenarios"]
    assert results["obstacles"]["summary"]["all_pass"] is True
    assert scenarios["O1_static_obstacle_avoid"]["min_clearance_m"] >= 0.20
    assert scenarios["O1_static_obstacle_avoid"]["detected"] is True
    assert scenarios["O2_person_crossing_stop"]["min_clearance_m"] >= 0.20
    assert (
        scenarios["O2_person_crossing_stop"]["stop_complete_time_s"]
        > scenarios["O2_person_crossing_stop"]["stop_start_time_s"]
    )
    o3 = scenarios["O3_sudden_person_estop"]
    assert o3["initial_range_m"] <= o3["estop_range_threshold_m"] <= 0.15
    assert o3["estop_triggered"] is True
    assert o3["estop_latency_ms"] <= 80
    assert o3["braking_distance_m"] > 0.0
    assert o3["braking_aware_clearance_m"] < o3["final_clearance_m"]
    assert (
        abs(o3["braking_aware_clearance_m"] - (o3["final_clearance_m"] - o3["braking_distance_m"]))
        <= 0.001
    )
    assert 0.05 <= o3["braking_aware_clearance_m"] <= 0.15
    o4 = scenarios["O4_perception_loss_safe_stop"]
    assert o4["action"] == "SAFE_STOP"
    assert o4["placement_inhibited"] is True
    rows = _read_csv(PROJECT_ROOT / DATA / "obstacle_events.csv")
    assert len(rows) == 6
    assert all(row["passes"] == "True" for row in rows)
    assert any(row["action"] == "EMERGENCY_STOP" for row in rows)


def test_gait_slope_adaptation() -> None:
    results = _results()
    gait = results["gait"]["scenarios"]
    assert gait["G1_flat_nominal"]["static_margin_mm"] == 36.699
    assert gait["G1_flat_nominal"]["speed_m_s"] == 0.3333
    assert gait["G2_slope_10deg"]["slope_deg"] == 10.0
    assert gait["G2_slope_10deg"]["stride_mm"] == 70.0
    assert gait["G2_slope_10deg"]["static_margin_mm"] >= 30.0
    g3 = gait["G3_slope_20deg_adapted"]
    assert g3["slope_deg"] == 20.0
    assert g3["stride_mm"] == 40.0
    assert g3["static_margin_mm"] == 37.463
    assert g3["full_stride_margin_mm"] == 11.482
    assert g3["full_stride_prohibited"] is True
    assert g3["speed_m_s"] == 0.1333
    assert g3["slope_speed_below_nominal"] is True
    g4 = gait["G4_mixed_slope"]
    assert g4["adaptation_cycles"] == 1
    assert len(g4["segments"]) == 5
    assert min(seg["static_margin_mm"] for seg in g4["segments"]) >= 30.0
    rows = _read_csv(PROJECT_ROOT / DATA / "gait_adaptation_events.csv")
    assert len(rows) == 16
    assert any(row["action"] == "PROHIBIT_FULL_STRIDE" for row in rows)
    active_margins = [
        gait["G1_flat_nominal"]["static_margin_mm"],
        gait["G2_slope_10deg"]["static_margin_mm"],
        gait["G3_slope_20deg_adapted"]["static_margin_mm"],
        gait["G4_mixed_slope"]["min_static_margin_mm"],
        gait["G5_foot_slip_recovery"]["recovery_static_margin_mm"],
        gait["G6_stuck_leg_safe_stop"]["standing_static_margin_mm"],
    ]
    assert results["gait"]["summary"]["min_active_static_margin_mm"] == round(
        min(active_margins), 3
    )


def test_slip_and_stuck_recovery() -> None:
    gait = _results()["gait"]["scenarios"]
    g5 = gait["G5_foot_slip_recovery"]
    assert g5["detection_delay_s"] == 0.1
    assert g5["recovery_time_s"] == 0.9
    assert g5["detection_delay_s"] + g5["recovery_time_s"] <= g5["recovery_limit_s"]
    assert g5["recovery_static_margin_mm"] >= 30.0
    g6 = gait["G6_stuck_leg_safe_stop"]
    assert g6["time_to_safe_stop_s"] == 0.8
    assert g6["stance_legs_during_safe_stop"] == 5
    assert g6["standing_static_margin_mm"] >= 30.0
    assert g6["payload_locked"] is True
    assert g6["release_command_issued"] is False
    g7 = gait["G7_step_posture_kinematic"]
    assert g7["dynamic_step_traversal"] == "NOT_EXECUTED"
    assert g7["p3_reach_utilisation"] == 0.79139
    assert g7["passes"] is True


def test_site_verification_fail_closed() -> None:
    results = _results()
    site = results["site_verification"]
    summary = site["summary"]
    assert summary["case_count"] == 15
    assert summary["positive_cases"] == 3 and summary["negative_cases"] == 12
    assert summary["positives_accepted"] == 3
    assert summary["negatives_rejected"] == 12
    assert summary["fail_closed_all_negative"] is True
    assert summary["direct_release_authority"] is False
    assert summary["advisory_only"] is True
    assert results["summary"]["release_authority"] == "NONE_ADVISORY_ONLY_TO_P5_PLACEMENT_GATE"
    rows = _read_csv(PROJECT_ROOT / DATA / "site_verification_cases.csv")
    assert len(rows) == 15
    negatives = [row for row in rows if row["expected_accept"] == "False"]
    positives = [row for row in rows if row["expected_accept"] == "True"]
    assert len(negatives) == 12 and len(positives) == 3
    assert all(row["actual_accept"] == "False" for row in negatives)
    assert all(row["actual_accept"] == "True" for row in positives)
    assert all(row["reason_codes"] and row["reason_codes"] != "NONE" for row in negatives)
    assert all(row["passes"] == "True" for row in rows)


def test_scenario_matrix_and_plots() -> None:
    results = _results()
    matrix = _read_csv(PROJECT_ROOT / DATA / "p6_scenario_matrix.csv")
    assert len(matrix) == 15
    assert len(results["scenario_matrix"]) == 15
    assert all(row["passes"] == "True" for row in matrix)
    assert all(row["phase"] == "P6" for row in matrix)
    assert all((PROJECT_ROOT / P6 / row["evidence"]).is_file() for row in matrix)
    assert any(row["scenario_id"] == "site_verification_matrix" for row in matrix)
    for name in ("localization_loop.svg", "drift_and_closure.svg", "gait_static_margin.svg"):
        text = (PROJECT_ROOT / P6 / "plots" / name).read_text(encoding="utf-8")
        assert "<svg" in text
        assert "host simulation" in text.lower() or "host reference" in text.lower()


def test_analysis_is_deterministic(tmp_path: Path) -> None:
    project = tmp_path / "project"
    shutil.copytree(
        PROJECT_ROOT / P6,
        project / P6,
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    completed = subprocess.run(
        [sys.executable, str(project / P6 / "analysis" / "run_p6_analysis.py")],
        cwd=project / P6,
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr
    for folder in (DATA, P6 / "plots"):
        for committed in sorted((PROJECT_ROOT / folder).iterdir()):
            if not committed.is_file():
                continue
            regenerated = project / folder / committed.name
            assert regenerated.is_file(), committed.name
            assert regenerated.read_bytes() == committed.read_bytes(), committed.name


def test_forged_slam_result_is_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    results_path = project / DATA / "p6_analysis_results.json"
    results = _load_json(results_path)
    results["localization"]["S1_gnss_denied_mapped_loop"]["slam_drift_percent"] = 3.5
    _save_json(results_path, results)
    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "SLAM drift outside 0-2% threshold" in completed.stderr
    assert "deterministic regeneration mismatch" in completed.stderr


def test_tampered_obstacle_csv_is_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    path = project / DATA / "obstacle_events.csv"
    rows = _read_csv(path)
    for row in rows:
        if row["scenario"] == "O1_static_obstacle_avoid" and row["event"] == "closest_approach":
            row["clearance_m"] = "0.10"
    _rewrite_csv(path, rows)
    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "deterministic regeneration mismatch: data/obstacle_events.csv" in completed.stderr


def test_forged_site_acceptance_is_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    path = project / DATA / "site_verification_cases.csv"
    rows = _read_csv(path)
    for row in rows:
        if row["case_id"] == "SV-N01":
            row["expected_accept"] = "True"
            row["actual_accept"] = "True"
    _rewrite_csv(path, rows)
    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "SV-N01" in completed.stderr
    assert "actual_accept mismatch" in completed.stderr


def test_parameter_tamper_is_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    params_path = project / DATA / "perception_parameters.json"
    params = _load_json(params_path)
    params["localization"]["max_relative_drift_percent"] = 3.0
    _save_json(params_path, params)
    _refresh_param_hash(project)
    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "max_relative_drift_percent must be 2.0" in completed.stderr
    assert "deterministic regeneration mismatch" in completed.stderr


def test_forbidden_identifier_in_doc_is_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    readme = project / P6 / "README.md"
    readme.write_text(
        readme.read_text(encoding="utf-8") + "\nBacktick probe: `covert_placement`.\n",
        encoding="utf-8",
    )
    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "forbidden identifier token" in completed.stderr


def test_missing_required_phrase_is_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    readme = project / P6 / "README.md"
    text = readme.read_text(encoding="utf-8")
    readme.write_text(text.replace("no bench", "no physical"), encoding="utf-8")
    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "missing required phrase 'no bench'" in completed.stderr


def test_unknown_traceability_requirement_is_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    path = project / DATA / "p6_traceability.csv"
    rows = _read_csv(path)
    rows[0]["safety_requirements"] = "SAF-999"
    _rewrite_csv(path, rows)
    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "unknown requirement ID SAF-999" in completed.stderr


def test_safety_flag_tamper_is_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    params_path = project / DATA / "perception_parameters.json"
    params = _load_json(params_path)
    params["safety"]["advisory_only_to_mcu"] = False
    _save_json(params_path, params)
    _refresh_param_hash(project)
    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "safety flag advisory_only_to_mcu must be true" in completed.stderr

    project2 = _copy_project(tmp_path / "second")
    results_path = project2 / DATA / "p6_analysis_results.json"
    results = _load_json(results_path)
    results["summary"]["release_authority"] = "DIRECT_RELEASE"
    _save_json(results_path, results)
    completed2 = _run_validator(project2)
    assert completed2.returncode == 1
    assert "summary.release_authority mismatch" in completed2.stderr


def test_summary_overall_reflects_subflags() -> None:
    summary = _results()["summary"]
    flags = [
        summary["localization_pass"],
        summary["obstacle_pass"],
        summary["gait_active_pass"],
        summary["site_verification_pass"],
        summary["site_fail_closed"],
    ]
    expected = "PASS_HOST_REFERENCE" if all(flags) else "FAIL_HOST_REFERENCE"
    assert summary["overall"] == expected


def test_inconsistent_overall_status_is_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    results_path = project / DATA / "p6_analysis_results.json"
    results = _load_json(results_path)
    results["summary"]["gait_active_pass"] = False
    results["summary"]["overall"] = "PASS_HOST_REFERENCE"
    _save_json(results_path, results)
    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "summary.overall inconsistent with sub-suite pass flags" in completed.stderr


def test_gait_summary_minimum_margin_tamper_is_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    results_path = project / DATA / "p6_analysis_results.json"
    results = _load_json(results_path)
    results["gait"]["summary"]["min_active_static_margin_mm"] = 40.0
    _save_json(results_path, results)
    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "gait: summary minimum static margin mismatch with G1-G6" in completed.stderr


def test_o3_braking_clearance_tamper_is_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    results_path = project / DATA / "p6_analysis_results.json"
    results = _load_json(results_path)
    results["obstacles"]["scenarios"]["O3_sudden_person_estop"]["braking_aware_clearance_m"] = 0.2
    _save_json(results_path, results)
    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "obstacles O3: braking-aware clearance" in completed.stderr
