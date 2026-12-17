"""Integrated P7 mission autonomy, authority, failsafe, manual-safety, and HMI supervisor."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from .authority import AUTHORITY_COMMAND_KINDS, AuthorityConfig, AuthorityManager
from .failsafe import FailsafeConfig, FailsafeManager
from .hmi import (
    HmiConfig,
    HmiManager,
    compute_daa_authority,
    derive_rule_warnings,
)
from .manual import CommandPolicy, ManualConfig, ManualSafetyManager
from .mission import MissionManager
from .models import (
    PHASES,
    AutonomyInputs,
    AutonomyOutput,
    CommandValidation,
    FailsafeInputs,
    MissionStatus,
    SensorResource,
    TaskItem,
    TimelineEvent,
)

ALL_COMMAND_KINDS: frozenset[str] = AUTHORITY_COMMAND_KINDS | frozenset({"TERMINATE"})
DIRECTIVE_ACTIONS: frozenset[str] = frozenset({"RTB", "DIVERT", "LAND_PREAPPROVED", "GO_AROUND"})
CONFIRMATION_KINDS: frozenset[str] = frozenset({"TAKEOVER", "TERMINATE", "REQUEST_ACTION"})


@dataclass(frozen=True)
class SystemConfig:
    """Configuration for the complete P7 supervisor."""

    authority: AuthorityConfig = field(default_factory=AuthorityConfig)
    failsafe: FailsafeConfig = field(default_factory=FailsafeConfig)
    manual: ManualConfig = field(default_factory=ManualConfig)
    hmi: HmiConfig = field(default_factory=HmiConfig)
    tasks: tuple[TaskItem, ...] = ()
    resources: tuple[SensorResource, ...] = ()
    default_sensor_kind: str = "CAMERA"


class MissionAutonomySystem:
    """Orchestrate mission, authority, manual-safety, failsafe, and HMI in one cycle."""

    def __init__(self, config: SystemConfig | None = None) -> None:
        self.config = config or SystemConfig()
        self.mission = MissionManager(
            self.config.tasks,
            self.config.resources,
            default_sensor_kind=self.config.default_sensor_kind,
        )
        self.authority = AuthorityManager(self.config.authority)
        self.failsafe = FailsafeManager(self.config.failsafe)
        self.manual = ManualSafetyManager(self.config.manual)
        self.hmi = HmiManager(self.config.hmi)
        self._operator_directive: str = "NONE"

    @property
    def policy(self) -> CommandPolicy:
        return self.config.manual.policy

    def _build_failsafe_inputs(
        self,
        inputs: AutonomyInputs,
        authority_state: str,
        operator_action: str,
        planning_phase: str,
    ) -> FailsafeInputs:
        return FailsafeInputs(
            time_s=inputs.time_s,
            p6=inputs.p6,
            phase=planning_phase,
            health_overall=inputs.health_overall,
            nav_valid=inputs.nav_valid,
            nav_confidence=inputs.nav_confidence,
            nav_uncertainty_m=inputs.nav_uncertainty_m,
            authority_invalid=authority_state == "INVALID_SAFE",
            operator_action=operator_action,
            datalink_valid=inputs.datalink_valid,
            datalink_age_s=inputs.datalink_age_s,
            datalink_packet_ok_rate=inputs.datalink_packet_ok_rate,
            datalink_auth_ok_rate=inputs.datalink_auth_ok_rate,
            weather_ok=inputs.weather_ok,
            energy_margin_m=inputs.energy_margin_m,
            energy_remaining_fraction=inputs.energy_remaining_fraction,
            recovery_site_available=inputs.recovery_site_available,
            recovery_site_id=inputs.recovery_site_id,
            recovery_site_authorized=inputs.recovery_site_authorized,
            emergency_site_available=inputs.emergency_site_available,
            emergency_site_id=inputs.emergency_site_id,
            divert_site_available=inputs.divert_site_available,
            divert_site_id=inputs.divert_site_id,
            hold_capable=inputs.hold_capable,
            termination_requested=self.manual.latched,
            unknown_trigger=inputs.unknown_trigger,
        )

    def _run_mission(
        self,
        inputs: AutonomyInputs,
        failsafe_active: bool,
        failsafe_action: str,
        rotate_task: bool,
        events: list[TimelineEvent],
    ) -> MissionStatus:
        health_ok = inputs.health_overall.strip().upper() in {"NOMINAL", "DEGRADED"}
        mission = self.mission.update(
            inputs.time_s,
            requested_phase=inputs.requested_phase,
            failsafe_active=failsafe_active,
            failsafe_action=failsafe_action,
            health_ok=health_ok,
            fleet_report=inputs.fleet,
        )
        events.extend(self.mission.drain_events())
        if rotate_task:
            self.mission.rotate_tasks(inputs.time_s, mission.phase)
            events.extend(self.mission.drain_events())
            mission = self.mission.update(
                inputs.time_s,
                requested_phase=inputs.requested_phase,
                failsafe_active=failsafe_active,
                failsafe_action=failsafe_action,
                health_ok=health_ok,
                fleet_report=inputs.fleet,
            )
            events.extend(self.mission.drain_events())
        return mission

    def update(self, inputs: AutonomyInputs) -> AutonomyOutput:
        """Run one deterministic P7 supervision cycle. No cargo-release command is produced."""

        events: list[TimelineEvent] = []
        link = self.failsafe.link_health(inputs)
        command = inputs.operator_command
        cmd_ok = False
        cmd_reason = "NO_COMMAND"
        cmd_flags: tuple[str, ...] = ()
        if command is not None:
            if not link.link_ok:
                cmd_ok = False
                cmd_reason = "DATALINK_INVALID"
                cmd_flags = ("DATALINK_INVALID", "SECURITY_EVENT")
            else:
                cmd_ok, cmd_reason, cmd_flags = self.policy.validate_command(
                    inputs.time_s,
                    command,
                    ALL_COMMAND_KINDS,
                )
            if not cmd_ok:
                events.append(
                    TimelineEvent(
                        time_s=inputs.time_s,
                        kind="COMMAND_VALIDATION_REJECTED",
                        detail=f"{command.kind}:{cmd_reason}",
                    )
                )

        manual = self.manual.update(inputs, command=command if cmd_ok else None)
        events.extend(self.manual.drain_events())

        authority_command = (
            command if cmd_ok and command is not None and command.kind != "TERMINATE" else None
        )
        authority = self.authority.update(
            inputs,
            link_ok=link.link_ok,
            failsafe_action="TERMINATE" if self.manual.latched else "NONE",
            command=authority_command,
        )
        events.extend(self.authority.drain_events())
        outcome = self.authority.last_outcome

        if (
            outcome is not None
            and outcome.accepted
            and command is not None
            and command.kind == "RECLAIM"
        ):
            self.manual.release_takeover(inputs.time_s)
            events.extend(self.manual.drain_events())
            manual = self.manual.status()

        if (
            "GROUND_RESET_AUTHORIZED" in manual.flags
            or "GROUND_RESET_AUTHORIZED" in authority.flags
        ):
            self._operator_directive = "NONE"

        directive: str | None = None
        if outcome is not None and outcome.accepted:
            executed = outcome.executed_action
            if executed in DIRECTIVE_ACTIONS:
                directive = executed
            elif executed in {"TAKEOVER", "RECLAIM"} or (
                executed is not None and executed.startswith("MODE_")
            ):
                self._operator_directive = "NONE"
        if (
            "COUNTDOWN_EXPIRED" in authority.flags
            and authority.executed_action in DIRECTIVE_ACTIONS
        ):
            directive = authority.executed_action
        if directive is not None:
            self._operator_directive = directive

        requested_phase = inputs.requested_phase.strip().upper()
        planning_phase = requested_phase if requested_phase in PHASES else self.mission.phase
        failsafe_inputs = self._build_failsafe_inputs(
            inputs,
            authority.state,
            self._operator_directive,
            planning_phase,
        )
        failsafe = self.failsafe.update(failsafe_inputs)
        events.extend(self.failsafe.drain_events())

        rotate_task = bool(
            outcome is not None
            and outcome.accepted
            and outcome.executed_action == "MISSION_TASK_CHANGE"
        )
        mission = self._run_mission(
            inputs,
            failsafe.active,
            failsafe.action,
            rotate_task,
            events,
        )

        daa_authority = compute_daa_authority(inputs, link.link_ok)
        rule_warnings = derive_rule_warnings(
            inputs,
            authority,
            failsafe,
            mission,
            manual,
        )

        command_validation: CommandValidation | None = None
        if command is not None:
            accepted = False
            reason = cmd_reason
            executed_action: str | None = None
            requires_approval = False
            approval_id: str | None = None
            validation_flags: list[str] = list(cmd_flags)
            if not cmd_ok:
                accepted = False
                reason = cmd_reason
            elif command.kind == "TERMINATE":
                if manual.latched:
                    accepted = True
                    reason = "TERMINATION_LATCHED"
                    executed_action = "TERMINATE"
                    if not manual.feedback_ok:
                        validation_flags.append("MANUAL_FEEDBACK_FAULT")
                else:
                    accepted = False
                    reason = "TERMINATION_NOT_APPLIED"
            elif outcome is not None:
                accepted = outcome.accepted
                reason = outcome.reason
                executed_action = outcome.executed_action
                requires_approval = outcome.requires_approval
                approval_id = outcome.approval_id
                validation_flags.extend(outcome.flags)
            else:
                accepted = False
                reason = "INTERNAL_NO_OUTCOME"
            requires_confirmation = command.kind in CONFIRMATION_KINDS
            if accepted:
                if requires_approval and executed_action is None:
                    display_confirmation = (
                        f"CONFIRMED:{command.kind}:APPROVAL_PENDING:{approval_id or 'NONE'}"
                    )
                else:
                    detail = executed_action or command.requested_action or "OK"
                    display_confirmation = f"CONFIRMED:{command.kind}:{detail}"
            else:
                display_confirmation = f"REJECTED:{command.kind}:{reason}"
            command_validation = CommandValidation(
                accepted=accepted,
                reason=reason,
                command_id=command.command_id,
                kind=command.kind,
                operator_id=command.operator_id,
                authority_state=authority.state,
                authority_holder=authority.holder,
                requires_confirmation=requires_confirmation,
                display_confirmation=display_confirmation,
                actions_count=command.actions_count,
                elapsed_s=command.elapsed_s,
                flags=tuple(dict.fromkeys(validation_flags)),
            )

        hmi = self.hmi.build_frame(
            mission=mission,
            authority=authority,
            failsafe=failsafe,
            manual=manual,
            inputs=inputs,
            rule_warnings=rule_warnings,
            command_validation=command_validation,
            daa_authority=daa_authority,
        )

        flags: list[str] = []
        flags.extend(mission.flags)
        flags.extend(authority.flags)
        flags.extend(failsafe.flags)
        flags.extend(manual.flags)
        flags.extend(hmi.flags)
        return AutonomyOutput(
            time_s=inputs.time_s,
            mission=mission,
            authority=authority,
            failsafe=failsafe,
            manual=manual,
            hmi=hmi,
            command_validation=command_validation,
            daa_authority=daa_authority,
            rule_warnings=rule_warnings,
            events=tuple(events),
            flags=tuple(dict.fromkeys(flags)),
            valid=bool(mission.valid and math.isfinite(inputs.time_s)),
        )
