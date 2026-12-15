"""Summarize versioned JSONL runtime events into reproducible run metrics.

The helper is deliberately stdlib-only and offline so a SITL or replay event log can be
reduced to a small reviewable JSON document without importing hardware libraries. It does
not create evidence by itself: the event log's evidence level and provenance still determine
what a claim may say.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any, cast

SCHEMA_VERSION = "1.0"


class EventSummaryError(ValueError):
    """Raised when an event log is malformed or cannot be summarized reproducibly."""


def _text(event: Mapping[str, Any], name: str, index: int) -> str:
    value = event.get(name)
    if not isinstance(value, str) or not value.strip():
        raise EventSummaryError(f"event {index}: {name} must be a non-empty string")
    return value.strip()


def _finite_number(value: object, path: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise EventSummaryError(f"{path} must be a number")
    number = float(value)
    if not math.isfinite(number):
        raise EventSummaryError(f"{path} must be finite")
    return number


def summarize_events(events: Iterable[Mapping[str, Any]]) -> dict[str, object]:
    """Return stable metrics from one run's event stream.

    All events must share the same run ID and schema version. A mixed or empty stream is
    rejected so a summary cannot silently combine unrelated runs.
    """

    total = 0
    event_counts: dict[str, int] = {}
    payload_states: dict[str, int] = {}
    safe_reasons: dict[str, int] = {}
    altitudes: list[float] = []
    distances: list[float] = []
    command_events = 0
    terminal_events = 0
    first_timestamp_s: float | None = None
    last_timestamp_s: float | None = None
    run_id: str | None = None
    metadata: dict[str, str] = {}

    for index, event in enumerate(events):
        if not isinstance(event, Mapping):
            raise EventSummaryError(f"event {index}: expected a JSON object")

        event_name = _text(event, "event", index)
        schema_version = _text(event, "schema_version", index)
        if schema_version != SCHEMA_VERSION:
            raise EventSummaryError(f"event {index}: unsupported schema_version {schema_version!r}")
        current_run_id = _text(event, "run_id", index)
        current_metadata = {
            "run_id": current_run_id,
            "scenario_id": _text(event, "scenario_id", index),
            "code_revision": _text(event, "code_revision", index),
            "config_hash": _text(event, "config_hash", index),
            "evidence_level": _text(event, "evidence_level", index),
        }
        if run_id is None:
            run_id = current_run_id
            metadata = current_metadata
        else:
            for name, expected in metadata.items():
                if current_metadata[name] != expected:
                    raise EventSummaryError(
                        f"event {index}: {name} {current_metadata[name]!r} does not match "
                        f"{expected!r}"
                    )

        timestamp_s = _finite_number(event.get("timestamp_s"), f"event {index}.timestamp_s")
        first_timestamp_s = timestamp_s if first_timestamp_s is None else first_timestamp_s
        if last_timestamp_s is not None and timestamp_s < last_timestamp_s:
            raise EventSummaryError(f"event {index}: timestamp moved backwards")
        last_timestamp_s = timestamp_s

        raw_data = event.get("data", {})
        if not isinstance(raw_data, Mapping):
            raise EventSummaryError(f"event {index}: data must be a JSON object")
        data = cast(Mapping[str, Any], raw_data)

        total += 1
        event_counts[event_name] = event_counts.get(event_name, 0) + 1

        if event_name == "mission.command":
            command_events += 1
            for key, bucket in (("altitude_m", altitudes), ("distance_m", distances)):
                if key in data and data[key] is not None:
                    bucket.append(_finite_number(data[key], f"event {index}.data.{key}"))
        elif event_name == "mission.step":
            payload = data.get("payload")
            if isinstance(payload, str) and payload:
                payload_states[payload] = payload_states.get(payload, 0) + 1
        elif event_name == "mission.terminal":
            terminal_events += 1
        elif event_name in {"mission.safe", "mission.end"}:
            reason = data.get("reason")
            if isinstance(reason, str) and reason:
                safe_reasons[reason] = safe_reasons.get(reason, 0) + 1

    if total == 0:
        raise EventSummaryError("event log is empty")

    return {
        "schema_version": SCHEMA_VERSION,
        "events": total,
        "metadata": metadata,
        "first_timestamp_s": first_timestamp_s,
        "last_timestamp_s": last_timestamp_s,
        "event_counts": dict(sorted(event_counts.items())),
        "command_events": command_events,
        "terminal_events": terminal_events,
        "payload_states": dict(sorted(payload_states.items())),
        "safe_reasons": dict(sorted(safe_reasons.items())),
        "min_altitude_m": min(altitudes) if altitudes else None,
        "max_altitude_m": max(altitudes) if altitudes else None,
        "min_distance_m": min(distances) if distances else None,
        "max_distance_m": max(distances) if distances else None,
    }


def load_events(path: str | Path) -> Iterable[Mapping[str, Any]]:
    """Yield JSON events from ``path``, rejecting malformed non-empty lines."""

    source = Path(path)
    with source.open(encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                decoded = json.loads(line)
            except json.JSONDecodeError as exc:
                raise EventSummaryError(f"{source}:{line_number}: invalid JSON") from exc
            if not isinstance(decoded, Mapping):
                raise EventSummaryError(f"{source}:{line_number}: expected a JSON object")
            yield cast(Mapping[str, Any], decoded)


def summarize_file(path: str | Path) -> dict[str, object]:
    """Load and summarize one JSONL event file."""

    return summarize_events(load_events(path))


def main(argv: Sequence[str] | None = None) -> int:
    """CLI: write a JSON summary for one JSONL run log."""

    parser = argparse.ArgumentParser(description="Summarize an ibvs_uav JSONL runtime event log.")
    parser.add_argument("events", help="path to the JSONL event log")
    parser.add_argument("--output", help="optional path for the JSON summary")
    args = parser.parse_args(argv)

    try:
        summary = summarize_file(args.events)
    except (OSError, EventSummaryError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    text = json.dumps(summary, indent=2, sort_keys=True) + "\n"
    if args.output:
        output = Path(args.output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
