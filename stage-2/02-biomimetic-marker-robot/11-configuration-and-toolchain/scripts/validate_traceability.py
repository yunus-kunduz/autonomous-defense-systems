#!/usr/bin/env python3
"""Validate the P1 requirement/traceability baseline for Project 02."""

from __future__ import annotations

import argparse
import csv
import re
import sys
from pathlib import Path
from typing import Sequence

PROJECT_ROOT = Path(__file__).resolve().parents[2]

SYS_DEF_RE = re.compile(r"^\|\s*(SYS-[A-Z]+-\d{3})\s*\|", re.MULTILINE)
SWR_DEF_RE = re.compile(r"^\|\s*(SWR-[A-Z]+-\d{3})\s*\|", re.MULTILINE)
SAF_DEF_RE = re.compile(r"^\|\s*(SAF-\d{3})\s*\|", re.MULTILINE)
REF_RE = re.compile(r"\b(SYS-[A-Z]+-\d{3}|SWR-[A-Z]+-\d{3}|SAF-\d{3})\b")
TABLE_ROW_RE = re.compile(r"^\|\s*(SWR-[A-Z]+-\d{3}|SAF-\d{3})\s*\|")

EXPECTED_COLUMNS = [
    "sys_id",
    "domain",
    "requirement_summary",
    "software_requirements",
    "safety_requirements",
    "planned_verification",
    "status",
]
ALLOWED_VERIFICATION = {"A", "I", "S", "T", "D"}
ALLOWED_STATUSES = {"APPROVED_BASELINE", "IN_PROGRESS", "DEPRECATED"}


def _split_refs(value: str) -> list[str]:
    cleaned = value.replace("—", "")
    return [token.strip() for token in cleaned.split(";") if token.strip()]


def _parse_parent_columns(doc: str) -> dict[str, set[str]]:
    """Parse requirement ID -> Parent SYS column from SWR/SAF markdown tables."""

    parents: dict[str, set[str]] = {}
    for line in doc.splitlines():
        match = TABLE_ROW_RE.match(line)
        if match is None:
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) < 4:
            continue
        parents[cells[0]] = {
            token.strip() for token in cells[2].replace("—", "").split(",") if token.strip()
        }
    return parents


def validate(project_root: Path) -> list[str]:
    errors: list[str] = []
    req_dir = project_root / "01-requirements"
    matrix_path = (
        project_root / "00-program-management" / "traceability" / "traceability_matrix.csv"
    )

    system_doc = (req_dir / "system-requirements" / "system_requirements.md").read_text(
        encoding="utf-8"
    )
    software_doc = (req_dir / "software-requirements" / "software_requirements.md").read_text(
        encoding="utf-8"
    )
    safety_doc = (req_dir / "safety-requirements" / "safety_requirements.md").read_text(
        encoding="utf-8"
    )

    sys_defs = set(SYS_DEF_RE.findall(system_doc))
    swr_defs = set(SWR_DEF_RE.findall(software_doc))
    saf_defs = set(SAF_DEF_RE.findall(safety_doc))

    if not matrix_path.exists():
        return [f"Missing traceability matrix: {matrix_path}"]

    with matrix_path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != EXPECTED_COLUMNS:
            errors.append(f"Unexpected CSV columns: {reader.fieldnames}")
            return errors
        rows = list(reader)

    row_ids = [row["sys_id"] for row in rows]
    duplicates = sorted({item for item in row_ids if row_ids.count(item) > 1})
    if duplicates:
        errors.append(f"Duplicate SYS IDs in CSV: {duplicates}")

    missing_rows = sorted(sys_defs - set(row_ids))
    extra_rows = sorted(set(row_ids) - sys_defs)
    if missing_rows:
        errors.append(f"SYS definitions missing from CSV: {missing_rows}")
    if extra_rows:
        errors.append(f"CSV references undefined SYS IDs: {extra_rows}")

    linked_swr: set[str] = set()
    linked_saf: set[str] = set()
    matrix_sys_by_swr: dict[str, set[str]] = {}
    matrix_sys_by_saf: dict[str, set[str]] = {}

    for row in rows:
        sys_id = row["sys_id"]
        if row["status"] not in ALLOWED_STATUSES:
            errors.append(f"{sys_id}: invalid status '{row['status']}'")

        verification = [
            token.strip() for token in row["planned_verification"].split(";") if token.strip()
        ]
        if not verification:
            errors.append(f"{sys_id}: planned_verification is empty")
        unknown_verification = sorted(set(verification) - ALLOWED_VERIFICATION)
        if unknown_verification:
            errors.append(f"{sys_id}: unknown verification codes {unknown_verification}")

        swr_refs = _split_refs(row["software_requirements"])
        saf_refs = _split_refs(row["safety_requirements"])
        if not swr_refs:
            errors.append(f"{sys_id}: no linked software requirement")
        if not saf_refs:
            errors.append(f"{sys_id}: no linked safety requirement")

        for swr_id in swr_refs:
            if swr_id not in swr_defs:
                errors.append(f"{sys_id}: undefined software requirement {swr_id}")
            linked_swr.add(swr_id)
            matrix_sys_by_swr.setdefault(swr_id, set()).add(sys_id)

        for saf_id in saf_refs:
            if saf_id not in saf_defs:
                errors.append(f"{sys_id}: undefined safety requirement {saf_id}")
            linked_saf.add(saf_id)
            matrix_sys_by_saf.setdefault(saf_id, set()).add(sys_id)

    swr_parents = _parse_parent_columns(software_doc)
    saf_parents = _parse_parent_columns(safety_doc)
    for swr_id in sorted(swr_defs):
        parents = swr_parents.get(swr_id, set())
        unknown_parents = sorted(parents - sys_defs)
        if unknown_parents:
            errors.append(f"{swr_id}: undefined parent SYS IDs {unknown_parents}")
        matrix_parents = matrix_sys_by_swr.get(swr_id, set())
        if parents != matrix_parents:
            errors.append(
                f"{swr_id}: Parent SYS column does not match traceability matrix "
                f"(doc-only={sorted(parents - matrix_parents)}, "
                f"matrix-only={sorted(matrix_parents - parents)})"
            )
    for saf_id in sorted(saf_defs):
        parents = saf_parents.get(saf_id, set())
        unknown_parents = sorted(parents - sys_defs)
        if unknown_parents:
            errors.append(f"{saf_id}: undefined parent SYS IDs {unknown_parents}")
        matrix_parents = matrix_sys_by_saf.get(saf_id, set())
        if parents != matrix_parents:
            errors.append(
                f"{saf_id}: Parent SYS column does not match traceability matrix "
                f"(doc-only={sorted(parents - matrix_parents)}, "
                f"matrix-only={sorted(matrix_parents - parents)})"
            )

    orphan_swr = sorted(swr_defs - linked_swr)
    orphan_saf = sorted(saf_defs - linked_saf)
    if orphan_swr:
        errors.append(f"SWR definitions not linked from any SYS row: {orphan_swr}")
    if orphan_saf:
        errors.append(f"SAF definitions not linked from any SYS row: {orphan_saf}")

    for name, doc in (("software", software_doc), ("safety", safety_doc)):
        referenced_sys = set(REF_RE.findall(doc))
        unknown = sorted(
            item for item in referenced_sys if item.startswith("SYS-") and item not in sys_defs
        )
        if unknown:
            errors.append(f"{name} requirements reference undefined SYS IDs: {unknown}")

    return errors


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--project-root",
        type=Path,
        default=PROJECT_ROOT,
        help="Project 02 root directory (defaults to the path derived from this script).",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    errors = validate(args.project_root)
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print("Traceability validation passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
