"""Autonomy levels, HITL/HOTL authority states, approvals, reclaim, and countdown."""

from __future__ import annotations

from dataclasses import dataclass, field

from .manual import CommandPolicy
from .models import (
    AUTHORITY_ACTIONS,
    AUTONOMY_LEVELS,
    ActionOutcome,
    AuthorityStatus,
    AutonomyInputs,
    OperatorCommand,
    TimelineEvent,
)

AUTHORITY_COMMAND_KINDS: frozenset[str] = frozenset(
    {"TAKEOVER", "RECLAIM", "SET_MODE", "REQUEST_ACTION", "APPROVE", "DENY"}
)
DEFAULT_ACTIONS: frozenset[str] = frozenset({"HOLD", "RTB", "LAND_PREAPPROVED"})
SITE_ACTIONS: frozenset[str] = frozenset({"RTB", "DIVERT", "LAND_PREAPPROVED"})


@dataclass(frozen=True)
class AuthorityConfig:
    """Authority policy, approval list, and intervention countdown defaults."""

    initial_mode: str = "HITL"
    approval_list: frozenset[str] = frozenset(AUTHORITY_ACTIONS)
    countdown_s: float = 12.0
    default_action: str = "HOLD"
    policy: CommandPolicy = field(default_factory=CommandPolicy)

    def __post_init__(self) -> None:
        if self.initial_mode not in {"HITL", "HOTL"}:
            raise ValueError("initial_mode must be HITL or HOTL")
        if self.countdown_s <= 0.0:
            raise ValueError("countdown_s must be positive")
        if self.default_action not in DEFAULT_ACTIONS:
            raise ValueError("default_action must be HOLD, RTB, or LAND_PREAPPROVED")
        if not self.approval_list.issubset(set(AUTHORITY_ACTIONS)):
            raise ValueError("approval_list contains unknown actions")


class AuthorityManager:
    """Deterministic HITL/HOTL authority and approval state machine."""

    def __init__(self, config: AuthorityConfig | None = None) -> None:
        self.config = config or AuthorityConfig()
        self._state = "INIT"
        self._preferred_mode = self.config.initial_mode
        self._level = "SUPERVISED"
        self._approval_id: str | None = None
        self._approval_action: str | None = None
        self._pending_at_s = 0.0
        self._deadline_s = 0.0
        self._approval_counter = 0
        self._executed_action: str | None = None
        self._transfer_state = "NONE"
        self._last_event = "INIT"
        self._clock_s = 0.0
        self._flags: tuple[str, ...] = ()
        self._last_outcome: ActionOutcome | None = None
        self._events: list[TimelineEvent] = []

    @property
    def state(self) -> str:
        return self._state

    @property
    def last_outcome(self) -> ActionOutcome | None:
        return self._last_outcome

    def drain_events(self) -> tuple[TimelineEvent, ...]:
        events = tuple(self._events)
        self._events.clear()
        return events

    def _record(self, time_s: float, kind: str, detail: str) -> None:
        self._events.append(TimelineEvent(time_s=time_s, kind=kind, detail=detail))

    def _holder(self) -> str:
        if self._state in {"HITL_READY", "HOTL_ACTIVE", "APPROVAL_PENDING"}:
            return "OPERATOR"
        if self._state in {"MANUAL_TAKEOVER", "TERMINATED_LATCHED"}:
            return "FCC_MANUAL"
        return "NONE"

    def _mode(self) -> str:
        if self._state in {"HITL_READY", "APPROVAL_PENDING"}:
            return "HITL"
        if self._state == "HOTL_ACTIVE":
            return "HOTL"
        if self._state == "MANUAL_TAKEOVER":
            return "MANUAL_TAKEOVER"
        return "INVALID"

    def _display_level(self) -> str:
        if self._state == "MANUAL_TAKEOVER":
            return "MANUAL"
        if self._state in {"INVALID_SAFE", "TERMINATED_LATCHED"}:
            return "INVALID"
        return self._level

    def _base_flags(self) -> list[str]:
        flags: list[str] = []
        if self._state == "APPROVAL_PENDING":
            flags.extend(("APPROVAL_PENDING", "AUTONOMOUS_ACTION_HELD"))
        elif self._state == "MANUAL_TAKEOVER":
            flags.extend(("MANUAL_TAKEOVER_ACTIVE", "AUTONOMOUS_COMMANDS_BLOCKED"))
        elif self._state == "INVALID_SAFE":
            flags.extend(("AUTHORITY_INVALID_SAFE", "AUTONOMOUS_COMMANDS_BLOCKED"))
        elif self._state == "TERMINATED_LATCHED":
            flags.extend(("TERMINATED_LATCHED", "AUTONOMOUS_COMMANDS_BLOCKED"))
        return flags

    def _status(self) -> AuthorityStatus:
        countdown = 0.0
        if self._state == "APPROVAL_PENDING":
            countdown = max(self._deadline_s - self._clock_s, 0.0)
        flags = tuple(dict.fromkeys((*self._base_flags(), *self._flags)))
        return AuthorityStatus(
            state=self._state,
            mode=self._mode(),
            level=self._display_level(),
            holder=self._holder(),
            approval_pending=self._state == "APPROVAL_PENDING",
            approval_id=self._approval_id,
            approval_action=self._approval_action,
            countdown_s=countdown,
            default_action=self.config.default_action,
            transfer_state=self._transfer_state,
            executed_action=self._executed_action,
            last_event=self._last_event,
            flags=flags,
        )

    def status(self) -> AuthorityStatus:
        return self._status()

    def _clear_approval(self) -> bool:
        was_pending = self._state == "APPROVAL_PENDING"
        self._approval_id = None
        self._approval_action = None
        self._pending_at_s = 0.0
        self._deadline_s = 0.0
        return was_pending

    def _enter_invalid(self, time_s: float, reason: str, flags: list[str]) -> None:
        if self._state != "INVALID_SAFE":
            if self._clear_approval():
                flags.append("APPROVAL_CANCELLED")
            self._state = "INVALID_SAFE"
            self._transfer_state = "NONE"
            self._last_event = reason
            self._record(time_s, "AUTHORITY_INVALID_SAFE", reason)
        flags.append("AUTHORITY_STATE_INVALID")

    def _enter_manual(self, time_s: float, reason: str, flags: list[str]) -> None:
        if self._state == "MANUAL_TAKEOVER":
            return
        previous_holder = self._holder()
        previous_state = self._state
        if self._clear_approval():
            flags.append("APPROVAL_CANCELLED")
        self._state = "MANUAL_TAKEOVER"
        self._transfer_state = "GRANTED"
        self._last_event = reason
        self._record(
            time_s,
            "AUTHORITY_TRANSFER",
            f"{previous_holder}->{self._holder()}:{previous_state}->MANUAL_TAKEOVER:{reason}",
        )

    def _latch_termination(self, time_s: float, reason: str, flags: list[str]) -> None:
        if self._state == "TERMINATED_LATCHED":
            return
        if self._clear_approval():
            flags.append("APPROVAL_CANCELLED")
        self._state = "TERMINATED_LATCHED"
        self._transfer_state = "GRANTED"
        self._last_event = reason
        self._record(
            time_s,
            "AUTHORITY_TERMINATED_LATCHED",
            f"{self._holder()}:{reason}",
        )

    def _resolve_default(self, inputs: AutonomyInputs) -> tuple[str, tuple[str, ...]]:
        action = self.config.default_action
        if action in SITE_ACTIONS and not (
            inputs.recovery_site_available
            and inputs.recovery_site_authorized
            and inputs.recovery_site_id.strip()
        ):
            return "HOLD", ("DEFAULT_ACTION_SITE_INVALID_FALLBACK_HOLD",)
        return action, ()

    def _finish(
        self,
        time_s: float,
        command: OperatorCommand,
        accepted: bool,
        reason: str,
        *,
        executed_action: str | None = None,
        requires_approval: bool = False,
        approval_id: str | None = None,
        flags: tuple[str, ...] = (),
    ) -> None:
        outcome = ActionOutcome(
            accepted=accepted,
            reason=reason,
            executed_action=executed_action,
            requires_approval=requires_approval,
            approval_id=approval_id,
            flags=flags,
        )
        self._last_outcome = outcome
        if accepted:
            self._record(
                time_s,
                "COMMAND_ACCEPTED",
                f"{command.kind}:{reason}:{executed_action or 'PENDING'}",
            )
        else:
            self._record(time_s, "COMMAND_REJECTED", f"{command.kind}:{reason}")

    def _process_command(
        self,
        command: OperatorCommand,
        time_s: float,
        inputs: AutonomyInputs,
        link_ok: bool,
        flags: list[str],
    ) -> None:
        kind = command.kind
        if not link_ok:
            self._finish(time_s, command, False, "DATALINK_INVALID", flags=("DATALINK_INVALID",))
            return

        if kind == "TAKEOVER":
            if self._state == "MANUAL_TAKEOVER":
                self._finish(time_s, command, False, "ALREADY_MANUAL")
                return
            if self._state == "TERMINATED_LATCHED":
                self._finish(time_s, command, False, "TERMINATED_LATCHED")
                return
            self._enter_manual(time_s, "OPERATOR_TAKEOVER", flags)
            self._executed_action = "TAKEOVER"
            self._finish(
                time_s,
                command,
                True,
                "OPERATOR_TAKEOVER",
                executed_action="TAKEOVER",
            )
            return

        if kind == "RECLAIM":
            if self._state != "MANUAL_TAKEOVER":
                self._transfer_state = "REJECTED"
                self._finish(time_s, command, False, "INVALID_STATE_FOR_COMMAND")
                return
            target = (command.requested_action or "").strip().upper()
            if target not in {"HITL", "HOTL"}:
                self._transfer_state = "REJECTED"
                self._finish(time_s, command, False, "REQUESTED_MODE_INVALID")
                return
            if not inputs.authority_valid:
                self._transfer_state = "REJECTED"
                self._finish(time_s, command, False, "RECLAIM_AUTHORITY_INVALID")
                return
            previous_holder = self._holder()
            self._preferred_mode = target
            self._state = "HITL_READY" if target == "HITL" else "HOTL_ACTIVE"
            self._transfer_state = "GRANTED"
            self._executed_action = "RECLAIM"
            self._last_event = "RECLAIM_GRANTED"
            self._record(
                time_s,
                "AUTHORITY_TRANSFER",
                f"{previous_holder}->{self._holder()}:MANUAL_TAKEOVER->{self._state}:RECLAIM_GRANTED",
            )
            self._finish(
                time_s,
                command,
                True,
                "RECLAIM_GRANTED",
                executed_action="RECLAIM",
            )
            return

        if kind == "SET_MODE":
            if self._state not in {"HITL_READY", "HOTL_ACTIVE"}:
                self._finish(time_s, command, False, "INVALID_STATE_FOR_COMMAND")
                return
            target = (command.requested_action or "").strip().upper()
            if target not in {"HITL", "HOTL"}:
                self._finish(time_s, command, False, "REQUESTED_MODE_INVALID")
                return
            new_state = "HITL_READY" if target == "HITL" else "HOTL_ACTIVE"
            if new_state == self._state:
                self._finish(time_s, command, True, "MODE_UNCHANGED")
                return
            old_state = self._state
            self._preferred_mode = target
            self._state = new_state
            self._transfer_state = "GRANTED"
            self._executed_action = f"MODE_{target}"
            self._last_event = "AUTHORITY_MODE_SWITCH"
            self._record(
                time_s,
                "AUTHORITY_TRANSFER",
                f"OPERATOR:{old_state}->{new_state}:MODE_SWITCH",
            )
            self._finish(
                time_s,
                command,
                True,
                "MODE_SWITCHED",
                executed_action=f"MODE_{target}",
            )
            return

        if kind == "REQUEST_ACTION":
            if self._state not in {"HITL_READY", "HOTL_ACTIVE"}:
                self._finish(time_s, command, False, "INVALID_STATE_FOR_COMMAND")
                return
            action = (command.requested_action or "").strip().upper()
            if action not in AUTHORITY_ACTIONS:
                self._finish(time_s, command, False, "UNKNOWN_ACTION")
                return
            if self._state == "HITL_READY" and action in self.config.approval_list:
                self._approval_counter += 1
                approval_id = f"APR-{self._approval_counter:04d}"
                self._state = "APPROVAL_PENDING"
                self._approval_id = approval_id
                self._approval_action = action
                self._pending_at_s = time_s
                self._deadline_s = time_s + self.config.countdown_s
                self._transfer_state = "NONE"
                self._last_event = "APPROVAL_REQUESTED"
                self._record(
                    time_s,
                    "APPROVAL_REQUESTED",
                    f"{approval_id}:{action}:{self.config.countdown_s:.3f}s",
                )
                self._finish(
                    time_s,
                    command,
                    True,
                    "APPROVAL_REQUESTED",
                    requires_approval=True,
                    approval_id=approval_id,
                )
                return
            self._executed_action = action
            self._last_event = f"ACTION_EXECUTED_{action}"
            self._record(time_s, "ACTION_EXECUTED", f"{action}:{command.command_id}")
            self._finish(
                time_s,
                command,
                True,
                "ACTION_EXECUTED",
                executed_action=action,
            )
            return

        if kind in {"APPROVE", "DENY"}:
            if self._state != "APPROVAL_PENDING":
                self._finish(time_s, command, False, "NO_APPROVAL_PENDING")
                return
            if command.approval_id != self._approval_id:
                self._finish(time_s, command, False, "APPROVAL_ID_MISMATCH")
                return
            approval_id = self._approval_id or ""
            action = self._approval_action or ""
            self._clear_approval()
            self._state = "HITL_READY"
            if kind == "APPROVE":
                self._executed_action = action
                self._last_event = "APPROVAL_APPROVED"
                self._record(time_s, "APPROVAL_APPROVED", f"{approval_id}:{action}")
                self._record(time_s, "ACTION_EXECUTED", f"{action}:{command.command_id}")
                self._finish(
                    time_s,
                    command,
                    True,
                    "APPROVAL_APPROVED",
                    executed_action=action,
                    approval_id=approval_id,
                )
            else:
                self._last_event = "APPROVAL_DENIED"
                self._record(time_s, "APPROVAL_DENIED", f"{approval_id}:{action}")
                self._finish(
                    time_s,
                    command,
                    True,
                    "APPROVAL_DENIED",
                    approval_id=approval_id,
                )
            return

        self._finish(time_s, command, False, "UNSUPPORTED_COMMAND")

    def update(
        self,
        inputs: AutonomyInputs,
        *,
        link_ok: bool,
        failsafe_action: str = "NONE",
        command: OperatorCommand | None = None,
    ) -> AuthorityStatus:
        """Advance authority state and process one pre-validated operator command."""

        time_s = inputs.time_s
        self._clock_s = time_s
        self._last_outcome = None
        flags: list[str] = []

        if self._state == "TERMINATED_LATCHED":
            if inputs.ground_reset is not None:
                ok, reason, reset_flags = self.config.policy.validate_ground_reset(
                    time_s, inputs.ground_reset
                )
                if ok:
                    self._state = "INIT"
                    self._executed_action = None
                    self._transfer_state = "GRANTED"
                    self._last_event = "GROUND_RESET_AUTHORIZED"
                    flags.append("GROUND_RESET_AUTHORIZED")
                    self._record(
                        time_s,
                        "GROUND_RESET_AUTHORIZED",
                        inputs.ground_reset.request_id,
                    )
                else:
                    flags.append("GROUND_RESET_REJECTED")
                    flags.extend(reset_flags)
                    self._last_event = "GROUND_RESET_REJECTED_" + reason
                    self._record(time_s, "GROUND_RESET_REJECTED", reason)
            self._flags = tuple(dict.fromkeys(flags))
            return self._status()

        if self._state == "INIT":
            if not inputs.authority_valid:
                self._enter_invalid(time_s, "AUTHORITY_INVALID_AT_INIT", flags)
            elif inputs.autonomy_level not in AUTONOMY_LEVELS or inputs.autonomy_level == "INVALID":
                self._enter_invalid(time_s, "AUTONOMY_LEVEL_INVALID_AT_INIT", flags)
            else:
                self._level = inputs.autonomy_level
                self._state = "HOTL_ACTIVE" if self._preferred_mode == "HOTL" else "HITL_READY"
                self._transfer_state = "NONE"
                self._last_event = "AUTHORITY_INITIALIZED"
                flags.append("AUTHORITY_INITIALIZED")
                self._record(
                    time_s,
                    "AUTHORITY_INITIALIZED",
                    f"{self._state}:{self._holder()}:{self._level}",
                )
            self._flags = tuple(dict.fromkeys(flags))
            return self._status()

        if failsafe_action == "TERMINATE":
            self._latch_termination(time_s, "FAILSAFE_TERMINATE", flags)
            self._flags = tuple(dict.fromkeys(flags))
            return self._status()

        if inputs.manual_takeover_switch:
            self._enter_manual(time_s, "PHYSICAL_MANUAL_TAKEOVER", flags)
            flags.append("PHYSICAL_TAKEOVER_PRIORITY")
            if command is not None:
                self._finish(
                    time_s,
                    command,
                    False,
                    "PHYSICAL_TAKEOVER_PRIORITY",
                    flags=("PHYSICAL_TAKEOVER_PRIORITY",),
                )
                flags.append("COMMAND_REJECTED")
            self._flags = tuple(dict.fromkeys(flags))
            return self._status()

        if inputs.autonomy_level not in AUTONOMY_LEVELS or inputs.autonomy_level == "INVALID":
            if self._state != "MANUAL_TAKEOVER":
                self._enter_invalid(time_s, "AUTONOMY_LEVEL_INVALID", flags)
            else:
                flags.append("LEVEL_INVALID_MANUAL_PRIORITY")
        elif not inputs.authority_valid:
            if self._state != "MANUAL_TAKEOVER":
                self._enter_invalid(time_s, "AUTHORITY_INVALID", flags)
            else:
                flags.append("AUTHORITY_INVALID_MANUAL_PRIORITY")
        else:
            self._level = inputs.autonomy_level

        if inputs.ground_reset is not None:
            flags.append("GROUND_RESET_IGNORED_NOT_LATCHED")

        if self._state == "APPROVAL_PENDING" and time_s >= self._deadline_s - 1e-12:
            pending_action = self._approval_action or "UNKNOWN"
            default, default_flags = self._resolve_default(inputs)
            self._clear_approval()
            self._state = "HITL_READY"
            self._executed_action = default
            self._last_event = "COUNTDOWN_EXPIRED_DEFAULT_EXECUTED"
            flags.extend(("COUNTDOWN_EXPIRED", "DEFAULT_ACTION_EXECUTED"))
            flags.extend(default_flags)
            self._record(
                time_s,
                "COUNTDOWN_EXPIRED",
                f"{pending_action}->{default}",
            )
            self._record(time_s, "ACTION_EXECUTED", f"{default}:countdown_expiry")

        if command is not None:
            self._process_command(command, time_s, inputs, link_ok, flags)
            outcome = self._last_outcome
            if outcome is not None:
                flags.append("COMMAND_ACCEPTED" if outcome.accepted else "COMMAND_REJECTED")
                flags.extend(outcome.flags)

        self._flags = tuple(dict.fromkeys(flags))
        return self._status()
