"""Vertical kinematics helpers and robust multi-channel altitude solving.

The model consumes local scalar altitude observations in metres only. It does not access a
barometer, pressure sensor, radar/lidar altimeter, GNSS receiver, terrain database, or flight
controller, and it never commands a control loop. Altitudes are reported relative to the
configured local vertical reference.
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Sequence
from dataclasses import dataclass

from .clock_math import require_finite


def altitude_difference_m(first_altitude_m: float, second_altitude_m: float) -> float:
    """Return ``first_altitude_m - second_altitude_m`` in metres."""

    first = require_finite(first_altitude_m, "first_altitude_m")
    second = require_finite(second_altitude_m, "second_altitude_m")
    difference = first - second
    if not math.isfinite(difference):
        raise ValueError("altitude difference must be finite")
    return difference


def vertical_rate_mps(
    previous_altitude_m: float,
    previous_timestamp_s: float,
    current_altitude_m: float,
    current_timestamp_s: float,
) -> float:
    """Return the finite vertical rate in metres per second between two samples."""

    previous_altitude = require_finite(previous_altitude_m, "previous_altitude_m")
    previous_timestamp = require_finite(previous_timestamp_s, "previous_timestamp_s")
    current_altitude = require_finite(current_altitude_m, "current_altitude_m")
    current_timestamp = require_finite(current_timestamp_s, "current_timestamp_s")
    elapsed = current_timestamp - previous_timestamp
    if elapsed <= 0.0:
        raise ValueError("timestamps must increase")
    rate = (current_altitude - previous_altitude) / elapsed
    if not math.isfinite(rate):
        raise ValueError("vertical rate must be finite")
    return rate


@dataclass(frozen=True)
class AltitudeSolverConfig:
    """Robust multi-channel altitude solver limits."""

    max_residual_m: float = 2.0
    huber_delta: float = 2.0
    min_inliers: int = 3
    min_altitude_m: float = -100.0
    max_altitude_m: float = 1000.0
    max_iterations: int = 12

    def __post_init__(self) -> None:
        max_residual = require_finite(self.max_residual_m, "max_residual_m")
        huber = require_finite(self.huber_delta, "huber_delta")
        min_altitude = require_finite(self.min_altitude_m, "min_altitude_m")
        max_altitude = require_finite(self.max_altitude_m, "max_altitude_m")
        if max_residual <= 0.0:
            raise ValueError("max_residual_m must be positive")
        if huber <= 0.0:
            raise ValueError("huber_delta must be positive")
        if isinstance(self.min_inliers, bool) or not isinstance(self.min_inliers, int):
            raise ValueError("min_inliers must be an integer")
        if self.min_inliers < 2:
            raise ValueError("min_inliers must be at least 2")
        if max_altitude <= min_altitude:
            raise ValueError("max_altitude_m must exceed min_altitude_m")
        if isinstance(self.max_iterations, bool) or not isinstance(self.max_iterations, int):
            raise ValueError("max_iterations must be an integer")
        if self.max_iterations < 1:
            raise ValueError("max_iterations must be at least 1")
        object.__setattr__(self, "max_residual_m", max_residual)
        object.__setattr__(self, "huber_delta", huber)
        object.__setattr__(self, "min_altitude_m", min_altitude)
        object.__setattr__(self, "max_altitude_m", max_altitude)


@dataclass(frozen=True)
class AltitudeSolution:
    """A solved consensus altitude with deterministic quality metrics."""

    altitude_m: float
    altitude_std_m: float
    residual_rms_m: float
    inlier_count: int
    total_count: int

    def __post_init__(self) -> None:
        altitude = require_finite(self.altitude_m, "altitude_m")
        std = require_finite(self.altitude_std_m, "altitude_std_m")
        rms = require_finite(self.residual_rms_m, "residual_rms_m")
        if std < 0.0:
            raise ValueError("altitude_std_m must be non-negative")
        if rms < 0.0:
            raise ValueError("residual_rms_m must be non-negative")
        if isinstance(self.inlier_count, bool) or not isinstance(self.inlier_count, int):
            raise ValueError("inlier_count must be an integer")
        if isinstance(self.total_count, bool) or not isinstance(self.total_count, int):
            raise ValueError("total_count must be an integer")
        if self.inlier_count < 0 or self.total_count < 1:
            raise ValueError("invalid inlier or total count")
        if self.inlier_count > self.total_count:
            raise ValueError("inlier_count must not exceed total_count")
        object.__setattr__(self, "altitude_m", altitude)
        object.__setattr__(self, "altitude_std_m", std)
        object.__setattr__(self, "residual_rms_m", rms)


class AltitudeError(RuntimeError):
    """Fail-closed altitude solver error carrying a stable reason code."""

    def __init__(self, reason: str, detail: str = "") -> None:
        super().__init__(detail or reason)
        self.reason = reason


@dataclass(frozen=True)
class _ObservationRow:
    altitude_m: float
    sigma_m: float


def _weighted_altitude(
    rows: Sequence[_ObservationRow],
    huber_weights: Sequence[float],
) -> tuple[float, float]:
    total_weight = 0.0
    weighted_altitude = 0.0
    for row, huber in zip(rows, huber_weights, strict=True):
        variance = row.sigma_m * row.sigma_m
        if variance <= 0.0 or not math.isfinite(variance):
            raise AltitudeError("numeric-error", "invalid observation variance")
        weight = huber / variance
        if not math.isfinite(weight):
            raise AltitudeError("numeric-error", "non-finite observation weight")
        total_weight += weight
        weighted_altitude += weight * row.altitude_m
        if not (math.isfinite(total_weight) and math.isfinite(weighted_altitude)):
            raise AltitudeError("numeric-error", "non-finite altitude accumulator")
    if total_weight <= 0.0 or not math.isfinite(total_weight):
        raise AltitudeError("numeric-error", "non-positive total altitude weight")
    altitude = weighted_altitude / total_weight
    if not math.isfinite(altitude):
        raise AltitudeError("numeric-error", "non-finite altitude mean")
    return altitude, total_weight


def solve_altitude(
    observations: Sequence[object],
    config: AltitudeSolverConfig | None = None,
) -> AltitudeSolution:
    """Solve robust consensus altitude from redundant scalar altitude observations.

    Each observation must expose ``node_id``, ``altitude_m``, and ``uncertainty_m``. The
    solver exhaustively seeds from observation pairs, maximizes residual inliers, minimizes
    capped squared normalized residual, hard-excludes observations beyond the residual gate,
    and refines the consensus altitude with Huber IRLS. Failures raise :class:`AltitudeError`.
    """

    cfg = config if config is not None else AltitudeSolverConfig()
    samples = tuple(observations)
    if len(samples) < cfg.min_inliers:
        raise AltitudeError(
            "insufficient-observations",
            f"need at least {cfg.min_inliers} altitude observations",
        )
    rows: list[_ObservationRow] = []
    seen_nodes: set[str] = set()
    for sample in samples:
        node_id = getattr(sample, "node_id", None)
        altitude_value = getattr(sample, "altitude_m", None)
        sigma_value = getattr(sample, "uncertainty_m", None)
        if not isinstance(node_id, str) or not node_id.strip():
            raise AltitudeError("invalid-observation", "node_id must be a non-empty string")
        if node_id in seen_nodes:
            raise AltitudeError("invalid-observation", "duplicate channel node")
        if not isinstance(altitude_value, (int, float)) or isinstance(altitude_value, bool):
            raise AltitudeError("invalid-observation", "altitude_m must be numeric")
        if not isinstance(sigma_value, (int, float)) or isinstance(sigma_value, bool):
            raise AltitudeError("invalid-observation", "uncertainty_m must be numeric")
        try:
            altitude = require_finite(float(altitude_value), "altitude_m")
            sigma = require_finite(float(sigma_value), "uncertainty_m")
        except (OverflowError, ValueError) as exc:
            raise AltitudeError("invalid-observation", "non-finite observation value") from exc
        if sigma <= 0.0:
            raise AltitudeError("invalid-observation", "uncertainty_m must be positive")
        if altitude < cfg.min_altitude_m or altitude > cfg.max_altitude_m:
            raise AltitudeError(
                "altitude-out-of-range", "observation altitude outside configured range"
            )
        rows.append(_ObservationRow(altitude_m=altitude, sigma_m=sigma))
        seen_nodes.add(node_id)

    best_score: tuple[int, float] | None = None
    seed_altitude = 0.0
    last_error: AltitudeError | None = None
    for first, second in itertools.combinations(range(len(rows)), 2):
        seed_weights = [0.0] * len(rows)
        seed_weights[first] = 1.0
        seed_weights[second] = 1.0
        try:
            candidate_altitude, _ = _weighted_altitude(rows, seed_weights)
        except AltitudeError as exc:
            last_error = exc
            continue
        residuals = [abs(row.altitude_m - candidate_altitude) for row in rows]
        inlier_count = sum(1 for residual in residuals if residual <= cfg.max_residual_m)
        capped_cost = 0.0
        for row, residual in zip(rows, residuals, strict=True):
            normalized = residual / row.sigma_m
            capped = min(normalized, cfg.huber_delta)
            capped_cost += capped * capped
        score = (-inlier_count, capped_cost)
        if best_score is None or score < best_score:
            best_score = score
            seed_altitude = candidate_altitude
    if best_score is None:
        if last_error is not None:
            raise last_error
        raise AltitudeError("degenerate-solution", "no solvable observation pair")

    huber_weights = []
    for row in rows:
        residual = abs(row.altitude_m - seed_altitude)
        huber_weights.append(1.0 if residual <= cfg.max_residual_m else 0.0)
    altitude = seed_altitude
    total_weight = 0.0
    for _ in range(cfg.max_iterations):
        altitude, total_weight = _weighted_altitude(rows, huber_weights)
        updated: list[float] = []
        max_change = 0.0
        for row, reading in zip(rows, huber_weights, strict=True):
            if reading == 0.0:
                updated.append(0.0)
                continue
            residual = abs(row.altitude_m - altitude)
            normalized = residual / row.sigma_m
            if normalized <= cfg.huber_delta:
                new_weight = 1.0
            else:
                new_weight = cfg.huber_delta / normalized
            if not math.isfinite(new_weight):
                raise AltitudeError("numeric-error", "non-finite robust weight")
            updated.append(new_weight)
            max_change = max(max_change, abs(new_weight - reading))
        huber_weights = updated
        if max_change < 1.0e-9:
            break
    altitude, total_weight = _weighted_altitude(rows, huber_weights)
    residuals = [abs(row.altitude_m - altitude) for row in rows]
    inlier_residuals = [residual for residual in residuals if residual <= cfg.max_residual_m]
    if len(inlier_residuals) < cfg.min_inliers:
        raise AltitudeError("insufficient-inliers", "too few residual inliers")
    if altitude < cfg.min_altitude_m or altitude > cfg.max_altitude_m:
        raise AltitudeError("altitude-out-of-range", "consensus altitude outside configured range")
    variance_component = 1.0 / total_weight
    if not math.isfinite(variance_component) or variance_component < 0.0:
        raise AltitudeError("numeric-error", "invalid altitude covariance")
    std_m = math.sqrt(variance_component)
    rms_m = math.sqrt(
        sum(residual * residual for residual in inlier_residuals) / len(inlier_residuals)
    )
    return AltitudeSolution(
        altitude_m=altitude,
        altitude_std_m=std_m,
        residual_rms_m=rms_m,
        inlier_count=len(inlier_residuals),
        total_count=len(rows),
    )
