#!/usr/bin/env python3
"""Dependency-free toolchain capability probe for Stage 2 / Project 02.

The probe records what is actually available in the execution environment for
the biomimetic marker robot baseline. Missing optional tools (for example CAD,
slicer, robot-simulation, or commercial model-based tools) are reported as
``MISSING`` rather than treated as available.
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
        purpose="C compiler for host/reference firmware and tests (P5)",
        required=True,
    ),
    ToolSpec(
        name="g++",
        executable=("g++",),
        version_args=("--version",),
        category="embedded",
        purpose="C++ compiler for host/reference models and tests",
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
        category="coverage",
        purpose="Host/reference structural coverage for P5 C11 tests",
        notes="Host gcov reference only; not qualified coverage or MC/DC.",
    ),
    ToolSpec(
        name="cmake",
        executable=("cmake",),
        version_args=("--version",),
        category="build",
        purpose="Cross-platform C/C++ builds and robotics middleware builds",
        notes="Optional; host baseline uses GNU Make when CMake/Ninja are absent.",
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
        notes="Optional; not assumed available for the P0/P1 host baseline.",
    ),
    ToolSpec(
        name="clang-tidy",
        executable=("clang-tidy",),
        version_args=("--version",),
        category="analysis",
        purpose="C/C++ static analysis and MISRA-oriented checks",
        notes="Optional; host baseline uses GCC diagnostics and rule scans when absent.",
    ),
    ToolSpec(
        name="cppcheck",
        executable=("cppcheck",),
        version_args=("--version",),
        category="analysis",
        purpose="C/C++ defect and undefined-behaviour static analysis",
        notes="Optional; not assumed available for the P0/P1 host baseline.",
    ),
    ToolSpec(
        name="valgrind",
        executable=("valgrind",),
        version_args=("--version",),
        category="analysis",
        purpose="Runtime memory/thread error detection for host tests",
        notes="Optional; not assumed available for the P0/P1 host baseline.",
    ),
    ToolSpec(
        name="arm-none-eabi-gcc",
        executable=("arm-none-eabi-gcc",),
        version_args=("--version",),
        category="embedded",
        purpose="Cross-compiler for the STM32H7-class real-time MCU target",
        notes="Planned target toolchain for P5/P9/P12; host GCC is the fallback for reference code.",
    ),
    ToolSpec(
        name="openocd",
        executable=("openocd",),
        version_args=("--version",),
        category="embedded",
        purpose="On-target flashing/debug for the MCU and HIL preparation",
        notes="Planned target toolchain for P5/P9/P12; physical target hardware is absent.",
    ),
    ToolSpec(
        name="qemu-system-arm",
        executable=("qemu-system-arm",),
        version_args=("--version",),
        category="embedded",
        purpose="Emulated ARM target execution for early firmware checks",
        notes="Optional emulation aid; not a substitute for target/HIL evidence.",
    ),
    ToolSpec(
        name="openscad",
        executable=("openscad",),
        version_args=("--version",),
        category="mechanical-cad",
        purpose="Parametric CAD-as-code and STL export for 3D-printed parts (P3)",
        notes="Planned 3D-printing output pipeline; absent tools are recorded and CAD-as-code can still be generated/tested without GUI.",
    ),
    ToolSpec(
        name="freecadcmd",
        executable=("freecadcmd",),
        version_args=("--version",),
        category="mechanical-cad",
        purpose="Parametric mechanical CAD, assemblies, and step/STL export (P3)",
        notes="Planned mechanical design tool; not assumed available.",
    ),
    ToolSpec(
        name="blender",
        executable=("blender",),
        version_args=("--version",),
        category="mechanical-cad",
        purpose="Mesh repair/visualisation and render support for CAD artefacts",
        notes="Optional; not assumed available.",
    ),
    ToolSpec(
        name="prusa-slicer",
        executable=("prusa-slicer",),
        version_args=("--version",),
        category="additive",
        purpose="FDM print preparation/slicing for PLA/PETG/PA-CF/TPU parts",
        notes="Planned additive-manufacturing preparation tool; G-code profiles are versioned in P3 when tool availability permits.",
    ),
    ToolSpec(
        name="orca-slicer",
        executable=("orca-slicer",),
        version_args=("--version",),
        category="additive",
        purpose="FDM print preparation/slicing and filament calibration",
        notes="Planned additive-manufacturing preparation tool; SLS/MJF production is handled by a supplier.",
    ),
    ToolSpec(
        name="CuraEngine",
        executable=("CuraEngine",),
        version_args=("help",),
        category="additive",
        purpose="Headless slicing engine for reproducible print profiles",
        notes="Optional; not assumed available.",
    ),
    ToolSpec(
        name="kicad-cli",
        executable=("kicad-cli",),
        version_args=("--version",),
        category="electronics",
        purpose="PCB schematic/gerber/BOM export and design-rule checks (P4/P5)",
        notes="Planned electronics design tool; not assumed available.",
    ),
    ToolSpec(
        name="ros2",
        executable=("ros2",),
        version_args=("--help",),
        category="middleware",
        purpose="ROS 2 runtime/CLI for perception/SLAM integration (P6)",
        notes="Optional; ROS 2 interfaces may be schema-tested without a runtime.",
    ),
    ToolSpec(
        name="gazebo",
        executable=("gazebo",),
        version_args=("--version",),
        category="simulation",
        purpose="Physics/robotics simulation for MIL/SIL gait and sensor scenarios (P6/P9)",
        notes="Planned robotics simulator; Python reference models are used when absent.",
    ),
    ToolSpec(
        name="webots",
        executable=("webots",),
        version_args=("--version",),
        category="simulation",
        purpose="Robotics simulation alternative for hexapod and sensor scenarios",
        notes="Optional simulation alternative; not assumed available.",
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
        purpose="Open-source numerical fallback for MATLAB-compatible scripts",
        notes="Not a Simulink equivalent and not a substitute for native MATLAB/Simulink evidence.",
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
)

PYTHON_PACKAGES: tuple[tuple[str, str], ...] = (
    ("numpy", "Numerical arrays and linear algebra for reference models"),
    ("scipy", "Optimisation, signal processing, and scientific utilities"),
    ("matplotlib", "Plots and evidence figures"),
    ("trimesh", "STL/mesh validation and geometric checks for 3D-printed parts"),
    ("cadquery", "Parametric CAD scripting alternative for mechanical parts"),
    ("build123d", "Parametric CAD scripting alternative for mechanical parts"),
    ("pytest", "Automated Python tests"),
    ("hypothesis", "Property-based tests"),
    ("mypy", "Static type checking"),
    ("ruff", "Python linting and formatting"),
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
                "These gaps are recorded as environment limitations. They do not block the P0/P1 "
                "requirements/toolchain baseline, but they must be resolved or explicitly waived before the "
                "corresponding mechanical CAD/STL, additive-manufacturing, electronics, robotics-simulation, "
                "target-firmware, EMC, environmental, or model-based verification evidence is claimed.",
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
        "--output", type=Path, default=None, help="Write a Markdown report to this path."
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
