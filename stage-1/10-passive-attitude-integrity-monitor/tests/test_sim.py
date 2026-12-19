from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
import sim_attitude_integrity


def test_sim_main_writes_summary_and_event_log(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    summary_path = tmp_path / "nested" / "summary.json"
    event_path = tmp_path / "events.jsonl"
    monkeypatch.setenv("ATTITUDE_CODE_REVISION", "sim-rev")
    monkeypatch.setenv("ATTITUDE_EVENT_LOG", str(event_path))

    code = sim_attitude_integrity.main(
        ["--steps", "100", "--dt", "0.25", "--output", str(summary_path)]
    )

    assert code == 0
    assert str(summary_path) in capsys.readouterr().out
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    assert summary["kind"] == "attitude-integrity-sim-summary"
    assert summary["schema_version"] == "1.0"
    assert summary["scenario_id"] == "attitude-integrity-demo"
    assert summary["code_revision"] == "sim-rev"
    assert summary["evidence_level"] == "sim"
    assert len(summary["config_hash"]) == 64
    assert summary["steps"] == 100
    assert summary["max_steps"] == 100
    assert summary["dt_s"] == 0.25
    assert summary["seed"] == 17
    assert summary["final_state"] == "COMPLETE"
    assert summary["degraded_reason"] is None
    assert summary["accepted_measurements"] == 387
    assert summary["rejected_measurements"] == 13
    assert summary["fault_events"] == 1
    assert summary["recovery_events"] == 1
    assert summary["mode_events"] == 3
    assert summary["highest_mode"] == "DEGRADED"
    assert summary["final_mode"] == "MONITORING"
    assert summary["final_reason"] == "monitoring"
    assert summary["final_initialized"] is True
    assert summary["final_roll_rad"] is not None
    assert summary["final_pitch_rad"] is not None
    assert summary["final_yaw_rad"] is not None
    assert summary["final_true_roll_rad"] == pytest.approx(0.8225)
    assert summary["final_true_pitch_rad"] == pytest.approx(0.455)
    assert summary["final_true_yaw_rad"] == pytest.approx(1.685)
    assert summary["final_attitude_error_rad"] is not None
    assert summary["final_attitude_error_rad"] < 0.03
    assert summary["final_attitude_std_rad"] > 0.0
    assert summary["final_residual_rms_rad"] > 0.0
    assert summary["final_inlier_count"] == 4
    assert summary["final_total_count"] == 4
    assert summary["final_active_channels"] == ["IMU0", "IMU1", "IMU2", "IMU3"]
    assert summary["final_faulted_channels"] == []
    assert summary["final_channel_ages_s"] == {
        "IMU0": 0.0,
        "IMU1": 0.0,
        "IMU2": 0.0,
        "IMU3": 0.0,
    }
    assert summary["event_log"] == str(event_path)
    note = summary["note"].lower()
    assert "simulated attitude and inertial-channel integrity" in note
    assert "read-only" in note
    assert "not imu" in note

    lines = event_path.read_text(encoding="utf-8").splitlines()
    events = [json.loads(line) for line in lines]
    assert events[0]["event"] == "entrypoint.start"
    assert events[0]["data"]["steps"] == 100
    assert events[0]["data"]["fault_start"] == 25
    assert events[0]["data"]["fault_channel"] == "IMU2"
    assert events[-1]["event"] == "entrypoint.end"
    assert events[-1]["data"]["final_mode"] == "MONITORING"
    assert events[-1]["data"]["final_state"] == "COMPLETE"
    assert events[-1]["data"]["fault_events"] == 1
    assert any(event["event"] == "attitude.end" for event in events)
    assert all(event["code_revision"] == "sim-rev" for event in events)


def test_sim_main_prints_summary_without_output_path(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("ATTITUDE_CODE_REVISION", "sim-rev")
    monkeypatch.delenv("ATTITUDE_EVENT_LOG", raising=False)

    code = sim_attitude_integrity.main(["--steps", "60"])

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
    monkeypatch.setenv("ATTITUDE_CODE_REVISION", "sim-rev")
    monkeypatch.delenv("ATTITUDE_EVENT_LOG", raising=False)
    output = tmp_path / "fault.json"

    code = sim_attitude_integrity.main(["--steps", "10", "--output", str(output), *args])

    assert code == 1
    summary = json.loads(output.read_text(encoding="utf-8"))
    assert summary["final_state"] == "INITIALIZING"
    assert summary["final_mode"] == "INITIALIZING"
    assert summary["final_reason"] == "awaiting-observations"
    assert summary["accepted_measurements"] == 0
    assert summary["rejected_measurements"] == 40
    assert summary["fault_events"] == 0
    assert summary["final_roll_rad"] is None
    assert summary["final_pitch_rad"] is None
    assert summary["final_yaw_rad"] is None
    assert summary["final_true_roll_rad"] is None
    assert summary["final_true_pitch_rad"] is None
    assert summary["final_true_yaw_rad"] is None
    assert summary["final_attitude_error_rad"] is None
    assert summary["final_active_channels"] == []
    assert summary["final_faulted_channels"] == []
    assert summary["timestamp_offset_s"] == expected_offset


def test_sim_main_attitude_jump_latches_untrusted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ATTITUDE_CODE_REVISION", "sim-rev")
    monkeypatch.delenv("ATTITUDE_EVENT_LOG", raising=False)
    output = tmp_path / "jump.json"

    code = sim_attitude_integrity.main(
        [
            "--steps",
            "5",
            "--attitude-jump-gate-rad",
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
    assert summary["final_reason"] == "attitude-jump"
    assert summary["highest_mode"] == "UNTRUSTED"
    assert summary["accepted_measurements"] == 4
    assert summary["rejected_measurements"] == 4
    assert summary["final_roll_rad"] is None
    assert summary["final_pitch_rad"] is None
    assert summary["final_yaw_rad"] is None
    assert summary["final_true_roll_rad"] is None
    assert summary["final_true_pitch_rad"] is None
    assert summary["final_true_yaw_rad"] is None
    assert summary["final_attitude_error_rad"] is None
    assert summary["final_channel_ages_s"] == {
        "IMU0": 0.25,
        "IMU1": 0.25,
        "IMU2": 0.25,
        "IMU3": 0.25,
    }


def test_sim_main_initial_uncertainty_latches_untrusted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ATTITUDE_CODE_REVISION", "sim-rev")
    monkeypatch.delenv("ATTITUDE_EVENT_LOG", raising=False)
    output = tmp_path / "uncertain.json"
    code = sim_attitude_integrity.main(
        [
            "--steps",
            "5",
            "--alert-attitude-std-rad",
            "0.001",
            "--max-attitude-std-rad",
            "0.002",
            "--output",
            str(output),
        ]
    )
    assert code == 1
    summary = json.loads(output.read_text(encoding="utf-8"))
    assert summary["steps"] == 1
    assert summary["final_state"] == "UNTRUSTED"
    assert summary["final_reason"] == "attitude-uncertainty-exceeded"
    assert summary["accepted_measurements"] == 0
    assert summary["rejected_measurements"] == 4


def test_sim_main_outage_scenario_and_channel_ages(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ATTITUDE_CODE_REVISION", "sim-rev")
    monkeypatch.delenv("ATTITUDE_EVENT_LOG", raising=False)
    output = tmp_path / "outage.json"
    code = sim_attitude_integrity.main(
        [
            "--steps",
            "10",
            "--fault-duration",
            "0",
            "--outage-channel",
            "IMU1",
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
    assert summary["accepted_measurements"] == 30
    assert summary["rejected_measurements"] == 0
    assert summary["outage_channel_id"] == "IMU1"
    assert summary["outage_steps"] == list(range(10))
    assert summary["final_channel_ages_s"]["IMU1"] is None
    assert summary["final_channel_ages_s"]["IMU0"] == 0.0
    assert summary["final_channel_ages_s"]["IMU2"] == 0.0
    assert summary["final_channel_ages_s"]["IMU3"] == 0.0


def test_sim_main_persistent_channel_fault_ends_degraded(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ATTITUDE_CODE_REVISION", "sim-rev")
    monkeypatch.delenv("ATTITUDE_EVENT_LOG", raising=False)
    output = tmp_path / "degraded.json"
    code = sim_attitude_integrity.main(
        ["--steps", "30", "--fault-duration", "50", "--output", str(output)]
    )
    assert code == 1
    summary = json.loads(output.read_text(encoding="utf-8"))
    assert summary["final_state"] == "DEGRADED"
    assert summary["final_mode"] == "DEGRADED"
    assert summary["final_reason"] == "channel-excluded"
    assert summary["fault_events"] == 1
    assert summary["recovery_events"] == 0
    assert summary["accepted_measurements"] == 115
    assert summary["rejected_measurements"] == 5
    assert summary["final_faulted_channels"] == ["IMU2"]
    assert summary["final_channel_ages_s"]["IMU2"] is not None


def test_sim_main_custom_recovered_configuration(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ATTITUDE_CODE_REVISION", "sim-rev")
    monkeypatch.delenv("ATTITUDE_EVENT_LOG", raising=False)
    output = tmp_path / "custom.json"
    code = sim_attitude_integrity.main(
        [
            "--steps",
            "20",
            "--dt",
            "0.2",
            "--seed",
            "5",
            "--initial-roll-rad",
            "0.1",
            "--initial-pitch-rad",
            "-0.02",
            "--initial-yaw-rad",
            "0.05",
            "--roll-rate-rad-s",
            "0",
            "--pitch-rate-rad-s",
            "0",
            "--yaw-rate-rad-s",
            "0.25",
            "--noise-sigma-rad",
            "0",
            "--uncertainty-rad",
            "0.04",
            "--fault-channel",
            "IMU3",
            "--fault-start",
            "3",
            "--fault-duration",
            "4",
            "--fault-bias-rad",
            "0.45",
            "--alert-attitude-std-rad",
            "0.5",
            "--max-attitude-std-rad",
            "1.5",
            "--attitude-jump-gate-rad",
            "2",
            "--output",
            str(output),
        ]
    )
    assert code == 0
    summary = json.loads(output.read_text(encoding="utf-8"))
    assert summary["steps"] == 20
    assert summary["dt_s"] == 0.2
    assert summary["seed"] == 5
    assert summary["initial_roll_rad"] == 0.1
    assert summary["initial_pitch_rad"] == -0.02
    assert summary["initial_yaw_rad"] == 0.05
    assert summary["roll_rate_rad_s"] == 0.0
    assert summary["pitch_rate_rad_s"] == 0.0
    assert summary["yaw_rate_rad_s"] == 0.25
    assert summary["noise_sigma_rad"] == 0.0
    assert summary["observation_uncertainty_rad"] == 0.04
    assert summary["fault_channel"] == "IMU3"
    assert summary["fault_start"] == 3
    assert summary["fault_duration"] == 4
    assert summary["fault_bias_rad"] == 0.45
    assert summary["alert_attitude_std_rad"] == 0.5
    assert summary["max_attitude_std_rad"] == 1.5
    assert summary["attitude_jump_gate_rad"] == 2.0
    assert summary["final_state"] == "COMPLETE"
    assert summary["fault_events"] == 1
    assert summary["recovery_events"] == 1
    assert summary["accepted_measurements"] == 75
    assert summary["rejected_measurements"] == 5
    assert summary["final_attitude_error_rad"] == pytest.approx(0.0, abs=1.0e-6)
    assert summary["final_true_roll_rad"] == pytest.approx(0.1)
    assert summary["final_true_pitch_rad"] == pytest.approx(-0.02)
    assert summary["final_true_yaw_rad"] == pytest.approx(1.0)
    assert summary["final_attitude_std_rad"] == pytest.approx(0.02, abs=0.001)


def test_sim_main_missing_revision_returns_bootstrap_error(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("ATTITUDE_CODE_REVISION", raising=False)

    def fail(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        del args, kwargs
        raise FileNotFoundError("git")

    monkeypatch.setattr(subprocess, "run", fail)

    assert sim_attitude_integrity.main([]) == 2
    assert "ATTITUDE_CODE_REVISION" in capsys.readouterr().err


@pytest.mark.parametrize(
    "args",
    [
        ["--steps", "0"],
        ["--dt", "0"],
        ["--dt", "nan"],
        ["--dt", "inf"],
        ["--initial-roll-rad", "nan"],
        ["--initial-pitch-rad", "inf"],
        ["--initial-pitch-rad", "2.0"],
        ["--initial-yaw-rad", "nan"],
        ["--roll-rate-rad-s", "inf"],
        ["--pitch-rate-rad-s", "nan"],
        ["--yaw-rate-rad-s", "inf"],
        ["--noise-sigma-rad", "-0.1"],
        ["--noise-sigma-rad", "nan"],
        ["--uncertainty-rad", "0"],
        ["--uncertainty-rad", "inf"],
        ["--fault-bias-rad", "nan"],
        ["--fault-bias-rad", "inf"],
        ["--alert-attitude-std-rad", "nan"],
        ["--max-attitude-std-rad", "nan"],
        ["--attitude-jump-gate-rad", "nan"],
        [
            "--alert-attitude-std-rad",
            "20",
            "--max-attitude-std-rad",
            "15",
        ],
        ["--attitude-jump-gate-rad", "0"],
        ["--fault-start", "-1"],
        ["--fault-duration", "-1"],
        ["--outage-channel", "IMU1"],
        ["--outage-channel", "IMU1", "--outage-start", "1", "--outage-duration", "0"],
        ["--outage-start", "1", "--outage-duration", "2"],
        [
            "--outage-channel",
            "IMU1",
            "--outage-start",
            "-1",
            "--outage-duration",
            "2",
        ],
        ["--outage-channel", "IMU1", "--outage-start", "1"],
        [
            "--outage-channel",
            "NOPE",
            "--outage-start",
            "1",
            "--outage-duration",
            "2",
        ],
        ["--fault-channel", "NOPE"],
    ],
)
def test_sim_main_rejects_invalid_configuration(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], args: list[str]
) -> None:
    monkeypatch.setenv("ATTITUDE_CODE_REVISION", "sim-rev")
    monkeypatch.delenv("ATTITUDE_EVENT_LOG", raising=False)

    assert sim_attitude_integrity.main(args) == 2
    assert "error:" in capsys.readouterr().err
