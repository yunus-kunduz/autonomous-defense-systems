"""Shared P7 mission, authority, failsafe, manual-safety, and HMI models."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any


def clamp(value: float, low: float, high: float) -> float:
    """Clamp a finite scalar to [low, high]."""

    if not math.isfinite(value):
        raise ValueError("Clamp value must be finite")
    if low > high:
        raise ValueError("Clamp lower bound exceeds upper bound")
    return float(min(max(value, low), high))


PHASES: tuple[str, ...] = (
    "PREFLIGHT",
    "TAKEOFF",
    "CRUISE",
    "MISSION",
    "HOVER",
    "HOLD",
    "RTB",
    "APPROACH",
    "LANDING",
    "GO_AROUND",
    "DIVERT",
    "EMERGENCY_LAND",
    "TERMINATED",
)

AUTONOMY_LEVELS: tuple[str, ...] = (
    "MANUAL",
    "ASSISTED",
    "SUPERVISED",
    "AUTONOMOUS",
    "INVALID",
)

AUTHORITY_MODES: tuple[str, ...] = ("HITL", "HOTL", "MANUAL_TAKEOVER", "INVALID")

AUTHORITY_STATES: tuple[str, ...] = (
    "INIT",
    "HITL_READY",
    "HOTL_ACTIVE",
    "APPROVAL_PENDING",
    "MANUAL_TAKEOVER",
    "INVALID_SAFE",
    "TERMINATED_LATCHED",
)

AUTHORITY_ACTIONS: tuple[str, ...] = (
    "RTB",
    "DIVERT",
    "LAND_PREAPPROVED",
    "MISSION_TASK_CHANGE",
)

FAILSAFE_ACTIONS: tuple[str, ...] = (
    "NONE",
    "HOLD",
    "RTB",
    "DIVERT",
    "LAND_PREAPPROVED",
    "GO_AROUND",
    "DAA_AVOID",
    "CONTAINMENT",
    "EMERGENCY_LAND",
    "TERMINATE",
)

FAILSAFE_PRIORITY: dict[str, int] = {
    "NONE": 9,
    "HOLD": 7,
    "RTB": 6,
    "DIVERT": 5,
    "LAND_PREAPPROVED": 5,
    "GO_AROUND": 5,
    "CONTAINMENT": 4,
    "DAA_AVOID": 3,
    "EMERGENCY_LAND": 2,
    "TERMINATE": 1,
}

FAILSAFE_SOURCE_ORDER: tuple[str, ...] = (
    "TEST_TERMINATION",
    "HEALTH",
    "ENERGY",
    "OPERATOR",
    "DAA",
    "GEOFENCE",
    "LANDING",
    "WEATHER",
    "DATALINK",
    "UNKNOWN",
)

CIVIL_TASK_KINDS: tuple[str, ...] = (
    "CIVIL_SURVEY",
    "CIVIL_CARGO_MONITOR",
    "CIVIL_RELAY",
    "CIVIL_IMAGERY",
)

FLEET_STATUSES: tuple[str, ...] = ("NOMINAL", "DEGRADED", "UNAVAILABLE")

SEVERITY_RANK: dict[str, int] = {
    "INFO": 1,
    "CAUTION": 2,
    "WARNING": 3,
    "CRITICAL": 4,
}


@dataclass(frozen=True)
class TimelineEvent:
    """Structured deterministic event record for logs and evidence."""

    time_s: float
    kind: str
    detail: str

    def as_dict(self) -> dict[str, object]:
        return {
            "time_s": round(float(self.time_s), 6),
            "kind": self.kind,
            "detail": self.detail,
        }


@dataclass(frozen=True)
class P6StatusView:
    """Read-only view of P6 FMS/landing/transition/failsafe status.

    The view intentionally has no cargo-release field or actuator command; P6 status is
    consumed for supervision and arbitration only.
    """

    valid: bool = True
    action: str = "TRACK_ROUTE"
    priority: str = "MISSION"
    envelope_active: bool = False
    energy_status: str = "NOMINAL"
    energy_action: str = "NONE"
    energy_margin_m: float = 1000.0
    geofence_status: str = "INSIDE"
    daa_alert: str = "CLEAR"
    daa_action: str = "NONE"
    daa_min_separation_m: float | None = None
    transition_state: str = "HOVER"
    transition_abort: bool = False
    landing_decision: str = "NONE"
    landing_precision_lock: bool = False
    landing_go_around: bool = False
    landing_divert: bool = False
    replan_required: bool = False
    flags: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, object]:
        return {
            "valid": bool(self.valid),
            "action": self.action,
            "priority": self.priority,
            "envelope_active": bool(self.envelope_active),
            "energy_status": self.energy_status,
            "energy_action": self.energy_action,
            "energy_margin_m": round(float(self.energy_margin_m), 6),
            "geofence_status": self.geofence_status,
            "daa_alert": self.daa_alert,
            "daa_action": self.daa_action,
            "daa_min_separation_m": None
            if self.daa_min_separation_m is None
            else round(float(self.daa_min_separation_m), 6),
            "transition_state": self.transition_state,
            "transition_abort": bool(self.transition_abort),
            "landing_decision": self.landing_decision,
            "landing_precision_lock": bool(self.landing_precision_lock),
            "landing_go_around": bool(self.landing_go_around),
            "landing_divert": bool(self.landing_divert),
            "replan_required": bool(self.replan_required),
            "flags": list(self.flags),
        }


@dataclass(frozen=True)
class TaskItem:
    """Civil mission task; lower priority number means earlier execution."""

    task_id: str
    priority: int
    kind: str = "CIVIL_SURVEY"
    phase: str = "MISSION"
    required_sensors: tuple[str, ...] = ()
    enabled: bool = True

    def __post_init__(self) -> None:
        if not self.task_id:
            raise ValueError("Task ID must be non-empty")
        if self.priority < 1:
            raise ValueError("Task priority must be >= 1")
        if not self.phase:
            raise ValueError("Task phase must be non-empty")


@dataclass(frozen=True)
class SensorResource:
    """Shared sensor/resource allocation candidate."""

    resource_id: str
    kind: str
    health: str = "OK"
    capacity: float = 1.0

    def __post_init__(self) -> None:
        if not self.resource_id:
            raise ValueError("Resource ID must be non-empty")
        if not self.kind:
            raise ValueError("Resource kind must be non-empty")
        if not math.isfinite(self.capacity) or self.capacity < 0.0:
            raise ValueError("Resource capacity must be finite and non-negative")


@dataclass(frozen=True)
class FleetPeer:
    """Civil unarmed peer mission-sharing status."""

    peer_id: str
    mission_kind: str = "CIVIL_SURVEY"
    link_valid: bool = True
    task_status: str = "NOMINAL"
    shared_task_id: str = ""

    def __post_init__(self) -> None:
        if not self.peer_id:
            raise ValueError("Peer ID must be non-empty")


@dataclass(frozen=True)
class FleetReport:
    """Read-only civil multi-platform sharing report."""

    peers: tuple[FleetPeer, ...] = ()
    source_valid: bool = True
    timestamp_s: float = 0.0


@dataclass(frozen=True)
class MissionStatus:
    """Output of the mission/task/resource/fleet manager."""

    phase: str
    active_task_id: str
    task_priority_list: tuple[str, ...]
    sensor_allocation: tuple[tuple[str, str], ...]
    allocation_valid: bool
    fleet_sharing_status: str
    standalone: bool
    fleet_peer_ids: tuple[str, ...]
    flags: tuple[str, ...] = ()
    valid: bool = True

    def as_dict(self) -> dict[str, object]:
        return {
            "phase": self.phase,
            "active_task_id": self.active_task_id,
            "task_priority_list": list(self.task_priority_list),
            "sensor_allocation": [
                {"resource_id": resource, "task_id": task}
                for resource, task in self.sensor_allocation
            ],
            "allocation_valid": bool(self.allocation_valid),
            "fleet_sharing_status": self.fleet_sharing_status,
            "standalone": bool(self.standalone),
            "fleet_peer_ids": list(self.fleet_peer_ids),
            "flags": list(self.flags),
            "valid": bool(self.valid),
        }


@dataclass(frozen=True)
class PayloadDisplayView:
    """Read-only payload monitor view for HMI display; no release command is produced."""

    valid: bool = True
    payload_quality: float = 0.90
    cargo_lock_state: str = "LOCKED"
    monitor_only: bool = True
    flags: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.monitor_only:
            raise ValueError("Payload display view must be monitor_only=True")

    def as_dict(self) -> dict[str, object]:
        return {
            "valid": bool(self.valid),
            "payload_quality": round(float(self.payload_quality), 6),
            "cargo_lock_state": self.cargo_lock_state,
            "monitor_only": True,
            "flags": list(self.flags),
        }


@dataclass(frozen=True)
class GroundResetRequest:
    """Authorised ground reset request after latched termination."""

    request_id: str
    operator_id: str
    role: str
    authenticated: bool
    on_ground: bool
    timestamp_s: float = 0.0


@dataclass(frozen=True)
class OperatorCommand:
    """Operator/HMI command with action-count and timing provenance."""

    command_id: str
    kind: str
    operator_id: str
    authenticated: bool = True
    actions_count: int = 2
    elapsed_s: float = 0.0
    timestamp_s: float = 0.0
    nonce: str = ""
    role: str = "OPERATOR"
    requested_action: str | None = None
    approval_id: str | None = None

    def as_dict(self) -> dict[str, object]:
        return {
            "command_id": self.command_id,
            "kind": self.kind,
            "operator_id": self.operator_id,
            "authenticated": bool(self.authenticated),
            "actions_count": int(self.actions_count),
            "elapsed_s": round(float(self.elapsed_s), 6),
            "timestamp_s": round(float(self.timestamp_s), 6),
            "nonce": self.nonce,
            "role": self.role,
            "requested_action": self.requested_action,
            "approval_id": self.approval_id,
        }


@dataclass(frozen=True)
class CommandValidation:
    """HMI validation outcome with confirmation and audit fields."""

    accepted: bool
    reason: str
    command_id: str
    kind: str
    operator_id: str
    authority_state: str
    authority_holder: str
    requires_confirmation: bool
    display_confirmation: str
    actions_count: int
    elapsed_s: float
    flags: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, object]:
        return {
            "accepted": bool(self.accepted),
            "reason": self.reason,
            "command_id": self.command_id,
            "kind": self.kind,
            "operator_id": self.operator_id,
            "authority_state": self.authority_state,
            "authority_holder": self.authority_holder,
            "requires_confirmation": bool(self.requires_confirmation),
            "display_confirmation": self.display_confirmation,
            "actions_count": int(self.actions_count),
            "elapsed_s": round(float(self.elapsed_s), 6),
            "flags": list(self.flags),
        }


@dataclass(frozen=True)
class Alert:
    """Prioritised operator alert."""

    alert_id: str
    code: str
    severity: str
    timestamp_s: float
    source: str
    message: str
    ack_required: bool
    acknowledged: bool = False

    def as_dict(self) -> dict[str, object]:
        return {
            "alert_id": self.alert_id,
            "code": self.code,
            "severity": self.severity,
            "timestamp_s": round(float(self.timestamp_s), 6),
            "source": self.source,
            "message": self.message,
            "ack_required": bool(self.ack_required),
            "acknowledged": bool(self.acknowledged),
        }


@dataclass(frozen=True)
class RuleWarning:
    """Safety/operational-rule warning raised by the autonomy supervisor."""

    code: str
    severity: str
    time_s: float
    message: str

    def as_dict(self) -> dict[str, object]:
        return {
            "code": self.code,
            "severity": self.severity,
            "time_s": round(float(self.time_s), 6),
            "message": self.message,
        }


@dataclass(frozen=True)
class AutonomyInputs:
    """Per-cycle inputs to the P7 mission/autonomy/failsafe/HMI supervisor.

    All P6 and payload inputs are read-only. No cargo-release request field exists.
    """

    time_s: float
    requested_phase: str = "MISSION"
    p6: P6StatusView = field(default_factory=P6StatusView)
    nav_confidence: float = 0.99
    nav_uncertainty_m: float = 0.5
    nav_valid: bool = True
    health_overall: str = "NOMINAL"
    authority_valid: bool = True
    datalink_valid: bool = True
    datalink_age_s: float = 0.0
    datalink_packet_ok_rate: float = 1.0
    datalink_auth_ok_rate: float = 1.0
    weather_ok: bool = True
    energy_margin_m: float = 1000.0
    energy_remaining_fraction: float = 0.50
    recovery_site_available: bool = True
    recovery_site_id: str = "HOME-PAD"
    recovery_site_authorized: bool = True
    emergency_site_available: bool = False
    emergency_site_id: str = ""
    divert_site_available: bool = False
    divert_site_id: str = ""
    hold_capable: bool = True
    operational_mode: str = "BVLOS"
    autonomy_level: str = "SUPERVISED"
    manual_takeover_switch: bool = False
    manual_feedback_ok: bool = True
    fleet: FleetReport | None = None
    payload: PayloadDisplayView = field(default_factory=PayloadDisplayView)
    operator_command: OperatorCommand | None = None
    acknowledge_alert_ids: tuple[str, ...] = ()
    ground_reset: GroundResetRequest | None = None
    unknown_trigger: bool = False
    operational_rule_warnings: tuple[str, ...] = ()


@dataclass(frozen=True)
class FailsafeInputs:
    """Inputs to failsafe/link-health/backup-plan arbitration."""

    time_s: float
    p6: P6StatusView = field(default_factory=P6StatusView)
    phase: str = "MISSION"
    health_overall: str = "NOMINAL"
    nav_valid: bool = True
    nav_confidence: float = 0.99
    nav_uncertainty_m: float = 0.5
    authority_invalid: bool = False
    operator_action: str = "NONE"
    datalink_valid: bool = True
    datalink_age_s: float = 0.0
    datalink_packet_ok_rate: float = 1.0
    datalink_auth_ok_rate: float = 1.0
    weather_ok: bool = True
    energy_margin_m: float = 1000.0
    energy_remaining_fraction: float = 0.50
    recovery_site_available: bool = True
    recovery_site_id: str = "HOME-PAD"
    recovery_site_authorized: bool = True
    emergency_site_available: bool = False
    emergency_site_id: str = ""
    divert_site_available: bool = False
    divert_site_id: str = ""
    hold_capable: bool = True
    termination_requested: bool = False
    unknown_trigger: bool = False


@dataclass(frozen=True)
class FailsafeTrigger:
    """One active failsafe trigger with action, priority, source, reason, and site."""

    action: str
    priority: int
    source: str
    reason: str
    site_id: str = ""

    def as_dict(self) -> dict[str, object]:
        return {
            "action": self.action,
            "priority": int(self.priority),
            "source": self.source,
            "reason": self.reason,
            "site_id": self.site_id,
        }


@dataclass(frozen=True)
class LinkHealth:
    """GCS link-health score and derived validity."""

    valid: bool
    age_s: float
    age_score: float
    packet_ok_rate: float
    auth_ok_rate: float
    score: float
    link_ok: bool

    def as_dict(self) -> dict[str, object]:
        return {
            "valid": bool(self.valid),
            "age_s": round(float(self.age_s), 6),
            "age_score": round(float(self.age_score), 6),
            "packet_ok_rate": round(float(self.packet_ok_rate), 6),
            "auth_ok_rate": round(float(self.auth_ok_rate), 6),
            "score": round(float(self.score), 6),
            "link_ok": bool(self.link_ok),
        }


@dataclass(frozen=True)
class FailsafeStatus:
    """Arbitrated failsafe state with all active triggers logged."""

    active: bool
    action: str
    trigger_source: str
    priority: int
    triggers: tuple[FailsafeTrigger, ...]
    backup_site_id: str
    link: LinkHealth
    activated_at_s: float | None
    flags: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, object]:
        return {
            "active": bool(self.active),
            "action": self.action,
            "trigger_source": self.trigger_source,
            "priority": int(self.priority),
            "triggers": [trigger.as_dict() for trigger in self.triggers],
            "backup_site_id": self.backup_site_id,
            "link": self.link.as_dict(),
            "activated_at_s": None
            if self.activated_at_s is None
            else round(float(self.activated_at_s), 6),
            "flags": list(self.flags),
        }


@dataclass(frozen=True)
class AuthorityStatus:
    """Human authority/autonomy state and approval-gate status."""

    state: str
    mode: str
    level: str
    holder: str
    approval_pending: bool
    approval_id: str | None
    approval_action: str | None
    countdown_s: float
    default_action: str | None
    transfer_state: str
    executed_action: str | None
    last_event: str
    flags: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, object]:
        return {
            "state": self.state,
            "mode": self.mode,
            "level": self.level,
            "holder": self.holder,
            "approval_pending": bool(self.approval_pending),
            "approval_id": self.approval_id,
            "approval_action": self.approval_action,
            "countdown_s": round(float(self.countdown_s), 6),
            "default_action": self.default_action if self.default_action is not None else "NONE",
            "transfer_state": self.transfer_state,
            "executed_action": self.executed_action,
            "last_event": self.last_event,
            "flags": list(self.flags),
        }


@dataclass(frozen=True)
class ManualSafetyStatus:
    """Deterministic manual-takeover/termination actuator-safing status."""

    active: bool
    latched: bool
    control_mode: str
    safe_state: bool
    motor_cutoff: bool
    surface_neutral: bool
    vtol_thrust_zero: bool
    feedback_ok: bool
    terminated_latched: bool
    last_feedback: str
    flags: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, object]:
        return {
            "active": bool(self.active),
            "latched": bool(self.latched),
            "control_mode": self.control_mode,
            "safe_state": bool(self.safe_state),
            "motor_cutoff": bool(self.motor_cutoff),
            "surface_neutral": bool(self.surface_neutral),
            "vtol_thrust_zero": bool(self.vtol_thrust_zero),
            "feedback_ok": bool(self.feedback_ok),
            "terminated_latched": bool(self.terminated_latched),
            "last_feedback": self.last_feedback,
            "flags": list(self.flags),
        }


@dataclass(frozen=True)
class HmiFrame:
    """Operator display frame content; payload/cargo fields are display-only."""

    time_s: float
    phase: str
    active_task_id: str
    autonomy_level: str
    authority_mode: str
    authority_state: str
    authority_holder: str
    approval_pending: bool
    approval_action: str | None
    countdown_s: float
    default_action: str | None
    alerts: tuple[Alert, ...]
    alert_count: int
    dropped_alerts: int
    link_score: float
    link_ok: bool
    nav_confidence: float
    nav_band: str
    nav_uncertainty_m: float
    energy_margin_m: float
    energy_remaining_fraction: float
    geofence_status: str
    daa_alert: str
    daa_action: str
    daa_min_separation_m: float | None
    daa_authority: str
    daa_countdown_s: float
    operational_mode: str
    health_overall: str
    weather_ok: bool
    fleet_sharing_status: str
    standalone: bool
    landing_status: str
    landing_decision: str
    payload_quality: float
    cargo_lock_state: str
    display_latency_ms: float
    rule_warnings: tuple[RuleWarning, ...]
    flags: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, object]:
        return {
            "time_s": round(float(self.time_s), 6),
            "phase": self.phase,
            "active_task_id": self.active_task_id,
            "autonomy_level": self.autonomy_level,
            "authority_mode": self.authority_mode,
            "authority_state": self.authority_state,
            "authority_holder": self.authority_holder,
            "approval_pending": bool(self.approval_pending),
            "approval_action": self.approval_action,
            "countdown_s": round(float(self.countdown_s), 6),
            "default_action": self.default_action,
            "alerts": [alert.as_dict() for alert in self.alerts],
            "alert_count": int(self.alert_count),
            "dropped_alerts": int(self.dropped_alerts),
            "link_score": round(float(self.link_score), 6),
            "link_ok": bool(self.link_ok),
            "nav_confidence": round(float(self.nav_confidence), 6),
            "nav_band": self.nav_band,
            "nav_uncertainty_m": round(float(self.nav_uncertainty_m), 6),
            "energy_margin_m": round(float(self.energy_margin_m), 6),
            "energy_remaining_fraction": round(float(self.energy_remaining_fraction), 6),
            "geofence_status": self.geofence_status,
            "daa_alert": self.daa_alert,
            "daa_action": self.daa_action,
            "daa_min_separation_m": None
            if self.daa_min_separation_m is None
            else round(float(self.daa_min_separation_m), 6),
            "daa_authority": self.daa_authority,
            "daa_countdown_s": round(float(self.daa_countdown_s), 6),
            "operational_mode": self.operational_mode,
            "health_overall": self.health_overall,
            "weather_ok": bool(self.weather_ok),
            "fleet_sharing_status": self.fleet_sharing_status,
            "standalone": bool(self.standalone),
            "landing_status": self.landing_status,
            "landing_decision": self.landing_decision,
            "payload_quality": round(float(self.payload_quality), 6),
            "cargo_lock_state": self.cargo_lock_state,
            "display_latency_ms": round(float(self.display_latency_ms), 6),
            "rule_warnings": [warning.as_dict() for warning in self.rule_warnings],
            "flags": list(self.flags),
        }


@dataclass(frozen=True)
class ActionOutcome:
    """Outcome of an authority action request/approval/denial."""

    accepted: bool
    reason: str
    executed_action: str | None = None
    requires_approval: bool = False
    approval_id: str | None = None
    flags: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, object]:
        return {
            "accepted": bool(self.accepted),
            "reason": self.reason,
            "executed_action": self.executed_action,
            "requires_approval": bool(self.requires_approval),
            "approval_id": self.approval_id,
            "flags": list(self.flags),
        }


@dataclass(frozen=True)
class AutonomyOutput:
    """Consolidated per-cycle P7 supervisor output."""

    time_s: float
    mission: MissionStatus
    authority: AuthorityStatus
    failsafe: FailsafeStatus
    manual: ManualSafetyStatus
    hmi: HmiFrame
    command_validation: CommandValidation | None
    daa_authority: str
    rule_warnings: tuple[RuleWarning, ...]
    events: tuple[TimelineEvent, ...]
    flags: tuple[str, ...] = ()
    valid: bool = True

    def as_dict(self) -> dict[str, object]:
        return {
            "time_s": round(float(self.time_s), 6),
            "mission": self.mission.as_dict(),
            "authority": self.authority.as_dict(),
            "failsafe": self.failsafe.as_dict(),
            "manual": self.manual.as_dict(),
            "hmi": self.hmi.as_dict(),
            "command_validation": None
            if self.command_validation is None
            else self.command_validation.as_dict(),
            "daa_authority": self.daa_authority,
            "rule_warnings": [warning.as_dict() for warning in self.rule_warnings],
            "events": [event.as_dict() for event in self.events],
            "flags": list(self.flags),
            "valid": bool(self.valid),
        }


def clamp_unit(value: float) -> float:
    """Clamp a finite scalar to [0, 1]."""

    return clamp(value, 0.0, 1.0)


def as_float_list(value: object) -> list[float]:
    """Convert a sequence-like JSON value to a plain list for diagnostics."""

    if not isinstance(value, (list, tuple)):
        raise TypeError("Expected a list-like value")
    result: list[float] = []
    for item in value:
        if not isinstance(item, (int, float)):
            raise TypeError("Expected numeric list item")
        result.append(float(item))
    return result


def dict_from_dataclass(value: Any) -> dict[str, object]:
    """Small helper used by tests/tooling to ensure JSON-dict conversion."""

    if not hasattr(value, "as_dict"):
        raise TypeError("Value does not expose as_dict()")
    result = value.as_dict()
    if not isinstance(result, dict):
        raise TypeError("as_dict() must return a dict")
    return result
