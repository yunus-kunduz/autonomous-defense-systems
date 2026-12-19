from __future__ import annotations

import json

import pytest
from helmet_cuas.replay import ReplaySample, load_csv, main, run_replay


def test_replay_fast_approaching_target_triggers_once() -> None:
    samples = [
        ReplaySample(0.0, 400.0, 3.8),
        ReplaySample(0.1, 500.0, 3.2),
        ReplaySample(0.2, 560.0, 2.6),
        ReplaySample(0.3, 600.0, 2.0),
    ]

    steps = run_replay(samples)

    assert [step.decision.fire for step in steps] == [False, False, False, True]
    assert steps[-1].decision.reason == "all-gates-passed"
    assert steps[-1].fired_after is True


def test_replay_slow_growth_never_triggers() -> None:
    samples = [
        ReplaySample(0.0, 400.0, 3.8),
        ReplaySample(0.1, 410.0, 3.7),
        ReplaySample(0.2, 420.0, 3.6),
        ReplaySample(0.3, 430.0, 3.5),
    ]

    steps = run_replay(samples)

    assert all(step.decision.fire is False for step in steps)
    assert all(step.decision.reason == "no-looming" for step in steps)


def test_replay_stale_distance_blocks_trigger() -> None:
    samples = [
        ReplaySample(0.0, 400.0, 3.8),
        ReplaySample(0.1, 500.0, 3.2),
        ReplaySample(0.2, 560.0, 2.6),
        ReplaySample(0.6, 600.0, None),
    ]

    steps = run_replay(samples)

    assert steps[-1].looming is True
    assert steps[-1].distance.fresh is False
    assert steps[-1].decision.fire is False
    assert steps[-1].decision.reason == "stale-distance"


def test_replay_missing_target_clears_distance() -> None:
    samples = [
        ReplaySample(0.0, 400.0, 3.8),
        ReplaySample(0.1, None, 3.2),
    ]

    steps = run_replay(samples)

    assert steps[-1].distance.distance_m is None
    assert steps[-1].decision.reason == "no-looming"


def test_replay_csv_loader(tmp_path) -> None:
    path = tmp_path / "replay.csv"
    path.write_text(
        "timestamp_s,area_px,distance_m\n0.0,400,3.8\n0.1,500,\n",
        encoding="utf-8",
    )

    samples = load_csv(path)

    assert len(samples) == 2
    assert samples[0].area_px == 400.0
    assert samples[1].distance_m is None


def test_replay_csv_loader_skips_blank_rows_and_rejects_invalid_rows(tmp_path) -> None:
    blank = tmp_path / "blank.csv"
    blank.write_text(
        "timestamp_s,area_px,distance_m\n0.0,400,3.8\n,,\n",
        encoding="utf-8",
    )
    assert len(load_csv(blank)) == 1

    invalid = tmp_path / "invalid.csv"
    invalid.write_text(
        "timestamp_s,area_px,distance_m\nnot-a-number,400,3.8\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="invalid replay row"):
        load_csv(invalid)


def test_replay_cli_prints_json_lines(tmp_path, capsys) -> None:
    path = tmp_path / "replay.csv"
    path.write_text(
        "timestamp_s,area_px,distance_m\n0.0,400,3.8\n0.1,500,3.2\n0.2,560,2.6\n0.3,600,2.0\n",
        encoding="utf-8",
    )

    assert main([str(path)]) == 0
    lines = capsys.readouterr().out.strip().splitlines()
    last = json.loads(lines[-1])

    assert len(lines) == 4
    assert last["fire"] is True
    assert last["reason"] == "all-gates-passed"
