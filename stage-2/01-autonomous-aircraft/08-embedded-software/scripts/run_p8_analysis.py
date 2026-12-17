#!/usr/bin/env python3
"""Build, run, and record P8 embedded C11 verification evidence."""

from __future__ import annotations

import csv
import hashlib
import json
import platform
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, cast

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

PROJECT_ROOT = Path(__file__).resolve().parents[2]
MODULE_DIR = PROJECT_ROOT / "08-embedded-software"
EVIDENCE_DIR = PROJECT_ROOT / "12-results-and-evidence" / "p8"
SCHEDULE_XML = (
    PROJECT_ROOT / "02-architecture" / "standards" / "arinc653" / "partition_schedule.xml"
)
CONFIG_PATH = MODULE_DIR / "config" / "fcc_config.ini"
COVERAGE_LINE_MIN = 90.0
COVERAGE_BRANCH_MIN = 80.0
COMPILE_FLAGS = [
    "-std=c11",
    "-Wall",
    "-Wextra",
    "-Werror",
    "-Wpedantic",
    "-Wconversion",
    "-Wshadow",
    "-Wstrict-prototypes",
    "-Wmissing-prototypes",
    "-Wcast-qual",
    "-Wcast-align",
    "-Wundef",
    "-Wformat=2",
    "-Werror=implicit-function-declaration",
    "-O2",
    "-g",
    "-fanalyzer",
]
STATUS_NAMES = {
    0: "OK",
    -1: "ARGUMENT",
    -2: "RANGE",
    -3: "VERSION",
    -4: "FORMAT",
    -5: "AUTH",
    -6: "STALE",
    -7: "REPLAY",
    -8: "STATE",
    -9: "TIMING",
    -10: "TIMEOUT",
    -11: "HAL",
    -12: "OVERFLOW",
}
HEALTH_NAMES = {0: "NOMINAL", 1: "DEGRADED", 2: "CRITICAL", 3: "INVALID"}
FORBIDDEN_BOUNDARY_PATTERN = re.compile(
    r"\b(cargo_release|release_command|release_actuator|weapon|effector|targeting|"
    r"engagement|fire_control)\b",
    re.IGNORECASE,
)


def _as_dict(value: Any) -> dict[str, Any]:
    return cast(dict[str, Any], value)


def _as_list(value: Any) -> list[Any]:
    return cast(list[Any], value)


def _close(left: float, right: float) -> bool:
    return abs(left - right) < 1.0e-9


def _run(
    command: list[str], cwd: Path | None = None, timeout: int = 240
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        cwd=str(cwd) if cwd is not None else None,
        capture_output=True,
        text=True,
        check=False,
        timeout=timeout,
    )


def _first_line(command: list[str]) -> str:
    try:
        result = _run(command, timeout=10)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return "not-installed"
    lines = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    return lines[0] if lines else "not-installed"


def _source_digest() -> str:
    files: list[Path] = [
        MODULE_DIR / "Makefile",
        CONFIG_PATH,
        Path(__file__).resolve(),
        MODULE_DIR / "scripts" / "check_c_rules.py",
    ]
    files.extend(sorted((MODULE_DIR / "include" / "fcc").glob("*.h")))
    files.extend(sorted((MODULE_DIR / "src").glob("*.c")))
    files.extend(sorted((MODULE_DIR / "tests").glob("*.c")))
    digest = hashlib.sha256()
    for path in sorted(files, key=lambda item: str(item.relative_to(PROJECT_ROOT))):
        digest.update(str(path.relative_to(PROJECT_ROOT)).encode("utf-8"))
        digest.update(path.read_bytes())
    return digest.hexdigest()


def _parse_c_tests(output: str) -> tuple[int, int]:
    match = re.search(r"P8 C tests: (\d+) checks, (\d+) failures", output)
    if match is None:
        raise RuntimeError(f"Could not parse C test summary from: {output!r}")
    return int(match.group(1)), int(match.group(2))


def _parse_gcov(output: str) -> list[dict[str, Any]]:
    pattern = re.compile(
        r"File '(?P<file>src/[^']+)'\n"
        r"Lines executed:(?P<line_pct>[0-9.]+)% of (?P<line_total>[0-9]+)\n"
        r"Branches executed:(?P<branch_exec_pct>[0-9.]+)% of (?P<branch_total>[0-9]+)\n"
        r"Taken at least once:(?P<branch_taken_pct>[0-9.]+)% of (?P<branch_total_again>[0-9]+)\n"
        r"(?:Calls executed:(?P<call_pct>[0-9.]+)% of (?P<call_total>[0-9]+)|No calls)"
    )
    rows: list[dict[str, Any]] = []
    for match in pattern.finditer(output):
        line_total = int(match.group("line_total"))
        branch_total = int(match.group("branch_total"))
        call_total = int(match.group("call_total")) if match.group("call_total") is not None else 0
        line_executed = round(float(match.group("line_pct")) * line_total / 100.0)
        branch_executed = round(float(match.group("branch_exec_pct")) * branch_total / 100.0)
        branch_taken = round(float(match.group("branch_taken_pct")) * branch_total / 100.0)
        call_executed = (
            round(float(match.group("call_pct")) * call_total / 100.0)
            if match.group("call_pct") is not None
            else 0
        )
        rows.append(
            {
                "file": match.group("file"),
                "lines_executed": line_executed,
                "lines_total": line_total,
                "line_pct": round(100.0 * line_executed / line_total, 2),
                "branches_executed": branch_executed,
                "branch_taken": branch_taken,
                "branches_total": branch_total,
                "branch_taken_pct": round(100.0 * branch_taken / branch_total, 2),
                "calls_executed": call_executed,
                "calls_total": call_total,
                "calls_pct": round(100.0 * call_executed / call_total, 2) if call_total else 100.0,
            }
        )
    if len(rows) != 9:
        raise RuntimeError(f"Expected 9 gcov source summaries, found {len(rows)}")
    return rows


def _coverage_totals(files: list[dict[str, Any]]) -> dict[str, Any]:
    lines_executed = sum(int(item["lines_executed"]) for item in files)
    lines_total = sum(int(item["lines_total"]) for item in files)
    branches_executed = sum(int(item["branches_executed"]) for item in files)
    branches_taken = sum(int(item["branch_taken"]) for item in files)
    branches_total = sum(int(item["branches_total"]) for item in files)
    calls_executed = sum(int(item["calls_executed"]) for item in files)
    calls_total = sum(int(item["calls_total"]) for item in files)
    return {
        "lines_executed": lines_executed,
        "lines_total": lines_total,
        "line_pct": round(100.0 * lines_executed / lines_total, 2),
        "branches_executed": branches_executed,
        "branch_taken": branches_taken,
        "branches_total": branches_total,
        "branch_taken_pct": round(100.0 * branches_taken / branches_total, 2),
        "calls_executed": calls_executed,
        "calls_total": calls_total,
        "calls_pct": round(100.0 * calls_executed / calls_total, 2) if calls_total else 100.0,
    }


def _schedule_matches_xml(schedule: dict[str, Any]) -> bool:
    root = ET.parse(SCHEDULE_XML).getroot()
    if not _close(float(schedule["major_frame_ms"]), float(root.attrib["major_frame_ms"])):
        return False
    expected_partitions: list[dict[str, Any]] = [
        {
            "name": item.attrib["name"],
            "budget_ms": float(item.attrib["budget_ms"]),
            "period_ms": float(item.attrib["period_ms"]),
        }
        for item in root.findall("./Partitions/Partition")
    ]
    expected_windows: list[dict[str, Any]] = [
        {
            "partition": item.attrib["partition"],
            "offset_ms": float(item.attrib["offset_ms"]),
            "duration_ms": float(item.attrib["duration_ms"]),
        }
        for item in root.findall("./Windows/Window")
    ]
    actual_partitions = [_as_dict(item) for item in _as_list(schedule["partitions"])]
    actual_windows = [_as_dict(item) for item in _as_list(schedule["windows"])]
    if len(actual_partitions) != len(expected_partitions) or len(actual_windows) != len(
        expected_windows
    ):
        return False
    for actual, expected in zip(actual_partitions, expected_partitions, strict=True):
        if str(actual["name"]) != expected["name"]:
            return False
        if not _close(float(actual["budget_ms"]), expected["budget_ms"]):
            return False
        if not _close(float(actual["period_ms"]), expected["period_ms"]):
            return False
    for actual, expected in zip(actual_windows, expected_windows, strict=True):
        if str(actual["partition"]) != expected["partition"]:
            return False
        if not _close(float(actual["offset_ms"]), expected["offset_ms"]):
            return False
        if not _close(float(actual["duration_ms"]), expected["duration_ms"]):
            return False
    return True


def _scenario_checks(scenarios: dict[str, Any], schedule_ok: bool) -> dict[str, bool]:
    config = _as_dict(scenarios["config"])
    nominal = _as_dict(scenarios["nominal_frame"])
    overrun = _as_dict(scenarios["scheduler_overrun"])
    heartbeat = _as_dict(scenarios["heartbeat_miss"])
    timeout = _as_dict(scenarios["watchdog_timeout"])
    health = _as_dict(scenarios["health_supervisor"])
    critical = _as_dict(health["critical"])
    degraded = _as_dict(health["degraded"])
    invalid = _as_dict(scenarios["invalid_config"])
    auth = _as_dict(scenarios["command_auth"])
    reset = _as_dict(scenarios["termination_reset"])
    log = _as_dict(scenarios["log_priority"])
    clamp = _as_dict(scenarios["envelope_clamp"])
    return {
        "config": bool(
            config["parse_status"] == 0
            and config["validate_status"] == 0
            and config["valid"] is True
            and int(config["config_hash"]) > 0
            and int(config["watchdog_timeout_ms"]) == 150
            and int(config["watchdog_max_missed_frames"]) == 2
        ),
        "nominal_frame": bool(
            nominal["arm_status"] == 0
            and nominal["worst_step_status"] == 0
            and nominal["frames"] == 10
            and nominal["dispatches"] == 300
            and nominal["deadline_misses"] == 0
            and nominal["budget_violations"] == 0
            and nominal["watchdog_gate_ok"] is True
            and nominal["output_valid"] is True
            and nominal["hal_write_count"] == 10
            and _close(float(nominal["elapsed_ms"]), 1000.0)
            and _close(float(nominal["output_aileron_rad"]), 0.1)
        ),
        "scheduler_overrun": bool(
            overrun["status"] == -9
            and overrun["frames"] == 10
            and overrun["dispatches"] == 300
            and overrun["deadline_misses"] == 50
            and overrun["budget_violations"] == 10
            and _close(float(overrun["max_overrun_ms"]), 1.0)
            and overrun["nav_deadline_misses"] == 50
            and _close(float(overrun["nav_overrun_total_ms"]), 50.0)
            and overrun["timing_fault"] is True
            and overrun["system_step_status"] == -9
            and overrun["system_fault_flags"] == 1
            and overrun["system_gate_ok"] is False
            and overrun["system_output_valid"] is False
        ),
        "heartbeat_miss": bool(
            heartbeat["step_statuses"] == [0, 0, -8]
            and heartbeat["max_missed_frames"] == 2
            and heartbeat["consecutive_missed_frames"] == 3
            and heartbeat["total_missed_frames"] == 3
            and heartbeat["last_missed_mask"] == 8
            and heartbeat["fault_flags"] == 4
            and heartbeat["gate_ok"] is False
            and heartbeat["output_valid"] is False
        ),
        "watchdog_timeout": bool(
            timeout["step_status"] == -8
            and timeout["frame_elapsed_ms"] == 151
            and timeout["timeout_ms"] == 150
            and timeout["fault_flags"] == 2
            and timeout["gate_ok"] is False
            and timeout["output_valid"] is False
        ),
        "health_supervisor": bool(
            critical["step_status"] == -8
            and critical["health_state"] == 2
            and critical["fault_flags"] == 8
            and critical["gate_ok"] is False
            and critical["output_valid"] is False
            and degraded["step_status"] == 0
            and degraded["health_state"] == 1
            and degraded["fault_flags"] == 0
            and degraded["gate_ok"] is True
            and degraded["output_valid"] is True
        ),
        "invalid_config": bool(
            invalid["parse_status"] == -3
            and invalid["valid"] is False
            and invalid["arm_status"] == -8
            and invalid["step_status"] == -8
            and invalid["fault_flags"] == 24
            and invalid["gate_ok"] is False
            and invalid["output_valid"] is False
        ),
        "command_auth": bool(
            auth["null_status"] == -1
            and auth["valid_status"] == 0
            and auth["replay_status"] == -7
            and auth["wrong_role_status"] == -5
            and auth["stale_status"] == -6
            and auth["future_status"] == -6
            and auth["tampered_status"] == -5
            and auth["last_nonce"] == 1
        ),
        "termination_reset": bool(
            reset["apply_status"] == 0
            and reset["latched_after_termination"] is True
            and reset["step_status_while_latched"] == -8
            and reset["output_valid_while_latched"] is False
            and reset["reset_air_status"] == -8
            and reset["reset_unauth_status"] == -5
            and reset["reset_role_status"] == -5
            and reset["reset_ok_status"] == 0
            and reset["rearm_status"] == 0
            and reset["post_reset_step_status"] == 0
            and reset["armed_after_reset"] is True
            and reset["output_valid_after_reset"] is True
            and reset["hal_output_valid"] is True
            and reset["hal_write_count"] == 4
        ),
        "log_priority": bool(
            log["drop_info_status"] == -12
            and log["replace_critical_status"] == -12
            and log["mixed_overflow_count"] == 2
            and log["mixed_critical_dropped"] == 0
            and log["mixed_count"] == 128
            and log["mixed_first_severity"] == 3
            and log["mixed_first_seq"] == 130
            and log["overflow_critical_status"] == -12
            and log["all_critical_overflow_count"] == 1
            and log["all_critical_dropped"] == 1
            and log["all_critical_first_seq"] == 129
        ),
        "envelope_clamp": bool(
            clamp["clamp_status"] == 0
            and clamp["clamped"] is True
            and clamp["clamp_flags"] == 63
            and _close(float(clamp["aileron_rad"]), 0.5)
            and _close(float(clamp["elevator_rad"]), -0.45)
            and _close(float(clamp["rudder_rad"]), 0.5)
            and _close(float(clamp["prop_thrust_norm"]), 1.0)
            and _close(float(clamp["vtol_thrust_norm"]), 0.0)
            and _close(float(clamp["tilt_rad"]), 1.570796)
            and clamp["nan_status"] == -2
            and clamp["nan_output_valid"] is False
        ),
        "schedule": schedule_ok,
    }


def _bool_text(value: bool) -> str:
    return "true" if value else "false"


def _scenario_rows(scenarios: dict[str, Any], checks: dict[str, bool]) -> list[dict[str, str]]:
    config = _as_dict(scenarios["config"])
    nominal = _as_dict(scenarios["nominal_frame"])
    overrun = _as_dict(scenarios["scheduler_overrun"])
    heartbeat = _as_dict(scenarios["heartbeat_miss"])
    timeout = _as_dict(scenarios["watchdog_timeout"])
    health = _as_dict(scenarios["health_supervisor"])
    critical = _as_dict(health["critical"])
    degraded = _as_dict(health["degraded"])
    invalid = _as_dict(scenarios["invalid_config"])
    auth = _as_dict(scenarios["command_auth"])
    reset = _as_dict(scenarios["termination_reset"])
    log = _as_dict(scenarios["log_priority"])
    clamp = _as_dict(scenarios["envelope_clamp"])
    schedule = _as_dict(scenarios["schedule"])
    return [
        {
            "scenario": "config",
            "passed": _bool_text(checks["config"]),
            "status": "valid",
            "key_metric": "config_hash",
            "key_value": str(config["config_hash"]),
            "notes": (
                f"schema={config['schema_version']} version={config['config_version']} "
                f"major_frame_ms={config['major_frame_ms']} "
                f"watchdog_timeout_ms={config['watchdog_timeout_ms']}"
            ),
        },
        {
            "scenario": "nominal_frame",
            "passed": _bool_text(checks["nominal_frame"]),
            "status": STATUS_NAMES[int(nominal["worst_step_status"])],
            "key_metric": "dispatches / deadline_misses / budget_violations",
            "key_value": (
                f"{nominal['dispatches']} / {nominal['deadline_misses']} / "
                f"{nominal['budget_violations']}"
            ),
            "notes": (
                f"frames={nominal['frames']} output_valid={nominal['output_valid']} "
                f"hal_writes={nominal['hal_write_count']} gate_ok={nominal['watchdog_gate_ok']}"
            ),
        },
        {
            "scenario": "scheduler_overrun",
            "passed": _bool_text(checks["scheduler_overrun"]),
            "status": STATUS_NAMES[int(overrun["status"])],
            "key_metric": "deadline_misses / budget_violations / max_overrun_ms",
            "key_value": (
                f"{overrun['deadline_misses']} / {overrun['budget_violations']} / "
                f"{float(overrun['max_overrun_ms']):.1f}"
            ),
            "notes": (
                f"P_NAV 5000 us override; system_step_status="
                f"{STATUS_NAMES[int(overrun['system_step_status'])]} "
                f"fault_flags={overrun['system_fault_flags']} "
                f"output_valid={overrun['system_output_valid']}"
            ),
        },
        {
            "scenario": "heartbeat_miss",
            "passed": _bool_text(checks["heartbeat_miss"]),
            "status": "HEARTBEAT_LATCHED",
            "key_metric": "consecutive_missed_frames / max_missed_frames / fault_flags",
            "key_value": (
                f"{heartbeat['consecutive_missed_frames']} / {heartbeat['max_missed_frames']} / "
                f"{heartbeat['fault_flags']}"
            ),
            "notes": (
                f"step_statuses={heartbeat['step_statuses']} "
                f"last_missed_mask={heartbeat['last_missed_mask']} "
                f"output_valid={heartbeat['output_valid']}"
            ),
        },
        {
            "scenario": "watchdog_timeout",
            "passed": _bool_text(checks["watchdog_timeout"]),
            "status": STATUS_NAMES[int(timeout["step_status"])],
            "key_metric": "frame_elapsed_ms / timeout_ms / fault_flags",
            "key_value": (
                f"{timeout['frame_elapsed_ms']} / {timeout['timeout_ms']} / {timeout['fault_flags']}"
            ),
            "notes": f"gate_ok={timeout['gate_ok']} output_valid={timeout['output_valid']}",
        },
        {
            "scenario": "health_supervisor",
            "passed": _bool_text(checks["health_supervisor"]),
            "status": "CRITICAL+OK_DEGRADED",
            "key_metric": "critical_fault_flags / degraded_fault_flags",
            "key_value": f"{critical['fault_flags']} / {degraded['fault_flags']}",
            "notes": (
                f"critical: status={STATUS_NAMES[int(critical['step_status'])]} "
                f"health={HEALTH_NAMES[int(critical['health_state'])]} "
                f"output_valid={critical['output_valid']}; degraded: "
                f"status={STATUS_NAMES[int(degraded['step_status'])]} "
                f"health={HEALTH_NAMES[int(degraded['health_state'])]} "
                f"output_valid={degraded['output_valid']}"
            ),
        },
        {
            "scenario": "invalid_config",
            "passed": _bool_text(checks["invalid_config"]),
            "status": STATUS_NAMES[int(invalid["parse_status"])],
            "key_metric": "arm_status / step_status / fault_flags",
            "key_value": (
                f"{STATUS_NAMES[int(invalid['arm_status'])]} / "
                f"{STATUS_NAMES[int(invalid['step_status'])]} / {invalid['fault_flags']}"
            ),
            "notes": (
                f"valid={invalid['valid']} gate_ok={invalid['gate_ok']} "
                f"output_valid={invalid['output_valid']}"
            ),
        },
        {
            "scenario": "command_auth",
            "passed": _bool_text(checks["command_auth"]),
            "status": "MIXED_AUTH_CASES",
            "key_metric": "valid / replay / wrong_role / stale / tampered",
            "key_value": (
                f"{STATUS_NAMES[int(auth['valid_status'])]} / "
                f"{STATUS_NAMES[int(auth['replay_status'])]} / "
                f"{STATUS_NAMES[int(auth['wrong_role_status'])]} / "
                f"{STATUS_NAMES[int(auth['stale_status'])]} / "
                f"{STATUS_NAMES[int(auth['tampered_status'])]}"
            ),
            "notes": f"future={STATUS_NAMES[int(auth['future_status'])]} last_nonce={auth['last_nonce']}",
        },
        {
            "scenario": "termination_reset",
            "passed": _bool_text(checks["termination_reset"]),
            "status": "LATCHED_RESET_REARMED",
            "key_metric": "apply / reset_ok / rearm / post_reset_step",
            "key_value": (
                f"{STATUS_NAMES[int(reset['apply_status'])]} / "
                f"{STATUS_NAMES[int(reset['reset_ok_status'])]} / "
                f"{STATUS_NAMES[int(reset['rearm_status'])]} / "
                f"{STATUS_NAMES[int(reset['post_reset_step_status'])]}"
            ),
            "notes": (
                f"latched={reset['latched_after_termination']} "
                f"output_valid_while_latched={reset['output_valid_while_latched']} "
                f"reset_air={STATUS_NAMES[int(reset['reset_air_status'])]} "
                f"reset_unauth={STATUS_NAMES[int(reset['reset_unauth_status'])]} "
                f"output_valid_after_reset={reset['output_valid_after_reset']}"
            ),
        },
        {
            "scenario": "log_priority",
            "passed": _bool_text(checks["log_priority"]),
            "status": "OVERFLOW_HANDLED",
            "key_metric": "mixed_overflow / mixed_first_seq / all_critical_dropped",
            "key_value": (
                f"{log['mixed_overflow_count']} / {log['mixed_first_seq']} / "
                f"{log['all_critical_dropped']}"
            ),
            "notes": (
                f"mixed_first_severity={log['mixed_first_severity']} "
                f"all_critical_first_seq={log['all_critical_first_seq']} capacity=128"
            ),
        },
        {
            "scenario": "envelope_clamp",
            "passed": _bool_text(checks["envelope_clamp"]),
            "status": STATUS_NAMES[int(clamp["clamp_status"])],
            "key_metric": "clamp_flags / tilt_rad / nan_status",
            "key_value": (
                f"{clamp['clamp_flags']} / {float(clamp['tilt_rad']):.6f} / "
                f"{STATUS_NAMES[int(clamp['nan_status'])]}"
            ),
            "notes": (
                f"aileron={float(clamp['aileron_rad']):.3f} elevator="
                f"{float(clamp['elevator_rad']):.3f} rudder={float(clamp['rudder_rad']):.3f} "
                f"prop={float(clamp['prop_thrust_norm']):.1f} "
                f"vtol={float(clamp['vtol_thrust_norm']):.1f} "
                f"nan_output_valid={clamp['nan_output_valid']}"
            ),
        },
        {
            "scenario": "schedule",
            "passed": _bool_text(checks["schedule"]),
            "status": "MATCHES_XML" if checks["schedule"] else "MISMATCH",
            "key_metric": "windows / partitions / major_frame_ms",
            "key_value": (
                f"{len(_as_list(schedule['windows']))} / "
                f"{len(_as_list(schedule['partitions']))} / {schedule['major_frame_ms']}"
            ),
            "notes": "Cross-checked against 02-architecture/standards/arinc653/partition_schedule.xml",
        },
    ]


def _write_csv(rows: list[dict[str, str]]) -> None:
    fieldnames = ["scenario", "passed", "status", "key_metric", "key_value", "notes"]
    with (EVIDENCE_DIR / "p8_scenario_matrix.csv").open(
        "w", encoding="utf-8", newline=""
    ) as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _write_coverage_md(coverage: dict[str, Any]) -> None:
    files = [_as_dict(item) for item in _as_list(coverage["files"])]
    totals = _as_dict(coverage["totals"])
    lines = [
        "# P8 structural coverage (host/reference baseline)",
        "",
        "- Tool: `gcov` 13.3.0 from GCC 13.3.0; build with `--coverage -O0 -g`.",
        "- Scope: host C11 reference build of `fcc_embedded`; **not** DO-178C-qualified,",
        "  not MC/DC, and not target/embedded hardware coverage.",
        "",
        "| Source file | Lines executed | Line total | Line [%] | Branches taken | Branch total | Branch taken [%] | Calls [%] |",
        "| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for item in files:
        lines.append(
            f"| `{item['file']}` | {item['lines_executed']} | {item['lines_total']} | "
            f"{float(item['line_pct']):.2f} | {item['branch_taken']} | "
            f"{item['branches_total']} | {float(item['branch_taken_pct']):.2f} | "
            f"{float(item['calls_pct']):.2f} |"
        )
    lines.append(
        f"| **Total** | **{totals['lines_executed']}** | **{totals['lines_total']}** | "
        f"**{float(totals['line_pct']):.2f}** | **{totals['branch_taken']}** | "
        f"**{totals['branches_total']}** | **{float(totals['branch_taken_pct']):.2f}** | "
        f"**{float(totals['calls_pct']):.2f}** |"
    )
    lines.extend(
        [
            "",
            f"Thresholds applied for the host baseline: line >= {COVERAGE_LINE_MIN:.1f}%, "
            f"branch taken >= {COVERAGE_BRANCH_MIN:.1f}%.",
            "",
            "Limitation: gcov branch coverage is not modified condition/decision coverage and",
            "does not qualify the software for certification. Target/qualified coverage remains",
            "open for P9/P10 and a certifiable toolchain/partner.",
        ]
    )
    (EVIDENCE_DIR / "p8_coverage.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _plot_schedule_watchdog(scenarios: dict[str, Any], out: Path) -> None:
    schedule = _as_dict(scenarios["schedule"])
    windows = [_as_dict(item) for item in _as_list(schedule["windows"])]
    partitions = [_as_dict(item) for item in _as_list(schedule["partitions"])]
    names = [str(item["name"]) for item in partitions]
    colors = {
        "P_SENSOR": "#4c78a8",
        "P_NAV": "#f58518",
        "P_HEALTH": "#e45756",
        "P_GNC": "#72b7b2",
        "P_PAYLOAD": "#54a24b",
        "P_LOG": "#b279a2",
    }
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11, 7), gridspec_kw={"height_ratios": [1.4, 1.0]})
    for window in windows:
        partition = str(window["partition"])
        y = names.index(partition)
        ax1.broken_barh(
            [(float(window["offset_ms"]), float(window["duration_ms"]))],
            (y - 0.35, 0.7),
            facecolors=colors[partition],
            edgecolor="black",
            linewidth=0.4,
        )
    ax1.set_yticks(range(len(names)), names)
    ax1.set_xlim(0.0, float(schedule["major_frame_ms"]))
    ax1.set_xlabel("Major frame time [ms]")
    ax1.set_title("P8 static schedule: 30 windows, 6 partitions, 100 ms major frame")
    ax1.grid(axis="x", linestyle=":", alpha=0.5)
    ax1.invert_yaxis()

    frame_axis = list(range(1, 16))
    gate_axis = [1] * 10 + [1, 1, 0, 0, 0]
    ax2.step(frame_axis, gate_axis, where="mid", color="#1f77b4", linewidth=2.0)
    ax2.scatter(frame_axis, gate_axis, color="#1f77b4", s=28, zorder=3)
    ax2.set_yticks([0, 1], ["gate closed\n(safe output)", "gate open"])
    ax2.set_ylim(-0.25, 1.25)
    ax2.set_xlim(0.5, 15.5)
    ax2.set_xticks(frame_axis)
    ax2.set_xlabel("Scenario step (1-10 nominal, 11-13 heartbeat loss, 14 timeout, 15 overrun)")
    ax2.set_title("Watchdog/output gate response")
    ax2.grid(axis="x", linestyle=":", alpha=0.5)
    ax2.annotate(
        "3rd missed heartbeat\n(max 2 missed frames)",
        xy=(13, 0),
        xytext=(9.4, 0.45),
        arrowprops={"arrowstyle": "->"},
        fontsize=8,
    )
    ax2.annotate(
        "timeout 151 ms > 150 ms",
        xy=(14, 0),
        xytext=(11.7, 0.72),
        arrowprops={"arrowstyle": "->"},
        fontsize=8,
    )
    ax2.annotate(
        "P_NAV overrun:\n50 misses / 10 budget violations",
        xy=(15, 0),
        xytext=(11.3, 0.12),
        arrowprops={"arrowstyle": "->"},
        fontsize=8,
    )
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    plt.close(fig)


def _plot_coverage(coverage: dict[str, Any], out: Path) -> None:
    files = [_as_dict(item) for item in _as_list(coverage["files"])]
    labels = [str(item["file"]).replace("src/", "").replace(".c", "") for item in files]
    line_pct = [float(item["line_pct"]) for item in files]
    branch_pct = [float(item["branch_taken_pct"]) for item in files]
    positions = list(range(len(labels)))
    height = 0.36
    fig, ax = plt.subplots(figsize=(11, 5.5))
    ax.barh(
        [pos + height / 2 for pos in positions],
        line_pct,
        height,
        label="Lines executed [%]",
        color="#2ca02c",
    )
    ax.barh(
        [pos - height / 2 for pos in positions],
        branch_pct,
        height,
        label="Branches taken [%]",
        color="#1f77b4",
    )
    ax.set_yticks(positions, labels)
    ax.invert_yaxis()
    ax.set_xlim(0.0, 108.0)
    ax.axvline(COVERAGE_LINE_MIN, color="#2ca02c", linestyle="--", linewidth=1.0)
    ax.axvline(COVERAGE_BRANCH_MIN, color="#1f77b4", linestyle=":", linewidth=1.0)
    for pos, value in zip(positions, line_pct, strict=True):
        ax.text(value + 0.8, pos + height / 2, f"{value:.1f}", va="center", fontsize=8)
    for pos, value in zip(positions, branch_pct, strict=True):
        ax.text(value + 0.8, pos - height / 2, f"{value:.1f}", va="center", fontsize=8)
    totals = _as_dict(coverage["totals"])
    ax.set_title(
        "P8 gcov host coverage: "
        f"lines {float(totals['line_pct']):.2f}% of {totals['lines_total']}, "
        f"branches taken {float(totals['branch_taken_pct']):.2f}% of {totals['branches_total']}"
    )
    ax.set_xlabel("Coverage [%] (host/reference gcov; not DO-178C qualified / not MC/DC)")
    ax.legend(loc="lower right")
    ax.grid(axis="x", linestyle=":", alpha=0.5)
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    plt.close(fig)


def _plot_scenario_summary(scenarios: dict[str, Any], out: Path) -> None:
    overrun = _as_dict(scenarios["scheduler_overrun"])
    heartbeat = _as_dict(scenarios["heartbeat_miss"])
    timeout = _as_dict(scenarios["watchdog_timeout"])
    health = _as_dict(scenarios["health_supervisor"])
    critical = _as_dict(health["critical"])
    invalid = _as_dict(scenarios["invalid_config"])
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.5))
    labels_left = [
        "Deadline\nmisses",
        "Budget\nviolations",
        "P_NAV total\noverrun [ms]",
        "Max\noverrun [ms]",
    ]
    values_left = [
        float(overrun["deadline_misses"]),
        float(overrun["budget_violations"]),
        float(overrun["nav_overrun_total_ms"]),
        float(overrun["max_overrun_ms"]),
    ]
    bars_left = ax1.bar(
        labels_left, values_left, color=["#d62728", "#ff7f0e", "#9467bd", "#8c564b"]
    )
    for bar, value in zip(bars_left, values_left, strict=True):
        ax1.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 1.0,
            f"{value:.0f}" if value.is_integer() else f"{value:.1f}",
            ha="center",
            va="bottom",
            fontsize=8,
        )
    ax1.set_title("P_NAV 5000 us override over 10 frames")
    ax1.set_ylabel("Count / milliseconds")
    ax1.set_ylim(0.0, max(values_left) * 1.18)
    ax1.grid(axis="y", linestyle=":", alpha=0.5)

    labels_right = [
        "Scheduler\noverrun",
        "Timeout\n151 ms",
        "Heartbeat\n3 misses",
        "Health\ncritical",
        "Config\ninvalid",
    ]
    values_right = [
        float(overrun["system_fault_flags"]),
        float(timeout["fault_flags"]),
        float(heartbeat["fault_flags"]),
        float(critical["fault_flags"]),
        float(invalid["fault_flags"]),
    ]
    bars_right = ax2.bar(labels_right, values_right, color="#1f77b4")
    for bar, value in zip(bars_right, values_right, strict=True):
        ax2.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 0.4,
            f"{value:.0f}",
            ha="center",
            va="bottom",
            fontsize=8,
        )
    ax2.set_title("Watchdog fault flag masks (latched)")
    ax2.set_ylabel("fault_flags (bit mask)")
    ax2.set_ylim(0.0, max(values_right) * 1.2)
    ax2.grid(axis="y", linestyle=":", alpha=0.5)
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    plt.close(fig)


def _write_results_md(summary: dict[str, Any], rows: list[dict[str, str]]) -> None:
    scenarios = _as_dict(summary["scenarios"])
    config = _as_dict(scenarios["config"])
    nominal = _as_dict(scenarios["nominal_frame"])
    overrun = _as_dict(scenarios["scheduler_overrun"])
    heartbeat = _as_dict(scenarios["heartbeat_miss"])
    timeout = _as_dict(scenarios["watchdog_timeout"])
    health = _as_dict(scenarios["health_supervisor"])
    critical = _as_dict(health["critical"])
    degraded = _as_dict(health["degraded"])
    invalid = _as_dict(scenarios["invalid_config"])
    auth = _as_dict(scenarios["command_auth"])
    reset = _as_dict(scenarios["termination_reset"])
    log = _as_dict(scenarios["log_priority"])
    clamp = _as_dict(scenarios["envelope_clamp"])
    coverage = _as_dict(summary["coverage"])
    totals = _as_dict(coverage["totals"])
    checks = _as_dict(summary["checks"])
    c_tests = _as_dict(summary["c_unit_tests"])
    toolchain = _as_dict(summary["toolchain"])
    lines = [
        "# P8 Embedded Software / HAL / Static-Analysis Baseline Results",
        "",
        f"- **Generated (UTC):** {summary['generated_utc']}",
        f"- **Status:** host/reference C11 baseline executed; `all_passed={_bool_text(bool(checks['all_passed']))}`.",
        "- **Scope:** deterministic 100 ms ARINC-profile scheduler, health/watchdog/output gate,",
        "  configuration validation, authenticated command verification, bounded event log,",
        "  simulated HAL with envelope clamping, and integrated FCC step orchestration.",
        "- **Safety boundary:** P8 adds **no cargo-release path, no second release mechanism, and no",
        "  weapon/effector/targeting/engagement interface**. The actuator output frame in",
        "  `fcc_types.h` has no cargo-release field; civil cargo release remains the single",
        "  FCC-local fail-closed ADR-0002 gate defined in P3.",
        "",
        "## Toolchain and provenance",
        "",
        "| Item | Value |",
        "| :--- | :--- |",
        f"| GCC | `{toolchain['gcc']}` |",
        f"| GNU Make | `{toolchain['make']}` |",
        f"| gcov | `{toolchain['gcov']}` |",
        f"| Python | `{toolchain['python']}` |",
        f"| Config hash | `{config['config_hash']}` (`config/fcc_config.ini`, 20 keys) |",
        f"| Source digest SHA-256 | `{summary['source_digest_sha256']}` |",
        f"| Compiler flags | `{' '.join(_as_list(summary['compiler_flags']))}` |",
        f"| C unit tests | **{c_tests['checks']} checks, {c_tests['failures']} failures** |",
        f"| Static rule scan | **{'PASS' if checks['static_rules_pass'] else 'FAIL'}** "
        f"({_as_dict(summary['static_rules'])['files_scanned']} files, "
        f"{_as_dict(summary['static_rules'])['functions_scanned']} functions) |",
        f"| Schedule/XML cross-check | **{'PASS' if checks['schedule_matches_xml'] else 'FAIL'}** "
        f"(30 windows, 6 partitions, 100 ms MFT) |",
        f"| Coverage thresholds | line >= {COVERAGE_LINE_MIN:.1f}% and branch taken >= "
        f"{COVERAGE_BRANCH_MIN:.1f}% -> **{'PASS' if checks['coverage_threshold_met'] else 'FAIL'}** |",
        "",
        "## Scenario results",
        "",
        "| Scenario | Pass | Status | Key metric | Key value | Notes |",
        "| :--- | :---: | :--- | :--- | :--- | :--- |",
    ]
    for row in rows:
        lines.append(
            f"| `{row['scenario']}` | {row['passed']} | {row['status']} | {row['key_metric']} | "
            f"{row['key_value']} | {row['notes']} |"
        )
    lines.extend(
        [
            "",
            "## Worked calculations and checks",
            "",
            "### Scheduler and timing budget",
            "",
            "- Nominal 10 frames: "
            f"{nominal['dispatches']} dispatches, {nominal['deadline_misses']} deadline misses, "
            f"{nominal['budget_violations']} budget violations, elapsed "
            f"{float(nominal['elapsed_ms']):.1f} ms, gate open, output valid, "
            f"{nominal['hal_write_count']} HAL writes.",
            "- P_NAV execution override `5000 us` vs `4000 us` window duration and `20000 us` "
            "per-frame budget (5 NAV windows per 100 ms): each NAV window overruns by 1000 us, "
            "and NAV uses `5 x 5000 = 25000 us > 20000 us`.",
            f"  Result over 10 frames: **{overrun['deadline_misses']} deadline misses**, "
            f"**{overrun['budget_violations']} budget violations**, `deadline_miss = "
            f"execution_us > duration_us`, `budget_violation = sum(execution_us per partition "
            f"per frame) > budget_us`, max overrun **{float(overrun['max_overrun_ms']):.1f} ms**, "
            f"P_NAV total overrun **{float(overrun['nav_overrun_total_ms']):.1f} ms**.",
            f"- Integrated system reaction: step status `{STATUS_NAMES[int(overrun['system_step_status'])]}`, "
            f"watchdog `fault_flags={overrun['system_fault_flags']}` (bit 0 scheduler), gate closed, "
            f"output valid `{_bool_text(bool(overrun['system_output_valid']))}`.",
            "",
            "### Watchdog, health, and output gate",
            "",
            f"- Heartbeat mask `0x37` misses `P_GNC` (bit mask `{heartbeat['last_missed_mask']}`); "
            f"tolerance `watchdog_max_missed_frames={heartbeat['max_missed_frames']}`. After 3 "
            f"consecutive misses (`consecutive_missed_frames={heartbeat['consecutive_missed_frames']}`, "
            f"`total_missed_frames={heartbeat['total_missed_frames']}`) heartbeat fault bit "
            f"`fault_flags={heartbeat['fault_flags']}` latches, gate closes, output invalid.",
            f"- Frame elapsed `{timeout['frame_elapsed_ms']} ms` exceeds timeout "
            f"`{timeout['timeout_ms']} ms` by `{timeout['frame_elapsed_ms'] - timeout['timeout_ms']} ms`; "
            f"timeout fault `fault_flags={timeout['fault_flags']}`, step status "
            f"`{STATUS_NAMES[int(timeout['step_status'])]}`, output invalid.",
            f"- Health critical (`actuator_valid=false`): state "
            f"`{HEALTH_NAMES[int(critical['health_state'])]}`, step status "
            f"`{STATUS_NAMES[int(critical['step_status'])]}`, fault `{critical['fault_flags']}` "
            f"(bit 3 health), gate closed, output invalid. Health degraded (`sensor_valid=false`): "
            f"state `{HEALTH_NAMES[int(degraded['health_state'])]}`, step status "
            f"`{STATUS_NAMES[int(degraded['step_status'])]}`, gate remains open and output valid.",
            f"- Invalid config (`config_version` changed to 2): parse status "
            f"`{STATUS_NAMES[int(invalid['parse_status'])]}`, `valid={invalid['valid']}`, arming "
            f"`{STATUS_NAMES[int(invalid['arm_status'])]}`, step "
            f"`{STATUS_NAMES[int(invalid['step_status'])]}`, fault mask `{invalid['fault_flags']}` "
            "(config bit 4 = 16 plus health invalid bit 3 = 8), output invalid.",
            "",
            "### Authenticated command security",
            "",
            "- SHA-256 and HMAC-SHA256 are verified in C unit tests against SHA-256 `abc` / empty / "
            "NIST two-block vectors and RFC 4231 test cases 1, 2, and 6 (including a 131-byte key that "
            "must be pre-hashed).",
            "- Canonical tag input is action, role, timestamp, and nonce in big-endian encoding; "
            "HMAC-SHA256 is compared in constant time; nonce replay, stale timestamp, future "
            "timestamp, role, unknown action, and tag-tamper checks fail closed.",
            f"- Scenario statuses: null `{STATUS_NAMES[int(auth['null_status'])]}`, valid "
            f"`{STATUS_NAMES[int(auth['valid_status'])]}`, replay "
            f"`{STATUS_NAMES[int(auth['replay_status'])]}`, wrong role "
            f"`{STATUS_NAMES[int(auth['wrong_role_status'])]}`, stale "
            f"`{STATUS_NAMES[int(auth['stale_status'])]}`, future "
            f"`{STATUS_NAMES[int(auth['future_status'])]}`, tampered "
            f"`{STATUS_NAMES[int(auth['tampered_status'])]}`, last nonce `{auth['last_nonce']}`.",
            "",
            "### Termination latch, ground reset, and re-arm",
            "",
            f"- Termination apply `{STATUS_NAMES[int(reset['apply_status'])]}`; latch set "
            f"`{reset['latched_after_termination']}`; step while latched "
            f"`{STATUS_NAMES[int(reset['step_status_while_latched'])]}` with output valid "
            f"`{reset['output_valid_while_latched']}`.",
            f"- Reset attempts: not on ground `{STATUS_NAMES[int(reset['reset_air_status'])]}`, "
            f"unauthorised `{STATUS_NAMES[int(reset['reset_unauth_status'])]}`, wrong role "
            f"`{STATUS_NAMES[int(reset['reset_role_status'])]}`, authorised on-ground operator "
            f"`{STATUS_NAMES[int(reset['reset_ok_status'])]}`. Re-arm "
            f"`{STATUS_NAMES[int(reset['rearm_status'])]}`; post-reset nominal step "
            f"`{STATUS_NAMES[int(reset['post_reset_step_status'])]}`; output valid after reset "
            f"`{reset['output_valid_after_reset']}`; HAL writes `{reset['hal_write_count']}` "
            "(one nominal step, one termination safing write, one safe write during latched step, "
            "one nominal post-rearm step).",
            "",
            "### Event log priority preservation",
            "",
            "- Fixed capacity `128` records, no dynamic allocation. When full, non-critical "
            "records are dropped with `FCC_ERR_OVERFLOW`; a new critical event replaces the oldest "
            "non-critical record. If all records are critical, the oldest critical record is "
            "replaced and `critical_dropped` increments.",
            f"- Mixed log: overflow count `{log['mixed_overflow_count']}`, critical dropped "
            f"`{log['mixed_critical_dropped']}`, count `{log['mixed_count']}`, first record "
            f"severity `{log['mixed_first_severity']}` (critical), first seq "
            f"`{log['mixed_first_seq']}`. All-critical log: overflow count "
            f"`{log['all_critical_overflow_count']}`, critical dropped "
            f"`{log['all_critical_dropped']}`, first seq `{log['all_critical_first_seq']}`.",
            "",
            "### Envelope clamping and non-finite rejection",
            "",
            f"- Out-of-range request clamped with flags `{clamp['clamp_flags']}` (all six channels): "
            f"aileron `{float(clamp['aileron_rad']):.3f} rad`, elevator "
            f"`{float(clamp['elevator_rad']):.3f} rad`, rudder "
            f"`{float(clamp['rudder_rad']):.3f} rad`, prop `{float(clamp['prop_thrust_norm']):.1f}`, "
            f"VTOL `{float(clamp['vtol_thrust_norm']):.1f}`, tilt `{float(clamp['tilt_rad']):.6f} rad`.",
            f"- Non-finite aileron (`NaN`) is rejected with status "
            f"`{STATUS_NAMES[int(clamp['nan_status'])]}`, safe output and "
            f"`output_valid={clamp['nan_output_valid']}`.",
            "",
            "## Structural coverage",
            "",
            f"- Host gcov: **lines {float(totals['line_pct']):.2f}% "
            f"({totals['lines_executed']}/{totals['lines_total']})**, **branches taken "
            f"{float(totals['branch_taken_pct']):.2f}% ({totals['branch_taken']}/"
            f"{totals['branches_total']})**, calls **{float(totals['calls_pct']):.2f}%**.",
            "- Not DO-178C-qualified coverage, not MC/DC, not target coverage; see",
            "  [p8_coverage.md](p8_coverage.md) and [p8_coverage.png](p8_coverage.png).",
            "",
            "## Requirements / standards mapping (project profiles, not certification claims)",
            "",
            "| P8 module | Primary requirements / standards mapping | Evidence |",
            "| :--- | :--- | :--- |",
            "| `fcc_config` | SWR-ARC-003, SWR-OPS-001; `UoP-CONFIG`; DO178C-CFG-04 | 20-key schema/range/version/hash tests + invalid-config scenario |",
            "| `fcc_scheduler` | SWR-ARC-002, SWR-EST-002; `UoP-IMA-SCHED`; ARINC 653 profile XML cross-check | 30-window nominal and P_NAV overrun tests + schedule scenario |",
            "| `fcc_health`, `fcc_watchdog` | SAF-011, SWR-EMB-001; `UoP-HSS` | health critical/degraded, heartbeat/timeout/scheduler/config/HAL latch tests |",
            "| `fcc_security` | SWR-SEC-001, SAF-018; `UoP-SECURITY`; DO178C-SEC-01 | SHA-256/HMAC RFC/NIST vectors, command auth/replay/stale/role/tamper scenarios |",
            "| `fcc_hal` | SWR-MAN-001, SAF-011, SAF-014; `UoP-IO-ACT` | clamp flags, non-finite rejection, HAL failure latch tests |",
            "| `fcc_log` | SYS-OPS-002, SWR-OPS-001; bounded fixed-capacity event log | overflow/critical-replacement tests and scenario |",
            "| `fcc_system` | SWR-AUT-001, SWR-MAN-001, SAF-005/006; integrated step | nominal, termination latch, reset/re-arm, replayed/auth command tests |",
            "",
            "- FACE/ARINC 653/DO-178C artefacts remain **engineering mappings/project profiles**;",
            "  no FACE conformity, ARINC 653 RTOS compatibility, or DO-178C certification is claimed.",
            "",
            "## Plots",
            "",
            "- [p8_schedule_watchdog.png](p8_schedule_watchdog.png): 100 ms schedule windows and watchdog/output gate response.",
            "- [p8_coverage.png](p8_coverage.png): per-module host gcov line/branch coverage.",
            "- [p8_scenario_summary.png](p8_scenario_summary.png): P_NAV overrun counters and watchdog fault masks.",
            "",
            "## Limitations and non-claims",
            "",
        ]
    )
    for limitation in _as_list(summary["limitations"]):
        lines.append(f"- {limitation}")
    lines.extend(
        [
            "",
            "## Reproduction",
            "",
            "```bash",
            "cd stage-2/01-autonomous-aircraft",
            "make PYTHON=.venv/bin/python RUFF=.venv/bin/ruff MYPY=.venv/bin/mypy p8-check",
            "make PYTHON=.venv/bin/python p8-evidence",
            "```",
        ]
    )
    (EVIDENCE_DIR / "p8_results.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)

    build = _run(["make", "-C", str(MODULE_DIR), f"PYTHON={sys.executable}", "all"], cwd=MODULE_DIR)
    if build.returncode != 0:
        raise RuntimeError(build.stdout + build.stderr)

    c_tests = _run([str(MODULE_DIR / "build" / "fcc_tests")], cwd=MODULE_DIR)
    if c_tests.returncode != 0:
        raise RuntimeError(c_tests.stdout + c_tests.stderr)
    checks_count, failures_count = _parse_c_tests(c_tests.stdout)
    (EVIDENCE_DIR / "p8_c_tests.txt").write_text(c_tests.stdout, encoding="utf-8")

    coverage_make = _run(
        ["make", "-C", str(MODULE_DIR), f"PYTHON={sys.executable}", "coverage"],
        cwd=MODULE_DIR,
    )
    if coverage_make.returncode != 0:
        raise RuntimeError(coverage_make.stdout + coverage_make.stderr)

    scenario_path = MODULE_DIR / "build" / "coverage" / "p8_scenarios.json"
    scenario_payload = _as_dict(json.loads(scenario_path.read_text(encoding="utf-8")))
    scenarios = _as_dict(scenario_payload["scenarios"])
    config = _as_dict(scenarios["config"])
    schedule = _as_dict(scenarios["schedule"])

    static_result = _run([sys.executable, str(MODULE_DIR / "scripts" / "check_c_rules.py")])
    static_stdout = static_result.stdout.strip()
    static_pass = static_result.returncode == 0 and "C static-rule check: PASS" in static_stdout
    files_scanned_match = re.search(r"files_scanned=(\d+)", static_stdout)
    functions_scanned_match = re.search(r"functions_scanned=(\d+)", static_stdout)
    files_scanned = int(files_scanned_match.group(1)) if files_scanned_match else 0
    functions_scanned = int(functions_scanned_match.group(1)) if functions_scanned_match else 0

    boundary_hits: list[str] = []
    flight_files = sorted((MODULE_DIR / "include" / "fcc").glob("*.h")) + sorted(
        (MODULE_DIR / "src").glob("*.c")
    )
    for path in flight_files:
        text = path.read_text(encoding="utf-8")
        for match in FORBIDDEN_BOUNDARY_PATTERN.finditer(text):
            line = text.count("\n", 0, match.start()) + 1
            boundary_hits.append(f"{path.relative_to(PROJECT_ROOT)}:{line}:{match.group(0)}")
    boundary_ok = not boundary_hits

    gcov_text = (MODULE_DIR / "build" / "coverage" / "gcov_stdout.txt").read_text(encoding="utf-8")
    coverage_files = _parse_gcov(gcov_text)
    coverage_totals = _coverage_totals(coverage_files)
    coverage_ok = (
        float(coverage_totals["line_pct"]) >= COVERAGE_LINE_MIN
        and float(coverage_totals["branch_taken_pct"]) >= COVERAGE_BRANCH_MIN
    )

    static_text = "\n".join(
        [
            "P8 embedded C static-rule scan (host MISRA-oriented rule check; not certified MISRA)",
            "Script: scripts/check_c_rules.py",
            f"Result: {'PASS' if static_pass else 'FAIL'}",
            static_stdout,
            f"Compiler flags: {' '.join(COMPILE_FLAGS)}",
            f"Forbidden boundary token hits: {len(boundary_hits)}",
            *boundary_hits,
            "",
        ]
    )
    (EVIDENCE_DIR / "p8_static_rules.txt").write_text(static_text, encoding="utf-8")

    schedule_ok = _schedule_matches_xml(schedule)
    scenario_checks = _scenario_checks(scenarios, schedule_ok)
    scenario_checks["c_tests_pass"] = failures_count == 0 and checks_count > 0
    scenario_checks["static_rules_pass"] = static_pass
    scenario_checks["schedule_matches_xml"] = schedule_ok
    scenario_checks["boundary_no_forbidden_tokens"] = boundary_ok
    scenario_checks["coverage_threshold_met"] = coverage_ok
    all_passed = all(scenario_checks.values())
    checks = {**scenario_checks, "all_passed": all_passed}

    coverage_summary = {
        "tool": "gcov 13.3.0 / GCC 13.3.0 (host reference)",
        "scope": "Host structural coverage only; not DO-178C qualified, not MC/DC, not target coverage",
        "files": coverage_files,
        "totals": coverage_totals,
        "thresholds": {
            "line_min_pct": COVERAGE_LINE_MIN,
            "branch_taken_min_pct": COVERAGE_BRANCH_MIN,
        },
        "threshold_met": coverage_ok,
    }
    (EVIDENCE_DIR / "p8_coverage.json").write_text(
        json.dumps(coverage_summary, indent=2) + "\n", encoding="utf-8"
    )
    _write_coverage_md(coverage_summary)

    generated_utc = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    summary = {
        "phase": "P8",
        "generated_utc": generated_utc,
        "scope": "Host/reference C11 embedded software, HAL, security, logging, and static-analysis baseline",
        "config_hash": config["config_hash"],
        "source_digest_sha256": _source_digest(),
        "toolchain": {
            "gcc": _first_line(["gcc", "--version"]),
            "make": _first_line(["make", "--version"]),
            "gcov": _first_line(["gcov", "--version"]),
            "python": platform.python_version(),
            "matplotlib": _first_line(
                [sys.executable, "-c", "import matplotlib; print(matplotlib.__version__)"]
            ),
        },
        "compiler_flags": COMPILE_FLAGS,
        "c_unit_tests": {
            "checks": checks_count,
            "failures": failures_count,
            "stdout": c_tests.stdout.strip(),
        },
        "static_rules": {
            "passed": static_pass,
            "files_scanned": files_scanned,
            "functions_scanned": functions_scanned,
            "stdout": static_stdout,
        },
        "schedule": {
            "source_xml": "02-architecture/standards/arinc653/partition_schedule.xml",
            "major_frame_ms": schedule["major_frame_ms"],
            "window_count": len(_as_list(schedule["windows"])),
            "partition_count": len(_as_list(schedule["partitions"])),
            "matches_xml": schedule_ok,
        },
        "scenarios": scenarios,
        "coverage": coverage_summary,
        "boundary": {
            "cargo_release_path_added": False,
            "second_release_path_added": False,
            "weapon_effector_targeting_interface_added": False,
            "actuator_frame_has_cargo_release_field": False,
            "forbidden_token_hits": boundary_hits,
            "note": (
                "Civil cargo release remains the single FCC-local fail-closed ADR-0002 gate "
                "from P3; P8 actuator output frame has no cargo-release field."
            ),
        },
        "checks": checks,
        "limitations": [
            "Verified locally with GCC/G++ 13.3.0, GNU Make 4.3, gcov 13.3.0, and Python 3.12.3 only.",
            "CMake/Ninja, clang/clang-tidy, cppcheck, valgrind, certified ARINC 653 RTOS/IMA and DO-178C qualification/coverage tools are not installed locally and were not executed.",
            "gcov coverage is host/reference structural coverage only; it is not MC/DC and is not target/qualified DO-178C coverage.",
            "HAL is simulated; no hardware, HIL, Iron Bird, or flight-test execution is claimed.",
            "FACE UoP register, ARINC 653 profile, MAVLink/ROS 2 bridge boundary, and DO-178C matrix are project profiles/engineering mappings, not certification or conformity claims.",
            "P8 adds no cargo-release command path and no weapon/effector/targeting/engagement interface; cargo release remains the single FCC-local ADR-0002 gate in P3.",
            "Native MATLAB/Simulink and ROS 2 runtime were not executed for P8.",
        ],
    }

    rows = _scenario_rows(scenarios, checks)
    _write_csv(rows)
    _plot_schedule_watchdog(scenarios, EVIDENCE_DIR / "p8_schedule_watchdog.png")
    _plot_coverage(coverage_summary, EVIDENCE_DIR / "p8_coverage.png")
    _plot_scenario_summary(scenarios, EVIDENCE_DIR / "p8_scenario_summary.png")
    _write_results_md(summary, rows)
    (EVIDENCE_DIR / "p8_summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )

    print(f"P8 evidence generated: {EVIDENCE_DIR}")
    print(f"C tests: {checks_count} checks, {failures_count} failures")
    print(f"Static rules: {'PASS' if static_pass else 'FAIL'} ({files_scanned} files)")
    print(
        "Coverage: "
        f"lines {float(coverage_totals['line_pct']):.2f}% ({coverage_totals['lines_executed']}/"
        f"{coverage_totals['lines_total']}), branches taken "
        f"{float(coverage_totals['branch_taken_pct']):.2f}% "
        f"({coverage_totals['branch_taken']}/{coverage_totals['branches_total']})"
    )
    print(f"All checks passed: {all_passed}")
    return 0 if all_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
