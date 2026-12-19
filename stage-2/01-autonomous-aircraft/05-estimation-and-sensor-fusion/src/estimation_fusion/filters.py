"""EKF, UKF and bootstrap particle-filter implementations for P5.

All filters consume the same :class:`Measurement` interface and publish a
navigation/heading estimate plus a 0..1 confidence index and degradation mode.
Innovation gating, stale/out-of-sequence rejection, validity handling and
bounded-covariance checks are common across filters. No filter in this module
produces a cargo-release or weapon/effector command.
"""

from __future__ import annotations

import math
from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum

import numpy as np

from .models import (
    STATE_DIM,
    FloatArray,
    Measurement,
    ProcessNoiseConfig,
    SensorNoiseConfig,
    initial_covariance,
    initial_state,
    innovation_gate_threshold,
    measurement_covariance,
    measurement_function,
    measurement_jacobian,
    position_uncertainty_m,
    positive_definite,
    process_noise_covariance,
    residuals,
    state_transition,
    transition_matrix,
    wrap_angle,
    wrap_angle_array,
)


class EstimatorMode(str, Enum):
    """Navigation estimator degradation mode published to consumers."""

    NOMINAL = "NOMINAL"
    DEGRADED_GNSS = "DEGRADED_GNSS"
    DEAD_RECKONING = "DEAD_RECKONING"
    INVALID = "INVALID"


@dataclass
class FilterMetrics:
    """Cumulative consistency and integrity counters for one filter run."""

    accepted_updates: int = 0
    rejected_updates: int = 0
    rejected_by_innovation: int = 0
    invalid_measurements: int = 0
    out_of_sequence_rejections: int = 0
    gnss_accepted: int = 0
    gnss_rejected: int = 0
    nis_sum: float = 0.0
    nis_count: int = 0
    last_measurement_timestamp_s: float | None = None
    last_gnss_timestamp_s: float | None = None

    @property
    def mean_nis(self) -> float | None:
        if self.nis_count == 0:
            return None
        return self.nis_sum / self.nis_count


@dataclass(frozen=True)
class UpdateResult:
    """Outcome of one measurement update attempt."""

    kind: str
    timestamp_s: float
    accepted: bool
    reason: str
    nis: float


def _safe_cholesky(matrix: FloatArray, base_jitter: float = 1e-9) -> FloatArray:
    sym = 0.5 * (matrix + matrix.T)
    if sym.shape != (sym.shape[0], sym.shape[0]):
        raise np.linalg.LinAlgError("Matrix must be square")
    scale = max(float(np.max(np.abs(np.diag(sym)))), 1.0)
    jitter = base_jitter * scale
    eye = np.eye(sym.shape[0], dtype=np.float64)
    for attempt in range(7):
        try:
            candidate = sym if attempt == 0 else sym + jitter * (10.0 ** (attempt - 1)) * eye
            chol: FloatArray = np.asarray(np.linalg.cholesky(candidate), dtype=np.float64)
            return chol
        except np.linalg.LinAlgError:
            continue
    raise np.linalg.LinAlgError("Covariance matrix is not positive definite")


def _stabilize_covariance(covariance: FloatArray) -> FloatArray:
    result = 0.5 * (covariance + covariance.T)
    if positive_definite(result):
        return result
    scale = max(float(np.max(np.abs(np.diag(result)))), 1.0)
    jitter = 1e-9 * scale
    eye = np.eye(STATE_DIM, dtype=np.float64)
    for _ in range(7):
        candidate = result + jitter * eye
        if positive_definite(candidate):
            return candidate
        jitter *= 10.0
    return result


class NavigationFilter(ABC):
    """Common prediction/integrity logic shared by EKF, UKF and particle filter."""

    filter_name = "BASE"

    def __init__(
        self,
        process_config: ProcessNoiseConfig | None = None,
        sensor_config: SensorNoiseConfig | None = None,
        initial: FloatArray | None = None,
        initial_covariance_matrix: FloatArray | None = None,
    ) -> None:
        self.process_config = process_config or ProcessNoiseConfig()
        self.sensor_config = sensor_config or SensorNoiseConfig()
        self.state: FloatArray = initial.copy() if initial is not None else initial_state()
        self.covariance: FloatArray = (
            initial_covariance_matrix.copy()
            if initial_covariance_matrix is not None
            else initial_covariance()
        )
        self.metrics = FilterMetrics()
        self.time_s = 0.0

    @property
    def uncertainty_m(self) -> float:
        return position_uncertainty_m(self.covariance)

    @property
    def confidence_index(self) -> float:
        if self.mode() is EstimatorMode.INVALID:
            return 0.0
        value = math.exp(-self.uncertainty_m / 30.0)
        return min(1.0, max(0.0, value))

    @property
    def gnss_age_s(self) -> float:
        if self.metrics.last_gnss_timestamp_s is None:
            return math.inf
        return max(0.0, self.time_s - self.metrics.last_gnss_timestamp_s)

    def mode(self, now_s: float | None = None) -> EstimatorMode:
        if not bool(np.all(np.isfinite(self.state))):
            return EstimatorMode.INVALID
        if not positive_definite(self.covariance):
            return EstimatorMode.INVALID
        current = self.time_s if now_s is None else now_s
        age = (
            math.inf
            if self.metrics.last_gnss_timestamp_s is None
            else max(0.0, current - self.metrics.last_gnss_timestamp_s)
        )
        if age <= 1.0:
            return EstimatorMode.NOMINAL
        if self.uncertainty_m <= 20.0:
            return EstimatorMode.DEGRADED_GNSS
        return EstimatorMode.DEAD_RECKONING

    def predict(self, accel_ned_mps2: FloatArray, dt: float) -> None:
        accel = np.asarray(accel_ned_mps2, dtype=np.float64)
        F = transition_matrix(dt)
        self.state = state_transition(self.state, accel, dt)
        self.covariance = F @ self.covariance @ F.T + process_noise_covariance(
            dt, self.process_config
        )
        self.covariance = _stabilize_covariance(self.covariance)
        self.time_s += dt

    @abstractmethod
    def _apply_measurement(self, measurement: Measurement) -> tuple[bool, float, str]:
        """Apply a valid/timely measurement and return (accepted, nis, reason)."""

    def update(self, measurement: Measurement) -> UpdateResult:
        if not measurement.valid:
            self.metrics.invalid_measurements += 1
            return UpdateResult(measurement.kind, measurement.timestamp_s, False, "INVALID", 0.0)
        last = self.metrics.last_measurement_timestamp_s
        if last is not None and measurement.timestamp_s < last - 1e-9:
            self.metrics.out_of_sequence_rejections += 1
            return UpdateResult(
                measurement.kind,
                measurement.timestamp_s,
                False,
                "OUT_OF_SEQUENCE",
                0.0,
            )
        accepted, nis, reason = self._apply_measurement(measurement)
        if accepted:
            # The sequence watermark only tracks measurements that actually
            # updated the state; a gated/invalid sample must not poison it.
            self.metrics.last_measurement_timestamp_s = (
                measurement.timestamp_s if last is None else max(last, measurement.timestamp_s)
            )
            self.metrics.accepted_updates += 1
            self.metrics.nis_sum += nis
            self.metrics.nis_count += 1
            if measurement.kind == "gnss":
                self.metrics.gnss_accepted += 1
                self.metrics.last_gnss_timestamp_s = measurement.timestamp_s
        else:
            self.metrics.rejected_updates += 1
            if reason == "GATED":
                self.metrics.rejected_by_innovation += 1
            if measurement.kind == "gnss":
                self.metrics.gnss_rejected += 1
        return UpdateResult(measurement.kind, measurement.timestamp_s, accepted, reason, nis)

    def snapshot_state(self) -> FloatArray:
        return self.state.copy()

    def snapshot_covariance(self) -> FloatArray:
        return self.covariance.copy()


class NavigationEKF(NavigationFilter):
    """Extended Kalman filter for the 8-state navigation/heading model."""

    filter_name = "EKF"

    def _apply_measurement(self, measurement: Measurement) -> tuple[bool, float, str]:
        H = measurement_jacobian(measurement.kind, self.state, self.sensor_config)
        z_pred = measurement_function(measurement.kind, self.state, self.sensor_config)
        R = measurement_covariance(measurement.kind, self.sensor_config)
        S = H @ self.covariance @ H.T + R
        if not positive_definite(S):
            return False, math.inf, "GATED"
        y = residuals(measurement, z_pred, self.sensor_config)
        try:
            Sinv_y = np.asarray(np.linalg.solve(S, y), dtype=np.float64)
        except np.linalg.LinAlgError:
            return False, math.inf, "GATED"
        nis = float(y @ Sinv_y)
        threshold = innovation_gate_threshold(measurement.dim, self.sensor_config.gate_probability)
        if not math.isfinite(nis) or nis > threshold:
            return False, nis, "GATED"
        try:
            PHt = self.covariance @ H.T
            K_t = np.asarray(np.linalg.solve(S, PHt.T), dtype=np.float64)
        except np.linalg.LinAlgError:
            return False, math.inf, "GATED"
        K = K_t.T
        self.state = self.state + K @ y
        self.state[6] = wrap_angle(float(self.state[6]))
        identity = np.eye(STATE_DIM, dtype=np.float64)
        IKH = identity - K @ H
        self.covariance = IKH @ self.covariance @ IKH.T + K @ R @ K.T
        self.covariance = _stabilize_covariance(self.covariance)
        return True, nis, "ACCEPTED"


class NavigationUKF(NavigationFilter):
    """Unscented Kalman filter with alpha=0.5, beta=2, kappa=0."""

    filter_name = "UKF"

    def __init__(
        self,
        process_config: ProcessNoiseConfig | None = None,
        sensor_config: SensorNoiseConfig | None = None,
        initial: FloatArray | None = None,
        initial_covariance_matrix: FloatArray | None = None,
        alpha: float = 0.5,
        beta: float = 2.0,
        kappa: float = 0.0,
    ) -> None:
        super().__init__(process_config, sensor_config, initial, initial_covariance_matrix)
        self.alpha = alpha
        self.beta = beta
        self.kappa = kappa
        self._lambda = alpha**2 * (STATE_DIM + kappa) - STATE_DIM
        denominator = STATE_DIM + self._lambda
        self._wm: FloatArray = np.full(
            2 * STATE_DIM + 1, 1.0 / (2.0 * denominator), dtype=np.float64
        )
        self._wc: FloatArray = self._wm.copy()
        self._wm[0] = self._lambda / denominator
        self._wc[0] = self._wm[0] + (1.0 - alpha**2 + beta)

    def _sigma_points(self, state: FloatArray, covariance: FloatArray) -> FloatArray:
        scale = STATE_DIM + self._lambda
        chol = _safe_cholesky(scale * covariance)
        points = np.zeros((2 * STATE_DIM + 1, STATE_DIM), dtype=np.float64)
        points[0] = state
        for index in range(STATE_DIM):
            offset = chol[:, index]
            points[1 + index] = state + offset
            points[1 + STATE_DIM + index] = state - offset
        points[:, 6] = wrap_angle_array(points[:, 6])
        return points

    def _weighted_mean(self, points: FloatArray) -> FloatArray:
        mean = np.sum(self._wm[:, None] * points, axis=0)
        sin_sum = float(np.sum(self._wm * np.sin(points[:, 6])))
        cos_sum = float(np.sum(self._wm * np.cos(points[:, 6])))
        mean[6] = wrap_angle(math.atan2(sin_sum, cos_sum))
        return np.asarray(mean, dtype=np.float64)

    def predict(self, accel_ned_mps2: FloatArray, dt: float) -> None:
        accel = np.asarray(accel_ned_mps2, dtype=np.float64)
        points = self._sigma_points(self.state, self.covariance)
        propagated = np.zeros_like(points)
        for index in range(points.shape[0]):
            propagated[index] = state_transition(points[index], accel, dt)
        mean = self._weighted_mean(propagated)
        diff = propagated - mean
        diff[:, 6] = wrap_angle_array(diff[:, 6])
        cov = np.einsum("i,ij,ik->jk", self._wc, diff, diff)
        cov = cov + process_noise_covariance(dt, self.process_config)
        self.state = mean
        self.covariance = _stabilize_covariance(np.asarray(cov, dtype=np.float64))
        self.time_s += dt

    def _apply_measurement(self, measurement: Measurement) -> tuple[bool, float, str]:
        points = self._sigma_points(self.state, self.covariance)
        R = measurement_covariance(measurement.kind, self.sensor_config)
        dim = measurement.dim
        z_points = np.zeros((points.shape[0], dim), dtype=np.float64)
        for index in range(points.shape[0]):
            z_points[index] = measurement_function(
                measurement.kind, points[index], self.sensor_config
            )
        z_mean = np.sum(self._wm[:, None] * z_points, axis=0)
        if measurement.kind == "magnetometer":
            sin_sum = float(np.sum(self._wm * np.sin(z_points[:, 0])))
            cos_sum = float(np.sum(self._wm * np.cos(z_points[:, 0])))
            z_mean[0] = wrap_angle(math.atan2(sin_sum, cos_sum))
        dx = points - self.state
        dx[:, 6] = wrap_angle_array(dx[:, 6])
        dz = z_points - z_mean
        if measurement.kind == "magnetometer":
            dz[:, 0] = wrap_angle_array(dz[:, 0])
        S = np.einsum("i,ij,ik->jk", self._wc, dz, dz) + R
        S = 0.5 * (S + S.T)
        if not positive_definite(S):
            return False, math.inf, "GATED"
        Pxz = np.einsum("i,ij,ik->jk", self._wc, dx, dz)
        y = residuals(measurement, np.asarray(z_mean, dtype=np.float64), self.sensor_config)
        try:
            Sinv_y = np.asarray(np.linalg.solve(S, y), dtype=np.float64)
        except np.linalg.LinAlgError:
            return False, math.inf, "GATED"
        nis = float(y @ Sinv_y)
        threshold = innovation_gate_threshold(dim, self.sensor_config.gate_probability)
        if not math.isfinite(nis) or nis > threshold:
            return False, nis, "GATED"
        try:
            K_t = np.asarray(np.linalg.solve(S, Pxz.T), dtype=np.float64)
        except np.linalg.LinAlgError:
            return False, math.inf, "GATED"
        K = K_t.T
        new_state = self.state + K @ y
        new_state[6] = wrap_angle(float(new_state[6]))
        cov = self.covariance - K @ S @ K.T
        self.state = np.asarray(new_state, dtype=np.float64)
        self.covariance = _stabilize_covariance(np.asarray(cov, dtype=np.float64))
        return True, nis, "ACCEPTED"


class ParticleFilter(NavigationFilter):
    """Particle filter with process-noise deferral and linear-Gaussian proposal.

    For linear measurements (GNSS position/velocity and baro altitude) the
    first update after one or more predictions uses the locally optimal
    Gaussian proposal p(x_k | x_{k-1}, z_k), avoiding bootstrap collapse in the
    6-D GNSS measurement space. Nonlinear airspeed/heading measurements use
    standard importance reweighting after process noise is sampled. Systematic
    resampling is applied when ESS < N/2.
    """

    filter_name = "PF"

    def __init__(
        self,
        process_config: ProcessNoiseConfig | None = None,
        sensor_config: SensorNoiseConfig | None = None,
        initial: FloatArray | None = None,
        initial_covariance_matrix: FloatArray | None = None,
        n_particles: int = 600,
        seed: int = 20261217,
        roughening_scale: float = 0.2,
    ) -> None:
        super().__init__(process_config, sensor_config, initial, initial_covariance_matrix)
        if n_particles < 10:
            raise ValueError("n_particles must be at least 10")
        if roughening_scale < 0.0:
            raise ValueError("roughening_scale must be non-negative")
        self.n_particles = n_particles
        self.roughening_scale = roughening_scale
        self._rng = np.random.default_rng(seed)
        self._pending_q: FloatArray = np.zeros((STATE_DIM, STATE_DIM), dtype=np.float64)
        self._initial_update_pending = True
        chol = _safe_cholesky(self.covariance)
        draws: FloatArray = np.asarray(
            self._rng.standard_normal((n_particles, STATE_DIM)), dtype=np.float64
        )
        particles = self.state[None, :] + draws @ chol.T
        particles[:, 6] = wrap_angle_array(particles[:, 6])
        self._particles: FloatArray = np.asarray(particles, dtype=np.float64)
        self._weights: FloatArray = np.full(n_particles, 1.0 / n_particles, dtype=np.float64)
        self._sync_moments()

    @property
    def effective_sample_size(self) -> float:
        return float(1.0 / np.sum(self._weights**2))

    @property
    def pending_process_noise(self) -> bool:
        return bool(np.max(np.abs(self._pending_q)) > 1e-15)

    def _sync_moments(self) -> None:
        weights = self._weights / np.sum(self._weights)
        mean = np.sum(weights[:, None] * self._particles, axis=0)
        sin_sum = float(np.sum(weights * np.sin(self._particles[:, 6])))
        cos_sum = float(np.sum(weights * np.cos(self._particles[:, 6])))
        mean[6] = wrap_angle(math.atan2(sin_sum, cos_sum))
        diff = self._particles - mean
        diff[:, 6] = wrap_angle_array(diff[:, 6])
        cov_particles = (diff * weights[:, None]).T @ diff
        self.state = np.asarray(mean, dtype=np.float64)
        cov_total = np.asarray(cov_particles, dtype=np.float64) + self._pending_q
        self.covariance = _stabilize_covariance(cov_total)

    def predict(self, accel_ned_mps2: FloatArray, dt: float) -> None:
        accel = np.asarray(accel_ned_mps2, dtype=np.float64)
        if dt <= 0.0:
            raise ValueError("dt must be positive")
        p = self._particles
        p[:, :3] = p[:, :3] + p[:, 3:6] * dt + 0.5 * dt * dt * accel[None, :]
        p[:, 3:6] = p[:, 3:6] + dt * accel[None, :]
        p[:, 6] = wrap_angle_array(p[:, 6] + p[:, 7] * dt)
        F = transition_matrix(dt)
        propagated_q = F @ self._pending_q @ F.T + process_noise_covariance(dt, self.process_config)
        self._pending_q = _stabilize_covariance(np.asarray(propagated_q, dtype=np.float64))
        self.time_s += dt
        self._sync_moments()

    def _measurement_log_likelihood(self, measurement: Measurement) -> FloatArray:
        p = self._particles
        z = measurement.values_array()
        R = measurement_covariance(measurement.kind, self.sensor_config)
        if measurement.kind == "gnss":
            diff = p[:, :6] - z[None, :]
            R_inv = np.linalg.inv(R)
            exponent = np.einsum("ij,jk,ik->i", diff, R_inv, diff)
            return np.asarray(-0.5 * exponent, dtype=np.float64)
        if measurement.kind == "baro":
            diff = (-p[:, 2]) - float(z[0])
            return np.asarray(-0.5 * diff**2 / float(R[0, 0]), dtype=np.float64)
        if measurement.kind == "airspeed":
            air_n = p[:, 3] - self.sensor_config.wind_n_mps
            air_e = p[:, 4] - self.sensor_config.wind_e_mps
            pred = np.hypot(air_n, air_e)
            diff = pred - float(z[0])
            return np.asarray(-0.5 * diff**2 / float(R[0, 0]), dtype=np.float64)
        if measurement.kind == "magnetometer":
            pred = wrap_angle_array(p[:, 6] + self.sensor_config.magnetic_declination_rad)
            diff = wrap_angle_array(float(z[0]) - pred)
            return np.asarray(-0.5 * diff**2 / float(R[0, 0]), dtype=np.float64)
        raise ValueError(f"Unknown measurement kind: {measurement.kind}")

    def _resample(self) -> None:
        n = self.n_particles
        positions = (self._rng.random() + np.arange(n, dtype=np.float64)) / float(n)
        cumulative = np.cumsum(self._weights)
        cumulative[-1] = 1.0
        indices = np.searchsorted(cumulative, positions)
        indices = np.clip(indices, 0, n - 1)
        self._particles = np.asarray(self._particles[indices].copy(), dtype=np.float64)
        self._weights = np.full(n, 1.0 / n, dtype=np.float64)
        if self.roughening_scale > 0.0:
            p = self._particles
            mean = np.mean(p, axis=0)
            diff = p - mean
            diff[:, 6] = wrap_angle_array(diff[:, 6])
            cov = (diff.T @ diff) / float(n)
            cov = _stabilize_covariance(np.asarray(cov, dtype=np.float64))
            jitter = (self.roughening_scale**2) * cov + 1e-12 * np.eye(STATE_DIM, dtype=np.float64)
            chol_r = _safe_cholesky(np.asarray(jitter, dtype=np.float64), base_jitter=1e-12)
            draws = np.asarray(self._rng.standard_normal((n, STATE_DIM)), dtype=np.float64)
            perturbed = p + draws @ chol_r.T
            perturbed[:, 6] = wrap_angle_array(perturbed[:, 6])
            self._particles = np.asarray(perturbed, dtype=np.float64)

    def _gate(
        self,
        measurement: Measurement,
        H: FloatArray,
        z_pred: FloatArray,
        R: FloatArray,
    ) -> tuple[bool, float]:
        S = H @ self.covariance @ H.T + R
        if not positive_definite(S):
            return False, math.inf
        y = residuals(measurement, z_pred, self.sensor_config)
        try:
            solved = np.asarray(np.linalg.solve(S, y), dtype=np.float64)
        except np.linalg.LinAlgError:
            return False, math.inf
        nis = float(y @ solved)
        threshold = innovation_gate_threshold(measurement.dim, self.sensor_config.gate_probability)
        # Particle-filter state/covariance estimates have finite-sample spread;
        # use a wider gate than EKF/UKF (calibrated in P5 tests/scenarios) while
        # still rejecting the spoof/bias/outlier magnitudes by orders of magnitude.
        return bool(math.isfinite(nis) and nis <= 4.0 * threshold), nis

    def _sample_pending_noise(self) -> None:
        if not self.pending_process_noise:
            return
        chol_q = _safe_cholesky(self._pending_q, base_jitter=1e-12)
        draws = np.asarray(
            self._rng.standard_normal((self.n_particles, STATE_DIM)), dtype=np.float64
        )
        self._particles = self._particles + draws @ chol_q.T
        self._particles[:, 6] = wrap_angle_array(self._particles[:, 6])
        self._pending_q = np.zeros((STATE_DIM, STATE_DIM), dtype=np.float64)
        self._sync_moments()

    def _bootstrap_weight_update(self, measurement: Measurement) -> None:
        log_likelihood = self._measurement_log_likelihood(measurement)
        log_weights = np.log(np.maximum(self._weights, 1e-300)) + log_likelihood
        max_log = float(np.max(log_weights))
        if not math.isfinite(max_log):
            return
        weights = np.exp(log_weights - max_log)
        total = float(np.sum(weights))
        if total <= 0.0 or not math.isfinite(total):
            return
        self._weights = np.asarray(weights / total, dtype=np.float64)
        if self.effective_sample_size < 0.5 * float(self.n_particles):
            self._resample()
        self._sync_moments()

    def _initial_linear_update(
        self, measurement: Measurement, H: FloatArray, z_pred: FloatArray, R: FloatArray
    ) -> tuple[bool, float, str]:
        """Draw posterior particles for the first linear measurement at t=0."""
        accepted, nis = self._gate(measurement, H, z_pred, R)
        if not accepted:
            return False, nis, "GATED"
        prior_cov = self.covariance
        S = H @ prior_cov @ H.T + R
        S = 0.5 * (S + S.T)
        if not positive_definite(S):
            return False, math.inf, "GATED"
        try:
            S_inv = np.asarray(np.linalg.inv(S), dtype=np.float64)
        except np.linalg.LinAlgError:
            return False, math.inf, "GATED"
        y = residuals(measurement, z_pred, self.sensor_config)
        K = np.asarray(prior_cov @ H.T @ S_inv, dtype=np.float64)
        post_mean = self.state + K @ y
        post_mean[6] = wrap_angle(float(post_mean[6]))
        post_cov = prior_cov - K @ H @ prior_cov
        post_chol = _safe_cholesky(
            _stabilize_covariance(np.asarray(post_cov, dtype=np.float64)),
            base_jitter=1e-12,
        )
        draws = np.asarray(
            self._rng.standard_normal((self.n_particles, STATE_DIM)), dtype=np.float64
        )
        particles = post_mean[None, :] + draws @ post_chol.T
        particles[:, 6] = wrap_angle_array(particles[:, 6])
        self._particles = np.asarray(particles, dtype=np.float64)
        self._weights = np.full(self.n_particles, 1.0 / self.n_particles, dtype=np.float64)
        self._pending_q = np.zeros((STATE_DIM, STATE_DIM), dtype=np.float64)
        self._initial_update_pending = False
        self._sync_moments()
        return True, nis, "ACCEPTED"

    def _linear_proposal_update(self, measurement: Measurement) -> tuple[bool, float, str]:
        H = measurement_jacobian(measurement.kind, self.state, self.sensor_config)
        z_pred = measurement_function(measurement.kind, self.state, self.sensor_config)
        R = measurement_covariance(measurement.kind, self.sensor_config)
        accepted, nis = self._gate(measurement, H, z_pred, R)
        if not accepted:
            return False, nis, "GATED"
        q = self._pending_q
        S_prop = H @ q @ H.T + R
        S_prop = 0.5 * (S_prop + S_prop.T)
        if not positive_definite(S_prop):
            return False, math.inf, "GATED"
        if measurement.kind == "gnss":
            z_all = self._particles[:, :6].copy()
        elif measurement.kind == "baro":
            z_all = (-self._particles[:, 2])[:, None]
        else:
            return False, nis, "GATED"
        y_all = measurement.values_array()[None, :] - z_all
        try:
            S_inv = np.asarray(np.linalg.inv(S_prop), dtype=np.float64)
            Sinv_y_all = np.asarray(y_all @ S_inv.T, dtype=np.float64)
            K = np.asarray(q @ H.T @ S_inv, dtype=np.float64)
        except np.linalg.LinAlgError:
            return False, math.inf, "GATED"
        log_likelihood = -0.5 * np.einsum("ni,ni->n", y_all, Sinv_y_all)
        proposal_cov = q - K @ H @ q
        proposal_chol = _safe_cholesky(
            _stabilize_covariance(np.asarray(proposal_cov, dtype=np.float64)),
            base_jitter=1e-12,
        )
        draws = np.asarray(
            self._rng.standard_normal((self.n_particles, STATE_DIM)), dtype=np.float64
        )
        proposal_mean = self._particles + y_all @ K.T
        samples = proposal_mean + draws @ proposal_chol.T
        samples[:, 6] = wrap_angle_array(samples[:, 6])
        self._particles = np.asarray(samples, dtype=np.float64)
        self._pending_q = np.zeros((STATE_DIM, STATE_DIM), dtype=np.float64)
        log_weights = np.log(np.maximum(self._weights, 1e-300)) + log_likelihood
        max_log = float(np.max(log_weights))
        if not math.isfinite(max_log):
            return False, nis, "GATED"
        weights = np.exp(log_weights - max_log)
        total = float(np.sum(weights))
        if total <= 0.0 or not math.isfinite(total):
            return False, nis, "GATED"
        self._weights = np.asarray(weights / total, dtype=np.float64)
        if self.effective_sample_size < 0.5 * float(self.n_particles):
            self._resample()
        self._sync_moments()
        return True, nis, "ACCEPTED"

    def _apply_measurement(self, measurement: Measurement) -> tuple[bool, float, str]:
        H = measurement_jacobian(measurement.kind, self.state, self.sensor_config)
        z_pred = measurement_function(measurement.kind, self.state, self.sensor_config)
        R = measurement_covariance(measurement.kind, self.sensor_config)
        if measurement.kind in ("gnss", "baro") and self.pending_process_noise:
            result = self._linear_proposal_update(measurement)
            if result[0]:
                self._initial_update_pending = False
            return result
        if measurement.kind in ("gnss", "baro") and self._initial_update_pending:
            return self._initial_linear_update(measurement, H, z_pred, R)
        accepted, nis = self._gate(measurement, H, z_pred, R)
        if not accepted:
            return False, nis, "GATED"
        self._sample_pending_noise()
        self._bootstrap_weight_update(measurement)
        self._initial_update_pending = False
        return True, nis, "ACCEPTED"
