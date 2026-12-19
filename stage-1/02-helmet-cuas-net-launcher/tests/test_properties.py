from __future__ import annotations

import math

from helmet_cuas.core import (
    DistanceSnapshot,
    DistanceTracker,
    LoomingTracker,
    TriggerInputs,
    evaluate_trigger,
)
from hypothesis import given, settings
from hypothesis import strategies as st

finite = st.floats(
    min_value=-1_000_000.0,
    max_value=1_000_000.0,
    allow_nan=False,
    allow_infinity=False,
)
positive = st.floats(
    min_value=0.01,
    max_value=1_000_000.0,
    allow_nan=False,
    allow_infinity=False,
)
area = st.floats(
    min_value=350.0,
    max_value=21_504.0,
    allow_nan=False,
    allow_infinity=False,
)


def snapshot(
    distance: float | None,
    closing_speed: float,
    ttc: float | None,
    fresh: bool,
) -> DistanceSnapshot:
    return DistanceSnapshot(
        distance_m=distance,
        closing_speed_mps=closing_speed,
        ttc_s=ttc,
        fresh=fresh,
        age_s=0.0 if fresh else 1.0,
    )


@settings(max_examples=100, deadline=None)
@given(finite, finite, finite)
def test_trigger_never_fires_without_looming(
    distance: float,
    closing_speed: float,
    ttc: float,
) -> None:
    decision = evaluate_trigger(
        TriggerInputs(
            looming=False,
            fired=False,
            distance=snapshot(distance, closing_speed, ttc, True),
        )
    )

    assert decision.fire is False
    assert decision.reason == "no-looming"


@settings(max_examples=100, deadline=None)
@given(finite, finite, finite)
def test_trigger_never_fires_after_fired(
    distance: float,
    closing_speed: float,
    ttc: float,
) -> None:
    decision = evaluate_trigger(
        TriggerInputs(
            looming=True,
            fired=True,
            distance=snapshot(distance, closing_speed, ttc, True),
        )
    )

    assert decision.fire is False
    assert decision.reason == "already-fired"


@settings(max_examples=100, deadline=None)
@given(finite, finite, finite)
def test_trigger_never_fires_on_stale_distance(
    distance: float,
    closing_speed: float,
    ttc: float,
) -> None:
    decision = evaluate_trigger(
        TriggerInputs(
            looming=True,
            fired=False,
            distance=snapshot(distance, closing_speed, ttc, False),
        )
    )

    assert decision.fire is False
    assert decision.reason == "stale-distance"


@settings(max_examples=100, deadline=None)
@given(finite, finite)
def test_trigger_never_fires_without_distance(
    closing_speed: float,
    ttc: float,
) -> None:
    decision = evaluate_trigger(
        TriggerInputs(
            looming=True,
            fired=False,
            distance=snapshot(None, closing_speed, ttc, True),
        )
    )

    assert decision.fire is False
    assert decision.reason == "no-distance"


@settings(max_examples=100, deadline=None)
@given(st.lists(area, min_size=1, max_size=10))
def test_looming_history_is_cleared_by_target_loss(areas: list[float]) -> None:
    tracker = LoomingTracker()
    for value in areas:
        tracker.update(value)

    assert tracker.update(None) is False
    assert tracker.areas == ()


@settings(max_examples=100, deadline=None)
@given(
    st.lists(
        st.tuples(
            st.floats(min_value=0.01, max_value=100.0, allow_nan=False),
            st.floats(min_value=0.0, max_value=100.0, allow_nan=False),
        ),
        min_size=1,
        max_size=10,
    )
)
def test_closing_speed_is_always_finite(
    samples: list[tuple[float, float]],
) -> None:
    tracker = DistanceTracker()
    for distance, timestamp in samples:
        tracker.update(distance, timestamp)

    assert math.isfinite(tracker.closing_speed_mps())
    assert math.isfinite(tracker.snapshot(timestamp).closing_speed_mps)
