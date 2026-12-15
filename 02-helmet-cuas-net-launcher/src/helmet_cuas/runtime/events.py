"""Versioned JSONL events for reproducible runtime evidence."""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from enum import Enum

from .clock import Clock
from .config import RuntimeConfig

SCHEMA_VERSION = "1.0"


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
        return json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":"), default=str)


class EventLog:
    """Append-only event collector with an optional JSONL sink."""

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
        record = Event(
            sequence=self._sequence,
            timestamp_s=self._clock.monotonic(),
            run_id=self._config.run_id,
            scenario_id=self._config.scenario_id,
            evidence_level=self._config.evidence_level.value,
            config_hash=self._config_hash,
            code_revision=self._config.code_revision,
            component=component,
            event=event,
            level=level,
            data=dict(data or {}),
        )
        self._sequence += 1
        self._events.append(record)
        if self._sink is not None:
            self._sink(record.to_json())
        return record
