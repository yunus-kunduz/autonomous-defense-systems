"""Actuator and civil structural/airframe fault-injection and monitoring models.

Faults are civil actuator/airframe health faults (jam, saturation, slow response,
bias, feedback mismatch, vibration). There is no weapon/effector functionality.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum

import numpy as np


class ActuatorFaultKind(str, Enum):
    JAM = "JAM"
    SATURATION = "SATURATION"
    SLOW = "SLOW"
    BIAS = "BIAS"
    FEEDBACK_MISMATCH = "FEEDBACK_MISMATCH"


@dataclass(frozen=True)
class ActuatorFault:
    """Active actuator fault applied directly to an actuator step."""

    kind: ActuatorFaultKind
    magnitude: float = 0.0


@dataclass(frozen=True)
class ActuatorFaultEvent:
    """Time-windowed actuator fault injection event."""

    kind: ActuatorFaultKind
    start_s: float
    end_s: float
    magnitude: float = 0.0

    def __post_init__(self) -> None:
        if self.start_s < 0.0:
            raise ValueError("Actuator fault start_s must be non-negative")
        if self.end_s <= self.start_s:
            raise ValueError("Actuator fault end_s must be greater than start_s")

    def active(self, time_s: float) -> bool:
        return self.start_s <= time_s < self.end_s

    def to_fault(self) -> ActuatorFault:
        return ActuatorFault(kind=self.kind, magnitude=self.magnitude)


@dataclass(frozen=True)
class ActuatorConfig:
    """First-order actuator limits and current model parameters."""

    tau_s: float = 0.08
    min_position_rad: float = -0.35
    max_position_rad: float = 0.35
    nominal_current_a: float = 1.2
    current_per_rad_a: float = 5.0
    jam_current_extra_a: float = 5.5


@dataclass(frozen=True)
class ActuatorTelemetry:
    """Actuator command, position feedback, current, and saturation status."""

    command_rad: float
    feedback_position_rad: float
    current_a: float
    saturated: bool


class ActuatorModel:
    """First-order actuator with jam, saturation, slow, bias, and feedback faults."""

    def __init__(
        self,
        config: ActuatorConfig | None = None,
        initial_position_rad: float = 0.0,
    ) -> None:
        self.config = config or ActuatorConfig()
        self.position_rad = float(
            np.clip(
                initial_position_rad,
                self.config.min_position_rad,
                self.config.max_position_rad,
            )
        )

    def step(
        self,
        command_rad: float,
        dt_s: float,
        fault: ActuatorFault | None = None,
        time_s: float = 0.0,
    ) -> ActuatorTelemetry:
        if not math.isfinite(dt_s) or dt_s <= 0.0:
            raise ValueError("dt_s must be finite and positive")
        command = float(
            np.clip(
                command_rad,
                self.config.min_position_rad,
                self.config.max_position_rad,
            )
        )
        position = self.position_rad
        feedback = position
        saturated = False
        kind = fault.kind if fault is not None else None

        if kind is ActuatorFaultKind.JAM:
            feedback = position
            current = (
                self.config.nominal_current_a
                + self.config.current_per_rad_a * abs(position)
                + self.config.jam_current_extra_a
            )
        else:
            tau = self.config.tau_s
            if kind is ActuatorFaultKind.SLOW and fault is not None:
                tau *= 1.0 + max(fault.magnitude, 0.0)
            alpha = 1.0 - float(np.exp(-dt_s / max(tau, 1.0e-6)))
            position = float(
                np.clip(
                    position + alpha * (command - position),
                    self.config.min_position_rad,
                    self.config.max_position_rad,
                )
            )
            self.position_rad = position
            feedback = position
            current = self.config.nominal_current_a + self.config.current_per_rad_a * abs(position)
            if kind is ActuatorFaultKind.SATURATION and fault is not None:
                position = (
                    self.config.max_position_rad
                    if fault.magnitude >= 0.0
                    else self.config.min_position_rad
                )
                feedback = position
                self.position_rad = position
                saturated = True
                current += 1.0
            elif fault is not None and kind in {
                ActuatorFaultKind.BIAS,
                ActuatorFaultKind.FEEDBACK_MISMATCH,
            }:
                feedback = float(
                    np.clip(
                        position + fault.magnitude,
                        self.config.min_position_rad,
                        self.config.max_position_rad,
                    )
                )
        return ActuatorTelemetry(
            command_rad=command,
            feedback_position_rad=feedback,
            current_a=float(current),
            saturated=saturated,
        )


class ActuatorHealthMonitor:
    """Detects actuator overcurrent/jam, internal saturation, and tracking faults."""

    def __init__(
        self,
        config: ActuatorConfig | None = None,
        overcurrent_threshold_a: float = 6.0,
        position_error_threshold_rad: float = 0.05,
        persistence_samples: int = 8,
    ) -> None:
        self.config = config or ActuatorConfig()
        self.overcurrent_threshold_a = overcurrent_threshold_a
        self.position_error_threshold_rad = position_error_threshold_rad
        self.persistence_samples = max(1, persistence_samples)
        self._overcurrent_count = 0
        self._saturation_count = 0
        self._tracking_count = 0

    def update(self, telemetry: ActuatorTelemetry) -> tuple[str, ...]:
        faults: list[str] = []
        if telemetry.current_a > self.overcurrent_threshold_a:
            self._overcurrent_count += 1
        else:
            self._overcurrent_count = 0
        if self._overcurrent_count >= 2:
            faults.append("ACTUATOR_OVERCURRENT_JAM")

        command_is_inside_limits = abs(telemetry.command_rad) < self.config.max_position_rad - 0.01
        if telemetry.saturated and command_is_inside_limits:
            self._saturation_count += 1
        else:
            self._saturation_count = 0
        if self._saturation_count >= 2:
            faults.append("ACTUATOR_SATURATION")

        error = abs(telemetry.feedback_position_rad - telemetry.command_rad)
        if error > self.position_error_threshold_rad:
            self._tracking_count += 1
        else:
            self._tracking_count = 0
        if self._tracking_count >= self.persistence_samples:
            faults.append("ACTUATOR_TRACKING_FAULT")
        return tuple(faults)


class StructuralHealthMonitor:
    """Civil vibration-based airframe/structural health monitor (not combat damage)."""

    def __init__(self, warning_mps2: float = 3.0, critical_mps2: float = 6.0) -> None:
        self.warning_mps2 = warning_mps2
        self.critical_mps2 = critical_mps2

    def update(self, vibration_rms_mps2: float) -> tuple[str, ...]:
        if not math.isfinite(vibration_rms_mps2) or vibration_rms_mps2 < 0.0:
            return ("STRUCTURAL_SENSOR_INVALID",)
        if vibration_rms_mps2 >= self.critical_mps2:
            return ("STRUCTURAL_VIBRATION_HIGH",)
        if vibration_rms_mps2 >= self.warning_mps2:
            return ("STRUCTURAL_VIBRATION_WARNING",)
        return ()
