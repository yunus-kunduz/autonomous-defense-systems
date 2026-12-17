"""P7 mission, authority, adapters, and safety-boundary tests."""

from __future__ import annotations

from dataclasses import fields
from types import SimpleNamespace

import pytest

import mission_autonomy
from mission_autonomy import (
    AuthorityConfig,
    AuthorityManager,
    AutonomyInputs,
    FleetPeer,
    FleetReport,
    GroundResetRequest,
    MissionManager,
    OperatorCommand,
    P6StatusView,
    PayloadDisplayView,
    SensorResource,
    TaskItem,
    p6_status_view,
)


def _cmd(kind: str, time_s: float = 1.0, **overrides: object) -> OperatorCommand:
    values: dict[str, object] = {
        "command_id": f"CMD-{kind}-{time_s}",
        "kind": kind,
        "operator_id": "OP-01",
        "authenticated": True,
        "actions_count": 2,
        "elapsed_s": 1.0,
        "timestamp_s": time_s,
        "nonce": f"N-{kind}-{time_s}",
        "role": "OPERATOR",
    }
    values.update(overrides)
    return OperatorCommand(**values)  # type: ignore[arg-type]


def _mission() -> MissionManager:
    tasks = (
        TaskItem("TASK-B", 2, "CIVIL_SURVEY", "MISSION", ("CAMERA",)),
        TaskItem("TASK-A", 1, "CIVIL_RELAY", "MISSION", ("RELAY",)),
        TaskItem("TASK-C", 3, "CIVIL_IMAGERY", "MISSION", ("CAMERA",)),
        TaskItem("NON-CIVIL", 4, "EFFECTORS", "MISSION", ("CAMERA",)),
        TaskItem("TAKEOFF-TASK", 1, "CIVIL_SURVEY", "TAKEOFF", ("CAMERA",)),
    )
    resources = (
        SensorResource("CAM-1", "CAMERA"),
        SensorResource("REL-1", "RELAY"),
    )
    return MissionManager(tasks, resources)


def test_mission_priority_allocation_rotation_and_fleet_sharing() -> None:
    manager = _mission()
    status = manager.update(
        100.0, requested_phase="MISSION", failsafe_active=False, failsafe_action="NONE"
    )
    assert status.active_task_id == "TASK-A"
    assert status.task_priority_list == ("TASK-A", "TASK-B", "TASK-C")
    assert status.allocation_valid is True
    assert dict(status.sensor_allocation) == {"CAM-1": "UNALLOCATED", "REL-1": "TASK-A"}
    assert status.fleet_sharing_status == "UNAVAILABLE"
    assert status.standalone is True
    assert "FLEET_STANDALONE" in status.flags

    report = FleetReport(
        peers=(
            FleetPeer("PEER-1", "CIVIL_SURVEY", True, "NOMINAL"),
            FleetPeer("PEER-2", "CIVIL_RELAY", True, "DEGRADED"),
        ),
        source_valid=True,
        timestamp_s=100.0,
    )
    status = manager.update(
        100.5,
        requested_phase="MISSION",
        failsafe_active=False,
        failsafe_action="NONE",
        fleet_report=report,
    )
    assert status.fleet_sharing_status == "DEGRADED"
    assert status.standalone is False
    assert status.fleet_peer_ids == ("PEER-1", "PEER-2")
    assert "FLEET_SHARING_DEGRADED" in status.flags

    bad_report = FleetReport(
        peers=(
            FleetPeer("PEER-1", "CIVIL_SURVEY", True, "NOMINAL"),
            FleetPeer("PEER-EFFECTOR", "EFFECTORS", True, "NOMINAL"),
        ),
        source_valid=True,
    )
    status = manager.update(
        101.0,
        requested_phase="MISSION",
        failsafe_active=False,
        failsafe_action="NONE",
        fleet_report=bad_report,
    )
    assert status.fleet_sharing_status == "DEGRADED"
    assert status.fleet_peer_ids == ("PEER-1",)
    assert "SHARING_KIND_REJECTED:PEER-EFFECTOR" in status.flags

    only_bad = FleetReport(
        peers=(FleetPeer("PEER-EFFECTOR", "EFFECTORS", True, "NOMINAL"),),
        source_valid=True,
    )
    status = manager.update(
        101.5,
        requested_phase="MISSION",
        failsafe_active=False,
        failsafe_action="NONE",
        fleet_report=only_bad,
    )
    assert status.fleet_sharing_status == "UNAVAILABLE"
    assert status.standalone is True
    assert status.fleet_peer_ids == ()

    status = manager.update(
        102.0,
        requested_phase="MISSION",
        failsafe_active=False,
        failsafe_action="NONE",
        fleet_report=FleetReport(source_valid=False),
    )
    assert status.standalone is True
    assert "FLEET_STANDALONE" in status.flags

    manager.rotate_tasks(102.5, "MISSION")
    rotated = manager.update(
        103.0, requested_phase="MISSION", failsafe_active=False, failsafe_action="NONE"
    )
    assert rotated.active_task_id == "TASK-B"
    assert rotated.task_priority_list == ("TASK-B", "TASK-C", "TASK-A")
    assert manager.tasks[1].task_id == "TASK-A"
    assert manager.tasks[1].priority == 3


def test_mission_excludes_non_civil_tasks_and_safety_overrides_phase() -> None:
    manager = _mission()
    status = manager.update(
        1.0, requested_phase="NOT_A_PHASE", failsafe_active=False, failsafe_action="NONE"
    )
    assert status.phase == "HOLD"
    assert "PHASE_INVALID" in status.flags

    status = manager.update(
        2.0, requested_phase="MISSION", failsafe_active=True, failsafe_action="RTB"
    )
    assert status.phase == "RTB"
    assert status.active_task_id == ""
    assert status.task_priority_list == ()
    assert "SAFETY_OVERRIDE" in status.flags
    assert "NON-CIVIL" not in status.task_priority_list

    status = manager.update(
        3.0, requested_phase="MISSION", failsafe_active=True, failsafe_action="DAA_AVOID"
    )
    assert status.phase == "MISSION"
    assert status.active_task_id == ""
    assert "MISSION_SUSPENDED_FOR_SAFETY" in status.flags

    with pytest.raises(ValueError):
        MissionManager(
            tasks=(TaskItem("DUP", 1), TaskItem("DUP", 2)),
            resources=(),
        )
    with pytest.raises(ValueError):
        MissionManager(
            tasks=(),
            resources=(SensorResource("R1", "CAMERA"), SensorResource("R1", "RELAY")),
        )


def test_authority_hitl_approval_deny_mismatch_and_expiry_fallback() -> None:
    manager = AuthorityManager(
        AuthorityConfig(initial_mode="HITL", countdown_s=2.0, default_action="RTB")
    )
    status = manager.update(AutonomyInputs(time_s=0.0), link_ok=True)
    assert status.state == "HITL_READY"
    assert status.holder == "OPERATOR"

    status = manager.update(
        AutonomyInputs(time_s=0.5),
        link_ok=True,
        command=_cmd("REQUEST_ACTION", 0.5, requested_action="RTB"),
    )
    assert status.state == "APPROVAL_PENDING"
    assert status.approval_id == "APR-0001"
    assert status.approval_action == "RTB"
    assert status.countdown_s == pytest.approx(2.0)
    assert manager.last_outcome is not None
    assert manager.last_outcome.requires_approval is True

    status = manager.update(
        AutonomyInputs(time_s=0.75),
        link_ok=True,
        command=_cmd("APPROVE", 0.75, approval_id="APR-9999"),
    )
    assert status.state == "APPROVAL_PENDING"
    assert manager.last_outcome is not None
    assert manager.last_outcome.accepted is False
    assert manager.last_outcome.reason == "APPROVAL_ID_MISMATCH"

    status = manager.update(
        AutonomyInputs(time_s=1.0),
        link_ok=True,
        command=_cmd("DENY", 1.0, approval_id="APR-0001"),
    )
    assert status.state == "HITL_READY"
    assert status.executed_action is None
    assert manager.last_outcome is not None
    assert manager.last_outcome.accepted is True
    assert manager.last_outcome.reason == "APPROVAL_DENIED"

    manager.update(
        AutonomyInputs(time_s=2.0),
        link_ok=True,
        command=_cmd("REQUEST_ACTION", 2.0, requested_action="RTB"),
    )
    status = manager.update(
        AutonomyInputs(time_s=4.0, recovery_site_available=False),
        link_ok=True,
    )
    assert status.state == "HITL_READY"
    assert status.executed_action == "HOLD"
    assert "COUNTDOWN_EXPIRED" in status.flags
    assert "DEFAULT_ACTION_SITE_INVALID_FALLBACK_HOLD" in status.flags

    status = manager.update(
        AutonomyInputs(time_s=4.5),
        link_ok=True,
        command=_cmd("REQUEST_ACTION", 4.5, requested_action="DIVERT"),
    )
    assert status.state == "APPROVAL_PENDING"
    status = manager.update(
        AutonomyInputs(time_s=6.5, recovery_site_available=True, recovery_site_id="HOME-PAD"),
        link_ok=True,
    )
    assert status.executed_action == "RTB"
    assert "COUNTDOWN_EXPIRED" in status.flags


def test_authority_approve_hotl_takeover_reclaim_invalid_and_latch() -> None:
    manager = AuthorityManager(
        AuthorityConfig(initial_mode="HOTL", countdown_s=5.0, default_action="HOLD")
    )
    status = manager.update(AutonomyInputs(time_s=0.0), link_ok=True)
    assert status.state == "HOTL_ACTIVE"
    status = manager.update(
        AutonomyInputs(time_s=0.5),
        link_ok=True,
        command=_cmd("REQUEST_ACTION", 0.5, requested_action="RTB"),
    )
    assert status.state == "HOTL_ACTIVE"
    assert status.executed_action == "RTB"
    assert manager.last_outcome is not None
    assert manager.last_outcome.accepted is True
    assert manager.last_outcome.requires_approval is False

    status = manager.update(
        AutonomyInputs(time_s=1.0),
        link_ok=True,
        command=_cmd("TAKEOVER", 1.0),
    )
    assert status.state == "MANUAL_TAKEOVER"
    assert status.mode == "MANUAL_TAKEOVER"
    assert status.level == "MANUAL"
    status = manager.update(
        AutonomyInputs(time_s=1.5),
        link_ok=True,
        command=_cmd("REQUEST_ACTION", 1.5, requested_action="RTB"),
    )
    assert manager.last_outcome is not None
    assert manager.last_outcome.reason == "INVALID_STATE_FOR_COMMAND"

    status = manager.update(
        AutonomyInputs(time_s=2.0),
        link_ok=True,
        command=_cmd("RECLAIM", 2.0, requested_action="HOTL"),
    )
    assert status.state == "HOTL_ACTIVE"
    assert status.transfer_state == "GRANTED"

    status = manager.update(
        AutonomyInputs(time_s=2.5),
        link_ok=False,
        command=_cmd("SET_MODE", 2.5, requested_action="HITL"),
    )
    assert status.state == "HOTL_ACTIVE"
    assert manager.last_outcome is not None
    assert manager.last_outcome.reason == "DATALINK_INVALID"

    status = manager.update(AutonomyInputs(time_s=3.0, authority_valid=False), link_ok=True)
    assert status.state == "INVALID_SAFE"
    assert status.holder == "NONE"
    status = manager.update(AutonomyInputs(time_s=3.5, authority_valid=True), link_ok=True)
    assert status.state == "INVALID_SAFE"

    status = manager.update(
        AutonomyInputs(time_s=4.0),
        link_ok=True,
        command=_cmd("TAKEOVER", 4.0),
    )
    assert status.state == "MANUAL_TAKEOVER"

    status = manager.update(AutonomyInputs(time_s=4.5), link_ok=True, failsafe_action="TERMINATE")
    assert status.state == "TERMINATED_LATCHED"
    bad_reset = GroundResetRequest("RESET-1", "OP-01", "OPERATOR", True, False, 5.0)
    status = manager.update(AutonomyInputs(time_s=5.0, ground_reset=bad_reset), link_ok=True)
    assert status.state == "TERMINATED_LATCHED"
    assert "GROUND_RESET_REJECTED" in status.flags
    good_reset = GroundResetRequest("RESET-2", "OP-01", "OPERATOR", True, True, 5.5)
    status = manager.update(AutonomyInputs(time_s=5.5, ground_reset=good_reset), link_ok=True)
    assert status.state == "INIT"
    assert "GROUND_RESET_AUTHORIZED" in status.flags


def test_authority_invalid_autonomy_level_at_init() -> None:
    manager = AuthorityManager()
    status = manager.update(AutonomyInputs(time_s=0.0, autonomy_level="INVALID"), link_ok=True)
    assert status.state == "INVALID_SAFE"
    with pytest.raises(ValueError):
        AuthorityConfig(initial_mode="BAD")
    with pytest.raises(ValueError):
        AuthorityConfig(default_action="RTB_BAD")
    with pytest.raises(ValueError):
        AuthorityConfig(countdown_s=0.0)


def test_p6_adapter_is_fail_closed_and_preserves_read_only_fields() -> None:
    missing = p6_status_view(None)
    assert missing.valid is False
    assert missing.action == "INVALID"
    assert "P6_STATUS_MISSING" in missing.flags

    malformed = p6_status_view(object())
    assert malformed.valid is False
    assert "P6_STATUS_ADAPTER_ERROR" in malformed.flags

    class RejectCargoRelease:
        valid = True
        action = "TRACK_ROUTE"
        priority = "MISSION"
        envelope = SimpleNamespace(active=False)
        energy = SimpleNamespace(status="NOMINAL", action="NONE", margin_m=900.0)
        geofence = SimpleNamespace(status="INSIDE")
        daa = SimpleNamespace(alert="CLEAR", action="NONE", min_separation_m=None)
        transition = SimpleNamespace(state="HOVER", abort=False)
        landing = SimpleNamespace(
            decision="GO_AROUND", precision_lock=False, go_around=False, divert=False
        )
        replan_required = False
        flags = ("OK",)
        cargo_release: object

        @property
        def cargo_release_requested(self) -> bool:
            raise AssertionError("P7 adapter must not read cargo release state")

    view = p6_status_view(RejectCargoRelease())
    assert view.valid is True
    assert view.action == "TRACK_ROUTE"
    assert view.energy_margin_m == pytest.approx(900.0)
    assert view.landing_decision == "GO_AROUND"
    assert view.landing_go_around is True
    assert view.flags == ("OK",)
    assert not hasattr(view, "cargo_release")

    broken_numeric = SimpleNamespace(
        valid=True,
        action="TRACK_ROUTE",
        priority="MISSION",
        envelope=SimpleNamespace(active=False),
        energy=SimpleNamespace(status="NOMINAL", action="NONE", margin_m=float("nan")),
        geofence=SimpleNamespace(status="INSIDE"),
        daa=SimpleNamespace(alert="CLEAR", action="NONE", min_separation_m=None),
        transition=SimpleNamespace(state="HOVER", abort=False),
        landing=SimpleNamespace(
            decision="NONE", precision_lock=False, go_around=False, divert=False
        ),
        replan_required=False,
        flags=(),
    )
    invalid = p6_status_view(broken_numeric)
    assert invalid.valid is False
    assert "P6_STATUS_ADAPTER_ERROR" in invalid.flags

    with pytest.raises(ValueError):
        PayloadDisplayView(monitor_only=False)


def test_p7_public_surface_contains_no_cargo_release_weapon_or_targeting_command() -> None:
    forbidden = (
        "release",
        "weapon",
        "effector",
        "fire",
        "target",
        "munition",
        "strike",
        "engage",
    )
    export_names = {name.lower() for name in mission_autonomy.__all__}
    for token in forbidden:
        assert all(token not in name for name in export_names)
    for attr in ("release_cargo", "cargo_release", "fire_effector", "target_hostile"):
        assert not hasattr(mission_autonomy, attr)

    dataclasses = (
        P6StatusView,
        AutonomyInputs,
        PayloadDisplayView,
        TaskItem,
        SensorResource,
        FleetPeer,
        FleetReport,
        OperatorCommand,
        GroundResetRequest,
    )
    for cls in dataclasses:
        for item in fields(cls):
            lowered = item.name.lower()
            assert "release" not in lowered
            assert "weapon" not in lowered
            assert "effector" not in lowered
            assert "fire" not in lowered
            assert "target" not in lowered

    payload = PayloadDisplayView()
    assert payload.monitor_only is True
    assert "release" not in payload.as_dict()
    assert "cargo_release" not in payload.as_dict()
