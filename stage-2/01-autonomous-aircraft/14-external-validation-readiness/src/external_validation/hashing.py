"""Deterministic hashing and provenance helpers for P12."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

P12_DIR_NAME = "14-external-validation-readiness"

P12_BASELINE_INPUTS: tuple[str, ...] = (
    "00-program-management/risk-register/risk_register.md",
    "02-architecture/standards/do178c/verification_evidence_matrix.csv",
    "12-results-and-evidence/p9/p9_test_cards.csv",
    "12-results-and-evidence/p9/p9_summary.json",
    "12-results-and-evidence/p9/p9_hil_iron_bird_procedures.md",
    "12-results-and-evidence/p10/p10_regulatory_readiness.csv",
    "12-results-and-evidence/p10/p10_release_checklist.csv",
    "12-results-and-evidence/p10/p10_threat_model.csv",
    "12-results-and-evidence/p10/p10_fmea.csv",
    "12-results-and-evidence/p10/p10_safety_requirements.csv",
    "12-results-and-evidence/p10/p10_summary.json",
    "12-results-and-evidence/p10/p10_release_manifest.json",
    "12-results-and-evidence/p11/p11_summary.json",
    "12-results-and-evidence/p11/p11_provenance.json",
    "12-results-and-evidence/p11/p11_sbom.json",
    "12-results-and-evidence/p11/p11_update_verification.json",
    "12-results-and-evidence/p11/p11_sil_bridge_summary.json",
)

EXCLUDED_DIR_NAMES: frozenset[str] = frozenset(
    {
        "__pycache__",
        "build",
        "dist",
        ".pytest_cache",
        ".ruff_cache",
        ".mypy_cache",
        ".egg-info",
        "coverage",
    }
)


def file_sha256(path: Path) -> str:
    """Return the SHA-256 hex digest of a file."""

    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def canonical_json_bytes(payload: Any) -> bytes:
    """Serialize a JSON value with sorted keys and no insignificant whitespace."""

    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode(
        "utf-8"
    )


def digest_relative_files(project_root: Path, relative_paths: Sequence[Path]) -> str:
    """Hash sorted relative paths and bytes for reproducible source digests."""

    digest = hashlib.sha256()
    unique = sorted(set(relative_paths), key=lambda item: item.relative_to(project_root).as_posix())
    for path in unique:
        relative = path.relative_to(project_root).as_posix()
        digest.update(relative.encode("utf-8"))
        digest.update(path.read_bytes())
    return digest.hexdigest()


def p12_source_files(project_root: Path) -> list[Path]:
    """Return P12 package files plus consumed baseline inputs."""

    p12_root = project_root / P12_DIR_NAME
    files: list[Path] = [p12_root / "pyproject.toml", p12_root / "README.md"]
    for pattern in ("src/**/*.py", "scripts/**/*.py", "tests/**/*.py"):
        for path in sorted(p12_root.glob(pattern)):
            relative_parts = path.relative_to(p12_root).parts
            if path.is_file() and not any(part in EXCLUDED_DIR_NAMES for part in relative_parts):
                files.append(path)
    for relative in P12_BASELINE_INPUTS:
        path = project_root / relative
        if path.is_file():
            files.append(path)
    return sorted(set(files), key=lambda item: item.relative_to(project_root).as_posix())


def p12_source_digest(project_root: Path) -> str:
    """Digest P12 package files and consumed P9/P10/P11 baseline inputs."""

    return digest_relative_files(project_root, p12_source_files(project_root))


def baseline_input_rows(project_root: Path) -> list[dict[str, object]]:
    """Return path/size/sha256 rows for every baseline input consumed by P12."""

    rows: list[dict[str, object]] = []
    for relative in P12_BASELINE_INPUTS:
        path = project_root / relative
        if not path.is_file():
            raise FileNotFoundError(f"missing P12 baseline input: {relative}")
        rows.append(
            {
                "path": relative,
                "bytes": path.stat().st_size,
                "sha256": file_sha256(path),
            }
        )
    return rows


def as_mapping(value: object) -> Mapping[str, object] | None:
    """Return a typed mapping view when the value is a dict, otherwise None."""

    if isinstance(value, dict):
        return {str(key): item for key, item in value.items()}
    return None
