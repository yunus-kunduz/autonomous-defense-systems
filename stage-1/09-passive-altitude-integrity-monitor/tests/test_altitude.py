"""Unit tests for vertical helpers and the robust multi-channel altitude solver."""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import replace
from types import SimpleNamespace
from typing import Any

import pytest
from altitude_integrity.core.altitude import (
    AltitudeError,
    AltitudeSolution,
    AltitudeSolverConfig,
    _ObservationRow,
    _weighted_altitude,
    altitude_difference_m,
    solve_altitude,
    vertical_rate_mps,
)
from altitude_integrity.core.measurement import AltitudeObservation


def altitude_obs(
    node_id: str,
    timestamp_s: float,
    altitude_m: float,
    uncertainty_m: float = 0.6,
    quality: float = 0.99,
) -> AltitudeObservation:
    return AltitudeObservation(
        node_id=node_id,
        timestamp_s=timestamp_s,
        altitude_m=altitude_m,
        uncertainty_m=uncertainty_m,
        quality=quality,
    )


def test_altitude_difference_and_vertical_rate() -> None:
    assert altitude_difference_m(120.5, 100.0) == pytest.approx(20.5)
    assert vertical_rate_mps(100.0, 2.0, 104.0, 4.0) == pytest.approx(2.0)
    assert vertical_rate_mps(100.0, 2.0, 96.0, 4.0) == pytest.approx(-2.0)


@pytest.mark.parametrize(
    ("args", "message"),
    [
        ((math.nan, 1.0), "first_altitude_m"),
        ((1.0, math.inf), "second_altitude_m"),
        ((1e308, -1e308), "altitude difference"),
    ],
)
def test_altitude_difference_rejects_invalid_values(
    args: tuple[float, float], message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        altitude_difference_m(*args)


@pytest.mark.parametrize(
    ("args", "message"),
    [
        ((math.nan, 1.0, 2.0, 2.0), "previous_altitude_m"),
        ((1.0, math.inf, 2.0, 2.0), "previous_timestamp_s"),
        ((1.0, 1.0, math.nan, 2.0), "current_altitude_m"),
        ((1.0, 1.0, 2.0, math.inf), "current_timestamp_s"),
        ((1.0, 2.0, 2.0, 2.0), "timestamps must increase"),
        ((1.0, 2.0, 2.0, 1.0), "timestamps must increase"),
    ],
)
def test_vertical_rate_rejects_invalid_values(
    args: tuple[float, float, float, float], message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        vertical_rate_mps(*args)


def test_vertical_rate_detects_non_finite_rate() -> None:
    with pytest.raises(ValueError, match="vertical rate must be finite"):
        vertical_rate_mps(0.0, 0.0, 1e308, 1e-308)


def test_altitude_solver_config_validates_and_normalizes() -> None:
    config = AltitudeSolverConfig(
        max_residual_m=3,
        huber_delta=1,
        min_inliers=2,
        min_altitude_m=-50,
        max_altitude_m=500,
        max_iterations=3,
    )
    assert config.max_residual_m == 3.0
    assert config.huber_delta == 1.0
    assert config.min_altitude_m == -50.0
    assert config.max_altitude_m == 500.0
    assert config.max_iterations == 3


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"max_residual_m": 0.0}, "max_residual_m must be positive"),
        ({"max_residual_m": math.inf}, "max_residual_m"),
        ({"huber_delta": 0.0}, "huber_delta must be positive"),
        ({"huber_delta": -1.0}, "huber_delta must be positive"),
        ({"min_inliers": True}, "min_inliers must be an integer"),
        ({"min_inliers": 2.0}, "min_inliers must be an integer"),
        ({"min_inliers": 1}, "min_inliers must be at least 2"),
        ({"min_altitude_m": math.nan}, "min_altitude_m"),
        ({"max_altitude_m": math.inf}, "max_altitude_m"),
        ({"min_altitude_m": 100.0, "max_altitude_m": 100.0}, "must exceed"),
        ({"max_iterations": True}, "max_iterations must be an integer"),
        ({"max_iterations": 0}, "max_iterations must be at least 1"),
    ],
)
def test_altitude_solver_config_rejects_invalid_values(
    kwargs: dict[str, object], message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        AltitudeSolverConfig(**kwargs)  # type: ignore[arg-type]


def test_altitude_solution_validates_and_accepts_valid() -> None:
    solution = AltitudeSolution(
        altitude_m=100,
        altitude_std_m=0,
        residual_rms_m=0,
        inlier_count=3,
        total_count=3,
    )
    assert solution.altitude_m == 100.0
    assert solution.altitude_std_m == 0.0
    assert solution.residual_rms_m == 0.0

    invalid: list[tuple[dict[str, Any], str]] = [
        ({"altitude_m": math.nan}, "altitude_m"),
        ({"altitude_std_m": math.inf}, "altitude_std_m"),
        ({"altitude_std_m": -0.1}, "altitude_std_m must be non-negative"),
        ({"residual_rms_m": math.nan}, "residual_rms_m"),
        ({"residual_rms_m": -0.1}, "residual_rms_m must be non-negative"),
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


@pytest.mark.parametrize("truth", [-50.0, 0.0, 120.0, 999.0])
def test_solve_altitude_exact_observations(truth: float) -> None:
    observations = [
        altitude_obs(channel, 1.0, truth, uncertainty_m=0.5)
        for channel in ("BAR0", "BAR1", "BAR2", "BAR3")
    ]
    solution = solve_altitude(observations)
    assert solution.altitude_m == pytest.approx(truth)
    assert solution.inlier_count == 4
    assert solution.total_count == 4
    assert solution.residual_rms_m == pytest.approx(0.0, abs=1e-12)
    assert solution.altitude_std_m == pytest.approx(0.25)


def test_solve_altitude_robustly_rejects_single_large_channel_outlier() -> None:
    observations = [
        altitude_obs("BAR0", 1.0, 120.00, uncertainty_m=0.6),
        altitude_obs("BAR1", 1.0, 120.30, uncertainty_m=0.6),
        altitude_obs("BAR2", 1.0, 138.00, uncertainty_m=0.6),
        altitude_obs("BAR3", 1.0, 119.80, uncertainty_m=0.6),
    ]
    solution = solve_altitude(observations)
    assert solution.altitude_m == pytest.approx(120.0, abs=0.2)
    assert solution.inlier_count == 3
    assert solution.total_count == 4
    assert solution.residual_rms_m < 0.3


def test_solve_altitude_huber_reweights_bounded_inlier_residuals() -> None:
    observations = [
        altitude_obs("BAR0", 1.0, 100.0, uncertainty_m=0.5),
        altitude_obs("BAR1", 1.0, 100.8, uncertainty_m=0.5),
        altitude_obs("BAR2", 1.0, 101.6, uncertainty_m=0.5),
    ]
    solution = solve_altitude(
        observations,
        AltitudeSolverConfig(max_residual_m=5.0, huber_delta=0.5, min_inliers=3),
    )
    assert solution.inlier_count == 3
    assert 100.0 < solution.altitude_m < 101.6
    assert math.isfinite(solution.altitude_std_m)


def test_solve_altitude_supports_custom_configuration_two_channels() -> None:
    observations = [
        altitude_obs("BAR0", 1.0, 50.0, uncertainty_m=1.0),
        altitude_obs("BAR1", 1.0, 52.0, uncertainty_m=1.0),
    ]
    with pytest.raises(AltitudeError) as default_error:
        solve_altitude(observations)
    assert default_error.value.reason == "insufficient-observations"
    solution = solve_altitude(
        observations,
        AltitudeSolverConfig(min_inliers=2, max_residual_m=3.0),
    )
    assert solution.altitude_m == pytest.approx(51.0)
    assert solution.inlier_count == 2
    assert solution.total_count == 2


def test_solve_altitude_insufficient_observations() -> None:
    with pytest.raises(AltitudeError) as exc_info:
        solve_altitude([])
    assert exc_info.value.reason == "insufficient-observations"
    assert "at least 3" in str(exc_info.value)


@pytest.mark.parametrize(
    ("mutate", "reason"),
    [
        (lambda obs: SimpleNamespace(**{**vars(obs), "node_id": " "}), "invalid-observation"),
        (lambda obs: SimpleNamespace(**{**vars(obs), "node_id": 5}), "invalid-observation"),
        (lambda obs: SimpleNamespace(**{**vars(obs), "altitude_m": True}), "invalid-observation"),
        (lambda obs: SimpleNamespace(**{**vars(obs), "altitude_m": "120"}), "invalid-observation"),
        (
            lambda obs: SimpleNamespace(**{**vars(obs), "altitude_m": math.nan}),
            "invalid-observation",
        ),
        (
            lambda obs: SimpleNamespace(**{**vars(obs), "uncertainty_m": True}),
            "invalid-observation",
        ),
        (
            lambda obs: SimpleNamespace(**{**vars(obs), "uncertainty_m": "0.5"}),
            "invalid-observation",
        ),
        (
            lambda obs: SimpleNamespace(**{**vars(obs), "uncertainty_m": math.inf}),
            "invalid-observation",
        ),
        (lambda obs: SimpleNamespace(**{**vars(obs), "uncertainty_m": 0.0}), "invalid-observation"),
        (
            lambda obs: SimpleNamespace(**{**vars(obs), "altitude_m": -101.0}),
            "altitude-out-of-range",
        ),
        (
            lambda obs: SimpleNamespace(**{**vars(obs), "altitude_m": 1001.0}),
            "altitude-out-of-range",
        ),
        (lambda obs: object(), "invalid-observation"),
    ],
)
def test_solve_altitude_rejects_invalid_observations(
    mutate: Callable[[AltitudeObservation], object], reason: str
) -> None:
    observation = altitude_obs("BAR0", 1.0, 100.0)
    changed = mutate(observation)
    with pytest.raises(AltitudeError) as exc_info:
        solve_altitude(
            [changed, altitude_obs("BAR1", 1.0, 100.0), altitude_obs("BAR2", 1.0, 100.0)]
        )
    assert exc_info.value.reason == reason


def test_solve_altitude_rejects_duplicate_channels() -> None:
    observations = [altitude_obs("BAR0", 1.0, 100.0) for _ in range(3)]
    with pytest.raises(AltitudeError) as exc_info:
        solve_altitude(observations)
    assert exc_info.value.reason == "invalid-observation"
    assert "duplicate" in str(exc_info.value)


def test_solve_altitude_insufficient_inliers() -> None:
    observations = [
        altitude_obs("BAR0", 1.0, 0.0, uncertainty_m=1.0),
        altitude_obs("BAR1", 1.0, 0.1, uncertainty_m=1.0),
        altitude_obs("BAR2", 1.0, 50.0, uncertainty_m=1.0),
    ]
    with pytest.raises(AltitudeError) as exc_info:
        solve_altitude(observations)
    assert exc_info.value.reason == "insufficient-inliers"


def test_solve_altitude_degenerate_solution_has_no_pairs() -> None:
    observations = [
        altitude_obs("BAR0", 1.0, 100.0, uncertainty_m=1.0),
        altitude_obs("BAR1", 1.0, 101.0, uncertainty_m=1.0),
    ]
    config = AltitudeSolverConfig(min_inliers=2)
    # Two observations always form a pair; force the pair weighting to fail via a zero-variance row.
    observations[0] = replace(observations[0], uncertainty_m=1e-200)
    with pytest.raises(AltitudeError) as exc_info:
        solve_altitude(observations, config)
    assert exc_info.value.reason == "numeric-error"


def test_solve_altitude_propagates_pair_solver_numeric_error() -> None:
    observations = [
        altitude_obs("BAR0", 1.0, 100.0, uncertainty_m=1e-200),
        altitude_obs("BAR1", 1.0, 101.0, uncertainty_m=1e-200),
        altitude_obs("BAR2", 1.0, 102.0, uncertainty_m=1e-200),
    ]
    with pytest.raises(AltitudeError) as exc_info:
        solve_altitude(observations)
    assert exc_info.value.reason == "numeric-error"


def test_weighted_altitude_detects_numeric_errors() -> None:
    with pytest.raises(AltitudeError, match="invalid observation variance"):
        _weighted_altitude([_ObservationRow(altitude_m=100.0, sigma_m=0.0)], [1.0])
    with pytest.raises(AltitudeError, match="non-finite observation weight"):
        _weighted_altitude([_ObservationRow(altitude_m=100.0, sigma_m=1e-160)], [1.0])
    with pytest.raises(AltitudeError, match="non-finite altitude accumulator"):
        _weighted_altitude([_ObservationRow(altitude_m=1e308, sigma_m=1e-150)], [1.0])
    with pytest.raises(AltitudeError, match="non-positive total altitude weight"):
        _weighted_altitude([_ObservationRow(altitude_m=100.0, sigma_m=1.0)], [0.0])
