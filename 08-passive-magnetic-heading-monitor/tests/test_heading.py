from __future__ import annotations

import math
from types import SimpleNamespace

import pytest
from magnetic_heading.core.heading import (
    HeadingError,
    HeadingSolution,
    HeadingSolverConfig,
    _ObservationRow,
    _weighted_field,
    angular_difference_deg,
    heading_deg_from_vector,
    horizontal_field_vector,
    magnetic_heading_deg,
    solve_heading,
)
from magnetic_heading.core.measurement import MagneticObservation


def _obs(
    node_id: str,
    bx_ut: float,
    by_ut: float,
    *,
    uncertainty_ut: float = 0.2,
) -> MagneticObservation:
    return MagneticObservation(
        node_id=node_id,
        timestamp_s=0.0,
        bx_ut=bx_ut,
        by_ut=by_ut,
        uncertainty_ut=uncertainty_ut,
    )


def _channel_obs(
    heading_deg: float,
    *,
    channels: tuple[str, ...] = ("MAG0", "MAG1", "MAG2", "MAG3"),
    declination_deg: float = 0.0,
    field_strength_ut: float = 20.0,
    biases: dict[str, tuple[float, float]] | None = None,
    uncertainty_ut: float = 0.2,
) -> list[MagneticObservation]:
    bx, by = horizontal_field_vector(heading_deg, declination_deg, field_strength_ut)
    offset = biases or {}
    result: list[MagneticObservation] = []
    for channel in channels:
        dbx, dby = offset.get(channel, (0.0, 0.0))
        result.append(_obs(channel, bx + dbx, by + dby, uncertainty_ut=uncertainty_ut))
    return result


@pytest.mark.parametrize(
    ("heading", "declination", "expected"),
    [
        (0.0, 0.0, (20.0, 0.0)),
        (90.0, 0.0, (0.0, -20.0)),
        (180.0, 0.0, (-20.0, 0.0)),
        (270.0, 0.0, (0.0, 20.0)),
        (60.0, 10.0, (20.0 * math.cos(math.radians(50.0)), -20.0 * math.sin(math.radians(50.0)))),
    ],
)
def test_horizontal_field_vector_matches_convention(
    heading: float, declination: float, expected: tuple[float, float]
) -> None:
    vector = horizontal_field_vector(heading, declination, 20.0)
    assert vector[0] == pytest.approx(expected[0], abs=1.0e-12)
    assert vector[1] == pytest.approx(expected[1], abs=1.0e-12)
    assert math.hypot(*vector) == pytest.approx(20.0)


def test_horizontal_field_vector_validates_inputs() -> None:
    with pytest.raises(ValueError, match="heading_deg"):
        horizontal_field_vector(math.nan, 0.0, 20.0)
    with pytest.raises(ValueError, match="declination_deg"):
        horizontal_field_vector(0.0, math.inf, 20.0)
    with pytest.raises(ValueError, match="field_strength_ut"):
        horizontal_field_vector(0.0, 0.0, 0.0)
    with pytest.raises(ValueError, match="field_strength_ut"):
        horizontal_field_vector(0.0, 0.0, -1.0)


@pytest.mark.parametrize(
    ("bx", "by", "magnetic", "true", "declination"),
    [
        (20.0, 0.0, 0.0, 5.0, 5.0),
        (0.0, -20.0, 90.0, 80.0, -10.0),
        (-20.0, 0.0, 180.0, 185.0, 5.0),
        (0.0, 20.0, 270.0, 265.0, -5.0),
    ],
)
def test_heading_from_vector_sign_declination_and_wrap(
    bx: float, by: float, magnetic: float, true: float, declination: float
) -> None:
    assert magnetic_heading_deg(bx, by) == pytest.approx(magnetic)
    assert heading_deg_from_vector(bx, by, declination) == pytest.approx(true)


def test_heading_from_vector_rejects_zero_and_non_finite() -> None:
    with pytest.raises(ValueError, match="non-zero"):
        magnetic_heading_deg(0.0, 0.0)
    with pytest.raises(ValueError, match="bx_ut"):
        magnetic_heading_deg(math.nan, 1.0)
    with pytest.raises(ValueError, match="declination_deg"):
        heading_deg_from_vector(1.0, 0.0, math.inf)


@pytest.mark.parametrize(
    ("first", "second", "expected"),
    [
        (0.0, 0.0, 0.0),
        (10.0, 350.0, 20.0),
        (350.0, 10.0, 20.0),
        (0.0, 180.0, 180.0),
        (359.0, 1.0, 2.0),
        (720.5, 0.5, 0.0),
    ],
)
def test_angular_difference_wraps(first: float, second: float, expected: float) -> None:
    assert angular_difference_deg(first, second) == pytest.approx(expected)


def test_angular_difference_rejects_invalid_values() -> None:
    with pytest.raises(ValueError, match="first_deg"):
        angular_difference_deg(math.inf, 0.0)
    with pytest.raises(ValueError, match="second_deg"):
        angular_difference_deg(0.0, math.nan)


def test_heading_solver_config_validates_and_normalizes() -> None:
    config = HeadingSolverConfig(
        declination_deg=4.5,
        max_vector_residual_ut=2,
        huber_delta=1.5,
        min_inliers=2,
        min_field_ut=4,
        max_field_ut=60,
        max_iterations=3,
    )
    assert config.declination_deg == 4.5
    assert config.max_vector_residual_ut == 2.0
    assert config.huber_delta == 1.5
    assert config.min_inliers == 2
    assert config.min_field_ut == 4.0
    assert config.max_field_ut == 60.0
    assert config.max_iterations == 3


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"declination_deg": math.inf}, "declination_deg"),
        ({"max_vector_residual_ut": 0.0}, "max_vector_residual_ut"),
        ({"max_vector_residual_ut": math.nan}, "max_vector_residual_ut"),
        ({"huber_delta": 0.0}, "huber_delta"),
        ({"huber_delta": math.inf}, "huber_delta"),
        ({"min_inliers": 1}, "min_inliers"),
        ({"min_inliers": True}, "min_inliers"),
        ({"min_inliers": 2.0}, "min_inliers"),
        ({"min_field_ut": 0.0}, "min_field_ut"),
        ({"min_field_ut": math.nan}, "min_field_ut"),
        ({"max_field_ut": 5.0, "min_field_ut": 5.0}, "max_field_ut"),
        ({"max_field_ut": 4.0}, "max_field_ut"),
        ({"max_iterations": 0}, "max_iterations"),
        ({"max_iterations": False}, "max_iterations"),
        ({"max_iterations": 2.0}, "max_iterations"),
    ],
)
def test_heading_solver_config_rejects_invalid_values(
    kwargs: dict[str, object], message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        HeadingSolverConfig(**kwargs)  # type: ignore[arg-type]


def test_heading_solution_validates_and_accepts_valid() -> None:
    solution = HeadingSolution(
        heading_deg=45,
        heading_std_deg=0.2,
        residual_rms_ut=0.0,
        field_strength_ut=20.0,
        inlier_count=3,
        total_count=4,
        bx_ut=20.0 * math.cos(math.radians(45.0)),
        by_ut=-20.0 * math.sin(math.radians(45.0)),
    )
    assert solution.heading_deg == 45.0
    for kwargs, message in (
        ({"heading_deg": 360.0}, "heading_deg"),
        ({"heading_deg": -1.0}, "heading_deg"),
        ({"heading_deg": math.nan}, "heading_deg"),
        ({"heading_std_deg": -0.1}, "heading_std_deg"),
        ({"residual_rms_ut": -0.1}, "residual_rms_ut"),
        ({"field_strength_ut": 0.0}, "field_strength_ut"),
        ({"field_strength_ut": 21.0}, "vector norm"),
        ({"inlier_count": True}, "inlier_count"),
        ({"total_count": True}, "total_count"),
        ({"inlier_count": 5}, "inlier_count"),
        ({"inlier_count": -1}, "inlier"),
        ({"total_count": 0}, "invalid"),
    ):
        values: dict[str, object] = {
            "heading_deg": 45.0,
            "heading_std_deg": 0.2,
            "residual_rms_ut": 0.0,
            "field_strength_ut": 20.0,
            "inlier_count": 3,
            "total_count": 4,
            "bx_ut": 20.0 * math.cos(math.radians(45.0)),
            "by_ut": -20.0 * math.sin(math.radians(45.0)),
            **kwargs,
        }
        with pytest.raises(ValueError, match=message):
            HeadingSolution(**values)  # type: ignore[arg-type]


@pytest.mark.parametrize("heading_deg", [0.0, 35.25, 90.0, 180.0, 270.0, 359.5])
@pytest.mark.parametrize("declination_deg", [0.0, 4.0, -12.5])
def test_solve_heading_exact_field_observations(heading_deg: float, declination_deg: float) -> None:
    observations = _channel_obs(
        heading_deg,
        declination_deg=declination_deg,
        field_strength_ut=20.0,
    )
    solution = solve_heading(
        observations,
        HeadingSolverConfig(declination_deg=declination_deg),
    )
    assert solution.heading_deg == pytest.approx(heading_deg, abs=1.0e-6)
    assert solution.heading_std_deg == pytest.approx(
        (0.2 / 2.0) / 20.0 * (180.0 / math.pi), rel=1.0e-6
    )
    assert solution.residual_rms_ut == pytest.approx(0.0, abs=1.0e-12)
    assert solution.field_strength_ut == pytest.approx(20.0)
    assert solution.inlier_count == 4
    assert solution.total_count == 4


def test_solve_heading_robustly_rejects_single_large_channel_outlier() -> None:
    observations = _channel_obs(35.0, declination_deg=4.0, biases={"MAG2": (7.0, -5.0)})
    solution = solve_heading(observations, HeadingSolverConfig(declination_deg=4.0))
    assert solution.heading_deg == pytest.approx(35.0, abs=1.0e-6)
    assert solution.inlier_count == 3
    assert solution.total_count == 4
    assert solution.residual_rms_ut == pytest.approx(0.0, abs=1.0e-12)


def test_solve_heading_huber_reweights_bounded_inlier_residuals() -> None:
    observations = _channel_obs(35.0, biases={"MAG2": (0.8, 0.1)})
    solution = solve_heading(observations, HeadingSolverConfig(max_vector_residual_ut=1.5))
    assert solution.inlier_count == 4
    assert solution.total_count == 4
    assert solution.residual_rms_ut > 0.0
    assert solution.heading_deg == pytest.approx(35.0, abs=0.3)


def test_solve_heading_supports_custom_configuration_two_channels() -> None:
    config = HeadingSolverConfig(
        max_vector_residual_ut=0.5,
        huber_delta=1.0,
        min_inliers=2,
        max_iterations=1,
    )
    observations = _channel_obs(123.0, channels=("MAG0", "MAG1"))
    solution = solve_heading(observations, config)
    assert solution.heading_deg == pytest.approx(123.0, abs=1.0e-6)
    assert solution.inlier_count == 2


def test_solve_heading_insufficient_observations() -> None:
    with pytest.raises(HeadingError) as exc_info:
        solve_heading([], HeadingSolverConfig(min_inliers=3))
    assert exc_info.value.reason == "insufficient-observations"


@pytest.mark.parametrize(
    ("mutate", "reason"),
    [
        (lambda obs: SimpleNamespace(**{**vars(obs), "node_id": ""}), "invalid-observation"),
        (lambda obs: SimpleNamespace(**{**vars(obs), "node_id": 7}), "invalid-observation"),
        (lambda obs: SimpleNamespace(**{**vars(obs), "bx_ut": "20"}), "invalid-observation"),
        (lambda obs: SimpleNamespace(**{**vars(obs), "bx_ut": True}), "invalid-observation"),
        (lambda obs: SimpleNamespace(**{**vars(obs), "by_ut": math.inf}), "invalid-observation"),
        (
            lambda obs: SimpleNamespace(**{**vars(obs), "uncertainty_ut": "bad"}),
            "invalid-observation",
        ),
        (
            lambda obs: SimpleNamespace(**{**vars(obs), "uncertainty_ut": 0.0}),
            "invalid-observation",
        ),
        (lambda obs: SimpleNamespace(**{**vars(obs), "bx_ut": math.nan}), "invalid-observation"),
        (
            lambda obs: SimpleNamespace(**{**vars(obs), "bx_ut": 0.0, "by_ut": 0.0}),
            "invalid-field-magnitude",
        ),
        (
            lambda obs: SimpleNamespace(**{**vars(obs), "bx_ut": 4.0, "by_ut": 0.0}),
            "invalid-field-magnitude",
        ),
        (
            lambda obs: SimpleNamespace(**{**vars(obs), "bx_ut": 101.0, "by_ut": 0.0}),
            "invalid-field-magnitude",
        ),
        (lambda obs: object(), "invalid-observation"),
    ],
)
def test_solve_heading_rejects_invalid_observations(mutate: object, reason: str) -> None:
    base = _obs("MAG0", 20.0, 0.0)
    malformed = mutate(base) if callable(mutate) else mutate
    with pytest.raises(HeadingError) as exc_info:
        solve_heading(
            [malformed, _obs("MAG1", 20.0, 0.0), _obs("MAG2", 20.0, 0.0)],
            HeadingSolverConfig(min_inliers=3),
        )
    assert exc_info.value.reason == reason


def test_solve_heading_rejects_duplicate_channels() -> None:
    observation = _obs("MAG0", 20.0, 0.0)
    with pytest.raises(HeadingError, match="duplicate") as exc_info:
        solve_heading(
            [observation, observation, _obs("MAG2", 20.0, 0.0)],
            HeadingSolverConfig(min_inliers=3),
        )
    assert exc_info.value.reason == "invalid-observation"


def test_solve_heading_insufficient_inliers() -> None:
    observations = _channel_obs(
        35.0, channels=("MAG0", "MAG1", "MAG2"), biases={"MAG2": (10.0, 0.0)}
    )
    config = HeadingSolverConfig(
        min_inliers=3,
        max_vector_residual_ut=0.25,
        max_field_ut=100.0,
    )
    with pytest.raises(HeadingError) as exc_info:
        solve_heading(observations, config)
    assert exc_info.value.reason == "insufficient-inliers"


def test_solve_heading_propagates_pair_solver_numeric_error() -> None:
    observations = [
        _obs("MAG0", 20.0, 0.0, uncertainty_ut=1.0e-308),
        _obs("MAG1", 20.0, 0.0, uncertainty_ut=1.0e-308),
        _obs("MAG2", 20.0, 0.0, uncertainty_ut=1.0e-308),
    ]
    with pytest.raises(HeadingError) as exc_info:
        solve_heading(observations)
    assert exc_info.value.reason == "numeric-error"


def test_weighted_field_detects_numeric_errors() -> None:
    with pytest.raises(HeadingError) as exc_info:
        _weighted_field([], [])
    assert exc_info.value.reason == "numeric-error"
    zero_sigma = _ObservationRow(20.0, 0.0, 0.0)
    with pytest.raises(HeadingError) as exc_info:
        _weighted_field([zero_sigma], [1.0])
    assert exc_info.value.reason == "numeric-error"
    tiny_sigma = _ObservationRow(20.0, 0.0, 1.0e-308)
    with pytest.raises(HeadingError) as exc_info:
        _weighted_field([tiny_sigma], [1.0])
    assert exc_info.value.reason == "numeric-error"
    huge = _ObservationRow(1.0e308, 0.0, 1.0)
    with pytest.raises(HeadingError) as exc_info:
        _weighted_field([huge, huge], [1.0, 1.0])
    assert exc_info.value.reason == "numeric-error"
    overflow_weight = _ObservationRow(1.0, 0.0, 1.0e-150)
    with pytest.raises(HeadingError) as exc_info:
        _weighted_field([overflow_weight], [1.0e300])
    assert exc_info.value.reason == "numeric-error"
