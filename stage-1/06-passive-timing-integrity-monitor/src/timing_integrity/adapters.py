"""Read-only timing-observation protocols and deterministic simulation adapters."""

from __future__ import annotations

import random
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Protocol

from .core.clock_math import require_finite
from .core.measurement import SourceSpec, TimingSample, TimingSourceKind


class TimingSensorSource(Protocol):
    """Read-only timing-observation source consumed by the monitor scenario."""

    def scan(self, now_s: float) -> Sequence[TimingSample]:
        """Return timing observations available at ``now_s``."""


class ScriptedTimingSource:
    """Deterministic feed of pre-built timing scans for unit and scenario tests."""

    def __init__(self, scans: Sequence[Sequence[TimingSample]]) -> None:
        self._scans = tuple(tuple(scan) for scan in scans)
        self._index = 0

    def scan(self, now_s: float) -> Sequence[TimingSample]:
        del now_s
        if self._index >= len(self._scans):
            return ()
        result = self._scans[self._index]
        self._index += 1
        return result


def default_source_specs() -> tuple[SourceSpec, ...]:
    """Return the default primary-reference and backup timing source registry."""

    return (
        SourceSpec("PPS", TimingSourceKind.REFERENCE),
        SourceSpec("TOD", TimingSourceKind.BACKUP),
    )


@dataclass(frozen=True)
class SimulatedTimingEnvironment:
    """Deterministic local timing model with passive offset observations.

    ``PPS`` simulates a primary reference and ``TOD`` a backup time-of-day reference. The
    environment reports noisy source-minus-local offset samples only; it does not simulate
    a receiver, PPS hardware, network time service, RF front end, or clock adjustment.
    Optional step faults, outages, and timestamp offsets exercise fail-closed behavior.
    """

    base_offset_s: float = 0.0
    drift_s_per_s: float = 0.0
    reference_noise_sigma_s: float = 0.0004
    backup_noise_sigma_s: float = 0.0008
    seed: int = 17
    timestamp_offset_s: float = 0.0
    reference_outage_steps: tuple[int, ...] = ()
    backup_outage_steps: tuple[int, ...] = ()
    reference_step_fault_start_step: int | None = None
    reference_step_fault_duration_steps: int = 0
    reference_step_offset_s: float = 0.0
    _rng: random.Random = field(init=False, repr=False, compare=False)
    _step: int = field(init=False, default=0, repr=False, compare=False)

    def __post_init__(self) -> None:
        base_offset = require_finite(self.base_offset_s, "base_offset_s")
        drift = require_finite(self.drift_s_per_s, "drift_s_per_s")
        reference_noise = require_finite(self.reference_noise_sigma_s, "reference_noise_sigma_s")
        backup_noise = require_finite(self.backup_noise_sigma_s, "backup_noise_sigma_s")
        timestamp_offset = require_finite(self.timestamp_offset_s, "timestamp_offset_s")
        step_offset = require_finite(self.reference_step_offset_s, "reference_step_offset_s")
        if reference_noise < 0.0:
            raise ValueError("reference_noise_sigma_s must be non-negative")
        if backup_noise < 0.0:
            raise ValueError("backup_noise_sigma_s must be non-negative")
        if isinstance(self.seed, bool) or not isinstance(self.seed, int):
            raise ValueError("seed must be an integer")
        object.__setattr__(self, "base_offset_s", base_offset)
        object.__setattr__(self, "drift_s_per_s", drift)
        object.__setattr__(self, "reference_noise_sigma_s", reference_noise)
        object.__setattr__(self, "backup_noise_sigma_s", backup_noise)
        object.__setattr__(self, "timestamp_offset_s", timestamp_offset)
        object.__setattr__(
            self, "reference_outage_steps", _validated_steps(self.reference_outage_steps)
        )
        object.__setattr__(self, "backup_outage_steps", _validated_steps(self.backup_outage_steps))
        if self.reference_step_fault_start_step is not None:
            if (
                isinstance(self.reference_step_fault_start_step, bool)
                or not isinstance(self.reference_step_fault_start_step, int)
                or self.reference_step_fault_start_step < 0
            ):
                raise ValueError("reference_step_fault_start_step must be a non-negative integer")
        if (
            isinstance(self.reference_step_fault_duration_steps, bool)
            or not isinstance(self.reference_step_fault_duration_steps, int)
            or self.reference_step_fault_duration_steps < 0
        ):
            raise ValueError("reference_step_fault_duration_steps must be a non-negative integer")
        if (
            self.reference_step_fault_start_step is None
            and self.reference_step_fault_duration_steps != 0
        ):
            raise ValueError("a step-fault duration requires a start step")
        object.__setattr__(self, "reference_step_offset_s", step_offset)
        object.__setattr__(self, "_rng", random.Random(self.seed))
        object.__setattr__(self, "_step", 0)

    def true_offset(self, now_s: float) -> float:
        now = require_finite(now_s, "now_s")
        return self.base_offset_s + self.drift_s_per_s * now

    def true_drift(self) -> float:
        return self.drift_s_per_s

    def scan(self, now_s: float) -> list[TimingSample]:
        now = require_finite(now_s, "now_s")
        step = self._step
        truth = self.true_offset(now)
        samples: list[TimingSample] = []
        if step not in self.reference_outage_steps:
            offset = truth + self._rng.gauss(0.0, self.reference_noise_sigma_s)
            if self._step_fault_active(step):
                offset += self.reference_step_offset_s
            samples.append(
                TimingSample(
                    source_id="PPS",
                    kind=TimingSourceKind.REFERENCE,
                    timestamp_s=now + self.timestamp_offset_s,
                    offset_s=offset,
                    uncertainty_s=max(self.reference_noise_sigma_s, 0.0001),
                    quality=0.99,
                )
            )
        if step not in self.backup_outage_steps:
            samples.append(
                TimingSample(
                    source_id="TOD",
                    kind=TimingSourceKind.BACKUP,
                    timestamp_s=now + self.timestamp_offset_s,
                    offset_s=truth + self._rng.gauss(0.0, self.backup_noise_sigma_s),
                    uncertainty_s=max(self.backup_noise_sigma_s, 0.0001),
                    quality=0.98,
                )
            )
        object.__setattr__(self, "_step", self._step + 1)
        return samples

    def _step_fault_active(self, step: int) -> bool:
        start = self.reference_step_fault_start_step
        if start is None or self.reference_step_fault_duration_steps == 0:
            return False
        return start <= step < start + self.reference_step_fault_duration_steps


def _validated_steps(steps: Iterable[int]) -> tuple[int, ...]:
    result: list[int] = []
    for step in steps:
        if isinstance(step, bool) or not isinstance(step, int) or step < 0:
            raise ValueError("outage steps must be non-negative integers")
        result.append(step)
    return tuple(sorted(set(result)))
