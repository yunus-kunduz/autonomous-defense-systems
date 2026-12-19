"""Health monitor and actuator/structural fault-monitoring tests (P4)."""

from __future__ import annotations

import pytest

from sensor_health import (
    DEFAULT_SENSOR_SPECS,
    ActuatorConfig,
    ActuatorFault,
    ActuatorFaultEvent,
    ActuatorFaultKind,
    ActuatorHealthMonitor,
    ActuatorModel,
    ActuatorTelemetry,
    HealthMonitor,
    PitotSensor,
    SensorReading,
    SensorStatus,
    SensorValidator,
    StructuralHealthMonitor,
    default_sensors,
)


def _nominal_statuses() -> dict[str, SensorStatus]:
    sensors = default_sensors(20261217)
    return {
        name: SensorValidator(DEFAULT_SENSOR_SPECS[name]).validate(model.sample(0.0), 0.0)
        for name, model in sensors.items()
    }


def test_health_monitor_nominal_report() -> None:
    monitor = HealthMonitor(DEFAULT_SENSOR_SPECS)
    report = monitor.update(_nominal_statuses())
    assert report.overall == "NOMINAL"
    assert report.sensor_faults == {}
    assert report.active_faults == ()
    assert report.degraded_modes == ()
    assert not report.critical
    assert report.health_ok_for_release


def test_critical_sensor_fault_raises_critical_health_immediately() -> None:
    statuses = _nominal_statuses()
    bad = dict(statuses)
    bad["imu"] = SensorStatus(
        sensor="imu",
        valid=False,
        fresh=False,
        age_s=0.1,
        value=None,
        faults=("STALE_TIMEOUT",),
        last_valid_time_s=0.0,
    )
    monitor = HealthMonitor(DEFAULT_SENSOR_SPECS)
    report = monitor.update(bad)
    assert report.overall == "CRITICAL"
    assert report.critical and not report.health_ok_for_release
    assert report.sensor_faults["imu"] == ("STALE_TIMEOUT",)
    assert "imu:STALE_TIMEOUT" in report.active_faults
    assert "IMU_DEGRADED" in report.degraded_modes
    assert report.new_faults == ("imu:STALE_TIMEOUT",)


def test_degraded_sensor_fault_reports_degraded_mode_without_critical() -> None:
    statuses = dict(_nominal_statuses())
    statuses["gnss"] = SensorStatus(
        sensor="gnss",
        valid=False,
        fresh=False,
        age_s=0.4,
        value=None,
        faults=("STALE_TIMEOUT",),
        last_valid_time_s=0.0,
    )
    monitor = HealthMonitor(DEFAULT_SENSOR_SPECS)
    report = monitor.update(statuses)
    assert report.overall == "DEGRADED"
    assert not report.critical
    assert report.health_ok_for_release
    assert report.degraded_modes == ("GNSS_DENIED",)
    assert report.invalid_sensors == ("gnss",)


def test_recovery_debounce_latches_fault_until_healthy_samples() -> None:
    statuses = _nominal_statuses()
    bad_status = SensorStatus(
        sensor="imu",
        valid=False,
        fresh=False,
        age_s=0.1,
        value=None,
        faults=("STALE_TIMEOUT",),
    )
    monitor = HealthMonitor(DEFAULT_SENSOR_SPECS, recovery_samples=3)
    first = monitor.update({**statuses, "imu": bad_status})
    assert first.overall == "CRITICAL"
    for index in range(2):
        held = monitor.update(statuses)
        assert held.overall == "CRITICAL", index
        assert held.new_faults == ()
    recovered = monitor.update(statuses)
    assert recovered.overall == "NOMINAL"
    assert "imu:STALE_TIMEOUT" in recovered.cleared_faults
    assert recovered.active_faults == ()


def test_latched_critical_fault_is_not_cleared_by_held_stale_data() -> None:
    statuses = _nominal_statuses()
    validator = SensorValidator(DEFAULT_SENSOR_SPECS["pitot"])
    monitor = HealthMonitor(DEFAULT_SENSOR_SPECS, recovery_samples=3)
    model = PitotSensor(21)
    good = model.sample(0.0)
    assert good is not None
    assert validator.validate(good, 0.0).valid
    bad = SensorReading("pitot", 0.02, values={"airspeed_mps": 200.0})
    latched = monitor.update({**statuses, "pitot": validator.validate(bad, 0.02)})
    assert latched.overall == "CRITICAL"
    assert latched.sensor_faults["pitot"] == ("OUT_OF_RANGE",)
    # No new data: held samples during the hold timeout are valid but not
    # fresh, so they must never count towards clearing the latched fault.
    for index in range(1, 5):
        now_s = 0.02 + 0.02 * index
        held = validator.validate(None, now_s)
        assert held.valid and not held.fresh
        report = monitor.update({**statuses, "pitot": held})
        assert report.overall == "CRITICAL"
        assert report.sensor_faults["pitot"] == ("OUT_OF_RANGE",)
    # Fresh valid samples restart the debounce and clear after three of them.
    for index in range(3):
        now_s = 0.12 + 0.02 * index
        reading = model.sample(now_s)
        assert reading is not None
        fresh = validator.validate(reading, now_s)
        assert fresh.valid and fresh.fresh
        report = monitor.update({**statuses, "pitot": fresh})
        if index < 2:
            assert report.overall == "CRITICAL"
    assert report.overall == "NOMINAL"
    assert "pitot" not in report.sensor_faults


def test_missing_status_is_fail_closed() -> None:
    monitor = HealthMonitor(DEFAULT_SENSOR_SPECS)
    report = monitor.update({})
    assert report.overall == "CRITICAL"
    assert report.sensor_faults["imu"] == ("MISSING",)
    assert "pitot:MISSING" in report.active_faults
    assert len(report.sensor_faults) == len(DEFAULT_SENSOR_SPECS)


@pytest.mark.parametrize(
    ("actuator_faults", "structural_faults", "payload_faults", "expected_overall", "expected_mode"),
    [
        (("ACTUATOR_OVERCURRENT_JAM",), (), (), "CRITICAL", "ACTUATOR_DEGRADED"),
        ((), ("STRUCTURAL_VIBRATION_HIGH",), (), "CRITICAL", "STRUCTURAL_DEGRADED"),
        (("ACTUATOR_SATURATION",), (), (), "DEGRADED", "ACTUATOR_DEGRADED"),
        ((), ("STRUCTURAL_VIBRATION_WARNING",), (), "DEGRADED", "STRUCTURAL_DEGRADED"),
        ((), (), ("cargo_lock_invalid",), "CRITICAL", "PAYLOAD_DEGRADED"),
        ((), (), ("cargo_mass_out_of_limits",), "DEGRADED", "PAYLOAD_DEGRADED"),
    ],
)
def test_external_fault_severity_and_degraded_modes(
    actuator_faults: tuple[str, ...],
    structural_faults: tuple[str, ...],
    payload_faults: tuple[str, ...],
    expected_overall: str,
    expected_mode: str,
) -> None:
    monitor = HealthMonitor(DEFAULT_SENSOR_SPECS)
    report = monitor.update(
        _nominal_statuses(),
        actuator_faults=actuator_faults,
        structural_faults=structural_faults,
        payload_faults=payload_faults,
    )
    assert report.overall == expected_overall
    assert expected_mode in report.degraded_modes
    assert report.actuator_faults == actuator_faults
    assert report.structural_faults == structural_faults
    assert report.payload_faults == payload_faults


def test_actuator_nominal_step_has_no_false_fault_during_normal_lag() -> None:
    config = ActuatorConfig()
    model = ActuatorModel(config, initial_position_rad=-0.10)
    monitor = ActuatorHealthMonitor(config)
    faults_seen: list[str] = []
    for index in range(20):
        time_s = index * 0.02
        command = -0.10 if time_s < 0.10 else 0.10
        telemetry = model.step(command, 0.02, time_s=time_s)
        faults_seen.extend(monitor.update(telemetry))
    assert faults_seen == []
    final = model.step(0.10, 0.02)
    assert final.feedback_position_rad == pytest.approx(0.10, abs=0.005)
    assert not final.saturated
    assert final.current_a == pytest.approx(config.nominal_current_a + 0.5, rel=0.05)


def test_actuator_jam_triggers_overcurrent_detection_and_recovers() -> None:
    config = ActuatorConfig()
    model = ActuatorModel(config, initial_position_rad=0.10)
    monitor = ActuatorHealthMonitor(config)
    telemetry = model.step(0.10, 0.02, ActuatorFault(ActuatorFaultKind.JAM))
    assert telemetry.feedback_position_rad == pytest.approx(0.10)
    assert telemetry.current_a > 6.0
    assert not telemetry.saturated
    assert monitor.update(telemetry) == ()
    assert monitor.update(telemetry) == ("ACTUATOR_OVERCURRENT_JAM",)
    healthy = ActuatorTelemetry(
        command_rad=0.10,
        feedback_position_rad=0.10,
        current_a=1.7,
        saturated=False,
    )
    assert monitor.update(healthy) == ()
    assert monitor.update(healthy) == ()


def test_actuator_saturation_and_tracking_fault_detection() -> None:
    config = ActuatorConfig()
    model = ActuatorModel(config, initial_position_rad=0.10)
    monitor = ActuatorHealthMonitor(config)
    telemetry = model.step(0.10, 0.02, ActuatorFault(ActuatorFaultKind.SATURATION, magnitude=1.0))
    assert telemetry.saturated
    assert telemetry.feedback_position_rad == pytest.approx(config.max_position_rad)
    observed: list[str] = []
    for _ in range(8):
        observed.extend(monitor.update(telemetry))
    assert "ACTUATOR_SATURATION" in observed
    assert "ACTUATOR_TRACKING_FAULT" in observed


def test_actuator_feedback_mismatch_and_bias_are_tracking_faults() -> None:
    config = ActuatorConfig()
    mismatch_model = ActuatorModel(config, initial_position_rad=0.10)
    mismatch = mismatch_model.step(
        0.10,
        0.02,
        ActuatorFault(ActuatorFaultKind.FEEDBACK_MISMATCH, magnitude=0.08),
    )
    assert mismatch.feedback_position_rad == pytest.approx(0.18)
    monitor_a = ActuatorHealthMonitor(config)
    detected_a: list[str] = []
    for _ in range(8):
        detected_a.extend(monitor_a.update(mismatch))
    assert "ACTUATOR_TRACKING_FAULT" in detected_a

    bias_model = ActuatorModel(config, initial_position_rad=0.10)
    biased = bias_model.step(0.10, 0.02, ActuatorFault(ActuatorFaultKind.BIAS, magnitude=-0.08))
    assert biased.feedback_position_rad == pytest.approx(0.02)
    monitor_b = ActuatorHealthMonitor(config)
    detected_b: list[str] = []
    for _ in range(8):
        detected_b.extend(monitor_b.update(biased))
    assert "ACTUATOR_TRACKING_FAULT" in detected_b


def test_actuator_slow_response_flags_tracking_while_nominal_does_not() -> None:
    config = ActuatorConfig()
    slow_model = ActuatorModel(config, initial_position_rad=-0.10)
    nominal_model = ActuatorModel(config, initial_position_rad=-0.10)
    slow_monitor = ActuatorHealthMonitor(config)
    slow_fault = ActuatorFault(ActuatorFaultKind.SLOW, magnitude=9.0)
    slow_detected: list[str] = []
    for _ in range(15):
        slow_telemetry = slow_model.step(0.10, 0.02, slow_fault)
        nominal_model.step(0.10, 0.02)
        slow_detected.extend(slow_monitor.update(slow_telemetry))
    assert slow_model.position_rad < 0.0
    assert nominal_model.position_rad > 0.05
    assert "ACTUATOR_TRACKING_FAULT" in slow_detected


def test_structural_health_thresholds_and_invalid_input() -> None:
    monitor = StructuralHealthMonitor(warning_mps2=3.0, critical_mps2=6.0)
    assert monitor.update(0.5) == ()
    assert monitor.update(3.0) == ("STRUCTURAL_VIBRATION_WARNING",)
    assert monitor.update(5.99) == ("STRUCTURAL_VIBRATION_WARNING",)
    assert monitor.update(6.0) == ("STRUCTURAL_VIBRATION_HIGH",)
    assert monitor.update(7.5) == ("STRUCTURAL_VIBRATION_HIGH",)
    assert monitor.update(-0.1) == ("STRUCTURAL_SENSOR_INVALID",)
    assert monitor.update(float("nan")) == ("STRUCTURAL_SENSOR_INVALID",)


def test_actuator_fault_event_validation_and_activity() -> None:
    event = ActuatorFaultEvent(ActuatorFaultKind.JAM, 1.0, 2.0)
    assert not event.active(0.5)
    assert event.active(1.0) and event.active(1.99)
    assert not event.active(2.0)
    assert event.to_fault() == ActuatorFault(ActuatorFaultKind.JAM, 0.0)
    with pytest.raises(ValueError):
        ActuatorFaultEvent(ActuatorFaultKind.JAM, 2.0, 2.0)
    with pytest.raises(ValueError):
        ActuatorModel().step(0.0, 0.0)
