"""Deterministic hashing, source digests, and canonical JSON helpers for P11."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

# Directory name in the repository for phase P11. Directories 11 and 12 are the
# configuration/toolchain and results/evidence trees; 13 keeps the P11 package separate.
P11_DIR_NAME = "13-assurance-hardening"

PHASE_DIRS: tuple[tuple[str, str], ...] = (
    ("P3", "03-flight-dynamics-and-aerodynamics"),
    ("P4", "04-environment-and-sensors"),
    ("P5", "05-estimation-and-sensor-fusion"),
    ("P6", "06-guidance-navigation-control"),
    ("P7", "07-mission-autonomy-and-failsafe"),
    ("P8", "08-embedded-software"),
    ("P9", "09-verification-and-validation"),
    ("P10", "10-safety-and-security"),
    ("P11", P11_DIR_NAME),
)

P11_BASELINE_INPUTS: tuple[str, ...] = (
    "00-program-management/traceability/traceability_matrix.csv",
    "01-requirements/system-requirements/system_requirements.md",
    "01-requirements/software-requirements/software_requirements.md",
    "01-requirements/safety-requirements/safety_requirements.md",
    "02-architecture/interfaces/ICD.md",
    "08-embedded-software/config/fcc_config.ini",
    "12-results-and-evidence/p3/p3_release_gate_matrix.csv",
    "12-results-and-evidence/p9/p9_test_cards.csv",
    "12-results-and-evidence/p9/p9_summary.json",
    "12-results-and-evidence/p10/p10_safety_requirements.csv",
    "12-results-and-evidence/p10/p10_summary.json",
)

P11_BASELINE_GLOBS: tuple[str, ...] = (
    "03-flight-dynamics-and-aerodynamics/src/**/*.py",
    "06-guidance-navigation-control/src/**/*.py",
    "08-embedded-software/src/*.c",
    "08-embedded-software/include/fcc/*.h",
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

# Transient files created by local test/coverage runs must never enter a source
# digest, otherwise committed evidence depends on the developer's working tree.
TRANSIENT_FILE_NAMES: frozenset[str] = frozenset({".coverage", ".DS_Store", "Thumbs.db"})
TRANSIENT_FILE_SUFFIXES: tuple[str, ...] = (".pyc", ".pyo")


def _is_transient_file(path: Path) -> bool:
    return (
        path.name in TRANSIENT_FILE_NAMES
        or path.name.startswith(".coverage.")
        or path.suffix in TRANSIENT_FILE_SUFFIXES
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


def _phase_files(phase_root: Path) -> list[Path]:
    files: list[Path] = []
    for path in sorted(phase_root.rglob("*")):
        if not path.is_file():
            continue
        relative_parts = path.relative_to(phase_root).parts
        if any(part in EXCLUDED_DIR_NAMES for part in relative_parts):
            continue
        if any(part.endswith(".egg-info") for part in relative_parts):
            continue
        if _is_transient_file(path):
            continue
        files.append(path)
    return files


def phase_source_digests(project_root: Path) -> dict[str, dict[str, object]]:
    """Return source digests and file counts for P3-P11 package directories."""

    result: dict[str, dict[str, object]] = {}
    for phase, dirname in PHASE_DIRS:
        root = project_root / dirname
        if not root.exists():
            continue
        files = _phase_files(root)
        result[phase] = {
            "directory": dirname,
            "file_count": len(files),
            "digest_sha256": digest_relative_files(project_root, files),
        }
    return result


def p11_source_digest(project_root: Path) -> str:
    """Digest P11 package files, the C bridge source, and consumed baseline inputs."""

    p11_root = project_root / P11_DIR_NAME
    files: list[Path] = [p11_root / "pyproject.toml", p11_root / "README.md"]
    for pattern in ("src/**/*.py", "tests/**/*.py", "scripts/**/*.py", "csrc/**/*"):
        files.extend(path for path in sorted(p11_root.glob(pattern)) if path.is_file())
    for relative in P11_BASELINE_INPUTS:
        files.append(project_root / relative)
    for pattern in P11_BASELINE_GLOBS:
        files.extend(sorted(project_root.glob(pattern)))
    return digest_relative_files(project_root, [path for path in files if path.exists()])


def baseline_input_rows(project_root: Path) -> list[dict[str, object]]:
    """Return path/size/sha256 rows for every baseline input consumed by P11."""

    paths: list[Path] = [project_root / relative for relative in P11_BASELINE_INPUTS]
    for pattern in P11_BASELINE_GLOBS:
        paths.extend(sorted(project_root.glob(pattern)))
    rows: list[dict[str, object]] = []
    for path in sorted(set(paths), key=lambda item: item.relative_to(project_root).as_posix()):
        rows.append(
            {
                "path": path.relative_to(project_root).as_posix(),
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
