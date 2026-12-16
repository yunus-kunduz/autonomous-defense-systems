from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
import sim_acoustic_bearing


def test_sim_main_writes_summary_and_event_log(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    summary_path = tmp_path / "nested" / "summary.json"
    event_path = tmp_path / "events.jsonl"
    monkeypatch.setenv("ACOUSTIC_CODE_REVISION", "sim-rev")
    monkeypatch.setenv("ACOUSTIC_EVENT_LOG", str(event_path))

    code = sim_acoustic_bearing.main(
        ["--steps", "100", "--dt", "0.25", "--output", str(summary_path)]
    )

    assert code == 0
    assert str(summary_path) in capsys.readouterr().out
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    assert summary["kind"] == "acoustic-bearing-sim-summary"
    assert summary["schema_version"] == "1.0"
    assert summary["scenario_id"] == "acoustic-bearing-demo"
    assert summary["code_revision"] == "sim-rev"
    assert summary["evidence_level"] == "sim"
    assert len(summary["config_hash"]) == 64
    assert summary["steps"] == 100
    assert summary["max_steps"] == 100
    assert summary["dt_s"] == 0.25
    assert summary["seed"] == 17
    assert summary["final_state"] == "COMPLETE"
    assert summary["degraded_reason"] is None
    assert summary["accepted_measurements"] == 287
    assert summary["rejected_measurements"] == 13
    assert summary["fault_events"] == 1
    assert summary["recovery_events"] == 1
    assert summary["highest_mode"] == "DEGRADED"
    assert summary["final_mode"] == "MONITORING"
    assert summary["final_reason"] == "monitoring"
    assert summary["final_initialized"] is True
    assert summary["final_bearing_deg"] is not None
    assert summary["final_true_bearing_deg"] is not None
    assert summary["final_bearing_error_deg"] is not None
    assert abs(summary["final_bearing_error_deg"]) < 5.0
    assert summary["final_bearing_std_deg"] > 0.0
    assert summary["final_residual_rms_s"] > 0.0
    assert summary["final_inlier_count"] == 3
    assert summary["final_active_channels"] == ["MIC1", "MIC2", "MIC3"]
    assert summary["final_faulted_channels"] == []
    assert summary["final_channel_ages_s"] == {"MIC1": 0.0, "MIC2": 0.0, "MIC3": 0.0}
    assert summary["event_log"] == str(event_path)
    assert "simulated planar-wavefront tdoa" in summary["note"].lower()
    assert "read-only" in summary["note"]

    lines = event_path.read_text(encoding="utf-8").splitlines()
    events = [json.loads(line) for line in lines]
    assert events[0]["event"] == "entrypoint.start"
    assert events[0]["data"]["steps"] == 100
    assert events[0]["data"]["fault_start"] == 25
    assert events[0]["data"]["fault_channel"] == "MIC2"
    assert events[-1]["event"] == "entrypoint.end"
    assert events[-1]["data"]["final_mode"] == "MONITORING"
    assert events[-1]["data"]["final_state"] == "COMPLETE"
    assert events[-1]["data"]["fault_events"] == 1
    assert any(event["event"] == "acoustic.end" for event in events)
    assert all(event["code_revision"] == "sim-rev" for event in events)


def test_sim_main_prints_summary_without_output_path(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("ACOUSTIC_CODE_REVISION", "sim-rev")
    monkeypatch.delenv("ACOUSTIC_EVENT_LOG", raising=False)

    code = sim_acoustic_bearing.main(["--steps", "60"])

    assert code == 0
    summary = json.loads(capsys.readouterr().out)
    assert summary["event_log"] is None
    assert summary["final_state"] == "COMPLETE"
    assert summary["final_mode"] == "MONITORING"
    assert summary["steps"] == 60
    assert summary["recovery_events"] == 1


@pytest.mark.parametrize(
    ("args", "expected_offset"),
    [
        (["--stale-measurements"], -10.0),
        (["--future-measurements"], 5.0),
    ],
)
def test_sim_main_timestamp_faults_leave_monitor_initializing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    args: list[str],
    expected_offset: float,
) -> None:
    monkeypatch.setenv("ACOUSTIC_CODE_REVISION", "sim-rev")
    monkeypatch.delenv("ACOUSTIC_EVENT_LOG", raising=False)
    output = tmp_path / "fault.json"

    code = sim_acoustic_bearing.main(["--steps", "10", "--output", str(output), *args])

    assert code == 1
    summary = json.loads(output.read_text(encoding="utf-8"))
    assert summary["final_state"] == "INITIALIZING"
    assert summary["final_mode"] == "INITIALIZING"
    assert summary["final_reason"] == "awaiting-observations"
    assert summary["accepted_measurements"] == 0
    assert summary["rejected_measurements"] == 30
    assert summary["fault_events"] == 0
    assert summary["final_bearing_deg"] is None
    assert summary["final_true_bearing_deg"] is None
    assert summary["final_bearing_error_deg"] is None
    assert summary["final_active_channels"] == []
    assert summary["final_faulted_channels"] == []
    assert summary["timestamp_offset_s"] == expected_offset


def test_sim_main_bearing_jump_latches_untrusted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ACOUSTIC_CODE_REVISION", "sim-rev")
    monkeypatch.delenv("ACOUSTIC_EVENT_LOG", raising=False)
    output = tmp_path / "jump.json"

    code = sim_acoustic_bearing.main(
        [
            "--steps",
            "5",
            "--bearing-jump-gate-deg",
            "0.0001",
            "--fault-duration",
            "0",
            "--output",
            str(output),
        ]
    )
    assert code == 1
    summary = json.loads(output.read_text(encoding="utf-8"))
    assert summary["steps"] == 2
    assert summary["final_state"] == "UNTRUSTED"
    assert summary["final_reason"] == "bearing-jump"
    assert summary["highest_mode"] == "UNTRUSTED"
    assert summary["accepted_measurements"] == 3
    assert summary["rejected_measurements"] == 3
    assert summary["final_bearing_deg"] is None
    assert summary["final_true_bearing_deg"] is None
    assert summary["final_bearing_error_deg"] is None
    assert summary["final_channel_ages_s"] == {"MIC1": 0.25, "MIC2": 0.25, "MIC3": 0.25}


def test_sim_main_initial_uncertainty_latches_untrusted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ACOUSTIC_CODE_REVISION", "sim-rev")
    monkeypatch.delenv("ACOUSTIC_EVENT_LOG", raising=False)
    output = tmp_path / "uncertain.json"
    code = sim_acoustic_bearing.main(
        [
            "--steps",
            "5",
            "--alert-bearing-std-deg",
            "0.1",
            "--max-bearing-std-deg",
            "0.5",
            "--output",
            str(output),
        ]
    )
    assert code == 1
    summary = json.loads(output.read_text(encoding="utf-8"))
    assert summary["steps"] == 1
    assert summary["final_state"] == "UNTRUSTED"
    assert summary["final_reason"] == "bearing-uncertainty-exceeded"
    assert summary["accepted_measurements"] == 0
    assert summary["rejected_measurements"] == 3


def test_sim_main_outage_scenario_and_channel_ages(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ACOUSTIC_CODE_REVISION", "sim-rev")
    monkeypatch.delenv("ACOUSTIC_EVENT_LOG", raising=False)
    output = tmp_path / "outage.json"
    code = sim_acoustic_bearing.main(
        [
            "--steps",
            "10",
            "--fault-duration",
            "0",
            "--outage-channel",
            "MIC1",
            "--outage-start",
            "0",
            "--outage-duration",
            "10",
            "--output",
            str(output),
        ]
    )
    assert code == 0
    summary = json.loads(output.read_text(encoding="utf-8"))
    assert summary["final_state"] == "COMPLETE"
    assert summary["final_mode"] == "MONITORING"
    assert summary["accepted_measurements"] == 20
    assert summary["rejected_measurements"] == 0
    assert summary["outage_channel_id"] == "MIC1"
    assert summary["outage_steps"] == list(range(10))
    assert summary["final_channel_ages_s"]["MIC1"] is None
    assert summary["final_channel_ages_s"]["MIC2"] == 0.0
    assert summary["final_channel_ages_s"]["MIC3"] == 0.0


def test_sim_main_persistent_channel_fault_ends_degraded(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ACOUSTIC_CODE_REVISION", "sim-rev")
    monkeypatch.delenv("ACOUSTIC_EVENT_LOG", raising=False)
    output = tmp_path / "degraded.json"
    code = sim_acoustic_bearing.main(
        ["--steps", "30", "--fault-duration", "50", "--output", str(output)]
    )
    assert code == 1
    summary = json.loads(output.read_text(encoding="utf-8"))
    assert summary["final_state"] == "DEGRADED"
    assert summary["final_mode"] == "DEGRADED"
    assert summary["final_reason"] == "channel-excluded"
    assert summary["fault_events"] == 1
    assert summary["recovery_events"] == 0
    assert summary["final_faulted_channels"] == ["MIC2"]
    assert summary["final_channel_ages_s"]["MIC2"] is not None


def test_sim_main_custom_recovered_configuration(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ACOUSTIC_CODE_REVISION", "sim-rev")
    monkeypatch.delenv("ACOUSTIC_EVENT_LOG", raising=False)
    output = tmp_path / "custom.json"
    code = sim_acoustic_bearing.main(
        [
            "--steps",
            "20",
            "--dt",
            "0.2",
            "--seed",
            "5",
            "--initial-bearing-deg",
            "120",
            "--bearing-rate-deg-per-s",
            "-2.5",
            "--noise-sigma-tdoa-s",
            "0",
            "--uncertainty-s",
            "0.00004",
            "--speed-of-sound-m-per-s",
            "340",
            "--fault-channel",
            "MIC3",
            "--fault-start",
            "3",
            "--fault-duration",
            "4",
            "--fault-bias-s",
            "0.005",
            "--alert-bearing-std-deg",
            "5",
            "--max-bearing-std-deg",
            "15",
            "--bearing-jump-gate-deg",
            "60",
            "--output",
            str(output),
        ]
    )
    assert code == 0
    summary = json.loads(output.read_text(encoding="utf-8"))
    assert summary["steps"] == 20
    assert summary["dt_s"] == 0.2
    assert summary["seed"] == 5
    assert summary["initial_bearing_deg"] == 120.0
    assert summary["bearing_rate_deg_per_s"] == -2.5
    assert summary["noise_sigma_tdoa_s"] == 0.0
    assert summary["observation_uncertainty_s"] == 0.00004
    assert summary["speed_of_sound_m_per_s"] == 340.0
    assert summary["fault_channel"] == "MIC3"
    assert summary["fault_start"] == 3
    assert summary["fault_duration"] == 4
    assert summary["fault_bias_s"] == 0.005
    assert summary["alert_bearing_std_deg"] == 5.0
    assert summary["max_bearing_std_deg"] == 15.0
    assert summary["bearing_jump_gate_deg"] == 60.0
    assert summary["final_state"] == "COMPLETE"
    assert summary["fault_events"] == 1
    assert summary["recovery_events"] == 1
    assert summary["accepted_measurements"] == 55
    assert summary["rejected_measurements"] == 5
    assert summary["final_bearing_error_deg"] == pytest.approx(0.0, abs=1.0e-6)
    assert summary["final_true_bearing_deg"] == pytest.approx(110.5)


def test_sim_main_missing_revision_returns_bootstrap_error(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("ACOUSTIC_CODE_REVISION", raising=False)

    def fail(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        del args, kwargs
        raise FileNotFoundError("git")

    monkeypatch.setattr(subprocess, "run", fail)

    assert sim_acoustic_bearing.main([]) == 2
    assert "ACOUSTIC_CODE_REVISION" in capsys.readouterr().err


@pytest.mark.parametrize(
    "args",
    [
        ["--steps", "0"],
        ["--dt", "0"],
        ["--dt", "nan"],
        ["--dt", "inf"],
        ["--initial-bearing-deg", "nan"],
        ["--bearing-rate-deg-per-s", "inf"],
        ["--noise-sigma-tdoa-s", "-0.1"],
        ["--noise-sigma-tdoa-s", "nan"],
        ["--uncertainty-s", "0"],
        ["--uncertainty-s", "inf"],
        ["--speed-of-sound-m-per-s", "0"],
        ["--speed-of-sound-m-per-s", "nan"],
        ["--fault-bias-s", "nan"],
        ["--alert-bearing-std-deg", "nan"],
        ["--max-bearing-std-deg", "nan"],
        ["--bearing-jump-gate-deg", "nan"],
        ["--alert-bearing-std-deg", "20", "--max-bearing-std-deg", "15"],
        ["--bearing-jump-gate-deg", "0"],
        ["--bearing-jump-gate-deg", "181"],
        ["--fault-start", "-1"],
        ["--fault-duration", "-1"],
        ["--outage-channel", "MIC1"],
        ["--outage-channel", "MIC1", "--outage-start", "1", "--outage-duration", "0"],
        ["--outage-start", "1", "--outage-duration", "2"],
        ["--outage-channel", "MIC1", "--outage-start", "-1", "--outage-duration", "2"],
        ["--outage-channel", "MIC1", "--outage-start", "1"],
        ["--outage-channel", "NOPE", "--outage-start", "1", "--outage-duration", "2"],
        ["--fault-channel", "NOPE"],
    ],
)
def test_sim_main_rejects_invalid_configuration(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], args: list[str]
) -> None:
    monkeypatch.setenv("ACOUSTIC_CODE_REVISION", "sim-rev")
    monkeypatch.delenv("ACOUSTIC_EVENT_LOG", raising=False)

    assert sim_acoustic_bearing.main(args) == 2
    assert "error:" in capsys.readouterr().err
