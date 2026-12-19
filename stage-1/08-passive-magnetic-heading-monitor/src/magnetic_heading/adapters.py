"""Read-only magnetic-field observation protocols and deterministic simulation adapters."""

from __future__ import annotations

import random
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Protocol

from .core.clock_math import require_finite
from .core.heading import horizontal_field_vector
from .core.measurement import MagneticObservation, validate_channel_ids


def default_channel_ids() -> tuple[str, ...]:
    """Return a deterministic four-channel magnetometer channel set."""

    return ("MAG0", "MAG1", "MAG2", "MAG3")


class MagneticObservationSource(Protocol):
    """Read-only magnetic-field observation source consumed by the scenario."""

    def scan(self, now_s: float) -> Sequence[MagneticObservation]:
        """Return local horizontal-field observations available at ``now_s``."""


class ScriptedMagneticSource:
    """Deterministic feed of pre-built magnetic-field scans for unit and scenario tests."""

    def __init__(self, scans: Sequence[Sequence[MagneticObservation]]) -> None:
        self._scans = tuple(tuple(scan) for scan in scans)
        self._index = 0

    def scan(self, now_s: float) -> Sequence[MagneticObservation]:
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
class SimulatedMagneticEnvironment:
    """Deterministic horizontal-field simulator for redundant magnetometer channels.

    The environment computes noisy body-frame horizontal-field vectors from a synthetic true
    heading, configured declination, and horizontal field strength. It does not model or
    access magnetometer electronics, field generation, magnetic anomalies, RF, or hardware.
    Optional channel faults, outages, and timestamp offsets exercise fail-closed behavior.
    """

    channels: tuple[str, ...] = field(default_factory=default_channel_ids)
    initial_heading_deg: float = 35.0
    heading_rate_deg_per_s: float = 1.0
    declination_deg: float = 4.0
    field_strength_ut: float = 20.0
    noise_sigma_ut: float = 0.15
    observation_uncertainty_ut: float = 0.22
    seed: int = 17
    timestamp_offset_s: float = 0.0
    outage_channel_id: str | None = None
    outage_steps: tuple[int, ...] = ()
    faulty_channel_id: str | None = "MAG2"
    step_fault_start_step: int | None = None
    step_fault_duration_steps: int = 0
    step_fault_bias_bx_ut: float = 0.0
    step_fault_bias_by_ut: float = 0.0
    _rng: random.Random = field(init=False, repr=False, compare=False)
    _step: int = field(init=False, default=0, repr=False, compare=False)

    def __post_init__(self) -> None:
        channel_ids = validate_channel_ids(self.channels, minimum=3)
        initial_heading = require_finite(self.initial_heading_deg, "initial_heading_deg")
        heading_rate = require_finite(self.heading_rate_deg_per_s, "heading_rate_deg_per_s")
        declination = require_finite(self.declination_deg, "declination_deg")
        strength = require_finite(self.field_strength_ut, "field_strength_ut")
        noise = require_finite(self.noise_sigma_ut, "noise_sigma_ut")
        uncertainty = require_finite(self.observation_uncertainty_ut, "observation_uncertainty_ut")
        timestamp_offset = require_finite(self.timestamp_offset_s, "timestamp_offset_s")
        bias_bx = require_finite(self.step_fault_bias_bx_ut, "step_fault_bias_bx_ut")
        bias_by = require_finite(self.step_fault_bias_by_ut, "step_fault_bias_by_ut")
        if strength <= 0.0:
            raise ValueError("field_strength_ut must be positive")
        if noise < 0.0:
            raise ValueError("noise_sigma_ut must be non-negative")
        if uncertainty <= 0.0:
            raise ValueError("observation_uncertainty_ut must be positive")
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
        object.__setattr__(self, "initial_heading_deg", initial_heading)
        object.__setattr__(self, "heading_rate_deg_per_s", heading_rate)
        object.__setattr__(self, "declination_deg", declination)
        object.__setattr__(self, "field_strength_ut", strength)
        object.__setattr__(self, "noise_sigma_ut", noise)
        object.__setattr__(self, "observation_uncertainty_ut", uncertainty)
        object.__setattr__(self, "timestamp_offset_s", timestamp_offset)
        object.__setattr__(self, "outage_steps", steps)
        object.__setattr__(self, "step_fault_bias_bx_ut", bias_bx)
        object.__setattr__(self, "step_fault_bias_by_ut", bias_by)
        object.__setattr__(self, "_rng", random.Random(self.seed))
        object.__setattr__(self, "_step", 0)

    def true_heading_deg(self, now_s: float) -> float:
        now = require_finite(now_s, "now_s")
        heading = (self.initial_heading_deg + self.heading_rate_deg_per_s * now) % 360.0
        return 0.0 if heading >= 360.0 else heading

    def scan(self, now_s: float) -> list[MagneticObservation]:
        now = require_finite(now_s, "now_s")
        step = self._step
        heading = self.true_heading_deg(now)
        clean_bx, clean_by = horizontal_field_vector(
            heading,
            self.declination_deg,
            self.field_strength_ut,
        )
        samples: list[MagneticObservation] = []
        for channel_id in self.channels:
            if channel_id == self.outage_channel_id and step in self.outage_steps:
                continue
            bx = clean_bx + self._rng.gauss(0.0, self.noise_sigma_ut)
            by = clean_by + self._rng.gauss(0.0, self.noise_sigma_ut)
            if self._step_fault_active(step) and channel_id == self.faulty_channel_id:
                bx += self.step_fault_bias_bx_ut
                by += self.step_fault_bias_by_ut
            samples.append(
                MagneticObservation(
                    node_id=channel_id,
                    timestamp_s=now + self.timestamp_offset_s,
                    bx_ut=bx,
                    by_ut=by,
                    uncertainty_ut=self.observation_uncertainty_ut,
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
