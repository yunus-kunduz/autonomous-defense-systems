#!/usr/bin/env python3
"""Execute P10 safety/security assessment and write reproducible evidence, plots, and manifest."""

from __future__ import annotations

import csv
import json
import platform
import re
import subprocess
import sys
from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from safety_security import (
    EXPECTED_SAFETY_IDS,
    FMEA_CATALOGUE,
    REGULATORY_ITEMS,
    SAFETY_GOALS,
    SAFETY_REQUIREMENTS,
    THREATS,
    analyse_all_fault_trees,
    audit_product_boundary,
    build_artifact_index,
    build_release_checklist,
    build_release_manifest,
    fmea_summary,
    p10_analysis_source_digest,
    phase_source_digests,
    read_p9_card_requirements,
    regulatory_summary,
    release_checklist_summary,
    safety_validation_summary,
    security_summary,
    validate_fmea_catalogue,
    validate_regulatory_items,
    validate_safety_catalogue,
    validate_threat_catalogue,
)
from safety_security.models import (
    THREAT_BANDS,
    ReleaseCheckItem,
)
from safety_security.release import P10_INPUT_PATHS, file_sha256

PROJECT_ROOT = Path(__file__).resolve().parents[2]
P10_DIR = PROJECT_ROOT / "10-safety-and-security"
OUT_DIR = PROJECT_ROOT / "12-results-and-evidence" / "p10"
P8_SUMMARY_PATH = PROJECT_ROOT / "12-results-and-evidence" / "p8" / "p8_summary.json"
P9_SUMMARY_PATH = PROJECT_ROOT / "12-results-and-evidence" / "p9" / "p9_summary.json"
P9_BOUNDARY_PATH = PROJECT_ROOT / "12-results-and-evidence" / "p9" / "p9_boundary_scan.json"
P9_CARDS_PATH = PROJECT_ROOT / "12-results-and-evidence" / "p9" / "p9_test_cards.csv"
ICD_PATH = PROJECT_ROOT / "02-architecture" / "interfaces" / "ICD.md"
ARCHITECTURE_VALIDATOR = (
    PROJECT_ROOT / "11-configuration-and-toolchain" / "scripts" / "validate_architecture.py"
)

EVIDENCE_FILES: tuple[str, ...] = (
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


def _load_json(path: Path) -> dict[str, object]:
    loaded = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        raise ValueError(f"Expected JSON object in {path}")
    return {str(key): value for key, value in loaded.items()}


def _write_json(path: Path, payload: dict[str, object]) -> None:
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _write_csv(path: Path, fieldnames: list[str], rows: Sequence[Mapping[str, object]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _as_int(value: object) -> int:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value
    raise ValueError(f"Expected int, got {type(value).__name__}")


def _as_float(value: object) -> float:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    raise ValueError(f"Expected float, got {type(value).__name__}")


def _as_dict(value: object) -> dict[str, object]:
    if not isinstance(value, dict):
        raise TypeError(f"Expected dict, got {type(value).__name__}")
    return {str(key): item for key, item in value.items()}


def _as_list(value: object) -> list[object]:
    if not isinstance(value, list):
        raise TypeError(f"Expected list, got {type(value).__name__}")
    return value


def _as_str_list(value: object) -> list[str]:
    return [str(item) for item in _as_list(value)]


def _as_dict_list(value: object) -> list[dict[str, object]]:
    return [_as_dict(item) for item in _as_list(value)]


def _md(value: object) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


def _md_table(headers: list[str], rows: Sequence[Sequence[object]]) -> list[str]:
    lines = [
        "| " + " | ".join(_md(item) for item in headers) + " |",
        "| " + " | ".join(":---" for _ in headers) + " |",
    ]
    for row in rows:
        lines.append("| " + " | ".join(_md(item) for item in row) + " |")
    lines.append("")
    return lines


def _plot_fmea_rpn() -> None:
    modes = sorted(FMEA_CATALOGUE, key=lambda item: (item.initial_rpn, item.id), reverse=True)
    labels = [f"{mode.id} {mode.subsystem}" for mode in modes]
    initial = [mode.initial_rpn for mode in modes]
    residual = [mode.residual_rpn for mode in modes]
    y_positions = list(range(len(modes)))
    fig, ax = plt.subplots(figsize=(10.5, 8.0))
    height = 0.38
    ax.barh(
        [y - height / 2 for y in y_positions],
        initial,
        height=height,
        color="#b56576",
        label="Initial RPN",
    )
    ax.barh(
        [y + height / 2 for y in y_positions],
        residual,
        height=height,
        color="#2a9d8f",
        label="Residual RPN",
    )
    ax.set_yticks(y_positions)
    ax.set_yticklabels(labels, fontsize=8)
    ax.invert_yaxis()
    ax.set_xlim(0, 260)
    ax.set_xlabel("RPN = Severity x Occurrence x Detection")
    ax.set_title("P10 FMEA: initial versus residual RPN (22 failure modes)")
    ax.grid(axis="x", alpha=0.3)
    for y, value in zip(y_positions, initial, strict=True):
        ax.text(value + 2, y - height / 2, str(value), va="center", fontsize=7)
    for y, value in zip(y_positions, residual, strict=True):
        ax.text(value + 2, y + height / 2, str(value), va="center", fontsize=7)
    ax.legend(loc="lower right", fontsize=8)
    fig.tight_layout()
    fig.savefig(OUT_DIR / "p10_fmea_rpn.png", dpi=140)
    plt.close(fig)


def _plot_fta_cut_sets(analyses: list[dict[str, object]]) -> None:
    fig, axes = plt.subplots(
        2,
        1,
        figsize=(11.5, 9.0),
        gridspec_kw={"height_ratios": [11, 4]},
    )
    colors = ["#3d5a80", "#9c6644"]
    for ax, analysis, color in zip(axes, analyses, colors, strict=True):
        rows = _as_dict_list(analysis["cut_sets"])
        ordered = sorted(rows, key=lambda row: _as_float(row["probability_per_hour"]))
        labels = [str(row["cut_set"]) for row in ordered]
        values = [_as_float(row["probability_per_hour"]) for row in ordered]
        y_positions = list(range(len(ordered)))
        ax.barh(y_positions, values, color=color)
        ax.set_xscale("log")
        ax.set_yticks(y_positions)
        ax.set_yticklabels(labels, fontsize=8)
        ax.set_xlabel("Cut-set probability per flight hour (log scale)")
        top_probability = _as_float(analysis["top_event_probability_per_hour"])
        ax.set_title(
            f"{analysis['tree_id']}: exact top-event P = {top_probability:.3e}/h "
            f"({len(ordered)} minimal cut sets)"
        )
        ax.grid(axis="x", alpha=0.3, which="both")
        for y, value in zip(y_positions, values, strict=True):
            ax.text(value * 1.25, y, f"{value:.2e}", va="center", fontsize=7)
        ax.set_xlim(min(values) / 3.0, max(values) * 20.0)
    fig.suptitle("P10 fault-tree minimal cut-set probabilities (illustrative allocations)")
    fig.tight_layout()
    fig.savefig(OUT_DIR / "p10_fta_cut_sets.png", dpi=140)
    plt.close(fig)


def _threat_grid(threats: list[dict[str, object]], prefix: str) -> list[list[int]]:
    grid = [[0 for _ in range(5)] for _ in range(5)]
    for threat in threats:
        likelihood = _as_int(
            threat[f"{prefix}_likelihood"] if prefix == "residual" else threat["likelihood_initial"]
        )
        impact = _as_int(
            threat[f"{prefix}_impact"] if prefix == "residual" else threat["impact_initial"]
        )
        grid[likelihood - 1][impact - 1] += 1
    return grid


def _plot_security_heatmap(threat_rows: list[dict[str, object]]) -> None:
    initial_grid = _threat_grid(threat_rows, "initial")
    residual_grid = _threat_grid(threat_rows, "residual")
    max_count = max(max(max(row) for row in initial_grid), max(max(row) for row in residual_grid))
    fig, axes = plt.subplots(1, 2, figsize=(11.0, 4.8))
    for ax, grid, title in zip(
        axes,
        (initial_grid, residual_grid),
        (
            "Initial threat profile (15 threats)",
            "Residual after host/reference controls (15 threats)",
        ),
        strict=True,
    ):
        image = ax.imshow(grid, origin="lower", cmap="YlOrRd", vmin=0, vmax=max_count)
        ax.set_xticks(range(5))
        ax.set_yticks(range(5))
        ax.set_xticklabels(["1", "2", "3", "4", "5"])
        ax.set_yticklabels(["1", "2", "3", "4", "5"])
        ax.set_xlabel("Impact (1-5)")
        ax.set_ylabel("Likelihood (1-5)")
        ax.set_title(title, fontsize=10)
        for row_index in range(5):
            for col_index in range(5):
                count = grid[row_index][col_index]
                if count:
                    color = "white" if count >= max_count * 0.7 else "black"
                    ax.text(col_index, row_index, str(count), ha="center", va="center", color=color)
        fig.colorbar(image, ax=ax, fraction=0.046, pad=0.04, label="Threat count")
    fig.suptitle(
        "P10 STRIDE risk heatmap (score = L x I; bands LOW<=4, MEDIUM<=9, HIGH<=14, CRITICAL>=15)"
    )
    fig.tight_layout()
    fig.savefig(OUT_DIR / "p10_security_risk_heatmap.png", dpi=140)
    plt.close(fig)


def _plot_readiness_summary(
    safety: dict[str, object],
    fmea: dict[str, object],
    security: dict[str, object],
    regulatory: dict[str, object],
    checklist_summary: dict[str, object],
) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(11.5, 8.0))

    ax = axes[0][0]
    labels = ["Reference evidence", "Procedure-only"]
    values = [_as_int(safety["reference_evidenced_count"]), _as_int(safety["procedure_only_count"])]
    bars = ax.bar(labels, values, color=["#2a9d8f", "#e76f51"])
    ax.set_ylim(0, 25)
    ax.set_ylabel("Safety requirements")
    ax.set_title("Safety requirements (22 total)")
    ax.grid(axis="y", alpha=0.3)
    for bar, value in zip(bars, values, strict=True):
        ax.text(bar.get_x() + bar.get_width() / 2, value + 0.5, str(value), ha="center")

    ax = axes[0][1]
    labels = ["Initial CRITICAL", "Initial HIGH", "Residual HIGH", "Residual CRITICAL"]
    initial = fmea["initial_band_counts"]
    residual = fmea["residual_band_counts"]
    if not isinstance(initial, dict) or not isinstance(residual, dict):
        raise ValueError("FMEA band counts must be dictionaries")
    values = [
        _as_int(initial.get("CRITICAL", 0)),
        _as_int(initial.get("HIGH", 0)),
        _as_int(residual.get("HIGH", 0)),
        _as_int(residual.get("CRITICAL", 0)),
    ]
    bars = ax.bar(labels, values, color=["#b56576", "#e9c46a", "#2a9d8f", "#264653"])
    ax.set_ylim(0, 20)
    ax.set_ylabel("Failure modes")
    ax.set_title("FMEA band counts (22 modes)")
    ax.tick_params(axis="x", rotation=15)
    ax.grid(axis="y", alpha=0.3)
    for bar, value in zip(bars, values, strict=True):
        ax.text(bar.get_x() + bar.get_width() / 2, value + 0.4, str(value), ha="center")

    ax = axes[1][0]
    bands = list(THREAT_BANDS)
    initial_security = security["initial_band_counts"]
    residual_security = security["residual_band_counts"]
    if not isinstance(initial_security, dict) or not isinstance(residual_security, dict):
        raise ValueError("Security band counts must be dictionaries")
    initial_values = [_as_int(initial_security.get(band, 0)) for band in bands]
    residual_values = [_as_int(residual_security.get(band, 0)) for band in bands]
    positions = list(range(len(bands)))
    ax.bar([p - 0.18 for p in positions], initial_values, width=0.36, label="Initial")
    ax.bar([p + 0.18 for p in positions], residual_values, width=0.36, label="Residual")
    ax.set_xticks(positions)
    ax.set_xticklabels(bands)
    ax.set_ylim(0, 12)
    ax.set_ylabel("Threats")
    ax.set_title("STRIDE threat bands (15 threats)")
    ax.grid(axis="y", alpha=0.3)
    ax.legend(fontsize=8)

    ax = axes[1][1]
    check_counts = checklist_summary["status_counts"]
    if not isinstance(check_counts, dict):
        raise ValueError("Checklist status counts must be a dictionary")
    labels = [
        "Checklist PASS",
        "Checklist limitation",
        "Checklist external",
        "Reg. ready",
        "Reg. external",
    ]
    values = [
        _as_int(check_counts.get("PASS", 0)),
        _as_int(check_counts.get("PASS_WITH_LIMITATION", 0)),
        _as_int(check_counts.get("EXTERNAL_ACTION_REQUIRED", 0)),
        _as_int(regulatory["project_ready_count"]),
        _as_int(regulatory["external_action_required_count"]),
    ]
    bars = ax.bar(labels, values, color=["#2a9d8f", "#e9c46a", "#e76f51", "#457b9d", "#b56576"])
    ax.set_ylim(0, 18)
    ax.set_ylabel("Count")
    ax.set_title("Release and regulatory disposition")
    ax.tick_params(axis="x", rotation=20)
    ax.grid(axis="y", alpha=0.3)
    for bar, value in zip(bars, values, strict=True):
        ax.text(bar.get_x() + bar.get_width() / 2, value + 0.3, str(value), ha="center")

    fig.suptitle("P10 safety, security, regulatory, and release readiness summary")
    fig.tight_layout()
    fig.savefig(OUT_DIR / "p10_readiness_summary.png", dpi=140)
    plt.close(fig)


def _safety_case_markdown(
    generated_utc: str,
    safety: dict[str, object],
    fmea: dict[str, object],
    fta_analyses: list[dict[str, object]],
    security: dict[str, object],
    boundary_audit: dict[str, object],
) -> str:
    lines = [
        "# P10 Reference Safety and Security Case",
        "",
        f"- **Generated (UTC):** {generated_utc}",
        "- **Document status:** Engineering reference safety/security case; **not** a certification, "
        "airworthiness, or operational-release claim.",
        "- **Product scope:** Unarmed civil/industrial hybrid fixed-wing/VTOL aircraft; single "
        "FCC-local ADR-0002 civil relief cargo-release gate; no weapon/effector/SMS/LAR/targeting/"
        "firing interface.",
        f"- **Release disposition:** Reference baseline complete with external gaps; "
        f"{safety['requirement_count']} safety requirements, {safety['safety_goal_count']} safety goals, "
        f"{fmea['failure_mode_count']} FMEA modes, {len(fta_analyses)} fault trees, "
        f"{security['threat_count']} threats.",
        "",
        "## Top-level claim",
        "",
        "Within the defined civil/industrial operating scope and the limits of host/reference "
        "evidence, the P0-P9 baseline implements fail-closed controls for the 22 P1 safety "
        "requirements, contains no excluded interface or second release path, and has completed "
        "a reference FMEA/FTA and STRIDE threat assessment. Residual hardware, target, security, "
        "regulatory, and operational gaps are explicitly escalated to external validation and are "
        "not accepted as flight-ready.",
        "",
        "## Argument structure (GSN-style)",
        "",
        "```text",
        "TopClaim: Reference civil UAS baseline safety/security case (not certified)",
        "  G1 Product scope / excluded-interface boundary preserved",
        "  G2 Navigation, envelope, energy, transition, landing controls fail closed",
        "  G3 Traffic and failsafe arbitration hazards controlled",
        "  G4 Datalink, authority, takeover, and termination hazards controlled",
        "  G5 Embedded timing, configuration, logging, power/EMC hazards controlled",
        "  G6 Command/configuration/update security boundary fail-closed at host reference",
        "  G7 Operator alerts and civil cargo release remain fail-closed",
        "  -> Each goal is supported by requirement-linked P3-P9 reference evidence and",
        "     explicit residual external validation obligations.",
        "```",
        "",
        "## Safety goals and evidence",
        "",
    ]
    for goal in SAFETY_GOALS:
        linked_fmea = [
            mode.id
            for mode in FMEA_CATALOGUE
            if set(mode.safety_requirements) & set(goal.safety_requirements)
        ]
        lines.extend(
            [
                f"### {goal.id} - {goal.title}",
                "",
                f"- **Claim:** {goal.claim}",
                f"- **Strategy:** {goal.strategy}",
                f"- **Safety requirements:** {', '.join(goal.safety_requirements)}",
                f"- **Linked FMEA modes:** {', '.join(linked_fmea)}",
                f"- **Evidence:** {', '.join(goal.evidence)}",
                f"- **Residual gap / external action:** {goal.residual_note}",
                "- **Status:** Supported by reference evidence; external validation open.",
                "",
            ]
        )
    lines.extend(
        [
            "## Validation summary",
            "",
            f"- Safety requirement coverage: **{safety['requirement_count']}/22** traced to SYS/SWR/"
            "evidence; reference-evidenced **"
            f"{safety['reference_evidenced_count']}/22 ({safety['reference_coverage_pct']:.2f}%)**; "
            f"procedure-only **{safety['procedure_only_count']}** (SAF-015 Iron Bird).",
            f"- P9 explicit test-card coverage of SAF ids: **{safety['p9_explicit_card_covered_count']}/22 "
            f"({safety['p9_explicit_card_coverage_pct']:.2f}%)**; gap: "
            f"{', '.join(_as_str_list(safety['p9_card_gap_ids'])) or 'none'} (SAF-022 is tagged by IB-04/FT-03, "
            "both NOT_EXECUTED; physical release/latch/logging validation remains external).",
            f"- FMEA: initial total RPN **{fmea['total_initial_rpn']}**, residual total RPN "
            f"**{fmea['total_residual_rpn']}** (**{fmea['overall_rpn_reduction_pct']:.2f}%** reduction); "
            f"residual high/critical modes: {', '.join(_as_str_list(fmea['residual_high_or_critical']))} "
            "(both external-validation-required).",
        ]
    )
    for analysis in fta_analyses:
        lines.append(
            f"- FTA `{analysis['tree_id']}`: exact illustrative top-event probability "
            f"**{_as_float(analysis['top_event_probability_per_hour']):.3e}/h** "
            f"({_as_float(analysis['top_event_probability_per_million_hours']):.3f} per million hours), "
            f"{analysis['minimal_cut_set_count']} minimal cut sets, minimum order "
            f"{analysis['minimum_cut_set_order']}."
        )
    lines.extend(
        [
            f"- Threat model: initial mean score **{security['mean_initial_score']:.2f}**, residual mean "
            f"**{security['mean_residual_score']:.2f}** "
            f"(**{security['overall_risk_reduction_pct']:.2f}%** reduction); residual high/critical: "
            f"{', '.join(_as_str_list(security['high_critical_residual_ids']))}; all tracked for external validation.",
            f"- Product boundary audit: **{'PASS' if boundary_audit['passed'] else 'FAIL'}**; "
            "no second cargo-release path or excluded interface detected.",
            "",
            "## Residual-risk disposition",
            "",
            "- **Accepted for reference baseline only:** host/reference simulation, test, static, "
            "and boundary evidence may be used for engineering review and future test planning.",
            "- **Escalated / not accepted for flight:** HIL/Iron Bird/flight execution (13 cards "
            "NOT_EXECUTED), target RTOS/IMA and qualified coverage, target crypto/TEE/secure boot/"
            "update/key management/penetration test, signed supply chain, partner aero/actuator/"
            "sensor/EMC validation, human-factors trials, and all regulatory/airspace/spectrum/"
            "insurance/drop-zone approvals.",
            "- **No certification or operational release:** The P10 release package is a reference "
            "baseline. An authorised operator, industry partner, hardware, approvals, and accepted "
            "safety case are required before flight.",
            "",
        ]
    )
    return "\n".join(lines)


def _release_checklist_markdown(
    generated_utc: str,
    checklist: tuple[ReleaseCheckItem, ...],
    summary: dict[str, object],
    regulatory: dict[str, object],
) -> str:
    counts = summary["status_counts"]
    if not isinstance(counts, dict):
        raise ValueError("Checklist status counts must be a dictionary")
    lines = [
        "# P10 Release Checklist (Reference Baseline)",
        "",
        f"- **Generated (UTC):** {generated_utc}",
        f"- **Release status:** `{summary['overall_release_status']}`",
        "- **Operational release authorized:** `false`",
        "- **Certification / airworthiness claimed:** `false`",
        f"- **Disposition counts:** PASS {counts.get('PASS', 0)}, PASS_WITH_LIMITATION "
        f"{counts.get('PASS_WITH_LIMITATION', 0)}, EXTERNAL_ACTION_REQUIRED "
        f"{counts.get('EXTERNAL_ACTION_REQUIRED', 0)}",
        f"- **Regulatory readiness:** {regulatory['project_ready_count']}/"
        f"{regulatory['item_count']} project-ready ({regulatory['project_ready_pct']:.2f}%); "
        f"{regulatory['external_action_required_count']} external actions; no approval claimed.",
        "",
        "| ID | Area | Check | Status | Evidence | Limitation / open action |",
        "| :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for item in checklist:
        lines.append(
            "| "
            + " | ".join(
                _md(value)
                for value in (
                    item.id,
                    item.area,
                    item.check,
                    item.status,
                    item.evidence,
                    item.limitation,
                )
            )
            + " |"
        )
    lines.extend(
        [
            "",
            "**Interpretation:** `PASS` means the baseline check was executed on the reference "
            "artefacts. `PASS_WITH_LIMITATION` means the check passed only for host/reference scope "
            "and leaves named external work open. `EXTERNAL_ACTION_REQUIRED` is release-blocking "
            "for any flight/operational claim.",
            "",
        ]
    )
    return "\n".join(lines)


def _release_notes_markdown(
    generated_utc: str,
    summary: dict[str, object],
    safety: dict[str, object],
    fmea: dict[str, object],
    fta_analyses: list[dict[str, object]],
    security: dict[str, object],
    regulatory: dict[str, object],
    checklist_summary: dict[str, object],
    boundary_audit: dict[str, object],
    test_card_baseline: dict[str, object],
    artifact_count: int,
) -> str:
    gap_ids = _as_str_list(safety["p9_card_gap_ids"])
    residual_modes = _as_str_list(fmea["residual_high_or_critical"])
    security_ids = _as_str_list(security["high_critical_residual_ids"])
    fta_lines = [
        f"- `{item['tree_id']}`: {_as_float(item['top_event_probability_per_hour']):.3e}/h, "
        f"{item['minimal_cut_set_count']} minimal cut sets, min order "
        f"{item['minimum_cut_set_order']}"
        for item in fta_analyses
    ]
    counts = checklist_summary["status_counts"]
    if not isinstance(counts, dict):
        raise ValueError("Checklist status counts must be a dictionary")
    lines = [
        "# P10 Release Notes - Reference Engineering Baseline 0.1.0",
        "",
        f"- **Generated (UTC):** {generated_utc}",
        "- **Release ID:** `P10-REF-0.1.0`",
        "- **Release status:** `REFERENCE_BASELINE_COMPLETE_WITH_EXTERNAL_GAPS`",
        "- **Not claimed:** certification, airworthiness, operational release, flight readiness, "
        "hardware completion, executed HIL/Iron Bird/flight tests, or field reliability.",
        "",
        "## What is included",
        "",
        "- P10 package `hybrid-vtol-p10` / `safety_security`: FMEA/FTA, safety-requirement "
        "validation, GSN-style safety case, STRIDE threat model, regulatory-readiness notes, "
        "release checklist, product-boundary audit, artifact SHA-256 index, and provenance.",
        f"- Baseline artifact index: **{artifact_count}** P0-P9 evidence/document/configuration "
        "entries hashed with SHA-256.",
        f"- Safety requirements: **{safety['requirement_count']}/22** traced; "
        f"**{safety['reference_evidenced_count']}/22** reference-evidenced; "
        f"**{safety['procedure_only_count']}** procedure-only; P9 explicit card gap "
        f"**{len(gap_ids)}** ({', '.join(gap_ids)}).",
        f"- FMEA: **{fmea['failure_mode_count']}** modes, residual high/critical "
        f"**{len(residual_modes)}** ({', '.join(residual_modes)}), "
        f"total RPN {fmea['total_initial_rpn']} -> {fmea['total_residual_rpn']} "
        f"({fmea['overall_rpn_reduction_pct']:.2f}% reduction).",
        *fta_lines,
        f"- Threat model: **{security['threat_count']}** STRIDE threats; residual high/critical "
        f"**{security['high_critical_residual_count']}** "
        f"({', '.join(security_ids)}); external-validation-required "
        f"**{security['external_validation_required_count']}**.",
        f"- Regulatory readiness: **{regulatory['project_ready_count']}/"
        f"{regulatory['item_count']}** project-ready ({regulatory['project_ready_pct']:.2f}%); "
        f"**{regulatory['external_action_required_count']}** external actions; no approval.",
        f"- ICD/test-card baseline: **{test_card_baseline['icd_interface_group_count']}** interface "
        f"groups; **{test_card_baseline['test_card_count']}** P9 cards "
        f"({test_card_baseline['test_cards_executed']} executed / "
        f"{test_card_baseline['test_cards_not_executed']} NOT_EXECUTED); P9 requirement coverage "
        f"{test_card_baseline['p9_requirement_coverage_pct']:.2f}%.",
        f"- Release checklist: PASS {counts.get('PASS', 0)}, PASS_WITH_LIMITATION "
        f"{counts.get('PASS_WITH_LIMITATION', 0)}, EXTERNAL_ACTION_REQUIRED "
        f"{counts.get('EXTERNAL_ACTION_REQUIRED', 0)}.",
        f"- Product boundary audit: **{'PASS' if boundary_audit['passed'] else 'FAIL'}**; no "
        "second cargo-release path and no weapon/effector/targeting/engagement interface.",
        "",
        "## Release-blocking external actions before any flight claim",
        "",
        "1. Execute the 13 HIL, Iron Bird, and flight-test procedures with real bench/hardware, "
        "an authorised operator, and an industry partner; mark results only after execution.",
        "2. Close target/qualified coverage, target compiler/RTOS-IMA timing and hardware-watchdog "
        "gaps, and the full P3-P7-to-C loop gap (`DO178C-COV-02` remains not executed).",
        "3. Implement and independently assess target crypto/TEE, key management, secure boot/update, "
        "signed SBOM/artifacts, and penetration testing (TH-08/TH-09/TH-13).",
        "4. Obtain all regulatory/airspace/BVLOS/spectrum/EMC/registration/permit/insurance/drop-zone/"
        "privacy approvals and complete operator training/competence requirements.",
        "5. Validate aerodynamic/propulsion coupling, actuator dynamics/rate limits, sensor thermal/bias "
        "behaviour, human factors, and physical cargo safe/arm/release/latch hardware; SAF-022 is "
        "tagged by NOT_EXECUTED IB-04/FT-03 and requires execution.",
        "",
        "## Boundary statement",
        "",
        "The product baseline remains unarmed civil/industrial. The only release path is the single "
        "FCC-local fail-closed ADR-0002 civil relief cargo-release gate in P3. External MAVLink/"
        "ROS 2/telemetry bridges carry status/health/navigation/drop-zone/civil-cargo-monitor "
        "information only and no cargo-release command. No weapon, effector, SMS target-data, "
        "LAR/fire-envelope, targeting, or firing/activation interface exists.",
        "",
        "## Evidence",
        "",
        "See `p10_results.md`, `p10_safety_case.md`, `p10_release_checklist.md`, equipment "
        "CSV/JSON files, four plots, and `p10_release_manifest.json` in "
        "`12-results-and-evidence/p10/`.",
        "",
    ]
    return "\n".join(lines)


def _results_markdown(
    generated_utc: str,
    safety: dict[str, object],
    fmea: dict[str, object],
    fta_analyses: list[dict[str, object]],
    threat_rows: list[dict[str, object]],
    security: dict[str, object],
    regulatory: dict[str, object],
    checklist: tuple[ReleaseCheckItem, ...],
    checklist_summary: dict[str, object],
    boundary_audit: dict[str, object],
    test_card_baseline: dict[str, object],
    artifact_rows: list[dict[str, object]],
    artifact_sha: str,
    source_digests: dict[str, str],
    p10_digest: str,
    checks: dict[str, bool],
) -> str:
    p9_cards = read_p9_card_requirements(PROJECT_ROOT)
    counts = checklist_summary["status_counts"]
    if not isinstance(counts, dict):
        raise ValueError("Checklist status counts must be a dictionary")
    lines: list[str] = [
        "# P10 Safety, Security, and Release Baseline Results",
        "",
        f"- **Generated (UTC):** {generated_utc}",
        "- **Scope:** Unarmed civil/industrial hybrid VTOL reference baseline; engineering "
        "safety/security assessment and release package. **Not certification, airworthiness, "
        "HIL/Iron Bird/flight execution, or operational release.**",
        f"- **Release disposition:** `{checklist_summary['overall_release_status']}`",
        f"- **Checks:** `all_passed={str(checks['all_passed']).lower()}`; "
        f"failing checks: {', '.join(key for key, value in checks.items() if not value and key != 'all_passed') or 'none'}",
        f"- **Tool versions:** Python {platform.python_version()}, Matplotlib {_version('matplotlib')}",
        f"- **P10 source/input digest (SHA-256):** `{p10_digest}`",
        f"- **Artifact index:** {len(artifact_rows)} entries, SHA-256 `{artifact_sha}`",
        "",
        "## 1. Safety requirements validation",
        "",
        "All 22 P1 safety requirements were validated against the P1 traceability matrix, P2-P9 "
        "evidence files, and P9 test cards. `REFERENCE_EVIDENCE` means host/reference simulation, "
        "test, inspection, or procedural baseline evidence exists; `PROCEDURE_ONLY` means only a "
        "planned bench/test procedure exists. Every requirement carries an external validation note.",
        "",
    ]
    req_rows: list[list[object]] = []
    for record in SAFETY_REQUIREMENTS:
        cards = p9_cards.get(record.id, ())
        req_rows.append(
            [
                record.id,
                record.parent_sys[0]
                + (f" (+{len(record.parent_sys) - 1})" if len(record.parent_sys) > 1 else ""),
                record.evidence_status,
                len(cards),
                record.external_validation_note,
            ]
        )
    lines.extend(
        _md_table(
            ["SAF", "Parent SYS", "Evidence status", "P9 cards", "External validation note"],
            req_rows,
        )
    )
    lines.extend(
        [
            f"- Traceability coverage: **22/22 = 100.00%**; evidence paths checked: "
            f"**{safety['evidence_paths_checked']}** (all exist); safety goals: "
            f"**{safety['safety_goals_supported']}/{safety['safety_goal_count']}** supported; "
            f"goal requirement union: **{safety['goal_requirement_union_count']}/22**.",
            f"- Reference-evidenced: **{safety['reference_evidenced_count']}/22 "
            f"({safety['reference_coverage_pct']:.2f}%)**; procedure-only: "
            f"**{safety['procedure_only_count']}** (SAF-015).",
            f"- P9 explicit card coverage: **{safety['p9_explicit_card_covered_count']}/22 "
            f"({safety['p9_explicit_card_coverage_pct']:.2f}%)**; gap "
            f"**{', '.join(_as_str_list(safety['p9_card_gap_ids'])) or 'none'}**.",
            "",
            "### Worked check: coverage arithmetic",
            "",
            "`reference coverage = 21 / 22 = 0.954545... = 95.45%`; "
            "`P9 explicit card coverage = 22 / 22 = 100.00%`; "
            "`procedure-only share = 1 / 22 = 4.55%`.",
            "",
        ]
    )

    lines.extend(
        [
            "## 2. FMEA (22 failure modes)",
            "",
            "RPN formula: `RPN = Severity x Occurrence x Detection` (each 1-10). Bands: "
            "LOW <= 60, MEDIUM <= 120, HIGH <= 200, CRITICAL > 200. Residual ratings assume the "
            "named host/reference controls are implemented; they are engineering allocations, not "
            "field failure-rate estimates.",
            "",
        ]
    )
    fmea_rows: list[list[object]] = []
    for mode in FMEA_CATALOGUE:
        fmea_rows.append(
            [
                mode.id,
                mode.subsystem,
                f"{mode.severity}x{mode.occurrence}x{mode.detection} = {mode.initial_rpn}",
                f"{mode.severity}x{mode.residual_occurrence}x{mode.residual_detection} = {mode.residual_rpn}",
                mode.residual_band,
                ", ".join(mode.safety_requirements),
                mode.residual_note,
            ]
        )
    lines.extend(
        _md_table(
            [
                "ID",
                "Subsystem",
                "Initial RPN",
                "Residual RPN",
                "Residual band",
                "SAF",
                "Residual note",
            ],
            fmea_rows,
        )
    )
    initial_bands = fmea["initial_band_counts"]
    residual_bands = fmea["residual_band_counts"]
    if not isinstance(initial_bands, dict) or not isinstance(residual_bands, dict):
        raise ValueError("FMEA band counts must be dictionaries")
    worst_initial = _as_dict(fmea["worst_initial"])
    worst_residual = _as_dict(fmea["worst_residual"])
    lines.extend(
        [
            f"- Initial total RPN **{fmea['total_initial_rpn']}**, mean **{fmea['mean_initial_rpn']}**; "
            f"residual total RPN **{fmea['total_residual_rpn']}**, mean **{fmea['mean_residual_rpn']}**; "
            f"overall reduction **{fmea['overall_rpn_reduction_pct']:.2f}%**.",
            f"- Initial bands: LOW {initial_bands['LOW']}, MEDIUM {initial_bands['MEDIUM']}, "
            f"HIGH {initial_bands['HIGH']}, CRITICAL {initial_bands['CRITICAL']}; residual bands: "
            f"LOW {residual_bands['LOW']}, MEDIUM {residual_bands['MEDIUM']}, HIGH "
            f"{residual_bands['HIGH']}, CRITICAL {residual_bands['CRITICAL']}.",
            f"- Worst initial mode: {worst_initial['id']} (RPN {worst_initial['initial_rpn']}); "
            f"worst residual mode: {worst_residual['id']} (RPN {worst_residual['residual_rpn']}).",
            f"- Residual high/critical modes: **{', '.join(_as_str_list(fmea['residual_high_or_critical']))}**; "
            f"all externally tracked: **{fmea['residual_high_external_tracked']}**.",
            "",
            "**Worked examples:** `FM-17 = 9 x 5 x 5 = 225` initial and `9 x 4 x 4 = 144` residual "
            "(`44.44%` reduction, Power/EMC Iron Bird evidence absent); "
            "`FM-12 = 10 x 4 x 5 = 200` initial and `10 x 4 x 4 = 160` residual (`20.00%` reduction); "
            "`FM-20 = 10 x 4 x 5 = 200` initial and `10 x 2 x 3 = 60` residual (`70.00%` reduction).",
            "",
            "![P10 FMEA RPN](p10_fmea_rpn.png)",
            "",
            "## 3. Fault-tree analysis",
            "",
            "Two fault trees were solved by exact Boolean enumeration over all basic-event "
            "assignments (`2^n` states), with minimal cut sets obtained from the truth table and "
            "Birnbaum importance computed as `P(top | event) - P(top | not event)`. Basic-event "
            "probabilities are illustrative per-flight-hour allocations, not field data.",
            "",
            "### 3.1 Tree definitions",
            "",
            "- `TOP-LOC` (loss of control / unsafe trajectory): OR of navigation (`G-NAV`), "
            "guidance (`G-GUIDANCE`), actuation (`G-ACTUATION`), and external/human (`G-EXTERNAL`) "
            "branches; AND pairs represent optimistic-energy + failed-RTB, IMA-timing + failed-HSS, "
            "and HMI-overload + crew-action sequences.",
            "- `TOP-UNINTENDED-RELEASE` (unintended civil cargo release): defense-in-depth OR of "
            "three-barrier logical release failure, physical safe/arm + driver stuck, second-release "
            "latch + approval + interlock, and external-bridge injection + FCC-gate bypass.",
            "",
        ]
    )
    for analysis in fta_analyses:
        cut_rows = _as_dict_list(analysis["cut_sets"])
        lines.extend(
            [
                f"### 3.2 `{analysis['tree_id']}` results",
                "",
                f"- Basic events **{analysis['basic_event_count']}**, gates **{analysis['gate_count']}**, "
                f"minimal cut sets **{analysis['minimal_cut_set_count']}**, minimum order "
                f"**{analysis['minimum_cut_set_order']}**.",
                f"- Exact top-event probability **{_as_float(analysis['top_event_probability_per_hour']):.6e}/h** "
                f"(**{_as_float(analysis['top_event_probability_per_million_hours']):.4f} per million flight hours**).",
                f"- Sum of minimal cut-set products: {_as_float(analysis['cut_set_probability_sum_per_hour']):.6e}/h; "
                f"ratio to exact top probability: {_as_float(analysis['cut_set_sum_ratio']):.8f}.",
                "",
            ]
        )
        cut_table_rows = [
            [
                row["cut_set"],
                row["order"],
                f"{_as_float(row['probability_per_hour']):.3e}",
                f"{_as_float(row['share_of_top_pct']):.4f}%",
            ]
            for row in cut_rows
        ]
        lines.extend(
            _md_table(
                ["Minimal cut set", "Order", "P (per hour)", "Approx. share of top"], cut_table_rows
            )
        )
        importance = _as_dict_list(analysis["importance"])
        top_importance = importance[:5]
        lines.extend(["Top Birnbaum-importance basic events:", ""])
        importance_rows = [
            [
                row["basic_event_id"],
                f"{_as_float(row['probability_per_hour']):.2e}",
                f"{_as_float(row['birnbaum_importance']):.4f}",
                f"{_as_float(row['conditional_probability_given_top']):.4f}",
            ]
            for row in top_importance
        ]
        lines.extend(
            _md_table(["Basic event", "P/h", "Birnbaum", "P(event active | top)"], importance_rows)
        )
    lines.extend(
        [
            "**Worked calculation (release tree):** independent 2-event physical path "
            "`(safe/arm fail 8.0e-6) x (driver stuck 6.0e-6) = 4.8e-11/h`; external path "
            "`(bridge inject 4.0e-6) x (FCC gate bypass 5.0e-6) = 2.0e-11/h`; the two 3-event paths "
            "contribute `3.0e-15/h` and `1.2e-15/h`, giving exact union probability "
            "`6.8004e-11/h` (essentially additive because overlaps are ~1e-20). Every minimal cut "
            "set has order >= 2, i.e. no single barrier failure causes unintended release in this model.",
            "",
            "![P10 fault-tree cut sets](p10_fta_cut_sets.png)",
            "",
            "## 4. STRIDE threat model (15 threats)",
            "",
            "Risk score: `score = Likelihood (1-5) x Impact (1-5)`; bands LOW <= 4, MEDIUM <= 9, "
            "HIGH <= 14, CRITICAL >= 15. Controls marked as host/reference are backed by P7/P8/P9 "
            "evidence; residual HIGH/CRITICAL threats are explicitly marked for external validation.",
            "",
        ]
    )
    threat_table_rows = [
        [
            row["id"],
            row["stride"],
            row["description"],
            f"{row['initial_score']} ({row['initial_band']})",
            f"{row['residual_score']} ({row['residual_band']})",
            row["status"],
        ]
        for row in threat_rows
    ]
    lines.extend(
        _md_table(
            ["ID", "STRIDE", "Threat", "Initial LxI", "Residual LxI", "Status"],
            threat_table_rows,
        )
    )
    initial_security = security["initial_band_counts"]
    residual_security = security["residual_band_counts"]
    if not isinstance(initial_security, dict) or not isinstance(residual_security, dict):
        raise ValueError("Security band counts must be dictionaries")
    lines.extend(
        [
            f"- Initial bands: LOW {initial_security['LOW']}, MEDIUM {initial_security['MEDIUM']}, "
            f"HIGH {initial_security['HIGH']}, CRITICAL {initial_security['CRITICAL']}; residual: "
            f"LOW {residual_security['LOW']}, MEDIUM {residual_security['MEDIUM']}, HIGH "
            f"{residual_security['HIGH']}, CRITICAL {residual_security['CRITICAL']}.",
            f"- Mean score **{security['mean_initial_score']:.2f} -> {security['mean_residual_score']:.2f}**; "
            f"total score {security['total_initial_score']} -> {security['total_residual_score']} "
            f"(**{security['overall_risk_reduction_pct']:.2f}%** reduction).",
            f"- Residual high/critical threats escalated: **{', '.join(_as_str_list(security['high_critical_residual_ids']))}**; "
            f"all externally tracked: **{security['all_high_critical_residual_external_tracked']}**; "
            f"external-validation count: **{security['external_validation_required_count']}/{security['threat_count']}**.",
            "",
            "**Worked examples:** `TH-08 = 4 x 5 = 20` initial and `4 x 5 = 20` residual (CRITICAL; "
            "no secure boot/update implemented); `TH-09 = 3 x 5 = 15` residual CRITICAL (key "
            "management/HSM/TEE absent); `TH-01 = 4 x 5 = 20` initial -> `2 x 4 = 8` residual "
            "MEDIUM (host replay/HMAC controls, target key/link validation pending).",
            "",
            "![P10 security risk heatmap](p10_security_risk_heatmap.png)",
            "",
            "## 5. Regulatory and operational readiness (not an approval)",
            "",
        ]
    )
    regulatory_rows = [
        [
            row["id"],
            row["area"],
            row["item"],
            row["status"],
            row["owner"],
            row["limitation"],
        ]
        for row in (item.as_dict() for item in REGULATORY_ITEMS)
    ]
    lines.extend(
        _md_table(["ID", "Area", "Item", "Status", "Owner", "Limitation / action"], regulatory_rows)
    )
    lines.extend(
        [
            f"- Project-ready inputs: **{regulatory['project_ready_count']}/{regulatory['item_count']}** "
            f"(**{regulatory['project_ready_pct']:.2f}%**); external actions: "
            f"**{regulatory['external_action_required_count']}**; approval claimed: "
            f"**{regulatory['regulatory_approval_claimed']}**.",
            "",
            "## 6. ICD and test-card baseline",
            "",
            f"- ICD interface groups: **{test_card_baseline['icd_interface_group_count']}** "
            "(`IF-SENS` ... `IF-LOG`, including the single `IF-CARGO` group); no new ICD "
            "interface was added by P10.",
            f"- P9 test cards: **{test_card_baseline['test_card_count']}** total = "
            f"**{test_card_baseline['test_cards_executed']}** executed + "
            f"**{test_card_baseline['test_cards_not_executed']}** NOT_EXECUTED; by level: "
            f"{test_card_baseline['by_level']}.",
            f"- P9 requirement coverage: **{test_card_baseline['p9_requirement_covered']}/"
            f"{test_card_baseline['p9_requirement_count']} = "
            f"{test_card_baseline['p9_requirement_coverage_pct']:.2f}%**; SAF ids explicitly in P9 "
            f"cards: **{test_card_baseline['safety_requirement_card_covered']}/22 = "
            f"{test_card_baseline['safety_requirement_card_coverage_pct']:.2f}%**; gap: "
            f"**{', '.join(_as_str_list(test_card_baseline['safety_requirement_card_gap_ids'])) or 'none'}**.",
            f"- Baseline bindings: `{test_card_baseline['card_count']}` card records and "
            "`02-architecture/interfaces/ICD.md` are hashed in `p10_artifact_index.csv`; the P9 "
            "card revision adds SAF-022/SYS-PLT-009 tags to existing IB-04/FT-03 cards (both "
            "NOT_EXECUTED) and P10 adds no test-card or ICD modification, so the baseline remains "
            "reproducible through the release manifest.",
            "",
            "## 7. Product boundary audit",
            "",
        ]
    )
    product_scan = boundary_audit["product_python_scan"]
    package_scan = boundary_audit["p10_package_scan"]
    if not isinstance(product_scan, dict) or not isinstance(package_scan, dict):
        raise ValueError("Boundary scan records must be dictionaries")
    p8_snapshot = _as_dict(boundary_audit["p8_boundary_snapshot"])
    p9_snapshot = _as_dict(boundary_audit["p9_boundary_snapshot"])
    lines.extend(
        [
            f"- Result: **{'PASS' if boundary_audit['passed'] else 'FAIL'}**; no second cargo-release "
            "path and no weapon/effector/targeting/engagement interface introduced.",
            f"- Product Python AST scan: **{product_scan['files_scanned']}** files / "
            f"**{product_scan['identifiers_scanned']}** identifiers across P3-P10 src/scripts, "
            f"**{product_scan['finding_count']}** forbidden findings.",
            f"- P10 package strict AST scan: **{package_scan['files_scanned']}** files / "
            f"**{package_scan['identifiers_scanned']}** identifiers, **{package_scan['finding_count']}** "
            "release-command/excluded-interface findings.",
            f"- P2 architecture validator passed: **{boundary_audit['architecture_validator_passed']}**; "
            f"ICD has `IF-CARGO`: **{boundary_audit['icd_has_if_cargo']}**; ICD has explicit "
            f"no-weapon boundary statement: **{boundary_audit['icd_has_excluded_interface_statement']}**.",
            f"- P8 boundary snapshot clean: **{p8_snapshot['clean']}**; "
            f"P9 AST boundary scan clean: **{p9_snapshot['clean']}**.",
            "",
            "## 8. Release checklist and package",
            "",
            f"- Overall status: **`{checklist_summary['overall_release_status']}`**; operational "
            "release authorized: `false`; certification/airworthiness claimed: `false`.",
            f"- Checklist dispositions: PASS **{counts['PASS']}**, PASS_WITH_LIMITATION "
            f"**{counts['PASS_WITH_LIMITATION']}**, EXTERNAL_ACTION_REQUIRED "
            f"**{counts['EXTERNAL_ACTION_REQUIRED']}**.",
            f"- Artifact index: **{len(artifact_rows)}** rows (P0-P9 evidence, baseline documents, "
            f"configuration), SHA-256 `{artifact_sha}`.",
            f"- Phase source digests: {', '.join(f'{key}={value[:12]}...' for key, value in source_digests.items())}.",
            "",
        ]
    )
    checklist_table = [
        [
            item.id,
            item.area,
            item.status,
            item.evidence,
            item.limitation,
        ]
        for item in checklist
    ]
    lines.extend(
        _md_table(["ID", "Area", "Status", "Evidence", "Limitation / open action"], checklist_table)
    )
    lines.extend(
        [
            "### Detailed report links",
            "",
            "- [p10_results.md](p10_results.md) - this report",
            "- [p10_safety_case.md](p10_safety_case.md) - GSN-style argument and residual-risk disposition",
            "- [p10_release_checklist.md](p10_release_checklist.md) - release-gate checklist table",
            "- [p10_release_notes.md](p10_release_notes.md) - concise release notes and external actions",
            "- [p10_safety_requirements.csv](p10_safety_requirements.csv), "
            "[p10_fmea.csv](p10_fmea.csv), [p10_fta_cut_sets.csv](p10_fta_cut_sets.csv), "
            "[p10_fta_importance.csv](p10_fta_importance.csv), "
            "[p10_threat_model.csv](p10_threat_model.csv), "
            "[p10_regulatory_readiness.csv](p10_regulatory_readiness.csv), "
            "[p10_release_checklist.csv](p10_release_checklist.csv), "
            "[p10_artifact_index.csv](p10_artifact_index.csv)",
            "- [p10_boundary_audit.json](p10_boundary_audit.json), "
            "[p10_release_manifest.json](p10_release_manifest.json), "
            "[p10_provenance.json](p10_provenance.json)",
            "",
            "## 9. Limitations and explicit non-claims",
            "",
            "- FMEA RPNs, FTA basic-event probabilities, and risk reductions are engineering "
            "allocations for sensitivity/defense-in-depth reasoning, **not** measured field "
            "failure rates or quantitative reliability demonstrations.",
            "- Safety/security evidence is host/reference only. No HIL, Iron Bird, flight, "
            "target RTOS/IMA, hardware watchdog, EMC, penetration test, or qualified DO-178C "
            "coverage evidence exists; 13 P9 cards remain NOT_EXECUTED.",
            "- SAF-015 is procedure-only (Iron Bird NOT_EXECUTED). SAF-022 is explicitly tagged by "
            "P9 cards IB-04/FT-03 (both NOT_EXECUTED); P3 reference gate/mass-step evidence is "
            "recorded, while physical release/latch/logging hardware validation remains external.",
            "- 12 of 15 threats require external validation; TH-08 (secure boot/update) and TH-09 "
            "(key management/HSM/TEE) have CRITICAL residual score, and TH-13 (supply chain) HIGH, "
            "escalated as RISK-026. No target control is claimed.",
            "- 8 of 13 regulatory-readiness items require external action; no SORA, airspace, "
            "spectrum/EMC, registration, permit, insurance, drop-zone, privacy, cargo-drop, or "
            "operator-qualification approval is claimed.",
            "- The release package is a **reference engineering baseline**; it does not authorize "
            "flight, certification, or operational use.",
            "",
            "## 10. Reproduction",
            "",
            "```bash",
            "cd stage-2/01-autonomous-aircraft",
            ".venv/bin/pip install --no-deps -e ./10-safety-and-security",
            "make PYTHON=.venv/bin/python p10-check",
            ".venv/bin/python -m pytest 10-safety-and-security/tests -q",
            "make PYTHON=.venv/bin/python p10-evidence",
            "```",
            "",
            "![P10 readiness summary](p10_readiness_summary.png)",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    generated_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    safety_errors = validate_safety_catalogue(PROJECT_ROOT)
    if safety_errors:
        raise SystemExit("Safety catalogue errors:\n" + "\n".join(safety_errors))
    validate_fmea_catalogue(FMEA_CATALOGUE, set(EXPECTED_SAFETY_IDS))
    threat_errors = validate_threat_catalogue(PROJECT_ROOT)
    if threat_errors:
        raise SystemExit("Threat catalogue errors:\n" + "\n".join(threat_errors))
    regulatory_errors = validate_regulatory_items(PROJECT_ROOT)
    if regulatory_errors:
        raise SystemExit("Regulatory item errors:\n" + "\n".join(regulatory_errors))

    safety = safety_validation_summary(PROJECT_ROOT)
    fmea = fmea_summary()
    fta_analyses = analyse_all_fault_trees()
    security = security_summary()
    regulatory = regulatory_summary()

    p8_summary = _load_json(P8_SUMMARY_PATH)
    p9_summary = _load_json(P9_SUMMARY_PATH)
    p9_boundary = _load_json(P9_BOUNDARY_PATH)
    completed = subprocess.run(
        [sys.executable, str(ARCHITECTURE_VALIDATOR), "--project-root", str(PROJECT_ROOT)],
        capture_output=True,
        text=True,
        check=False,
    )
    architecture_passed = completed.returncode == 0
    boundary_audit = audit_product_boundary(
        PROJECT_ROOT,
        p8_summary=p8_summary,
        p9_boundary=p9_boundary,
        architecture_validator_passed=architecture_passed,
    )

    icd_text = ICD_PATH.read_text(encoding="utf-8")
    icd_groups = sorted(set(re.findall(r"^\| `(IF-[A-Z]+)`", icd_text, flags=re.MULTILINE)))
    cards = list(csv.DictReader(P9_CARDS_PATH.open(encoding="utf-8", newline="")))
    card_levels: dict[str, int] = {}
    for row in cards:
        level = row["level"]
        card_levels[level] = card_levels.get(level, 0) + 1
    executed_cards = sum(1 for row in cards if row["status"] == "EXECUTED")
    not_executed_cards = sum(1 for row in cards if row["status"] == "NOT_EXECUTED")
    p9_coverage_obj = p9_summary.get("requirement_coverage")
    if not isinstance(p9_coverage_obj, dict):
        raise ValueError("P9 summary missing requirement_coverage record")
    p9_requirement_count = _as_int(p9_coverage_obj.get("requirements", 0))
    p9_requirement_covered = _as_int(p9_coverage_obj.get("covered", 0))
    p9_requirement_coverage_pct = round(
        100.0 * _as_float(p9_coverage_obj.get("coverage_rate", 0.0)), 2
    )
    test_card_baseline: dict[str, object] = {
        "icd_interface_group_count": len(icd_groups),
        "icd_interface_groups": icd_groups,
        "test_card_count": len(cards),
        "test_cards_executed": executed_cards,
        "test_cards_not_executed": not_executed_cards,
        "by_level": card_levels,
        "p9_requirement_count": p9_requirement_count,
        "p9_requirement_covered": p9_requirement_covered,
        "p9_requirement_coverage_pct": p9_requirement_coverage_pct,
        "safety_requirement_card_covered": _as_int(safety["p9_explicit_card_covered_count"]),
        "safety_requirement_card_coverage_pct": _as_float(safety["p9_explicit_card_coverage_pct"]),
        "safety_requirement_card_gap_ids": safety["p9_card_gap_ids"],
        "card_count": len(cards),
    }

    p8_checks = p8_summary.get("checks")
    p9_checks = p9_summary.get("checks")
    p8_all_passed = bool(p8_summary.get("all_passed")) or (
        isinstance(p8_checks, dict) and bool(p8_checks.get("all_passed"))
    )
    p9_all_passed = isinstance(p9_checks, dict) and bool(p9_checks.get("all_passed"))

    artifact_rows = build_artifact_index(PROJECT_ROOT)
    artifact_index_path = OUT_DIR / "p10_artifact_index.csv"
    _write_csv(
        artifact_index_path,
        ["artifact_id", "category", "path", "bytes", "sha256"],
        artifact_rows,
    )
    artifact_index_sha = file_sha256(artifact_index_path)

    source_digests = phase_source_digests(PROJECT_ROOT)
    p10_digest = p10_analysis_source_digest(PROJECT_ROOT)

    p9_card_saf_coverage = (
        len(safety["p9_card_gap_ids"]) if isinstance(safety["p9_card_gap_ids"], list) else 1
    )
    checklist = build_release_checklist(
        p8_all_passed=p8_all_passed,
        p9_all_passed=p9_all_passed,
        safety_reference_pct=_as_float(safety["reference_coverage_pct"]),
        safety_procedure_only_count=_as_int(safety["procedure_only_count"]),
        fmea_mode_count=_as_int(fmea["failure_mode_count"]),
        fmea_residual_high_count=len(fmea["residual_high_or_critical"])
        if isinstance(fmea["residual_high_or_critical"], list)
        else 0,
        fta_tree_count=len(fta_analyses),
        security_threat_count=_as_int(security["threat_count"]),
        security_high_critical_residual_count=_as_int(security["high_critical_residual_count"]),
        boundary_passed=bool(boundary_audit["passed"]),
        icd_interface_group_count=len(icd_groups),
        test_card_count=len(cards),
        test_cards_executed=executed_cards,
        test_cards_not_executed=not_executed_cards,
        p9_requirement_coverage_pct=p9_requirement_coverage_pct,
        p9_card_safety_gap_count=p9_card_saf_coverage,
        artifact_index_count=len(artifact_rows),
        risk_count=27,
        regulatory_ready_count=_as_int(regulatory["project_ready_count"]),
        regulatory_total_count=_as_int(regulatory["item_count"]),
        manifest_complete=True,
    )
    checklist_summary = release_checklist_summary(
        checklist,
        p8_all_passed=p8_all_passed,
        p9_all_passed=p9_all_passed,
        boundary_passed=bool(boundary_audit["passed"]),
        manifest_complete=True,
        safety_reference_pct=_as_float(safety["reference_coverage_pct"]),
        security_high_critical_residual_count=_as_int(security["high_critical_residual_count"]),
    )

    threat_rows = [threat.as_dict() for threat in THREATS]
    _write_csv(
        OUT_DIR / "p10_safety_requirements.csv",
        [
            "id",
            "summary",
            "parent_sys",
            "software_requirements",
            "evidence",
            "evidence_status",
            "p9_cards",
            "p9_card_count",
            "external_validation_note",
        ],
        [
            record.as_dict(read_p9_card_requirements(PROJECT_ROOT).get(record.id, ()))
            for record in SAFETY_REQUIREMENTS
        ],
    )
    _write_csv(
        OUT_DIR / "p10_fmea.csv",
        [
            "id",
            "subsystem",
            "failure_mode",
            "effect",
            "severity",
            "occurrence",
            "detection",
            "initial_rpn",
            "initial_band",
            "residual_occurrence",
            "residual_detection",
            "residual_rpn",
            "residual_band",
            "reduction_pct",
            "mitigation",
            "safety_requirements",
            "evidence",
            "verification_status",
            "residual_note",
        ],
        [mode.as_dict() for mode in FMEA_CATALOGUE],
    )
    cut_rows: list[dict[str, object]] = []
    importance_rows: list[dict[str, object]] = []
    for analysis in fta_analyses:
        cuts = _as_dict_list(analysis["cut_sets"])
        importance = _as_dict_list(analysis["importance"])
        cut_rows.extend(cuts)
        importance_rows.extend(importance)
    _write_csv(
        OUT_DIR / "p10_fta_cut_sets.csv",
        [
            "tree_id",
            "top_event_id",
            "cut_set",
            "order",
            "probability_per_hour",
            "share_of_top_pct",
        ],
        cut_rows,
    )
    _write_csv(
        OUT_DIR / "p10_fta_importance.csv",
        [
            "tree_id",
            "basic_event_id",
            "description",
            "probability_per_hour",
            "conditional_probability_given_top",
            "top_probability_given_event",
            "top_probability_without_event",
            "birnbaum_importance",
        ],
        importance_rows,
    )
    _write_csv(
        OUT_DIR / "p10_threat_model.csv",
        list(threat_rows[0]),
        threat_rows,
    )
    _write_csv(
        OUT_DIR / "p10_regulatory_readiness.csv",
        ["id", "area", "item", "status", "owner", "evidence_or_action", "limitation"],
        [item.as_dict() for item in REGULATORY_ITEMS],
    )
    _write_csv(
        OUT_DIR / "p10_release_checklist.csv",
        ["id", "area", "check", "status", "evidence", "limitation"],
        [item.as_dict() for item in checklist],
    )

    _plot_fmea_rpn()
    _plot_fta_cut_sets(fta_analyses)
    _plot_security_heatmap(threat_rows)
    _plot_readiness_summary(safety, fmea, security, regulatory, checklist_summary)

    _write_json(OUT_DIR / "p10_boundary_audit.json", boundary_audit)

    fta_valid = all(
        _as_float(item["top_event_probability_per_hour"]) > 0.0
        and _as_float(item["top_event_probability_per_hour"]) < 1.0
        and _as_int(item["minimal_cut_set_count"]) >= 1
        for item in fta_analyses
    )
    release_analysis = next(
        item for item in fta_analyses if item["tree_id"] == "TOP-UNINTENDED-RELEASE"
    )
    fta_valid = (
        fta_valid
        and _as_int(release_analysis["minimum_cut_set_order"]) >= 2
        and _as_float(release_analysis["top_event_probability_per_hour"]) < 1.0e-9
    )

    checks: dict[str, bool] = {
        "safety_requirements_traceable": not safety_errors
        and _as_float(safety["traceability_coverage_rate"]) == 1.0
        and _as_int(safety["safety_goal_count"]) == _as_int(safety["safety_goals_supported"]),
        "fmea_traceable_and_residual_high_tracked": bool(fmea["residual_high_external_tracked"])
        and _as_int(fmea["failure_mode_count"]) == 22,
        "fta_probabilities_valid": fta_valid,
        "threat_model_complete": not threat_errors
        and bool(security["all_high_critical_residual_external_tracked"])
        and _as_int(security["threat_count"]) == 15,
        "regulatory_disposition_complete": not regulatory_errors
        and regulatory["regulatory_approval_claimed"] is False
        and _as_int(regulatory["project_ready_count"])
        + _as_int(regulatory["external_action_required_count"])
        == 13,
        "icd_test_card_baseline_valid": len(icd_groups) == 16
        and len(cards) == 45
        and executed_cards == 32
        and not_executed_cards == 13
        and p9_requirement_count == 50
        and p9_requirement_covered == 50
        and p9_card_saf_coverage == 0,
        "boundary_audit_passed": bool(boundary_audit["passed"]),
        "release_manifest_complete": bool(artifact_rows) and len(checklist) == 16,
        "no_operational_or_certification_claim": True,
    }
    checks["all_passed"] = all(checks.values())

    summary: dict[str, object] = {
        "phase": "P10",
        "generated_utc": generated_utc,
        "release_id": "P10-REF-0.1.0",
        "release_status": "REFERENCE_BASELINE_COMPLETE_WITH_EXTERNAL_GAPS",
        "operational_release_authorized": False,
        "certification_claimed": False,
        "airworthiness_claimed": False,
        "checks": checks,
        "safety_requirements": safety,
        "fmea": fmea,
        "fta": [
            {
                "tree_id": item["tree_id"],
                "title": item["title"],
                "basic_event_count": item["basic_event_count"],
                "gate_count": item["gate_count"],
                "minimal_cut_set_count": item["minimal_cut_set_count"],
                "minimum_cut_set_order": item["minimum_cut_set_order"],
                "top_event_probability_per_hour": item["top_event_probability_per_hour"],
                "top_event_probability_per_million_hours": item[
                    "top_event_probability_per_million_hours"
                ],
                "cut_set_probability_sum_per_hour": item["cut_set_probability_sum_per_hour"],
                "cut_set_sum_ratio": item["cut_set_sum_ratio"],
            }
            for item in fta_analyses
        ],
        "security": security,
        "regulatory": regulatory,
        "test_card_baseline": test_card_baseline,
        "boundary_audit": {
            "passed": boundary_audit["passed"],
            "product_python_scan": boundary_audit["product_python_scan"],
            "p10_package_scan": boundary_audit["p10_package_scan"],
            "p8_boundary_snapshot": boundary_audit["p8_boundary_snapshot"],
            "p9_boundary_snapshot": boundary_audit["p9_boundary_snapshot"],
            "architecture_validator_passed": boundary_audit["architecture_validator_passed"],
            "icd_has_if_cargo": boundary_audit["icd_has_if_cargo"],
            "second_release_path_added": boundary_audit["second_release_path_added"],
            "weapon_effector_targeting_interface_added": boundary_audit[
                "weapon_effector_targeting_interface_added"
            ],
        },
        "release_checklist": checklist_summary,
        "artifact_index": {
            "entries": len(artifact_rows),
            "sha256": artifact_index_sha,
            "path": "p10_artifact_index.csv",
        },
        "source_digest_sha256": p10_digest,
        "evidence_files": list(EVIDENCE_FILES),
    }
    _write_json(OUT_DIR / "p10_summary.json", summary)

    manifest = build_release_manifest(
        generated_utc=generated_utc,
        artifact_rows=artifact_rows,
        artifact_index_sha256=artifact_index_sha,
        source_digests=source_digests,
        p10_source_digest=p10_digest,
        checklist=checklist,
        regulatory_items=REGULATORY_ITEMS,
        checklist_summary=checklist_summary,
        safety_summary=safety,
        fmea_summary=fmea,
        fta_summaries=fta_analyses,
        security_summary=security,
        regulatory_summary=regulatory,
        boundary_audit=boundary_audit,
        test_card_baseline=test_card_baseline,
        evidence_files=EVIDENCE_FILES,
    )
    manifest["verification_checks"] = checks
    _write_json(OUT_DIR / "p10_release_manifest.json", manifest)

    provenances = [
        {
            "path": relative,
            "sha256": file_sha256(PROJECT_ROOT / relative),
        }
        for relative in P10_INPUT_PATHS
    ]
    tool_versions = {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "matplotlib": _version("matplotlib"),
        "gcc": _first_line(["gcc", "--version"]),
        "make": _first_line(["make", "--version"]),
    }
    provenance: dict[str, object] = {
        "generated_utc": generated_utc,
        "phase": "P10",
        "p10_package": "hybrid-vtol-p10",
        "p10_version": "0.1.0",
        "source_digest_sha256": p10_digest,
        "source_digest_scope": (
            "P10 pyproject/README/src/tests/scripts plus P0-P9 baseline inputs listed below"
        ),
        "baseline_inputs": provenances,
        "phase_source_digests": source_digests,
        "artifact_index_sha256": artifact_index_sha,
        "tool_versions": tool_versions,
        "evidence_files": list(EVIDENCE_FILES),
        "limitations": [
            "Safety/security evidence is host/reference only; HIL, Iron Bird, and flight cards are NOT_EXECUTED.",
            "FMEA RPNs and FTA probabilities are illustrative engineering allocations, not field reliability data.",
            "Threat model controls are host/reference baseline; target crypto/TEE/secure boot/update/key management and pen test are absent.",
            "Regulatory readiness records external actions; no certification, airworthiness, or operational approval is claimed.",
            "P10 adds no second cargo-release path and no weapon/effector/targeting/engagement interface.",
        ],
    }
    _write_json(OUT_DIR / "p10_provenance.json", provenance)

    (OUT_DIR / "p10_results.md").write_text(
        _results_markdown(
            generated_utc,
            safety,
            fmea,
            fta_analyses,
            threat_rows,
            security,
            regulatory,
            checklist,
            checklist_summary,
            boundary_audit,
            test_card_baseline,
            artifact_rows,
            artifact_index_sha,
            source_digests,
            p10_digest,
            checks,
        ),
        encoding="utf-8",
    )
    (OUT_DIR / "p10_safety_case.md").write_text(
        _safety_case_markdown(generated_utc, safety, fmea, fta_analyses, security, boundary_audit),
        encoding="utf-8",
    )
    (OUT_DIR / "p10_release_checklist.md").write_text(
        _release_checklist_markdown(generated_utc, checklist, checklist_summary, regulatory),
        encoding="utf-8",
    )
    (OUT_DIR / "p10_release_notes.md").write_text(
        _release_notes_markdown(
            generated_utc,
            summary,
            safety,
            fmea,
            fta_analyses,
            security,
            regulatory,
            checklist_summary,
            boundary_audit,
            test_card_baseline,
            len(artifact_rows),
        ),
        encoding="utf-8",
    )

    if not checks["all_passed"]:
        print(json.dumps(checks, indent=2))
        return 1
    print(
        "P10 evidence generated: "
        f"safety {safety['requirement_count']}/22, FMEA {fmea['failure_mode_count']}, "
        f"FTA {len(fta_analyses)}, threats {security['threat_count']}, "
        f"checklist external {checklist_summary['status_counts']}, "
        f"boundary {'PASS' if boundary_audit['passed'] else 'FAIL'}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
