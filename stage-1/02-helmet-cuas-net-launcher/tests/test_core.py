from __future__ import annotations

import math

import pytest
from helmet_cuas.core.distance import DistanceConfig, DistanceSnapshot, DistanceTracker
from helmet_cuas.core.looming import LoomingConfig, LoomingTracker
from helmet_cuas.core.state import (
    InvalidLauncherTransition,
    LauncherState,
    LauncherStateMachine,
)
from helmet_cuas.core.trigger import (
    TriggerConfig,
    TriggerInputs,
    evaluate_trigger,
)


def test_looming_requires_a_full_window_and_ratio() -> None:
    tracker = LoomingTracker(LoomingConfig(window_frames=4, growth_ratio=1.32))

    assert tracker.update(400) is False
    assert tracker.update(500) is False
    assert tracker.update(560) is False
    assert tracker.update(600) is True
    assert tracker.growth_ratio == pytest.approx(1.5)


def test_looming_rejects_slow_growth() -> None:
    tracker = LoomingTracker(LoomingConfig(window_frames=4, growth_ratio=1.32))

    for area in (400, 420, 440, 500):
        result = tracker.update(area)

    assert result is False


def test_looming_resets_on_missing_or_invalid_area() -> None:
    tracker = LoomingTracker(LoomingConfig(window_frames=3))
    tracker.update(400)
    tracker.update(500)

    assert tracker.update(None) is False
    assert tracker.areas == ()

    tracker.update(400)
    assert tracker.update(100) is False
    assert tracker.areas == ()

    tracker.update(400)
    assert tracker.update(float("nan")) is False
    assert tracker.areas == ()


def test_looming_config_validation() -> None:
    with pytest.raises(ValueError):
        LoomingConfig(window_frames=1)
    with pytest.raises(ValueError):
        LoomingConfig(growth_ratio=1.0)


def test_looming_growth_ratio_handles_empty_and_single_sample_windows() -> None:
    tracker = LoomingTracker(LoomingConfig(window_frames=3))

    assert tracker.growth_ratio == 0.0
    tracker.update(400)
    assert tracker.growth_ratio == 1.0


def test_distance_config_validation() -> None:
    with pytest.raises(ValueError, match="history_size"):
        DistanceConfig(history_size=1)
    with pytest.raises(ValueError, match="stale_after_s"):
        DistanceConfig(stale_after_s=0.0)
    with pytest.raises(ValueError, match="stale_after_s"):
        DistanceConfig(stale_after_s=math.inf)
    for bad_dt in (0.0, -1.0, math.nan, math.inf):
        with pytest.raises(ValueError, match="min_dt_s"):
            DistanceConfig(min_dt_s=bad_dt)


def test_distance_non_positive_min_dt_cannot_divide_by_zero() -> None:
    # A negative min_dt_s used to let a zero-dt sample pair reach the division.
    tracker = DistanceTracker(DistanceConfig(min_dt_s=0.01))
    tracker.update(3.0, 10.0)
    tracker.update(2.0, 10.0)
    assert tracker.closing_speed_mps() == 0.0


def test_distance_closing_speed_and_freshness() -> None:
    tracker = DistanceTracker(DistanceConfig(stale_after_s=0.30))
    tracker.update(3.8, 0.0)
    tracker.update(3.4, 0.1)
    tracker.update(3.0, 0.2)

    assert tracker.closing_speed_mps() == pytest.approx(4.0)

    fresh = tracker.snapshot(0.5)
    assert fresh.fresh is True
    assert fresh.distance_m == pytest.approx(3.0)
    assert fresh.closing_speed_mps == pytest.approx(4.0)
    assert fresh.ttc_s == pytest.approx(0.75)

    stale = tracker.snapshot(0.51)
    assert stale.fresh is False
    assert stale.closing_speed_mps == 0.0
    assert stale.ttc_s is None


def test_distance_rejects_invalid_or_backwards_now() -> None:
    tracker = DistanceTracker(DistanceConfig(stale_after_s=0.30))
    tracker.update(3.0, 10.0)

    assert tracker.is_fresh(float("nan")) is False
    assert tracker.is_fresh(float("inf")) is False
    assert tracker.is_fresh(9.0) is False
    assert tracker.snapshot(float("nan")).age_s is None
    assert tracker.snapshot(9.0).fresh is False
    assert tracker.snapshot(9.0).age_s is None
    assert tracker.snapshot(10.0).fresh is True


def test_distance_ttc_and_invalid_samples() -> None:
    tracker = DistanceTracker()
    tracker.update(None, 0.0)
    tracker.update(0.0, 0.0)
    assert tracker.samples == ()

    tracker.update(2.0, 0.0)
    tracker.update(1.0, 0.1)
    snapshot = tracker.snapshot(0.1)

    assert snapshot.closing_speed_mps == pytest.approx(10.0)
    assert snapshot.ttc_s == pytest.approx(0.1)


def test_distance_clock_reset_clears_history() -> None:
    tracker = DistanceTracker()
    tracker.update(3.0, 10.0)
    tracker.update(2.0, 9.0)

    assert len(tracker.samples) == 1
    assert tracker.last_distance_m == pytest.approx(2.0)


def test_distance_rejects_non_finite_samples() -> None:
    tracker = DistanceTracker()
    tracker.update(float("nan"), 0.0)
    tracker.update(1.0, float("nan"))

    assert tracker.samples == ()
    assert tracker.snapshot(0.0).fresh is False


def _snapshot(
    *,
    distance: float | None = 2.0,
    speed: float = 10.0,
    ttc: float | None = 0.2,
    fresh: bool = True,
) -> DistanceSnapshot:
    return DistanceSnapshot(
        distance_m=distance,
        closing_speed_mps=speed,
        ttc_s=ttc,
        fresh=fresh,
        age_s=0.05,
    )


def test_trigger_all_gates_pass() -> None:
    decision = evaluate_trigger(
        TriggerInputs(looming=True, fired=False, distance=_snapshot()),
    )

    assert decision.fire is True
    assert decision.reason == "all-gates-passed"


@pytest.mark.parametrize(
    ("inputs", "reason"),
    [
        (TriggerInputs(looming=True, fired=True, distance=_snapshot()), "already-fired"),
        (TriggerInputs(looming=False, fired=False, distance=_snapshot()), "no-looming"),
        (
            TriggerInputs(looming=True, fired=False, distance=_snapshot(fresh=False)),
            "stale-distance",
        ),
        (
            TriggerInputs(looming=True, fired=False, distance=_snapshot(distance=None)),
            "no-distance",
        ),
        (
            TriggerInputs(looming=True, fired=False, distance=_snapshot(distance=float("nan"))),
            "invalid-distance",
        ),
        (
            TriggerInputs(looming=True, fired=False, distance=_snapshot(speed=float("nan"))),
            "invalid-closing-speed",
        ),
        (
            TriggerInputs(looming=True, fired=False, distance=_snapshot(ttc=float("nan"))),
            "invalid-ttc",
        ),
        (
            TriggerInputs(looming=True, fired=False, distance=_snapshot(distance=0.2)),
            "distance-out-of-range",
        ),
        (
            TriggerInputs(looming=True, fired=False, distance=_snapshot(distance=4.0)),
            "distance-out-of-range",
        ),
        (
            TriggerInputs(looming=True, fired=False, distance=_snapshot(speed=5.9)),
            "closing-speed-too-low",
        ),
        (
            TriggerInputs(looming=True, fired=False, distance=_snapshot(ttc=0.5)),
            "ttc-too-high",
        ),
        (
            TriggerInputs(looming=True, fired=False, distance=_snapshot(ttc=None)),
            "invalid-ttc",
        ),
    ],
)
def test_trigger_blocking_reasons(inputs: TriggerInputs, reason: str) -> None:
    decision = evaluate_trigger(inputs)
    assert decision.fire is False
    assert decision.reason == reason


def test_trigger_config_validation() -> None:
    with pytest.raises(ValueError):
        TriggerConfig(min_distance_m=-1.0)
    with pytest.raises(ValueError):
        TriggerConfig(min_distance_m=3.0, max_distance_m=3.0)
    with pytest.raises(ValueError):
        TriggerConfig(min_closing_speed_mps=0.0)
    with pytest.raises(ValueError):
        TriggerConfig(max_ttc_s=0.0)


def test_launcher_fire_once_lifecycle() -> None:
    launcher = LauncherStateMachine()

    assert launcher.fire() is True
    assert launcher.state is LauncherState.FIRING
    assert launcher.fired is True
    assert launcher.fire() is False

    assert launcher.mark_fired() is LauncherState.FIRED
    assert launcher.reset() is LauncherState.SAFE
    assert launcher.fired is False


def test_launcher_rejects_invalid_transition_and_handles_fault() -> None:
    launcher = LauncherStateMachine()

    with pytest.raises(InvalidLauncherTransition):
        launcher.transition(LauncherState.FIRING)

    assert launcher.fault() is LauncherState.FAULT
    assert launcher.fault() is LauncherState.FAULT  # idempotent
    assert launcher.reset() is LauncherState.SAFE


def test_launcher_fire_and_mark_fired_cover_armed_and_safe_holds() -> None:
    armed = LauncherStateMachine(LauncherState.ARMED)
    assert armed.fire() is True
    assert armed.state is LauncherState.FIRING

    safe = LauncherStateMachine()
    assert safe.mark_fired() is LauncherState.SAFE

    faulted = LauncherStateMachine(LauncherState.FAULT)
    assert faulted.fire() is False
    assert faulted.state is LauncherState.FAULT
