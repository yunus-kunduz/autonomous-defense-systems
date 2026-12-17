"""Cross-check GNU Octave/MATLAB-compatible reference numbers against Python."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from estimation_fusion import (
    Measurement,
    NavigationEKF,
    ProcessNoiseConfig,
    SensorNoiseConfig,
    initial_covariance,
    measurement_covariance,
    measurement_function,
    measurement_jacobian,
    process_noise_covariance,
    wrap_angle,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
OCTAVE_JSON = PROJECT_ROOT / "12-results-and-evidence" / "p5" / "p5_octave_results.json"


def test_octave_matlab_reference_matches_python_models() -> None:
    assert OCTAVE_JSON.exists(), "Run 05-estimation-and-sensor-fusion/matlab/run_p5_octave.m"
    reference = json.loads(OCTAVE_JSON.read_text(encoding="utf-8"))
    config = ProcessNoiseConfig()
    sensor = SensorNoiseConfig()
    q = process_noise_covariance(0.02, config)
    assert reference["q_pp"] == pytest.approx(q[0, 0], rel=1e-12)
    assert reference["q_pv"] == pytest.approx(q[0, 3], rel=1e-12)
    assert reference["q_vv"] == pytest.approx(q[3, 3], rel=1e-12)
    assert reference["q_psi"] == pytest.approx(q[6, 6], rel=1e-12)
    assert reference["q_r"] == pytest.approx(q[7, 7], rel=1e-12)
    x0 = np.array([100.0, 200.0, -50.0, 12.0, 2.0, -0.5, 0.3, 0.02], dtype=np.float64) + np.array(
        [6.0, -5.0, 4.0, -0.4, 0.3, -0.2, 0.04, -0.004], dtype=np.float64
    )
    x0[6] = wrap_angle(float(x0[6]))
    truth_like = np.array([100.0, 200.0, -50.0, 12.0, 2.0, -0.5, 0.3, 0.02])
    h_gnss = measurement_function("gnss", truth_like, sensor)
    np.testing.assert_allclose(reference["h_gnss"], h_gnss, rtol=0, atol=1e-12)
    assert reference["h_baro"] == pytest.approx(measurement_function("baro", truth_like, sensor)[0])
    assert reference["h_air"] == pytest.approx(
        measurement_function("airspeed", truth_like, sensor)[0]
    )
    assert reference["h_mag"] == pytest.approx(
        measurement_function("magnetometer", truth_like, sensor)[0]
    )
    h_air = measurement_jacobian("airspeed", truth_like, sensor)
    assert reference["h_air_dn"] == pytest.approx(h_air[0, 3])
    assert reference["h_air_de"] == pytest.approx(h_air[0, 4])
    z_values = truth_like[:6] + np.array([1.0, -0.7, 0.9, 0.1, -0.05, 0.08])
    filt = NavigationEKF(
        process_config=config,
        sensor_config=sensor,
        initial=x0,
        initial_covariance_matrix=initial_covariance(),
    )
    outcome = filt.update(Measurement("gnss", 0.0, tuple(float(v) for v in z_values)))
    assert outcome.accepted
    assert outcome.nis == pytest.approx(reference["update_nis"], rel=1e-10)
    np.testing.assert_allclose(filt.state, reference["post_state"], rtol=0, atol=1e-9)
    assert float(np.trace(filt.covariance)) == pytest.approx(reference["post_trace"], rel=1e-10)
    assert filt.uncertainty_m == pytest.approx(reference["post_uncertainty_m"], rel=1e-10)
    assert reference["wrap_check"] == pytest.approx(-np.pi, abs=1e-12)
    assert reference["gate_df1"] == pytest.approx(10.827566)
    assert reference["gate_df6"] == pytest.approx(22.457745)
    assert measurement_covariance("gnss", sensor)[0, 0] == pytest.approx(2.25)
