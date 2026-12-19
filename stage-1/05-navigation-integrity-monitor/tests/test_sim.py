from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
import sim_nav_integrity


def test_sim_main_writes_summary_and_event_log(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    summary_path = tmp_path / "summary.json"
    event_path = tmp_path / "events.jsonl"
    monkeypatch.setenv("NAVINT_CODE_REVISION", "sim-rev")
    monkeypatch.setenv("NAVINT_EVENT_LOG", str(event_path))

    code = sim_nav_integrity.main(["--steps", "80", "--dt", "0.5", "--output", str(summary_path)])

    assert code == 0
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    assert summary["kind"] == "nav-integrity-sim-summary"
    assert summary["scenario_id"] == "nav-integrity-demo"
    assert summary["code_revision"] == "sim-rev"
    assert summary["evidence_level"] == "sim"
    assert len(summary["config_hash"]) == 64
    assert summary["final_state"] == "COMPLETE"
    assert summary["degraded_reason"] is None
    assert summary["accepted_measurements"] + summary["rejected_measurements"] == 160
    assert summary["fault_events"] == 1
    assert summary["recovery_events"] == 1
    assert summary["highest_mode"] == "DEGRADED"
    assert summary["final_mode"] == "NOMINAL"
    assert summary["final_reason"] == "nominal"
    assert summary["final_gnss_fault"] is False
    assert summary["final_dead_reckoning"] is False
    assert summary["final_position_error_m"] is not None
    assert summary["final_position_error_m"] < 3.0
    assert summary["event_log"] == str(event_path)
    assert "simulated GNSS/odometry" in summary["note"]
    assert "read-only" in summary["note"]

    lines = event_path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == len([line for line in lines if line.strip()])
    events = [json.loads(line) for line in lines]
    assert events[0]["event"] == "entrypoint.start"
    assert events[-1]["event"] == "entrypoint.end"
    assert events[-1]["data"]["final_mode"] == "NOMINAL"
    assert all(event["code_revision"] == "sim-rev" for event in events)


def test_sim_main_prints_summary_without_output_path(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("NAVINT_CODE_REVISION", "sim-rev")
    monkeypatch.delenv("NAVINT_EVENT_LOG", raising=False)

    code = sim_nav_integrity.main(["--steps", "60"])

    assert code == 0
    summary = json.loads(capsys.readouterr().out)
    assert summary["event_log"] is None
    assert summary["final_state"] == "COMPLETE"
    assert summary["final_mode"] == "NOMINAL"


@pytest.mark.parametrize(
    "args",
    [
        ["--stale-measurements"],
        ["--future-measurements"],
        ["--gnss-outage-start", "0", "--gnss-outage-duration", "30"],
    ],
)
def test_sim_main_fault_injection_prevents_a_trusted_solution(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, args: list[str]
) -> None:
    monkeypatch.setenv("NAVINT_CODE_REVISION", "sim-rev")
    monkeypatch.delenv("NAVINT_EVENT_LOG", raising=False)
    output = tmp_path / "fault.json"

    code = sim_nav_integrity.main(["--steps", "30", "--output", str(output), *args])

    assert code == 1
    summary = json.loads(output.read_text(encoding="utf-8"))
    assert summary["final_state"] == "INITIALIZING"
    assert summary["final_mode"] == "INITIALIZING"
    assert summary["accepted_measurements"] == 0
    assert summary["fault_events"] == 0


def test_sim_main_long_outage_latches_untrusted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("NAVINT_CODE_REVISION", "sim-rev")
    monkeypatch.delenv("NAVINT_EVENT_LOG", raising=False)
    output = tmp_path / "untrusted.json"

    code = sim_nav_integrity.main(
        [
            "--steps",
            "60",
            "--gnss-outage-start",
            "5",
            "--gnss-outage-duration",
            "35",
            "--odometry-outage-start",
            "5",
            "--odometry-outage-duration",
            "35",
            "--output",
            str(output),
        ]
    )

    assert code == 1
    summary = json.loads(output.read_text(encoding="utf-8"))
    assert summary["final_state"] == "UNTRUSTED"
    assert summary["final_mode"] == "UNTRUSTED"
    assert summary["final_reason"] == "covariance-exceeded"


def test_sim_main_without_fault_injection_is_nominal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("NAVINT_CODE_REVISION", "sim-rev")
    monkeypatch.delenv("NAVINT_EVENT_LOG", raising=False)
    output = tmp_path / "nominal.json"

    code = sim_nav_integrity.main(
        ["--steps", "20", "--gnss-step-duration", "0", "--output", str(output)]
    )

    assert code == 0
    summary = json.loads(output.read_text(encoding="utf-8"))
    assert summary["fault_events"] == 0
    assert summary["recovery_events"] == 0
    assert summary["highest_mode"] == "NOMINAL"


def test_sim_main_reports_seed_noise_and_custom_geometry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("NAVINT_CODE_REVISION", "sim-rev")
    monkeypatch.delenv("NAVINT_EVENT_LOG", raising=False)
    output = tmp_path / "exact.json"

    code = sim_nav_integrity.main(
        [
            "--steps",
            "20",
            "--seed",
            "5",
            "--gnss-noise-m",
            "0.5",
            "--odometry-noise-mps",
            "0.05",
            "--start-north-m",
            "10",
            "--start-east-m",
            "-4",
            "--velocity-north-mps",
            "1",
            "--velocity-east-mps",
            "2",
            "--gnss-step-duration",
            "0",
            "--output",
            str(output),
        ]
    )

    assert code == 0
    summary = json.loads(output.read_text(encoding="utf-8"))
    assert summary["seed"] == 5
    assert summary["gnss_noise_sigma_m"] == 0.5
    assert summary["odometry_noise_sigma_mps"] == 0.05
    assert summary["final_position_error_m"] < 3.0


def test_sim_main_missing_revision_returns_bootstrap_error(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("NAVINT_CODE_REVISION", raising=False)

    def fail(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        del args, kwargs
        raise FileNotFoundError("git")

    monkeypatch.setattr(subprocess, "run", fail)

    assert sim_nav_integrity.main([]) == 2
    assert "NAVINT_CODE_REVISION" in capsys.readouterr().err


@pytest.mark.parametrize(
    "args",
    [
        ["--steps", "0"],
        ["--dt", "0"],
        ["--dt", "nan"],
        ["--gnss-noise-m", "-0.1"],
        ["--odometry-noise-mps", "-0.1"],
        ["--start-north-m", "inf"],
        ["--velocity-east-mps", "nan"],
        ["--gnss-step-at", "-1"],
        ["--gnss-step-duration", "-1"],
        ["--gnss-step-north-m", "nan"],
        ["--gnss-outage-start", "-1"],
        ["--gnss-outage-duration", "2"],
        ["--odometry-outage-start", "1", "--odometry-outage-duration", "0"],
        ["--gnss-outage-start", "1", "--gnss-outage-duration", "0"],
    ],
)
def test_sim_main_rejects_invalid_configuration(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], args: list[str]
) -> None:
    monkeypatch.setenv("NAVINT_CODE_REVISION", "sim-rev")
    monkeypatch.delenv("NAVINT_EVENT_LOG", raising=False)

    assert sim_nav_integrity.main(args) == 2
    assert "error:" in capsys.readouterr().err
