from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
import sim_patrol


def test_sim_main_writes_summary_and_event_log(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    summary_path = tmp_path / "summary.json"
    event_path = tmp_path / "events.jsonl"
    monkeypatch.setenv("PATROL_CODE_REVISION", "sim-rev")
    monkeypatch.setenv("PATROL_EVENT_LOG", str(event_path))

    code = sim_patrol.main(["--steps", "800", "--dt", "0.1", "--output", str(summary_path)])

    assert code == 0
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    assert summary["kind"] == "ugv-sim-summary"
    assert summary["scenario_id"] == "ugv-sim-square"
    assert summary["code_revision"] == "sim-rev"
    assert summary["evidence_level"] == "sim"
    assert len(summary["config_hash"]) == 64
    assert summary["final_state"] == "IDLE"
    assert summary["safe_reason"] is None
    assert summary["route_complete"] is True
    assert summary["returned_home"] is True
    assert summary["command_count"] > 0
    assert summary["event_log"] == str(event_path)
    assert "not hardware" in summary["note"]

    lines = event_path.read_text(encoding="utf-8").splitlines()
    assert lines
    events = [json.loads(line) for line in lines]
    assert events[0]["event"] == "entrypoint.start"
    assert events[-1]["event"] == "entrypoint.end"
    assert events[-1]["data"]["returned_home"] is True
    assert all(event["code_revision"] == "sim-rev" for event in events)


def test_sim_main_prints_summary_without_output_path(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("PATROL_CODE_REVISION", "sim-rev")
    monkeypatch.delenv("PATROL_EVENT_LOG", raising=False)

    code = sim_patrol.main(["--steps", "20", "--battery-v", "10.0"])

    assert code == 1
    summary = json.loads(capsys.readouterr().out)
    assert summary["safe_reason"] == "battery-low"
    assert summary["final_state"] == "SAFE"
    assert summary["returned_home"] is False
    assert summary["command_count"] == 0
    assert summary["event_log"] is None


@pytest.mark.parametrize(
    ("args", "reason"),
    [
        (["--battery-v", "10.0"], "battery-low"),
        (["--tilt-rad", "0.9"], "tilt-limit"),
        (["--range-m", "0.3"], "obstacle-stop"),
        (["--no-range"], "range-missing"),
    ],
)
def test_sim_main_fault_injection_stops_safely(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    args: list[str],
    reason: str,
) -> None:
    monkeypatch.setenv("PATROL_CODE_REVISION", "sim-rev")
    monkeypatch.delenv("PATROL_EVENT_LOG", raising=False)
    output = tmp_path / "fault.json"

    code = sim_patrol.main(["--steps", "50", "--output", str(output), *args])

    assert code == 1
    summary = json.loads(output.read_text(encoding="utf-8"))
    assert summary["final_state"] == "SAFE"
    assert summary["safe_reason"] == reason
    assert summary["returned_home"] is False
    assert summary["command_count"] == 0


def test_sim_main_missing_revision_returns_bootstrap_error(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("PATROL_CODE_REVISION", raising=False)

    def fail(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        del args, kwargs
        raise FileNotFoundError("git")

    monkeypatch.setattr(subprocess, "run", fail)

    assert sim_patrol.main([]) == 2
    assert "PATROL_CODE_REVISION" in capsys.readouterr().err
