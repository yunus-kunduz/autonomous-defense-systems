from __future__ import annotations

import math

from hypothesis import given, settings
from hypothesis import strategies as st
from timing_integrity.core.clock_math import age_seconds, require_finite
from timing_integrity.core.filter import ClockFilter, FilterConfig
from timing_integrity.core.measurement import (
    MeasurementConfig,
    SourceSpec,
    TimingMeasurementGate,
    TimingSample,
    TimingSourceKind,
)

finite = st.floats(
    min_value=-1.0e4,
    max_value=1.0e4,
    allow_nan=False,
    allow_infinity=False,
)
positive_finite = st.floats(
    min_value=1.0e-3,
    max_value=1.0e3,
    allow_nan=False,
    allow_infinity=False,
)


@settings(max_examples=100, deadline=None)
@given(finite)
def test_require_finite_round_trips_finite_floats(value: float) -> None:
    assert require_finite(value, "value") == value


@settings(max_examples=100, deadline=None)
@given(finite, finite)
def test_age_seconds_is_non_negative(now_s: float, then_s: float) -> None:
    assert age_seconds(now_s, then_s) >= 0.0


@settings(max_examples=100, deadline=None)
@given(
    finite,
    st.floats(min_value=0.0, max_value=2.0, allow_nan=False),
    positive_finite,
    positive_finite,
)
def test_filter_covariance_stays_symmetric_and_non_negative(
    measurement_offset_s: float,
    dt_s: float,
    sigma_s: float,
    drift_sigma: float,
) -> None:
    filter_ = ClockFilter(
        FilterConfig(
            drift_process_sigma_s_per_s=0.01,
            initial_offset_sigma_s=drift_sigma,
            initial_drift_sigma_s_per_s=drift_sigma,
            max_dt_s=2.0,
        )
    )
    filter_.initialize(0.0, 0.0)
    filter_.predict(dt_s)
    state = filter_.update_offset(measurement_offset_s, min(sigma_s, 10.0))

    covariance = state.covariance
    for row in range(2):
        for column in range(2):
            assert covariance[row][column] == covariance[column][row]
            assert math.isfinite(covariance[row][column])
        assert covariance[row][row] >= 0.0
    assert state.offset_std_s >= 0.0
    assert state.drift_std_s_per_s >= 0.0
    assert math.isfinite(state.offset_s)
    assert math.isfinite(state.drift_s_per_s)


@settings(max_examples=100, deadline=None)
@given(
    finite,
    st.floats(min_value=0.0, max_value=0.74, allow_nan=False),
    st.floats(min_value=0.0, max_value=0.5, allow_nan=False),
    st.floats(min_value=1.0e-4, max_value=0.5, allow_nan=False),
    st.floats(min_value=0.25, max_value=1.0, allow_nan=False),
)
def test_gate_accepts_samples_within_all_limits(
    offset_s: float,
    age_s: float,
    future_s: float,
    sigma_s: float,
    quality: float,
) -> None:
    gate = TimingMeasurementGate(
        {
            "PPS": SourceSpec("PPS", TimingSourceKind.REFERENCE),
            "TOD": SourceSpec("TOD", TimingSourceKind.BACKUP),
        },
        MeasurementConfig(
            stale_after_s=0.75,
            future_tolerance_s=0.5,
            max_uncertainty_s=0.5,
            min_quality=0.25,
        ),
    )
    now = 100.0
    sample = TimingSample(
        "PPS",
        TimingSourceKind.REFERENCE,
        now + future_s - age_s,
        offset_s,
        sigma_s,
        quality,
    )
    result = gate.filter([sample], now)
    assert result.accepted == (sample,)
    assert result.rejected == ()
