#!/usr/bin/env python3
"""Validate the P0/P1 baseline structure and safety boundary for Project 02."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Sequence

PROJECT_ROOT = Path(__file__).resolve().parents[2]

REQUIRED_DOCS: tuple[str, ...] = (
    "README.md",
    "CHANGELOG.md",
    "00-program-management/roadmap/roadmap.md",
    "00-program-management/risk-register/risk_register.md",
    "00-program-management/traceability/traceability_matrix.csv",
    "00-program-management/decisions/ADR-0001-product-scope-and-safety-boundary.md",
    "00-program-management/decisions/ADR-0002-visible-recoverable-marker-payload.md",
    "00-program-management/manufacturing/industrial_manufacturing_strategy.md",
    "01-requirements/conops/conops.md",
    "01-requirements/system-requirements/system_requirements.md",
    "01-requirements/software-requirements/software_requirements.md",
    "01-requirements/safety-requirements/safety_requirements.md",
    "01-requirements/acceptance-criteria/acceptance_criteria.md",
    "01-requirements/v-model/v_model_gates.md",
)
REQUIRED_DIRS: tuple[str, ...] = (
    "00-program-management",
    "01-requirements",
    "02-architecture",
    "03-mechanical-design-and-manufacturing",
    "04-power-and-energy",
    "05-embedded-control-and-avionics",
    "06-perception-and-autonomy",
    "07-mission-comms-and-hmi",
    "08-payload-and-cyber-security",
    "09-verification-and-validation",
    "10-safety-security-and-compliance",
    "11-configuration-and-toolchain",
    "12-results-and-evidence",
    "13-assurance-hardening",
    "14-external-validation-readiness",
)
REQUIRED_BOUNDARY_PHRASES: dict[str, tuple[str, ...]] = {
    "00-program-management/decisions/ADR-0001-product-scope-and-safety-boundary.md": (
        "out of scope",
        "mine",
        "pyrotechnic",
        "weapon",
        "targeting",
        "visible",
        "recoverable",
        "non-hazardous",
    ),
    "00-program-management/decisions/ADR-0002-visible-recoverable-marker-payload.md": (
        "single placement gate",
        "fail-closed",
        "non-pyrotechnic",
        "safe_locked",
        "release_ready",
        "no pyrotechnic",
        "recoverable",
    ),
    "01-requirements/conops/conops.md": (
        "no mine",
        "no pyrotechnic",
        "no weapon",
        "visible",
        "recoverable",
        "human-in-the-loop",
        "no camouflage",
    ),
    "01-requirements/system-requirements/system_requirements.md": (
        "no mine",
        "non-pyrotechnic",
        "weapon",
        "targeting",
        "covert",
        "visible",
        "recoverable",
    ),
}

SYS_ID_RE = re.compile(r"^\|\s*(SYS-[A-Z]+-\d{3})\s*\|", re.MULTILINE)
SWR_ID_RE = re.compile(r"^\|\s*(SWR-[A-Z]+-\d{3})\s*\|", re.MULTILINE)
SAF_ID_RE = re.compile(r"^\|\s*(SAF-\d{3})\s*\|", re.MULTILINE)
BACKTICK_RE = re.compile(r"(?<!`)`([^`\n]+)`(?!`)")
FORBIDDEN_IDENTIFIER_RE = re.compile(
    r"(?:^|[._-])(mine|landmine|pyro|pyrotechnic|explosive|incendiary|weapon|effector|"
    r"targeting|engagement|munition|warhead|camo|camouflage|stealth|covert)(?:[._-]|$)",
    re.IGNORECASE,
)
EXPECTED_SYS_PREFIXES: tuple[str, ...] = ("MEC", "PWR", "AVN", "AUT", "COM", "ENV", "PAY", "OPS")
MIN_COUNTS: dict[str, int] = {"SYS": 30, "SWR": 25, "SAF": 18}


def _check_ids(ids: list[str], label: str, errors: list[str]) -> None:
    duplicates = sorted({item for item in ids if ids.count(item) > 1})
    if duplicates:
        errors.append(f"{label}: duplicate IDs {duplicates}")

    grouped: dict[str, list[int]] = {}
    for item in ids:
        prefix, number = item.rsplit("-", 1)
        grouped.setdefault(prefix, []).append(int(number))
    for prefix, numbers in sorted(grouped.items()):
        expected = list(range(1, len(numbers) + 1))
        if sorted(numbers) != expected:
            errors.append(
                f"{label}: {prefix} numbers are not contiguous from 001: {sorted(numbers)}"
            )


def validate(project_root: Path) -> list[str]:
    errors: list[str] = []

    for relative in REQUIRED_DOCS:
        path = project_root / relative
        if not path.is_file():
            errors.append(f"Missing required P0/P1 document: {relative}")
        elif path.stat().st_size == 0:
            errors.append(f"Empty required P0/P1 document: {relative}")

    for relative in REQUIRED_DIRS:
        if not (project_root / relative).is_dir():
            errors.append(f"Missing phase directory: {relative}")

    if errors:
        return errors

    docs = {
        relative: (project_root / relative).read_text(encoding="utf-8")
        for relative in REQUIRED_DOCS
    }

    for relative, phrases in REQUIRED_BOUNDARY_PHRASES.items():
        lower = docs[relative].lower()
        for phrase in phrases:
            if phrase not in lower:
                errors.append(f"{relative}: missing boundary phrase '{phrase}'")

    srs_doc = docs["01-requirements/system-requirements/system_requirements.md"]
    swr_doc = docs["01-requirements/software-requirements/software_requirements.md"]
    saf_doc = docs["01-requirements/safety-requirements/safety_requirements.md"]

    sys_ids = SYS_ID_RE.findall(srs_doc)
    swr_ids = SWR_ID_RE.findall(swr_doc)
    saf_ids = SAF_ID_RE.findall(saf_doc)

    _check_ids(sys_ids, "SYS", errors)
    _check_ids(swr_ids, "SWR", errors)
    _check_ids(saf_ids, "SAF", errors)

    if len(sys_ids) < MIN_COUNTS["SYS"]:
        errors.append(f"Too few SYS requirements: {len(sys_ids)} < {MIN_COUNTS['SYS']}")
    if len(swr_ids) < MIN_COUNTS["SWR"]:
        errors.append(f"Too few SWR requirements: {len(swr_ids)} < {MIN_COUNTS['SWR']}")
    if len(saf_ids) < MIN_COUNTS["SAF"]:
        errors.append(f"Too few SAF requirements: {len(saf_ids)} < {MIN_COUNTS['SAF']}")

    prefixes = {item.split("-")[1] for item in sys_ids}
    missing_prefixes = sorted(set(EXPECTED_SYS_PREFIXES) - prefixes)
    extra_prefixes = sorted(prefixes - set(EXPECTED_SYS_PREFIXES))
    if missing_prefixes:
        errors.append(f"SRS missing required categories: {missing_prefixes}")
    if extra_prefixes:
        errors.append(f"SRS has unexpected categories: {extra_prefixes}")

    # Every requirement row must end in a verification column containing only A/I/S/T/D codes.
    for line in srs_doc.splitlines():
        match = re.match(r"^\|\s*(SYS-[A-Z]+-\d{3})\s*\|", line)
        if match is None:
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) != 3:
            errors.append(f"{match.group(1)}: expected 3 SRS columns, got {len(cells)}")
            continue
        codes = {code.strip() for code in cells[2].split(",") if code.strip()}
        if not codes or not codes <= {"A", "I", "S", "T", "D"}:
            errors.append(f"{match.group(1)}: invalid verification codes {sorted(codes)}")

    # Boundary: forbidden tokens must not appear in backticked identifiers anywhere in the
    # requirements/programme documents. Narrative exclusion statements are allowed and required.
    for relative, text in docs.items():
        if not relative.endswith(".md"):
            continue
        for token in BACKTICK_RE.findall(text):
            if FORBIDDEN_IDENTIFIER_RE.search(token):
                errors.append(f"{relative}: forbidden backticked identifier '{token}'")

    # Required phases and gates must be present in the roadmap and acceptance criteria.
    for token in ("P0", "P1", "P2", "P3", "P4", "P5", "P6", "P7", "P8", "P9", "P10", "P11", "P12"):
        if f"| {token} |" not in docs["00-program-management/roadmap/roadmap.md"]:
            errors.append(f"Roadmap missing phase row: {token}")
        if f"| {token} |" not in docs["01-requirements/acceptance-criteria/acceptance_criteria.md"]:
            errors.append(f"Acceptance criteria missing phase row: {token}")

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
    print("Baseline and boundary validation passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
