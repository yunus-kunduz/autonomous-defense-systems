"""Read-only navigation sensor protocols and deterministic simulation adapters."""

from __future__ import annotations

import random
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Protocol

from .core.geometry import Vector2, require_finite
from .core.measurement import NavigationSample, SensorKind, SensorSpec


class NavigationSensorSource(Protocol):
    """Read-only GNSS/odometry scan source consumed by the monitor scenario."""

    def scan(self, now_s: float) -> Sequence[NavigationSample]:
        """Return measurements available at ``now_s``."""


class ScriptedNavigationSource:
    """Deterministic feed of pre-built measurement scans for unit and scenario tests."""

    def __init__(self, scans: Sequence[Sequence[NavigationSample]]) -> None:
        self._scans = tuple(tuple(scan) for scan in scans)
        self._index = 0

    def scan(self, now_s: float) -> Sequence[NavigationSample]:
        del now_s
        if self._index >= len(self._scans):
            return ()
        result = self._scans[self._index]
        self._index += 1
        return result


def default_sensor_specs() -> tuple[SensorSpec, ...]:
    """Return the default GNSS and odometry source registry."""

    return (
        SensorSpec("GNSS", SensorKind.GNSS_POSITION),
        SensorSpec("ODOM", SensorKind.ODOMETRY_VELOCITY),
    )


@dataclass(frozen=True)
class SimulatedNavigationEnvironment:
    """Deterministic planar truth trajectory with passive sensor emulation.

    GNSS reports a noisy absolute position; odometry reports a noisy velocity. Optional
    step faults, outages, and timestamp offsets exercise fail-closed integrity handling.
    No radio, GNSS receiver, hardware, or control interface is simulated.
    """

    start_north_m: float = 0.0
    start_east_m: float = 0.0
    velocity_north_mps: float = 4.0
    velocity_east_mps: float = 0.0
    gnss_noise_sigma_m: float = 1.2
    odometry_noise_sigma_mps: float = 0.15
    seed: int = 11
    timestamp_offset_s: float = 0.0
    gnss_outage_steps: tuple[int, ...] = ()
    odometry_outage_steps: tuple[int, ...] = ()
    gnss_step_fault_start_step: int | None = None
    gnss_step_fault_duration_steps: int = 0
    gnss_step_offset_north_m: float = 0.0
    gnss_step_offset_east_m: float = 0.0
    _rng: random.Random = field(init=False, repr=False, compare=False)
    _step: int = field(init=False, default=0, repr=False, compare=False)

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "start_north_m", require_finite(self.start_north_m, "start_north_m")
        )
        object.__setattr__(self, "start_east_m", require_finite(self.start_east_m, "start_east_m"))
        object.__setattr__(
            self,
            "velocity_north_mps",
            require_finite(self.velocity_north_mps, "velocity_north_mps"),
        )
        object.__setattr__(
            self,
            "velocity_east_mps",
            require_finite(self.velocity_east_mps, "velocity_east_mps"),
        )
        gnss_noise = require_finite(self.gnss_noise_sigma_m, "gnss_noise_sigma_m")
        odometry_noise = require_finite(self.odometry_noise_sigma_mps, "odometry_noise_sigma_mps")
        offset = require_finite(self.timestamp_offset_s, "timestamp_offset_s")
        if gnss_noise < 0.0:
            raise ValueError("gnss_noise_sigma_m must be non-negative")
        if odometry_noise < 0.0:
            raise ValueError("odometry_noise_sigma_mps must be non-negative")
        if isinstance(self.seed, bool) or not isinstance(self.seed, int):
            raise ValueError("seed must be an integer")
        object.__setattr__(self, "gnss_noise_sigma_m", gnss_noise)
        object.__setattr__(self, "odometry_noise_sigma_mps", odometry_noise)
        object.__setattr__(self, "timestamp_offset_s", offset)
        object.__setattr__(self, "gnss_outage_steps", _validated_steps(self.gnss_outage_steps))
        object.__setattr__(
            self,
            "odometry_outage_steps",
            _validated_steps(self.odometry_outage_steps),
        )
        if self.gnss_step_fault_start_step is not None:
            if (
                isinstance(self.gnss_step_fault_start_step, bool)
                or not isinstance(self.gnss_step_fault_start_step, int)
                or self.gnss_step_fault_start_step < 0
            ):
                raise ValueError("gnss_step_fault_start_step must be a non-negative integer")
        if (
            isinstance(self.gnss_step_fault_duration_steps, bool)
            or not isinstance(self.gnss_step_fault_duration_steps, int)
            or self.gnss_step_fault_duration_steps < 0
        ):
            raise ValueError("gnss_step_fault_duration_steps must be a non-negative integer")
        if self.gnss_step_fault_start_step is None and self.gnss_step_fault_duration_steps != 0:
            raise ValueError("a step-fault duration requires a start step")
        object.__setattr__(
            self,
            "gnss_step_offset_north_m",
            require_finite(self.gnss_step_offset_north_m, "gnss_step_offset_north_m"),
        )
        object.__setattr__(
            self,
            "gnss_step_offset_east_m",
            require_finite(self.gnss_step_offset_east_m, "gnss_step_offset_east_m"),
        )
        object.__setattr__(self, "_rng", random.Random(self.seed))
        object.__setattr__(self, "_step", 0)

    def true_position(self, now_s: float) -> Vector2:
        now = require_finite(now_s, "now_s")
        return Vector2(
            self.start_north_m + self.velocity_north_mps * now,
            self.start_east_m + self.velocity_east_mps * now,
        )

    def true_velocity(self) -> Vector2:
        return Vector2(self.velocity_north_mps, self.velocity_east_mps)

    def scan(self, now_s: float) -> list[NavigationSample]:
        now = require_finite(now_s, "now_s")
        step = self._step
        truth = self.true_position(now)
        samples: list[NavigationSample] = []
        if step not in self.gnss_outage_steps:
            north = truth.north + self._rng.gauss(0.0, self.gnss_noise_sigma_m)
            east = truth.east + self._rng.gauss(0.0, self.gnss_noise_sigma_m)
            if self._step_fault_active(step):
                north += self.gnss_step_offset_north_m
                east += self.gnss_step_offset_east_m
            samples.append(
                NavigationSample(
                    sensor_id="GNSS",
                    kind=SensorKind.GNSS_POSITION,
                    timestamp_s=now + self.timestamp_offset_s,
                    north=north,
                    east=east,
                    sigma=max(self.gnss_noise_sigma_m, 0.05),
                    quality=0.98,
                )
            )
        if step not in self.odometry_outage_steps:
            samples.append(
                NavigationSample(
                    sensor_id="ODOM",
                    kind=SensorKind.ODOMETRY_VELOCITY,
                    timestamp_s=now + self.timestamp_offset_s,
                    north=self.velocity_north_mps
                    + self._rng.gauss(0.0, self.odometry_noise_sigma_mps),
                    east=self.velocity_east_mps
                    + self._rng.gauss(0.0, self.odometry_noise_sigma_mps),
                    sigma=max(self.odometry_noise_sigma_mps, 0.02),
                    quality=0.98,
                )
            )
        object.__setattr__(self, "_step", self._step + 1)
        return samples

    def _step_fault_active(self, step: int) -> bool:
        start = self.gnss_step_fault_start_step
        if start is None or self.gnss_step_fault_duration_steps == 0:
            return False
        return start <= step < start + self.gnss_step_fault_duration_steps


def _validated_steps(steps: Iterable[int]) -> tuple[int, ...]:
    result: list[int] = []
    for step in steps:
        if isinstance(step, bool) or not isinstance(step, int) or step < 0:
            raise ValueError("outage steps must be non-negative integers")
        result.append(step)
    return tuple(sorted(set(result)))
