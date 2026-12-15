from __future__ import annotations

import math

import pytest
from rf_perimeter.core import (
    BearingSample,
    MultiTargetTracker,
    Point2D,
    SensorNode,
    TrackerConfig,
    TrackState,
    bearing_between,
)


def _nodes() -> dict[str, SensorNode]:
    return {
        "A": SensorNode("A", Point2D(-30.0, -20.0)),
        "B": SensorNode("B", Point2D(-30.0, 20.0)),
        "C": SensorNode("C", Point2D(30.0, 0.0)),
    }


def _target_samples(
    nodes: dict[str, SensorNode],
    targets: tuple[Point2D, ...],
    timestamp_s: float,
    *,
    sigma_rad: float = 0.015,
) -> list[BearingSample]:
    samples: list[BearingSample] = []
    for target in targets:
        for sensor_id in sorted(nodes):
            node = nodes[sensor_id]
            samples.append(
                BearingSample(
                    sensor_id,
                    bearing_between(node.position, target),
                    timestamp_s,
                    sigma_rad,
                )
            )
    return samples


def test_static_target_lifecycle_created_tentative_then_confirmed() -> None:
    nodes = _nodes()
    target = Point2D(10.0, 5.0)
    tracker = MultiTargetTracker()

    first = tracker.update(_target_samples(nodes, (target,), 0.0), nodes, 0.0)
    assert len(first.tracks) == 1
    assert first.tracks[0].state is TrackState.TENTATIVE
    assert first.tracks[0].hits == 1
    assert [event.kind for event in first.events] == ["created"]
    assert first.used_samples == 3

    second = tracker.update(_target_samples(nodes, (target,), 0.5), nodes, 0.5)
    assert [event.kind for event in second.events] == ["updated"]
    assert second.tracks[0].state is TrackState.TENTATIVE
    assert second.tracks[0].hits == 2

    third = tracker.update(_target_samples(nodes, (target,), 1.0), nodes, 1.0)
    assert [event.kind for event in third.events] == ["confirmed"]
    assert third.tracks[0].state is TrackState.CONFIRMED
    assert third.tracks[0].confirmed_once is True
    assert set(third.tracks[0].sensor_ids) == {"A", "B", "C"}
    assert tracker.tracks == third.tracks


def test_two_targets_are_tracked_independently() -> None:
    nodes = _nodes()
    first_target = Point2D(15.0, 5.0)
    second_target = Point2D(35.0, -25.0)
    tracker = MultiTargetTracker()

    for step in range(5):
        timestamp = step * 0.5
        result = tracker.update(
            _target_samples(nodes, (first_target, second_target), timestamp),
            nodes,
            timestamp,
        )
    confirmed = [track for track in result.tracks if track.state is TrackState.CONFIRMED]
    assert len(confirmed) == 2
    for track in confirmed:
        assert (
            min(
                math.hypot(track.position.north_m - t.north_m, track.position.east_m - t.east_m)
                for t in (first_target, second_target)
            )
            < 0.2
        )
        assert track.hits == 5


def test_coasting_reacquisition_and_lost_after_misses() -> None:
    nodes = _nodes()
    target = Point2D(10.0, 5.0)
    tracker = MultiTargetTracker()
    for step in range(3):
        tracker.update(_target_samples(nodes, (target,), step * 0.5), nodes, step * 0.5)

    miss_one = tracker.update((), nodes, 1.5)
    assert [event.kind for event in miss_one.events] == ["coasting"]
    assert miss_one.events[0].reason == "insufficient-bearings"
    assert miss_one.tracks[0].state is TrackState.COASTING
    assert miss_one.tracks[0].misses == 1

    miss_two = tracker.update((), nodes, 2.0)
    assert miss_two.events == ()
    assert miss_two.tracks[0].state is TrackState.COASTING

    reacquired = tracker.update(_target_samples(nodes, (target,), 2.5), nodes, 2.5)
    assert [event.kind for event in reacquired.events] == ["reacquired"]
    assert reacquired.tracks[0].state is TrackState.CONFIRMED
    assert reacquired.tracks[0].misses == 0

    tracker.update((), nodes, 3.0)
    tracker.update((), nodes, 3.5)
    tracker.update((), nodes, 4.0)
    lost = tracker.update((), nodes, 4.5)
    assert [event.kind for event in lost.events] == ["lost"]
    assert lost.events[0].track.state is TrackState.LOST
    assert lost.tracks == ()


def test_tentative_track_is_dropped_after_its_miss_budget() -> None:
    nodes = _nodes()
    target = Point2D(10.0, 5.0)
    tracker = MultiTargetTracker(TrackerConfig(tentative_max_misses=1))

    tracker.update(_target_samples(nodes, (target,), 0.0), nodes, 0.0)
    still_tentative = tracker.update((), nodes, 0.5)
    assert still_tentative.events == ()
    assert len(still_tentative.tracks) == 1
    lost = tracker.update((), nodes, 1.0)
    assert [event.kind for event in lost.events] == ["lost"]
    assert lost.tracks == ()


def test_position_gate_rejects_inconsistent_update() -> None:
    nodes = _nodes()
    target = Point2D(10.0, 5.0)
    tracker = MultiTargetTracker(TrackerConfig(confirm_hits=1, association_gate_m=0.01))
    created = tracker.update(_target_samples(nodes, (target,), 0.0), nodes, 0.0)
    assert created.events[0].kind == "created"
    assert created.events[1].kind == "confirmed"
    shifted = Point2D(10.0, 7.0)
    result = tracker.update(_target_samples(nodes, (shifted,), 0.5), nodes, 0.5)
    assert [event.kind for event in result.events] == ["coasting"]
    assert result.events[0].reason == "position-gate"


def test_fusion_failure_during_association_causes_coasting() -> None:
    nodes = {
        "A": SensorNode("A", Point2D(0.0, 0.0)),
        "B": SensorNode("B", Point2D(10.0, 0.0)),
        "C": SensorNode("C", Point2D(25.0, 10.0)),
    }
    target = Point2D(20.0, 0.0)
    tracker = MultiTargetTracker(TrackerConfig(confirm_hits=1))
    tracker.update(_target_samples(nodes, (target,), 0.0), nodes, 0.0)

    aligned = Point2D(30.0, 0.0)
    samples = [
        BearingSample("A", bearing_between(nodes["A"].position, aligned), 0.5, 0.015),
        BearingSample("B", bearing_between(nodes["B"].position, aligned), 0.5, 0.015),
    ]
    result = tracker.update(samples, nodes, 0.5)
    assert [event.kind for event in result.events] == ["coasting"]
    assert result.events[0].reason == "poor-geometry"


def test_update_at_same_timestamp_and_unknown_sensor_samples() -> None:
    nodes = _nodes()
    target = Point2D(10.0, 5.0)
    tracker = MultiTargetTracker(TrackerConfig(confirm_hits=1))
    tracker.update(_target_samples(nodes, (target,), 0.0), nodes, 0.0)
    samples = [*_target_samples(nodes, (target,), 0.0), BearingSample("UNKNOWN", 0.1, 0.0)]
    result = tracker.update(samples, nodes, 0.0)
    assert [event.kind for event in result.events] == ["updated"]
    assert result.tracks[0].velocity_north_mps == 0.0
    assert result.tracks[0].velocity_east_mps == 0.0

    with pytest.raises(ValueError):
        tracker.update((), nodes, -0.1)


def test_velocity_is_clamped_and_reset_clears_tracks() -> None:
    nodes = _nodes()
    tracker = MultiTargetTracker(
        TrackerConfig(confirm_hits=1, alpha=1.0, beta=1.0, max_speed_mps=0.05)
    )
    tracker.update(_target_samples(nodes, (Point2D(10.0, 5.0),), 0.0), nodes, 0.0)
    result = tracker.update(_target_samples(nodes, (Point2D(10.0, 5.0),), 1.0), nodes, 1.0)
    track = result.tracks[0]
    assert track.velocity_north_mps == pytest.approx(0.0, abs=1e-9)
    assert track.velocity_east_mps == pytest.approx(0.0, abs=1e-9)

    tracker.update(_target_samples(nodes, (Point2D(10.5, 5.1),), 2.0), nodes, 2.0)
    moved = tracker.tracks[0]
    assert math.hypot(moved.velocity_north_mps, moved.velocity_east_mps) <= 0.05 + 1e-12
    tracker.reset()
    assert tracker.tracks == ()
    assert tracker.config.confirm_hits == 1


def test_tracker_config_validation() -> None:
    for name in ("confirm_hits", "tentative_max_misses", "lost_after_misses"):
        with pytest.raises(ValueError):
            TrackerConfig(**{name: 0})  # type: ignore[arg-type]
        with pytest.raises(ValueError):
            TrackerConfig(**{name: True})  # type: ignore[arg-type]
    for name in (
        "association_gate_rad",
        "association_gate_m",
        "creation_merge_radius_m",
        "max_speed_mps",
    ):
        with pytest.raises(ValueError):
            TrackerConfig(**{name: 0.0})  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        TrackerConfig(alpha=0.0)
    with pytest.raises(ValueError):
        TrackerConfig(alpha=1.1)
    with pytest.raises(ValueError):
        TrackerConfig(beta=0.0)
    with pytest.raises(ValueError):
        TrackerConfig(beta=1.1)
