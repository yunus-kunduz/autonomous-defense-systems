"""Unit tests for angular helpers and the robust multi-channel attitude solver."""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import replace
from types import SimpleNamespace
from typing import Any

import pytest
from attitude_integrity.core.attitude import (
    AttitudeError,
    AttitudeSolution,
    AttitudeSolverConfig,
    Quaternion,
    _ObservationRow,
    _weighted_quaternion,
    angle_difference_rad,
    euler_from_quaternion,
    quaternion_angle_rad,
    quaternion_from_euler,
    solve_attitude,
    wrap_angle_rad,
)
from attitude_integrity.core.measurement import AttitudeObservation


def attitude_obs(
    node_id: str,
    timestamp_s: float,
    roll_rad: float = 0.0,
    pitch_rad: float = 0.0,
    yaw_rad: float = 0.0,
    uncertainty_rad: float = 0.02,
    quality: float = 0.99,
) -> AttitudeObservation:
    return AttitudeObservation(
        node_id=node_id,
        timestamp_s=timestamp_s,
        roll_rad=roll_rad,
        pitch_rad=pitch_rad,
        yaw_rad=yaw_rad,
        uncertainty_rad=uncertainty_rad,
        quality=quality,
    )


def test_wrap_angle_and_angle_difference() -> None:
    assert wrap_angle_rad(0.0) == pytest.approx(0.0)
    assert wrap_angle_rad(math.pi) == pytest.approx(-math.pi)
    assert wrap_angle_rad(-math.pi) == pytest.approx(-math.pi)
    assert wrap_angle_rad(3.0 * math.pi / 2.0) == pytest.approx(-math.pi / 2.0)
    assert wrap_angle_rad(1.0e308) == wrap_angle_rad(1.0e308)
    assert math.isfinite(wrap_angle_rad(1.0e308))
    assert angle_difference_rad(0.1, 2.0 * math.pi - 0.1) == pytest.approx(0.2)
    assert angle_difference_rad(-0.1, 0.1) == pytest.approx(-0.2)


@pytest.mark.parametrize(
    ("args", "message"),
    [
        ((math.nan,), "angle_rad"),
        ((math.inf,), "angle_rad"),
        ((True,), "angle_rad"),
        ((math.nan, 0.0), "first_rad"),
        ((0.0, math.inf), "second_rad"),
        ((1e308, -1e308), "angle difference"),
    ],
)
def test_wrap_and_angle_difference_reject_invalid_values(
    args: tuple[float, ...], message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        if len(args) == 1:
            wrap_angle_rad(*args)
        else:
            angle_difference_rad(*args)


def test_quaternion_normalizes_and_validates() -> None:
    identity = Quaternion()
    assert (identity.x, identity.y, identity.z, identity.w) == (0.0, 0.0, 0.0, 1.0)
    normalized = Quaternion(1, 1, 1, 1)
    assert math.sqrt(
        normalized.x**2 + normalized.y**2 + normalized.z**2 + normalized.w**2
    ) == pytest.approx(1.0)
    assert normalized.x == pytest.approx(0.5)
    for kwargs, message in (
        ({"x": math.nan}, "x"),
        ({"y": math.inf}, "y"),
        ({"z": True}, "z"),
        ({"w": "1"}, "w"),
        ({"x": 0.0, "y": 0.0, "z": 0.0, "w": 0.0}, "norm"),
        ({"x": 1.0e308, "w": 1.0e308}, "norm"),
    ):
        with pytest.raises(ValueError, match=message):
            Quaternion(**kwargs)


def test_euler_quaternion_conversions_cover_axes_and_round_trips() -> None:
    identity = quaternion_from_euler(0.0, 0.0, 0.0)
    assert quaternion_angle_rad(identity, Quaternion()) == pytest.approx(0.0)

    roll_q = quaternion_from_euler(math.pi / 2.0, 0.0, 0.0)
    pitch_q = quaternion_from_euler(0.0, math.pi / 2.0, 0.0)
    yaw_q = quaternion_from_euler(0.0, 0.0, math.pi / 2.0)
    assert roll_q.x == pytest.approx(math.sqrt(0.5))
    assert pitch_q.y == pytest.approx(math.sqrt(0.5))
    assert yaw_q.z == pytest.approx(math.sqrt(0.5))

    roll, pitch, yaw = euler_from_quaternion(quaternion_from_euler(0.3, -0.4, 0.2))
    assert roll == pytest.approx(0.3)
    assert pitch == pytest.approx(-0.4)
    assert yaw == pytest.approx(0.2)
    rolled = euler_from_quaternion(quaternion_from_euler(2.8, 0.1, 4.0))
    assert rolled == pytest.approx((2.8, 0.1, 4.0 - 2.0 * math.pi))
    wrapped_yaw = quaternion_from_euler(0.0, 0.0, 3.0 * math.pi)
    assert euler_from_quaternion(wrapped_yaw)[2] == pytest.approx(-math.pi)
    gimbal = euler_from_quaternion(quaternion_from_euler(0.2, math.pi / 2.0, 0.2))
    assert gimbal[1] == pytest.approx(math.pi / 2.0)
    positive_gimbal = euler_from_quaternion(quaternion_from_euler(0.0, math.pi / 2.0, 0.7))
    assert positive_gimbal == pytest.approx((0.0, math.pi / 2.0, 0.7))
    negative_gimbal = euler_from_quaternion(quaternion_from_euler(0.0, -math.pi / 2.0, -0.7))
    assert negative_gimbal == pytest.approx((0.0, -math.pi / 2.0, -0.7))

    for args, message in (
        ((math.nan, 0.0, 0.0), "roll_rad"),
        ((0.0, math.inf, 0.0), "pitch_rad"),
        ((0.0, 0.0, math.nan), "yaw_rad"),
        ((0.0, 1.6, 0.0), "pitch_rad"),
        ((0.0, -1.6, 0.0), "pitch_rad"),
    ):
        with pytest.raises(ValueError, match=message):
            quaternion_from_euler(*args)
    with pytest.raises(ValueError, match="Quaternion"):
        euler_from_quaternion((0, 0, 0, 1))  # type: ignore[arg-type]


def test_quaternion_angle_is_geodesic_and_ignores_sign() -> None:
    identity = quaternion_from_euler(0.0, 0.0, 0.0)
    same_negative = Quaternion(0.0, 0.0, 0.0, -1.0)
    assert quaternion_angle_rad(identity, same_negative) == pytest.approx(0.0)
    quarter_turn = quaternion_from_euler(0.0, 0.0, math.pi / 2.0)
    assert quaternion_angle_rad(identity, quarter_turn) == pytest.approx(math.pi / 2.0)
    half_turn = quaternion_from_euler(0.0, 0.0, math.pi)
    assert quaternion_angle_rad(identity, half_turn) == pytest.approx(math.pi)
    for first, second in (
        ((0, 0, 0, 1), identity),
        (identity, (0, 0, 0, 1)),
    ):
        with pytest.raises(ValueError, match="Quaternion"):
            quaternion_angle_rad(first, second)  # type: ignore[arg-type]


def test_attitude_solver_config_validates_and_normalizes() -> None:
    config = AttitudeSolverConfig(
        max_residual_rad=0.3,
        huber_delta=1,
        min_inliers=2,
        min_pitch_rad=-0.5,
        max_pitch_rad=0.5,
        max_iterations=3,
    )
    assert config.max_residual_rad == 0.3
    assert config.huber_delta == 1.0
    assert config.min_pitch_rad == -0.5
    assert config.max_pitch_rad == 0.5
    assert config.max_iterations == 3


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"max_residual_rad": 0.0}, "max_residual_rad must be positive"),
        ({"max_residual_rad": math.inf}, "max_residual_rad"),
        ({"huber_delta": 0.0}, "huber_delta must be positive"),
        ({"huber_delta": -1.0}, "huber_delta must be positive"),
        ({"min_inliers": True}, "min_inliers must be an integer"),
        ({"min_inliers": 2.0}, "min_inliers must be an integer"),
        ({"min_inliers": 1}, "min_inliers must be at least 2"),
        ({"min_pitch_rad": math.nan}, "min_pitch_rad"),
        ({"max_pitch_rad": math.inf}, "max_pitch_rad"),
        ({"min_pitch_rad": 0.5, "max_pitch_rad": 0.5}, "must exceed"),
        ({"min_pitch_rad": -2.0, "max_pitch_rad": 0.5}, "pitch bounds"),
        ({"min_pitch_rad": -0.5, "max_pitch_rad": 2.0}, "pitch bounds"),
        ({"max_iterations": True}, "max_iterations must be an integer"),
        ({"max_iterations": 0}, "max_iterations must be at least 1"),
    ],
)
def test_attitude_solver_config_rejects_invalid_values(
    kwargs: dict[str, object], message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        AttitudeSolverConfig(**kwargs)  # type: ignore[arg-type]


def test_attitude_solution_validates_and_accepts_valid() -> None:
    quaternion = quaternion_from_euler(0.1, 0.2, 0.3)
    solution = AttitudeSolution(
        quaternion=quaternion,
        roll_rad=0.1,
        pitch_rad=0.2,
        yaw_rad=0.3,
        attitude_std_rad=0.0,
        residual_rms_rad=0.0,
        inlier_count=3,
        total_count=3,
    )
    assert solution.roll_rad == 0.1
    assert solution.quaternion is quaternion

    invalid: list[tuple[dict[str, Any], str]] = [
        ({"quaternion": (0, 0, 0, 1)}, "quaternion"),
        ({"roll_rad": math.nan}, "roll_rad"),
        ({"roll_rad": 3.2}, "roll_rad must be within"),
        ({"pitch_rad": math.inf}, "pitch_rad"),
        ({"pitch_rad": 1.6}, "pitch_rad must be within"),
        ({"yaw_rad": math.nan}, "yaw_rad"),
        ({"yaw_rad": -3.2}, "yaw_rad must be within"),
        ({"attitude_std_rad": math.inf}, "attitude_std_rad"),
        ({"attitude_std_rad": -0.1}, "attitude_std_rad must be non-negative"),
        ({"residual_rms_rad": math.nan}, "residual_rms_rad"),
        ({"residual_rms_rad": -0.1}, "residual_rms_rad must be non-negative"),
        ({"inlier_count": True}, "inlier_count must be an integer"),
        ({"inlier_count": 3.0}, "inlier_count must be an integer"),
        ({"total_count": True}, "total_count must be an integer"),
        ({"total_count": 3.0}, "total_count must be an integer"),
        ({"inlier_count": -1}, "invalid inlier or total count"),
        ({"total_count": 0}, "invalid inlier or total count"),
        ({"inlier_count": 4}, "inlier_count must not exceed total_count"),
    ]
    for changes, message in invalid:
        with pytest.raises(ValueError, match=message):
            replace(solution, **changes)


@pytest.mark.parametrize(
    "truth",
    [
        (0.0, 0.0, 0.0),
        (0.3, -0.4, 0.2),
        (-2.0, 1.0, 3.0),
        (3.0, -0.2, -3.0),
    ],
)
def test_solve_attitude_exact_observations(
    truth: tuple[float, float, float],
) -> None:
    observations = [
        attitude_obs(channel, 1.0, *truth, uncertainty_rad=0.02)
        for channel in ("IMU0", "IMU1", "IMU2", "IMU3")
    ]
    solution = solve_attitude(observations)
    assert solution.roll_rad == pytest.approx(truth[0])
    assert solution.pitch_rad == pytest.approx(truth[1])
    assert solution.yaw_rad == pytest.approx(wrap_angle_rad(truth[2]))
    assert solution.inlier_count == 4
    assert solution.total_count == 4
    assert solution.residual_rms_rad == pytest.approx(0.0, abs=1e-12)
    assert solution.attitude_std_rad == pytest.approx(0.01)


def test_solve_attitude_matches_quaternion_from_euler_consensus() -> None:
    observations = [
        attitude_obs("IMU0", 1.0, 0.2, -0.1, 0.4),
        attitude_obs("IMU1", 1.0, 0.25, -0.1, 0.42),
        attitude_obs("IMU2", 1.0, 0.2, -0.05, 0.4),
    ]
    solution = solve_attitude(observations)
    euler = euler_from_quaternion(solution.quaternion)
    assert (solution.roll_rad, solution.pitch_rad, solution.yaw_rad) == pytest.approx(euler)
    assert (
        quaternion_angle_rad(solution.quaternion, quaternion_from_euler(0.22, -0.08, 0.41)) < 0.05
    )


def test_solve_attitude_robustly_rejects_single_large_channel_outlier() -> None:
    observations = [
        attitude_obs("IMU0", 1.0, 0.10, -0.05, 0.20, uncertainty_rad=0.02),
        attitude_obs("IMU1", 1.0, 0.12, -0.04, 0.22, uncertainty_rad=0.02),
        attitude_obs("IMU2", 1.0, 0.11, -0.05, 0.75, uncertainty_rad=0.02),
        attitude_obs("IMU3", 1.0, 0.09, -0.06, 0.21, uncertainty_rad=0.02),
    ]
    solution = solve_attitude(observations)
    assert solution.yaw_rad == pytest.approx(0.21, abs=0.03)
    assert solution.inlier_count == 3
    assert solution.total_count == 4
    assert solution.residual_rms_rad < 0.03


def test_solve_attitude_huber_reweights_bounded_inlier_residuals() -> None:
    observations = [
        attitude_obs("IMU0", 1.0, 0.0, 0.0, 0.0, uncertainty_rad=0.02),
        attitude_obs("IMU1", 1.0, 0.0, 0.0, 0.05, uncertainty_rad=0.02),
        attitude_obs("IMU2", 1.0, 0.0, 0.0, 0.11, uncertainty_rad=0.02),
    ]
    solution = solve_attitude(
        observations,
        AttitudeSolverConfig(
            max_residual_rad=0.3,
            huber_delta=0.5,
            min_inliers=3,
        ),
    )
    assert solution.inlier_count == 3
    assert 0.0 < solution.yaw_rad < 0.11
    assert math.isfinite(solution.attitude_std_rad)


def test_solve_attitude_supports_custom_two_channel_configuration() -> None:
    observations = [
        attitude_obs("IMU0", 1.0, 0.0, 0.0, 0.0),
        attitude_obs("IMU1", 1.0, 0.0, 0.0, 0.04),
    ]
    with pytest.raises(AttitudeError) as default_error:
        solve_attitude(observations)
    assert default_error.value.reason == "insufficient-observations"
    solution = solve_attitude(
        observations,
        AttitudeSolverConfig(min_inliers=2, max_residual_rad=0.1),
    )
    assert solution.yaw_rad == pytest.approx(0.02)
    assert solution.inlier_count == 2
    assert solution.total_count == 2


def test_solve_attitude_insufficient_observations() -> None:
    with pytest.raises(AttitudeError) as exc_info:
        solve_attitude([])
    assert exc_info.value.reason == "insufficient-observations"
    assert "at least 3" in str(exc_info.value)


@pytest.mark.parametrize(
    ("mutate", "reason"),
    [
        (lambda obs: SimpleNamespace(**{**vars(obs), "node_id": " "}), "invalid-observation"),
        (lambda obs: SimpleNamespace(**{**vars(obs), "node_id": 5}), "invalid-observation"),
        (lambda obs: SimpleNamespace(**{**vars(obs), "roll_rad": True}), "invalid-observation"),
        (lambda obs: SimpleNamespace(**{**vars(obs), "roll_rad": "0.1"}), "invalid-observation"),
        (
            lambda obs: SimpleNamespace(**{**vars(obs), "pitch_rad": math.nan}),
            "invalid-observation",
        ),
        (lambda obs: SimpleNamespace(**{**vars(obs), "yaw_rad": math.inf}), "invalid-observation"),
        (
            lambda obs: SimpleNamespace(**{**vars(obs), "uncertainty_rad": True}),
            "invalid-observation",
        ),
        (
            lambda obs: SimpleNamespace(**{**vars(obs), "uncertainty_rad": "0.5"}),
            "invalid-observation",
        ),
        (
            lambda obs: SimpleNamespace(**{**vars(obs), "uncertainty_rad": math.inf}),
            "invalid-observation",
        ),
        (
            lambda obs: SimpleNamespace(**{**vars(obs), "uncertainty_rad": 0.0}),
            "invalid-observation",
        ),
        (lambda obs: SimpleNamespace(**{**vars(obs), "roll_rad": -3.2}), "attitude-out-of-range"),
        (lambda obs: SimpleNamespace(**{**vars(obs), "pitch_rad": 1.6}), "attitude-out-of-range"),
        (lambda obs: SimpleNamespace(**{**vars(obs), "pitch_rad": -1.6}), "attitude-out-of-range"),
        (lambda obs: object(), "invalid-observation"),
    ],
)
def test_solve_attitude_rejects_invalid_observations(
    mutate: Callable[[AttitudeObservation], object], reason: str
) -> None:
    observation = attitude_obs("IMU0", 1.0)
    changed = mutate(observation)
    with pytest.raises(AttitudeError) as exc_info:
        solve_attitude([changed, attitude_obs("IMU1", 1.0), attitude_obs("IMU2", 1.0)])
    assert exc_info.value.reason == reason


def test_solve_attitude_rejects_duplicate_channels() -> None:
    observations = [attitude_obs("IMU0", 1.0) for _ in range(3)]
    with pytest.raises(AttitudeError) as exc_info:
        solve_attitude(observations)
    assert exc_info.value.reason == "invalid-observation"
    assert "duplicate" in str(exc_info.value)


def test_solve_attitude_rejects_roll_out_of_range() -> None:
    sample = SimpleNamespace(**{**vars(attitude_obs("IMU0", 1.0)), "roll_rad": 3.2})
    with pytest.raises(AttitudeError) as exc_info:
        solve_attitude([sample, attitude_obs("IMU1", 1.0), attitude_obs("IMU2", 1.0)])
    assert exc_info.value.reason == "attitude-out-of-range"
    assert "roll" in str(exc_info.value)


def test_solve_attitude_insufficient_inliers_and_empty_inlier_set() -> None:
    observations = [
        attitude_obs("IMU0", 1.0, yaw_rad=0.0, uncertainty_rad=0.05),
        attitude_obs("IMU1", 1.0, yaw_rad=0.02, uncertainty_rad=0.05),
        attitude_obs("IMU2", 1.0, yaw_rad=0.6, uncertainty_rad=0.05),
    ]
    with pytest.raises(AttitudeError) as exc_info:
        solve_attitude(observations)
    assert exc_info.value.reason == "insufficient-inliers"

    spread = [
        attitude_obs("IMU0", 1.0, yaw_rad=0.0, uncertainty_rad=0.05),
        attitude_obs("IMU1", 1.0, yaw_rad=0.3, uncertainty_rad=0.05),
        attitude_obs("IMU2", 1.0, yaw_rad=1.0, uncertainty_rad=0.05),
    ]
    with pytest.raises(AttitudeError) as spread_error:
        solve_attitude(spread, AttitudeSolverConfig(max_residual_rad=0.1, min_inliers=3))
    assert spread_error.value.reason == "insufficient-inliers"
    assert "too few residual inliers" in str(spread_error.value)


def test_solve_attitude_rejects_consensus_pitch_outside_configured_range() -> None:
    observations = [
        attitude_obs("I0", 0.0, 2.3248423705131023, -0.13758552155289755, -1.88596454493748, 0.2),
        attitude_obs(
            "I1", 0.0, 0.02965957159205379, -0.14793780901671946, -0.8998151906118017, 0.2
        ),
        attitude_obs("I2", 0.0, -0.9671209576756357, -0.1414211096488091, 0.7759071154089314, 0.2),
    ]
    with pytest.raises(AttitudeError) as exc_info:
        solve_attitude(
            observations,
            AttitudeSolverConfig(
                min_inliers=3,
                max_residual_rad=2.5,
                min_pitch_rad=-0.20694609687317955,
                max_pitch_rad=-0.08526073480690614,
            ),
        )
    assert exc_info.value.reason == "attitude-out-of-range"
    assert "consensus" in str(exc_info.value)


def test_solve_attitude_numeric_errors_from_seed_pairs() -> None:
    tiny = [
        attitude_obs("IMU0", 1.0, uncertainty_rad=1e-160),
        attitude_obs("IMU1", 1.0, yaw_rad=0.01, uncertainty_rad=1e-160),
        attitude_obs("IMU2", 1.0, yaw_rad=0.02, uncertainty_rad=1e-160),
    ]
    with pytest.raises(AttitudeError) as exc_info:
        solve_attitude(tiny)
    assert exc_info.value.reason == "numeric-error"

    underflow = [
        attitude_obs("IMU0", 1.0, uncertainty_rad=1e-200),
        attitude_obs("IMU1", 1.0, uncertainty_rad=1e-200),
        attitude_obs("IMU2", 1.0, uncertainty_rad=1e-200),
    ]
    with pytest.raises(AttitudeError) as underflow_error:
        solve_attitude(underflow)
    assert underflow_error.value.reason == "numeric-error"


def test_solve_attitude_wraps_yaw_angles() -> None:
    observations = [
        attitude_obs("IMU0", 1.0, yaw_rad=0.2),
        attitude_obs("IMU1", 1.0, yaw_rad=0.2 + 2.0 * math.pi),
        attitude_obs("IMU2", 1.0, yaw_rad=0.2 - 2.0 * math.pi),
    ]
    solution = solve_attitude(observations)
    assert solution.yaw_rad == pytest.approx(0.2)


def test_weighted_quaternion_detects_numeric_errors_and_sign_folding() -> None:
    identity = Quaternion()
    row = _ObservationRow(quaternion=identity, sigma_rad=1.0)
    with pytest.raises(AttitudeError, match="invalid observation variance"):
        _weighted_quaternion([_ObservationRow(identity, 0.0)], [1.0], identity)
    with pytest.raises(AttitudeError, match="non-finite observation weight"):
        _weighted_quaternion([_ObservationRow(identity, 1e-160)], [1.0], identity)
    with pytest.raises(AttitudeError, match="non-finite attitude accumulator"):
        huge = _ObservationRow(quaternion=identity, sigma_rad=1e-154)
        _weighted_quaternion([huge, huge], [1.0, 1.0], identity)
    with pytest.raises(AttitudeError, match="non-positive total attitude weight"):
        _weighted_quaternion([row], [0.0], identity)
    positive_x = Quaternion(1.0, 0.0, 0.0, 0.0)
    negative_x = Quaternion(-1.0, 0.0, 0.0, 0.0)
    zero_mean_rows = [
        _ObservationRow(positive_x, 1.0),
        _ObservationRow(negative_x, 1.0),
    ]
    with pytest.raises(AttitudeError, match="non-finite attitude mean"):
        _weighted_quaternion(zero_mean_rows, [1.0, 1.0], identity)
    q = quaternion_from_euler(0.0, 0.0, 0.4)
    negated = Quaternion(-q.x, -q.y, -q.z, -q.w)
    mean, weight = _weighted_quaternion(
        [_ObservationRow(negated, 1.0), _ObservationRow(q, 1.0)],
        [1.0, 1.0],
        identity,
    )
    assert quaternion_angle_rad(mean, q) == pytest.approx(0.0, abs=1e-6)
    assert weight == pytest.approx(2.0)
