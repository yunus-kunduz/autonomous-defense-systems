"""Pytest verification for the P10 safety/security and release baseline."""

from __future__ import annotations

import copy
import csv
import hashlib
import json
import re
import tempfile
from pathlib import Path
from typing import Any, cast

import pytest

from safety_security import (
    EXPECTED_SAFETY_IDS,
    FMEA_CATALOGUE,
    REGULATORY_ITEMS,
    SAFETY_GOALS,
    SAFETY_REQUIREMENTS,
    THREATS,
    analyse_all_fault_trees,
    analyse_fault_tree,
    audit_product_boundary,
    build_artifact_index,
    build_loss_of_control_tree,
    build_release_checklist,
    build_unintended_release_tree,
    fmea_summary,
    p10_analysis_source_digest,
    phase_source_digests,
    read_p9_card_requirements,
    read_traceability_safety_ids,
    regulatory_summary,
    release_checklist_summary,
    risk_band,
    rpn_band,
    safety_validation_summary,
    scan_package_boundary,
    scan_python_product,
    security_summary,
    validate_fmea_catalogue,
    validate_regulatory_items,
    validate_safety_catalogue,
    validate_threat_catalogue,
)
from safety_security.models import (
    BasicEvent,
    FailureMode,
    FaultTree,
    FaultTreeGate,
    RegulatoryItem,
    ReleaseCheckItem,
    SafetyRequirementRecord,
    Threat,
)
from safety_security.release import file_sha256

PROJECT_ROOT = Path(__file__).resolve().parents[2]
P10_DIR = PROJECT_ROOT / "10-safety-and-security"
EVIDENCE_DIR = PROJECT_ROOT / "12-results-and-evidence" / "p10"
P8_SUMMARY_PATH = PROJECT_ROOT / "12-results-and-evidence" / "p8" / "p8_summary.json"
P9_SUMMARY_PATH = PROJECT_ROOT / "12-results-and-evidence" / "p9" / "p9_summary.json"
P9_BOUNDARY_PATH = PROJECT_ROOT / "12-results-and-evidence" / "p9" / "p9_boundary_scan.json"
P9_CARDS_PATH = PROJECT_ROOT / "12-results-and-evidence" / "p9" / "p9_test_cards.csv"
ICD_PATH = PROJECT_ROOT / "02-architecture" / "interfaces" / "ICD.md"
EVIDENCE_FILES = (
    "p10_results.md",
    "p10_summary.json",
    "p10_safety_case.md",
    "p10_release_checklist.md",
    "p10_release_notes.md",
    "p10_safety_requirements.csv",
    "p10_fmea.csv",
    "p10_fta_cut_sets.csv",
    "p10_fta_importance.csv",
    "p10_threat_model.csv",
    "p10_regulatory_readiness.csv",
    "p10_release_checklist.csv",
    "p10_artifact_index.csv",
    "p10_boundary_audit.json",
    "p10_release_manifest.json",
    "p10_provenance.json",
    "p10_fmea_rpn.png",
    "p10_fta_cut_sets.png",
    "p10_security_risk_heatmap.png",
    "p10_readiness_summary.png",
)


def _load_json(path: Path) -> dict[str, Any]:
    loaded = json.loads(path.read_text(encoding="utf-8"))
    assert isinstance(loaded, dict)
    return cast(dict[str, Any], loaded)


def _basic(event_id: str, probability: float) -> BasicEvent:
    return BasicEvent(
        id=event_id,
        description=f"synthetic event {event_id}",
        probability_per_hour=probability,
        controls=("control",),
        safety_requirements=("SAF-001",),
        evidence=("synthetic",),
    )


def _synthetic_tree(gate_type: str) -> FaultTree:
    return FaultTree(
        top_event_id="TOP",
        title="synthetic tree",
        basic_events=(_basic("A", 0.1), _basic("B", 0.2)),
        gates=(FaultTreeGate("TOP", gate_type, ("A", "B")),),
    )


def test_safety_requirements_validate_against_baseline() -> None:
    assert validate_safety_catalogue(PROJECT_ROOT) == []
    summary = safety_validation_summary(PROJECT_ROOT)
    assert summary["requirement_count"] == 22
    assert summary["traceability_coverage_rate"] == 1.0
    assert summary["evidence_paths_checked"] == 13
    assert summary["reference_evidenced_count"] == 21
    assert summary["procedure_only_count"] == 1
    assert summary["reference_coverage_pct"] == 95.45
    assert summary["external_validation_tracked_count"] == 22
    assert summary["p9_explicit_card_covered_count"] == 22
    assert summary["p9_explicit_card_coverage_pct"] == 100.0
    assert summary["p9_card_gap_ids"] == []
    assert summary["safety_goal_count"] == 7
    assert summary["safety_goals_supported"] == 7
    assert summary["goal_requirement_union_count"] == 22

    records = {record.id: record for record in SAFETY_REQUIREMENTS}
    assert set(records) == set(EXPECTED_SAFETY_IDS)
    assert records["SAF-015"].evidence_status == "PROCEDURE_ONLY"
    assert records["SAF-015"].evidence == (
        "12-results-and-evidence/p9/p9_hil_iron_bird_procedures.md",
    )
    assert all(
        record.evidence_status != "PROCEDURE_ONLY"
        for key, record in records.items()
        if key != "SAF-015"
    )
    assert all(record.external_validation_note for record in records.values())
    assert read_traceability_safety_ids(PROJECT_ROOT) == set(EXPECTED_SAFETY_IDS)
    p9_cards = read_p9_card_requirements(PROJECT_ROOT)
    assert p9_cards["SAF-022"] == ("FT-03", "IB-04")
    assert p9_cards["SAF-001"] == ("SIL-P9-BOUNDARY",)
    assert len(SAFETY_GOALS) == 7
    assert {req for goal in SAFETY_GOALS for req in goal.safety_requirements} == set(
        EXPECTED_SAFETY_IDS
    )


def test_safety_requirement_model_validation() -> None:
    with pytest.raises(ValueError, match="must start with SAF-"):
        SafetyRequirementRecord(
            id="BAD-001",
            summary="summary",
            parent_sys=("SYS-X-001",),
            software_requirements=("SWR-X-001",),
            evidence=("path",),
            evidence_status="REFERENCE_EVIDENCE",
            external_validation_note="note",
        )
    with pytest.raises(ValueError, match="invalid evidence_status"):
        SafetyRequirementRecord(
            id="SAF-999",
            summary="summary",
            parent_sys=("SYS-X-001",),
            software_requirements=("SWR-X-001",),
            evidence=("path",),
            evidence_status="CERTIFIED",
            external_validation_note="note",
        )
    with pytest.raises(ValueError, match="duplicates"):
        SafetyRequirementRecord(
            id="SAF-998",
            summary="summary",
            parent_sys=("SYS-X-001", "SYS-X-001"),
            software_requirements=("SWR-X-001",),
            evidence=("path",),
            evidence_status="REFERENCE_EVIDENCE",
            external_validation_note="note",
        )


def test_fmea_catalogue_coverage_and_summary() -> None:
    covered = validate_fmea_catalogue(FMEA_CATALOGUE, set(EXPECTED_SAFETY_IDS))
    assert covered == sorted(EXPECTED_SAFETY_IDS)
    assert len(FMEA_CATALOGUE) == 22
    assert len({mode.id for mode in FMEA_CATALOGUE}) == 22
    for mode in FMEA_CATALOGUE:
        assert mode.initial_rpn == mode.severity * mode.occurrence * mode.detection
        assert (
            mode.residual_rpn == mode.severity * mode.residual_occurrence * mode.residual_detection
        )
        assert mode.residual_rpn <= mode.initial_rpn
        assert mode.initial_band == rpn_band(mode.initial_rpn)
        assert mode.residual_band == rpn_band(mode.residual_rpn)
        assert mode.safety_requirements
        assert mode.evidence

    summary = fmea_summary()
    assert summary["failure_mode_count"] == 22
    assert summary["initial_band_counts"] == {
        "LOW": 0,
        "MEDIUM": 4,
        "HIGH": 15,
        "CRITICAL": 3,
    }
    assert summary["residual_band_counts"] == {
        "LOW": 8,
        "MEDIUM": 12,
        "HIGH": 2,
        "CRITICAL": 0,
    }
    assert summary["total_initial_rpn"] == 3546
    assert summary["total_residual_rpn"] == 1580
    assert summary["mean_initial_rpn"] == 161.18
    assert summary["mean_residual_rpn"] == 71.82
    assert summary["overall_rpn_reduction_pct"] == 55.44
    assert summary["worst_initial"] == {"id": "FM-17", "initial_rpn": 225}
    assert summary["worst_residual"] == {"id": "FM-12", "residual_rpn": 160}
    assert summary["residual_high_or_critical"] == ["FM-12", "FM-17"]
    assert summary["residual_high_external_tracked"] is True

    modes = {mode.id: mode for mode in FMEA_CATALOGUE}
    assert (modes["FM-17"].initial_rpn, modes["FM-17"].residual_rpn) == (225, 144)
    assert (modes["FM-12"].initial_rpn, modes["FM-12"].residual_rpn) == (200, 160)
    assert (modes["FM-20"].initial_rpn, modes["FM-20"].residual_rpn) == (200, 60)


def test_fmea_model_validation_and_band_helpers() -> None:
    assert rpn_band(60) == "LOW"
    assert rpn_band(61) == "MEDIUM"
    assert rpn_band(120) == "MEDIUM"
    assert rpn_band(121) == "HIGH"
    assert rpn_band(200) == "HIGH"
    assert rpn_band(201) == "CRITICAL"
    with pytest.raises(ValueError):
        rpn_band(0)
    assert risk_band(4) == "LOW"
    assert risk_band(5) == "MEDIUM"
    assert risk_band(9) == "MEDIUM"
    assert risk_band(10) == "HIGH"
    assert risk_band(14) == "HIGH"
    assert risk_band(15) == "CRITICAL"
    with pytest.raises(ValueError):
        risk_band(0)
    with pytest.raises(ValueError):
        risk_band(26)

    template: dict[str, Any] = {
        "id": "FM-T",
        "subsystem": "Test",
        "failure_mode": "synthetic failure",
        "effect": "synthetic effect",
        "severity": 5,
        "occurrence": 4,
        "detection": 3,
        "residual_occurrence": 2,
        "residual_detection": 2,
        "mitigation": "mitigation",
        "safety_requirements": ("SAF-001",),
        "evidence": ("path",),
        "verification_status": "REFERENCE_EVIDENCE",
        "residual_note": "note",
    }
    valid = FailureMode(**template)
    assert valid.initial_rpn == 60
    assert valid.initial_band == "LOW"
    with pytest.raises(ValueError, match="residual occurrence"):
        FailureMode(**{**template, "residual_occurrence": 5})
    with pytest.raises(ValueError, match="invalid verification_status"):
        FailureMode(**{**template, "verification_status": "CERTIFIED"})
    with pytest.raises(ValueError, match="duplicates"):
        FailureMode(**{**template, "safety_requirements": ("SAF-001", "SAF-001")})
    with pytest.raises(ValueError, match="between 1 and 10"):
        FailureMode(**{**template, "detection": 11})


def test_synthetic_fault_tree_exact_boolean_analysis() -> None:
    or_result = analyse_fault_tree(_synthetic_tree("OR"))
    assert or_result["top_event_probability_per_hour"] == pytest.approx(0.28)
    assert or_result["minimum_cut_set_order"] == 1
    assert or_result["minimal_cut_set_count"] == 2
    assert or_result["cut_set_probability_sum_per_hour"] == pytest.approx(0.3)
    assert or_result["cut_set_sum_ratio"] == pytest.approx(0.3 / 0.28)
    or_cuts = cast(list[dict[str, object]], or_result["cut_sets"])
    assert [row["cut_set"] for row in or_cuts] == ["A", "B"]
    or_importance = cast(list[dict[str, object]], or_result["importance"])
    assert {row["basic_event_id"]: row["birnbaum_importance"] for row in or_importance} == {
        "A": pytest.approx(0.8),
        "B": pytest.approx(0.9),
    }

    and_result = analyse_fault_tree(_synthetic_tree("AND"))
    assert and_result["top_event_probability_per_hour"] == pytest.approx(0.02)
    assert and_result["minimum_cut_set_order"] == 2
    assert and_result["minimal_cut_set_count"] == 1
    assert and_result["cut_set_probability_sum_per_hour"] == pytest.approx(0.02)
    and_cuts = cast(list[dict[str, object]], and_result["cut_sets"])
    assert [row["cut_set"] for row in and_cuts] == ["A + B"]
    and_importance = cast(list[dict[str, object]], and_result["importance"])
    assert {row["basic_event_id"]: row["birnbaum_importance"] for row in and_importance} == {
        "A": pytest.approx(0.2),
        "B": pytest.approx(0.1),
    }


def test_fault_tree_validation_rejects_unreachable_and_cycle() -> None:
    unreachable = FaultTree(
        top_event_id="TOP",
        title="unreachable event",
        basic_events=(_basic("A", 0.1), _basic("B", 0.2)),
        gates=(FaultTreeGate("TOP", "OR", ("A",)),),
    )
    with pytest.raises(ValueError, match="unreachable basic events"):
        analyse_fault_tree(unreachable)

    cyclic = FaultTree(
        top_event_id="G-A",
        title="cyclic tree",
        basic_events=(_basic("A", 0.1),),
        gates=(
            FaultTreeGate("G-A", "OR", ("G-B", "A")),
            FaultTreeGate("G-B", "OR", ("G-A",)),
        ),
    )
    with pytest.raises(ValueError, match="cycle detected"):
        analyse_fault_tree(cyclic)

    with pytest.raises(ValueError, match="gate cannot reference itself"):
        FaultTreeGate("G-X", "AND", ("G-X",))


def test_p10_fault_trees_and_expected_probabilities() -> None:
    loss_tree = build_loss_of_control_tree()
    release_tree = build_unintended_release_tree()
    assert len(loss_tree.basic_events) == 14
    assert len(loss_tree.gates) == 8
    assert len(release_tree.basic_events) == 8
    assert len(release_tree.gates) == 5

    analyses = {item["tree_id"]: item for item in analyse_all_fault_trees()}
    assert set(analyses) == {"TOP-LOC", "TOP-UNINTENDED-RELEASE"}
    loss = analyses["TOP-LOC"]
    release = analyses["TOP-UNINTENDED-RELEASE"]
    assert loss["top_event_probability_per_hour"] == pytest.approx(9.799630605538236e-05)
    assert loss["top_event_probability_per_million_hours"] == pytest.approx(97.99630605538236)
    assert loss["minimal_cut_set_count"] == 11
    assert loss["minimum_cut_set_order"] == 1
    assert loss["cut_set_sum_ratio"] == pytest.approx(1.0000420112224977)
    loss_cuts = cast(list[dict[str, object]], loss["cut_sets"])
    assert sum(1 for row in loss_cuts if row["order"] == 1) == 8
    assert sum(1 for row in loss_cuts if row["order"] == 2) == 3
    assert len({row["cut_set"] for row in loss_cuts}) == 11
    loss_importance = cast(list[dict[str, object]], loss["importance"])
    assert loss_importance[0]["basic_event_id"] == "BE-NAV-GNSS"
    assert loss_importance[0]["birnbaum_importance"] == pytest.approx(0.9999220021339857, rel=1e-9)
    importance_values = [float(cast(float, row["birnbaum_importance"])) for row in loss_importance]
    assert importance_values == sorted(importance_values, reverse=True)

    assert release["top_event_probability_per_hour"] == pytest.approx(
        6.800419997503966e-11, rel=1e-9
    )
    assert release["minimal_cut_set_count"] == 4
    assert release["minimum_cut_set_order"] == 2
    assert release["cut_set_sum_ratio"] == pytest.approx(1.000000000367041, rel=1e-9)
    release_cuts = cast(list[dict[str, object]], release["cut_sets"])
    assert all(int(cast(int, row["order"])) >= 2 for row in release_cuts)
    assert {row["cut_set"] for row in release_cuts} == {
        "BE-BRIDGE-INJECT + BE-FCC-GATE-BYPASS",
        "BE-DRIVER-STUCK + BE-SAFE-ARM-FAIL",
        "BE-APPROVAL-BYPASS + BE-INTERLOCK-FAIL + BE-LATCH-FAIL",
        "BE-APPROVAL-BYPASS + BE-INTERLOCK-FAIL + BE-ZONE-FALSE",
    }
    release_cut_sum = sum(float(cast(float, row["probability_per_hour"])) for row in release_cuts)
    assert release_cut_sum == pytest.approx(6.8e-11, rel=1e-12)
    release_top = cast(float, release["top_event_probability_per_hour"])
    assert release_cut_sum - release_top < 1e-18
    assert release_cut_sum / release_top == pytest.approx(1.0, rel=1e-9)


def test_threat_model_catalogue_and_summary() -> None:
    assert validate_threat_catalogue(PROJECT_ROOT) == []
    assert len(THREATS) == 15
    assert len({threat.id for threat in THREATS}) == 15
    assert {threat.stride for threat in THREATS} == {
        "Spoofing",
        "Tampering",
        "Repudiation",
        "Information Disclosure",
        "Denial of Service",
        "Elevation of Privilege",
    }
    summary = security_summary()
    assert summary["threat_count"] == 15
    assert summary["initial_band_counts"] == {
        "LOW": 0,
        "MEDIUM": 0,
        "HIGH": 6,
        "CRITICAL": 9,
    }
    assert summary["residual_band_counts"] == {
        "LOW": 2,
        "MEDIUM": 8,
        "HIGH": 3,
        "CRITICAL": 2,
    }
    assert summary["total_initial_score"] == 231
    assert summary["total_residual_score"] == 137
    assert summary["mean_initial_score"] == 15.4
    assert summary["mean_residual_score"] == 9.13
    assert summary["overall_risk_reduction_pct"] == 40.69
    assert summary["external_validation_required_count"] == 12
    assert summary["high_critical_residual_count"] == 5
    assert summary["high_critical_residual_ids"] == [
        "TH-03",
        "TH-08",
        "TH-09",
        "TH-10",
        "TH-13",
    ]
    assert summary["all_high_critical_residual_external_tracked"] is True

    threats = {threat.id: threat for threat in THREATS}
    assert (threats["TH-08"].residual_score, threats["TH-08"].residual_band) == (20, "CRITICAL")
    assert (threats["TH-09"].residual_score, threats["TH-09"].residual_band) == (15, "CRITICAL")
    assert (threats["TH-01"].initial_score, threats["TH-01"].residual_score) == (20, 8)
    assert (threats["TH-13"].residual_score, threats["TH-13"].residual_band) == (12, "HIGH")
    assert threats["TH-08"].external_validation_required is True


def test_threat_model_validation_rules() -> None:
    template: dict[str, Any] = {
        "id": "TH-T",
        "stride": "Spoofing",
        "asset_interface": "interface",
        "description": "description",
        "likelihood_initial": 3,
        "impact_initial": 4,
        "controls": "controls",
        "safety_requirements": ("SAF-018",),
        "evidence": ("path",),
        "residual_likelihood": 2,
        "residual_impact": 3,
        "external_validation_required": True,
        "residual_note": "note",
    }
    valid = Threat(**template)
    assert valid.initial_score == 12
    assert valid.residual_score == 6
    assert valid.status == "EXTERNAL_VALIDATION_REQUIRED"
    with pytest.raises(ValueError, match="invalid STRIDE"):
        Threat(**{**template, "stride": "Other"})
    with pytest.raises(ValueError, match="between 1 and 5"):
        Threat(**{**template, "impact_initial": 6})
    with pytest.raises(ValueError, match="residual likelihood cannot exceed"):
        Threat(**{**template, "residual_likelihood": 4})
    with pytest.raises(ValueError, match="high/critical residual risk must require external"):
        Threat(
            **{
                **template,
                "residual_likelihood": 3,
                "residual_impact": 4,
                "external_validation_required": False,
            }
        )


def test_regulatory_readiness_dispositions() -> None:
    assert validate_regulatory_items(PROJECT_ROOT) == []
    assert len(REGULATORY_ITEMS) == 13
    assert len({item.id for item in REGULATORY_ITEMS}) == 13
    summary = regulatory_summary()
    assert summary["item_count"] == 13
    assert summary["project_ready_count"] == 5
    assert summary["external_action_required_count"] == 8
    assert summary["project_ready_pct"] == 38.46
    assert summary["regulatory_approval_claimed"] is False
    by_id = {item.id: item for item in REGULATORY_ITEMS}
    assert {key for key, item in by_id.items() if item.status == "PROJECT_READY"} == {
        "REG-01",
        "REG-02",
        "REG-03",
        "REG-04",
        "REG-05",
    }
    assert {key for key, item in by_id.items() if item.status == "EXTERNAL_ACTION_REQUIRED"} == {
        "REG-06",
        "REG-07",
        "REG-08",
        "REG-09",
        "REG-10",
        "REG-11",
        "REG-12",
        "REG-13",
    }
    assert "p10_results.md" in by_id["REG-05"].evidence_or_action
    assert (
        "NOT_EXECUTED" in by_id["REG-09"].evidence_or_action
        or "IB-04" in by_id["REG-09"].evidence_or_action
    )
    with pytest.raises(ValueError, match="invalid status"):
        RegulatoryItem(
            id="REG-T",
            area="area",
            item="item",
            status="APPROVED",
            owner="owner",
            evidence_or_action="action",
            limitation="limitation",
        )


def test_release_checklist_dispositions_and_fail_closed_guards() -> None:
    summary = _load_json(EVIDENCE_DIR / "p10_summary.json")
    safety = summary["safety_requirements"]
    fmea = summary["fmea"]
    security = summary["security"]
    regulatory = summary["regulatory"]
    test_cards = summary["test_card_baseline"]
    checklist = build_release_checklist(
        p8_all_passed=True,
        p9_all_passed=True,
        safety_reference_pct=float(safety["reference_coverage_pct"]),
        safety_procedure_only_count=int(safety["procedure_only_count"]),
        fmea_mode_count=int(fmea["failure_mode_count"]),
        fmea_residual_high_count=len(fmea["residual_high_or_critical"]),
        fta_tree_count=len(summary["fta"]),
        security_threat_count=int(security["threat_count"]),
        security_high_critical_residual_count=int(security["high_critical_residual_count"]),
        boundary_passed=True,
        icd_interface_group_count=int(test_cards["icd_interface_group_count"]),
        test_card_count=int(test_cards["test_card_count"]),
        test_cards_executed=int(test_cards["test_cards_executed"]),
        test_cards_not_executed=int(test_cards["test_cards_not_executed"]),
        p9_requirement_coverage_pct=float(test_cards["p9_requirement_coverage_pct"]),
        p9_card_safety_gap_count=len(test_cards["safety_requirement_card_gap_ids"]),
        artifact_index_count=int(summary["artifact_index"]["entries"]),
        risk_count=27,
        regulatory_ready_count=int(regulatory["project_ready_count"]),
        regulatory_total_count=int(regulatory["item_count"]),
        manifest_complete=True,
    )
    assert len(checklist) == 16
    assert len({item.id for item in checklist}) == 16
    names = {item.id: item for item in checklist}
    assert names["REL-01"].status == "PASS"
    assert names["REL-08"].status == "PASS"
    assert names["REL-09"].status == "PASS_WITH_LIMITATION"
    assert "SAF-022" in names["REL-09"].limitation
    assert "13 planned cards are NOT_EXECUTED" in names["REL-09"].limitation
    assert names["REL-11"].status == "EXTERNAL_ACTION_REQUIRED"
    assert names["REL-14"].status == "EXTERNAL_ACTION_REQUIRED"
    assert "TH-08/TH-09" in names["REL-14"].limitation
    assert names["REL-16"].status == "PASS"

    checklist_summary = release_checklist_summary(
        checklist,
        p8_all_passed=True,
        p9_all_passed=True,
        boundary_passed=True,
        manifest_complete=True,
        safety_reference_pct=95.45,
        security_high_critical_residual_count=5,
    )
    assert checklist_summary["status_counts"] == {
        "PASS": 4,
        "PASS_WITH_LIMITATION": 8,
        "EXTERNAL_ACTION_REQUIRED": 4,
    }
    assert checklist_summary["overall_release_status"] == (
        "REFERENCE_BASELINE_COMPLETE_WITH_EXTERNAL_GAPS"
    )
    assert checklist_summary["operational_release_authorized"] is False
    assert checklist_summary["certification_claimed"] is False
    assert checklist_summary["airworthiness_claimed"] is False

    common: dict[str, Any] = {
        "p8_all_passed": True,
        "p9_all_passed": True,
        "safety_reference_pct": 95.45,
        "safety_procedure_only_count": 1,
        "fmea_mode_count": 22,
        "fmea_residual_high_count": 2,
        "fta_tree_count": 2,
        "security_threat_count": 15,
        "security_high_critical_residual_count": 5,
        "boundary_passed": True,
        "icd_interface_group_count": 16,
        "test_card_count": 45,
        "test_cards_executed": 32,
        "test_cards_not_executed": 13,
        "p9_requirement_coverage_pct": 100.0,
        "p9_card_safety_gap_count": 0,
        "artifact_index_count": 109,
        "risk_count": 27,
        "regulatory_ready_count": 5,
        "regulatory_total_count": 13,
        "manifest_complete": True,
    }
    for key in ("p8_all_passed", "p9_all_passed", "boundary_passed", "manifest_complete"):
        with pytest.raises(ValueError):
            build_release_checklist(**{**common, key: False})


def test_release_status_derived_from_gates_and_checklist_counts() -> None:
    def item(item_id: str, status: str) -> ReleaseCheckItem:
        return ReleaseCheckItem(
            id=item_id,
            area="area",
            check="check",
            status=status,
            evidence="evidence",
            limitation="limitation",
        )

    def summary(items: tuple[ReleaseCheckItem, ...], *, gates: bool) -> dict[str, Any]:
        return release_checklist_summary(
            items,
            p8_all_passed=gates,
            p9_all_passed=gates,
            boundary_passed=gates,
            manifest_complete=gates,
            safety_reference_pct=95.45,
            security_high_critical_residual_count=5,
        )

    blocked = summary((item("REL-T1", "PASS"),), gates=False)
    assert blocked["overall_release_status"] == "REFERENCE_BASELINE_INCOMPLETE"
    gapped = summary(
        (item("REL-T1", "PASS"), item("REL-T2", "EXTERNAL_ACTION_REQUIRED")), gates=True
    )
    assert gapped["overall_release_status"] == "REFERENCE_BASELINE_COMPLETE_WITH_EXTERNAL_GAPS"
    complete = summary((item("REL-T1", "PASS"),), gates=True)
    assert complete["overall_release_status"] == "REFERENCE_BASELINE_COMPLETE"


def test_icd_and_p9_test_card_baseline() -> None:
    icd_text = ICD_PATH.read_text(encoding="utf-8")
    groups = sorted(set(re.findall(r"^\| `(IF-[A-Z]+)`", icd_text, flags=re.MULTILINE)))
    assert len(groups) == 16
    assert "IF-CARGO" in groups
    assert "no weapon" in icd_text.lower()
    with P9_CARDS_PATH.open(encoding="utf-8", newline="") as handle:
        cards = list(csv.DictReader(handle))
    assert len(cards) == 45
    levels: dict[str, int] = {}
    for row in cards:
        levels[row["level"]] = levels.get(row["level"], 0) + 1
    assert levels == {"MIL": 28, "SIL": 4, "HIL": 4, "IRON_BIRD": 5, "FLIGHT": 4}
    assert sum(1 for row in cards if row["status"] == "EXECUTED") == 32
    assert sum(1 for row in cards if row["status"] == "NOT_EXECUTED") == 13
    tagged = [row["test_id"] for row in cards if "SAF-022" in row["requirements"].split(";")]
    assert tagged == ["IB-04", "FT-03"]
    assert all(
        "SYS-PLT-009" in row["requirements"].split(";") for row in cards if row["test_id"] in tagged
    )


def test_product_and_package_boundary_scans() -> None:
    product = scan_python_product(PROJECT_ROOT)
    assert product["passed"] is True
    assert int(cast(int, product["files_scanned"])) >= 60
    assert int(cast(int, product["identifiers_scanned"])) >= 40_000
    assert product["finding_count"] == 0
    assert product["findings"] == []

    package = scan_package_boundary(P10_DIR / "src")
    assert package["passed"] is True
    assert int(cast(int, package["files_scanned"])) >= 8
    assert int(cast(int, package["identifiers_scanned"])) >= 2_500
    assert package["finding_count"] == 0

    with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as temp_name:
        temp_path = Path(temp_name)
        bad = temp_path / "bad_module.py"
        bad.write_text("def release_command() -> None:\n    pass\n", encoding="utf-8")
        bad_result = scan_package_boundary(temp_path)
        assert bad_result["passed"] is False
        findings = cast(list[dict[str, str]], bad_result["findings"])
        assert findings[0]["identifier"] == "release_command"


def test_package_boundary_scan_checks_import_components_asnames_and_keywords(
    tmp_path: Path,
) -> None:
    source = tmp_path / "source"
    source.mkdir()
    (source / "fixture.py").write_text(
        "import weapon_system.core\n"
        "from weapon_system import helper\n"
        "import foo as effector\n"
        "from bar import baz as targeting\n"
        "g(targeting=1)\n",
        encoding="utf-8",
    )
    result = scan_package_boundary(source)
    assert result["passed"] is False
    findings = cast(list[dict[str, str]], result["findings"])
    assert sorted(finding["identifier"] for finding in findings) == sorted(
        ["weapon_system", "weapon_system", "effector", "targeting", "targeting"]
    )
    assert {finding["kind"] for finding in findings} == {"import", "keyword"}


def test_product_boundary_audit_passes_and_fails_closed() -> None:
    p8_summary = _load_json(P8_SUMMARY_PATH)
    p9_boundary = _load_json(P9_BOUNDARY_PATH)
    result = audit_product_boundary(
        PROJECT_ROOT,
        p8_summary=p8_summary,
        p9_boundary=p9_boundary,
        architecture_validator_passed=True,
    )
    assert result["passed"] is True
    assert result["second_release_path_added"] is False
    assert result["weapon_effector_targeting_interface_added"] is False
    p8_snapshot = cast(dict[str, Any], result["p8_boundary_snapshot"])
    p9_snapshot = cast(dict[str, Any], result["p9_boundary_snapshot"])
    assert p8_snapshot["clean"] is True
    assert p9_snapshot["clean"] is True
    assert p9_snapshot["finding_count"] == 0

    tampered = copy.deepcopy(p8_summary)
    tampered_boundary = cast(dict[str, Any], tampered["boundary"])
    tampered_boundary["second_release_path_added"] = True
    bad = audit_product_boundary(
        PROJECT_ROOT,
        p8_summary=tampered,
        p9_boundary=p9_boundary,
        architecture_validator_passed=True,
    )
    assert bad["passed"] is False
    assert bad["second_release_path_added"] is True
    bad_p9 = audit_product_boundary(
        PROJECT_ROOT,
        p8_summary=p8_summary,
        p9_boundary={**p9_boundary, "finding_count": 1},
        architecture_validator_passed=False,
    )
    assert bad_p9["passed"] is False


def test_artifact_index_and_source_digests() -> None:
    rows = build_artifact_index(PROJECT_ROOT)
    assert len(rows) >= 100
    categories = {str(row["category"]) for row in rows}
    assert {
        "evidence_p0_p2",
        "evidence_p3",
        "evidence_p4",
        "evidence_p5",
        "evidence_p6",
        "evidence_p7",
        "evidence_p8",
        "evidence_p9",
        "baseline_document",
        "configuration",
    } <= categories
    assert len({str(row["artifact_id"]) for row in rows}) == len(rows)
    paths = {str(row["path"]) for row in rows}
    assert "12-results-and-evidence/p9/p9_test_cards.csv" in paths
    assert "08-embedded-software/config/fcc_config.ini" in paths
    assert "10-safety-and-security/pyproject.toml" in paths
    for row in rows:
        path = PROJECT_ROOT / str(row["path"])
        assert path.is_file()
        assert int(cast(int, row["bytes"])) == path.stat().st_size
        assert row["sha256"] == file_sha256(path)

    digests = phase_source_digests(PROJECT_ROOT)
    assert set(digests) == {
        "03-flight-dynamics-and-aerodynamics",
        "04-environment-and-sensors",
        "05-estimation-and-sensor-fusion",
        "06-guidance-navigation-control",
        "07-mission-autonomy-and-failsafe",
        "08-embedded-software",
        "09-verification-and-validation",
        "10-safety-and-security",
    }
    assert all(len(value) == 64 for value in digests.values())
    assert len(set(digests.values())) == len(digests)
    digest = p10_analysis_source_digest(PROJECT_ROOT)
    assert re.fullmatch(r"[0-9a-f]{64}", digest)
    assert p10_analysis_source_digest(PROJECT_ROOT) == digest


def test_phase_source_digest_ignores_build_only_below_root(tmp_path: Path) -> None:
    def populate(root: Path) -> Path:
        source = root / "10-safety-and-security" / "src"
        source.mkdir(parents=True)
        (source / "module.py").write_text("VALUE = 1\n", encoding="utf-8")
        return root

    plain = populate(tmp_path / "plain")
    under_build = populate(tmp_path / "build" / "project")
    phase_dirs = ("10-safety-and-security",)
    assert phase_source_digests(under_build, phase_dirs) == phase_source_digests(plain, phase_dirs)
    assert (
        phase_source_digests(plain, phase_dirs)["10-safety-and-security"]
        != hashlib.sha256(b"").hexdigest()
    )


def test_evidence_package_is_complete_and_consistent() -> None:
    summary = _load_json(EVIDENCE_DIR / "p10_summary.json")
    manifest = _load_json(EVIDENCE_DIR / "p10_release_manifest.json")
    provenance = _load_json(EVIDENCE_DIR / "p10_provenance.json")
    boundary = _load_json(EVIDENCE_DIR / "p10_boundary_audit.json")
    checks = cast(dict[str, bool], summary["checks"])
    assert checks["all_passed"] is True
    assert all(checks.values())
    assert summary["release_status"] == "REFERENCE_BASELINE_COMPLETE_WITH_EXTERNAL_GAPS"
    assert summary["operational_release_authorized"] is False
    assert summary["certification_claimed"] is False
    assert summary["airworthiness_claimed"] is False
    assert manifest["release_id"] == "P10-REF-0.1.0"
    assert manifest["release_status"] == summary["release_status"]
    assert manifest["operational_release_authorized"] is False
    assert manifest["certification_claimed"] is False
    assert manifest["airworthiness_claimed"] is False
    assert boundary["passed"] is True
    assert boundary["second_release_path_added"] is False
    assert boundary["weapon_effector_targeting_interface_added"] is False
    assert manifest["source_digest_sha256"] == provenance["source_digest_sha256"]
    assert manifest["source_digest_sha256"] == p10_analysis_source_digest(PROJECT_ROOT)
    assert provenance["source_digest_sha256"] == p10_analysis_source_digest(PROJECT_ROOT)
    assert len(provenance["baseline_inputs"]) >= 14
    for item in provenance["baseline_inputs"]:
        path = PROJECT_ROOT / str(item["path"])
        assert path.is_file()
        assert item["sha256"] == file_sha256(path)

    artifact_index = _load_json(EVIDENCE_DIR / "p10_release_manifest.json")["artifact_index"]
    assert artifact_index["entry_count"] == manifest["artifact_index"]["entry_count"]
    assert artifact_index["entry_count"] >= 100
    artifact_path = EVIDENCE_DIR / "p10_artifact_index.csv"
    assert artifact_index["sha256"] == file_sha256(artifact_path)
    with artifact_path.open(encoding="utf-8", newline="") as handle:
        artifacts = list(csv.DictReader(handle))
    assert len(artifacts) == artifact_index["entry_count"]
    assert list(artifacts[0]) == ["artifact_id", "category", "path", "bytes", "sha256"]

    for name in EVIDENCE_FILES:
        path = EVIDENCE_DIR / name
        assert path.is_file(), f"missing P10 evidence file {name}"
        assert path.stat().st_size > 0
        if name.endswith(".png"):
            assert path.stat().st_size > 10_000
    results_text = (EVIDENCE_DIR / "p10_results.md").read_text(encoding="utf-8")
    for needle in (
        "not certification",
        "SAF-022",
        "TOP-UNINTENDED-RELEASE",
        "6.800420e-11",
        "REFERENCE_BASELINE_COMPLETE_WITH_EXTERNAL_GAPS",
        "no second cargo-release path",
        "p10_fmea_rpn.png",
        "p10_fta_cut_sets.png",
        "p10_security_risk_heatmap.png",
        "p10_readiness_summary.png",
    ):
        assert needle in results_text
    assert "Electricity/EMC" not in results_text
    case_text = (EVIDENCE_DIR / "p10_safety_case.md").read_text(encoding="utf-8")
    for goal in SAFETY_GOALS:
        assert f"### {goal.id} - {goal.title}" in case_text
    release_text = (EVIDENCE_DIR / "p10_release_checklist.md").read_text(encoding="utf-8")
    assert "EXTERNAL_ACTION_REQUIRED" in release_text
    assert "Operational release authorized:** `false`" in release_text
    notes_text = (EVIDENCE_DIR / "p10_release_notes.md").read_text(encoding="utf-8")
    assert "Not claimed" in notes_text or "not claimed" in notes_text.lower()
    assert "13 HIL, Iron Bird, and flight-test procedures" in notes_text
