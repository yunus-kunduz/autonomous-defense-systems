"""Explicit mission-state transitions for the patrol UGV."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class MissionState(str, Enum):
    """High-level patrol state."""

    INIT = "INIT"
    IDLE = "IDLE"
    PATROL = "PATROL"
    RETURN = "RETURN"
    SAFE = "SAFE"
    FAULT = "FAULT"


class InvalidTransition(ValueError):
    """Raised when a requested mission transition is not in the graph."""


_ALLOWED: dict[MissionState, frozenset[MissionState]] = {
    MissionState.INIT: frozenset({MissionState.IDLE, MissionState.SAFE, MissionState.FAULT}),
    MissionState.IDLE: frozenset({MissionState.PATROL, MissionState.SAFE, MissionState.FAULT}),
    MissionState.PATROL: frozenset({MissionState.RETURN, MissionState.SAFE, MissionState.FAULT}),
    MissionState.RETURN: frozenset({MissionState.IDLE, MissionState.SAFE, MissionState.FAULT}),
    MissionState.SAFE: frozenset({MissionState.INIT, MissionState.FAULT}),
    MissionState.FAULT: frozenset({MissionState.INIT}),
}


@dataclass
class PatrolStateMachine:
    """Small guarded state machine; safe/fault outcomes are explicit."""

    state: MissionState = MissionState.INIT

    def can_transition(self, target: MissionState) -> bool:
        return target in _ALLOWED[self.state]

    def transition(self, target: MissionState) -> MissionState:
        target = MissionState(target)
        if not self.can_transition(target):
            raise InvalidTransition(
                f"invalid mission transition {self.state.value} -> {target.value}"
            )
        self.state = target
        return self.state

    def safe(self) -> MissionState:
        """Enter SAFE unless a sticky FAULT is already latched."""

        if self.state in {MissionState.SAFE, MissionState.FAULT}:
            return self.state
        return self.transition(MissionState.SAFE)

    def fault(self) -> MissionState:
        """Latch FAULT; repeated faults are idempotent."""

        if self.state is MissionState.FAULT:
            return self.state
        if self.state is MissionState.SAFE:
            self.state = MissionState.FAULT
            return self.state
        return self.transition(MissionState.FAULT)

    def reset(self) -> MissionState:
        """Reset a SAFE/FAULT mission to INIT; active missions must not reset silently."""

        if self.state not in {MissionState.SAFE, MissionState.FAULT}:
            raise InvalidTransition("only SAFE or FAULT missions can be reset")
        self.state = MissionState.INIT
        return self.state
