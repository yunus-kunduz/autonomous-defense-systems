"""Traceability baseline checks for the P1 requirement set."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = PROJECT_ROOT / "11-configuration-and-toolchain" / "scripts" / "validate_traceability.py"


def test_traceability_baseline_is_consistent() -> None:
    completed = subprocess.run(
        [sys.executable, str(SCRIPT), "--project-root", str(PROJECT_ROOT)],
        capture_output=True,
        text=True,
        check=False,
    )

    assert completed.returncode == 0, completed.stderr
    assert "Traceability validation passed." in completed.stdout
