"""Smoke tests for the Stage 2 / Project 01 toolchain probe."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check_toolchain.py"


def test_toolchain_report_generation(tmp_path: Path) -> None:
    markdown_path = tmp_path / "toolchain_report.md"
    json_path = tmp_path / "toolchain_report.json"

    completed = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            "--output",
            str(markdown_path),
            "--json-output",
            str(json_path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )

    assert completed.returncode == 0, completed.stderr
    assert markdown_path.exists()
    assert json_path.exists()

    markdown = markdown_path.read_text(encoding="utf-8")
    assert "# Toolchain Verification Report" in markdown
    assert "## Command-line tools" in markdown
    assert "## Python packages" in markdown

    report = json.loads(json_path.read_text(encoding="utf-8"))
    assert report["required_probe_passed"] is True
    assert any(item["name"] == "python3" and item["available"] for item in report["commands"])
    assert any(item["name"] == "matlab" for item in report["commands"])
    assert any(item["name"] == "simulink" for item in report["commands"])
    assert any(item["name"] == "numpy" for item in report["python_packages"])
