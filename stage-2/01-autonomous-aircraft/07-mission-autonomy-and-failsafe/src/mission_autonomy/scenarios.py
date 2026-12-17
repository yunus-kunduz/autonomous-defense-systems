"""Fourteen deterministic P7 mission, authority, failsafe, fleet, and HMI scenarios."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from .authority import AuthorityConfig
from .models import (
    AutonomyInputs,
    AutonomyOutput,
    FleetPeer,
    FleetReport,
    GroundResetRequest,
    OperatorCommand,
    P6StatusView,
    PayloadDisplayView,
    SensorResource,
    TaskItem,
)
from .simulation import ScenarioResult, run_scenario
from .system import SystemConfig

SEED = 20261217
SCENARIO_NAMES: tuple[str, ...] = (
    "mission_nominal",
    "hitl_approval_approved",
    "hitl_countdown_expired",
    "authority_transfer_reclaim",
    "authority_invalid_failsafe",
    "datalink_loss_rtb",
    "datalink_loss_energy_low",
    "energy_emergency_land",
    "weather_geofence_priority",
    "daa_avoid_bvlos",
    "landing_go_around",
    "manual_takeover_termination",
    "fleet_sharing_civil_standalone",
    "hmi_benchmark_alerts",
)


@dataclass(frozen=True)
class ScenarioDefinition:
    """Deterministic P7 scenario script and its pass/fail metric evaluator."""

    name: str
    description: str
    kind: str
    config: SystemConfig
    duration_s: float
    dt_s: float
    input_at: Callable[[float], AutonomyInputs]
    evaluate: Callable[[ScenarioResult], dict[str, object]] | None = None
    seed: int = SEED

    def __post_init__(self) -> None:
        if not self.name.strip() or not self.description.strip():
            raise ValueError("Scenario name and description must be non-empty")
        if self.duration_s <= 0.0 or self.dt_s <= 0.0:
            raise ValueError("Scenario duration and dt must be positive")
        if self.kind not in {
            "mission",
            "authority",
            "failsafe",
            "manual",
            "fleet",
            "hmi",
        }:
            raise ValueError("Unknown scenario kind")


def _p6(**overrides: Any) -> P6StatusView:
    return P6StatusView(**overrides)


def _inputs(time_s: float, phase: str = "MISSION", **_kwargs: Any) -> AutonomyInputs:
    overrides: dict[str, Any] = {"requested_phase": phase}
    if "command" in _kwargs:
        _kwargs["operator_command"] = _kwargs.pop("command")
    overrides.update(_kwargs)
    return AutonomyInputs(time_s=time_s, **overrides)


def _command(
    kind: str,
    time_s: float,
    *,
    requested_action: str | None = None,
    approval_id: str | None = None,
    role: str = "OPERATOR",
    operator_id: str = "OP-01",
    actions_count: int = 2,
    elapsed_s: float = 1.0,
    authenticated: bool = True,
    nonce: str | None = None,
    timestamp_s: float | None = None,
    command_id: str | None = None,
) -> OperatorCommand:
    stamp = time_s if timestamp_s is None else timestamp_s
    return OperatorCommand(
        command_id=command_id or f"CMD-{kind}-{time_s:.2f}",
        kind=kind,
        operator_id=operator_id,
        authenticated=authenticated,
        actions_count=actions_count,
        elapsed_s=elapsed_s,
        timestamp_s=stamp,
        nonce=nonce if nonce is not None else f"N-{kind}-{round(time_s * 100):05d}",
        role=role,
        requested_action=requested_action,
        approval_id=approval_id,
    )


def _at(time_s: float, target: float) -> bool:
    return abs(time_s - target) <= 1e-6


def _out_at(result: ScenarioResult, target: float) -> AutonomyOutput:
    for time_s, output in zip(result.times, result.outputs, strict=True):
        if _at(time_s, target):
            return output
    raise KeyError(f"No output at t={target} for scenario {result.definition.name}")


def _finish(
    result: ScenarioResult,
    checks: dict[str, bool],
    **extra: object,
) -> dict[str, object]:
    metrics: dict[str, object] = dict(extra)
    metrics["checks"] = checks
    metrics["all_checks_pass"] = bool(all(checks.values()))
    metrics["steps"] = len(result.times)
    metrics["event_count"] = len(result.events)
    return metrics


TASKS_NOMINAL: tuple[TaskItem, ...] = (
    TaskItem("SURVEY-HIGH", 2, "CIVIL_SURVEY", "MISSION", ("CAMERA", "LIDAR")),
    TaskItem("IMAGERY-1", 3, "CIVIL_IMAGERY", "MISSION", ("CAMERA",)),
    TaskItem("RELAY-1", 1, "CIVIL_RELAY", "MISSION", ("RADIO", "CAMERA")),
)
TASKS_ROTATE: tuple[TaskItem, ...] = (
    TaskItem("TASK-A", 1, "CIVIL_SURVEY", "MISSION", ("CAMERA",)),
    TaskItem("TASK-B", 2, "CIVIL_IMAGERY", "MISSION", ("CAMERA",)),
)
RESOURCES_NOMINAL: tuple[SensorResource, ...] = (
    SensorResource("CAM-1", "CAMERA", "OK", 1.0),
    SensorResource("LID-1", "LIDAR", "OK", 1.0),
    SensorResource("RAD-1", "RADIO", "OK", 1.0),
    SensorResource("CAM-2", "CAMERA", "DEGRADED", 0.5),
)


def _fleet_nominal(time_s: float) -> FleetReport:
    return FleetReport(
        peers=(
            FleetPeer("P-ALPHA", "CIVIL_SURVEY", True, "NOMINAL", "SURVEY-HIGH"),
            FleetPeer("P-BRAVO", "CIVIL_IMAGERY", True, "NOMINAL", "IMAGERY-1"),
        ),
        source_valid=True,
        timestamp_s=time_s,
    )


def _mission_nominal_input(time_s: float) -> AutonomyInputs:
    if time_s < 1.0:
        phase = "PREFLIGHT"
    elif time_s < 2.0:
        phase = "TAKEOFF"
    elif time_s < 3.0:
        phase = "CRUISE"
    else:
        phase = "MISSION"
    return _inputs(time_s, phase, fleet=_fleet_nominal(time_s))


def _eval_mission_nominal(result: ScenarioResult) -> dict[str, object]:
    phases: list[str] = []
    states: list[str] = []
    fleet_statuses: list[str] = []
    for output in result.outputs:
        if not phases or phases[-1] != output.mission.phase:
            phases.append(output.mission.phase)
        if not states or states[-1] != output.authority.state:
            states.append(output.authority.state)
        if not fleet_statuses or fleet_statuses[-1] != output.mission.fleet_sharing_status:
            fleet_statuses.append(output.mission.fleet_sharing_status)
    final = result.final
    allocation = ",".join(
        f"{resource}:{task}" for resource, task in final.mission.sensor_allocation
    )
    failsafe_steps = sum(1 for output in result.outputs if output.failsafe.active)
    checks = {
        "phase_sequence_present": phases == ["PREFLIGHT", "TAKEOFF", "CRUISE", "MISSION"],
        "hotl_initialized": states == ["HOTL_ACTIVE"],
        "no_failsafe": failsafe_steps == 0,
        "final_phase_mission": final.mission.phase == "MISSION",
        "active_task_relay": final.mission.active_task_id == "RELAY-1",
        "priority_order_ok": final.mission.task_priority_list
        == ("RELAY-1", "SURVEY-HIGH", "IMAGERY-1"),
        "sensor_allocation_ok": allocation
        == "CAM-1:RELAY-1,LID-1:UNALLOCATED,RAD-1:RELAY-1,CAM-2:UNALLOCATED",
        "allocation_valid": final.mission.allocation_valid is True,
        "fleet_nominal": final.mission.fleet_sharing_status == "NOMINAL",
        "not_standalone": final.mission.standalone is False,
        "no_operator_alerts": final.hmi.alert_count == 0,
    }
    return _finish(
        result,
        checks,
        phase_sequence=phases,
        authority_states=states,
        fleet_status_sequence=fleet_statuses,
        final_active_task=final.mission.active_task_id,
        priority_list=list(final.mission.task_priority_list),
        sensor_allocation=allocation,
        allocation_valid=final.mission.allocation_valid,
        final_fleet_status=final.mission.fleet_sharing_status,
        final_standalone=final.mission.standalone,
        failsafe_active_steps=failsafe_steps,
        final_alert_count=final.hmi.alert_count,
    )


def _hitl_approval_input(time_s: float) -> AutonomyInputs:
    if _at(time_s, 2.0):
        command = _command(
            "REQUEST_ACTION",
            time_s,
            requested_action="RTB",
            actions_count=2,
            elapsed_s=1.5,
        )
        return _inputs(time_s, command=command, fleet=_fleet_nominal(time_s))
    if _at(time_s, 3.0):
        command = _command(
            "APPROVE",
            time_s,
            approval_id="APR-0001",
            actions_count=1,
            elapsed_s=0.8,
        )
        return _inputs(time_s, command=command, fleet=_fleet_nominal(time_s))
    return _inputs(time_s, fleet=_fleet_nominal(time_s))


def _eval_hitl_approval_approved(result: ScenarioResult) -> dict[str, object]:
    at_request = _out_at(result, 2.0)
    at_pending = _out_at(result, 2.5)
    at_approve = _out_at(result, 3.0)
    final = result.final
    pending_steps = sum(1 for output in result.outputs if output.authority.approval_pending)
    request_cv = at_request.command_validation
    approve_cv = at_approve.command_validation
    checks = {
        "request_pending": at_request.authority.state == "APPROVAL_PENDING",
        "approval_id_assigned": at_request.authority.approval_id == "APR-0001",
        "request_confirmation_shown": request_cv is not None
        and request_cv.accepted is True
        and request_cv.requires_confirmation is True
        and request_cv.display_confirmation == "CONFIRMED:REQUEST_ACTION:APPROVAL_PENDING:APR-0001",
        "countdown_decreases": 0.0 < at_pending.authority.countdown_s < 12.0,
        "approve_accepted": approve_cv is not None
        and approve_cv.accepted is True
        and approve_cv.reason == "APPROVAL_APPROVED",
        "approve_confirmation_shown": approve_cv is not None
        and approve_cv.display_confirmation == "CONFIRMED:APPROVE:RTB",
        "approved_once": final.authority.executed_action == "RTB",
        "final_hitl_ready": final.authority.state == "HITL_READY",
        "rtb_failsafe_active": final.failsafe.action == "RTB"
        and final.failsafe.trigger_source == "OPERATOR",
        "final_phase_rtb": final.mission.phase == "RTB",
        "approval_cleared": final.authority.approval_pending is False,
    }
    return _finish(
        result,
        checks,
        pending_steps=pending_steps,
        countdown_at_2_5_s=round(at_pending.authority.countdown_s, 6),
        request_display_confirmation=request_cv.display_confirmation if request_cv else "",
        approve_display_confirmation=approve_cv.display_confirmation if approve_cv else "",
        final_authority_state=final.authority.state,
        final_executed_action=final.authority.executed_action,
        final_failsafe_action=final.failsafe.action,
        final_trigger_source=final.failsafe.trigger_source,
        final_phase=final.mission.phase,
    )


def _hitl_countdown_input(time_s: float) -> AutonomyInputs:
    if _at(time_s, 2.0):
        command = _command(
            "REQUEST_ACTION",
            time_s,
            requested_action="RTB",
            actions_count=2,
            elapsed_s=1.4,
        )
        return _inputs(time_s, command=command, fleet=_fleet_nominal(time_s))
    return _inputs(time_s, fleet=_fleet_nominal(time_s))


def _eval_hitl_countdown_expired(result: ScenarioResult) -> dict[str, object]:
    at_request = _out_at(result, 2.0)
    at_before = _out_at(result, 5.5)
    at_expiry = _out_at(result, 6.0)
    final = result.final
    pending_steps = sum(1 for output in result.outputs if output.authority.approval_pending)
    expiry_flag = "COUNTDOWN_EXPIRED" in at_expiry.authority.flags
    checks = {
        "request_pending": at_request.authority.state == "APPROVAL_PENDING",
        "full_countdown_at_request": abs(at_request.authority.countdown_s - 4.0) < 1e-9,
        "half_second_before_expiry": abs(at_before.authority.countdown_s - 0.5) < 1e-9,
        "expiry_flag": expiry_flag,
        "expiry_default_action_executed": at_expiry.authority.executed_action == "RTB",
        "expiry_returns_hitl_ready": at_expiry.authority.state == "HITL_READY",
        "operator_directive_rtb": final.failsafe.action == "RTB"
        and final.failsafe.trigger_source == "OPERATOR",
        "final_phase_rtb": final.mission.phase == "RTB",
        "approval_cleared": final.authority.approval_pending is False,
    }
    return _finish(
        result,
        checks,
        pending_steps=pending_steps,
        countdown_at_request_s=round(at_request.authority.countdown_s, 6),
        countdown_before_expiry_s=round(at_before.authority.countdown_s, 6),
        expiry_time_s=6.0,
        expired_default_action=at_expiry.authority.executed_action,
        final_executed_action=final.authority.executed_action,
        final_authority_state=final.authority.state,
        final_failsafe_action=final.failsafe.action,
        final_trigger_source=final.failsafe.trigger_source,
        final_phase=final.mission.phase,
    )


def _authority_transfer_input(time_s: float) -> AutonomyInputs:
    base_fleet = _fleet_nominal(time_s)
    if _at(time_s, 1.0):
        command = _command(
            "REQUEST_ACTION",
            time_s,
            requested_action="MISSION_TASK_CHANGE",
            actions_count=2,
            elapsed_s=1.2,
        )
        return _inputs(time_s, command=command, fleet=base_fleet)
    if _at(time_s, 2.0):
        command = _command("TAKEOVER", time_s, actions_count=2, elapsed_s=2.5)
        return _inputs(time_s, command=command, fleet=base_fleet)
    if _at(time_s, 2.5):
        command = _command(
            "REQUEST_ACTION",
            time_s,
            requested_action="RTB",
            actions_count=2,
            elapsed_s=1.1,
        )
        return _inputs(time_s, command=command, fleet=base_fleet)
    if _at(time_s, 3.5):
        command = _command(
            "RECLAIM",
            time_s,
            requested_action="HOTL",
            actions_count=2,
            elapsed_s=1.8,
        )
        return _inputs(time_s, command=command, fleet=base_fleet)
    if _at(time_s, 4.0):
        command = _command(
            "REQUEST_ACTION",
            time_s,
            requested_action="MISSION_TASK_CHANGE",
            actions_count=2,
            elapsed_s=1.6,
        )
        return _inputs(time_s, command=command, fleet=base_fleet)
    return _inputs(time_s, fleet=base_fleet)


def _eval_authority_transfer_reclaim(result: ScenarioResult) -> dict[str, object]:
    at_request = _out_at(result, 1.0)
    at_takeover = _out_at(result, 2.0)
    at_rtb_attempt = _out_at(result, 2.5)
    at_reclaim = _out_at(result, 3.5)
    at_task_change = _out_at(result, 4.0)
    final = result.final
    rtb_cv = at_rtb_attempt.command_validation
    reclaim_cv = at_reclaim.command_validation
    task_cv = at_task_change.command_validation
    checks = {
        "initial_pending": at_request.authority.state == "APPROVAL_PENDING",
        "takeover_manual": at_takeover.authority.state == "MANUAL_TAKEOVER",
        "takeover_cancelled_pending": at_takeover.authority.approval_pending is False
        and at_takeover.authority.holder == "FCC_MANUAL",
        "manual_blocks_rtb": rtb_cv is not None
        and rtb_cv.accepted is False
        and rtb_cv.reason == "INVALID_STATE_FOR_COMMAND",
        "reclaim_granted": reclaim_cv is not None
        and reclaim_cv.accepted is True
        and at_reclaim.authority.state == "HOTL_ACTIVE"
        and at_reclaim.authority.transfer_state == "GRANTED",
        "hotl_executes_without_approval": task_cv is not None
        and task_cv.accepted is True
        and task_cv.reason == "ACTION_EXECUTED"
        and at_task_change.authority.state == "HOTL_ACTIVE"
        and at_task_change.authority.approval_pending is False
        and at_task_change.authority.executed_action == "MISSION_TASK_CHANGE",
        "task_rotated": final.mission.active_task_id == "TASK-B",
        "final_hotl_active": final.authority.state == "HOTL_ACTIVE",
        "final_manual_released": final.manual.active is False,
        "no_failsafe": all(not output.failsafe.active for output in result.outputs),
    }
    return _finish(
        result,
        checks,
        initial_approval_id=at_request.authority.approval_id or "",
        takeover_state=at_takeover.authority.state,
        takeover_display_confirmation=(
            at_takeover.command_validation.display_confirmation
            if at_takeover.command_validation
            else ""
        ),
        rtb_while_manual_reason=rtb_cv.reason if rtb_cv else "",
        reclaim_state=at_reclaim.authority.state,
        reclaim_transfer_state=at_reclaim.authority.transfer_state,
        reclaim_display_confirmation=reclaim_cv.display_confirmation if reclaim_cv else "",
        task_change_display_confirmation=task_cv.display_confirmation if task_cv else "",
        final_active_task=final.mission.active_task_id,
        final_authority_state=final.authority.state,
        final_manual_active=final.manual.active,
    )


def _authority_invalid_input(time_s: float) -> AutonomyInputs:
    base_fleet = _fleet_nominal(time_s)
    authority_valid = not (2.0 <= time_s < 4.0)
    overrides: dict[str, Any] = {"authority_valid": authority_valid, "fleet": base_fleet}
    if _at(time_s, 1.0):
        overrides["command"] = _command(
            "REQUEST_ACTION",
            time_s,
            requested_action="RTB",
            actions_count=2,
            elapsed_s=1.3,
        )
    elif _at(time_s, 3.0):
        overrides["command"] = _command(
            "REQUEST_ACTION",
            time_s,
            requested_action="RTB",
            actions_count=2,
            elapsed_s=1.1,
        )
    elif _at(time_s, 5.0):
        overrides["command"] = _command(
            "TAKEOVER",
            time_s,
            actions_count=2,
            elapsed_s=2.2,
        )
    return _inputs(time_s, **overrides)


def _eval_authority_invalid_failsafe(result: ScenarioResult) -> dict[str, object]:
    at_invalid = _out_at(result, 2.0)
    at_rejected = _out_at(result, 3.0)
    at_still_invalid = _out_at(result, 4.0)
    at_takeover = _out_at(result, 5.0)
    final = result.final
    invalid_outputs = [
        output for output in result.outputs if output.authority.state == "INVALID_SAFE"
    ]
    hold_during_invalid = sum(
        1
        for output in result.outputs
        if output.authority.state == "INVALID_SAFE" and output.failsafe.action == "HOLD"
    )
    rejected_cv = at_rejected.command_validation
    checks = {
        "pending_before_invalid": _out_at(result, 1.0).authority.state == "APPROVAL_PENDING",
        "invalid_safe_entered": at_invalid.authority.state == "INVALID_SAFE",
        "approval_cancelled": "APPROVAL_CANCELLED" in at_invalid.authority.flags,
        "failsafe_hold_during_invalid": at_invalid.failsafe.action == "HOLD"
        and at_invalid.failsafe.trigger_source == "OPERATOR"
        and hold_during_invalid == len(invalid_outputs),
        "mission_hold_override": at_invalid.mission.phase == "HOLD"
        and at_invalid.mission.active_task_id == "",
        "rtb_request_rejected_while_invalid": rejected_cv is not None
        and rejected_cv.accepted is False
        and rejected_cv.reason == "INVALID_STATE_FOR_COMMAND",
        "stays_invalid_until_explicit_takeover": at_still_invalid.authority.state == "INVALID_SAFE",
        "takeover_recovers": at_takeover.authority.state == "MANUAL_TAKEOVER",
        "final_authority_manual": final.authority.state == "MANUAL_TAKEOVER",
        "no_failsafe_after_takeover": final.failsafe.active is False,
        "final_phase_mission": final.mission.phase == "MISSION",
    }
    return _finish(
        result,
        checks,
        invalid_state_steps=len(invalid_outputs),
        hold_during_invalid_steps=hold_during_invalid,
        invalid_state_entered_at_s=2.0,
        rejected_command_reason=rejected_cv.reason if rejected_cv else "",
        final_authority_state=final.authority.state,
        final_authority_holder=final.authority.holder,
        final_failsafe_action=final.failsafe.action,
        final_phase=final.mission.phase,
    )


def _datalink_loss_rtb_input(time_s: float) -> AutonomyInputs:
    if time_s < 1.0:
        return _inputs(time_s, fleet=_fleet_nominal(time_s))
    age_s = min((time_s - 1.0) * 1.2, 3.6)
    packet_ok = max(1.0 - 0.2 * (time_s - 1.0), 0.2)
    return _inputs(
        time_s,
        fleet=_fleet_nominal(time_s),
        datalink_age_s=age_s,
        datalink_packet_ok_rate=packet_ok,
        datalink_auth_ok_rate=0.95,
    )


def _eval_datalink_loss_rtb(result: ScenarioResult) -> dict[str, object]:
    final = result.final
    loss_times = [
        time_s
        for time_s, output in zip(result.times, result.outputs, strict=True)
        if not output.failsafe.link.link_ok
    ]
    at_loss = _out_at(result, 3.5)
    checks = {
        "link_healthy_initially": _out_at(result, 0.0).failsafe.link.link_ok is True,
        "link_lost": final.failsafe.link.link_ok is False,
        "age_limit_exceeded_final": final.failsafe.link.age_s > 3.0,
        "first_loss_at_3_5": bool(loss_times) and abs(loss_times[0] - 3.5) < 1e-9,
        "failsafe_rtb": final.failsafe.action == "RTB",
        "trigger_datalink": final.failsafe.trigger_source == "DATALINK",
        "trigger_reason_age": any(
            trigger.source == "DATALINK" and "AGE_EXCEEDED" in trigger.reason
            for trigger in final.failsafe.triggers
        ),
        "backup_site_home": final.failsafe.backup_site_id == "HOME-PAD",
        "final_phase_rtb": final.mission.phase == "RTB",
        "alerts_include_link_loss": any(
            alert.code == "DATALINK_LOSS" for alert in final.hmi.alerts
        ),
    }
    return _finish(
        result,
        checks,
        first_link_loss_time_s=loss_times[0] if loss_times else None,
        link_score_at_loss=round(at_loss.failsafe.link.score, 6),
        final_link_score=round(final.failsafe.link.score, 6),
        final_link_age_s=round(final.failsafe.link.age_s, 6),
        final_failsafe_action=final.failsafe.action,
        final_trigger_source=final.failsafe.trigger_source,
        backup_site=final.failsafe.backup_site_id,
        final_phase=final.mission.phase,
    )


def _datalink_loss_energy_low_input(time_s: float) -> AutonomyInputs:
    return _inputs(
        time_s,
        fleet=_fleet_nominal(time_s),
        energy_margin_m=300.0,
        energy_remaining_fraction=0.25,
        datalink_valid=not (time_s >= 2.0),
    )


def _eval_datalink_loss_energy_low(result: ScenarioResult) -> dict[str, object]:
    final = result.final
    dual_steps = sum(
        1
        for output in result.outputs
        if {"ENERGY", "DATALINK"} <= {trigger.source for trigger in output.failsafe.triggers}
    )
    checks = {
        "energy_early_return_active": any(
            trigger.source == "ENERGY" and trigger.action == "RTB"
            for trigger in final.failsafe.triggers
        ),
        "datalink_loss_active": any(
            trigger.source == "DATALINK" and trigger.action == "RTB"
            for trigger in final.failsafe.triggers
        ),
        "dual_trigger_steps": dual_steps > 0,
        "selected_energy_source": final.failsafe.trigger_source == "ENERGY",
        "selected_rtb_action": final.failsafe.action == "RTB",
        "backup_site_home": final.failsafe.backup_site_id == "HOME-PAD",
        "not_emergency_land": final.failsafe.action != "EMERGENCY_LAND",
        "final_phase_rtb": final.mission.phase == "RTB",
        "final_link_lost": final.failsafe.link.link_ok is False,
    }
    return _finish(
        result,
        checks,
        dual_trigger_steps=dual_steps,
        final_energy_margin_m=round(final.hmi.energy_margin_m, 6),
        final_trigger_sources=[trigger.source for trigger in final.failsafe.triggers],
        final_trigger_actions=[trigger.action for trigger in final.failsafe.triggers],
        final_failsafe_action=final.failsafe.action,
        final_trigger_source=final.failsafe.trigger_source,
        backup_site=final.failsafe.backup_site_id,
        final_phase=final.mission.phase,
    )


def _energy_emergency_input(time_s: float) -> AutonomyInputs:
    return _inputs(
        time_s,
        fleet=_fleet_nominal(time_s),
        energy_margin_m=-150.0,
        energy_remaining_fraction=0.08,
        p6=_p6(energy_status="RTB_REQUIRED", energy_action="RTB", energy_margin_m=-150.0),
        emergency_site_available=True,
        emergency_site_id="EMERG-SAFE-1",
    )


def _eval_energy_emergency_land(result: ScenarioResult) -> dict[str, object]:
    final = result.final
    trigger_actions = [trigger.action for trigger in final.failsafe.triggers]
    critical_alerts = [alert for alert in final.hmi.alerts if alert.severity == "CRITICAL"]
    checks = {
        "priority_two_selected": final.failsafe.priority == 2,
        "emergency_land_selected": final.failsafe.action == "EMERGENCY_LAND",
        "source_energy": final.failsafe.trigger_source == "ENERGY",
        "all_triggers_logged": "EMERGENCY_LAND" in trigger_actions and "RTB" in trigger_actions,
        "emergency_site_selected": final.failsafe.backup_site_id == "EMERG-SAFE-1",
        "final_phase_emergency": final.mission.phase == "EMERGENCY_LAND",
        "critical_alert_retained": any(
            alert.code == "EMERGENCY_LAND_ACTIVE" for alert in critical_alerts
        ),
        "failed_safe_activated": final.failsafe.active is True,
    }
    return _finish(
        result,
        checks,
        final_failsafe_action=final.failsafe.action,
        final_priority=final.failsafe.priority,
        final_trigger_source=final.failsafe.trigger_source,
        backup_site=final.failsafe.backup_site_id,
        trigger_actions=trigger_actions,
        trigger_reasons=[trigger.reason for trigger in final.failsafe.triggers],
        final_phase=final.mission.phase,
        critical_alert_count=len(critical_alerts),
    )


def _weather_geofence_input(time_s: float) -> AutonomyInputs:
    return _inputs(
        time_s,
        fleet=_fleet_nominal(time_s),
        weather_ok=False,
        p6=_p6(geofence_status="WARNING"),
    )


def _eval_weather_geofence_priority(result: ScenarioResult) -> dict[str, object]:
    final = result.final
    sources = [trigger.source for trigger in final.failsafe.triggers]
    checks = {
        "two_triggers_active": len(final.failsafe.triggers) >= 2,
        "geofence_and_weather_logged": {"GEOFENCE", "WEATHER"} <= set(sources),
        "containment_wins": final.failsafe.action == "CONTAINMENT"
        and final.failsafe.priority == 4
        and final.failsafe.trigger_source == "GEOFENCE",
        "weather_rtb_priority_six": any(
            trigger.source == "WEATHER" and trigger.action == "RTB" and trigger.priority == 6
            for trigger in final.failsafe.triggers
        ),
        "mission_suspended": final.mission.phase == "MISSION"
        and final.mission.active_task_id == ""
        and "MISSION_SUSPENDED_FOR_SAFETY" in final.mission.flags,
        "backup_site_home": final.failsafe.backup_site_id == "HOME-PAD",
        "final_failsafe_active": final.failsafe.active is True,
    }
    return _finish(
        result,
        checks,
        final_failsafe_action=final.failsafe.action,
        final_priority=final.failsafe.priority,
        final_trigger_source=final.failsafe.trigger_source,
        trigger_count=len(final.failsafe.triggers),
        trigger_actions=[trigger.action for trigger in final.failsafe.triggers],
        trigger_sources=[trigger.source for trigger in final.failsafe.triggers],
        backup_site=final.failsafe.backup_site_id,
        final_mission_phase=final.mission.phase,
        final_active_task=final.mission.active_task_id,
    )


def _daa_bvlos_input(time_s: float) -> AutonomyInputs:
    return _inputs(
        time_s,
        fleet=_fleet_nominal(time_s),
        operational_mode="BVLOS",
        p6=_p6(daa_alert="WARNING", daa_action="AVOID", daa_min_separation_m=18.0),
    )


def _eval_daa_avoid_bvlos(result: ScenarioResult) -> dict[str, object]:
    final = result.final
    checks = {
        "daa_avoid_selected": final.failsafe.action == "DAA_AVOID",
        "priority_three": final.failsafe.priority == 3,
        "source_daa": final.failsafe.trigger_source == "DAA",
        "bvlos_autonomous_authority": final.daa_authority == "AUTONOMOUS_AVOID_BVLOS",
        "hmi_authority_matches": final.hmi.daa_authority == "AUTONOMOUS_AVOID_BVLOS",
        "min_separation_displayed": final.hmi.daa_min_separation_m == 18.0,
        "mission_suspended": final.mission.phase == "MISSION"
        and final.mission.active_task_id == ""
        and "MISSION_SUSPENDED_FOR_SAFETY" in final.mission.flags,
        "backup_site_home": final.failsafe.backup_site_id == "HOME-PAD",
        "alert_daa_warning": any(alert.code == "DAA_WARNING" for alert in final.hmi.alerts),
    }
    return _finish(
        result,
        checks,
        final_failsafe_action=final.failsafe.action,
        final_priority=final.failsafe.priority,
        final_trigger_source=final.failsafe.trigger_source,
        daa_authority=final.daa_authority,
        daa_min_separation_m=final.hmi.daa_min_separation_m,
        backup_site=final.failsafe.backup_site_id,
        final_mission_phase=final.mission.phase,
        final_active_task=final.mission.active_task_id,
    )


def _landing_go_around_input(time_s: float) -> AutonomyInputs:
    return _inputs(
        time_s,
        phase="APPROACH",
        fleet=_fleet_nominal(time_s),
        p6=_p6(
            landing_decision="GO_AROUND",
            landing_go_around=True,
            transition_state="HOVER",
        ),
    )


def _eval_landing_go_around(result: ScenarioResult) -> dict[str, object]:
    final = result.final
    checks = {
        "go_around_selected": final.failsafe.action == "GO_AROUND",
        "priority_five": final.failsafe.priority == 5,
        "source_landing": final.failsafe.trigger_source == "LANDING",
        "landing_trigger_logged": any(
            trigger.source == "LANDING" and trigger.reason == "LANDING_GO_AROUND"
            for trigger in final.failsafe.triggers
        ),
        "final_phase_go_around": final.mission.phase == "GO_AROUND",
        "hmi_landing_status": final.hmi.landing_status == "GO_AROUND"
        and final.hmi.landing_decision == "GO_AROUND",
        "backup_site_home": final.failsafe.backup_site_id == "HOME-PAD",
    }
    return _finish(
        result,
        checks,
        final_failsafe_action=final.failsafe.action,
        final_priority=final.failsafe.priority,
        final_trigger_source=final.failsafe.trigger_source,
        backup_site=final.failsafe.backup_site_id,
        final_mission_phase=final.mission.phase,
        hmi_landing_status=final.hmi.landing_status,
    )


def _manual_input(time_s: float) -> AutonomyInputs:
    overrides: dict[str, Any] = {"fleet": _fleet_nominal(time_s)}
    if 1.0 <= time_s < 2.0:
        overrides["manual_takeover_switch"] = True
    if _at(time_s, 3.0):
        overrides["command"] = _command(
            "TERMINATE",
            time_s,
            role="TEST_CONDUCTOR",
            operator_id="TC-01",
            actions_count=2,
            elapsed_s=1.2,
        )
    if _at(time_s, 4.0):
        overrides["ground_reset"] = GroundResetRequest(
            request_id="RST-BAD",
            operator_id="OP-01",
            role="OPERATOR",
            authenticated=True,
            on_ground=False,
            timestamp_s=time_s,
        )
    if _at(time_s, 5.0):
        overrides["ground_reset"] = GroundResetRequest(
            request_id="RST-OK",
            operator_id="TC-01",
            role="TEST_CONDUCTOR",
            authenticated=True,
            on_ground=True,
            timestamp_s=time_s,
        )
    return _inputs(time_s, **overrides)


def _eval_manual_takeover_termination(result: ScenarioResult) -> dict[str, object]:
    at_takeover = _out_at(result, 1.0)
    at_terminate = _out_at(result, 3.0)
    at_bad_reset = _out_at(result, 4.0)
    at_good_reset = _out_at(result, 5.0)
    final = result.final
    terminate_cv = at_terminate.command_validation
    latched_steps = sum(1 for output in result.outputs if output.manual.latched)
    checks = {
        "physical_takeover": at_takeover.authority.state == "MANUAL_TAKEOVER"
        and at_takeover.manual.active is True
        and at_takeover.manual.control_mode == "MANUAL_TAKEOVER",
        "takeover_holder_fcc_manual": at_takeover.authority.holder == "FCC_MANUAL",
        "takeover_persists_after_switch_release": _out_at(result, 2.0).authority.state
        == "MANUAL_TAKEOVER",
        "termination_latched": at_terminate.manual.latched is True
        and at_terminate.authority.state == "TERMINATED_LATCHED",
        "actuator_safing_deterministic": at_terminate.manual.motor_cutoff is True
        and at_terminate.manual.surface_neutral is True
        and at_terminate.manual.vtol_thrust_zero is True
        and at_terminate.manual.safe_state is True,
        "termination_feedback": at_terminate.manual.feedback_ok is True
        and at_terminate.manual.last_feedback == "TERMINATION_FEEDBACK_OK",
        "termination_confirmation": terminate_cv is not None
        and terminate_cv.accepted is True
        and terminate_cv.display_confirmation == "CONFIRMED:TERMINATE:TERMINATE",
        "failsafe_terminate_active": at_terminate.failsafe.action == "TERMINATE"
        and at_terminate.failsafe.priority == 1
        and at_terminate.mission.phase == "TERMINATED",
        "bad_reset_rejected": "GROUND_RESET_REJECTED" in at_bad_reset.manual.flags
        and at_bad_reset.manual.latched is True
        and at_bad_reset.authority.state == "TERMINATED_LATCHED",
        "good_reset_authorized": "GROUND_RESET_AUTHORIZED" in at_good_reset.manual.flags
        and at_good_reset.manual.latched is False
        and at_good_reset.manual.control_mode == "AUTO",
        "termination_alert_was_critical": any(
            alert.severity == "CRITICAL" and alert.code == "TERMINATION_LATCHED"
            for alert in at_terminate.hmi.alerts
        ),
        "final_authority_hitl": final.authority.state == "HITL_READY",
        "final_failsafe_clear": final.failsafe.action == "NONE",
        "final_phase_mission": final.mission.phase == "MISSION",
    }
    return _finish(
        result,
        checks,
        latched_steps=latched_steps,
        termination_safing_feedback=at_terminate.manual.last_feedback,
        bad_reset_flags=list(at_bad_reset.manual.flags),
        good_reset_flags=list(at_good_reset.manual.flags),
        final_authority_state=final.authority.state,
        final_manual_latched=final.manual.latched,
        final_failsafe_action=final.failsafe.action,
        final_phase=final.mission.phase,
    )


def _fleet_input(time_s: float) -> AutonomyInputs:
    if time_s < 2.0:
        report = FleetReport(
            peers=(FleetPeer("P-ALPHA", "CIVIL_SURVEY", True, "NOMINAL", "RELAY-1"),),
            source_valid=True,
            timestamp_s=time_s,
        )
    elif time_s < 4.0:
        report = FleetReport(
            peers=(
                FleetPeer("P-ALPHA", "CIVIL_SURVEY", True, "NOMINAL", "RELAY-1"),
                FleetPeer("P-ROGUE", "EFFECTORS", True, "NOMINAL", "TASK-X"),
            ),
            source_valid=True,
            timestamp_s=time_s,
        )
    else:
        report = FleetReport(peers=(), source_valid=False, timestamp_s=time_s)
    return _inputs(time_s, fleet=report)


def _eval_fleet_sharing_civil_standalone(result: ScenarioResult) -> dict[str, object]:
    statuses: list[str] = []
    for output in result.outputs:
        if not statuses or statuses[-1] != output.mission.fleet_sharing_status:
            statuses.append(output.mission.fleet_sharing_status)
    rejected_steps = sum(
        1
        for output in result.outputs
        if any(flag.startswith("SHARING_KIND_REJECTED:") for flag in output.mission.flags)
    )
    final = result.final
    checks = {
        "status_sequence": statuses == ["NOMINAL", "DEGRADED", "UNAVAILABLE"],
        "noncivil_kind_rejected": rejected_steps > 0,
        "final_standalone": final.mission.standalone is True,
        "final_fleet_unavailable": final.mission.fleet_sharing_status == "UNAVAILABLE",
        "final_peers_empty": final.mission.fleet_peer_ids == (),
        "mission_continues": final.mission.phase == "MISSION"
        and final.mission.active_task_id == "RELAY-1",
        "allocation_still_valid": final.mission.allocation_valid is True,
        "no_failsafe": all(not output.failsafe.active for output in result.outputs),
    }
    return _finish(
        result,
        checks,
        fleet_status_sequence=statuses,
        rejected_kind_steps=rejected_steps,
        final_fleet_status=final.mission.fleet_sharing_status,
        final_standalone=final.mission.standalone,
        final_peer_ids=list(final.mission.fleet_peer_ids),
        final_active_task=final.mission.active_task_id,
        final_phase=final.mission.phase,
    )


def _hmi_benchmark_input(time_s: float) -> AutonomyInputs:
    overrides: dict[str, Any] = {"fleet": _fleet_nominal(time_s)}
    if _at(time_s, 0.2):
        overrides["command"] = _command(
            "REQUEST_ACTION",
            time_s,
            requested_action="RTB",
            actions_count=2,
            elapsed_s=2.4,
        )
    elif _at(time_s, 0.5):
        overrides["command"] = _command(
            "DENY",
            time_s,
            approval_id="APR-0001",
            actions_count=1,
            elapsed_s=0.5,
        )
    elif _at(time_s, 0.7):
        overrides["command"] = _command(
            "TAKEOVER",
            time_s,
            actions_count=2,
            elapsed_s=2.9,
        )
    elif _at(time_s, 0.9):
        overrides["command"] = _command(
            "RECLAIM",
            time_s,
            requested_action="HITL",
            actions_count=2,
            elapsed_s=2.0,
        )
    elif _at(time_s, 2.2):
        overrides["command"] = _command(
            "TAKEOVER",
            time_s,
            actions_count=2,
            elapsed_s=2.5,
        )
    elif _at(time_s, 2.4):
        overrides["command"] = _command(
            "RECLAIM",
            time_s,
            requested_action="HITL",
            actions_count=2,
            elapsed_s=1.8,
        )
    elif _at(time_s, 2.6):
        overrides["command"] = _command(
            "TERMINATE",
            time_s,
            role="TEST_CONDUCTOR",
            operator_id="TC-01",
            actions_count=2,
            elapsed_s=2.0,
        )
    if 1.1 <= time_s < 1.6:
        overrides.update(
            {
                "authority_valid": False,
                "operational_rule_warnings": tuple(
                    f"BENCH_RULE_{index:02d}" for index in range(1, 13)
                ),
                "payload": PayloadDisplayView(
                    valid=True,
                    payload_quality=0.2,
                    cargo_lock_state="FAULT",
                    monitor_only=True,
                ),
                "weather_ok": False,
                "nav_confidence": 0.5,
                "nav_uncertainty_m": 3.5,
                "energy_remaining_fraction": 0.08,
                "energy_margin_m": -150.0,
                "p6": _p6(
                    energy_status="RTB_REQUIRED",
                    energy_action="RTB",
                    energy_margin_m=-150.0,
                    daa_alert="WARNING",
                    daa_action="AVOID",
                    daa_min_separation_m=18.0,
                    geofence_status="WARNING",
                ),
            }
        )
        if _at(time_s, 1.5):
            overrides["acknowledge_alert_ids"] = (
                "ALRT:AUTHORITY_INVALID_SAFE",
                "ALRT:EMERGENCY_LAND_ACTIVE",
            )
    return _inputs(time_s, **overrides)


def _eval_hmi_benchmark_alerts(result: ScenarioResult) -> dict[str, object]:
    latencies = [output.hmi.display_latency_ms for output in result.outputs]
    alert_counts = [output.hmi.alert_count for output in result.outputs]
    visible_counts = [len(output.hmi.alerts) for output in result.outputs]
    dropped_counts = [output.hmi.dropped_alerts for output in result.outputs]
    burst_outputs = [
        output
        for time_s, output in zip(result.times, result.outputs, strict=True)
        if 1.1 <= time_s < 1.6
    ]
    burst_peak = max(burst_outputs, key=lambda output: output.hmi.alert_count)
    burst_critical = [alert for alert in burst_peak.hmi.alerts if alert.severity == "CRITICAL"]
    acknowledged_critical = [
        alert
        for output in burst_outputs
        for alert in output.hmi.alerts
        if alert.severity == "CRITICAL" and alert.acknowledged
    ]
    accepted_commands: list[AutonomyOutput] = [
        output
        for output in result.outputs
        if output.command_validation is not None and output.command_validation.accepted
    ]
    accepted_kinds = [
        output.command_validation.kind for output in accepted_commands if output.command_validation
    ]
    all_command_attempts = [
        output for output in result.outputs if output.command_validation is not None
    ]
    max_actions = max(
        (
            output.command_validation.actions_count
            for output in all_command_attempts
            if output.command_validation
        ),
        default=0,
    )
    max_elapsed = max(
        (
            output.command_validation.elapsed_s
            for output in all_command_attempts
            if output.command_validation
        ),
        default=0.0,
    )
    final = result.final
    checks = {
        "latency_bounded": max(latencies) <= 200.0 + 1e-9,
        "latency_formula_peak": any(abs(value - 200.0) < 1e-9 for value in latencies),
        "noncritical_suppressed_in_burst": max(dropped_counts) > 0,
        "critical_alerts_never_suppressed": len(burst_critical) >= 3,
        "burst_retains_max_noncritical": len(burst_peak.hmi.alerts) == len(burst_critical) + 8,
        "all_burst_alerts_visible_within_frame": burst_peak.hmi.alert_count
        >= len(burst_peak.hmi.alerts),
        "operator_acknowledgement_applied": len(acknowledged_critical) >= 1,
        "corrected_command_sequence": accepted_kinds
        == [
            "REQUEST_ACTION",
            "DENY",
            "TAKEOVER",
            "RECLAIM",
            "TAKEOVER",
            "RECLAIM",
            "TERMINATE",
        ],
        "all_command_attempts_accepted": len(all_command_attempts) == len(accepted_commands),
        "two_action_limit": max_actions <= 2 and max_actions > 0,
        "three_second_limit": max_elapsed <= 3.0 + 1e-9,
        "final_terminated_latched": final.authority.state == "TERMINATED_LATCHED"
        and final.manual.latched is True,
        "final_critical_alert_present": any(
            alert.severity == "CRITICAL" and alert.code == "TERMINATION_LATCHED"
            for alert in final.hmi.alerts
        ),
    }
    return _finish(
        result,
        checks,
        max_display_latency_ms=round(max(latencies), 6),
        min_display_latency_ms=round(min(latencies), 6),
        max_alert_count=max(alert_counts),
        max_visible_alerts=max(visible_counts),
        max_dropped_alerts=max(dropped_counts),
        burst_peak_alert_count=burst_peak.hmi.alert_count,
        burst_peak_visible=len(burst_peak.hmi.alerts),
        burst_peak_critical=len(burst_critical),
        burst_peak_dropped=burst_peak.hmi.dropped_alerts,
        acknowledged_critical_alert_count=len(acknowledged_critical),
        accepted_command_kinds=",".join(accepted_kinds),
        max_command_actions=max_actions,
        max_command_elapsed_s=round(max_elapsed, 6),
        final_display_confirmation=(
            final.command_validation.display_confirmation if final.command_validation else ""
        ),
        final_display_latency_ms=round(final.hmi.display_latency_ms, 6),
        final_alert_count=final.hmi.alert_count,
    )


def build_scenario_catalogue() -> list[ScenarioDefinition]:
    """Return the complete deterministic 14-scenario P7 catalogue."""

    nominal_config = SystemConfig(
        authority=AuthorityConfig(initial_mode="HOTL", countdown_s=10.0),
        tasks=TASKS_NOMINAL,
        resources=RESOURCES_NOMINAL,
    )
    hitl_config = SystemConfig(
        authority=AuthorityConfig(initial_mode="HITL", countdown_s=12.0, default_action="RTB"),
        tasks=TASKS_NOMINAL,
        resources=RESOURCES_NOMINAL,
    )
    countdown_config = SystemConfig(
        authority=AuthorityConfig(initial_mode="HITL", countdown_s=4.0, default_action="RTB"),
        tasks=TASKS_NOMINAL,
        resources=RESOURCES_NOMINAL,
    )
    transfer_config = SystemConfig(
        authority=AuthorityConfig(initial_mode="HITL", countdown_s=10.0),
        tasks=TASKS_ROTATE,
        resources=RESOURCES_NOMINAL[:1],
    )
    hmi_config = SystemConfig(
        authority=AuthorityConfig(initial_mode="HITL", countdown_s=12.0),
        tasks=TASKS_NOMINAL,
        resources=RESOURCES_NOMINAL,
    )
    return [
        ScenarioDefinition(
            name="mission_nominal",
            description="Nominal phase progression, priority task ordering, sensor allocation, and civil fleet sharing.",
            kind="mission",
            config=nominal_config,
            duration_s=6.0,
            dt_s=0.5,
            input_at=_mission_nominal_input,
            evaluate=_eval_mission_nominal,
        ),
        ScenarioDefinition(
            name="hitl_approval_approved",
            description="HITL RTB request enters APPROVAL_PENDING and executes on authenticated approval within countdown.",
            kind="authority",
            config=hitl_config,
            duration_s=5.0,
            dt_s=0.5,
            input_at=_hitl_approval_input,
            evaluate=_eval_hitl_approval_approved,
        ),
        ScenarioDefinition(
            name="hitl_countdown_expired",
            description="Unanswered HITL approval countdown expires and executes the declared RTB default action.",
            kind="authority",
            config=countdown_config,
            duration_s=7.0,
            dt_s=0.5,
            input_at=_hitl_countdown_input,
            evaluate=_eval_hitl_countdown_expired,
        ),
        ScenarioDefinition(
            name="authority_transfer_reclaim",
            description="Operator takeover cancels approval, blocks commands, and explicit HOTL reclaim restores autonomous task change.",
            kind="authority",
            config=transfer_config,
            duration_s=5.0,
            dt_s=0.5,
            input_at=_authority_transfer_input,
            evaluate=_eval_authority_transfer_reclaim,
        ),
        ScenarioDefinition(
            name="authority_invalid_failsafe",
            description="Invalid authority enters INVALID_SAFE, blocks commands, triggers HOLD, and requires explicit takeover.",
            kind="authority",
            config=hitl_config,
            duration_s=6.0,
            dt_s=0.5,
            input_at=_authority_invalid_input,
            evaluate=_eval_authority_invalid_failsafe,
        ),
        ScenarioDefinition(
            name="datalink_loss_rtb",
            description="Freshness/packet/auth link-health score decays across thresholds and triggers RTB to HOME-PAD.",
            kind="failsafe",
            config=nominal_config,
            duration_s=6.0,
            dt_s=0.5,
            input_at=_datalink_loss_rtb_input,
            evaluate=_eval_datalink_loss_rtb,
        ),
        ScenarioDefinition(
            name="datalink_loss_energy_low",
            description="Energy early-return and datalink-loss RTB triggers coexist; all triggers logged and energy source selected.",
            kind="failsafe",
            config=nominal_config,
            duration_s=5.0,
            dt_s=0.5,
            input_at=_datalink_loss_energy_low_input,
            evaluate=_eval_datalink_loss_energy_low,
        ),
        ScenarioDefinition(
            name="energy_emergency_land",
            description="Critical energy reserve outranks early return and executes lowest-risk EMERGENCY_LAND at the emergency site.",
            kind="failsafe",
            config=nominal_config,
            duration_s=4.0,
            dt_s=0.5,
            input_at=_energy_emergency_input,
            evaluate=_eval_energy_emergency_land,
        ),
        ScenarioDefinition(
            name="weather_geofence_priority",
            description="Geofence containment (priority 4) outranks weather RTB (priority 6); both triggers logged and mission suspended.",
            kind="failsafe",
            config=nominal_config,
            duration_s=4.0,
            dt_s=0.5,
            input_at=_weather_geofence_input,
            evaluate=_eval_weather_geofence_priority,
        ),
        ScenarioDefinition(
            name="daa_avoid_bvlos",
            description="BVLOS traffic conflict executes DAA_AVOID with autonomous authority and separation recommendation only.",
            kind="failsafe",
            config=nominal_config,
            duration_s=3.0,
            dt_s=0.5,
            input_at=_daa_bvlos_input,
            evaluate=_eval_daa_avoid_bvlos,
        ),
        ScenarioDefinition(
            name="landing_go_around",
            description="Landing go-around criterion triggers GO_AROUND with recovery backup site and HMI landing status.",
            kind="failsafe",
            config=nominal_config,
            duration_s=4.0,
            dt_s=0.5,
            input_at=_landing_go_around_input,
            evaluate=_eval_landing_go_around,
        ),
        ScenarioDefinition(
            name="manual_takeover_termination",
            description="Physical takeover, validated termination with deterministic actuator safing, rejected bad reset, and authorised ground reset.",
            kind="manual",
            config=hitl_config,
            duration_s=6.0,
            dt_s=0.5,
            input_at=_manual_input,
            evaluate=_eval_manual_takeover_termination,
        ),
        ScenarioDefinition(
            name="fleet_sharing_civil_standalone",
            description="Civil fleet sharing transitions NOMINAL -> DEGRADED with non-civil kind rejected -> UNAVAILABLE standalone without safety impact.",
            kind="fleet",
            config=nominal_config,
            duration_s=6.0,
            dt_s=0.5,
            input_at=_fleet_input,
            evaluate=_eval_fleet_sharing_civil_standalone,
        ),
        ScenarioDefinition(
            name="hmi_benchmark_alerts",
            description="Scripted alert burst benchmark: critical preservation, noncritical cap, latency <=200 ms, and two-action/three-second commands.",
            kind="hmi",
            config=hmi_config,
            duration_s=2.8,
            dt_s=0.1,
            input_at=_hmi_benchmark_input,
            evaluate=_eval_hmi_benchmark_alerts,
        ),
    ]


def scenario_by_name(name: str) -> ScenarioDefinition:
    for definition in build_scenario_catalogue():
        if definition.name == name:
            return definition
    raise KeyError(name)


def run_all_scenarios() -> dict[str, ScenarioResult]:
    return {definition.name: run_scenario(definition) for definition in build_scenario_catalogue()}
