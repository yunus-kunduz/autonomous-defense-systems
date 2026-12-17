"""P5 scenario matrix, degradation, consistency, Monte Carlo and boundary tests."""

from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pytest
from sensor_health import DropZoneCueResult, HealthReport

from estimation_fusion import (
    FILTER_KINDS,
    ScenarioDefinition,
    ScenarioFault,
    build_scenario_catalogue,
    dropzone_status_from_p4,
    positive_definite,
    run_monte_carlo,
    run_scenario,
    scenario_by_name,
)


def test_scenario_catalogue_has_expected_names_and_windows() -> None:
    catalogue = build_scenario_catalogue()
    names = [item.name for item in catalogue]
    assert len(catalogue) == 10
    assert len(set(names)) == 10
    assert names == [
        "nominal",
        "gnss_denied",
        "gnss_spoof",
        "gnss_velocity_outlier",
        "gnss_short_dropout",
        "baro_bias",
        "airspeed_bias",
        "mag_interference",
        "high_noise",
        "imu_accel_bias",
    ]
    assert FILTER_KINDS == ("EKF", "UKF", "PF")
    denied = scenario_by_name("gnss_denied")
    assert denied.active_fault("gnss", 4.99) is None
    assert denied.active_fault("gnss", 5.0) is not None
    assert denied.active_fault("gnss", 14.99) is not None
    assert denied.active_fault("gnss", 15.0) is None
    assert scenario_by_name("nominal").active_fault("gnss", 5.0) is None


def test_scenario_and_fault_validation_errors() -> None:
    with pytest.raises(ValueError):
        ScenarioFault("bad-sensor", "DROPOUT", 1.0, 2.0)
    with pytest.raises(ValueError):
        ScenarioFault("gnss", "BAD_KIND", 1.0, 2.0)
    with pytest.raises(ValueError):
        ScenarioFault("gnss", "DROPOUT", 2.0, 2.0)
    with pytest.raises(ValueError):
        ScenarioDefinition(
            "overlap",
            "overlapping windows",
            faults=(
                ScenarioFault("gnss", "DROPOUT", 2.0, 5.0),
                ScenarioFault("gnss", "DROPOUT", 4.0, 6.0),
            ),
        )
    with pytest.raises(ValueError):
        ScenarioDefinition(
            "too-long",
            "window beyond duration",
            duration_s=5.0,
            faults=(ScenarioFault("gnss", "DROPOUT", 4.0, 6.0),),
        )
    with pytest.raises(ValueError):
        ScenarioDefinition("bad-duration", "x", duration_s=0.0)
    with pytest.raises(ValueError):
        ScenarioDefinition("bad-dt", "x", dt_s=-0.1)
    with pytest.raises(ValueError):
        ScenarioDefinition("bad-seed", "x", seed=-1)
    with pytest.raises(ValueError):
        ScenarioDefinition("few-particles", "x", n_particles=5)
    with pytest.raises(KeyError):
        scenario_by_name("does-not-exist")
    with pytest.raises(ValueError):
        run_scenario(scenario_by_name("nominal"), "BAD")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        run_monte_carlo(scenario_by_name("nominal"), "EKF", ())


def test_nominal_ekf_ukf_consistency_and_covariance_checks() -> None:
    nominal = run_scenario(scenario_by_name("nominal"), "EKF")
    nominal_ukf = run_scenario(scenario_by_name("nominal"), "UKF")
    summary = nominal.summary
    summary_ukf = nominal_ukf.summary
    assert summary.rmse_position_m < 1.0
    assert summary.rmse_velocity_mps < 0.5
    assert summary.rmse_heading_deg < 2.0
    assert 0.3 < summary.mean_nees < 2.5
    assert summary.final_mode == "NOMINAL"
    assert summary.modes_seen == ("NOMINAL",)
    assert summary.final_confidence_index > 0.9
    assert summary.accepted_updates > 600
    assert summary.rejected_updates <= 5
    assert summary.invalid_measurements == 0
    assert summary.max_position_uncertainty_m < 5.0
    assert positive_definite(nominal.covariance_final)
    assert nominal_ukf.metrics.accepted_updates == nominal.metrics.accepted_updates
    assert summary_ukf.rmse_position_m == pytest.approx(summary.rmse_position_m, abs=0.01)
    assert summary_ukf.mean_nees == pytest.approx(summary.mean_nees, abs=0.01)
    assert np.all(np.isfinite(nominal.estimates))
    assert np.all(np.isfinite(nominal.covariance_diagonal))
    assert nominal.estimates.shape[0] == 1000
    assert nominal.time_s[-1] == pytest.approx(19.98)
    assert nominal.metrics.mean_nis is not None
    assert 0.0 < nominal.metrics.mean_nis < 5.0


def test_gnss_denied_graceful_degradation_recovery() -> None:
    nominal = run_scenario(scenario_by_name("nominal"), "EKF")
    denied = run_scenario(scenario_by_name("gnss_denied"), "EKF")
    summary = denied.summary
    assert summary.invalid_measurements == 50
    assert summary.gnss_accepted == 50
    assert summary.gnss_rejected == 0
    assert "NOMINAL" in summary.modes_seen
    assert "DEGRADED_GNSS" in summary.modes_seen
    assert "INVALID" not in summary.modes_seen
    assert summary.degraded_gnss_steps > 300
    assert summary.final_mode == "NOMINAL"
    assert summary.final_position_error_m < 2.0
    assert summary.max_position_uncertainty_m < 10.0
    assert summary.max_position_uncertainty_m >= nominal.summary.max_position_uncertainty_m
    assert 0.3 < summary.mean_nees < 3.0
    assert summary.final_confidence_index > 0.7
    assert positive_definite(denied.covariance_final)
    assert denied.metrics.last_gnss_timestamp_s is not None
    assert denied.metrics.last_gnss_timestamp_s > 15.0


def test_spoof_and_velocity_outlier_rejected_by_gate() -> None:
    for name, min_gnss_rejects in (
        ("gnss_spoof", 20),
        ("gnss_velocity_outlier", 5),
    ):
        result = run_scenario(scenario_by_name(name), "EKF")
        summary = result.summary
        assert summary.gnss_rejected >= min_gnss_rejects
        assert summary.rejected_by_innovation >= min_gnss_rejects
        assert summary.final_position_error_m < 2.0
        assert summary.final_position_uncertainty_m < 3.0
        assert summary.final_mode == "NOMINAL"
        assert summary.mean_nees < 2.0
        assert positive_definite(result.covariance_final)
    spoof_ukf = run_scenario(scenario_by_name("gnss_spoof"), "UKF").summary
    assert spoof_ukf.gnss_rejected >= 20
    assert spoof_ukf.final_position_error_m < 2.0


def test_baro_airspeed_and_mag_bias_interference_are_gated() -> None:
    expectations = (
        ("baro_bias", 70, "baro"),
        ("airspeed_bias", 50, "airspeed"),
        ("mag_interference", 40, "magnetometer"),
    )
    for name, min_rejects, kind in expectations:
        result = run_scenario(scenario_by_name(name), "EKF")
        summary = result.summary
        assert summary.rejected_by_innovation >= min_rejects
        assert summary.final_position_error_m < 2.0
        assert summary.final_mode == "NOMINAL"
        assert summary.mean_nees < 2.0
        assert summary.rmse_heading_deg < 2.0
        gated = [
            outcome
            for outcome in result.update_outcomes
            if outcome.kind == kind and outcome.reason == "GATED"
        ]
        assert len(gated) >= min_rejects
        assert all(math.isfinite(outcome.nis) for outcome in gated)
        assert positive_definite(result.covariance_final)


def test_high_noise_degrades_accuracy_and_confidence() -> None:
    nominal_result = run_scenario(scenario_by_name("nominal"), "EKF").summary
    noisy_result = run_scenario(scenario_by_name("high_noise"), "EKF").summary
    assert noisy_result.rmse_position_m > nominal_result.rmse_position_m
    assert noisy_result.rmse_heading_deg > nominal_result.rmse_heading_deg
    assert noisy_result.final_confidence_index < nominal_result.final_confidence_index
    assert noisy_result.max_position_uncertainty_m > nominal_result.max_position_uncertainty_m
    assert noisy_result.final_mode == "NOMINAL"
    assert noisy_result.invalid_measurements == 0
    assert 0.3 < noisy_result.mean_nees < 2.5


def test_unmodelled_imu_accel_bias_changes_consistency_without_lock() -> None:
    nominal = run_scenario(scenario_by_name("nominal"), "EKF").summary
    biased = run_scenario(scenario_by_name("imu_accel_bias"), "EKF").summary
    assert biased.mean_nees > nominal.mean_nees
    assert biased.final_mode == "NOMINAL"
    assert biased.final_position_error_m < 2.0
    assert biased.max_position_uncertainty_m < 5.0
    assert biased.gnss_accepted < nominal.gnss_accepted
    assert biased.final_position_uncertainty_m < 3.0


def test_particle_filter_nominal_and_gnss_denied_reference_runs() -> None:
    nominal_def = scenario_by_name("nominal")
    nominal = run_scenario(nominal_def, "PF")
    assert nominal.summary.rmse_position_m < 3.0
    assert nominal.summary.final_position_error_m < 2.0
    assert nominal.summary.final_mode == "NOMINAL"
    assert nominal.summary.invalid_measurements == 0
    assert positive_definite(nominal.covariance_final)
    repeat = run_scenario(nominal_def, "PF")
    np.testing.assert_allclose(repeat.estimates[-1], nominal.estimates[-1], rtol=0, atol=1e-12)
    denied = run_scenario(scenario_by_name("gnss_denied"), "PF")
    assert denied.summary.invalid_measurements == 50
    assert "DEGRADED_GNSS" in denied.summary.modes_seen
    assert denied.summary.final_mode == "NOMINAL"
    assert denied.summary.rmse_position_m < 5.0
    assert denied.summary.max_position_uncertainty_m < 10.0
    assert positive_definite(denied.covariance_final)
    spoof = run_scenario(scenario_by_name("gnss_spoof"), "PF")
    assert spoof.summary.gnss_rejected >= 20
    assert spoof.summary.final_position_error_m < 2.0


def test_monte_carlo_aggregation_and_seed_recording() -> None:
    base = ScenarioDefinition(
        "mc_nominal",
        "Short nominal Monte Carlo scenario",
        duration_s=4.0,
    )
    result = run_monte_carlo(base, "EKF", (101, 202, 303))
    assert result.runs == 3
    assert result.seeds == (101, 202, 303)
    assert result.scenario_name == "mc_nominal"
    assert result.filter_kind == "EKF"
    assert result.position_rmse_mean_m > 0.0
    assert result.position_rmse_std_m >= 0.0
    assert result.nees_mean > 0.0
    assert result.nis_mean > 0.0
    assert result.all_modes == ("NOMINAL",)
    payload = result.as_dict()
    assert payload["seeds"] == [101, 202, 303]
    assert payload["runs"] == 3
    assert isinstance(payload["all_modes"], list)
    # Different seeds must not silently collapse to a single cached run.
    different = run_monte_carlo(base, "EKF", (101, 999, 303))
    assert different.position_rmse_mean_m != pytest.approx(result.position_rmse_mean_m)


def test_p4_health_and_dropzone_status_are_consumed_read_only() -> None:
    report = HealthReport(
        overall="DEGRADED",
        sensor_faults={},
        actuator_faults=(),
        structural_faults=(),
        payload_faults=(),
        active_faults=(),
        new_faults=(),
        cleared_faults=(),
        invalid_sensors=(),
        degraded_modes=("GNSS_DEGRADED",),
    )
    cue = DropZoneCueResult(
        site_ok=True,
        rtk_ok=True,
        marker_ok=True,
        occupancy_clear=True,
        operator_confirmed=True,
        site_id="DZ-01",
        rtk_distance_m=0.4,
        rtk_status="RTK_FIXED",
        marker_id="FID-1",
        marker_quality=0.93,
        occupancy="CLEAR",
        occupancy_quality=0.9,
        friendly_confidence=0.95,
        friendly=True,
        reasons=(),
    )
    status = dropzone_status_from_p4(cue)
    assert status["friendly"] is True
    assert status["confidence"] == pytest.approx(0.95)
    assert status["reasons"] == []
    assert "release_command" not in status
    assert report.health_ok_for_release is True
    assert (
        run_scenario(
            replace(scenario_by_name("nominal"), duration_s=2.0), "EKF", health_report=report
        ).summary.invalid_measurements
        == 0
    )
