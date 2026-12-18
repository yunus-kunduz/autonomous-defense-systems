#!/usr/bin/env python3
"""Run the host-reference P5 firmware build, tests, analysis and rule scan.

This script never claims target, bench, HIL, environmental, EMC or field
evidence. It compiles the strict C11 host build with GCC, runs the host unit
and integration tests, runs GCC's static analyzer on every production source,
measures structural coverage with gcov, and performs the source-level boundary
and single-release-path scan. Reports are written under ``firmware/reports``.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Sequence

FIRMWARE_DIR = Path(__file__).resolve().parents[1]
DEFAULT_REPORT_DIR = FIRMWARE_DIR / "reports"

STRICT_FLAGS: tuple[str, ...] = (
    "-std=c11",
    "-Wall",
    "-Wextra",
    "-Werror",
    "-Wpedantic",
    "-Wconversion",
    "-Wshadow",
    "-Wstrict-prototypes",
    "-Wmissing-prototypes",
    "-Wdouble-promotion",
    "-Wundef",
    "-Wformat=2",
    "-Wcast-qual",
    "-Wswitch-enum",
)

FORBIDDEN_IDENTIFIER_RE = re.compile(
    r"(?:^|[._-])(mine|landmine|pyro|pyrotechnic|explosive|incendiary|weapon|effector|"
    r"targeting|engagement|munition|warhead|camo|camouflage|stealth|covert)(?:[._-]|$)",
    re.IGNORECASE,
)
IDENTIFIER_RE = re.compile(r"\b[A-Za-z_][A-Za-z0-9_]*\b")
PROTECTED_HAL_FUNCTIONS = ("hal_latch_enable_set", "hal_set_cell_driver")
LINE_COVERAGE_THRESHOLD = 90.0
BRANCH_TAKEN_THRESHOLD = 70.0


def _run(command: Sequence[str], cwd: Path, timeout: int = 180) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        list(command),
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
        timeout=timeout,
    )


def _compiler_version() -> str:
    completed = _run(["gcc", "--version"], FIRMWARE_DIR)
    if completed.returncode != 0 or not completed.stdout:
        return "unavailable"
    return completed.stdout.splitlines()[0].strip()


def _strip_c_comments_and_strings(text: str) -> str:
    """Remove comments and string/character literals before identifier scan."""
    output: list[str] = []
    index = 0
    length = len(text)
    state = "code"
    while index < length:
        char = text[index]
        following = text[index + 1] if index + 1 < length else ""
        if state == "code":
            if char == "/" and following == "/":
                state = "line_comment"
                index += 2
                continue
            if char == "/" and following == "*":
                state = "block_comment"
                index += 2
                continue
            if char == '"':
                state = "string"
                index += 1
                continue
            if char == "'":
                state = "char"
                index += 1
                continue
            output.append(char)
            index += 1
        elif state == "line_comment":
            if char == "\n":
                state = "code"
                output.append("\n")
            index += 1
        elif state == "block_comment":
            if char == "*" and following == "/":
                state = "code"
                index += 2
            else:
                if char == "\n":
                    output.append("\n")
                index += 1
        elif state == "string":
            if char == "\\":
                index += 2
            elif char == '"':
                state = "code"
                index += 1
            else:
                index += 1
        else:  # char literal
            if char == "\\":
                index += 2
            elif char == "'":
                state = "code"
                index += 1
            else:
                index += 1
    return "".join(output)


def _rule_scan() -> dict[str, Any]:
    include_files = sorted((FIRMWARE_DIR / "include").glob("*.h"))
    source_files = sorted((FIRMWARE_DIR / "src").glob("*.c"))
    test_files = sorted((FIRMWARE_DIR / "tests").glob("*.c"))
    test_headers = sorted((FIRMWARE_DIR / "tests").glob("*.h"))
    target_files = sorted(
        path for pattern in ("*.c", "*.h") for path in (FIRMWARE_DIR / "target").glob(pattern)
    )
    all_scan_files = include_files + source_files + test_files + test_headers + target_files
    c_files = source_files + test_files + [path for path in target_files if path.suffix == ".c"]
    forbidden_hits: list[dict[str, str]] = []
    for path in all_scan_files:
        code = _strip_c_comments_and_strings(path.read_text(encoding="utf-8"))
        relative = path.relative_to(FIRMWARE_DIR).as_posix()
        for identifier in IDENTIFIER_RE.findall(code):
            if FORBIDDEN_IDENTIFIER_RE.search(identifier):
                forbidden_hits.append({"file": relative, "identifier": identifier})

    definition_files: list[str] = []
    protected_calls: dict[str, list[str]] = {name: [] for name in PROTECTED_HAL_FUNCTIONS}
    for path in c_files:
        relative = path.relative_to(FIRMWARE_DIR).as_posix()
        raw = path.read_text(encoding="utf-8")
        code = _strip_c_comments_and_strings(raw)
        for function_name in PROTECTED_HAL_FUNCTIONS:
            if re.search(rf"\bbool\s+{function_name}\s*\(", raw):
                definition_files.append(relative)
            if re.search(rf"\b{function_name}\s*\(", code):
                if relative not in protected_calls[function_name]:
                    protected_calls[function_name].append(relative)

    definition_files = sorted(set(definition_files))
    allowed_definition_files = {"src/hal_sim.c", "target/hal_target_stm32h7.c"}
    expected_callers = {"src/payload_gate.c"}
    unauthorized: list[str] = []
    for function_name, callers in protected_calls.items():
        for caller in callers:
            if caller not in expected_callers and caller not in allowed_definition_files:
                unauthorized.append(f"{caller}:{function_name}")
    direct_gate_callers_ok = all(
        "src/payload_gate.c" in callers for callers in protected_calls.values()
    )
    definitions_ok = (
        "src/hal_sim.c" in definition_files
        and set(definition_files) <= allowed_definition_files
        and (
            not (FIRMWARE_DIR / "target" / "hal_target_stm32h7.c").exists()
            or "target/hal_target_stm32h7.c" in definition_files
        )
    )
    passed = (
        not forbidden_hits
        and not unauthorized
        and direct_gate_callers_ok
        and definitions_ok
        and len(all_scan_files) > 0
    )
    return {
        "tool": "python source token scan",
        "files_scanned": len(all_scan_files),
        "forbidden_identifiers": len(forbidden_hits),
        "forbidden_hits": forbidden_hits,
        "protected_functions": list(PROTECTED_HAL_FUNCTIONS),
        "protected_definitions": definition_files,
        "definition_files_allowed": sorted(allowed_definition_files),
        "callers": protected_calls,
        "unauthorized_calls": unauthorized,
        "result": "PASS" if passed else "FAIL",
    }


def _run_ubsan(build_dir: Path, include_args: list[str], source_args: list[str]) -> dict[str, Any]:
    ubsan_dir = build_dir / "ubsan"
    ubsan_dir.mkdir()
    binary = ubsan_dir / "test_ubsan"
    completed = _run(
        [
            "gcc",
            *STRICT_FLAGS,
            "-O1",
            "-g",
            "-fsanitize=undefined",
            "-fno-sanitize-recover=all",
            *include_args,
            *source_args,
            "-lm",
            "-o",
            str(binary),
        ],
        FIRMWARE_DIR,
    )
    result: dict[str, Any] = {
        "tool": "gcc -fsanitize=undefined -fno-sanitize-recover=all",
        "compile_ok": completed.returncode == 0,
        "executed": False,
        "checks": 0,
        "failures": -1,
        "result": "FAIL",
    }
    if completed.returncode != 0:
        result["message"] = completed.stderr.strip()[:1000]
        return result
    run = _run([str(binary)], FIRMWARE_DIR)
    result["executed"] = run.returncode == 0
    match = re.search(r"TEST_SUMMARY checks=(\d+) failures=(\d+) failed_tests=(\d+)", run.stdout)
    if match is not None:
        result["checks"] = int(match.group(1))
        result["failures"] = int(match.group(2))
    if run.returncode == 0 and match is not None and int(match.group(2)) == 0:
        result["result"] = "PASS"
    else:
        result["message"] = (run.stderr or run.stdout).strip()[-1000:]
    return result


def _run_stack_usage(build_dir: Path) -> dict[str, Any]:
    stack_dir = build_dir / "stack_usage"
    stack_dir.mkdir()
    entries: list[dict[str, Any]] = []
    failures: list[str] = []
    for source in sorted((FIRMWARE_DIR / "src").glob("*.c")):
        completed = _run(
            [
                "gcc",
                "-std=c11",
                "-O1",
                "-fstack-usage",
                "-Iinclude",
                "-c",
                str(source.relative_to(FIRMWARE_DIR)),
                "-o",
                str(stack_dir / (source.stem + ".o")),
            ],
            FIRMWARE_DIR,
        )
        if completed.returncode != 0:
            failures.append(source.name)
            continue
        su_file = stack_dir / (source.stem + ".su")
        if not su_file.is_file():
            continue
        for line in su_file.read_text(encoding="utf-8").splitlines():
            parts = line.split("\t")
            if len(parts) < 3:
                continue
            location = parts[0]
            function = location.rsplit(":", 1)[-1]
            try:
                stack_bytes = int(parts[1])
            except ValueError:
                continue
            entries.append(
                {
                    "file": "src/" + source.name,
                    "function": function,
                    "stack_bytes": stack_bytes,
                    "kind": parts[2].strip(),
                }
            )
    entries.sort(
        key=lambda item: (-int(item["stack_bytes"]), str(item["file"]), str(item["function"]))
    )
    max_entry = entries[0] if entries else None
    by_file: dict[str, int] = {}
    for entry in entries:
        file_name = str(entry["file"])
        by_file[file_name] = max(by_file.get(file_name, 0), int(entry["stack_bytes"]))
    return {
        "tool": "gcc -O1 -fstack-usage",
        "scope": "host x86-64 reference; not target Cortex-M7 stack measurement",
        "functions_measured": len(entries),
        "max_stack_bytes": int(max_entry["stack_bytes"]) if max_entry is not None else 0,
        "max_function": max_entry,
        "max_by_file": dict(sorted(by_file.items())),
        "top_functions": entries[:10],
        "result": "PASS" if not failures and entries else "FAIL",
        "failures": failures,
    }


def _parse_gcov_summary(text: str) -> dict[str, dict[str, float | int]]:
    result: dict[str, dict[str, float | int]] = {}
    current: str | None = None
    for line in text.splitlines():
        stripped = line.strip()
        file_match = re.match(r"^File '([^']+)'$", stripped)
        if file_match is not None:
            file_name = file_match.group(1)
            if file_name.startswith("src/"):
                current = file_name
                result[current] = {}
            else:
                current = None
            continue
        if stripped == "" or stripped.startswith("Creating "):
            current = None
            continue
        if current is None:
            continue
        lines_match = re.match(r"Lines executed:([0-9.]+)% of ([0-9]+)", line.strip())
        if lines_match is not None:
            percent = float(lines_match.group(1))
            total = int(lines_match.group(2))
            result[current]["line_percent"] = round(percent, 2)
            result[current]["lines_total"] = total
            result[current]["lines_covered"] = round(percent * total / 100.0)
            continue
        branch_match = re.match(r"Taken at least once:([0-9.]+)% of ([0-9]+)", line.strip())
        if branch_match is not None:
            percent = float(branch_match.group(1))
            total = int(branch_match.group(2))
            result[current]["branch_percent"] = round(percent, 2)
            result[current]["branches_total"] = total
            result[current]["branches_taken"] = round(percent * total / 100.0)
    return result


def _run_host_checks(report_dir: Path) -> dict[str, Any]:
    build_dir = FIRMWARE_DIR / "build"
    if build_dir.exists():
        shutil.rmtree(build_dir)
    build_dir.mkdir(parents=True)

    sources = sorted((FIRMWARE_DIR / "src").glob("*.c"))
    tests = sorted((FIRMWARE_DIR / "tests").glob("*.c"))
    include_args = ["-Iinclude", "-Itests"]
    source_args = [str(path.relative_to(FIRMWARE_DIR)) for path in sources + tests]

    # 1. Strict C11 host build and test execution.
    binary = build_dir / "test_firmware"
    build = _run(
        ["gcc", *STRICT_FLAGS, "-O1", "-g", *include_args, *source_args, "-lm", "-o", str(binary)],
        FIRMWARE_DIR,
    )
    build_ok = build.returncode == 0
    test_run = _run([str(binary)], FIRMWARE_DIR) if build_ok else None
    test_output = test_run.stdout if test_run is not None else ""
    summary_match = re.search(
        r"TEST_SUMMARY checks=(\d+) failures=(\d+) failed_tests=(\d+)", test_output
    )
    checks = int(summary_match.group(1)) if summary_match is not None else 0
    failures = int(summary_match.group(2)) if summary_match is not None else -1
    failed_tests = int(summary_match.group(3)) if summary_match is not None else -1
    passed_lines = len(re.findall(r"^PASS ", test_output, re.MULTILINE))
    tests_ok = (
        build_ok
        and test_run is not None
        and test_run.returncode == 0
        and summary_match is not None
        and failures == 0
        and failed_tests == 0
    )

    # 2. GCC static analyzer per production source file.
    analyzer_dir = build_dir / "analyzer"
    analyzer_dir.mkdir()
    analyzer_failures: list[str] = []
    for source in sources:
        completed = _run(
            [
                "gcc",
                *STRICT_FLAGS,
                "-O0",
                "-fanalyzer",
                "-Iinclude",
                "-c",
                str(source.relative_to(FIRMWARE_DIR)),
                "-o",
                str(analyzer_dir / (source.stem + ".o")),
            ],
            FIRMWARE_DIR,
            timeout=300,
        )
        if completed.returncode != 0:
            analyzer_failures.append(
                f"{source.name}: {completed.stderr.strip().splitlines()[0] if completed.stderr else 'error'}"
            )
    static_analysis = {
        "tool": "gcc -fanalyzer",
        "files_analyzed": len(sources),
        "warnings": len(analyzer_failures),
        "messages": analyzer_failures,
        "result": "PASS" if not analyzer_failures else "FAIL",
    }

    # 3. Structural coverage with gcov (host reference only, not MC/DC).
    coverage_dir = build_dir / "coverage"
    coverage_dir.mkdir()
    coverage_binary = coverage_dir / "test_coverage"
    coverage_build = _run(
        [
            "gcc",
            *STRICT_FLAGS,
            "-O0",
            "-g",
            "--coverage",
            *include_args,
            *source_args,
            "-lm",
            "-o",
            str(coverage_binary),
        ],
        FIRMWARE_DIR,
    )
    coverage: dict[str, Any]
    if coverage_build.returncode == 0:
        coverage_run = _run([str(coverage_binary)], FIRMWARE_DIR)
        gcno_files = sorted(path.name for path in coverage_dir.glob("*.gcno"))
        gcov_run = _run(["gcov", "-b", "-c", *gcno_files], coverage_dir)
        parsed = _parse_gcov_summary(gcov_run.stdout)
        files: list[dict[str, Any]] = []
        lines_covered = 0
        lines_total = 0
        branches_taken = 0
        branches_total = 0
        for name in sorted(parsed):
            entry = parsed[name]
            files.append(
                {
                    "file": name,
                    "line_percent": entry.get("line_percent", 0.0),
                    "lines_covered": entry.get("lines_covered", 0),
                    "lines_total": entry.get("lines_total", 0),
                    "branch_taken_percent": entry.get("branch_percent", 0.0),
                }
            )
            lines_covered += int(entry.get("lines_covered", 0))
            lines_total += int(entry.get("lines_total", 0))
            branches_taken += int(entry.get("branches_taken", 0))
            branches_total += int(entry.get("branches_total", 0))
        line_percent = round(100.0 * lines_covered / lines_total, 2) if lines_total else 0.0
        branch_percent = (
            round(100.0 * branches_taken / branches_total, 2) if branches_total else 0.0
        )
        coverage_passed = (
            coverage_run.returncode == 0
            and gcov_run.returncode == 0
            and len(files) == len(sources)
            and line_percent >= LINE_COVERAGE_THRESHOLD
            and branch_percent >= BRANCH_TAKEN_THRESHOLD
        )
        coverage = {
            "tool": "gcov",
            "scope": "firmware/src/*.c host test harness",
            "line_percent": line_percent,
            "lines_covered": lines_covered,
            "lines_total": lines_total,
            "branch_taken_percent": branch_percent,
            "branches_taken": branches_taken,
            "branches_total": branches_total,
            "line_threshold_percent": LINE_COVERAGE_THRESHOLD,
            "branch_taken_threshold_percent": BRANCH_TAKEN_THRESHOLD,
            "files": files,
            "result": "PASS" if coverage_passed else "FAIL",
        }
    else:
        coverage = {
            "tool": "gcov",
            "line_percent": 0.0,
            "line_threshold_percent": LINE_COVERAGE_THRESHOLD,
            "branch_taken_threshold_percent": BRANCH_TAKEN_THRESHOLD,
            "files": [],
            "result": "FAIL",
            "message": coverage_build.stderr,
        }

    rule_scan = _rule_scan()
    ubsan = _run_ubsan(build_dir, include_args, source_args)
    stack_usage = _run_stack_usage(build_dir)
    arm_compiler = shutil.which("arm-none-eabi-gcc")
    target_hal = FIRMWARE_DIR / "target" / "hal_target_stm32h7.c"
    vendor_hal_present = (
        any((FIRMWARE_DIR / "target" / "vendor").glob("stm32h7xx_hal.h"))
        if (FIRMWARE_DIR / "target" / "vendor").exists()
        else False
    )
    target_build = {
        "toolchain": "arm-none-eabi-gcc",
        "toolchain_available": arm_compiler is not None,
        "vendor_hal_present": vendor_hal_present,
        "target_hal_mapping_present": target_hal.is_file(),
        "result": "BLOCKED_NOT_EXECUTED",
        "reason": (
            "ARM cross-compiler and STM32CubeH7 vendor HAL/board package are not present; "
            "target build and target timing measurement are planned for P9/external."
            if arm_compiler is None or not vendor_hal_present
            else "Target build command not executed by the host-reference check; use the target toolchain flow."
        ),
    }

    report: dict[str, Any] = {
        "schema_version": "1.0",
        "phase": "P5",
        "revision": "P5-RevA",
        "evidence_level": "HOST_REFERENCE_ONLY_NOT_TARGET_BENCH_HIL_EMC_FIELD",
        "build": {
            "compiler": "gcc",
            "compiler_version": _compiler_version(),
            "standard": "C11",
            "flags": list(STRICT_FLAGS),
            "optimization": "-O1 -g",
            "source_files": len(sources),
            "test_files": len(tests),
            "result": "PASS" if build_ok else "FAIL",
            "stderr": build.stderr.strip(),
        },
        "tests": {
            "passed": passed_lines,
            "failed_tests": failed_tests,
            "checks": checks,
            "failures": failures,
            "result": "PASS" if tests_ok else "FAIL",
        },
        "static_analysis": static_analysis,
        "ubsan": ubsan,
        "coverage": coverage,
        "stack_usage": stack_usage,
        "rule_scan": rule_scan,
        "target_build": target_build,
    }
    report_dir.mkdir(parents=True, exist_ok=True)
    (report_dir / "host_verification.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    _write_markdown(report, report_dir / "host_verification.md")
    return report


def _write_markdown(report: dict[str, Any], path: Path) -> None:
    build = report["build"]
    tests = report["tests"]
    analysis = report["static_analysis"]
    coverage = report["coverage"]
    scan = report["rule_scan"]
    target = report["target_build"]
    lines = [
        "# P5 Host Firmware Verification Report",
        "",
        "- **Evidence level:** Host-reference only; not target, bench, HIL, environmental, EMC or field evidence.",
        "- **Generated by:** `firmware/scripts/run_host_checks.py` (stdlib only).",
        "",
        "## 1. Strict C11 build and host tests",
        "",
        f"- Build: **{build['result']}** with `gcc` `{build['compiler_version']}`, "
        f"{build['source_files']} production sources and {build['test_files']} test sources.",
        f"- Flags: `{' '.join(build['flags'])}`.",
        f"- Host tests: **{tests['result']}** — {tests['passed']} passed, "
        f"{tests['failed_tests']} failed, {tests['checks']} checks, {tests['failures']} failures.",
        "",
        "## 2. Static analysis",
        "",
        f"- Tool: `{analysis['tool']}` over {analysis['files_analyzed']} production source files.",
        f"- Result: **{analysis['result']}**, warnings: {analysis['warnings']}.",
        f"- UBSan host run (`{report['ubsan']['tool']}`): **{report['ubsan']['result']}** "
        f"({report['ubsan'].get('checks', 0)} checks, {report['ubsan'].get('failures', -1)} failures).",
        f"- Host stack usage (`{report['stack_usage']['tool']}`, x86-64 reference only): "
        f"max {report['stack_usage']['max_stack_bytes']} bytes per function across "
        f"{report['stack_usage']['functions_measured']} functions, result "
        f"**{report['stack_usage']['result']}**.",
        "",
        "## 3. Host structural coverage",
        "",
        f"- Tool: `{coverage['tool']}`; lines {coverage['lines_covered']}/"
        f"{coverage['lines_total']} = **{coverage['line_percent']}%** "
        f"(threshold {coverage['line_threshold_percent']}%), result **{coverage['result']}**.",
        f"- Branches taken at least once: **{coverage['branch_taken_percent']}%** "
        f"(threshold {coverage['branch_taken_threshold_percent']}%).",
        "- Host structural coverage only; not target coverage and not qualified MC/DC.",
        "",
        "| Source file | Lines | Line % | Branch taken % |",
        "| :--- | :---: | :---: | :---: |",
    ]
    for entry in coverage["files"]:
        lines.append(
            f"| `{entry['file']}` | {entry['lines_covered']}/{entry['lines_total']} | "
            f"{entry['line_percent']} | {entry['branch_taken_percent']} |"
        )
    lines.extend(
        [
            "",
            "## 4. Boundary and single-release-path rule scan",
            "",
            f"- Files scanned: {scan['files_scanned']}; forbidden identifiers: "
            f"{scan['forbidden_identifiers']}; unauthorized protected-HAL calls: "
            f"{len(scan['unauthorized_calls'])}.",
            f"- Protected functions: {', '.join(f'`{item}`' for item in scan['protected_functions'])}.",
            f"- Definitions: {', '.join(f'`{item}`' for item in scan['protected_definitions'])} "
            f"(allowed: {', '.join(f'`{item}`' for item in scan['definition_files_allowed'])}).",
            "- Callers: "
            + ", ".join(
                f"`{name}` → {', '.join(f'`{caller}`' for caller in callers)}"
                for name, callers in scan["callers"].items()
            )
            + f". Result **{scan['result']}**.",
            "",
            "## 5. Target build status",
            "",
            f"- Result: **{target['result']}** — {target['reason']}",
            f"- `arm-none-eabi-gcc` available: {target['toolchain_available']}; "
            f"vendor STM32CubeH7 HAL present: {target['vendor_hal_present']}; "
            f"target HAL mapping present: {target['target_hal_mapping_present']}.",
            "",
        ]
    )
    path.write_text("\n".join(lines), encoding="utf-8")


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--report-dir",
        type=Path,
        default=DEFAULT_REPORT_DIR,
        help="Directory for host_verification.json and host_verification.md.",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    report = _run_host_checks(args.report_dir)
    print(
        "P5 host checks: "
        f"build={report['build']['result']} tests={report['tests']['result']} "
        f"checks={report['tests']['checks']} analyzer={report['static_analysis']['result']} "
        f"coverage_lines={report['coverage'].get('line_percent', 0.0)}% "
        f"ubsan={report['ubsan']['result']} "
        f"stack_max={report['stack_usage']['max_stack_bytes']}B "
        f"rule_scan={report['rule_scan']['result']} "
        f"target_build={report['target_build']['result']}"
    )
    passed = all(
        (
            report["build"]["result"] == "PASS",
            report["tests"]["result"] == "PASS",
            report["static_analysis"]["result"] == "PASS",
            report["ubsan"]["result"] == "PASS",
            report["stack_usage"]["result"] == "PASS",
            report["coverage"]["result"] == "PASS",
            report["rule_scan"]["result"] == "PASS",
        )
    )
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
