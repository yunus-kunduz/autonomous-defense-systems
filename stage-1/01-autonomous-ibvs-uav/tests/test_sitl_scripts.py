from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Mapping

PROJECT = Path(__file__).resolve().parents[1]
SCRIPTS = PROJECT / "scripts"


def _run(
    script: str,
    *args: str,
    env: Mapping[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    merged = os.environ.copy()
    for key in (
        "IBVS_CODE_REVISION",
        "IBVS_EVENT_LOG",
        "IBVS_LOG_DIR",
        "IBVS_MANIFEST",
        "IBVS_RUN_ID",
        "IBVS_SITL_SEED",
        "IBVS_SUMMARY",
        "PYTHONPATH",
    ):
        merged.pop(key, None)
    if env:
        merged.update(env)
    return subprocess.run(
        ["bash", str(SCRIPTS / script), *args],
        cwd=PROJECT,
        env=merged,
        capture_output=True,
        text=True,
        check=False,
    )


def test_sitl_shell_scripts_parse() -> None:
    for script in (
        "start_headless_sim.sh",
        "start_ardupilot_sitl.sh",
        "run_ibvs_sitl.sh",
    ):
        result = subprocess.run(
            ["bash", "-n", str(SCRIPTS / script)],
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, result.stderr


def test_headless_sim_dry_run_uses_fixed_paths(tmp_path: Path) -> None:
    result = _run(
        "start_headless_sim.sh",
        "--dry-run",
        env={"ARDUPILOT_GAZEBO_HOME": str(tmp_path / "ardupilot_gazebo")},
    )

    assert result.returncode == 0, result.stderr
    assert "GZ_SIM_SYSTEM_PLUGIN_PATH=" in result.stdout
    assert "GZ_SIM_RESOURCE_PATH=" in result.stdout
    assert "gz sim -s -r iris_runway.sdf" in result.stdout
    assert "ardupilot_gazebo" in result.stdout


def test_ardupilot_sitl_dry_run_is_fixed_and_parameterized(tmp_path: Path) -> None:
    ardupilot = tmp_path / "ardupilot"
    sim_vehicle = ardupilot / "Tools" / "autotest" / "sim_vehicle.py"
    sim_vehicle.parent.mkdir(parents=True)
    sim_vehicle.write_text("# fake launcher\n", encoding="utf-8")

    result = _run(
        "start_ardupilot_sitl.sh",
        "--dry-run",
        env={
            "ARDUPILOT_HOME": str(ardupilot),
            "SITL_OUT": "127.0.0.1:14555",
            "SITL_SPEEDUP": "1",
            "SITL_SYSID": "1",
        },
    )

    assert result.returncode == 0, result.stderr
    assert f"cd {ardupilot}" in result.stdout
    assert "sim_vehicle.py" in result.stdout
    assert "--model JSON" in result.stdout
    assert "--out=127.0.0.1:14555" in result.stdout
    assert "sitl_deterministic.param" in result.stdout
    assert "-w" in result.stdout.split()


def test_ardupilot_sitl_rejects_invalid_speedup(tmp_path: Path) -> None:
    ardupilot = tmp_path / "ardupilot"
    sim_vehicle = ardupilot / "Tools" / "autotest" / "sim_vehicle.py"
    sim_vehicle.parent.mkdir(parents=True)
    sim_vehicle.write_text("# fake launcher\n", encoding="utf-8")

    result = _run(
        "start_ardupilot_sitl.sh",
        "--dry-run",
        env={"ARDUPILOT_HOME": str(ardupilot), "SITL_SPEEDUP": "0"},
    )

    assert result.returncode == 2
    assert "must be a positive integer" in result.stderr


def test_ibvs_sitl_dry_run_writes_deterministic_manifest(tmp_path: Path) -> None:
    log_dir = tmp_path / "logs"
    result = _run(
        "run_ibvs_sitl.sh",
        "--dry-run",
        env={
            "IBVS_CODE_REVISION": "abc1234",
            "IBVS_LOG_DIR": str(log_dir),
            "IBVS_RUN_ID": "unit-run",
            "IBVS_SITL_SEED": "7",
        },
    )

    assert result.returncode == 0, result.stderr
    manifest = json.loads((log_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["seed"] == 7
    assert manifest["run_id"] == "unit-run"
    assert manifest["code_revision"] == "abc1234"
    assert manifest["event_log"] == str(log_dir / "events.jsonl")
    assert manifest["connection"] == "udp:127.0.0.1:14555"
    assert manifest["evidence_level"] == "sitl"
    assert "not flight" in manifest["note"]
    assert "sim_ibvs_strike.py" in result.stdout


def test_ibvs_sitl_rejects_invalid_seed(tmp_path: Path) -> None:
    result = _run(
        "run_ibvs_sitl.sh",
        "--dry-run",
        env={
            "IBVS_CODE_REVISION": "abc1234",
            "IBVS_LOG_DIR": str(tmp_path),
            "IBVS_SITL_SEED": "-1",
        },
    )

    assert result.returncode == 2
    assert "non-negative integer" in result.stderr


def _fake_python(tmp_path: Path, event_line: str, status: int = 0) -> Path:
    """Create a Python shim that emits a controlled controller event log."""

    wrapper = tmp_path / "fake-python"
    wrapper.write_text(
        f"""#!/usr/bin/env bash
set -euo pipefail
if [[ "${{1:-}}" == "-" || "${{1:-}}" == "-m" ]]; then
    exec "${{REAL_PYTHON:?}}" "$@"
fi
if [[ "${{1:-}}" == *sim_ibvs_strike.py ]]; then
    printf '%s\\n' {json.dumps(event_line)} > "${{IBVS_EVENT_LOG:?}}"
    exit {status}
fi
exec "${{REAL_PYTHON:?}}" "$@"
""",
        encoding="utf-8",
    )
    wrapper.chmod(0o755)
    return wrapper


def _event_line() -> str:
    return json.dumps(
        {
            "schema_version": "1.0",
            "sequence": 0,
            "timestamp_s": 1.5,
            "run_id": "unit-run",
            "scenario_id": "ibvs-sitl",
            "code_revision": "abc1234",
            "config_hash": "f" * 64,
            "evidence_level": "sitl",
            "component": "test",
            "event": "mission.command",
            "level": "info",
            "data": {"altitude_m": 10.0, "distance_m": 20.0},
        }
    )


def test_ibvs_sitl_run_records_and_summarizes_events(tmp_path: Path) -> None:
    log_dir = tmp_path / "logs"
    wrapper = _fake_python(tmp_path, _event_line())

    result = _run(
        "run_ibvs_sitl.sh",
        env={
            "IBVS_CODE_REVISION": "abc1234",
            "IBVS_LOG_DIR": str(log_dir),
            "IBVS_RUN_ID": "unit-run",
            "IBVS_SITL_SEED": "2",
            "PYTHON": str(wrapper),
            "REAL_PYTHON": sys.executable,
        },
    )

    assert result.returncode == 0, result.stderr
    summary = json.loads((log_dir / "summary.json").read_text(encoding="utf-8"))
    assert summary["metadata"]["run_id"] == "unit-run"
    assert summary["metadata"]["code_revision"] == "abc1234"
    assert summary["events"] == 1
    assert summary["min_altitude_m"] == 10.0
    assert summary["max_distance_m"] == 20.0


def test_ibvs_sitl_run_preserves_controller_exit_status(tmp_path: Path) -> None:
    log_dir = tmp_path / "logs"
    wrapper = _fake_python(tmp_path, _event_line(), status=7)

    result = _run(
        "run_ibvs_sitl.sh",
        env={
            "IBVS_CODE_REVISION": "abc1234",
            "IBVS_LOG_DIR": str(log_dir),
            "IBVS_RUN_ID": "unit-run",
            "PYTHON": str(wrapper),
            "REAL_PYTHON": sys.executable,
        },
    )

    assert result.returncode == 7
    assert (log_dir / "summary.json").is_file()


def test_ibvs_sitl_run_fails_when_metrics_reject_the_log(tmp_path: Path) -> None:
    log_dir = tmp_path / "logs"
    wrapper = _fake_python(tmp_path, "{not-json}")

    result = _run(
        "run_ibvs_sitl.sh",
        env={
            "IBVS_CODE_REVISION": "abc1234",
            "IBVS_LOG_DIR": str(log_dir),
            "IBVS_RUN_ID": "unit-run",
            "PYTHON": str(wrapper),
            "REAL_PYTHON": sys.executable,
        },
    )

    assert result.returncode == 2
    assert "invalid JSON" in result.stderr
    assert not (log_dir / "summary.json").exists()
