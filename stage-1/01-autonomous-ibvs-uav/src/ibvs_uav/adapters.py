"""Small, injectable seams between the pure mission logic and hardware I/O.

Adapters are deliberately thin. The production entry points can wrap MAVLink, a camera, or
a servo; tests and replay use the in-memory fakes below. No adapter is imported by ``core``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from .replay import TelemetrySample


class TelemetrySource(Protocol):
    """Supply one vehicle state sample at a time."""

    def poll(self) -> TelemetrySample | None:
        """Return the next sample, or ``None`` when the source is exhausted."""


class PayloadActuator(Protocol):
    """Receive the software payload state derived from the safety policy."""

    def set_armed(self, armed: bool) -> None:
        """Command the physical safe/armed endpoint."""


@dataclass
class ScriptedTelemetrySource:
    """Deterministic telemetry source for scenario tests."""

    samples: list[TelemetrySample]
    _index: int = field(default=0, init=False)

    def poll(self) -> TelemetrySample | None:
        if self._index >= len(self.samples):
            return None
        sample = self.samples[self._index]
        self._index += 1
        return sample

    @property
    def consumed(self) -> int:
        return self._index


@dataclass
class RecordingPayloadActuator:
    """Record every payload command and expose the latest state."""

    commands: list[bool] = field(default_factory=list)

    def set_armed(self, armed: bool) -> None:
        self.commands.append(armed)

    @property
    def armed(self) -> bool:
        return bool(self.commands and self.commands[-1])
