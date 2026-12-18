"""Read-only loaders for P9/P10/P11 evidence consumed by P12."""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path

P9_TEST_CARDS = "12-results-and-evidence/p9/p9_test_cards.csv"
P10_REGULATORY = "12-results-and-evidence/p10/p10_regulatory_readiness.csv"
P10_RELEASE_CHECKLIST = "12-results-and-evidence/p10/p10_release_checklist.csv"
P10_THREATS = "12-results-and-evidence/p10/p10_threat_model.csv"
P10_FMEA = "12-results-and-evidence/p10/p10_fmea.csv"
P10_SUMMARY = "12-results-and-evidence/p10/p10_summary.json"
P11_SUMMARY = "12-results-and-evidence/p11/p11_summary.json"
RISK_REGISTER = "00-program-management/risk-register/risk_register.md"
DO178C_MATRIX = "02-architecture/standards/do178c/verification_evidence_matrix.csv"


def _read_csv(project_root: Path, relative: str) -> list[dict[str, str]]:
    path = project_root / relative
    with path.open(newline="", encoding="utf-8") as handle:
        return [dict(row) for row in csv.DictReader(handle)]


def load_test_cards(project_root: Path) -> list[dict[str, str]]:
    """Load the P9 test-card catalogue."""

    return _read_csv(project_root, P9_TEST_CARDS)


def load_regulatory_items(project_root: Path) -> list[dict[str, str]]:
    """Load the P10 regulatory-readiness tracker."""

    return _read_csv(project_root, P10_REGULATORY)


def load_release_checklist(project_root: Path) -> list[dict[str, str]]:
    """Load the P10 release checklist."""

    return _read_csv(project_root, P10_RELEASE_CHECKLIST)


def load_threats(project_root: Path) -> list[dict[str, str]]:
    """Load the P10 STRIDE threat model."""

    return _read_csv(project_root, P10_THREATS)


def load_fmea(project_root: Path) -> list[dict[str, str]]:
    """Load the P10 FMEA rows."""

    return _read_csv(project_root, P10_FMEA)


def load_do178c_objectives(project_root: Path) -> list[dict[str, str]]:
    """Load the DO-178C-aligned verification evidence matrix."""

    return _read_csv(project_root, DO178C_MATRIX)


def load_json_object(path: Path) -> dict[str, object]:
    """Load a JSON object with a fail-closed type check."""

    loaded: object = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        raise ValueError(f"expected JSON object in {path}")
    return {str(key): value for key, value in loaded.items()}


def load_p10_summary(project_root: Path) -> dict[str, object]:
    """Load the P10 summary JSON."""

    return load_json_object(project_root / P10_SUMMARY)


def load_p11_summary(project_root: Path) -> dict[str, object]:
    """Load the P11 summary JSON."""

    return load_json_object(project_root / P11_SUMMARY)


def load_risk_ids(project_root: Path) -> list[str]:
    """Return unique RISK-NNN identifiers from the risk register."""

    text = (project_root / RISK_REGISTER).read_text(encoding="utf-8")
    return sorted(set(re.findall(r"\bRISK-\d{3}\b", text)))
