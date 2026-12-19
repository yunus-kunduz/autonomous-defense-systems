from __future__ import annotations

import math

import pytest
from patrol_ugv.core import (
    CircleGeofence,
    DriveConfig,
    InvalidTransition,
    MissionState,
    ObstacleConfig,
    ObstacleGuard,
    PatrolConfig,
    PatrolRoute,
    PatrolStateMachine,
    Point2D,
    Pose,
    RangeSample,
    SafetyConfig,
    SafetyDecision,
    SafetyTelemetry,
    VelocityCommand,
    Waypoint,
    WheelSpeeds,
    clamp,
    distance_between,
    evaluate_safety,
    integrate_pose,
    mix_velocity,
    patrol_command,
    stop_command,
    twist_from_wheels,
    wheel_rpm,
    wrap_angle,
)

# --- kinematics -----------------------------------------------------------------


def test_drive_config_rejects_invalid_values() -> None:
    with pytest.raises(ValueError):
        DriveConfig(wheel_base_m=0.0)
    with pytest.raises(ValueError):
        DriveConfig(wheel_radius_m=-0.1)
    with pytest.raises(ValueError):
        DriveConfig(max_wheel_speed_mps=math.inf)
    with pytest.raises(ValueError):
        DriveConfig(max_wheel_speed_mps=0.0)
    with pytest.raises(ValueError):
        DriveConfig(wheel_base_m=math.nan)


def test_points_and_poses_require_finite_values() -> None:
    with pytest.raises(ValueError):
        Point2D(math.nan, 0.0)
    with pytest.raises(ValueError):
        Point2D(0.0, math.inf)
    with pytest.raises(ValueError):
        Pose(0.0, 0.0, math.nan)
    with pytest.raises(ValueError):
        Pose(math.inf, 0.0)
    assert Pose(1.0, 2.0).point == Point2D(1.0, 2.0)


def test_clamp_and_wrap_angle() -> None:
    assert clamp(2.0, -1.0, 1.0) == 1.0
    assert clamp(-2.0, -1.0, 1.0) == -1.0
    assert clamp(0.5, -1.0, 1.0) == 0.5
    with pytest.raises(ValueError):
        clamp(math.nan, -1.0, 1.0)
    with pytest.raises(ValueError):
        clamp(0.0, 1.0, -1.0)

    assert wrap_angle(0.0) == 0.0
    assert wrap_angle(math.pi) == -math.pi
    assert wrap_angle(-math.pi) == -math.pi
    assert wrap_angle(3.0 * math.pi) == -math.pi
    assert math.isclose(wrap_angle(3.0 * math.pi / 2.0), -math.pi / 2.0)
    with pytest.raises(ValueError):
        wrap_angle(math.inf)


def test_mix_velocity_straight_turn_and_clamp() -> None:
    config = DriveConfig(wheel_base_m=0.4, wheel_radius_m=0.1, max_wheel_speed_mps=0.6)

    straight = mix_velocity(0.5, 0.0, config)
    assert straight == WheelSpeeds(0.5, 0.5)
    assert straight.is_zero is False

    turn = mix_velocity(0.5, 1.0, config)
    assert turn.left_mps == pytest.approx(0.3)
    assert turn.right_mps == pytest.approx(0.6)
    assert turn.right_mps == 0.6

    reverse = mix_velocity(-0.2, 0.0, config)
    assert reverse == WheelSpeeds(-0.2, -0.2)

    with pytest.raises(ValueError):
        mix_velocity(math.nan, 0.0, config)
    with pytest.raises(ValueError):
        mix_velocity(0.0, math.inf, config)
    assert WheelSpeeds(0.0, 0.0).is_zero is True
    with pytest.raises(ValueError):
        WheelSpeeds(math.nan, 0.0)


def test_twist_from_wheels_and_wheel_rpm() -> None:
    config = DriveConfig(wheel_base_m=0.4, wheel_radius_m=0.1, max_wheel_speed_mps=1.0)

    linear, angular = twist_from_wheels(0.2, 0.6, config)
    assert linear == pytest.approx(0.4)
    assert angular == pytest.approx(1.0)
    assert wheel_rpm(WheelSpeeds(0.2, -0.2), config) == pytest.approx(
        (0.2 * 60.0 / (2.0 * math.pi * 0.1), -0.2 * 60.0 / (2.0 * math.pi * 0.1))
    )
    with pytest.raises(ValueError):
        twist_from_wheels(math.nan, 0.0, config)
    with pytest.raises(ValueError):
        twist_from_wheels(0.0, math.inf, config)


def test_integrate_pose_straight_turn_and_wrap() -> None:
    config = DriveConfig(wheel_base_m=0.4, wheel_radius_m=0.1, max_wheel_speed_mps=1.0)

    straight = integrate_pose(Pose(0.0, 0.0, 0.0), 0.4, 0.4, config, 1.0)
    assert straight.north_m == pytest.approx(0.4)
    assert straight.east_m == pytest.approx(0.0)
    assert straight.yaw_rad == pytest.approx(0.0)

    # A faster right wheel is a left (counter-clockwise) turn: the compass heading
    # decreases and the path curves toward west.
    arc = integrate_pose(Pose(0.0, 0.0, 0.0), 0.2, 0.6, config, 1.0)
    assert arc.yaw_rad == pytest.approx(-1.0)
    assert arc.north_m == pytest.approx(0.4 * math.cos(0.5))
    assert arc.east_m == pytest.approx(-0.4 * math.sin(0.5))

    wrapped = integrate_pose(Pose(0.0, 0.0, -math.pi + 0.1), 0.0, 0.4, config, 1.0)
    assert wrapped.yaw_rad == pytest.approx(math.pi - 0.9)

    with pytest.raises(ValueError):
        integrate_pose(Pose(0.0, 0.0), 0.0, 0.0, config, 0.0)
    with pytest.raises(ValueError):
        integrate_pose(Pose(0.0, 0.0), 0.0, 0.0, config, math.nan)

    assert distance_between(Point2D(0.0, 0.0), Point2D(3.0, 4.0)) == pytest.approx(5.0)


def test_left_turn_is_positive_angular_and_decreases_compass_heading() -> None:
    config = DriveConfig(wheel_base_m=0.4, wheel_radius_m=0.1, max_wheel_speed_mps=1.0)

    wheels = mix_velocity(0.0, 1.0, config)
    assert wheels.left_mps == pytest.approx(-0.2)
    assert wheels.right_mps == pytest.approx(0.2)

    linear, angular = twist_from_wheels(wheels.left_mps, wheels.right_mps, config)
    assert linear == pytest.approx(0.0)
    assert angular == pytest.approx(1.0)

    turned = integrate_pose(Pose(0.0, 0.0, 0.0), wheels.left_mps, wheels.right_mps, config, 0.5)
    assert turned.yaw_rad == pytest.approx(-0.5)
    assert turned.north_m == pytest.approx(0.0)
    assert turned.east_m == pytest.approx(0.0)


# --- guidance -------------------------------------------------------------------


def test_patrol_config_and_velocity_command_validate() -> None:
    for field in ("max_linear_mps", "max_angular_rad_s", "heading_gain", "slowdown_radius_m"):
        with pytest.raises(ValueError):
            PatrolConfig(**{field: 0.0})
        with pytest.raises(ValueError):
            PatrolConfig(**{field: math.nan})

    with pytest.raises(ValueError):
        VelocityCommand(math.nan, 0.0)
    with pytest.raises(ValueError):
        VelocityCommand(0.0, math.inf)
    command = stop_command()
    assert command.is_zero is True
    assert VelocityCommand(0.1, 0.0).is_zero is False


def test_patrol_command_alignment_slowdown_and_rotation() -> None:
    config = PatrolConfig(
        max_linear_mps=0.5,
        max_angular_rad_s=1.2,
        heading_gain=2.0,
        slowdown_radius_m=1.5,
    )

    assert patrol_command(Pose(0.0, 0.0, 0.0), Point2D(0.1, 0.0), 0.2, config) == stop_command()

    forward = patrol_command(Pose(0.0, 0.0, 0.0), Point2D(3.0, 0.0), 0.2, config)
    assert forward.linear_mps == pytest.approx(0.5)
    assert forward.angular_rad_s == pytest.approx(0.0)

    slow = patrol_command(Pose(0.0, 0.0, 0.0), Point2D(0.75, 0.0), 0.2, config)
    assert slow.linear_mps == pytest.approx(0.25)

    # Positive angular is counter-clockwise, so a target to the right commands a
    # negative rate and a target to the left commands a positive rate.
    right = patrol_command(Pose(0.0, 0.0, 0.0), Point2D(0.0, 3.0), 0.2, config)
    assert right.linear_mps == 0.0
    assert right.angular_rad_s == pytest.approx(-1.2)

    left = patrol_command(Pose(0.0, 0.0, 0.0), Point2D(0.0, -3.0), 0.2, config)
    assert left.linear_mps == 0.0
    assert left.angular_rad_s == pytest.approx(1.2)

    behind = patrol_command(Pose(0.0, 0.0, 0.0), Point2D(-3.0, 0.0), 0.2, config)
    assert behind.linear_mps == 0.0
    assert behind.angular_rad_s == pytest.approx(-1.2)

    with pytest.raises(ValueError):
        patrol_command(Pose(0.0, 0.0), Point2D(1.0, 0.0), 0.0, config)
    with pytest.raises(ValueError):
        patrol_command(Pose(0.0, 0.0), Point2D(1.0, 0.0), math.nan, config)


# --- route ----------------------------------------------------------------------


def test_waypoint_and_route_validation() -> None:
    with pytest.raises(ValueError):
        Waypoint(math.nan, 0.0)
    with pytest.raises(ValueError):
        Waypoint(0.0, math.inf)
    with pytest.raises(ValueError):
        Waypoint(0.0, 0.0, tolerance_m=0.0)
    with pytest.raises(ValueError):
        Waypoint(0.0, 0.0, dwell_s=-0.1)
    with pytest.raises(ValueError):
        Waypoint(0.0, 0.0, dwell_s=math.nan)
    with pytest.raises(ValueError):
        PatrolRoute(waypoints=())


def test_route_progress_dwell_and_reset() -> None:
    route = PatrolRoute(
        waypoints=(
            Waypoint(1.0, 0.0, tolerance_m=0.2, dwell_s=0.2),
            Waypoint(1.0, 1.0, tolerance_m=0.2),
        )
    )
    assert route.home == Point2D(0.0, 0.0)
    assert route.index == 0
    assert route.remaining == 2
    assert route.complete is False
    assert route.current == Waypoint(1.0, 0.0, tolerance_m=0.2, dwell_s=0.2)
    assert route.waypoints[1].east_m == 1.0

    assert route.update(Pose(0.0, 0.0, 0.0), 0.5) is False
    assert route.index == 0
    assert route.update(Pose(0.9, 0.0, 0.0), 0.1) is False
    assert route.index == 0
    assert route.update(Pose(0.9, 0.0, 0.0), 0.1) is False
    assert route.index == 1
    assert route.remaining == 1
    assert route.current == Waypoint(1.0, 1.0, tolerance_m=0.2)
    assert route.update(Pose(1.0, 1.0, 0.0), 0.0) is True
    assert route.complete is True
    assert route.current is None
    assert route.remaining == 0
    assert route.update(Pose(0.0, 0.0, 0.0), 0.1) is True

    route.reset()
    assert route.index == 0
    assert route.complete is False
    assert route.current is not None

    with pytest.raises(ValueError):
        route.update(Pose(0.0, 0.0, 0.0), -0.1)
    with pytest.raises(ValueError):
        route.update(Pose(0.0, 0.0, 0.0), math.nan)

    custom = PatrolRoute((Waypoint(0.0, 0.0),), home=Point2D(2.0, 3.0))
    assert custom.home == Point2D(2.0, 3.0)


# --- geofence -------------------------------------------------------------------


def test_circle_geofence_contains_boundary_and_clamps() -> None:
    with pytest.raises(ValueError):
        CircleGeofence(center_north_m=math.nan)
    with pytest.raises(ValueError):
        CircleGeofence(center_east_m=math.inf)
    with pytest.raises(ValueError):
        CircleGeofence(radius_m=0.0)
    with pytest.raises(ValueError):
        CircleGeofence(radius_m=math.nan)

    fence = CircleGeofence(center_north_m=1.0, center_east_m=2.0, radius_m=5.0)
    assert fence.center == Point2D(1.0, 2.0)
    assert fence.contains(Point2D(1.0, 2.0)) is True
    assert fence.contains(Point2D(6.0, 2.0)) is True
    assert fence.contains(Point2D(6.1, 2.0)) is False
    assert fence.distance_to_boundary(Point2D(1.0, 2.0)) == pytest.approx(5.0)
    assert fence.distance_to_boundary(Point2D(7.0, 2.0)) == pytest.approx(-1.0)

    inside = Point2D(2.0, 3.0)
    assert fence.clamp(inside) == inside
    clamped = fence.clamp(Point2D(7.0, 2.0))
    assert clamped == Point2D(6.0, 2.0)
    assert fence.contains(clamped) is True


# --- obstacle -------------------------------------------------------------------


def test_obstacle_config_and_range_validation() -> None:
    for field in ("stop_distance_m", "clear_distance_m", "stale_after_s"):
        with pytest.raises(ValueError):
            ObstacleConfig(**{field: 0.0})
        with pytest.raises(ValueError):
            ObstacleConfig(**{field: math.inf})
    with pytest.raises(ValueError):
        ObstacleConfig(stop_distance_m=1.0, clear_distance_m=0.9)
    with pytest.raises(ValueError):
        RangeSample(math.nan, 0.0)
    with pytest.raises(ValueError):
        RangeSample(-0.1, 0.0)
    with pytest.raises(ValueError):
        RangeSample(1.0, math.inf)


def test_obstacle_guard_is_fail_safe_and_hysteretic() -> None:
    guard = ObstacleGuard(
        ObstacleConfig(stop_distance_m=0.8, clear_distance_m=1.2, stale_after_s=0.4)
    )
    assert guard.blocked is True
    assert guard.reason == "range-missing"

    assert guard.update(None, 0.0) is True
    assert guard.reason == "range-missing"

    assert guard.update(RangeSample(2.0, 0.0), math.nan) is True
    assert guard.reason == "clock-invalid"

    assert guard.update(RangeSample(2.0, 0.5), 0.0) is True
    assert guard.reason == "range-timestamp-in-future"

    assert guard.update(RangeSample(2.0, 0.0), 0.41) is True
    assert guard.reason == "range-stale"

    assert guard.update(RangeSample(1.5, 0.1), 0.2) is False
    assert guard.reason == "clear"
    assert guard.blocked is False

    assert guard.update(RangeSample(1.0, 0.2), 0.3) is False
    assert guard.reason == "clear"

    assert guard.update(RangeSample(0.8, 0.3), 0.4) is True
    assert guard.reason == "obstacle-stop"

    assert guard.update(RangeSample(1.0, 0.4), 0.5) is True
    assert guard.reason == "obstacle-stop"

    assert guard.update(RangeSample(1.2, 0.5), 0.6) is False
    assert guard.reason == "clear"

    guard.reset()
    assert guard.blocked is True
    assert guard.reason == "range-missing"


# --- safety ---------------------------------------------------------------------


def test_safety_telemetry_and_config_validation() -> None:
    valid = dict(north_m=0.0, east_m=0.0, yaw_rad=0.0, battery_v=12.0, tilt_rad=0.0)
    for field in ("timestamp_s", "north_m", "east_m", "yaw_rad", "battery_v", "tilt_rad"):
        with pytest.raises(ValueError):
            SafetyTelemetry(**{**valid, "timestamp_s": 0.0, field: math.nan})
    with pytest.raises(ValueError):
        SafetyTelemetry(timestamp_s=0.0, **{**valid, "battery_v": -1.0})
    with pytest.raises(ValueError):
        SafetyTelemetry(timestamp_s=0.0, **{**valid, "tilt_rad": -0.1})
    assert SafetyTelemetry(timestamp_s=0.0, **valid).point == Point2D(0.0, 0.0)

    for field in ("min_battery_v", "max_tilt_rad", "stale_after_s"):
        with pytest.raises(ValueError):
            SafetyConfig(**{field: 0.0})
        with pytest.raises(ValueError):
            SafetyConfig(**{field: math.inf})


def test_evaluate_safety_all_stop_reasons_and_ok() -> None:
    config = SafetyConfig(min_battery_v=11.1, max_tilt_rad=0.5, stale_after_s=0.5)
    fence = CircleGeofence(center_north_m=0.0, center_east_m=0.0, radius_m=10.0)
    telemetry = SafetyTelemetry(
        timestamp_s=1.0,
        north_m=1.0,
        east_m=1.0,
        yaw_rad=0.0,
        battery_v=12.0,
        tilt_rad=0.1,
    )

    def evaluate(
        sample: SafetyTelemetry | None,
        now: float = 1.1,
        *,
        obstacle_reason: str | None = None,
    ) -> SafetyDecision:
        return evaluate_safety(
            sample,
            now_s=now,
            geofence=fence,
            obstacle_reason=obstacle_reason,
            config=config,
        )

    assert evaluate(telemetry).safe is True
    assert evaluate(telemetry).reason == "ok"
    assert evaluate(None).reason == "telemetry-missing"
    assert evaluate(telemetry, now=math.nan).reason == "clock-invalid"
    assert evaluate(telemetry, now=0.9).reason == "telemetry-timestamp-in-future"
    assert evaluate(telemetry, now=1.51).reason == "telemetry-stale"
    assert evaluate(telemetry, obstacle_reason="obstacle-stop").reason == "obstacle-stop"

    low_battery = SafetyTelemetry(1.0, 1.0, 1.0, 0.0, 10.0, 0.0)
    assert evaluate(low_battery).reason == "battery-low"

    high_tilt = SafetyTelemetry(1.0, 1.0, 1.0, 0.0, 12.0, 0.9)
    assert evaluate(high_tilt).reason == "tilt-limit"

    outside = SafetyTelemetry(1.0, 20.0, 0.0, 0.0, 12.0, 0.0)
    assert evaluate(outside).reason == "geofence-breach"

    # Multiple faults report in the documented deterministic order.
    combined = SafetyTelemetry(1.0, 20.0, 0.0, 0.0, 10.0, 0.9)
    assert evaluate(combined).reason == "battery-low"


# --- mission --------------------------------------------------------------------


def test_mission_transition_graph_and_safe_fault_reset() -> None:
    machine = PatrolStateMachine()
    assert machine.state is MissionState.INIT
    assert machine.can_transition(MissionState.IDLE) is True
    assert machine.can_transition(MissionState.PATROL) is False

    assert machine.transition(MissionState.IDLE) is MissionState.IDLE
    assert machine.transition(MissionState.PATROL) is MissionState.PATROL
    assert machine.transition(MissionState.RETURN) is MissionState.RETURN
    assert machine.transition(MissionState.IDLE) is MissionState.IDLE
    with pytest.raises(InvalidTransition):
        machine.transition(MissionState.RETURN)

    assert machine.safe() is MissionState.SAFE
    assert machine.safe() is MissionState.SAFE
    assert machine.reset() is MissionState.INIT

    assert machine.fault() is MissionState.FAULT
    assert machine.fault() is MissionState.FAULT
    assert machine.safe() is MissionState.FAULT
    assert machine.reset() is MissionState.INIT

    machine.transition(MissionState.IDLE)
    machine.safe()
    assert machine.fault() is MissionState.FAULT

    machine.reset()
    with pytest.raises(InvalidTransition):
        machine.reset()
    with pytest.raises(InvalidTransition):
        machine.transition(MissionState.PATROL)


def test_mission_transition_coerces_valid_targets_and_rejects_non_enums() -> None:
    machine = PatrolStateMachine()
    assert machine.transition("IDLE") is MissionState.IDLE  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        machine.transition(42)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        machine.transition(None)  # type: ignore[arg-type]
