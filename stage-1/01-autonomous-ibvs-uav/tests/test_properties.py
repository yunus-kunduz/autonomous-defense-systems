from __future__ import annotations

import math

from hypothesis import given, settings
from hypothesis import strategies as st
from ibvs_uav.core import (
    GuidanceConfig,
    PayloadPolicy,
    PayloadState,
    Projection,
    body_frame_offsets,
    clamp,
    project_target,
    tracking_command,
)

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


@settings(max_examples=100, deadline=None)
@given(finite, finite, finite)
def test_clamp_always_stays_inside_bounds(a: float, b: float, value: float) -> None:
    low, high = sorted((a, b))

    result = clamp(value, low, high)

    assert low <= result <= high


@settings(max_examples=100, deadline=None)
@given(finite, finite, finite)
def test_body_frame_rotation_preserves_distance(dx: float, dy: float, yaw: float) -> None:
    bx, by = body_frame_offsets(dx, dy, yaw)

    expected = math.hypot(dx, dy)
    actual = math.hypot(bx, by)
    assert math.isclose(actual, expected, rel_tol=1e-9, abs_tol=1e-6)


@settings(max_examples=100, deadline=None)
@given(finite, finite, st.booleans(), st.booleans())
def test_payload_never_arms_without_target_or_valid_altitude(
    altitude: float,
    error_px: float,
    has_target: bool,
    altitude_valid: bool,
) -> None:
    policy = PayloadPolicy()

    state = policy.desired_state(
        altitude,
        error_px,
        has_target=has_target,
        altitude_valid=altitude_valid,
    )

    if not has_target or not altitude_valid:
        assert state is PayloadState.SAFE


@settings(max_examples=100, deadline=None)
@given(
    st.floats(
        min_value=-1_000_000.0,
        max_value=2.0,
        allow_nan=False,
        allow_infinity=False,
    ),
    finite,
    finite,
)
def test_projection_is_none_when_forward_is_too_small(
    forward: float,
    right: float,
    altitude: float,
) -> None:
    assert project_target(forward, right, altitude) is None


@settings(max_examples=100, deadline=None)
@given(
    st.floats(min_value=0.0, max_value=639.0, allow_nan=False),
    st.floats(min_value=0.0, max_value=479.0, allow_nan=False),
    st.integers(min_value=12, max_value=160),
    positive,
)
def test_guidance_commands_respect_configured_limits(
    u: float,
    v: float,
    size_px: int,
    distance: float,
) -> None:
    config = GuidanceConfig()
    projection = Projection(u=u, v=v, size_px=size_px, distance_m=distance)

    command = tracking_command(projection, config)

    assert config.min_descent_mps <= command.vz_mps <= config.max_descent_mps
    assert abs(command.yaw_rate_deg_s) <= config.max_yaw_rate_deg_s
    assert command.vx_mps == config.forward_speed_mps
