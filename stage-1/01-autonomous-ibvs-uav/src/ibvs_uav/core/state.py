"""Mission state machine for the IBVS UAV."""

from __future__ import annotations

from enum import Enum


class MissionState(str, Enum):
    """High-level mission states."""

    INIT = "INIT"
    TAKEOFF = "TAKEOFF"
    SEARCH = "SEARCH"
    TRACK = "TRACK"
    TERMINAL = "TERMINAL"
    RTL = "RTL"
    FAULT = "FAULT"


_ALLOWED: dict[MissionState, set[MissionState]] = {
    MissionState.INIT: {MissionState.TAKEOFF, MissionState.FAULT},
    MissionState.TAKEOFF: {MissionState.SEARCH, MissionState.RTL, MissionState.FAULT},
    MissionState.SEARCH: {MissionState.TRACK, MissionState.RTL, MissionState.FAULT},
    MissionState.TRACK: {
        MissionState.TERMINAL,
        MissionState.SEARCH,
        MissionState.RTL,
        MissionState.FAULT,
    },
    MissionState.TERMINAL: {MissionState.RTL, MissionState.FAULT},
    MissionState.RTL: {MissionState.FAULT},
    MissionState.FAULT: {MissionState.RTL, MissionState.INIT},
}


class InvalidTransition(ValueError):
    """Raised when a caller requests a transition not allowed by the mission graph."""


class MissionStateMachine:
    """Small, explicit mission state machine.

    Invalid transitions are rejected instead of silently changing mode. Entry points should
    treat the exception as a fault and command their safe path (payload SAFE, RTL).
    """

    def __init__(self, initial: MissionState = MissionState.INIT) -> None:
        self._state = MissionState(initial)

    @property
    def state(self) -> MissionState:
        return self._state

    def can_transition(self, target: MissionState) -> bool:
        return target in _ALLOWED[self._state]

    def transition(self, target: MissionState) -> MissionState:
        target = MissionState(target)
        if not self.can_transition(target):
            raise InvalidTransition(f"{self._state.value} -> {target.value} is not allowed")
        self._state = target
        return self._state

    def fault(self) -> MissionState:
        """Enter the fault state from any non-fault state."""

        if self._state is not MissionState.FAULT:
            self._state = MissionState.FAULT
        return self._state

    def reset(self) -> MissionState:
        """Manual reset back to ``INIT`` (call only after the vehicle is safe)."""

        self._state = MissionState.INIT
        return self._state
