#!/usr/bin/env python3
"""Generate the P4 power, energy, BMS, wiring and thermal reference analysis for Project 02."""

from __future__ import annotations

import csv
import hashlib
import json
import math
from pathlib import Path
from typing import Any

POWER_DIR = Path(__file__).resolve().parents[1]
PARAMS_PATH = POWER_DIR / "data" / "power_parameters.json"
RESULTS_PATH = POWER_DIR / "data" / "p4_analysis_results.json"
PROJECT_ROOT = POWER_DIR.parent

MODE_ORDER = ("standby", "idle", "eco", "nominal", "high", "placement")
THERMAL_AMBIENTS = (25.0, 50.0, 55.0, -20.0)


def _load_params() -> dict[str, Any]:
    data = json.loads(PARAMS_PATH.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise SystemExit("power_parameters.json must contain a JSON object")
    return data


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _round(value: float, digits: int = 6) -> float:
    return round(float(value), digits)


def _sum_mode(mode: dict[str, Any]) -> float:
    return float(sum(float(value) for value in mode.values()))


def _pack_model(battery: dict[str, Any]) -> dict[str, Any]:
    series = int(battery["series_cells"])
    parallel = int(battery["parallel_strings"])
    cell_v = float(battery["cell_nominal_v"])
    capacity = float(battery["cell_capacity_ah"]) * parallel
    pack_v = series * cell_v
    pack_energy = pack_v * capacity
    usable = pack_energy * float(battery["usable_dod"])
    reserve = pack_energy * float(battery["reserve_fraction_of_nominal"])
    available = usable - reserve
    resistance = (
        series * float(battery["cell_internal_resistance_mohm"]) / parallel
        + float(battery["interconnect_resistance_mohm"])
        + float(battery["bms_resistance_mohm"])
    )
    continuous = float(battery["bms_continuous_a"])
    peak = float(battery["bms_peak_a"])
    sag_continuous = continuous * resistance / 1000.0
    sag_peak = peak * resistance / 1000.0
    return {
        "series_cells": series,
        "parallel_strings": parallel,
        "pack_nominal_v": _round(pack_v),
        "pack_capacity_ah": _round(capacity),
        "pack_energy_wh": _round(pack_energy),
        "usable_energy_wh": _round(usable),
        "reserve_energy_wh": _round(reserve),
        "mission_available_wh": _round(available),
        "pack_resistance_mohm": _round(resistance),
        "sag_at_continuous_v": _round(sag_continuous),
        "sag_at_peak_v": _round(sag_peak),
        "terminal_at_continuous_v": _round(pack_v - sag_continuous),
        "terminal_at_peak_v": _round(pack_v - sag_peak),
        "reserve_fraction_of_usable": _round(reserve / usable),
        "mass_g": _round(float(battery["pack_mass_g"])),
        "specific_energy_wh_per_kg": _round(pack_energy / (float(battery["pack_mass_g"]) / 1000.0)),
    }


def _mode_budget(loads: dict[str, Any], pack: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    pack_v = float(pack["pack_nominal_v"])
    available = float(pack["mission_available_wh"])
    for name in MODE_ORDER:
        mode = loads["mode_power_w"][name]
        total = _sum_mode(mode)
        current = total / pack_v
        rows.append(
            {
                "mode": name,
                "soc_npu_w": _round(float(mode["soc_npu"])),
                "motors_w": _round(float(mode["motors"])),
                "sensors_radio_w": _round(float(mode["sensors_radio"])),
                "mcu_misc_w": _round(float(mode["mcu_misc"])),
                "converter_w": _round(float(mode["converter"])),
                "payload_w": _round(float(mode["payload"])),
                "total_w": _round(total),
                "current_a": _round(current),
                "endurance_min": _round(available / total * 60.0 if total > 0 else 0.0),
                "energy_45min_wh": _round(total * 0.75),
                "energy_90min_wh": _round(total * 1.5),
            }
        )
    return rows


def _mission_profiles(
    profiles: dict[str, Any], pack: dict[str, Any]
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    summary: dict[str, Any] = {}
    available = float(pack["mission_available_wh"])
    for profile_name, profile in profiles.items():
        cumulative = 0.0
        duration = 0.0
        for segment in profile["segments"]:
            minutes = float(segment["duration_min"])
            power = float(segment["power_w"])
            energy = power * minutes / 60.0
            cumulative += energy
            duration += minutes
            rows.append(
                {
                    "profile": profile_name,
                    "segment": str(segment["name"]),
                    "duration_min": _round(minutes),
                    "power_w": _round(power),
                    "energy_wh": _round(energy),
                    "cumulative_energy_wh": _round(cumulative),
                    "basis": str(segment["basis"]),
                }
            )
        margin = (available - cumulative) / cumulative
        summary[profile_name] = {
            "description": str(profile["description"]),
            "duration_min": _round(duration),
            "mission_energy_wh": _round(cumulative),
            "available_energy_wh": _round(available),
            "margin_wh": _round(available - cumulative),
            "margin_fraction": _round(margin),
            "margin_percent": _round(margin * 100.0),
            "passes_20_percent_margin": margin >= 0.20,
            "average_power_w": _round(cumulative / (duration / 60.0)),
        }
    return rows, summary


def _standby_model(
    standby: dict[str, Any], pack: dict[str, Any], missions: dict[str, Any]
) -> dict[str, Any]:
    allocations = standby["allocations_mw"]
    total_mw = float(sum(float(value) for value in allocations.values()))
    total_w = total_mw / 1000.0
    hours = float(standby["required_hours"])
    energy = total_w * hours
    available = float(pack["mission_available_wh"])
    post = available - energy
    post_missions: dict[str, Any] = {}
    for name, mission in missions.items():
        need = float(mission["mission_energy_wh"])
        margin = (post - need) / need
        post_missions[name] = {
            "mission_energy_wh": _round(need),
            "post_standby_available_wh": _round(post),
            "margin_percent": _round(margin * 100.0),
            "passes_20_percent_margin": margin >= 0.20,
        }
    return {
        "allocations_mw": {key: _round(float(value)) for key, value in allocations.items()},
        "total_mw": _round(total_mw),
        "total_w": _round(total_w),
        "hours": _round(hours),
        "energy_wh": _round(energy),
        "fraction_of_mission_available": _round(energy / available),
        "post_standby_available_wh": _round(post),
        "post_standby_missions": post_missions,
        "notes": "72 h standby plus a 90 min mission requires a recharge or a shorter standby; 72 h standby plus the 45 min nominal mission retains the 20 % mission margin.",
    }


def _sensor_node_model(node: dict[str, Any]) -> dict[str, Any]:
    voltage = float(node["cell_nominal_v"])
    capacity = float(node["cell_capacity_ah"])
    energy = voltage * capacity
    usable = energy * float(node["usable_fraction"])
    days = float(node["required_standby_days"])
    hours = days * 24.0
    sleep_w = float(node["sleep_current_ua"]) * 1e-6 * voltage
    sensor_w = float(node["sensor_average_mw"]) / 1000.0
    mcu_w = float(node["mcu_average_mw"]) / 1000.0
    tx_w = float(node["radio_tx_current_ma"]) / 1000.0 * voltage
    rx_w = float(node["radio_rx_current_ma"]) / 1000.0 * voltage
    tx_energy = tx_w * float(node["radio_tx_seconds_per_day"]) / 3600.0
    rx_energy = rx_w * float(node["radio_rx_seconds_per_day"]) / 3600.0
    base_power = (sleep_w + sensor_w + mcu_w) / float(node["regulator_efficiency"])
    base_energy = base_power * hours
    total_energy = base_energy + (tx_energy + rx_energy) * days
    derated_usable = usable * float(node["temperature_derating"])
    return {
        "cell_energy_wh": _round(energy),
        "usable_energy_wh": _round(usable),
        "derated_usable_energy_wh": _round(derated_usable),
        "required_hours": _round(hours),
        "sleep_power_w": _round(sleep_w, 9),
        "base_power_w": _round(base_power, 9),
        "radio_energy_per_day_wh": _round(tx_energy + rx_energy, 9),
        "base_energy_30d_wh": _round(base_energy),
        "radio_energy_30d_wh": _round((tx_energy + rx_energy) * days),
        "total_energy_30d_wh": _round(total_energy),
        "fraction_of_derated_usable": _round(total_energy / derated_usable),
        "margin_percent": _round((derated_usable - total_energy) / total_energy * 100.0),
        "passes": total_energy <= derated_usable,
    }


def _thermal_model(
    thermal: dict[str, Any], loads: dict[str, Any], battery: dict[str, Any]
) -> dict[str, Any]:
    area = float(thermal["enclosure_area_m2"])
    h_eff = float(thermal["h_eff_w_m2k"])
    r_surface = 1.0 / (h_eff * area)
    r_chassis_surface = float(thermal["chassis_to_surface_k_per_w"])
    r_battery_chassis = float(thermal["battery_to_chassis_k_per_w"])
    r_battery_ambient = float(thermal["battery_to_ambient_k_per_w"])
    motor_fraction = float(thermal["motor_heat_to_chassis_fraction"])
    sensor_fraction = float(thermal["sensor_heat_to_enclosure_fraction"])
    cell_limit = float(thermal["cell_discharge_limit_c"])
    high_limit = float(thermal["high_mode_max_ambient_c"])

    mode_rows: list[dict[str, Any]] = []
    for name in MODE_ORDER:
        mode = loads["mode_power_w"][name]
        enclosure_heat = (
            float(mode["soc_npu"])
            + float(mode["mcu_misc"])
            + float(mode["converter"])
            + float(mode["motors"]) * motor_fraction
            + float(mode["sensors_radio"]) * sensor_fraction
        )
        battery_heat = float(thermal["battery_self_heat_w"]) + float(mode["payload"]) * 0.1
        for ambient in THERMAL_AMBIENTS:
            surface = ambient + enclosure_heat * r_surface
            chassis = surface + enclosure_heat * r_chassis_surface
            soc = chassis + float(mode["soc_npu"]) * float(thermal["soc_to_chassis_k_per_w"])
            mcu = chassis + float(mode["mcu_misc"]) * float(thermal["mcu_to_chassis_k_per_w"])
            battery_temp = (
                chassis / r_battery_chassis + battery_heat + ambient / r_battery_ambient
            ) / (1.0 / r_battery_chassis + 1.0 / r_battery_ambient)
            high_allowed = name != "high" or ambient <= high_limit
            cell_ok = battery_temp <= cell_limit
            touch_guard_required = surface > float(thermal["surface_touch_warning_c"])
            surface_ok = not touch_guard_required
            mode_rows.append(
                {
                    "mode": name,
                    "ambient_c": _round(ambient),
                    "enclosure_heat_w": _round(enclosure_heat),
                    "surface_c": _round(surface),
                    "chassis_c": _round(chassis),
                    "soc_c": _round(soc),
                    "mcu_c": _round(mcu),
                    "battery_c": _round(battery_temp),
                    "cell_limit_c": _round(cell_limit),
                    "cell_margin_k": _round(cell_limit - battery_temp),
                    "high_mode_allowed": high_allowed,
                    "cell_limit_ok": cell_ok,
                    "surface_touch_warning": touch_guard_required,
                    "surface_ok_for_touch_guard": surface_ok,
                    "status": "PASS" if cell_ok and high_allowed else "RESTRICTED",
                }
            )

    heater_w = float(thermal["battery_heater_w"])
    capacity = float(thermal["battery_thermal_capacity_j_per_k"])
    tau_s = capacity * r_battery_ambient
    steady_rise = heater_w * r_battery_ambient
    target_rise = float(thermal["battery_heater_target_c"]) - float(thermal["ambient_min_c"])
    if target_rise >= steady_rise:
        preheat_s = float("inf")
        preheat_energy = float("inf")
        preheat_feasible = False
    else:
        preheat_s = tau_s * math.log(steady_rise / (steady_rise - target_rise))
        preheat_energy = heater_w * preheat_s / 3600.0
        preheat_feasible = True
    maintain_w = target_rise / r_battery_ambient
    maintain_energy_60min = maintain_w * 1.0

    hot = [row for row in mode_rows if row["ambient_c"] == 55.0]
    return {
        "surface_thermal_resistance_k_per_w": _round(r_surface),
        "total_chassis_resistance_k_per_w": _round(r_surface + r_chassis_surface),
        "rows": mode_rows,
        "hot_ambient": {
            "ambient_c": 55.0,
            "eco_battery_c": next(row["battery_c"] for row in hot if row["mode"] == "eco"),
            "nominal_battery_c": next(row["battery_c"] for row in hot if row["mode"] == "nominal"),
            "high_battery_c": next(row["battery_c"] for row in hot if row["mode"] == "high"),
            "high_mode_allowed": False,
            "cell_limit_c": _round(cell_limit),
            "ecr_required": True,
        },
        "cold_start": {
            "ambient_c": _round(float(thermal["ambient_min_c"])),
            "target_c": _round(float(thermal["battery_heater_target_c"])),
            "heater_w": _round(heater_w),
            "thermal_time_constant_s": _round(tau_s),
            "steady_rise_k": _round(steady_rise),
            "preheat_time_s": _round(preheat_s) if preheat_feasible else None,
            "preheat_energy_wh": _round(preheat_energy) if preheat_feasible else None,
            "maintain_power_w": _round(maintain_w),
            "maintain_energy_60min_wh": _round(maintain_energy_60min),
            "feasible": preheat_feasible,
        },
        "notes": "Steady-state lumped model at the stated ambient; transient battery warm-up uses a 320 J/K pack and 5 K/W insulated-bay resistance. No chamber, CFD or hardware measurement is executed.",
    }


def _bms_matrix(
    battery: dict[str, Any], bms: dict[str, Any], thermal: dict[str, Any]
) -> list[dict[str, str]]:
    rows = [
        (
            "BMS-OV-WARN",
            "cell overvoltage warning",
            f"{float(bms['overvoltage_warning_v']):.2f} V/cell",
            "no delay",
            "warn, reduce charge current",
            "SYS-PWR-003",
        ),
        (
            "BMS-OV-TRIP",
            "cell overvoltage trip",
            f"{float(bms['overvoltage_trip_v']):.2f} V/cell",
            "100 ms",
            "open charge FET, latch fault",
            "SYS-PWR-003, SAF-012",
        ),
        (
            "BMS-OV-REL",
            "overvoltage release",
            f"{float(bms['overvoltage_release_v']):.2f} V/cell",
            "after 5 s below threshold",
            "allow charge only after service/self-test",
            "SYS-PWR-003",
        ),
        (
            "BMS-UV-WARN",
            "cell undervoltage warning",
            f"{float(bms['undervoltage_warning_v']):.2f} V/cell",
            "no delay",
            "warn, command return-to-home",
            "SYS-PWR-002, SAF-006",
        ),
        (
            "BMS-UV-TRIP",
            "cell undervoltage trip",
            f"{float(bms['undervoltage_trip_v']):.2f} V/cell",
            "100 ms",
            "open discharge FET, latch fault, locks closed",
            "SYS-PWR-003, SAF-012",
        ),
        (
            "BMS-UV-REL",
            "undervoltage release",
            f"{float(bms['undervoltage_release_v']):.2f} V/cell",
            "after charge to release",
            "allow discharge after service/self-test",
            "SYS-PWR-003",
        ),
        (
            "BMS-OC-L1",
            "overcurrent level 1",
            f"{float(bms['overcurrent_l1_a']):.1f} A",
            f"{float(bms['overcurrent_l1_s']):.0f} s",
            "derate, warn, log",
            "SYS-PWR-003, SYS-PWR-004",
        ),
        (
            "BMS-OC-L2",
            "overcurrent level 2",
            f"{float(bms['overcurrent_l2_a']):.1f} A",
            f"{float(bms['overcurrent_l2_s']):.1f} s",
            "open contactor, latch fault",
            "SYS-PWR-003, SAF-012",
        ),
        (
            "BMS-SC",
            "short circuit",
            f"{float(bms['short_circuit_a']):.0f} A",
            f"{float(bms['short_circuit_us']):.0f} us",
            "hardware comparator opens path, fuse backup",
            "SYS-PWR-003, SAF-012",
        ),
        (
            "BMS-IMB",
            "cell imbalance",
            f"{float(bms['imbalance_mv']):.0f} mV",
            "5 s",
            "warn, inhibit charge, service",
            "SYS-PWR-003",
        ),
        (
            "BMS-CHG-TEMP",
            "charge temperature window",
            f"{float(bms['charge_min_c']):.0f} to {float(bms['charge_max_c']):.0f} C",
            "1 s",
            "inhibit charge, warn",
            "SYS-PWR-003, SAF-018",
        ),
        (
            "BMS-DIS-TEMP",
            "discharge temperature window",
            f"{float(bms['discharge_min_c']):.0f} to {float(bms['discharge_cutoff_c']):.0f} C",
            "1 s",
            "derate above 50 C, cutoff at 60 C",
            "SYS-PWR-003, SAF-018",
        ),
        (
            "BMS-PRE",
            "precharge timeout",
            f">= {float(bms['precharge_min_bus_v']):.0f} V in {float(bms['precharge_timeout_s']):.1f} s",
            "2 s",
            "open contactor, latch fault",
            "SYS-PWR-004, SAF-007",
        ),
        (
            "BMS-SOC-RES",
            "reserve warning",
            f"{float(battery['soc_reserve_warning']) * 100:.0f} % SoC",
            "1 s",
            "warn, stop placement, plan return",
            "SYS-PWR-002, SAF-006",
        ),
        (
            "BMS-SOC-RTH",
            "return-home threshold",
            f"{float(battery['soc_return_home']) * 100:.0f} % SoC",
            "1 s",
            "command return-to-home",
            "SYS-PWR-002, SAF-006",
        ),
        (
            "BMS-SOC-STOP",
            "safe-stop threshold",
            f"{float(battery['soc_safe_stop']) * 100:.0f} % SoC",
            "1 s",
            "safe stop, locks closed, beacon",
            "SYS-PWR-002, SAF-006",
        ),
        (
            "BMS-SOH",
            "state-of-health warning",
            f"{float(battery['soh_warning']) * 100:.0f} % SoH",
            "per charge",
            "warn, limit mission, service",
            "SYS-PWR-003",
        ),
        (
            "BMS-FUSE",
            "main fuse",
            f"{float(battery['fuse_rating_a']):.0f} A",
            "time-current curve",
            "backup interrupt, service replacement",
            "SYS-PWR-003, SAF-012",
        ),
        (
            "BMS-CONTACTOR",
            "contactor feedback",
            "aux contact mismatch",
            f"{float(bms['contactor_open_ms']):.0f} ms",
            "open path, latch fault",
            "SAF-007, SAF-009",
        ),
        (
            "BMS-COMM",
            "BMS telemetry loss",
            f"{float(bms['soc_telemetry_period_ms']):.0f} ms period",
            "3 missed frames",
            "inhibit arming, safe stop",
            "SAF-012, SAF-018",
        ),
    ]
    return [
        {
            "id": row[0],
            "function": row[1],
            "threshold": row[2],
            "delay": row[3],
            "action": row[4],
            "requirements": row[5],
        }
        for row in rows
    ]


def _wiring_model(wiring: dict[str, Any]) -> list[dict[str, Any]]:
    table = wiring["awg_resistance_mohm_per_m"]
    rows: list[dict[str, Any]] = []
    for circuit in wiring["circuits"]:
        awg = str(circuit["awg"])
        resistance_per_m = float(table[awg])
        length = float(circuit["length_m"])
        loop_r = 2.0 * length * resistance_per_m
        current = float(circuit["current_a"])
        voltage = float(circuit["voltage_v"])
        drop = current * loop_r / 1000.0
        drop_pct = drop / voltage * 100.0
        diameter_mm = 0.127 * (92.0 ** ((36.0 - float(awg)) / 39.0))
        area_mm2 = math.pi * (diameter_mm / 2.0) ** 2
        density = current / area_mm2
        limit = float(
            wiring["max_signal_drop_percent"]
            if circuit["signal"]
            else wiring["max_power_drop_percent"]
        )
        rows.append(
            {
                "circuit_id": str(circuit["circuit_id"]),
                "name": str(circuit["name"]),
                "from": str(circuit["from"]),
                "to": str(circuit["to"]),
                "voltage_v": _round(voltage),
                "current_a": _round(current),
                "peak_a": _round(float(circuit["peak_a"])),
                "awg": awg,
                "length_m": _round(length),
                "loop_resistance_mohm": _round(loop_r),
                "drop_v": _round(drop, 5),
                "drop_percent": _round(drop_pct, 4),
                "drop_limit_percent": _round(limit),
                "current_density_a_per_mm2": _round(density, 4),
                "current_density_ok": density <= float(wiring["max_current_density_a_per_mm2"]),
                "voltage_drop_ok": drop_pct <= limit,
                "fuse_a": _round(float(circuit["fuse_a"])),
                "connector": str(circuit["connector"]),
                "passes": drop_pct <= limit
                and density <= float(wiring["max_current_density_a_per_mm2"]),
            }
        )
    return rows


def _traceability() -> list[tuple[str, str, str, str, str, str, str]]:
    return [
        (
            "PWR-BAT",
            "Battery pack and BMS model",
            "04-power-and-energy/battery_bms/battery_bms_design.md",
            "data/p4_analysis_results.json",
            "SYS-PWR-001, SYS-PWR-003, SAF-012",
            "Analysis",
            "PASS (host analytical)",
        ),
        (
            "PWR-BUDGET",
            "Mode power budget",
            "04-power-and-energy/power_energy_report.md",
            "data/power_budget.csv",
            "SYS-PWR-002, SYS-PWR-004",
            "Analysis",
            "PASS (host analytical)",
        ),
        (
            "PWR-M45",
            "45 min nominal mission energy",
            "04-power-and-energy/mission_energy/mission_energy_report.md",
            "data/mission_profiles.csv",
            "SYS-PWR-002, SAF-006",
            "Analysis",
            "PASS (host analytical)",
        ),
        (
            "PWR-M90",
            "90 min eco mission energy",
            "04-power-and-energy/mission_energy/mission_energy_report.md",
            "data/mission_profiles.csv",
            "SYS-PWR-002",
            "Analysis",
            "PASS (host analytical)",
        ),
        (
            "PWR-STANDBY",
            "72 h standby energy",
            "04-power-and-energy/mission_energy/mission_energy_report.md",
            "data/p4_analysis_results.json",
            "SYS-PWR-002",
            "Analysis",
            "PASS (host analytical)",
        ),
        (
            "PWR-NODE",
            "Sensor-node primary-cell sizing",
            "04-power-and-energy/battery_bms/battery_bms_design.md",
            "data/p4_analysis_results.json",
            "SYS-PWR-001, SYS-PWR-002",
            "Analysis",
            "PASS (host analytical)",
        ),
        (
            "PWR-BMS",
            "BMS protection matrix",
            "04-power-and-energy/battery_bms/battery_bms_design.md",
            "data/bms_protection_matrix.csv",
            "SYS-PWR-003, SAF-012, SAF-018",
            "Inspection/analysis",
            "PASS (host analytical)",
        ),
        (
            "PWR-SM",
            "BMS state machine",
            "04-power-and-energy/battery_bms/bms_state_machine.md",
            "data/bms_transitions.csv",
            "SYS-PWR-003, SAF-007, SAF-012",
            "Inspection",
            "PASS (host analytical)",
        ),
        (
            "PWR-THERM",
            "Thermal lumped model",
            "04-power-and-energy/thermal/thermal_analysis_report.md",
            "data/thermal_nodes.csv",
            "SYS-ENV-001, SYS-PWR-003, SAF-018",
            "Analysis",
            "PASS with ECR-0001",
        ),
        (
            "PWR-ECR",
            "Thermal discharge-limit clarification",
            "01-requirements/change-requests/ECR-0001-thermal-discharge-limit.md",
            "01-requirements/change-requests/ECR-0001-thermal-discharge-limit.md",
            "SYS-PWR-003, SYS-ENV-001",
            "Review",
            "PROPOSED",
        ),
        (
            "PWR-WIRE",
            "Wiring and connector schedule",
            "04-power-and-energy/electrical/charging_connectors_wiring.md",
            "data/wiring_schedule.csv",
            "SYS-PWR-004, SAF-009",
            "Analysis",
            "PASS (host analytical)",
        ),
        (
            "PWR-CHG",
            "Charging and connector design",
            "04-power-and-energy/electrical/charging_connectors_wiring.md",
            "data/wiring_schedule.csv",
            "SYS-PWR-001, SYS-PWR-003",
            "Inspection",
            "PASS (host analytical)",
        ),
    ]


def _scenario_model(
    battery: dict[str, Any],
    pack: dict[str, Any],
    missions: dict[str, Any],
    standby: dict[str, Any],
    cold: dict[str, Any],
) -> dict[str, Any]:
    available = float(pack["mission_available_wh"])
    cold_factor = float(battery["cold_capacity_factor"]) * float(battery["ageing_capacity_factor"])
    hot_factor = float(battery["ageing_capacity_factor"])
    m45 = float(missions["M45_nominal"]["mission_energy_wh"])
    m90 = float(missions["M90_eco"]["mission_energy_wh"])
    maintain = float(cold["maintain_energy_60min_wh"])
    preheat = float(cold["preheat_energy_wh"])
    cold_available = available * cold_factor
    hot_available = available * hot_factor
    post_standby = available - float(standby["energy_wh"])
    scenarios = {
        "M45_nominal_25C": {
            "available_wh": _round(available),
            "mission_wh": _round(m45),
            "margin_percent": _round((available - m45) / m45 * 100.0),
        },
        "M90_eco_25C": {
            "available_wh": _round(available),
            "mission_wh": _round(m90),
            "margin_percent": _round((available - m90) / m90 * 100.0),
        },
        "M45_hot_55C_eco_derate": {
            "available_wh": _round(hot_available),
            "mission_wh": _round(m45),
            "margin_percent": _round((hot_available - m45) / m45 * 100.0),
        },
        "M45_cold_external_preheat": {
            "available_wh": _round(cold_available),
            "mission_wh": _round(m45 + maintain),
            "margin_percent": _round(
                (cold_available - (m45 + maintain)) / (m45 + maintain) * 100.0
            ),
        },
        "M45_cold_pack_preheat": {
            "available_wh": _round(cold_available),
            "mission_wh": _round(m45 + maintain + preheat),
            "margin_percent": _round(
                (cold_available - (m45 + maintain + preheat)) / (m45 + maintain + preheat) * 100.0
            ),
        },
        "M90_eco_cold": {
            "available_wh": _round(cold_available),
            "mission_wh": _round(m90 + maintain * 1.5),
            "margin_percent": _round(
                (cold_available - (m90 + maintain * 1.5)) / (m90 + maintain * 1.5) * 100.0
            ),
        },
        "M45_after_72h_standby": {
            "available_wh": _round(post_standby),
            "mission_wh": _round(m45),
            "margin_percent": _round((post_standby - m45) / m45 * 100.0),
        },
        "M90_after_72h_standby": {
            "available_wh": _round(post_standby),
            "mission_wh": _round(m90),
            "margin_percent": _round((post_standby - m90) / m90 * 100.0),
        },
    }
    for item in scenarios.values():
        item["passes_20_percent"] = bool(float(item["margin_percent"]) >= 20.0)
    return {
        "cold_factor": _round(cold_factor),
        "hot_ageing_factor": _round(hot_factor),
        "scenarios": scenarios,
        "notes": "Preheat from the charger before a cold mission keeps the 45 min nominal mission above 20 % margin; pack-powered preheat and 90 min cold missions are CONOPS-limited. A 90 min mission after 72 h standby requires recharge.",
    }


def _write_csv(path: Path, columns: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({column: row.get(column, "") for column in columns})


def main() -> int:
    params = _load_params()
    battery = params["battery"]
    loads = params["loads"]
    profiles = params["mission_profiles"]
    standby = params["standby"]
    node = params["sensor_node"]
    thermal = params["thermal"]
    bms = params["bms"]
    wiring = params["wiring"]

    pack = _pack_model(battery)
    mode_rows = _mode_budget(loads, pack)
    mission_rows, missions = _mission_profiles(profiles, pack)
    standby_result = _standby_model(standby, pack, missions)
    node_result = _sensor_node_model(node)
    thermal_result = _thermal_model(thermal, loads, battery)
    scenario_result = _scenario_model(
        battery, pack, missions, standby_result, thermal_result["cold_start"]
    )
    bms_rows = _bms_matrix(battery, bms, thermal)
    wiring_rows = _wiring_model(wiring)
    trace_rows = _traceability()

    peak_current = (float(loads["motor_peak_w_total"]) + float(loads["avionics_peak_w"])) / float(
        pack["pack_nominal_v"]
    )
    continuous_margin = (float(battery["bms_continuous_a"]) - peak_current) / peak_current
    peak_margin = (float(battery["bms_peak_a"]) - peak_current) / peak_current

    results: dict[str, Any] = {
        "schema_version": "1.0",
        "phase": "P4",
        "revision": str(params["revision"]),
        "baseline_date": str(params["baseline_date"]),
        "status": str(params["status"]),
        "inputs": {
            "parameters_sha256": _sha256(PARAMS_PATH),
            "analysis_script_sha256": _sha256(Path(__file__)),
        },
        "battery_pack": pack,
        "power_budget": mode_rows,
        "mission_profiles": missions,
        "standby": standby_result,
        "sensor_node": node_result,
        "thermal": thermal_result,
        "scenarios": scenario_result,
        "bms_protection_matrix": bms_rows,
        "wiring": wiring_rows,
        "current_margins": {
            "worst_case_peak_current_a": _round(peak_current),
            "bms_continuous_a": _round(float(battery["bms_continuous_a"])),
            "bms_peak_a": _round(float(battery["bms_peak_a"])),
            "continuous_margin_fraction": _round(continuous_margin),
            "peak_margin_fraction": _round(peak_margin),
            "passes_20_percent": continuous_margin >= 0.20 and peak_margin >= 0.20,
        },
        "traceability": [
            {
                "artifact_id": row[0],
                "artifact": row[1],
                "path": row[2],
                "evidence_path": row[3],
                "requirements": row[4],
                "verification_method": row[5],
                "status": row[6],
            }
            for row in trace_rows
        ],
        "summary": {
            "pack_energy_wh": pack["pack_energy_wh"],
            "mission_available_wh": pack["mission_available_wh"],
            "m45_energy_wh": missions["M45_nominal"]["mission_energy_wh"],
            "m45_margin_percent": missions["M45_nominal"]["margin_percent"],
            "m90_energy_wh": missions["M90_eco"]["mission_energy_wh"],
            "m90_margin_percent": missions["M90_eco"]["margin_percent"],
            "standby_energy_wh": standby_result["energy_wh"],
            "sensor_node_30d_wh": node_result["total_energy_30d_wh"],
            "hot_eco_battery_c": thermal_result["hot_ambient"]["eco_battery_c"],
            "hot_nominal_battery_c": thermal_result["hot_ambient"]["nominal_battery_c"],
            "cold_preheat_wh": thermal_result["cold_start"]["preheat_energy_wh"],
            "bms_rows": len(bms_rows),
            "wiring_rows": len(wiring_rows),
            "wiring_all_pass": all(bool(row["passes"]) for row in wiring_rows),
            "energy_margin_pass": missions["M45_nominal"]["passes_20_percent_margin"]
            and missions["M90_eco"]["passes_20_percent_margin"],
            "scenarios": scenario_result["scenarios"],
            "thermal_cell_limit_pass": all(
                bool(row["cell_limit_ok"])
                for row in thermal_result["rows"]
                if bool(row["high_mode_allowed"])
            ),
        },
    }

    RESULTS_PATH.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")

    _write_csv(
        POWER_DIR / "data" / "power_budget.csv",
        [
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
        ],
        mode_rows,
    )
    _write_csv(
        POWER_DIR / "data" / "mission_profiles.csv",
        [
            "profile",
            "segment",
            "duration_min",
            "power_w",
            "energy_wh",
            "cumulative_energy_wh",
            "basis",
        ],
        mission_rows,
    )
    _write_csv(
        POWER_DIR / "data" / "thermal_nodes.csv",
        [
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
        ],
        thermal_result["rows"],
    )
    _write_csv(
        POWER_DIR / "data" / "bms_protection_matrix.csv",
        ["id", "function", "threshold", "delay", "action", "requirements"],
        bms_rows,
    )
    _write_csv(
        POWER_DIR / "data" / "wiring_schedule.csv",
        [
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
        ],
        wiring_rows,
    )
    _write_csv(
        POWER_DIR / "data" / "p4_traceability.csv",
        [
            "artifact_id",
            "artifact",
            "path",
            "evidence_path",
            "requirements",
            "verification_method",
            "status",
        ],
        results["traceability"],
    )
    _write_csv(
        POWER_DIR / "data" / "bms_transitions.csv",
        ["id", "from_state", "to_state", "trigger", "guard", "action"],
        [
            {
                "id": "T01",
                "from_state": "OFF",
                "to_state": "STANDBY",
                "trigger": "pack inserted",
                "guard": "self-test pass, temperature within limits",
                "action": "enable telemetry, discharge FET off",
            },
            {
                "id": "T02",
                "from_state": "STANDBY",
                "to_state": "PRECHARGE",
                "trigger": "discharge request",
                "guard": "SoC >= 10 %, no latched fault, contactor feedback open",
                "action": "close precharge path, start 2 s timer",
            },
            {
                "id": "T03",
                "from_state": "PRECHARGE",
                "to_state": "READY",
                "trigger": "bus >= 18 V",
                "guard": "within 2 s, no overcurrent",
                "action": "close main contactor, open precharge",
            },
            {
                "id": "T04",
                "from_state": "PRECHARGE",
                "to_state": "FAULT_LATCHED",
                "trigger": "timeout or bus low",
                "guard": "2 s elapsed or bus < 18 V",
                "action": "open precharge, latch fault",
            },
            {
                "id": "T05",
                "from_state": "READY",
                "to_state": "DISCHARGE",
                "trigger": "load enable",
                "guard": "contactor closed, temperature within discharge window",
                "action": "enable discharge FET, publish health valid",
            },
            {
                "id": "T06",
                "from_state": "DISCHARGE",
                "to_state": "READY",
                "trigger": "load disable",
                "guard": "current < 1 A",
                "action": "disable discharge FET, keep contactor state per request",
            },
            {
                "id": "T07",
                "from_state": "READY",
                "to_state": "CHARGE",
                "trigger": "charger detected",
                "guard": "0-45 C, no latched fault, cell imbalance <= 50 mV",
                "action": "enable charge FET, disable discharge FET",
            },
            {
                "id": "T08",
                "from_state": "CHARGE",
                "to_state": "READY",
                "trigger": "charge complete",
                "guard": "current < 0.1 A at 25.2 V",
                "action": "disable charge FET, balance if needed",
            },
            {
                "id": "T09",
                "from_state": "CHARGE",
                "to_state": "FAULT_LATCHED",
                "trigger": "overvoltage/overtemperature/overcurrent",
                "guard": "threshold exceeded",
                "action": "open charge FET, latch fault",
            },
            {
                "id": "T10",
                "from_state": "DISCHARGE",
                "to_state": "DERATED",
                "trigger": "cell >= 50 C or SoC < 20 %",
                "guard": "no critical fault",
                "action": "limit current to 5 A, warn, request return",
            },
            {
                "id": "T11",
                "from_state": "DERATED",
                "to_state": "DISCHARGE",
                "trigger": "cell < 45 C and SoC >= 25 %",
                "guard": "temperature and SoC recovered",
                "action": "restore normal current limit",
            },
            {
                "id": "T12",
                "from_state": "DERATED",
                "to_state": "FAULT_LATCHED",
                "trigger": "cell >= 60 C",
                "guard": "cutoff threshold",
                "action": "open contactor, latch fault, locks closed",
            },
            {
                "id": "T13",
                "from_state": "ANY",
                "to_state": "FAULT_LATCHED",
                "trigger": "undervoltage/overcurrent/short/imbalance/sensor fault",
                "guard": "hardware or firmware threshold",
                "action": "open path, latch fault, log",
            },
            {
                "id": "T14",
                "from_state": "FAULT_LATCHED",
                "to_state": "SERVICE",
                "trigger": "service authentication",
                "guard": "authorised service, fault cause recorded",
                "action": "allow diagnosis, keep outputs off",
            },
            {
                "id": "T15",
                "from_state": "SERVICE",
                "to_state": "STANDBY",
                "trigger": "service complete",
                "guard": "self-test pass, fault cleared",
                "action": "clear latched fault, outputs off",
            },
            {
                "id": "T16",
                "from_state": "STANDBY",
                "to_state": "SHIP",
                "trigger": "ship command",
                "guard": "SoC 30-50 %, no fault",
                "action": "disable discharge FET, enable ship mode",
            },
            {
                "id": "T17",
                "from_state": "SHIP",
                "to_state": "STANDBY",
                "trigger": "wake input",
                "guard": "pack present, self-test pass",
                "action": "enable telemetry",
            },
            {
                "id": "T18",
                "from_state": "STANDBY",
                "to_state": "OFF",
                "trigger": "pack removed",
                "guard": "no current",
                "action": "save SoC/SoH, all outputs off",
            },
            {
                "id": "T19",
                "from_state": "CHARGE",
                "to_state": "STANDBY",
                "trigger": "charger removed",
                "guard": "current < 0.1 A",
                "action": "disable charge FET, keep outputs off",
            },
            {
                "id": "T20",
                "from_state": "DISCHARGE",
                "to_state": "FAULT_LATCHED",
                "trigger": "SoC < 5 %",
                "guard": "safe-stop threshold",
                "action": "open contactor, latch fault, locks closed",
            },
            {
                "id": "T21",
                "from_state": "READY",
                "to_state": "FAULT_LATCHED",
                "trigger": "contactor feedback mismatch",
                "guard": "aux contact disagrees for 200 ms",
                "action": "open path, latch fault",
            },
            {
                "id": "T22",
                "from_state": "DERATED",
                "to_state": "READY",
                "trigger": "load disable",
                "guard": "current < 1 A",
                "action": "disable discharge FET, keep derate flag",
            },
            {
                "id": "T23",
                "from_state": "FAULT_LATCHED",
                "to_state": "OFF",
                "trigger": "pack removed",
                "guard": "service record saved",
                "action": "all outputs off",
            },
            {
                "id": "T24",
                "from_state": "OFF",
                "to_state": "SERVICE",
                "trigger": "service connection",
                "guard": "authorised service",
                "action": "enable diagnosis only",
            },
        ],
    )

    print(
        "P4 analysis: "
        f"pack={pack['pack_energy_wh']:.1f} Wh available={pack['mission_available_wh']:.1f} Wh; "
        f"M45={missions['M45_nominal']['mission_energy_wh']:.2f} Wh margin={missions['M45_nominal']['margin_percent']:.1f}%; "
        f"M90={missions['M90_eco']['mission_energy_wh']:.2f} Wh margin={missions['M90_eco']['margin_percent']:.1f}%; "
        f"standby={standby_result['energy_wh']:.2f} Wh; "
        f"hot eco={thermal_result['hot_ambient']['eco_battery_c']:.2f} C nominal={thermal_result['hot_ambient']['nominal_battery_c']:.2f} C; "
        f"wiring_pass={results['summary']['wiring_all_pass']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
