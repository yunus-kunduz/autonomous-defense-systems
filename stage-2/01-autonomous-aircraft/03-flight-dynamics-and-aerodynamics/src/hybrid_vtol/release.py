"""Friendly drop-zone verification and fail-closed civil cargo-release gating.

This module is intentionally limited to civil relief cargo. It contains no
weapon/effector interface, no targeting, and no autonomous release path.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from enum import Enum

import numpy as np

from .params import ReleaseEnvelope


class ReleaseState(str, Enum):
    SAFE_LOCKED = "SAFE_LOCKED"
    ARMED_WAIT_ZONE = "ARMED_WAIT_ZONE"
    ZONE_VERIFIED = "ZONE_VERIFIED"
    APPROVAL_PENDING = "APPROVAL_PENDING"
    RELEASE_READY = "RELEASE_READY"
    RELEASED = "RELEASED"
    INHIBITED = "INHIBITED"
    FAULT_LATCHED = "FAULT_LATCHED"


@dataclass(frozen=True)
class DropZoneEvidence:
    """Evidence used to decide whether a pre-briefed drop zone is friendly."""

    site_id: str = ""
    rtk_within_zone: bool = False
    rtk_distance_m: float = 999.0
    marker_id: str = ""
    marker_quality: float = 0.0
    occupancy: str = "UNKNOWN"  # CLEAR, OCCUPIED, UNKNOWN
    operator_confirmed: bool = False


@dataclass(frozen=True)
class DropZoneAssessment:
    site_ok: bool
    rtk_ok: bool
    marker_ok: bool
    occupancy_clear: bool
    operator_confirmed: bool
    friendly_confidence: float
    is_friendly: bool
    reasons: tuple[str, ...]


def assess_drop_zone(evidence: DropZoneEvidence, envelope: ReleaseEnvelope) -> DropZoneAssessment:
    """Combine site ID/geofence, RTK, visual marker, occupancy, and operator cues.

    Unknown, mismatched, ambiguous, or low-confidence evidence is never treated
    as friendly. The confidence is a bounded weighted score for explainability;
    mandatory boolean cues still apply even if the weighted score is high.
    """
    reasons: list[str] = []
    site_ok = evidence.site_id in envelope.allowed_site_ids
    if not site_ok:
        reasons.append("site_id_unknown_or_mismatch")

    rtk_ok = (
        bool(evidence.rtk_within_zone)
        and np.isfinite(evidence.rtk_distance_m)
        and 0.0 <= evidence.rtk_distance_m <= envelope.zone_radius_m
    )
    if not rtk_ok:
        reasons.append("rtk_outside_drop_zone")

    marker_match = evidence.marker_id == envelope.required_marker_id
    quality = (
        float(np.clip(evidence.marker_quality, 0.0, 1.0))
        if np.isfinite(evidence.marker_quality)
        else 0.0
    )
    marker_ok = marker_match and quality >= envelope.min_marker_quality
    if not marker_match:
        reasons.append("marker_missing_or_mismatch")
    elif quality < envelope.min_marker_quality:
        reasons.append("marker_quality_below_threshold")

    occupancy_clear = evidence.occupancy.strip().upper() == "CLEAR"
    if not occupancy_clear:
        reasons.append("drop_zone_occupancy_not_clear")

    operator_confirmed = bool(evidence.operator_confirmed)
    if not operator_confirmed:
        reasons.append("operator_zone_not_confirmed")

    marker_score = quality if marker_match else 0.0
    confidence = float(
        np.clip(
            0.25 * float(site_ok)
            + 0.25 * float(rtk_ok)
            + 0.30 * marker_score
            + 0.10 * float(occupancy_clear)
            + 0.10 * float(operator_confirmed),
            0.0,
            1.0,
        )
    )
    if confidence < envelope.min_friendly_confidence:
        reasons.append("friendly_confidence_below_threshold")

    is_friendly = (
        site_ok
        and rtk_ok
        and marker_ok
        and occupancy_clear
        and operator_confirmed
        and (confidence >= envelope.min_friendly_confidence)
    )
    return DropZoneAssessment(
        site_ok=site_ok,
        rtk_ok=rtk_ok,
        marker_ok=marker_ok,
        occupancy_clear=occupancy_clear,
        operator_confirmed=operator_confirmed,
        friendly_confidence=confidence,
        is_friendly=is_friendly,
        reasons=tuple(reasons),
    )


@dataclass(frozen=True)
class ReleaseInputs:
    """Inputs to the civil cargo-release decision and state machine."""

    safe_arm_state: str = "SAFE_LOCKED"  # SAFE_LOCKED, ARMED, INHIBITED, FAULT
    cargo_mass_kg: float = 10.0
    cargo_cg_offset_m: float = 0.0
    cargo_lock_state: str = "LOCKED"  # LOCKED, UNLOCKED, UNKNOWN, FAULT
    cargo_lock_valid: bool = True
    drop_zone: DropZoneEvidence = field(default_factory=DropZoneEvidence)
    operator_zone_confirmed: bool = False
    hitl_requested: bool = False
    hitl_approval_valid: bool = False
    approval_id: str = ""
    approval_age_s: float = 0.0
    two_step_confirmed: bool = False
    flight_phase: str = "HOVER"
    altitude_m: float = 50.0
    speed_mps: float = 0.0
    wind_mps: float = 0.0
    health_critical: bool = False
    authority_valid: bool = True
    datalink_valid: bool = True
    actuator_feedback: str = "LOCKED"  # LOCKED, RELEASED, MOVING, FAULT, UNKNOWN
    system_reset: bool = False
    already_released: bool = False


@dataclass(frozen=True)
class ReleaseDecision:
    allow_release: bool
    reasons: tuple[str, ...]
    zone: DropZoneAssessment


def nominal_drop_zone_evidence(envelope: ReleaseEnvelope) -> DropZoneEvidence:
    """Return a valid friendly drop-zone evidence set for nominal test scenarios."""
    return DropZoneEvidence(
        site_id=envelope.allowed_site_ids[0],
        rtk_within_zone=True,
        rtk_distance_m=4.0,
        marker_id=envelope.required_marker_id,
        marker_quality=0.96,
        occupancy="CLEAR",
        operator_confirmed=True,
    )


def nominal_release_inputs(envelope: ReleaseEnvelope) -> ReleaseInputs:
    """Return a fully valid release request for the baseline scenario matrix."""
    return ReleaseInputs(
        safe_arm_state="ARMED",
        cargo_mass_kg=10.0,
        cargo_cg_offset_m=0.02,
        cargo_lock_state="LOCKED",
        cargo_lock_valid=True,
        drop_zone=nominal_drop_zone_evidence(envelope),
        operator_zone_confirmed=True,
        hitl_requested=True,
        hitl_approval_valid=True,
        approval_id="HITL-REL-0001",
        approval_age_s=5.0,
        two_step_confirmed=True,
        flight_phase=envelope.allowed_phase,
        altitude_m=50.0,
        speed_mps=1.5,
        wind_mps=4.0,
        health_critical=False,
        authority_valid=True,
        datalink_valid=True,
        actuator_feedback="LOCKED",
    )


def evaluate_release_request(inputs: ReleaseInputs, envelope: ReleaseEnvelope) -> ReleaseDecision:
    """Evaluate every release interlock; any invalid/unknown condition inhibits release."""
    zone = assess_drop_zone(inputs.drop_zone, envelope)
    reasons: list[str] = []

    if not zone.is_friendly:
        reasons.extend(zone.reasons or ("drop_zone_not_friendly",))
    if inputs.already_released:
        reasons.append("already_released_latched")
    if inputs.safe_arm_state.strip().upper() != "ARMED":
        reasons.append("safe_arm_not_armed")
    if not inputs.cargo_lock_valid or inputs.cargo_lock_state.strip().upper() != "LOCKED":
        reasons.append("cargo_lock_invalid")
    if (
        not np.isfinite(inputs.cargo_mass_kg)
        or inputs.cargo_mass_kg <= 0.0
        or inputs.cargo_mass_kg > envelope.max_cargo_mass_kg
    ):
        reasons.append("cargo_mass_out_of_limits")
    if (
        not np.isfinite(inputs.cargo_cg_offset_m)
        or abs(inputs.cargo_cg_offset_m) > envelope.max_cg_offset_m
    ):
        reasons.append("cargo_cg_out_of_limits")
    if not inputs.operator_zone_confirmed:
        reasons.append("operator_zone_not_confirmed")
    if not inputs.hitl_requested:
        reasons.append("hitl_release_not_requested")
    if not inputs.hitl_approval_valid:
        reasons.append("hitl_approval_invalid")
    if not inputs.approval_id.strip():
        reasons.append("hitl_approval_id_missing")
    if not inputs.two_step_confirmed:
        reasons.append("hitl_two_step_missing")
    if (
        not np.isfinite(inputs.approval_age_s)
        or inputs.approval_age_s < 0.0
        or inputs.approval_age_s > envelope.approval_validity_s
    ):
        reasons.append("hitl_approval_expired")
    if inputs.flight_phase.strip().upper() != envelope.allowed_phase.strip().upper():
        reasons.append("flight_phase_not_release")
    if not np.isfinite(inputs.altitude_m) or not (
        envelope.min_altitude_m <= inputs.altitude_m <= envelope.max_altitude_m
    ):
        reasons.append("altitude_outside_release_envelope")
    if (
        not np.isfinite(inputs.speed_mps)
        or inputs.speed_mps < 0.0
        or inputs.speed_mps > envelope.max_speed_mps
    ):
        reasons.append("speed_outside_release_envelope")
    if (
        not np.isfinite(inputs.wind_mps)
        or inputs.wind_mps < 0.0
        or inputs.wind_mps > envelope.max_wind_mps
    ):
        reasons.append("wind_outside_release_envelope")
    if inputs.health_critical:
        reasons.append("critical_health_fault")
    if not inputs.authority_valid:
        reasons.append("authority_invalid")
    if not inputs.datalink_valid:
        reasons.append("datalink_invalid")
    if inputs.actuator_feedback.strip().upper() in {"FAULT", "UNKNOWN"}:
        reasons.append("cargo_actuator_fault")

    return ReleaseDecision(
        allow_release=len(reasons) == 0, reasons=tuple(dict.fromkeys(reasons)), zone=zone
    )


@dataclass(frozen=True)
class ReleaseStep:
    state: ReleaseState
    allow_release: bool
    command: str
    reasons: tuple[str, ...]
    decision: ReleaseDecision


class CargoReleaseController:
    """Fail-closed civil cargo-release state machine with HITL and latch."""

    def __init__(self, envelope: ReleaseEnvelope) -> None:
        self.envelope = envelope
        self.state = ReleaseState.SAFE_LOCKED
        self.released = False
        self.release_count = 0
        self.command_issued = False
        self.used_approval_ids: set[str] = set()

    def step(self, inputs: ReleaseInputs) -> ReleaseStep:
        zone = assess_drop_zone(inputs.drop_zone, self.envelope)
        decision = evaluate_release_request(
            replace(inputs, already_released=self.released), self.envelope
        )

        if inputs.system_reset:
            self.state = ReleaseState.SAFE_LOCKED
            self.released = False
            self.command_issued = False
            return ReleaseStep(self.state, False, "INHIBIT", ("operator_reset",), decision)

        if self.released or self.state == ReleaseState.RELEASED:
            self.state = ReleaseState.RELEASED
            return ReleaseStep(
                self.state, False, "INHIBIT", ("already_released_latched",), decision
            )
        if self.state == ReleaseState.FAULT_LATCHED:
            return ReleaseStep(
                self.state, False, "INHIBIT", ("fault_latched_requires_reset",), decision
            )
        if self.state == ReleaseState.INHIBITED:
            return ReleaseStep(
                self.state,
                False,
                "INHIBIT",
                ("inhibited_requires_reset",) + decision.reasons,
                decision,
            )

        if self.state == ReleaseState.RELEASE_READY and self.command_issued:
            feedback = inputs.actuator_feedback.strip().upper()
            if feedback == "RELEASED":
                self.state = ReleaseState.RELEASED
                self.released = True
                self.release_count += 1
                return ReleaseStep(self.state, True, "RELEASE_CONFIRMED", (), decision)
            if feedback in {"FAULT", "UNKNOWN"}:
                self.state = ReleaseState.FAULT_LATCHED
                return ReleaseStep(
                    self.state, False, "INHIBIT", ("actuator_feedback_fault",), decision
                )
            if not decision.allow_release:
                self.state = ReleaseState.INHIBITED
                return ReleaseStep(
                    self.state,
                    False,
                    "INHIBIT",
                    ("interlock_lost_before_feedback",) + decision.reasons,
                    decision,
                )
            return ReleaseStep(
                self.state, True, "RELEASE_PENDING", ("awaiting_actuator_feedback",), decision
            )

        # Pre-arm hardware/mass properties must be valid before leaving SAFE_LOCKED.
        prearm_reasons: list[str] = []
        if inputs.safe_arm_state.strip().upper() != "ARMED":
            prearm_reasons.append("safe_arm_not_armed")
        if not inputs.cargo_lock_valid or inputs.cargo_lock_state.strip().upper() != "LOCKED":
            prearm_reasons.append("cargo_lock_invalid")
        if (
            not np.isfinite(inputs.cargo_mass_kg)
            or inputs.cargo_mass_kg <= 0.0
            or inputs.cargo_mass_kg > self.envelope.max_cargo_mass_kg
        ):
            prearm_reasons.append("cargo_mass_out_of_limits")
        if (
            not np.isfinite(inputs.cargo_cg_offset_m)
            or abs(inputs.cargo_cg_offset_m) > self.envelope.max_cg_offset_m
        ):
            prearm_reasons.append("cargo_cg_out_of_limits")
        if prearm_reasons:
            self.state = ReleaseState.SAFE_LOCKED
            return ReleaseStep(self.state, False, "INHIBIT", tuple(prearm_reasons), decision)

        if self.state == ReleaseState.SAFE_LOCKED:
            self.state = ReleaseState.ARMED_WAIT_ZONE
            return ReleaseStep(
                self.state, False, "INHIBIT", ("awaiting_friendly_drop_zone",), decision
            )

        if self.state == ReleaseState.ARMED_WAIT_ZONE:
            if not zone.is_friendly:
                if inputs.hitl_requested:
                    self.state = ReleaseState.INHIBITED
                    return ReleaseStep(
                        self.state,
                        False,
                        "INHIBIT",
                        zone.reasons or ("drop_zone_not_friendly",),
                        decision,
                    )
                return ReleaseStep(
                    self.state,
                    False,
                    "INHIBIT",
                    zone.reasons or ("awaiting_friendly_drop_zone",),
                    decision,
                )
            self.state = ReleaseState.ZONE_VERIFIED
            return ReleaseStep(
                self.state,
                False,
                "INHIBIT",
                ("awaiting_operator_confirmation_and_hitl_request",),
                decision,
            )

        if self.state == ReleaseState.ZONE_VERIFIED:
            if not (inputs.operator_zone_confirmed and inputs.hitl_requested):
                return ReleaseStep(
                    self.state,
                    False,
                    "INHIBIT",
                    ("awaiting_operator_confirmation_and_hitl_request",),
                    decision,
                )
            self.state = ReleaseState.APPROVAL_PENDING
            return ReleaseStep(
                self.state, False, "INHIBIT", ("awaiting_authenticated_release_approval",), decision
            )

        if self.state == ReleaseState.APPROVAL_PENDING:
            if inputs.approval_id.strip() in self.used_approval_ids:
                self.state = ReleaseState.INHIBITED
                return ReleaseStep(
                    self.state, False, "INHIBIT", ("approval_id_already_used",), decision
                )
            if not decision.allow_release:
                self.state = ReleaseState.INHIBITED
                return ReleaseStep(self.state, False, "INHIBIT", decision.reasons, decision)
            self.state = ReleaseState.RELEASE_READY
            self.command_issued = True
            self.used_approval_ids.add(inputs.approval_id.strip())
            if inputs.actuator_feedback.strip().upper() == "RELEASED":
                self.state = ReleaseState.RELEASED
                self.released = True
                self.release_count += 1
                return ReleaseStep(self.state, True, "RELEASE_CONFIRMED", (), decision)
            if inputs.actuator_feedback.strip().upper() in {"FAULT", "UNKNOWN"}:
                self.state = ReleaseState.FAULT_LATCHED
                return ReleaseStep(
                    self.state, False, "INHIBIT", ("actuator_feedback_fault",), decision
                )
            return ReleaseStep(
                self.state, True, "RELEASE", ("awaiting_actuator_feedback",), decision
            )

        # Defensive fallback: the state machine must never fail open.
        self.state = ReleaseState.INHIBITED
        return ReleaseStep(self.state, False, "INHIBIT", ("unreachable_state_inhibited",), decision)
