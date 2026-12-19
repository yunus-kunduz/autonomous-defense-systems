"""Launcher state machine with explicit fire-once behavior."""

from __future__ import annotations

from enum import Enum


class LauncherState(str, Enum):
    """Software launcher states."""

    SAFE = "SAFE"
    ARMED = "ARMED"
    FIRING = "FIRING"
    FIRED = "FIRED"
    FAULT = "FAULT"


_ALLOWED: dict[LauncherState, set[LauncherState]] = {
    LauncherState.SAFE: {LauncherState.ARMED, LauncherState.FAULT},
    LauncherState.ARMED: {LauncherState.FIRING, LauncherState.SAFE, LauncherState.FAULT},
    LauncherState.FIRING: {LauncherState.FIRED, LauncherState.FAULT},
    LauncherState.FIRED: {LauncherState.SAFE, LauncherState.FAULT},
    LauncherState.FAULT: {LauncherState.SAFE},
}


class InvalidLauncherTransition(ValueError):
    """Raised when a caller requests an invalid launcher transition."""


class LauncherStateMachine:
    """Prevent a second launch until an explicit safe reset."""

    def __init__(self, initial: LauncherState = LauncherState.SAFE) -> None:
        self._state = LauncherState(initial)

    @property
    def state(self) -> LauncherState:
        return self._state

    @property
    def fired(self) -> bool:
        return self._state in (LauncherState.FIRING, LauncherState.FIRED)

    def can_transition(self, target: LauncherState) -> bool:
        return target in _ALLOWED[self._state]

    def transition(self, target: LauncherState) -> LauncherState:
        target = LauncherState(target)
        if not self.can_transition(target):
            raise InvalidLauncherTransition(f"{self._state.value} -> {target.value} is not allowed")
        self._state = target
        return self._state

    def fire(self) -> bool:
        """Move SAFE -> ARMED -> FIRING.

        Returns ``False`` when a launch has already happened, so the caller can avoid
        pulsing the servo twice.
        """

        if self.fired:
            return False
        if self._state is LauncherState.SAFE:
            self.transition(LauncherState.ARMED)
        if self._state is LauncherState.ARMED:
            self.transition(LauncherState.FIRING)
            return True
        return False

    def mark_fired(self) -> LauncherState:
        if self._state is LauncherState.FIRING:
            return self.transition(LauncherState.FIRED)
        return self._state

    def fault(self) -> LauncherState:
        if self._state is not LauncherState.FAULT:
            self._state = LauncherState.FAULT
        return self._state

    def reset(self) -> LauncherState:
        """Manual reset after the launcher is physically safe."""

        self._state = LauncherState.SAFE
        return self._state
