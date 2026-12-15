from __future__ import annotations

import json
import math

import pytest
from ibvs_uav.replay import TelemetrySample, load_csv, main, run_replay


def test_replay_far_target_tracks_but_keeps_payload_safe() -> None:
    steps = run_replay(70.0, 25.0, [TelemetrySample(0.0, 0.0, 25.0, 0.0)])

    assert len(steps) == 1
    step = steps[0]
    assert step.visible is True
    assert step.projection is not None
    assert step.command.vx_mps == 14.0
    assert step.payload.value == "SAFE"
    assert step.terminal is False


def test_replay_centered_low_target_arms_payload() -> None:
    steps = run_replay(10.0, 0.0, [TelemetrySample(0.0, 0.0, 4.0, 0.0)])

    step = steps[0]
    assert step.visible is True
    assert step.payload.value == "ARMED"
    assert step.terminal is False


def test_replay_terminal_altitude_is_flagged() -> None:
    steps = run_replay(6.0, 0.0, [TelemetrySample(0.0, 0.0, 2.5, 0.0)])

    step = steps[0]
    assert step.terminal is True
    assert step.payload.value == "ARMED"


def test_replay_invalid_altitude_and_behind_target_are_safe() -> None:
    invalid = run_replay(10.0, 0.0, [TelemetrySample(0.0, 0.0, math.nan, 0.0)])[0]
    behind = run_replay(1.0, 0.0, [TelemetrySample(0.0, 0.0, 5.0, 0.0)])[0]

    assert invalid.visible is False
    assert invalid.payload.value == "SAFE"
    assert invalid.command.vx_mps == 1.0
    assert behind.visible is False
    assert behind.payload.value == "SAFE"


def test_replay_csv_loader(tmp_path) -> None:
    path = tmp_path / "telemetry.csv"
    path.write_text(
        "north_m,east_m,altitude_m,yaw_rad\n0,0,25,0\n10,5,20,0.1\n",
        encoding="utf-8",
    )

    samples = load_csv(path)

    assert len(samples) == 2
    assert samples[1].north_m == 10.0
    assert samples[1].yaw_rad == 0.1


def test_replay_csv_loader_skips_blank_rows_and_rejects_invalid_rows(tmp_path) -> None:
    blank = tmp_path / "blank.csv"
    blank.write_text(
        "north_m,east_m,altitude_m,yaw_rad\n0,0,25,0\n,,,\n",
        encoding="utf-8",
    )
    assert len(load_csv(blank)) == 1

    invalid = tmp_path / "invalid.csv"
    invalid.write_text(
        "north_m,east_m,altitude_m,yaw_rad\nnot-a-number,0,25,0\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="invalid telemetry row"):
        load_csv(invalid)


def test_replay_cli_prints_json_lines(tmp_path, capsys) -> None:
    path = tmp_path / "telemetry.csv"
    path.write_text("north_m,east_m,altitude_m,yaw_rad\n0,0,25,0\n", encoding="utf-8")

    assert main([str(path), "--target-north", "70", "--target-east", "25"]) == 0
    output = capsys.readouterr().out.strip()
    payload = json.loads(output)

    assert payload["index"] == 0
    assert payload["visible"] is True
    assert payload["payload"] == "SAFE"
