"""Deterministic multi-target tracker for bearing-only sensor scans.

Measurements are associated to existing tracks by angular residual, fused with the robust
triangulation solver, and filtered with a bounded alpha-beta position/velocity update.
Unassociated bearing pairs create tentative tracks that must survive multiple consistent
scans before reaching ``CONFIRMED``. No track is created or retained without at least two
fresh bearing measurements.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from enum import Enum
from itertools import combinations

from .geometry import Point2D, angular_difference, bearing_between, distance_between, require_finite
from .measurement import BearingSample, SensorNode
from .triangulation import Covariance2D, FusionConfig, FusionError, FusionResult, fuse_bearings


class TrackState(str, Enum):
    """Lifecycle state of a fused target track."""

    TENTATIVE = "TENTATIVE"
    CONFIRMED = "CONFIRMED"
    COASTING = "COASTING"
    LOST = "LOST"


@dataclass(frozen=True)
class TrackerConfig:
    """Association, confirmation, coasting, and filter parameters."""

    confirm_hits: int = 3
    tentative_max_misses: int = 1
    lost_after_misses: int = 4
    association_gate_rad: float = 0.18
    association_gate_m: float = 4.0
    creation_merge_radius_m: float = 2.5
    alpha: float = 0.65
    beta: float = 0.25
    max_speed_mps: float = 25.0
    fusion_config: FusionConfig = field(default_factory=FusionConfig)

    def __post_init__(self) -> None:
        for name in ("confirm_hits", "tentative_max_misses", "lost_after_misses"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValueError(f"{name} must be an integer >= 1")
        for name in (
            "association_gate_rad",
            "association_gate_m",
            "creation_merge_radius_m",
            "max_speed_mps",
        ):
            value = require_finite(getattr(self, name), name)
            if value <= 0.0:
                raise ValueError(f"{name} must be positive")
            object.__setattr__(self, name, value)
        alpha = require_finite(self.alpha, "alpha")
        beta = require_finite(self.beta, "beta")
        if not 0.0 < alpha <= 1.0:
            raise ValueError("alpha must be in (0, 1]")
        if not 0.0 < beta <= 1.0:
            raise ValueError("beta must be in (0, 1]")
        object.__setattr__(self, "alpha", alpha)
        object.__setattr__(self, "beta", beta)


@dataclass(frozen=True)
class TrackSnapshot:
    """Immutable view of one track at a scan boundary."""

    track_id: str
    state: TrackState
    position: Point2D
    velocity_north_mps: float
    velocity_east_mps: float
    covariance: Covariance2D
    hits: int
    misses: int
    confirmed_once: bool
    first_seen_s: float
    last_update_s: float
    sensor_ids: tuple[str, ...]
    last_rms_residual_rad: float


@dataclass(frozen=True)
class TrackEvent:
    """A deterministic lifecycle event emitted by the tracker."""

    kind: str
    track: TrackSnapshot
    reason: str | None = None


@dataclass(frozen=True)
class TrackerUpdate:
    """Result of processing one scan."""

    tracks: tuple[TrackSnapshot, ...]
    events: tuple[TrackEvent, ...]
    used_samples: int


@dataclass
class _Track:
    track_id: str
    state: TrackState
    position: Point2D
    velocity_north_mps: float
    velocity_east_mps: float
    covariance: Covariance2D
    hits: int
    misses: int
    confirmed_once: bool
    first_seen_s: float
    last_update_s: float
    last_filter_s: float
    sensor_ids: tuple[str, ...]
    last_rms_residual_rad: float

    def snapshot(self, *, state: TrackState | None = None) -> TrackSnapshot:
        return TrackSnapshot(
            track_id=self.track_id,
            state=self.state if state is None else state,
            position=self.position,
            velocity_north_mps=self.velocity_north_mps,
            velocity_east_mps=self.velocity_east_mps,
            covariance=self.covariance,
            hits=self.hits,
            misses=self.misses,
            confirmed_once=self.confirmed_once,
            first_seen_s=self.first_seen_s,
            last_update_s=self.last_update_s,
            sensor_ids=self.sensor_ids,
            last_rms_residual_rad=self.last_rms_residual_rad,
        )


def _clamp_velocity(north: float, east: float, limit: float) -> tuple[float, float]:
    speed = math.hypot(north, east)
    if speed <= limit or speed == 0.0:
        return north, east
    scale = limit / speed
    return north * scale, east * scale


class MultiTargetTracker:
    """Associate bearings, fuse positions, and manage track lifecycle."""

    def __init__(self, config: TrackerConfig | None = None) -> None:
        self._config = config if config is not None else TrackerConfig()
        self._tracks: dict[str, _Track] = {}
        self._next_id = 1

    @property
    def config(self) -> TrackerConfig:
        return self._config

    @property
    def tracks(self) -> tuple[TrackSnapshot, ...]:
        return tuple(self._tracks[track_id].snapshot() for track_id in sorted(self._tracks))

    def reset(self) -> None:
        self._tracks.clear()
        self._next_id = 1

    def update(
        self,
        samples: Sequence[BearingSample],
        nodes: Mapping[str, SensorNode],
        scan_time_s: float,
    ) -> TrackerUpdate:
        """Process one scan of gated bearing samples."""

        scan_time = require_finite(scan_time_s, "scan_time_s")
        scan_samples = self._known_sensor_samples(samples, nodes)
        events: list[TrackEvent] = []

        # Predict existing tracks and validate time monotonicity first.
        predicted: dict[str, Point2D] = {}
        for track_id in sorted(self._tracks):
            track = self._tracks[track_id]
            if scan_time < track.last_filter_s:
                raise ValueError("scan time moved backwards")
            dt = scan_time - track.last_filter_s
            predicted[track_id] = Point2D(
                track.position.north_m + track.velocity_north_mps * dt,
                track.position.east_m + track.velocity_east_mps * dt,
            )
            track.position = predicted[track_id]
            track.last_filter_s = scan_time

        # Global greedy association: each sensor sample can belong to at most one track.
        candidate_pairs: list[tuple[float, str, int]] = []
        for track_id in sorted(self._tracks):
            track = self._tracks[track_id]
            for sample_index, sample in enumerate(scan_samples):
                node = nodes[sample.sensor_id]
                predicted_bearing = bearing_between(node.position, track.position)
                residual = abs(angular_difference(sample.bearing_rad, predicted_bearing))
                gate = max(self._config.association_gate_rad, 3.0 * sample.sigma_rad)
                if residual <= gate:
                    normalized = residual / sample.sigma_rad
                    candidate_pairs.append((normalized, track_id, sample_index))
        candidate_pairs.sort(key=lambda item: (item[0], item[1], item[2]))

        assigned: dict[str, list[int]] = {track_id: [] for track_id in sorted(self._tracks)}
        used_indices: set[int] = set()
        for _normalized, track_id, sample_index in candidate_pairs:
            if sample_index in used_indices:
                continue
            sample_sensor = scan_samples[sample_index].sensor_id
            if any(scan_samples[index].sensor_id == sample_sensor for index in assigned[track_id]):
                continue
            assigned[track_id].append(sample_index)
            used_indices.add(sample_index)

        for track_id in sorted(self._tracks):
            track = self._tracks[track_id]
            assigned_indices = sorted(
                assigned[track_id], key=lambda index: scan_samples[index].sensor_id
            )
            if len(assigned_indices) < 2:
                self._apply_miss(track, events, reason="insufficient-bearings")
                continue
            track_samples = tuple(scan_samples[index] for index in assigned_indices)
            try:
                fusion = fuse_bearings(track_samples, nodes, self._config.fusion_config)
            except FusionError as exc:
                self._apply_miss(track, events, reason=exc.reason)
                continue
            innovation = distance_between(track.position, fusion.position)
            position_gate = self._config.association_gate_m + 2.0 * fusion.covariance.max_std_m
            if innovation > position_gate:
                self._apply_miss(track, events, reason="position-gate")
                continue
            self._apply_update(track, fusion, scan_time, events)

        # Create tentative tracks from unassociated bearing pairs. Each pair is scored by
        # how many additional unused sensors agree with its intersection; this resolves
        # cross-target ghost intersections when three or more sensors observe the scene.
        unused_indices = [index for index in range(len(scan_samples)) if index not in used_indices]
        new_candidates: list[
            tuple[int, float, str, str, int, int, FusionResult, tuple[int, ...]]
        ] = []
        fusion_cfg = self._config.fusion_config
        for first_index, second_index in combinations(unused_indices, 2):
            first = scan_samples[first_index]
            second = scan_samples[second_index]
            if first.sensor_id == second.sensor_id:
                continue
            try:
                pair_fusion = fuse_bearings((first, second), nodes, fusion_cfg)
            except FusionError:
                continue
            support_indices = [first_index, second_index]
            support_sensors = {first.sensor_id, second.sensor_id}
            support_samples = [first, second]
            for index in unused_indices:
                if index in {first_index, second_index}:
                    continue
                sample = scan_samples[index]
                if sample.sensor_id in support_sensors:
                    continue
                predicted_bearing = bearing_between(
                    nodes[sample.sensor_id].position, pair_fusion.position
                )
                residual = abs(angular_difference(predicted_bearing, sample.bearing_rad))
                gate = min(
                    fusion_cfg.max_residual_rad,
                    fusion_cfg.inlier_sigma_k * sample.sigma_rad,
                )
                if residual <= gate:
                    support_samples.append(sample)
                    support_indices.append(index)
                    support_sensors.add(sample.sensor_id)
            fusion = pair_fusion
            if len(support_samples) > 2:
                try:
                    fusion = fuse_bearings(tuple(support_samples), nodes, fusion_cfg)
                except FusionError:
                    fusion = pair_fusion
            if any(
                distance_between(existing.position, fusion.position)
                <= self._config.creation_merge_radius_m
                for existing in self._tracks.values()
            ):
                continue
            new_candidates.append(
                (
                    -len(fusion.samples),
                    fusion.covariance.max_std_m,
                    first.sensor_id,
                    second.sensor_id,
                    first_index,
                    second_index,
                    fusion,
                    tuple(sorted(support_indices)),
                )
            )
        new_candidates.sort(key=lambda item: (item[0], item[1], item[2], item[3], item[4], item[5]))

        for (
            _negative_support,
            _quality,
            _first_id,
            _second_id,
            _fi,
            _si,
            fusion,
            original_indices,
        ) in new_candidates:
            if any(index in used_indices for index in original_indices):
                continue
            if any(
                distance_between(existing.position, fusion.position)
                <= self._config.creation_merge_radius_m
                for existing in self._tracks.values()
            ):
                continue
            track = self._create_track(fusion, scan_time)
            self._tracks[track.track_id] = track
            used_indices.update(original_indices)
            events.append(TrackEvent(kind="created", track=track.snapshot()))
            if track.state is TrackState.CONFIRMED:
                events.append(TrackEvent(kind="confirmed", track=track.snapshot()))

        snapshots = tuple(self._tracks[track_id].snapshot() for track_id in sorted(self._tracks))
        return TrackerUpdate(
            tracks=snapshots,
            events=tuple(events),
            used_samples=len(used_indices),
        )

    def _known_sensor_samples(
        self,
        samples: Sequence[BearingSample],
        nodes: Mapping[str, SensorNode],
    ) -> list[BearingSample]:
        known = [sample for sample in samples if sample.sensor_id in nodes]
        known.sort(key=lambda sample: (sample.sensor_id, sample.timestamp_s))
        return known

    def _apply_update(
        self,
        track: _Track,
        fusion: FusionResult,
        scan_time: float,
        events: list[TrackEvent],
    ) -> None:
        previous_state = track.state
        dt_update = scan_time - track.last_update_s
        innovation_north = fusion.position.north_m - track.position.north_m
        innovation_east = fusion.position.east_m - track.position.east_m
        new_north = track.position.north_m + self._config.alpha * innovation_north
        new_east = track.position.east_m + self._config.alpha * innovation_east
        if dt_update > 0.0:
            velocity_north = (
                track.velocity_north_mps + self._config.beta * innovation_north / dt_update
            )
            velocity_east = (
                track.velocity_east_mps + self._config.beta * innovation_east / dt_update
            )
        else:
            velocity_north = track.velocity_north_mps
            velocity_east = track.velocity_east_mps
        velocity_north, velocity_east = _clamp_velocity(
            velocity_north,
            velocity_east,
            self._config.max_speed_mps,
        )

        track.position = Point2D(new_north, new_east)
        track.velocity_north_mps = velocity_north
        track.velocity_east_mps = velocity_east
        track.covariance = fusion.covariance
        track.hits += 1
        track.misses = 0
        track.last_update_s = scan_time
        track.last_rms_residual_rad = fusion.rms_residual_rad
        track.sensor_ids = tuple(sorted(sample.sensor_id for sample in fusion.samples))

        just_confirmed = False
        if not track.confirmed_once and track.hits >= self._config.confirm_hits:
            track.confirmed_once = True
            track.state = TrackState.CONFIRMED
            just_confirmed = True
        else:
            track.state = TrackState.CONFIRMED if track.confirmed_once else TrackState.TENTATIVE

        if just_confirmed:
            events.append(TrackEvent(kind="confirmed", track=track.snapshot()))
        elif previous_state is TrackState.COASTING:
            events.append(TrackEvent(kind="reacquired", track=track.snapshot()))
        else:
            events.append(TrackEvent(kind="updated", track=track.snapshot()))

    def _apply_miss(self, track: _Track, events: list[TrackEvent], *, reason: str) -> None:
        track.misses += 1
        if track.state is TrackState.TENTATIVE:
            if track.misses > self._config.tentative_max_misses:
                lost_snapshot = track.snapshot(state=TrackState.LOST)
                events.append(TrackEvent(kind="lost", track=lost_snapshot, reason=reason))
                self._tracks.pop(track.track_id, None)
            return

        if track.misses >= self._config.lost_after_misses:
            lost_snapshot = track.snapshot(state=TrackState.LOST)
            events.append(TrackEvent(kind="lost", track=lost_snapshot, reason=reason))
            self._tracks.pop(track.track_id, None)
            return

        was_coasting = track.state is TrackState.COASTING
        track.state = TrackState.COASTING
        if not was_coasting:
            events.append(TrackEvent(kind="coasting", track=track.snapshot(), reason=reason))

    def _create_track(self, fusion: FusionResult, scan_time: float) -> _Track:
        track_id = f"T{self._next_id:04d}"
        self._next_id += 1
        confirmed = self._config.confirm_hits <= 1
        return _Track(
            track_id=track_id,
            state=TrackState.CONFIRMED if confirmed else TrackState.TENTATIVE,
            position=fusion.position,
            velocity_north_mps=0.0,
            velocity_east_mps=0.0,
            covariance=fusion.covariance,
            hits=1,
            misses=0,
            confirmed_once=confirmed,
            first_seen_s=scan_time,
            last_update_s=scan_time,
            last_filter_s=scan_time,
            sensor_ids=tuple(sorted(sample.sensor_id for sample in fusion.samples)),
            last_rms_residual_rad=fusion.rms_residual_rad,
        )
