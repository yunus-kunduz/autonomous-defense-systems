"""Robust bearing-only triangulation in local north/east metres.

The solver starts from a closed-form weighted ray-intersection, refines with damped
Gauss-Newton on angular residuals, selects the best pair hypothesis for three or more
bearings, discards inconsistent bearings, and rejects weak geometry or excessive
uncertainty. It never returns a position when the measurements cannot support one.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from itertools import combinations

from .geometry import (
    Point2D,
    angular_difference,
    bearing_between,
    distance_between,
    require_finite,
    wrap_angle,
)
from .measurement import BearingSample, SensorNode


class FusionError(ValueError):
    """Raised when bearings cannot produce a trustworthy position."""

    def __init__(self, reason: str, message: str | None = None) -> None:
        self.reason = reason
        super().__init__(message or reason)


@dataclass(frozen=True)
class FusionConfig:
    """Geometry, convergence, and robustness limits for bearing fusion."""

    min_sensors: int = 2
    max_iterations: int = 20
    convergence_m: float = 1e-4
    max_residual_rad: float = 0.25
    inlier_sigma_k: float = 5.0
    huber_k: float = 2.5
    max_position_sigma_m: float = 4.0
    min_baseline_m: float = 1.0
    min_geometry_ratio: float = 1e-4

    def __post_init__(self) -> None:
        if (
            isinstance(self.min_sensors, bool)
            or not isinstance(self.min_sensors, int)
            or self.min_sensors < 2
        ):
            raise ValueError("min_sensors must be an integer >= 2")
        if isinstance(self.max_iterations, bool) or not isinstance(self.max_iterations, int):
            raise ValueError("max_iterations must be an integer")
        if self.max_iterations < 1:
            raise ValueError("max_iterations must be >= 1")
        for name in (
            "convergence_m",
            "max_residual_rad",
            "inlier_sigma_k",
            "huber_k",
            "max_position_sigma_m",
            "min_baseline_m",
            "min_geometry_ratio",
        ):
            value = require_finite(getattr(self, name), name)
            if value <= 0.0:
                raise ValueError(f"{name} must be positive")
            object.__setattr__(self, name, value)


@dataclass(frozen=True)
class Covariance2D:
    """2x2 position covariance in north/east metres squared."""

    north_var_m2: float
    north_east_cov_m2: float
    east_var_m2: float

    def __post_init__(self) -> None:
        nn = require_finite(self.north_var_m2, "north_var_m2")
        ne = require_finite(self.north_east_cov_m2, "north_east_cov_m2")
        ee = require_finite(self.east_var_m2, "east_var_m2")
        if nn < 0.0 or ee < 0.0:
            raise ValueError("variances must be non-negative")
        determinant = nn * ee - ne * ne
        tolerance = 1e-9 * max(1.0, (nn + ee) ** 2)
        if determinant < -tolerance:
            raise ValueError("covariance must be positive semidefinite")
        object.__setattr__(self, "north_var_m2", nn)
        object.__setattr__(self, "north_east_cov_m2", ne)
        object.__setattr__(self, "east_var_m2", ee)

    @property
    def eigenvalues_m2(self) -> tuple[float, float]:
        """Return (major, minor) covariance eigenvalues."""

        trace = self.north_var_m2 + self.east_var_m2
        half_diff = (self.north_var_m2 - self.east_var_m2) / 2.0
        radius = math.hypot(half_diff, self.north_east_cov_m2)
        major = max(0.0, trace / 2.0 + radius)
        minor = max(0.0, trace / 2.0 - radius)
        return major, minor

    @property
    def semi_major_m(self) -> float:
        major, _ = self.eigenvalues_m2
        return math.sqrt(major)

    @property
    def semi_minor_m(self) -> float:
        _, minor = self.eigenvalues_m2
        return math.sqrt(minor)

    @property
    def max_std_m(self) -> float:
        return self.semi_major_m


@dataclass(frozen=True)
class FusionResult:
    """A fused position with uncertainty and residual diagnostics."""

    position: Point2D
    covariance: Covariance2D
    samples: tuple[BearingSample, ...]
    residuals_rad: tuple[float, ...]
    rms_residual_rad: float
    iterations: int
    condition_ratio: float


@dataclass(frozen=True)
class _Fit:
    position: Point2D
    covariance: Covariance2D
    residuals_rad: tuple[float, ...]
    iterations: int
    condition_ratio: float


@dataclass(frozen=True)
class _NormalMatrix:
    nn: float
    ne: float
    ee: float


def _solve_2x2(
    matrix: _NormalMatrix,
    rhs_n: float,
    rhs_e: float,
    *,
    reason: str,
    min_ratio: float = 1e-12,
) -> tuple[float, float]:
    determinant = matrix.nn * matrix.ee - matrix.ne * matrix.ne
    trace = matrix.nn + matrix.ee
    if trace <= 0.0 or not math.isfinite(determinant):
        raise FusionError(reason, "bearing geometry is singular")
    discriminant = math.sqrt(max(0.0, (matrix.nn / 2.0 - matrix.ee / 2.0) ** 2 + matrix.ne**2))
    lam_max = trace / 2.0 + discriminant
    lam_min = trace / 2.0 - discriminant
    if lam_max <= 0.0 or lam_min <= 0.0 or lam_min / lam_max < min_ratio:
        raise FusionError(reason, "bearing geometry is poorly conditioned")
    det_floor = 1e-18 * max(1.0, lam_max * lam_max)
    if abs(determinant) <= det_floor:
        raise FusionError(reason, "bearing geometry is singular")
    north = (rhs_n * matrix.ee - matrix.ne * rhs_e) / determinant
    east = (matrix.nn * rhs_e - rhs_n * matrix.ne) / determinant
    if not math.isfinite(north) or not math.isfinite(east):
        raise FusionError(reason, "solution is not finite")
    return north, east


def _normal_matrix(
    weights: Sequence[float], pred_bearings: Sequence[float], ranges: Sequence[float]
) -> _NormalMatrix:
    nn = 0.0
    ne = 0.0
    ee = 0.0
    for weight, bearing, distance in zip(weights, pred_bearings, ranges, strict=True):
        sin_b = math.sin(bearing)
        cos_b = math.cos(bearing)
        jn = -sin_b / distance
        je = cos_b / distance
        nn += weight * jn * jn
        ne += weight * jn * je
        ee += weight * je * je
    return _NormalMatrix(nn, ne, ee)


def _linear_initial_position(
    samples: Sequence[BearingSample], nodes: Mapping[str, SensorNode]
) -> Point2D:
    nn = 0.0
    ne = 0.0
    ee = 0.0
    rhs_n = 0.0
    rhs_e = 0.0
    for sample in samples:
        node = nodes[sample.sensor_id]
        bearing = sample.bearing_rad
        normal_n = -math.sin(bearing)
        normal_e = math.cos(bearing)
        weight = 1.0 / (sample.sigma_rad * sample.sigma_rad)
        projection = normal_n * node.position.north_m + normal_e * node.position.east_m
        nn += weight * normal_n * normal_n
        ne += weight * normal_n * normal_e
        ee += weight * normal_e * normal_e
        rhs_n += weight * normal_n * projection
        rhs_e += weight * normal_e * projection
    north, east = _solve_2x2(
        _NormalMatrix(nn, ne, ee),
        rhs_n,
        rhs_e,
        reason="poor-geometry",
        min_ratio=1e-12,
    )
    return Point2D(north, east)


def _huber_weight(normalized_residual: float, k: float) -> float:
    absolute = abs(normalized_residual)
    return 1.0 if absolute <= k else k / absolute


def _redescending_loss(normalized_residual: float, cutoff: float) -> float:
    """Tukey biweight rho, flat beyond ``cutoff`` sigma.

    A non-redescending loss keeps growing with an outlier's residual, so a pair that
    partially accommodates a gross outlier can beat the consensus pair during seed
    selection. Saturating the cost makes an outlier contribute the same constant to
    every hypothesis, leaving the inlier consensus to decide.
    """

    ratio = abs(normalized_residual) / cutoff
    if ratio >= 1.0:
        return cutoff * cutoff / 6.0
    return cutoff * cutoff / 6.0 * (1.0 - (1.0 - ratio * ratio) ** 3)


def _fit_subset(
    samples: Sequence[BearingSample],
    nodes: Mapping[str, SensorNode],
    config: FusionConfig,
) -> _Fit:
    if len(samples) < 2:
        raise FusionError("insufficient-sensors", "at least two bearings are required")
    position = _linear_initial_position(samples, nodes)
    iterations = 0

    for iteration in range(1, config.max_iterations + 1):
        iterations = iteration
        residuals: list[float] = []
        predicted: list[float] = []
        ranges: list[float] = []
        weights: list[float] = []
        for sample in samples:
            node = nodes[sample.sensor_id]
            north_delta = position.north_m - node.position.north_m
            east_delta = position.east_m - node.position.east_m
            distance = math.hypot(north_delta, east_delta)
            if distance < 1e-9:
                raise FusionError("diverged", "position collapsed onto a sensor node")
            pred = wrap_angle(math.atan2(east_delta, north_delta))
            residual = angular_difference(pred, sample.bearing_rad)
            normalized = residual / sample.sigma_rad
            predicted.append(pred)
            ranges.append(distance)
            residuals.append(residual)
            weights.append(
                _huber_weight(normalized, config.huber_k) / (sample.sigma_rad * sample.sigma_rad)
            )

        matrix = _normal_matrix(weights, predicted, ranges)
        grad_n = 0.0
        grad_e = 0.0
        for residual, pred, distance, weight in zip(
            residuals, predicted, ranges, weights, strict=True
        ):
            jn = -math.sin(pred) / distance
            je = math.cos(pred) / distance
            grad_n += weight * jn * residual
            grad_e += weight * je * residual
        step_n, step_e = _solve_2x2(
            matrix,
            -grad_n,
            -grad_e,
            reason="poor-geometry",
            min_ratio=1e-12,
        )
        position = Point2D(position.north_m + step_n, position.east_m + step_e)
        if math.hypot(step_n, step_e) <= config.convergence_m:
            break

    # Recompute final unweighted-by-Huber Jacobian for covariance and geometry checks.
    final_residuals: list[float] = []
    pred_final: list[float] = []
    ranges_final: list[float] = []
    weights_final: list[float] = []
    for sample in samples:
        node = nodes[sample.sensor_id]
        north_delta = position.north_m - node.position.north_m
        east_delta = position.east_m - node.position.east_m
        distance = math.hypot(north_delta, east_delta)
        if distance < 1e-9:
            raise FusionError("diverged", "position collapsed onto a sensor node")
        pred = wrap_angle(math.atan2(east_delta, north_delta))
        residual = angular_difference(pred, sample.bearing_rad)
        final_residuals.append(residual)
        pred_final.append(pred)
        ranges_final.append(distance)
        weights_final.append(1.0 / (sample.sigma_rad * sample.sigma_rad))

    matrix = _normal_matrix(weights_final, pred_final, ranges_final)
    if matrix.nn + matrix.ee <= 0.0:
        raise FusionError("poor-geometry", "empty normal matrix")
    discriminant = math.sqrt(max(0.0, (matrix.nn / 2.0 - matrix.ee / 2.0) ** 2 + matrix.ne**2))
    trace = matrix.nn + matrix.ee
    lam_max = trace / 2.0 + discriminant
    lam_min = trace / 2.0 - discriminant
    if lam_max <= 0.0 or lam_min <= 0.0 or lam_min / lam_max < config.min_geometry_ratio:
        raise FusionError("poor-geometry", "final bearing geometry is poorly conditioned")

    # Invert the 2x2 information matrix for covariance.
    determinant = matrix.nn * matrix.ee - matrix.ne * matrix.ne
    if determinant <= 0.0 or not math.isfinite(determinant):
        raise FusionError("poor-geometry", "information matrix is singular")
    covariance = Covariance2D(
        north_var_m2=matrix.ee / determinant,
        north_east_cov_m2=-matrix.ne / determinant,
        east_var_m2=matrix.nn / determinant,
    )
    if covariance.max_std_m > config.max_position_sigma_m:
        raise FusionError(
            "uncertainty-too-large", "fused position uncertainty exceeds the configured limit"
        )
    return _Fit(
        position=position,
        covariance=covariance,
        residuals_rad=tuple(final_residuals),
        iterations=iterations,
        condition_ratio=lam_min / lam_max,
    )


def _residuals_at(
    position: Point2D,
    samples: Sequence[BearingSample],
    nodes: Mapping[str, SensorNode],
) -> tuple[float, ...]:
    residuals: list[float] = []
    for sample in samples:
        predicted = bearing_between(nodes[sample.sensor_id].position, position)
        residuals.append(angular_difference(predicted, sample.bearing_rad))
    return tuple(residuals)


def _inlier_gate(sample: BearingSample, config: FusionConfig) -> float:
    return min(config.max_residual_rad, config.inlier_sigma_k * sample.sigma_rad)


def _validate_samples(
    samples: Sequence[BearingSample],
    nodes: Mapping[str, SensorNode],
    config: FusionConfig,
) -> None:
    if len(samples) < config.min_sensors:
        raise FusionError(
            "insufficient-sensors",
            f"at least {config.min_sensors} bearings are required, got {len(samples)}",
        )
    sensor_ids = [sample.sensor_id for sample in samples]
    if len(set(sensor_ids)) != len(sensor_ids):
        raise FusionError("duplicate-sensor", "at most one bearing per sensor may be fused")
    for sensor_id in sensor_ids:
        if sensor_id not in nodes:
            raise FusionError("unknown-sensor", f"unknown sensor_id: {sensor_id}")
    maximum_baseline = 0.0
    node_list = [nodes[sensor_id] for sensor_id in sensor_ids]
    for first, second in combinations(node_list, 2):
        maximum_baseline = max(maximum_baseline, distance_between(first.position, second.position))
    if maximum_baseline < 1e-9:
        raise FusionError("coincident-sensors", "sensor positions are coincident")
    if maximum_baseline < config.min_baseline_m:
        raise FusionError("baseline-too-short", "sensor baseline is below the configured minimum")


def _select_initial_pair(
    samples: Sequence[BearingSample],
    nodes: Mapping[str, SensorNode],
    config: FusionConfig,
) -> tuple[Point2D, int]:
    """Choose the pair hypothesis with the lowest robust loss over all bearings."""

    best_loss: float | None = None
    best_position: Point2D | None = None
    best_iterations = 0
    failure_reasons: list[str] = []
    for first_index, second_index in combinations(range(len(samples)), 2):
        pair = [samples[first_index], samples[second_index]]
        try:
            fit = _fit_subset(pair, nodes, config)
        except FusionError as exc:
            failure_reasons.append(exc.reason)
            continue
        residuals = _residuals_at(fit.position, samples, nodes)
        loss = 0.0
        for sample, residual in zip(samples, residuals, strict=True):
            loss += _redescending_loss(residual / sample.sigma_rad, config.inlier_sigma_k)
        if best_loss is None or loss < best_loss - 1e-12:
            best_loss = loss
            best_position = fit.position
            best_iterations = fit.iterations
    if best_position is None:
        if failure_reasons and all(reason == "uncertainty-too-large" for reason in failure_reasons):
            raise FusionError(
                "uncertainty-too-large", "fused position uncertainty exceeds the configured limit"
            )
        raise FusionError("poor-geometry", "no sensor pair produced a valid intersection")
    return best_position, best_iterations


def fuse_bearings(
    samples: Sequence[BearingSample],
    nodes: Mapping[str, SensorNode],
    config: FusionConfig | None = None,
) -> FusionResult:
    """Fuse at least two bearing measurements into one robust position estimate."""

    cfg = config if config is not None else FusionConfig()
    _validate_samples(samples, nodes, cfg)

    initial_position, iteration_carry = _select_initial_pair(samples, nodes, cfg)
    residuals = _residuals_at(initial_position, samples, nodes)
    inliers = [
        sample
        for sample, residual in zip(samples, residuals, strict=True)
        if abs(residual) <= _inlier_gate(sample, cfg)
    ]
    if len(inliers) < 2:
        # The best pair itself must always be retained; this is a defensive invariant.
        raise FusionError(
            "residual-too-large", "no consistent bearing subset survived residual gating"
        )

    while True:
        fit = _fit_subset(inliers, nodes, cfg)
        worst_index: int | None = None
        worst_normalized = 0.0
        for index, (sample, residual) in enumerate(zip(inliers, fit.residuals_rad, strict=True)):
            if abs(residual) > _inlier_gate(sample, cfg):
                normalized = abs(residual) / sample.sigma_rad
                if normalized > worst_normalized:
                    worst_normalized = normalized
                    worst_index = index
        if worst_index is None:
            break
        if len(inliers) <= 2:
            raise FusionError("residual-too-large", "final bearings are inconsistent")
        inliers.pop(worst_index)

    rms = math.sqrt(
        sum(residual * residual for residual in fit.residuals_rad) / len(fit.residuals_rad)
    )
    return FusionResult(
        position=fit.position,
        covariance=fit.covariance,
        samples=tuple(inliers),
        residuals_rad=fit.residuals_rad,
        rms_residual_rad=rms,
        iterations=fit.iterations + iteration_carry,
        condition_ratio=fit.condition_ratio,
    )
