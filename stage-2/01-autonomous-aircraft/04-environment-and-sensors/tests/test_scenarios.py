"""End-to-end P4 scenario matrix and fault-injection evidence tests."""

from __future__ import annotations

import math

import numpy as np
import pytest

from sensor_health import (
    ActuatorFaultEvent,
    ActuatorFaultKind,
    FaultEvent,
    FaultKind,
    ScenarioDefinition,
    ScenarioResult,
    VibrationFaultEvent,
    build_scenario_catalogue,
    run_scenario,
)


@pytest.fixture(scope="module")
def results() -> dict[str, ScenarioResult]:
    return {definition.name: run_scenario(definition) for definition in build_scenario_catalogue()}


def _event_strings(event: dict[str, object], key: str) -> list[str]:
    raw = event.get(key)
    if not isinstance(raw, list):
        return []
    return [str(item) for item in raw]


def test_scenario_catalogue_is_complete_and_unique() -> None:
    catalogue = build_scenario_catalogue()
    names = [definition.name for definition in catalogue]
    assert len(catalogue) == 21
    assert len(set(names)) == len(names)
    assert "nominal_mission" in names
    for required in (
        "imu_dropout",
        "gnss_spoof_jump",
        "gnss_dropout",
        "gnss_rtk_degraded",
        "baro_stuck_pitot_blocked",
        "mag_interference",
        "camera_low_light",
        "camera_wrong_marker_dropout",
        "lidar_occupied_dropout",
        "operator_not_confirmed",
        "wrong_site_id",
        "cargo_lock_fault",
        "cargo_actuator_fault",
        "cargo_mass_cg_limits",
        "payload_quality_low",
        "actuator_jam",
        "actuator_saturation",
        "actuator_feedback_mismatch",
        "actuator_slow_response",
        "structural_vibration_high",
    ):
        assert required in names


def test_nominal_scenario_is_nominal_with_verified_friendly_zone(
    results: dict[str, ScenarioResult],
) -> None:
    result = results["nominal_mission"]
    assert result.worst_health == "NOMINAL"
    assert result.health_overall[-1] == "NOMINAL"
    assert result.dropzone_friendly_steps == len(result.time_s)
    assert result.final_friendly
    assert result.min_dropzone_confidence >= 0.85
    assert result.final_dropzone.friendly
    assert result.final_dropzone.friendly_confidence >= 0.85
    assert result.final_payload.health == "NOMINAL"
    assert result.payload_inhibit_seen == ()
    assert result.recovered_to_nominal_s is None
    assert result.sensor_invalid_steps == {name: 0 for name in result.sensor_invalid_steps}
    assert result.actuator_faults_seen == ()
    assert result.structural_faults_seen == ()
    assert result.max_actuator_tracking_error_rad < 0.20
    assert not hasattr(result, "release_command")


def test_imu_dropout_detects_stale_timeout_and_recovers(
    results: dict[str, ScenarioResult],
) -> None:
    result = results["imu_dropout"]
    assert result.worst_health == "CRITICAL"
    assert result.health_overall[-1] == "NOMINAL"
    assert result.sensor_invalid_steps["imu"] > 0
    first_invalid = result.sensor_first_invalid_s["imu"]
    assert first_invalid is not None and first_invalid == pytest.approx(3.04, abs=0.03)
    assert result.recovered_to_nominal_s is not None
    assert result.recovered_to_nominal_s == pytest.approx(4.54, abs=0.03)
    event_types = [str(event["type"]) for event in result.events]
    assert "fault_injection_started" in event_types
    assert "fault_injection_ended" in event_types
    assert "health_fault_raised" in event_types
    assert "health_fault_cleared" in event_types
    raised = next(event for event in result.events if event["type"] == "health_fault_raised")
    assert "imu:STALE_TIMEOUT" in _event_strings(raised, "faults")


def test_gnss_spoof_jump_is_isolated_and_blocks_friendly_zone(
    results: dict[str, ScenarioResult],
) -> None:
    result = results["gnss_spoof_jump"]
    assert result.worst_health == "DEGRADED"
    assert result.health_overall[-1] == "NOMINAL"
    assert result.sensor_invalid_steps["gnss"] == 100
    assert result.dropzone_friendly_steps == 401
    assert result.min_dropzone_confidence < 0.85
    assert result.final_friendly
    assert float(np.nanmax(result.gnss_distance_m)) > 80.0
    raised = [event for event in result.events if event["type"] == "health_fault_raised"]
    assert any("gnss:GNSS_POSITION_JUMP" in _event_strings(event, "faults") for event in raised)
    dropzone_events = [event for event in result.events if event["type"] == "dropzone_status"]
    assert any(event["friendly"] is False for event in dropzone_events)
    assert any(
        "rtk_invalid" in _event_strings(event, "reasons")
        for event in dropzone_events
        if event["friendly"] is False
    )


def test_gnss_dropout_degrades_then_recovers(results: dict[str, ScenarioResult]) -> None:
    result = results["gnss_dropout"]
    assert result.worst_health == "DEGRADED"
    assert result.final_health.overall == "NOMINAL"
    assert result.sensor_invalid_steps["gnss"] == 91
    assert result.dropzone_friendly_steps == 410
    assert result.recovered_to_nominal_s == pytest.approx(5.04, abs=0.03)


def test_gnss_rtk_degraded_blocks_zone_without_sensor_invalid(
    results: dict[str, ScenarioResult],
) -> None:
    result = results["gnss_rtk_degraded"]
    assert result.worst_health == "NOMINAL"
    assert result.sensor_invalid_steps["gnss"] == 0
    assert result.dropzone_friendly_steps == 401
    assert result.min_dropzone_confidence < 0.85
    assert result.final_friendly
    dropzone_events = [event for event in result.events if event["type"] == "dropzone_status"]
    assert any(
        event["friendly"] is False and "rtk_not_fixed" in _event_strings(event, "reasons")
        for event in dropzone_events
    )


def test_airdata_stuck_fault_is_critical_and_recovers(
    results: dict[str, ScenarioResult],
) -> None:
    result = results["baro_stuck_pitot_blocked"]
    assert result.worst_health == "CRITICAL"
    assert result.final_health.overall == "NOMINAL"
    assert result.sensor_invalid_steps["baro"] > 0
    assert result.sensor_invalid_steps["pitot"] > 0
    assert result.sensor_first_invalid_s["baro"] == pytest.approx(2.24, abs=0.05)
    assert result.sensor_first_invalid_s["pitot"] == pytest.approx(2.24, abs=0.05)
    raised = [event for event in result.events if event["type"] == "health_fault_raised"]
    fault_text = " ".join(" ".join(_event_strings(event, "faults")) for event in raised)
    assert "STUCK" in fault_text
    assert result.recovered_to_nominal_s == pytest.approx(4.54, abs=0.03)


def test_magnetometer_interference_degrades_heading_health(
    results: dict[str, ScenarioResult],
) -> None:
    result = results["mag_interference"]
    assert result.worst_health == "DEGRADED"
    assert result.final_health.overall == "NOMINAL"
    assert result.sensor_invalid_steps["mag"] == 100
    status_events = [event for event in result.events if event["type"] == "health_status_changed"]
    assert any(
        "HEADING_DEGRADED" in _event_strings(event, "degraded_modes") for event in status_events
    )


def test_camera_low_light_blocks_zone_cue_without_sensor_failure(
    results: dict[str, ScenarioResult],
) -> None:
    result = results["camera_low_light"]
    assert result.worst_health == "NOMINAL"
    assert result.final_health.overall == "NOMINAL"
    assert result.sensor_invalid_steps["camera"] == 0
    assert result.dropzone_friendly_steps == 301
    assert result.min_dropzone_confidence < 0.80
    assert result.final_friendly
    dropzone_events = [event for event in result.events if event["type"] == "dropzone_status"]
    assert any(
        "marker_quality_low" in _event_strings(event, "reasons")
        for event in dropzone_events
        if event["friendly"] is False
    )


def test_camera_wrong_marker_then_dropout_fails_closed_and_recovers(
    results: dict[str, ScenarioResult],
) -> None:
    result = results["camera_wrong_marker_dropout"]
    assert result.worst_health == "DEGRADED"
    assert result.final_health.overall == "NOMINAL"
    assert result.sensor_invalid_steps["camera"] == 68
    assert result.dropzone_friendly_steps == 358
    assert result.final_friendly
    assert result.recovered_to_nominal_s == pytest.approx(5.54, abs=0.03)
    dropzone_events = [event for event in result.events if event["type"] == "dropzone_status"]
    reasons_text = " ".join(
        " ".join(_event_strings(event, "reasons"))
        for event in dropzone_events
        if event["friendly"] is False
    )
    assert "marker_mismatch" in reasons_text
    assert "camera_invalid" in reasons_text


def test_lidar_occupied_and_dropout_are_fail_closed(results: dict[str, ScenarioResult]) -> None:
    result = results["lidar_occupied_dropout"]
    assert result.worst_health == "DEGRADED"
    assert result.final_health.overall == "NOMINAL"
    assert result.sensor_invalid_steps["lidar"] == 68
    assert result.dropzone_friendly_steps == 333
    assert result.min_dropzone_confidence > 0.85
    assert result.final_friendly
    dropzone_events = [event for event in result.events if event["type"] == "dropzone_status"]
    reasons_text = " ".join(
        " ".join(_event_strings(event, "reasons"))
        for event in dropzone_events
        if event["friendly"] is False
    )
    assert "drop_zone_occupancy_not_clear" in reasons_text
    assert "lidar_invalid" in reasons_text


def test_operator_not_confirmed_never_friendly_despite_high_confidence(
    results: dict[str, ScenarioResult],
) -> None:
    result = results["operator_not_confirmed"]
    assert result.worst_health == "NOMINAL"
    assert result.dropzone_friendly_steps == 0
    assert not result.final_friendly
    assert result.min_dropzone_confidence > 0.85
    assert "operator_zone_not_confirmed" in result.final_dropzone.reasons


def test_wrong_site_id_is_never_friendly(results: dict[str, ScenarioResult]) -> None:
    result = results["wrong_site_id"]
    assert result.worst_health == "NOMINAL"
    assert result.dropzone_friendly_steps == 0
    assert not result.final_friendly
    assert result.min_dropzone_confidence < 0.85
    assert "site_id_unknown_or_mismatch" in result.final_dropzone.reasons


def test_cargo_lock_fault_is_payload_critical_and_recovers(
    results: dict[str, ScenarioResult],
) -> None:
    result = results["cargo_lock_fault"]
    assert result.worst_health == "CRITICAL"
    assert result.final_health.overall == "NOMINAL"
    assert result.payload_inhibit_seen == ("cargo_lock_invalid",)
    assert "CRITICAL" in result.payload_health_seen
    assert result.sensor_invalid_steps["payload"] == 0
    assert result.final_payload.health == "NOMINAL"
    assert result.recovered_to_nominal_s == pytest.approx(5.0, abs=0.03)


def test_cargo_actuator_feedback_fault_is_payload_critical(
    results: dict[str, ScenarioResult],
) -> None:
    result = results["cargo_actuator_fault"]
    assert result.worst_health == "CRITICAL"
    assert result.final_health.overall == "NOMINAL"
    assert result.payload_inhibit_seen == ("cargo_actuator_fault",)
    assert "CRITICAL" in result.payload_health_seen


def test_cargo_mass_and_cg_limits_are_payload_degraded(
    results: dict[str, ScenarioResult],
) -> None:
    result = results["cargo_mass_cg_limits"]
    assert result.worst_health == "DEGRADED"
    assert result.final_health.overall == "NOMINAL"
    assert result.payload_inhibit_seen == (
        "cargo_cg_out_of_limits",
        "cargo_mass_out_of_limits",
    )
    assert "DEGRADED" in result.payload_health_seen
    assert result.recovered_to_nominal_s == pytest.approx(6.0, abs=0.03)


def test_payload_quality_low_degrades_health_and_inhibits(
    results: dict[str, ScenarioResult],
) -> None:
    result = results["payload_quality_low"]
    assert result.worst_health == "DEGRADED"
    assert result.final_health.overall == "NOMINAL"
    assert result.payload_inhibit_seen == ("payload_quality_low",)
    assert "DEGRADED" in result.payload_health_seen


def test_actuator_jam_overcurrent_is_critical_and_recovers(
    results: dict[str, ScenarioResult],
) -> None:
    result = results["actuator_jam"]
    assert result.worst_health == "CRITICAL"
    assert result.final_health.overall == "NOMINAL"
    assert result.actuator_faults_seen == ("ACTUATOR_OVERCURRENT_JAM",)
    assert result.max_actuator_current_a > 6.0
    jam_window = (result.time_s >= 3.0) & (result.time_s < 5.0)
    jam_error = np.abs(
        result.actuator_feedback_rad[jam_window] - result.actuator_command_rad[jam_window]
    )
    assert float(np.max(jam_error)) < 0.01
    assert result.recovered_to_nominal_s == pytest.approx(5.0, abs=0.03)
    event_types = [str(event["type"]) for event in result.events]
    assert "actuator_fault_started" in event_types
    assert "actuator_fault_ended" in event_types


def test_actuator_saturation_reports_saturation_and_tracking_fault(
    results: dict[str, ScenarioResult],
) -> None:
    result = results["actuator_saturation"]
    assert result.worst_health == "CRITICAL"
    assert result.final_health.overall == "NOMINAL"
    assert "ACTUATOR_SATURATION" in result.actuator_faults_seen
    assert "ACTUATOR_TRACKING_FAULT" in result.actuator_faults_seen
    assert result.max_actuator_tracking_error_rad == pytest.approx(0.25, abs=0.01)


def test_actuator_feedback_mismatch_is_detected_as_tracking_fault(
    results: dict[str, ScenarioResult],
) -> None:
    result = results["actuator_feedback_mismatch"]
    assert result.worst_health == "CRITICAL"
    assert result.final_health.overall == "NOMINAL"
    assert result.actuator_faults_seen == ("ACTUATOR_TRACKING_FAULT",)
    assert result.max_actuator_tracking_error_rad >= 0.08


def test_actuator_slow_response_is_detected_then_settles(
    results: dict[str, ScenarioResult],
) -> None:
    result = results["actuator_slow_response"]
    assert result.worst_health == "CRITICAL"
    assert result.final_health.overall == "NOMINAL"
    assert result.actuator_faults_seen == ("ACTUATOR_TRACKING_FAULT",)
    assert result.max_actuator_tracking_error_rad > 0.05
    assert result.recovered_to_nominal_s is not None
    assert 2.0 < result.recovered_to_nominal_s < 4.5
    event_types = [str(event["type"]) for event in result.events]
    assert "actuator_fault_ended" in event_types


def test_structural_vibration_high_is_critical_and_recovers(
    results: dict[str, ScenarioResult],
) -> None:
    result = results["structural_vibration_high"]
    assert result.worst_health == "CRITICAL"
    assert result.final_health.overall == "NOMINAL"
    assert result.structural_faults_seen == ("STRUCTURAL_VIBRATION_HIGH",)
    assert result.max_vibration_rms_mps2 > 7.0
    assert result.recovered_to_nominal_s == pytest.approx(5.0, abs=0.03)
    event_types = [str(event["type"]) for event in result.events]
    assert "vibration_fault_started" in event_types
    assert "vibration_fault_ended" in event_types


def test_all_scenarios_end_nominal_and_non_nominal_have_observable_effect(
    results: dict[str, ScenarioResult],
) -> None:
    for name, result in results.items():
        assert result.final_health.overall == "NOMINAL", name
        assert result.final_health.health_ok_for_release, name
        if name == "nominal_mission":
            continue
        effect = (
            result.worst_health != "NOMINAL"
            or result.dropzone_friendly_steps < len(result.time_s)
            or bool(result.payload_inhibit_seen)
            or bool(result.actuator_faults_seen)
            or bool(result.structural_faults_seen)
        )
        assert effect, name


def test_scenario_runner_is_deterministic_for_fault_scenarios() -> None:
    definition = next(item for item in build_scenario_catalogue() if item.name == "gnss_spoof_jump")
    first = run_scenario(definition)
    second = run_scenario(definition)
    assert np.array_equal(first.gnss_distance_m, second.gnss_distance_m, equal_nan=True)
    assert np.array_equal(first.dropzone_confidence, second.dropzone_confidence)
    assert np.array_equal(first.dropzone_friendly, second.dropzone_friendly)
    assert first.events == second.events
    assert first.health_overall == second.health_overall
    assert first.sensor_invalid_steps == second.sensor_invalid_steps


def test_scenario_definition_rejects_invalid_configuration() -> None:
    with pytest.raises(ValueError):
        ScenarioDefinition(name="bad", description="bad", duration_s=0.0)
    with pytest.raises(ValueError):
        ScenarioDefinition(
            name="bad",
            description="bad",
            faults=(FaultEvent("imu", FaultKind.DROPOUT, 1.0, 2.0),),
            actuator_faults=(ActuatorFaultEvent(ActuatorFaultKind.JAM, 2.0, 2.0),),
        )
    with pytest.raises(ValueError):
        ScenarioDefinition(
            name="bad",
            description="bad",
            vibration_faults=(VibrationFaultEvent(2.0, 2.0),),
        )
    assert math.isfinite(
        run_scenario(ScenarioDefinition(name="short", description="short", duration_s=0.2)).time_s[
            -1
        ]
    )
