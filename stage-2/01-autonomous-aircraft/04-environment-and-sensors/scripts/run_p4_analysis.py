#!/usr/bin/env python3
"""Run the P4 sensor/fault/health scenario matrix and write evidence artefacts.

Outputs are written under 12-results-and-evidence/p4/:
- p4_summary.json
- p4_results.md
- p4_scenario_matrix.csv
- p4_fault_events.jsonl
- p4_health_recovery.png
- p4_gnss_spoof_dropzone.png
- p4_dropzone_cues.png
- p4_actuator_structural.png
- p4_payload_monitor.png
"""

from __future__ import annotations

import csv
import json
import math
import platform
import sys
from collections.abc import Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from sensor_health import (
    DEFAULT_SENSOR_SPECS,
    ActuatorConfig,
    DropZoneSensorConfig,
    PayloadMonitorConfig,
    ScenarioResult,
    build_scenario_catalogue,
    run_scenario,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = PROJECT_ROOT / "12-results-and-evidence" / "p4"
HEALTH_PLOT_VALUE = {"NOMINAL": 0, "DEGRADED": 1, "CRITICAL": 2, "INVALID": 3}
PAYLOAD_PLOT_VALUE = {"NOMINAL": 0, "DEGRADED": 1, "CRITICAL": 2, "INVALID": 3}


def _round_optional(value: float | None, digits: int = 6) -> float | None:
    return None if value is None else round(value, digits)


def _flags_text(values: Sequence[str]) -> str:
    return "—" if not values else ", ".join(values)


def _scenario_record(result: ScenarioResult) -> dict[str, Any]:
    definition = result.definition
    return {
        "name": definition.name,
        "description": definition.description,
        "duration_s": definition.duration_s,
        "dt_s": definition.dt_s,
        "seed": definition.seed,
        "operator_confirmed": definition.operator_confirmed,
        "site_id": definition.site_id,
        "faults": [
            {
                "sensor": event.sensor,
                "kind": event.kind.value,
                "start_s": event.start_s,
                "end_s": event.end_s,
                "magnitude": event.magnitude,
                "text_value": event.text_value,
                "fault_id": event.fault_id,
            }
            for event in definition.faults
        ],
        "actuator_faults": [
            {
                "kind": event.kind.value,
                "start_s": event.start_s,
                "end_s": event.end_s,
                "magnitude": event.magnitude,
            }
            for event in definition.actuator_faults
        ],
        "vibration_faults": [
            {
                "start_s": event.start_s,
                "end_s": event.end_s,
                "magnitude": event.magnitude,
            }
            for event in definition.vibration_faults
        ],
        "total_steps": len(result.time_s),
        "worst_health": result.worst_health,
        "final_health": result.final_health.overall,
        "final_health_ok_for_release": result.final_health.health_ok_for_release,
        "recovered_to_nominal_s": _round_optional(result.recovered_to_nominal_s),
        "sensor_invalid_steps": result.sensor_invalid_steps,
        "sensor_first_invalid_s": {
            name: _round_optional(value) for name, value in result.sensor_first_invalid_s.items()
        },
        "sensor_last_invalid_s": {
            name: _round_optional(value) for name, value in result.sensor_last_invalid_s.items()
        },
        "dropzone_friendly_steps": result.dropzone_friendly_steps,
        "min_dropzone_confidence": round(result.min_dropzone_confidence, 6),
        "final_dropzone_friendly": result.final_friendly,
        "final_dropzone_confidence": round(result.final_dropzone.friendly_confidence, 6),
        "final_dropzone_reasons": list(result.final_dropzone.reasons),
        "final_dropzone_evidence": result.final_dropzone.as_evidence_dict(),
        "final_dropzone_marker_quality": _round_optional(result.final_dropzone.marker_quality),
        "final_dropzone_occupancy_quality": _round_optional(
            result.final_dropzone.occupancy_quality
        ),
        "final_payload_health": result.final_payload.health,
        "payload_health_seen": list(result.payload_health_seen),
        "final_payload_warnings": list(result.final_payload.warnings),
        "final_payload_inhibit_flags": list(result.final_payload.release_inhibit_flags),
        "payload_inhibit_seen": list(result.payload_inhibit_seen),
        "actuator_faults_seen": list(result.actuator_faults_seen),
        "structural_faults_seen": list(result.structural_faults_seen),
        "max_actuator_current_a": round(result.max_actuator_current_a, 6),
        "max_actuator_tracking_error_rad": round(result.max_actuator_tracking_error_rad, 6),
        "max_vibration_rms_mps2": round(result.max_vibration_rms_mps2, 6),
        "final_payload_mass_kg": _round_optional(result.final_payload.cargo_mass_kg),
        "final_payload_cg_offset_m": _round_optional(result.final_payload.cargo_cg_offset_m),
        "event_count": len(result.events),
    }


def _fault_windows(result: ScenarioResult) -> list[tuple[float, float]]:
    definition = result.definition
    windows: list[tuple[float, float]] = []
    windows.extend((event.start_s, event.end_s) for event in definition.faults)
    windows.extend((event.start_s, event.end_s) for event in definition.actuator_faults)
    windows.extend((event.start_s, event.end_s) for event in definition.vibration_faults)
    return windows


def _shade_windows(ax: Any, result: ScenarioResult) -> None:
    for start_s, end_s in _fault_windows(result):
        ax.axvspan(start_s, end_s, color="tab:red", alpha=0.10)


def _plot_health_recovery(results: dict[str, ScenarioResult], out_path: Path) -> None:
    names = ["imu_dropout", "gnss_spoof_jump", "baro_stuck_pitot_blocked", "actuator_jam"]
    titles = [
        "IMU dropout 3.0–4.5 s",
        "GNSS/RTK spoof jump 80 m, 3.0–5.0 s",
        "Baro + pitot stuck 2.0–4.5 s",
        "Actuator jam/overcurrent 3.0–5.0 s",
    ]
    fig, axes = plt.subplots(2, 2, figsize=(13, 8), constrained_layout=True)
    for ax, name, title in zip(axes.flat, names, titles, strict=True):
        result = results[name]
        states = [HEALTH_PLOT_VALUE[state] for state in result.health_overall]
        _shade_windows(ax, result)
        ax.step(result.time_s, states, where="post", color="tab:blue", linewidth=1.5)
        ax.set_yticks([0, 1, 2], ["NOMINAL", "DEGRADED", "CRITICAL"])
        ax.set_ylim(-0.25, 2.45)
        ax.set_xlim(float(result.time_s[0]), float(result.time_s[-1]))
        ax.set_xlabel("time [s]")
        ax.set_ylabel("overall health")
        recovery = (
            "not recovered"
            if result.recovered_to_nominal_s is None
            else f"recovered at {result.recovered_to_nominal_s:.2f} s"
        )
        ax.set_title(
            f"{title}\nworst {result.worst_health}; final {result.health_overall[-1]}; {recovery}"
        )
        ax.grid(True, alpha=0.3)
    fig.suptitle("P4 health monitoring: fault detection, latching, and debounced recovery")
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def _plot_gnss_spoof_dropzone(result: ScenarioResult, out_path: Path) -> None:
    t = result.time_s
    config = DropZoneSensorConfig()
    fig, axes = plt.subplots(2, 1, figsize=(11, 7), sharex=True, constrained_layout=True)
    axes[0].axvspan(3.0, 5.0, color="tab:red", alpha=0.10)
    axes[0].plot(t, result.gnss_distance_m, color="tab:blue", label="raw GNSS distance from site")
    axes[0].axhline(
        config.zone_radius_m,
        color="tab:red",
        linestyle="--",
        label=f"zone radius = {config.zone_radius_m:.0f} m",
    )
    axes[0].axhline(
        math.hypot(4.0, 2.0),
        color="0.4",
        linestyle=":",
        label="nominal offset = 4.47 m",
    )
    axes[0].set_ylabel("horizontal distance [m]")
    axes[0].set_title("GNSS/RTK spoof jump of 80 m (3.0–5.0 s): position-plausibility rejection")
    axes[0].grid(True, alpha=0.3)
    axes[0].legend(fontsize=8, loc="upper left")

    axes[1].axvspan(3.0, 5.0, color="tab:red", alpha=0.10)
    axes[1].plot(t, result.dropzone_confidence, color="tab:green", label="friendly confidence")
    axes[1].axhline(
        config.min_friendly_confidence,
        color="black",
        linestyle="--",
        label=f"confidence threshold = {config.min_friendly_confidence:.2f}",
    )
    not_friendly = ~result.dropzone_friendly.astype(bool)
    axes[1].fill_between(
        t,
        0.0,
        1.0,
        where=not_friendly,
        color="tab:red",
        alpha=0.10,
        step="post",
        label="friendly = False",
    )
    axes[1].set_ylim(0.0, 1.05)
    axes[1].set_xlabel("time [s]")
    axes[1].set_ylabel("friendly confidence")
    axes[1].set_title("Friendly-zone sensor verification fails closed while GNSS is invalid")
    axes[1].grid(True, alpha=0.3)
    axes[1].legend(fontsize=8, loc="lower right")
    fig.suptitle("P4 GNSS spoof rejection and friendly drop-zone confidence")
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def _plot_dropzone_cues(results: dict[str, ScenarioResult], out_path: Path) -> None:
    names = [
        "nominal_mission",
        "gnss_spoof_jump",
        "gnss_rtk_degraded",
        "camera_low_light",
        "camera_wrong_marker_dropout",
        "lidar_occupied_dropout",
        "operator_not_confirmed",
        "wrong_site_id",
    ]
    labels = [name.replace("_", "\n") for name in names]
    values = [results[name].min_dropzone_confidence for name in names]
    all_friendly = [
        results[name].dropzone_friendly_steps == len(results[name].time_s) for name in names
    ]
    colors = ["tab:green" if friendly else "tab:red" for friendly in all_friendly]
    fig, ax = plt.subplots(figsize=(12, 5.5), constrained_layout=True)
    positions = np.arange(len(names))
    bars = ax.bar(positions, values, color=colors, alpha=0.85, width=0.65)
    ax.axhline(
        DropZoneSensorConfig().min_friendly_confidence,
        color="black",
        linestyle="--",
        linewidth=1.2,
        label="confidence threshold = 0.85",
    )
    for bar, value in zip(bars, values, strict=True):
        ax.text(
            float(bar.get_x() + bar.get_width() / 2.0),
            min(value + 0.025, 1.04),
            f"{value:.3f}",
            ha="center",
            va="bottom",
            fontsize=8,
        )
    ax.set_xticks(positions)
    ax.set_xticklabels(labels, fontsize=8)
    ax.set_ylim(0.0, 1.12)
    ax.set_ylabel("minimum friendly confidence")
    ax.set_title(
        "P4 friendly-zone confused-cue matrix (minimum confidence; green = friendly all steps, red = mandatory cue failed)"
    )
    ax.grid(True, axis="y", alpha=0.3)
    ax.legend(fontsize=8, loc="lower right")
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def _plot_actuator_structural(results: dict[str, ScenarioResult], out_path: Path) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(13, 8), constrained_layout=True)

    jam = results["actuator_jam"]
    _shade_windows(axes[0, 0], jam)
    axes[0, 0].plot(jam.time_s, jam.actuator_current_a, color="tab:red", label="actuator current")
    axes[0, 0].axhline(6.0, color="black", linestyle="--", label="overcurrent threshold 6.0 A")
    axes[0, 0].set_title("Actuator jam/overcurrent (3.0–5.0 s)")
    axes[0, 0].set_xlabel("time [s]")
    axes[0, 0].set_ylabel("current [A]")
    axes[0, 0].grid(True, alpha=0.3)
    axes[0, 0].legend(fontsize=8)

    _shade_windows(axes[0, 1], jam)
    axes[0, 1].plot(jam.time_s, jam.actuator_command_rad, label="command", color="tab:blue")
    axes[0, 1].plot(
        jam.time_s, jam.actuator_feedback_rad, label="feedback", color="tab:orange", linestyle="--"
    )
    axes[0, 1].set_title("Jam holds feedback while current exceeds limit")
    axes[0, 1].set_xlabel("time [s]")
    axes[0, 1].set_ylabel("position [rad]")
    axes[0, 1].grid(True, alpha=0.3)
    axes[0, 1].legend(fontsize=8)

    vibration = results["structural_vibration_high"]
    _shade_windows(axes[1, 0], vibration)
    axes[1, 0].plot(
        vibration.time_s, vibration.vibration_rms_mps2, color="tab:purple", label="vibration RMS"
    )
    axes[1, 0].axhline(3.0, color="tab:orange", linestyle="--", label="warning = 3.0 m/s²")
    axes[1, 0].axhline(6.0, color="tab:red", linestyle="--", label="critical = 6.0 m/s²")
    axes[1, 0].set_title("Structural vibration anomaly 3.0–5.0 s")
    axes[1, 0].set_xlabel("time [s]")
    axes[1, 0].set_ylabel("RMS acceleration [m/s²]")
    axes[1, 0].grid(True, alpha=0.3)
    axes[1, 0].legend(fontsize=8)

    mismatch = results["actuator_feedback_mismatch"]
    _shade_windows(axes[1, 1], mismatch)
    axes[1, 1].plot(
        mismatch.time_s, mismatch.actuator_command_rad, label="command", color="tab:blue"
    )
    axes[1, 1].plot(
        mismatch.time_s,
        mismatch.actuator_feedback_rad,
        label="feedback (biased +0.08 rad)",
        color="tab:orange",
        linestyle="--",
    )
    axes[1, 1].set_title("Feedback mismatch is isolated as ACTUATOR_TRACKING_FAULT")
    axes[1, 1].set_xlabel("time [s]")
    axes[1, 1].set_ylabel("position [rad]")
    axes[1, 1].grid(True, alpha=0.3)
    axes[1, 1].legend(fontsize=8)

    fig.suptitle("P4 actuator and structural fault-injection response (shaded = fault window)")
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def _plot_payload_monitor(results: dict[str, ScenarioResult], out_path: Path) -> None:
    names = [
        "cargo_lock_fault",
        "cargo_actuator_fault",
        "cargo_mass_cg_limits",
        "payload_quality_low",
    ]
    titles = [
        "Cargo lock fault 2.0–5.0 s",
        "Cargo actuator feedback fault 2.0–5.0 s",
        "Cargo mass 30 kg (2.0–4.0 s) + CG 0.40 m (4.5–6.0 s)",
        "Payload data quality 0.30 (2.0–5.0 s)",
    ]
    fig, axes = plt.subplots(2, 2, figsize=(13, 8), constrained_layout=True)
    for ax, name, title in zip(axes.flat, names, titles, strict=True):
        result = results[name]
        states = [PAYLOAD_PLOT_VALUE[state] for state in result.payload_health]
        _shade_windows(ax, result)
        ax.step(result.time_s, states, where="post", color="tab:blue", linewidth=1.5)
        ax.set_yticks([0, 1, 2], ["NOMINAL", "DEGRADED", "CRITICAL"])
        ax.set_ylim(-0.25, 2.45)
        ax.set_xlim(float(result.time_s[0]), float(result.time_s[-1]))
        ax.set_xlabel("time [s]")
        ax.set_ylabel("payload health")
        ax.set_title(f"{title}\ninhibit flags: {_flags_text(result.payload_inhibit_seen)}")
        ax.grid(True, alpha=0.3)
    fig.suptitle(
        "P4 civil payload monitoring (inhibit/health flags only; no release command output)"
    )
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    catalogue = build_scenario_catalogue()
    results: dict[str, ScenarioResult] = {
        definition.name: run_scenario(definition) for definition in catalogue
    }
    records = [_scenario_record(results[definition.name]) for definition in catalogue]

    nominal = results["nominal_mission"]
    if nominal.worst_health != "NOMINAL" or nominal.health_overall[-1] != "NOMINAL":
        raise RuntimeError("Nominal P4 scenario is not NOMINAL")
    if nominal.dropzone_friendly_steps != len(nominal.time_s):
        raise RuntimeError("Nominal P4 friendly zone was not friendly at every step")
    if nominal.payload_inhibit_seen:
        raise RuntimeError("Nominal P4 payload monitor raised inhibit flags")
    for name, result in results.items():
        if result.final_health.overall != "NOMINAL":
            raise RuntimeError(f"Scenario {name} did not recover to NOMINAL by end of run")
        if name != "nominal_mission":
            effect = (
                result.worst_health != "NOMINAL"
                or result.dropzone_friendly_steps < len(result.time_s)
                or bool(result.payload_inhibit_seen)
                or bool(result.actuator_faults_seen)
                or bool(result.structural_faults_seen)
            )
            if not effect:
                raise RuntimeError(f"Scenario {name} produced no observable P4 effect")
    for name in ("operator_not_confirmed", "wrong_site_id"):
        if results[name].dropzone_friendly_steps != 0:
            raise RuntimeError(f"Scenario {name} must never report friendly")

    csv_path = OUT_DIR / "p4_scenario_matrix.csv"
    csv_fields = [
        "scenario",
        "description",
        "seed",
        "duration_s",
        "total_steps",
        "worst_health",
        "final_health",
        "final_health_ok_for_release",
        "recovered_to_nominal_s",
        "sensor_invalid_steps",
        "dropzone_friendly_steps",
        "min_dropzone_confidence",
        "final_dropzone_friendly",
        "payload_health_seen",
        "payload_inhibit_seen",
        "actuator_faults_seen",
        "structural_faults_seen",
        "max_actuator_current_a",
        "max_actuator_tracking_error_rad",
        "max_vibration_rms_mps2",
        "event_count",
    ]
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=csv_fields)
        writer.writeheader()
        for record in records:
            writer.writerow(
                {
                    "scenario": record["name"],
                    "description": record["description"],
                    "seed": record["seed"],
                    "duration_s": record["duration_s"],
                    "total_steps": record["total_steps"],
                    "worst_health": record["worst_health"],
                    "final_health": record["final_health"],
                    "final_health_ok_for_release": record["final_health_ok_for_release"],
                    "recovered_to_nominal_s": (
                        ""
                        if record["recovered_to_nominal_s"] is None
                        else record["recovered_to_nominal_s"]
                    ),
                    "sensor_invalid_steps": "; ".join(
                        f"{name}:{count}"
                        for name, count in dict(record["sensor_invalid_steps"]).items()
                        if int(count) > 0
                    ),
                    "dropzone_friendly_steps": record["dropzone_friendly_steps"],
                    "min_dropzone_confidence": record["min_dropzone_confidence"],
                    "final_dropzone_friendly": record["final_dropzone_friendly"],
                    "payload_health_seen": "; ".join(record["payload_health_seen"]),
                    "payload_inhibit_seen": "; ".join(record["payload_inhibit_seen"]),
                    "actuator_faults_seen": "; ".join(record["actuator_faults_seen"]),
                    "structural_faults_seen": "; ".join(record["structural_faults_seen"]),
                    "max_actuator_current_a": record["max_actuator_current_a"],
                    "max_actuator_tracking_error_rad": record["max_actuator_tracking_error_rad"],
                    "max_vibration_rms_mps2": record["max_vibration_rms_mps2"],
                    "event_count": record["event_count"],
                }
            )

    events_path = OUT_DIR / "p4_fault_events.jsonl"
    with events_path.open("w", encoding="utf-8") as handle:
        for definition in catalogue:
            for event in results[definition.name].events:
                handle.write(
                    json.dumps({"scenario": definition.name, **event}, ensure_ascii=False) + "\n"
                )

    _plot_health_recovery(results, OUT_DIR / "p4_health_recovery.png")
    _plot_gnss_spoof_dropzone(results["gnss_spoof_jump"], OUT_DIR / "p4_gnss_spoof_dropzone.png")
    _plot_dropzone_cues(results, OUT_DIR / "p4_dropzone_cues.png")
    _plot_actuator_structural(results, OUT_DIR / "p4_actuator_structural.png")
    _plot_payload_monitor(results, OUT_DIR / "p4_payload_monitor.png")

    total_events = sum(len(result.events) for result in results.values())
    summary: dict[str, Any] = {
        "phase": "P4",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "python_version": sys.version.split()[0],
        "platform": platform.platform(),
        "numpy_version": np.__version__,
        "matplotlib_version": matplotlib.__version__,
        "package": "sensor_health 0.1.0 (04-environment-and-sensors/src/sensor_health)",
        "scenario_count": len(records),
        "total_steps": sum(int(record["total_steps"]) for record in records),
        "total_fault_events": total_events,
        "sensor_specs": {
            name: {
                "timeout_s": spec.timeout_s,
                "criticality": spec.criticality.value,
                "primary_signal": spec.primary_signal,
                "stuck_threshold_s": spec.stuck_threshold_s,
                "max_position_jump_m": spec.max_position_jump_m,
            }
            for name, spec in DEFAULT_SENSOR_SPECS.items()
        },
        "dropzone_config": {
            "site_id": DropZoneSensorConfig().site_id,
            "site_lat_deg": DropZoneSensorConfig().site_lat_deg,
            "site_lon_deg": DropZoneSensorConfig().site_lon_deg,
            "zone_radius_m": DropZoneSensorConfig().zone_radius_m,
            "required_marker_id": DropZoneSensorConfig().required_marker_id,
            "min_marker_quality": DropZoneSensorConfig().min_marker_quality,
            "min_occupancy_quality": DropZoneSensorConfig().min_occupancy_quality,
            "min_friendly_confidence": DropZoneSensorConfig().min_friendly_confidence,
            "required_rtk_status": list(DropZoneSensorConfig().required_rtk_status),
        },
        "payload_monitor_config": {
            "max_cargo_mass_kg": PayloadMonitorConfig().max_cargo_mass_kg,
            "min_cargo_mass_kg": PayloadMonitorConfig().min_cargo_mass_kg,
            "max_cg_offset_m": PayloadMonitorConfig().max_cg_offset_m,
            "min_payload_quality": PayloadMonitorConfig().min_payload_quality,
        },
        "actuator_config": {
            "tau_s": ActuatorConfig().tau_s,
            "min_position_rad": ActuatorConfig().min_position_rad,
            "max_position_rad": ActuatorConfig().max_position_rad,
            "nominal_current_a": ActuatorConfig().nominal_current_a,
            "current_per_rad_a": ActuatorConfig().current_per_rad_a,
            "jam_current_extra_a": ActuatorConfig().jam_current_extra_a,
        },
        "health_rules": {
            "recovery_samples": 3,
            "actuator_persistence_samples_tracking": 8,
            "actuator_persistence_samples_overcurrent": 2,
            "actuator_overcurrent_threshold_a": 6.0,
            "actuator_position_error_threshold_rad": 0.05,
            "structural_warning_mps2": 3.0,
            "structural_critical_mps2": 6.0,
        },
        "scenarios": records,
        "aggregate": {
            "nominal_friendly_all_steps": True,
            "all_scenarios_final_nominal": True,
            "non_nominal_scenarios_with_observable_effect": len(records) - 1,
            "operator_not_confirmed_friendly_steps": results[
                "operator_not_confirmed"
            ].dropzone_friendly_steps,
            "wrong_site_friendly_steps": results["wrong_site_id"].dropzone_friendly_steps,
            "p4_release_command_interface": "NONE — health/payload monitors emit flags only",
        },
        "octave_cross_check": {
            "tool": "GNU Octave 8.4.0",
            "script": "04-environment-and-sensors/matlab/run_p4_octave.m",
            "evidence": "12-results-and-evidence/p4/p4_octave_results.md",
            "status": "executed",
            "native_matlab_simulink": "not executed (absent/unlicensed; P3 gap remains RISK-009)",
        },
        "notes": [
            "P4 is a reference simulation/fault-injection baseline, not certification or flight test.",
            "P4 never issues a cargo-release command; only health/inhibit flags are emitted.",
            "Slow bias/drift estimation requires redundancy/estimator work in P5/P9.",
            "Seeded Gaussian sensor noise is deterministic for reproducibility; real-noise validation is future work.",
        ],
    }
    (OUT_DIR / "p4_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    nominal_final = nominal.final_dropzone
    marker_quality = nominal_final.marker_quality or 0.0
    occupancy_quality = nominal_final.occupancy_quality or 0.0
    worked_confidence = (
        0.25 * 1.0 + 0.25 * 1.0 + 0.30 * marker_quality + 0.10 * occupancy_quality + 0.10 * 1.0
    )
    if abs(worked_confidence - nominal_final.friendly_confidence) > 1.0e-9:
        raise RuntimeError("Nominal friendly confidence worked example mismatch")

    imu = results["imu_dropout"]
    spoof = results["gnss_spoof_jump"]
    stuck = results["baro_stuck_pitot_blocked"]
    camera_low = results["camera_low_light"]
    camera_bad = results["camera_wrong_marker_dropout"]
    lidar = results["lidar_occupied_dropout"]
    operator = results["operator_not_confirmed"]
    rtk = results["gnss_rtk_degraded"]
    jam = results["actuator_jam"]
    saturation = results["actuator_saturation"]
    mismatch = results["actuator_feedback_mismatch"]
    slow = results["actuator_slow_response"]
    vibration = results["structural_vibration_high"]
    cargo_lock = results["cargo_lock_fault"]
    cargo_mass = results["cargo_mass_cg_limits"]
    spoof_max_distance = float(np.nanmax(spoof.gnss_distance_m))
    mismatch_window = (mismatch.time_s >= 3.0) & (mismatch.time_s < 5.0)
    mismatch_fault_error = float(
        np.max(
            np.abs(
                mismatch.actuator_feedback_rad[mismatch_window]
                - mismatch.actuator_command_rad[mismatch_window]
            )
        )
    )

    lines: list[str] = []
    lines.append(
        "# P4 — Environment, Sensor Models, Fault Injection, and Health Monitoring Evidence\n"
    )
    lines.append(f"- Generated (UTC): `{summary['generated_at_utc']}`")
    lines.append(
        f"- Runtime: Python `{summary['python_version']}`, NumPy `{summary['numpy_version']}`, "
        f"Matplotlib `{summary['matplotlib_version']}`, platform `{summary['platform']}`"
    )
    lines.append(
        "- Package: `04-environment-and-sensors/src/sensor_health` (`hybrid-vtol-p4 0.1.0`)"
    )
    lines.append(
        f"- Scenario matrix: **{summary['scenario_count']} scenarios**, "
        f"**{summary['total_steps']} steps** at `dt = 0.02 s` (50 Hz), "
        f"**{total_events} fault/health events** logged; seed `20261217` (per-sensor PCG64 streams)."
    )
    lines.append(
        "- Scope: unarmed civil/industrial hybrid VTOL sensor/health reference models and "
        "friendly-zone cues. P4 outputs are health/inhibit flags only; **there is no release command "
        "path** and no weapon/effector/targeting path.\n"
    )

    lines.append("## 1. Models, calculations, and validation rules\n")
    lines.append("### 1.1 Deterministic sensor suite\n")
    lines.append(
        "Each sensor sample is `y(t_k) = x(t_k) + n_k` with seeded Gaussian noise `n_k ~ N(0, sigma^2)` "
        "(NumPy PCG64; per-sensor seed offsets of 101). Faults are time-windowed deterministic "
        "transformations `F(y)` applied before the validation layer.\n"
    )
    lines.append(
        "| Sensor | Timeout [s] | Criticality | Signals | Nominal noise sigma | Validation bounds / plausibility |"
    )
    lines.append("| :--- | ---: | :--- | :--- | :--- | :--- |")
    sensor_rows = [
        (
            "`imu`",
            "0.05",
            "CRITICAL",
            "`specific_force_mps2`, `angular_rate_rps`",
            "force 0.12 m/s², rate 0.002 rad/s",
            "abs(f) ≤ 200 m/s², abs(ω) ≤ 20 rad/s",
        ),
        (
            "`gnss`",
            "0.20",
            "DEGRADED",
            "`lat_deg`, `lon_deg`, `alt_m`, `vel_ned_mps`, `rtk_status`, `horizontal_accuracy_m`",
            "position 0.015 m H / 0.03 m V, velocity 0.02 m/s",
            "lat ±90°, lon ±180°, alt −500…15000 m, abs(v) ≤ 100 m/s; jump > 20 m → `GNSS_POSITION_JUMP`",
        ),
        (
            "`baro`",
            "0.10",
            "DEGRADED",
            "`altitude_m`",
            "0.08 m",
            "alt −500…15000 m",
        ),
        (
            "`pitot`",
            "0.10",
            "CRITICAL",
            "`airspeed_mps`",
            "0.03 m/s",
            "0…80 m/s",
        ),
        (
            "`mag`",
            "0.10",
            "DEGRADED",
            "`field_uT`",
            "0.15 µT per component",
            "abs(component) ≤ 1000 µT; norm 20…100 µT else `MAG_INTERFERENCE`",
        ),
        (
            "`camera`",
            "0.15",
            "DEGRADED",
            "`marker_present`, `marker_id`, `marker_quality`, `frame_valid`, `frame_counter`",
            "quality 0.01",
            "quality 0…1; `frame_counter` detects freeze; fiducial cue threshold 0.80 in drop-zone verifier",
        ),
        (
            "`lidar`",
            "0.15",
            "DEGRADED",
            "`occupancy`, `min_range_m`, `quality`, `obstacle_count`",
            "range 0.2 m, quality 0.01",
            "occupancy ∈ {CLEAR, OCCUPIED, UNKNOWN}, range 0…200 m, quality 0…1, obstacles 0…1000",
        ),
        (
            "`radar`",
            "0.30",
            "DEGRADED",
            "`wind_mps`, `precipitation_mm_h`, `obstacle_range_m`, `quality`",
            "wind 0.10 m/s, precip 0.05 mm/h, quality 0.01",
            "wind 0…50 m/s, precip 0…200 mm/h, obstacle range 0…5000 m, quality 0…1",
        ),
        (
            "`adsb`",
            "0.50",
            "DEGRADED",
            "`traffic_count`, `track_ids`, `nearest_range_m`, `quality`",
            "range 5 m, quality 0.01",
            "count 0…100, ids length = count and unique else `DUPLICATE_TRACK`; range 0…100000 m",
        ),
        (
            "`payload`",
            "0.30",
            "DEGRADED",
            "`payload_quality`, `cargo_mass_kg`, `cargo_cg_offset_m`, `lock_state`, `lock_valid`, `actuator_feedback`, `safe_arm_state`",
            "quality 0.005, mass 0.01 kg, CG 0.001 m",
            "quality 0…1, mass 0…50 kg, CG ±1 m, enum checks; payload monitor limits mass ≤ 25 kg, abs(CG) ≤ 0.25 m, quality ≥ 0.60",
        ),
    ]
    for sensor_row in sensor_rows:
        lines.append("| " + " | ".join(sensor_row) + " |")
    lines.append("")

    lines.append("### 1.2 Fault injection transformations\n")
    lines.append("| `FaultKind` | Transformation | P4 use |")
    lines.append("| :--- | :--- | :--- |")
    fault_rows = [
        (
            "`DROPOUT`",
            "returns `None`; validator sample-and-holds until timeout (held data is never fresh), then `STALE_TIMEOUT`",
            "IMU, GNSS, camera, LiDAR losses",
        ),
        (
            "`STALE_TIMESTAMP`",
            "timestamp shifted back by `max(magnitude, 3 × timeout)` → `STALE_TIMESTAMP`",
            "timing/transport freshness",
        ),
        (
            "`STUCK`",
            "repeats previous values with fresh timestamp; `STUCK` after unchanged ≥ 0.25 s",
            "baro/pitot freeze",
        ),
        (
            "`OUT_OF_RANGE` / `SATURATION`",
            "forces primary signal (or named signal) outside range; saturation keeps source tag",
            "range/rate and ADC saturation",
        ),
        (
            "`BIAS_STEP` / `DRIFT`",
            "adds constant offset or `magnitude × (t − t_start)` to primary signal",
            "sensor bias/drift model",
        ),
        (
            "`SPOOF`",
            "GNSS north offset `magnitude` (80 m in scenario) → plausibility jump rejection",
            "GNSS/RTK spoof jump",
        ),
        (
            "`RTK_DEGRADED`",
            "sets `rtk_status` to `FLOAT` (sensor remains data-valid)",
            "friendly-zone RTK cue failure",
        ),
        (
            "`LOW_QUALITY`",
            "sets `marker_quality` / `quality` / `payload_quality` to given value",
            "camera low light; payload quality",
        ),
        ("`WRONG_MARKER`", "sets `marker_id` to `FIDUCIAL-99`", "wrong fiducial/confused cue"),
        (
            "`OCCUPIED`",
            "sets LiDAR `occupancy = OCCUPIED`, obstacle count ≥ 1, range 8 m",
            "drop area not clear",
        ),
        (
            "`INTERFERENCE`",
            "adds magnetic interference to first field component (200 µT)",
            "magnetometer spoof/interference",
        ),
        ("`DUPLICATE_TRACK`", "duplicates ADS-B track ID and count", "traffic-list plausibility"),
        (
            "`LOCK_FAULT` / `ACTUATOR_FAULT` / `SAFE_ARM_FAULT`",
            "sets cargo status enum to `FAULT`; lock also invalid",
            "payload lock/actuator/safe-arm faults",
        ),
        (
            "`MASS_OUT_OF_LIMITS` / `CG_OUT_OF_LIMITS`",
            "sets cargo mass to 30 kg or CG offset to 0.40 m",
            "weight-and-balance monitoring",
        ),
    ]
    for fault_row in fault_rows:
        lines.append("| " + " | ".join(fault_row) + " |")
    lines.append("")

    lines.append("### 1.3 Acquisition validation and health aggregation\n")
    lines.append(
        "- Freshness: for a new reading, `age = t_now − t_sample`; reject if `age > timeout`. "
        "The hold reference is the last accepted sample time, so late validation cannot make "
        "old data look young. For a dropout, the last valid sample is held while "
        "`t_now − t_last_valid ≤ timeout` but is never marked fresh; afterwards the status is "
        "invalid with `STALE_TIMEOUT`."
    )
    lines.append(
        "- Timestamp/identity: non-finite timestamp → `INVALID_TIMESTAMP`; timestamp > now → "
        "`FUTURE_TIMESTAMP`; sensor name mismatch → `SENSOR_NAME_MISMATCH`."
    )
    lines.append(
        "- Plausibility/freeze: GNSS horizontal jump > 20 m → `GNSS_POSITION_JUMP`; a single "
        "jump never moves the reference, but a sustained new position (consecutive consistent "
        "samples) re-anchors once it is consistent with reported horizontal velocity or the "
        "reference is older than the bounded reacquire window. Identical "
        "value dictionaries for `Δk ≥ 0.25 s` → `STUCK`; magnetometer norm outside 20…100 µT → "
        "`MAG_INTERFERENCE`; duplicate ADS-B IDs → `DUPLICATE_TRACK`."
    )
    lines.append(
        "- Rejected samples are fail-closed: `valid = False`, `value = None`, explicit `faults` tuple; "
        "last valid time is not advanced."
    )
    lines.append(
        "- Health aggregation: immediate fault classification (`CRITICAL` for IMU/pitot loss or "
        "critical actuator/structural/payload faults; `DEGRADED` otherwise); faults latch and clear "
        "after `N_recovery = 3` consecutive fresh healthy samples (held/stale data never counts). "
        "At 50 Hz this gives `t_clear = t_end + (N_recovery − 1)·dt = t_end + 0.04 s`."
    )
    lines.append(
        "- Degraded modes: `IMU_DEGRADED`, `GNSS_DENIED`, `AIRDATA_DEGRADED`, `HEADING_DEGRADED`, "
        "`VISUAL_DEGRADED`, `OCCUPANCY_DEGRADED`, `WEATHER_RADAR_DEGRADED`, `TRAFFIC_DEGRADED`, "
        "`PAYLOAD_DEGRADED`, `ACTUATOR_DEGRADED`, `STRUCTURAL_DEGRADED`."
    )
    lines.append(
        "- `HealthReport.health_ok_for_release` is a status flag only (no critical/invalid health fault); "
        "release authorization remains exclusively in the P3/ADR-0002 gate.\n"
    )

    lines.append("### 1.4 Friendly drop-zone sensor verification (fail-closed)\n")
    lines.append("```text")
    lines.append("C = clip(0.25·site_ok + 0.25·rtk_ok + 0.30·marker_quality_ok")
    lines.append("         + 0.10·occupancy_quality_ok + 0.10·operator_confirmed, 0, 1)")
    lines.append("friendly = site_ok ∧ rtk_ok ∧ marker_ok ∧ occupancy_clear ∧ operator_confirmed")
    lines.append("           ∧ (C ≥ 0.85)")
    lines.append("```")
    lines.append(
        "- Mandatory cues: pre-briefed `site_id = RELIEF-ALPHA`; RTK status `FIXED` and horizontal "
        "distance ≤ 30 m from (39.9250°, 32.8369°); marker `FIDUCIAL-7` present with quality ≥ 0.80; "
        "LiDAR `CLEAR` with quality ≥ 0.75; operator confirmation True."
    )
    lines.append(
        "- Worked nominal example from final step: "
        f"`site=1`, `rtk=1`, `marker_quality={marker_quality:.6f}`, "
        f"`occupancy_quality={occupancy_quality:.6f}`, `operator=1`:"
    )
    lines.append("```text")
    lines.append(
        f"C = 0.25 + 0.25 + 0.30×{marker_quality:.6f} + 0.10×{occupancy_quality:.6f} + 0.10 = "
        f"{worked_confidence:.6f}"
    )
    lines.append("```")
    lines.append(
        "- Invalid, stale, occupied, unknown, mismatched, or low-quality cues force `friendly = False` "
        "with explicit reasons. Ambiguous/unknown zones are never treated as friendly.\n"
    )

    lines.append("### 1.5 Payload monitor and actuator/structural monitoring\n")
    lines.append(
        "- Payload monitor checks: lock valid and `LOCKED`; cargo actuator feedback not `FAULT`/`UNKNOWN`; "
        "safe/arm not `FAULT`; mass in (0, 25] kg; `|CG offset| ≤ 0.25 m`; quality ≥ 0.60. "
        "It emits `warnings`, `release_inhibit_flags`, `critical_faults`, and `degraded_faults` only. "
        "`SAFE_LOCKED` adds `safe_arm_not_armed` as an inhibit flag but is not a health fault."
    )
    lines.append(
        "- Actuator model: `θ_{k+1} = clip(θ_k + (1 − exp(−dt/τ_eff))·(u_k − θ_k), −0.35, +0.35)`, "
        "`τ_eff = 0.08·(1 + m_slow)` s; normal current `I = 1.2 + 5.0·|θ|` A; jam adds 5.5 A. "
        "Jam/overcurrent is flagged after 2 samples above 6.0 A; internal saturation after 2 samples; "
        "tracking fault when `|feedback − command| > 0.05 rad` for 8 consecutive samples."
    )
    lines.append(
        "- Structural monitor: civil vibration RMS warning ≥ 3.0 m/s², critical ≥ 6.0 m/s²; "
        "non-finite/negative input is `STRUCTURAL_SENSOR_INVALID`.\n"
    )

    lines.append("## 2. Scenario matrix results\n")
    lines.append(
        "| Scenario | Worst health | Final health | Recovered [s] | Friendly steps | Min friendly conf. | Payload inhibit flags seen | Actuator / structural faults seen |"
    )
    lines.append("| :--- | :--- | :--- | ---: | ---: | ---: | :--- | :--- |")
    for record in records:
        recovery_text = (
            "—"
            if record["recovered_to_nominal_s"] is None
            else f"{float(record['recovered_to_nominal_s']):.2f}"
        )
        mechanical_faults = list(record["actuator_faults_seen"]) + list(
            record["structural_faults_seen"]
        )
        lines.append(
            f"| `{record['name']}` | {record['worst_health']} | {record['final_health']} | "
            f"{recovery_text} | {record['dropzone_friendly_steps']}/{record['total_steps']} | "
            f"{float(record['min_dropzone_confidence']):.4f} | "
            f"{_flags_text(record['payload_inhibit_seen'])} | {_flags_text(mechanical_faults)} |"
        )
    lines.append("")

    lines.append("## 3. Numerical findings and checks\n")
    lines.append(
        f"- **Nominal scenario:** health `{nominal.worst_health}` → `{nominal.health_overall[-1]}` at every step; "
        f"friendly-zone confidence minimum `{nominal.min_dropzone_confidence:.4f}`, final "
        f"`{nominal_final.friendly_confidence:.4f} ≥ 0.85`; friendly steps `{nominal.dropzone_friendly_steps}/{len(nominal.time_s)}`; "
        "payload flags `—`; actuator/structural faults `—`."
    )
    lines.append(
        f"- **IMU dropout (3.0–4.5 s, timeout 0.05 s):** first invalid at `{imu.sensor_first_invalid_s['imu']:.2f} s` "
        f"(`age = t − t_last_valid > 0.05`), invalid steps `{imu.sensor_invalid_steps['imu']}`, "
        f"worst health `{imu.worst_health}`, debounced recovery at `{imu.recovered_to_nominal_s:.2f} s` "
        "(`4.50 + 2×0.02 = 4.54 s`)."
    )
    lines.append(
        f"- **GNSS spoof jump (80 m, 3.0–5.0 s):** max raw distance from site `{spoof_max_distance:.3f} m` "
        f"(nominal offset `{math.hypot(4.0, 2.0):.2f} m`; `sqrt(84² + 2²) ≈ 84.02 m`), "
        f"position jump rejected at `{spoof.sensor_first_invalid_s['gnss']:.2f} s`, invalid steps "
        f"`{spoof.sensor_invalid_steps['gnss']}`; worst `{spoof.worst_health}`, recovered "
        f"`{spoof.recovered_to_nominal_s:.2f} s`; friendly steps `{spoof.dropzone_friendly_steps}/{len(spoof.time_s)}` "
        f"with minimum confidence `{spoof.min_dropzone_confidence:.4f}`."
    )
    lines.append(
        f"- **GNSS RTK degraded to FLOAT (3.0–5.0 s):** sensor data remains valid (invalid steps "
        f"`{rtk.sensor_invalid_steps['gnss']}`), health `{rtk.worst_health}`, but RTK cue fails: "
        f"friendly steps `{rtk.dropzone_friendly_steps}/{len(rtk.time_s)}`, min confidence "
        f"`{rtk.min_dropzone_confidence:.4f}`."
    )
    lines.append(
        f"- **Stuck barometer + pitot (2.0–4.5 s):** freeze threshold 0.25 s after last value change; "
        f"first invalid `{stuck.sensor_first_invalid_s['baro']:.2f} s` for both sensors; invalid steps "
        f"baro `{stuck.sensor_invalid_steps['baro']}`, pitot `{stuck.sensor_invalid_steps['pitot']}`; "
        f"worst `{stuck.worst_health}` (pitot critical), recovered `{stuck.recovered_to_nominal_s:.2f} s`."
    )
    mag = results["mag_interference"]
    lines.append(
        f"- **Magnetometer interference (200 µT, 2.0–4.0 s):** norm exceeds plausible 20…100 µT immediately; "
        f"invalid steps `{mag.sensor_invalid_steps['mag']}`, worst `{mag.worst_health}` (`HEADING_DEGRADED`), "
        f"recovered `{mag.recovered_to_nominal_s:.2f} s`."
    )
    lines.append(
        f"- **Camera low light (quality 0.35, 2.0–6.0 s):** camera samples remain acquisition-valid "
        f"(invalid steps `{camera_low.sensor_invalid_steps['camera']}`; `frame_counter` prevents false freeze), "
        f"health `{camera_low.worst_health}`, but drop-zone cue fails: friendly steps "
        f"`{camera_low.dropzone_friendly_steps}/{len(camera_low.time_s)}`, min confidence "
        f"`{camera_low.min_dropzone_confidence:.4f}`."
    )
    lines.append(
        f"- **Camera wrong marker (2.0–3.5 s) then dropout (4.0–5.5 s):** friendly steps "
        f"`{camera_bad.dropzone_friendly_steps}/{len(camera_bad.time_s)}`; dropout causes "
        f"`{camera_bad.sensor_invalid_steps['camera']}` invalid steps and `{camera_bad.worst_health}` health; "
        f"recovered `{camera_bad.recovered_to_nominal_s:.2f} s`."
    )
    lines.append(
        f"- **LiDAR occupied (2.0–4.0 s) then dropout (4.5–6.0 s):** friendly steps "
        f"`{lidar.dropzone_friendly_steps}/{len(lidar.time_s)}`; min weighted confidence "
        f"`{lidar.min_dropzone_confidence:.4f}` stays above 0.85, proving the occupancy cue is mandatory "
        f"(it fails closed on `OCCUPIED`, `UNKNOWN`, or invalid LiDAR); sensor invalid steps "
        f"`{lidar.sensor_invalid_steps['lidar']}`, recovered `{lidar.recovered_to_nominal_s:.2f} s`."
    )
    lines.append(
        f"- **Operator confirmation absent:** friendly steps `{operator.dropzone_friendly_steps}` despite "
        f"minimum weighted confidence `{operator.min_dropzone_confidence:.4f} > 0.85`; final reasons "
        f"`{list(operator.final_dropzone.reasons)}`. **Wrong site ID:** friendly steps `0`, min confidence "
        f"`{results['wrong_site_id'].min_dropzone_confidence:.4f}`."
    )
    lines.append(
        f"- **Civil payload monitoring:** cargo lock fault → `{cargo_lock.worst_health}`, flags "
        f"`{list(cargo_lock.payload_inhibit_seen)}`, recovered `{cargo_lock.recovered_to_nominal_s:.2f} s`; "
        f"cargo actuator fault → `{results['cargo_actuator_fault'].worst_health}`, flags "
        f"`{list(results['cargo_actuator_fault'].payload_inhibit_seen)}`; mass 30 kg + CG 0.40 m → "
        f"`{cargo_mass.worst_health}`, flags `{list(cargo_mass.payload_inhibit_seen)}`, recovered "
        f"`{cargo_mass.recovered_to_nominal_s:.2f} s`; payload quality 0.30 → "
        f"`{results['payload_quality_low'].worst_health}`, flags "
        f"`{list(results['payload_quality_low'].payload_inhibit_seen)}`. No payload monitor output is a release command."
    )
    lines.append(
        f"- **Actuator jam (3.0–5.0 s):** peak current `{jam.max_actuator_current_a:.3f} A` "
        f"(`1.2 + 5.0×0.10 + 5.5 = 7.20 A > 6.0 A`), fault `{list(jam.actuator_faults_seen)}`, "
        f"worst `{jam.worst_health}`, recovered `{jam.recovered_to_nominal_s:.2f} s`."
    )
    lines.append(
        f"- **Actuator saturation (3.0–5.0 s):** faults `{list(saturation.actuator_faults_seen)}`, "
        f"peak tracking error `{saturation.max_actuator_tracking_error_rad:.3f} rad` "
        "(feedback 0.35 rad vs command 0.10 rad), worst "
        f"`{saturation.worst_health}`, recovered `{saturation.recovered_to_nominal_s:.2f} s`."
    )
    lines.append(
        f"- **Actuator feedback mismatch (+0.08 rad, 3.0–5.0 s):** faults "
        f"`{list(mismatch.actuator_faults_seen)}`, tracking error during fault window "
        f"`{mismatch_fault_error:.3f} rad` (overall scenario peak `{mismatch.max_actuator_tracking_error_rad:.3f} rad` "
        f"includes the normal 0.10-rad command-step transient), worst `{mismatch.worst_health}`, "
        f"recovered `{mismatch.recovered_to_nominal_s:.2f} s`."
    )
    lines.append(
        f"- **Actuator slow response (10× tau, 2.0–4.5 s):** fault "
        f"`{list(slow.actuator_faults_seen)}`, peak tracking error "
        f"`{slow.max_actuator_tracking_error_rad:.3f} rad`, detected then settled at "
        f"`{slow.recovered_to_nominal_s:.2f} s` even before injection window end; final health "
        f"`{slow.final_health.overall}`."
    )
    lines.append(
        f"- **Structural vibration (7.5 m/s² RMS, 3.0–5.0 s):** peak RMS `{vibration.max_vibration_rms_mps2:.3f} m/s²`, "
        f"faults `{list(vibration.structural_faults_seen)}`, worst `{vibration.worst_health}`, recovered "
        f"`{vibration.recovered_to_nominal_s:.2f} s`."
    )
    lines.append(
        "- **Aggregate checks:** all 21 scenarios end `NOMINAL` (`health_ok_for_release = True` at final step); "
        "the 20 non-nominal scenarios each produce an observable health, friendly-zone, payload, actuator, "
        "or structural effect; nominal scenario has zero invalid sensor steps and zero inhibit flags."
    )
    lines.append(
        "- **Fault-event log:** every sensor/actuator/vibration injection start/end and every health raise/clear "
        f"is recorded in `p4_fault_events.jsonl` ({total_events} events across {len(records)} scenarios).\n"
    )

    lines.append("## 4. Evidence files and plots\n")
    lines.append("| Artefact | Content |")
    lines.append("| :--- | :--- |")
    evidence_rows = [
        (
            "`p4_summary.json`",
            "Machine-readable environment, configurations, 21 scenario records, aggregate checks",
        ),
        (
            "`p4_scenario_matrix.csv`",
            "Scenario matrix table (health, recovery, friendly steps/confidence, payload/actuator/structural flags)",
        ),
        ("`p4_fault_events.jsonl`", "Time-stamped fault-injection and health-transition event log"),
        (
            "`p4_health_recovery.png`",
            "Health state traces for IMU dropout, GNSS spoof, stuck air-data, and actuator jam",
        ),
        (
            "`p4_gnss_spoof_dropzone.png`",
            "GNSS spoof distance jump and friendly-zone confidence/friendly false interval",
        ),
        (
            "`p4_dropzone_cues.png`",
            "Minimum friendly confidence across confused-cue/fault scenarios (mandatory cue failures in red)",
        ),
        (
            "`p4_actuator_structural.png`",
            "Actuator jam current/position, structural vibration thresholds, feedback mismatch",
        ),
        (
            "`p4_payload_monitor.png`",
            "Civil payload health/inhibit response to lock, actuator, mass/CG, and quality faults",
        ),
        (
            "`p4_octave_results.md`",
            "GNU Octave 8.4.0 execution of MATLAB-compatible sensor/health/friendly-zone arithmetic cross-check",
        ),
    ]
    for filename, content in evidence_rows:
        lines.append(f"| {filename} | {content} |")
    lines.append("")

    lines.append("## 5. Boundary, assumptions, and limitations\n")
    lines.append(
        "- **Reference simulation only:** deterministic seeded noise and idealized fault transformations; "
        "no hardware, HIL, Iron Bird, wind-tunnel, or flight test is claimed, and no certification is claimed."
    )
    lines.append(
        "- **No release command path in P4:** `sensor_health` only emits `SensorStatus`/`HealthReport` and "
        "`PayloadStatus` inhibit flags plus `DropZoneCueResult`; the single civil cargo-release gate remains "
        "the P3/ADR-0002 state machine and future integration must route flags fail-closed."
    )
    lines.append(
        "- **Detection limits:** a slow IMU bias/drift that stays within range is not isolated by range/freshness/"
        "plausibility checks; estimator/redundancy voting is deferred to P5/P9 and tracked as RISK-019."
    )
    lines.append(
        "- **Fault realism:** spoof/interference/actuator/vibration models are first-order reference models; "
        "real sensor error distributions, thermal effects, EMI/EMC, and structural modes require bench/HIL validation."
    )
    lines.append(
        "- **Traceability:** SWR-SEN-001, SWR-SEN-002, SWR-PLT-002, SWR-PLT-003; SYS-NAV-001, SYS-NAV-003, "
        "SYS-PLT-004, SYS-PLT-006, SYS-PLT-007, SYS-PLT-008; SAF-002, SAF-019, SAF-020. No new requirement IDs "
        "were added by P4 (baseline remains 43 SYS / 31 SWR / 22 SAF)."
    )
    lines.append(
        "- **Toolchain:** Python reference execution is recorded above. A MATLAB-compatible `.m` numeric "
        "cross-check was executed with GNU Octave 8.4.0 and recorded in `p4_octave_results.md`; native "
        "MATLAB/Simulink remains absent/unlicensed (P3 Simulink gap remains explicit, RISK-009)."
    )
    lines.append("")

    (OUT_DIR / "p4_results.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"P4 evidence written to {OUT_DIR}")
    print(f"Scenarios: {len(records)}, steps: {summary['total_steps']}, events: {total_events}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
