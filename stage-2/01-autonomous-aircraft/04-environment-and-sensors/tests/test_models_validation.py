"""Sensor models, fault injection, and acquisition validation tests (P4)."""

from __future__ import annotations

import math

import pytest

from sensor_health import (
    DEFAULT_SENSOR_SPECS,
    AdsbSensor,
    BarometerSensor,
    CameraSensor,
    Criticality,
    FaultEvent,
    FaultKind,
    FaultSchedule,
    GnssSensor,
    ImuSensor,
    LidarSensor,
    MagnetometerSensor,
    PayloadSensor,
    PitotSensor,
    SensorReading,
    SensorValidator,
    default_sensors,
    latlon_horizontal_distance_m,
    validate_sensor_values,
)


def test_sensor_suite_is_deterministic_for_same_seed() -> None:
    first = default_sensors(20261217)
    second = default_sensors(20261217)
    for time_s in (0.0, 0.02, 0.04):
        for name in first:
            reading_a = first[name].sample(time_s)
            reading_b = second[name].sample(time_s)
            assert reading_a == reading_b


def test_nominal_sensor_suite_validates_within_icd_ranges() -> None:
    sensors = default_sensors(20261217)
    for name, model in sensors.items():
        reading = model.sample(0.0)
        assert reading is not None
        status = SensorValidator(DEFAULT_SENSOR_SPECS[name]).validate(reading, 0.0)
        assert status.valid, (name, status.faults)
        assert status.fresh and status.value is not None
        assert status.faults == ()
        assert validate_sensor_values(name, reading.values) == ()


def test_imu_dropout_returns_none() -> None:
    model = ImuSensor(3)
    assert model.sample(0.0) is not None
    fault = FaultEvent("imu", FaultKind.DROPOUT, 0.02, 0.1)
    assert model.sample(0.02, fault) is None


def test_stale_timestamp_fault_is_rejected_by_validator() -> None:
    model = BarometerSensor(4)
    validator = SensorValidator(DEFAULT_SENSOR_SPECS["baro"])
    assert validator.validate(model.sample(0.0), 0.0).valid
    fault = FaultEvent("baro", FaultKind.STALE_TIMESTAMP, 0.02, 0.2)
    reading = model.sample(0.02, fault)
    assert reading is not None
    status = validator.validate(reading, 0.02)
    assert not status.valid
    assert "STALE_TIMESTAMP" in status.faults
    assert status.value is None


def test_stuck_fault_freezes_values_with_fresh_timestamp() -> None:
    model = ImuSensor(5)
    nominal = model.sample(0.0)
    assert nominal is not None
    fault = FaultEvent("imu", FaultKind.STUCK, 0.02, 0.2)
    stuck = model.sample(0.02, fault)
    assert stuck is not None
    assert stuck.timestamp_s == pytest.approx(0.02)
    assert stuck.values == nominal.values
    assert stuck.source_fault == "STUCK"


def test_out_of_range_and_saturation_faults_are_rejected() -> None:
    model = ImuSensor(6)
    out_of_range = FaultEvent("imu", FaultKind.OUT_OF_RANGE, 0.0, 0.1, magnitude=500.0)
    reading = model.sample(0.0, out_of_range)
    assert reading is not None
    status = SensorValidator(DEFAULT_SENSOR_SPECS["imu"]).validate(reading, 0.0)
    assert not status.valid
    assert "OUT_OF_RANGE" in status.faults

    saturated = FaultEvent("imu", FaultKind.SATURATION, 0.0, 0.1, magnitude=300.0)
    reading_sat = ImuSensor(6).sample(0.0, saturated)
    assert reading_sat is not None
    status_sat = SensorValidator(DEFAULT_SENSOR_SPECS["imu"]).validate(reading_sat, 0.0)
    assert not status_sat.valid
    assert "SATURATION" in status_sat.faults


def test_bias_step_and_drift_shift_primary_signal() -> None:
    nominal_model = BarometerSensor(7)
    biased_model = BarometerSensor(7)
    assert nominal_model.sample(0.0) is not None
    assert biased_model.sample(0.0) is not None
    nominal_reading = nominal_model.sample(0.02)
    bias = FaultEvent("baro", FaultKind.BIAS_STEP, 0.02, 0.2, magnitude=5.0)
    biased_reading = biased_model.sample(0.02, bias)
    assert nominal_reading is not None and biased_reading is not None
    difference = float(biased_reading.values["altitude_m"]) - float(
        nominal_reading.values["altitude_m"]
    )
    assert difference == pytest.approx(5.0, abs=1e-9)

    nominal_model_2 = BarometerSensor(8)
    drift_model = BarometerSensor(8)
    assert nominal_model_2.sample(0.0) is not None
    assert drift_model.sample(0.0) is not None
    assert nominal_model_2.sample(0.02) is not None
    drift = FaultEvent("baro", FaultKind.DRIFT, 0.02, 0.5, magnitude=10.0)
    assert drift_model.sample(0.02, drift) is not None
    nominal_later = nominal_model_2.sample(0.12)
    drift_later = drift_model.sample(0.12, drift)
    assert nominal_later is not None and drift_later is not None
    drift_difference = float(drift_later.values["altitude_m"]) - float(
        nominal_later.values["altitude_m"]
    )
    assert drift_difference == pytest.approx(1.0, abs=1e-9)


def test_camera_low_quality_fault_does_not_trigger_false_freeze() -> None:
    model = CameraSensor(9)
    validator = SensorValidator(DEFAULT_SENSOR_SPECS["camera"])
    fault = FaultEvent("camera", FaultKind.LOW_QUALITY, 0.0, 1.0, magnitude=0.35)
    for index in range(20):
        time_s = 0.02 * index
        reading = model.sample(time_s, fault)
        assert reading is not None
        status = validator.validate(reading, time_s)
        assert status.valid, status.faults
        assert status.value is not None
        assert float(status.value["marker_quality"]) == pytest.approx(0.35)
        assert int(status.value["frame_counter"]) == index + 1


def test_wrong_marker_occupied_lidar_and_rtk_degraded_transformations() -> None:
    camera_reading = CameraSensor(10).sample(
        0.0,
        FaultEvent("camera", FaultKind.WRONG_MARKER, 0.0, 1.0, text_value="FIDUCIAL-99"),
    )
    assert camera_reading is not None
    assert camera_reading.values["marker_id"] == "FIDUCIAL-99"

    lidar_reading = LidarSensor(11).sample(0.0, FaultEvent("lidar", FaultKind.OCCUPIED, 0.0, 1.0))
    assert lidar_reading is not None
    assert lidar_reading.values["occupancy"] == "OCCUPIED"
    assert int(lidar_reading.values["obstacle_count"]) >= 1

    gnss_reading = GnssSensor(12).sample(
        0.0,
        FaultEvent("gnss", FaultKind.RTK_DEGRADED, 0.0, 1.0, text_value="FLOAT"),
    )
    assert gnss_reading is not None
    assert gnss_reading.values["rtk_status"] == "FLOAT"
    status = SensorValidator(DEFAULT_SENSOR_SPECS["gnss"]).validate(gnss_reading, 0.0)
    assert status.valid


def test_gnss_spoof_jump_is_detected_by_plausibility_gate() -> None:
    model = GnssSensor(13)
    validator = SensorValidator(DEFAULT_SENSOR_SPECS["gnss"])
    nominal = model.sample(0.0)
    assert nominal is not None
    assert validator.validate(nominal, 0.0).valid
    baseline_distance = latlon_horizontal_distance_m(
        39.9250, 32.8369, float(nominal.values["lat_deg"]), float(nominal.values["lon_deg"])
    )
    assert baseline_distance == pytest.approx(math.hypot(4.0, 2.0), abs=0.2)

    spoof = FaultEvent("gnss", FaultKind.SPOOF, 0.02, 1.0, magnitude=80.0)
    spoofed = model.sample(0.02, spoof)
    assert spoofed is not None
    spoofed_distance = latlon_horizontal_distance_m(
        39.9250, 32.8369, float(spoofed.values["lat_deg"]), float(spoofed.values["lon_deg"])
    )
    assert spoofed_distance > 80.0
    status = validator.validate(spoofed, 0.02)
    assert not status.valid
    assert "GNSS_POSITION_JUMP" in status.faults
    assert status.value is None


def test_magnetometer_interference_is_rejected_by_plausibility_range() -> None:
    model = MagnetometerSensor(14)
    reading = model.sample(
        0.0,
        FaultEvent("mag", FaultKind.INTERFERENCE, 0.0, 1.0, magnitude=200.0),
    )
    assert reading is not None
    status = SensorValidator(DEFAULT_SENSOR_SPECS["mag"]).validate(reading, 0.0)
    assert not status.valid
    assert "MAG_INTERFERENCE" in status.faults


def test_adsb_duplicate_track_is_rejected() -> None:
    model = AdsbSensor(15)
    reading = model.sample(0.0, FaultEvent("adsb", FaultKind.DUPLICATE_TRACK, 0.0, 1.0))
    assert reading is not None
    assert reading.values["traffic_count"] == 2
    status = SensorValidator(DEFAULT_SENSOR_SPECS["adsb"]).validate(reading, 0.0)
    assert not status.valid
    assert "DUPLICATE_TRACK" in status.faults


def test_freshness_hold_and_timeout_behavior() -> None:
    validator = SensorValidator(DEFAULT_SENSOR_SPECS["baro"])
    model = BarometerSensor(16)
    initial = validator.validate(None, 0.0)
    assert not initial.valid and initial.faults == ("MISSING",)
    reading = model.sample(0.0)
    assert reading is not None
    status = validator.validate(reading, 0.0)
    assert status.valid and status.age_s == pytest.approx(0.0)
    held = validator.validate(None, 0.05)
    # Held data keeps the last value inside the timeout window but is never
    # fresh: freshness requires a new sample (SAF-002 recovery contract).
    assert held.valid and not held.fresh
    assert held.age_s == pytest.approx(0.05)
    assert held.value == status.value
    stale = validator.validate(None, 0.11)
    assert not stale.valid and not stale.fresh
    assert stale.faults == ("STALE_TIMEOUT",)
    assert stale.value is None


def test_held_data_age_uses_sample_time_and_is_never_fresh() -> None:
    validator = SensorValidator(DEFAULT_SENSOR_SPECS["baro"])
    reading = SensorReading("baro", 0.0, values={"altitude_m": 50.0})
    accepted = validator.validate(reading, 0.09)
    assert accepted.valid
    # The reference is the sample time (0.0), not the validation time (0.09).
    assert accepted.last_valid_time_s == pytest.approx(0.0)
    held = validator.validate(None, 0.10)
    assert held.valid and not held.fresh
    assert held.age_s == pytest.approx(0.10)
    # 0.11 s after the sample (not 0.02 s after the late validation) it is stale.
    stale = validator.validate(None, 0.11)
    assert not stale.valid and not stale.fresh
    assert stale.faults == ("STALE_TIMEOUT",)


def _gnss_reading(
    timestamp_s: float,
    north_m: float,
    east_m: float = 0.0,
    velocity_ned: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> SensorReading:
    lat = 39.925 + north_m / 111_195.0
    lon = 32.8369 + east_m / (111_195.0 * math.cos(math.radians(39.925)))
    return SensorReading(
        "gnss",
        timestamp_s,
        values={
            "lat_deg": lat,
            "lon_deg": lon,
            "alt_m": 50.0,
            "vel_ned_mps": velocity_ned,
            "rtk_status": "FIXED",
            "horizontal_accuracy_m": 0.02,
        },
    )


def test_gnss_single_glitch_does_not_move_plausibility_reference() -> None:
    validator = SensorValidator(DEFAULT_SENSOR_SPECS["gnss"])
    assert validator.validate(_gnss_reading(0.0, 0.0), 0.0).valid
    glitch = validator.validate(_gnss_reading(0.02, 80.0), 0.02)
    assert not glitch.valid and glitch.faults == ("GNSS_POSITION_JUMP",)
    # The reference is still the original position: a 2 m move from there is
    # accepted, whereas it would be a 78 m jump from the glitch position.
    follow = validator.validate(_gnss_reading(0.04, 2.0), 0.04)
    assert follow.valid, follow.faults


def test_gnss_sustained_consistent_displacement_reacquires() -> None:
    validator = SensorValidator(DEFAULT_SENSOR_SPECS["gnss"])
    assert validator.validate(_gnss_reading(0.0, 0.0), 0.0).valid
    # The vehicle really moved 30 m north at 15 m/s. The jump is implausible
    # at first, but the sustained position matches the reported velocity.
    for index in range(1, 6):
        time_s = 0.5 * index
        status = validator.validate(
            _gnss_reading(time_s, 30.0, velocity_ned=(15.0, 0.0, 0.0)), time_s
        )
        if index < SensorValidator.REACQUIRE_SAMPLES:
            assert not status.valid and status.faults == ("GNSS_POSITION_JUMP",)
        else:
            assert status.valid, status.faults
    # The reference was re-anchored at the new position.
    assert validator.validate(_gnss_reading(3.0, 31.0, velocity_ned=(15.0, 0.0, 0.0)), 3.0).valid


def test_gnss_inconsistent_jump_stays_rejected() -> None:
    validator = SensorValidator(DEFAULT_SENSOR_SPECS["gnss"])
    assert validator.validate(_gnss_reading(0.0, 0.0), 0.0).valid
    # Alternating between far-apart positions: never a sustained new location.
    for index in range(1, 12):
        time_s = 0.5 * index
        north = 80.0 if index % 2 else -40.0
        status = validator.validate(_gnss_reading(time_s, north), time_s)
        assert not status.valid and status.faults == ("GNSS_POSITION_JUMP",)
    # A sustained position that contradicts the reported velocity (a spoof) is
    # also not re-anchored inside the bounded reacquire window.
    spoof_validator = SensorValidator(DEFAULT_SENSOR_SPECS["gnss"])
    assert spoof_validator.validate(_gnss_reading(0.0, 0.0), 0.0).valid
    for index in range(1, 10):
        time_s = 0.5 * index
        status = spoof_validator.validate(
            _gnss_reading(time_s, 80.0, velocity_ned=(0.0, 0.0, 0.0)), time_s
        )
        assert not status.valid and status.faults == ("GNSS_POSITION_JUMP",)


def test_freeze_detection_flags_repeated_values_after_threshold() -> None:
    validator = SensorValidator(DEFAULT_SENSOR_SPECS["baro"])
    model = BarometerSensor(17)
    for index in range(3):
        time_s = 0.02 * index
        reading = model.sample(time_s)
        assert reading is not None
        assert validator.validate(reading, time_s).valid
    stuck = FaultEvent("baro", FaultKind.STUCK, 0.06, 1.0)
    statuses = []
    for index in range(3, 21):
        time_s = 0.02 * index
        reading = model.sample(time_s, stuck)
        assert reading is not None
        statuses.append(validator.validate(reading, time_s))
    assert any(status.valid for status in statuses[:5])
    stuck_statuses = [status for status in statuses if "STUCK" in status.faults]
    assert stuck_statuses
    assert all(not status.valid and status.value is None for status in stuck_statuses)


def test_timestamp_name_and_range_rejections() -> None:
    validator = SensorValidator(DEFAULT_SENSOR_SPECS["baro"])
    future = SensorReading("baro", 1.0, values={"altitude_m": 50.0})
    assert validator.validate(future, 0.0).faults == ("FUTURE_TIMESTAMP",)
    wrong_name = SensorReading("pitot", 0.0, values={"altitude_m": 50.0})
    assert "SENSOR_NAME_MISMATCH" in validator.validate(wrong_name, 0.0).faults
    out_of_range = SensorReading("baro", 0.0, values={"altitude_m": 20000.0})
    status = validator.validate(out_of_range, 0.0)
    assert not status.valid and "OUT_OF_RANGE" in status.faults
    missing_signal = SensorReading("baro", 0.0, values={})
    assert "MISSING_SIGNAL" in validator.validate(missing_signal, 0.0).faults
    with pytest.raises(ValueError):
        validator.validate(None, -1.0)


def test_validator_does_not_update_last_valid_time_on_rejected_sample() -> None:
    validator = SensorValidator(DEFAULT_SENSOR_SPECS["pitot"])
    model = PitotSensor(18)
    first = model.sample(0.0)
    assert first is not None
    valid_status = validator.validate(first, 0.0)
    assert valid_status.valid
    bad = SensorReading("pitot", 0.05, values={"airspeed_mps": 200.0})
    rejected = validator.validate(bad, 0.05)
    assert not rejected.valid
    assert rejected.last_valid_time_s == pytest.approx(0.0)
    stale = validator.validate(None, 0.2)
    assert stale.faults == ("STALE_TIMEOUT",)


def test_fault_schedule_windows_overlap_and_validation() -> None:
    events = (
        FaultEvent("imu", FaultKind.DROPOUT, 1.0, 2.0, fault_id="A"),
        FaultEvent("gnss", FaultKind.DROPOUT, 0.5, 1.5),
    )
    schedule = FaultSchedule(events)
    assert schedule.active_fault("imu", 0.5) is None
    imu_fault = schedule.active_fault("imu", 1.5)
    assert imu_fault is not None and imu_fault.kind is FaultKind.DROPOUT
    assert schedule.active_fault("imu", 2.0) is None
    with pytest.raises(ValueError):
        FaultSchedule(
            (
                FaultEvent("imu", FaultKind.DROPOUT, 1.0, 2.0),
                FaultEvent("imu", FaultKind.STUCK, 1.5, 3.0),
            )
        )
    with pytest.raises(ValueError):
        FaultEvent("unknown", FaultKind.DROPOUT, 0.0, 1.0)
    with pytest.raises(ValueError):
        FaultEvent("imu", FaultKind.DROPOUT, 2.0, 2.0)


def test_payload_sensor_fault_transformations() -> None:
    lock = PayloadSensor(19).sample(0.0, FaultEvent("payload", FaultKind.LOCK_FAULT, 0.0, 1.0))
    assert lock is not None
    assert lock.values["lock_state"] == "FAULT" and lock.values["lock_valid"] is False
    mass = PayloadSensor(19).sample(
        0.0,
        FaultEvent("payload", FaultKind.MASS_OUT_OF_LIMITS, 0.0, 1.0, magnitude=30.0),
    )
    assert mass is not None
    assert float(mass.values["cargo_mass_kg"]) == pytest.approx(30.0)
    cg = PayloadSensor(19).sample(
        0.0,
        FaultEvent("payload", FaultKind.CG_OUT_OF_LIMITS, 0.0, 1.0, magnitude=0.4),
    )
    assert cg is not None
    assert float(cg.values["cargo_cg_offset_m"]) == pytest.approx(0.4)
    safe_arm = PayloadSensor(19).sample(
        0.0, FaultEvent("payload", FaultKind.SAFE_ARM_FAULT, 0.0, 1.0)
    )
    assert safe_arm is not None
    assert safe_arm.values["safe_arm_state"] == "FAULT"


def test_default_sensor_criticality_assignments() -> None:
    assert DEFAULT_SENSOR_SPECS["imu"].criticality is Criticality.CRITICAL
    assert DEFAULT_SENSOR_SPECS["pitot"].criticality is Criticality.CRITICAL
    assert DEFAULT_SENSOR_SPECS["gnss"].criticality is Criticality.DEGRADED
    assert DEFAULT_SENSOR_SPECS["gnss"].max_position_jump_m == pytest.approx(20.0)


def test_latlon_distance_function_rejects_nonfinite() -> None:
    assert math.isnan(latlon_horizontal_distance_m(39.9, 32.8, float("nan"), 32.8))
    distance = latlon_horizontal_distance_m(39.9250, 32.8369, 39.9260, 32.8369)
    assert distance == pytest.approx(111.19, abs=0.5)
