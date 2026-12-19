"""Embedded-control, firmware and avionics checks for P5."""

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
SCRIPT = PROJECT_ROOT / "11-configuration-and-toolchain" / "scripts" / "validate_embedded.py"
P5 = Path("05-embedded-control-and-avionics")
FIRMWARE = P5 / "firmware"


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
    params_path = project / P5 / "data" / "p5_parameters.json"
    results_path = project / P5 / "data" / "p5_analysis_results.json"
    results = _load_json(results_path)
    inputs = results["inputs"]
    assert isinstance(inputs, dict)
    inputs["parameters_sha256"] = hashlib.sha256(params_path.read_bytes()).hexdigest()
    _save_json(results_path, results)


def test_embedded_validation_passes() -> None:
    completed = _run_validator(PROJECT_ROOT)
    assert completed.returncode == 0, completed.stderr
    assert "Embedded control validation passed." in completed.stdout


def test_task_plan_and_utilization() -> None:
    results = _load_json(PROJECT_ROOT / P5 / "data" / "p5_analysis_results.json")
    timing = results["task_timing"]
    assert timing["base_rate_hz"] == 200
    assert timing["base_period_us"] == 5000
    assert timing["hyperperiod_us"] == 100000
    assert timing["budget_used_us"] == 41900
    assert abs(timing["budget_utilization_percent"] - 41.9) < 0.01
    assert abs(timing["headroom_percent"] - 58.1) < 0.01
    assert timing["passes"] is True
    rows = _read_csv(PROJECT_ROOT / P5 / "data" / "p5_task_timing.csv")
    assert len(rows) == 8
    by_task = {row["task"]: row for row in rows}
    assert by_task["motor"]["budget_us"] == "700"
    assert by_task["env_bms"]["period_us"] == "100000"
    assert by_task["watchdog"]["budget_us"] == "100"
    assert all(row["budget_fits_period"] == "True" for row in rows)


def test_watchdog_and_ipc_contract() -> None:
    results = _load_json(PROJECT_ROOT / P5 / "data" / "p5_analysis_results.json")
    watchdog = results["watchdog"]
    assert watchdog["timeout_ms"] == 20
    assert abs(watchdog["margin_ms"] - 15.0) < 0.01
    assert abs(watchdog["margin_percent"] - 75.0) < 0.01
    ipc = results["ipc"]
    assert ipc["header_bytes"] == 16 and ipc["crc_bytes"] == 4
    assert ipc["max_payload_bytes"] == 42 and ipc["max_frame_bytes"] == 64
    assert abs(ipc["implemented_bandwidth_bytes_s"] - 4000.0) < 0.1
    assert abs(ipc["implemented_bandwidth_kbit_s"] - 32.0) < 0.01
    assert abs(ipc["spi_load_percent"] - 0.4) < 0.01
    assert ipc["frame_timeout_ms"] == 100
    assert abs(ipc["frame_timeout_margin_ms"] - 80.0) < 0.01
    assert abs(ipc["heartbeat_edge_margin_ms"] - 100.0) < 0.01
    rows = _read_csv(PROJECT_ROOT / P5 / "data" / "p5_ipc_contract.csv")
    by_message = {row["message"]: row for row in rows}
    assert by_message["ADVISORY"]["frame_bytes"] == "36"
    assert by_message["TELEMETRY"]["frame_bytes"] == "44"
    assert by_message["SITE_STATUS"]["implemented"] == "False"
    assert by_message["ACK"]["implemented"] == "False"


def test_memory_payload_gate_and_bms_summary() -> None:
    results = _load_json(PROJECT_ROOT / P5 / "data" / "p5_analysis_results.json")
    memory = results["memory"]
    assert memory["host_reference_state_bytes"] == 4624
    assert memory["stack_reservation_bytes"] == 32768
    assert memory["heap_bytes"] == 0
    assert memory["planned_total_bytes"] == 37392
    assert abs(memory["sram_utilization_percent"] - 3.565979) < 0.001
    assert memory["target_measurement"] == "NOT_EXECUTED"
    gate = results["payload_gate"]
    assert gate["states"] == 8 and gate["transitions"] == 13 and gate["global_transitions"] == 3
    assert gate["interlocks"] == 11 and gate["cells"] == 8
    assert abs(gate["max_pulse_energy_j"] - 2.5) < 0.001
    bms = results["bms_interface"]
    assert bms["states"] == 10 and bms["transitions"] == 24
    assert bms["telemetry_timeout_ms"] == 300 and bms["missed_frames"] == 3
    assert bms["temperature_order_ok"] is True and bms["charge_window_ok"] is True


def test_host_report_matches_policy() -> None:
    report = _load_json(PROJECT_ROOT / FIRMWARE / "reports" / "host_verification.json")
    assert report["build"]["result"] == "PASS"
    assert report["tests"]["passed"] == 35
    assert report["tests"]["checks"] == 4587
    assert report["tests"]["failures"] == 0
    assert report["static_analysis"]["warnings"] == 0
    assert report["ubsan"]["result"] == "PASS"
    assert report["coverage"]["line_percent"] >= 90.0
    assert report["coverage"]["branch_taken_percent"] >= 70.0
    assert report["rule_scan"]["result"] == "PASS"
    assert report["rule_scan"]["forbidden_identifiers"] == 0
    assert report["rule_scan"]["unauthorized_calls"] == []
    assert report["target_build"]["result"] == "BLOCKED_NOT_EXECUTED"
    assert report["stack_usage"]["result"] == "PASS"


def test_forged_task_utilization_is_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    results_path = project / P5 / "data" / "p5_analysis_results.json"
    results = _load_json(results_path)
    results["task_timing"]["budget_utilization_percent"] = 20.0
    _save_json(results_path, results)
    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "task_timing budget utilization mismatch" in completed.stderr


def test_forged_task_csv_budget_is_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    path = project / P5 / "data" / "p5_task_timing.csv"
    rows = _read_csv(path)
    for row in rows:
        if row["task"] == "motor":
            row["budget_us"] = "1500"
    _rewrite_csv(path, rows)
    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "p5_task_timing.csv: motor.budget_us=1500 expected 700" in completed.stderr


def test_config_header_mismatch_is_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    header = project / FIRMWARE / "include" / "mkr_config.h"
    text = header.read_text(encoding="utf-8")
    assert "MKR_WATCHDOG_TIMEOUT_MS 20u" in text
    header.write_text(
        text.replace("MKR_WATCHDOG_TIMEOUT_MS 20u", "MKR_WATCHDOG_TIMEOUT_MS 50u"),
        encoding="utf-8",
    )
    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "MKR_WATCHDOG_TIMEOUT_MS" in completed.stderr
    assert "does not match p5_parameters.json" in completed.stderr


def test_unauthorized_protected_hal_caller_is_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    source = project / FIRMWARE / "src" / "bms.c"
    source.write_text(
        source.read_text(encoding="utf-8")
        + "\nvoid unauthorized_probe(void)\n{\n    (void)hal_set_cell_driver(0u, true);\n}\n",
        encoding="utf-8",
    )
    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "firmware source scan failed" in completed.stderr
    assert "src/bms.c:hal_set_cell_driver" in completed.stderr
    assert "stale inputs.firmware_tree_sha256" in completed.stderr


def test_forbidden_identifier_in_doc_is_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    readme = project / P5 / "README.md"
    readme.write_text(
        readme.read_text(encoding="utf-8") + "\nBacktick probe: `covert_placement`.\n",
        encoding="utf-8",
    )
    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "forbidden identifier token" in completed.stderr


def test_host_coverage_tamper_is_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    report_path = project / FIRMWARE / "reports" / "host_verification.json"
    report = _load_json(report_path)
    report["coverage"]["line_percent"] = 85.0
    _save_json(report_path, report)
    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "line coverage below policy threshold" in completed.stderr


def test_unknown_traceability_requirement_is_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    path = project / P5 / "data" / "p5_traceability.csv"
    rows = _read_csv(path)
    rows[0]["requirements"] = "SYS-ZZZ-999"
    _rewrite_csv(path, rows)
    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "unknown requirement SYS-ZZZ-999" in completed.stderr


def test_missing_p5_document_is_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    (project / P5 / "electronics" / "pcb_design_intent.md").unlink()
    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "missing required P5 file" in completed.stderr
    assert "pcb_design_intent.md" in completed.stderr
