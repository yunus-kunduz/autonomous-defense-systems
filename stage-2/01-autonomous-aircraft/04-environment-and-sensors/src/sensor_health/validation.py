"""Sensor acquisition validation: freshness, range/rate, freeze, and plausibility.

Invalid, stale, missing, frozen, saturated, or out-of-range data never appears
as a valid value to downstream consumers. Each rejected sample returns a
fail-closed :class:`SensorStatus` with explicit fault codes.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from numbers import Real
from typing import Any

from .models import EARTH_RADIUS_M, SensorReading, SensorSpec, latlon_horizontal_distance_m

RTK_STATUSES = {"NONE", "SINGLE", "FLOAT", "FIXED", "INVALID"}
OCCUPANCY_STATES = {"CLEAR", "OCCUPIED", "UNKNOWN"}
LOCK_STATES = {"LOCKED", "UNLOCKED", "UNKNOWN", "FAULT"}
ACTUATOR_FEEDBACK_STATES = {"LOCKED", "RELEASED", "MOVING", "FAULT", "UNKNOWN"}
SAFE_ARM_STATES = {"SAFE_LOCKED", "ARMED", "INHIBITED", "FAULT"}


@dataclass(frozen=True)
class SensorStatus:
    """Validated sensor output with freshness and fault flags."""

    sensor: str
    valid: bool
    fresh: bool
    age_s: float
    value: dict[str, Any] | None
    faults: tuple[str, ...]
    last_valid_time_s: float | None = None


def _number(values: Mapping[str, Any], key: str, errors: list[str]) -> float | None:
    if key not in values:
        errors.append("MISSING_SIGNAL")
        return None
    raw = values[key]
    if isinstance(raw, bool) or not isinstance(raw, Real):
        errors.append("INVALID_VALUE")
        return None
    number = float(raw)
    if not math.isfinite(number):
        errors.append("INVALID_VALUE")
        return None
    return number


def _integer(values: Mapping[str, Any], key: str, errors: list[str]) -> int | None:
    number = _number(values, key, errors)
    if number is None:
        return None
    if not float(number).is_integer():
        errors.append("INVALID_VALUE")
        return None
    return int(number)


def _boolean(values: Mapping[str, Any], key: str, errors: list[str]) -> bool | None:
    if key not in values:
        errors.append("MISSING_SIGNAL")
        return None
    raw = values[key]
    if not isinstance(raw, bool):
        errors.append("INVALID_VALUE")
        return None
    return raw


def _string(values: Mapping[str, Any], key: str, errors: list[str]) -> str | None:
    if key not in values:
        errors.append("MISSING_SIGNAL")
        return None
    raw = values[key]
    if not isinstance(raw, str):
        errors.append("INVALID_VALUE")
        return None
    return raw


def _vector3(
    values: Mapping[str, Any], key: str, errors: list[str]
) -> tuple[float, float, float] | None:
    if key not in values:
        errors.append("MISSING_SIGNAL")
        return None
    raw = values[key]
    if not isinstance(raw, (tuple, list)) or len(raw) != 3:
        errors.append("INVALID_VALUE")
        return None
    components: list[float] = []
    for item in raw:
        if isinstance(item, bool) or not isinstance(item, Real):
            errors.append("INVALID_VALUE")
            return None
        number = float(item)
        if not math.isfinite(number):
            errors.append("INVALID_VALUE")
            return None
        components.append(number)
    return (components[0], components[1], components[2])


def _check_range(value: float | None, low: float, high: float, errors: list[str]) -> None:
    if value is not None and not (low <= value <= high):
        errors.append("OUT_OF_RANGE")


def _check_enum(values: Mapping[str, Any], key: str, allowed: set[str], errors: list[str]) -> None:
    raw = _string(values, key, errors)
    if raw is not None and raw not in allowed:
        errors.append("INVALID_ENUM")


def _horizontal_offset_m(
    ref_lat_deg: float, ref_lon_deg: float, lat_deg: float, lon_deg: float
) -> tuple[float, float]:
    """North/east offset in metres from a reference geodetic point."""

    mean_lat = math.radians(0.5 * (ref_lat_deg + lat_deg))
    north = math.radians(lat_deg - ref_lat_deg) * EARTH_RADIUS_M
    east = math.radians(lon_deg - ref_lon_deg) * EARTH_RADIUS_M * math.cos(mean_lat)
    return north, east


def validate_sensor_values(sensor: str, values: Mapping[str, Any]) -> tuple[str, ...]:
    """Validate signal types, ranges, rates, and plausibility for one sensor."""

    errors: list[str] = []
    if sensor == "imu":
        force = _vector3(values, "specific_force_mps2", errors)
        rate = _vector3(values, "angular_rate_rps", errors)
        if force is not None and any(abs(component) > 200.0 for component in force):
            errors.append("OUT_OF_RANGE")
        if rate is not None and any(abs(component) > 20.0 for component in rate):
            errors.append("OUT_OF_RANGE")
    elif sensor == "gnss":
        _check_range(_number(values, "lat_deg", errors), -90.0, 90.0, errors)
        _check_range(_number(values, "lon_deg", errors), -180.0, 180.0, errors)
        _check_range(_number(values, "alt_m", errors), -500.0, 15000.0, errors)
        velocity = _vector3(values, "vel_ned_mps", errors)
        if velocity is not None and any(abs(component) > 100.0 for component in velocity):
            errors.append("OUT_OF_RANGE")
        _check_range(_number(values, "horizontal_accuracy_m", errors), 0.0, 100.0, errors)
        _check_enum(values, "rtk_status", RTK_STATUSES, errors)
    elif sensor == "baro":
        _check_range(_number(values, "altitude_m", errors), -500.0, 15000.0, errors)
    elif sensor == "pitot":
        _check_range(_number(values, "airspeed_mps", errors), 0.0, 80.0, errors)
    elif sensor == "mag":
        field = _vector3(values, "field_uT", errors)
        if field is not None:
            if any(abs(component) > 1000.0 for component in field):
                errors.append("OUT_OF_RANGE")
            norm = math.sqrt(sum(component * component for component in field))
            if not (20.0 <= norm <= 100.0):
                errors.append("MAG_INTERFERENCE")
    elif sensor == "camera":
        _boolean(values, "marker_present", errors)
        _string(values, "marker_id", errors)
        _check_range(_number(values, "marker_quality", errors), 0.0, 1.0, errors)
        if "frame_valid" in values:
            _boolean(values, "frame_valid", errors)
        if "frame_counter" in values:
            _check_range(_integer(values, "frame_counter", errors), 0.0, 1.0e9, errors)
    elif sensor == "lidar":
        _check_enum(values, "occupancy", OCCUPANCY_STATES, errors)
        _check_range(_number(values, "min_range_m", errors), 0.0, 200.0, errors)
        _check_range(_number(values, "quality", errors), 0.0, 1.0, errors)
        _check_range(_integer(values, "obstacle_count", errors), 0.0, 1000.0, errors)
    elif sensor == "radar":
        _check_range(_number(values, "wind_mps", errors), 0.0, 50.0, errors)
        _check_range(_number(values, "precipitation_mm_h", errors), 0.0, 200.0, errors)
        _check_range(_number(values, "obstacle_range_m", errors), 0.0, 5000.0, errors)
        _check_range(_number(values, "quality", errors), 0.0, 1.0, errors)
    elif sensor == "adsb":
        count = _integer(values, "traffic_count", errors)
        _check_range(count, 0.0, 100.0, errors)
        raw_ids = values.get("track_ids")
        if not isinstance(raw_ids, (tuple, list)) or not all(
            isinstance(item, str) for item in raw_ids
        ):
            errors.append("INVALID_VALUE")
        else:
            ids = [str(item) for item in raw_ids]
            if count is not None and len(ids) != count:
                errors.append("INVALID_VALUE")
            if len(set(ids)) != len(ids):
                errors.append("DUPLICATE_TRACK")
        _check_range(_number(values, "nearest_range_m", errors), 0.0, 100000.0, errors)
        _check_range(_number(values, "quality", errors), 0.0, 1.0, errors)
    elif sensor == "payload":
        _check_range(_number(values, "payload_quality", errors), 0.0, 1.0, errors)
        _check_range(_number(values, "cargo_mass_kg", errors), 0.0, 50.0, errors)
        _check_range(_number(values, "cargo_cg_offset_m", errors), -1.0, 1.0, errors)
        _check_enum(values, "lock_state", LOCK_STATES, errors)
        _boolean(values, "lock_valid", errors)
        _check_enum(values, "actuator_feedback", ACTUATOR_FEEDBACK_STATES, errors)
        _check_enum(values, "safe_arm_state", SAFE_ARM_STATES, errors)
    else:
        errors.append("UNKNOWN_SENSOR")
    return tuple(dict.fromkeys(errors))


class SensorValidator:
    """Per-sensor acquisition layer implementing SWR-SEN-001 and SAF-002.

    A position source with ``max_position_jump_m`` keeps rejecting a single
    implausible jump, but re-anchors once the new position is sustained
    (``REACQUIRE_SAMPLES`` consecutive consistent samples) and either internally
    consistent with the reported horizontal velocity (bounded acceleration
    allowance) or older than the bounded ``REACQUIRE_WINDOW_S`` reference.
    Within that window a sustained spoof that contradicts the velocity output
    stays rejected.
    """

    REACQUIRE_SAMPLES = 5
    REACQUIRE_WINDOW_S = 5.0
    REACQUIRE_ACCEL_BOUND_MPS2 = 5.0

    def __init__(self, spec: SensorSpec) -> None:
        self.spec = spec
        self._last_valid_time_s: float | None = None
        self._last_valid_values: dict[str, Any] | None = None
        self._last_checked_values: dict[str, Any] | None = None
        self._unchanged_since_s: float | None = None
        self._last_position: tuple[float, float] | None = None
        self._last_position_time_s: float | None = None
        self._reacquire_candidate: tuple[float, float] | None = None
        self._reacquire_count = 0

    def _invalid(
        self, faults: Sequence[str], *, age_s: float = 0.0, fresh: bool = False
    ) -> SensorStatus:
        return SensorStatus(
            sensor=self.spec.name,
            valid=False,
            fresh=fresh,
            age_s=float(age_s),
            value=None,
            faults=tuple(dict.fromkeys(faults)),
            last_valid_time_s=self._last_valid_time_s,
        )

    def _position_reacquired(
        self, reading: SensorReading, lat: float, lon: float, timestamp: float, max_jump_m: float
    ) -> bool:
        """Track a sustained new position and allow re-anchoring once it is credible."""

        candidate = (lat, lon)
        if self._reacquire_candidate is None:
            self._reacquire_candidate = candidate
            self._reacquire_count = 1
            return False
        drift = latlon_horizontal_distance_m(
            self._reacquire_candidate[0], self._reacquire_candidate[1], lat, lon
        )
        if not math.isfinite(drift) or drift > max_jump_m:
            self._reacquire_candidate = candidate
            self._reacquire_count = 1
            return False
        self._reacquire_candidate = candidate
        self._reacquire_count += 1
        if self._reacquire_count < self.REACQUIRE_SAMPLES:
            return False
        assert self._last_position_time_s is not None
        if timestamp - self._last_position_time_s >= self.REACQUIRE_WINDOW_S:
            return True
        return self._velocity_consistent(reading, lat, lon, timestamp, max_jump_m)

    def _velocity_consistent(
        self, reading: SensorReading, lat: float, lon: float, timestamp: float, max_jump_m: float
    ) -> bool:
        """Check the jumped displacement against the reported horizontal velocity.

        Without a velocity signal the sustained-position criterion is all that
        can be checked; with one, the displacement since the last accepted
        position must be explainable by the reported velocity plus a bounded
        acceleration allowance. A spoof that shifts position while velocity
        stays nominal therefore never re-anchors.
        """

        raw = reading.values.get("vel_ned_mps")
        if not isinstance(raw, (tuple, list)) or len(raw) < 2:
            return True
        try:
            velocity_north = float(raw[0])
            velocity_east = float(raw[1])
        except (TypeError, ValueError):
            return False
        if not (math.isfinite(velocity_north) and math.isfinite(velocity_east)):
            return False
        if self._last_position is None or self._last_position_time_s is None:
            return False
        elapsed = timestamp - self._last_position_time_s
        if elapsed <= 0.0:
            return False
        north, east = _horizontal_offset_m(self._last_position[0], self._last_position[1], lat, lon)
        deviation = math.hypot(north - velocity_north * elapsed, east - velocity_east * elapsed)
        tolerance = max_jump_m + 0.5 * self.REACQUIRE_ACCEL_BOUND_MPS2 * elapsed * elapsed
        return deviation <= tolerance

    def validate(self, reading: SensorReading | None, now_s: float) -> SensorStatus:
        """Validate a raw reading or missing sample at monotonic time ``now_s``."""

        if not math.isfinite(now_s) or now_s < 0.0:
            raise ValueError("now_s must be finite and non-negative")

        if reading is None:
            if self._last_valid_time_s is None or self._last_valid_values is None:
                return self._invalid(("MISSING",))
            age = max(now_s - self._last_valid_time_s, 0.0)
            if age <= self.spec.timeout_s:
                # Held data is never fresh: only a new sample may count as
                # healthy, so held data cannot clear a latched fault.
                return SensorStatus(
                    sensor=self.spec.name,
                    valid=True,
                    fresh=False,
                    age_s=age,
                    value=dict(self._last_valid_values),
                    faults=(),
                    last_valid_time_s=self._last_valid_time_s,
                )
            return self._invalid(("STALE_TIMEOUT",), age_s=age)

        if reading.sensor != self.spec.name:
            return self._invalid(("SENSOR_NAME_MISMATCH",))

        timestamp = reading.timestamp_s
        if not math.isfinite(timestamp):
            return self._invalid(("INVALID_TIMESTAMP",))
        if timestamp > now_s + 1.0e-6:
            return self._invalid(("FUTURE_TIMESTAMP",))
        age = max(now_s - timestamp, 0.0)
        if age > self.spec.timeout_s:
            return self._invalid(("STALE_TIMESTAMP",), age_s=age)

        if not reading.valid:
            return self._invalid((reading.source_fault or "SENSOR_INVALID",), age_s=age)

        range_errors = validate_sensor_values(self.spec.name, reading.values)
        if range_errors:
            faults = list(range_errors)
            if reading.source_fault:
                faults.append(reading.source_fault)
            return self._invalid(faults, age_s=age)

        if self.spec.max_position_jump_m is not None:
            lat = float(reading.values["lat_deg"])
            lon = float(reading.values["lon_deg"])
            if self._last_position is not None:
                jump = latlon_horizontal_distance_m(
                    self._last_position[0], self._last_position[1], lat, lon
                )
                if (
                    not math.isfinite(jump) or jump > self.spec.max_position_jump_m
                ) and not self._position_reacquired(
                    reading, lat, lon, timestamp, self.spec.max_position_jump_m
                ):
                    return self._invalid(("GNSS_POSITION_JUMP",), age_s=age)

        current_values = dict(reading.values)
        if self._last_checked_values is not None and current_values == self._last_checked_values:
            if self._unchanged_since_s is not None and (
                now_s - self._unchanged_since_s >= self.spec.stuck_threshold_s
            ):
                return self._invalid(("STUCK",), age_s=age)
        else:
            self._last_checked_values = dict(current_values)
            self._unchanged_since_s = now_s

        if self.spec.max_position_jump_m is not None:
            self._last_position = (
                float(current_values["lat_deg"]),
                float(current_values["lon_deg"]),
            )
            self._last_position_time_s = timestamp
            self._reacquire_candidate = None
            self._reacquire_count = 0
        self._last_valid_time_s = timestamp
        self._last_valid_values = dict(current_values)
        return SensorStatus(
            sensor=self.spec.name,
            valid=True,
            fresh=True,
            age_s=age,
            value=dict(current_values),
            faults=(),
            last_valid_time_s=timestamp,
        )
