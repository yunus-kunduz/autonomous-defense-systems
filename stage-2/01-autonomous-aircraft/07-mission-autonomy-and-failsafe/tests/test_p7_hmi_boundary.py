"""P7 HMI alert/latency, DAA authority, rule warnings, and integrated command tests."""

from __future__ import annotations

from dataclasses import fields

import pytest

from mission_autonomy import (
    AutonomyInputs,
    GroundResetRequest,
    HmiConfig,
    HmiManager,
    MissionAutonomySystem,
    OperatorCommand,
    P6StatusView,
    compute_daa_authority,
)


def _cmd(kind: str, time_s: float, **overrides: object) -> OperatorCommand:
    values: dict[str, object] = {
        "command_id": f"CMD-{kind}-{time_s}",
        "kind": kind,
        "operator_id": "OP-01",
        "authenticated": True,
        "actions_count": 1,
        "elapsed_s": 0.5,
        "timestamp_s": time_s,
        "nonce": f"N-{kind}-{time_s}",
        "role": "OPERATOR",
    }
    values.update(overrides)
    return OperatorCommand(**values)  # type: ignore[arg-type]


def test_hmi_latency_formula_is_bounded_and_config_validated() -> None:
    hmi = HmiManager()
    assert hmi.compute_latency_ms(0) == pytest.approx(120.0)
    assert hmi.compute_latency_ms(3) == pytest.approx(144.0)
    assert hmi.compute_latency_ms(8) == pytest.approx(184.0)
    assert hmi.compute_latency_ms(10) == pytest.approx(200.0)
    assert hmi.compute_latency_ms(12) == pytest.approx(200.0)
    assert hmi.compute_latency_ms(-5) == pytest.approx(120.0)

    custom = HmiManager(HmiConfig(max_latency_ms=150.0, base_latency_ms=100.0, per_alert_ms=10.0))
    assert custom.compute_latency_ms(0) == pytest.approx(100.0)
    assert custom.compute_latency_ms(3) == pytest.approx(130.0)
    assert custom.compute_latency_ms(6) == pytest.approx(150.0)
    assert custom.compute_latency_ms(20) == pytest.approx(150.0)

    with pytest.raises(ValueError):
        HmiConfig(max_latency_ms=100.0, base_latency_ms=120.0)
    with pytest.raises(ValueError):
        HmiConfig(per_alert_ms=-1.0)
    with pytest.raises(ValueError):
        HmiConfig(max_noncritical_alerts=-1)


def test_hmi_preserves_all_critical_alerts_caps_noncritical_and_acknowledges() -> None:
    system = MissionAutonomySystem()
    warnings = tuple(f"RULE_EXTRA_{index:02d}" for index in range(1, 13))
    inputs = AutonomyInputs(
        time_s=1.0,
        nav_valid=False,
        operational_rule_warnings=warnings,
        acknowledge_alert_ids=("NAV_INVALID", "RULE_EXTRA_01"),
    )
    output = system.update(inputs)
    frame = output.hmi
    assert frame.alert_count == 14
    assert len(frame.alerts) == 9
    assert frame.dropped_alerts == 5
    assert sum(1 for alert in frame.alerts if alert.severity == "CRITICAL") == 1
    assert sum(1 for alert in frame.alerts if alert.severity != "CRITICAL") == 8
    assert any(alert.code == "NAV_INVALID" for alert in frame.alerts)
    assert "NONCRITICAL_ALERTS_SUPPRESSED" in frame.flags
    assert "CRITICAL_ALERT_PRESENT" in frame.flags
    assert frame.display_latency_ms == pytest.approx(192.0)
    assert "DISPLAY_LATENCY_WITHIN_LIMIT" in frame.flags
    assert "PAYLOAD_MONITOR_ONLY" in frame.flags

    acknowledged = {alert.code: alert.acknowledged for alert in frame.alerts}
    assert acknowledged["NAV_INVALID"] is True
    assert acknowledged["RULE_EXTRA_01"] is True
    assert acknowledged["RULE_EXTRA_02"] is False

    follow = system.update(
        AutonomyInputs(
            time_s=1.1,
            nav_valid=False,
            operational_rule_warnings=warnings,
        )
    )
    assert next(a.acknowledged for a in follow.hmi.alerts if a.code == "NAV_INVALID") is True
    assert next(a.acknowledged for a in follow.hmi.alerts if a.code == "RULE_EXTRA_01") is True
    assert next(a.acknowledged for a in follow.hmi.alerts if a.code == "RULE_EXTRA_02") is False


def test_hmi_latency_cap_with_two_critical_and_eight_noncritical_alerts() -> None:
    system = MissionAutonomySystem()
    warnings = tuple(f"RULE_EXTRA_{index:02d}" for index in range(1, 15))
    inputs = AutonomyInputs(
        time_s=1.0,
        nav_valid=False,
        health_overall="CRITICAL",
        operational_rule_warnings=warnings,
    )
    frame = system.update(inputs).hmi
    critical_count = sum(1 for alert in frame.alerts if alert.severity == "CRITICAL")
    noncritical_count = frame.alert_count - critical_count
    assert critical_count >= 2
    assert frame.alert_count == 18
    assert len(frame.alerts) == critical_count + 8
    assert frame.dropped_alerts == noncritical_count - 8
    assert frame.display_latency_ms == pytest.approx(200.0)
    assert "CRITICAL_ALERT_PRESENT" in frame.flags
    assert "NONCRITICAL_ALERTS_SUPPRESSED" in frame.flags


def test_hmi_accepts_and_rejects_operator_commands_with_confirmation_feedback() -> None:
    system = MissionAutonomySystem()
    init = system.update(AutonomyInputs(time_s=0.0))
    assert init.authority.state == "HITL_READY"

    rejected = system.update(
        AutonomyInputs(
            time_s=1.0,
            operator_command=_cmd(
                "REQUEST_ACTION",
                1.0,
                requested_action="RTB",
                actions_count=3,
            ),
        )
    )
    assert rejected.command_validation is not None
    assert rejected.command_validation.accepted is False
    assert rejected.command_validation.reason == "ACTION_LIMIT_EXCEEDED"
    assert rejected.command_validation.display_confirmation.startswith("REJECTED:REQUEST_ACTION:")
    assert "COMMAND_REJECTED" in rejected.hmi.flags
    assert "COMMAND_CONFIRMATION_SHOWN" in rejected.hmi.flags
    assert rejected.authority.state == "HITL_READY"

    stale = system.update(
        AutonomyInputs(
            time_s=2.1,
            operator_command=_cmd(
                "REQUEST_ACTION",
                0.0,
                requested_action="RTB",
            ),
        )
    )
    assert stale.command_validation is not None
    assert stale.command_validation.accepted is False
    assert stale.command_validation.reason == "COMMAND_STALE"

    requested = system.update(
        AutonomyInputs(
            time_s=3.0,
            operator_command=_cmd(
                "REQUEST_ACTION",
                3.0,
                requested_action="RTB",
                actions_count=2,
                elapsed_s=2.9,
            ),
        )
    )
    assert requested.command_validation is not None
    assert requested.command_validation.accepted is True
    assert requested.command_validation.requires_confirmation is True
    assert requested.command_validation.reason == "APPROVAL_REQUESTED"
    assert (
        requested.command_validation.display_confirmation
        == "CONFIRMED:REQUEST_ACTION:APPROVAL_PENDING:APR-0001"
    )
    assert requested.authority.state == "APPROVAL_PENDING"

    approved = system.update(
        AutonomyInputs(
            time_s=3.5,
            operator_command=_cmd("APPROVE", 3.5, approval_id="APR-0001"),
        )
    )
    assert approved.command_validation is not None
    assert approved.command_validation.accepted is True
    assert approved.command_validation.display_confirmation == "CONFIRMED:APPROVE:RTB"
    assert approved.authority.state == "HITL_READY"
    assert approved.failsafe.action == "RTB"
    assert approved.failsafe.trigger_source == "OPERATOR"
    assert approved.failsafe.backup_site_id == "HOME-PAD"

    no_link = system.update(
        AutonomyInputs(
            time_s=4.0,
            datalink_valid=False,
            operator_command=_cmd("SET_MODE", 4.0, requested_action="HOTL"),
        )
    )
    assert no_link.command_validation is not None
    assert no_link.command_validation.accepted is False
    assert no_link.command_validation.reason == "DATALINK_INVALID"


def test_integrated_termination_latch_ground_reset_and_no_cargo_release_fields() -> None:
    system = MissionAutonomySystem()
    system.update(AutonomyInputs(time_s=0.0))
    terminated = system.update(AutonomyInputs(time_s=1.0, operator_command=_cmd("TERMINATE", 1.0)))
    assert terminated.command_validation is not None
    assert terminated.command_validation.accepted is True
    assert terminated.command_validation.display_confirmation == "CONFIRMED:TERMINATE:TERMINATE"
    assert terminated.manual.latched is True
    assert terminated.manual.safe_state is True
    assert terminated.authority.state == "TERMINATED_LATCHED"
    assert terminated.failsafe.action == "TERMINATE"
    assert terminated.failsafe.priority == 1
    assert "PAYLOAD_MONITOR_ONLY" in terminated.hmi.flags

    locked = system.update(
        AutonomyInputs(
            time_s=1.5,
            operator_command=_cmd("TAKEOVER", 1.5),
        )
    )
    assert locked.command_validation is not None
    assert locked.command_validation.accepted is False
    assert locked.manual.latched is True

    reset = GroundResetRequest("RESET-1", "OP-01", "OPERATOR", True, True, 2.0)
    cleared = system.update(AutonomyInputs(time_s=2.5, ground_reset=reset))
    assert cleared.manual.latched is False
    assert cleared.authority.state == "INIT"
    assert cleared.failsafe.action == "NONE"
    assert "GROUND_RESET_AUTHORIZED" in cleared.manual.flags

    next_cycle = system.update(AutonomyInputs(time_s=3.0))
    assert next_cycle.authority.state == "HITL_READY"
    assert next_cycle.manual.latched is False

    for cls in (OperatorCommand, P6StatusView):
        for item in fields(cls):
            lowered = item.name.lower()
            assert "release" not in lowered
            assert "weapon" not in lowered
            assert "effector" not in lowered
    assert "cargo_release" not in terminated.as_dict()


def test_daa_authority_is_manoeuvre_only_and_depends_on_vlos_bvlos_and_link() -> None:
    clear = AutonomyInputs(time_s=0.0)
    conflict = P6StatusView(daa_alert="WARNING", daa_action="AVOID", daa_min_separation_m=18.0)
    vlos = AutonomyInputs(time_s=0.0, operational_mode="VLOS", p6=conflict)
    bvlos = AutonomyInputs(time_s=0.0, operational_mode="BVLOS", p6=conflict)
    invalid = AutonomyInputs(time_s=0.0, operational_mode="UNKNOWN", p6=conflict)

    assert compute_daa_authority(clear, True) == "MONITOR"
    assert compute_daa_authority(vlos, True) == "OPERATOR_APPROVAL_REQUIRED_VLOS"
    assert compute_daa_authority(bvlos, True) == "AUTONOMOUS_AVOID_BVLOS"
    assert compute_daa_authority(bvlos, False) == "AUTONOMOUS_AVOID_BVLOS_LINK_LOST"
    assert compute_daa_authority(invalid, True) == "INVALID_AUTHORITY"

    output = MissionAutonomySystem().update(
        AutonomyInputs(
            time_s=0.5,
            operational_mode="BVLOS",
            p6=conflict,
        )
    )
    assert output.failsafe.action == "DAA_AVOID"
    assert output.failsafe.priority == 3
    assert output.daa_authority == "AUTONOMOUS_AVOID_BVLOS"
    assert output.hmi.daa_min_separation_m == pytest.approx(18.0)
    assert "no targeting" in output.hmi.alerts[0].message.lower() or any(
        "no targeting" in alert.message.lower() for alert in output.hmi.alerts
    )


def test_rule_warnings_deduplicate_and_order_by_severity_without_forbidden_paths() -> None:
    system = MissionAutonomySystem()
    output = system.update(
        AutonomyInputs(
            time_s=1.0,
            nav_valid=False,
            health_overall="CRITICAL",
            datalink_age_s=4.0,
            datalink_packet_ok_rate=0.0,
            datalink_auth_ok_rate=0.0,
            energy_remaining_fraction=0.05,
            operational_rule_warnings=("CUSTOM_RULE", "CUSTOM_RULE", " "),
        )
    )
    codes = [warning.code for warning in output.rule_warnings]
    assert len(codes) == len(set(codes))
    severities = [warning.severity for warning in output.rule_warnings]
    assert severities[0] == "CRITICAL"
    critical_codes = {
        "NAV_INVALID",
        "HEALTH_CRITICAL",
        "FAILSAFE_EMERGENCY_LAND",
        "ENERGY_CRITICAL",
    }
    assert critical_codes.issubset(set(codes))
    assert "CUSTOM_RULE" in codes
    assert "CRITICAL_ALERT_PRESENT" in output.hmi.flags
    assert output.hmi.alert_count >= len(output.hmi.alerts)
