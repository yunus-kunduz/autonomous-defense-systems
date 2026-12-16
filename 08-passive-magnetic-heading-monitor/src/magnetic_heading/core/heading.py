"""Planar horizontal magnetic-field geometry and robust multi-channel heading solving.

The model consumes local horizontal magnetic-field vector scalars only. It does not access a
magnetometer, generate or cancel magnetic fields, perform anomaly targeting, or command a
control loop. Heading is clockwise from true north after applying configured east-positive
magnetic declination.
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Sequence
from dataclasses import dataclass

from .clock_math import require_finite


def horizontal_field_vector(
    heading_deg: float,
    declination_deg: float,
    field_strength_ut: float,
) -> tuple[float, float]:
    """Return body-forward and body-right horizontal field components in microtesla.

    ``heading_deg`` is true heading clockwise from true north. A positive
    ``declination_deg`` means magnetic north lies east of true north. The returned vector is
    ``(bx_ut, by_ut)`` in body-frame forward/right axes and has norm ``field_strength_ut``.
    """

    heading = require_finite(heading_deg, "heading_deg")
    declination = require_finite(declination_deg, "declination_deg")
    strength = require_finite(field_strength_ut, "field_strength_ut")
    if strength <= 0.0:
        raise ValueError("field_strength_ut must be positive")
    magnetic_heading = math.radians(heading - declination)
    return strength * math.cos(magnetic_heading), -strength * math.sin(magnetic_heading)


def magnetic_heading_deg(bx_ut: float, by_ut: float) -> float:
    """Return magnetic heading clockwise from magnetic north in degrees."""

    bx = require_finite(bx_ut, "bx_ut")
    by = require_finite(by_ut, "by_ut")
    if math.hypot(bx, by) <= 0.0:
        raise ValueError("horizontal magnetic vector must be non-zero")
    return (math.degrees(math.atan2(-by, bx)) + 360.0) % 360.0


def heading_deg_from_vector(bx_ut: float, by_ut: float, declination_deg: float = 0.0) -> float:
    """Return true heading clockwise from true north after declination correction."""

    declination = require_finite(declination_deg, "declination_deg")
    heading = (magnetic_heading_deg(bx_ut, by_ut) + declination) % 360.0
    return 0.0 if heading >= 360.0 else heading


def angular_difference_deg(first_deg: float, second_deg: float) -> float:
    """Return the smallest absolute angular separation between two headings."""

    first = require_finite(first_deg, "first_deg")
    second = require_finite(second_deg, "second_deg")
    delta = abs((first - second + 180.0) % 360.0 - 180.0)
    return min(delta, 360.0 - delta)


@dataclass(frozen=True)
class HeadingSolverConfig:
    """Robust multi-channel horizontal-field solver limits."""

    declination_deg: float = 0.0
    max_vector_residual_ut: float = 1.5
    huber_delta: float = 2.0
    min_inliers: int = 3
    min_field_ut: float = 5.0
    max_field_ut: float = 100.0
    max_iterations: int = 12

    def __post_init__(self) -> None:
        declination = require_finite(self.declination_deg, "declination_deg")
        max_residual = require_finite(self.max_vector_residual_ut, "max_vector_residual_ut")
        huber = require_finite(self.huber_delta, "huber_delta")
        min_field = require_finite(self.min_field_ut, "min_field_ut")
        max_field = require_finite(self.max_field_ut, "max_field_ut")
        if max_residual <= 0.0:
            raise ValueError("max_vector_residual_ut must be positive")
        if huber <= 0.0:
            raise ValueError("huber_delta must be positive")
        if isinstance(self.min_inliers, bool) or not isinstance(self.min_inliers, int):
            raise ValueError("min_inliers must be an integer")
        if self.min_inliers < 2:
            raise ValueError("min_inliers must be at least 2")
        if min_field <= 0.0:
            raise ValueError("min_field_ut must be positive")
        if max_field <= min_field:
            raise ValueError("max_field_ut must exceed min_field_ut")
        if isinstance(self.max_iterations, bool) or not isinstance(self.max_iterations, int):
            raise ValueError("max_iterations must be an integer")
        if self.max_iterations < 1:
            raise ValueError("max_iterations must be at least 1")
        object.__setattr__(self, "declination_deg", declination)
        object.__setattr__(self, "max_vector_residual_ut", max_residual)
        object.__setattr__(self, "huber_delta", huber)
        object.__setattr__(self, "min_field_ut", min_field)
        object.__setattr__(self, "max_field_ut", max_field)


@dataclass(frozen=True)
class HeadingSolution:
    """A solved planar heading with deterministic quality metrics."""

    heading_deg: float
    heading_std_deg: float
    residual_rms_ut: float
    field_strength_ut: float
    inlier_count: int
    total_count: int
    bx_ut: float
    by_ut: float

    def __post_init__(self) -> None:
        heading = require_finite(self.heading_deg, "heading_deg")
        std = require_finite(self.heading_std_deg, "heading_std_deg")
        rms = require_finite(self.residual_rms_ut, "residual_rms_ut")
        strength = require_finite(self.field_strength_ut, "field_strength_ut")
        bx = require_finite(self.bx_ut, "bx_ut")
        by = require_finite(self.by_ut, "by_ut")
        if not 0.0 <= heading < 360.0:
            raise ValueError("heading_deg must be in [0, 360)")
        if std < 0.0:
            raise ValueError("heading_std_deg must be non-negative")
        if rms < 0.0:
            raise ValueError("residual_rms_ut must be non-negative")
        if strength <= 0.0:
            raise ValueError("field_strength_ut must be positive")
        if abs(math.hypot(bx, by) - strength) > 1.0e-6:
            raise ValueError("field_strength_ut must match vector norm")
        if isinstance(self.inlier_count, bool) or not isinstance(self.inlier_count, int):
            raise ValueError("inlier_count must be an integer")
        if isinstance(self.total_count, bool) or not isinstance(self.total_count, int):
            raise ValueError("total_count must be an integer")
        if self.inlier_count < 0 or self.total_count < 1:
            raise ValueError("invalid inlier or total count")
        if self.inlier_count > self.total_count:
            raise ValueError("inlier_count must not exceed total_count")
        object.__setattr__(self, "heading_deg", heading)
        object.__setattr__(self, "heading_std_deg", std)
        object.__setattr__(self, "residual_rms_ut", rms)
        object.__setattr__(self, "field_strength_ut", strength)
        object.__setattr__(self, "bx_ut", bx)
        object.__setattr__(self, "by_ut", by)


class HeadingError(RuntimeError):
    """Fail-closed heading solver error carrying a stable reason code."""

    def __init__(self, reason: str, detail: str = "") -> None:
        super().__init__(detail or reason)
        self.reason = reason


@dataclass(frozen=True)
class _ObservationRow:
    bx_ut: float
    by_ut: float
    sigma_ut: float


def _weighted_field(
    rows: Sequence[_ObservationRow],
    huber_weights: Sequence[float],
) -> tuple[float, float, float]:
    total_weight = 0.0
    weighted_bx = 0.0
    weighted_by = 0.0
    for row, huber in zip(rows, huber_weights, strict=True):
        variance = row.sigma_ut * row.sigma_ut
        if variance <= 0.0 or not math.isfinite(variance):
            raise HeadingError("numeric-error", "invalid observation variance")
        weight = huber / variance
        if not math.isfinite(weight):
            raise HeadingError("numeric-error", "non-finite observation weight")
        total_weight += weight
        weighted_bx += weight * row.bx_ut
        weighted_by += weight * row.by_ut
        if not (
            math.isfinite(total_weight)
            and math.isfinite(weighted_bx)
            and math.isfinite(weighted_by)
        ):
            raise HeadingError("numeric-error", "non-finite field accumulator")
    if total_weight <= 0.0 or not math.isfinite(total_weight):
        raise HeadingError("numeric-error", "non-positive total field weight")
    bx = weighted_bx / total_weight
    by = weighted_by / total_weight
    if not (math.isfinite(bx) and math.isfinite(by)):
        raise HeadingError("numeric-error", "non-finite field mean")
    return bx, by, total_weight


def solve_heading(
    observations: Sequence[object],
    config: HeadingSolverConfig | None = None,
) -> HeadingSolution:
    """Solve robust planar true heading from redundant horizontal-field vectors.

    Each observation must expose ``node_id``, ``bx_ut``, ``by_ut``, and ``uncertainty_ut``.
    The solver exhaustively seeds from observation pairs, maximizes residual inliers, minimizes
    capped squared normalized residual, hard-excludes observations beyond the residual gate,
    and refines the consensus vector with Huber IRLS. Failures raise :class:`HeadingError`.
    """

    cfg = config if config is not None else HeadingSolverConfig()
    samples = tuple(observations)
    if len(samples) < cfg.min_inliers:
        raise HeadingError(
            "insufficient-observations",
            f"need at least {cfg.min_inliers} heading observations",
        )
    rows: list[_ObservationRow] = []
    seen_nodes: set[str] = set()
    for sample in samples:
        node_id = getattr(sample, "node_id", None)
        bx_value = getattr(sample, "bx_ut", None)
        by_value = getattr(sample, "by_ut", None)
        sigma_value = getattr(sample, "uncertainty_ut", None)
        if not isinstance(node_id, str) or not node_id.strip():
            raise HeadingError("invalid-observation", "node_id must be a non-empty string")
        if node_id in seen_nodes:
            raise HeadingError("invalid-observation", "duplicate channel node")
        if not isinstance(bx_value, (int, float)) or isinstance(bx_value, bool):
            raise HeadingError("invalid-observation", "bx_ut must be numeric")
        if not isinstance(by_value, (int, float)) or isinstance(by_value, bool):
            raise HeadingError("invalid-observation", "by_ut must be numeric")
        if not isinstance(sigma_value, (int, float)) or isinstance(sigma_value, bool):
            raise HeadingError("invalid-observation", "uncertainty_ut must be numeric")
        try:
            bx = require_finite(float(bx_value), "bx_ut")
            by = require_finite(float(by_value), "by_ut")
            sigma = require_finite(float(sigma_value), "uncertainty_ut")
        except (OverflowError, ValueError) as exc:
            raise HeadingError("invalid-observation", "non-finite observation value") from exc
        if sigma <= 0.0:
            raise HeadingError("invalid-observation", "uncertainty_ut must be positive")
        magnitude = math.hypot(bx, by)
        if (
            not math.isfinite(magnitude)
            or magnitude < cfg.min_field_ut
            or magnitude > cfg.max_field_ut
        ):
            raise HeadingError(
                "invalid-field-magnitude", "field magnitude outside configured range"
            )
        rows.append(_ObservationRow(bx_ut=bx, by_ut=by, sigma_ut=sigma))
        seen_nodes.add(node_id)

    best_score: tuple[int, float] | None = None
    seed_bx = 0.0
    seed_by = 0.0
    last_error: HeadingError | None = None
    for first, second in itertools.combinations(range(len(rows)), 2):
        seed_weights = [0.0] * len(rows)
        seed_weights[first] = 1.0
        seed_weights[second] = 1.0
        try:
            candidate_bx, candidate_by, _ = _weighted_field(rows, seed_weights)
        except HeadingError as exc:
            last_error = exc
            continue
        residuals = [math.hypot(row.bx_ut - candidate_bx, row.by_ut - candidate_by) for row in rows]
        inlier_count = sum(1 for residual in residuals if residual <= cfg.max_vector_residual_ut)
        capped_cost = 0.0
        for row, residual in zip(rows, residuals, strict=True):
            normalized = residual / row.sigma_ut
            capped = min(normalized, cfg.huber_delta)
            capped_cost += capped * capped
        score = (-inlier_count, capped_cost)
        if best_score is None or score < best_score:
            best_score = score
            seed_bx = candidate_bx
            seed_by = candidate_by
    if best_score is None:
        if last_error is not None:
            raise last_error
        raise HeadingError("degenerate-solution", "no solvable observation pair")

    huber_weights = []
    for row in rows:
        residual = math.hypot(row.bx_ut - seed_bx, row.by_ut - seed_by)
        huber_weights.append(1.0 if residual <= cfg.max_vector_residual_ut else 0.0)
    bx = seed_bx
    by = seed_by
    total_weight = 0.0
    for _ in range(cfg.max_iterations):
        bx, by, total_weight = _weighted_field(rows, huber_weights)
        updated: list[float] = []
        max_change = 0.0
        for row, reading in zip(rows, huber_weights, strict=True):
            if reading == 0.0:
                updated.append(0.0)
                continue
            residual = math.hypot(row.bx_ut - bx, row.by_ut - by)
            normalized = residual / row.sigma_ut
            if normalized <= cfg.huber_delta:
                new_weight = 1.0
            else:
                new_weight = cfg.huber_delta / normalized
            if not math.isfinite(new_weight):
                raise HeadingError("numeric-error", "non-finite robust weight")
            updated.append(new_weight)
            max_change = max(max_change, abs(new_weight - reading))
        huber_weights = updated
        if max_change < 1.0e-9:
            break
    bx, by, total_weight = _weighted_field(rows, huber_weights)
    residuals = [math.hypot(row.bx_ut - bx, row.by_ut - by) for row in rows]
    inlier_residuals = [
        residual for residual in residuals if residual <= cfg.max_vector_residual_ut
    ]
    if len(inlier_residuals) < cfg.min_inliers:
        raise HeadingError("insufficient-inliers", "too few residual inliers")
    strength = math.hypot(bx, by)
    if not math.isfinite(strength) or strength < cfg.min_field_ut or strength > cfg.max_field_ut:
        raise HeadingError("invalid-field-magnitude", "consensus field magnitude outside range")
    variance_component = 1.0 / total_weight
    if not math.isfinite(variance_component) or variance_component < 0.0:
        raise HeadingError("numeric-error", "invalid heading covariance")
    variance_deg2 = variance_component / (strength * strength) * (180.0 / math.pi) ** 2
    if not math.isfinite(variance_deg2) or variance_deg2 < 0.0:
        raise HeadingError("numeric-error", "invalid heading variance")
    std_deg = math.sqrt(variance_deg2)
    rms_ut = math.sqrt(
        sum(residual * residual for residual in inlier_residuals) / len(inlier_residuals)
    )
    heading = heading_deg_from_vector(bx, by, cfg.declination_deg)
    return HeadingSolution(
        heading_deg=heading,
        heading_std_deg=std_deg,
        residual_rms_ut=rms_ut,
        field_strength_ut=strength,
        inlier_count=len(inlier_residuals),
        total_count=len(rows),
        bx_ut=bx,
        by_ut=by,
    )
