#!/usr/bin/env python3
"""Validate P2 architecture completeness and the excluded-interface boundary."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Sequence

PROJECT_ROOT = Path(__file__).resolve().parents[2]

REQUIRED_DOCS = (
    "02-architecture/system-architecture/system_architecture.md",
    "02-architecture/software-architecture/software_architecture.md",
    "02-architecture/autosar-like-design/autosar_like_design.md",
    "02-architecture/interfaces/ICD.md",
    "02-architecture/state-machines/flight_state_machine.md",
)
REQUIRED_INTERFACE_GROUPS = (
    "IF-SENS",
    "IF-NAV",
    "IF-FMS",
    "IF-GNC",
    "IF-LAND",
    "IF-ACT",
    "IF-MISSION",
    "IF-AUT",
    "IF-FAILSAFE",
    "IF-DLINK",
    "IF-HEALTH",
    "IF-MAN",
    "IF-HMI",
    "IF-PAYLOAD",
    "IF-CARGO",
    "IF-LOG",
)
REQUIRED_STATE_TOKENS = (
    "GO_AROUND",
    "DIVERT",
    "RTB",
    "EMERGENCY_LAND",
    "TERMINATED",
    "HITL",
    "HOTL",
    "MANUAL_TAKEOVER",
    "TERMINATED_LATCHED",
    "CARGO_RELEASE",
    "APPROVAL_PENDING",
    "RELEASE_READY",
    "RELEASED",
    "SAFE_LOCKED",
)
FORBIDDEN_IDENTIFIER_RE = re.compile(
    r"(?:^|[._-])(weapon|effector|sms|lar|fire|firing|munition|warhead|targeting|combat)(?:[._-]|$)",
    re.IGNORECASE,
)
INLINE_CODE_RE = re.compile(r"(?<!`)`([^`\n]+)`(?!`)")


def validate(project_root: Path) -> list[str]:
    errors: list[str] = []
    docs: dict[str, str] = {}

    for relative in REQUIRED_DOCS:
        path = project_root / relative
        if not path.exists():
            errors.append(f"Missing architecture document: {relative}")
            continue
        docs[relative] = path.read_text(encoding="utf-8")

    if errors:
        return errors

    icd = docs["02-architecture/interfaces/ICD.md"]
    for group in REQUIRED_INTERFACE_GROUPS:
        if group not in icd:
            errors.append(f"ICD missing interface group: {group}")

    for relative, text in docs.items():
        if "no weapon" not in text.lower():
            errors.append(f"{relative}: missing explicit no-weapon/effector boundary statement")
        for token in INLINE_CODE_RE.findall(text):
            if FORBIDDEN_IDENTIFIER_RE.search(token):
                errors.append(f"{relative}: forbidden backticked identifier '{token}'")

    state_doc = docs["02-architecture/state-machines/flight_state_machine.md"]
    for token in REQUIRED_STATE_TOKENS:
        if token not in state_doc:
            errors.append(f"State-machine document missing expected state/token: {token}")

    return errors


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--project-root",
        type=Path,
        default=PROJECT_ROOT,
        help="Project 01 root directory (defaults to the path derived from this script).",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    errors = validate(args.project_root)
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print("Architecture boundary validation passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
