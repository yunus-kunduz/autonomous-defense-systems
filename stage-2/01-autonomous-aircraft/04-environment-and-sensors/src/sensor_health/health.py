"""Sensor, actuator, structural, and payload health aggregation.

The monitor classifies faults, isolates invalid sources, latches faults through a
configurable recovery debounce, and publishes explicit degraded modes. It never
issues commands; consumers such as P3/P7 gate their own outputs from health flags.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from .models import DEFAULT_SENSOR_SPECS, Criticality, SensorSpec
from .validation import SensorStatus

ACTUATOR_CRITICAL_FAULTS = {"ACTUATOR_OVERCURRENT_JAM", "ACTUATOR_TRACKING_FAULT"}
STRUCTURAL_CRITICAL_FAULTS = {"STRUCTURAL_VIBRATION_HIGH"}
PAYLOAD_CRITICAL_FAULTS = {"cargo_lock_invalid", "cargo_actuator_fault", "safe_arm_fault"}

SENSOR_DEGRADED_MODE = {
    "imu": "IMU_DEGRADED",
    "gnss": "GNSS_DENIED",
    "baro": "AIRDATA_DEGRADED",
    "pitot": "AIRDATA_DEGRADED",
    "mag": "HEADING_DEGRADED",
    "camera": "VISUAL_DEGRADED",
    "lidar": "OCCUPANCY_DEGRADED",
    "radar": "WEATHER_RADAR_DEGRADED",
    "adsb": "TRAFFIC_DEGRADED",
    "payload": "PAYLOAD_DEGRADED",
}


@dataclass(frozen=True)
class HealthReport:
    """Health output aligned with the ICD ``IF-HEALTH`` intent."""

    overall: str  # NOMINAL, DEGRADED, CRITICAL, INVALID
    sensor_faults: dict[str, tuple[str, ...]]
    actuator_faults: tuple[str, ...]
    structural_faults: tuple[str, ...]
    payload_faults: tuple[str, ...]
    active_faults: tuple[str, ...]
    new_faults: tuple[str, ...]
    cleared_faults: tuple[str, ...]
    invalid_sensors: tuple[str, ...]
    degraded_modes: tuple[str, ...]

    @property
    def critical(self) -> bool:
        return self.overall in {"CRITICAL", "INVALID"}

    @property
    def health_ok_for_release(self) -> bool:
        """True when no critical/invalid health fault is active.

        This is a status output only. Release authorisation remains exclusively
        in the civil cargo-release gate (P3/ADR-0002); P4 never commands release.
        """

        return not self.critical


class HealthMonitor:
    """Fault classification, isolation, recovery debounce, and mode reporting."""

    def __init__(
        self,
        specs: Mapping[str, SensorSpec] | None = None,
        recovery_samples: int = 3,
    ) -> None:
        self.specs: dict[str, SensorSpec] = dict(specs or DEFAULT_SENSOR_SPECS)
        self.recovery_samples = max(1, int(recovery_samples))
        self._latched_faults: dict[str, tuple[str, ...]] = {}
        self._healthy_counts: dict[str, int] = {name: 0 for name in self.specs}
        self._previous_active: set[str] = set()

    def update(
        self,
        statuses: Mapping[str, SensorStatus],
        actuator_faults: Sequence[str] = (),
        structural_faults: Sequence[str] = (),
        payload_faults: Sequence[str] = (),
    ) -> HealthReport:
        for name, spec in self.specs.items():
            status = statuses.get(name)
            if status is None or not status.valid or status.faults:
                faults = status.faults if status is not None and status.faults else ("MISSING",)
                self._latched_faults[name] = tuple(dict.fromkeys(faults))
                self._healthy_counts[name] = 0
                continue
            if name in self._latched_faults:
                if not status.fresh:
                    # Held/stale data never counts as recovery: only a fresh
                    # valid sample may clear a latched fault.
                    self._healthy_counts[name] = 0
                    continue
                self._healthy_counts[name] += 1
                if self._healthy_counts[name] >= self.recovery_samples:
                    del self._latched_faults[name]
                    self._healthy_counts[name] = 0
            else:
                self._healthy_counts[name] = 0

        actuator_tuple = tuple(dict.fromkeys(actuator_faults))
        structural_tuple = tuple(dict.fromkeys(structural_faults))
        payload_tuple = tuple(dict.fromkeys(payload_faults))

        critical = False
        degraded = False
        degraded_modes: set[str] = set()
        sensor_faults: dict[str, tuple[str, ...]] = {}
        for name in sorted(self._latched_faults):
            faults = self._latched_faults[name]
            sensor_faults[name] = faults
            spec = self.specs[name]
            if spec.criticality is Criticality.CRITICAL:
                critical = True
            else:
                degraded = True
            degraded_modes.add(SENSOR_DEGRADED_MODE.get(name, f"{name.upper()}_DEGRADED"))

        for fault in actuator_tuple:
            if fault in ACTUATOR_CRITICAL_FAULTS:
                critical = True
            else:
                degraded = True
            degraded_modes.add("ACTUATOR_DEGRADED")
        for fault in structural_tuple:
            if fault in STRUCTURAL_CRITICAL_FAULTS:
                critical = True
            else:
                degraded = True
            degraded_modes.add("STRUCTURAL_DEGRADED")
        for fault in payload_tuple:
            if fault in PAYLOAD_CRITICAL_FAULTS:
                critical = True
            else:
                degraded = True
            degraded_modes.add("PAYLOAD_DEGRADED")

        active: set[str] = set()
        for name, faults in sensor_faults.items():
            for fault in faults:
                active.add(f"{name}:{fault}")
        active.update(f"actuator:{fault}" for fault in actuator_tuple)
        active.update(f"structural:{fault}" for fault in structural_tuple)
        active.update(f"payload:{fault}" for fault in payload_tuple)

        if critical:
            overall = "CRITICAL"
        elif degraded:
            overall = "DEGRADED"
        else:
            overall = "NOMINAL"

        new_faults = tuple(sorted(active - self._previous_active))
        cleared_faults = tuple(sorted(self._previous_active - active))
        self._previous_active = set(active)

        return HealthReport(
            overall=overall,
            sensor_faults=sensor_faults,
            actuator_faults=actuator_tuple,
            structural_faults=structural_tuple,
            payload_faults=payload_tuple,
            active_faults=tuple(sorted(active)),
            new_faults=new_faults,
            cleared_faults=cleared_faults,
            invalid_sensors=tuple(sorted(sensor_faults)),
            degraded_modes=tuple(sorted(degraded_modes)),
        )
