"""P7 link-health, failsafe arbitration, manual command policy, takeover and termination tests."""

from __future__ import annotations

import math

import pytest

from mission_autonomy import (
    FAILSAFE_PRIORITY,
    AutonomyInputs,
    FailsafeConfig,
    FailsafeInputs,
    FailsafeManager,
    GroundResetRequest,
    ManualConfig,
    ManualSafetyManager,
    OperatorCommand,
    P6StatusView,
)


def _cmd(kind: str, **overrides: object) -> OperatorCommand:
    values: dict[str, object] = {
        "command_id": f"CMD-{kind}",
        "kind": kind,
        "operator_id": "OP-01",
        "authenticated": True,
        "actions_count": 2,
        "elapsed_s": 1.0,
        "timestamp_s": 10.0,
        "nonce": "N-001",
        "role": "OPERATOR",
    }
    values.update(overrides)
    return OperatorCommand(**values)  # type: ignore[arg-type]


def test_link_health_formula_boundaries_and_invalid_inputs() -> None:
    manager = FailsafeManager()
    sample = manager.link_health(
        FailsafeInputs(
            time_s=0.0,
            datalink_age_s=1.5,
            datalink_packet_ok_rate=0.80,
            datalink_auth_ok_rate=0.90,
        )
    )
    assert sample.valid is True
    assert sample.age_score == pytest.approx(0.6)
    assert sample.score == pytest.approx(0.695)
    assert sample.link_ok is True

    lost = manager.link_health(
        FailsafeInputs(
            time_s=0.0,
            datalink_age_s=3.6,
            datalink_packet_ok_rate=0.20,
            datalink_auth_ok_rate=0.95,
        )
    )
    assert lost.valid is True
    assert lost.age_score == pytest.approx(0.0)
    assert lost.score == pytest.approx(0.1925)
    assert lost.link_ok is False

    boundary = manager.link_health(
        FailsafeInputs(
            time_s=0.0,
            datalink_age_s=3.0,
            datalink_packet_ok_rate=1.0,
            datalink_auth_ok_rate=1.0,
        )
    )
    assert boundary.age_score == pytest.approx(0.0)
    assert boundary.score == pytest.approx(0.4)
    assert boundary.link_ok is True

    below_score = manager.link_health(
        FailsafeInputs(
            time_s=0.0,
            datalink_age_s=1.5,
            datalink_packet_ok_rate=0.1,
            datalink_auth_ok_rate=0.1,
        )
    )
    assert below_score.score == pytest.approx(0.4)
    assert below_score.link_ok is True

    low = manager.link_health(
        FailsafeInputs(
            time_s=0.0,
            datalink_age_s=1.5,
            datalink_packet_ok_rate=0.0,
            datalink_auth_ok_rate=0.0,
        )
    )
    assert low.score == pytest.approx(0.36)
    assert low.link_ok is True

    invalid = manager.link_health(
        FailsafeInputs(time_s=0.0, datalink_valid=False, datalink_age_s=0.0)
    )
    assert invalid.valid is False
    assert invalid.score == 0.0
    assert invalid.link_ok is False

    negative = manager.link_health(FailsafeInputs(time_s=0.0, datalink_age_s=-0.1))
    assert negative.valid is False
    assert negative.link_ok is False

    nan = manager.link_health(FailsafeInputs(time_s=0.0, datalink_packet_ok_rate=math.nan))
    assert nan.valid is False
    assert nan.link_ok is False

    with pytest.raises(ValueError):
        FailsafeConfig(age_limit_s=0.5, grace_s=0.5)
    with pytest.raises(ValueError):
        FailsafeConfig(score_limit=1.5)
    with pytest.raises(ValueError):
        FailsafeConfig(age_weight=0.0, packet_weight=0.0, auth_weight=0.0)


def test_failsafe_priority_logs_all_triggers_and_breaks_ties_deterministically() -> None:
    manager = FailsafeManager()
    weather_geofence = manager.update(
        FailsafeInputs(
            time_s=1.0,
            p6=P6StatusView(geofence_status="OUTSIDE"),
            weather_ok=False,
        )
    )
    assert weather_geofence.active is True
    assert weather_geofence.action == "CONTAINMENT"
    assert weather_geofence.trigger_source == "GEOFENCE"
    assert weather_geofence.priority == FAILSAFE_PRIORITY["CONTAINMENT"] == 4
    assert [trigger.source for trigger in weather_geofence.triggers] == ["GEOFENCE", "WEATHER"]
    assert [trigger.action for trigger in weather_geofence.triggers] == ["CONTAINMENT", "RTB"]
    assert weather_geofence.backup_site_id == "HOME-PAD"

    dual_rtb = manager.update(
        FailsafeInputs(
            time_s=2.0,
            energy_margin_m=300.0,
            datalink_age_s=4.0,
            datalink_packet_ok_rate=0.0,
            datalink_auth_ok_rate=0.0,
        )
    )
    assert dual_rtb.action == "RTB"
    assert dual_rtb.trigger_source == "ENERGY"
    assert [trigger.source for trigger in dual_rtb.triggers] == ["ENERGY", "DATALINK"]
    assert all(trigger.action == "RTB" for trigger in dual_rtb.triggers)
    assert dual_rtb.backup_site_id == "HOME-PAD"

    unknown = manager.update(FailsafeInputs(time_s=3.0, unknown_trigger=True))
    assert unknown.action == "EMERGENCY_LAND"
    assert unknown.trigger_source == "UNKNOWN"
    assert unknown.priority == FAILSAFE_PRIORITY["EMERGENCY_LAND"] == 2
    assert "UNKNOWN_TRIGGER" in unknown.flags


def test_failsafe_invalid_site_fallbacks_never_execute_an_unvalidated_target() -> None:
    manager = FailsafeManager()

    divert_to_rtb = manager.update(
        FailsafeInputs(
            time_s=1.0,
            p6=P6StatusView(landing_divert=True),
            divert_site_available=False,
            recovery_site_available=True,
            recovery_site_id="HOME-PAD",
        )
    )
    assert divert_to_rtb.action == "RTB"
    assert divert_to_rtb.backup_site_id == "HOME-PAD"
    assert "DIVERT_TARGET_INVALID_FALLBACK_RTB" in divert_to_rtb.flags

    divert_to_emergency = manager.update(
        FailsafeInputs(
            time_s=1.5,
            p6=P6StatusView(landing_divert=True),
            divert_site_available=False,
            recovery_site_available=False,
            emergency_site_available=True,
            emergency_site_id="EMERG-1",
        )
    )
    assert divert_to_emergency.action == "EMERGENCY_LAND"
    assert divert_to_emergency.backup_site_id == "EMERG-1"

    divert_to_hold = manager.update(
        FailsafeInputs(
            time_s=2.0,
            p6=P6StatusView(landing_divert=True),
            divert_site_available=False,
            recovery_site_available=False,
            emergency_site_available=False,
        )
    )
    assert divert_to_hold.action == "HOLD"
    assert divert_to_hold.backup_site_id == ""
    assert "DIVERT_TARGET_INVALID_FALLBACK_HOLD" in divert_to_hold.flags

    rtb_to_emergency = manager.update(
        FailsafeInputs(
            time_s=2.5,
            weather_ok=False,
            recovery_site_available=False,
            emergency_site_available=True,
            emergency_site_id="EMERG-2",
        )
    )
    assert rtb_to_emergency.action == "EMERGENCY_LAND"
    assert rtb_to_emergency.backup_site_id == "EMERG-2"
    assert "RTB_TARGET_INVALID_FALLBACK_EMERGENCY_LAND" in rtb_to_emergency.flags

    rtb_to_hold = manager.update(
        FailsafeInputs(time_s=3.0, weather_ok=False, recovery_site_available=False)
    )
    assert rtb_to_hold.action == "HOLD"
    assert rtb_to_hold.backup_site_id == ""

    emergency_to_recovery = manager.update(
        FailsafeInputs(
            time_s=3.5,
            energy_remaining_fraction=0.05,
            recovery_site_available=True,
            recovery_site_id="HOME-PAD",
            emergency_site_available=False,
        )
    )
    assert emergency_to_recovery.action == "EMERGENCY_LAND"
    assert emergency_to_recovery.backup_site_id == "HOME-PAD"
    assert "EMERGENCY_SITE_UNAVAILABLE_USING_RECOVERY" in emergency_to_recovery.flags

    emergency_to_hold = manager.update(
        FailsafeInputs(
            time_s=4.0,
            energy_remaining_fraction=0.05,
            recovery_site_available=False,
            emergency_site_available=False,
        )
    )
    assert emergency_to_hold.action == "HOLD"
    assert emergency_to_hold.backup_site_id == ""
    assert "EMERGENCY_TARGET_UNAVAILABLE_FALLBACK_HOLD" in emergency_to_hold.flags


def test_datalink_loss_backup_plan_depends_on_phase_and_site_availability() -> None:
    manager = FailsafeManager()
    loss = FailsafeInputs(
        time_s=1.0,
        datalink_valid=False,
        recovery_site_available=True,
        recovery_site_id="HOME-PAD",
    )
    approach = manager.update(
        FailsafeInputs(
            time_s=1.0,
            phase="APPROACH",
            datalink_valid=False,
            recovery_site_available=True,
            recovery_site_id="HOME-PAD",
        )
    )
    assert approach.action == "LAND_PREAPPROVED"
    assert approach.backup_site_id == "HOME-PAD"
    assert "DATALINK_LOSS" in approach.flags

    hover = manager.update(
        FailsafeInputs(
            time_s=1.0,
            phase="HOVER",
            datalink_valid=False,
            hold_capable=True,
            recovery_site_available=True,
            recovery_site_id="HOME-PAD",
        )
    )
    assert hover.action == "HOLD"
    assert hover.backup_site_id == "HOME-PAD"

    mission = manager.update(
        FailsafeInputs(
            time_s=1.0,
            phase="MISSION",
            datalink_valid=False,
            recovery_site_available=True,
            recovery_site_id="HOME-PAD",
        )
    )
    assert mission.action == "RTB"
    assert mission.backup_site_id == "HOME-PAD"

    no_site = manager.update(
        FailsafeInputs(
            time_s=1.0,
            phase="MISSION",
            datalink_valid=False,
            recovery_site_available=False,
        )
    )
    assert no_site.action == "HOLD"
    assert no_site.backup_site_id == ""

    hover_no_site = manager.update(
        FailsafeInputs(
            time_s=1.0,
            phase="HOVER",
            datalink_valid=False,
            hold_capable=False,
            recovery_site_available=False,
        )
    )
    assert hover_no_site.action == "HOLD"
    assert "NO_SITE_HOLD" in hover_no_site.triggers[0].reason

    landing_no_site = manager.update(
        FailsafeInputs(
            time_s=1.0,
            phase="LANDING",
            datalink_valid=False,
            recovery_site_available=False,
        )
    )
    assert landing_no_site.action == "HOLD"
    assert "NO_SITE_HOLD" in landing_no_site.triggers[0].reason
    assert loss.datalink_valid is False


def test_energy_health_nav_weather_and_p6_triggers() -> None:
    manager = FailsafeManager()
    warning = manager.update(FailsafeInputs(time_s=1.0, energy_margin_m=300.0))
    assert warning.action == "RTB"
    assert warning.trigger_source == "ENERGY"
    assert "ENERGY_EARLY_RETURN" in warning.flags
    assert all(trigger.action != "EMERGENCY_LAND" for trigger in warning.triggers)

    critical = manager.update(
        FailsafeInputs(time_s=2.0, energy_remaining_fraction=0.10, energy_margin_m=100.0)
    )
    assert critical.action == "EMERGENCY_LAND"
    assert critical.priority == 2
    assert {trigger.action for trigger in critical.triggers} == {"EMERGENCY_LAND", "RTB"}

    margin_zero = manager.update(FailsafeInputs(time_s=2.5, energy_margin_m=0.0))
    assert margin_zero.action == "EMERGENCY_LAND"

    p6_invalid_energy = manager.update(
        FailsafeInputs(
            time_s=3.0,
            p6=P6StatusView(energy_status="INVALID"),
        )
    )
    assert p6_invalid_energy.action == "EMERGENCY_LAND"
    assert any(trigger.reason == "ENERGY_STATUS_INVALID" for trigger in p6_invalid_energy.triggers)

    health_degraded = manager.update(FailsafeInputs(time_s=4.0, health_overall="DEGRADED"))
    assert health_degraded.action == "RTB"
    assert health_degraded.trigger_source == "HEALTH"

    health_critical = manager.update(FailsafeInputs(time_s=4.5, health_overall="CRITICAL"))
    assert health_critical.action == "EMERGENCY_LAND"
    assert health_critical.trigger_source == "HEALTH"

    p6_invalid = manager.update(FailsafeInputs(time_s=5.0, p6=P6StatusView(valid=False)))
    assert p6_invalid.action == "HOLD"
    assert p6_invalid.trigger_source == "HEALTH"

    nav_low = manager.update(FailsafeInputs(time_s=5.5, nav_confidence=0.5))
    assert nav_low.action == "HOLD"
    assert "NAV_CONFIDENCE_LOW" in nav_low.flags

    nav_uncertain = manager.update(FailsafeInputs(time_s=5.75, nav_uncertainty_m=4.0))
    assert nav_uncertain.action == "HOLD"
    assert "NAV_UNCERTAINTY_HIGH" in nav_uncertain.flags

    transition = manager.update(FailsafeInputs(time_s=6.0, p6=P6StatusView(transition_abort=True)))
    assert transition.action == "HOLD"
    assert "TRANSITION_ABORT" in transition.flags

    authority = manager.update(FailsafeInputs(time_s=6.5, authority_invalid=True))
    assert authority.action == "HOLD"
    assert authority.trigger_source == "OPERATOR"

    null = manager.update(FailsafeInputs(time_s=7.0))
    assert null.active is False
    assert null.action == "NONE"
    assert null.priority == 9
    assert null.backup_site_id == ""


def test_command_policy_enforces_authentication_freshness_role_and_two_action_three_second_limits() -> (
    None
):
    policy = ManualConfig().policy
    allowed = frozenset({"TAKEOVER", "TERMINATE"})

    ok, reason, flags = policy.validate_command(10.0, _cmd("TAKEOVER"), allowed)
    assert ok is True
    assert reason == "VALID"
    assert flags == ()

    ok, reason, _ = policy.validate_command(
        10.0,
        _cmd("TAKEOVER", actions_count=1, elapsed_s=3.0, timestamp_s=8.0),
        allowed,
    )
    assert ok is True
    assert reason == "VALID"

    cases = [
        (_cmd("UNKNOWN"), "UNSUPPORTED_COMMAND"),
        (_cmd("TAKEOVER", command_id=""), "COMMAND_ID_MISSING"),
        (_cmd("TAKEOVER", operator_id=""), "OPERATOR_ID_MISSING"),
        (_cmd("TAKEOVER", authenticated=False), "UNAUTHENTICATED"),
        (_cmd("TAKEOVER", role="OBSERVER"), "ROLE_NOT_AUTHORIZED"),
        (_cmd("TAKEOVER", nonce=""), "NONCE_MISSING"),
        (_cmd("TAKEOVER", actions_count=0), "INVALID_ACTION_COUNT"),
        (_cmd("TAKEOVER", actions_count=True), "INVALID_ACTION_COUNT"),
        (_cmd("TAKEOVER", actions_count=3), "ACTION_LIMIT_EXCEEDED"),
        (_cmd("TAKEOVER", elapsed_s=-0.1), "INVALID_ELAPSED"),
        (_cmd("TAKEOVER", elapsed_s=math.nan), "INVALID_ELAPSED"),
        (_cmd("TAKEOVER", elapsed_s=3.01), "TIME_LIMIT_EXCEEDED"),
        (_cmd("TAKEOVER", timestamp_s=-1.0), "INVALID_TIMESTAMP"),
        (_cmd("TAKEOVER", timestamp_s=10.5), "TIMESTAMP_IN_FUTURE"),
        (_cmd("TAKEOVER", timestamp_s=7.99), "COMMAND_STALE"),
    ]
    for command, expected in cases:
        accepted, reason, _flags = policy.validate_command(10.0, command, allowed)
        assert accepted is False
        assert reason == expected


def test_ground_reset_policy_rejects_bad_requests_and_accepts_authorised_on_ground_reset() -> None:
    policy = ManualConfig().policy
    valid = GroundResetRequest("RESET-1", "OP-01", "OPERATOR", True, True, 10.0)
    ok, reason, flags = policy.validate_ground_reset(10.5, valid)
    assert ok is True
    assert reason == "VALID"
    assert flags == ()

    cases = [
        (GroundResetRequest("", "OP-01", "OPERATOR", True, True, 10.0), "RESET_ID_MISSING"),
        (GroundResetRequest("R", "OP-01", "OPERATOR", False, True, 10.0), "UNAUTHENTICATED"),
        (GroundResetRequest("R", "OP-01", "PILOT", True, True, 10.0), "ROLE_NOT_AUTHORIZED"),
        (GroundResetRequest("R", "OP-01", "OPERATOR", True, False, 10.0), "NOT_ON_GROUND"),
        (GroundResetRequest("R", "OP-01", "OPERATOR", True, True, -1.0), "INVALID_TIMESTAMP"),
        (GroundResetRequest("R", "OP-01", "OPERATOR", True, True, 11.0), "TIMESTAMP_IN_FUTURE"),
        (GroundResetRequest("R", "OP-01", "OPERATOR", True, True, 8.0), "RESET_STALE"),
    ]
    for request, expected in cases:
        accepted, reason, _flags = policy.validate_ground_reset(10.5, request)
        assert accepted is False
        assert reason == expected


def test_manual_takeover_persists_until_explicit_release_and_termination_latches_safing() -> None:
    manager = ManualSafetyManager()
    status = manager.update(_inputs(0.0))
    assert status.active is False
    assert status.control_mode == "AUTO"
    assert status.safe_state is False

    status = manager.update(_inputs(0.5, manual_takeover_switch=True))
    assert status.active is True
    assert status.control_mode == "MANUAL_TAKEOVER"
    assert "PHYSICAL_MANUAL_TAKEOVER" in status.flags

    status = manager.update(_inputs(1.0, manual_takeover_switch=False))
    assert status.active is True
    assert status.control_mode == "MANUAL_TAKEOVER"
    manager.release_takeover(1.5)
    status = manager.status()
    assert status.active is False
    assert status.control_mode == "AUTO"

    status = manager.update(_inputs(2.0), command=_cmd("TERMINATE"))
    assert status.active is True
    assert status.latched is True
    assert status.control_mode == "TERMINATED_LATCHED"
    assert status.motor_cutoff is True
    assert status.surface_neutral is True
    assert status.vtol_thrust_zero is True
    assert status.feedback_ok is True
    assert status.safe_state is True
    assert status.terminated_latched is True
    assert status.last_feedback == "TERMINATION_FEEDBACK_OK"
    assert "TERMINATION_LATCHED" in status.flags
    assert "ACTUATOR_SAFING_COMMANDED" in status.flags

    status = manager.update(_inputs(2.5), command=_cmd("TAKEOVER"))
    assert status.latched is True
    assert "TERMINATION_LATCHED_COMMAND_IGNORED" in status.flags

    manager.release_takeover(2.75)
    assert manager.latched is True
    assert manager.status().last_feedback == "RECLAIM_REJECTED_TERMINATED"

    bad = GroundResetRequest("RESET-BAD", "OP-01", "OPERATOR", True, False, 3.0)
    status = manager.update(_inputs(3.0, ground_reset=bad))
    assert status.latched is True
    assert "GROUND_RESET_REJECTED" in status.flags
    assert "NOT_ON_GROUND" in status.flags

    good = GroundResetRequest("RESET-GOOD", "OP-01", "OPERATOR", True, True, 3.5)
    status = manager.update(_inputs(3.5, ground_reset=good))
    assert status.latched is False
    assert status.active is False
    assert status.safe_state is False
    assert status.control_mode == "AUTO"
    assert "GROUND_RESET_AUTHORIZED" in status.flags


def test_manual_termination_reports_feedback_fault_without_claiming_safe_state() -> None:
    manager = ManualSafetyManager()
    status = manager.update(
        _inputs(1.0, manual_feedback_ok=False),
        command=_cmd("TERMINATE"),
    )
    assert status.latched is True
    assert status.safe_state is False
    assert status.feedback_ok is False
    assert status.last_feedback == "TERMINATION_FEEDBACK_FAULT"
    assert "MANUAL_FEEDBACK_FAULT" in status.flags

    status = manager.update(_inputs(2.0, manual_takeover_switch=True))
    assert status.active is True
    assert status.latched is True
    assert status.control_mode == "TERMINATED_LATCHED"


def _inputs(
    time_s: float,
    *,
    manual_takeover_switch: bool = False,
    manual_feedback_ok: bool = True,
    ground_reset: GroundResetRequest | None = None,
) -> AutonomyInputs:
    return AutonomyInputs(
        time_s=time_s,
        manual_takeover_switch=manual_takeover_switch,
        manual_feedback_ok=manual_feedback_ok,
        ground_reset=ground_reset,
    )
