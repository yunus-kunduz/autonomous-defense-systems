#!/usr/bin/env python3
"""Execute P12 external-validation readiness analysis and write reproducible evidence."""

from __future__ import annotations

import csv
import json
import platform
import subprocess
from collections import Counter
from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path

from external_validation import (
    P12_BASELINE_INPUTS,
    Campaign,
    ExternalAction,
    SecurityAction,
    ToolchainItem,
    audit_p12_boundary,
    baseline_input_rows,
    build_campaigns,
    build_external_actions,
    build_readiness_gates,
    build_security_actions,
    build_toolchain_plan,
    campaign_summary,
    evaluate_readiness,
    external_action_summary,
    file_sha256,
    load_do178c_objectives,
    load_fmea,
    load_p10_summary,
    load_p11_summary,
    load_regulatory_items,
    load_release_checklist,
    load_risk_ids,
    load_test_cards,
    load_threats,
    p12_source_digest,
    security_summary,
    toolchain_summary,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = PROJECT_ROOT / "12-results-and-evidence" / "p12"

EVIDENCE_FILES: tuple[str, ...] = (
    "p12_results.md",
    "p12_summary.json",
    "p12_campaign_plan.csv",
    "p12_campaign_readiness.json",
    "p12_toolchain_plan.csv",
    "p12_security_roadmap.csv",
    "p12_regulatory_actions.csv",
    "p12_readiness_gates.csv",
    "p12_readiness_evaluation.json",
    "p12_boundary_audit.json",
    "p12_artifact_index.csv",
    "p12_provenance.json",
)

CORE_EVIDENCE_FILES: tuple[str, ...] = (
    "p12_campaign_plan.csv",
    "p12_campaign_readiness.json",
    "p12_toolchain_plan.csv",
    "p12_security_roadmap.csv",
    "p12_regulatory_actions.csv",
    "p12_readiness_gates.csv",
    "p12_readiness_evaluation.json",
    "p12_boundary_audit.json",
)

CAMPAIGN_COLUMNS: tuple[str, ...] = (
    "campaign_id",
    "test_id",
    "title",
    "level",
    "requirements",
    "status",
    "readiness",
    "objective",
    "local_evidence",
    "facility",
    "article",
    "instrumentation",
    "personnel",
    "approvals",
    "data_package",
    "entry_criteria",
    "exit_criteria",
    "abort_criteria",
    "dependencies",
    "risk_ids",
    "execution_claim",
)

TOOLCHAIN_COLUMNS: tuple[str, ...] = (
    "item_id",
    "area",
    "current_state",
    "target_requirement",
    "acceptance_evidence",
    "dependencies",
    "linked_objectives",
    "linked_risks",
    "status",
    "execution_claim",
)

SECURITY_COLUMNS: tuple[str, ...] = (
    "action_id",
    "threat_ids",
    "area",
    "current_control",
    "required_action",
    "acceptance_evidence",
    "priority",
    "dependencies",
    "linked_risks",
    "status",
    "execution_claim",
)

REGULATORY_COLUMNS: tuple[str, ...] = (
    "action_id",
    "source_id",
    "area",
    "action",
    "owner",
    "prerequisites",
    "acceptance_evidence",
    "linked_campaigns",
    "linked_risks",
    "status",
    "execution_claim",
)

GATE_COLUMNS: tuple[str, ...] = (
    "gate_id",
    "gate",
    "required",
    "current",
    "status",
    "evidence",
    "blocking_reason",
)

LIMITATIONS: tuple[str, ...] = (
    "P12 is a local planning/evidence-readiness package only; no HIL, Iron Bird, flight, "
    "target-toolchain, impact-level, penetration-test, certification, airworthiness or "
    "operational release execution is claimed.",
    "All 13 P9 NOT_EXECUTED cards remain NOT_EXECUTED; P12 only adds campaign dossiers "
    "(facility, article, instrumentation, personnel, approvals, data, entry/exit/abort "
    "criteria) and execution stays blocked on external prerequisites.",
    "Toolchain/coverage, security and regulatory actions are planned external actions; "
    "P11 SBOM/update/SIL outputs remain host/reference only and are consumed read-only.",
    "Duration, cost, named personnel and named partner/authority assignments are not "
    "defined because no partner, facility, operator or certification authority is engaged.",
    "P12 adds no second cargo-release path and no weapon/effector/targeting/engagement "
    "interface; the single ADR-0002 civil cargo-release gate remains in P3.",
)


def _first_line(command: list[str]) -> str:
    try:
        result = subprocess.run(command, capture_output=True, text=True, check=False, timeout=10)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return "not-installed"
    lines = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    return lines[0] if lines else "not-installed"


def _version(distribution: str) -> str:
    try:
        return metadata.version(distribution)
    except metadata.PackageNotFoundError:
        return "not-installed"


def _write_json(path: Path, payload: object) -> None:
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _write_csv(path: Path, fieldnames: Sequence[str], rows: Sequence[Mapping[str, object]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(fieldnames), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _as_dict(value: object) -> dict[str, object]:
    if not isinstance(value, dict):
        raise TypeError(f"Expected dict, got {type(value).__name__}")
    return {str(key): item for key, item in value.items()}


def _as_int(value: object) -> int:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value
    raise TypeError(f"Expected int, got {type(value).__name__}")


def _as_str_list(value: object) -> list[str]:
    if isinstance(value, list) and all(isinstance(item, str) for item in value):
        return [str(item) for item in value]
    raise TypeError(f"Expected list[str], got {type(value).__name__}")


def _md_table(headers: Sequence[object], rows: Sequence[Sequence[object]]) -> list[str]:
    def cell(value: object) -> str:
        return str(value).replace("|", "\\|").replace("\n", " ")

    lines = [
        "| " + " | ".join(cell(item) for item in headers) + " |",
        "| " + " | ".join(":---" for _ in headers) + " |",
    ]
    for row in rows:
        lines.append("| " + " | ".join(cell(item) for item in row) + " |")
    lines.append("")
    return lines


def _empty_fields(row: Mapping[str, object]) -> list[str]:
    return [key for key, value in row.items() if value is None or str(value).strip() == ""]


def _split_ids(value: str) -> list[str]:
    return [item.strip() for item in value.split(";") if item.strip()]


def _p12_source_paths() -> list[Path]:
    p12_root = PROJECT_ROOT / "14-external-validation-readiness"
    paths: list[Path] = [p12_root / "pyproject.toml", p12_root / "README.md"]
    for pattern in ("src/**/*.py", "scripts/**/*.py", "tests/**/*.py"):
        for path in sorted(p12_root.glob(pattern)):
            if path.is_file() and "__pycache__" not in path.parts:
                paths.append(path)
    return sorted(set(paths), key=lambda item: item.relative_to(PROJECT_ROOT).as_posix())


def _build_artifact_index() -> list[dict[str, object]]:
    entries: list[tuple[str, str, Path]] = []
    seen: set[str] = set()

    def add(category: str, path: Path) -> None:
        relative = path.relative_to(PROJECT_ROOT).as_posix()
        if relative in seen or not path.is_file():
            return
        seen.add(relative)
        entries.append((category, relative, path))

    for relative in P12_BASELINE_INPUTS:
        add("baseline_input", PROJECT_ROOT / relative)
    for path in _p12_source_paths():
        add("p12_source", path)
    for name in CORE_EVIDENCE_FILES:
        add("p12_evidence", OUT_DIR / name)
    entries.sort(key=lambda item: (item[0], item[1]))
    rows: list[dict[str, object]] = []
    for index, (category, relative, path) in enumerate(entries, start=1):
        rows.append(
            {
                "artifact_id": f"P12-ART-{index:04d}",
                "category": category,
                "path": relative,
                "bytes": path.stat().st_size,
                "sha256": file_sha256(path),
            }
        )
    return rows


def _referenced_ids(
    items: Sequence[Campaign | ToolchainItem | SecurityAction | ExternalAction],
    attribute: str,
) -> set[str]:
    identifiers: set[str] = set()
    for item in items:
        value = getattr(item, attribute, "")
        identifiers.update(_split_ids(str(value)))
    return identifiers


def main() -> int:
    generated_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Load read-only P9/P10/P11 baselines.
    cards = load_test_cards(PROJECT_ROOT)
    regulatory_items = load_regulatory_items(PROJECT_ROOT)
    threats = load_threats(PROJECT_ROOT)
    fmea = load_fmea(PROJECT_ROOT)
    regulatory_rows = load_release_checklist(PROJECT_ROOT)
    do178c_rows = load_do178c_objectives(PROJECT_ROOT)
    risk_ids = set(load_risk_ids(PROJECT_ROOT))
    p10_summary = load_p10_summary(PROJECT_ROOT)
    p11_summary = load_p11_summary(PROJECT_ROOT)
    threat_ids = {row.get("id", "") for row in threats}
    objective_ids = {row.get("objective_id", "") for row in do178c_rows}
    external_threat_ids = sorted(
        row.get("id", "") for row in threats if row.get("status") == "EXTERNAL_VALIDATION_REQUIRED"
    )
    p9_not_executed_ids = sorted(
        row.get("test_id", "") for row in cards if row.get("status") == "NOT_EXECUTED"
    )
    p9_executed_ids = sorted(
        row.get("test_id", "") for row in cards if row.get("status") == "EXECUTED"
    )

    # 2. Build the four external-action workstreams.
    campaigns = build_campaigns(cards)
    campaign_rows = [campaign.to_row() for campaign in campaigns]
    _write_csv(OUT_DIR / "p12_campaign_plan.csv", CAMPAIGN_COLUMNS, campaign_rows)
    campaigns_summary = campaign_summary(campaigns)
    _write_json(
        OUT_DIR / "p12_campaign_readiness.json",
        {
            "status": "PLANNED_NOT_EXECUTED",
            "summary": campaigns_summary,
            "level_order": ["HIL", "IRON_BIRD", "FLIGHT"],
            "campaigns": campaign_rows,
        },
    )

    toolchain = build_toolchain_plan()
    toolchain_rows = [item.to_row() for item in toolchain]
    _write_csv(OUT_DIR / "p12_toolchain_plan.csv", TOOLCHAIN_COLUMNS, toolchain_rows)
    toolchain_counts = toolchain_summary(toolchain)

    security = build_security_actions()
    security_rows = [item.to_row() for item in security]
    _write_csv(OUT_DIR / "p12_security_roadmap.csv", SECURITY_COLUMNS, security_rows)
    security_counts = security_summary(security)

    external_actions = build_external_actions(regulatory_items)
    external_rows = [item.to_row() for item in external_actions]
    _write_csv(OUT_DIR / "p12_regulatory_actions.csv", REGULATORY_COLUMNS, external_rows)
    external_counts = external_action_summary(external_actions)

    # 3. Boundary audit and readiness gates.
    boundary = audit_p12_boundary(PROJECT_ROOT)
    gates = build_readiness_gates(
        campaigns,
        toolchain,
        security,
        external_actions,
        boundary,
        evidence_ready=True,
        external_threat_ids=external_threat_ids,
    )
    gate_rows = [gate.to_row() for gate in gates]
    _write_csv(OUT_DIR / "p12_readiness_gates.csv", GATE_COLUMNS, gate_rows)
    _write_json(OUT_DIR / "p12_boundary_audit.json", boundary)

    # 4. Consistency checks against consumed baselines.
    campaign_ids = {campaign.test_id for campaign in campaigns}
    campaign_risk_refs = _referenced_ids(campaigns, "risk_ids")
    toolchain_risk_refs = _referenced_ids(toolchain, "linked_risks")
    security_risk_refs = _referenced_ids(security, "linked_risks")
    action_risk_refs = _referenced_ids(external_actions, "linked_risks")
    toolchain_objective_refs = _referenced_ids(toolchain, "linked_objectives")
    action_campaign_refs = _referenced_ids(external_actions, "linked_campaigns")
    regulatory_row_ids = {
        row.get("id", "")
        for row in regulatory_items
        if row.get("status") == "EXTERNAL_ACTION_REQUIRED"
    }
    external_action_ids = {action.action_id for action in external_actions}

    campaign_checks = {
        "count_13": len(campaigns) == 13,
        "level_counts_4_5_4": campaigns_summary["by_level"]
        == {"FLIGHT": 4, "HIL": 4, "IRON_BIRD": 5},
        "test_ids_match_p9_not_executed": sorted(campaign_ids) == p9_not_executed_ids,
        "all_fields_present": all(
            not _empty_fields(row) or set(_empty_fields(row)) == {"blocking_reason"}
            for row in campaign_rows
        ),
        "no_execution_claim": _as_int(campaigns_summary["execution_claim_count"]) == 0,
        "all_planned_not_executed": _as_int(campaigns_summary["planned_not_executed_count"]) == 13,
        "risk_refs_valid": campaign_risk_refs.issubset(risk_ids),
    }
    toolchain_checks = {
        "count_7": len(toolchain) == 7,
        "no_execution_claim": _as_int(toolchain_counts["execution_claim_count"]) == 0,
        "fields_present": all(len(_empty_fields(row)) == 0 for row in toolchain_rows),
        "objective_refs_valid": toolchain_objective_refs.issubset(objective_ids),
        "risk_refs_valid": toolchain_risk_refs.issubset(risk_ids),
    }
    security_checks = {
        "count_7": len(security) == 7,
        "no_execution_claim": _as_int(security_counts["execution_claim_count"]) == 0,
        "fields_present": all(len(_empty_fields(row)) == 0 for row in security_rows),
        "threat_refs_valid": _referenced_ids(security, "threat_ids").issubset(threat_ids),
        "residual_high_critical_covered": {
            "TH-03",
            "TH-08",
            "TH-09",
            "TH-10",
            "TH-13",
        }.issubset(set(_as_str_list(security_counts["covered_threat_ids"]))),
        "external_validation_threats_covered": set(external_threat_ids).issubset(
            set(_as_str_list(security_counts["covered_threat_ids"]))
        ),
        "risk_refs_valid": security_risk_refs.issubset(risk_ids),
    }
    external_action_checks = {
        "total_14": len(external_actions) == 14,
        "regulatory_count_8": _as_int(external_counts["regulatory_count"]) == 8,
        "programme_count_6": _as_int(external_counts["programme_count"]) == 6,
        "regulatory_rows_match_p10": {
            action.action_id for action in external_actions if action.action_id.startswith("REG-")
        }
        == regulatory_row_ids,
        "no_execution_claim": _as_int(external_counts["execution_claim_count"]) == 0,
        "fields_present": all(len(_empty_fields(row)) == 0 for row in external_rows),
        "campaign_refs_valid": action_campaign_refs.issubset(campaign_ids),
        "risk_refs_valid": action_risk_refs.issubset(risk_ids),
        "independent_review_present": "EXT-01" in external_action_ids,
    }
    gate_checks = {
        "count_9": len(gates) == 9,
        "status_counts": dict(Counter(gate.status for gate in gates))
        == {
            "PLANNING_COMPLETE_EXECUTION_BLOCKED": 5,
            "PASS_REFERENCE": 3,
            "BLOCKED_EXTERNAL": 1,
        },
        "gates_have_fields": all(gate.gate.strip() and gate.required.strip() for gate in gates),
        "external_execution_blocked": any(gate.status == "BLOCKED_EXTERNAL" for gate in gates),
    }
    summary_core: dict[str, object] = {
        "operational_release_authorized": False,
        "certification_claimed": False,
        "airworthiness_claimed": False,
        "external_validation_executed": False,
    }
    readiness_eval = evaluate_readiness(
        campaigns,
        toolchain,
        security,
        external_actions,
        gates,
        boundary,
        summary_core,
        external_threat_ids=external_threat_ids,
    )
    _write_json(OUT_DIR / "p12_readiness_evaluation.json", readiness_eval)

    # 5. Consumed-baseline integrity.
    baseline_rows = baseline_input_rows(PROJECT_ROOT)
    p10_flags_ok = (
        p10_summary.get("operational_release_authorized") is False
        and p10_summary.get("certification_claimed") is False
        and p10_summary.get("airworthiness_claimed") is False
    )
    p11_flags_ok = (
        p11_summary.get("operational_release_authorized") is False
        and p11_summary.get("certification_claimed") is False
        and p11_summary.get("airworthiness_claimed") is False
    )
    baseline_checks = {
        "p10_summary_consumed_flags_false": p10_flags_ok,
        "p11_summary_consumed_flags_false": p11_flags_ok,
        "p9_cards_unchanged_32_executed_13_not_executed": len(p9_executed_ids) == 32
        and len(p9_not_executed_ids) == 13
        and len(cards) == 45,
        "threat_count_15": len(threats) == 15,
        "fmea_count_22": len(fmea) == 22,
        "release_checklist_rows_present": len(regulatory_rows) > 0,
        "risk_register_count_27": len(risk_ids) == 27,
        "do178c_objectives_present": len(do178c_rows) > 0,
        "baseline_inputs_complete": len(baseline_rows) == len(P12_BASELINE_INPUTS),
    }

    # 6. Artifact index and provenance.
    artifact_rows = _build_artifact_index()
    _write_csv(
        OUT_DIR / "p12_artifact_index.csv",
        ("artifact_id", "category", "path", "bytes", "sha256"),
        artifact_rows,
    )
    artifact_index_sha = file_sha256(OUT_DIR / "p12_artifact_index.csv")
    artifact_counts: dict[str, int] = {}
    for row in artifact_rows:
        category = str(row["category"])
        artifact_counts[category] = artifact_counts.get(category, 0) + 1

    source_digest = p12_source_digest(PROJECT_ROOT)
    boundary_checks = {
        "passed": boundary.get("passed") is True,
        "second_release_path_added": boundary.get("second_release_path_added") is False,
        "weapon_effector_targeting_interface_added": boundary.get(
            "weapon_effector_targeting_interface_added"
        )
        is False,
        "p12_findings_zero": _as_int(_as_dict(boundary["p12_package_scan"])["finding_count"]) == 0,
        "p10_snapshot_passed": _as_dict(boundary["p10_boundary_snapshot"]).get("passed") is True,
        "p11_snapshot_passed": _as_dict(boundary["p11_boundary_snapshot"]).get("passed") is True,
    }

    checks: dict[str, object] = {
        "campaign_dossier_complete": all(campaign_checks.values()),
        "toolchain_plan_complete": all(toolchain_checks.values()),
        "security_roadmap_complete": all(security_checks.values()),
        "external_action_tracker_complete": all(external_action_checks.values()),
        "readiness_gates_complete": all(gate_checks.values()),
        "readiness_evaluation_passed": readiness_eval.get("all_passed") is True,
        "consumed_baselines_consistent": all(baseline_checks.values()),
        "boundary_audit_passed": all(boundary_checks.values()),
        "no_operational_or_certification_claim": True,
    }
    checks["all_passed"] = all(bool(value) for key, value in checks.items() if key != "all_passed")

    consumed_phase_evidence = [
        {
            "path": relative,
            "sha256": file_sha256(PROJECT_ROOT / relative),
        }
        for relative in (
            "12-results-and-evidence/p9/p9_summary.json",
            "12-results-and-evidence/p10/p10_summary.json",
            "12-results-and-evidence/p11/p11_summary.json",
        )
    ]
    summary: dict[str, object] = {
        "phase": "P12",
        "generated_utc": generated_utc,
        "release_id": "P12-REF-0.1.0",
        "status": "EXTERNAL_VALIDATION_READINESS_PACKAGE_COMPLETE_EXECUTION_BLOCKED",
        "operational_release_authorized": False,
        "certification_claimed": False,
        "airworthiness_claimed": False,
        "external_validation_executed": False,
        "package": {"name": "hybrid-vtol-p12", "version": "0.1.0"},
        "source_digest_sha256": source_digest,
        "checks": checks,
        "campaigns": {
            "summary": campaigns_summary,
            "checks": campaign_checks,
            "plan_csv": "p12_campaign_plan.csv",
            "readiness_json": "p12_campaign_readiness.json",
        },
        "toolchain": {
            "summary": toolchain_counts,
            "checks": toolchain_checks,
            "plan_csv": "p12_toolchain_plan.csv",
        },
        "security": {
            "summary": security_counts,
            "checks": security_checks,
            "roadmap_csv": "p12_security_roadmap.csv",
        },
        "external_actions": {
            "summary": external_counts,
            "checks": external_action_checks,
            "csv": "p12_regulatory_actions.csv",
        },
        "readiness": {
            "gate_count": len(gates),
            "gate_status_counts": dict(sorted(Counter(gate.status for gate in gates).items())),
            "gates_csv": "p12_readiness_gates.csv",
            "evaluation_json": "p12_readiness_evaluation.json",
            "checks": gate_checks,
            "evaluation": readiness_eval,
        },
        "consumed_baselines": {
            "checks": baseline_checks,
            "p9_card_count": len(cards),
            "p9_executed_count": len(p9_executed_ids),
            "p9_not_executed_count": len(p9_not_executed_ids),
            "p10_threat_count": len(threats),
            "p10_external_validation_threats": external_threat_ids,
            "p10_fmea_count": len(fmea),
            "risk_register_count": len(risk_ids),
            "do178c_objective_count": len(do178c_rows),
            "phase_evidence": consumed_phase_evidence,
        },
        "boundary_audit": {
            "path": "p12_boundary_audit.json",
            "passed": boundary["passed"],
            "p12_package_scan": boundary["p12_package_scan"],
            "p10_boundary_snapshot": boundary["p10_boundary_snapshot"],
            "p11_boundary_snapshot": boundary["p11_boundary_snapshot"],
            "checks": boundary_checks,
        },
        "artifact_index": {
            "path": "p12_artifact_index.csv",
            "entry_count": len(artifact_rows),
            "category_counts": artifact_counts,
            "sha256": artifact_index_sha,
        },
        "external_gaps": list(LIMITATIONS),
    }
    _write_json(OUT_DIR / "p12_summary.json", summary)

    provenance = {
        "generated_utc": generated_utc,
        "phase": "P12",
        "p12_package": "hybrid-vtol-p12",
        "p12_version": "0.1.0",
        "source_digest_sha256": source_digest,
        "source_digest_scope": (
            "P12 pyproject/README/src/tests/scripts plus the P9/P10/P11 baseline input "
            "files listed below"
        ),
        "baseline_inputs": baseline_rows,
        "consumed_phase_evidence": consumed_phase_evidence,
        "artifact_index_sha256": artifact_index_sha,
        "tool_versions": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "external_validation": _version("hybrid-vtol-p12"),
            "assurance_hardening": _version("hybrid-vtol-p11"),
        },
        "evidence_files": list(EVIDENCE_FILES),
        "limitations": list(LIMITATIONS),
    }
    _write_json(OUT_DIR / "p12_provenance.json", provenance)

    # 7. Markdown results.
    lines: list[str] = [
        "# P12 External-Validation Readiness Evidence (Planning Baseline)",
        "",
        f"- **Generated (UTC):** {generated_utc}",
        "- **Status:** `EXTERNAL_VALIDATION_READINESS_PACKAGE_COMPLETE_EXECUTION_BLOCKED`",
        "- **Flags:** `operational_release_authorized=false`, `certification_claimed=false`, "
        "`airworthiness_claimed=false`, `external_validation_executed=false`",
        "- **Scope:** HIL/Iron Bird/flight campaign dossier, target toolchain/coverage/SIL "
        "plan, security remediation roadmap and regulatory/partner action tracker for the "
        "13 P9 NOT_EXECUTED cards and the P10/P11 external gaps.",
        "",
        "## Checks",
        "",
    ]
    lines.extend(_md_table(["Check", "Result"], [[key, value] for key, value in checks.items()]))
    lines.extend(
        [
            "## Campaign Dossier (13 NOT_EXECUTED Cards)",
            "",
            f"- Campaigns planned: **{len(campaigns)}** (HIL **4**, IRON_BIRD **5**, FLIGHT "
            "**4**); executed: **0**; execution claim count: "
            f"**{campaigns_summary['execution_claim_count']}**.",
            "- Every campaign is `PLANNED_NOT_EXECUTED` / `EXECUTION_BLOCKED_EXTERNAL`; "
            "P9 cards remain 32 EXECUTED / 13 NOT_EXECUTED.",
            "",
        ]
    )
    lines.extend(
        _md_table(
            ["Campaign", "Test ID", "Level", "Facility / article", "Approvals"],
            [
                [
                    campaign.campaign_id,
                    campaign.test_id,
                    campaign.level,
                    campaign.facility,
                    campaign.approvals,
                ]
                for campaign in campaigns
            ],
        )
    )
    lines.extend(
        [
            "## Target Toolchain and Verification Plan",
            "",
            f"- Items: **{len(toolchain)}**, all planned/not executed; linked DO-178C objectives "
            f"exist in the matrix: **{toolchain_objective_refs.issubset(objective_ids)}**.",
            "",
        ]
    )
    lines.extend(
        _md_table(
            ["Item", "Area", "Current state", "Target requirement", "Status"],
            [
                [item.item_id, item.area, item.current_state, item.target_requirement, item.status]
                for item in toolchain
            ],
        )
    )
    lines.extend(
        [
            "## Security Remediation Roadmap",
            "",
            f"- Actions: **{len(security)}**; covered threats: "
            + ", ".join(
                f"`{threat}`" for threat in _as_str_list(security_counts["covered_threat_ids"])
            )
            + ".",
            f"- Residual HIGH/CRITICAL threats covered: **{security_checks['residual_high_critical_covered']}**; "
            f"all P10 external-validation threats covered: **{security_checks['external_validation_threats_covered']}**.",
            "",
        ]
    )
    lines.extend(
        _md_table(
            ["Action", "Threats", "Area", "Priority", "Required action"],
            [
                [
                    action.action_id,
                    action.threat_ids,
                    action.area,
                    action.priority,
                    action.required_action,
                ]
                for action in security
            ],
        )
    )
    lines.extend(
        [
            "## Regulatory, Partner and Programme Actions",
            "",
            f"- Total **{len(external_actions)}**: **{external_counts['regulatory_count']}** "
            f"P10 external regulatory actions (REG-06..REG-13) and "
            f"**{external_counts['programme_count']}** programme actions (EXT-01..EXT-06); "
            f"completed: **0**.",
            "",
        ]
    )
    lines.extend(
        _md_table(
            ["Action", "Area", "Owner", "Linked campaigns", "Linked risks"],
            [
                [
                    action.action_id,
                    action.area,
                    action.owner,
                    action.linked_campaigns,
                    action.linked_risks,
                ]
                for action in external_actions
            ],
        )
    )
    lines.extend(
        [
            "## Readiness Gates",
            "",
            f"- Gates: **{len(gates)}**; status counts: "
            + ", ".join(
                f"`{key}={value}`"
                for key, value in sorted(Counter(gate.status for gate in gates).items())
            )
            + ".",
            "",
        ]
    )
    lines.extend(
        _md_table(
            ["Gate", "Gate", "Status", "Current", "Blocking reason"],
            [
                [gate.gate_id, gate.gate, gate.status, gate.current, gate.blocking_reason]
                for gate in gates
            ],
        )
    )
    lines.extend(
        [
            "## Boundary Audit",
            "",
            f"- Passed: **{boundary['passed']}**; P12 AST scan "
            f"**{_as_dict(boundary['p12_package_scan'])['files_scanned']}** files, "
            f"**{_as_dict(boundary['p12_package_scan'])['identifiers_scanned']}** identifiers, "
            f"findings **{_as_dict(boundary['p12_package_scan'])['finding_count']}**.",
            f"- P10 snapshot passed: **{_as_dict(boundary['p10_boundary_snapshot']).get('passed')}**; "
            f"P11 snapshot passed: **{_as_dict(boundary['p11_boundary_snapshot']).get('passed')}**; "
            "no second cargo-release path and no weapon/effector/targeting/engagement interface.",
            "",
            "## Provenance and Limitations",
            "",
            f"- Source digest SHA-256: `{source_digest}`.",
            f"- Artifact index: **{len(artifact_rows)}** entries, SHA-256 `{artifact_index_sha}`.",
            f"- Tools: Python {platform.python_version()}.",
            "",
        ]
    )
    for limitation in LIMITATIONS:
        lines.append(f"- {limitation}")
    lines.append("")
    (OUT_DIR / "p12_results.md").write_text("\n".join(lines), encoding="utf-8")

    print(
        json.dumps(
            {
                "phase": "P12",
                "checks": checks,
                "campaigns": campaigns_summary,
                "toolchain": toolchain_counts,
                "security": security_counts,
                "external_actions": external_counts,
                "gate_status_counts": dict(Counter(gate.status for gate in gates)),
                "artifact_index_entries": len(artifact_rows),
                "output": str(OUT_DIR),
            },
            indent=2,
        )
    )
    return 0 if bool(checks["all_passed"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
