from __future__ import annotations

import math

import pytest
from ibvs_uav.core.geometry import (
    FRAME_HEIGHT,
    FRAME_WIDTH,
    Projection,
    body_frame_offsets,
    project_target,
)
from ibvs_uav.core.guidance import (
    GuidanceConfig,
    clamp,
    is_terminal,
    scan_command,
    tracking_command,
)
from ibvs_uav.core.payload import PayloadPolicy, PayloadState
from ibvs_uav.core.state import (
    InvalidTransition,
    MissionState,
    MissionStateMachine,
)


def test_body_frame_offsets_identity() -> None:
    assert body_frame_offsets(70.0, 25.0, 0.0) == pytest.approx((70.0, 25.0))


def test_body_frame_offsets_quarter_turn() -> None:
    bx, by = body_frame_offsets(70.0, 25.0, math.pi / 2.0)
    assert (bx, by) == pytest.approx((25.0, -70.0))


def test_project_target_known_values() -> None:
    projection = project_target(70.0, 25.0, 25.0)

    assert projection is not None
    assert projection.u == pytest.approx(320.0 + (25.0 / 70.0) * 450.0)
    assert projection.v == pytest.approx(200.0 + (25.0 / 70.0) * 450.0)
    assert projection.size_px == 24
    assert projection.distance_m == pytest.approx(math.hypot(70.0, 25.0))
    assert projection.in_frame


def test_project_target_rejects_non_finite_and_behind() -> None:
    assert project_target(float("nan"), 10.0, 20.0) is None
    assert project_target(0.0, 10.0, 20.0) is None
    assert project_target(2.0, 10.0, 20.0) is None


def test_projection_frame_margin() -> None:
    assert Projection(40.0, 240.0, 20, 10.0).in_frame is False
    assert Projection(41.0, 240.0, 20, 10.0).in_frame is True
    assert Projection(FRAME_WIDTH - 41.0, 240.0, 20, 10.0).in_frame is True
    assert Projection(FRAME_WIDTH - 1.0, FRAME_HEIGHT - 1.0, 20, 10.0).in_frame is False


def test_clamp_and_invalid_bounds() -> None:
    assert clamp(5.0, 1.0, 3.0) == 3.0
    assert clamp(-5.0, 1.0, 3.0) == 1.0
    with pytest.raises(ValueError):
        clamp(1.0, 3.0, 1.0)


def test_tracking_command_from_pixel_errors() -> None:
    command = tracking_command(Projection(u=500.0, v=300.0, size_px=20, distance_m=20.0))

    assert command.vx_mps == pytest.approx(14.0)
    assert command.vy_mps == 0.0
    assert command.vz_mps == pytest.approx(5.2)
    assert command.yaw_rate_deg_s == pytest.approx(21.6)


def test_tracking_command_clamps_vertical_and_yaw_rates() -> None:
    config = GuidanceConfig()
    high = tracking_command(Projection(u=10_000.0, v=10_000.0, size_px=20, distance_m=20.0), config)
    low = tracking_command(
        Projection(u=-10_000.0, v=-10_000.0, size_px=20, distance_m=20.0), config
    )

    assert high.yaw_rate_deg_s == pytest.approx(config.max_yaw_rate_deg_s)
    assert high.vz_mps == pytest.approx(config.max_descent_mps)
    assert low.yaw_rate_deg_s == pytest.approx(-config.max_yaw_rate_deg_s)
    assert low.vz_mps == pytest.approx(config.min_descent_mps)


def test_tracking_command_falls_back_on_nonfinite_projection() -> None:
    config = GuidanceConfig()
    expected = scan_command(config)

    assert tracking_command(Projection(float("nan"), 240.0, 20, 20.0), config) == expected
    assert tracking_command(Projection(320.0, float("nan"), 20, 20.0), config) == expected
    assert tracking_command(Projection(320.0, 240.0, 20, float("nan")), config) == expected


def test_scan_and_terminal_conditions() -> None:
    config = GuidanceConfig()
    assert scan_command(config).vx_mps == pytest.approx(1.0)
    assert is_terminal(3.0, 100.0, config) is True
    assert is_terminal(20.0, 4.0, config) is True
    assert is_terminal(20.0, 100.0, config) is False


@pytest.mark.parametrize(
    ("altitude", "error", "has_target", "altitude_valid", "expected"),
    [
        (4.0, 0.0, True, True, PayloadState.ARMED),
        (4.0, 0.0, False, True, PayloadState.SAFE),
        (4.0, 0.0, True, False, PayloadState.SAFE),
        (6.0, 0.0, True, True, PayloadState.SAFE),
        (4.0, 80.0, True, True, PayloadState.SAFE),
        (4.0, 79.9, True, True, PayloadState.ARMED),
        (-1.0, 0.0, True, True, PayloadState.SAFE),
        (float("nan"), 0.0, True, True, PayloadState.SAFE),
        (4.0, float("nan"), True, True, PayloadState.SAFE),
    ],
)
def test_payload_policy(
    altitude: float,
    error: float,
    has_target: bool,
    altitude_valid: bool,
    expected: PayloadState,
) -> None:
    policy = PayloadPolicy(arm_altitude_m=5.0, center_tolerance_px=80.0)
    assert (
        policy.desired_state(
            altitude,
            error,
            has_target=has_target,
            altitude_valid=altitude_valid,
        )
        is expected
    )


def test_mission_state_machine_valid_path() -> None:
    machine = MissionStateMachine()
    machine.transition(MissionState.TAKEOFF)
    machine.transition(MissionState.SEARCH)
    machine.transition(MissionState.TRACK)
    machine.transition(MissionState.TERMINAL)
    machine.transition(MissionState.RTL)

    assert machine.state is MissionState.RTL


def test_mission_state_machine_rejects_invalid_transition() -> None:
    machine = MissionStateMachine(MissionState.SEARCH)

    with pytest.raises(InvalidTransition):
        machine.transition(MissionState.TAKEOFF)


def test_mission_state_machine_fault_and_reset() -> None:
    machine = MissionStateMachine(MissionState.TRACK)
    assert machine.fault() is MissionState.FAULT
    assert machine.fault() is MissionState.FAULT  # idempotent
    assert machine.transition(MissionState.RTL) is MissionState.RTL
    assert machine.reset() is MissionState.INIT
