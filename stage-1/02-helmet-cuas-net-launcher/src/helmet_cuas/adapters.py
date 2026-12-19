"""Small, injectable seams between the pure trigger logic and sensor/actuator I/O.

Production entry points can wrap OpenCV, the VL53L1X ToF sensor, and the servo GPIO; tests
and replay use the in-memory fakes below. No adapter is imported by ``core``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol


@dataclass(frozen=True)
class FrameSample:
    """One perception frame: the timestamp and the largest candidate contour area."""

    timestamp_s: float
    area_px: float | None


class FrameSource(Protocol):
    """Supply one perception frame at a time."""

    def poll(self) -> FrameSample | None:
        """Return the next frame, or ``None`` when the source is exhausted."""


class RangeSource(Protocol):
    """Supply the latest ToF range for a frame timestamp."""

    def poll(self, now_s: float) -> float | None:
        """Return a distance in metres, or ``None`` when no valid reading is available."""


class LauncherActuator(Protocol):
    """Receive the one-shot launch pulse request."""

    def pulse(self) -> bool:
        """Pulse the servo, returning true only when the command was accepted."""


@dataclass
class ScriptedFrameSource:
    """Deterministic frame source for scenario tests."""

    samples: list[FrameSample]
    _index: int = field(default=0, init=False)

    def poll(self) -> FrameSample | None:
        if self._index >= len(self.samples):
            return None
        sample = self.samples[self._index]
        self._index += 1
        return sample

    @property
    def consumed(self) -> int:
        return self._index


@dataclass
class ScriptedRangeSource:
    """Deterministic range source for scenario tests."""

    samples: list[float | None]
    _index: int = field(default=0, init=False)

    def poll(self, now_s: float) -> float | None:
        del now_s
        if self._index >= len(self.samples):
            return None
        sample = self.samples[self._index]
        self._index += 1
        return sample


@dataclass
class RecordingLauncher:
    """Record pulse requests and optionally simulate a rejected command."""

    accept: bool = True
    pulses: int = 0

    def pulse(self) -> bool:
        self.pulses += 1
        return self.accept
