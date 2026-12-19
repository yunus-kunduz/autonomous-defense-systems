#!/usr/bin/env python3
"""Validate the P4 power, energy, BMS, wiring and thermal baseline for Project 02."""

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
POWER = Path("04-power-and-energy")
ECR = Path("01-requirements/change-requests/ECR-0001-thermal-discharge-limit.md")

REQUIRED_P4_DOCS: tuple[str, ...] = (
    f"{POWER}/README.md",
    f"{POWER}/power_energy_report.md",
    f"{POWER}/battery_bms/battery_bms_design.md",
    f"{POWER}/battery_bms/bms_state_machine.md",
    f"{POWER}/mission_energy/mission_energy_report.md",
    f"{POWER}/thermal/thermal_analysis_report.md",
    f"{POWER}/electrical/charging_connectors_wiring.md",
    f"{POWER}/cdr_input/p4_cdr_checklist.md",
    f"{POWER}/analysis/run_p4_analysis.py",
    f"{POWER}/data/power_parameters.json",
    f"{POWER}/data/p4_analysis_results.json",
    f"{POWER}/data/power_budget.csv",
    f"{POWER}/data/mission_profiles.csv",
    f"{POWER}/data/thermal_nodes.csv",
    f"{POWER}/data/bms_protection_matrix.csv",
    f"{POWER}/data/bms_transitions.csv",
    f"{POWER}/data/wiring_schedule.csv",
    f"{POWER}/data/p4_traceability.csv",
    str(ECR),
    "12-results-and-evidence/p4/p4_verification_summary.md",
)

REQUIRED_HEADINGS: dict[str, tuple[str, ...]] = {
    f"{POWER}/README.md": (
        "## 1. Summary",
        "## 3. Deliverables",
        "## 4. Key results",
        "## 5. Open actions carried forward",
    ),
    f"{POWER}/power_energy_report.md": (
        "## 1. Summary",
        "## 3. Power budget",
        "## 4. Mission energy",
        "## 6. Thermal",
        "## 8. Limitations",
    ),
    f"{POWER}/battery_bms/battery_bms_design.md": (
        "## 1. Battery pack model",
        "## 3. BMS protection matrix",
        "## 4. Sensor-node primary cell",
    ),
    f"{POWER}/battery_bms/bms_state_machine.md": (
        "## 1. Purpose and boundary",
        "## 2. States (10)",
        "## 3. Transitions (24)",
        "## 4. Invariants and failure behaviour",
    ),
    f"{POWER}/mission_energy/mission_energy_report.md": (
        "## 1. Energy accounting basis",
        "## 2. Mode budget",
        "## 3. Mission profiles",
        "## 5. Standby",
    ),
    f"{POWER}/thermal/thermal_analysis_report.md": (
        "## 1. Model and assumptions",
        "## 2. Steady-state results",
        "## 3. Hot-ambient resolution and ECR-0001",
        "## 4. Cold-start and heater analysis",
    ),
    f"{POWER}/electrical/charging_connectors_wiring.md": (
        "## 1. Charging design",
        "## 3. Wiring schedule",
        "## 4. Fusing and protection coordination",
    ),
    f"{POWER}/cdr_input/p4_cdr_checklist.md": (
        "## 1. Exit criteria",
        "## 2. P4 deliverables",
        "## 3. Safety boundary checks",
        "## 4. Open actions",
        "## 5. Gate recommendation",
    ),
    str(ECR): (
        "## 1. Problem",
        "## 2. Proposed change",
        "## 4. Impact assessment",
        "## 5. Disposition",
    ),
    "12-results-and-evidence/p4/p4_verification_summary.md": (
        "## 1. Executed commands and results",
        "## 4. P4 test inventory",
        "## 5. Limitations and open items",
    ),
}

REQUIRED_PHRASES: dict[str, tuple[str, ...]] = {
    f"{POWER}/README.md": ("not executed", "no bench"),
    f"{POWER}/power_energy_report.md": ("not approved", "no bench"),
    f"{POWER}/battery_bms/battery_bms_design.md": ("not selected", "not yet selected", "proposed"),
    f"{POWER}/battery_bms/bms_state_machine.md": (
        "no firmware",
        "no payload authority",
        "not executed",
    ),
    f"{POWER}/mission_energy/mission_energy_report.md": ("allocations", "recharge"),
    f"{POWER}/thermal/thermal_analysis_report.md": ("not approved", "no cfd", "proposed"),
    f"{POWER}/electrical/charging_connectors_wiring.md": ("no connector", "not executed"),
    f"{POWER}/cdr_input/p4_cdr_checklist.md": (
        "self-assessed pass",
        "no certification",
        "proposed",
    ),
    str(ECR): ("proposed", "srs baseline unchanged"),
    "12-results-and-evidence/p4/p4_verification_summary.md": ("not executed", "no bench"),
}

BACKTICK_RE = re.compile(r"(?<!`)`([^`\n]+)`(?!`)")
FORBIDDEN_IDENTIFIER_RE = re.compile(
    r"(?:^|[._-])(mine|landmine|pyro|pyrotechnic|explosive|incendiary|weapon|effector|"
    r"targeting|engagement|munition|warhead|camo|camouflage|stealth|covert)(?:[._-]|$)",
    re.IGNORECASE,
)

POWER_BUDGET_COLUMNS = [
    "mode",
    "soc_npu_w",
    "motors_w",
    "sensors_radio_w",
    "mcu_misc_w",
    "converter_w",
    "payload_w",
    "total_w",
    "current_a",
    "endurance_min",
    "energy_45min_wh",
    "energy_90min_wh",
]
MISSION_COLUMNS = [
    "profile",
    "segment",
    "duration_min",
    "power_w",
    "energy_wh",
    "cumulative_energy_wh",
    "basis",
]
THERMAL_COLUMNS = [
    "mode",
    "ambient_c",
    "enclosure_heat_w",
    "surface_c",
    "chassis_c",
    "soc_c",
    "mcu_c",
    "battery_c",
    "cell_limit_c",
    "cell_margin_k",
    "high_mode_allowed",
    "cell_limit_ok",
    "surface_touch_warning",
    "surface_ok_for_touch_guard",
    "status",
]
BMS_COLUMNS = ["id", "function", "threshold", "delay", "action", "requirements"]
TRANSITION_COLUMNS = ["id", "from_state", "to_state", "trigger", "guard", "action"]
WIRING_COLUMNS = [
    "circuit_id",
    "name",
    "from",
    "to",
    "voltage_v",
    "current_a",
    "peak_a",
    "awg",
    "length_m",
    "loop_resistance_mohm",
    "drop_v",
    "drop_percent",
    "drop_limit_percent",
    "current_density_a_per_mm2",
    "current_density_ok",
    "voltage_drop_ok",
    "fuse_a",
    "connector",
    "passes",
]
TRACE_COLUMNS = [
    "artifact_id",
    "artifact",
    "path",
    "evidence_path",
    "requirements",
    "verification_method",
    "status",
]

EXPECTED_BMS_IDS = {
    "BMS-OV-WARN",
    "BMS-OV-TRIP",
    "BMS-OV-REL",
    "BMS-UV-WARN",
    "BMS-UV-TRIP",
    "BMS-UV-REL",
    "BMS-OC-L1",
    "BMS-OC-L2",
    "BMS-SC",
    "BMS-IMB",
    "BMS-CHG-TEMP",
    "BMS-DIS-TEMP",
    "BMS-PRE",
    "BMS-SOC-RES",
    "BMS-SOC-RTH",
    "BMS-SOC-STOP",
    "BMS-SOH",
    "BMS-FUSE",
    "BMS-CONTACTOR",
    "BMS-COMM",
}
EXPECTED_STATES = {
    "OFF",
    "SHIP",
    "STANDBY",
    "PRECHARGE",
    "READY",
    "DISCHARGE",
    "CHARGE",
    "DERATED",
    "FAULT_LATCHED",
    "SERVICE",
}
EXPECTED_TRACE_IDS = {
    "PWR-BAT",
    "PWR-BUDGET",
    "PWR-M45",
    "PWR-M90",
    "PWR-STANDBY",
    "PWR-NODE",
    "PWR-BMS",
    "PWR-SM",
    "PWR-THERM",
    "PWR-ECR",
    "PWR-WIRE",
    "PWR-CHG",
}


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _approx(actual: float, expected: float, tol: float = 0.01) -> bool:
    return abs(actual - expected) <= tol


def _load_json_object(path: Path, label: str, errors: list[str]) -> dict[str, Any] | None:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"{label}: cannot parse JSON ({exc})")
        return None
    if not isinstance(raw, dict):
        errors.append(f"{label}: top-level JSON must be an object")
        return None
    return raw


def _scan_json_strings(value: Any, label: str, errors: list[str]) -> None:
    if isinstance(value, str):
        if FORBIDDEN_IDENTIFIER_RE.search(value):
            errors.append(f"{label}: forbidden identifier token in '{value[:80]}'")
    elif isinstance(value, dict):
        for key, item in value.items():
            if isinstance(key, str) and FORBIDDEN_IDENTIFIER_RE.search(key):
                errors.append(f"{label}: forbidden identifier token in key '{key[:80]}'")
            _scan_json_strings(item, label, errors)
    elif isinstance(value, list):
        for item in value:
            _scan_json_strings(item, label, errors)


def _read_csv(
    path: Path, columns: list[str], label: str, errors: list[str]
) -> list[dict[str, str]] | None:
    if not path.exists():
        errors.append(f"{label}: missing CSV")
        return None
    try:
        with path.open(encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            if reader.fieldnames != columns:
                errors.append(f"{label}: unexpected columns {reader.fieldnames}")
                return None
            rows = list(reader)
    except OSError as exc:
        errors.append(f"{label}: cannot read CSV ({exc})")
        return None
    return rows


def _as_float(value: Any) -> float:
    return float(value)


def _recompute_pack(params: dict[str, Any], errors: list[str]) -> dict[str, float] | None:
    battery = params.get("battery")
    if not isinstance(battery, dict):
        errors.append("power_parameters.json: missing battery object")
        return None
    try:
        series = int(battery["series_cells"])
        parallel = int(battery["parallel_strings"])
        pack_v = series * _as_float(battery["cell_nominal_v"])
        capacity = _as_float(battery["cell_capacity_ah"]) * parallel
        pack_energy = pack_v * capacity
        usable = pack_energy * _as_float(battery["usable_dod"])
        reserve = pack_energy * _as_float(battery["reserve_fraction_of_nominal"])
        available = usable - reserve
        resistance = (
            series * _as_float(battery["cell_internal_resistance_mohm"]) / parallel
            + _as_float(battery["interconnect_resistance_mohm"])
            + _as_float(battery["bms_resistance_mohm"])
        )
        continuous = _as_float(battery["bms_continuous_a"])
        peak = _as_float(battery["bms_peak_a"])
    except (KeyError, TypeError, ValueError) as exc:
        errors.append(f"power_parameters.json: invalid battery fields ({exc})")
        return None
    return {
        "pack_v": pack_v,
        "capacity": capacity,
        "pack_energy": pack_energy,
        "usable": usable,
        "reserve": reserve,
        "available": available,
        "resistance": resistance,
        "sag_continuous": continuous * resistance / 1000.0,
        "sag_peak": peak * resistance / 1000.0,
        "continuous": continuous,
        "peak": peak,
    }


def _validate_pack(
    params: dict[str, Any], results: dict[str, Any], errors: list[str]
) -> dict[str, float] | None:
    pack = _recompute_pack(params, errors)
    if pack is None:
        return None
    actual = results.get("battery_pack")
    if not isinstance(actual, dict):
        errors.append("p4_analysis_results.json: missing battery_pack")
        return pack
    expected = {
        "pack_nominal_v": pack["pack_v"],
        "pack_capacity_ah": pack["capacity"],
        "pack_energy_wh": pack["pack_energy"],
        "usable_energy_wh": pack["usable"],
        "reserve_energy_wh": pack["reserve"],
        "mission_available_wh": pack["available"],
        "pack_resistance_mohm": pack["resistance"],
        "sag_at_continuous_v": pack["sag_continuous"],
        "sag_at_peak_v": pack["sag_peak"],
    }
    for key, value in expected.items():
        got = actual.get(key)
        if not isinstance(got, (int, float)) or not _approx(float(got), value, 0.02):
            errors.append(f"battery_pack: {key}={got} does not match recomputed {value:.4f}")
    if not _approx(pack["pack_energy"], 66.6, 0.1):
        errors.append("battery_pack: pack energy must be 66.6 Wh for the 6S1P 3.0 Ah baseline")
    if not _approx(pack["available"], 43.29, 0.05):
        errors.append("battery_pack: mission-available energy must be 43.29 Wh")
    return pack


def _validate_power_budget(
    project_root: Path,
    params: dict[str, Any],
    results: dict[str, Any],
    pack: dict[str, float],
    errors: list[str],
) -> None:
    loads = params.get("loads")
    if not isinstance(loads, dict) or not isinstance(loads.get("mode_power_w"), dict):
        errors.append("power_parameters.json: missing loads.mode_power_w")
        return
    modes = loads["mode_power_w"]
    rows = _read_csv(
        project_root / POWER / "data" / "power_budget.csv",
        POWER_BUDGET_COLUMNS,
        "power_budget.csv",
        errors,
    )
    if rows is None:
        return
    expected_modes = {"standby", "idle", "eco", "nominal", "high", "placement"}
    if {row["mode"] for row in rows} != expected_modes:
        errors.append("power_budget.csv: mode set mismatch")
    result_rows = results.get("power_budget")
    if not isinstance(result_rows, list):
        errors.append("p4_analysis_results.json: missing power_budget")
        return
    result_by_mode = {str(row["mode"]): row for row in result_rows if isinstance(row, dict)}
    for row in rows:
        mode = row["mode"]
        if mode not in modes:
            continue
        values = modes[mode]
        total = sum(_as_float(value) for value in values.values())
        if not _approx(_as_float(row["total_w"]), total, 0.01):
            errors.append(f"power_budget.csv: {mode} total_w mismatch")
        if not _approx(_as_float(row["current_a"]), total / pack["pack_v"], 0.01):
            errors.append(f"power_budget.csv: {mode} current_a mismatch")
        if not _approx(_as_float(row["endurance_min"]), pack["available"] / total * 60.0, 0.2):
            errors.append(f"power_budget.csv: {mode} endurance_min mismatch")
        for column in (
            "soc_npu_w",
            "motors_w",
            "sensors_radio_w",
            "mcu_misc_w",
            "converter_w",
            "payload_w",
        ):
            key = column.removesuffix("_w")
            param_key = "soc_npu" if key == "soc_npu" else key
            if param_key in values and not _approx(
                _as_float(row[column]), _as_float(values[param_key]), 0.001
            ):
                errors.append(f"power_budget.csv: {mode} {column} mismatch")
        if mode not in result_by_mode or not _approx(
            _as_float(result_by_mode[mode]["total_w"]), total, 0.01
        ):
            errors.append(f"p4_analysis_results.json: power_budget {mode} mismatch")
    if not _approx(
        _as_float(next(row for row in rows if row["mode"] == "eco")["total_w"]), 24.0, 0.01
    ):
        errors.append("power_budget.csv: eco mode must be 24.0 W")
    if not _approx(
        _as_float(next(row for row in rows if row["mode"] == "nominal")["total_w"]), 36.0, 0.01
    ):
        errors.append("power_budget.csv: nominal mode must be 36.0 W")

    peak_current = (
        _as_float(loads["motor_peak_w_total"]) + _as_float(loads["avionics_peak_w"])
    ) / pack["pack_v"]
    margins = results.get("current_margins")
    if not isinstance(margins, dict):
        errors.append("p4_analysis_results.json: missing current_margins")
    else:
        if not _approx(_as_float(margins.get("worst_case_peak_current_a", 0)), peak_current, 0.02):
            errors.append("current_margins: worst_case_peak_current_a mismatch")
        cont_margin = (pack["continuous"] - peak_current) / peak_current
        peak_margin = (pack["peak"] - peak_current) / peak_current
        if not _approx(_as_float(margins.get("continuous_margin_fraction", 0)), cont_margin, 0.01):
            errors.append("current_margins: continuous margin mismatch")
        if not _approx(_as_float(margins.get("peak_margin_fraction", 0)), peak_margin, 0.01):
            errors.append("current_margins: peak margin mismatch")
        if cont_margin < 0.20 or peak_margin < 0.20:
            errors.append("current_margins: BMS current margin below 20 %")
        if margins.get("passes_20_percent") is not True:
            errors.append("current_margins: passes_20_percent must be true")


def _validate_missions(
    project_root: Path,
    params: dict[str, Any],
    results: dict[str, Any],
    pack: dict[str, float],
    errors: list[str],
) -> dict[str, dict[str, float]]:
    profiles = params.get("mission_profiles")
    if not isinstance(profiles, dict):
        errors.append("power_parameters.json: missing mission_profiles")
        return {}
    rows = _read_csv(
        project_root / POWER / "data" / "mission_profiles.csv",
        MISSION_COLUMNS,
        "mission_profiles.csv",
        errors,
    )
    if rows is None:
        return {}
    result_profiles = results.get("mission_profiles")
    if not isinstance(result_profiles, dict):
        errors.append("p4_analysis_results.json: missing mission_profiles")
        return {}
    summary: dict[str, dict[str, float]] = {}
    for profile_name, profile in profiles.items():
        segments = profile.get("segments")
        if not isinstance(segments, list):
            errors.append(f"mission_profiles: {profile_name} segments invalid")
            continue
        energy = 0.0
        duration = 0.0
        for segment in segments:
            minutes = _as_float(segment["duration_min"])
            power = _as_float(segment["power_w"])
            seg_energy = power * minutes / 60.0
            energy += seg_energy
            duration += minutes
        if profile_name not in result_profiles:
            errors.append(f"p4_analysis_results.json: missing mission {profile_name}")
            continue
        actual = result_profiles[profile_name]
        if not isinstance(actual, dict):
            errors.append(f"mission_profiles: {profile_name} not an object")
            continue
        if not _approx(_as_float(actual.get("mission_energy_wh", 0)), energy, 0.01):
            errors.append(f"mission_profiles: {profile_name} energy mismatch")
        if not _approx(_as_float(actual.get("duration_min", 0)), duration, 0.01):
            errors.append(f"mission_profiles: {profile_name} duration mismatch")
        margin = (pack["available"] - energy) / energy
        if not _approx(_as_float(actual.get("margin_fraction", 0)), margin, 0.002):
            errors.append(f"mission_profiles: {profile_name} margin mismatch")
        if not _approx(_as_float(actual.get("margin_percent", 0)), margin * 100.0, 0.2):
            errors.append(f"mission_profiles: {profile_name} margin_percent mismatch")
        if margin < 0.20:
            errors.append(f"mission_profiles: {profile_name} margin {margin * 100:.1f}% below 20%")
        if actual.get("passes_20_percent_margin") is not True:
            errors.append(f"mission_profiles: {profile_name} must pass 20% margin")
        summary[profile_name] = {"energy": energy, "duration": duration, "margin": margin}
    if "M45_nominal" not in summary or not _approx(summary["M45_nominal"]["duration"], 45.0, 0.01):
        errors.append("mission_profiles: M45_nominal must be 45 min")
    if "M90_eco" not in summary or not _approx(summary["M90_eco"]["duration"], 90.0, 0.01):
        errors.append("mission_profiles: M90_eco must be 90 min")
    if "M45_nominal" in summary and not _approx(summary["M45_nominal"]["energy"], 27.65, 0.02):
        errors.append("mission_profiles: M45_nominal energy must be 27.65 Wh")
    if "M90_eco" in summary and not _approx(summary["M90_eco"]["energy"], 35.405, 0.05):
        errors.append("mission_profiles: M90_eco energy must be 35.405 Wh")
    expected_rows: list[dict[str, Any]] = []
    for profile_name, profile in profiles.items():
        segments = profile.get("segments")
        if not isinstance(segments, list):
            continue
        cumulative = 0.0
        for segment in segments:
            minutes = _as_float(segment["duration_min"])
            power = _as_float(segment["power_w"])
            energy = power * minutes / 60.0
            cumulative += energy
            expected_rows.append(
                {
                    "profile": profile_name,
                    "segment": str(segment["name"]),
                    "duration_min": minutes,
                    "power_w": power,
                    "energy_wh": energy,
                    "cumulative_energy_wh": cumulative,
                    "basis": str(segment["basis"]),
                }
            )
    if len(rows) != len(expected_rows):
        errors.append(
            f"mission_profiles.csv: expected {len(expected_rows)} rows, found {len(rows)}"
        )
    for index, (row, expected) in enumerate(zip(rows, expected_rows)):
        label = (
            f"mission_profiles.csv: row {index + 1} ({expected['profile']}/{expected['segment']})"
        )
        if row["profile"] != expected["profile"] or row["segment"] != expected["segment"]:
            errors.append(f"{label}: profile/segment name or order mismatch")
        if not _approx(_as_float(row["duration_min"]), expected["duration_min"], 0.01):
            errors.append(f"{label}: duration_min mismatch")
        if not _approx(_as_float(row["power_w"]), expected["power_w"], 0.01):
            errors.append(f"{label}: power_w mismatch")
        if not _approx(_as_float(row["energy_wh"]), expected["energy_wh"], 0.002):
            errors.append(f"{label}: energy_wh mismatch")
        if not _approx(
            _as_float(row["cumulative_energy_wh"]), expected["cumulative_energy_wh"], 0.004
        ):
            errors.append(f"{label}: cumulative_energy_wh mismatch")
        if row["basis"] != expected["basis"]:
            errors.append(f"{label}: basis text mismatch")
    return summary


def _validate_standby_and_node(
    params: dict[str, Any],
    results: dict[str, Any],
    pack: dict[str, float],
    missions: dict[str, dict[str, float]],
    errors: list[str],
) -> None:
    standby = params.get("standby")
    if not isinstance(standby, dict) or not isinstance(standby.get("allocations_mw"), dict):
        errors.append("power_parameters.json: missing standby object")
    else:
        total_mw = sum(_as_float(value) for value in standby["allocations_mw"].values())
        hours = _as_float(standby["required_hours"])
        energy = total_mw / 1000.0 * hours
        if not _approx(total_mw, 100.0, 0.01):
            errors.append("standby: total allocation must be 100 mW")
        actual = results.get("standby")
        if not isinstance(actual, dict):
            errors.append("p4_analysis_results.json: missing standby")
        else:
            if not _approx(_as_float(actual.get("total_mw", 0)), total_mw, 0.01):
                errors.append("standby: total_mw mismatch")
            if not _approx(_as_float(actual.get("energy_wh", 0)), energy, 0.01):
                errors.append("standby: energy_wh mismatch")
            post = actual.get("post_standby_missions")
            if not isinstance(post, dict):
                errors.append("standby: missing post_standby_missions")
            else:
                post_available = pack["available"] - energy
                for mission_name, mission in missions.items():
                    entry = post.get(mission_name)
                    if not isinstance(entry, dict):
                        errors.append(f"standby: missing post-standby mission {mission_name}")
                        continue
                    margin = (post_available - mission["energy"]) / mission["energy"]
                    if not _approx(_as_float(entry.get("margin_percent", 0)), margin * 100.0, 0.2):
                        errors.append(f"standby: {mission_name} post-standby margin mismatch")
                m45 = post.get("M45_nominal", {})
                m90 = post.get("M90_eco", {})
                if not isinstance(m45, dict) or m45.get("passes_20_percent_margin") is not True:
                    errors.append("standby: M45 after 72 h standby must retain 20% margin")
                if not isinstance(m90, dict) or m90.get("passes_20_percent_margin") is not False:
                    errors.append(
                        "standby: M90 after 72 h standby must be flagged as requiring recharge"
                    )

    node = params.get("sensor_node")
    if not isinstance(node, dict):
        errors.append("power_parameters.json: missing sensor_node object")
        return
    voltage = _as_float(node["cell_nominal_v"])
    energy = voltage * _as_float(node["cell_capacity_ah"])
    usable = energy * _as_float(node["usable_fraction"]) * _as_float(node["temperature_derating"])
    hours = _as_float(node["required_standby_days"]) * 24.0
    sleep_w = _as_float(node["sleep_current_ua"]) * 1e-6 * voltage
    base_w = (
        sleep_w
        + _as_float(node["sensor_average_mw"]) / 1000.0
        + _as_float(node["mcu_average_mw"]) / 1000.0
    ) / _as_float(node["regulator_efficiency"])
    tx_w = _as_float(node["radio_tx_current_ma"]) / 1000.0 * voltage
    rx_w = _as_float(node["radio_rx_current_ma"]) / 1000.0 * voltage
    total = base_w * hours + (
        tx_w * _as_float(node["radio_tx_seconds_per_day"]) / 3600.0
        + rx_w * _as_float(node["radio_rx_seconds_per_day"]) / 3600.0
    ) * _as_float(node["required_standby_days"])
    actual_node = results.get("sensor_node")
    if not isinstance(actual_node, dict):
        errors.append("p4_analysis_results.json: missing sensor_node")
        return
    if not _approx(_as_float(actual_node.get("cell_energy_wh", 0)), energy, 0.01):
        errors.append("sensor_node: cell_energy_wh mismatch")
    if not _approx(_as_float(actual_node.get("derated_usable_energy_wh", 0)), usable, 0.01):
        errors.append("sensor_node: derated_usable_energy_wh mismatch")
    if not _approx(_as_float(actual_node.get("total_energy_30d_wh", 0)), total, 0.005):
        errors.append("sensor_node: total_energy_30d_wh mismatch")
    if total > usable:
        errors.append("sensor_node: 30-day energy exceeds derated usable energy")
    if not _approx(
        _as_float(actual_node.get("fraction_of_derated_usable", 0)), total / usable, 0.002
    ):
        errors.append("sensor_node: fraction mismatch")
    if actual_node.get("passes") is not True:
        errors.append("sensor_node: must pass")


def _validate_thermal(
    project_root: Path, params: dict[str, Any], results: dict[str, Any], errors: list[str]
) -> None:
    thermal = params.get("thermal")
    loads = params.get("loads")
    if (
        not isinstance(thermal, dict)
        or not isinstance(loads, dict)
        or not isinstance(loads.get("mode_power_w"), dict)
    ):
        errors.append("power_parameters.json: missing thermal/loads objects")
        return
    rows = _read_csv(
        project_root / POWER / "data" / "thermal_nodes.csv",
        THERMAL_COLUMNS,
        "thermal_nodes.csv",
        errors,
    )
    if rows is None:
        return
    area = _as_float(thermal["enclosure_area_m2"])
    h_eff = _as_float(thermal["h_eff_w_m2k"])
    r_surface = 1.0 / (h_eff * area)
    r_cs = _as_float(thermal["chassis_to_surface_k_per_w"])
    r_bc = _as_float(thermal["battery_to_chassis_k_per_w"])
    r_ba = _as_float(thermal["battery_to_ambient_k_per_w"])
    motor_fraction = _as_float(thermal["motor_heat_to_chassis_fraction"])
    sensor_fraction = _as_float(thermal["sensor_heat_to_enclosure_fraction"])
    high_limit = _as_float(thermal["high_mode_max_ambient_c"])
    cell_limit = _as_float(thermal["cell_discharge_limit_c"])
    modes = loads["mode_power_w"]
    actual_thermal = results.get("thermal")
    if not isinstance(actual_thermal, dict):
        errors.append("p4_analysis_results.json: missing thermal")
        return
    result_rows = actual_thermal.get("rows")
    if not isinstance(result_rows, list):
        errors.append("thermal: missing rows")
        return
    result_by_key = {
        (str(row["mode"]), _round_key(_as_float(row["ambient_c"]))): row
        for row in result_rows
        if isinstance(row, dict)
    }
    for row in rows:
        mode = row["mode"]
        ambient = _as_float(row["ambient_c"])
        if mode not in modes:
            errors.append(f"thermal_nodes.csv: unknown mode {mode}")
            continue
        values = modes[mode]
        enclosure_heat = (
            _as_float(values["soc_npu"])
            + _as_float(values["mcu_misc"])
            + _as_float(values["converter"])
            + _as_float(values["motors"]) * motor_fraction
            + _as_float(values["sensors_radio"]) * sensor_fraction
        )
        surface = ambient + enclosure_heat * r_surface
        chassis = surface + enclosure_heat * r_cs
        battery_heat = (
            _as_float(thermal["battery_self_heat_w"]) + _as_float(values["payload"]) * 0.1
        )
        battery = (chassis / r_bc + battery_heat + ambient / r_ba) / (1.0 / r_bc + 1.0 / r_ba)
        high_allowed = mode != "high" or ambient <= high_limit
        cell_ok = battery <= cell_limit
        if not _approx(_as_float(row["enclosure_heat_w"]), enclosure_heat, 0.02):
            errors.append(f"thermal_nodes.csv: {mode}@{ambient} enclosure_heat_w mismatch")
        if not _approx(_as_float(row["surface_c"]), surface, 0.05):
            errors.append(f"thermal_nodes.csv: {mode}@{ambient} surface_c mismatch")
        if not _approx(_as_float(row["battery_c"]), battery, 0.05):
            errors.append(f"thermal_nodes.csv: {mode}@{ambient} battery_c mismatch")
        if (row["high_mode_allowed"] == "True") != high_allowed:
            errors.append(f"thermal_nodes.csv: {mode}@{ambient} high_mode_allowed mismatch")
        if (row["cell_limit_ok"] == "True") != cell_ok:
            errors.append(f"thermal_nodes.csv: {mode}@{ambient} cell_limit_ok mismatch")
        key = (mode, _round_key(ambient))
        if key not in result_by_key:
            errors.append(f"p4_analysis_results.json: thermal row {mode}@{ambient} missing")
        else:
            if not _approx(_as_float(result_by_key[key]["battery_c"]), battery, 0.05):
                errors.append(f"thermal: result row {mode}@{ambient} battery mismatch")
        if ambient == 55.0 and mode in {"eco", "nominal"} and battery > cell_limit:
            errors.append(f"thermal: {mode} at +55 C exceeds 60 C cell limit ({battery:.2f} C)")
        if ambient == 55.0 and mode == "high" and high_allowed:
            errors.append("thermal: high mode must be prohibited at +55 C ambient")
        if ambient == 55.0 and mode == "nominal" and not (battery > 55.0):
            errors.append("thermal: nominal at +55 C must show the >55 C finding")
    for required in (
        ("eco", 55.0),
        ("nominal", 55.0),
        ("high", 55.0),
        ("nominal", 50.0),
        ("eco", 25.0),
    ):
        if not any(
            r["mode"] == required[0] and _approx(_as_float(r["ambient_c"]), required[1], 0.01)
            for r in rows
        ):
            errors.append(f"thermal_nodes.csv: missing required row {required[0]}@{required[1]}")
    if not _approx(r_surface, 0.313, 0.005):
        errors.append("thermal: surface resistance must be ~0.313 K/W")

    heater_w = _as_float(thermal["battery_heater_w"])
    capacity = _as_float(thermal["battery_thermal_capacity_j_per_k"])
    tau = capacity * r_ba
    steady_rise = heater_w * r_ba
    target_rise = _as_float(thermal["battery_heater_target_c"]) - _as_float(
        thermal["ambient_min_c"]
    )
    if target_rise >= steady_rise:
        errors.append("thermal: heater cannot reach cold target")
    else:
        preheat_s = tau * math.log(steady_rise / (steady_rise - target_rise))
        preheat_energy = heater_w * preheat_s / 3600.0
        cold_actual = actual_thermal.get("cold_start")
        if not isinstance(cold_actual, dict):
            errors.append("thermal: missing cold_start")
        else:
            if not _approx(_as_float(cold_actual.get("thermal_time_constant_s", 0)), tau, 0.1):
                errors.append("thermal: cold time constant mismatch")
            if not _approx(_as_float(cold_actual.get("preheat_time_s", 0)), preheat_s, 1.0):
                errors.append("thermal: preheat time mismatch")
            if not _approx(
                _as_float(cold_actual.get("preheat_energy_wh", 0)), preheat_energy, 0.02
            ):
                errors.append("thermal: preheat energy mismatch")
            if cold_actual.get("feasible") is not True:
                errors.append("thermal: cold preheat must be feasible")
        if not _approx(preheat_s, 570.7, 1.0):
            errors.append("thermal: preheat time must be ~570.7 s")

    hot = actual_thermal.get("hot_ambient")
    if not isinstance(hot, dict):
        errors.append("thermal: missing hot_ambient")
    else:
        if hot.get("high_mode_allowed") is not False:
            errors.append("thermal: hot_ambient.high_mode_allowed must be false")
        if hot.get("ecr_required") is not True:
            errors.append("thermal: hot_ambient.ecr_required must be true")
        if not _approx(_as_float(hot.get("eco_battery_c", 0)), 57.36, 0.1):
            errors.append("thermal: hot eco battery temperature mismatch")
        if not _approx(_as_float(hot.get("nominal_battery_c", 0)), 58.09, 0.1):
            errors.append("thermal: hot nominal battery temperature mismatch")

    summary = results.get("summary")
    if not isinstance(summary, dict) or summary.get("thermal_cell_limit_pass") is not True:
        errors.append("summary: thermal_cell_limit_pass must be true for allowed modes")


def _round_key(value: float) -> int:
    return round(value)


def _validate_scenarios(
    results: dict[str, Any],
    pack: dict[str, float],
    missions: dict[str, dict[str, float]],
    errors: list[str],
) -> None:
    actual = results.get("scenarios")
    if not isinstance(actual, dict) or not isinstance(actual.get("scenarios"), dict):
        errors.append("p4_analysis_results.json: missing scenarios")
        return
    scenarios = actual["scenarios"]
    cold_factor = 0.9 * 0.95
    m45 = missions.get("M45_nominal", {}).get("energy")
    m90 = missions.get("M90_eco", {}).get("energy")
    if m45 is None or m90 is None:
        return
    cold_available = pack["available"] * cold_factor
    checks = {
        "M45_nominal_25C": (pack["available"], m45),
        "M90_eco_25C": (pack["available"], m90),
        "M45_cold_external_preheat": (cold_available, m45 + 3.0),
        "M45_cold_pack_preheat": (cold_available, m45 + 3.0 + 1.585222),
        "M45_after_72h_standby": (pack["available"] - 7.2, m45),
    }
    for name, (available, energy) in checks.items():
        entry = scenarios.get(name)
        if not isinstance(entry, dict):
            errors.append(f"scenarios: missing {name}")
            continue
        margin = (available - energy) / energy * 100.0
        if not _approx(_as_float(entry.get("margin_percent", 0)), margin, 0.3):
            errors.append(f"scenarios: {name} margin mismatch")
    external = scenarios.get("M45_cold_external_preheat", {})
    if not isinstance(external, dict) or external.get("passes_20_percent") is not True:
        errors.append("scenarios: cold external preheat must pass 20% margin")
    pack_preheat = scenarios.get("M45_cold_pack_preheat", {})
    if not isinstance(pack_preheat, dict) or pack_preheat.get("passes_20_percent") is not False:
        errors.append("scenarios: pack-powered preheat must be flagged below 20%")
    m90_standby = scenarios.get("M90_after_72h_standby", {})
    if not isinstance(m90_standby, dict) or m90_standby.get("passes_20_percent") is not False:
        errors.append("scenarios: M90 after 72 h standby must be flagged as requiring recharge")


def _validate_bms(
    project_root: Path, params: dict[str, Any], results: dict[str, Any], errors: list[str]
) -> None:
    rows = _read_csv(
        project_root / POWER / "data" / "bms_protection_matrix.csv",
        BMS_COLUMNS,
        "bms_protection_matrix.csv",
        errors,
    )
    if rows is not None:
        ids = {row["id"] for row in rows}
        if ids != EXPECTED_BMS_IDS:
            errors.append(
                f"bms_protection_matrix.csv: ID set mismatch (missing={sorted(EXPECTED_BMS_IDS - ids)}, extra={sorted(ids - EXPECTED_BMS_IDS)})"
            )
        if len(rows) != 20:
            errors.append("bms_protection_matrix.csv: must have 20 rows")
        result_rows = results.get("bms_protection_matrix")
        if not isinstance(result_rows, list) or len(result_rows) != 20:
            errors.append("p4_analysis_results.json: bms_protection_matrix must have 20 rows")
        for row in rows:
            if not row["threshold"] or not row["action"] or not row["requirements"]:
                errors.append(f"bms_protection_matrix.csv: incomplete row {row['id']}")
        by_id = {row["id"]: row for row in rows}
        if "18.0 A" not in by_id.get("BMS-OC-L1", {}).get("threshold", ""):
            errors.append("bms_protection_matrix.csv: BMS-OC-L1 must be 18.0 A")
        if "25.0 A" not in by_id.get("BMS-OC-L2", {}).get("threshold", ""):
            errors.append("bms_protection_matrix.csv: BMS-OC-L2 must be 25.0 A")
        if "40 A" not in by_id.get("BMS-SC", {}).get("threshold", ""):
            errors.append("bms_protection_matrix.csv: BMS-SC must be 40 A")
        if "0 to 45 C" not in by_id.get("BMS-CHG-TEMP", {}).get("threshold", ""):
            errors.append("bms_protection_matrix.csv: BMS-CHG-TEMP must be 0 to 45 C")
        if "60 C" not in by_id.get("BMS-DIS-TEMP", {}).get("threshold", ""):
            errors.append("bms_protection_matrix.csv: BMS-DIS-TEMP must reach 60 C")
    bms = params.get("bms")
    if not isinstance(bms, dict):
        errors.append("power_parameters.json: missing bms object")
    else:
        if not (
            _as_float(bms["overcurrent_l1_a"])
            < _as_float(bms["overcurrent_l2_a"])
            < _as_float(bms["short_circuit_a"])
        ):
            errors.append("bms: overcurrent thresholds must be ordered L1 < L2 < short")
        if not (_as_float(bms["charge_min_c"]) == 0.0 and _as_float(bms["charge_max_c"]) == 45.0):
            errors.append("bms: charge window must be 0-45 C")
        if not (
            _as_float(bms["discharge_min_c"]) == -20.0
            and _as_float(bms["discharge_cutoff_c"]) == 60.0
        ):
            errors.append("bms: discharge window must be -20 to 60 C")
        if (
            _as_float(bms["discharge_derate_c"]) != 50.0
            or _as_float(bms["discharge_warning_c"]) != 55.0
        ):
            errors.append("bms: derate/warning thresholds must be 50/55 C")

    transitions = _read_csv(
        project_root / POWER / "data" / "bms_transitions.csv",
        TRANSITION_COLUMNS,
        "bms_transitions.csv",
        errors,
    )
    if transitions is None:
        return
    if len(transitions) != 24:
        errors.append("bms_transitions.csv: must have 24 transitions")
    states_seen: set[str] = set()
    for row in transitions:
        for key in ("from_state", "to_state"):
            state = row[key]
            if state == "ANY":
                continue
            if state not in EXPECTED_STATES:
                errors.append(f"bms_transitions.csv: unknown state {state}")
            states_seen.add(state)
        if not row["trigger"] or not row["guard"] or not row["action"]:
            errors.append(f"bms_transitions.csv: incomplete row {row['id']}")
    if states_seen != EXPECTED_STATES:
        errors.append(
            f"bms_transitions.csv: not all states used (missing={sorted(EXPECTED_STATES - states_seen)})"
        )
    # Reachability from OFF ignoring guards.
    reachable: set[str] = {"OFF"}
    changed = True
    while changed:
        changed = False
        for row in transitions:
            source = row["from_state"]
            target = row["to_state"]
            if (source == "ANY" and reachable) or source in reachable:
                if target not in reachable:
                    reachable.add(target)
                    changed = True
    if reachable != EXPECTED_STATES:
        errors.append(
            f"bms_transitions.csv: unreachable states {sorted(EXPECTED_STATES - reachable)}"
        )


def _validate_wiring(
    project_root: Path, params: dict[str, Any], results: dict[str, Any], errors: list[str]
) -> None:
    wiring = params.get("wiring")
    if not isinstance(wiring, dict) or not isinstance(wiring.get("circuits"), list):
        errors.append("power_parameters.json: missing wiring object")
        return
    rows = _read_csv(
        project_root / POWER / "data" / "wiring_schedule.csv",
        WIRING_COLUMNS,
        "wiring_schedule.csv",
        errors,
    )
    if rows is None:
        return
    if len(rows) != len(wiring["circuits"]):
        errors.append("wiring_schedule.csv: circuit count mismatch")
    table = wiring["awg_resistance_mohm_per_m"]
    if not isinstance(table, dict):
        errors.append("power_parameters.json: wiring AWG table invalid")
        return
    max_power = _as_float(wiring["max_power_drop_percent"])
    max_signal = _as_float(wiring["max_signal_drop_percent"])
    max_density = _as_float(wiring["max_current_density_a_per_mm2"])
    result_rows = results.get("wiring")
    if not isinstance(result_rows, list):
        errors.append("p4_analysis_results.json: missing wiring")
        return
    result_by_id = {str(row["circuit_id"]): row for row in result_rows if isinstance(row, dict)}
    for circuit in wiring["circuits"]:
        cid = str(circuit["circuit_id"])
        awg = str(circuit["awg"])
        if awg not in table:
            errors.append(f"wiring: AWG {awg} missing from table")
            continue
        loop_r = 2.0 * _as_float(circuit["length_m"]) * _as_float(table[awg])
        current = _as_float(circuit["current_a"])
        voltage = _as_float(circuit["voltage_v"])
        drop = current * loop_r / 1000.0
        drop_pct = drop / voltage * 100.0
        diameter = 0.127 * (92.0 ** ((36.0 - _as_float(awg)) / 39.0))
        area = math.pi * (diameter / 2.0) ** 2
        density = current / area
        limit = max_signal if bool(circuit["signal"]) else max_power
        row = next((r for r in rows if r["circuit_id"] == cid), None)
        if row is None:
            errors.append(f"wiring_schedule.csv: missing {cid}")
            continue
        if not _approx(_as_float(row["loop_resistance_mohm"]), loop_r, 0.1):
            errors.append(f"wiring_schedule.csv: {cid} loop resistance mismatch")
        if not _approx(_as_float(row["drop_percent"]), drop_pct, 0.01):
            errors.append(f"wiring_schedule.csv: {cid} drop percent mismatch")
        if not _approx(_as_float(row["current_density_a_per_mm2"]), density, 0.01):
            errors.append(f"wiring_schedule.csv: {cid} current density mismatch")
        if drop_pct > limit:
            errors.append(f"wiring_schedule.csv: {cid} drop {drop_pct:.2f}% exceeds {limit}%")
        if density > max_density:
            errors.append(
                f"wiring_schedule.csv: {cid} current density {density:.2f} exceeds {max_density}"
            )
        if row["passes"] != "True":
            errors.append(f"wiring_schedule.csv: {cid} must pass")
        result_row = result_by_id.get(cid)
        if not isinstance(result_row, dict):
            errors.append(f"p4_analysis_results.json: wiring {cid} missing")
        elif not _approx(_as_float(result_row["drop_percent"]), drop_pct, 0.01):
            errors.append(f"p4_analysis_results.json: wiring {cid} drop mismatch")
    summary = results.get("summary")
    if isinstance(summary, dict) and summary.get("wiring_all_pass") is not True:
        errors.append("summary: wiring_all_pass must be true")


def _validate_ecr_and_safety(project_root: Path, params: dict[str, Any], errors: list[str]) -> None:
    ecr_path = project_root / ECR
    if not ecr_path.exists():
        return
    text = ecr_path.read_text(encoding="utf-8", errors="replace")
    for phrase in ("PROPOSED", "60 °C", "0–45 °C", "−20", "50 °C ambient"):
        if phrase.lower() not in text.lower():
            errors.append(f"ECR-0001: missing key phrase '{phrase}'")
    safety = params.get("safety")
    if not isinstance(safety, dict):
        errors.append("power_parameters.json: missing safety object")
        return
    for key in (
        "single_placement_gate",
        "payload_locks_closed_on_power_loss",
        "bms_independent_hardware_protection",
        "contactor_hardware_path",
        "charge_inhibit_outside_0_45_c",
        "discharge_inhibit_outside_minus20_60_c",
        "high_mode_prohibited_above_50_c_ambient",
        "ecr_0001_required_for_60_c_cell_limit",
    ):
        if safety.get(key) is not True:
            errors.append(f"safety: {key} must be true")


def _validate_traceability(project_root: Path, results: dict[str, Any], errors: list[str]) -> None:
    rows = _read_csv(
        project_root / POWER / "data" / "p4_traceability.csv",
        TRACE_COLUMNS,
        "p4_traceability.csv",
        errors,
    )
    if rows is None:
        return
    if len(rows) != 12 or {row["artifact_id"] for row in rows} != EXPECTED_TRACE_IDS:
        errors.append("p4_traceability.csv: must have 12 expected artifact IDs")
    result_rows = results.get("traceability")
    if not isinstance(result_rows, list) or len(result_rows) != 12:
        errors.append("p4_analysis_results.json: traceability must have 12 rows")
    for row in rows:
        if not row["requirements"] or not row["status"] or not row["verification_method"]:
            errors.append(f"p4_traceability.csv: incomplete row {row['artifact_id']}")


def _validate_docs(project_root: Path, errors: list[str]) -> None:
    for relative in REQUIRED_P4_DOCS:
        path = project_root / relative
        if not path.exists():
            errors.append(f"missing required P4 file: {relative}")
    for relative, headings in REQUIRED_HEADINGS.items():
        path = project_root / relative
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for heading in headings:
            if heading not in text:
                errors.append(f"{relative}: missing heading '{heading}'")
        for token in BACKTICK_RE.findall(text):
            if FORBIDDEN_IDENTIFIER_RE.search(token):
                errors.append(f"{relative}: forbidden identifier token in `{token}`")
    for relative, phrases in REQUIRED_PHRASES.items():
        path = project_root / relative
        if not path.exists():
            continue
        lowered = path.read_text(encoding="utf-8", errors="replace").lower()
        for phrase in phrases:
            if phrase.lower() not in lowered:
                errors.append(f"{relative}: missing required phrase '{phrase}'")
    # Evidence summary must not claim physical tests.
    evidence = project_root / "12-results-and-evidence/p4/p4_verification_summary.md"
    if evidence.exists():
        lowered = evidence.read_text(encoding="utf-8", errors="replace").lower()
        if "no bench" not in lowered or "not executed" not in lowered:
            errors.append("p4_verification_summary.md: must state no bench / not executed")


def validate(project_root: Path) -> list[str]:
    errors: list[str] = []
    _validate_docs(project_root, errors)

    params = _load_json_object(
        project_root / POWER / "data" / "power_parameters.json", "power_parameters.json", errors
    )
    results = _load_json_object(
        project_root / POWER / "data" / "p4_analysis_results.json",
        "p4_analysis_results.json",
        errors,
    )
    if params is None or results is None:
        return errors

    inputs = results.get("inputs")
    if not isinstance(inputs, dict):
        errors.append("p4_analysis_results.json: missing inputs")
    else:
        if inputs.get("parameters_sha256") != _sha256(
            project_root / POWER / "data" / "power_parameters.json"
        ):
            errors.append(
                "p4_analysis_results.json: stale inputs.parameters_sha256 (re-run run_p4_analysis.py)"
            )
        script = project_root / POWER / "analysis" / "run_p4_analysis.py"
        if script.exists() and inputs.get("analysis_script_sha256") != _sha256(script):
            errors.append(
                "p4_analysis_results.json: stale inputs.analysis_script_sha256 (re-run run_p4_analysis.py)"
            )

    _scan_json_strings(params, "power_parameters.json", errors)
    _scan_json_strings(results, "p4_analysis_results.json", errors)
    for csv_name, columns in (
        ("power_budget.csv", POWER_BUDGET_COLUMNS),
        ("mission_profiles.csv", MISSION_COLUMNS),
        ("thermal_nodes.csv", THERMAL_COLUMNS),
        ("bms_protection_matrix.csv", BMS_COLUMNS),
        ("bms_transitions.csv", TRANSITION_COLUMNS),
        ("wiring_schedule.csv", WIRING_COLUMNS),
        ("p4_traceability.csv", TRACE_COLUMNS),
    ):
        rows = _read_csv(project_root / POWER / "data" / csv_name, columns, csv_name, errors)
        if rows is None:
            continue
        for row in rows:
            for value in row.values():
                if value and FORBIDDEN_IDENTIFIER_RE.search(value):
                    errors.append(f"{csv_name}: forbidden identifier token in '{value[:80]}'")

    pack = _validate_pack(params, results, errors)
    if pack is not None:
        _validate_power_budget(project_root, params, results, pack, errors)
        missions = _validate_missions(project_root, params, results, pack, errors)
        _validate_standby_and_node(params, results, pack, missions, errors)
        _validate_scenarios(results, pack, missions, errors)
    _validate_thermal(project_root, params, results, errors)
    _validate_bms(project_root, params, results, errors)
    _validate_wiring(project_root, params, results, errors)
    _validate_ecr_and_safety(project_root, params, errors)
    _validate_traceability(project_root, results, errors)

    summary = results.get("summary")
    if not isinstance(summary, dict):
        errors.append("p4_analysis_results.json: missing summary")
    else:
        if summary.get("energy_margin_pass") is not True:
            errors.append("summary: energy_margin_pass must be true")
        if summary.get("bms_rows") != 20 or summary.get("wiring_rows") != 10:
            errors.append("summary: bms_rows must be 20 and wiring_rows must be 10")
        if not _approx(_as_float(summary.get("standby_energy_wh", 0)), 7.2, 0.01):
            errors.append("summary: standby_energy_wh must be 7.2")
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
    print("Power and thermal validation passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
