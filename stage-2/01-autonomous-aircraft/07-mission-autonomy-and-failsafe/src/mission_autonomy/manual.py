"""Operator-command validation, test-safe manual takeover, termination, and reset."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from .models import (
    AutonomyInputs,
    GroundResetRequest,
    ManualSafetyStatus,
    OperatorCommand,
    TimelineEvent,
)


@dataclass(frozen=True)
class CommandPolicy:
    """Authentication, freshness, and two-action/three-second command limits."""

    max_actions: int = 2
    max_elapsed_s: float = 3.0
    max_age_s: float = 2.0
    require_nonce: bool = True
    operator_roles: tuple[str, ...] = ("OPERATOR", "TEST_CONDUCTOR")
    reset_roles: tuple[str, ...] = ("OPERATOR", "TEST_CONDUCTOR", "MAINTENANCE")

    def __post_init__(self) -> None:
        if self.max_actions < 1:
            raise ValueError("max_actions must be >= 1")
        if self.max_elapsed_s <= 0.0 or self.max_age_s <= 0.0:
            raise ValueError("Command time limits must be positive")
        if not self.operator_roles or not self.reset_roles:
            raise ValueError("Role lists must be non-empty")

    def validate_command(
        self,
        time_s: float,
        command: OperatorCommand,
        allowed_kinds: frozenset[str],
    ) -> tuple[bool, str, tuple[str, ...]]:
        """Validate authentication, freshness, role, action count, and elapsed time."""

        if command.kind not in allowed_kinds:
            return False, "UNSUPPORTED_COMMAND", ("UNSUPPORTED_COMMAND",)
        if not command.command_id.strip():
            return False, "COMMAND_ID_MISSING", ("COMMAND_ID_MISSING",)
        if not command.operator_id.strip():
            return False, "OPERATOR_ID_MISSING", ("OPERATOR_ID_MISSING",)
        if not command.authenticated:
            return False, "UNAUTHENTICATED", ("UNAUTHENTICATED", "SECURITY_EVENT")
        if command.role not in self.operator_roles:
            return False, "ROLE_NOT_AUTHORIZED", ("ROLE_NOT_AUTHORIZED", "SECURITY_EVENT")
        if self.require_nonce and not command.nonce.strip():
            return False, "NONCE_MISSING", ("NONCE_MISSING", "SECURITY_EVENT")
        if (
            not isinstance(command.actions_count, int)
            or isinstance(command.actions_count, bool)
            or command.actions_count < 1
        ):
            return False, "INVALID_ACTION_COUNT", ("INVALID_ACTION_COUNT",)
        if command.actions_count > self.max_actions:
            return False, "ACTION_LIMIT_EXCEEDED", ("ACTION_LIMIT_EXCEEDED",)
        if not math.isfinite(command.elapsed_s) or command.elapsed_s < 0.0:
            return False, "INVALID_ELAPSED", ("INVALID_ELAPSED",)
        if command.elapsed_s > self.max_elapsed_s:
            return False, "TIME_LIMIT_EXCEEDED", ("TIME_LIMIT_EXCEEDED",)
        if not math.isfinite(command.timestamp_s) or command.timestamp_s < 0.0:
            return False, "INVALID_TIMESTAMP", ("INVALID_TIMESTAMP",)
        age = time_s - command.timestamp_s
        if age < -1e-9:
            return False, "TIMESTAMP_IN_FUTURE", ("TIMESTAMP_IN_FUTURE",)
        if age > self.max_age_s + 1e-9:
            return False, "COMMAND_STALE", ("COMMAND_STALE", "SECURITY_EVENT")
        return True, "VALID", ()

    def validate_ground_reset(
        self,
        time_s: float,
        request: GroundResetRequest,
    ) -> tuple[bool, str, tuple[str, ...]]:
        """Validate an authorised ground reset after latched termination."""

        if not request.request_id.strip() or not request.operator_id.strip():
            return False, "RESET_ID_MISSING", ("RESET_ID_MISSING",)
        if not request.authenticated:
            return False, "UNAUTHENTICATED", ("UNAUTHENTICATED", "SECURITY_EVENT")
        if request.role not in self.reset_roles:
            return False, "ROLE_NOT_AUTHORIZED", ("ROLE_NOT_AUTHORIZED", "SECURITY_EVENT")
        if not request.on_ground:
            return False, "NOT_ON_GROUND", ("NOT_ON_GROUND",)
        if not math.isfinite(request.timestamp_s) or request.timestamp_s < 0.0:
            return False, "INVALID_TIMESTAMP", ("INVALID_TIMESTAMP",)
        age = time_s - request.timestamp_s
        if age < -1e-9:
            return False, "TIMESTAMP_IN_FUTURE", ("TIMESTAMP_IN_FUTURE",)
        if age > self.max_age_s + 1e-9:
            return False, "RESET_STALE", ("RESET_STALE", "SECURITY_EVENT")
        return True, "VALID", ()


@dataclass(frozen=True)
class ManualConfig:
    """Manual takeover/termination configuration."""

    policy: CommandPolicy = field(default_factory=CommandPolicy)
    termination_commands: frozenset[str] = frozenset({"TERMINATE"})
    takeover_commands: frozenset[str] = frozenset({"TAKEOVER"})


class ManualSafetyManager:
    """Validate test-safe manual takeover/termination and latch actuator safing."""

    def __init__(self, config: ManualConfig | None = None) -> None:
        self.config = config or ManualConfig()
        self._active = False
        self._latched = False
        self._control_mode = "AUTO"
        self._motor_cutoff = False
        self._surface_neutral = False
        self._vtol_thrust_zero = False
        self._feedback_ok = True
        self._last_feedback = "AUTO"
        self._flags: tuple[str, ...] = ()
        self._events: list[TimelineEvent] = []

    @property
    def latched(self) -> bool:
        return self._latched

    @property
    def active(self) -> bool:
        return self._active

    def drain_events(self) -> tuple[TimelineEvent, ...]:
        events = tuple(self._events)
        self._events.clear()
        return events

    def _record(self, time_s: float, kind: str, detail: str) -> None:
        self._events.append(TimelineEvent(time_s=time_s, kind=kind, detail=detail))

    def _build_status(self, flags: tuple[str, ...]) -> ManualSafetyStatus:
        safe_state = (
            self._motor_cutoff
            and self._surface_neutral
            and self._vtol_thrust_zero
            and self._feedback_ok
        )
        return ManualSafetyStatus(
            active=self._active,
            latched=self._latched,
            control_mode=self._control_mode,
            safe_state=safe_state,
            motor_cutoff=self._motor_cutoff,
            surface_neutral=self._surface_neutral,
            vtol_thrust_zero=self._vtol_thrust_zero,
            feedback_ok=self._feedback_ok,
            terminated_latched=self._latched,
            last_feedback=self._last_feedback,
            flags=flags,
        )

    def status(self) -> ManualSafetyStatus:
        return self._build_status(self._flags)

    def _clear_safing(self) -> None:
        self._active = False
        self._latched = False
        self._control_mode = "AUTO"
        self._motor_cutoff = False
        self._surface_neutral = False
        self._vtol_thrust_zero = False

    def release_takeover(self, time_s: float) -> None:
        """Release manual takeover after an explicit authorised reclaim."""

        if self._latched:
            self._flags = ("RECLAIM_REJECTED_TERMINATED",)
            self._last_feedback = "RECLAIM_REJECTED_TERMINATED"
            return
        if not self._active:
            self._flags = ("RECLAIM_NOOP",)
            return
        self._active = False
        self._control_mode = "AUTO"
        self._last_feedback = "MANUAL_TAKEOVER_RELEASED"
        self._flags = ("MANUAL_TAKEOVER_RELEASED",)
        self._record(time_s, "MANUAL_TAKEOVER_RELEASED", "AUTO")

    def update(
        self,
        inputs: AutonomyInputs,
        *,
        command: OperatorCommand | None = None,
    ) -> ManualSafetyStatus:
        """Process physical switch, validated takeover/termination, and ground reset."""

        time_s = inputs.time_s
        flags: list[str] = []
        self._feedback_ok = bool(inputs.manual_feedback_ok)

        if self._latched:
            if inputs.ground_reset is not None:
                ok, reason, reset_flags = self.config.policy.validate_ground_reset(
                    time_s, inputs.ground_reset
                )
                if ok:
                    self._clear_safing()
                    self._last_feedback = "GROUND_RESET_AUTHORIZED"
                    flags.append("GROUND_RESET_AUTHORIZED")
                    self._record(time_s, "GROUND_RESET_AUTHORIZED", inputs.ground_reset.request_id)
                else:
                    self._last_feedback = "GROUND_RESET_REJECTED_" + reason
                    flags.append("GROUND_RESET_REJECTED")
                    flags.extend(reset_flags)
                    self._record(time_s, "GROUND_RESET_REJECTED", reason)
            elif command is not None:
                flags.append("TERMINATION_LATCHED_COMMAND_IGNORED")
            if not self._feedback_ok:
                flags.append("MANUAL_FEEDBACK_FAULT")
            self._flags = tuple(dict.fromkeys(flags))
            return self._build_status(self._flags)

        if inputs.ground_reset is not None:
            flags.append("GROUND_RESET_IGNORED_NOT_LATCHED")

        if inputs.manual_takeover_switch:
            if not self._active or self._control_mode != "MANUAL_TAKEOVER":
                self._record(time_s, "PHYSICAL_MANUAL_TAKEOVER", "ENGAGED")
            self._active = True
            self._control_mode = "MANUAL_TAKEOVER"
            self._last_feedback = (
                "MANUAL_TAKEOVER_FEEDBACK_OK"
                if self._feedback_ok
                else "MANUAL_TAKEOVER_FEEDBACK_FAULT"
            )
            flags.append("PHYSICAL_MANUAL_TAKEOVER")
            if not self._feedback_ok:
                flags.append("MANUAL_FEEDBACK_FAULT")

        if command is not None and command.kind in self.config.termination_commands:
            self._active = True
            self._latched = True
            self._control_mode = "TERMINATED_LATCHED"
            self._motor_cutoff = True
            self._surface_neutral = True
            self._vtol_thrust_zero = True
            self._last_feedback = (
                "TERMINATION_FEEDBACK_OK" if self._feedback_ok else "TERMINATION_FEEDBACK_FAULT"
            )
            flags.append("TERMINATION_LATCHED")
            flags.append("ACTUATOR_SAFING_COMMANDED")
            if not self._feedback_ok:
                flags.append("MANUAL_FEEDBACK_FAULT")
            self._record(
                time_s,
                "TERMINATION_LATCHED",
                f"{command.command_id}:{command.operator_id}:{self._last_feedback}",
            )
        elif command is not None and command.kind in self.config.takeover_commands:
            if not self._active:
                self._record(time_s, "MANUAL_TAKEOVER_COMMAND", command.command_id)
            self._active = True
            self._control_mode = "MANUAL_TAKEOVER"
            self._last_feedback = (
                "MANUAL_TAKEOVER_FEEDBACK_OK"
                if self._feedback_ok
                else "MANUAL_TAKEOVER_FEEDBACK_FAULT"
            )
            flags.append("MANUAL_TAKEOVER_COMMAND")
            if not self._feedback_ok:
                flags.append("MANUAL_FEEDBACK_FAULT")

        self._flags = tuple(dict.fromkeys(flags))
        return self._build_status(self._flags)
