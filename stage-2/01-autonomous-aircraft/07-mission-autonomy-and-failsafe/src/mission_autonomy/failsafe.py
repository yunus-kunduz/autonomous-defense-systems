"""Link-health scoring, failsafe trigger arbitration, and datalink-loss backup plan."""

from __future__ import annotations

import math
from dataclasses import dataclass

from .models import (
    FAILSAFE_PRIORITY,
    FAILSAFE_SOURCE_ORDER,
    AutonomyInputs,
    FailsafeInputs,
    FailsafeStatus,
    FailsafeTrigger,
    LinkHealth,
    TimelineEvent,
    clamp,
    clamp_unit,
)

SITE_ACTIONS: frozenset[str] = frozenset({"RTB", "DIVERT", "LAND_PREAPPROVED"})
SITE_REQUIRED_ACTIONS: frozenset[str] = frozenset({"EMERGENCY_LAND", "DIVERT", "LAND_PREAPPROVED"})


@dataclass(frozen=True)
class FailsafeConfig:
    """Datalink-health, energy-return, navigation-confidence, and arbitration limits."""

    grace_s: float = 0.5
    age_limit_s: float = 3.0
    score_limit: float = 0.35
    age_weight: float = 0.60
    packet_weight: float = 0.25
    auth_weight: float = 0.15
    early_return_margin_m: float = 500.0
    critical_energy_fraction: float = 0.10
    min_nav_confidence: float = 0.60
    max_nav_uncertainty_m: float = 3.0

    def __post_init__(self) -> None:
        if self.grace_s < 0.0 or self.age_limit_s <= self.grace_s:
            raise ValueError("Link age limits must satisfy 0 <= grace < age_limit")
        if not 0.0 <= self.score_limit <= 1.0:
            raise ValueError("score_limit must be in [0, 1]")
        if self.age_weight < 0.0 or self.packet_weight < 0.0 or self.auth_weight < 0.0:
            raise ValueError("Link score weights must be non-negative")
        if self.age_weight + self.packet_weight + self.auth_weight <= 0.0:
            raise ValueError("Link score weights must not all be zero")
        if self.early_return_margin_m < 0.0:
            raise ValueError("early_return_margin_m must be non-negative")
        if not 0.0 <= self.critical_energy_fraction <= 1.0:
            raise ValueError("critical_energy_fraction must be in [0, 1]")
        if not 0.0 <= self.min_nav_confidence <= 1.0:
            raise ValueError("min_nav_confidence must be in [0, 1]")
        if self.max_nav_uncertainty_m <= 0.0:
            raise ValueError("max_nav_uncertainty_m must be positive")


def _source_rank(source: str) -> int:
    try:
        return FAILSAFE_SOURCE_ORDER.index(source)
    except ValueError:
        return len(FAILSAFE_SOURCE_ORDER)


class FailsafeManager:
    """Arbitrate all active safety triggers by priority and log every trigger."""

    def __init__(self, config: FailsafeConfig | None = None) -> None:
        self.config = config or FailsafeConfig()
        self._activated_at_s: float | None = None
        self._last_action = "NONE"
        self._last_signature: tuple[tuple[str, str, str], ...] = ()
        self._events: list[TimelineEvent] = []

    def drain_events(self) -> tuple[TimelineEvent, ...]:
        events = tuple(self._events)
        self._events.clear()
        return events

    def _record(self, time_s: float, kind: str, detail: str) -> None:
        self._events.append(TimelineEvent(time_s=time_s, kind=kind, detail=detail))

    def link_health(self, inputs: FailsafeInputs | AutonomyInputs) -> LinkHealth:
        """Compute GCS link-health score, age score, and link-valid decision."""

        cfg = self.config
        raw_age = inputs.datalink_age_s
        raw_packet = inputs.datalink_packet_ok_rate
        raw_auth = inputs.datalink_auth_ok_rate
        finite = (
            math.isfinite(raw_age)
            and raw_age >= 0.0
            and math.isfinite(raw_packet)
            and math.isfinite(raw_auth)
        )
        valid = bool(inputs.datalink_valid) and finite
        age_s = float(raw_age) if math.isfinite(raw_age) and raw_age >= 0.0 else 0.0
        packet = clamp_unit(raw_packet) if math.isfinite(raw_packet) else 0.0
        auth = clamp_unit(raw_auth) if math.isfinite(raw_auth) else 0.0
        if not valid:
            return LinkHealth(
                valid=False,
                age_s=age_s,
                age_score=0.0,
                packet_ok_rate=packet,
                auth_ok_rate=auth,
                score=0.0,
                link_ok=False,
            )
        span = cfg.age_limit_s - cfg.grace_s
        age_score = clamp(1.0 - max(age_s - cfg.grace_s, 0.0) / span, 0.0, 1.0)
        score = clamp_unit(
            cfg.age_weight * age_score + cfg.packet_weight * packet + cfg.auth_weight * auth
        )
        link_ok = age_s <= cfg.age_limit_s + 1e-12 and score >= cfg.score_limit - 1e-12
        return LinkHealth(
            valid=True,
            age_s=age_s,
            age_score=age_score,
            packet_ok_rate=packet,
            auth_ok_rate=auth,
            score=score,
            link_ok=link_ok,
        )

    @staticmethod
    def _add(
        triggers: list[FailsafeTrigger],
        action: str,
        source: str,
        reason: str,
        site_id: str = "",
    ) -> None:
        if action not in FAILSAFE_PRIORITY:
            action = "HOLD"
        triggers.append(
            FailsafeTrigger(
                action=action,
                priority=FAILSAFE_PRIORITY[action],
                source=source,
                reason=reason,
                site_id=site_id,
            )
        )

    def _collect_triggers(
        self,
        inputs: FailsafeInputs,
        link: LinkHealth,
        flags: list[str],
    ) -> list[FailsafeTrigger]:
        cfg = self.config
        triggers: list[FailsafeTrigger] = []
        p6 = inputs.p6

        if inputs.termination_requested:
            self._add(triggers, "TERMINATE", "TEST_TERMINATION", "MANUAL_OR_TEST_TERMINATION")
            flags.append("TERMINATION_REQUESTED")

        health = inputs.health_overall.strip().upper()
        if health in {"NOMINAL", "DEGRADED"}:
            if health == "DEGRADED":
                self._add(triggers, "RTB", "HEALTH", "HEALTH_DEGRADED")
                flags.append("HEALTH_DEGRADED")
        else:
            self._add(triggers, "EMERGENCY_LAND", "HEALTH", f"HEALTH_{health or 'UNKNOWN'}")
            flags.append("HEALTH_CRITICAL")

        if not p6.valid:
            self._add(triggers, "HOLD", "HEALTH", "P6_STATUS_INVALID")
            flags.append("P6_STATUS_INVALID")
        if not inputs.nav_valid:
            self._add(triggers, "HOLD", "HEALTH", "NAV_INVALID")
            flags.append("NAV_INVALID")
        else:
            if (
                not math.isfinite(inputs.nav_confidence)
                or inputs.nav_confidence < cfg.min_nav_confidence
            ):
                self._add(triggers, "HOLD", "HEALTH", "NAV_CONFIDENCE_LOW")
                flags.append("NAV_CONFIDENCE_LOW")
            if (
                not math.isfinite(inputs.nav_uncertainty_m)
                or inputs.nav_uncertainty_m > cfg.max_nav_uncertainty_m
            ):
                self._add(triggers, "HOLD", "HEALTH", "NAV_UNCERTAINTY_HIGH")
                flags.append("NAV_UNCERTAINTY_HIGH")
        if inputs.authority_invalid:
            self._add(triggers, "HOLD", "OPERATOR", "AUTHORITY_INVALID")
            flags.append("AUTHORITY_INVALID")
        if p6.transition_abort:
            self._add(triggers, "HOLD", "HEALTH", "TRANSITION_ABORT")
            flags.append("TRANSITION_ABORT")

        operator_action = inputs.operator_action.strip().upper()
        if operator_action in {"RTB", "DIVERT", "LAND_PREAPPROVED", "GO_AROUND"}:
            site = (
                inputs.divert_site_id
                if operator_action == "DIVERT"
                else (inputs.recovery_site_id if operator_action == "LAND_PREAPPROVED" else "")
            )
            self._add(
                triggers,
                operator_action,
                "OPERATOR",
                f"OPERATOR_COMMAND_{operator_action}",
                site,
            )
            flags.append("OPERATOR_DIRECTIVE")

        fraction = inputs.energy_remaining_fraction
        margin = inputs.energy_margin_m
        p6_energy_status = p6.energy_status.strip().upper()
        p6_energy_action = p6.energy_action.strip().upper()
        if not math.isfinite(fraction) or not math.isfinite(margin):
            self._add(triggers, "EMERGENCY_LAND", "ENERGY", "ENERGY_INPUT_INVALID")
            flags.append("ENERGY_INPUT_INVALID")
        elif p6_energy_status == "INVALID":
            self._add(triggers, "EMERGENCY_LAND", "ENERGY", "ENERGY_STATUS_INVALID")
            flags.append("ENERGY_STATUS_INVALID")
        elif fraction <= cfg.critical_energy_fraction:
            self._add(triggers, "EMERGENCY_LAND", "ENERGY", "ENERGY_RESERVE_CRITICAL")
            flags.append("ENERGY_RESERVE_CRITICAL")
        elif margin <= 0.0:
            self._add(triggers, "EMERGENCY_LAND", "ENERGY", "ENERGY_MARGIN_NONPOSITIVE")
            flags.append("ENERGY_MARGIN_NONPOSITIVE")

        if p6_energy_action == "DIVERT":
            self._add(
                triggers,
                "DIVERT",
                "ENERGY",
                "ENERGY_DIVERT",
                inputs.divert_site_id,
            )
            flags.append("ENERGY_DIVERT")
        elif (
            p6_energy_action == "RTB"
            or p6_energy_status == "RTB_REQUIRED"
            or margin <= cfg.early_return_margin_m
            or fraction <= cfg.critical_energy_fraction
        ):
            self._add(triggers, "RTB", "ENERGY", "ENERGY_EARLY_RETURN")
            flags.append("ENERGY_EARLY_RETURN")

        if not inputs.weather_ok:
            self._add(triggers, "RTB", "WEATHER", "WEATHER_LIMIT")
            flags.append("WEATHER_LIMIT")

        geofence = p6.geofence_status.strip().upper()
        if geofence in {"BREACH", "OUTSIDE", "PREDICTED_BREACH"}:
            self._add(triggers, "CONTAINMENT", "GEOFENCE", f"GEOFENCE_{geofence}")
            flags.append("GEOFENCE_CONTAINMENT")
        elif geofence in {"WARNING", "PREDICTED_WARNING"}:
            self._add(triggers, "CONTAINMENT", "GEOFENCE", "GEOFENCE_WARNING")
            flags.append("GEOFENCE_CONTAINMENT")
        elif geofence not in {"INSIDE", "NONE", ""}:
            self._add(triggers, "CONTAINMENT", "GEOFENCE", f"GEOFENCE_{geofence}")
            flags.append("GEOFENCE_CONTAINMENT")

        daa_alert = p6.daa_alert.strip().upper()
        daa_action = p6.daa_action.strip().upper()
        if daa_alert not in {"CLEAR", "NONE", ""} or daa_action not in {"NONE", "MAINTAIN", ""}:
            self._add(triggers, "DAA_AVOID", "DAA", f"DAA_{daa_alert or daa_action}")
            flags.append("DAA_AVOID")

        decision = p6.landing_decision.strip().upper()
        if p6.landing_go_around or decision == "GO_AROUND":
            self._add(triggers, "GO_AROUND", "LANDING", "LANDING_GO_AROUND")
            flags.append("LANDING_GO_AROUND")
        if p6.landing_divert or decision == "DIVERT":
            self._add(triggers, "DIVERT", "LANDING", "LANDING_DIVERT", inputs.divert_site_id)
            flags.append("LANDING_DIVERT")

        recovery_valid = (
            inputs.recovery_site_available
            and inputs.recovery_site_authorized
            and bool(inputs.recovery_site_id.strip())
        )
        if not link.link_ok:
            phase = inputs.phase.strip().upper()
            if not link.valid:
                reason_detail = "DATALINK_INVALID"
                flags.append("DATALINK_INVALID")
            elif link.age_s > cfg.age_limit_s + 1e-12:
                reason_detail = "DATALINK_AGE_EXCEEDED"
                flags.append("DATALINK_AGE_EXCEEDED")
            else:
                reason_detail = "DATALINK_SCORE_LOW"
                flags.append("DATALINK_SCORE_LOW")
            flags.append("DATALINK_LOSS")
            if phase in {"APPROACH", "LANDING"}:
                if recovery_valid:
                    self._add(
                        triggers,
                        "LAND_PREAPPROVED",
                        "DATALINK",
                        f"{reason_detail}_PLAN_{phase}_LAND_PREAPPROVED",
                        inputs.recovery_site_id,
                    )
                else:
                    self._add(
                        triggers,
                        "HOLD",
                        "DATALINK",
                        f"{reason_detail}_PLAN_{phase}_NO_SITE_HOLD",
                    )
            elif phase in {"HOVER", "PREFLIGHT", "HOLD", "TAKEOFF"} and inputs.hold_capable:
                self._add(
                    triggers,
                    "HOLD",
                    "DATALINK",
                    f"{reason_detail}_PLAN_{phase}_HOLD",
                )
            elif recovery_valid:
                self._add(
                    triggers,
                    "RTB",
                    "DATALINK",
                    f"{reason_detail}_PLAN_{phase}_RTB",
                    inputs.recovery_site_id,
                )
            else:
                self._add(
                    triggers,
                    "HOLD",
                    "DATALINK",
                    f"{reason_detail}_PLAN_{phase}_NO_SITE_HOLD",
                )

        if inputs.unknown_trigger:
            self._add(triggers, "EMERGENCY_LAND", "UNKNOWN", "UNKNOWN_TRIGGER_CONSERVATIVE")
            flags.append("UNKNOWN_TRIGGER")

        triggers.sort(
            key=lambda trigger: (
                trigger.priority,
                _source_rank(trigger.source),
                trigger.action,
                trigger.reason,
            )
        )
        return triggers

    def _resolve_selected(
        self,
        triggers: list[FailsafeTrigger],
        inputs: FailsafeInputs,
        flags: list[str],
    ) -> FailsafeTrigger | None:
        if not triggers:
            return None
        best = triggers[0]
        action = best.action
        priority = best.priority
        site = best.site_id
        recovery_valid = (
            inputs.recovery_site_available
            and inputs.recovery_site_authorized
            and bool(inputs.recovery_site_id.strip())
        )
        emergency_valid = inputs.emergency_site_available and bool(inputs.emergency_site_id.strip())
        divert_valid = inputs.divert_site_available and bool(inputs.divert_site_id.strip())

        if action == "DIVERT" and not divert_valid:
            if recovery_valid:
                action = "RTB"
                site = inputs.recovery_site_id
            elif emergency_valid:
                action = "EMERGENCY_LAND"
                site = inputs.emergency_site_id
            else:
                action = "HOLD"
                site = ""
            priority = FAILSAFE_PRIORITY[action]
            flags.append("DIVERT_TARGET_INVALID_FALLBACK_" + action)
        elif action == "LAND_PREAPPROVED":
            if recovery_valid:
                site = inputs.recovery_site_id
            elif emergency_valid:
                action = "EMERGENCY_LAND"
                site = inputs.emergency_site_id
                priority = FAILSAFE_PRIORITY[action]
                flags.append("LAND_TARGET_INVALID_FALLBACK_EMERGENCY_LAND")
            else:
                action = "HOLD"
                site = ""
                priority = FAILSAFE_PRIORITY[action]
                flags.append("LAND_TARGET_INVALID_FALLBACK_HOLD")
        elif action == "RTB":
            if recovery_valid:
                site = inputs.recovery_site_id
            elif emergency_valid:
                action = "EMERGENCY_LAND"
                site = inputs.emergency_site_id
                priority = FAILSAFE_PRIORITY[action]
                flags.append("RTB_TARGET_INVALID_FALLBACK_EMERGENCY_LAND")
            else:
                action = "HOLD"
                site = ""
                priority = FAILSAFE_PRIORITY[action]
                flags.append("RTB_TARGET_INVALID_FALLBACK_HOLD")
        elif action == "EMERGENCY_LAND":
            if emergency_valid:
                site = inputs.emergency_site_id
            elif recovery_valid:
                site = inputs.recovery_site_id
                flags.append("EMERGENCY_SITE_UNAVAILABLE_USING_RECOVERY")
            else:
                action = "HOLD"
                site = ""
                priority = FAILSAFE_PRIORITY[action]
                flags.append("EMERGENCY_TARGET_UNAVAILABLE_FALLBACK_HOLD")

        if action not in SITE_REQUIRED_ACTIONS:
            site = ""
        return FailsafeTrigger(
            action=action,
            priority=priority,
            source=best.source,
            reason=best.reason,
            site_id=site,
        )

    def update(self, inputs: FailsafeInputs) -> FailsafeStatus:
        """Arbitrate triggers and return the executing safe action with full trigger log."""

        flags: list[str] = []
        link = self.link_health(inputs)
        triggers = self._collect_triggers(inputs, link, flags)
        selected = self._resolve_selected(triggers, inputs, flags)
        active = selected is not None
        if selected is None:
            action = "NONE"
            trigger_source = "NONE"
            priority = FAILSAFE_PRIORITY["NONE"]
            backup_site = ""
        else:
            action = selected.action
            trigger_source = selected.source
            priority = selected.priority
            if action in SITE_REQUIRED_ACTIONS:
                backup_site = selected.site_id
            elif action == "TERMINATE":
                backup_site = ""
            else:
                backup_site = (
                    inputs.recovery_site_id
                    if inputs.recovery_site_available
                    and inputs.recovery_site_authorized
                    and inputs.recovery_site_id.strip()
                    else ""
                )
        signature = tuple((trigger.action, trigger.source, trigger.reason) for trigger in triggers)
        time_s = inputs.time_s
        if active and (self._last_action == "NONE" or self._activated_at_s is None):
            self._activated_at_s = time_s
            self._record(
                time_s,
                "FAILSAFE_ACTIVATED",
                f"{action}:{priority}:{trigger_source}:{selected.reason if selected else ''}:{backup_site}",
            )
        elif active and action != self._last_action:
            self._activated_at_s = time_s
            self._record(time_s, "FAILSAFE_ACTION_CHANGE", f"{self._last_action}->{action}")
        elif active and signature != self._last_signature:
            self._record(
                time_s,
                "FAILSAFE_TRIGGERS",
                ";".join(f"{source}:{act}" for act, source, _ in signature),
            )
        elif not active and self._last_action != "NONE":
            self._record(time_s, "FAILSAFE_CLEARED", f"{self._last_action}->NONE")
            self._activated_at_s = None
        if active:
            flags.append("FAILSAFE_ACTIVE")
        if signature != self._last_signature:
            self._last_signature = signature
        self._last_action = action
        return FailsafeStatus(
            active=active,
            action=action,
            trigger_source=trigger_source,
            priority=priority,
            triggers=tuple(triggers),
            backup_site_id=backup_site,
            link=link,
            activated_at_s=self._activated_at_s,
            flags=tuple(dict.fromkeys(flags)),
        )
