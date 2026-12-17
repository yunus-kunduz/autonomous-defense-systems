"""Operator HMI: critical-preserving alert prioritisation, latency model, rule warnings."""

from __future__ import annotations

import math
from dataclasses import dataclass

from .models import (
    SEVERITY_RANK,
    Alert,
    AuthorityStatus,
    AutonomyInputs,
    CommandValidation,
    FailsafeStatus,
    HmiFrame,
    ManualSafetyStatus,
    MissionStatus,
    RuleWarning,
    clamp_unit,
)


@dataclass(frozen=True)
class HmiConfig:
    """Alert capacity and display-latency model."""

    max_latency_ms: float = 200.0
    base_latency_ms: float = 120.0
    per_alert_ms: float = 8.0
    max_noncritical_alerts: int = 8

    def __post_init__(self) -> None:
        if self.base_latency_ms < 0.0 or self.per_alert_ms < 0.0:
            raise ValueError("HMI latency parameters must be non-negative")
        if self.max_latency_ms < self.base_latency_ms:
            raise ValueError("max_latency_ms must be >= base_latency_ms")
        if self.max_noncritical_alerts < 0:
            raise ValueError("max_noncritical_alerts must be non-negative")


@dataclass(frozen=True)
class _AlertCandidate:
    code: str
    severity: str
    source: str
    message: str
    ack_required: bool


def _severity_rank(severity: str) -> int:
    return SEVERITY_RANK.get(severity.upper(), 1)


def _safe_unit(value: float, default: float = 0.0) -> float:
    if not math.isfinite(value):
        return default
    return clamp_unit(value)


def compute_daa_authority(inputs: AutonomyInputs, link_ok: bool) -> str:
    """Report DAA manoeuvre authority for VLOS/BVLOS; no targeting/engagement path."""

    mode = inputs.operational_mode.strip().upper()
    alert = inputs.p6.daa_alert.strip().upper()
    action = inputs.p6.daa_action.strip().upper()
    conflict = alert not in {"CLEAR", "NONE", ""} or action not in {"NONE", "MAINTAIN", ""}
    if not conflict:
        return "MONITOR"
    if mode == "BVLOS":
        return "AUTONOMOUS_AVOID_BVLOS" if link_ok else "AUTONOMOUS_AVOID_BVLOS_LINK_LOST"
    if mode == "VLOS":
        return "OPERATOR_APPROVAL_REQUIRED_VLOS"
    return "INVALID_AUTHORITY"


def derive_rule_warnings(
    inputs: AutonomyInputs,
    authority: AuthorityStatus,
    failsafe: FailsafeStatus,
    mission: MissionStatus,
    manual: ManualSafetyStatus,
) -> tuple[RuleWarning, ...]:
    """Derive safety/operational-rule warnings with deterministic severity precedence."""

    time_s = inputs.time_s
    warnings: dict[str, RuleWarning] = {}

    def add(code: str, severity: str, message: str) -> None:
        normalized = code.strip().upper().replace(" ", "_")
        if not normalized:
            normalized = "RULE_WARNING"
        candidate = RuleWarning(
            code=normalized,
            severity=severity.upper(),
            time_s=time_s,
            message=message,
        )
        existing = warnings.get(normalized)
        if existing is None or _severity_rank(candidate.severity) > _severity_rank(
            existing.severity
        ):
            warnings[normalized] = candidate

    if not inputs.nav_valid:
        add("NAV_INVALID", "CRITICAL", "Navigation solution invalid; hold/safe policy active.")
    else:
        if not math.isfinite(inputs.nav_confidence) or inputs.nav_confidence < 0.75:
            add(
                "NAV_CONFIDENCE_LOW",
                "WARNING",
                f"Navigation confidence low ({inputs.nav_confidence:.3f} < 0.750).",
            )
        if not math.isfinite(inputs.nav_uncertainty_m) or inputs.nav_uncertainty_m > 2.0:
            add(
                "NAV_UNCERTAINTY_HIGH",
                "WARNING",
                f"Navigation uncertainty high ({inputs.nav_uncertainty_m:.3f} m > 2.000 m).",
            )

    health = inputs.health_overall.strip().upper()
    if health == "DEGRADED":
        add("HEALTH_DEGRADED", "WARNING", "Overall aircraft health degraded.")
    elif health != "NOMINAL":
        add("HEALTH_CRITICAL", "CRITICAL", f"Overall aircraft health is {health or 'UNKNOWN'}.")

    if not inputs.weather_ok:
        add("WEATHER_LIMIT", "WARNING", "Weather limit exceeded; early return policy triggered.")

    if authority.state == "INVALID_SAFE":
        add(
            "AUTHORITY_STATE_INVALID",
            "CRITICAL",
            "Authority state invalid/ambiguous; autonomous commands blocked.",
        )
    elif authority.state == "TERMINATED_LATCHED":
        add(
            "TERMINATION_LATCHED",
            "CRITICAL",
            "Flight termination latched; authorised ground reset required.",
        )
    if authority.approval_pending:
        add(
            "OPERATOR_APPROVAL_REQUIRED",
            "WARNING",
            f"Approval required for {authority.approval_action or 'ACTION'}; "
            f"countdown {authority.countdown_s:.3f} s, default {authority.default_action}.",
        )
    if authority.state == "MANUAL_TAKEOVER":
        add(
            "MANUAL_TAKEOVER_ACTIVE",
            "CAUTION",
            "Manual takeover active; autonomous commands blocked.",
        )

    if failsafe.active:
        severity = "CRITICAL" if failsafe.action in {"EMERGENCY_LAND", "TERMINATE"} else "WARNING"
        add(
            f"FAILSAFE_{failsafe.action}",
            severity,
            f"Failsafe {failsafe.action} active from {failsafe.trigger_source}; "
            f"backup site {failsafe.backup_site_id or 'NONE'}.",
        )
    if manual.latched:
        add(
            "ACTUATOR_SAFING_LATCHED",
            "CRITICAL",
            "Termination actuator safing latched: motor cutoff, surface neutral, VTOL zero.",
        )
    if manual.active and not manual.feedback_ok:
        add(
            "MANUAL_FEEDBACK_FAULT",
            "CRITICAL",
            "Manual takeover/termination feedback invalid; feedback fault latched.",
        )

    link = failsafe.link
    if not link.link_ok:
        add(
            "DATALINK_LOSS",
            "WARNING",
            f"GCS datalink unhealthy (score {link.score:.3f}, age {link.age_s:.3f} s).",
        )
    elif link.score < 0.60:
        add("DATALINK_DEGRADED", "CAUTION", f"GCS link-health score degraded ({link.score:.3f}).")

    fraction = inputs.energy_remaining_fraction
    margin = inputs.energy_margin_m
    if not math.isfinite(fraction) or not math.isfinite(margin):
        add(
            "ENERGY_DATA_INVALID",
            "WARNING",
            "Energy/range input invalid; conservative policy applies.",
        )
    elif fraction <= 0.10 or margin <= 0.0:
        add(
            "ENERGY_CRITICAL",
            "CRITICAL",
            f"Energy critical: remaining fraction {fraction:.3f}, margin {margin:.1f} m.",
        )
    elif (
        fraction <= 0.20
        or margin <= 500.0
        or inputs.p6.energy_status.strip().upper() in {"RTB_REQUIRED", "RESERVE_LOW"}
    ):
        add(
            "ENERGY_RESERVE_LOW",
            "WARNING",
            f"Energy reserve/early-return threshold reached: fraction {fraction:.3f}, "
            f"margin {margin:.1f} m.",
        )

    mode = inputs.operational_mode.strip().upper()
    if mode not in {"VLOS", "BVLOS"}:
        add(
            "OPERATIONAL_MODE_INVALID",
            "WARNING",
            f"Operational mode {inputs.operational_mode!r} invalid; DAA authority invalid.",
        )

    if not mission.allocation_valid:
        add(
            "SENSOR_ALLOCATION_DEGRADED",
            "WARNING",
            "Sensor/resource allocation invalid; fallback active.",
        )
    if "FLEET_SHARING_DEGRADED" in mission.flags:
        add("FLEET_SHARING_DEGRADED", "CAUTION", "Civil multi-platform sharing degraded.")
    for flag in mission.flags:
        if flag.startswith("SHARING_KIND_REJECTED:"):
            add(
                "SHARING_KIND_REJECTED",
                "WARNING",
                f"Non-civil sharing task rejected: {flag.split(':', 1)[1]}.",
            )
            break

    geofence = inputs.p6.geofence_status.strip().upper()
    if geofence not in {"INSIDE", "NONE", ""}:
        add(
            f"GEOFENCE_{geofence}",
            "WARNING",
            f"Geofence/corridor status {geofence}.",
        )
    daa_alert = inputs.p6.daa_alert.strip().upper()
    daa_action = inputs.p6.daa_action.strip().upper()
    if daa_alert not in {"CLEAR", "NONE", ""} or daa_action not in {"NONE", "MAINTAIN", ""}:
        add(
            f"DAA_{daa_alert or daa_action}",
            "WARNING",
            f"DAA alert {daa_alert or daa_action}; separation recommendation only, no targeting.",
        )

    landing_decision = inputs.p6.landing_decision.strip().upper()
    if inputs.p6.landing_go_around or landing_decision == "GO_AROUND":
        add("LANDING_GO_AROUND", "CAUTION", "Landing go-around active.")
    if inputs.p6.landing_divert or landing_decision == "DIVERT":
        add("LANDING_DIVERT", "WARNING", "Landing divert active.")

    payload = inputs.payload
    if not payload.valid:
        add("PAYLOAD_DATA_INVALID", "WARNING", "Civil payload data invalid; display quality 0.")
    else:
        if not math.isfinite(payload.payload_quality) or payload.payload_quality < 0.50:
            add(
                "PAYLOAD_QUALITY_LOW",
                "CAUTION",
                f"Civil payload data quality low ({payload.payload_quality:.3f} < 0.500).",
            )
    lock_state = payload.cargo_lock_state.strip().upper()
    if lock_state in {"UNKNOWN", "FAULT", "UNLOCKED"}:
        add(
            f"CARGO_LOCK_{lock_state}",
            "WARNING",
            f"Civil cargo lock state {lock_state}; monitor-only display, no release command.",
        )

    if inputs.operational_rule_warnings:
        for raw in inputs.operational_rule_warnings:
            text = raw.strip()
            if text:
                add(
                    text,
                    "WARNING",
                    f"Operational rule warning: {text}.",
                )

    ordered = sorted(
        warnings.values(),
        key=lambda warning: (-_severity_rank(warning.severity), warning.code),
    )
    return tuple(ordered)


class HmiManager:
    """Build prioritised operator frames with bounded display latency."""

    def __init__(self, config: HmiConfig | None = None) -> None:
        self.config = config or HmiConfig()
        self._acknowledged: set[str] = set()

    def compute_latency_ms(self, visible_alerts: int) -> float:
        """latency = min(max_latency, base + per_alert * visible_alerts)."""

        raw = self.config.base_latency_ms + self.config.per_alert_ms * max(visible_alerts, 0)
        return float(min(self.config.max_latency_ms, raw))

    def build_frame(
        self,
        *,
        mission: MissionStatus,
        authority: AuthorityStatus,
        failsafe: FailsafeStatus,
        manual: ManualSafetyStatus,
        inputs: AutonomyInputs,
        rule_warnings: tuple[RuleWarning, ...],
        command_validation: CommandValidation | None,
        daa_authority: str,
    ) -> HmiFrame:
        """Assemble alert priorities, display values, and confirmation feedback."""

        time_s = inputs.time_s
        candidates: dict[str, _AlertCandidate] = {}

        def add_alert(
            code: str,
            severity: str,
            source: str,
            message: str,
            ack_required: bool,
        ) -> None:
            normalized = code.strip().upper().replace(" ", "_") or "ALERT"
            candidate = _AlertCandidate(
                code=normalized,
                severity=severity.upper(),
                source=source,
                message=message,
                ack_required=ack_required,
            )
            existing = candidates.get(normalized)
            if existing is None or _severity_rank(candidate.severity) > _severity_rank(
                existing.severity
            ):
                candidates[normalized] = candidate

        for warning in rule_warnings:
            add_alert(
                warning.code,
                warning.severity,
                "RULE",
                warning.message,
                warning.severity.upper() in {"WARNING", "CRITICAL"},
            )

        if authority.state == "TERMINATED_LATCHED":
            add_alert(
                "TERMINATION_LATCHED",
                "CRITICAL",
                "AUTHORITY",
                "Flight termination latched; authorised ground reset required.",
                True,
            )
        if failsafe.active and failsafe.action == "EMERGENCY_LAND":
            add_alert(
                "EMERGENCY_LAND_ACTIVE",
                "CRITICAL",
                "FAILSAFE",
                f"Emergency landing active; site {failsafe.backup_site_id or 'NONE'}.",
                True,
            )
        if authority.state == "INVALID_SAFE":
            add_alert(
                "AUTHORITY_INVALID_SAFE",
                "CRITICAL",
                "AUTHORITY",
                "Authority invalid/ambiguous; autonomous commands blocked.",
                True,
            )
        if failsafe.trigger_source == "UNKNOWN":
            add_alert(
                "UNKNOWN_FAILSAFE_TRIGGER",
                "CRITICAL",
                "FAILSAFE",
                "Unknown failsafe trigger treated conservatively.",
                True,
            )
        if (manual.active or manual.latched) and not manual.feedback_ok:
            add_alert(
                "MANUAL_FEEDBACK_FAULT",
                "CRITICAL",
                "MANUAL",
                "Manual takeover/termination feedback invalid.",
                True,
            )
        if authority.approval_pending:
            add_alert(
                "APPROVAL_PENDING",
                "WARNING",
                "AUTHORITY",
                f"Approve/deny {authority.approval_action or 'ACTION'} "
                f"({authority.approval_id or 'NO-ID'}); {authority.countdown_s:.3f} s remaining.",
                True,
            )
        if not inputs.payload.valid:
            add_alert(
                "PAYLOAD_DATA_INVALID",
                "WARNING",
                "PAYLOAD",
                "Civil payload data invalid; display quality set to 0.",
                False,
            )

        ordered_candidates = sorted(
            candidates.values(),
            key=lambda candidate: (
                -_severity_rank(candidate.severity),
                candidate.source,
                candidate.code,
            ),
        )
        critical = [
            candidate
            for candidate in ordered_candidates
            if _severity_rank(candidate.severity) >= SEVERITY_RANK["CRITICAL"]
        ]
        noncritical = [
            candidate
            for candidate in ordered_candidates
            if _severity_rank(candidate.severity) < SEVERITY_RANK["CRITICAL"]
        ]
        kept_noncritical = noncritical[: self.config.max_noncritical_alerts]
        kept = sorted(
            critical + kept_noncritical,
            key=lambda candidate: (
                -_severity_rank(candidate.severity),
                candidate.source,
                candidate.code,
            ),
        )
        dropped = len(noncritical) - len(kept_noncritical)

        requested_acks = {item.strip() for item in inputs.acknowledge_alert_ids if item.strip()}
        current_ids = {f"ALRT:{candidate.code}" for candidate in ordered_candidates}
        for candidate in ordered_candidates:
            alert_id = f"ALRT:{candidate.code}"
            if alert_id in requested_acks or candidate.code in requested_acks:
                self._acknowledged.add(alert_id)
        self._acknowledged &= current_ids

        alerts: list[Alert] = []
        for candidate in kept:
            alert_id = f"ALRT:{candidate.code}"
            alerts.append(
                Alert(
                    alert_id=alert_id,
                    code=candidate.code,
                    severity=candidate.severity,
                    timestamp_s=time_s,
                    source=candidate.source,
                    message=candidate.message,
                    ack_required=candidate.ack_required,
                    acknowledged=alert_id in self._acknowledged,
                )
            )
        latency_ms = self.compute_latency_ms(len(alerts))

        payload = inputs.payload
        if payload.valid and math.isfinite(payload.payload_quality):
            payload_quality = clamp_unit(payload.payload_quality)
            cargo_lock_state = payload.cargo_lock_state.strip().upper() or "UNKNOWN"
        else:
            payload_quality = 0.0
            cargo_lock_state = "UNKNOWN"
        nav_confidence = _safe_unit(inputs.nav_confidence, 0.0)
        if not inputs.nav_valid or not math.isfinite(inputs.nav_confidence):
            nav_band = "INVALID"
        elif nav_confidence >= 0.90:
            nav_band = "HIGH"
        elif nav_confidence >= 0.70:
            nav_band = "MEDIUM"
        else:
            nav_band = "LOW"

        landing_decision = inputs.p6.landing_decision.strip().upper()
        if landing_decision in {"", "NONE"}:
            if inputs.p6.landing_go_around:
                landing_status = "GO_AROUND"
            elif inputs.p6.landing_divert:
                landing_status = "DIVERT"
            elif mission.phase in {"APPROACH", "LANDING", "GO_AROUND"}:
                landing_status = "STANDBY"
            else:
                landing_status = "INACTIVE"
        else:
            landing_status = landing_decision

        flags: list[str] = ["PAYLOAD_MONITOR_ONLY"]
        if critical:
            flags.append("CRITICAL_ALERT_PRESENT")
        if dropped > 0:
            flags.append("NONCRITICAL_ALERTS_SUPPRESSED")
        if dropped == 0:
            flags.append("ALL_ALERTS_VISIBLE")
        if latency_ms <= self.config.max_latency_ms + 1e-9:
            flags.append("DISPLAY_LATENCY_WITHIN_LIMIT")
        else:
            flags.append("DISPLAY_LATENCY_EXCEEDED")
        if command_validation is not None:
            flags.append("COMMAND_ACCEPTED" if command_validation.accepted else "COMMAND_REJECTED")
            flags.append("COMMAND_CONFIRMATION_SHOWN")

        daa_alert = inputs.p6.daa_alert.strip().upper()
        daa_conflict = daa_alert not in {"CLEAR", "NONE", ""}
        daa_countdown_s = authority.countdown_s if authority.approval_pending else 0.0
        if (
            daa_conflict
            and daa_authority.startswith("OPERATOR_APPROVAL_REQUIRED")
            and not authority.approval_pending
        ):
            daa_countdown_s = 0.0

        return HmiFrame(
            time_s=time_s,
            phase=mission.phase,
            active_task_id=mission.active_task_id,
            autonomy_level=authority.level,
            authority_mode=authority.mode,
            authority_state=authority.state,
            authority_holder=authority.holder,
            approval_pending=authority.approval_pending,
            approval_action=authority.approval_action,
            countdown_s=authority.countdown_s,
            default_action=authority.default_action,
            alerts=tuple(alerts),
            alert_count=len(ordered_candidates),
            dropped_alerts=dropped,
            link_score=failsafe.link.score,
            link_ok=failsafe.link.link_ok,
            nav_confidence=nav_confidence,
            nav_band=nav_band,
            nav_uncertainty_m=inputs.nav_uncertainty_m,
            energy_margin_m=inputs.energy_margin_m,
            energy_remaining_fraction=inputs.energy_remaining_fraction,
            geofence_status=inputs.p6.geofence_status,
            daa_alert=inputs.p6.daa_alert,
            daa_action=inputs.p6.daa_action,
            daa_min_separation_m=inputs.p6.daa_min_separation_m,
            daa_authority=daa_authority,
            daa_countdown_s=daa_countdown_s,
            operational_mode=inputs.operational_mode,
            health_overall=inputs.health_overall,
            weather_ok=inputs.weather_ok,
            fleet_sharing_status=mission.fleet_sharing_status,
            standalone=mission.standalone,
            landing_status=landing_status,
            landing_decision=inputs.p6.landing_decision,
            payload_quality=payload_quality,
            cargo_lock_state=cargo_lock_state,
            display_latency_ms=latency_ms,
            rule_warnings=rule_warnings,
            flags=tuple(dict.fromkeys(flags)),
        )
