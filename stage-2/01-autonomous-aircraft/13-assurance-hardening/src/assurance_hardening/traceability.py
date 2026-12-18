"""End-to-end SYS/SWR/SAF traceability audit for the P0-P10 baseline."""

from __future__ import annotations

import csv
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from .links import IMPLEMENTATION_LINKS, REGISTERED_VERIFICATION_LINKS

MATRIX_COLUMNS = (
    "sys_id",
    "domain",
    "requirement_summary",
    "software_requirements",
    "safety_requirements",
    "planned_verification",
    "status",
)

_ID_PATTERNS: dict[str, re.Pattern[str]] = {
    "SYS": re.compile(r"^SYS-[A-Z]+-\d{3}$"),
    "SWR": re.compile(r"^SWR-[A-Z]+-\d{3}$"),
    "SAF": re.compile(r"^SAF-\d{3}$"),
}


@dataclass(frozen=True)
class RequirementDef:
    identifier: str
    kind: str
    summary: str
    parents: tuple[str, ...]
    verification_methods: tuple[str, ...]


def _split_tokens(value: str, separators: str) -> tuple[str, ...]:
    cleaned = value.replace("—", "")
    pattern = "[" + re.escape(separators) + "]"
    return tuple(token.strip() for token in re.split(pattern, cleaned) if token.strip())


def parse_requirement_table(doc: str, kind: str) -> dict[str, RequirementDef]:
    """Parse SYS/SWR/SAF markdown definition tables into typed records."""

    pattern = _ID_PATTERNS[kind]
    expected_cells = 3 if kind == "SYS" else 4
    records: dict[str, RequirementDef] = {}
    for line in doc.splitlines():
        if not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) < expected_cells or pattern.fullmatch(cells[0]) is None:
            continue
        if len(cells) != expected_cells:
            raise ValueError(f"Unexpected column count for {cells[0]}: {len(cells)}")
        if kind == "SYS":
            summary = cells[1]
            parents: tuple[str, ...] = ()
            verification = cells[2]
        else:
            summary = cells[1]
            parents = tuple(
                token.strip() for token in cells[2].replace("—", "").split(",") if token.strip()
            )
            verification = cells[3]
        records[cells[0]] = RequirementDef(
            identifier=cells[0],
            kind=kind,
            summary=summary,
            parents=parents,
            verification_methods=_split_tokens(verification, ","),
        )
    return records


def _read_csv_rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return [dict(row) for row in csv.DictReader(handle)]


def read_p9_cards(project_root: Path) -> list[dict[str, str]]:
    """Read the P9 test-card baseline CSV."""

    return _read_csv_rows(project_root / "12-results-and-evidence" / "p9" / "p9_test_cards.csv")


def read_p10_safety_rows(project_root: Path) -> list[dict[str, str]]:
    """Read the P10 safety-requirement evidence CSV."""

    return _read_csv_rows(
        project_root / "12-results-and-evidence" / "p10" / "p10_safety_requirements.csv"
    )


def _card_map(
    cards: Sequence[Mapping[str, str]],
) -> dict[str, list[tuple[str, str]]]:
    mapping: dict[str, list[tuple[str, str]]] = {}
    for card in cards:
        card_id = str(card.get("test_id", ""))
        status = str(card.get("status", ""))
        for requirement in _split_tokens(str(card.get("requirements", "")), ";"):
            mapping.setdefault(requirement, []).append((card_id, status))
    for entries in mapping.values():
        entries.sort()
    return mapping


def _card_counts(entries: Sequence[tuple[str, str]]) -> tuple[int, int]:
    executed = sum(1 for _, status in entries if status == "EXECUTED")
    not_executed = sum(1 for _, status in entries if status == "NOT_EXECUTED")
    return executed, not_executed


def evaluate_coverage(
    sys_defs: Mapping[str, RequirementDef],
    swr_defs: Mapping[str, RequirementDef],
    saf_defs: Mapping[str, RequirementDef],
    matrix_rows: Sequence[Mapping[str, str]],
    cards: Sequence[Mapping[str, str]],
    p10_rows: Sequence[Mapping[str, str]],
    *,
    implementation_links: Mapping[str, Sequence[str]] | None = None,
    registered_links: Mapping[str, Sequence[str]] | None = None,
    link_exists: Callable[[str], bool] | None = None,
) -> dict[str, object]:
    """Evaluate traceability coverage and document/matrix consistency."""

    impl_links = implementation_links if implementation_links is not None else IMPLEMENTATION_LINKS
    reg_links = registered_links if registered_links is not None else REGISTERED_VERIFICATION_LINKS

    issues: list[dict[str, str]] = []
    gaps: list[dict[str, str]] = []

    def add_issue(issue_kind: str, requirement_id: str, detail: str) -> None:
        issues.append(
            {
                "kind": issue_kind,
                "requirement_id": requirement_id,
                "detail": detail,
            }
        )

    def add_gap(gap_kind: str, requirement_id: str, detail: str) -> None:
        gaps.append(
            {
                "requirement_id": requirement_id,
                "gap_type": gap_kind,
                "detail": detail,
            }
        )

    if matrix_rows:
        actual_columns = set(matrix_rows[0])
        expected_columns = set(MATRIX_COLUMNS)
        if actual_columns != expected_columns:
            add_issue(
                "MATRIX_COLUMNS",
                "*",
                f"unexpected traceability matrix columns: {sorted(actual_columns)}",
            )

    matrix_ids = [str(row.get("sys_id", "")) for row in matrix_rows]
    if len(matrix_ids) != len(set(matrix_ids)):
        add_issue("MATRIX_DUPLICATE_SYS", "*", "duplicate SYS rows in traceability matrix")
    for matrix_id in sorted(set(matrix_ids) - set(sys_defs)):
        add_issue("MATRIX_UNKNOWN_SYS", matrix_id, "matrix references undefined SYS id")
    for sys_id in sorted(set(sys_defs) - set(matrix_ids)):
        add_issue("MATRIX_MISSING_SYS", sys_id, "SYS definition missing from traceability matrix")

    matrix_swr_by_sys: dict[str, set[str]] = {}
    matrix_saf_by_sys: dict[str, set[str]] = {}
    matrix_sys_by_swr: dict[str, set[str]] = {}
    matrix_sys_by_saf: dict[str, set[str]] = {}
    for row in matrix_rows:
        sys_id = str(row.get("sys_id", ""))
        swrs = _split_tokens(str(row.get("software_requirements", "")), ";")
        safs = _split_tokens(str(row.get("safety_requirements", "")), ";")
        matrix_swr_by_sys[sys_id] = set(swrs)
        matrix_saf_by_sys[sys_id] = set(safs)
        for swr in swrs:
            matrix_sys_by_swr.setdefault(swr, set()).add(sys_id)
            if swr not in swr_defs:
                add_issue(
                    "MATRIX_UNKNOWN_SWR", swr, f"matrix row {sys_id} references undefined SWR"
                )
        for saf in safs:
            matrix_sys_by_saf.setdefault(saf, set()).add(sys_id)
            if saf not in saf_defs:
                add_issue(
                    "MATRIX_UNKNOWN_SAF", saf, f"matrix row {sys_id} references undefined SAF"
                )

    for swr_id, swr_def in sorted(swr_defs.items()):
        parents = set(swr_def.parents)
        matrix_parents = matrix_sys_by_swr.get(swr_id, set())
        unknown = sorted(parents - set(sys_defs))
        if unknown:
            add_issue("UNKNOWN_PARENT_SYS", swr_id, f"undefined parent SYS ids: {unknown}")
        if parents != matrix_parents:
            add_issue(
                "DOC_MATRIX_MISMATCH",
                swr_id,
                f"doc-only={sorted(parents - matrix_parents)} "
                f"matrix-only={sorted(matrix_parents - parents)}",
            )
    for saf_id, saf_def in sorted(saf_defs.items()):
        parents = set(saf_def.parents)
        matrix_parents = matrix_sys_by_saf.get(saf_id, set())
        unknown = sorted(parents - set(sys_defs))
        if unknown:
            add_issue("UNKNOWN_PARENT_SYS", saf_id, f"undefined parent SYS ids: {unknown}")
        if parents != matrix_parents:
            add_issue(
                "DOC_MATRIX_MISMATCH",
                saf_id,
                f"doc-only={sorted(parents - matrix_parents)} "
                f"matrix-only={sorted(matrix_parents - parents)}",
            )

    cards_by_req = _card_map(cards)
    p10_by_saf: dict[str, dict[str, str]] = {str(row.get("id", "")): dict(row) for row in p10_rows}
    for saf_id in sorted(saf_defs):
        p10_row = p10_by_saf.get(saf_id)
        if p10_row is None:
            add_gap("MISSING_P10_RECORD", saf_id, "SAF id missing from P10 safety requirements CSV")
            continue
        expected_cards = {card_id for card_id, _ in cards_by_req.get(saf_id, [])}
        p10_cards = set(_split_tokens(str(p10_row.get("p9_cards", "")), ";"))
        if expected_cards != p10_cards:
            add_issue(
                "P10_CARD_MISMATCH",
                saf_id,
                f"P10 p9_cards={sorted(p10_cards)} vs current P9 cards={sorted(expected_cards)}",
            )
        evidence_paths = _split_tokens(str(p10_row.get("evidence", "")), ";")
        if not evidence_paths:
            add_gap("MISSING_P10_EVIDENCE", saf_id, "P10 safety requirement has no evidence path")
        elif link_exists is not None:
            missing = [path for path in evidence_paths if not link_exists(path)]
            if missing:
                add_gap(
                    "MISSING_P10_EVIDENCE",
                    saf_id,
                    f"missing P10 evidence paths: {missing}",
                )

    for saf_id in sorted(set(p10_by_saf) - set(saf_defs)):
        add_issue("P10_UNKNOWN_SAF", saf_id, "P10 CSV contains an unknown SAF id")

    swr_rows: list[dict[str, str]] = []
    swr_covered_ids: set[str] = set()
    swr_status: dict[str, str] = {}
    for swr_id in sorted(swr_defs):
        swr_def = swr_defs[swr_id]
        card_entries = cards_by_req.get(swr_id, [])
        executed, not_executed = _card_counts(card_entries)
        card_ids = [card_id for card_id, _ in card_entries]
        registered = tuple(reg_links.get(swr_id, ()))
        implementation = tuple(impl_links.get(swr_id, ()))

        for path in implementation:
            if link_exists is not None and not link_exists(path):
                add_issue("MISSING_IMPLEMENTATION_PATH", swr_id, f"path not found: {path}")
                add_gap("MISSING_IMPLEMENTATION_PATH", swr_id, f"path not found: {path}")
        if not implementation:
            add_gap("MISSING_IMPLEMENTATION_LINK", swr_id, "no implementation artifact registered")
        for path in registered:
            if link_exists is not None and not link_exists(path):
                add_issue("MISSING_VERIFICATION_PATH", swr_id, f"path not found: {path}")
                add_gap("MISSING_VERIFICATION_PATH", swr_id, f"path not found: {path}")

        if executed > 0:
            status = "CARD_EXECUTED"
            basis = "P9_CARD_EXECUTED"
        elif registered:
            status = "REGISTERED_TEST_OR_EVIDENCE"
            basis = "REGISTERED_VERIFICATION"
            if card_ids:
                basis += "+P9_CARD_NOT_EXECUTED"
        elif card_ids:
            status = "CARD_NOT_EXECUTED_ONLY"
            basis = "P9_CARD_NOT_EXECUTED"
        else:
            status = "UNCOVERED"
            basis = ""
            add_gap("UNCOVERED_VERIFICATION", swr_id, "no P9 card or registered verification link")

        if status != "UNCOVERED":
            swr_covered_ids.add(swr_id)
        swr_status[swr_id] = status
        swr_rows.append(
            {
                "kind": "SWR",
                "requirement_id": swr_id,
                "parent_sys": "; ".join(swr_def.parents),
                "matrix_sys": "; ".join(sorted(matrix_sys_by_swr.get(swr_id, set()))),
                "p9_card_ids": "; ".join(card_ids),
                "p9_executed_card_count": str(executed),
                "p9_not_executed_card_count": str(not_executed),
                "registered_verification": "; ".join(registered),
                "implementation_paths": "; ".join(implementation),
                "verification_status": status,
                "coverage_basis": basis,
                "notes": "verification methods: " + ", ".join(swr_def.verification_methods),
            }
        )

    sys_rows: list[dict[str, str]] = []
    for sys_id in sorted(sys_defs):
        card_entries = cards_by_req.get(sys_id, [])
        executed, not_executed = _card_counts(card_entries)
        card_ids = [card_id for card_id, _ in card_entries]
        linked_swrs = sorted(matrix_swr_by_sys.get(sys_id, set()))
        covering_swrs = [swr for swr in linked_swrs if swr in swr_covered_ids]
        if executed > 0:
            status = "CARD_EXECUTED"
            basis = "P9_CARD_EXECUTED"
        elif card_ids:
            status = "CARD_NOT_EXECUTED_ONLY"
            basis = "P9_CARD_NOT_EXECUTED"
        elif covering_swrs:
            status = "COVERED_VIA_SWR"
            basis = "VIA_SWR:" + ",".join(covering_swrs)
        else:
            status = "UNCOVERED"
            basis = ""
            add_gap(
                "UNCOVERED_VERIFICATION",
                sys_id,
                "no direct P9 card and no covering SWR verification link",
            )
        sys_rows.append(
            {
                "kind": "SYS",
                "requirement_id": sys_id,
                "parent_sys": "",
                "matrix_sys": "",
                "p9_card_ids": "; ".join(card_ids),
                "p9_executed_card_count": str(executed),
                "p9_not_executed_card_count": str(not_executed),
                "registered_verification": "",
                "implementation_paths": "",
                "verification_status": status,
                "coverage_basis": basis,
                "notes": "verification methods: "
                + ", ".join(sys_defs[sys_id].verification_methods),
            }
        )

    saf_rows: list[dict[str, str]] = []
    for saf_id in sorted(saf_defs):
        saf_def = saf_defs[saf_id]
        card_entries = cards_by_req.get(saf_id, [])
        executed, not_executed = _card_counts(card_entries)
        card_ids = [card_id for card_id, _ in card_entries]
        p10_row = p10_by_saf.get(saf_id, {})
        evidence_paths = _split_tokens(str(p10_row.get("evidence", "")), ";")
        evidence_status = str(p10_row.get("evidence_status", ""))
        if executed > 0:
            status = "CARD_EXECUTED"
            basis = "P9_CARD_EXECUTED"
        elif card_ids:
            status = "CARD_NOT_EXECUTED_ONLY"
            basis = "P9_CARD_NOT_EXECUTED"
            if evidence_status:
                basis += f"+P10_{evidence_status}"
        else:
            status = "UNCOVERED"
            basis = ""
            add_gap("NO_P9_CARD", saf_id, "SAF id is not tagged by any P9 test card")
        if p10_row and not evidence_paths:
            basis = "P10_NO_EVIDENCE"
        saf_rows.append(
            {
                "kind": "SAF",
                "requirement_id": saf_id,
                "parent_sys": "; ".join(saf_def.parents),
                "matrix_sys": "; ".join(sorted(matrix_sys_by_saf.get(saf_id, set()))),
                "p9_card_ids": "; ".join(card_ids),
                "p9_executed_card_count": str(executed),
                "p9_not_executed_card_count": str(not_executed),
                "registered_verification": "; ".join(evidence_paths),
                "implementation_paths": "",
                "verification_status": status,
                "coverage_basis": basis,
                "notes": f"P10 evidence status: {evidence_status or 'MISSING'}",
            }
        )

    rows = sys_rows + swr_rows + saf_rows
    covered_rows = [row for row in rows if row["verification_status"] != "UNCOVERED"]
    total = len(rows)
    covered = len(covered_rows)
    doc_matrix_mismatches = [item for item in issues if item["kind"] == "DOC_MATRIX_MISMATCH"]
    executed_cards = sum(1 for card in cards if card.get("status") == "EXECUTED")
    not_executed_cards = sum(1 for card in cards if card.get("status") == "NOT_EXECUTED")

    summary: dict[str, object] = {
        "sys_count": len(sys_defs),
        "swr_count": len(swr_defs),
        "saf_count": len(saf_defs),
        "requirement_count": total,
        "requirements_covered": covered,
        "coverage_pct": round((covered / total) * 100.0, 2) if total else 0.0,
        "p9_card_count": len(cards),
        "p9_executed_card_count": executed_cards,
        "p9_not_executed_card_count": not_executed_cards,
        "sys_direct_p9_count": sum(1 for row in sys_rows if row["p9_card_ids"]),
        "sys_executed_card_count": sum(
            1 for row in sys_rows if row["verification_status"] == "CARD_EXECUTED"
        ),
        "sys_not_executed_card_only_count": sum(
            1 for row in sys_rows if row["verification_status"] == "CARD_NOT_EXECUTED_ONLY"
        ),
        "sys_via_swr_count": sum(
            1 for row in sys_rows if row["verification_status"] == "COVERED_VIA_SWR"
        ),
        "sys_covered_count": sum(
            1 for row in sys_rows if row["verification_status"] != "UNCOVERED"
        ),
        "swr_direct_p9_count": sum(1 for row in swr_rows if row["p9_card_ids"]),
        "swr_registered_only_count": sum(
            1 for row in swr_rows if row["verification_status"] == "REGISTERED_TEST_OR_EVIDENCE"
        ),
        "swr_covered_count": sum(
            1 for row in swr_rows if row["verification_status"] != "UNCOVERED"
        ),
        "saf_direct_p9_count": sum(1 for row in saf_rows if row["p9_card_ids"]),
        "saf_executed_card_count": sum(
            1 for row in saf_rows if row["verification_status"] == "CARD_EXECUTED"
        ),
        "saf_not_executed_card_only_count": sum(
            1 for row in saf_rows if row["verification_status"] == "CARD_NOT_EXECUTED_ONLY"
        ),
        "saf_covered_count": sum(
            1 for row in saf_rows if row["verification_status"] != "UNCOVERED"
        ),
        "gap_count": len(gaps),
        "issue_count": len(issues),
        "doc_matrix_mismatch_count": len(doc_matrix_mismatches),
        "implementation_link_count": sum(1 for swr_id in swr_defs if impl_links.get(swr_id)),
        "registered_verification_link_count": sum(
            1 for swr_id in swr_defs if reg_links.get(swr_id)
        ),
        "swr_status_counts": {
            status: sum(1 for value in swr_status.values() if value == status)
            for status in sorted(set(swr_status.values()))
        },
    }
    return {
        "rows": rows,
        "gaps": gaps,
        "issues": issues,
        "summary": summary,
    }


def audit_traceability(project_root: Path) -> dict[str, object]:
    """Read P1/P9/P10 baselines and run the end-to-end traceability audit."""

    req_root = project_root / "01-requirements"
    sys_doc = (req_root / "system-requirements" / "system_requirements.md").read_text(
        encoding="utf-8"
    )
    swr_doc = (req_root / "software-requirements" / "software_requirements.md").read_text(
        encoding="utf-8"
    )
    saf_doc = (req_root / "safety-requirements" / "safety_requirements.md").read_text(
        encoding="utf-8"
    )
    matrix_rows = _read_csv_rows(
        project_root / "00-program-management" / "traceability" / "traceability_matrix.csv"
    )
    cards = read_p9_cards(project_root)
    p10_rows = read_p10_safety_rows(project_root)
    return evaluate_coverage(
        parse_requirement_table(sys_doc, "SYS"),
        parse_requirement_table(swr_doc, "SWR"),
        parse_requirement_table(saf_doc, "SAF"),
        matrix_rows,
        cards,
        p10_rows,
        link_exists=lambda relative: (project_root / relative).is_file(),
    )
