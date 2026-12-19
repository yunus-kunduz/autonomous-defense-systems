"""Read-only TDOA observation protocols and deterministic simulation adapters."""

from __future__ import annotations

import math
import random
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Protocol

from .core.clock_math import require_finite
from .core.geometry import (
    MicrophoneSpec,
    predict_tdoa_s,
    validate_microphone_array,
)
from .core.measurement import TdoaObservation


def default_microphone_array() -> tuple[MicrophoneSpec, ...]:
    """Return a deterministic four-microphone square planar array."""

    return (
        MicrophoneSpec("MIC0", 0.0, 0.0),
        MicrophoneSpec("MIC1", 0.5, 0.0),
        MicrophoneSpec("MIC2", 0.5, 0.5),
        MicrophoneSpec("MIC3", 0.0, 0.5),
    )


class AcousticObservationSource(Protocol):
    """Read-only acoustic TDOA observation source consumed by the scenario."""

    def scan(self, now_s: float) -> Sequence[TdoaObservation]:
        """Return local TDOA observations available at ``now_s``."""


class ScriptedAcousticSource:
    """Deterministic feed of pre-built TDOA scans for unit and scenario tests."""

    def __init__(self, scans: Sequence[Sequence[TdoaObservation]]) -> None:
        self._scans = tuple(tuple(scan) for scan in scans)
        self._index = 0

    def scan(self, now_s: float) -> Sequence[TdoaObservation]:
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
class SimulatedAcousticEnvironment:
    """Deterministic planar-wavefront TDOA simulator for a passive microphone array.

    The environment computes noisy node-minus-reference TDOA observations from a synthetic
    far-field bearing. It does not simulate or capture audio waveforms, microphone
    electronics, room acoustics, RF, or hardware. Optional channel faults, outages, and
    timestamp offsets exercise fail-closed monitor behavior.
    """

    microphones: tuple[MicrophoneSpec, ...] = field(default_factory=default_microphone_array)
    reference_id: str = "MIC0"
    initial_bearing_deg: float = 35.0
    bearing_rate_deg_per_s: float = 1.0
    speed_of_sound_m_per_s: float = 343.0
    noise_sigma_tdoa_s: float = 25.0e-6
    observation_uncertainty_s: float = 40.0e-6
    seed: int = 17
    timestamp_offset_s: float = 0.0
    outage_channel_id: str | None = None
    outage_steps: tuple[int, ...] = ()
    faulty_channel_id: str | None = "MIC2"
    step_fault_start_step: int | None = None
    step_fault_duration_steps: int = 0
    step_fault_bias_s: float = 0.0
    _rng: random.Random = field(init=False, repr=False, compare=False)
    _step: int = field(init=False, default=0, repr=False, compare=False)

    def __post_init__(self) -> None:
        array = validate_microphone_array(self.microphones, self.reference_id)
        reference = self.reference_id.strip()
        non_reference = {mic.node_id for mic in array if mic.node_id != reference}
        initial_bearing = require_finite(self.initial_bearing_deg, "initial_bearing_deg")
        bearing_rate = require_finite(self.bearing_rate_deg_per_s, "bearing_rate_deg_per_s")
        speed = require_finite(self.speed_of_sound_m_per_s, "speed_of_sound_m_per_s")
        noise = require_finite(self.noise_sigma_tdoa_s, "noise_sigma_tdoa_s")
        uncertainty = require_finite(self.observation_uncertainty_s, "observation_uncertainty_s")
        timestamp_offset = require_finite(self.timestamp_offset_s, "timestamp_offset_s")
        fault_bias = require_finite(self.step_fault_bias_s, "step_fault_bias_s")
        if speed <= 0.0:
            raise ValueError("speed_of_sound_m_per_s must be positive")
        if noise < 0.0:
            raise ValueError("noise_sigma_tdoa_s must be non-negative")
        if uncertainty <= 0.0:
            raise ValueError("observation_uncertainty_s must be positive")
        if isinstance(self.seed, bool) or not isinstance(self.seed, int):
            raise ValueError("seed must be an integer")
        steps = _validated_steps(self.outage_steps)
        if self.outage_channel_id is not None:
            if self.outage_channel_id not in non_reference:
                raise ValueError("outage_channel_id must name a non-reference microphone")
        elif steps:
            raise ValueError("outage_steps requires outage_channel_id")
        if self.faulty_channel_id is not None and self.faulty_channel_id not in non_reference:
            raise ValueError("faulty_channel_id must name a non-reference microphone")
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
        object.__setattr__(self, "microphones", array)
        object.__setattr__(self, "reference_id", reference)
        object.__setattr__(self, "initial_bearing_deg", initial_bearing)
        object.__setattr__(self, "bearing_rate_deg_per_s", bearing_rate)
        object.__setattr__(self, "speed_of_sound_m_per_s", speed)
        object.__setattr__(self, "noise_sigma_tdoa_s", noise)
        object.__setattr__(self, "observation_uncertainty_s", uncertainty)
        object.__setattr__(self, "timestamp_offset_s", timestamp_offset)
        object.__setattr__(self, "outage_steps", steps)
        object.__setattr__(self, "step_fault_bias_s", fault_bias)
        object.__setattr__(self, "_rng", random.Random(self.seed))
        object.__setattr__(self, "_step", 0)

    def true_bearing_deg(self, now_s: float) -> float:
        now = require_finite(now_s, "now_s")
        return (self.initial_bearing_deg + self.bearing_rate_deg_per_s * now) % 360.0

    def scan(self, now_s: float) -> list[TdoaObservation]:
        now = require_finite(now_s, "now_s")
        step = self._step
        bearing = self.true_bearing_deg(now)
        angle = math.radians(bearing)
        unit_east = math.sin(angle)
        unit_north = math.cos(angle)
        mic_by_id = {mic.node_id: mic for mic in self.microphones}
        reference = mic_by_id[self.reference_id]
        samples: list[TdoaObservation] = []
        for mic in self.microphones:
            if mic.node_id == self.reference_id:
                continue
            if mic.node_id == self.outage_channel_id and step in self.outage_steps:
                continue
            clean = predict_tdoa_s(
                reference,
                mic,
                unit_east,
                unit_north,
                self.speed_of_sound_m_per_s,
            )
            noisy = clean + self._rng.gauss(0.0, self.noise_sigma_tdoa_s)
            if self._step_fault_active(step) and mic.node_id == self.faulty_channel_id:
                noisy += self.step_fault_bias_s
            samples.append(
                TdoaObservation(
                    node_id=mic.node_id,
                    reference_id=self.reference_id,
                    timestamp_s=now + self.timestamp_offset_s,
                    tdoa_s=noisy,
                    uncertainty_s=self.observation_uncertainty_s,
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
