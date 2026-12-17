"""Host software-in-the-loop component harness for the P8 C11 flight-software baseline."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Any, cast

from .models import SilResult

PROJECT_ROOT = Path(__file__).resolve().parents[3]
P8_DIR = PROJECT_ROOT / "08-embedded-software"
P8_CONFIG = P8_DIR / "config" / "fcc_config.ini"
C_TEST_SUMMARY = re.compile(r"P8 C tests: (\d+) checks, (\d+) failures")
EXPECTED_KEYS = (
    "config",
    "nominal_frame",
    "scheduler_overrun",
    "heartbeat_miss",
    "watchdog_timeout",
    "health_supervisor",
    "invalid_config",
    "command_auth",
    "termination_reset",
    "log_priority",
    "envelope_clamp",
    "schedule",
)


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


def _as_dict(value: Any) -> dict[str, Any]:
    return cast(dict[str, Any], value)


def run_p8_sil(project_root: Path | None = None, timeout: int = 240) -> SilResult:
    """Build and run the P8 host tests and deterministic scenarios."""

    root = project_root or PROJECT_ROOT
    p8_dir = root / "08-embedded-software"
    config = p8_dir / "config" / "fcc_config.ini"
    build = _run(["make", "-C", str(p8_dir), "all"], timeout=timeout)
    if build.returncode != 0:
        return SilResult(
            build_ok=False,
            c_checks=0,
            c_failures=0,
            scenario_count=0,
            scenario_checks={"build": False},
            metrics={"build_stderr": build.stderr[-1000:]},
            notes="P8 host build failed; no SIL scenario evidence produced.",
        )

    c_test = _run([str(p8_dir / "build" / "fcc_tests")], timeout=60)
    match = C_TEST_SUMMARY.search(c_test.stdout)
    c_checks = int(match.group(1)) if match is not None else 0
    c_failures = int(match.group(2)) if match is not None else 1
    scenario_run = _run(
        [str(p8_dir / "build" / "fcc_p8_scenarios"), str(config)],
        timeout=60,
    )
    if scenario_run.returncode != 0:
        return SilResult(
            build_ok=True,
            c_checks=c_checks,
            c_failures=c_failures,
            scenario_count=0,
            scenario_checks={"scenario_binary": False},
            metrics={"scenario_stderr": scenario_run.stderr[-1000:]},
            notes="P8 scenario binary failed.",
        )
    payload = _as_dict(json.loads(scenario_run.stdout))
    scenarios = _as_dict(payload["scenarios"])
    keys = tuple(scenarios.keys())
    checks: dict[str, bool] = {"expected_keys": keys == EXPECTED_KEYS}
    nominal = _as_dict(scenarios.get("nominal_frame", {}))
    checks["nominal"] = (
        nominal.get("arm_status") == 0
        and nominal.get("last_step_status") == 0
        and nominal.get("worst_step_status") == 0
        and nominal.get("frames") == 10
        and nominal.get("dispatches") == 300
        and nominal.get("deadline_misses") == 0
        and nominal.get("budget_violations") == 0
        and nominal.get("watchdog_gate_ok") is True
        and nominal.get("output_valid") is True
        and nominal.get("hal_write_count") == 10
    )
    overrun = _as_dict(scenarios.get("scheduler_overrun", {}))
    checks["scheduler_overrun"] = (
        overrun.get("status") == -9
        and overrun.get("deadline_misses") == 50
        and overrun.get("budget_violations") == 10
        and overrun.get("system_gate_ok") is False
        and overrun.get("system_output_valid") is False
    )
    heartbeat = _as_dict(scenarios.get("heartbeat_miss", {}))
    checks["heartbeat_miss"] = (
        heartbeat.get("step_statuses") == [0, 0, -8]
        and heartbeat.get("consecutive_missed_frames") == 3
        and heartbeat.get("gate_ok") is False
        and heartbeat.get("output_valid") is False
    )
    timeout_case = _as_dict(scenarios.get("watchdog_timeout", {}))
    checks["watchdog_timeout"] = (
        timeout_case.get("step_status") == -8
        and timeout_case.get("frame_elapsed_ms") == 151
        and timeout_case.get("fault_flags") == 2
        and timeout_case.get("gate_ok") is False
        and timeout_case.get("output_valid") is False
    )
    health = _as_dict(scenarios.get("health_supervisor", {}))
    critical = _as_dict(health.get("critical", {}))
    degraded = _as_dict(health.get("degraded", {}))
    checks["health_supervisor"] = (
        critical.get("gate_ok") is False
        and critical.get("output_valid") is False
        and degraded.get("gate_ok") is True
        and degraded.get("output_valid") is True
    )
    invalid = _as_dict(scenarios.get("invalid_config", {}))
    checks["invalid_config"] = (
        invalid.get("parse_status") == -3
        and invalid.get("valid") is False
        and invalid.get("arm_status") == -8
        and invalid.get("gate_ok") is False
        and invalid.get("output_valid") is False
    )
    auth = _as_dict(scenarios.get("command_auth", {}))
    checks["command_auth"] = (
        auth.get("null_status") == -1
        and auth.get("valid_status") == 0
        and auth.get("replay_status") == -7
        and auth.get("wrong_role_status") == -5
        and auth.get("stale_status") == -6
        and auth.get("future_status") == -6
        and auth.get("tampered_status") == -5
    )
    reset = _as_dict(scenarios.get("termination_reset", {}))
    checks["termination_reset"] = (
        reset.get("latched_after_termination") is True
        and reset.get("step_status_while_latched") == -8
        and reset.get("output_valid_while_latched") is False
        and reset.get("reset_air_status") == -8
        and reset.get("reset_unauth_status") == -5
        and reset.get("reset_ok_status") == 0
        and reset.get("post_reset_step_status") == 0
        and reset.get("armed_after_reset") is True
        and reset.get("output_valid_after_reset") is True
    )
    log = _as_dict(scenarios.get("log_priority", {}))
    checks["log_priority"] = (
        log.get("mixed_overflow_count") == 2
        and log.get("mixed_critical_dropped") == 0
        and log.get("mixed_count") == 128
        and log.get("all_critical_overflow_count") == 1
        and log.get("all_critical_dropped") == 1
    )
    clamp = _as_dict(scenarios.get("envelope_clamp", {}))
    checks["envelope_clamp"] = (
        clamp.get("clamp_status") == 0
        and clamp.get("clamped") is True
        and clamp.get("nan_status") == -2
        and clamp.get("nan_output_valid") is False
    )
    schedule = _as_dict(scenarios.get("schedule", {}))
    checks["schedule"] = (
        schedule.get("major_frame_ms") == 100.0
        and len(cast(list[Any], schedule.get("partitions", []))) == 6
        and len(cast(list[Any], schedule.get("windows", []))) == 30
    )
    metrics = {
        "c_test_returncode": c_test.returncode,
        "scenario_returncode": scenario_run.returncode,
        "keys": list(keys),
        "nominal_dispatches": nominal.get("dispatches"),
        "nominal_deadline_misses": nominal.get("deadline_misses"),
        "nominal_budget_violations": nominal.get("budget_violations"),
        "overrun_deadline_misses": overrun.get("deadline_misses"),
        "overrun_budget_violations": overrun.get("budget_violations"),
        "command_auth_last_nonce": auth.get("last_nonce"),
    }
    return SilResult(
        build_ok=True,
        c_checks=c_checks,
        c_failures=c_failures,
        scenario_count=len(keys),
        scenario_checks=checks,
        metrics=metrics,
        notes=(
            "Host software-component integration with simulated HAL; not target RTOS execution, "
            "not HIL, and not DO-178C qualified."
        ),
    )
