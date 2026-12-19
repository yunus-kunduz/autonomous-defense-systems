"""Hardware-free sensor feed protocols and deterministic RF simulation adapters."""

from __future__ import annotations

import math
import random
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol

from .core.geometry import Point2D, bearing_between, require_finite, wrap_angle
from .core.measurement import BearingSample, SensorNode, validate_node_registry


class SensorFeed(Protocol):
    """Read-only bearing scan source consumed by the perimeter scenario."""

    def scan(self, now_s: float) -> Sequence[BearingSample]:
        """Return the bearing measurements available at ``now_s``."""


class ScriptedSensorFeed:
    """Deterministic feed of pre-built bearing scans for unit and scenario tests."""

    def __init__(self, scans: Sequence[Sequence[BearingSample]]) -> None:
        self._scans = tuple(tuple(scan) for scan in scans)
        self._index = 0

    def scan(self, now_s: float) -> Sequence[BearingSample]:
        del now_s
        if self._index >= len(self._scans):
            return ()
        result = self._scans[self._index]
        self._index += 1
        return result


@dataclass(frozen=True)
class SimulatedEmitter:
    """An RF emitter moving with constant velocity in local north/east metres."""

    emitter_id: str
    start: Point2D
    velocity_north_mps: float = 0.0
    velocity_east_mps: float = 0.0

    def __post_init__(self) -> None:
        if not self.emitter_id.strip():
            raise ValueError("emitter_id must not be empty")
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

    def position_at(self, time_s: float) -> Point2D:
        t = require_finite(time_s, "time_s")
        return Point2D(
            self.start.north_m + self.velocity_north_mps * t,
            self.start.east_m + self.velocity_east_mps * t,
        )


def default_sensor_nodes() -> tuple[SensorNode, ...]:
    """Return the default three-node passive perimeter layout."""

    return (
        SensorNode("S1", Point2D(-30.0, -20.0)),
        SensorNode("S2", Point2D(-30.0, 20.0)),
        SensorNode("S3", Point2D(30.0, 0.0)),
    )


def default_emitters() -> tuple[SimulatedEmitter, ...]:
    """Return one converging emitter and one external emitter for the demo scenario."""

    return (
        SimulatedEmitter("E1", Point2D(22.0, 6.0), -0.45, -0.15),
        SimulatedEmitter("E2", Point2D(40.0, -25.0), 0.10, 0.10),
    )


class SimulatedRfEnvironment:
    """Passive bearing generator with deterministic noise and fault-injection hooks.

    Each configured sensor reports the true bearing to every emitter in range, plus
    deterministic pseudo-Gaussian angular noise from a seeded standard-library RNG. The
    ``timestamp_offset_s`` hook makes every report stale (negative) or future-dated
    (positive) for gate testing. No RF transmission or effector is simulated.
    """

    def __init__(
        self,
        nodes: Iterable[SensorNode],
        emitters: Sequence[SimulatedEmitter],
        *,
        noise_sigma_rad: float = 0.015,
        seed: int = 7,
        outage_sensor_ids: Iterable[str] = (),
        timestamp_offset_s: float = 0.0,
    ) -> None:
        self._nodes = validate_node_registry(nodes)
        self._emitters = tuple(sorted(emitters, key=lambda emitter: emitter.emitter_id))
        if not self._emitters:
            raise ValueError("at least one simulated emitter is required")
        if len({emitter.emitter_id for emitter in self._emitters}) != len(self._emitters):
            raise ValueError("duplicate emitter_id")
        noise = require_finite(noise_sigma_rad, "noise_sigma_rad")
        if noise < 0.0:
            raise ValueError("noise_sigma_rad must be non-negative")
        if isinstance(seed, bool) or not isinstance(seed, int):
            raise ValueError("seed must be an integer")
        offset = require_finite(timestamp_offset_s, "timestamp_offset_s")
        outages = frozenset(outage_sensor_ids)
        unknown = outages - set(self._nodes)
        if unknown:
            raise ValueError(f"unknown outage sensor ids: {sorted(unknown)}")
        self._noise_sigma_rad = noise
        self._reported_sigma_rad = max(noise, 0.005)
        self._timestamp_offset_s = offset
        self._outages = outages
        self._rng = random.Random(seed)

    @property
    def nodes(self) -> Mapping[str, SensorNode]:
        return self._nodes

    @property
    def emitters(self) -> tuple[SimulatedEmitter, ...]:
        return self._emitters

    def scan(self, now_s: float) -> list[BearingSample]:
        now = require_finite(now_s, "now_s")
        samples: list[BearingSample] = []
        for emitter in self._emitters:
            emitter_position = emitter.position_at(now)
            for sensor_id in sorted(self._nodes):
                if sensor_id in self._outages:
                    continue
                node = self._nodes[sensor_id]
                distance = math.hypot(
                    emitter_position.north_m - node.position.north_m,
                    emitter_position.east_m - node.position.east_m,
                )
                if distance <= 1e-9 or distance > node.max_range_m:
                    continue
                true_bearing = bearing_between(node.position, emitter_position)
                noise = (
                    self._rng.gauss(0.0, self._noise_sigma_rad)
                    if self._noise_sigma_rad > 0.0
                    else 0.0
                )
                samples.append(
                    BearingSample(
                        sensor_id=sensor_id,
                        bearing_rad=wrap_angle(true_bearing + noise),
                        timestamp_s=now + self._timestamp_offset_s,
                        sigma_rad=self._reported_sigma_rad,
                    )
                )
        return samples
