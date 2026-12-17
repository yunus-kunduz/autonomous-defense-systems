"""Deterministic sensor models, fault schedules, and civil payload telemetry.

All models are reference/simulation models for the unarmed civil hybrid VTOL
baseline. They generate timestamped measurements with seeded Gaussian noise and
support deterministic fault injection through :class:`FaultEvent` descriptions.
No model in this module contains a weapon, effector, targeting, or firing path.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace
from enum import Enum
from typing import Any

import numpy as np

EARTH_RADIUS_M = 6_371_000.0
GRAVITY_MPS2 = 9.80665


class Criticality(str, Enum):
    """Health criticality assigned to a sensor source if it becomes invalid."""

    CRITICAL = "CRITICAL"
    DEGRADED = "DEGRADED"


@dataclass(frozen=True)
class SensorSpec:
    """Acquisition timeout, criticality, and validation metadata for one sensor."""

    name: str
    timeout_s: float
    criticality: Criticality
    primary_signal: str
    stuck_threshold_s: float = 0.25
    max_position_jump_m: float | None = None


DEFAULT_SENSOR_SPECS: dict[str, SensorSpec] = {
    "imu": SensorSpec("imu", 0.05, Criticality.CRITICAL, "specific_force_mps2"),
    "gnss": SensorSpec(
        "gnss",
        0.20,
        Criticality.DEGRADED,
        "lat_deg",
        max_position_jump_m=20.0,
    ),
    "baro": SensorSpec("baro", 0.10, Criticality.DEGRADED, "altitude_m"),
    "pitot": SensorSpec("pitot", 0.10, Criticality.CRITICAL, "airspeed_mps"),
    "mag": SensorSpec("mag", 0.10, Criticality.DEGRADED, "field_uT"),
    "camera": SensorSpec("camera", 0.15, Criticality.DEGRADED, "marker_quality"),
    "lidar": SensorSpec("lidar", 0.15, Criticality.DEGRADED, "min_range_m"),
    "radar": SensorSpec("radar", 0.30, Criticality.DEGRADED, "wind_mps"),
    "adsb": SensorSpec("adsb", 0.50, Criticality.DEGRADED, "nearest_range_m"),
    "payload": SensorSpec("payload", 0.30, Criticality.DEGRADED, "cargo_mass_kg"),
}


class FaultKind(str, Enum):
    """Fault-injection transformations supported by the P4 reference models."""

    DROPOUT = "DROPOUT"
    STALE_TIMESTAMP = "STALE_TIMESTAMP"
    STUCK = "STUCK"
    OUT_OF_RANGE = "OUT_OF_RANGE"
    SATURATION = "SATURATION"
    BIAS_STEP = "BIAS_STEP"
    DRIFT = "DRIFT"
    SPOOF = "SPOOF"
    RTK_DEGRADED = "RTK_DEGRADED"
    LOW_QUALITY = "LOW_QUALITY"
    WRONG_MARKER = "WRONG_MARKER"
    OCCUPIED = "OCCUPIED"
    INTERFERENCE = "INTERFERENCE"
    DUPLICATE_TRACK = "DUPLICATE_TRACK"
    LOCK_FAULT = "LOCK_FAULT"
    ACTUATOR_FAULT = "ACTUATOR_FAULT"
    SAFE_ARM_FAULT = "SAFE_ARM_FAULT"
    MASS_OUT_OF_LIMITS = "MASS_OUT_OF_LIMITS"
    CG_OUT_OF_LIMITS = "CG_OUT_OF_LIMITS"


@dataclass(frozen=True)
class FaultEvent:
    """One deterministic sensor fault window [start_s, end_s)."""

    sensor: str
    kind: FaultKind
    start_s: float
    end_s: float
    magnitude: float = 0.0
    text_value: str = ""
    fault_id: str = ""

    def __post_init__(self) -> None:
        if self.start_s < 0.0:
            raise ValueError("Fault start_s must be non-negative")
        if self.end_s <= self.start_s:
            raise ValueError("Fault end_s must be greater than start_s")
        if self.sensor not in DEFAULT_SENSOR_SPECS:
            raise ValueError(f"Unknown sensor in fault event: {self.sensor}")

    def active(self, time_s: float) -> bool:
        return self.start_s <= time_s < self.end_s


class FaultSchedule:
    """Deterministic time-windowed sensor fault injector; no overlap per sensor."""

    def __init__(self, events: Sequence[FaultEvent] = ()) -> None:
        ordered = tuple(sorted(events, key=lambda item: (item.start_s, item.sensor, item.kind)))
        by_sensor: dict[str, list[FaultEvent]] = {}
        for event in ordered:
            previous = by_sensor.setdefault(event.sensor, [])
            for existing in previous:
                if event.start_s < existing.end_s and existing.start_s < event.end_s:
                    raise ValueError(
                        f"Overlapping fault windows for sensor '{event.sensor}': "
                        f"{existing.kind.value} and {event.kind.value}"
                    )
            previous.append(event)
        self._events = ordered

    @property
    def events(self) -> tuple[FaultEvent, ...]:
        return self._events

    def active_fault(self, sensor: str, time_s: float) -> FaultEvent | None:
        for event in self._events:
            if event.sensor == sensor and event.active(time_s):
                return event
        return None


@dataclass(frozen=True)
class SensorReading:
    """Raw sensor output before validity/range/freshness checking."""

    sensor: str
    timestamp_s: float
    valid: bool = True
    values: dict[str, Any] = field(default_factory=dict)
    source_fault: str | None = None


def _latlon_offset(
    ref_lat_deg: float, ref_lon_deg: float, north_m: float, east_m: float
) -> tuple[float, float]:
    """Small-distance tangent-plane offset from a reference geodetic point."""

    d_lat = float(np.degrees(north_m / EARTH_RADIUS_M))
    cos_lat = max(np.cos(np.radians(ref_lat_deg)), 1e-6)
    d_lon = float(np.degrees(east_m / (EARTH_RADIUS_M * cos_lat)))
    return ref_lat_deg + d_lat, ref_lon_deg + d_lon


def latlon_horizontal_distance_m(
    ref_lat_deg: float, ref_lon_deg: float, lat_deg: float, lon_deg: float
) -> float:
    """Equirectangular horizontal distance in metres for short drop-zone baselines."""

    if not all(np.isfinite(v) for v in (ref_lat_deg, ref_lon_deg, lat_deg, lon_deg)):
        return float("nan")
    mean_lat = np.radians(0.5 * (ref_lat_deg + lat_deg))
    north = np.radians(lat_deg - ref_lat_deg) * EARTH_RADIUS_M
    east = np.radians(lon_deg - ref_lon_deg) * EARTH_RADIUS_M * np.cos(mean_lat)
    return float(np.hypot(north, east))


def _coerce_signal_value(old: Any, value: float) -> Any:
    if isinstance(old, (tuple, list)):
        return tuple(float(value) for _ in old)
    if isinstance(old, (int, float)) and not isinstance(old, bool):
        return float(value)
    return float(value)


def _add_to_signal(old: Any, delta: float) -> Any:
    if isinstance(old, (tuple, list)):
        if not old:
            return (float(delta),)
        return (float(old[0]) + float(delta),) + tuple(float(item) for item in old[1:])
    if isinstance(old, (int, float)) and not isinstance(old, bool):
        return float(old) + float(delta)
    return float(delta)


class SensorBase(ABC):
    """Base deterministic sensor: nominal noise process plus fault transformations."""

    def __init__(self, spec: SensorSpec, seed: int) -> None:
        self.spec = spec
        self.rng = np.random.default_rng(seed)
        self._last_reading: SensorReading | None = None

    @abstractmethod
    def _nominal(self, time_s: float) -> SensorReading:
        """Generate a fault-free reading at ``time_s``."""

    def _apply_fault(
        self, reading: SensorReading, fault: FaultEvent, time_s: float
    ) -> SensorReading | None:
        kind = fault.kind
        if kind is FaultKind.STALE_TIMESTAMP:
            offset = fault.magnitude if fault.magnitude > 0.0 else 3.0 * self.spec.timeout_s
            return replace(reading, timestamp_s=time_s - offset, source_fault=kind.value)
        if kind in (FaultKind.OUT_OF_RANGE, FaultKind.SATURATION):
            signal = fault.text_value or self.spec.primary_signal
            value = fault.magnitude if fault.magnitude != 0.0 else 1.0e6
            values = dict(reading.values)
            values[signal] = _coerce_signal_value(values.get(signal), value)
            return replace(reading, values=values, source_fault=kind.value)
        if kind in (FaultKind.BIAS_STEP, FaultKind.DRIFT, FaultKind.INTERFERENCE):
            delta = float(fault.magnitude)
            if kind is FaultKind.DRIFT:
                delta *= max(time_s - fault.start_s, 0.0)
            signal = fault.text_value or self.spec.primary_signal
            values = dict(reading.values)
            values[signal] = _add_to_signal(values.get(signal), delta)
            return replace(reading, values=values, source_fault=kind.value)
        if kind is FaultKind.LOW_QUALITY:
            values = dict(reading.values)
            target = next(
                (key for key in ("marker_quality", "quality", "payload_quality") if key in values),
                None,
            )
            if target is None:
                return reading
            quality = fault.magnitude if fault.magnitude > 0.0 else 0.30
            values[target] = float(np.clip(quality, 0.0, 1.0))
            return replace(reading, values=values, source_fault=kind.value)
        if kind is FaultKind.WRONG_MARKER:
            values = dict(reading.values)
            values["marker_present"] = True
            values["marker_id"] = fault.text_value or "FIDUCIAL-99"
            return replace(reading, values=values, source_fault=kind.value)
        if kind is FaultKind.OCCUPIED:
            values = dict(reading.values)
            values["occupancy"] = fault.text_value or "OCCUPIED"
            if "obstacle_count" in values:
                values["obstacle_count"] = max(
                    1, int(fault.magnitude) if fault.magnitude > 0.0 else 3
                )
            if "min_range_m" in values:
                values["min_range_m"] = 8.0
            return replace(reading, values=values, source_fault=kind.value)
        if kind is FaultKind.RTK_DEGRADED:
            values = dict(reading.values)
            values["rtk_status"] = fault.text_value or "FLOAT"
            return replace(reading, values=values, source_fault=kind.value)
        if kind is FaultKind.DUPLICATE_TRACK:
            values = dict(reading.values)
            ids = values.get("track_ids")
            if isinstance(ids, (tuple, list)) and ids:
                duplicate = (str(ids[0]), str(ids[0]))
            else:
                duplicate = ("SPOOF-TRACK", "SPOOF-TRACK")
            values["track_ids"] = duplicate
            values["traffic_count"] = len(duplicate)
            return replace(reading, values=values, source_fault=kind.value)
        return reading

    def sample(self, time_s: float, fault: FaultEvent | None = None) -> SensorReading | None:
        """Return a reading or ``None`` for a dropout at ``time_s``."""

        if fault is not None and fault.active(time_s) and fault.sensor == self.spec.name:
            if fault.kind is FaultKind.DROPOUT:
                return None
            if fault.kind is FaultKind.STUCK:
                if self._last_reading is None:
                    return None
                stuck = replace(self._last_reading, timestamp_s=time_s, source_fault="STUCK")
                self._last_reading = stuck
                return stuck
            nominal = self._nominal(time_s)
            reading = self._apply_fault(nominal, fault, time_s)
            if reading is None:
                return None
            self._last_reading = reading
            return reading
        reading = self._nominal(time_s)
        self._last_reading = reading
        return reading


class ImuSensor(SensorBase):
    """Body-axis specific force and angular-rate model."""

    def __init__(self, seed: int) -> None:
        super().__init__(DEFAULT_SENSOR_SPECS["imu"], seed)

    def _nominal(self, time_s: float) -> SensorReading:
        noise = self.rng.normal(0.0, 0.12, size=3)
        rate_noise = self.rng.normal(0.0, 0.002, size=3)
        force = (
            float(noise[0]),
            float(noise[1]),
            -GRAVITY_MPS2 + float(noise[2]),
        )
        rate = (float(rate_noise[0]), float(rate_noise[1]), float(rate_noise[2]))
        return SensorReading(
            sensor="imu",
            timestamp_s=time_s,
            values={"specific_force_mps2": force, "angular_rate_rps": rate},
        )


class GnssSensor(SensorBase):
    """GNSS/RTK position, velocity, and fix-status model around a configured site."""

    def __init__(
        self,
        seed: int,
        reference_lat_deg: float = 39.9250,
        reference_lon_deg: float = 32.8369,
        north_m: float = 4.0,
        east_m: float = 2.0,
        altitude_m: float = 50.0,
    ) -> None:
        super().__init__(DEFAULT_SENSOR_SPECS["gnss"], seed)
        self.reference_lat_deg = reference_lat_deg
        self.reference_lon_deg = reference_lon_deg
        self.north_m = north_m
        self.east_m = east_m
        self.altitude_m = altitude_m

    def _nominal(self, time_s: float) -> SensorReading:
        north = self.north_m + float(self.rng.normal(0.0, 0.015))
        east = self.east_m + float(self.rng.normal(0.0, 0.015))
        lat, lon = _latlon_offset(self.reference_lat_deg, self.reference_lon_deg, north, east)
        alt = self.altitude_m + float(self.rng.normal(0.0, 0.03))
        vel_noise = self.rng.normal(0.0, 0.02, size=3)
        return SensorReading(
            sensor="gnss",
            timestamp_s=time_s,
            values={
                "lat_deg": lat,
                "lon_deg": lon,
                "alt_m": alt,
                "vel_ned_mps": (
                    float(vel_noise[0]),
                    float(vel_noise[1]),
                    float(vel_noise[2]),
                ),
                "rtk_status": "FIXED",
                "horizontal_accuracy_m": 0.02,
            },
        )

    def _apply_fault(
        self, reading: SensorReading, fault: FaultEvent, time_s: float
    ) -> SensorReading | None:
        if fault.kind in (FaultKind.SPOOF, FaultKind.BIAS_STEP, FaultKind.DRIFT):
            base = fault.magnitude if fault.magnitude > 0.0 else 80.0
            if fault.kind is FaultKind.DRIFT:
                north_offset = base * max(time_s - fault.start_s, 0.0)
            else:
                north_offset = base
            values = dict(reading.values)
            lat = float(values["lat_deg"])
            lon = float(values["lon_deg"])
            new_lat, new_lon = _latlon_offset(lat, lon, north_offset, 0.0)
            values["lat_deg"] = new_lat
            values["lon_deg"] = new_lon
            return replace(reading, values=values, source_fault=fault.kind.value)
        return super()._apply_fault(reading, fault, time_s)


class BarometerSensor(SensorBase):
    """Barometric altitude model (mean-sea-level referenced in this baseline)."""

    def __init__(self, seed: int, altitude_m: float = 50.0) -> None:
        super().__init__(DEFAULT_SENSOR_SPECS["baro"], seed)
        self.altitude_m = altitude_m

    def _nominal(self, time_s: float) -> SensorReading:
        altitude = self.altitude_m + float(self.rng.normal(0.0, 0.08))
        return SensorReading(
            sensor="baro",
            timestamp_s=time_s,
            values={"altitude_m": altitude},
        )


class PitotSensor(SensorBase):
    """Pitot/airspeed model at a low-speed hover relief baseline."""

    def __init__(self, seed: int, airspeed_mps: float = 2.0) -> None:
        super().__init__(DEFAULT_SENSOR_SPECS["pitot"], seed)
        self.airspeed_mps = airspeed_mps

    def _nominal(self, time_s: float) -> SensorReading:
        airspeed = max(0.0, self.airspeed_mps + float(self.rng.normal(0.0, 0.03)))
        return SensorReading(
            sensor="pitot",
            timestamp_s=time_s,
            values={"airspeed_mps": airspeed},
        )


class MagnetometerSensor(SensorBase):
    """Earth magnetic-field vector model used for heading monitoring."""

    def __init__(self, seed: int) -> None:
        super().__init__(DEFAULT_SENSOR_SPECS["mag"], seed)

    def _nominal(self, time_s: float) -> SensorReading:
        noise = self.rng.normal(0.0, 0.15, size=3)
        field_uT = (
            22.0 + float(noise[0]),
            -4.0 + float(noise[1]),
            -38.0 + float(noise[2]),
        )
        return SensorReading(
            sensor="mag",
            timestamp_s=time_s,
            values={"field_uT": field_uT},
        )


class CameraSensor(SensorBase):
    """Civil camera fiducial-marker cue model (not a weapon sensor)."""

    def __init__(self, seed: int) -> None:
        super().__init__(DEFAULT_SENSOR_SPECS["camera"], seed)
        self._frame_counter = 0

    def _nominal(self, time_s: float) -> SensorReading:
        quality = float(np.clip(0.96 + self.rng.normal(0.0, 0.01), 0.0, 1.0))
        self._frame_counter += 1
        return SensorReading(
            sensor="camera",
            timestamp_s=time_s,
            values={
                "marker_present": True,
                "marker_id": "FIDUCIAL-7",
                "marker_quality": quality,
                "frame_valid": True,
                "frame_counter": self._frame_counter,
            },
        )


class LidarSensor(SensorBase):
    """LiDAR drop-area occupancy/obstacle scan model."""

    def __init__(self, seed: int) -> None:
        super().__init__(DEFAULT_SENSOR_SPECS["lidar"], seed)

    def _nominal(self, time_s: float) -> SensorReading:
        quality = float(np.clip(0.95 + self.rng.normal(0.0, 0.01), 0.0, 1.0))
        min_range = max(0.0, 60.0 + float(self.rng.normal(0.0, 0.2)))
        return SensorReading(
            sensor="lidar",
            timestamp_s=time_s,
            values={
                "occupancy": "CLEAR",
                "min_range_m": min_range,
                "quality": quality,
                "obstacle_count": 0,
            },
        )


class RadarSensor(SensorBase):
    """Weather/obstacle radar model for wind, precipitation, and obstacle range."""

    def __init__(self, seed: int) -> None:
        super().__init__(DEFAULT_SENSOR_SPECS["radar"], seed)

    def _nominal(self, time_s: float) -> SensorReading:
        wind = max(0.0, 4.0 + float(self.rng.normal(0.0, 0.10)))
        precipitation = max(0.0, float(self.rng.normal(0.0, 0.05)))
        quality = float(np.clip(0.92 + self.rng.normal(0.0, 0.01), 0.0, 1.0))
        return SensorReading(
            sensor="radar",
            timestamp_s=time_s,
            values={
                "wind_mps": wind,
                "precipitation_mm_h": precipitation,
                "obstacle_range_m": 1200.0 + float(self.rng.normal(0.0, 5.0)),
                "quality": quality,
            },
        )


class AdsbSensor(SensorBase):
    """ADS-B/Remote ID traffic-list model with duplicate-ID plausibility support."""

    def __init__(self, seed: int) -> None:
        super().__init__(DEFAULT_SENSOR_SPECS["adsb"], seed)

    def _nominal(self, time_s: float) -> SensorReading:
        quality = float(np.clip(0.95 + self.rng.normal(0.0, 0.01), 0.0, 1.0))
        return SensorReading(
            sensor="adsb",
            timestamp_s=time_s,
            values={
                "traffic_count": 1,
                "track_ids": ("TRAFFIC-001",),
                "nearest_range_m": 3500.0 + float(self.rng.normal(0.0, 5.0)),
                "quality": quality,
            },
        )


class PayloadSensor(SensorBase):
    """Civil payload/cargo-lock/mass-CG/safe-arm status telemetry model."""

    def __init__(self, seed: int, cargo_mass_kg: float = 10.0) -> None:
        super().__init__(DEFAULT_SENSOR_SPECS["payload"], seed)
        self.cargo_mass_kg = cargo_mass_kg

    def _nominal(self, time_s: float) -> SensorReading:
        quality = float(np.clip(0.97 + self.rng.normal(0.0, 0.005), 0.0, 1.0))
        mass = self.cargo_mass_kg + float(self.rng.normal(0.0, 0.01))
        cg = 0.02 + float(self.rng.normal(0.0, 0.001))
        return SensorReading(
            sensor="payload",
            timestamp_s=time_s,
            values={
                "payload_quality": quality,
                "cargo_mass_kg": mass,
                "cargo_cg_offset_m": cg,
                "lock_state": "LOCKED",
                "lock_valid": True,
                "actuator_feedback": "LOCKED",
                "safe_arm_state": "ARMED",
            },
        )

    def _apply_fault(
        self, reading: SensorReading, fault: FaultEvent, time_s: float
    ) -> SensorReading | None:
        values = dict(reading.values)
        if fault.kind is FaultKind.LOCK_FAULT:
            values["lock_state"] = fault.text_value or "FAULT"
            values["lock_valid"] = False
            return replace(reading, values=values, source_fault=fault.kind.value)
        if fault.kind is FaultKind.ACTUATOR_FAULT:
            values["actuator_feedback"] = fault.text_value or "FAULT"
            return replace(reading, values=values, source_fault=fault.kind.value)
        if fault.kind is FaultKind.SAFE_ARM_FAULT:
            values["safe_arm_state"] = fault.text_value or "FAULT"
            return replace(reading, values=values, source_fault=fault.kind.value)
        if fault.kind is FaultKind.MASS_OUT_OF_LIMITS:
            values["cargo_mass_kg"] = fault.magnitude if fault.magnitude > 0.0 else 30.0
            return replace(reading, values=values, source_fault=fault.kind.value)
        if fault.kind is FaultKind.CG_OUT_OF_LIMITS:
            values["cargo_cg_offset_m"] = fault.magnitude if fault.magnitude != 0.0 else 0.40
            return replace(reading, values=values, source_fault=fault.kind.value)
        return super()._apply_fault(reading, fault, time_s)


def default_sensors(seed: int = 20261217) -> dict[str, SensorBase]:
    """Create the ten-sensor suite with deterministic per-sensor streams."""

    factories: list[tuple[str, Callable[[int], SensorBase]]] = [
        ("imu", ImuSensor),
        ("gnss", GnssSensor),
        ("baro", BarometerSensor),
        ("pitot", PitotSensor),
        ("mag", MagnetometerSensor),
        ("camera", CameraSensor),
        ("lidar", LidarSensor),
        ("radar", RadarSensor),
        ("adsb", AdsbSensor),
        ("payload", PayloadSensor),
    ]
    return {
        name: factory(seed + 101 * (index + 1)) for index, (name, factory) in enumerate(factories)
    }
