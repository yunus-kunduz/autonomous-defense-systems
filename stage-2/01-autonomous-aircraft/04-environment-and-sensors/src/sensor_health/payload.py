"""Civil payload/cargo quality, lock, mass/CG, and safe/arm monitoring (P4).

The monitor consumes validated payload telemetry and publishes health/warning
and release-inhibit flags. It deliberately has **no release command output**:
the only civil cargo-release command path remains SWC-CARGO / the P3 fail-closed
gate, and there is no weapon/effector path.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from .validation import SensorStatus


@dataclass(frozen=True)
class PayloadMonitorConfig:
    max_cargo_mass_kg: float = 25.0
    min_cargo_mass_kg: float = 0.0
    max_cg_offset_m: float = 0.25
    min_payload_quality: float = 0.60


@dataclass(frozen=True)
class PayloadStatus:
    """Civil payload monitoring output; inhibit flags only, never a release command."""

    valid: bool
    payload_quality: float | None
    cargo_mass_kg: float | None
    cargo_cg_offset_m: float | None
    lock_state: str
    lock_valid: bool
    actuator_feedback: str
    safe_arm_state: str
    warnings: tuple[str, ...]
    release_inhibit_flags: tuple[str, ...]
    critical_faults: tuple[str, ...]
    degraded_faults: tuple[str, ...]

    @property
    def health(self) -> str:
        if not self.valid:
            return "INVALID"
        if self.critical_faults:
            return "CRITICAL"
        if self.degraded_faults:
            return "DEGRADED"
        return "NOMINAL"

    @property
    def health_faults(self) -> tuple[str, ...]:
        return tuple(dict.fromkeys(self.critical_faults + self.degraded_faults))


def _float_or_none(raw: Any) -> float | None:
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        return None
    number = float(raw)
    return number if math.isfinite(number) else None


class PayloadMonitor:
    """Payload/cargo quality, lock, mass/CG, and safe/arm monitor."""

    def __init__(self, config: PayloadMonitorConfig | None = None) -> None:
        self.config = config or PayloadMonitorConfig()

    def evaluate(self, status: SensorStatus) -> PayloadStatus:
        if not status.valid or status.value is None:
            return PayloadStatus(
                valid=False,
                payload_quality=None,
                cargo_mass_kg=None,
                cargo_cg_offset_m=None,
                lock_state="UNKNOWN",
                lock_valid=False,
                actuator_feedback="UNKNOWN",
                safe_arm_state="UNKNOWN",
                warnings=("payload_data_invalid",),
                release_inhibit_flags=("payload_data_invalid",),
                critical_faults=(),
                degraded_faults=("payload_data_invalid",),
            )

        values = status.value
        quality = _float_or_none(values.get("payload_quality"))
        mass = _float_or_none(values.get("cargo_mass_kg"))
        cg = _float_or_none(values.get("cargo_cg_offset_m"))
        lock_state = str(values.get("lock_state", "UNKNOWN")).strip().upper()
        lock_valid = bool(values.get("lock_valid", False))
        actuator_feedback = str(values.get("actuator_feedback", "UNKNOWN")).strip().upper()
        safe_arm_state = str(values.get("safe_arm_state", "UNKNOWN")).strip().upper()

        if quality is None or mass is None or cg is None:
            return PayloadStatus(
                valid=False,
                payload_quality=quality,
                cargo_mass_kg=mass,
                cargo_cg_offset_m=cg,
                lock_state=lock_state,
                lock_valid=lock_valid,
                actuator_feedback=actuator_feedback,
                safe_arm_state=safe_arm_state,
                warnings=("payload_data_invalid",),
                release_inhibit_flags=("payload_data_invalid",),
                critical_faults=(),
                degraded_faults=("payload_data_invalid",),
            )

        critical_faults: list[str] = []
        degraded_faults: list[str] = []
        if not lock_valid or lock_state != "LOCKED":
            critical_faults.append("cargo_lock_invalid")
        if actuator_feedback in {"FAULT", "UNKNOWN"}:
            critical_faults.append("cargo_actuator_fault")
        if safe_arm_state == "FAULT":
            critical_faults.append("safe_arm_fault")
        if mass <= self.config.min_cargo_mass_kg or mass > self.config.max_cargo_mass_kg:
            degraded_faults.append("cargo_mass_out_of_limits")
        if abs(cg) > self.config.max_cg_offset_m:
            degraded_faults.append("cargo_cg_out_of_limits")
        if quality < self.config.min_payload_quality:
            degraded_faults.append("payload_quality_low")

        warnings: list[str] = []
        warnings.extend(critical_faults)
        warnings.extend(degraded_faults)
        if safe_arm_state != "ARMED":
            warnings.append("safe_arm_not_armed")
        warnings_tuple = tuple(dict.fromkeys(warnings))
        return PayloadStatus(
            valid=True,
            payload_quality=quality,
            cargo_mass_kg=mass,
            cargo_cg_offset_m=cg,
            lock_state=lock_state,
            lock_valid=lock_valid,
            actuator_feedback=actuator_feedback,
            safe_arm_state=safe_arm_state,
            warnings=warnings_tuple,
            release_inhibit_flags=warnings_tuple,
            critical_faults=tuple(dict.fromkeys(critical_faults)),
            degraded_faults=tuple(dict.fromkeys(degraded_faults)),
        )
