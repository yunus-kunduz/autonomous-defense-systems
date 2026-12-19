"""P5 navigation model, EKF/UKF/PF, and integrity tests."""

from __future__ import annotations

import math

import numpy as np
import pytest
from sensor_health import HealthReport

from estimation_fusion import (
    GNSS_DIM,
    STATE_DIM,
    EstimatorMode,
    Measurement,
    NavigationEKF,
    NavigationUKF,
    ParticleFilter,
    ProcessNoiseConfig,
    SensorNoiseConfig,
    initial_covariance,
    initial_state,
    innovation_gate_threshold,
    measurement_covariance,
    measurement_function,
    measurement_is_healthy,
    measurement_jacobian,
    positive_definite,
    process_noise_covariance,
    run_scenario,
    scenario_by_name,
    wrap_angle,
)
from estimation_fusion.models import (
    control_matrix,
    state_transition,
    transition_matrix,
)
from estimation_fusion.models import measurement_covariance as _cov
from estimation_fusion.models import process_noise_covariance as _q
from estimation_fusion.scenario import initial_estimate


def _gnss_measurement(
    time_s: float,
    values: tuple[float, ...],
    valid: bool = True,
) -> Measurement:
    return Measurement("gnss", time_s, values, valid, "test")


def test_wrap_angle_and_initial_state() -> None:
    assert wrap_angle(0.0) == 0.0
    assert math.isclose(wrap_angle(3.0 * math.pi), -math.pi, abs_tol=1e-12)
    assert math.isclose(wrap_angle(-3.0 * math.pi), -math.pi, abs_tol=1e-12)
    state = initial_state(
        position_ned_m=(1.0, 2.0, -3.0),
        velocity_ned_mps=(4.0, 5.0, 6.0),
        heading_rad=0.2,
        yaw_rate_rps=0.01,
    )
    assert state.shape == (STATE_DIM,)
    assert positive_definite(initial_covariance())


def test_state_transition_matches_manual_constant_acceleration() -> None:
    state = initial_state(position_ned_m=(10.0, -5.0, -100.0), velocity_ned_mps=(12.0, 3.0, -0.5))
    accel = np.array([1.0, -2.0, 0.5], dtype=np.float64)
    dt = 0.02
    moved = state_transition(state, accel, dt)
    expected_p = state[:3] + state[3:6] * dt + 0.5 * accel * dt * dt
    expected_v = state[3:6] + accel * dt
    np.testing.assert_allclose(moved[:3], expected_p, rtol=0, atol=1e-12)
    np.testing.assert_allclose(moved[3:6], expected_v, rtol=0, atol=1e-12)
    assert moved.shape == (STATE_DIM,)
    F = transition_matrix(dt)
    G = control_matrix(dt)
    np.testing.assert_allclose(F @ state + G @ accel, moved, rtol=0, atol=1e-12)
    with pytest.raises(ValueError):
        transition_matrix(0.0)
    with pytest.raises(ValueError):
        state_transition(state, np.zeros(2), dt)


def test_process_noise_covariance_is_positive_definite_and_scales() -> None:
    config = ProcessNoiseConfig()
    q_small = process_noise_covariance(0.01, config)
    q_large = process_noise_covariance(0.05, config)
    for cov in (q_small, q_large):
        assert np.allclose(cov, cov.T)
        assert float(np.min(np.linalg.eigvalsh(cov))) >= -1e-12
    assert q_large[0, 0] > q_small[0, 0]
    assert q_large[3, 3] > q_small[3, 3]
    with pytest.raises(ValueError):
        ProcessNoiseConfig(accel_sigma_mps2=-1.0)
    with pytest.raises(ValueError):
        process_noise_covariance(0.0, config)


def test_measurement_models_and_jacobians_nominal_values() -> None:
    config = SensorNoiseConfig()
    state = initial_state(
        position_ned_m=(100.0, 200.0, -50.0),
        velocity_ned_mps=(12.0, 2.0, -0.5),
        heading_rad=0.3,
        yaw_rate_rps=0.02,
    )
    gnss = measurement_function("gnss", state, config)
    np.testing.assert_allclose(gnss, [100.0, 200.0, -50.0, 12.0, 2.0, -0.5])
    assert measurement_function("baro", state, config)[0] == 50.0
    airspeed = math.hypot(12.0 - config.wind_n_mps, 2.0 - config.wind_e_mps)
    assert measurement_function("airspeed", state, config)[0] == pytest.approx(airspeed)
    assert measurement_function("magnetometer", state, config)[0] == pytest.approx(
        wrap_angle(0.3 + config.magnetic_declination_rad)
    )
    h_gnss = measurement_jacobian("gnss", state, config)
    assert h_gnss.shape == (GNSS_DIM, STATE_DIM)
    np.testing.assert_allclose(h_gnss[:, :GNSS_DIM], np.eye(GNSS_DIM))
    assert np.all(h_gnss[:, GNSS_DIM:] == 0.0)
    h_baro = measurement_jacobian("baro", state, config)
    assert h_baro[0, 2] == -1.0
    h_air = measurement_jacobian("airspeed", state, config)
    air_n = 12.0 - config.wind_n_mps
    air_e = 2.0 - config.wind_e_mps
    assert h_air[0, 3] == pytest.approx(air_n / airspeed)
    assert h_air[0, 4] == pytest.approx(air_e / airspeed)
    h_mag = measurement_jacobian("magnetometer", state, config)
    assert h_mag[0, 6] == 1.0
    assert measurement_covariance("gnss", config).shape == (GNSS_DIM, GNSS_DIM)
    assert measurement_covariance("baro", config)[0, 0] == config.baro_sigma_m**2
    assert _cov("airspeed", config)[0, 0] == config.airspeed_sigma_mps**2
    assert _q(0.02, ProcessNoiseConfig()).shape == (STATE_DIM, STATE_DIM)


def test_measurement_and_config_validation() -> None:
    with pytest.raises(ValueError):
        Measurement("gnss", 0.0, (1.0, 2.0))
    with pytest.raises(ValueError):
        Measurement("baro", -1.0, (1.0,))
    with pytest.raises(ValueError):
        Measurement("baro", 0.0, (math.nan,))
    with pytest.raises(ValueError):
        SensorNoiseConfig(gnss_horizontal_sigma_m=0.0)
    with pytest.raises(ValueError):
        SensorNoiseConfig(gate_probability=0.95)
    with pytest.raises(ValueError):
        innovation_gate_threshold(9)
    assert innovation_gate_threshold(1) < innovation_gate_threshold(6)


def test_ekf_and_ukf_accept_nominal_measurement_and_reject_invalid() -> None:
    config = SensorNoiseConfig()
    truth = initial_state()
    for filter_cls in (NavigationEKF, NavigationUKF):
        nav = filter_cls(sensor_config=config)
        measurement = Measurement(
            "gnss",
            0.0,
            tuple(float(v) for v in truth[:6]),
            True,
            "test",
        )
        result = nav.update(measurement)
        assert result.accepted, result
        assert result.reason == "ACCEPTED"
        assert nav.metrics.accepted_updates == 1
        assert nav.metrics.gnss_accepted == 1
        assert nav.metrics.mean_nis is not None and nav.metrics.mean_nis < 10.0
        assert positive_definite(nav.covariance)
        assert nav.mode() is EstimatorMode.NOMINAL
        before_invalid = nav.metrics.invalid_measurements
        bad = Measurement("baro", 0.0, (50.0,), False, "test")
        rejected = nav.update(bad)
        assert not rejected.accepted
        assert rejected.reason == "INVALID"
        assert nav.metrics.invalid_measurements == before_invalid + 1


def test_ekf_ukf_predict_and_mode_transitions() -> None:
    config = SensorNoiseConfig()
    accel = np.array([0.2, -0.1, 0.0], dtype=np.float64)
    for filter_cls in (NavigationEKF, NavigationUKF):
        nav = filter_cls(sensor_config=config)
        truth = initial_state()
        for _ in range(100):
            nav.predict(accel, 0.02)
            truth = state_transition(truth, accel, 0.02)
            nav.update(
                Measurement(
                    "gnss",
                    nav.time_s,
                    tuple(float(v) for v in truth[:6]),
                    True,
                    "test",
                )
            )
        assert nav.time_s == pytest.approx(2.0)
        assert nav.mode() is EstimatorMode.NOMINAL
        assert nav.gnss_age_s < 0.05
        assert 0.0 < nav.confidence_index <= 1.0
        assert positive_definite(nav.covariance)


def test_out_of_sequence_measurement_rejected_without_corrupting_metrics() -> None:
    nav = NavigationEKF()
    truth = initial_state()
    first = _gnss_measurement(0.0, tuple(float(v) for v in truth[:6]))
    assert nav.update(first).accepted
    accepted_before = nav.metrics.accepted_updates
    # Same timestamp is allowed (multiple sensors at one epoch), but strictly
    # older than the last processed timestamp must be rejected.
    nav.metrics.last_measurement_timestamp_s = 1.0
    stale = Measurement("baro", 0.5, (50.0,), True, "test")
    result = nav.update(stale)
    assert not result.accepted
    assert result.reason == "OUT_OF_SEQUENCE"
    assert nav.metrics.out_of_sequence_rejections == 1
    assert nav.metrics.accepted_updates == accepted_before
    live = Measurement("baro", 1.0, (50.0,), True, "test")
    assert nav.update(live).reason == "ACCEPTED"


def test_rejected_measurement_does_not_poison_sequence_watermark() -> None:
    nav = NavigationEKF()
    truth = initial_state()
    assert nav.update(_gnss_measurement(0.0, tuple(float(v) for v in truth[:6]))).accepted
    # A future-timestamped outlier is gated out by the innovation gate...
    spoof = _gnss_measurement(500.0, (80.0, 20.0, -40.0, 20.0, 0.0, 0.0))
    result = nav.update(spoof)
    assert not result.accepted
    assert result.reason == "GATED"
    # ...and must not advance the watermark: a later valid measurement with a
    # lower timestamp is still processed instead of being rejected.
    assert nav.metrics.last_measurement_timestamp_s == pytest.approx(0.0)
    baro = Measurement("baro", 10.0, (50.0,), True, "test")
    assert nav.update(baro).accepted


def test_accepted_measurement_defines_sequence_watermark() -> None:
    nav = NavigationEKF()
    truth = initial_state()
    assert nav.update(_gnss_measurement(500.0, tuple(float(v) for v in truth[:6]))).accepted
    assert nav.metrics.last_measurement_timestamp_s == pytest.approx(500.0)
    # The watermark follows the last *accepted* timestamp, so an older sample
    # is still out of sequence even when the accepted one was in the future.
    older = Measurement("baro", 10.0, (50.0,), True, "test")
    result = nav.update(older)
    assert not result.accepted
    assert result.reason == "OUT_OF_SEQUENCE"


def test_innovation_gate_rejects_large_spoof_and_keeps_covariance_bounded() -> None:
    nav = NavigationEKF()
    truth = initial_state()
    assert nav.update(_gnss_measurement(0.0, tuple(float(v) for v in truth[:6]))).accepted
    spoof = _gnss_measurement(0.1, (80.0, 20.0, -40.0, 20.0, 0.0, 0.0))
    result = nav.update(spoof)
    assert not result.accepted
    assert result.reason == "GATED"
    assert result.nis > innovation_gate_threshold(GNSS_DIM)
    assert nav.metrics.gnss_rejected == 1
    assert positive_definite(nav.covariance)
    assert nav.mode() is EstimatorMode.NOMINAL


def test_particle_filter_initial_update_avoids_collapse_and_is_reproducible() -> None:
    config = SensorNoiseConfig()
    truth = initial_state()
    first = ParticleFilter(sensor_config=config, n_particles=300, seed=11)
    second = ParticleFilter(sensor_config=config, n_particles=300, seed=11)
    measurement = _gnss_measurement(0.0, tuple(float(v) for v in truth[:6]))
    result_first = first.update(measurement)
    result_second = second.update(measurement)
    assert result_first.accepted and result_second.accepted
    assert result_first.nis == pytest.approx(result_second.nis)
    np.testing.assert_allclose(first.state, second.state, rtol=0, atol=1e-12)
    assert 0.5 < first.uncertainty_m < 5.0
    assert first.effective_sample_size > 100.0
    assert positive_definite(first.covariance)


def test_particle_filter_predict_update_and_spoof_gate() -> None:
    pf = ParticleFilter(n_particles=300, seed=5)
    truth = initial_state()
    assert pf.update(_gnss_measurement(0.0, tuple(float(v) for v in truth[:6]))).accepted
    for _ in range(10):
        pf.predict(np.array([0.0, 0.0, 0.0]), 0.02)
    assert pf.pending_process_noise
    nav_state = pf.state
    baro = Measurement("baro", pf.time_s, (-float(nav_state[2]),), True, "test")
    assert pf.update(baro).accepted
    assert not pf.pending_process_noise
    spoof = Measurement(
        "gnss",
        pf.time_s,
        (nav_state[0] + 100.0, nav_state[1] + 30.0, nav_state[2] + 20.0, 20.0, 0.0, 0.0),
        True,
        "test",
    )
    result = pf.update(spoof)
    assert not result.accepted
    assert result.reason == "GATED"
    assert positive_definite(pf.covariance)
    assert pf.time_s == pytest.approx(0.2)


def test_p5_consumes_p4_health_report_flags_without_release_path() -> None:
    healthy = HealthReport(
        overall="NOMINAL",
        sensor_faults={},
        actuator_faults=(),
        structural_faults=(),
        payload_faults=(),
        active_faults=(),
        new_faults=(),
        cleared_faults=(),
        invalid_sensors=(),
        degraded_modes=(),
    )
    gnss = _gnss_measurement(0.0, (0.0, 0.0, -50.0, 12.0, 2.0, 0.0))
    baro = Measurement("baro", 0.0, (50.0,), True, "test")
    assert measurement_is_healthy(gnss, healthy)
    assert healthy.health_ok_for_release
    degraded = HealthReport(
        overall="CRITICAL",
        sensor_faults={"gnss": ("SPOOF",)},
        actuator_faults=(),
        structural_faults=(),
        payload_faults=(),
        active_faults=("gnss:SPOOF",),
        new_faults=("gnss:SPOOF",),
        cleared_faults=(),
        invalid_sensors=("gnss",),
        degraded_modes=("GNSS_DEGRADED",),
    )
    assert not measurement_is_healthy(gnss, degraded)
    assert measurement_is_healthy(baro, degraded)
    assert not degraded.health_ok_for_release
    result = run_scenario(scenario_by_name("nominal"), "EKF", health_report=degraded)
    assert result.metrics.invalid_measurements == 100
    assert result.metrics.gnss_accepted == 0
    assert not hasattr(result, "release_command")


def test_initial_estimate_is_offset_from_truth() -> None:
    truth = initial_state()
    estimate = initial_estimate()
    assert np.linalg.norm(estimate[:3] - truth[:3]) > 5.0
    assert np.array_equal(_gnss_measurement(0.0, (0.0, 0.0, 0.0, 0.0, 0.0, 0.0)).values, (0.0,) * 6)
