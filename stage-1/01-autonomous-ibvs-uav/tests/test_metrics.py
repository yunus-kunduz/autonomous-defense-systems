from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from ibvs_uav.metrics import (
    EventSummaryError,
    load_events,
    main,
    summarize_events,
    summarize_file,
)


def _event(
    name: str,
    *,
    timestamp_s: float = 0.0,
    data: dict[str, Any] | None = None,
    run_id: str = "run-1",
    schema_version: str = "1.0",
) -> dict[str, Any]:
    return {
        "schema_version": schema_version,
        "sequence": 0,
        "timestamp_s": timestamp_s,
        "run_id": run_id,
        "scenario_id": "sitl-summary",
        "code_revision": "abc1234",
        "config_hash": "f" * 64,
        "evidence_level": "sitl",
        "component": "test",
        "event": name,
        "level": "info",
        "data": data or {},
    }


def test_summarize_events_extracts_reviewable_metrics() -> None:
    events = [
        _event("mission.step", timestamp_s=1.0, data={"payload": "SAFE"}),
        _event(
            "mission.command",
            timestamp_s=2.0,
            data={"altitude_m": 25.0, "distance_m": 70.0},
        ),
        _event(
            "mission.command",
            timestamp_s=3.0,
            data={"altitude_m": 4.0, "distance_m": 6.0},
        ),
        _event("mission.terminal", timestamp_s=3.5, data={"altitude_m": 4.0}),
        _event("mission.end", timestamp_s=4.0, data={"reason": "telemetry-exhausted"}),
    ]

    summary = summarize_events(events)

    assert summary["events"] == 5
    assert summary["metadata"] == {
        "run_id": "run-1",
        "scenario_id": "sitl-summary",
        "code_revision": "abc1234",
        "config_hash": "f" * 64,
        "evidence_level": "sitl",
    }
    assert summary["event_counts"] == {
        "mission.command": 2,
        "mission.end": 1,
        "mission.step": 1,
        "mission.terminal": 1,
    }
    assert summary["command_events"] == 2
    assert summary["terminal_events"] == 1
    assert summary["payload_states"] == {"SAFE": 1}
    assert summary["safe_reasons"] == {"telemetry-exhausted": 1}
    assert summary["first_timestamp_s"] == 1.0
    assert summary["last_timestamp_s"] == 4.0
    assert summary["min_altitude_m"] == 4.0
    assert summary["max_altitude_m"] == 25.0
    assert summary["min_distance_m"] == 6.0
    assert summary["max_distance_m"] == 70.0


def test_summarize_events_handles_logs_without_command_metrics() -> None:
    summary = summarize_events(
        [
            _event("entrypoint.start"),
            _event("mission.step", data={"payload": ""}),
            _event("mission.end"),
            _event("mission.command", data={"altitude_m": 1.0}),
            _event("mission.command", data={"distance_m": 2.0}),
        ]
    )

    assert summary["min_altitude_m"] == 1.0
    assert summary["max_altitude_m"] == 1.0
    assert summary["min_distance_m"] == 2.0
    assert summary["max_distance_m"] == 2.0
    assert summary["payload_states"] == {}
    assert summary["safe_reasons"] == {}


def test_summarize_events_rejects_empty_or_mixed_streams() -> None:
    with pytest.raises(EventSummaryError, match="empty"):
        summarize_events([])
    with pytest.raises(EventSummaryError, match="run_id"):
        summarize_events([_event("one"), _event("two", run_id="run-2")])

    mixed_scenario = _event("two")
    mixed_scenario["scenario_id"] = "other-scenario"
    with pytest.raises(EventSummaryError, match="scenario_id"):
        summarize_events([_event("one"), mixed_scenario])


def test_summarize_events_rejects_invalid_schema_and_metadata() -> None:
    with pytest.raises(EventSummaryError, match="schema_version"):
        summarize_events([_event("one", schema_version="2.0")])
    with pytest.raises(EventSummaryError, match="event"):
        summarize_events([{"run_id": "run-1"}])
    with pytest.raises(EventSummaryError, match="expected a JSON object"):
        summarize_events([object()])  # type: ignore[list-item]
    with pytest.raises(EventSummaryError, match="data must be a JSON object"):
        summarize_events([{**_event("one"), "data": []}])


def test_summarize_events_rejects_bad_measurements_and_timestamps() -> None:
    with pytest.raises(EventSummaryError, match="timestamp_s must be finite"):
        summarize_events([_event("one", timestamp_s=float("nan"))])
    with pytest.raises(EventSummaryError, match="timestamp moved backwards"):
        summarize_events([_event("one", timestamp_s=2.0), _event("two", timestamp_s=1.0)])
    with pytest.raises(EventSummaryError, match="altitude_m must be finite"):
        summarize_events(
            [_event("mission.command", data={"altitude_m": float("inf"), "distance_m": 1.0})]
        )
    with pytest.raises(EventSummaryError, match="distance_m must be a number"):
        summarize_events([_event("mission.command", data={"altitude_m": 1.0, "distance_m": "x"})])


def test_load_events_skips_blank_lines_and_reports_bad_lines(tmp_path: Path) -> None:
    path = tmp_path / "events.jsonl"
    path.write_text(json.dumps(_event("one")) + "\n\n", encoding="utf-8")

    events = list(load_events(path))

    assert len(events) == 1
    assert events[0]["event"] == "one"

    invalid = tmp_path / "invalid.jsonl"
    invalid.write_text("{not-json}\n", encoding="utf-8")
    with pytest.raises(EventSummaryError, match=":1: invalid JSON"):
        list(load_events(invalid))

    non_object = tmp_path / "array.jsonl"
    non_object.write_text("[]\n", encoding="utf-8")
    with pytest.raises(EventSummaryError, match="expected a JSON object"):
        list(load_events(non_object))


def test_summarize_file_and_cli_write_json(tmp_path: Path, capsys) -> None:
    source = tmp_path / "events.jsonl"
    source.write_text(json.dumps(_event("mission.step", data={"payload": "SAFE"})) + "\n")
    output = tmp_path / "nested" / "summary.json"

    assert main([str(source), "--output", str(output)]) == 0
    assert json.loads(output.read_text(encoding="utf-8")) == summarize_file(source)

    assert main([str(source)]) == 0
    printed = json.loads(capsys.readouterr().out)
    assert printed["events"] == 1

    missing = tmp_path / "missing.jsonl"
    assert main([str(missing)]) == 2
    assert "error:" in capsys.readouterr().err
