#!/usr/bin/env python3
"""Validate the P5 embedded-control, firmware and avionics baseline for Project 02."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
import sys
from pathlib import Path
from typing import Any, Sequence

PROJECT_ROOT = Path(__file__).resolve().parents[2]
P5 = Path("05-embedded-control-and-avionics")
FIRMWARE = P5 / "firmware"

REQUIRED_P5_DOCS: tuple[str, ...] = (
    f"{P5}/README.md",
    f"{P5}/architecture/firmware_architecture.md",
    f"{P5}/architecture/dual_processor_partition_and_ipc.md",
    f"{P5}/electronics/pcb_design_intent.md",
    f"{P5}/cdr_input/p5_cdr_checklist.md",
    f"{FIRMWARE}/README.md",
    f"{P5}/analysis/run_p5_analysis.py",
    f"{P5}/data/p5_parameters.json",
    f"{P5}/data/p5_analysis_results.json",
    f"{P5}/data/p5_task_timing.csv",
    f"{P5}/data/p5_ipc_contract.csv",
    f"{P5}/data/p5_memory_map.csv",
    f"{P5}/data/p5_traceability.csv",
    f"{FIRMWARE}/scripts/run_host_checks.py",
    f"{FIRMWARE}/reports/host_verification.json",
    f"{FIRMWARE}/reports/host_verification.md",
    str(FIRMWARE / "include" / "mkr_config.h"),
    str(FIRMWARE / "target" / "hal_target_stm32h7.c"),
    str(FIRMWARE / "target" / "target_pinmap.h"),
    "12-results-and-evidence/p5/p5_verification_summary.md",
)

REQUIRED_SOURCES: tuple[str, ...] = (
    "app.c",
    "bms.c",
    "config_store.c",
    "crc.c",
    "gait.c",
    "hal_sim.c",
    "ipc.c",
    "log.c",
    "motor.c",
    "payload_gate.c",
    "scheduler.c",
    "watchdog.c",
)

REQUIRED_TESTS: tuple[str, ...] = (
    "test_app.c",
    "test_bms.c",
    "test_config.c",
    "test_gait.c",
    "test_ipc.c",
    "test_log.c",
    "test_main.c",
    "test_motor.c",
    "test_payload_gate.c",
    "test_scheduler.c",
)

REQUIRED_HEADINGS: dict[str, tuple[str, ...]] = {
    f"{P5}/README.md": (
        "## 1. Summary",
        "## 2. Scope boundary",
        "## 3. Deliverables",
        "## 4. Key results",
        "## 5. Open actions carried forward",
        "## 6. Honesty rule",
    ),
    f"{P5}/architecture/firmware_architecture.md": (
        "## 1. Design goals and boundary",
        "## 2. Module map",
        "## 3. Execution model and timing budget",
        "## 4. Application integration and safe state",
        "## 5. Placement gate: single release path",
        "## 6. Gait, motor and BMS interface",
        "## 7. Host verification and target status",
        "## 8. Limitations",
    ),
    f"{P5}/architecture/dual_processor_partition_and_ipc.md": (
        "## 1. Partition principle",
        "## 2. Physical and logical interfaces",
        "## 3. IPC frame format and validation",
        "## 4. Heartbeat, freshness and failure handling",
        "## 5. Boot, ownership and authority handover",
        "## 6. Protocol timing and load analysis",
        "## 7. Security and non-covert constraints",
    ),
    f"{P5}/electronics/pcb_design_intent.md": (
        "## 1. Board partition",
        "## 2. MCU pin and peripheral map (design intent)",
        "## 3. Safety-chain and payload-energy circuits",
        "## 4. PCB layout and manufacturability intent",
        "## 5. Verification checklist and limitations",
    ),
    f"{P5}/cdr_input/p5_cdr_checklist.md": (
        "## 1. Exit criteria",
        "## 2. P5 deliverables",
        "## 3. Safety boundary checks",
        "## 4. Open actions",
        "## 5. Gate recommendation",
    ),
    f"{FIRMWARE}/README.md": (
        "## Layout",
        "## Run host checks",
        "## Safety boundary",
        "## Target status",
    ),
    "12-results-and-evidence/p5/p5_verification_summary.md": (
        "## 1. Executed commands and results",
        "## 2. Key computed results",
        "## 3. Not executed",
        "## 4. P5 test inventory",
        "## 5. Limitations and open items",
    ),
}

REQUIRED_PHRASES: dict[str, tuple[str, ...]] = {
    f"{P5}/README.md": (
        "blocked_not_executed",
        "not executed",
        "no bench",
        "no target",
        "single placement gate",
        "proposed",
    ),
    f"{P5}/architecture/firmware_architecture.md": (
        "host-reference",
        "not executed",
        "no target",
        "no bench",
        "41.9 %",
        "58.1 %",
        "2.5 j",
        "proposed",
    ),
    f"{P5}/architecture/dual_processor_partition_and_ipc.md": (
        "no electrical path",
        "advisory only",
        "100 ms",
        "300 ms",
        "not implemented",
        "reserved",
        "not executed",
    ),
    f"{P5}/electronics/pcb_design_intent.md": (
        "not released for production",
        "design intent only",
        "no schematic",
        "not executed",
        "planned_not_executed",
        "blocked_not_executed",
    ),
    f"{P5}/cdr_input/p5_cdr_checklist.md": (
        "self-assessed pass",
        "blocked_not_executed",
        "no certification",
        "not executed",
    ),
    f"{FIRMWARE}/README.md": (
        "blocked_not_executed",
        "not executed",
        "no dynamic allocation",
    ),
    "12-results-and-evidence/p5/p5_verification_summary.md": (
        "not executed",
        "no bench",
        "blocked_not_executed",
        "4,449 checks",
        "94.74",
        "80.99",
    ),
}

BACKTICK_RE = re.compile(r"(?<!`)`([^`\n]+)`(?!`)")
FORBIDDEN_IDENTIFIER_RE = re.compile(
    r"(?:^|[._-])(mine|landmine|pyro|pyrotechnic|explosive|incendiary|weapon|effector|"
    r"targeting|engagement|munition|warhead|camo|camouflage|stealth|covert)(?:[._-]|$)",
    re.IGNORECASE,
)
IDENTIFIER_RE = re.compile(r"\b[A-Za-z_][A-Za-z0-9_]*\b")
PROTECTED_HAL_FUNCTIONS = ("hal_latch_enable_set", "hal_set_cell_driver")
ALLOWED_PROTECTED_DEFINITIONS = {
    "src/hal_sim.c",
    "target/hal_target_stm32h7.c",
}
ALLOWED_PROTECTED_CALLERS = {
    "src/hal_sim.c",
    "src/payload_gate.c",
    "target/hal_target_stm32h7.c",
}
DYNAMIC_ALLOC_RE = re.compile(r"\b(malloc|calloc|realloc|free)\s*\(")

EXTRA_IPC_HEADER_CONSTANTS: dict[str, int] = {
    "MKR_IPC_HEADER_BYTES": 16,
    "MKR_IPC_CRC_BYTES": 4,
    "MKR_IPC_ADVISORY_PAYLOAD_BYTES": 16,
    "MKR_IPC_TELEMETRY_PAYLOAD_BYTES": 24,
    "MKR_IPC_MAX_PAYLOAD_BYTES": 42,
    "MKR_IPC_FLAG_MASK": 0x00FF,
}

TASK_COLUMNS = [
    "task",
    "component",
    "rate_hz",
    "period_us",
    "budget_us",
    "response_margin_us",
    "cpu_utilization_percent",
    "executions_per_hyperperiod",
    "safety_relevant",
    "budget_fits_period",
]
IPC_COLUMNS = [
    "message",
    "enum",
    "direction",
    "rate_hz",
    "payload_bytes",
    "frame_bytes",
    "bandwidth_bytes_s",
    "bandwidth_kbit_s",
    "timeout_ms",
    "implemented",
    "fits_max_frame",
    "authority",
]
MEMORY_COLUMNS = ["symbol", "bytes", "note"]
TRACE_COLUMNS = [
    "artifact_id",
    "artifact",
    "path",
    "evidence_path",
    "requirements",
    "verification_method",
    "status",
]
EXPECTED_TASK_NAMES = {
    "safety",
    "gait",
    "motor",
    "placement_gate",
    "supervisor",
    "env_bms",
    "link",
    "watchdog",
}
EXPECTED_MESSAGE_NAMES = {"ADVISORY", "TELEMETRY", "SITE_STATUS", "ACK"}


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _approx(actual: Any, expected: float, tolerance: float = 1e-6) -> bool:
    return isinstance(actual, (int, float)) and abs(float(actual) - expected) <= tolerance


def _load_json_object(path: Path, label: str, errors: list[str]) -> dict[str, Any] | None:
    if not path.is_file():
        errors.append(f"missing required P5 file: {label}")
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"{label}: invalid JSON ({exc})")
        return None
    if not isinstance(data, dict):
        errors.append(f"{label}: top-level JSON must be an object")
        return None
    return data


def _read_csv(
    path: Path, columns: list[str], label: str, errors: list[str]
) -> list[dict[str, str]] | None:
    if not path.is_file():
        errors.append(f"missing required P5 file: {label}")
        return None
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != columns:
            errors.append(f"{label}: unexpected columns {reader.fieldnames}")
            return None
        rows = list(reader)
    return rows


def _scan_json_strings(data: Any, label: str, errors: list[str]) -> None:
    if isinstance(data, dict):
        for key, value in data.items():
            if isinstance(key, str) and FORBIDDEN_IDENTIFIER_RE.search(key):
                errors.append(f"{label}: forbidden identifier token in key '{key[:80]}'")
            _scan_json_strings(value, label, errors)
    elif isinstance(data, list):
        for item in data:
            _scan_json_strings(item, label, errors)
    elif isinstance(data, str) and FORBIDDEN_IDENTIFIER_RE.search(data):
        errors.append(f"{label}: forbidden identifier token in '{data[:80]}'")


def _numeric_c_value(raw: str, known: dict[str, float | int]) -> float | int | None:
    token = raw.strip().rstrip(";").strip()
    if not token:
        return None
    if token.startswith(("0x", "0X")):
        return int(token.rstrip("uUlL"), 16)
    product = re.fullmatch(
        r"\(?\s*([A-Za-z_][A-Za-z0-9_]*)\s*\*\s*([A-Za-z_][A-Za-z0-9_]*)\s*\)?", token
    )
    if product is not None:
        left = known.get(product.group(1))
        right = known.get(product.group(2))
        if left is None or right is None:
            return None
        return int(left * right)
    if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", token):
        value = known.get(token)
        return value
    cleaned = token.rstrip("uUlL")
    if re.fullmatch(r"-?\d+", cleaned):
        return int(cleaned)
    if re.fullmatch(r"-?\d+\.\d*f?", cleaned) or re.fullmatch(r"-?\d+[eE][+-]?\d+f?", cleaned):
        return float(cleaned.rstrip("fF"))
    if re.fullmatch(r"-?\d+f", cleaned):
        return float(cleaned.rstrip("fF"))
    return None


def _parse_c_defines(path: Path) -> dict[str, int | float]:
    values: dict[str, int | float] = {}
    if not path.is_file():
        return values
    for line in path.read_text(encoding="utf-8").splitlines():
        match = re.match(r"^\s*#define\s+(MKR_[A-Za-z0-9_]+)\s+(.+?)\s*$", line)
        if match is None:
            continue
        name = match.group(1)
        raw = match.group(2).split("/*", 1)[0].strip()
        if not raw:
            continue
        parsed = _numeric_c_value(raw, values)
        if parsed is not None:
            values[name] = parsed
    return values


def _strip_c_comments_and_strings(text: str) -> str:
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
        else:
            if char == "\\":
                index += 2
            elif char == "'":
                state = "code"
                index += 1
            else:
                index += 1
    return "".join(output)


def _firmware_inventory(project_root: Path) -> dict[str, Any]:
    firmware = project_root / FIRMWARE
    groups = {
        "production_sources": sorted((firmware / "src").glob("*.c")),
        "headers": sorted((firmware / "include").glob("*.h")),
        "test_sources": sorted((firmware / "tests").glob("*.c")),
        "test_headers": sorted((firmware / "tests").glob("*.h")),
        "target_files": sorted(
            path for pattern in ("*.c", "*.h") for path in (firmware / "target").glob(pattern)
        ),
    }
    files: list[dict[str, Any]] = []
    digest = hashlib.sha256()
    for group, paths in groups.items():
        for path in paths:
            relative = path.relative_to(firmware).as_posix()
            text = path.read_text(encoding="utf-8")
            file_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()
            files.append(
                {
                    "group": group,
                    "path": relative,
                    "lines": len(text.splitlines()),
                    "sha256": file_hash,
                }
            )
            digest.update(relative.encode("utf-8"))
            digest.update(b"\0")
            digest.update(file_hash.encode("ascii"))
            digest.update(b"\n")
    return {
        "counts": {group: len(paths) for group, paths in groups.items()},
        "files": files,
        "total_files": len(files),
        "total_lines": sum(int(item["lines"]) for item in files),
        "tree_sha256": digest.hexdigest(),
    }


def _scan_firmware(project_root: Path) -> dict[str, Any]:
    firmware = project_root / FIRMWARE
    files = sorted(
        path
        for folder in ("include", "src", "tests", "target")
        for pattern in ("*.c", "*.h")
        for path in (firmware / folder).glob(pattern)
    )
    forbidden_hits: list[str] = []
    dynamic_alloc_hits: list[str] = []
    definitions: set[str] = set()
    callers: dict[str, set[str]] = {name: set() for name in PROTECTED_HAL_FUNCTIONS}
    for path in files:
        relative = path.relative_to(firmware).as_posix()
        raw = path.read_text(encoding="utf-8")
        code = _strip_c_comments_and_strings(raw)
        for identifier in IDENTIFIER_RE.findall(code):
            if FORBIDDEN_IDENTIFIER_RE.search(identifier):
                forbidden_hits.append(f"{relative}:{identifier}")
        if path.suffix == ".c" and relative.startswith("src/"):
            for match in DYNAMIC_ALLOC_RE.findall(code):
                dynamic_alloc_hits.append(f"{relative}:{match}")
        if path.suffix == ".c":
            for name in PROTECTED_HAL_FUNCTIONS:
                if re.search(rf"\bbool\s+{name}\s*\(", raw):
                    definitions.add(relative)
                if re.search(rf"\b{name}\s*\(", code):
                    callers[name].add(relative)
    unauthorized = sorted(
        f"{caller}:{name}"
        for name, caller_set in callers.items()
        for caller in caller_set
        if caller not in ALLOWED_PROTECTED_CALLERS
    )
    missing_payload_caller = sorted(
        name for name, caller_set in callers.items() if "src/payload_gate.c" not in caller_set
    )
    definitions_ok = definitions == ALLOWED_PROTECTED_DEFINITIONS and all(
        caller == "src/payload_gate.c"
        for name, caller_set in callers.items()
        for caller in caller_set
        if caller not in definitions
    )
    return {
        "files_scanned": len(files),
        "forbidden_hits": forbidden_hits,
        "dynamic_alloc_hits": dynamic_alloc_hits,
        "definitions": sorted(definitions),
        "callers": {name: sorted(caller_set) for name, caller_set in callers.items()},
        "unauthorized": unauthorized,
        "missing_payload_caller": missing_payload_caller,
        "definitions_ok": definitions_ok,
        "passed": (
            not forbidden_hits
            and not dynamic_alloc_hits
            and not unauthorized
            and not missing_payload_caller
            and definitions_ok
        ),
    }


def _validate_docs(project_root: Path, errors: list[str]) -> None:
    for relative in REQUIRED_P5_DOCS:
        if not (project_root / relative).is_file():
            errors.append(f"missing required P5 file: {relative}")
    for phase in ("P2", "P3", "P4", "P5"):
        if not (project_root / "12-results-and-evidence" / phase.lower()).is_dir():
            errors.append(f"missing evidence directory for {phase}")
    for module in REQUIRED_SOURCES:
        if not (project_root / FIRMWARE / "src" / module).is_file():
            errors.append(f"missing required P5 source: {FIRMWARE}/src/{module}")
    for test in REQUIRED_TESTS:
        if not (project_root / FIRMWARE / "tests" / test).is_file():
            errors.append(f"missing required P5 test: {FIRMWARE}/tests/{test}")
    for relative, headings in REQUIRED_HEADINGS.items():
        path = project_root / relative
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for heading in headings:
            if heading not in text:
                errors.append(f"{relative}: missing heading '{heading}'")
    for relative, phrases in REQUIRED_PHRASES.items():
        path = project_root / relative
        if not path.is_file():
            continue
        lowered = path.read_text(encoding="utf-8", errors="replace").lower()
        for phrase in phrases:
            if phrase.lower() not in lowered:
                errors.append(f"{relative}: missing required phrase '{phrase}'")
    for relative in sorted(set(REQUIRED_P5_DOCS) | {str(P5 / "cdr_input/p5_cdr_checklist.md")}):
        path = project_root / relative
        if path.suffix != ".md" or not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for token in BACKTICK_RE.findall(text):
            if FORBIDDEN_IDENTIFIER_RE.search(token):
                errors.append(f"{relative}: forbidden identifier token in `{token}`")


def _validate_header_crosscheck(
    project_root: Path, params: dict[str, Any], errors: list[str]
) -> None:
    config_header = project_root / FIRMWARE / "include" / "mkr_config.h"
    header_values = _parse_c_defines(config_header)
    constants = params.get("firmware_constants")
    if not isinstance(constants, dict) or not constants:
        errors.append("p5_parameters.json: missing firmware_constants")
        return
    if not header_values:
        errors.append("mkr_config.h: no numeric MKR_* constants parsed")
        return
    for name, expected in constants.items():
        if name not in header_values:
            errors.append(f"mkr_config.h: missing constant {name}")
            continue
        actual = header_values[name]
        if isinstance(expected, float) or isinstance(actual, float):
            if not _approx(actual, float(expected), 1e-6):
                errors.append(
                    f"mkr_config.h: {name}={actual} does not match p5_parameters.json {expected}"
                )
        elif int(actual) != int(expected):
            errors.append(
                f"mkr_config.h: {name}={actual} does not match p5_parameters.json {expected}"
            )
    extra = sorted(set(header_values) - set(constants))
    if extra:
        errors.append(f"mkr_config.h: constants not recorded in p5_parameters.json: {extra}")

    header_values = _parse_c_defines(project_root / FIRMWARE / "include" / "mkr_hal.h")
    if header_values:
        errors.append(
            "mkr_hal.h: unexpected numeric MKR_* constants parsed; expected enum/uses only"
        )

    ipc_header = _parse_c_defines(project_root / FIRMWARE / "include" / "mkr_ipc.h")
    for name, expected in EXTRA_IPC_HEADER_CONSTANTS.items():
        if name not in ipc_header:
            errors.append(f"mkr_ipc.h: missing numeric constant {name}")
        elif int(float(ipc_header[name])) != expected:
            errors.append(f"mkr_ipc.h: {name}={ipc_header[name]} expected {expected}")
    ipc = params.get("ipc")
    if isinstance(ipc, dict):
        for key, constant in (
            ("header_bytes", "MKR_IPC_HEADER_BYTES"),
            ("crc_bytes", "MKR_IPC_CRC_BYTES"),
            ("max_payload_bytes", "MKR_IPC_MAX_PAYLOAD_BYTES"),
        ):
            if key in ipc and constant in ipc_header and int(ipc[key]) != int(ipc_header[constant]):
                errors.append(f"p5_parameters.json: ipc.{key} does not match mkr_ipc.h {constant}")

    ipc_c = (project_root / FIRMWARE / "src" / "ipc.c").read_text(encoding="utf-8")
    for literal in ("0.6f", "3.0f", "4095u", "uint16_t payload_length"):
        if literal not in ipc_c:
            errors.append(f"src/ipc.c: expected validation token '{literal}' not found")


def _validate_inventory_and_hashes(
    project_root: Path,
    params: dict[str, Any],
    results: dict[str, Any],
    errors: list[str],
) -> None:
    inputs = results.get("inputs")
    if not isinstance(inputs, dict):
        errors.append("p5_analysis_results.json: missing inputs")
    else:
        if inputs.get("parameters_sha256") != _sha256(
            project_root / P5 / "data" / "p5_parameters.json"
        ):
            errors.append(
                "p5_analysis_results.json: stale inputs.parameters_sha256 (re-run run_p5_analysis.py)"
            )
        script = project_root / P5 / "analysis" / "run_p5_analysis.py"
        if script.is_file() and inputs.get("analysis_script_sha256") != _sha256(script):
            errors.append(
                "p5_analysis_results.json: stale inputs.analysis_script_sha256 (re-run run_p5_analysis.py)"
            )
    inventory = _firmware_inventory(project_root)
    recorded = results.get("firmware", {}).get("inventory")
    if not isinstance(recorded, dict):
        errors.append("p5_analysis_results.json: missing firmware.inventory")
        return
    if recorded.get("tree_sha256") != inventory["tree_sha256"]:
        errors.append(
            "p5_analysis_results.json: stale inputs.firmware_tree_sha256 (re-run run_p5_analysis.py)"
        )
    if isinstance(inputs, dict) and inputs.get("firmware_tree_sha256") != inventory["tree_sha256"]:
        errors.append(
            "p5_analysis_results.json: inputs.firmware_tree_sha256 does not match firmware tree"
        )
    if recorded.get("counts") != inventory["counts"]:
        errors.append("p5_analysis_results.json: firmware inventory counts do not match files")
    if (
        recorded.get("files") != inventory["files"]
        or recorded.get("total_files") != inventory["total_files"]
        or recorded.get("total_lines") != inventory["total_lines"]
    ):
        errors.append("p5_analysis_results.json: firmware inventory file list/hash mismatch")
    firmware = params.get("firmware")
    if not isinstance(firmware, dict):
        errors.append("p5_parameters.json: missing firmware block")
        return
    if not isinstance(firmware.get("target_files"), list):
        errors.append("p5_parameters.json: firmware.target_files must be a list")
    if inventory["counts"]["production_sources"] != firmware.get("production_sources"):
        errors.append("firmware inventory: production source count mismatch")
    if inventory["counts"]["headers"] != firmware.get("headers"):
        errors.append("firmware inventory: header count mismatch")
    if inventory["counts"]["test_sources"] != firmware.get("test_sources"):
        errors.append("firmware inventory: test source count mismatch")
    if inventory["counts"]["test_headers"] != firmware.get("test_headers"):
        errors.append("firmware inventory: test header count mismatch")
    if inventory["counts"]["target_files"] != 2:
        errors.append("firmware inventory: expected 2 target mapping files")


def _validate_tests(
    project_root: Path, params: dict[str, Any], results: dict[str, Any], errors: list[str]
) -> None:
    firmware = project_root / FIRMWARE
    runner_text = (firmware / "tests" / "test_main.c").read_text(encoding="utf-8")
    registered = [
        line.strip()[len("RUN(") : line.strip().index(")")]
        for line in runner_text.splitlines()
        if line.strip().startswith("RUN(test_")
    ]
    defined: list[str] = []
    for path in sorted((firmware / "tests").glob("test_*.c")):
        for line in path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if stripped.startswith("void test_") and "(" in stripped:
                defined.append(stripped[len("void ") : stripped.index("(", len("void "))].strip())
    expected = params.get("host_verification", {}).get("expected_test_count")
    if len(registered) != expected:
        errors.append(f"firmware tests: {len(registered)} registered tests, expected {expected}")
    if set(registered) != set(defined) or len(registered) != len(set(registered)):
        errors.append("firmware tests: registered tests do not match test definitions")
    recorded = results.get("firmware", {}).get("tests")
    if not isinstance(recorded, dict):
        errors.append("p5_analysis_results.json: missing firmware.tests")
        return
    if recorded.get("registered") != registered:
        errors.append("p5_analysis_results.json: firmware.tests.registered mismatch")
    if recorded.get("registered_count") != len(registered) or recorded.get("passes") is not True:
        errors.append("p5_analysis_results.json: test inventory count/pass mismatch")


def _validate_tasks(
    project_root: Path, params: dict[str, Any], results: dict[str, Any], errors: list[str]
) -> dict[str, Any] | None:
    constants = params.get("firmware_constants", {})
    task_plan = params.get("task_plan")
    recorded = results.get("task_timing")
    if not isinstance(task_plan, list) or not isinstance(recorded, dict):
        errors.append("p5_analysis_results.json: missing task_timing")
        return None
    rows = _read_csv(
        project_root / P5 / "data" / "p5_task_timing.csv",
        TASK_COLUMNS,
        "p5_task_timing.csv",
        errors,
    )
    if rows is None:
        return None
    expected_rows: dict[str, dict[str, Any]] = {}
    periods: list[int] = []
    for plan in task_plan:
        rate = int(constants[plan["rate_macro"]])
        budget = int(constants[plan["budget_macro"]])
        period = 1000000 // rate
        periods.append(period)
        expected_rows[str(plan["name"])] = {
            "task": plan["name"],
            "component": plan["component"],
            "rate_hz": rate,
            "period_us": period,
            "budget_us": budget,
            "response_margin_us": period - budget,
            "cpu_utilization_percent": round(100.0 * budget / period, 6),
            "safety_relevant": bool(plan["safety_relevant"]),
            "responsibility": plan["responsibility"],
            "budget_fits_period": budget < period,
        }
    if len(task_plan) != 8 or {str(plan["name"]) for plan in task_plan} != EXPECTED_TASK_NAMES:
        errors.append("p5_parameters.json: task_plan must define the 8 expected tasks")
    if len(rows) != len(task_plan):
        errors.append("p5_task_timing.csv: row count does not match task_plan")
    for row in rows:
        name = row.get("task", "")
        expected = expected_rows.get(name)
        if expected is None:
            errors.append(f"p5_task_timing.csv: unexpected task '{name}'")
            continue
        for column in (
            "component",
            "rate_hz",
            "period_us",
            "budget_us",
            "response_margin_us",
            "safety_relevant",
            "budget_fits_period",
        ):
            if str(expected[column]) != row[column]:
                errors.append(
                    f"p5_task_timing.csv: {name}.{column}={row[column]} expected {expected[column]}"
                )
        if not _approx(
            float(row["cpu_utilization_percent"]), float(expected["cpu_utilization_percent"]), 0.001
        ):
            errors.append(f"p5_task_timing.csv: {name} cpu utilization mismatch")
        if int(row["period_us"]) <= int(row["budget_us"]) or row["budget_fits_period"] != "True":
            errors.append(f"p5_task_timing.csv: {name} budget must be smaller than period")

    hyperperiod = math.lcm(*periods)
    used = 0
    for name, expected in expected_rows.items():
        executions = hyperperiod // int(expected["period_us"])
        expected["executions_per_hyperperiod"] = executions
        used += executions * int(expected["budget_us"])
    utilization = round(100.0 * used / hyperperiod, 6)
    headroom = round(100.0 - utilization, 6)
    base_rate = int(constants["MKR_SCHEDULER_BASE_RATE_HZ"])
    base_period = 1000000 // base_rate
    if recorded.get("base_rate_hz") != base_rate or recorded.get("base_period_us") != base_period:
        errors.append("p5_analysis_results.json: task_timing base rate mismatch")
    if recorded.get("hyperperiod_us") != hyperperiod:
        errors.append("p5_analysis_results.json: task_timing hyperperiod mismatch")
    if not _approx(recorded.get("budget_used_us"), used, 1e-6):
        errors.append("p5_analysis_results.json: task_timing budget_used_us mismatch")
    if not _approx(recorded.get("budget_utilization_percent"), utilization, 0.001):
        errors.append("p5_analysis_results.json: task_timing budget utilization mismatch")
    if not _approx(recorded.get("headroom_percent"), headroom, 0.001):
        errors.append("p5_analysis_results.json: task_timing headroom mismatch")
    if recorded.get("all_periods_multiple_of_base") is not True:
        errors.append("p5_analysis_results.json: task periods must be multiples of base tick")
    if recorded.get("passes") is not True:
        errors.append("p5_analysis_results.json: task_timing must pass")
    if not all(period % base_period == 0 for period in periods):
        errors.append("p5_parameters.json: task periods must be integer multiples of base tick")
    result_rows = {
        row.get("task"): row for row in recorded.get("rows", []) if isinstance(row, dict)
    }
    if set(result_rows) != EXPECTED_TASK_NAMES or len(recorded.get("rows", [])) != 8:
        errors.append("p5_analysis_results.json: task_timing rows must cover 8 tasks")
    for name, expected in expected_rows.items():
        row_entry = result_rows.get(name)
        if row_entry is None:
            continue
        for key in ("period_us", "budget_us", "executions_per_hyperperiod", "component"):
            if row_entry.get(key) != expected[key]:
                errors.append(f"p5_analysis_results.json: task_timing row {name}.{key} mismatch")
        if not _approx(
            row_entry.get("cpu_utilization_percent"), expected["cpu_utilization_percent"], 0.001
        ):
            errors.append(f"p5_analysis_results.json: task_timing row {name} utilization mismatch")
    return {
        "hyperperiod": hyperperiod,
        "used": used,
        "utilization": utilization,
        "headroom": headroom,
        "base_period": base_period,
    }


def _validate_watchdog_ipc(
    project_root: Path, params: dict[str, Any], results: dict[str, Any], errors: list[str]
) -> None:
    constants = params.get("firmware_constants", {})
    timing = results.get("task_timing", {})
    base_period_us = int(timing.get("base_period_us", 0)) if isinstance(timing, dict) else 0
    timeout = int(constants["MKR_WATCHDOG_TIMEOUT_MS"])
    base_ms = base_period_us / 1000.0
    recorded = results.get("watchdog")
    if not isinstance(recorded, dict):
        errors.append("p5_analysis_results.json: missing watchdog")
    else:
        if recorded.get("timeout_ms") != timeout or not _approx(
            recorded.get("base_period_ms"), base_ms, 1e-6
        ):
            errors.append("p5_analysis_results.json: watchdog timeout/base period mismatch")
        if not _approx(recorded.get("margin_ms"), timeout - base_ms, 1e-6):
            errors.append("p5_analysis_results.json: watchdog margin mismatch")
        if not _approx(recorded.get("margin_percent"), 100.0 * (timeout - base_ms) / timeout, 0.01):
            errors.append("p5_analysis_results.json: watchdog margin percent mismatch")
        if recorded.get("passes") is not True or not ((timeout - base_ms) > 0):
            errors.append("p5_analysis_results.json: watchdog margin must be positive/pass")

    ipc_params = params.get("ipc")
    recorded = results.get("ipc")
    if not isinstance(ipc_params, dict) or not isinstance(recorded, dict):
        errors.append("p5_analysis_results.json: missing ipc block")
        return
    rows = _read_csv(
        project_root / P5 / "data" / "p5_ipc_contract.csv",
        IPC_COLUMNS,
        "p5_ipc_contract.csv",
        errors,
    )
    if rows is None:
        return
    header = int(ipc_params["header_bytes"])
    crc = int(ipc_params["crc_bytes"])
    max_payload = int(constants["MKR_IPC_MAX_PAYLOAD_BYTES"])
    max_frame = int(constants["MKR_IPC_MAX_FRAME_BYTES"])
    messages = ipc_params.get("messages")
    if not isinstance(messages, list) or len(messages) != 4:
        errors.append("p5_parameters.json: ipc.messages must define 4 typed frames")
        return
    expected: dict[str, dict[str, Any]] = {}
    total = 0.0
    for message in messages:
        payload = int(message["payload_bytes"])
        frame = header + payload + crc
        rate = int(message["rate_hz"])
        bandwidth = frame * rate
        total += bandwidth
        expected[str(message["message"])] = {
            "enum": message["enum"],
            "direction": message["direction"],
            "rate_hz": rate,
            "payload_bytes": payload,
            "frame_bytes": frame,
            "bandwidth_bytes_s": bandwidth,
            "bandwidth_kbit_s": round(bandwidth * 8.0 / 1000.0, 6),
            "timeout_ms": int(message["timeout_ms"]),
            "implemented": bool(message["implemented"]),
            "authority": message["authority"],
            "fits_max_frame": frame <= max_frame,
        }
    if {str(message["message"]) for message in messages} != EXPECTED_MESSAGE_NAMES or len(
        rows
    ) != 4:
        errors.append("p5_ipc_contract.csv: must cover 4 expected message types")
    if len(rows) != 4:
        return
    for row in rows:
        name = row.get("message", "")
        item = expected.get(name)
        if item is None:
            errors.append(f"p5_ipc_contract.csv: unexpected message '{name}'")
            continue
        for column in (
            "enum",
            "direction",
            "rate_hz",
            "payload_bytes",
            "frame_bytes",
            "timeout_ms",
            "implemented",
            "fits_max_frame",
        ):
            if str(item[column]) != row[column]:
                errors.append(
                    f"p5_ipc_contract.csv: {name}.{column}={row[column]} expected {item[column]}"
                )
        if not _approx(float(row["bandwidth_bytes_s"]), float(item["bandwidth_bytes_s"]), 1e-6):
            errors.append(f"p5_ipc_contract.csv: {name} bandwidth mismatch")
        if not _approx(float(row["bandwidth_kbit_s"]), float(item["bandwidth_kbit_s"]), 1e-3):
            errors.append(f"p5_ipc_contract.csv: {name} kbit bandwidth mismatch")
    if not any(row["message"] == "ADVISORY" and row["implemented"] == "True" for row in rows):
        errors.append("p5_ipc_contract.csv: ADVISORY must be implemented")
    if not any(row["message"] == "TELEMETRY" and row["implemented"] == "True" for row in rows):
        errors.append("p5_ipc_contract.csv: TELEMETRY must be implemented")
    if any(
        row["message"] in {"SITE_STATUS", "ACK"} and row["implemented"] != "False" for row in rows
    ):
        errors.append("p5_ipc_contract.csv: SITE_STATUS/ACK must remain reserved (not implemented)")
    if header != 16 or crc != 4 or max_payload != 42 or max_frame != 64:
        errors.append(
            "p5_parameters.json: IPC header/CRC/payload/frame constants must be 16/4/42/64"
        )
    if max_payload > max_frame or header + max_payload + crc > max_frame:
        errors.append("p5_parameters.json: IPC maximum payload does not fit maximum frame")
    if not all(bool(item["fits_max_frame"]) for item in expected.values()):
        errors.append("p5_parameters.json: an IPC frame exceeds max_frame_bytes")

    heartbeat_rate = float(ipc_params["heartbeat_rate_hz"])
    heartbeat_timeout = int(constants["MKR_IPC_HEARTBEAT_TIMEOUT_MS"])
    frame_timeout = int(constants["MKR_IPC_FRAME_TIMEOUT_MS"])
    advisory = expected["ADVISORY"]
    heartbeat_margin = heartbeat_timeout - int(ipc_params["heartbeat_edges_required"]) * (
        1000.0 / heartbeat_rate
    )
    frame_margin = frame_timeout - (1000.0 / float(advisory["rate_hz"]))
    spi_clock = int(ipc_params["planned_spi_clock_hz"])
    load = round(100.0 * total * 8.0 / float(spi_clock), 6)
    if recorded.get("version") != int(constants["MKR_IPC_VERSION"]):
        errors.append("p5_analysis_results.json: IPC version mismatch")
    for key, value in (
        ("header_bytes", header),
        ("crc_bytes", crc),
        ("max_payload_bytes", max_payload),
        ("max_frame_bytes", max_frame),
        ("frame_timeout_ms", frame_timeout),
        ("heartbeat_timeout_ms", heartbeat_timeout),
        ("implemented_bandwidth_bytes_s", round(total, 6)),
        ("implemented_bandwidth_kbit_s", round(total * 8.0 / 1000.0, 6)),
        ("spi_load_percent", load),
    ):
        if not _approx(
            recorded.get(key), float(value), 0.001 if key == "spi_load_percent" else 1e-6
        ):
            errors.append(f"p5_analysis_results.json: ipc.{key} mismatch (expected {value})")
    if not _approx(recorded.get("heartbeat_edge_margin_ms"), heartbeat_margin, 1e-6):
        errors.append("p5_analysis_results.json: ipc heartbeat edge margin mismatch")
    if not _approx(recorded.get("frame_timeout_margin_ms"), frame_margin, 1e-6):
        errors.append("p5_analysis_results.json: ipc frame timeout margin mismatch")
    if not (heartbeat_margin >= 0.0 and frame_margin > 0.0):
        errors.append("p5_parameters.json: IPC timeout margins must be positive")
    if recorded.get("passes") is not True:
        errors.append("p5_analysis_results.json: ipc.passes must be true")
    result_messages = {
        item.get("message"): item for item in recorded.get("messages", []) if isinstance(item, dict)
    }
    if set(result_messages) != EXPECTED_MESSAGE_NAMES or len(recorded.get("messages", [])) != 4:
        errors.append("p5_analysis_results.json: ipc.messages must cover 4 frames")
    for name, item in expected.items():
        result = result_messages.get(name)
        if result is None:
            continue
        for key in ("frame_bytes", "payload_bytes", "rate_hz", "implemented", "fits_max_frame"):
            if result.get(key) != item[key]:
                errors.append(f"p5_analysis_results.json: ipc message {name}.{key} mismatch")
    ranges = recorded.get("advisory_ranges")
    if ranges != ipc_params.get("advisory_ranges"):
        errors.append("p5_analysis_results.json: advisory range table mismatch")


def _validate_memory(
    project_root: Path, params: dict[str, Any], results: dict[str, Any], errors: list[str]
) -> None:
    memory = params.get("memory")
    recorded = results.get("memory")
    if not isinstance(memory, dict) or not isinstance(recorded, dict):
        errors.append("p5_analysis_results.json: missing memory block")
        return
    structs = memory.get("structs_bytes")
    if not isinstance(structs, dict) or not structs:
        errors.append("p5_parameters.json: missing memory.structs_bytes")
        return
    rows = _read_csv(
        project_root / P5 / "data" / "p5_memory_map.csv",
        MEMORY_COLUMNS,
        "p5_memory_map.csv",
        errors,
    )
    if rows is None:
        return
    if len(rows) != len(structs):
        errors.append("p5_memory_map.csv: row count does not match structs_bytes")
    by_symbol = {row["symbol"]: row for row in rows}
    for symbol, size in structs.items():
        row = by_symbol.get(symbol)
        if row is None or int(row["bytes"]) != int(size):
            errors.append(f"p5_memory_map.csv: {symbol} size mismatch")
    state = int(structs.get("mkr_app_t", 0))
    stack = int(memory["stack_reservation_bytes"])
    heap = int(memory["heap_bytes"])
    total = state + stack + heap
    sram = int(memory["sram_budget_kib"]) * 1024
    utilization = 100.0 * total / sram
    for key, value, tolerance in (
        ("host_reference_state_bytes", state, 1e-6),
        ("stack_reservation_bytes", stack, 1e-6),
        ("heap_bytes", heap, 1e-6),
        ("planned_total_bytes", total, 1e-6),
        ("sram_budget_bytes", sram, 1e-6),
        ("sram_utilization_percent", utilization, 0.001),
    ):
        if not _approx(recorded.get(key), float(value), tolerance):
            errors.append(f"p5_analysis_results.json: memory.{key} mismatch")
    if heap != 0 or recorded.get("passes") is not True:
        errors.append("p5_parameters.json: heap must be zero and memory budget must pass")
    if total > sram:
        errors.append("p5_parameters.json: memory estimate exceeds SRAM budget")
    if recorded.get("target_measurement") != "NOT_EXECUTED":
        errors.append("p5_analysis_results.json: target memory measurement must be NOT_EXECUTED")


def _validate_gate_and_bms(
    params: dict[str, Any], results: dict[str, Any], errors: list[str]
) -> None:
    constants = params.get("firmware_constants", {})
    gate = results.get("payload_gate")
    if not isinstance(gate, dict):
        errors.append("p5_analysis_results.json: missing payload_gate")
    else:
        cells = int(constants["MKR_CELL_COUNT"])
        rail = float(constants["MKR_PG_LATCH_RAIL_V"])
        current = float(constants["MKR_PG_MAX_PULSE_CURRENT_A"])
        pulse = float(constants["MKR_PG_MAX_PULSE_S"])
        expected = {
            "states": int(constants["MKR_PG_STATE_COUNT"]),
            "transitions": int(constants["MKR_PG_TRANSITION_COUNT"]),
            "global_transitions": int(constants["MKR_PG_GLOBAL_TRANSITION_COUNT"]),
            "interlocks": int(constants["MKR_PG_INTERLOCK_COUNT"]),
            "cells": cells,
            "one_hot_max_active": 1,
            "one_hot_mask": (1 << cells) - 1,
            "latch_rail_v": rail,
            "max_pulse_current_a": current,
            "max_pulse_s": pulse,
            "max_pulse_energy_j": round(rail * current * pulse, 6),
            "confirmation_timeout_s": float(constants["MKR_PG_CONFIRMATION_TIMEOUT_S"]),
            "approval_timeout_s": float(constants["MKR_PG_APPROVAL_TIMEOUT_S"]),
        }
        for key, value in expected.items():
            if not _approx(gate.get(key), float(value), 1e-6):
                errors.append(f"p5_analysis_results.json: payload_gate.{key} mismatch")
        if gate.get("approval_timeout_ge_confirmation") is not True:
            errors.append("payload_gate: approval timeout must exceed confirmation timeout")
        if gate.get("passes") is not True:
            errors.append("payload_gate: passes must be true")
        if (
            expected["states"] != 8
            or expected["transitions"] != 13
            or expected["global_transitions"] != 3
            or expected["interlocks"] != 11
            or cells != 8
        ):
            errors.append(
                "payload_gate: state/transition/interlock/cell counts differ from P2/P3 baseline"
            )
        if round(rail * current * pulse, 6) != 2.5:
            errors.append(
                "payload_gate: pulse energy envelope must be 2.5 J at 5.0 V / 0.5 A / 1.0 s"
            )

    bms = results.get("bms_interface")
    if not isinstance(bms, dict):
        errors.append("p5_analysis_results.json: missing bms_interface")
        return
    timeout = int(constants["MKR_BMS_TELEMETRY_TIMEOUT_MS"])
    missed = int(constants["MKR_BMS_MISSED_FRAMES"])
    expected_bms: dict[str, Any] = {
        "states": int(constants["MKR_BMS_STATE_COUNT"]),
        "transitions": int(constants["MKR_BMS_TRANSITION_COUNT"]),
        "telemetry_timeout_ms": timeout,
        "missed_frames": missed,
        "precharge_timeout_s": float(constants["MKR_BMS_PRECHARGE_TIMEOUT_S"]),
        "precharge_min_bus_v": float(constants["MKR_BMS_PRECHARGE_MIN_BUS_V"]),
        "discharge_min_c": float(constants["MKR_BMS_DISCHARGE_MIN_C"]),
        "discharge_derate_c": float(constants["MKR_BMS_DISCHARGE_DERATE_C"]),
        "discharge_warning_c": float(constants["MKR_BMS_DISCHARGE_WARNING_C"]),
        "discharge_cutoff_c": float(constants["MKR_BMS_DISCHARGE_CUTOFF_C"]),
        "charge_min_c": float(constants["MKR_BMS_CHARGE_MIN_C"]),
        "charge_max_c": float(constants["MKR_BMS_CHARGE_MAX_C"]),
        "reserve_soc_pct": float(constants["MKR_BMS_RESERVE_SOC_PCT"]),
        "safe_stop_soc_pct": float(constants["MKR_BMS_SAFE_STOP_SOC_PCT"]),
    }
    for key, value in expected_bms.items():
        if not _approx(bms.get(key), float(value), 1e-6):
            errors.append(f"p5_analysis_results.json: bms_interface.{key} mismatch")
    if timeout != 300 or missed != 3 or not _approx(missed * 100.0, timeout, 1e-6):
        errors.append("bms_interface: 300 ms timeout must equal 3 missed 10 Hz frames")
    if expected_bms["states"] != 10 or expected_bms["transitions"] != 24:
        errors.append("bms_interface: state/transition counts differ from P4 baseline")
    if not (
        expected_bms["discharge_min_c"]
        < expected_bms["discharge_derate_c"]
        < expected_bms["discharge_warning_c"]
        < expected_bms["discharge_cutoff_c"]
    ):
        errors.append("bms_interface: discharge temperature thresholds out of order")
    if not (expected_bms["charge_min_c"] < expected_bms["charge_max_c"]):
        errors.append("bms_interface: charge temperature window invalid")
    if not (expected_bms["safe_stop_soc_pct"] < expected_bms["reserve_soc_pct"]):
        errors.append("bms_interface: safe-stop SoC must be below reserve SoC")
    if bms.get("passes") is not True:
        errors.append("bms_interface: passes must be true")


def _validate_host_report(
    project_root: Path, params: dict[str, Any], results: dict[str, Any], errors: list[str]
) -> None:
    host = params.get("host_verification")
    report_path = project_root / FIRMWARE / "reports" / "host_verification.json"
    report = _load_json_object(report_path, "firmware/reports/host_verification.json", errors)
    markdown_path = project_root / FIRMWARE / "reports" / "host_verification.md"
    if report is None or not isinstance(host, dict):
        return
    if report.get("phase") != "P5":
        errors.append("host_verification.json: phase must be P5")
    if not str(report.get("evidence_level", "")).startswith("HOST_REFERENCE_ONLY"):
        errors.append("host_verification.json: evidence_level must be host-reference only")
    build = report.get("build", {})
    tests = report.get("tests", {})
    analysis = report.get("static_analysis", {})
    ubsan = report.get("ubsan", {})
    stack = report.get("stack_usage", {})
    coverage = report.get("coverage", {})
    scan = report.get("rule_scan", {})
    target = report.get("target_build", {})
    if build.get("result") != "PASS" or build.get("standard") != "C11":
        errors.append("host_verification.json: strict C11 build must pass")
    if build.get("source_files") != 12 or build.get("test_files") != 10:
        errors.append("host_verification.json: build must cover 12 production and 10 test sources")
    if not (
        build.get("compiler_version") and "gcc" in str(build.get("compiler_version", "")).lower()
    ):
        errors.append("host_verification.json: missing host compiler version")
    if (
        tests.get("result") != "PASS"
        or tests.get("failed_tests") != 0
        or tests.get("failures") != 0
    ):
        errors.append("host_verification.json: host tests must pass with zero failures")
    if tests.get("passed") != host.get("expected_test_count"):
        errors.append("host_verification.json: passed test count mismatch")
    if tests.get("checks") != host.get("expected_checks"):
        errors.append("host_verification.json: checks count mismatch")
    if (
        analysis.get("result") != "PASS"
        or analysis.get("warnings") != 0
        or analysis.get("files_analyzed") != 12
    ):
        errors.append("host_verification.json: GCC analyzer must report 0 warnings on 12 sources")
    if (
        ubsan.get("result") != "PASS"
        or ubsan.get("failures") != 0
        or ubsan.get("checks") != tests.get("checks")
    ):
        errors.append("host_verification.json: UBSan result must pass with matching checks")
    if (
        stack.get("result") != "PASS"
        or not isinstance(stack.get("max_stack_bytes"), int)
        or stack.get("max_stack_bytes", 0) <= 0
    ):
        errors.append("host_verification.json: stack usage capture must pass")
    if coverage.get("result") != "PASS" or len(coverage.get("files", [])) != 12:
        errors.append("host_verification.json: gcov must pass over 12 production sources")
    if not _approx(
        coverage.get("line_threshold_percent"),
        float(host.get("line_coverage_threshold_percent", 0.0)),
        1e-6,
    ):
        errors.append("host_verification.json: line coverage threshold mismatch")
    if not _approx(
        coverage.get("branch_taken_threshold_percent"),
        float(host.get("branch_taken_threshold_percent", 0.0)),
        1e-6,
    ):
        errors.append("host_verification.json: branch coverage threshold mismatch")
    if not (
        isinstance(coverage.get("line_percent"), (int, float))
        and coverage["line_percent"] >= host["line_coverage_threshold_percent"]
    ):
        errors.append("host_verification.json: line coverage below policy threshold")
    if not (
        isinstance(coverage.get("branch_taken_percent"), (int, float))
        and coverage["branch_taken_percent"] >= host["branch_taken_threshold_percent"]
    ):
        errors.append("host_verification.json: branch coverage below policy threshold")
    if coverage.get("lines_total", 0) <= 0 or coverage.get("branches_total", 0) <= 0:
        errors.append("host_verification.json: coverage totals must be positive")
    for entry in coverage.get("files", []):
        if not isinstance(entry, dict) or not str(entry.get("file", "")).startswith("src/"):
            errors.append("host_verification.json: coverage file list must contain only src/*.c")
        elif not (0.0 <= float(entry.get("line_percent", -1)) <= 100.0):
            errors.append("host_verification.json: coverage percentage out of range")
    if (
        scan.get("result") != "PASS"
        or scan.get("forbidden_identifiers") != 0
        or scan.get("unauthorized_calls")
    ):
        errors.append(
            "host_verification.json: rule scan must pass with zero forbidden/unauthorized hits"
        )
    if sorted(scan.get("protected_definitions", [])) != sorted(ALLOWED_PROTECTED_DEFINITIONS):
        errors.append("host_verification.json: protected HAL definitions do not match allowed set")
    for name in PROTECTED_HAL_FUNCTIONS:
        callers = set(scan.get("callers", {}).get(name, []))
        if "src/payload_gate.c" not in callers or not callers <= ALLOWED_PROTECTED_CALLERS:
            errors.append(
                f"host_verification.json: protected callers for {name} violate single path"
            )
    if target.get("result") != host.get("target_build_expected"):
        errors.append("host_verification.json: target build result must be BLOCKED_NOT_EXECUTED")
    if target.get("target_hal_mapping_present") is not True:
        errors.append("host_verification.json: target HAL mapping must be present")
    if (
        target.get("toolchain_available") is not False
        or target.get("vendor_hal_present") is not False
    ):
        errors.append(
            "host_verification.json: target availability flags inconsistent with blocked status"
        )
    firmware_scan = _scan_firmware(project_root)
    if not firmware_scan["passed"]:
        errors.append(
            "firmware source scan failed: "
            f"forbidden={firmware_scan['forbidden_hits']} dynamic_alloc={firmware_scan['dynamic_alloc_hits']} "
            f"unauthorized={firmware_scan['unauthorized']} definitions={firmware_scan['definitions']} "
            f"callers={firmware_scan['callers']}"
        )
    if firmware_scan["files_scanned"] != scan.get("files_scanned"):
        errors.append("host_verification.json: scanned file count does not match firmware tree")
    if firmware_scan["definitions"] != sorted(scan.get("protected_definitions", [])):
        errors.append("host_verification.json: protected definitions stale versus firmware tree")
    if firmware_scan["forbidden_hits"]:
        errors.append("firmware tree contains forbidden identifier tokens")
    if not markdown_path.is_file():
        errors.append("missing host_verification.md")
    else:
        markdown = markdown_path.read_text(encoding="utf-8", errors="replace")
        lowered = markdown.lower()
        for phrase in ("host-reference only", "blocked_not_executed", "not target"):
            if phrase not in lowered:
                errors.append(f"host_verification.md: missing required phrase '{phrase}'")
        line_text = f"{coverage.get('line_percent')}%"
        branch_text = f"{coverage.get('branch_taken_percent')}%"
        if line_text not in markdown or branch_text not in markdown:
            errors.append("host_verification.md: coverage figures do not match JSON report")
        if (
            f"{tests.get('passed')} passed" not in markdown
            or f"{tests.get('checks')} checks" not in markdown
        ):
            errors.append("host_verification.md: test figures do not match JSON report")
    if results.get("host_verification_policy") != host:
        errors.append("p5_analysis_results.json: host_verification_policy mismatch")


def _requirement_ids(project_root: Path) -> set[str]:
    ids: set[str] = set()
    for folder in ("system-requirements", "software-requirements", "safety-requirements"):
        for path in (project_root / "01-requirements" / folder).glob("*.md"):
            ids.update(
                re.findall(r"\b(?:SYS|SWR|SAF)-[A-Z0-9-]+\b", path.read_text(encoding="utf-8"))
            )
    return ids


def _validate_traceability(project_root: Path, errors: list[str]) -> None:
    rows = _read_csv(
        project_root / P5 / "data" / "p5_traceability.csv",
        TRACE_COLUMNS,
        "p5_traceability.csv",
        errors,
    )
    if rows is None:
        return
    if len(rows) != 16 or len({row["artifact_id"] for row in rows}) != 16:
        errors.append("p5_traceability.csv: must contain 16 unique artifact IDs")
    known_ids = _requirement_ids(project_root)
    for row in rows:
        artifact_id = row.get("artifact_id", "?")
        for column in (
            "artifact",
            "path",
            "evidence_path",
            "requirements",
            "verification_method",
            "status",
        ):
            if not row.get(column, "").strip():
                errors.append(f"p5_traceability.csv: {artifact_id} missing {column}")
        for column in ("path", "evidence_path"):
            relative = row.get(column, "")
            if relative and not (project_root / relative).is_file():
                errors.append(
                    f"p5_traceability.csv: {artifact_id} {column} does not exist: {relative}"
                )
        tokens = [
            token.strip() for token in row.get("requirements", "").split(",") if token.strip()
        ]
        if not tokens:
            errors.append(f"p5_traceability.csv: {artifact_id} has no requirement tokens")
        for token in tokens:
            if token not in known_ids:
                errors.append(f"p5_traceability.csv: {artifact_id} unknown requirement {token}")
        if not row.get("status", "").startswith(("PASS", "SELF-ASSESSED PASS")):
            errors.append(f"p5_traceability.csv: {artifact_id} status must be PASS/self-assessed")


def _validate_json_csv_values(
    project_root: Path, params: dict[str, Any], results: dict[str, Any], errors: list[str]
) -> None:
    _scan_json_strings(params, "p5_parameters.json", errors)
    _scan_json_strings(results, "p5_analysis_results.json", errors)
    for name, columns in (
        ("p5_task_timing.csv", TASK_COLUMNS),
        ("p5_ipc_contract.csv", IPC_COLUMNS),
        ("p5_memory_map.csv", MEMORY_COLUMNS),
        ("p5_traceability.csv", TRACE_COLUMNS),
    ):
        rows = _read_csv(project_root / P5 / "data" / name, columns, name, errors)
        if rows is None:
            continue
        for row in rows:
            for value in row.values():
                if value and FORBIDDEN_IDENTIFIER_RE.search(value):
                    errors.append(f"{name}: forbidden identifier token in '{value[:80]}'")


def validate(project_root: Path) -> list[str]:
    errors: list[str] = []
    _validate_docs(project_root, errors)

    params = _load_json_object(
        project_root / P5 / "data" / "p5_parameters.json", "p5_parameters.json", errors
    )
    results = _load_json_object(
        project_root / P5 / "data" / "p5_analysis_results.json",
        "p5_analysis_results.json",
        errors,
    )
    if params is None or results is None:
        return errors

    if params.get("phase") != "P5" or params.get("schema_version") != "1.0":
        errors.append("p5_parameters.json: phase/schema_version mismatch")
    if results.get("phase") != "P5" or results.get("schema_version") != "1.0":
        errors.append("p5_analysis_results.json: phase/schema_version mismatch")
    if not str(results.get("evidence_level", "")).startswith("HOST_REFERENCE_ONLY"):
        errors.append("p5_analysis_results.json: evidence_level must be host-reference only")
    if results.get("overall") != "PASS_HOST_REFERENCE":
        errors.append("p5_analysis_results.json: overall must be PASS_HOST_REFERENCE")
    checks = results.get("checks")
    if (
        not isinstance(checks, dict)
        or not checks
        or not all(value is True for value in checks.values())
    ):
        errors.append("p5_analysis_results.json: all analysis checks must be true")

    _validate_json_csv_values(project_root, params, results, errors)
    _validate_header_crosscheck(project_root, params, errors)
    _validate_inventory_and_hashes(project_root, params, results, errors)
    _validate_tests(project_root, params, results, errors)
    _validate_tasks(project_root, params, results, errors)
    _validate_watchdog_ipc(project_root, params, results, errors)
    _validate_memory(project_root, params, results, errors)
    _validate_gate_and_bms(params, results, errors)
    _validate_host_report(project_root, params, results, errors)
    _validate_traceability(project_root, errors)
    return errors


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--project-root",
        type=Path,
        default=PROJECT_ROOT,
        help="Project 02 root directory (defaults to the path derived from this script).",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    errors = validate(args.project_root)
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print("Embedded control validation passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
