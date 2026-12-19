"""Read-only attitude observation protocols and deterministic simulation adapters."""

from __future__ import annotations

import math
import random
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Protocol

from .core.attitude import wrap_angle_rad
from .core.clock_math import require_finite
from .core.measurement import AttitudeObservation, validate_channel_ids

_HALF_PI = math.pi / 2.0


def default_channel_ids() -> tuple[str, ...]:
    """Return a deterministic four-channel inertial attitude channel set."""

    return ("IMU0", "IMU1", "IMU2", "IMU3")


class AttitudeObservationSource(Protocol):
    """Read-only attitude observation source consumed by the scenario."""

    def scan(self, now_s: float) -> Sequence[AttitudeObservation]:
        """Return local attitude observations available at ``now_s``."""


class ScriptedAttitudeSource:
    """Deterministic feed of pre-built attitude scans for unit and scenario tests."""

    def __init__(self, scans: Sequence[Sequence[AttitudeObservation]]) -> None:
        self._scans = tuple(tuple(scan) for scan in scans)
        self._index = 0

    def scan(self, now_s: float) -> Sequence[AttitudeObservation]:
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
class SimulatedAttitudeEnvironment:
    """Deterministic attitude simulator for redundant inertial channels.

    The environment computes noisy local roll/pitch/yaw attitudes in radians from a
    synthetic linear angular-rate trajectory. It does not model or access IMU
    electronics, gyroscope/accelerometer physics, bias random walks, vibration, magnetic
    fields, GNSS, an autopilot, or hardware. Optional yaw step bias, channel outages, and
    timestamp offsets exercise fail-closed behavior.
    """

    channels: tuple[str, ...] = field(default_factory=default_channel_ids)
    initial_roll_rad: float = 0.08
    initial_pitch_rad: float = -0.04
    initial_yaw_rad: float = 0.20
    roll_rate_rad_s: float = 0.03
    pitch_rate_rad_s: float = 0.02
    yaw_rate_rad_s: float = 0.06
    noise_sigma_rad: float = 0.008
    observation_uncertainty_rad: float = 0.012
    seed: int = 17
    timestamp_offset_s: float = 0.0
    outage_channel_id: str | None = None
    outage_steps: tuple[int, ...] = ()
    faulty_channel_id: str | None = "IMU2"
    step_fault_start_step: int | None = None
    step_fault_duration_steps: int = 0
    step_fault_bias_rad: float = 0.0
    _rng: random.Random = field(init=False, repr=False, compare=False)
    _step: int = field(init=False, default=0, repr=False, compare=False)

    def __post_init__(self) -> None:
        channel_ids = validate_channel_ids(self.channels, minimum=3)
        initial_roll = require_finite(self.initial_roll_rad, "initial_roll_rad")
        initial_pitch = require_finite(self.initial_pitch_rad, "initial_pitch_rad")
        initial_yaw = require_finite(self.initial_yaw_rad, "initial_yaw_rad")
        roll_rate = require_finite(self.roll_rate_rad_s, "roll_rate_rad_s")
        pitch_rate = require_finite(self.pitch_rate_rad_s, "pitch_rate_rad_s")
        yaw_rate = require_finite(self.yaw_rate_rad_s, "yaw_rate_rad_s")
        noise = require_finite(self.noise_sigma_rad, "noise_sigma_rad")
        uncertainty = require_finite(
            self.observation_uncertainty_rad, "observation_uncertainty_rad"
        )
        timestamp_offset = require_finite(self.timestamp_offset_s, "timestamp_offset_s")
        bias = require_finite(self.step_fault_bias_rad, "step_fault_bias_rad")
        if initial_pitch < -_HALF_PI or initial_pitch > _HALF_PI:
            raise ValueError("initial_pitch_rad must be within [-pi/2, pi/2]")
        if noise < 0.0:
            raise ValueError("noise_sigma_rad must be non-negative")
        if uncertainty <= 0.0:
            raise ValueError("observation_uncertainty_rad must be positive")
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
        object.__setattr__(self, "initial_roll_rad", initial_roll)
        object.__setattr__(self, "initial_pitch_rad", initial_pitch)
        object.__setattr__(self, "initial_yaw_rad", initial_yaw)
        object.__setattr__(self, "roll_rate_rad_s", roll_rate)
        object.__setattr__(self, "pitch_rate_rad_s", pitch_rate)
        object.__setattr__(self, "yaw_rate_rad_s", yaw_rate)
        object.__setattr__(self, "noise_sigma_rad", noise)
        object.__setattr__(self, "observation_uncertainty_rad", uncertainty)
        object.__setattr__(self, "timestamp_offset_s", timestamp_offset)
        object.__setattr__(self, "outage_steps", steps)
        object.__setattr__(self, "step_fault_bias_rad", bias)
        object.__setattr__(self, "_rng", random.Random(self.seed))
        object.__setattr__(self, "_step", 0)

    def true_attitude_rad(self, now_s: float) -> tuple[float, float, float]:
        """Return noiseless true ``(roll, pitch, yaw)`` in radians at ``now_s``."""

        now = require_finite(now_s, "now_s")
        roll = self.initial_roll_rad + self.roll_rate_rad_s * now
        pitch = self.initial_pitch_rad + self.pitch_rate_rad_s * now
        yaw = self.initial_yaw_rad + self.yaw_rate_rad_s * now
        if not (math.isfinite(roll) and math.isfinite(pitch) and math.isfinite(yaw)):
            raise ValueError("true attitude must be finite")
        if pitch < -_HALF_PI or pitch > _HALF_PI:
            raise ValueError("true pitch must be within [-pi/2, pi/2]")
        return wrap_angle_rad(roll), pitch, wrap_angle_rad(yaw)

    def scan(self, now_s: float) -> list[AttitudeObservation]:
        now = require_finite(now_s, "now_s")
        step = self._step
        true_roll, true_pitch, true_yaw = self.true_attitude_rad(now)
        samples: list[AttitudeObservation] = []
        for channel_id in self.channels:
            if channel_id == self.outage_channel_id and step in self.outage_steps:
                continue
            roll = wrap_angle_rad(true_roll + self._rng.gauss(0.0, self.noise_sigma_rad))
            pitch = true_pitch + self._rng.gauss(0.0, self.noise_sigma_rad)
            yaw = true_yaw + self._rng.gauss(0.0, self.noise_sigma_rad)
            if self._step_fault_active(step) and channel_id == self.faulty_channel_id:
                yaw += self.step_fault_bias_rad
            samples.append(
                AttitudeObservation(
                    node_id=channel_id,
                    timestamp_s=now + self.timestamp_offset_s,
                    roll_rad=roll,
                    pitch_rad=pitch,
                    yaw_rad=yaw,
                    uncertainty_rad=self.observation_uncertainty_rad,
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
