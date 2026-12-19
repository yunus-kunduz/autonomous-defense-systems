from __future__ import annotations

import math
from collections.abc import Callable
from typing import cast

import pytest
from nav_integrity.core.filter import (
    FilterConfig,
    FilterError,
    FilterState,
    Innovation,
    Matrix2,
    Matrix4,
    NavigationFilter,
    _identity4,
    _inverse2,
    _matmul4,
    _matrix4_from_rows,
    _symmetrize4,
    _transpose4,
)
from nav_integrity.core.geometry import Vector2


def _zero_covariance() -> Matrix4:
    return (
        (1.0, 0.0, 0.0, 0.0),
        (0.0, 1.0, 0.0, 0.0),
        (0.0, 0.0, 1.0, 0.0),
        (0.0, 0.0, 0.0, 1.0),
    )


def _state(covariance: Matrix4 | None = None) -> FilterState:
    return FilterState(
        timestamp_s=1.0,
        position=Vector2(0.0, 0.0),
        velocity=Vector2(0.0, 0.0),
        covariance=_zero_covariance() if covariance is None else covariance,
    )


@pytest.mark.parametrize(
    "name",
    [
        "accel_noise_sigma_mps2",
        "initial_position_sigma_m",
        "initial_velocity_sigma_mps",
        "max_dt_s",
    ],
)
def test_filter_config_rejects_non_positive_values(name: str) -> None:
    with pytest.raises(ValueError, match=f"{name} must be positive"):
        FilterConfig(**{name: 0.0})


def test_filter_config_converts_numeric_values_to_floats() -> None:
    config = FilterConfig(1, 2, 3, 4)
    assert config.accel_noise_sigma_mps2 == 1.0
    assert config.initial_position_sigma_m == 2.0
    assert config.initial_velocity_sigma_mps == 3.0
    assert config.max_dt_s == 4.0


def test_filter_state_properties_and_default_velocity() -> None:
    filter_ = NavigationFilter()
    assert filter_.state is None
    assert not filter_.is_initialized
    state = filter_.initialize(Vector2(2.0, -3.0), 10.0)
    assert filter_.is_initialized
    assert state.position == Vector2(2.0, -3.0)
    assert state.velocity == Vector2(0.0, 0.0)
    assert state.timestamp_s == 10.0
    assert state.position_std_m == 2.0
    assert state.velocity_std_mps == 1.5
    assert filter_.state == state
    assert filter_.config == FilterConfig()


def test_filter_initialize_with_explicit_velocity() -> None:
    state = NavigationFilter().initialize(Vector2(1.0, 2.0), 3.0, velocity=Vector2(4.0, 5.0))
    assert state.velocity == Vector2(4.0, 5.0)


def test_filter_reset_clears_all_state() -> None:
    filter_ = NavigationFilter()
    filter_.initialize(Vector2(1.0, 2.0), 0.0)
    filter_.reset()
    assert not filter_.is_initialized
    assert filter_.state is None


@pytest.mark.parametrize(
    ("covariance", "message"),
    [
        (
            cast(Matrix4, ((1.0, 0.0, 0.0, 0.0), (0.0, 1.0, 0.0, 0.0))),
            "covariance must be 4x4",
        ),
        (
            cast(
                Matrix4,
                (
                    (1.0, 0.0, 0.0),
                    (0.0, 1.0, 0.0, 0.0),
                    (0.0, 0.0, 1.0, 0.0),
                    (0.0, 0.0, 0.0, 1.0),
                ),
            ),
            "covariance must be 4x4",
        ),
        (
            (
                (1.0, 0.0, 0.0, float("nan")),
                (0.0, 1.0, 0.0, 0.0),
                (0.0, 0.0, 1.0, 0.0),
                (0.0, 0.0, 0.0, 1.0),
            ),
            "covariance values must be finite",
        ),
        (
            (
                (-1.0, 0.0, 0.0, 0.0),
                (0.0, 1.0, 0.0, 0.0),
                (0.0, 0.0, 1.0, 0.0),
                (0.0, 0.0, 0.0, 1.0),
            ),
            "covariance diagonal must be non-negative",
        ),
    ],
)
def test_filter_state_rejects_invalid_covariance(covariance: Matrix4, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        _state(covariance)


def test_filter_state_rejects_non_finite_timestamp() -> None:
    with pytest.raises(ValueError, match="timestamp_s must be finite"):
        FilterState(
            timestamp_s=float("inf"),
            position=Vector2(0.0, 0.0),
            velocity=Vector2(0.0, 0.0),
            covariance=_zero_covariance(),
        )


def test_innovation_validation() -> None:
    covariance: Matrix2 = ((1.0, 0.0), (0.0, 1.0))
    assert Innovation("position", Vector2(0.0, 0.0), covariance, 0.0).kind == "position"
    with pytest.raises(ValueError, match="kind must not be empty"):
        Innovation(" ", Vector2(0.0, 0.0), covariance, 0.0)
    with pytest.raises(ValueError, match="must be non-negative"):
        Innovation("position", Vector2(0.0, 0.0), covariance, -1.0)
    with pytest.raises(ValueError, match="mahalanobis_sq must be finite"):
        Innovation("position", Vector2(0.0, 0.0), covariance, float("nan"))


def test_predict_moves_position_and_grows_covariance() -> None:
    filter_ = NavigationFilter()
    filter_.initialize(Vector2(1.0, 2.0), 0.0, velocity=Vector2(3.0, -1.0))
    state = filter_.predict(0.5)

    assert state.timestamp_s == 0.5
    assert state.position == Vector2(2.5, 1.5)
    assert state.velocity == Vector2(3.0, -1.0)
    assert state.position_std_m > 2.0
    assert state.velocity_std_mps > 1.5


def test_predict_with_zero_dt_returns_unchanged_snapshot() -> None:
    filter_ = NavigationFilter()
    before = filter_.initialize(Vector2(1.0, 2.0), 0.0)
    after = filter_.predict(0.0)
    assert after == before


def test_predict_rejects_backwards_and_excessive_time() -> None:
    filter_ = NavigationFilter(FilterConfig(max_dt_s=1.0))
    filter_.initialize(Vector2(0.0, 0.0), 10.0)
    with pytest.raises(FilterError, match="time-backwards"):
        filter_.predict(9.999)
    with pytest.raises(FilterError, match="dt-too-large"):
        filter_.predict(12.0)


def test_filter_methods_require_initialization() -> None:
    filter_ = NavigationFilter()
    with pytest.raises(FilterError, match="not-initialized"):
        filter_.predict(0.0)
    with pytest.raises(FilterError, match="not-initialized"):
        filter_.position_innovation(Vector2(0.0, 0.0), 1.0)
    with pytest.raises(FilterError, match="not-initialized"):
        filter_.velocity_innovation(Vector2(0.0, 0.0), 1.0)
    with pytest.raises(FilterError, match="not-initialized"):
        filter_.update_position(Vector2(0.0, 0.0), 1.0)
    with pytest.raises(FilterError, match="not-initialized"):
        filter_.update_velocity(Vector2(0.0, 0.0), 1.0)


@pytest.mark.parametrize("method_name", ["position_innovation", "update_position"])
def test_position_methods_reject_invalid_sigma(method_name: str) -> None:
    filter_ = NavigationFilter()
    filter_.initialize(Vector2(0.0, 0.0), 0.0)
    method = getattr(filter_, method_name)
    with pytest.raises(ValueError, match="sigma_m must be positive"):
        method(Vector2(0.0, 0.0), 0.0)


@pytest.mark.parametrize("method_name", ["velocity_innovation", "update_velocity"])
def test_velocity_methods_reject_invalid_sigma(method_name: str) -> None:
    filter_ = NavigationFilter()
    filter_.initialize(Vector2(0.0, 0.0), 0.0)
    method = getattr(filter_, method_name)
    with pytest.raises(ValueError, match="sigma_mps must be positive"):
        method(Vector2(0.0, 0.0), 0.0)


def test_position_innovation_and_update_pull_state() -> None:
    filter_ = NavigationFilter()
    filter_.initialize(Vector2(0.0, 0.0), 0.0)
    innovation = filter_.position_innovation(Vector2(2.0, -1.0), 1.0)
    assert innovation.kind == "position"
    assert innovation.residual == Vector2(2.0, -1.0)
    assert innovation.mahalanobis_sq > 0.0
    assert innovation.covariance[0][0] > 1.0

    state = filter_.update_position(Vector2(2.0, -1.0), 1.0)
    assert 0.0 < state.position.north < 2.0
    assert -1.0 < state.position.east < 0.0
    assert state.position_std_m < 4.0


def test_velocity_innovation_and_update_pull_state() -> None:
    filter_ = NavigationFilter()
    filter_.initialize(Vector2(0.0, 0.0), 0.0)
    innovation = filter_.velocity_innovation(Vector2(2.0, 1.0), 0.5)
    assert innovation.kind == "velocity"
    assert innovation.residual == Vector2(2.0, 1.0)
    assert innovation.mahalanobis_sq > 0.0

    state = filter_.update_velocity(Vector2(2.0, 1.0), 0.5)
    assert 0.0 < state.velocity.north < 2.0
    assert 0.0 < state.velocity.east < 1.0
    assert state.velocity_std_mps < 1.5


def test_zero_innovation_has_zero_distance() -> None:
    filter_ = NavigationFilter()
    state = filter_.initialize(Vector2(1.0, 2.0), 0.0)
    innovation = filter_.position_innovation(state.position, 0.5)
    assert innovation.residual == Vector2(0.0, 0.0)
    assert innovation.mahalanobis_sq == 0.0


def test_matrix_helpers_round_trip_and_reject_bad_shapes() -> None:
    identity = _identity4()
    assert _matmul4(identity, identity) == identity
    assert _transpose4(identity) == identity
    assert _symmetrize4(identity) == identity
    assert _matrix4_from_rows([list(row) for row in identity]) == identity

    with pytest.raises(ValueError, match="matrix must be 4x4"):
        _matrix4_from_rows([[1.0]])
    with pytest.raises(ValueError, match="matrix values must be finite"):
        _matrix4_from_rows([[float("inf")] * 4 for _ in range(4)])


def test_inverse2_inverts_a_positive_definite_matrix() -> None:
    matrix: Matrix2 = ((4.0, 1.0), (1.0, 3.0))
    inverse = _inverse2(matrix)
    product = (
        (matrix[0][0] * inverse[0][0] + matrix[0][1] * inverse[1][0], 0.0),
        (0.0, matrix[1][0] * inverse[0][1] + matrix[1][1] * inverse[1][1]),
    )
    assert product[0][0] == pytest.approx(1.0)
    assert product[1][1] == pytest.approx(1.0)


def test_inverse2_rejects_singular_and_non_finite_matrix() -> None:
    with pytest.raises(FilterError, match="innovation covariance is singular"):
        _inverse2(((1.0, 1.0), (1.0, 1.0)))
    with pytest.raises(FilterError, match="innovation covariance is singular"):
        _inverse2(((math.inf, 0.0), (0.0, 1.0)))


def test_filter_error_preserves_reason_and_detail() -> None:
    error = FilterError("reason", "detail")
    assert error.reason == "reason"
    assert error.detail == "detail"
    assert str(error) == "reason: detail"


def test_initialize_writes_exact_diagonal_covariance() -> None:
    filter_ = NavigationFilter(
        FilterConfig(initial_position_sigma_m=3.0, initial_velocity_sigma_mps=0.5)
    )
    state = filter_.initialize(Vector2(4.0, -2.0), 7.0, Vector2(1.5, -0.75))

    assert state.timestamp_s == 7.0
    assert state.position == Vector2(4.0, -2.0)
    assert state.velocity == Vector2(1.5, -0.75)
    assert state.covariance == (
        (9.0, 0.0, 0.0, 0.0),
        (0.0, 9.0, 0.0, 0.0),
        (0.0, 0.0, 0.25, 0.0),
        (0.0, 0.0, 0.0, 0.25),
    )
    assert state.position_std_m == 3.0
    assert state.velocity_std_mps == 0.5


def test_predict_propagates_exact_transition_and_process_noise_on_both_axes() -> None:
    filter_ = NavigationFilter(
        FilterConfig(
            accel_noise_sigma_mps2=0.8,
            initial_position_sigma_m=2.0,
            initial_velocity_sigma_mps=1.0,
            max_dt_s=2.0,
        )
    )
    filter_.initialize(Vector2(1.0, -3.0), 0.0, Vector2(2.0, 1.0))
    before = filter_.state
    assert before is not None
    unchanged = filter_.predict(0.0)
    assert unchanged == before

    # F P F^T + Q for dt=1.5 with diagonal P and white-acceleration q=0.8^2.
    state = filter_.predict(1.5)
    assert state.timestamp_s == 1.5
    assert state.position == Vector2(4.0, -1.5)
    assert state.velocity == Vector2(2.0, 1.0)
    expected_covariance = (
        (6.97, 0.0, 2.22, 0.0),
        (0.0, 6.97, 0.0, 2.22),
        (2.22, 0.0, 1.96, 0.0),
        (0.0, 2.22, 0.0, 1.96),
    )
    for actual_row, expected_row in zip(state.covariance, expected_covariance, strict=True):
        assert actual_row == pytest.approx(expected_row)

    # A one-second interval must not be treated as the zero-dt shortcut.
    one_second = filter_.predict(2.5)
    assert one_second.position == Vector2(6.0, -0.5)
    assert one_second.timestamp_s == 2.5


def test_filter_errors_preserve_specific_reason_codes() -> None:
    uninitialized = NavigationFilter()
    calls: tuple[Callable[[], object], ...] = (
        lambda: uninitialized.predict(0.0),
        lambda: uninitialized.position_innovation(Vector2(0.0, 0.0), 1.0),
        lambda: uninitialized.velocity_innovation(Vector2(0.0, 0.0), 1.0),
        lambda: uninitialized.update_position(Vector2(0.0, 0.0), 1.0),
        lambda: uninitialized.update_velocity(Vector2(0.0, 0.0), 1.0),
    )
    for call in calls:
        with pytest.raises(FilterError) as captured:
            call()
        assert captured.value.reason == "not-initialized"

    filter_ = NavigationFilter(FilterConfig(max_dt_s=1.0))
    filter_.initialize(Vector2(0.0, 0.0), 10.0)
    with pytest.raises(FilterError) as backwards:
        filter_.predict(9.5)
    assert backwards.value.reason == "time-backwards"
    with pytest.raises(FilterError) as too_large:
        filter_.predict(12.0)
    assert too_large.value.reason == "dt-too-large"
    with pytest.raises(FilterError) as singular:
        _inverse2(((1.0, 1.0), (1.0, 1.0)))
    assert singular.value.reason == "matrix-singular"


def test_inverse2_exact_values_and_symmetrize_uses_both_triangles() -> None:
    matrix: Matrix2 = ((4.0, 1.0), (2.0, 3.0))
    inverse = _inverse2(matrix)
    for actual_row, expected_row in zip(inverse, ((0.3, -0.1), (-0.2, 0.4)), strict=True):
        assert actual_row == pytest.approx(expected_row)
    tiny_inverse = _inverse2(((1e12, 0.0), (0.0, 1e12)))
    for actual_row, expected_row in zip(tiny_inverse, ((1e-12, 0.0), (0.0, 1e-12)), strict=True):
        assert actual_row == pytest.approx(expected_row)

    asymmetric: Matrix4 = (
        (0.0, 2.0, 4.0, 6.0),
        (8.0, 10.0, 12.0, 14.0),
        (16.0, 18.0, 20.0, 22.0),
        (24.0, 26.0, 28.0, 30.0),
    )
    assert _symmetrize4(asymmetric) == (
        (0.0, 5.0, 10.0, 15.0),
        (5.0, 10.0, 15.0, 20.0),
        (10.0, 15.0, 20.0, 25.0),
        (15.0, 20.0, 25.0, 30.0),
    )


def test_position_update_matches_closed_form_joseph_covariance() -> None:
    filter_ = NavigationFilter(
        FilterConfig(
            initial_position_sigma_m=2.0,
            initial_velocity_sigma_mps=1.0,
        )
    )
    filter_.initialize(Vector2(0.0, 0.0), 0.0)
    state = filter_.update_position(Vector2(2.0, 0.0), 0.5)

    assert state.position.north == pytest.approx(32.0 / 17.0)
    assert state.position.east == 0.0
    assert state.velocity == Vector2(0.0, 0.0)
    expected_covariance = (
        (4.0 / 17.0, 0.0, 0.0, 0.0),
        (0.0, 4.0 / 17.0, 0.0, 0.0),
        (0.0, 0.0, 1.0, 0.0),
        (0.0, 0.0, 0.0, 1.0),
    )
    for actual_row, expected_row in zip(state.covariance, expected_covariance, strict=True):
        assert actual_row == pytest.approx(expected_row)


def test_filter_state_accepts_zero_covariance_diagonal() -> None:
    state = FilterState(
        timestamp_s=0.0,
        position=Vector2(0.0, 0.0),
        velocity=Vector2(0.0, 0.0),
        covariance=(
            (0.0, 0.0, 0.0, 0.0),
            (0.0, 0.0, 0.0, 0.0),
            (0.0, 0.0, 0.0, 0.0),
            (0.0, 0.0, 0.0, 0.0),
        ),
    )
    assert state.position_std_m == 0.0
    assert state.velocity_std_mps == 0.0
