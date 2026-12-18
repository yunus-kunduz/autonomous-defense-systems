"""Smoke tests for the Stage 2 / Project 02 toolchain probe."""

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
    assert "## Missing optional capabilities" in markdown

    report = json.loads(json_path.read_text(encoding="utf-8"))
    assert report["required_probe_passed"] is True
    names = {item["name"] for item in report["commands"]}
    assert {
        "python3",
        "git",
        "gcc",
        "g++",
        "make",
        "openscad",
        "freecadcmd",
        "arm-none-eabi-gcc",
        "openocd",
        "kicad-cli",
        "ros2",
        "gazebo",
        "matlab",
        "simulink",
    } <= names
    assert any(item["name"] == "python3" and item["available"] for item in report["commands"])

    package_names = {item["name"] for item in report["python_packages"]}
    assert {
        "numpy",
        "scipy",
        "matplotlib",
        "trimesh",
        "cadquery",
        "pytest",
        "mypy",
        "ruff",
    } <= package_names


def test_toolchain_probe_marks_missing_optional_tools_honestly(tmp_path: Path) -> None:
    json_path = tmp_path / "toolchain_report.json"
    completed = subprocess.run(
        [sys.executable, str(SCRIPT), "--json-output", str(json_path)],
        capture_output=True,
        text=True,
        check=False,
    )

    assert completed.returncode == 0, completed.stderr
    report = json.loads(json_path.read_text(encoding="utf-8"))
    for item in report["commands"]:
        if item["status"] == "AVAILABLE":
            assert item["available"] is True
            assert item["path"]
        else:
            assert item["available"] is False
            assert item["status"] in {"MISSING", "PROBE_FAILED"}
    if "matlab" in report["optional_missing"]:
        assert "simulink" in report["optional_missing"]
