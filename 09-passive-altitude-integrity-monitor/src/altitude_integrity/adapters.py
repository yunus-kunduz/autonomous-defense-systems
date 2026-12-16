"""Read-only altitude observation protocols and deterministic simulation adapters."""

from __future__ import annotations

import math
import random
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Protocol

from .core.clock_math import require_finite
from .core.measurement import AltitudeObservation, validate_channel_ids


def default_channel_ids() -> tuple[str, ...]:
    """Return a deterministic four-channel barometric altitude channel set."""

    return ("BAR0", "BAR1", "BAR2", "BAR3")


class AltitudeObservationSource(Protocol):
    """Read-only altitude observation source consumed by the scenario."""

    def scan(self, now_s: float) -> Sequence[AltitudeObservation]:
        """Return local scalar altitude observations available at ``now_s``."""


class ScriptedAltitudeSource:
    """Deterministic feed of pre-built altitude scans for unit and scenario tests."""

    def __init__(self, scans: Sequence[Sequence[AltitudeObservation]]) -> None:
        self._scans = tuple(tuple(scan) for scan in scans)
        self._index = 0

    def scan(self, now_s: float) -> Sequence[AltitudeObservation]:
        del now_s
        if self._index >= len(self._scans):
            return ()
        result = self._scans[self._index]
        self._index += 1
        return result


def _validated_steps(steps: Iterable[int]) -> tuple[int, ...]:
    result: list[int] = []
    for step in steps:
        if isinstance(step, bool) or not isinstance(step, int) or step < 0:
            raise ValueError("outage steps must be non-negative integers")
        result.append(step)
    return tuple(sorted(set(result)))


def _validate_optional_step(value: int | None, name: str) -> None:
    if value is None:
        return
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{name} must be a non-negative integer")


@dataclass(frozen=True)
class SimulatedAltitudeEnvironment:
    """Deterministic scalar-altitude simulator for redundant barometric channels.

    The environment computes noisy local altitudes in metres from a synthetic linear
    vertical trajectory. It does not model or access barometer electronics, pressure or
    temperature physics, radar/lidar altimeters, GNSS, terrain databases, an autopilot, or
    hardware. Optional channel faults, outages, and timestamp offsets exercise fail-closed
    behavior.
    """

    channels: tuple[str, ...] = field(default_factory=default_channel_ids)
    initial_altitude_m: float = 120.0
    vertical_rate_mps: float = 0.8
    noise_sigma_m: float = 0.4
    observation_uncertainty_m: float = 0.6
    seed: int = 17
    timestamp_offset_s: float = 0.0
    outage_channel_id: str | None = None
    outage_steps: tuple[int, ...] = ()
    faulty_channel_id: str | None = "BAR2"
    step_fault_start_step: int | None = None
    step_fault_duration_steps: int = 0
    step_fault_bias_m: float = 0.0
    _rng: random.Random = field(init=False, repr=False, compare=False)
    _step: int = field(init=False, default=0, repr=False, compare=False)

    def __post_init__(self) -> None:
        channel_ids = validate_channel_ids(self.channels, minimum=3)
        initial_altitude = require_finite(self.initial_altitude_m, "initial_altitude_m")
        vertical_rate = require_finite(self.vertical_rate_mps, "vertical_rate_mps")
        noise = require_finite(self.noise_sigma_m, "noise_sigma_m")
        uncertainty = require_finite(self.observation_uncertainty_m, "observation_uncertainty_m")
        timestamp_offset = require_finite(self.timestamp_offset_s, "timestamp_offset_s")
        bias = require_finite(self.step_fault_bias_m, "step_fault_bias_m")
        if noise < 0.0:
            raise ValueError("noise_sigma_m must be non-negative")
        if uncertainty <= 0.0:
            raise ValueError("observation_uncertainty_m must be positive")
        if isinstance(self.seed, bool) or not isinstance(self.seed, int):
            raise ValueError("seed must be an integer")
        steps = _validated_steps(self.outage_steps)
        if self.outage_channel_id is not None:
            if self.outage_channel_id not in channel_ids:
                raise ValueError("outage_channel_id must name a configured channel")
        elif steps:
            raise ValueError("outage_steps requires outage_channel_id")
        if self.faulty_channel_id is not None and self.faulty_channel_id not in channel_ids:
            raise ValueError("faulty_channel_id must name a configured channel")
        _validate_optional_step(self.step_fault_start_step, "step_fault_start_step")
        if (
            isinstance(self.step_fault_duration_steps, bool)
            or not isinstance(self.step_fault_duration_steps, int)
            or self.step_fault_duration_steps < 0
        ):
            raise ValueError("step_fault_duration_steps must be a non-negative integer")
        if self.step_fault_start_step is None and self.step_fault_duration_steps != 0:
            raise ValueError("a step-fault duration requires a start step")
        if self.step_fault_start_step is not None and self.faulty_channel_id is None:
            raise ValueError("a step fault requires faulty_channel_id")
        object.__setattr__(self, "channels", channel_ids)
        object.__setattr__(self, "initial_altitude_m", initial_altitude)
        object.__setattr__(self, "vertical_rate_mps", vertical_rate)
        object.__setattr__(self, "noise_sigma_m", noise)
        object.__setattr__(self, "observation_uncertainty_m", uncertainty)
        object.__setattr__(self, "timestamp_offset_s", timestamp_offset)
        object.__setattr__(self, "outage_steps", steps)
        object.__setattr__(self, "step_fault_bias_m", bias)
        object.__setattr__(self, "_rng", random.Random(self.seed))
        object.__setattr__(self, "_step", 0)

    def true_altitude_m(self, now_s: float) -> float:
        now = require_finite(now_s, "now_s")
        altitude = self.initial_altitude_m + self.vertical_rate_mps * now
        if not math.isfinite(altitude):
            raise ValueError("true altitude must be finite")
        return altitude

    def scan(self, now_s: float) -> list[AltitudeObservation]:
        now = require_finite(now_s, "now_s")
        step = self._step
        clean_altitude = self.true_altitude_m(now)
        samples: list[AltitudeObservation] = []
        for channel_id in self.channels:
            if channel_id == self.outage_channel_id and step in self.outage_steps:
                continue
            altitude = clean_altitude + self._rng.gauss(0.0, self.noise_sigma_m)
            if self._step_fault_active(step) and channel_id == self.faulty_channel_id:
                altitude += self.step_fault_bias_m
            samples.append(
                AltitudeObservation(
                    node_id=channel_id,
                    timestamp_s=now + self.timestamp_offset_s,
                    altitude_m=altitude,
                    uncertainty_m=self.observation_uncertainty_m,
                    quality=0.99,
                )
            )
        object.__setattr__(self, "_step", self._step + 1)
        return samples

    def _step_fault_active(self, step: int) -> bool:
        start = self.step_fault_start_step
        if start is None or self.step_fault_duration_steps == 0:
            return False
        return start <= step < start + self.step_fault_duration_steps
