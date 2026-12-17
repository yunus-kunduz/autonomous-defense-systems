"""Friendly-zone cue/occupancy and civil payload monitoring tests (P4)."""

from __future__ import annotations

import math
from dataclasses import replace
from typing import Any

import pytest

from sensor_health import (
    DEFAULT_SENSOR_SPECS,
    DropZoneCueResult,
    DropZoneSensorConfig,
    FriendlyZoneSensorVerifier,
    PayloadMonitor,
    PayloadMonitorConfig,
    PayloadStatus,
    SensorStatus,
    SensorValidator,
    default_sensors,
)


def _nominal_statuses() -> dict[str, SensorStatus]:
    sensors = default_sensors(20261217)
    return {
        name: SensorValidator(DEFAULT_SENSOR_SPECS[name]).validate(model.sample(0.0), 0.0)
        for name, model in sensors.items()
    }


def _status_with_values(sensor: str, updates: dict[str, Any]) -> SensorStatus:
    base = _nominal_statuses()[sensor]
    assert base.value is not None
    values = dict(base.value)
    values.update(updates)
    return replace(base, value=values)


def _verify_nominal(
    verifier: FriendlyZoneSensorVerifier | None = None,
    *,
    site_id: str = "RELIEF-ALPHA",
    operator_confirmed: bool = True,
    statuses: dict[str, SensorStatus] | None = None,
) -> DropZoneCueResult:
    active = verifier or FriendlyZoneSensorVerifier()
    resolved = statuses or _nominal_statuses()
    return active.verify(
        site_id,
        resolved["gnss"],
        resolved["camera"],
        resolved["lidar"],
        operator_confirmed,
    )


def test_nominal_friendly_zone_cues_pass_all_mandatory_checks() -> None:
    result = _verify_nominal()
    assert result.friendly
    assert result.site_ok and result.rtk_ok and result.marker_ok
    assert result.occupancy_clear and result.operator_confirmed
    assert result.friendly_confidence >= 0.85
    assert result.rtk_distance_m is not None
    assert result.rtk_distance_m == pytest.approx(math.hypot(4.0, 2.0), abs=0.2)
    assert result.rtk_status == "FIXED"
    assert result.marker_id == "FIDUCIAL-7"
    assert result.marker_quality is not None and result.marker_quality >= 0.80
    assert result.occupancy == "CLEAR"
    assert result.reasons == ()


@pytest.mark.parametrize(
    ("site_id", "operator_confirmed", "expected_reason"),
    [
        ("RELIEF-CHARLIE", True, "site_id_unknown_or_mismatch"),
        ("RELIEF-ALPHA", False, "operator_zone_not_confirmed"),
    ],
)
def test_site_mismatch_and_missing_operator_confirmation_are_not_friendly(
    site_id: str, operator_confirmed: bool, expected_reason: str
) -> None:
    result = _verify_nominal(site_id=site_id, operator_confirmed=operator_confirmed)
    assert not result.friendly
    assert expected_reason in result.reasons


def test_operator_cue_is_mandatory_even_when_weighted_confidence_is_high() -> None:
    result = _verify_nominal(operator_confirmed=False)
    assert not result.friendly
    assert result.friendly_confidence > 0.85
    assert "operator_zone_not_confirmed" in result.reasons


def test_invalid_gnss_status_is_fail_closed() -> None:
    statuses = _nominal_statuses()
    statuses["gnss"] = replace(
        statuses["gnss"],
        valid=False,
        fresh=False,
        value=None,
        faults=("STALE_TIMEOUT",),
    )
    result = _verify_nominal(statuses=statuses)
    assert not result.friendly
    assert not result.rtk_ok
    assert result.rtk_distance_m is None
    assert "rtk_invalid" in result.reasons


def test_rtk_float_and_outside_zone_are_not_friendly() -> None:
    statuses = _nominal_statuses()
    statuses["gnss"] = _status_with_values("gnss", {"rtk_status": "FLOAT"})
    float_result = _verify_nominal(statuses=statuses)
    assert not float_result.friendly
    assert not float_result.rtk_ok
    assert "rtk_not_fixed" in float_result.reasons

    far_statuses = _nominal_statuses()
    far_statuses["gnss"] = _status_with_values("gnss", {"lat_deg": 39.9262})
    far_result = _verify_nominal(statuses=far_statuses)
    assert not far_result.friendly
    assert far_result.rtk_distance_m is not None and far_result.rtk_distance_m > 30.0
    assert "rtk_outside_drop_zone" in far_result.reasons


@pytest.mark.parametrize(
    ("updates", "expected_reason"),
    [
        ({"marker_present": False, "marker_id": ""}, "marker_missing"),
        ({"marker_id": "FIDUCIAL-99"}, "marker_mismatch"),
        ({"marker_quality": 0.50}, "marker_quality_low"),
    ],
)
def test_camera_marker_mismatch_missing_or_low_quality_fails_closed(
    updates: dict[str, Any], expected_reason: str
) -> None:
    statuses = _nominal_statuses()
    statuses["camera"] = _status_with_values("camera", updates)
    result = _verify_nominal(statuses=statuses)
    assert not result.friendly
    assert not result.marker_ok
    assert expected_reason in result.reasons


def test_invalid_camera_status_is_fail_closed() -> None:
    statuses = _nominal_statuses()
    statuses["camera"] = replace(
        statuses["camera"], valid=False, fresh=False, value=None, faults=("STALE_TIMEOUT",)
    )
    result = _verify_nominal(statuses=statuses)
    assert not result.friendly
    assert not result.marker_ok
    assert "camera_invalid" in result.reasons


@pytest.mark.parametrize(
    ("updates", "expected_reason"),
    [
        ({"occupancy": "OCCUPIED"}, "drop_zone_occupancy_not_clear"),
        ({"occupancy": "UNKNOWN"}, "drop_zone_occupancy_unknown"),
        ({"quality": 0.50}, "occupancy_quality_low"),
    ],
)
def test_lidar_occupancy_unknown_occupied_or_low_quality_fails_closed(
    updates: dict[str, Any], expected_reason: str
) -> None:
    statuses = _nominal_statuses()
    statuses["lidar"] = _status_with_values("lidar", updates)
    result = _verify_nominal(statuses=statuses)
    assert not result.friendly
    assert not result.occupancy_clear
    assert expected_reason in result.reasons


def test_invalid_lidar_status_is_fail_closed() -> None:
    statuses = _nominal_statuses()
    statuses["lidar"] = replace(
        statuses["lidar"], valid=False, fresh=False, value=None, faults=("STALE_TIMEOUT",)
    )
    result = _verify_nominal(statuses=statuses)
    assert not result.friendly
    assert not result.occupancy_clear
    assert result.occupancy == "UNKNOWN"
    assert "lidar_invalid" in result.reasons


def test_confidence_below_threshold_blocks_even_when_all_mandatory_cues_pass() -> None:
    strict_config = DropZoneSensorConfig(min_friendly_confidence=0.995)
    verifier = FriendlyZoneSensorVerifier(strict_config)
    result = _verify_nominal(verifier)
    assert not result.friendly
    assert "friendly_confidence_below_threshold" in result.reasons
    assert 0.0 <= result.friendly_confidence <= 1.0


def test_evidence_dict_is_compatible_with_p3_drop_zone_evidence_fields() -> None:
    evidence = _verify_nominal().as_evidence_dict()
    assert evidence["site_id"] == "RELIEF-ALPHA"
    assert evidence["rtk_within_zone"] is True
    assert evidence["occupancy"] == "CLEAR"
    assert evidence["marker_id"] == "FIDUCIAL-7"
    assert evidence["operator_confirmed"] is True
    assert isinstance(evidence["rtk_distance_m"], float)
    assert isinstance(evidence["marker_quality"], float)


def test_payload_monitor_nominal_status_has_no_release_command() -> None:
    monitor = PayloadMonitor()
    status = monitor.evaluate(_nominal_statuses()["payload"])
    assert status.valid
    assert status.health == "NOMINAL"
    assert status.release_inhibit_flags == ()
    assert status.critical_faults == () and status.degraded_faults == ()
    assert status.cargo_mass_kg == pytest.approx(10.0, abs=0.05)
    assert status.cargo_cg_offset_m == pytest.approx(0.02, abs=0.005)
    assert status.lock_state == "LOCKED" and status.lock_valid
    assert status.actuator_feedback == "LOCKED"
    assert status.safe_arm_state == "ARMED"
    assert not hasattr(status, "release_command")
    assert not hasattr(monitor, "release")
    assert not hasattr(monitor, "command_release")


@pytest.mark.parametrize(
    ("updates", "expected_fault"),
    [
        ({"lock_state": "FAULT", "lock_valid": False}, "cargo_lock_invalid"),
        ({"lock_state": "UNLOCKED"}, "cargo_lock_invalid"),
        ({"lock_valid": False}, "cargo_lock_invalid"),
        ({"actuator_feedback": "FAULT"}, "cargo_actuator_fault"),
        ({"actuator_feedback": "UNKNOWN"}, "cargo_actuator_fault"),
        ({"safe_arm_state": "FAULT"}, "safe_arm_fault"),
    ],
)
def test_payload_critical_faults_are_flagged_and_inhibit(
    updates: dict[str, Any], expected_fault: str
) -> None:
    status = PayloadMonitor().evaluate(_status_with_values("payload", updates))
    assert status.valid
    assert status.health == "CRITICAL"
    assert expected_fault in status.critical_faults
    assert expected_fault in status.release_inhibit_flags
    assert expected_fault in status.health_faults


def test_safe_arm_locked_is_an_inhibit_flag_but_not_a_health_fault() -> None:
    status = PayloadMonitor().evaluate(
        _status_with_values("payload", {"safe_arm_state": "SAFE_LOCKED"})
    )
    assert status.health == "NOMINAL"
    assert "safe_arm_not_armed" in status.release_inhibit_flags
    assert "safe_arm_not_armed" not in status.health_faults


@pytest.mark.parametrize(
    ("updates", "expected_fault", "expected_health"),
    [
        ({"cargo_mass_kg": 0.0}, "cargo_mass_out_of_limits", "DEGRADED"),
        ({"cargo_mass_kg": 25.01}, "cargo_mass_out_of_limits", "DEGRADED"),
        ({"cargo_mass_kg": 30.0}, "cargo_mass_out_of_limits", "DEGRADED"),
        ({"cargo_cg_offset_m": 0.26}, "cargo_cg_out_of_limits", "DEGRADED"),
        ({"cargo_cg_offset_m": -0.26}, "cargo_cg_out_of_limits", "DEGRADED"),
        ({"payload_quality": 0.59}, "payload_quality_low", "DEGRADED"),
    ],
)
def test_payload_degraded_faults_are_flagged_and_inhibit(
    updates: dict[str, Any], expected_fault: str, expected_health: str
) -> None:
    status = PayloadMonitor().evaluate(_status_with_values("payload", updates))
    assert status.valid
    assert status.health == expected_health
    assert expected_fault in status.degraded_faults
    assert expected_fault in status.release_inhibit_flags


def test_payload_limits_are_inclusive_and_custom_config_is_honored() -> None:
    at_limits = _status_with_values(
        "payload",
        {"cargo_mass_kg": 25.0, "cargo_cg_offset_m": 0.25, "payload_quality": 0.60},
    )
    status = PayloadMonitor().evaluate(at_limits)
    assert status.health == "NOMINAL"
    assert status.release_inhibit_flags == ()
    custom = PayloadMonitor(PayloadMonitorConfig(max_cargo_mass_kg=15.0))
    custom_status = custom.evaluate(_status_with_values("payload", {"cargo_mass_kg": 20.0}))
    assert "cargo_mass_out_of_limits" in custom_status.degraded_faults


def test_payload_sensor_invalid_is_fail_closed() -> None:
    status = PayloadMonitor().evaluate(
        SensorStatus(
            sensor="payload",
            valid=False,
            fresh=False,
            age_s=0.5,
            value=None,
            faults=("STALE_TIMEOUT",),
        )
    )
    assert not status.valid
    assert status.health == "INVALID"
    assert "payload_data_invalid" in status.release_inhibit_flags
    assert status.health_faults == ("payload_data_invalid",)
    assert status.warnings == ("payload_data_invalid",)


def test_payload_status_with_nonfinite_values_is_invalid() -> None:
    status = PayloadMonitor().evaluate(
        _status_with_values("payload", {"cargo_mass_kg": float("nan")})
    )
    assert not status.valid
    assert status.health == "INVALID"
    assert isinstance(status, PayloadStatus)
    assert "payload_data_invalid" in status.release_inhibit_flags
