from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
import sim_perimeter


def test_sim_main_writes_summary_and_event_log(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    summary_path = tmp_path / "summary.json"
    event_path = tmp_path / "events.jsonl"
    monkeypatch.setenv("RFPERIM_CODE_REVISION", "sim-rev")
    monkeypatch.setenv("RFPERIM_EVENT_LOG", str(event_path))

    code = sim_perimeter.main(["--steps", "80", "--dt", "0.5", "--output", str(summary_path)])

    assert code == 0
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    assert summary["kind"] == "rf-perimeter-sim-summary"
    assert summary["scenario_id"] == "rf-perimeter-demo"
    assert summary["code_revision"] == "sim-rev"
    assert summary["evidence_level"] == "sim"
    assert len(summary["config_hash"]) == 64
    assert summary["final_state"] == "COMPLETE"
    assert summary["degraded_reason"] is None
    assert summary["accepted_measurements"] == 480
    assert summary["rejected_measurements"] == 0
    assert summary["tracks_created"] == 2
    assert summary["tracks_confirmed"] == 2
    assert summary["tracks_lost"] == 0
    assert summary["highest_alert"] == "alert"
    assert summary["alert_events"] >= 2
    assert summary["active_track_count"] == 2
    assert summary["event_log"] == str(event_path)
    assert "not RF hardware" in summary["note"]
    assert "No transmit" in summary["note"]

    lines = event_path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == len([line for line in lines if line.strip()])
    events = [json.loads(line) for line in lines]
    assert events[0]["event"] == "entrypoint.start"
    assert events[-1]["event"] == "entrypoint.end"
    assert events[-1]["data"]["highest_alert"] == "alert"
    assert all(event["code_revision"] == "sim-rev" for event in events)


def test_sim_main_prints_summary_without_output_path(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("RFPERIM_CODE_REVISION", "sim-rev")
    monkeypatch.delenv("RFPERIM_EVENT_LOG", raising=False)

    code = sim_perimeter.main(["--steps", "10"])

    assert code == 1
    summary = json.loads(capsys.readouterr().out)
    assert summary["event_log"] is None
    assert summary["highest_alert"] == "warning"
    assert summary["tracks_confirmed"] >= 1


@pytest.mark.parametrize(
    ("args", "expected_alert"),
    [
        (["--stale-measurements"], "unknown"),
        (["--future-measurements"], "unknown"),
        (["--outage-sensor", "S1", "--outage-sensor", "S2"], "unknown"),
    ],
)
def test_sim_main_fault_injection_prevents_alerts(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    args: list[str],
    expected_alert: str,
) -> None:
    monkeypatch.setenv("RFPERIM_CODE_REVISION", "sim-rev")
    monkeypatch.delenv("RFPERIM_EVENT_LOG", raising=False)
    output = tmp_path / "fault.json"

    code = sim_perimeter.main(["--steps", "30", "--output", str(output), *args])

    assert code == 1
    summary = json.loads(output.read_text(encoding="utf-8"))
    assert summary["final_state"] == "COMPLETE"
    assert summary["highest_alert"] == expected_alert
    assert summary["tracks_confirmed"] == 0
    assert summary["alert_events"] == 0


def test_sim_main_missing_revision_returns_bootstrap_error(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("RFPERIM_CODE_REVISION", raising=False)

    def fail(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        del args, kwargs
        raise FileNotFoundError("git")

    monkeypatch.setattr(subprocess, "run", fail)

    assert sim_perimeter.main([]) == 2
    assert "RFPERIM_CODE_REVISION" in capsys.readouterr().err


@pytest.mark.parametrize(
    "args",
    [
        ["--steps", "0"],
        ["--dt", "0"],
        ["--dt", "nan"],
        ["--noise-rad", "-0.1"],
        ["--outage-sensor", "S9"],
    ],
)
def test_sim_main_rejects_invalid_configuration(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], args: list[str]
) -> None:
    monkeypatch.setenv("RFPERIM_CODE_REVISION", "sim-rev")
    monkeypatch.delenv("RFPERIM_EVENT_LOG", raising=False)

    assert sim_perimeter.main(args) == 2
    assert "error:" in capsys.readouterr().err


def test_sim_main_seed_and_noise_are_reported(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("RFPERIM_CODE_REVISION", "sim-rev")
    monkeypatch.delenv("RFPERIM_EVENT_LOG", raising=False)
    output = tmp_path / "exact.json"

    code = sim_perimeter.main(
        ["--steps", "80", "--seed", "11", "--noise-rad", "0.005", "--output", str(output)]
    )

    assert code == 0
    summary = json.loads(output.read_text(encoding="utf-8"))
    assert summary["seed"] == 11
    assert summary["noise_sigma_rad"] == 0.005
    assert summary["highest_alert"] == "alert"
