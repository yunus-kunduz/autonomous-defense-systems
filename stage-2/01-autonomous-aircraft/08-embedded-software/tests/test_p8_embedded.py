"""Python verification tests for the P8 embedded C11 baseline."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, cast

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[2]
MODULE_DIR = PROJECT_ROOT / "08-embedded-software"
CONFIG_PATH = MODULE_DIR / "config" / "fcc_config.ini"
SCHEDULE_XML = (
    PROJECT_ROOT / "02-architecture" / "standards" / "arinc653" / "partition_schedule.xml"
)
EVIDENCE_DIR = PROJECT_ROOT / "12-results-and-evidence" / "p8"


@pytest.fixture(scope="module")
def build_dir() -> Path:
    result = subprocess.run(
        ["make", "-C", str(MODULE_DIR), "all"],
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    return MODULE_DIR / "build"


@pytest.fixture(scope="module")
def scenarios(build_dir: Path) -> dict[str, Any]:
    result = subprocess.run(
        [str(build_dir / "fcc_p8_scenarios"), str(CONFIG_PATH)],
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    payload = cast(dict[str, Any], json.loads(result.stdout))
    return cast(dict[str, Any], payload["scenarios"])


def test_c_unit_tests(build_dir: Path) -> None:
    result = subprocess.run(
        [str(build_dir / "fcc_tests")],
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    match = re.search(r"P8 C tests: (\d+) checks, 0 failures", result.stdout)
    assert match is not None
    assert int(match.group(1)) >= 900


def test_static_rules_scan() -> None:
    result = subprocess.run(
        [sys.executable, str(MODULE_DIR / "scripts" / "check_c_rules.py")],
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "C static-rule check: PASS" in result.stdout
    assert "files_scanned=18" in result.stdout
    assert "functions_scanned=55" in result.stdout


def test_config_and_nominal_frames(scenarios: dict[str, Any]) -> None:
    config = cast(dict[str, Any], scenarios["config"])
    assert config["parse_status"] == 0
    assert config["validate_status"] == 0
    assert config["valid"] is True
    assert config["config_hash"] > 0
    assert config["schema_version"] == 1
    assert config["config_version"] == 1
    assert config["major_frame_ms"] == pytest.approx(100.0)
    assert config["watchdog_timeout_ms"] == 150
    assert config["watchdog_max_missed_frames"] == 2
    assert config["aircraft_mass_kg"] == pytest.approx(25.0)

    nominal = cast(dict[str, Any], scenarios["nominal_frame"])
    assert nominal["arm_status"] == 0
    assert nominal["last_step_status"] == 0
    assert nominal["worst_step_status"] == 0
    assert nominal["frames"] == 10
    assert nominal["scheduler_frames"] == 10
    assert nominal["dispatches"] == 300
    assert nominal["deadline_misses"] == 0
    assert nominal["budget_violations"] == 0
    assert nominal["elapsed_ms"] == pytest.approx(1000.0)
    assert nominal["watchdog_gate_ok"] is True
    assert nominal["output_valid"] is True
    assert nominal["output_aileron_rad"] == pytest.approx(0.1)
    assert nominal["hal_write_count"] == 10
    assert nominal["utc_ms"] == 1700000001000
    assert nominal["log_count"] >= 1


def test_scheduler_overrun_and_watchdog(scenarios: dict[str, Any]) -> None:
    overrun = cast(dict[str, Any], scenarios["scheduler_overrun"])
    assert overrun["status"] == -9
    assert overrun["frames"] == 10
    assert overrun["dispatches"] == 300
    assert overrun["deadline_misses"] == 50
    assert overrun["budget_violations"] == 10
    assert overrun["max_overrun_ms"] == pytest.approx(1.0)
    assert overrun["nav_deadline_misses"] == 50
    assert overrun["nav_overrun_total_ms"] == pytest.approx(50.0)
    assert overrun["timing_fault"] is True
    assert overrun["trace_count"] == 30
    assert overrun["system_step_status"] == -9
    assert overrun["system_fault_flags"] == 1
    assert overrun["system_gate_ok"] is False
    assert overrun["system_output_valid"] is False

    heartbeat = cast(dict[str, Any], scenarios["heartbeat_miss"])
    assert heartbeat["step_statuses"] == [0, 0, -8]
    assert heartbeat["max_missed_frames"] == 2
    assert heartbeat["consecutive_missed_frames"] == 3
    assert heartbeat["total_missed_frames"] == 3
    assert heartbeat["last_missed_mask"] == 8
    assert heartbeat["fault_flags"] == 4
    assert heartbeat["gate_ok"] is False
    assert heartbeat["output_valid"] is False

    timeout = cast(dict[str, Any], scenarios["watchdog_timeout"])
    assert timeout["step_status"] == -8
    assert timeout["frame_elapsed_ms"] == 151
    assert timeout["timeout_ms"] == 150
    assert timeout["fault_flags"] == 2
    assert timeout["gate_ok"] is False
    assert timeout["output_valid"] is False


def test_health_and_invalid_config(scenarios: dict[str, Any]) -> None:
    health = cast(dict[str, Any], scenarios["health_supervisor"])
    critical = cast(dict[str, Any], health["critical"])
    degraded = cast(dict[str, Any], health["degraded"])
    assert critical == {
        "step_status": -8,
        "health_state": 2,
        "fault_flags": 8,
        "gate_ok": False,
        "output_valid": False,
    }
    assert degraded == {
        "step_status": 0,
        "health_state": 1,
        "fault_flags": 0,
        "gate_ok": True,
        "output_valid": True,
    }

    invalid = cast(dict[str, Any], scenarios["invalid_config"])
    assert invalid["parse_status"] == -3
    assert invalid["valid"] is False
    assert invalid["arm_status"] == -8
    assert invalid["step_status"] == -8
    assert invalid["fault_flags"] == 24
    assert invalid["gate_ok"] is False
    assert invalid["output_valid"] is False


def test_command_auth_and_termination_reset(scenarios: dict[str, Any]) -> None:
    auth = cast(dict[str, Any], scenarios["command_auth"])
    assert auth["null_status"] == -1
    assert auth["valid_status"] == 0
    assert auth["replay_status"] == -7
    assert auth["wrong_role_status"] == -5
    assert auth["stale_status"] == -6
    assert auth["future_status"] == -6
    assert auth["tampered_status"] == -5
    assert auth["last_nonce"] == 1

    reset = cast(dict[str, Any], scenarios["termination_reset"])
    assert reset["apply_status"] == 0
    assert reset["latched_after_termination"] is True
    assert reset["step_status_while_latched"] == -8
    assert reset["output_valid_while_latched"] is False
    assert reset["reset_air_status"] == -8
    assert reset["reset_unauth_status"] == -5
    assert reset["reset_role_status"] == -5
    assert reset["reset_ok_status"] == 0
    assert reset["rearm_status"] == 0
    assert reset["post_reset_step_status"] == 0
    assert reset["armed_after_reset"] is True
    assert reset["output_valid_after_reset"] is True
    assert reset["hal_output_valid"] is True
    assert reset["hal_write_count"] == 4


def test_log_priority_and_envelope_clamp(scenarios: dict[str, Any]) -> None:
    log = cast(dict[str, Any], scenarios["log_priority"])
    assert log["drop_info_status"] == -12
    assert log["replace_critical_status"] == -12
    assert log["mixed_overflow_count"] == 2
    assert log["mixed_critical_dropped"] == 0
    assert log["mixed_count"] == 128
    assert log["mixed_first_severity"] == 3
    assert log["mixed_first_seq"] == 130
    assert log["overflow_critical_status"] == -12
    assert log["all_critical_overflow_count"] == 1
    assert log["all_critical_dropped"] == 1
    assert log["all_critical_first_seq"] == 129

    clamp = cast(dict[str, Any], scenarios["envelope_clamp"])
    assert clamp["clamp_status"] == 0
    assert clamp["clamped"] is True
    assert clamp["clamp_flags"] == 63
    assert clamp["aileron_rad"] == pytest.approx(0.5)
    assert clamp["elevator_rad"] == pytest.approx(-0.45)
    assert clamp["rudder_rad"] == pytest.approx(0.5)
    assert clamp["prop_thrust_norm"] == pytest.approx(1.0)
    assert clamp["vtol_thrust_norm"] == pytest.approx(0.0)
    assert clamp["tilt_rad"] == pytest.approx(1.570796)
    assert clamp["nan_status"] == -2
    assert clamp["nan_output_valid"] is False


def test_exported_schedule_matches_arinc653_profile(scenarios: dict[str, Any]) -> None:
    schedule = cast(dict[str, Any], scenarios["schedule"])
    root = ET.parse(SCHEDULE_XML).getroot()
    assert schedule["major_frame_ms"] == pytest.approx(float(root.attrib["major_frame_ms"]))

    expected_partitions = [
        {
            "name": item.attrib["name"],
            "budget_ms": float(item.attrib["budget_ms"]),
            "period_ms": float(item.attrib["period_ms"]),
        }
        for item in root.findall("./Partitions/Partition")
    ]
    expected_windows = [
        {
            "partition": item.attrib["partition"],
            "offset_ms": float(item.attrib["offset_ms"]),
            "duration_ms": float(item.attrib["duration_ms"]),
        }
        for item in root.findall("./Windows/Window")
    ]
    actual_partitions = cast(list[dict[str, Any]], schedule["partitions"])
    actual_windows = cast(list[dict[str, Any]], schedule["windows"])
    assert len(actual_partitions) == len(expected_partitions) == 6
    assert len(actual_windows) == len(expected_windows) == 30
    for actual, expected in zip(actual_partitions, expected_partitions, strict=True):
        assert actual["name"] == expected["name"]
        assert actual["budget_ms"] == pytest.approx(expected["budget_ms"])
        assert actual["period_ms"] == pytest.approx(expected["period_ms"])
    for actual, expected in zip(actual_windows, expected_windows, strict=True):
        assert actual["partition"] == expected["partition"]
        assert actual["offset_ms"] == pytest.approx(expected["offset_ms"])
        assert actual["duration_ms"] == pytest.approx(expected["duration_ms"])


def test_p8_evidence_artifacts_present() -> None:
    summary_path = EVIDENCE_DIR / "p8_summary.json"
    assert summary_path.exists()
    summary = cast(dict[str, Any], json.loads(summary_path.read_text(encoding="utf-8")))
    checks = cast(dict[str, Any], summary["checks"])
    assert checks["all_passed"] is True
    assert checks["c_tests_pass"] is True
    assert checks["schedule_matches_xml"] is True
    assert checks["static_rules_pass"] is True
    assert checks["boundary_no_forbidden_tokens"] is True
    for name in (
        "p8_results.md",
        "p8_summary.json",
        "p8_scenario_matrix.csv",
        "p8_static_rules.txt",
        "p8_c_tests.txt",
        "p8_coverage.md",
        "p8_coverage.json",
        "p8_schedule_watchdog.png",
        "p8_coverage.png",
        "p8_scenario_summary.png",
    ):
        path = EVIDENCE_DIR / name
        assert path.exists(), f"Missing P8 evidence artefact: {path}"
        assert path.stat().st_size > 0
