from __future__ import annotations

import math

import pytest
from timing_integrity.core.filter import (
    ClockFilter,
    FilterConfig,
    FilterError,
    FilterState,
    Innovation,
    _matmul2,
    _matrix2_from_rows,
    _rows2,
    _symmetrize2,
    _transpose2,
    _validate_sigma,
)


def test_matrix_helpers() -> None:
    matrix = _matrix2_from_rows([[1, 2], [3, 4]])
    assert matrix == ((1.0, 2.0), (3.0, 4.0))
    assert _rows2(matrix) == [[1.0, 2.0], [3.0, 4.0]]
    assert _transpose2(matrix) == ((1.0, 3.0), (2.0, 4.0))
    product = _matmul2(matrix, matrix)
    assert product == ((7.0, 10.0), (15.0, 22.0))
    assert _symmetrize2(((1.0, 2.0), (6.0, 4.0))) == ((1.0, 4.0), (4.0, 4.0))


def test_matrix_helpers_validate_shape_and_values() -> None:
    with pytest.raises(ValueError, match="2x2"):
        _matrix2_from_rows([[1.0, 2.0]])
    with pytest.raises(ValueError, match="2x2"):
        _matrix2_from_rows([[1.0], [2.0]])
    with pytest.raises(ValueError, match="finite"):
        _matrix2_from_rows([[1.0, math.nan], [0.0, 1.0]])
    with pytest.raises(ValueError, match="finite"):
        _matrix2_from_rows([[1.0, math.inf], [0.0, 1.0]])


def test_validate_sigma() -> None:
    assert _validate_sigma(2, "sigma") == 2.0
    with pytest.raises(ValueError, match="sigma"):
        _validate_sigma(0.0, "sigma")
    with pytest.raises(ValueError, match="sigma"):
        _validate_sigma(-1.0, "sigma")
    with pytest.raises(ValueError, match="sigma"):
        _validate_sigma(math.nan, "sigma")


def test_filter_config_defaults_and_custom() -> None:
    config = FilterConfig()
    assert config.drift_process_sigma_s_per_s == 0.0005
    assert config.initial_offset_sigma_s == 0.0005
    assert config.initial_drift_sigma_s_per_s == 0.0002
    assert config.max_dt_s == 2.0
    custom = FilterConfig(0.1, 2, 1, 3)
    assert (
        custom.drift_process_sigma_s_per_s,
        custom.initial_offset_sigma_s,
        custom.initial_drift_sigma_s_per_s,
        custom.max_dt_s,
    ) == (0.1, 2.0, 1.0, 3.0)
    coerced = FilterConfig(1, 2, 1, 3)
    for value in (
        coerced.drift_process_sigma_s_per_s,
        coerced.initial_offset_sigma_s,
        coerced.initial_drift_sigma_s_per_s,
        coerced.max_dt_s,
    ):
        assert isinstance(value, float)


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"drift_process_sigma_s_per_s": 0.0}, "drift_process_sigma_s_per_s"),
        ({"drift_process_sigma_s_per_s": -1.0}, "drift_process_sigma_s_per_s"),
        ({"drift_process_sigma_s_per_s": math.nan}, "drift_process_sigma_s_per_s"),
        ({"initial_offset_sigma_s": 0.0}, "initial_offset_sigma_s"),
        ({"initial_offset_sigma_s": math.inf}, "initial_offset_sigma_s"),
        ({"initial_drift_sigma_s_per_s": 0.0}, "initial_drift_sigma_s_per_s"),
        ({"initial_drift_sigma_s_per_s": -1.0}, "initial_drift_sigma_s_per_s"),
        ({"max_dt_s": 0.0}, "max_dt_s"),
        ({"max_dt_s": -1.0}, "max_dt_s"),
        ({"max_dt_s": math.nan}, "max_dt_s"),
    ],
)
def test_filter_config_rejects_invalid_values(kwargs: dict[str, object], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        FilterConfig(**kwargs)  # type: ignore[arg-type]


def test_innovation_validates_fields() -> None:
    innovation = Innovation("offset", 1, 2, 0.5)
    assert innovation.residual_s == 1.0
    assert innovation.variance_s2 == 2.0
    assert innovation.mahalanobis_sq == 0.5
    coerced = Innovation("offset", 1, 2, 0)
    for value in (coerced.variance_s2, coerced.mahalanobis_sq):
        assert isinstance(value, float)
    with pytest.raises(ValueError, match="kind"):
        Innovation("", 0.0, 1.0, 0.0)
    with pytest.raises(ValueError, match="residual_s"):
        Innovation("offset", math.nan, 1.0, 0.0)
    with pytest.raises(ValueError, match="variance_s2"):
        Innovation("offset", 0.0, 0.0, 0.0)
    with pytest.raises(ValueError, match="variance_s2"):
        Innovation("offset", 0.0, -1.0, 0.0)
    with pytest.raises(ValueError, match="variance_s2"):
        Innovation("offset", 0.0, math.inf, 0.0)
    with pytest.raises(ValueError, match="mahalanobis_sq"):
        Innovation("offset", 0.0, 1.0, -1.0)
    with pytest.raises(ValueError, match="mahalanobis_sq"):
        Innovation("offset", 0.0, 1.0, math.nan)


def test_filter_state_properties_and_validation() -> None:
    state = FilterState(1, 2, 3, ((4, 1), (1, 9)))
    assert state.timestamp_s == 1.0
    assert state.offset_s == 2.0
    assert state.drift_s_per_s == 3.0
    assert state.offset_std_s == 2.0
    assert state.drift_std_s_per_s == 3.0
    for value in (state.timestamp_s, state.offset_s, state.drift_s_per_s):
        assert isinstance(value, float)
    zero = FilterState(0.0, 0.0, 0.0, ((0.0, 0.0), (0.0, 0.0)))
    assert zero.offset_std_s == 0.0
    with pytest.raises(ValueError, match="timestamp_s"):
        FilterState(math.nan, 0.0, 0.0, ((1.0, 0.0), (0.0, 1.0)))
    with pytest.raises(ValueError, match="offset_s"):
        FilterState(0.0, math.inf, 0.0, ((1.0, 0.0), (0.0, 1.0)))
    with pytest.raises(ValueError, match="drift_s_per_s"):
        FilterState(0.0, 0.0, math.nan, ((1.0, 0.0), (0.0, 1.0)))
    with pytest.raises(ValueError, match="2x2"):
        FilterState(0.0, 0.0, 0.0, ((1.0, 0.0),))
    with pytest.raises(ValueError, match="finite"):
        FilterState(0.0, 0.0, 0.0, ((math.nan, 0.0), (0.0, 1.0)))
    with pytest.raises(ValueError, match="non-negative"):
        FilterState(0.0, 0.0, 0.0, ((-1.0, 0.0), (0.0, 1.0)))


def test_filter_error_attributes() -> None:
    error = FilterError("reason", "detail")
    assert error.reason == "reason"
    assert error.detail == "detail"
    assert str(error) == "reason: detail"


def test_filter_initial_state_config_and_reset() -> None:
    config = FilterConfig()
    filter_ = ClockFilter()
    assert filter_.config == config
    assert filter_.is_initialized is False
    assert filter_.state is None
    filter_.reset()
    assert filter_.state is None
    custom = ClockFilter(FilterConfig(max_dt_s=3.0))
    assert custom.config.max_dt_s == 3.0
    custom.reset()


def test_initialize_sets_exact_state_and_covariance() -> None:
    filter_ = ClockFilter(FilterConfig(initial_offset_sigma_s=2, initial_drift_sigma_s_per_s=3))
    state = filter_.initialize(0.5, 2)
    assert filter_.is_initialized is True
    assert filter_.state == state
    assert state.timestamp_s == 2.0
    assert state.offset_s == 0.5
    assert state.drift_s_per_s == 0.0
    assert state.covariance == ((4.0, 0.0), (0.0, 9.0))


def test_initialize_validates_finite_inputs() -> None:
    filter_ = ClockFilter()
    with pytest.raises(ValueError, match="timestamp_s"):
        filter_.initialize(0.0, math.nan)
    with pytest.raises(ValueError, match="offset_s"):
        filter_.initialize(math.inf, 0.0)
    assert filter_.is_initialized is False


def test_predict_requires_initialization() -> None:
    with pytest.raises(FilterError) as exc_info:
        ClockFilter().predict(1.0)
    assert exc_info.value.reason == "not-initialized"
    with pytest.raises(FilterError) as exc_info:
        ClockFilter().offset_innovation(0.0, 1.0)
    assert exc_info.value.reason == "not-initialized"
    with pytest.raises(FilterError) as exc_info:
        ClockFilter().update_offset(0.0, 1.0)
    assert exc_info.value.reason == "not-initialized"
    with pytest.raises(FilterError) as exc_info:
        ClockFilter()._snapshot()
    assert exc_info.value.reason == "not-initialized"


def test_predict_validates_time_direction_and_horizon() -> None:
    filter_ = ClockFilter(FilterConfig(max_dt_s=2.0))
    filter_.initialize(0.0, 5.0)
    with pytest.raises(FilterError) as exc_info:
        filter_.predict(4.999)
    assert exc_info.value.reason == "time-backwards"
    with pytest.raises(FilterError) as exc_info:
        filter_.predict(7.001)
    assert exc_info.value.reason == "dt-too-large"
    assert filter_.state is not None
    assert filter_.state.timestamp_s == 5.0
    with pytest.raises(ValueError, match="timestamp_s"):
        filter_.predict(math.nan)
    with pytest.raises(ValueError, match="timestamp_s"):
        filter_.predict(math.inf)


def test_predict_at_zero_dt_is_identity() -> None:
    filter_ = ClockFilter()
    state = filter_.initialize(0.1, 2.0)
    assert filter_.predict(2.0) == state
    assert filter_.state == state


def test_predict_exact_covariance_and_time_update() -> None:
    filter_ = ClockFilter(
        FilterConfig(
            drift_process_sigma_s_per_s=0.1,
            initial_offset_sigma_s=2.0,
            initial_drift_sigma_s_per_s=1.0,
            max_dt_s=2.0,
        )
    )
    filter_.initialize(0.5, 0.0)
    state = filter_.predict(1.0)
    assert state.timestamp_s == 1.0
    assert state.offset_s == 0.5
    assert state.drift_s_per_s == 0.0
    expected = ((5.0 + 0.01 / 3.0, 1.0 + 0.005), (1.0 + 0.005, 1.01))
    for row in range(2):
        for column in range(2):
            assert state.covariance[row][column] == pytest.approx(expected[row][column], rel=1e-12)
    state2 = filter_.predict(2.0)
    assert state2.timestamp_s == 2.0
    assert state2.offset_s == 0.5
    assert state2.covariance[0][0] > state.covariance[0][0]


def test_predict_uses_cubic_drift_process_noise_at_dt_two() -> None:
    filter_ = ClockFilter(
        FilterConfig(
            drift_process_sigma_s_per_s=0.1,
            initial_offset_sigma_s=1.0,
            initial_drift_sigma_s_per_s=1.0,
            max_dt_s=2.0,
        )
    )
    filter_.initialize(0.0, 0.0)
    state = filter_.predict(2.0)
    q = 0.01
    expected = (
        (1.0 + 4.0 + q * 8.0 / 3.0, 2.0 + q * 2.0),
        (2.0 + q * 2.0, 1.0 + q * 2.0),
    )
    for row in range(2):
        for column in range(2):
            assert state.covariance[row][column] == pytest.approx(expected[row][column], rel=1e-12)


def test_predict_advances_offset_with_drift_state() -> None:
    filter_ = ClockFilter(
        FilterConfig(drift_process_sigma_s_per_s=0.1, initial_drift_sigma_s_per_s=1.0)
    )
    filter_.initialize(0.0, 0.0)
    filter_.predict(1.0)
    # First offset measurement establishes a nonzero drift estimate.
    filter_.update_offset(1.0, 0.1)
    before = filter_.state
    assert before is not None
    assert before.drift_s_per_s != 0.0
    after = filter_.predict(2.5)
    assert after.offset_s == pytest.approx(before.offset_s + before.drift_s_per_s * 1.5)
    assert after.drift_s_per_s == pytest.approx(before.drift_s_per_s)


def test_predict_rejects_large_negative_dt_before_horizon() -> None:
    filter_ = ClockFilter(FilterConfig(max_dt_s=2.0))
    filter_.initialize(0.0, 3.0)
    with pytest.raises(FilterError) as exc_info:
        filter_.predict(0.0)
    assert exc_info.value.reason == "time-backwards"


def test_offset_innovation_exact_values_and_validation() -> None:
    filter_ = ClockFilter(FilterConfig(initial_offset_sigma_s=2.0, initial_drift_sigma_s_per_s=1.0))
    filter_.initialize(0.5, 0.0)
    innovation = filter_.offset_innovation(1.5, 1.0)
    assert innovation.kind == "offset"
    assert innovation.residual_s == 1.0
    assert innovation.variance_s2 == 5.0
    assert innovation.mahalanobis_sq == 0.2
    assert filter_.state == filter_.state
    with pytest.raises(ValueError, match="offset_s"):
        filter_.offset_innovation(math.nan, 1.0)
    with pytest.raises(ValueError, match="sigma_s"):
        filter_.offset_innovation(0.0, 0.0)
    with pytest.raises(ValueError, match="sigma_s"):
        filter_.offset_innovation(0.0, -1.0)


def test_offset_innovation_detects_non_finite_distance() -> None:
    filter_ = ClockFilter()
    filter_.initialize(0.0, 0.0)
    with pytest.raises(FilterError) as exc_info:
        filter_.offset_innovation(1.0e308, 1.0)
    assert exc_info.value.reason == "numeric-error"


def test_offset_innovation_detects_zero_variance(monkeypatch: pytest.MonkeyPatch) -> None:
    filter_ = ClockFilter()
    filter_.initialize(0.0, 0.0)
    zero_p = _matrix2_from_rows([[0.0, 0.0], [0.0, 1.0]])
    monkeypatch.setattr(filter_, "_covariance", zero_p)
    # sigma is positive, so force a zero-variance condition via underflow is hard;
    # patch sigma validation to allow zero just to exercise the guard.
    import timing_integrity.core.filter as filter_module

    monkeypatch.setattr(filter_module, "_validate_sigma", lambda value, name: 0.0)
    with pytest.raises(FilterError) as exc_info:
        filter_.offset_innovation(0.0, 1.0)
    assert exc_info.value.reason == "matrix-singular"


def test_update_offset_simple_exact_form() -> None:
    filter_ = ClockFilter(FilterConfig(initial_offset_sigma_s=2.0, initial_drift_sigma_s_per_s=1.0))
    filter_.initialize(0.0, 0.0)
    state = filter_.update_offset(2.0, 1.0)
    assert state.offset_s == pytest.approx(1.6)
    assert state.drift_s_per_s == 0.0
    expected = ((0.8, 0.0), (0.0, 1.0))
    for row in range(2):
        for column in range(2):
            assert state.covariance[row][column] == pytest.approx(expected[row][column], rel=1e-12)


def test_update_offset_with_cross_covariance_exact_form() -> None:
    filter_ = ClockFilter(
        FilterConfig(
            drift_process_sigma_s_per_s=0.1,
            initial_offset_sigma_s=2.0,
            initial_drift_sigma_s_per_s=1.0,
            max_dt_s=2.0,
        )
    )
    filter_.initialize(0.0, 0.0)
    filter_.predict(1.0)
    before = filter_.state
    assert before is not None
    p00 = before.covariance[0][0]
    p01 = before.covariance[0][1]
    p10 = before.covariance[1][0]
    p11 = before.covariance[1][1]
    sigma = 0.5
    r = sigma**2
    s = p00 + r
    g0 = p00 / s
    g1 = p10 / s
    residual = 2.0
    expected_p00 = (1.0 - g0) ** 2 * p00 + r * g0 * g0
    expected_p01 = (1.0 - g0) * (p01 - g1 * p00) + r * g0 * g1
    expected_p10 = (1.0 - g0) * (p10 - g1 * p00) + r * g1 * g0
    expected_p11 = g1 * g1 * p00 - 2.0 * g1 * p01 + p11 + r * g1 * g1
    state = filter_.update_offset(residual, sigma)
    assert state.offset_s == pytest.approx(before.offset_s + g0 * residual)
    assert state.drift_s_per_s == pytest.approx(before.drift_s_per_s + g1 * residual)
    expected = ((expected_p00, expected_p01), (expected_p10, expected_p11))
    for row in range(2):
        for column in range(2):
            assert state.covariance[row][column] == pytest.approx(expected[row][column], rel=1e-12)
    assert state.covariance[0][1] == state.covariance[1][0]


def test_update_offset_accumulates_a_nonzero_drift_estimate() -> None:
    filter_ = ClockFilter(
        FilterConfig(
            drift_process_sigma_s_per_s=0.1,
            initial_offset_sigma_s=2.0,
            initial_drift_sigma_s_per_s=1.0,
            max_dt_s=2.0,
        )
    )
    filter_.initialize(0.0, 0.0)
    filter_.predict(1.0)
    filter_.update_offset(1.0, 0.5)
    before = filter_.state
    assert before is not None
    assert before.drift_s_per_s != 0.0
    innovation = filter_.offset_innovation(2.0, 0.5)
    gain1 = before.covariance[1][0] / innovation.variance_s2
    state = filter_.update_offset(2.0, 0.5)
    assert state.drift_s_per_s == pytest.approx(
        before.drift_s_per_s + gain1 * innovation.residual_s
    )


def test_update_offset_validates_inputs() -> None:
    filter_ = ClockFilter()
    filter_.initialize(0.0, 0.0)
    with pytest.raises(ValueError, match="offset_s"):
        filter_.update_offset(math.nan, 1.0)
    with pytest.raises(ValueError, match="sigma_s"):
        filter_.update_offset(0.0, 0.0)


def test_update_offset_then_predict_keeps_covariance_symmetric_and_finite() -> None:
    filter_ = ClockFilter(
        FilterConfig(
            drift_process_sigma_s_per_s=0.01,
            initial_offset_sigma_s=5.0,
            initial_drift_sigma_s_per_s=1.0,
        )
    )
    filter_.initialize(0.0, 0.0)
    for index in range(1, 20):
        filter_.predict(float(index) * 0.5)
        state = filter_.update_offset(0.1 * index, 0.5)
        assert state.covariance[0][1] == pytest.approx(state.covariance[1][0], abs=1e-15)
        assert state.covariance[0][0] >= 0.0
        assert state.covariance[1][1] >= 0.0
        assert math.isfinite(state.offset_s)
        assert math.isfinite(state.drift_s_per_s)
