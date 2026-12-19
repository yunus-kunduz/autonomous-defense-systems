"""P10 regulatory-readiness notes and release-checklist dispositions."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from .models import RELEASE_CHECK_STATUSES, RegulatoryItem, ReleaseCheckItem
from .requirements import (
    P7_RESULTS,
    P8_RESULTS,
    P9_PROCEDURES,
    P9_RESULTS,
)

REGULATORY_ITEMS: tuple[RegulatoryItem, ...] = (
    RegulatoryItem(
        id="REG-01",
        area="Operational scope",
        item="CONOPS, civil-only mission scope, and excluded-interface boundary documented.",
        status="PROJECT_READY",
        owner="Program / Systems",
        evidence_or_action=(
            "01-requirements/conops/conops.md; "
            "00-program-management/decisions/ADR-0001-product-scope-and-safety-boundary.md"
        ),
        limitation="Engineering scope only; operator/authority acceptance is external.",
    ),
    RegulatoryItem(
        id="REG-02",
        area="Requirements/architecture",
        item="Requirements, traceability, architecture, ICD, and safety boundary baselined.",
        status="PROJECT_READY",
        owner="Systems / Safety",
        evidence_or_action=(
            "00-program-management/traceability/traceability_matrix.csv; "
            "02-architecture/interfaces/ICD.md"
        ),
        limitation="Traceability baseline is not certification or authority approval.",
    ),
    RegulatoryItem(
        id="REG-03",
        area="Operations/authority",
        item="HITL/HOTL authority, approval countdown, takeover, and operator roles defined.",
        status="PROJECT_READY",
        owner="Operations / Autonomy",
        evidence_or_action=P7_RESULTS,
        limitation="Scripted HMI/authority benchmark only; operator training/qualification external.",
    ),
    RegulatoryItem(
        id="REG-04",
        area="Configuration/maintenance",
        item="Versioned configuration, calibration, mass/CG and evidence provenance baseline exists.",
        status="PROJECT_READY",
        owner="Configuration / Embedded",
        evidence_or_action=f"{P8_RESULTS}; 08-embedded-software/config/fcc_config.ini",
        limitation="Host reference configuration baseline; continuing airworthiness external.",
    ),
    RegulatoryItem(
        id="REG-05",
        area="Safety/security case",
        item="P10 reference safety/security case, FMEA/FTA, threat model, and release checklist exist.",
        status="PROJECT_READY",
        owner="Safety / Security",
        evidence_or_action="12-results-and-evidence/p10/p10_results.md",
        limitation=(
            "Reference engineering assessment only; independent safety review, DAL/IDAL assignment, "
            "certification liaison, and authority acceptance are external."
        ),
    ),
    RegulatoryItem(
        id="REG-06",
        area="Airspace/SORA",
        item="SORA/airspace risk assessment and BVLOS operating approval for target site/route.",
        status="EXTERNAL_ACTION_REQUIRED",
        owner="Program / Regulatory Affairs",
        evidence_or_action=(
            "Prepare SORA/airspace case with authorised operator/authority using P10 hazard and "
            "containment evidence; obtain BVLOS/altitude-corridor approval before flight."
        ),
        limitation="No SORA submission, airspace authorisation, or operating approval exists.",
    ),
    RegulatoryItem(
        id="REG-07",
        area="Spectrum/EMC",
        item="Datalink/command spectrum authorisation and environmental/EMC compliance.",
        status="EXTERNAL_ACTION_REQUIRED",
        owner="Hardware / Regulatory Affairs",
        evidence_or_action=(
            f"Run Iron Bird power/EMC programme ({P9_PROCEDURES}) and obtain spectrum/EMC "
            "approvals for the selected datalink and site."
        ),
        limitation="No spectrum licence, EMC test report, or Iron Bird execution exists.",
    ),
    RegulatoryItem(
        id="REG-08",
        area="Registration/airworthiness",
        item="Civil registration, Remote ID/equipage, and permit-to-fly or airworthiness route.",
        status="EXTERNAL_ACTION_REQUIRED",
        owner="Program / Regulatory Affairs",
        evidence_or_action=(
            "Define jurisdiction and obtain registration, Remote ID/ADS-B equipage, and "
            "permit-to-fly/airworthiness approval for the intended operation."
        ),
        limitation="No registration, permit, or airworthiness approval is claimed.",
    ),
    RegulatoryItem(
        id="REG-09",
        area="Drop-zone operations",
        item="Drop-zone site permission, ground-crew safety, NOTAM/overflight, and public notice.",
        status="EXTERNAL_ACTION_REQUIRED",
        owner="Operations / Site Lead",
        evidence_or_action=(
            f"Use P3/P4 release-inhibit evidence and planned IB-04/FT-03 cards ({P9_PROCEDURES}) "
            "to establish site permission, ground-crew exclusion zone, notices, and emergency plan."
        ),
        limitation="No site permission, NOTAM, or field drop-zone trial exists.",
    ),
    RegulatoryItem(
        id="REG-10",
        area="Insurance/liability",
        item="Third-party liability insurance and authorised flight-test approval.",
        status="EXTERNAL_ACTION_REQUIRED",
        owner="Program / Legal",
        evidence_or_action=(
            "Obtain insurance, test-range/site approval, and accountable test-conductor "
            "authorisation before any HIL/Iron Bird/field campaign."
        ),
        limitation="No insurance cover, flight approval, or test authorisation exists.",
    ),
    RegulatoryItem(
        id="REG-11",
        area="Privacy/data",
        item="Camera/LiDAR privacy, data-retention, and civil mission data-governance rules.",
        status="EXTERNAL_ACTION_REQUIRED",
        owner="Operations / Legal",
        evidence_or_action=(
            "Define mission data classification, retention/deletion, privacy-impact review, and "
            "site-specific consent/notice requirements for the target jurisdiction."
        ),
        limitation="Jurisdiction-specific privacy assessment and operator procedures not yet run.",
    ),
    RegulatoryItem(
        id="REG-12",
        area="Cargo operations",
        item="Civil relief cargo carriage/drop rules and environmental/noise constraints.",
        status="EXTERNAL_ACTION_REQUIRED",
        owner="Operations / Regulatory Affairs",
        evidence_or_action=(
            "Confirm cargo/drop permissions, payload restraint rules, ground handling, and "
            "noise/environmental limits for the target site and relief operation."
        ),
        limitation="No cargo-drop permit, ground-handling procedure, or field operation exists.",
    ),
    RegulatoryItem(
        id="REG-13",
        area="Operator competence",
        item="Operator/maintainer training, competence, and emergency-response qualification.",
        status="EXTERNAL_ACTION_REQUIRED",
        owner="Operations / Training",
        evidence_or_action=(
            "Establish training syllabus, simulator/bench rehearsal, competence records, and "
            "emergency-response drills before field operations."
        ),
        limitation="No qualified operator, training record, or emergency drill exists.",
    ),
)


def validate_regulatory_items(
    project_root: Path, items: tuple[RegulatoryItem, ...] = REGULATORY_ITEMS
) -> list[str]:
    """Validate unique ids and evidence-file paths for PROJECT_READY items."""

    errors: list[str] = []
    ids = [item.id for item in items]
    if len(set(ids)) != len(ids):
        errors.append("Regulatory item ids must be unique")
    for item in items:
        if item.status != "PROJECT_READY":
            continue
        for token in item.evidence_or_action.split(";"):
            token = token.strip()
            if not token or "/" not in token:
                continue
            # P10 outputs are written by the same generator run after validation.
            if token.startswith("12-results-and-evidence/p10/"):
                continue
            if not (project_root / token).exists():
                errors.append(f"{item.id}: missing project-ready evidence path {token}")
    return errors


def regulatory_summary(
    items: tuple[RegulatoryItem, ...] = REGULATORY_ITEMS,
) -> dict[str, object]:
    """Compute project-ready versus external-action counts; never an approval claim."""

    counts: Counter[str] = Counter(
        {status: 0 for status in ("PROJECT_READY", "EXTERNAL_ACTION_REQUIRED")}
    )
    for item in items:
        counts[item.status] += 1
    ready = counts["PROJECT_READY"]
    return {
        "item_count": len(items),
        "project_ready_count": ready,
        "external_action_required_count": counts["EXTERNAL_ACTION_REQUIRED"],
        "project_ready_rate": ready / len(items),
        "project_ready_pct": round(100.0 * ready / len(items), 2),
        "regulatory_approval_claimed": False,
    }


def build_release_checklist(
    *,
    p8_all_passed: bool,
    p9_all_passed: bool,
    safety_reference_pct: float,
    safety_procedure_only_count: int,
    fmea_mode_count: int,
    fmea_residual_high_count: int,
    fta_tree_count: int,
    security_threat_count: int,
    security_high_critical_residual_count: int,
    boundary_passed: bool,
    icd_interface_group_count: int,
    test_card_count: int,
    test_cards_executed: int,
    test_cards_not_executed: int,
    p9_requirement_coverage_pct: float,
    p9_card_safety_gap_count: int,
    artifact_index_count: int,
    risk_count: int,
    regulatory_ready_count: int,
    regulatory_total_count: int,
    manifest_complete: bool,
) -> tuple[ReleaseCheckItem, ...]:
    """Build the release checklist from verified P10/P8/P9 summary facts."""

    if not p8_all_passed:
        raise ValueError("Cannot build release checklist with failing P8 checks")
    if not p9_all_passed:
        raise ValueError("Cannot build release checklist with failing P9 checks")
    if not boundary_passed:
        raise ValueError("Cannot build release checklist with failing boundary audit")
    if not manifest_complete:
        raise ValueError("Cannot build release checklist with incomplete manifest")

    regulatory_external = regulatory_total_count - regulatory_ready_count
    items = (
        ReleaseCheckItem(
            id="REL-01",
            area="Requirements",
            check="P1 requirement/traceability baseline validated and unchanged.",
            status="PASS",
            evidence=(
                "00-program-management/traceability/traceability_matrix.csv; "
                "11-configuration-and-toolchain/scripts/validate_traceability.py"
            ),
            limitation="Traceability completeness is engineering evidence, not certification.",
        ),
        ReleaseCheckItem(
            id="REL-02",
            area="Reference evidence",
            check="P3-P8 reference evidence and provenance manifests present.",
            status="PASS_WITH_LIMITATION",
            evidence=f"12-results-and-evidence/p3..p8; {P9_RESULTS}",
            limitation="Python/Octave/host C11 reference evidence only; no hardware/HIL/flight.",
        ),
        ReleaseCheckItem(
            id="REL-03",
            area="Embedded software",
            check="P8 strict C11 build, static scan, 909 C checks, 12 scenarios, host gcov.",
            status="PASS_WITH_LIMITATION",
            evidence=(
                "12-results-and-evidence/p8/p8_results.md; "
                "12-results-and-evidence/p8/p8_coverage.md"
            ),
            limitation=(
                "Host GCC 13.3.0/gcov reference only; target compiler/RTOS/timing/hardware "
                "watchdog, MC/DC/qualified coverage, and HIL absent."
            ),
        ),
        ReleaseCheckItem(
            id="REL-04",
            area="Verification",
            check=(
                "P9 MIL 27/27, host SIL component pass (909 C checks), reduced-order Monte Carlo "
                "2000/2000, 50/50 P9 requirement coverage."
            ),
            status="PASS_WITH_LIMITATION",
            evidence=f"{P9_RESULTS}; 12-results-and-evidence/p9/p9_summary.json",
            limitation=(
                "Host/reference only; 13 HIL/Iron Bird/flight cards NOT_EXECUTED; Monte Carlo "
                "is reduced-order kinematic screening, not 6-DOF reliability demonstration."
            ),
        ),
        ReleaseCheckItem(
            id="REL-05",
            area="Safety requirements",
            check=(
                f"22/22 SAF requirements traced to SYS/SWR/evidence; reference evidence "
                f"coverage {safety_reference_pct:.2f}%; procedure-only count {safety_procedure_only_count}."
            ),
            status="PASS_WITH_LIMITATION",
            evidence="12-results-and-evidence/p10/p10_results.md; p10_safety_case.md",
            limitation=(
                "SAF-015 is procedure-only (Iron Bird NOT_EXECUTED); all 22 require external "
                "bench/field/target validation notes."
            ),
        ),
        ReleaseCheckItem(
            id="REL-06",
            area="FMEA/FTA",
            check=(
                f"{fmea_mode_count} FMEA failure modes and {fta_tree_count} fault trees analysed; "
                f"{fmea_residual_high_count} high residual RPN items escalated."
            ),
            status="PASS_WITH_LIMITATION",
            evidence="12-results-and-evidence/p10/p10_fmea.csv; p10_fta_cut_sets.csv",
            limitation=(
                "Illustrative probabilities/RPNs are engineering allocations, not field "
                "reliability data; FTA independence and hardware failure rates need partner data."
            ),
        ),
        ReleaseCheckItem(
            id="REL-07",
            area="Security",
            check=(
                f"{security_threat_count} STRIDE threats assessed; "
                f"{security_high_critical_residual_count} high/critical residual threats escalated."
            ),
            status="PASS_WITH_LIMITATION",
            evidence="12-results-and-evidence/p10/p10_threat_model.csv",
            limitation=(
                "Host/reference controls only; target crypto/TEE, secure boot/update, key "
                "management, signed supply chain, and penetration test remain open."
            ),
        ),
        ReleaseCheckItem(
            id="REL-08",
            area="Product boundary",
            check=(
                "P2 architecture/ICD, P8 static scan, P9 AST audit, and P10 product-wide AST "
                "scan find zero excluded interfaces and no second cargo-release path."
            ),
            status="PASS",
            evidence="12-results-and-evidence/p10/p10_boundary_audit.json",
            limitation=(
                "Repository/doc/code audit only; runtime binary/supplier audit remains future."
            ),
        ),
        ReleaseCheckItem(
            id="REL-09",
            area="ICD/test-card baseline",
            check=(
                f"ICD {icd_interface_group_count} interface groups frozen; P9 {test_card_count} test "
                f"cards baselined ({test_cards_executed} executed, {test_cards_not_executed} "
                f"NOT_EXECUTED); requirement coverage {p9_requirement_coverage_pct:.2f}%; "
                f"SAF card gaps {p9_card_safety_gap_count}."
            ),
            status="PASS_WITH_LIMITATION",
            evidence=(
                "02-architecture/interfaces/ICD.md; 12-results-and-evidence/p9/p9_test_cards.csv; "
                "12-results-and-evidence/p10/p10_artifact_index.csv"
            ),
            limitation=(
                "P9 card revision tags SAF-022 via IB-04/FT-03 (both NOT_EXECUTED; P3 "
                "reference evidence; hardware release/latch/logging test remains open); 13 "
                "planned cards are NOT_EXECUTED."
            ),
        ),
        ReleaseCheckItem(
            id="REL-10",
            area="Risk management",
            check=(
                f"Risk register reviewed ({risk_count} risks); residual safety/security/verification "
                "limitations assigned owners and escalated."
            ),
            status="PASS_WITH_LIMITATION",
            evidence="00-program-management/risk-register/risk_register.md",
            limitation=(
                "Risks remain open/controlled pending partner bench, HIL, Iron Bird, flight, "
                "target tooling, secure update/crypto, and regulatory approvals."
            ),
        ),
        ReleaseCheckItem(
            id="REL-11",
            area="Regulatory readiness",
            check=(
                f"{regulatory_ready_count}/{regulatory_total_count} regulatory-readiness items "
                f"project-ready; {regulatory_external} external actions identified."
            ),
            status="EXTERNAL_ACTION_REQUIRED",
            evidence="12-results-and-evidence/p10/p10_regulatory_readiness.csv",
            limitation=(
                "No SORA/airspace/BVLOS, spectrum/EMC, registration/permit, insurance, drop-zone, "
                "privacy, cargo-drop, or operator-qualification approval is claimed."
            ),
        ),
        ReleaseCheckItem(
            id="REL-12",
            area="Target/qualified tools",
            check="Target compiler/RTOS/IMA and DO-178C qualified coverage/tooling gap closure plan.",
            status="EXTERNAL_ACTION_REQUIRED",
            evidence="02-architecture/standards/do178c/verification_evidence_matrix.csv",
            limitation=(
                "DO178C-COV-02 remains not executed; requires target embedded compiler/hardware, "
                "qualified coverage tooling, target timing/memory/ABI and HIL evidence."
            ),
        ),
        ReleaseCheckItem(
            id="REL-13",
            area="HIL/Iron Bird/flight",
            check=(
                f"Execute {test_cards_not_executed} planned HIL/Iron Bird/flight cards after "
                "hardware/bench/approval availability."
            ),
            status="EXTERNAL_ACTION_REQUIRED",
            evidence=P9_PROCEDURES,
            limitation="All HIL, Iron Bird, and flight cards are NOT_EXECUTED.",
        ),
        ReleaseCheckItem(
            id="REL-14",
            area="Security validation",
            check="Implement target crypto/TEE, key management, secure boot/update, SBOM signing, and independent penetration test.",
            status="EXTERNAL_ACTION_REQUIRED",
            evidence=(
                "12-results-and-evidence/p10/p10_threat_model.csv; "
                "00-program-management/risk-register/risk_register.md"
            ),
            limitation=(
                "TH-08/TH-09 residual CRITICAL and TH-13 HIGH require external design, "
                "implementation, and independent assessment before field use."
            ),
        ),
        ReleaseCheckItem(
            id="REL-15",
            area="Release package",
            check=(
                f"Baseline artifact index ({artifact_index_count} entries) with SHA-256 hashes, "
                "provenance, source digests, and machine-readable manifest complete."
            ),
            status="PASS",
            evidence=(
                "12-results-and-evidence/p10/p10_release_manifest.json; "
                "12-results-and-evidence/p10/p10_artifact_index.csv; "
                "12-results-and-evidence/p10/p10_provenance.json"
            ),
            limitation="Hashes bind the committed reference baseline; they do not assert certification.",
        ),
        ReleaseCheckItem(
            id="REL-16",
            area="Release claim boundary",
            check="Release is marked reference-engineering baseline; no certification or operational release is claimed.",
            status="PASS",
            evidence="12-results-and-evidence/p10/p10_release_manifest.json; p10_release_notes.md",
            limitation=(
                "Operational flight requires authorised operator, approvals, hardware, safety "
                "case acceptance, insurance, and industry partner."
            ),
        ),
    )
    return items


def release_checklist_summary(
    items: tuple[ReleaseCheckItem, ...],
    *,
    p8_all_passed: bool,
    p9_all_passed: bool,
    boundary_passed: bool,
    manifest_complete: bool,
    safety_reference_pct: float,
    security_high_critical_residual_count: int,
) -> dict[str, object]:
    """Summarise checklist dispositions and overall reference release status."""

    counts = {status: 0 for status in RELEASE_CHECK_STATUSES}
    for item in items:
        counts[item.status] += 1
    gates_passed = p8_all_passed and p9_all_passed and boundary_passed and manifest_complete
    external_gaps = counts.get("EXTERNAL_ACTION_REQUIRED", 0) > 0
    if not gates_passed:
        overall_status = "REFERENCE_BASELINE_INCOMPLETE"
    elif external_gaps:
        overall_status = "REFERENCE_BASELINE_COMPLETE_WITH_EXTERNAL_GAPS"
    else:
        overall_status = "REFERENCE_BASELINE_COMPLETE"
    return {
        "item_count": len(items),
        "status_counts": counts,
        "p8_all_passed": p8_all_passed,
        "p9_all_passed": p9_all_passed,
        "boundary_passed": boundary_passed,
        "manifest_complete": manifest_complete,
        "safety_reference_coverage_pct": safety_reference_pct,
        "security_high_critical_residual_count": security_high_critical_residual_count,
        "overall_release_status": overall_status,
        "operational_release_authorized": False,
        "certification_claimed": False,
        "airworthiness_claimed": False,
    }
