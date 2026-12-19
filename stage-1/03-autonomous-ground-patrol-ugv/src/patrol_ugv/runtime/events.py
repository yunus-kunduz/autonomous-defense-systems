"""Versioned JSONL events for reproducible runtime evidence."""

from __future__ import annotations

import json
import math
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from enum import Enum

from .clock import Clock
from .config import RuntimeConfig

SCHEMA_VERSION = "1.0"


def _validate_event_value(value: object, path: str) -> None:
    """Reject non-finite floats so emitted JSONL is valid strict JSON."""

    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError(f"{path} must be finite")
    if isinstance(value, Mapping):
        for key, item in value.items():
            if not isinstance(key, str) or not key:
                raise ValueError(f"{path} keys must be non-empty strings")
            _validate_event_value(item, f"{path}.{key}")
    elif isinstance(value, (list, tuple)):
        for index, item in enumerate(value):
            _validate_event_value(item, f"{path}[{index}]")


class EventLevel(str, Enum):
    """Coarse event severity for filtering and review."""

    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


@dataclass(frozen=True)
class Event:
    """One immutable runtime event."""

    sequence: int
    timestamp_s: float
    run_id: str
    scenario_id: str
    evidence_level: str
    config_hash: str
    code_revision: str
    component: str
    event: str
    level: EventLevel = EventLevel.INFO
    data: Mapping[str, object] = field(default_factory=dict)

    def to_dict(self) -> dict[str, object]:
        return {
            "schema_version": SCHEMA_VERSION,
            "sequence": self.sequence,
            "timestamp_s": self.timestamp_s,
            "run_id": self.run_id,
            "scenario_id": self.scenario_id,
            "evidence_level": self.evidence_level,
            "config_hash": self.config_hash,
            "code_revision": self.code_revision,
            "component": self.component,
            "event": self.event,
            "level": self.level.value,
            "data": dict(self.data),
        }

    def to_json(self) -> str:
        return json.dumps(
            self.to_dict(),
            sort_keys=True,
            separators=(",", ":"),
            default=str,
            allow_nan=False,
        )


class EventLog:
    """Append-only event collector with an optional JSONL sink.

    The collector is intended for a single control loop. It is not thread-safe, and it
    keeps the events it successfully emits in memory for inspection and tests.
    """

    def __init__(
        self,
        config: RuntimeConfig,
        clock: Clock,
        sink: Callable[[str], None] | None = None,
    ) -> None:
        self._config = config
        self._clock = clock
        self._sink = sink
        self._config_hash = config.fingerprint()
        self._sequence = 0
        self._events: list[Event] = []

    @property
    def events(self) -> tuple[Event, ...]:
        return tuple(self._events)

    def emit(
        self,
        event: str,
        *,
        component: str,
        level: EventLevel = EventLevel.INFO,
        data: Mapping[str, object] | None = None,
    ) -> Event:
        """Record one event and optionally write it as a JSONL line."""

        if not event.strip():
            raise ValueError("event must not be empty")
        if not component.strip():
            raise ValueError("component must not be empty")
        timestamp_s = self._clock.monotonic()
        if not math.isfinite(timestamp_s):
            raise ValueError("event timestamp_s must be finite")
        event_data = dict(data or {})
        _validate_event_value(event_data, "data")
        record = Event(
            sequence=self._sequence,
            timestamp_s=timestamp_s,
            run_id=self._config.run_id,
            scenario_id=self._config.scenario_id,
            evidence_level=self._config.evidence_level.value,
            config_hash=self._config_hash,
            code_revision=self._config.code_revision,
            component=component,
            event=event,
            level=level,
            data=event_data,
        )
        if self._sink is not None:
            # Do not claim an event in memory when the durable sink rejected it.
            self._sink(record.to_json())
        self._sequence += 1
        self._events.append(record)
        return record
