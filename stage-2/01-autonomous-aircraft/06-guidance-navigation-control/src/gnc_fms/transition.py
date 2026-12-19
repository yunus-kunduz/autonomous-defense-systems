"""Hybrid hover-to-wing and wing-to-hover transition supervision with abort logic."""

from __future__ import annotations

from dataclasses import dataclass

from .envelope import FlightEnvelope
from .models import NavSolution, clamp


@dataclass(frozen=True)
class TransitionStatus:
    """Transition state, target wing blend, and abort/recovery reasons."""

    state: str
    target_eta: float
    progress: float
    abort: bool
    safe_recovery: bool
    flags: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, object]:
        return {
            "state": self.state,
            "target_eta": round(float(self.target_eta), 6),
            "progress": round(float(self.progress), 6),
            "abort": bool(self.abort),
            "safe_recovery": bool(self.safe_recovery),
            "flags": list(self.flags),
        }


class TransitionManager:
    """Enforce transition corridor/preconditions and deterministic abort behaviour."""

    def __init__(self, envelope: FlightEnvelope | None = None) -> None:
        self.envelope = envelope or FlightEnvelope()
        self.state = "HOVER"
        self.requested = "HOVER"
        self.target_eta = 0.0
        self._transition_start_s: float | None = None
        self._start_altitude_m: float | None = None
        self._last_eta = 0.0

    def reset(self) -> None:
        self.state = "HOVER"
        self.requested = "HOVER"
        self.target_eta = 0.0
        self._transition_start_s = None
        self._start_altitude_m = None
        self._last_eta = 0.0

    def request(self, mode: str) -> None:
        normalized = mode.strip().upper()
        if normalized not in {"HOVER", "WING"}:
            raise ValueError("Transition request must be HOVER or WING")
        self.requested = normalized

    def _abort_to_hover(self, reason: str, flags: list[str]) -> TransitionStatus:
        self.state = "ABORT_TO_HOVER"
        self.target_eta = 0.0
        flags.append(reason)
        return TransitionStatus(
            state=self.state,
            target_eta=self.target_eta,
            progress=self._last_eta,
            abort=True,
            safe_recovery=False,
            flags=tuple(flags),
        )

    def _safe_wing_recovery(self, reason: str, flags: list[str]) -> TransitionStatus:
        self.state = "SAFE_WING_RECOVERY"
        self.target_eta = 1.0
        flags.append(reason)
        return TransitionStatus(
            state=self.state,
            target_eta=self.target_eta,
            progress=self._last_eta,
            abort=False,
            safe_recovery=True,
            flags=tuple(flags),
        )

    def update(
        self,
        nav: NavSolution,
        time_s: float,
        eta: float,
        health_ok: bool = True,
        thrust_available_fraction: float = 1.0,
    ) -> TransitionStatus:
        flags: list[str] = []
        eta = clamp(float(eta), 0.0, 1.0)
        self._last_eta = eta
        env = self.envelope

        if not nav.valid:
            return self._abort_to_hover("NAV_INVALID_ABORT", flags)
        if not health_ok or thrust_available_fraction < 0.5:
            if eta > 0.02 or self.state in {"TRANSITION_TO_WING", "WING"}:
                return self._abort_to_hover("HEALTH_OR_THRUST_ABORT", flags)
            self.state = "HOVER"
            self.target_eta = 0.0
            flags.append("HEALTH_HOLD")
            return TransitionStatus(
                state=self.state,
                target_eta=0.0,
                progress=eta,
                abort=False,
                safe_recovery=False,
                flags=tuple(flags),
            )

        if self.state == "ABORT_TO_HOVER":
            self.target_eta = 0.0
            if eta <= 0.02:
                self.state = "HOVER"
            return TransitionStatus(
                state=self.state,
                target_eta=0.0,
                progress=eta,
                abort=self.state == "ABORT_TO_HOVER",
                safe_recovery=False,
                flags=tuple(flags),
            )

        if self.state == "SAFE_WING_RECOVERY":
            self.target_eta = 1.0
            if eta >= 0.98:
                self.state = "WING"
            return TransitionStatus(
                state=self.state,
                target_eta=1.0,
                progress=eta,
                abort=False,
                safe_recovery=self.state == "SAFE_WING_RECOVERY",
                flags=tuple(flags),
            )

        # A cross request during an active transition must not strand the state
        # machine: reverse the transition target so the state still resolves from
        # eta alone. The reversed leg is measured from the reversal point.
        if self.requested == "HOVER" and self.state == "TRANSITION_TO_WING":
            self.state = "TRANSITION_TO_HOVER"
            self.target_eta = 0.0
            self._transition_start_s = time_s
            self._start_altitude_m = nav.altitude_m
            flags.append("TRANSITION_REQUEST_REVERSED")
        elif self.requested == "WING" and self.state == "TRANSITION_TO_HOVER":
            self.state = "TRANSITION_TO_WING"
            self.target_eta = 1.0
            self._transition_start_s = time_s
            self._start_altitude_m = nav.altitude_m
            flags.append("TRANSITION_REQUEST_REVERSED")

        if self.requested == "WING":
            if self.state == "HOVER":
                if nav.altitude_m < env.transition_min_altitude_m:
                    flags.append("TRANSITION_ALTITUDE_LOW")
                    self.target_eta = 0.0
                    return TransitionStatus(
                        state="HOVER",
                        target_eta=0.0,
                        progress=eta,
                        abort=False,
                        safe_recovery=False,
                        flags=tuple(flags),
                    )
                self.state = "TRANSITION_TO_WING"
                self.target_eta = 1.0
                self._transition_start_s = time_s
                self._start_altitude_m = nav.altitude_m
            if self.state == "WING":
                self.target_eta = 1.0
                return TransitionStatus(
                    state="WING",
                    target_eta=1.0,
                    progress=eta,
                    abort=False,
                    safe_recovery=False,
                    flags=tuple(flags),
                )

            if self.state == "TRANSITION_TO_WING":
                self.target_eta = 1.0
                if self._transition_start_s is None:
                    self._transition_start_s = time_s
                if self._start_altitude_m is None:
                    self._start_altitude_m = nav.altitude_m
                altitude_loss = self._start_altitude_m - nav.altitude_m
                if altitude_loss > env.max_transition_altitude_loss_m:
                    return self._abort_to_hover("TRANSITION_ALTITUDE_LOSS", flags)
                if eta > 0.60 and nav.horizontal_speed_mps < env.transition_min_speed_mps:
                    return self._abort_to_hover("TRANSITION_AIRSPEED_LOW", flags)
                if nav.horizontal_speed_mps > env.transition_max_speed_mps + 0.5:
                    return self._abort_to_hover("TRANSITION_AIRSPEED_HIGH", flags)
                if abs(float(nav.velocity_ned_mps[2])) > max(
                    env.max_climb_mps, env.max_descent_mps
                ):
                    return self._abort_to_hover("TRANSITION_VERTICAL_RATE", flags)
                if (
                    self._transition_start_s is not None
                    and time_s - self._transition_start_s > env.max_transition_duration_s
                ):
                    return self._abort_to_hover("TRANSITION_TIMEOUT", flags)
                if eta >= 0.98:
                    self.state = "WING"
                return TransitionStatus(
                    state=self.state,
                    target_eta=1.0,
                    progress=eta,
                    abort=False,
                    safe_recovery=False,
                    flags=tuple(flags),
                )

        if self.requested == "HOVER":
            if self.state == "WING":
                self.state = "TRANSITION_TO_HOVER"
                self.target_eta = 0.0
                self._transition_start_s = time_s
                self._start_altitude_m = nav.altitude_m
            if self.state == "HOVER":
                self.target_eta = 0.0
                return TransitionStatus(
                    state="HOVER",
                    target_eta=0.0,
                    progress=eta,
                    abort=False,
                    safe_recovery=False,
                    flags=tuple(flags),
                )
            if self.state == "TRANSITION_TO_HOVER":
                self.target_eta = 0.0
                if self._transition_start_s is None:
                    self._transition_start_s = time_s
                if self._start_altitude_m is None:
                    self._start_altitude_m = nav.altitude_m
                altitude_loss = self._start_altitude_m - nav.altitude_m
                if altitude_loss > env.max_transition_altitude_loss_m:
                    return self._safe_wing_recovery("WING_TO_HOVER_ALTITUDE_LOSS", flags)
                if eta > 0.45 and nav.horizontal_speed_mps < env.transition_min_speed_mps:
                    return self._safe_wing_recovery("WING_TO_HOVER_AIRSPEED_LOW", flags)
                if (
                    self._transition_start_s is not None
                    and time_s - self._transition_start_s > env.max_transition_duration_s
                ):
                    return self._safe_wing_recovery("WING_TO_HOVER_TIMEOUT", flags)
                if eta <= 0.02:
                    self.state = "HOVER"
                return TransitionStatus(
                    state=self.state,
                    target_eta=0.0,
                    progress=eta,
                    abort=False,
                    safe_recovery=False,
                    flags=tuple(flags),
                )

        return TransitionStatus(
            state=self.state,
            target_eta=self.target_eta,
            progress=eta,
            abort=False,
            safe_recovery=False,
            flags=tuple(flags),
        )
