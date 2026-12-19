"""Power, energy, BMS, wiring, thermal and boundary checks for P4."""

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
SCRIPT = PROJECT_ROOT / "11-configuration-and-toolchain" / "scripts" / "validate_power.py"
POWER = Path("04-power-and-energy")
ECR = Path("01-requirements/change-requests/ECR-0001-thermal-discharge-limit.md")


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
        ignore=shutil.ignore_patterns(".mypy_cache", ".pytest_cache", "__pycache__", ".ruff_cache"),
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
    params_path = project / POWER / "data" / "power_parameters.json"
    results_path = project / POWER / "data" / "p4_analysis_results.json"
    results = _load_json(results_path)
    inputs = results["inputs"]
    assert isinstance(inputs, dict)
    inputs["parameters_sha256"] = hashlib.sha256(params_path.read_bytes()).hexdigest()
    _save_json(results_path, results)


def test_power_validation_passes() -> None:
    completed = _run_validator(PROJECT_ROOT)
    assert completed.returncode == 0, completed.stderr
    assert "Power and thermal validation passed." in completed.stdout


def test_pack_model_energy_and_sag() -> None:
    results = _load_json(PROJECT_ROOT / POWER / "data" / "p4_analysis_results.json")
    pack = results["battery_pack"]
    assert pack["pack_energy_wh"] == 66.6
    assert abs(pack["usable_energy_wh"] - 56.61) < 0.01
    assert abs(pack["reserve_energy_wh"] - 13.32) < 0.01
    assert abs(pack["mission_available_wh"] - 43.29) < 0.01
    assert abs(pack["pack_resistance_mohm"] - 130.0) < 0.01
    assert abs(pack["sag_at_continuous_v"] - 1.95) < 0.01
    assert abs(pack["sag_at_peak_v"] - 3.25) < 0.01
    assert pack["terminal_at_peak_v"] > 18.0


def test_mode_budget_and_bms_current_margins() -> None:
    rows = {
        row["mode"]: row for row in _read_csv(PROJECT_ROOT / POWER / "data" / "power_budget.csv")
    }
    assert float(rows["standby"]["total_w"]) == 0.1
    assert float(rows["eco"]["total_w"]) == 24.0
    assert float(rows["nominal"]["total_w"]) == 36.0
    assert float(rows["high"]["total_w"]) == 55.0
    results = _load_json(PROJECT_ROOT / POWER / "data" / "p4_analysis_results.json")
    margins = results["current_margins"]
    assert margins["passes_20_percent"] is True
    assert margins["continuous_margin_fraction"] > 0.40
    assert margins["peak_margin_fraction"] > 1.30
    assert margins["worst_case_peak_current_a"] > 10.6


def test_mission_profiles_meet_20_percent_margin() -> None:
    results = _load_json(PROJECT_ROOT / POWER / "data" / "p4_analysis_results.json")
    profiles = results["mission_profiles"]
    assert abs(profiles["M45_nominal"]["mission_energy_wh"] - 27.65) < 0.01
    assert profiles["M45_nominal"]["duration_min"] == 45.0
    assert profiles["M45_nominal"]["margin_percent"] > 50.0
    assert abs(profiles["M90_eco"]["mission_energy_wh"] - 35.405) < 0.01
    assert profiles["M90_eco"]["duration_min"] == 90.0
    assert profiles["M90_eco"]["margin_percent"] > 22.0
    assert profiles["M90_eco"]["passes_20_percent_margin"] is True


def test_standby_72h_and_post_standby_missions() -> None:
    results = _load_json(PROJECT_ROOT / POWER / "data" / "p4_analysis_results.json")
    standby = results["standby"]
    assert standby["total_mw"] == 100.0
    assert abs(standby["energy_wh"] - 7.2) < 0.01
    assert standby["post_standby_missions"]["M45_nominal"]["passes_20_percent_margin"] is True
    assert standby["post_standby_missions"]["M90_eco"]["passes_20_percent_margin"] is False


def test_sensor_node_30_day_budget() -> None:
    results = _load_json(PROJECT_ROOT / POWER / "data" / "p4_analysis_results.json")
    node = results["sensor_node"]
    assert abs(node["cell_energy_wh"] - 8.64) < 0.01
    assert abs(node["derated_usable_energy_wh"] - 4.8384) < 0.01
    assert abs(node["total_energy_30d_wh"] - 0.3206) < 0.002
    assert node["fraction_of_derated_usable"] < 0.07
    assert node["passes"] is True


def test_thermal_hot_ambient_and_high_mode_restriction() -> None:
    results = _load_json(PROJECT_ROOT / POWER / "data" / "p4_analysis_results.json")
    rows = {(row["mode"], row["ambient_c"]): row for row in results["thermal"]["rows"]}
    eco = rows[("eco", 55.0)]
    nominal = rows[("nominal", 55.0)]
    high = rows[("high", 55.0)]
    assert 57.0 < eco["battery_c"] < 58.0
    assert 57.5 < nominal["battery_c"] < 59.0
    assert eco["cell_limit_ok"] is True and nominal["cell_limit_ok"] is True
    assert high["high_mode_allowed"] is False
    assert nominal["surface_c"] > 55.0
    assert results["thermal"]["hot_ambient"]["ecr_required"] is True


def test_thermal_cold_preheat_and_scenarios() -> None:
    results = _load_json(PROJECT_ROOT / POWER / "data" / "p4_analysis_results.json")
    cold = results["thermal"]["cold_start"]
    assert cold["feasible"] is True
    assert abs(cold["thermal_time_constant_s"] - 1600.0) < 0.1
    assert abs(cold["preheat_time_s"] - 570.7) < 1.0
    assert abs(cold["preheat_energy_wh"] - 1.585) < 0.01
    assert abs(cold["maintain_power_w"] - 3.0) < 0.01
    scenarios = results["scenarios"]["scenarios"]
    assert scenarios["M45_cold_external_preheat"]["passes_20_percent"] is True
    assert scenarios["M45_cold_pack_preheat"]["passes_20_percent"] is False
    assert scenarios["M90_eco_cold"]["passes_20_percent"] is False


def test_bms_matrix_and_state_machine() -> None:
    rows = _read_csv(PROJECT_ROOT / POWER / "data" / "bms_protection_matrix.csv")
    transitions = _read_csv(PROJECT_ROOT / POWER / "data" / "bms_transitions.csv")
    assert len(rows) == 20
    ids = {row["id"] for row in rows}
    assert {
        "BMS-OV-TRIP",
        "BMS-UV-TRIP",
        "BMS-OC-L2",
        "BMS-SC",
        "BMS-CHG-TEMP",
        "BMS-DIS-TEMP",
        "BMS-FUSE",
        "BMS-CONTACTOR",
    } <= ids
    assert len(transitions) == 24
    states = {row["from_state"] for row in transitions} | {row["to_state"] for row in transitions}
    assert {
        "OFF",
        "SHIP",
        "STANDBY",
        "PRECHARGE",
        "READY",
        "DISCHARGE",
        "CHARGE",
        "DERATED",
        "FAULT_LATCHED",
        "SERVICE",
    } <= states


def test_wiring_voltage_drop_and_current_density() -> None:
    rows = _read_csv(PROJECT_ROOT / POWER / "data" / "wiring_schedule.csv")
    assert len(rows) == 10
    assert all(row["passes"] == "True" for row in rows)
    max_power = max(
        float(row["drop_percent"])
        for row in rows
        if row["circuit_id"] != "WIR-006"
        and row["circuit_id"] != "WIR-007"
        and row["circuit_id"] != "WIR-008"
        and row["circuit_id"] != "WIR-009"
        and row["circuit_id"] != "WIR-010"
    )
    max_density = max(float(row["current_density_a_per_mm2"]) for row in rows)
    assert max_power < 1.0
    assert max_density <= 4.0


def test_ecr_is_proposed_and_baseline_unchanged() -> None:
    text = (PROJECT_ROOT / ECR).read_text(encoding="utf-8")
    assert "PROPOSED" in text
    assert "SRS baseline unchanged" in text or "SRS baseline is unchanged" in text
    assert "60 °C" in text and "0–45 °C" in text and "50 °C ambient" in text
    params = _load_json(PROJECT_ROOT / POWER / "data" / "power_parameters.json")
    assert params["safety"]["single_placement_gate"] is True
    assert params["safety"]["ecr_0001_required_for_60_c_cell_limit"] is True


def test_forged_pack_capacity_is_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    params_path = project / POWER / "data" / "power_parameters.json"
    params = _load_json(params_path)
    params["battery"]["cell_capacity_ah"] = 3.5
    _save_json(params_path, params)
    _refresh_param_hash(project)
    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "battery_pack: pack_energy_wh" in completed.stderr


def test_forged_mission_energy_is_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    params_path = project / POWER / "data" / "power_parameters.json"
    params = _load_json(params_path)
    params["mission_profiles"]["M90_eco"]["segments"][2]["duration_min"] = 80.0
    _save_json(params_path, params)
    _refresh_param_hash(project)
    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "mission_profiles: M90_eco energy mismatch" in completed.stderr


def test_forged_result_margin_is_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    results_path = project / POWER / "data" / "p4_analysis_results.json"
    results = _load_json(results_path)
    results["mission_profiles"]["M45_nominal"]["margin_percent"] = 99.0
    _save_json(results_path, results)
    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "mission_profiles: M45_nominal margin_percent mismatch" in completed.stderr


def test_high_mode_allowed_at_55c_is_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    params_path = project / POWER / "data" / "power_parameters.json"
    params = _load_json(params_path)
    params["thermal"]["high_mode_max_ambient_c"] = 60.0
    _save_json(params_path, params)
    _refresh_param_hash(project)
    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "thermal: high mode must be prohibited at +55 C ambient" in completed.stderr


def test_bms_threshold_order_is_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    params_path = project / POWER / "data" / "power_parameters.json"
    params = _load_json(params_path)
    params["bms"]["overcurrent_l1_a"] = 30.0
    _save_json(params_path, params)
    _refresh_param_hash(project)
    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "bms: overcurrent thresholds must be ordered" in completed.stderr


def test_wiring_drop_limit_breach_is_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    params_path = project / POWER / "data" / "power_parameters.json"
    params = _load_json(params_path)
    params["wiring"]["max_power_drop_percent"] = 0.1
    _save_json(params_path, params)
    _refresh_param_hash(project)
    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "exceeds 0.1%" in completed.stderr


def test_missing_ecr_and_document_are_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    (project / ECR).unlink()
    (project / POWER / "thermal" / "thermal_analysis_report.md").unlink()
    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "missing required P4 file" in completed.stderr
    assert "thermal/thermal_analysis_report.md" in completed.stderr


def test_forbidden_identifier_is_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    params_path = project / POWER / "data" / "power_parameters.json"
    params = _load_json(params_path)
    params["battery"]["chemistry"] = "covert-pack"
    _save_json(params_path, params)
    _refresh_param_hash(project)
    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "forbidden identifier token" in completed.stderr


def test_standby_m90_must_be_flagged_for_recharge(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    results_path = project / POWER / "data" / "p4_analysis_results.json"
    results = _load_json(results_path)
    results["standby"]["post_standby_missions"]["M90_eco"]["passes_20_percent_margin"] = True
    _save_json(results_path, results)
    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "M90 after 72 h standby must be flagged" in completed.stderr


def test_thermal_csv_tamper_is_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    path = project / POWER / "data" / "thermal_nodes.csv"
    rows = _read_csv(path)
    for row in rows:
        if row["mode"] == "nominal" and row["ambient_c"] == "55.0":
            row["battery_c"] = "45.0"
    _rewrite_csv(path, rows)
    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "thermal_nodes.csv: nominal@55.0 battery_c mismatch" in completed.stderr


def test_mission_csv_energy_and_cumulative_tamper_is_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    path = project / POWER / "data" / "mission_profiles.csv"
    rows = _read_csv(path)
    rows[2]["energy_wh"] = "99.0"
    rows[3]["cumulative_energy_wh"] = "99.0"
    _rewrite_csv(path, rows)
    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "mission_profiles.csv" in completed.stderr
    assert "energy_wh mismatch" in completed.stderr
    assert "cumulative_energy_wh mismatch" in completed.stderr


def test_mission_csv_profile_tamper_is_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    path = project / POWER / "data" / "mission_profiles.csv"
    rows = _read_csv(path)
    rows[0]["profile"] = "M45_forged"
    _rewrite_csv(path, rows)
    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "profile/segment name or order mismatch" in completed.stderr
