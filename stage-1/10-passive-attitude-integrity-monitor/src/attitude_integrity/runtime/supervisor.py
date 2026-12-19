"""Heartbeat and stale-data supervisor skeleton.

The supervisor is deliberately independent of attitude estimation, guidance, navigation, and
flight control. Entry points should consult it before processing attitude observations, and
should force their safe path when ``require_ok`` raises or ``check`` returns ``STALE``/``FAULT``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum

from .clock import Clock, SystemClock


class SupervisorState(str, Enum):
    """Safe-state supervisor status."""

    OK = "OK"
    STALE = "STALE"
    FAULT = "FAULT"


class SupervisorError(RuntimeError):
    """Raised when a caller requires an OK supervisor but it is not safe."""


@dataclass(frozen=True)
class SupervisorConfig:
    """Heartbeat freshness limit."""

    stale_after_s: float = 0.5

    def __post_init__(self) -> None:
        if not math.isfinite(self.stale_after_s) or self.stale_after_s <= 0.0:
            raise ValueError("stale_after_s must be finite and positive")


@dataclass
class Supervisor:
    """Track a heartbeat and fail safe when it becomes stale or explicitly faulty."""

    config: SupervisorConfig = field(default_factory=SupervisorConfig)
    clock: Clock = field(default_factory=SystemClock)
    _state: SupervisorState = field(init=False, default=SupervisorState.STALE)
    _last_heartbeat_s: float | None = field(init=False, default=None)
    _reason: str | None = field(init=False, default="not-started")

    @property
    def state(self) -> SupervisorState:
        return self._state

    @property
    def reason(self) -> str | None:
        return self._reason

    @property
    def last_heartbeat_s(self) -> float | None:
        return self._last_heartbeat_s

    def heartbeat(self, now_s: float | None = None) -> SupervisorState:
        """Record a fresh heartbeat. A fault is sticky until ``reset``."""

        if self._state is SupervisorState.FAULT:
            return self._state
        try:
            now = self._now(now_s)
        except SupervisorError as exc:
            return self.fault(str(exc))
        if self._last_heartbeat_s is not None and now < self._last_heartbeat_s:
            return self.fault("clock-went-backwards")
        self._last_heartbeat_s = now
        self._state = SupervisorState.OK
        self._reason = None
        return self._state

    def check(self, now_s: float | None = None) -> SupervisorState:
        """Re-evaluate freshness without changing the heartbeat timestamp."""

        if self._state is SupervisorState.FAULT:
            return self._state
        if self._last_heartbeat_s is None:
            self._state = SupervisorState.STALE
            self._reason = "no-heartbeat"
            return self._state
        try:
            now = self._now(now_s)
        except SupervisorError as exc:
            return self.fault(str(exc))
        age = now - self._last_heartbeat_s
        if age < 0.0:
            return self.fault("clock-went-backwards")
        if age > self.config.stale_after_s:
            self._state = SupervisorState.STALE
            self._reason = "heartbeat-stale"
            return self._state
        self._state = SupervisorState.OK
        self._reason = None
        return self._state

    def is_ok(self, now_s: float | None = None) -> bool:
        return self.check(now_s) is SupervisorState.OK

    def require_ok(self, now_s: float | None = None) -> None:
        """Raise unless the supervisor is currently OK."""

        state = self.check(now_s)
        if state is not SupervisorState.OK:
            raise SupervisorError(f"supervisor is {state.value}: {self._reason or 'unknown'}")

    def fault(self, reason: str) -> SupervisorState:
        """Latch a fault. Only an explicit ``reset`` clears it.

        ``fault`` must always fail closed, even if the caller only has an empty exception
        message. An empty reason is recorded as ``unspecified-fault``.
        """

        self._state = SupervisorState.FAULT
        self._reason = reason.strip() or "unspecified-fault"
        return self._state

    def reset(self) -> SupervisorState:
        """Clear a fault and return to the safe, not-yet-ready state."""

        self._state = SupervisorState.STALE
        self._last_heartbeat_s = None
        self._reason = "reset"
        return self._state

    def _now(self, now_s: float | None) -> float:
        value = self.clock.monotonic() if now_s is None else now_s
        if not math.isfinite(value):
            raise SupervisorError("clock is not finite")
        return float(value)
