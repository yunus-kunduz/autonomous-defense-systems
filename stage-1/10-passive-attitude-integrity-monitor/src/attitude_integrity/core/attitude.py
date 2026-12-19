"""Angular helpers and robust multi-channel attitude solving.

The model consumes local roll/pitch/yaw attitude observations in radians only. It does not
access an IMU, gyroscope, accelerometer, magnetometer, GNSS receiver, flight controller, or
hardware bus, and it never commands a control loop. Attitudes use intrinsic yaw-pitch-roll
Euler angles (Z-Y-X) and unit quaternions with active rotation
``R = Rz(yaw) @ Ry(pitch) @ Rx(roll)``. Quaternions ``q`` and ``-q`` represent the same
rotation, so all consensus and residual math uses geodesic rotation angle in ``[0, pi]``.
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import cast

from .clock_math import require_finite

_HALF_PI = math.pi / 2.0
_TWO_PI = 2.0 * math.pi
_SINGULAR_EPS = 1.0e-14


def wrap_angle_rad(angle_rad: float) -> float:
    """Wrap a finite angle in radians to the half-open interval ``[-pi, pi)``."""

    angle = require_finite(angle_rad, "angle_rad")
    wrapped = (angle + math.pi) % _TWO_PI - math.pi
    if not math.isfinite(wrapped):  # pragma: no cover - finite inputs cannot overflow modulo
        raise ValueError("wrapped angle must be finite")
    return wrapped


def angle_difference_rad(first_rad: float, second_rad: float) -> float:
    """Return the wrapped shortest-arc ``first_rad - second_rad`` in radians."""

    first = require_finite(first_rad, "first_rad")
    second = require_finite(second_rad, "second_rad")
    difference = first - second
    if not math.isfinite(difference):
        raise ValueError("angle difference must be finite")
    return wrap_angle_rad(difference)


@dataclass(frozen=True)
class Quaternion:
    """Unit quaternion in scalar-last ``(x, y, z, w)`` order.

    Finite inputs are normalized on construction. ``q`` and ``-q`` encode the same
    rotation; residual and consensus helpers resolve the sign ambiguity explicitly.
    """

    x: float = 0.0
    y: float = 0.0
    z: float = 0.0
    w: float = 1.0

    def __post_init__(self) -> None:
        x = require_finite(self.x, "x")
        y = require_finite(self.y, "y")
        z = require_finite(self.z, "z")
        w = require_finite(self.w, "w")
        norm = math.sqrt(x * x + y * y + z * z + w * w)
        if not math.isfinite(norm) or norm <= 0.0:
            raise ValueError("quaternion norm must be finite and positive")
        object.__setattr__(self, "x", x / norm)
        object.__setattr__(self, "y", y / norm)
        object.__setattr__(self, "z", z / norm)
        object.__setattr__(self, "w", w / norm)


def quaternion_from_euler(
    roll_rad: float,
    pitch_rad: float,
    yaw_rad: float,
) -> Quaternion:
    """Convert intrinsic yaw-pitch-roll Euler angles to a unit quaternion."""

    roll = require_finite(roll_rad, "roll_rad")
    pitch = require_finite(pitch_rad, "pitch_rad")
    yaw = require_finite(yaw_rad, "yaw_rad")
    if pitch < -_HALF_PI or pitch > _HALF_PI:
        raise ValueError("pitch_rad must be within [-pi/2, pi/2]")
    wrapped_yaw = wrap_angle_rad(yaw)
    half_roll = roll * 0.5
    half_pitch = pitch * 0.5
    half_yaw = wrapped_yaw * 0.5
    cr = math.cos(half_roll)
    sr = math.sin(half_roll)
    cp = math.cos(half_pitch)
    sp = math.sin(half_pitch)
    cy = math.cos(half_yaw)
    sy = math.sin(half_yaw)
    return Quaternion(
        x=sr * cp * cy - cr * sp * sy,
        y=cr * sp * cy + sr * cp * sy,
        z=cr * cp * sy - sr * sp * cy,
        w=cr * cp * cy + sr * sp * sy,
    )


def euler_from_quaternion(quaternion: Quaternion) -> tuple[float, float, float]:
    """Convert a unit quaternion to canonical intrinsic yaw-pitch-roll angles."""

    if not isinstance(quaternion, Quaternion):
        raise ValueError("quaternion must be a Quaternion")
    x = quaternion.x
    y = quaternion.y
    z = quaternion.z
    w = quaternion.w
    sin_pitch = 2.0 * (w * y - z * x)
    if abs(sin_pitch) >= 1.0 - _SINGULAR_EPS:
        pitch = math.copysign(_HALF_PI, sin_pitch)
        yaw_at_gimbal = wrap_angle_rad(2.0 * math.atan2(z, w))
        return 0.0, pitch, yaw_at_gimbal
    roll = math.atan2(2.0 * (w * x + y * z), 1.0 - 2.0 * (x * x + y * y))
    pitch = math.asin(sin_pitch)
    yaw = math.atan2(2.0 * (w * z + x * y), 1.0 - 2.0 * (y * y + z * z))
    return wrap_angle_rad(roll), pitch, wrap_angle_rad(yaw)


def quaternion_angle_rad(first: Quaternion, second: Quaternion) -> float:
    """Return the geodesic rotation angle between two orientations in ``[0, pi]``."""

    if not isinstance(first, Quaternion) or not isinstance(second, Quaternion):
        raise ValueError("quaternions must be Quaternion values")
    dot = abs(first.x * second.x + first.y * second.y + first.z * second.z + first.w * second.w)
    return 2.0 * math.acos(min(1.0, max(0.0, dot)))


@dataclass(frozen=True)
class AttitudeSolverConfig:
    """Robust multi-channel attitude solver limits."""

    max_residual_rad: float = 0.12
    huber_delta: float = 2.0
    min_inliers: int = 3
    min_pitch_rad: float = -_HALF_PI
    max_pitch_rad: float = _HALF_PI
    max_iterations: int = 12

    def __post_init__(self) -> None:
        max_residual = require_finite(self.max_residual_rad, "max_residual_rad")
        huber = require_finite(self.huber_delta, "huber_delta")
        min_pitch = require_finite(self.min_pitch_rad, "min_pitch_rad")
        max_pitch = require_finite(self.max_pitch_rad, "max_pitch_rad")
        if max_residual <= 0.0:
            raise ValueError("max_residual_rad must be positive")
        if huber <= 0.0:
            raise ValueError("huber_delta must be positive")
        if isinstance(self.min_inliers, bool) or not isinstance(self.min_inliers, int):
            raise ValueError("min_inliers must be an integer")
        if self.min_inliers < 2:
            raise ValueError("min_inliers must be at least 2")
        if max_pitch <= min_pitch:
            raise ValueError("max_pitch_rad must exceed min_pitch_rad")
        if min_pitch < -_HALF_PI or max_pitch > _HALF_PI:
            raise ValueError("pitch bounds must lie within [-pi/2, pi/2]")
        if isinstance(self.max_iterations, bool) or not isinstance(self.max_iterations, int):
            raise ValueError("max_iterations must be an integer")
        if self.max_iterations < 1:
            raise ValueError("max_iterations must be at least 1")
        object.__setattr__(self, "max_residual_rad", max_residual)
        object.__setattr__(self, "huber_delta", huber)
        object.__setattr__(self, "min_pitch_rad", min_pitch)
        object.__setattr__(self, "max_pitch_rad", max_pitch)


@dataclass(frozen=True)
class AttitudeSolution:
    """A solved consensus attitude with deterministic quality metrics."""

    quaternion: Quaternion
    roll_rad: float
    pitch_rad: float
    yaw_rad: float
    attitude_std_rad: float
    residual_rms_rad: float
    inlier_count: int
    total_count: int

    def __post_init__(self) -> None:
        if not isinstance(self.quaternion, Quaternion):
            raise ValueError("quaternion must be a Quaternion")
        roll = require_finite(self.roll_rad, "roll_rad")
        pitch = require_finite(self.pitch_rad, "pitch_rad")
        yaw = require_finite(self.yaw_rad, "yaw_rad")
        std = require_finite(self.attitude_std_rad, "attitude_std_rad")
        rms = require_finite(self.residual_rms_rad, "residual_rms_rad")
        if roll < -math.pi or roll > math.pi:
            raise ValueError("roll_rad must be within [-pi, pi]")
        if pitch < -_HALF_PI or pitch > _HALF_PI:
            raise ValueError("pitch_rad must be within [-pi/2, pi/2]")
        if yaw < -math.pi or yaw > math.pi:
            raise ValueError("yaw_rad must be within [-pi, pi]")
        if std < 0.0:
            raise ValueError("attitude_std_rad must be non-negative")
        if rms < 0.0:
            raise ValueError("residual_rms_rad must be non-negative")
        if isinstance(self.inlier_count, bool) or not isinstance(self.inlier_count, int):
            raise ValueError("inlier_count must be an integer")
        if isinstance(self.total_count, bool) or not isinstance(self.total_count, int):
            raise ValueError("total_count must be an integer")
        if self.inlier_count < 0 or self.total_count < 1:
            raise ValueError("invalid inlier or total count")
        if self.inlier_count > self.total_count:
            raise ValueError("inlier_count must not exceed total_count")
        object.__setattr__(self, "roll_rad", roll)
        object.__setattr__(self, "pitch_rad", pitch)
        object.__setattr__(self, "yaw_rad", yaw)
        object.__setattr__(self, "attitude_std_rad", std)
        object.__setattr__(self, "residual_rms_rad", rms)


class AttitudeError(RuntimeError):
    """Fail-closed attitude solver error carrying a stable reason code."""

    def __init__(self, reason: str, detail: str = "") -> None:
        super().__init__(detail or reason)
        self.reason = reason


@dataclass(frozen=True)
class _ObservationRow:
    quaternion: Quaternion
    sigma_rad: float


def _weighted_quaternion(
    rows: Sequence[_ObservationRow],
    huber_weights: Sequence[float],
    reference: Quaternion,
) -> tuple[Quaternion, float]:
    total_weight = 0.0
    sx = 0.0
    sy = 0.0
    sz = 0.0
    sw = 0.0
    for row, huber in zip(rows, huber_weights, strict=True):
        variance = row.sigma_rad * row.sigma_rad
        if variance <= 0.0 or not math.isfinite(variance):
            raise AttitudeError("numeric-error", "invalid observation variance")
        weight = huber / variance
        if not math.isfinite(weight):
            raise AttitudeError("numeric-error", "non-finite observation weight")
        sample = row.quaternion
        dot = (
            reference.x * sample.x
            + reference.y * sample.y
            + reference.z * sample.z
            + reference.w * sample.w
        )
        if dot < 0.0:
            qx, qy, qz, qw = -sample.x, -sample.y, -sample.z, -sample.w
        else:
            qx, qy, qz, qw = sample.x, sample.y, sample.z, sample.w
        total_weight += weight
        sx += weight * qx
        sy += weight * qy
        sz += weight * qz
        sw += weight * qw
        if not (
            math.isfinite(total_weight)
            and math.isfinite(sx)
            and math.isfinite(sy)
            and math.isfinite(sz)
            and math.isfinite(sw)
        ):
            raise AttitudeError("numeric-error", "non-finite attitude accumulator")
    if total_weight <= 0.0 or not math.isfinite(total_weight):
        raise AttitudeError("numeric-error", "non-positive total attitude weight")
    norm = math.sqrt(sx * sx + sy * sy + sz * sz + sw * sw)
    if not math.isfinite(norm) or norm <= 0.0:
        raise AttitudeError("numeric-error", "non-finite attitude mean")
    mean = Quaternion(x=sx / norm, y=sy / norm, z=sz / norm, w=sw / norm)
    return mean, total_weight


def solve_attitude(
    observations: Sequence[object],
    config: AttitudeSolverConfig | None = None,
) -> AttitudeSolution:
    """Solve robust consensus attitude from redundant roll/pitch/yaw observations.

    Each observation must expose ``node_id``, ``roll_rad``, ``pitch_rad``, ``yaw_rad``,
    and ``uncertainty_rad``. The solver exhaustively seeds from observation pairs as
    quaternion means, maximizes geodesic residual inliers, minimizes capped squared
    normalized residual, hard-excludes observations beyond the residual gate, and refines
    the consensus orientation with Huber IRLS. Failures raise :class:`AttitudeError`.
    """

    cfg = config if config is not None else AttitudeSolverConfig()
    samples = tuple(observations)
    if len(samples) < cfg.min_inliers:
        raise AttitudeError(
            "insufficient-observations",
            f"need at least {cfg.min_inliers} attitude observations",
        )
    rows: list[_ObservationRow] = []
    seen_nodes: set[str] = set()
    for sample in samples:
        node_id = getattr(sample, "node_id", None)
        roll_value = getattr(sample, "roll_rad", None)
        pitch_value = getattr(sample, "pitch_rad", None)
        yaw_value = getattr(sample, "yaw_rad", None)
        sigma_value = getattr(sample, "uncertainty_rad", None)
        if not isinstance(node_id, str) or not node_id.strip():
            raise AttitudeError("invalid-observation", "node_id must be a non-empty string")
        if node_id in seen_nodes:
            raise AttitudeError("invalid-observation", "duplicate channel node")
        numeric_values = (roll_value, pitch_value, yaw_value, sigma_value)
        if any(
            not isinstance(value, (int, float)) or isinstance(value, bool)
            for value in numeric_values
        ):
            raise AttitudeError("invalid-observation", "attitude observation must be numeric")
        try:
            roll = require_finite(cast(int | float, roll_value), "roll_rad")
            pitch = require_finite(cast(int | float, pitch_value), "pitch_rad")
            yaw = require_finite(cast(int | float, yaw_value), "yaw_rad")
            sigma = require_finite(cast(int | float, sigma_value), "uncertainty_rad")
        except (OverflowError, ValueError) as exc:
            raise AttitudeError("invalid-observation", "non-finite observation value") from exc
        if sigma <= 0.0:
            raise AttitudeError("invalid-observation", "uncertainty_rad must be positive")
        if roll < -math.pi or roll > math.pi:
            raise AttitudeError("attitude-out-of-range", "observation roll outside canonical range")
        if pitch < cfg.min_pitch_rad or pitch > cfg.max_pitch_rad:
            raise AttitudeError(
                "attitude-out-of-range", "observation pitch outside configured range"
            )
        quaternion = quaternion_from_euler(roll, pitch, yaw)
        rows.append(_ObservationRow(quaternion=quaternion, sigma_rad=sigma))
        seen_nodes.add(node_id)

    best_score: tuple[int, float] | None = None
    seed_quaternion: Quaternion | None = None
    last_error: AttitudeError | None = None
    for first, second in itertools.combinations(range(len(rows)), 2):
        seed_weights = [0.0] * len(rows)
        seed_weights[first] = 1.0
        seed_weights[second] = 1.0
        try:
            candidate, _ = _weighted_quaternion(rows, seed_weights, rows[first].quaternion)
        except AttitudeError as exc:
            last_error = exc
            continue
        residuals = [quaternion_angle_rad(row.quaternion, candidate) for row in rows]
        inlier_count = sum(1 for residual in residuals if residual <= cfg.max_residual_rad)
        capped_cost = 0.0
        for row, residual in zip(rows, residuals, strict=True):
            normalized = residual / row.sigma_rad
            capped = min(normalized, cfg.huber_delta)
            capped_cost += capped * capped
        score = (-inlier_count, capped_cost)
        if best_score is None or score < best_score:
            best_score = score
            seed_quaternion = candidate
    if seed_quaternion is None:
        assert last_error is not None
        raise last_error

    huber_weights = [
        1.0
        if quaternion_angle_rad(row.quaternion, seed_quaternion) <= cfg.max_residual_rad
        else 0.0
        for row in rows
    ]
    if not any(huber_weights):
        raise AttitudeError("insufficient-inliers", "too few residual inliers")
    quaternion = seed_quaternion
    total_weight = 0.0
    for _ in range(cfg.max_iterations):
        quaternion, total_weight = _weighted_quaternion(rows, huber_weights, quaternion)
        updated: list[float] = []
        max_change = 0.0
        for row, reading in zip(rows, huber_weights, strict=True):
            if reading == 0.0:
                updated.append(0.0)
                continue
            residual = quaternion_angle_rad(row.quaternion, quaternion)
            normalized = residual / row.sigma_rad
            if normalized <= cfg.huber_delta:
                new_weight = 1.0
            else:
                new_weight = cfg.huber_delta / normalized
            if not math.isfinite(new_weight):  # pragma: no cover - positive delta/residual ratio
                raise AttitudeError("numeric-error", "non-finite robust weight")
            updated.append(new_weight)
            max_change = max(max_change, abs(new_weight - reading))
        huber_weights = updated
        if max_change < 1.0e-9:
            break
    quaternion, total_weight = _weighted_quaternion(rows, huber_weights, quaternion)
    residuals = [quaternion_angle_rad(row.quaternion, quaternion) for row in rows]
    inlier_residuals = [residual for residual in residuals if residual <= cfg.max_residual_rad]
    if len(inlier_residuals) < cfg.min_inliers:
        raise AttitudeError("insufficient-inliers", "too few residual inliers")
    roll_out, pitch_out, yaw_out = euler_from_quaternion(quaternion)
    if pitch_out < cfg.min_pitch_rad or pitch_out > cfg.max_pitch_rad:
        raise AttitudeError("attitude-out-of-range", "consensus pitch outside configured range")
    variance_component = 1.0 / total_weight
    if not math.isfinite(variance_component) or variance_component < 0.0:
        # Reached only for pathological finite weights near float limits.
        raise AttitudeError("numeric-error", "invalid attitude covariance")  # pragma: no cover
    std_rad = math.sqrt(variance_component)
    rms_rad = math.sqrt(
        sum(residual * residual for residual in inlier_residuals) / len(inlier_residuals)
    )
    return AttitudeSolution(
        quaternion=quaternion,
        roll_rad=roll_out,
        pitch_rad=pitch_out,
        yaw_rad=yaw_out,
        attitude_std_rad=std_rad,
        residual_rms_rad=rms_rad,
        inlier_count=len(inlier_residuals),
        total_count=len(rows),
    )
