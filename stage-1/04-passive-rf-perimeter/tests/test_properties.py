from __future__ import annotations

import math

from hypothesis import given, settings
from hypothesis import strategies as st
from rf_perimeter.core import (
    BearingSample,
    Point2D,
    SensorNode,
    angular_difference,
    bearing_between,
    distance_between,
    fuse_bearings,
    wrap_angle,
)

finite = st.floats(min_value=-1e5, max_value=1e5, allow_nan=False, allow_infinity=False)
small = st.floats(min_value=-3.0, max_value=3.0, allow_nan=False, allow_infinity=False)


@given(finite)
@settings(max_examples=200)
def test_wrap_angle_is_half_open(angle: float) -> None:
    wrapped = wrap_angle(angle)
    assert -math.pi <= wrapped < math.pi
    assert math.isclose(angular_difference(angle, wrapped), 0.0, abs_tol=1e-9)


@given(finite, finite, finite, finite)
@settings(max_examples=150)
def test_bearing_round_trip_and_distance_are_symmetric(
    north_a: float, east_a: float, north_b: float, east_b: float
) -> None:
    first = Point2D(north_a, east_a)
    second = Point2D(north_b, east_b)
    if distance_between(first, second) < 1e-6:
        return
    bearing = bearing_between(first, second)
    reverse = bearing_between(second, first)
    assert -math.pi <= bearing < math.pi
    assert abs(abs(angular_difference(bearing, reverse)) - math.pi) < 1e-9
    assert distance_between(first, second) == distance_between(second, first)
    # A point placed along the measured bearing stays on the same ray.
    distance = distance_between(first, second)
    projected = Point2D(
        first.north_m + distance * math.cos(bearing),
        first.east_m + distance * math.sin(bearing),
    )
    assert distance_between(projected, second) < 1e-5 * max(1.0, distance)


@given(small, small, st.floats(min_value=0.005, max_value=0.05, allow_nan=False))
@settings(max_examples=100)
def test_exact_bearing_fusion_recovers_target_within_geometry_limits(
    target_north: float, target_east: float, sigma: float
) -> None:
    target = Point2D(target_north, target_east)
    nodes = {
        "A": SensorNode("A", Point2D(-20.0, -15.0)),
        "B": SensorNode("B", Point2D(-20.0, 15.0)),
        "C": SensorNode("C", Point2D(20.0, 0.0)),
    }
    samples = tuple(
        BearingSample(
            node.sensor_id, bearing_between(node.position, target), 0.0, abs(sigma) + 0.01
        )
        for node in nodes.values()
    )
    result = fuse_bearings(samples, nodes)
    assert distance_between(result.position, target) < 1e-4
    assert result.rms_residual_rad < 1e-4
    assert result.covariance.max_std_m > 0.0
