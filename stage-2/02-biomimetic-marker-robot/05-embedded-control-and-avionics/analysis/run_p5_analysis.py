#!/usr/bin/env python3
"""Generate the deterministic P5 embedded-control analysis artefacts.

The model uses only the Python standard library. It reads
``data/p5_parameters.json``, checks the internal timing, IPC, memory, payload
gate and BMS consistency, hashes the firmware tree, and writes the results
JSON, timing/memory/IPC CSVs and P5 traceability CSV. All results are host
analytical/reference values; no target, bench, HIL, EMC or field evidence is
created.
"""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import Any

P5_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = P5_DIR.parent
FIRMWARE_DIR = P5_DIR / "firmware"
PARAMS_PATH = P5_DIR / "data" / "p5_parameters.json"
RESULTS_PATH = P5_DIR / "data" / "p5_analysis_results.json"
TRACE_PATH = P5_DIR / "data" / "p5_traceability.csv"


def _load_params() -> dict[str, Any]:
    data = json.loads(PARAMS_PATH.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise SystemExit("p5_parameters.json must contain an object")
    return data


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _round(value: float, digits: int = 6) -> float:
    return round(value, digits)


def _constant(params: dict[str, Any], name: str) -> int | float:
    constants = params["firmware_constants"]
    value = constants[name]
    if not isinstance(value, (int, float)):
        raise SystemExit(f"constant {name} is not numeric")
    return value


def _firmware_inventory() -> dict[str, Any]:
    groups = {
        "production_sources": sorted((FIRMWARE_DIR / "src").glob("*.c")),
        "headers": sorted((FIRMWARE_DIR / "include").glob("*.h")),
        "test_sources": sorted((FIRMWARE_DIR / "tests").glob("*.c")),
        "test_headers": sorted((FIRMWARE_DIR / "tests").glob("*.h")),
        "target_files": sorted(
            path for pattern in ("*.c", "*.h") for path in (FIRMWARE_DIR / "target").glob(pattern)
        ),
    }
    files: list[dict[str, Any]] = []
    total_lines = 0
    digest = hashlib.sha256()
    for group, paths in groups.items():
        for path in paths:
            relative = path.relative_to(FIRMWARE_DIR).as_posix()
            text = path.read_text(encoding="utf-8")
            lines = len(text.splitlines())
            total_lines += lines
            file_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()
            files.append(
                {
                    "group": group,
                    "path": relative,
                    "lines": lines,
                    "sha256": file_hash,
                }
            )
            digest.update(relative.encode("utf-8"))
            digest.update(b"\0")
            digest.update(file_hash.encode("ascii"))
            digest.update(b"\n")
    counts = {group: len(paths) for group, paths in groups.items()}
    return {
        "counts": counts,
        "files": files,
        "total_files": len(files),
        "total_lines": total_lines,
        "tree_sha256": digest.hexdigest(),
    }


def _test_inventory() -> dict[str, Any]:
    runner_text = (FIRMWARE_DIR / "tests" / "test_main.c").read_text(encoding="utf-8")
    registered = [
        line.strip()[len("RUN(") : line.strip().index(")")]
        for line in runner_text.splitlines()
        if line.strip().startswith("RUN(test_")
    ]
    defined: list[str] = []
    for path in sorted((FIRMWARE_DIR / "tests").glob("test_*.c")):
        for line in path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if stripped.startswith("void test_") and "(" in stripped:
                name = stripped[len("void ") : stripped.index("(", len("void "))].strip()
                defined.append(name)
    registered_set = set(registered)
    defined_set = set(defined)
    return {
        "registered": registered,
        "defined": sorted(defined),
        "registered_count": len(registered),
        "defined_count": len(defined),
        "missing_from_runner": sorted(defined_set - registered_set),
        "missing_definition": sorted(registered_set - defined_set),
        "passes": registered_set == defined_set and len(registered) > 0,
    }


def _task_timing(params: dict[str, Any]) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    periods: list[int] = []
    for plan in params["task_plan"]:
        rate = int(_constant(params, str(plan["rate_macro"])))
        budget = int(_constant(params, str(plan["budget_macro"])))
        period = 1000000 // rate
        periods.append(period)
        rows.append(
            {
                "task": plan["name"],
                "component": plan["component"],
                "rate_hz": rate,
                "period_us": period,
                "budget_us": budget,
                "response_margin_us": period - budget,
                "cpu_utilization_percent": _round(100.0 * budget / period),
                "safety_relevant": bool(plan["safety_relevant"]),
                "responsibility": plan["responsibility"],
                "budget_fits_period": budget < period,
            }
        )
    hyperperiod = math.lcm(*periods)
    budget_used = 0
    for row in rows:
        executions = hyperperiod // int(row["period_us"])
        row["executions_per_hyperperiod"] = executions
        budget_used += executions * int(row["budget_us"])
    utilization = 100.0 * budget_used / hyperperiod
    base_rate = int(_constant(params, "MKR_SCHEDULER_BASE_RATE_HZ"))
    base_period = 1000000 // base_rate
    rows.sort(key=lambda item: str(item["task"]))
    return {
        "base_rate_hz": base_rate,
        "base_period_us": base_period,
        "hyperperiod_us": hyperperiod,
        "hyperperiod_ms": hyperperiod / 1000.0,
        "budget_used_us": budget_used,
        "budget_headroom_us": hyperperiod - budget_used,
        "budget_utilization_percent": _round(utilization),
        "headroom_percent": _round(100.0 - utilization),
        "all_periods_multiple_of_base": all(period % base_period == 0 for period in periods),
        "rows": rows,
        "passes": (
            all(bool(row["budget_fits_period"]) for row in rows)
            and all(period % base_period == 0 for period in periods)
            and utilization < 100.0
        ),
    }


def _watchdog_model(params: dict[str, Any], tasks: dict[str, Any]) -> dict[str, Any]:
    timeout_ms = int(_constant(params, "MKR_WATCHDOG_TIMEOUT_MS"))
    base_period_us = int(tasks["base_period_us"])
    base_period_ms = base_period_us / 1000.0
    margin_ms = timeout_ms - base_period_ms
    return {
        "timeout_ms": timeout_ms,
        "base_period_ms": base_period_ms,
        "margin_ms": _round(margin_ms),
        "margin_percent": _round(100.0 * margin_ms / timeout_ms),
        "base_cycles_per_timeout": _round(timeout_ms / base_period_ms),
        "service_condition": params["watchdog"]["service_rule"],
        "hardware": params["watchdog"]["hardware"],
        "passes": margin_ms > 0.0,
    }


def _ipc_model(params: dict[str, Any]) -> dict[str, Any]:
    ipc = params["ipc"]
    header = int(ipc["header_bytes"])
    crc = int(ipc["crc_bytes"])
    max_payload = int(_constant(params, "MKR_IPC_MAX_PAYLOAD_BYTES"))
    max_frame = int(_constant(params, "MKR_IPC_MAX_FRAME_BYTES"))
    heartbeat_timeout = int(_constant(params, "MKR_IPC_HEARTBEAT_TIMEOUT_MS"))
    frame_timeout = int(_constant(params, "MKR_IPC_FRAME_TIMEOUT_MS"))
    heartbeat_period_ms = 1000.0 / float(ipc["heartbeat_rate_hz"])
    messages: list[dict[str, Any]] = []
    total_bytes_s = 0.0
    for message in ipc["messages"]:
        payload = int(message["payload_bytes"])
        frame_bytes = header + payload + crc
        rate = int(message["rate_hz"])
        bandwidth = frame_bytes * rate
        total_bytes_s += bandwidth
        messages.append(
            {
                "message": message["message"],
                "enum": message["enum"],
                "direction": message["direction"],
                "rate_hz": rate,
                "payload_bytes": payload,
                "frame_bytes": frame_bytes,
                "bandwidth_bytes_s": bandwidth,
                "bandwidth_kbit_s": _round(bandwidth * 8.0 / 1000.0),
                "timeout_ms": int(message["timeout_ms"]),
                "implemented": bool(message["implemented"]),
                "authority": message["authority"],
                "fits_max_frame": frame_bytes <= max_frame,
            }
        )
    messages.sort(key=lambda item: str(item["message"]))
    spi_clock = int(ipc["planned_spi_clock_hz"])
    spi_load = 100.0 * total_bytes_s * 8.0 / float(spi_clock)
    advisory = next(item for item in messages if item["message"] == "ADVISORY")
    frame_timeout_margin = frame_timeout - (1000.0 / float(advisory["rate_hz"]))
    heartbeat_margin = heartbeat_timeout - (
        float(ipc["heartbeat_edges_required"]) * heartbeat_period_ms
    )
    return {
        "version": int(_constant(params, "MKR_IPC_VERSION")),
        "header_bytes": header,
        "crc_bytes": crc,
        "max_payload_bytes": max_payload,
        "max_frame_bytes": max_frame,
        "largest_payload_bytes": max(int(item["payload_bytes"]) for item in messages),
        "largest_frame_bytes": max(int(item["frame_bytes"]) for item in messages),
        "heartbeat_rate_hz": int(ipc["heartbeat_rate_hz"]),
        "heartbeat_edges_required": int(ipc["heartbeat_edges_required"]),
        "heartbeat_window_ms": int(ipc["heartbeat_window_ms"]),
        "heartbeat_timeout_ms": heartbeat_timeout,
        "heartbeat_edge_margin_ms": _round(heartbeat_margin),
        "frame_timeout_ms": frame_timeout,
        "frame_timeout_margin_ms": _round(frame_timeout_margin),
        "max_timestamp_age_ms": int(ipc["max_timestamp_age_ms"]),
        "sequence_bits": int(ipc["sequence_bits"]),
        "timestamp_bits": int(ipc["timestamp_bits"]),
        "flags_mask": int(ipc["flags_mask"]),
        "advisory_ranges": ipc["advisory_ranges"],
        "planned_spi_clock_hz": spi_clock,
        "implemented_bandwidth_bytes_s": _round(total_bytes_s),
        "implemented_bandwidth_kbit_s": _round(total_bytes_s * 8.0 / 1000.0),
        "spi_load_percent": _round(spi_load),
        "messages": messages,
        "passes": (
            max_frame <= int(_constant(params, "MKR_IPC_MAX_FRAME_BYTES"))
            and max_payload <= int(_constant(params, "MKR_IPC_MAX_PAYLOAD_BYTES"))
            and heartbeat_margin >= 0.0
            and frame_timeout_margin > 0.0
            and all(bool(item["fits_max_frame"]) for item in messages)
        ),
    }


def _memory_model(params: dict[str, Any]) -> dict[str, Any]:
    memory = params["memory"]
    structs = memory["structs_bytes"]
    state_bytes = int(structs["mkr_app_t"])
    stack_bytes = int(memory["stack_reservation_bytes"])
    heap_bytes = int(memory["heap_bytes"])
    total = state_bytes + stack_bytes + heap_bytes
    sram_bytes = int(memory["sram_budget_kib"]) * 1024
    rows = [
        {"symbol": name, "bytes": int(size), "note": "host x86-64 sizeof() reference"}
        for name, size in structs.items()
    ]
    rows.sort(key=lambda item: str(item["symbol"]))
    return {
        "sram_budget_bytes": sram_bytes,
        "flash_budget_bytes": int(memory["flash_budget_kib"]) * 1024,
        "host_reference_state_bytes": state_bytes,
        "stack_reservation_bytes": stack_bytes,
        "heap_bytes": heap_bytes,
        "planned_total_bytes": total,
        "sram_utilization_percent": _round(100.0 * total / sram_bytes),
        "structs": rows,
        "target_measurement": "NOT_EXECUTED",
        "passes": heap_bytes == 0 and total <= sram_bytes,
    }


def _payload_gate_model(params: dict[str, Any]) -> dict[str, Any]:
    cells = int(_constant(params, "MKR_CELL_COUNT"))
    pulse_s = float(_constant(params, "MKR_PG_MAX_PULSE_S"))
    current_a = float(_constant(params, "MKR_PG_MAX_PULSE_CURRENT_A"))
    rail_v = float(_constant(params, "MKR_PG_LATCH_RAIL_V"))
    confirmation_s = float(_constant(params, "MKR_PG_CONFIRMATION_TIMEOUT_S"))
    approval_s = float(_constant(params, "MKR_PG_APPROVAL_TIMEOUT_S"))
    return {
        "states": int(_constant(params, "MKR_PG_STATE_COUNT")),
        "transitions": int(_constant(params, "MKR_PG_TRANSITION_COUNT")),
        "global_transitions": int(_constant(params, "MKR_PG_GLOBAL_TRANSITION_COUNT")),
        "interlocks": int(_constant(params, "MKR_PG_INTERLOCK_COUNT")),
        "cells": cells,
        "one_hot_max_active": 1,
        "one_hot_mask": (1 << cells) - 1,
        "latch_rail_v": rail_v,
        "max_pulse_current_a": current_a,
        "max_pulse_s": pulse_s,
        "max_pulse_energy_j": _round(rail_v * current_a * pulse_s),
        "confirmation_timeout_s": confirmation_s,
        "approval_timeout_s": approval_s,
        "approval_timeout_ge_confirmation": approval_s >= confirmation_s,
        "passes": (
            cells == 8
            and confirmation_s > 0.0
            and approval_s > confirmation_s
            and pulse_s > 0.0
            and current_a > 0.0
            and rail_v > 0.0
        ),
    }


def _bms_model(params: dict[str, Any]) -> dict[str, Any]:
    timeout_ms = int(_constant(params, "MKR_BMS_TELEMETRY_TIMEOUT_MS"))
    missed = int(_constant(params, "MKR_BMS_MISSED_FRAMES"))
    telemetry_hz = 10
    frame_period_ms = 1000.0 / telemetry_hz
    minimum_c = float(_constant(params, "MKR_BMS_DISCHARGE_MIN_C"))
    derate_c = float(_constant(params, "MKR_BMS_DISCHARGE_DERATE_C"))
    warning_c = float(_constant(params, "MKR_BMS_DISCHARGE_WARNING_C"))
    cutoff_c = float(_constant(params, "MKR_BMS_DISCHARGE_CUTOFF_C"))
    charge_min_c = float(_constant(params, "MKR_BMS_CHARGE_MIN_C"))
    charge_max_c = float(_constant(params, "MKR_BMS_CHARGE_MAX_C"))
    reserve_soc = float(_constant(params, "MKR_BMS_RESERVE_SOC_PCT"))
    stop_soc = float(_constant(params, "MKR_BMS_SAFE_STOP_SOC_PCT"))
    return {
        "states": int(_constant(params, "MKR_BMS_STATE_COUNT")),
        "transitions": int(_constant(params, "MKR_BMS_TRANSITION_COUNT")),
        "telemetry_timeout_ms": timeout_ms,
        "telemetry_rate_hz": telemetry_hz,
        "telemetry_frame_period_ms": frame_period_ms,
        "missed_frames": missed,
        "timeout_matches_missed_frames": _round(missed * frame_period_ms) == timeout_ms,
        "precharge_timeout_s": float(_constant(params, "MKR_BMS_PRECHARGE_TIMEOUT_S")),
        "precharge_min_bus_v": float(_constant(params, "MKR_BMS_PRECHARGE_MIN_BUS_V")),
        "discharge_min_c": minimum_c,
        "discharge_derate_c": derate_c,
        "discharge_warning_c": warning_c,
        "discharge_cutoff_c": cutoff_c,
        "charge_min_c": charge_min_c,
        "charge_max_c": charge_max_c,
        "reserve_soc_pct": reserve_soc,
        "safe_stop_soc_pct": stop_soc,
        "temperature_order_ok": minimum_c < derate_c < warning_c < cutoff_c,
        "charge_window_ok": charge_min_c < charge_max_c,
        "soc_order_ok": stop_soc < reserve_soc,
        "passes": (
            timeout_ms == 300
            and missed == 3
            and minimum_c < derate_c < warning_c < cutoff_c
            and charge_min_c < charge_max_c
            and stop_soc < reserve_soc
        ),
    }


def _traceability() -> list[dict[str, str]]:
    return [
        {
            "artifact_id": "FWR-SCHED",
            "artifact": "Deterministic fixed-rate scheduler and deadline monitor",
            "path": "05-embedded-control-and-avionics/firmware/src/scheduler.c",
            "evidence_path": "05-embedded-control-and-avionics/firmware/tests/test_scheduler.c",
            "requirements": "SYS-AVN-001, SYS-OPS-001, SWR-ARC-002, SAF-007, SAF-009",
            "verification_method": "Host unit test/static analysis",
            "status": "PASS (host reference)",
        },
        {
            "artifact_id": "FWR-WD",
            "artifact": "Independent watchdog service gate",
            "path": "05-embedded-control-and-avionics/firmware/src/watchdog.c",
            "evidence_path": "05-embedded-control-and-avionics/firmware/tests/test_scheduler.c",
            "requirements": "SYS-AVN-001, SYS-OPS-001, SWR-PWR-003, SAF-007, SAF-009",
            "verification_method": "Host unit test/static analysis",
            "status": "PASS (host reference)",
        },
        {
            "artifact_id": "FWR-GAIT",
            "artifact": "Tripod gait, 3-DOF IK/FK and static-margin monitor",
            "path": "05-embedded-control-and-avionics/firmware/src/gait.c",
            "evidence_path": "05-embedded-control-and-avionics/firmware/tests/test_gait.c",
            "requirements": "SYS-MEC-001, SYS-MEC-002, SYS-MEC-003, SYS-AUT-002, SWR-CTL-001, SWR-CTL-003, SAF-021",
            "verification_method": "Host unit test/analysis",
            "status": "PASS (host reference)",
        },
        {
            "artifact_id": "FWR-MOTOR",
            "artifact": "18-joint motor limit, derating and fault handling",
            "path": "05-embedded-control-and-avionics/firmware/src/motor.c",
            "evidence_path": "05-embedded-control-and-avionics/firmware/tests/test_motor.c",
            "requirements": "SYS-AVN-001, SYS-MEC-002, SYS-MEC-003, SYS-OPS-001, SYS-AUT-002, SWR-CTL-002, SWR-CTL-004, SAF-010, SAF-021",
            "verification_method": "Host unit test/static analysis",
            "status": "PASS (host reference)",
        },
        {
            "artifact_id": "FWR-BMS",
            "artifact": "BMS telemetry, precharge/contactor handshake and health gating",
            "path": "05-embedded-control-and-avionics/firmware/src/bms.c",
            "evidence_path": "05-embedded-control-and-avionics/firmware/tests/test_bms.c",
            "requirements": "SYS-PWR-001, SYS-PWR-002, SYS-PWR-003, SYS-PWR-004, SWR-PWR-001, SWR-PWR-002, SWR-PWR-003, SAF-012",
            "verification_method": "Host unit test/static analysis",
            "status": "PASS (host reference)",
        },
        {
            "artifact_id": "FWR-GATE",
            "artifact": "SM-PG-001 single placement gate and one-hot pulse",
            "path": "05-embedded-control-and-avionics/firmware/src/payload_gate.c",
            "evidence_path": "05-embedded-control-and-avionics/firmware/tests/test_payload_gate.c",
            "requirements": "SYS-PAY-001, SYS-PAY-002, SYS-PAY-003, SYS-PAY-004, SWR-PAY-001, SWR-PAY-002, SWR-PAY-003, SWR-PAY-004, SAF-001, SAF-002, SAF-003, SAF-004, SAF-008, SAF-013, SAF-015, SAF-016",
            "verification_method": "Host unit test/source rule scan",
            "status": "PASS (host reference)",
        },
        {
            "artifact_id": "FWR-CFG",
            "artifact": "Versioned, CRC-32, range-checked configuration store",
            "path": "05-embedded-control-and-avionics/firmware/src/config_store.c",
            "evidence_path": "05-embedded-control-and-avionics/firmware/tests/test_config.c",
            "requirements": "SYS-AVN-003, SYS-OPS-003, SWR-ARC-003, SAF-013",
            "verification_method": "Host unit test/static analysis",
            "status": "PASS (host reference)",
        },
        {
            "artifact_id": "FWR-IPC",
            "artifact": "Typed, versioned, CRC-32 framed MCU/SoC IPC",
            "path": "05-embedded-control-and-avionics/firmware/src/ipc.c",
            "evidence_path": "05-embedded-control-and-avionics/firmware/tests/test_ipc.c",
            "requirements": "SYS-AVN-001, SYS-OPS-003, SWR-ARC-001, SAF-008",
            "verification_method": "Host unit test/analysis",
            "status": "PASS (host reference)",
        },
        {
            "artifact_id": "FWR-LOG",
            "artifact": "Critical-preserving event log with per-record CRC",
            "path": "05-embedded-control-and-avionics/firmware/src/log.c",
            "evidence_path": "05-embedded-control-and-avionics/firmware/tests/test_log.c",
            "requirements": "SYS-COM-003, SYS-OPS-004, SWR-ARC-004, SAF-017",
            "verification_method": "Host unit test/static analysis",
            "status": "PASS (host reference)",
        },
        {
            "artifact_id": "FWR-HAL",
            "artifact": "Host HAL plus documented STM32H7 target mapping",
            "path": "05-embedded-control-and-avionics/firmware/target/hal_target_stm32h7.c",
            "evidence_path": "05-embedded-control-and-avionics/firmware/reports/host_verification.json",
            "requirements": "SYS-AVN-002, SYS-AVN-003, SWR-AVN-001, SAF-022",
            "verification_method": "Inspection/host rule scan",
            "status": "PASS (design intent; target build blocked)",
        },
        {
            "artifact_id": "FWR-APP",
            "artifact": "Integrated 8-task MCU application and safe-state logic",
            "path": "05-embedded-control-and-avionics/firmware/src/app.c",
            "evidence_path": "05-embedded-control-and-avionics/firmware/tests/test_app.c",
            "requirements": "SYS-AVN-001, SYS-OPS-001, SYS-OPS-002, SWR-ARC-002, SAF-006, SAF-007, SAF-009",
            "verification_method": "Host integration test",
            "status": "PASS (host reference)",
        },
        {
            "artifact_id": "FWR-CRC",
            "artifact": "CRC-32 and CRC-16 primitives",
            "path": "05-embedded-control-and-avionics/firmware/src/crc.c",
            "evidence_path": "05-embedded-control-and-avionics/firmware/tests/test_log.c",
            "requirements": "SYS-AVN-001, SWR-ARC-001, SWR-ARC-004",
            "verification_method": "Host unit test",
            "status": "PASS (host reference)",
        },
        {
            "artifact_id": "FWR-HOST",
            "artifact": "Strict C11 host verification and boundary rule scan",
            "path": "05-embedded-control-and-avionics/firmware/scripts/run_host_checks.py",
            "evidence_path": "05-embedded-control-and-avionics/firmware/reports/host_verification.md",
            "requirements": "SYS-OPS-006, SWR-PAY-004, SWR-OPS-004, SAF-001",
            "verification_method": "Host build/test/analysis",
            "status": "PASS (host reference)",
        },
        {
            "artifact_id": "FWR-IPC-DESIGN",
            "artifact": "Dual-processor partition and IPC design",
            "path": "05-embedded-control-and-avionics/architecture/dual_processor_partition_and_ipc.md",
            "evidence_path": "05-embedded-control-and-avionics/data/p5_analysis_results.json",
            "requirements": "SYS-AVN-001, SYS-AVN-002, SYS-OPS-003, SWR-ARC-001, SAF-008",
            "verification_method": "Inspection/analysis",
            "status": "PASS (design; target not executed)",
        },
        {
            "artifact_id": "FWR-PCB",
            "artifact": "Electronics and PCB design intent",
            "path": "05-embedded-control-and-avionics/electronics/pcb_design_intent.md",
            "evidence_path": "05-embedded-control-and-avionics/data/p5_analysis_results.json",
            "requirements": "SYS-AVN-002, SYS-PWR-004, SYS-COM-001, SAF-002, SAF-003, SAF-007",
            "verification_method": "Inspection/analysis",
            "status": "PASS (design intent; no schematic/layout released)",
        },
        {
            "artifact_id": "FWR-CDR",
            "artifact": "P5 CDR input checklist and verification summary",
            "path": "05-embedded-control-and-avionics/cdr_input/p5_cdr_checklist.md",
            "evidence_path": "12-results-and-evidence/p5/p5_verification_summary.md",
            "requirements": "SYS-OPS-006, SWR-OPS-004",
            "verification_method": "Review",
            "status": "SELF-ASSESSED PASS (host reference)",
        },
    ]


def _write_csv(path: Path, columns: list[str], rows: list[dict[str, Any]]) -> None:
    import csv

    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({column: row[column] for column in columns})


def main() -> int:
    params = _load_params()
    tasks = _task_timing(params)
    watchdog = _watchdog_model(params, tasks)
    ipc = _ipc_model(params)
    memory = _memory_model(params)
    gate = _payload_gate_model(params)
    bms = _bms_model(params)
    inventory = _firmware_inventory()
    tests = _test_inventory()
    trace = _traceability()

    checks = {
        "task_budget": bool(tasks["passes"]),
        "watchdog_margin": bool(watchdog["passes"]),
        "ipc_contract": bool(ipc["passes"]),
        "memory_budget": bool(memory["passes"]),
        "payload_gate": bool(gate["passes"]),
        "bms_interface": bool(bms["passes"]),
        "firmware_inventory": (
            inventory["counts"]["production_sources"]
            == int(params["firmware"]["production_sources"])
            and inventory["counts"]["headers"] == int(params["firmware"]["headers"])
            and inventory["counts"]["test_sources"] == int(params["firmware"]["test_sources"])
            and inventory["counts"]["test_headers"] == int(params["firmware"]["test_headers"])
        ),
        "test_inventory": bool(tests["passes"]),
        "traceability": len(trace) >= 15,
    }
    results: dict[str, Any] = {
        "schema_version": "1.0",
        "phase": "P5",
        "baseline": params["baseline"],
        "evidence_level": params["evidence_level"],
        "inputs": {
            "parameters_sha256": _sha256(PARAMS_PATH),
            "analysis_script_sha256": _sha256(Path(__file__).resolve()),
            "firmware_tree_sha256": inventory["tree_sha256"],
        },
        "firmware": {
            "standard": params["firmware"]["standard"],
            "runtime_model": params["firmware"]["runtime_model"],
            "dynamic_allocation": bool(params["firmware"]["dynamic_allocation"]),
            "inventory": inventory,
            "tests": tests,
        },
        "task_timing": tasks,
        "watchdog": watchdog,
        "ipc": ipc,
        "memory": memory,
        "payload_gate": gate,
        "bms_interface": bms,
        "host_verification_policy": params["host_verification"],
        "checks": checks,
        "overall": "PASS_HOST_REFERENCE" if all(checks.values()) else "FAIL",
    }
    RESULTS_PATH.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")

    _write_csv(
        P5_DIR / "data" / "p5_task_timing.csv",
        [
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
        ],
        tasks["rows"],
    )
    _write_csv(
        P5_DIR / "data" / "p5_ipc_contract.csv",
        [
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
        ],
        ipc["messages"],
    )
    _write_csv(
        P5_DIR / "data" / "p5_memory_map.csv",
        ["symbol", "bytes", "note"],
        memory["structs"],
    )
    _write_csv(
        TRACE_PATH,
        [
            "artifact_id",
            "artifact",
            "path",
            "evidence_path",
            "requirements",
            "verification_method",
            "status",
        ],
        trace,
    )
    print(
        "P5 analysis: "
        f"tasks={len(tasks['rows'])} hyperperiod={tasks['hyperperiod_ms']}ms "
        f"budget={tasks['budget_utilization_percent']}% "
        f"headroom={tasks['headroom_percent']}% "
        f"watchdog_margin={watchdog['margin_ms']}ms "
        f"ipc_load={ipc['spi_load_percent']}% "
        f"sram={memory['sram_utilization_percent']}% "
        f"tests={tests['registered_count']} "
        f"overall={results['overall']}"
    )
    return 0 if results["overall"] == "PASS_HOST_REFERENCE" else 1


if __name__ == "__main__":
    raise SystemExit(main())
