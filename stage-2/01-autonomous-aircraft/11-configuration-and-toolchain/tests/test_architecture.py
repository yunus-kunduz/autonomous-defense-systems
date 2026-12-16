"""Architecture completeness and safety-boundary checks for P2."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = PROJECT_ROOT / "11-configuration-and-toolchain" / "scripts" / "validate_architecture.py"


def test_architecture_boundary_is_valid() -> None:
    completed = subprocess.run(
        [sys.executable, str(SCRIPT), "--project-root", str(PROJECT_ROOT)],
        capture_output=True,
        text=True,
        check=False,
    )

    assert completed.returncode == 0, completed.stderr
    assert "Architecture boundary validation passed." in completed.stdout
