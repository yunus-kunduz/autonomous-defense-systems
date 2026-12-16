from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
import sim_timing_integrity


def test_sim_main_writes_summary_and_event_log(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    summary_path = tmp_path / "nested" / "summary.json"
    event_path = tmp_path / "events.jsonl"
    monkeypatch.setenv("TIMINGINT_CODE_REVISION", "sim-rev")
    monkeypatch.setenv("TIMINGINT_EVENT_LOG", str(event_path))

    code = sim_timing_integrity.main(
        ["--steps", "80", "--dt", "0.5", "--output", str(summary_path)]
    )

    assert code == 0
    assert str(summary_path) in capsys.readouterr().out
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    assert summary["kind"] == "timing-integrity-sim-summary"
    assert summary["schema_version"] == "1.0"
    assert summary["scenario_id"] == "timing-integrity-demo"
    assert summary["code_revision"] == "sim-rev"
    assert summary["evidence_level"] == "sim"
    assert len(summary["config_hash"]) == 64
    assert summary["steps"] == 80
    assert summary["max_steps"] == 80
    assert summary["dt_s"] == 0.5
    assert summary["seed"] == 17
    assert summary["final_state"] == "COMPLETE"
    assert summary["degraded_reason"] is None
    assert summary["accepted_measurements"] == 146
    assert summary["rejected_measurements"] == 14
    assert summary["fault_events"] == 1
    assert summary["recovery_events"] == 1
    assert summary["holdover_events"] == 1
    assert summary["highest_mode"] == "HOLDOVER"
    assert summary["final_mode"] == "LOCKED"
    assert summary["final_reason"] == "locked"
    assert summary["final_initialized"] is True
    assert summary["final_reference_fault"] is False
    assert summary["final_holdover_active"] is False
    assert summary["final_faulted_sources"] == []
    assert summary["final_reference_age_s"] == 0.0
    assert summary["final_backup_age_s"] == 0.0
    assert summary["final_offset_error_s"] is not None
    assert abs(summary["final_offset_error_s"]) < 0.005
    assert summary["final_offset_std_s"] > 0.0
    assert summary["final_drift_std_s_per_s"] > 0.0
    assert summary["final_protection_level_s"] > summary["final_offset_std_s"]
    assert summary["event_log"] == str(event_path)
    assert "simulated timing-offset" in summary["note"]
    assert "read-only" in summary["note"]

    lines = event_path.read_text(encoding="utf-8").splitlines()
    events = [json.loads(line) for line in lines]
    assert events[0]["event"] == "entrypoint.start"
    assert events[0]["data"]["steps"] == 80
    assert events[0]["data"]["holdover_after_s"] == 0.75
    assert events[0]["data"]["max_holdover_s"] == 10.0
    assert events[-1]["event"] == "entrypoint.end"
    assert events[-1]["data"]["final_mode"] == "LOCKED"
    assert events[-1]["data"]["final_state"] == "COMPLETE"
    assert events[-1]["data"]["holdover_events"] == 1
    assert all(event["code_revision"] == "sim-rev" for event in events)


def test_sim_main_prints_summary_without_output_path(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("TIMINGINT_CODE_REVISION", "sim-rev")
    monkeypatch.delenv("TIMINGINT_EVENT_LOG", raising=False)

    code = sim_timing_integrity.main(["--steps", "60"])

    assert code == 0
    summary = json.loads(capsys.readouterr().out)
    assert summary["event_log"] is None
    assert summary["final_state"] == "COMPLETE"
    assert summary["final_mode"] == "LOCKED"
    assert summary["steps"] == 60


@pytest.mark.parametrize(
    "args",
    [
        ["--stale-measurements"],
        ["--future-measurements"],
    ],
)
def test_sim_main_timestamp_faults_leave_monitor_initializing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, args: list[str]
) -> None:
    monkeypatch.setenv("TIMINGINT_CODE_REVISION", "sim-rev")
    monkeypatch.delenv("TIMINGINT_EVENT_LOG", raising=False)
    output = tmp_path / "fault.json"

    code = sim_timing_integrity.main(["--steps", "30", "--output", str(output), *args])

    assert code == 1
    summary = json.loads(output.read_text(encoding="utf-8"))
    assert summary["final_state"] == "INITIALIZING"
    assert summary["final_mode"] == "INITIALIZING"
    assert summary["final_reason"] == "awaiting-reference"
    assert summary["accepted_measurements"] == 0
    assert summary["rejected_measurements"] == 60
    assert summary["fault_events"] == 0
    assert summary["final_offset_s"] is None
    assert summary["final_offset_error_s"] is None
    assert summary["timestamp_offset_s"] in {-10.0, 5.0}


def test_sim_main_reference_outage_latches_holdover_exceeded(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TIMINGINT_CODE_REVISION", "sim-rev")
    monkeypatch.delenv("TIMINGINT_EVENT_LOG", raising=False)
    output = tmp_path / "holdover.json"

    code = sim_timing_integrity.main(
        [
            "--steps",
            "40",
            "--reference-outage-start",
            "5",
            "--reference-outage-duration",
            "35",
            "--reference-step-duration",
            "0",
            "--output",
            str(output),
        ]
    )

    assert code == 1
    summary = json.loads(output.read_text(encoding="utf-8"))
    assert summary["final_state"] == "UNTRUSTED"
    assert summary["final_mode"] == "UNTRUSTED"
    assert summary["final_reason"] == "holdover-exceeded"
    assert summary["final_reference_age_s"] is not None
    assert summary["final_reference_age_s"] > 10.0
    assert summary["final_reference_fault"] is False
    assert summary["accepted_measurements"] > 0
    assert summary["rejected_measurements"] == 0
    assert summary["holdover_events"] == 1


@pytest.mark.parametrize(
    ("start", "duration", "expected_reason"),
    [
        ("5", "35", "holdover-exceeded"),
        ("5", "35", "covariance-exceeded"),
    ],
)
def test_sim_main_long_outages_latch_untrusted(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    start: str,
    duration: str,
    expected_reason: str,
) -> None:
    monkeypatch.setenv("TIMINGINT_CODE_REVISION", "sim-rev")
    monkeypatch.delenv("TIMINGINT_EVENT_LOG", raising=False)
    output = tmp_path / f"untrusted-{expected_reason}.json"
    args = [
        "--steps",
        "40",
        "--reference-outage-start",
        start,
        "--reference-outage-duration",
        duration,
        "--reference-step-duration",
        "0",
    ]
    if expected_reason == "covariance-exceeded":
        args += [
            "--backup-outage-start",
            start,
            "--backup-outage-duration",
            duration,
        ]

    code = sim_timing_integrity.main([*args, "--output", str(output)])

    assert code == 1
    summary = json.loads(output.read_text(encoding="utf-8"))
    assert summary["final_state"] == "UNTRUSTED"
    assert summary["final_mode"] == "UNTRUSTED"
    assert summary["final_reason"] == expected_reason
    assert summary["final_holdover_active"] is False


def test_sim_main_combined_outage_without_initial_lock_is_initializing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TIMINGINT_CODE_REVISION", "sim-rev")
    monkeypatch.delenv("TIMINGINT_EVENT_LOG", raising=False)
    output = tmp_path / "empty.json"

    code = sim_timing_integrity.main(
        [
            "--steps",
            "10",
            "--reference-outage-start",
            "0",
            "--reference-outage-duration",
            "10",
            "--backup-outage-start",
            "0",
            "--backup-outage-duration",
            "10",
            "--output",
            str(output),
        ]
    )
    assert code == 1
    summary = json.loads(output.read_text(encoding="utf-8"))
    assert summary["final_state"] == "INITIALIZING"
    assert summary["accepted_measurements"] == 0
    assert summary["rejected_measurements"] == 0


def test_sim_main_without_fault_injection_is_locked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TIMINGINT_CODE_REVISION", "sim-rev")
    monkeypatch.delenv("TIMINGINT_EVENT_LOG", raising=False)
    output = tmp_path / "nominal.json"

    code = sim_timing_integrity.main(
        ["--steps", "20", "--reference-step-duration", "0", "--output", str(output)]
    )

    assert code == 0
    summary = json.loads(output.read_text(encoding="utf-8"))
    assert summary["fault_events"] == 0
    assert summary["recovery_events"] == 0
    assert summary["holdover_events"] == 0
    assert summary["accepted_measurements"] == 40
    assert summary["rejected_measurements"] == 0
    assert summary["highest_mode"] == "LOCKED"
    assert summary["final_mode"] == "LOCKED"


def test_sim_main_reports_custom_configuration(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TIMINGINT_CODE_REVISION", "sim-rev")
    monkeypatch.delenv("TIMINGINT_EVENT_LOG", raising=False)
    event_path = tmp_path / "custom-events.jsonl"
    monkeypatch.setenv("TIMINGINT_EVENT_LOG", str(event_path))
    output = tmp_path / "custom.json"

    code = sim_timing_integrity.main(
        [
            "--steps",
            "20",
            "--dt",
            "0.25",
            "--seed",
            "5",
            "--reference-noise-s",
            "0.001",
            "--backup-noise-s",
            "0.002",
            "--base-offset-s",
            "0.1",
            "--drift-s-per-s",
            "0.0001",
            "--reference-step-at",
            "4",
            "--reference-step-duration",
            "2",
            "--reference-step-offset-s",
            "0.05",
            "--holdover-after-s",
            "0.5",
            "--max-holdover-s",
            "2.0",
            "--reference-outage-start",
            "8",
            "--reference-outage-duration",
            "2",
            "--backup-outage-start",
            "12",
            "--backup-outage-duration",
            "1",
            "--output",
            str(output),
        ]
    )

    assert code == 0
    summary = json.loads(output.read_text(encoding="utf-8"))
    assert summary["seed"] == 5
    assert summary["dt_s"] == 0.25
    assert summary["reference_noise_sigma_s"] == 0.001
    assert summary["backup_noise_sigma_s"] == 0.002
    assert summary["base_offset_s"] == 0.1
    assert summary["drift_s_per_s"] == 0.0001
    assert summary["reference_outage_steps"] == [8, 9]
    assert summary["backup_outage_steps"] == [12]
    assert summary["reference_step_at"] == 4
    assert summary["reference_step_duration"] == 2
    assert summary["reference_step_offset_s"] == 0.05
    assert summary["holdover_after_s"] == 0.5
    assert summary["max_holdover_s"] == 2.0
    assert summary["final_state"] == "COMPLETE"
    assert summary["final_mode"] == "LOCKED"
    assert summary["final_reference_fault"] is False
    assert summary["fault_events"] >= 1
    assert summary["recovery_events"] >= 1
    assert summary["final_offset_error_s"] is not None
    assert abs(summary["final_offset_error_s"]) < 0.05
    assert summary["event_log"] == str(event_path)
    assert event_path.exists()


def test_sim_main_missing_revision_returns_bootstrap_error(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("TIMINGINT_CODE_REVISION", raising=False)

    def fail(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        del args, kwargs
        raise FileNotFoundError("git")

    monkeypatch.setattr(subprocess, "run", fail)

    assert sim_timing_integrity.main([]) == 2
    assert "TIMINGINT_CODE_REVISION" in capsys.readouterr().err


@pytest.mark.parametrize(
    "args",
    [
        ["--steps", "0"],
        ["--dt", "0"],
        ["--dt", "nan"],
        ["--dt", "inf"],
        ["--reference-noise-s", "-0.1"],
        ["--reference-noise-s", "nan"],
        ["--backup-noise-s", "-0.1"],
        ["--backup-noise-s", "inf"],
        ["--base-offset-s", "nan"],
        ["--drift-s-per-s", "inf"],
        ["--reference-step-offset-s", "nan"],
        ["--reference-step-at", "-1"],
        ["--reference-step-duration", "-1"],
        ["--holdover-after-s", "nan"],
        ["--holdover-after-s", "0"],
        ["--max-holdover-s", "nan"],
        ["--max-holdover-s", "0"],
        ["--holdover-after-s", "2", "--max-holdover-s", "1"],
        ["--reference-outage-start", "-1", "--reference-outage-duration", "2"],
        ["--reference-outage-start", "1", "--reference-outage-duration", "0"],
        ["--reference-outage-duration", "2"],
        ["--reference-outage-start", "1", "--reference-outage-duration", "-1"],
        ["--backup-outage-start", "-1", "--backup-outage-duration", "2"],
        ["--backup-outage-start", "1", "--backup-outage-duration", "0"],
        ["--backup-outage-duration", "2"],
    ],
)
def test_sim_main_rejects_invalid_configuration(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], args: list[str]
) -> None:
    monkeypatch.setenv("TIMINGINT_CODE_REVISION", "sim-rev")
    monkeypatch.delenv("TIMINGINT_EVENT_LOG", raising=False)

    assert sim_timing_integrity.main(args) == 2
    assert "error:" in capsys.readouterr().err
