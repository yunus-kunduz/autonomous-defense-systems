#!/usr/bin/env python3
"""Dependency-free toolchain capability probe for Stage 2 / Project 01.

The probe records what is actually available in the execution environment. Missing
optional tools (for example MATLAB/Simulink or scientific Python packages) are
reported as ``MISSING`` rather than being silently treated as available.
"""

from __future__ import annotations

import argparse
import importlib.metadata
import importlib.util
import json
import platform
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence


@dataclass(frozen=True)
class ToolSpec:
    name: str
    executable: tuple[str, ...]
    version_args: tuple[str, ...]
    category: str
    purpose: str
    required: bool = False
    notes: str = ""


@dataclass
class ProbeResult:
    name: str
    category: str
    available: bool
    status: str
    required: bool
    path: str | None
    version: str | None
    purpose: str
    notes: str


TOOL_SPECS: tuple[ToolSpec, ...] = (
    ToolSpec(
        name="python3",
        executable=("python3",),
        version_args=("--version",),
        category="runtime",
        purpose="Reference models, tooling, tests, and evidence scripts",
        required=True,
    ),
    ToolSpec(
        name="git",
        executable=("git",),
        version_args=("--version",),
        category="vcs",
        purpose="Configuration management and traceable commits",
        required=True,
    ),
    ToolSpec(
        name="gcc",
        executable=("gcc",),
        version_args=("--version",),
        category="embedded",
        purpose="C compiler for embedded/reference builds",
        required=True,
    ),
    ToolSpec(
        name="g++",
        executable=("g++",),
        version_args=("--version",),
        category="embedded",
        purpose="C++ compiler for embedded/reference builds",
        required=True,
    ),
    ToolSpec(
        name="make",
        executable=("make",),
        version_args=("--version",),
        category="build",
        purpose="Build and verification orchestration",
        required=True,
    ),
    ToolSpec(
        name="gcov",
        executable=("gcov",),
        version_args=("--version",),
        category="covered",
        purpose="Host/reference structural coverage for P8 C11 tests",
        notes="P8 host gcov reference only; not DO-178C-qualified coverage or MC/DC.",
    ),
    ToolSpec(
        name="cmake",
        executable=("cmake",),
        version_args=("--version",),
        category="build",
        purpose="Cross-platform C/C++ builds",
        notes="Optional; P8 host baseline uses GNU Make because CMake/Ninja are absent locally.",
    ),
    ToolSpec(
        name="ninja",
        executable=("ninja",),
        version_args=("--version",),
        category="build",
        purpose="Fast C/C++ build backend",
        notes="Optional build backend.",
    ),
    ToolSpec(
        name="clang",
        executable=("clang",),
        version_args=("--version",),
        category="analysis",
        purpose="Alternative C/C++ compiler and sanitizer/static-analysis front end",
        notes="Optional; not installed/executed for P8 host baseline.",
    ),
    ToolSpec(
        name="clang-tidy",
        executable=("clang-tidy",),
        version_args=("--version",),
        category="analysis",
        purpose="C/C++ static analysis and MISRA-oriented checks",
        notes="Optional; host P8 baseline uses GCC -fanalyzer and custom rule scan because clang-tidy is absent.",
    ),
    ToolSpec(
        name="cppcheck",
        executable=("cppcheck",),
        version_args=("--version",),
        category="analysis",
        purpose="C/C++ defect and undefined-behavior static analysis",
        notes="Optional; not installed/executed for P8 host baseline.",
    ),
    ToolSpec(
        name="valgrind",
        executable=("valgrind",),
        version_args=("--version",),
        category="analysis",
        purpose="Runtime memory/thread error detection for host tests",
        notes="Optional; not installed/executed for P8 host baseline.",
    ),
    ToolSpec(
        name="ros2",
        executable=("ros2",),
        version_args=("--help",),
        category="middleware",
        purpose="ROS 2 runtime/CLI for status bridge execution",
        notes="Optional; ROS 2 messages/bridges are schema/JSON tested only when runtime is absent.",
    ),
    ToolSpec(
        name="pytest",
        executable=("pytest",),
        version_args=("--version",),
        category="verification",
        purpose="Automated tests for reference software and tooling",
        notes="Available as a Python package in most environments.",
    ),
    ToolSpec(
        name="mypy",
        executable=("mypy",),
        version_args=("--version",),
        category="verification",
        purpose="Static type checking for Python reference software",
    ),
    ToolSpec(
        name="ruff",
        executable=("ruff",),
        version_args=("--version",),
        category="verification",
        purpose="Python linting and formatting checks",
    ),
    ToolSpec(
        name="matlab",
        executable=("matlab",),
        version_args=("-batch", "disp(version)"),
        category="model-based",
        purpose="MATLAB MIL/reference modelling and code-generation workflow",
        notes="Commercial licence and installation required; not assumed available.",
    ),
    ToolSpec(
        name="simulink",
        executable=("matlab",),
        version_args=("-batch", "v=ver('simulink'); assert(~isempty(v)); disp(v.Version)"),
        category="model-based",
        purpose="Simulink plant/controller models and MIL/SIL workflow",
        notes="MATLAB product; probe requires an installed and licensed Simulink product.",
    ),
    ToolSpec(
        name="octave",
        executable=("octave",),
        version_args=("--version",),
        category="model-based",
        purpose="Optional open-source numerical fallback for prototyping",
        notes="Not a Simulink equivalent and not a substitute for MATLAB/Simulink evidence.",
    ),
)

PYTHON_PACKAGES: tuple[tuple[str, str], ...] = (
    ("numpy", "Numerical arrays and linear algebra for reference models"),
    ("scipy", "Optimisation, signal processing, and scientific utilities"),
    ("matplotlib", "Plots and evidence figures"),
    ("control", "Control-system analysis and design helpers"),
    ("pytest", "Automated Python tests"),
    ("hypothesis", "Property-based tests"),
    ("mypy", "Static type checking"),
)

MAX_VERSION_CHARS = 180


def _first_line(text: str) -> str | None:
    for line in text.splitlines():
        stripped = line.strip()
        if stripped:
            return stripped[:MAX_VERSION_CHARS]
    return None


def _probe_command(spec: ToolSpec) -> ProbeResult:
    executable = shutil.which(spec.executable[0])
    if executable is None:
        return ProbeResult(
            name=spec.name,
            category=spec.category,
            available=False,
            status="MISSING",
            required=spec.required,
            path=None,
            version=None,
            purpose=spec.purpose,
            notes=spec.notes or f"Executable '{spec.executable[0]}' was not found on PATH.",
        )

    probe_cmd: Sequence[str] = (executable, *spec.version_args)
    try:
        completed = subprocess.run(
            probe_cmd,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return ProbeResult(
            name=spec.name,
            category=spec.category,
            available=False,
            status="PROBE_FAILED",
            required=spec.required,
            path=executable,
            version=None,
            purpose=spec.purpose,
            notes=f"Executable found but version probe failed: {exc}",
        )

    output = "\n".join(part for part in (completed.stdout, completed.stderr) if part)
    version = _first_line(output)
    if completed.returncode != 0:
        detail = version or f"exit code {completed.returncode}"
        base_note = spec.notes or "Version probe returned a non-zero exit code."
        return ProbeResult(
            name=spec.name,
            category=spec.category,
            available=False,
            status="PROBE_FAILED",
            required=spec.required,
            path=executable,
            version=version,
            purpose=spec.purpose,
            notes=f"{base_note} Probe exit code {completed.returncode}: {detail}",
        )

    return ProbeResult(
        name=spec.name,
        category=spec.category,
        available=True,
        status="AVAILABLE",
        required=spec.required,
        path=executable,
        version=version,
        purpose=spec.purpose,
        notes=spec.notes,
    )


def _probe_python_package(name: str, purpose: str) -> ProbeResult:
    if importlib.util.find_spec(name) is None:
        return ProbeResult(
            name=name,
            category="python-package",
            available=False,
            status="MISSING",
            required=False,
            path=None,
            version=None,
            purpose=purpose,
            notes="Python package is not installed in this interpreter.",
        )

    try:
        version = importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        version = "unknown (module found, metadata missing)"

    return ProbeResult(
        name=name,
        category="python-package",
        available=True,
        status="AVAILABLE",
        required=False,
        path=None,
        version=version,
        purpose=purpose,
        notes="",
    )


def collect_probe_results() -> dict[str, Any]:
    commands = [_probe_command(spec) for spec in TOOL_SPECS]
    packages = [_probe_python_package(name, purpose) for name, purpose in PYTHON_PACKAGES]

    required_failures = [
        result.name for result in commands if result.required and not result.available
    ]
    optional_missing = [
        result.name
        for result in (*commands, *packages)
        if not result.required and not result.available
    ]

    return {
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "host": platform.platform(),
        "python_executable": sys.executable,
        "python_version": platform.python_version(),
        "required_probe_passed": not required_failures,
        "required_failures": required_failures,
        "optional_missing": optional_missing,
        "commands": [asdict(result) for result in commands],
        "python_packages": [asdict(result) for result in packages],
    }


def _markdown_escape(value: object) -> str:
    return str(value if value not in (None, "") else "—").replace("|", "\\|").replace("\n", " ")


def render_markdown(report: dict[str, Any]) -> str:
    commands = report["commands"]
    packages = report["python_packages"]
    assert isinstance(commands, list) and isinstance(packages, list)

    lines: list[str] = [
        "# Toolchain Verification Report",
        "",
        f"- **Generated (UTC):** {report['generated_utc']}",
        f"- **Host:** {report['host']}",
        f"- **Python:** `{report['python_executable']}` ({report['python_version']})",
        f"- **Required tool probe:** {'PASS' if report['required_probe_passed'] else 'FAIL'}",
        "",
    ]

    if report["required_failures"]:
        lines.append(
            "**Required tools missing:** "
            + ", ".join(f"`{item}`" for item in report["required_failures"])
        )
        lines.append("")

    lines.extend(
        [
            "## Command-line tools",
            "",
            "| Tool | Category | Status | Required | Path | Version | Purpose / notes |",
            "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
        ]
    )
    for item in commands:
        assert isinstance(item, dict)
        note = item["purpose"]
        if item.get("notes"):
            note = f"{note} — {item['notes']}"
        lines.append(
            "| "
            + " | ".join(
                _markdown_escape(value)
                for value in (
                    f"`{item['name']}`",
                    item["category"],
                    item["status"],
                    "yes" if item["required"] else "no",
                    f"`{item['path']}`" if item.get("path") else "—",
                    item.get("version") or "—",
                    note,
                )
            )
            + " |"
        )

    lines.extend(
        [
            "",
            "## Python packages",
            "",
            "| Package | Status | Version | Planned use / notes |",
            "| :--- | :--- | :--- | :--- |",
        ]
    )
    for item in packages:
        assert isinstance(item, dict)
        note = item["purpose"]
        if item.get("notes"):
            note = f"{note} — {item['notes']}"
        lines.append(
            "| "
            + " | ".join(
                _markdown_escape(value)
                for value in (
                    f"`{item['name']}`",
                    item["status"],
                    item.get("version") or "—",
                    note,
                )
            )
            + " |"
        )

    optional_missing = report["optional_missing"]
    assert isinstance(optional_missing, list)
    lines.extend(["", "## Missing optional capabilities", ""])
    if optional_missing:
        lines.extend(
            [
                "The following planned/optional capabilities were not available in this probe run:",
                "",
                *[f"- `{name}`" for name in optional_missing],
                "",
                "These gaps are recorded as environment limitations. They do not block the current P0–P8 "
                "host/reference baseline, but they must be resolved or explicitly waived before the "
                "relevant MIL, scientific-Python, middleware, target embedded, or model-based verification evidence is claimed.",
            ]
        )
    else:
        lines.append("None. All probed planned/optional capabilities were available.")

    lines.extend(
        [
            "",
            "## Interpretation",
            "",
            "- `AVAILABLE` means the executable or package was found and its version probe succeeded.",
            "- `MISSING` means the capability was not present in this environment; it is not an error "
            "unless the capability is marked as required.",
            "- `PROBE_FAILED` means the executable exists but the version/product probe failed "
            "(for example a licence or installation problem).",
            "- Simulink is probed through MATLAB as a product check; a missing MATLAB installation "
            "means Simulink is unavailable in this environment.",
            "",
        ]
    )
    return "\n".join(lines)


def write_reports(
    report: dict[str, Any],
    markdown_path: Path | None,
    json_path: Path | None,
) -> None:
    if markdown_path is not None:
        markdown_path.parent.mkdir(parents=True, exist_ok=True)
        markdown_path.write_text(render_markdown(report), encoding="utf-8")
    if json_path is not None:
        json_path.parent.mkdir(parents=True, exist_ok=True)
        json_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Write a Markdown report to this path.",
    )
    parser.add_argument(
        "--json-output",
        type=Path,
        default=None,
        help="Write the raw probe result as JSON to this path.",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    report = collect_probe_results()
    write_reports(report, args.output, args.json_output)

    if args.output is None and args.json_output is None:
        print(render_markdown(report))
    else:
        print(
            f"Toolchain probe complete: required={'PASS' if report['required_probe_passed'] else 'FAIL'}, "
            f"optional_missing={len(report['optional_missing'])}"
        )
    return 0 if report["required_probe_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
