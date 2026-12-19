"""Hardware-free rover plant protocols and deterministic simulation fakes."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from .core.kinematics import DriveConfig, Pose, WheelSpeeds, integrate_pose
from .core.obstacle import RangeSample
from .core.safety import SafetyTelemetry


class RoverPlant(Protocol):
    """Minimal plant interface consumed by the patrol scenario loop."""

    def read_telemetry(self, now_s: float) -> SafetyTelemetry | None:
        """Return the latest vehicle state or ``None`` when telemetry is unavailable."""

    def read_range(self, now_s: float) -> RangeSample | None:
        """Return the latest forward-range sample or ``None`` when unavailable."""

    def apply_wheels(self, wheels: WheelSpeeds) -> None:
        """Apply a wheel-speed command to the motors."""

    def stop(self) -> None:
        """Command zero wheel speed immediately."""

    def step(self, dt_s: float) -> None:
        """Advance the plant by ``dt_s`` seconds."""


class ScriptedPlant:
    """Deterministic scripted telemetry/range plant for unit and scenario tests."""

    def __init__(
        self,
        telemetry: Sequence[SafetyTelemetry | None],
        ranges: Sequence[RangeSample | None] | None = None,
    ) -> None:
        self._telemetry = tuple(telemetry)
        self._ranges = tuple(ranges) if ranges is not None else ()
        self._telemetry_index = 0
        self._range_index = 0
        self.commands: list[WheelSpeeds] = []
        self.stop_calls = 0
        self.steps = 0

    def read_telemetry(self, now_s: float) -> SafetyTelemetry | None:
        del now_s
        if self._telemetry_index >= len(self._telemetry):
            return None
        sample = self._telemetry[self._telemetry_index]
        self._telemetry_index += 1
        return sample

    def read_range(self, now_s: float) -> RangeSample | None:
        del now_s
        if self._range_index >= len(self._ranges):
            return None
        sample = self._ranges[self._range_index]
        self._range_index += 1
        return sample

    def apply_wheels(self, wheels: WheelSpeeds) -> None:
        self.commands.append(wheels)

    def stop(self) -> None:
        self.stop_calls += 1

    def step(self, dt_s: float) -> None:
        if dt_s < 0.0:
            raise ValueError("dt_s must be non-negative")
        self.steps += 1


class SimulatedPlant:
    """Closed-loop kinematic plant for deterministic patrol simulation."""

    def __init__(
        self,
        *,
        drive: DriveConfig | None = None,
        pose: Pose | None = None,
        battery_v: float = 12.4,
        tilt_rad: float = 0.0,
        range_m: float | None = 10.0,
    ) -> None:
        self.drive = drive if drive is not None else DriveConfig()
        self.pose = pose if pose is not None else Pose(0.0, 0.0, 0.0)
        self.battery_v = battery_v
        self.tilt_rad = tilt_rad
        self.range_m = range_m
        self.commands: list[WheelSpeeds] = []
        self.stop_calls = 0
        self.steps = 0
        self._wheels = WheelSpeeds(0.0, 0.0)

    def read_telemetry(self, now_s: float) -> SafetyTelemetry | None:
        return SafetyTelemetry(
            timestamp_s=now_s,
            north_m=self.pose.north_m,
            east_m=self.pose.east_m,
            yaw_rad=self.pose.yaw_rad,
            battery_v=self.battery_v,
            tilt_rad=self.tilt_rad,
        )

    def read_range(self, now_s: float) -> RangeSample | None:
        if self.range_m is None:
            return None
        return RangeSample(distance_m=self.range_m, timestamp_s=now_s)

    def apply_wheels(self, wheels: WheelSpeeds) -> None:
        self._wheels = wheels
        self.commands.append(wheels)

    def stop(self) -> None:
        self._wheels = WheelSpeeds(0.0, 0.0)
        self.stop_calls += 1

    def step(self, dt_s: float) -> None:
        if dt_s <= 0.0:
            raise ValueError("dt_s must be positive")
        self.pose = integrate_pose(
            self.pose,
            self._wheels.left_mps,
            self._wheels.right_mps,
            self.drive,
            dt_s,
        )
        self.steps += 1
