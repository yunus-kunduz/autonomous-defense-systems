from __future__ import annotations

import math

from hypothesis import given, settings
from hypothesis import strategies as st
from patrol_ugv.core import (
    CircleGeofence,
    DriveConfig,
    PatrolConfig,
    Point2D,
    Pose,
    WheelSpeeds,
    distance_between,
    integrate_pose,
    mix_velocity,
    patrol_command,
    wrap_angle,
)

finite = st.floats(min_value=-1e6, max_value=1e6, allow_nan=False, allow_infinity=False)
small = st.floats(min_value=-3.0, max_value=3.0, allow_nan=False, allow_infinity=False)


@given(finite)
@settings(max_examples=200)
def test_wrap_angle_is_half_open(angle: float) -> None:
    wrapped = wrap_angle(angle)
    assert -math.pi <= wrapped < math.pi


@given(small, small, st.floats(min_value=0.1, max_value=2.0))
def test_mix_velocity_respects_wheel_speed_limit(
    linear: float, angular: float, max_speed: float
) -> None:
    config = DriveConfig(wheel_base_m=0.4, wheel_radius_m=0.1, max_wheel_speed_mps=max_speed)
    wheels = mix_velocity(linear, angular, config)
    assert abs(wheels.left_mps) <= max_speed
    assert abs(wheels.right_mps) <= max_speed


@given(
    small,
    small,
    st.floats(min_value=-0.6, max_value=0.6),
    st.floats(min_value=-0.6, max_value=0.6),
    st.floats(min_value=0.01, max_value=1.0),
)
def test_integrate_pose_moves_at_most_max_wheel_speed(
    north: float, east: float, left: float, right: float, dt_s: float
) -> None:
    config = DriveConfig(wheel_base_m=0.4, wheel_radius_m=0.1, max_wheel_speed_mps=0.6)
    start = Pose(north, east, 0.3)
    end = integrate_pose(start, left, right, config, dt_s)
    assert distance_between(start.point, end.point) <= 0.6 * dt_s + 1e-9


@given(small, small, small, small, st.floats(min_value=0.1, max_value=2.0))
def test_patrol_command_is_bounded(
    north: float, east: float, yaw: float, target_east: float, max_speed: float
) -> None:
    config = PatrolConfig(
        max_linear_mps=max_speed,
        max_angular_rad_s=1.2,
        heading_gain=2.0,
        slowdown_radius_m=1.5,
    )
    command = patrol_command(Pose(north, east, yaw), Point2D(north + 2.0, target_east), 0.2, config)
    assert 0.0 <= command.linear_mps <= max_speed
    assert abs(command.angular_rad_s) <= 1.2


@given(small, small, st.floats(min_value=0.5, max_value=100.0))
def test_geofence_clamp_is_always_inside(east: float, north: float, radius: float) -> None:
    fence = CircleGeofence(center_north_m=0.0, center_east_m=0.0, radius_m=radius)
    point = Point2D(north, east)
    clamped = fence.clamp(point)
    assert fence.contains(clamped)
    assert fence.distance_to_boundary(clamped) >= -1e-9


@given(small, small)
def test_zero_wheel_speed_never_moves(north: float, east: float) -> None:
    config = DriveConfig()
    start = Pose(north, east, 1.0)
    end = integrate_pose(start, 0.0, 0.0, config, 0.1)
    assert distance_between(start.point, end.point) == 0.0
    assert WheelSpeeds(0.0, 0.0).is_zero is True
