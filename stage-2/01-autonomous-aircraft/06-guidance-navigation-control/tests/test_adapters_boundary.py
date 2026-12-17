"""P6 read-only P4/P5 adapters and single-release-gate safety-boundary tests."""

from __future__ import annotations

from dataclasses import fields

import numpy as np
import pytest
from estimation_fusion import EstimatorMode
from estimation_fusion import ScenarioDefinition as P5ScenarioDefinition
from estimation_fusion import run_scenario as run_p5_scenario
from sensor_health import DropZoneCueResult, HealthReport, PayloadStatus

import gnc_fms
from gnc_fms import (
    FmsCommand,
    HealthGate,
    LandingCommand,
    LandingSiteStatus,
    PayloadMonitorView,
    health_gate,
    landing_site_from_p4,
    nav_from_p5,
    payload_monitor_view,
)


def _health_report(overall: str) -> HealthReport:
    return HealthReport(
        overall=overall,
        sensor_faults={"gnss": ("GNSS_DENIED",)} if overall != "NOMINAL" else {},
        actuator_faults=(),
        structural_faults=(),
        payload_faults=(),
        active_faults=("GNSS_DENIED", "IMU_BIAS") if overall != "NOMINAL" else (),
        new_faults=(),
        cleared_faults=(),
        invalid_sensors=("gnss",) if overall != "NOMINAL" else (),
        degraded_modes=("DEGRADED_GNSS",) if overall == "DEGRADED" else (),
    )


def _dropzone_cue() -> DropZoneCueResult:
    return DropZoneCueResult(
        site_ok=True,
        rtk_ok=True,
        marker_ok=True,
        occupancy_clear=True,
        operator_confirmed=True,
        site_id="DZ-RELIEF-A",
        rtk_distance_m=0.25,
        rtk_status="RTK_FIXED",
        marker_id="FID-01",
        marker_quality=0.94,
        occupancy="CLEAR",
        occupancy_quality=0.92,
        friendly_confidence=0.96,
        friendly=True,
        reasons=(),
    )


def _payload_status() -> PayloadStatus:
    return PayloadStatus(
        valid=True,
        payload_quality=0.92,
        cargo_mass_kg=12.5,
        cargo_cg_offset_m=0.05,
        lock_state="LOCKED",
        lock_valid=True,
        actuator_feedback="LOCKED",
        safe_arm_state="SAFE_LOCKED",
        warnings=(),
        release_inhibit_flags=("safe_arm_not_armed",),
        critical_faults=(),
        degraded_faults=(),
    )


def test_health_gate_is_status_only_and_deduplicates_flags() -> None:
    nominal = health_gate(_health_report("NOMINAL"))
    assert nominal.ok is True
    assert nominal.critical is False
    assert nominal.overall == "NOMINAL"
    assert nominal.flags == ()

    degraded = health_gate(_health_report("DEGRADED"))
    assert isinstance(degraded, HealthGate)
    assert degraded.ok is True
    assert degraded.critical is False
    assert degraded.flags == ("GNSS_DENIED", "IMU_BIAS", "gnss", "DEGRADED_GNSS")

    critical = health_gate(_health_report("CRITICAL"))
    assert critical.ok is False
    assert critical.critical is True
    assert {item.name for item in fields(HealthGate)} == {"overall", "ok", "critical", "flags"}


def test_landing_site_adapter_maps_p4_cues_and_independent_wind_checks() -> None:
    cue = _dropzone_cue()
    good = landing_site_from_p4(cue, wind_speed_mps=3.0, gust_mps=1.5)
    assert isinstance(good, LandingSiteStatus)
    assert good.site_id == "DZ-RELIEF-A"
    assert good.friendly is True
    assert good.rtk_ok is True
    assert good.marker_ok is True
    assert good.occupancy_clear is True
    assert good.obstacle_clear is True
    assert good.wind_ok is True
    assert good.gust_ok is True
    assert good.confidence == pytest.approx(0.96)
    assert good.rtk_distance_m == pytest.approx(0.25)
    assert good.marker_quality == pytest.approx(0.94)
    assert good.reasons == ()

    bad_wind = landing_site_from_p4(cue, wind_speed_mps=9.5, gust_mps=5.0, obstacle_clear=False)
    assert bad_wind.wind_ok is False
    assert bad_wind.gust_ok is False
    assert bad_wind.obstacle_clear is False
    assert "wind_limit_exceeded" in bad_wind.reasons
    assert "gust_limit_exceeded" in bad_wind.reasons
    assert "obstacle_not_clear" in bad_wind.reasons

    cue_with_reason = DropZoneCueResult(
        site_ok=False,
        rtk_ok=True,
        marker_ok=False,
        occupancy_clear=False,
        operator_confirmed=True,
        site_id="DZ-UNKNOWN",
        rtk_distance_m=None,
        rtk_status="RTK_FLOAT",
        marker_id="",
        marker_quality=None,
        occupancy="OCCUPIED",
        occupancy_quality=None,
        friendly_confidence=0.4,
        friendly=False,
        reasons=("site_id_unknown_or_mismatch", "marker_not_found"),
    )
    bad_site = landing_site_from_p4(cue_with_reason, wind_speed_mps=1.0, gust_mps=0.5)
    assert bad_site.friendly is False
    assert bad_site.marker_ok is False
    assert bad_site.occupancy_clear is False
    assert bad_site.site_id == "DZ-UNKNOWN"
    assert "site_id_unknown_or_mismatch" in bad_site.reasons
    assert "marker_not_found" in bad_site.reasons


def test_payload_monitor_view_is_explicitly_monitor_only() -> None:
    status = _payload_status()
    view = payload_monitor_view(status)
    assert isinstance(view, PayloadMonitorView)
    assert view.valid is True
    assert view.health == "NOMINAL"
    assert view.inhibit_flags == ("safe_arm_not_armed",)
    assert view.monitor_only is True
    assert {item.name for item in fields(PayloadMonitorView)} == {
        "valid",
        "health",
        "inhibit_flags",
        "monitor_only",
    }

    invalid = PayloadStatus(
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
    invalid_view = payload_monitor_view(invalid)
    assert invalid_view.valid is False
    assert invalid_view.health == "INVALID"
    assert invalid_view.monitor_only is True


def test_nav_from_p5_maps_read_only_navigation_status() -> None:
    # Short P5 reference run (20 particles not needed for EKF) for adapter testing.
    definition = P5ScenarioDefinition(
        name="adapter_short",
        description="Short P5 run for P6 adapter read-only test.",
        duration_s=1.0,
        n_particles=20,
    )
    result = run_p5_scenario(definition, "EKF")
    index = len(result.time_s) - 1
    nav = nav_from_p5(result, index)
    estimate = np.asarray(result.estimates[index], dtype=np.float64)
    expected_mode = result.modes[index]
    mode_value = (
        expected_mode.value if isinstance(expected_mode, EstimatorMode) else str(expected_mode)
    )
    assert nav.valid is True
    assert nav.mode == mode_value
    np.testing.assert_allclose(nav.position_ned_m, estimate[0:3])
    np.testing.assert_allclose(nav.velocity_ned_mps, estimate[3:6])
    assert nav.heading_rad == pytest.approx(float(estimate[6]))
    assert nav.position_uncertainty_m == pytest.approx(float(result.position_uncertainty_m[index]))
    assert nav.confidence == pytest.approx(float(result.confidence_index[index]))
    assert nav.timestamp_s == pytest.approx(float(result.time_s[index]))
    assert nav.gnss_age_s == (0.0 if mode_value == "NOMINAL" else 2.0)

    with pytest.raises(IndexError):
        nav_from_p5(result, len(result.time_s))
    with pytest.raises(IndexError):
        nav_from_p5(result, -1)


def test_p6_public_surface_exposes_no_release_weapon_or_effector_command() -> None:
    names = {name.lower() for name in gnc_fms.__all__}
    for forbidden in ("release", "weapon", "effector", "fire", "targeting"):
        assert all(forbidden not in name for name in names)
    assert not hasattr(gnc_fms, "release_cargo")
    assert not hasattr(gnc_fms, "fire_effector")
    for cls in (LandingCommand, FmsCommand, PayloadMonitorView):
        for item in fields(cls):
            field_name = item.name.lower()
            assert "release" not in field_name
            assert "cargo" not in field_name
            assert "weapon" not in field_name
            assert "effector" not in field_name
            assert "fire" not in field_name
    assert gnc_fms.payload_monitor_view(_payload_status()).monitor_only is True
