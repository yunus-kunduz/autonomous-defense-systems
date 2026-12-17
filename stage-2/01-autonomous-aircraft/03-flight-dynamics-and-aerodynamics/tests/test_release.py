"""Friendly drop-zone and fail-closed civil cargo-release tests."""

from __future__ import annotations

from dataclasses import replace
from typing import Any, cast

import numpy as np
import pytest

from hybrid_vtol import (
    CargoReleaseController,
    DropZoneEvidence,
    ReleaseEnvelope,
    ReleaseInputs,
    ReleaseState,
    ReleaseStep,
    assess_drop_zone,
    evaluate_release_request,
    nominal_drop_zone_evidence,
    nominal_release_inputs,
)


def test_nominal_zone_is_friendly_and_has_high_confidence() -> None:
    envelope = ReleaseEnvelope()
    evidence = nominal_drop_zone_evidence(envelope)
    assessment = assess_drop_zone(evidence, envelope)
    assert assessment.is_friendly
    assert assessment.site_ok and assessment.rtk_ok and assessment.marker_ok
    assert assessment.occupancy_clear and assessment.operator_confirmed
    assert assessment.friendly_confidence >= envelope.min_friendly_confidence
    assert assessment.reasons == ()


@pytest.mark.parametrize(
    ("overrides", "expected_reason"),
    [
        ({"site_id": "UNKNOWN-SITE"}, "site_id_unknown_or_mismatch"),
        ({"rtk_within_zone": False}, "rtk_outside_drop_zone"),
        ({"rtk_distance_m": 45.0}, "rtk_outside_drop_zone"),
        ({"rtk_distance_m": float("nan")}, "rtk_outside_drop_zone"),
        ({"marker_id": "FIDUCIAL-99"}, "marker_missing_or_mismatch"),
        ({"marker_quality": 0.50}, "marker_quality_below_threshold"),
        ({"marker_quality": float("nan")}, "marker_quality_below_threshold"),
        ({"occupancy": "OCCUPIED"}, "drop_zone_occupancy_not_clear"),
        ({"occupancy": "UNKNOWN"}, "drop_zone_occupancy_not_clear"),
        ({"operator_confirmed": False}, "operator_zone_not_confirmed"),
    ],
)
def test_invalid_or_unknown_zone_is_never_friendly(
    overrides: dict[str, object], expected_reason: str
) -> None:
    envelope = ReleaseEnvelope()
    evidence = replace(nominal_drop_zone_evidence(envelope), **cast(Any, overrides))
    assessment = assess_drop_zone(evidence, envelope)
    assert not assessment.is_friendly
    assert expected_reason in assessment.reasons


def test_zone_confidence_below_threshold_is_not_friendly() -> None:
    envelope = ReleaseEnvelope(min_friendly_confidence=0.995)
    assessment = assess_drop_zone(nominal_drop_zone_evidence(envelope), envelope)
    assert not assessment.is_friendly
    assert "friendly_confidence_below_threshold" in assessment.reasons


def test_operator_confirmation_is_mandatory_even_with_valid_marker() -> None:
    envelope = ReleaseEnvelope()
    evidence = nominal_drop_zone_evidence(envelope)
    no_operator = replace(evidence, operator_confirmed=False)
    assessment = assess_drop_zone(no_operator, envelope)
    assert not assessment.is_friendly
    # Weighted confidence is 0.90, yet the mandatory cue blocks release.
    assert assessment.friendly_confidence > envelope.min_friendly_confidence
    assert "operator_zone_not_confirmed" in assessment.reasons


def test_nominal_release_request_is_allowed() -> None:
    envelope = ReleaseEnvelope()
    inputs = nominal_release_inputs(envelope)
    decision = evaluate_release_request(inputs, envelope)
    assert decision.allow_release
    assert decision.reasons == ()
    assert decision.zone.is_friendly


@pytest.mark.parametrize(
    ("field_name", "value", "expected_reason"),
    [
        ("safe_arm_state", "SAFE_LOCKED", "safe_arm_not_armed"),
        ("safe_arm_state", "INHIBITED", "safe_arm_not_armed"),
        ("safe_arm_state", "FAULT", "safe_arm_not_armed"),
        ("cargo_mass_kg", 0.0, "cargo_mass_out_of_limits"),
        ("cargo_mass_kg", 26.0, "cargo_mass_out_of_limits"),
        ("cargo_mass_kg", float("nan"), "cargo_mass_out_of_limits"),
        ("cargo_cg_offset_m", 0.30, "cargo_cg_out_of_limits"),
        ("cargo_cg_offset_m", -0.30, "cargo_cg_out_of_limits"),
        ("cargo_cg_offset_m", float("nan"), "cargo_cg_out_of_limits"),
        ("cargo_lock_valid", False, "cargo_lock_invalid"),
        ("cargo_lock_state", "UNLOCKED", "cargo_lock_invalid"),
        ("cargo_lock_state", "UNKNOWN", "cargo_lock_invalid"),
        ("operator_zone_confirmed", False, "operator_zone_not_confirmed"),
        ("hitl_requested", False, "hitl_release_not_requested"),
        ("hitl_approval_valid", False, "hitl_approval_invalid"),
        ("approval_id", "", "hitl_approval_id_missing"),
        ("two_step_confirmed", False, "hitl_two_step_missing"),
        ("approval_age_s", -1.0, "hitl_approval_expired"),
        ("approval_age_s", 61.0, "hitl_approval_expired"),
        ("flight_phase", "CRUISE", "flight_phase_not_release"),
        ("flight_phase", "HOVER", "flight_phase_not_release"),
        ("altitude_m", 9.0, "altitude_outside_release_envelope"),
        ("altitude_m", 81.0, "altitude_outside_release_envelope"),
        ("altitude_m", float("nan"), "altitude_outside_release_envelope"),
        ("speed_mps", 8.1, "speed_outside_release_envelope"),
        ("speed_mps", -1.0, "speed_outside_release_envelope"),
        ("wind_mps", 10.1, "wind_outside_release_envelope"),
        ("wind_mps", -1.0, "wind_outside_release_envelope"),
        ("health_critical", True, "critical_health_fault"),
        ("authority_valid", False, "authority_invalid"),
        ("datalink_valid", False, "datalink_invalid"),
        ("actuator_feedback", "FAULT", "cargo_actuator_fault"),
        ("actuator_feedback", "UNKNOWN", "cargo_actuator_fault"),
        ("already_released", True, "already_released_latched"),
    ],
)
def test_every_single_interlock_fault_inhibits_release(
    field_name: str, value: object, expected_reason: str
) -> None:
    envelope = ReleaseEnvelope()
    inputs = replace(nominal_release_inputs(envelope), **cast(Any, {field_name: value}))
    decision = evaluate_release_request(inputs, envelope)
    assert not decision.allow_release
    assert expected_reason in decision.reasons


def test_zone_evidence_fault_also_inhibits_release_request() -> None:
    envelope = ReleaseEnvelope()
    base = nominal_release_inputs(envelope)
    bad_evidence = replace(base.drop_zone, occupancy="UNKNOWN")
    decision = evaluate_release_request(replace(base, drop_zone=bad_evidence), envelope)
    assert not decision.allow_release
    assert "drop_zone_occupancy_not_clear" in decision.reasons


def test_release_limits_are_inclusive_at_nominal_boundaries() -> None:
    envelope = ReleaseEnvelope()
    base = nominal_release_inputs(envelope)
    at_limits = replace(
        base,
        altitude_m=envelope.min_altitude_m,
        speed_mps=envelope.max_speed_mps,
        wind_mps=envelope.max_wind_mps,
        approval_age_s=envelope.approval_validity_s,
        cargo_mass_kg=envelope.max_cargo_mass_kg,
        cargo_cg_offset_m=envelope.max_cg_offset_m,
    )
    decision = evaluate_release_request(at_limits, envelope)
    assert decision.allow_release, decision.reasons


def _advance_to_release_ready(
    controller: CargoReleaseController, inputs: ReleaseInputs
) -> ReleaseStep:
    terminal_states = {
        ReleaseState.RELEASE_READY,
        ReleaseState.INHIBITED,
        ReleaseState.FAULT_LATCHED,
        ReleaseState.RELEASED,
    }
    last = controller.step(inputs)
    for _ in range(5):
        if last.state in terminal_states:
            return last
        last = controller.step(inputs)
    return last


def test_state_machine_nominal_sequence_and_latch() -> None:
    envelope = ReleaseEnvelope()
    inputs = nominal_release_inputs(envelope)
    controller = CargoReleaseController(envelope)

    step0 = controller.step(inputs)
    assert step0.state == ReleaseState.ARMED_WAIT_ZONE
    assert not step0.allow_release and step0.command == "INHIBIT"

    step1 = controller.step(inputs)
    assert step1.state == ReleaseState.ZONE_VERIFIED
    assert not step1.allow_release

    step2 = controller.step(inputs)
    assert step2.state == ReleaseState.APPROVAL_PENDING
    assert not step2.allow_release

    step3 = controller.step(inputs)
    assert step3.state == ReleaseState.RELEASE_READY
    assert step3.allow_release
    assert step3.command == "RELEASE"
    assert step3.decision.allow_release

    step4 = controller.step(replace(inputs, actuator_feedback="RELEASED"))
    assert step4.state == ReleaseState.RELEASED
    assert step4.allow_release
    assert step4.command == "RELEASE_CONFIRMED"
    assert controller.released
    assert controller.release_count == 1

    step5 = controller.step(inputs)
    assert step5.state == ReleaseState.RELEASED
    assert not step5.allow_release
    assert step5.command == "INHIBIT"
    assert "already_released_latched" in step5.reasons
    assert controller.release_count == 1


def test_state_machine_missing_approval_inhibits_fail_closed() -> None:
    envelope = ReleaseEnvelope()
    inputs = replace(nominal_release_inputs(envelope), hitl_approval_valid=False)
    controller = CargoReleaseController(envelope)
    last = _advance_to_release_ready(controller, inputs)
    assert last.state == ReleaseState.INHIBITED
    assert not last.allow_release
    assert last.command == "INHIBIT"
    assert "hitl_approval_invalid" in last.reasons
    assert controller.release_count == 0
    assert not controller.released


def test_state_machine_unverified_zone_inhibits_fail_closed() -> None:
    envelope = ReleaseEnvelope()
    base = nominal_release_inputs(envelope)
    inputs = replace(base, drop_zone=replace(base.drop_zone, site_id="UNKNOWN-SITE"))
    controller = CargoReleaseController(envelope)
    step0 = controller.step(inputs)
    assert step0.state == ReleaseState.ARMED_WAIT_ZONE
    step1 = controller.step(inputs)
    assert step1.state == ReleaseState.INHIBITED
    assert not step1.allow_release
    assert step1.command == "INHIBIT"
    assert "site_id_unknown_or_mismatch" in step1.reasons
    assert controller.release_count == 0
    reset = controller.step(replace(inputs, system_reset=True))
    assert reset.state == ReleaseState.SAFE_LOCKED
    assert reset.command == "INHIBIT"


def test_state_machine_actuator_fault_latches_and_requires_reset() -> None:
    envelope = ReleaseEnvelope()
    inputs = nominal_release_inputs(envelope)
    controller = CargoReleaseController(envelope)
    ready = _advance_to_release_ready(controller, inputs)
    assert ready.state == ReleaseState.RELEASE_READY and ready.command == "RELEASE"
    fault = controller.step(replace(inputs, actuator_feedback="FAULT"))
    assert fault.state == ReleaseState.FAULT_LATCHED
    assert not fault.allow_release
    assert fault.command == "INHIBIT"
    assert "actuator_feedback_fault" in fault.reasons
    assert controller.release_count == 0
    again = controller.step(inputs)
    assert again.state == ReleaseState.FAULT_LATCHED
    assert "fault_latched_requires_reset" in again.reasons
    reset = controller.step(replace(inputs, system_reset=True))
    assert reset.state == ReleaseState.SAFE_LOCKED
    assert not controller.released


def test_reset_requires_new_single_use_approval_id() -> None:
    envelope = ReleaseEnvelope()
    inputs = nominal_release_inputs(envelope)
    controller = CargoReleaseController(envelope)
    ready = _advance_to_release_ready(controller, inputs)
    assert ready.command == "RELEASE"
    released = controller.step(replace(inputs, actuator_feedback="RELEASED"))
    assert released.state == ReleaseState.RELEASED
    assert controller.release_count == 1

    reset = controller.step(replace(inputs, system_reset=True))
    assert reset.state == ReleaseState.SAFE_LOCKED
    assert not controller.released

    replay_attempt = _advance_to_release_ready(controller, inputs)
    assert replay_attempt.state == ReleaseState.INHIBITED
    assert "approval_id_already_used" in replay_attempt.reasons
    assert controller.release_count == 1

    controller.step(replace(inputs, system_reset=True, approval_id="HITL-REL-0002"))
    new_approval = replace(inputs, approval_id="HITL-REL-0002")
    ready2 = _advance_to_release_ready(controller, new_approval)
    assert ready2.command == "RELEASE"
    released2 = controller.step(replace(new_approval, actuator_feedback="RELEASED"))
    assert released2.state == ReleaseState.RELEASED
    assert controller.release_count == 2


def test_confidence_is_bounded_and_numeric_soft_quality_does_not_override_mandatory_flags() -> None:
    envelope = ReleaseEnvelope()
    evidence = replace(nominal_drop_zone_evidence(envelope), marker_quality=np.float64(0.79))
    assessment = assess_drop_zone(evidence, envelope)
    assert 0.0 <= assessment.friendly_confidence <= 1.0
    assert not assessment.is_friendly
    assert "marker_quality_below_threshold" in assessment.reasons

    unknown = DropZoneEvidence()
    assessment_unknown = assess_drop_zone(unknown, envelope)
    assert assessment_unknown.friendly_confidence == 0.0
    assert not assessment_unknown.is_friendly
