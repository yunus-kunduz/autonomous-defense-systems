"""Traceability baseline checks for the P1 requirement set."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = PROJECT_ROOT / "11-configuration-and-toolchain" / "scripts" / "validate_traceability.py"


def _write_minimal_project(root: Path, swr_parent: str = "SYS-AAA-001") -> None:
    (root / "00-program-management" / "traceability").mkdir(parents=True, exist_ok=True)
    (root / "01-requirements" / "system-requirements").mkdir(parents=True, exist_ok=True)
    (root / "01-requirements" / "software-requirements").mkdir(parents=True, exist_ok=True)
    (root / "01-requirements" / "safety-requirements").mkdir(parents=True, exist_ok=True)
    (root / "01-requirements" / "system-requirements" / "system_requirements.md").write_text(
        "| ID | Requirement | Verification |\n"
        "| :--- | :--- | :--- |\n"
        "| SYS-AAA-001 | Minimal system requirement. | T |\n"
        "| SYS-AAA-002 | Second minimal system requirement. | S |\n",
        encoding="utf-8",
    )
    (root / "01-requirements" / "software-requirements" / "software_requirements.md").write_text(
        "| ID | Requirement | Parent SYS | Verification |\n"
        "| :--- | :--- | :--- | :--- |\n"
        f"| SWR-AAA-001 | Minimal software requirement. | {swr_parent} | T |\n",
        encoding="utf-8",
    )
    (root / "01-requirements" / "safety-requirements" / "safety_requirements.md").write_text(
        "| ID | Safety requirement | Parent SYS | Verification |\n"
        "| :--- | :--- | :--- | :--- |\n"
        "| SAF-001 | Minimal safety requirement. | SYS-AAA-001 | I |\n",
        encoding="utf-8",
    )
    (root / "00-program-management" / "traceability" / "traceability_matrix.csv").write_text(
        "sys_id,domain,requirement_summary,software_requirements,safety_requirements,"
        "planned_verification,status\n"
        "SYS-AAA-001,Test,First,SWR-AAA-001,SAF-001,T,APPROVED_BASELINE\n"
        "SYS-AAA-002,Test,Second,—,—,S,APPROVED_BASELINE\n",
        encoding="utf-8",
    )


def _run_validator(project_root: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--project-root", str(project_root)],
        capture_output=True,
        text=True,
        check=False,
    )


def test_traceability_baseline_is_consistent() -> None:
    completed = _run_validator(PROJECT_ROOT)

    assert completed.returncode == 0, completed.stderr
    assert "Traceability validation passed." in completed.stdout


def test_parent_column_mismatch_is_rejected(tmp_path: Path) -> None:
    _write_minimal_project(tmp_path)
    ok = _run_validator(tmp_path)
    assert ok.returncode == 0, ok.stderr

    _write_minimal_project(tmp_path, swr_parent="SYS-AAA-002")
    bad = _run_validator(tmp_path)
    assert bad.returncode == 1
    assert "SWR-AAA-001: Parent SYS column does not match traceability matrix" in bad.stderr
    assert "doc-only=['SYS-AAA-002']" in bad.stderr
    assert "matrix-only=['SYS-AAA-001']" in bad.stderr
