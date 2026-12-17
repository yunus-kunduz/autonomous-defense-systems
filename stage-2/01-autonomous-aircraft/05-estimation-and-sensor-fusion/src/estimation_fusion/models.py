"""P5 8-state navigation/heading estimation model and measurement definitions.

State vector (NED):
    x = [pn, pe, pd, vn, ve, vd, psi, r]

The model is an unarmed civil/industrial hybrid VTOL reference model. It fuses
IMU-like acceleration input with GNSS position/velocity, barometric altitude,
pitot/airspeed (with configured wind) and magnetometer heading. No weapon,
effector, targeting, firing, or cargo-release path exists in this module.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

import numpy as np
from numpy.typing import NDArray

FloatArray = NDArray[np.float64]
MeasurementKind = Literal["gnss", "baro", "airspeed", "magnetometer"]
GNSS_DIM = 6
STATE_DIM = 8

STATE_NAMES = ("pn_m", "pe_m", "pd_m", "vn_mps", "ve_mps", "vd_mps", "psi_rad", "yaw_rate_rps")
MEASUREMENT_KINDS: tuple[MeasurementKind, ...] = (
    "gnss",
    "baro",
    "airspeed",
    "magnetometer",
)

# 99.9% chi-square quantiles used by the innovation gate.
_CHI2_999: dict[int, float] = {
    1: 10.827566,
    2: 13.815511,
    3: 16.266236,
    4: 18.466826,
    5: 20.515006,
    6: 22.457745,
    7: 24.321887,
    8: 26.124482,
}


def wrap_angle(angle: float) -> float:
    """Wrap an angle in radians to [-pi, pi)."""
    wrapped = (angle + math.pi) % (2.0 * math.pi) - math.pi
    return float(wrapped)


def wrap_angle_array(angles: FloatArray) -> FloatArray:
    """Vectorised angle wrapping to [-pi, pi)."""
    wrapped: FloatArray = (angles + math.pi) % (2.0 * math.pi) - math.pi
    return wrapped


def innovation_gate_threshold(df: int, probability: float = 0.999) -> float:
    """Return the chi-square innovation gate threshold for small dimensions."""
    if df not in _CHI2_999:
        raise ValueError(f"Unsupported innovation degrees of freedom: {df}")
    if probability == 0.999:
        return _CHI2_999[df]
    if probability == 0.99:
        return {1: 6.634897, 6: 16.811894, 8: 20.090235}.get(df, float(df) * 3.0)
    raise ValueError("Only 0.99 and 0.999 gate probabilities are supported")


@dataclass(frozen=True)
class ProcessNoiseConfig:
    """Process-noise parameters for the navigation/heading model.

    ``accel_sigma_mps2`` is the per-sample acceleration measurement error std
    used in prediction; the discrete covariance per axis is
    sigma^2 * [[dt^4/4, dt^3/2], [dt^3/2, dt^2]]. ``yaw_rate_sigma_rps`` is the
    per-sample yaw-rate random-walk std.
    """

    accel_sigma_mps2: float = 0.8
    yaw_rate_sigma_rps: float = 0.002
    heading_sigma_rad: float = 0.0005

    def __post_init__(self) -> None:
        if self.accel_sigma_mps2 < 0.0:
            raise ValueError("accel_sigma_mps2 must be non-negative")
        if self.yaw_rate_sigma_rps < 0.0:
            raise ValueError("yaw_rate_sigma_rps must be non-negative")
        if self.heading_sigma_rad < 0.0:
            raise ValueError("heading_sigma_rad must be non-negative")


@dataclass(frozen=True)
class SensorNoiseConfig:
    """Nominal measurement noise, wind and magnetic declination configuration."""

    gnss_horizontal_sigma_m: float = 1.5
    gnss_vertical_sigma_m: float = 2.5
    gnss_velocity_sigma_mps: float = 0.2
    baro_sigma_m: float = 0.5
    airspeed_sigma_mps: float = 0.7
    magnetometer_sigma_rad: float = 0.03
    wind_n_mps: float = 3.0
    wind_e_mps: float = -1.5
    magnetic_declination_rad: float = 0.04
    gate_probability: float = 0.999

    def __post_init__(self) -> None:
        values = (
            self.gnss_horizontal_sigma_m,
            self.gnss_vertical_sigma_m,
            self.gnss_velocity_sigma_mps,
            self.baro_sigma_m,
            self.airspeed_sigma_mps,
            self.magnetometer_sigma_rad,
        )
        if any(value <= 0.0 for value in values):
            raise ValueError("All measurement sigmas must be positive")
        if self.gate_probability not in (0.99, 0.999):
            raise ValueError("gate_probability must be 0.99 or 0.999")


@dataclass(frozen=True)
class Measurement:
    """One timestamped scalar/vector sensor observation."""

    kind: MeasurementKind
    timestamp_s: float
    values: tuple[float, ...]
    valid: bool = True
    source: str = ""

    def __post_init__(self) -> None:
        expected = {
            "gnss": GNSS_DIM,
            "baro": 1,
            "airspeed": 1,
            "magnetometer": 1,
        }[self.kind]
        if len(self.values) != expected:
            raise ValueError(f"{self.kind} expects {expected} values, got {len(self.values)}")
        if self.timestamp_s < 0.0:
            raise ValueError("Measurement timestamp_s must be non-negative")
        if not all(math.isfinite(value) for value in self.values):
            raise ValueError("Measurement values must be finite")

    @property
    def dim(self) -> int:
        return len(self.values)

    def values_array(self) -> FloatArray:
        return np.asarray(self.values, dtype=np.float64)


@dataclass(frozen=True)
class TruthState:
    """Truth state and acceleration input at one simulation epoch."""

    time_s: float
    state: FloatArray
    accel_ned_mps2: FloatArray


def initial_state(
    position_ned_m: tuple[float, float, float] = (0.0, 0.0, -50.0),
    velocity_ned_mps: tuple[float, float, float] = (12.0, 2.0, 0.0),
    heading_rad: float = 0.15,
    yaw_rate_rps: float = 0.0,
) -> FloatArray:
    """Build the 8-state initial vector."""
    state: FloatArray = np.array(
        [
            position_ned_m[0],
            position_ned_m[1],
            position_ned_m[2],
            velocity_ned_mps[0],
            velocity_ned_mps[1],
            velocity_ned_mps[2],
            wrap_angle(heading_rad),
            yaw_rate_rps,
        ],
        dtype=np.float64,
    )
    return state


def initial_covariance() -> FloatArray:
    """Initial covariance: modest position/velocity uncertainty, known heading."""
    diag = [25.0, 25.0, 25.0, 4.0, 4.0, 4.0, 0.05, 0.01]
    covariance: FloatArray = np.diag(np.asarray(diag, dtype=np.float64))
    return covariance


def transition_matrix(dt: float) -> FloatArray:
    """Linear state-transition matrix for one prediction interval."""
    if dt <= 0.0:
        raise ValueError("dt must be positive")
    matrix: FloatArray = np.eye(STATE_DIM, dtype=np.float64)
    for axis in range(3):
        matrix[axis, 3 + axis] = dt
    matrix[6, 7] = dt
    return matrix


def control_matrix(dt: float) -> FloatArray:
    """Input matrix mapping NED acceleration to state increment."""
    matrix = np.zeros((STATE_DIM, 3), dtype=np.float64)
    for axis in range(3):
        matrix[axis, axis] = 0.5 * dt * dt
        matrix[3 + axis, axis] = dt
    return matrix


def process_noise_covariance(dt: float, config: ProcessNoiseConfig) -> FloatArray:
    """Discrete process-noise covariance for acceleration input and yaw random walk."""
    if dt <= 0.0:
        raise ValueError("dt must be positive")
    cov = np.zeros((STATE_DIM, STATE_DIM), dtype=np.float64)
    accel_var = config.accel_sigma_mps2**2
    for axis in range(3):
        cov[axis, axis] = accel_var * dt**4 / 4.0
        cov[axis, 3 + axis] = accel_var * dt**3 / 2.0
        cov[3 + axis, axis] = accel_var * dt**3 / 2.0
        cov[3 + axis, 3 + axis] = accel_var * dt**2
    cov[6, 6] = (config.heading_sigma_rad * dt) ** 2
    cov[7, 7] = config.yaw_rate_sigma_rps**2
    return cov


def state_transition(state: FloatArray, accel_ned_mps2: FloatArray, dt: float) -> FloatArray:
    """Propagate the 8-state model by ``dt`` seconds."""
    if state.shape != (STATE_DIM,) or accel_ned_mps2.shape != (3,):
        raise ValueError("Invalid state or acceleration shape")
    next_state: FloatArray = transition_matrix(dt) @ state + control_matrix(dt) @ accel_ned_mps2
    next_state[6] = wrap_angle(float(next_state[6]))
    return next_state


def _airspeed_components(state: FloatArray, config: SensorNoiseConfig) -> tuple[float, float]:
    air_n = float(state[3]) - config.wind_n_mps
    air_e = float(state[4]) - config.wind_e_mps
    return air_n, air_e


def measurement_function(
    kind: MeasurementKind,
    state: FloatArray,
    config: SensorNoiseConfig,
) -> FloatArray:
    """Nonlinear measurement function h(x) for the P5 sensor set."""
    if state.shape != (STATE_DIM,):
        raise ValueError("Invalid state shape")
    if kind == "gnss":
        return np.array(
            [state[0], state[1], state[2], state[3], state[4], state[5]],
            dtype=np.float64,
        )
    if kind == "baro":
        return np.array([-state[2]], dtype=np.float64)
    if kind == "airspeed":
        air_n, air_e = _airspeed_components(state, config)
        return np.array([math.hypot(air_n, air_e)], dtype=np.float64)
    if kind == "magnetometer":
        return np.array([wrap_angle(float(state[6]) + config.magnetic_declination_rad)])
    raise ValueError(f"Unknown measurement kind: {kind}")


def measurement_jacobian(
    kind: MeasurementKind,
    state: FloatArray,
    config: SensorNoiseConfig,
) -> FloatArray:
    """EKF measurement Jacobian H = dh/dx."""
    if state.shape != (STATE_DIM,):
        raise ValueError("Invalid state shape")
    if kind == "gnss":
        jac = np.zeros((GNSS_DIM, STATE_DIM), dtype=np.float64)
        jac[:GNSS_DIM, :GNSS_DIM] = np.eye(GNSS_DIM, dtype=np.float64)
        return jac
    jac = np.zeros((1, STATE_DIM), dtype=np.float64)
    if kind == "baro":
        jac[0, 2] = -1.0
        return jac
    if kind == "airspeed":
        air_n, air_e = _airspeed_components(state, config)
        speed = math.hypot(air_n, air_e)
        if speed > 1e-9:
            jac[0, 3] = air_n / speed
            jac[0, 4] = air_e / speed
        return jac
    if kind == "magnetometer":
        jac[0, 6] = 1.0
        return jac
    raise ValueError(f"Unknown measurement kind: {kind}")


def measurement_covariance(kind: MeasurementKind, config: SensorNoiseConfig) -> FloatArray:
    """Measurement noise covariance R for one measurement kind."""
    if kind == "gnss":
        sigmas = [
            config.gnss_horizontal_sigma_m,
            config.gnss_horizontal_sigma_m,
            config.gnss_vertical_sigma_m,
            config.gnss_velocity_sigma_mps,
            config.gnss_velocity_sigma_mps,
            config.gnss_velocity_sigma_mps,
        ]
        return np.diag(np.asarray([value**2 for value in sigmas], dtype=np.float64))
    if kind == "baro":
        return np.array([[config.baro_sigma_m**2]], dtype=np.float64)
    if kind == "airspeed":
        return np.array([[config.airspeed_sigma_mps**2]], dtype=np.float64)
    if kind == "magnetometer":
        return np.array([[config.magnetometer_sigma_rad**2]], dtype=np.float64)
    raise ValueError(f"Unknown measurement kind: {kind}")


def angle_residual(measured: float, predicted: float) -> float:
    """Heading residual wrapped to [-pi, pi)."""
    return wrap_angle(measured - predicted)


def residuals(
    measurement: Measurement, predicted: FloatArray, config: SensorNoiseConfig
) -> FloatArray:
    """Innovation y = z - h(x), with wrapped heading residual."""
    observed = measurement.values_array()
    if observed.shape != predicted.shape:
        raise ValueError("Measurement and prediction dimensions differ")
    if measurement.kind == "magnetometer":
        return np.array([angle_residual(float(observed[0]), float(predicted[0]))])
    if measurement.kind == "baro":
        # Baro: residual is scalar altitude difference.
        return observed - predicted
    return observed - predicted


def innovation_covariance(
    jacobian: FloatArray, covariance: FloatArray, noise: FloatArray
) -> FloatArray:
    """S = H P H^T + R."""
    innovation_cov: FloatArray = jacobian @ covariance @ jacobian.T + noise
    return innovation_cov


def positive_definite(matrix: FloatArray) -> bool:
    """Check finite symmetric positive-definite matrix via Cholesky."""
    if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1]:
        return False
    if not bool(np.all(np.isfinite(matrix))):
        return False
    if not bool(np.allclose(matrix, matrix.T, atol=1e-9, rtol=1e-9)):
        return False
    try:
        np.linalg.cholesky(matrix)
    except np.linalg.LinAlgError:
        return False
    return True


def position_uncertainty_m(covariance: FloatArray) -> float:
    """Bounded position uncertainty indicator sqrt(trace(P_pos))."""
    if covariance.shape != (STATE_DIM, STATE_DIM):
        raise ValueError("Invalid covariance shape")
    value = float(np.trace(covariance[:3, :3]))
    return math.sqrt(max(value, 0.0))
