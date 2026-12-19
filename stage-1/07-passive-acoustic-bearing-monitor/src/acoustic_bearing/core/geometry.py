"""Planar microphone-array geometry and robust far-field TDOA bearing solving.

The model is a deterministic planar-wavefront observation model. It consumes local TDOA
scalars and microphone coordinates only; it does not capture or synthesize raw audio, and
it has no network, RF, hardware, or actuator interface.
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from .clock_math import require_finite


@dataclass(frozen=True)
class MicrophoneSpec:
    """Planar microphone position in local east/north metres."""

    node_id: str
    east_m: float
    north_m: float

    def __post_init__(self) -> None:
        if not isinstance(self.node_id, str) or not self.node_id.strip():
            raise ValueError("node_id must not be empty")
        east = require_finite(self.east_m, "east_m")
        north = require_finite(self.north_m, "north_m")
        object.__setattr__(self, "node_id", self.node_id.strip())
        object.__setattr__(self, "east_m", east)
        object.__setattr__(self, "north_m", north)


def validate_microphone_array(
    microphones: Iterable[MicrophoneSpec],
    reference_id: str,
) -> tuple[MicrophoneSpec, ...]:
    """Validate unique microphone IDs, a configured reference, and planar aperture."""

    if not isinstance(reference_id, str) or not reference_id.strip():
        raise ValueError("reference_id must not be empty")
    reference = reference_id.strip()
    array = tuple(microphones)
    if len(array) < 3:
        raise ValueError("at least three microphones are required")
    seen: set[str] = set()
    for mic in array:
        if not isinstance(mic, MicrophoneSpec):
            raise ValueError("microphones must contain MicrophoneSpec values")
        if mic.node_id in seen:
            raise ValueError(f"duplicate microphone id: {mic.node_id}")
        seen.add(mic.node_id)
    if reference not in seen:
        raise ValueError(f"reference microphone not found: {reference}")
    non_reference = [mic for mic in array if mic.node_id != reference]
    if len(non_reference) < 2:
        raise ValueError("at least two non-reference microphones are required")
    origin = array[0]
    max_cross = 0.0
    for first_index, first in enumerate(array):
        for second in array[first_index + 1 :]:
            de1 = first.east_m - origin.east_m
            dn1 = first.north_m - origin.north_m
            de2 = second.east_m - origin.east_m
            dn2 = second.north_m - origin.north_m
            max_cross = max(max_cross, abs(de1 * dn2 - dn1 * de2))
    if max_cross <= 1.0e-9:
        raise ValueError("microphone array is geometrically degenerate")
    return array


def predict_tdoa_s(
    reference: MicrophoneSpec,
    node: MicrophoneSpec,
    unit_east: float,
    unit_north: float,
    speed_of_sound_m_per_s: float,
) -> float:
    """Predict node-minus-reference TDOA for a unit far-field source direction."""

    ue = require_finite(unit_east, "unit_east")
    un = require_finite(unit_north, "unit_north")
    speed = require_finite(speed_of_sound_m_per_s, "speed_of_sound_m_per_s")
    if speed <= 0.0:
        raise ValueError("speed_of_sound_m_per_s must be positive")
    delta_east = node.east_m - reference.east_m
    delta_north = node.north_m - reference.north_m
    return -(delta_east * ue + delta_north * un) / speed


def angular_difference_deg(first_deg: float, second_deg: float) -> float:
    """Return the smallest absolute angular separation between two bearings."""

    first = require_finite(first_deg, "first_deg")
    second = require_finite(second_deg, "second_deg")
    delta = abs((first - second + 180.0) % 360.0 - 180.0)
    return min(delta, 360.0 - delta)


@dataclass(frozen=True)
class BearingSolverConfig:
    """Robust weighted least-squares bearing solver limits."""

    speed_of_sound_m_per_s: float = 343.0
    max_tdoa_residual_s: float = 0.0004
    huber_delta: float = 2.0
    min_inliers: int = 2
    min_information_eigenvalue: float = 1.0e-8
    max_iterations: int = 12

    def __post_init__(self) -> None:
        speed = require_finite(self.speed_of_sound_m_per_s, "speed_of_sound_m_per_s")
        max_residual = require_finite(self.max_tdoa_residual_s, "max_tdoa_residual_s")
        huber = require_finite(self.huber_delta, "huber_delta")
        min_eigen = require_finite(self.min_information_eigenvalue, "min_information_eigenvalue")
        if speed <= 0.0:
            raise ValueError("speed_of_sound_m_per_s must be positive")
        if max_residual <= 0.0:
            raise ValueError("max_tdoa_residual_s must be positive")
        if huber <= 0.0:
            raise ValueError("huber_delta must be positive")
        if isinstance(self.min_inliers, bool) or not isinstance(self.min_inliers, int):
            raise ValueError("min_inliers must be an integer")
        if self.min_inliers < 2:
            raise ValueError("min_inliers must be at least 2")
        if min_eigen <= 0.0:
            raise ValueError("min_information_eigenvalue must be positive")
        if isinstance(self.max_iterations, bool) or not isinstance(self.max_iterations, int):
            raise ValueError("max_iterations must be an integer")
        if self.max_iterations < 1:
            raise ValueError("max_iterations must be at least 1")
        object.__setattr__(self, "speed_of_sound_m_per_s", speed)
        object.__setattr__(self, "max_tdoa_residual_s", max_residual)
        object.__setattr__(self, "huber_delta", huber)
        object.__setattr__(self, "min_information_eigenvalue", min_eigen)


@dataclass(frozen=True)
class BearingSolution:
    """A solved planar bearing with deterministic quality metrics."""

    bearing_deg: float
    bearing_std_deg: float
    residual_rms_s: float
    inlier_count: int
    total_count: int
    unit_east: float
    unit_north: float

    def __post_init__(self) -> None:
        bearing = require_finite(self.bearing_deg, "bearing_deg")
        std = require_finite(self.bearing_std_deg, "bearing_std_deg")
        rms = require_finite(self.residual_rms_s, "residual_rms_s")
        ue = require_finite(self.unit_east, "unit_east")
        un = require_finite(self.unit_north, "unit_north")
        if not 0.0 <= bearing < 360.0:
            raise ValueError("bearing_deg must be in [0, 360)")
        if std < 0.0:
            raise ValueError("bearing_std_deg must be non-negative")
        if rms < 0.0:
            raise ValueError("residual_rms_s must be non-negative")
        norm = math.hypot(ue, un)
        if abs(norm - 1.0) > 1.0e-6:
            raise ValueError("unit direction must have unit length")
        if isinstance(self.inlier_count, bool) or not isinstance(self.inlier_count, int):
            raise ValueError("inlier_count must be an integer")
        if isinstance(self.total_count, bool) or not isinstance(self.total_count, int):
            raise ValueError("total_count must be an integer")
        if self.inlier_count < 0 or self.total_count < 1:
            raise ValueError("invalid inlier or total count")
        if self.inlier_count > self.total_count:
            raise ValueError("inlier_count must not exceed total_count")
        object.__setattr__(self, "bearing_deg", bearing)
        object.__setattr__(self, "bearing_std_deg", std)
        object.__setattr__(self, "residual_rms_s", rms)
        object.__setattr__(self, "unit_east", ue)
        object.__setattr__(self, "unit_north", un)


class BearingError(RuntimeError):
    """Fail-closed bearing solver error carrying a stable reason code."""

    def __init__(self, reason: str, detail: str = "") -> None:
        super().__init__(detail or reason)
        self.reason = reason


@dataclass(frozen=True)
class _ObservationRow:
    tdoa_s: float
    sigma_s: float
    a_east: float
    a_north: float


def _solve_direction(
    rows: Sequence[_ObservationRow],
    huber_weights: Sequence[float],
    min_eigenvalue: float,
) -> tuple[float, float, float, float, float, float]:
    n_ee = 0.0
    n_en = 0.0
    n_nn = 0.0
    rhs_e = 0.0
    rhs_n = 0.0
    for row, huber in zip(rows, huber_weights, strict=True):
        variance = row.sigma_s * row.sigma_s
        if variance <= 0.0 or not math.isfinite(variance):
            raise BearingError("numeric-error", "invalid observation variance")
        weight = huber / variance
        if not math.isfinite(weight):
            raise BearingError("numeric-error", "non-finite observation weight")
        n_ee += weight * row.a_east * row.a_east
        n_en += weight * row.a_east * row.a_north
        n_nn += weight * row.a_north * row.a_north
        rhs_e += weight * row.a_east * row.tdoa_s
        rhs_n += weight * row.a_north * row.tdoa_s
    values = (n_ee, n_en, n_nn, rhs_e, rhs_n)
    if not all(math.isfinite(value) for value in values):
        raise BearingError("numeric-error", "non-finite normal equations")
    trace = n_ee + n_nn
    disc = math.sqrt(max(0.0, (n_ee - n_nn) ** 2 + 4.0 * n_en * n_en))
    lambda_min = (trace - disc) / 2.0
    det = n_ee * n_nn - n_en * n_en
    if lambda_min <= min_eigenvalue or det <= 0.0 or not math.isfinite(det):
        raise BearingError("degenerate-geometry", "insufficient bearing information")
    v_e = (n_nn * rhs_e - n_en * rhs_n) / det
    v_n = (-n_en * rhs_e + n_ee * rhs_n) / det
    if not (math.isfinite(v_e) and math.isfinite(v_n)):
        raise BearingError("numeric-error", "non-finite direction solution")
    norm = math.hypot(v_e, v_n)
    if norm < 0.25 or norm > 4.0:
        raise BearingError("degenerate-solution", "direction solution norm is inconsistent")
    u_e = v_e / norm
    u_n = v_n / norm
    cov_ee = n_nn / det
    cov_nn = n_ee / det
    cov_en = -n_en / det
    return u_e, u_n, cov_ee, cov_nn, cov_en, norm


def solve_bearing(
    observations: Sequence[object],
    microphones: Iterable[MicrophoneSpec],
    reference_id: str,
    config: BearingSolverConfig | None = None,
) -> BearingSolution:
    """Solve a robust far-field planar bearing from TDOA observations.

    Each observation must expose ``node_id``, ``reference_id``, ``tdoa_s``, and
    ``uncertainty_s``. The solver uses iterative Huber-reweighted linear least squares on
    the unit direction vector, then normalizes the result and derives a linearized bearing
    standard deviation. Failures raise :class:`BearingError` with a stable reason code.
    """

    cfg = config if config is not None else BearingSolverConfig()
    array = validate_microphone_array(microphones, reference_id)
    reference = reference_id.strip()
    mic_by_id = {mic.node_id: mic for mic in array}
    ref_mic = mic_by_id[reference]
    samples = tuple(observations)
    if len(samples) < cfg.min_inliers:
        raise BearingError(
            "insufficient-observations",
            f"need at least {cfg.min_inliers} TDOA observations",
        )
    rows: list[_ObservationRow] = []
    seen_nodes: set[str] = set()
    for sample in samples:
        node_id = getattr(sample, "node_id", None)
        obs_ref = getattr(sample, "reference_id", None)
        tdoa_value = getattr(sample, "tdoa_s", None)
        sigma_value = getattr(sample, "uncertainty_s", None)
        if not isinstance(node_id, str) or node_id == reference or node_id not in mic_by_id:
            raise BearingError("invalid-observation", "unknown or reference microphone node")
        if node_id in seen_nodes:
            raise BearingError("invalid-observation", "duplicate microphone node")
        if obs_ref != reference:
            raise BearingError("invalid-observation", "reference microphone mismatch")
        if not isinstance(tdoa_value, (int, float)) or isinstance(tdoa_value, bool):
            raise BearingError("invalid-observation", "tdoa_s must be numeric")
        if not isinstance(sigma_value, (int, float)) or isinstance(sigma_value, bool):
            raise BearingError("invalid-observation", "uncertainty_s must be numeric")
        try:
            tdoa = require_finite(float(tdoa_value), "tdoa_s")
            sigma = require_finite(float(sigma_value), "uncertainty_s")
        except (OverflowError, ValueError) as exc:
            raise BearingError("invalid-observation", "non-finite observation value") from exc
        if sigma <= 0.0:
            raise BearingError("invalid-observation", "uncertainty_s must be positive")
        mic = mic_by_id[node_id]
        delta_east = mic.east_m - ref_mic.east_m
        delta_north = mic.north_m - ref_mic.north_m
        a_east = -delta_east / cfg.speed_of_sound_m_per_s
        a_north = -delta_north / cfg.speed_of_sound_m_per_s
        if not (math.isfinite(a_east) and math.isfinite(a_north)):
            raise BearingError("numeric-error", "non-finite geometry row")
        rows.append(
            _ObservationRow(
                tdoa_s=tdoa,
                sigma_s=sigma,
                a_east=a_east,
                a_north=a_north,
            )
        )
        seen_nodes.add(node_id)

    # Deterministic exhaustive two-observation seeding prevents a large single-channel
    # outlier from pulling the initial least-squares fit into a wrong local minimum. The
    # seed maximizes inlier count and then minimizes a capped squared residual score so a
    # gross outlier cannot dominate the comparison.
    best_score: tuple[int, float] | None = None
    seed_e = 0.0
    seed_n = 1.0
    last_error: BearingError | None = None
    for first, second in itertools.combinations(range(len(rows)), 2):
        seed_weights = [0.0] * len(rows)
        seed_weights[first] = 1.0
        seed_weights[second] = 1.0
        try:
            candidate_e, candidate_n, _, _, _, _ = _solve_direction(
                rows, seed_weights, cfg.min_information_eigenvalue
            )
        except BearingError as exc:
            last_error = exc
            continue
        residuals = [
            row.tdoa_s - (row.a_east * candidate_e + row.a_north * candidate_n) for row in rows
        ]
        inlier_count = sum(1 for residual in residuals if abs(residual) <= cfg.max_tdoa_residual_s)
        capped_cost = 0.0
        for row, residual in zip(rows, residuals, strict=True):
            normalized = abs(residual) / row.sigma_s
            capped = min(normalized, cfg.huber_delta)
            capped_cost += capped * capped
        score = (-inlier_count, capped_cost)
        if best_score is None or score < best_score:
            best_score = score
            seed_e = candidate_e
            seed_n = candidate_n
    if best_score is None:
        if last_error is not None:
            raise last_error
        raise BearingError("degenerate-geometry", "no solvable observation pair")
    huber_weights = []
    for row in rows:
        residual = row.tdoa_s - (row.a_east * seed_e + row.a_north * seed_n)
        # Hard-exclude observations beyond the solver residual gate; Huber weights then
        # refine only the candidate inlier set.
        huber_weights.append(1.0 if abs(residual) <= cfg.max_tdoa_residual_s else 0.0)
    u_e = seed_e
    u_n = seed_n
    cov_ee = 0.0
    cov_nn = 0.0
    cov_en = 0.0
    for _ in range(cfg.max_iterations):
        u_e, u_n, cov_ee, cov_nn, cov_en, _ = _solve_direction(
            rows, huber_weights, cfg.min_information_eigenvalue
        )
        updated: list[float] = []
        max_change = 0.0
        for row, reading in zip(rows, huber_weights, strict=True):
            if reading == 0.0:
                updated.append(0.0)
                continue
            residual = row.tdoa_s - (row.a_east * u_e + row.a_north * u_n)
            normalized = abs(residual) / row.sigma_s
            if normalized <= cfg.huber_delta:
                new_weight = 1.0
            else:
                new_weight = cfg.huber_delta / normalized
            if not math.isfinite(new_weight):
                raise BearingError("numeric-error", "non-finite robust weight")
            updated.append(new_weight)
            max_change = max(max_change, abs(new_weight - reading))
        huber_weights = updated
        if max_change < 1.0e-9:
            break
    # Refit once with the final robust weights so reported covariance and direction match.
    u_e, u_n, cov_ee, cov_nn, cov_en, norm = _solve_direction(
        rows, huber_weights, cfg.min_information_eigenvalue
    )
    residuals = [row.tdoa_s - (row.a_east * u_e + row.a_north * u_n) for row in rows]
    inlier_residuals = [
        residual for residual in residuals if abs(residual) <= cfg.max_tdoa_residual_s
    ]
    if len(inlier_residuals) < cfg.min_inliers:
        raise BearingError("insufficient-inliers", "too few residual inliers")
    # Delta-method bearing variance: the Jacobian of atan2(v_e, v_n) carries a
    # 1/|v|^2 factor, and |v| is not one in general (the unit direction is v/|v|).
    variance_rad2 = (u_n * u_n * cov_ee + u_e * u_e * cov_nn - 2.0 * u_e * u_n * cov_en) / (
        norm * norm
    )
    if not math.isfinite(variance_rad2) or variance_rad2 < -1.0e-12:
        raise BearingError("numeric-error", "invalid bearing covariance")
    variance_deg2 = max(0.0, variance_rad2) * (180.0 / math.pi) ** 2
    std_deg = math.sqrt(variance_deg2)
    rms_s = math.sqrt(
        sum(residual * residual for residual in inlier_residuals) / len(inlier_residuals)
    )
    bearing_deg = (math.degrees(math.atan2(u_e, u_n)) + 360.0) % 360.0
    if bearing_deg >= 360.0:
        bearing_deg = 0.0
    return BearingSolution(
        bearing_deg=bearing_deg,
        bearing_std_deg=std_deg,
        residual_rms_s=rms_s,
        inlier_count=len(inlier_residuals),
        total_count=len(rows),
        unit_east=u_e,
        unit_north=u_n,
    )
