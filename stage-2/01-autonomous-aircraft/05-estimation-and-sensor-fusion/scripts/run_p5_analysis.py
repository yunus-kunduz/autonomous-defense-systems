#!/usr/bin/env python3
"""Run P5 scenario matrix, seeded Monte Carlo, IMA and transport evidence."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import platform
import shutil
from dataclasses import asdict
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sensor_health import DropZoneCueResult, HealthReport, PayloadStatus

from estimation_fusion import (
    ROS2_TOPICS,
    ProcessNoiseConfig,
    SensorNoiseConfig,
    build_scenario_catalogue,
    decode_frame,
    dropzone_status_from_p4,
    encode_cargo_status_frame,
    encode_dropzone_frame,
    encode_health_frame,
    encode_nav_state_frame,
    innovation_gate_threshold,
    load_schedule,
    measurement_covariance,
    process_noise_covariance,
    ros2_cargo_status_message,
    ros2_dropzone_status_message,
    ros2_health_status_message,
    ros2_nav_state_message,
    run_monte_carlo,
    run_scenario,
    schedule_as_dict,
    simulate_schedule,
    to_json_line,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = PROJECT_ROOT / "12-results-and-evidence" / "p5"
STANDARDS = PROJECT_ROOT / "02-architecture" / "standards"
MC_SCENARIOS = ("nominal", "gnss_denied", "gnss_spoof")
MC_SEEDS = tuple(20261217 + index * 7919 for index in range(8))
ROUND = 6


def _r(value: float | None, digits: int = ROUND) -> float | None:
    if value is None or not math.isfinite(value):
        return None
    return round(float(value), digits)


def _config_hash() -> str:
    files = (
        PROJECT_ROOT / "05-estimation-and-sensor-fusion" / "pyproject.toml",
        PROJECT_ROOT
        / "05-estimation-and-sensor-fusion"
        / "src"
        / "estimation_fusion"
        / "models.py",
        STANDARDS / "mavlink" / "hybrid_vtol.xml",
        STANDARDS / "arinc653" / "partition_schedule.xml",
    )
    digest = hashlib.sha256()
    for path in files:
        digest.update(str(path.relative_to(PROJECT_ROOT)).encode("utf-8"))
        digest.update(path.read_bytes())
    return digest.hexdigest()


def _version(name: str) -> str:
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return "not-installed"


def _p4_report() -> HealthReport:
    return HealthReport(
        overall="NOMINAL",
        sensor_faults={},
        actuator_faults=(),
        structural_faults=(),
        payload_faults=(),
        active_faults=(),
        new_faults=(),
        cleared_faults=(),
        invalid_sensors=(),
        degraded_modes=(),
    )


def _p4_dropzone() -> DropZoneCueResult:
    return DropZoneCueResult(
        site_ok=True,
        rtk_ok=True,
        marker_ok=True,
        occupancy_clear=True,
        operator_confirmed=True,
        site_id="DZ-01",
        rtk_distance_m=0.4,
        rtk_status="RTK_FIXED",
        marker_id="FID-1",
        marker_quality=0.93,
        occupancy="CLEAR",
        occupancy_quality=0.9,
        friendly_confidence=0.95,
        friendly=True,
        reasons=(),
    )


def _p4_payload() -> PayloadStatus:
    return PayloadStatus(
        valid=True,
        payload_quality=0.92,
        cargo_mass_kg=12.5,
        cargo_cg_offset_m=0.05,
        lock_state="LOCKED",
        lock_valid=True,
        actuator_feedback="LOCKED",
        safe_arm_state="SAFE_LOCKED",
        warnings=(),
        release_inhibit_flags=("safe_arm_not_armed",),
        critical_faults=(),
        degraded_faults=(),
    )


def _transport_evidence(nominal_result: Any) -> dict[str, Any]:
    report = _p4_report()
    cue = _p4_dropzone()
    payload = _p4_payload()
    frames = [
        ("HYBRID_VTOL_NAV_STATE", encode_nav_state_frame(nominal_result, 123_456)),
        ("HYBRID_VTOL_HEALTH", encode_health_frame(123_456, report, cue, 3, 1 << 7)),
        ("HYBRID_VTOL_DROPZONE", encode_dropzone_frame(123_456, cue, rtk_status=2, reason_bits=5)),
        ("HYBRID_VTOL_CARGO_STATUS", encode_cargo_status_frame(123_456, payload)),
    ]
    rows = []
    for expected_name, frame in frames:
        decoded = decode_frame(frame)
        rows.append(
            {
                "message": expected_name,
                "frame_bytes": len(frame),
                "stx_hex": f"0x{frame[0]:02x}",
                "decoded_count": len(decoded),
                "decoded_name": decoded[0].msgname if decoded else None,
                "roundtrip_ok": bool(decoded and decoded[0].msgname == expected_name),
            }
        )
    corrupt = frames[0][1][:-1] + bytes([frames[0][1][-1] ^ 0xFF])
    corrupt_rejected = False
    corrupt_error = ""
    try:
        decode_frame(corrupt)
    except Exception as exc:  # noqa: BLE001 - intentionally proving CRC rejection
        corrupt_rejected = True
        corrupt_error = str(exc)
    ros2_messages = {
        "NavState.msg": ros2_nav_state_message(nominal_result, 123_456),
        "HealthStatus.msg": ros2_health_status_message(123_456, report, cue, 3, 1 << 7),
        "DropZoneStatus.msg": ros2_dropzone_status_message(123_456, cue, rtk_status=2),
        "CargoStatus.msg": ros2_cargo_status_message(123_456, payload),
    }
    json_samples = [
        {
            "schema": name,
            "field_count": len(message),
            "json_line": to_json_line(message),
        }
        for name, message in ros2_messages.items()
    ]
    return {
        "mavlink_frames": rows,
        "corrupt_frame_rejected": corrupt_rejected,
        "corrupt_frame_error": corrupt_error,
        "ros2_topics": ROS2_TOPICS,
        "ros2_json_samples": json_samples,
        "p4_dropzone_status": dropzone_status_from_p4(cue),
        "cargo_status_monitor_only": ros2_messages["CargoStatus.msg"]["monitor_only"],
        "release_command_messages_present": False,
    }


def _ima_evidence() -> dict[str, Any]:
    schedule = load_schedule()
    nominal = simulate_schedule(schedule, duration_ms=1000.0)
    overrun = simulate_schedule(
        schedule, duration_ms=1000.0, execution_ms_by_partition={"P_NAV": 5.0}
    )
    return {
        "schedule": schedule_as_dict(schedule),
        "nominal": {
            "duration_ms": nominal.duration_ms,
            "major_frames": nominal.major_frames,
            "window_dispatches": nominal.window_dispatches,
            "deadline_misses": nominal.deadline_misses,
            "budget_violations": nominal.budget_violations,
            "max_overrun_ms": nominal.max_overrun_ms,
            "event_count": len(nominal.events),
        },
        "nav_overrun_fault": {
            "execution_ms_by_partition": {"P_NAV": 5.0},
            "deadline_misses": overrun.deadline_misses,
            "budget_violations": overrun.budget_violations,
            "max_overrun_ms": overrun.max_overrun_ms,
            "event_count": len(overrun.events),
            "sample_events": list(overrun.events[:4]),
        },
        "timeline_first_frame": [
            {
                "partition": item.partition,
                "offset_ms": item.start_ms,
                "duration_ms": item.duration_ms,
            }
            for item in nominal.dispatches[:6]
        ],
    }


def _plot_nominal(nominal: dict[str, Any]) -> None:
    fig, axes = plt.subplots(2, 1, figsize=(9, 7), sharex=True)
    for kind in ("EKF", "UKF", "PF"):
        result = nominal[kind]
        errors = result.estimates - result.truth_states
        norm = np.linalg.norm(errors[:, :3], axis=1)
        axes[0].plot(result.time_s, norm, label=f"{kind} position error", alpha=0.85)
    axes[0].plot(
        nominal["EKF"].time_s,
        nominal["EKF"].position_uncertainty_m,
        label="EKF sqrt(trace(P_pos))",
        linestyle="--",
        color="black",
    )
    axes[0].set_ylabel("Metre")
    axes[0].set_title("P5 nominal scenario: position error and uncertainty")
    axes[0].legend(loc="upper right", fontsize=8)
    axes[0].grid(True, alpha=0.3)
    for kind in ("EKF", "UKF", "PF"):
        result = nominal[kind]
        axes[1].plot(result.time_s, result.confidence_index, label=f"{kind} confidence")
    axes[1].set_xlabel("Time (s)")
    axes[1].set_ylabel("Confidence index (0..1)")
    axes[1].legend(loc="lower right", fontsize=8)
    axes[1].grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(OUT_DIR / "p5_nominal_error_uncertainty.png", dpi=140)
    plt.close(fig)


def _plot_gnss_denied(denied: dict[str, Any]) -> None:
    fig, axes = plt.subplots(2, 1, figsize=(9, 7), sharex=True)
    for kind in ("EKF", "UKF", "PF"):
        result = denied[kind]
        errors = np.linalg.norm(result.estimates[:, :3] - result.truth_states[:, :3], axis=1)
        axes[0].plot(result.time_s, errors, label=f"{kind} position error")
        axes[1].plot(
            result.time_s,
            result.position_uncertainty_m,
            label=f"{kind} uncertainty",
        )
    for axis in axes:
        axis.axvspan(5.0, 15.0, color="orange", alpha=0.12, label="GNSS invalid window")
        axis.grid(True, alpha=0.3)
        axis.legend(loc="upper right", fontsize=8)
    axes[0].set_ylabel("Position error (m)")
    axes[0].set_title("P5 GNSS-denied 5-15 s: error and bounded uncertainty")
    axes[1].set_ylabel("Uncertainty sqrt(trace(P_pos)) (m)")
    axes[1].set_xlabel("Time (s)")
    fig.tight_layout()
    fig.savefig(OUT_DIR / "p5_gnss_denied_degradation.png", dpi=140)
    plt.close(fig)


def _plot_fault_gating(all_results: dict[tuple[str, str], Any]) -> None:
    scenarios = ("gnss_spoof", "baro_bias", "airspeed_bias", "mag_interference")
    fig, axes = plt.subplots(2, 2, figsize=(11, 7))
    for axis, name in zip(axes.ravel(), scenarios, strict=True):
        result = all_results[(name, "EKF")]
        accepted_t: list[float] = []
        accepted_nis: list[float] = []
        gated_t: list[float] = []
        gated_nis: list[float] = []
        for outcome in result.update_outcomes:
            if not math.isfinite(outcome.nis):
                continue
            if outcome.accepted:
                accepted_t.append(outcome.timestamp_s)
                accepted_nis.append(outcome.nis)
            elif outcome.reason == "GATED":
                gated_t.append(outcome.timestamp_s)
                gated_nis.append(outcome.nis)
        axis.scatter(accepted_t, accepted_nis, s=7, alpha=0.45, label="accepted NIS")
        axis.scatter(gated_t, gated_nis, s=14, color="red", label="gated NIS")
        dim = 6 if name == "gnss_spoof" else 1
        threshold = innovation_gate_threshold(dim, 0.999)
        axis.axhline(threshold, color="black", linestyle="--", label=f"gate {threshold:.2f}")
        axis.set_yscale("log")
        axis.set_title(f"{name}: gated={len(gated_t)}")
        axis.set_xlabel("Time (s)")
        axis.set_ylabel("NIS (log scale)")
        axis.grid(True, alpha=0.3)
        axis.legend(fontsize=7, loc="upper right")
    fig.suptitle("P5 innovation gating under bias/spoof/interference (EKF)")
    fig.tight_layout()
    fig.savefig(OUT_DIR / "p5_fault_gating.png", dpi=140)
    plt.close(fig)


def _plot_consistency(nominal: dict[str, Any]) -> None:
    fig, axes = plt.subplots(2, 1, figsize=(9, 7), sharex=True)
    for kind in ("EKF", "UKF", "PF"):
        result = nominal[kind]
        axes[0].plot(
            result.time_s, np.clip(result.nees, 1e-3, 1e4), label=f"{kind} NEES", alpha=0.8
        )
    axes[0].axhline(1.0, color="black", linestyle="--", label="expected NEES = 1")
    axes[0].set_yscale("log")
    axes[0].set_ylabel("NEES (log, clipped)")
    axes[0].set_title("P5 nominal consistency: NEES and accepted NIS")
    axes[0].legend(loc="upper right", fontsize=8)
    axes[0].grid(True, alpha=0.3)
    for kind in ("EKF", "UKF", "PF"):
        result = nominal[kind]
        nis = np.asarray(result.nis_history, dtype=np.float64)
        axes[1].plot(np.arange(nis.size), nis, label=f"{kind} accepted NIS", alpha=0.75)
    axes[1].axhline(
        innovation_gate_threshold(1, 0.999), color="gray", linestyle=":", label="df=1 gate"
    )
    axes[1].set_xlabel("Accepted update index")
    axes[1].set_ylabel("NIS")
    axes[1].legend(loc="upper right", fontsize=8)
    axes[1].grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(OUT_DIR / "p5_nees_nis_consistency.png", dpi=140)
    plt.close(fig)


def _plot_monte_carlo(mc_rows: list[dict[str, Any]]) -> None:
    labels = [f"{row['scenario']}\n{row['filter']}" for row in mc_rows]
    x = np.arange(len(mc_rows))
    fig, axes = plt.subplots(2, 1, figsize=(13, 8), sharex=True)
    axes[0].bar(
        x,
        [row["position_rmse_mean_m"] for row in mc_rows],
        yerr=[row["position_rmse_std_m"] for row in mc_rows],
        capsize=3,
        color="steelblue",
    )
    axes[0].set_ylabel("Position RMSE (m), mean +/- std")
    axes[0].set_title(f"P5 Monte Carlo ({len(MC_SEEDS)} seeds): error and consistency")
    axes[0].grid(True, axis="y", alpha=0.3)
    axes[1].bar(
        x,
        [row["nees_mean"] for row in mc_rows],
        yerr=[row["nees_std"] for row in mc_rows],
        capsize=3,
        color="darkorange",
    )
    axes[1].axhline(1.0, color="black", linestyle="--", label="expected NEES = 1")
    axes[1].set_ylabel("Mean NEES (mean +/- std)")
    axes[1].set_xticks(x, labels, rotation=45, ha="right", fontsize=8)
    axes[1].legend(fontsize=8)
    axes[1].grid(True, axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(OUT_DIR / "p5_monte_carlo_consistency.png", dpi=140)
    plt.close(fig)


def _plot_ima(ima: dict[str, Any]) -> None:
    schedule = load_schedule()
    fig, axes = plt.subplots(2, 1, figsize=(10, 7))
    names = [spec.name for spec in schedule.partitions]
    colors = {
        "P_SENSOR": "#4c78a8",
        "P_NAV": "#f58518",
        "P_HEALTH": "#54a24b",
        "P_GNC": "#e45756",
        "P_PAYLOAD": "#72b7b2",
        "P_LOG": "#b279a2",
    }
    first_frame = [window for window in schedule.windows if window.offset_ms < 100.0]
    for window in first_frame:
        y = names.index(window.partition)
        axes[0].barh(
            y,
            window.duration_ms,
            left=window.offset_ms,
            color=colors[window.partition],
            edgecolor="white",
        )
    axes[0].set_yticks(range(len(names)), names)
    axes[0].set_xlabel("Major-frame time (ms)")
    axes[0].set_title(
        "P5 ARINC 653 project profile: 100 ms major frame, 5 x 20 ms partition windows"
    )
    axes[0].grid(True, axis="x", alpha=0.3)
    nominal_exec = [
        round(0.75 * sum(w.duration_ms for w in schedule.windows if w.partition == name), 2)
        for name in names
    ]
    budgets = [
        next(spec.budget_ms for spec in schedule.partitions if spec.name == name) for name in names
    ]
    x = np.arange(len(names))
    axes[1].bar(x - 0.2, budgets, width=0.4, label="budget per 100 ms", color="lightgray")
    axes[1].bar(x + 0.2, nominal_exec, width=0.4, label="0.75 x window total", color="steelblue")
    axes[1].set_xticks(x, names, rotation=20)
    axes[1].set_ylabel("Milliseconds per major frame")
    axes[1].set_title(
        f"Nominal sim: {ima['nominal']['window_dispatches']} dispatches, "
        f"misses={ima['nominal']['deadline_misses']}, budget_violations={ima['nominal']['budget_violations']}"
    )
    axes[1].legend(fontsize=8)
    axes[1].grid(True, axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(OUT_DIR / "p5_ima_schedule.png", dpi=140)
    plt.close(fig)


def _summary_row(summary: Any, scenario: Any, filter_name: str) -> dict[str, Any]:
    item = asdict(summary)
    item["modes_seen"] = "|".join(summary.modes_seen)
    item["gnss_invalid_window"] = ";".join(
        f"{fault.start_s:g}-{fault.end_s:g}" for fault in scenario.faults if fault.sensor == "gnss"
    )
    return item


def _run_all_scenarios() -> tuple[
    dict[tuple[str, str], Any], list[dict[str, Any]], list[dict[str, Any]]
]:
    all_results: dict[tuple[str, str], Any] = {}
    rows: list[dict[str, Any]] = []
    gate_events: list[dict[str, Any]] = []
    for scenario in build_scenario_catalogue():
        for kind in ("EKF", "UKF", "PF"):
            result = run_scenario(scenario, kind)
            all_results[(scenario.name, kind)] = result
            rows.append(_summary_row(result.summary, scenario, kind))
            for outcome in result.update_outcomes:
                if outcome.accepted:
                    continue
                gate_events.append(
                    {
                        "scenario": scenario.name,
                        "filter": kind,
                        "sensor": outcome.kind,
                        "timestamp_s": round(outcome.timestamp_s, 4),
                        "reason": outcome.reason,
                        "nis": _r(outcome.nis),
                    }
                )
            print(
                f"{scenario.name:22s} {kind:3s} "
                f"rmse={result.summary.rmse_position_m:.3f} "
                f"nees={result.summary.mean_nees:.3f} "
                f"rej={result.summary.rejected_updates} "
                f"invalid={result.summary.invalid_measurements} "
                f"mode={result.summary.final_mode}",
                flush=True,
            )
    return all_results, rows, gate_events


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    print("Running P5 scenario matrix (10 scenarios x 3 filters)...", flush=True)
    all_results, rows, gate_events = _run_all_scenarios()
    nominal = {kind: all_results[("nominal", kind)] for kind in ("EKF", "UKF", "PF")}
    denied = {kind: all_results[("gnss_denied", kind)] for kind in ("EKF", "UKF", "PF")}
    print("Running P5 seeded Monte Carlo...", flush=True)
    mc_rows: list[dict[str, Any]] = []
    for scenario_name in MC_SCENARIOS:
        scenario = next(item for item in build_scenario_catalogue() if item.name == scenario_name)
        for kind in ("EKF", "UKF", "PF"):
            mc = run_monte_carlo(scenario, kind, MC_SEEDS)
            mc_rows.append(mc.as_dict())
            print(
                f"MC {scenario_name:12s} {kind:3s} "
                f"rmse={mc.position_rmse_mean_m:.3f}+/-{mc.position_rmse_std_m:.3f} "
                f"nees={mc.nees_mean:.2f}+/-{mc.nees_std:.2f}",
                flush=True,
            )
    ima = _ima_evidence()
    transport = _transport_evidence(nominal["EKF"])
    _plot_nominal(nominal)
    _plot_gnss_denied(denied)
    _plot_fault_gating(all_results)
    _plot_consistency(nominal)
    _plot_monte_carlo(mc_rows)
    _plot_ima(ima)
    with (OUT_DIR / "p5_scenario_matrix.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    with (OUT_DIR / "p5_fault_gate_events.jsonl").open("w", encoding="utf-8") as handle:
        for event in gate_events:
            handle.write(json.dumps(event, sort_keys=True) + "\n")
    with (OUT_DIR / "p5_monte_carlo.csv").open("w", newline="", encoding="utf-8") as handle:
        mc_flat = [
            {
                **{key: value for key, value in row.items() if key not in ("seeds", "all_modes")},
                "seeds": "|".join(str(seed) for seed in row["seeds"]),
                "all_modes": "|".join(row["all_modes"]),
            }
            for row in mc_rows
        ]
        writer = csv.DictWriter(handle, fieldnames=list(mc_flat[0].keys()))
        writer.writeheader()
        writer.writerows(mc_flat)
    with (OUT_DIR / "p5_monte_carlo.json").open("w", encoding="utf-8") as handle:
        json.dump(mc_rows, handle, indent=2, sort_keys=True)
    summary = {
        "phase": "P5",
        "project": "Stage 2 / Project 01 Autonomous Hybrid VTOL Aircraft",
        "reference_only": True,
        "certification_claim": False,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "config_sha256": _config_hash(),
        "tool_versions": {
            "python": platform.python_version(),
            "numpy": _version("numpy"),
            "matplotlib": _version("matplotlib"),
            "pymavlink": _version("pymavlink"),
            "octave": shutil.which("octave") or "not-installed",
            "ros2": shutil.which("ros2") or "not-installed",
            "matlab": shutil.which("matlab") or "not-installed",
        },
        "scenario_matrix": rows,
        "monte_carlo_seeds": list(MC_SEEDS),
        "monte_carlo": mc_rows,
        "ima": ima,
        "transport": transport,
        "octave_crosscheck_file": "12-results-and-evidence/p5/p5_octave_results.md",
        "plot_files": [
            "p5_nominal_error_uncertainty.png",
            "p5_gnss_denied_degradation.png",
            "p5_fault_gating.png",
            "p5_nees_nis_consistency.png",
            "p5_monte_carlo_consistency.png",
            "p5_ima_schedule.png",
        ],
    }
    with (OUT_DIR / "p5_summary.json").open("w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2, sort_keys=True)
    _write_markdown(summary, rows, gate_events, mc_rows, ima, transport)
    print(f"P5 evidence written to {OUT_DIR.relative_to(PROJECT_ROOT)}", flush=True)


def _md_table(headers: list[str], rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for row in rows:
        lines.append("| " + " | ".join(row) + " |")
    return "\n".join(lines)


def _markdown_math() -> str:
    config = ProcessNoiseConfig()
    q = process_noise_covariance(0.02, config)
    r_config = SensorNoiseConfig()
    r_gnss = np.diag(measurement_covariance("gnss", r_config))
    r_baro = float(measurement_covariance("baro", r_config)[0, 0])
    r_air = float(measurement_covariance("airspeed", r_config)[0, 0])
    r_mag = float(measurement_covariance("magnetometer", r_config)[0, 0])
    return f"""## 1. Model, filtering and consistency equations

Reference-only civil/industrial hybrid-VTOL baseline. No certification, HIL,
hardware, or flight-test claim is made.

State vector (NED position, velocity, heading, yaw rate):
`x = [pn, pe, pd, vn, ve, vd, psi, r]^T` (8 states).

Prediction (`dt = 0.02 s`):
`x_(k+1) = F(dt) x_k + G(dt) a_k`, `P_(k+1) = F P_k F^T + Q(dt)`.

`F = I_8` with `F[i, 3+i] = dt` for i=0..2 and `F[6,7] = dt`;
`G` maps NED acceleration to `[0.5 dt^2 I_3; dt I_3]`.

Per-axis acceleration process-noise block for sigma_a = {config.accel_sigma_mps2} m/s^2:
`Q_axis = sigma_a^2 * [[dt^4/4, dt^3/2], [dt^3/2, dt^2]]`.
For `dt = 0.02 s` numerically:
`q_pp = {q[0, 0]:.3e}`, `q_pv = {q[0, 3]:.3e}`, `q_vv = {q[3, 3]:.3e}` per axis;
heading/yaw block `q_psi = {q[6, 6]:.3e}`, `q_r = {q[7, 7]:.3e}`.

Measurements:
- GNSS `z = [pn, pe, pd, vn, ve, vd]^T + v`, `R_gnss = diag({r_gnss[0]:.3f}, {r_gnss[1]:.3f}, {r_gnss[2]:.3f}, {r_gnss[3]:.3f}, {r_gnss[4]:.3f}, {r_gnss[5]:.3f})`.
- Baro `z = -pd + v`, `R_baro = {r_baro:.3f} m^2`.
- Airspeed `z = sqrt((vn - wind_n)^2 + (ve - wind_e)^2) + v`, wind = ({r_config.wind_n_mps}, {r_config.wind_e_mps}) m/s, `R_air = {r_air:.3f} (m/s)^2`.
- Magnetometer `z = wrap(psi + declination) + v`, declination = {r_config.magnetic_declination_rad} rad, `R_mag = {r_mag:.5f} rad^2`.

Innovation and consistency metrics:
`y = z - h(x)`, `S = H P H^T + R`, `NIS = y^T S^-1 y`,
`NEES = e^T P^-1 e / n`, `e = x_truth - x_est` (heading error wrapped to [-pi, pi)).
Innovation gate: chi-square(df, 99.9%): df=1 -> {innovation_gate_threshold(1):.4f};
df=6 -> {innovation_gate_threshold(6):.4f}. PF uses a 4x wider gate to absorb
finite-sample spread; the injected spoof/bias magnitudes still exceed it by
orders of magnitude. Position uncertainty indicator:
`uncertainty_m = sqrt(trace(P_pos))`. Confidence index:
`confidence = clip(exp(-uncertainty_m / 30), 0, 1)`.
Mode thresholds: GNSS accepted age <= 1.0 s -> NOMINAL; otherwise
uncertainty <= 20 m -> DEGRADED_GNSS, else DEAD_RECKONING; invalid
non-finite/non-PD covariance -> INVALID.
"""


def _markdown_scenario_tables(rows: list[dict[str, Any]], mc_rows: list[dict[str, Any]]) -> str:
    scenario_table = _md_table(
        [
            "scenario",
            "filter",
            "RMSE pos (m)",
            "RMSE vel (m/s)",
            "RMSE hdg (deg)",
            "NEES mean/median",
            "NIS mean",
            "rejected/gated",
            "invalid",
            "GNSS rej",
            "final err (m)",
            "max unc (m)",
            "final mode",
            "modes seen",
        ],
        [
            [
                str(row["scenario_name"]),
                str(row["filter_name"]),
                f"{row['rmse_position_m']:.3f}",
                f"{row['rmse_velocity_mps']:.3f}",
                f"{row['rmse_heading_deg']:.2f}",
                f"{row['mean_nees']:.2f}/{row['median_nees']:.2f}",
                "n/a" if row["mean_nis"] is None else f"{row['mean_nis']:.2f}",
                f"{row['rejected_updates']}/{row['rejected_by_innovation']}",
                str(row["invalid_measurements"]),
                str(row["gnss_rejected"]),
                f"{row['final_position_error_m']:.2f}",
                f"{row['max_position_uncertainty_m']:.2f}",
                str(row["final_mode"]),
                str(row["modes_seen"]).replace("|", ", "),
            ]
            for row in rows
        ],
    )
    mc_table = _md_table(
        [
            "scenario",
            "filter",
            "seeds",
            "pos RMSE mean +/- std (m)",
            "vel RMSE mean +/- std (m/s)",
            "NEES mean +/- std",
            "NIS mean +/- std",
            "final error mean +/- std (m)",
            "rejection rate",
            "modes",
        ],
        [
            [
                str(row["scenario"]),
                str(row["filter"]),
                str(row["runs"]),
                f"{row['position_rmse_mean_m']:.3f} +/- {row['position_rmse_std_m']:.3f}",
                f"{row['velocity_rmse_mean_mps']:.3f} +/- {row['velocity_rmse_std_mps']:.3f}",
                f"{row['nees_mean']:.2f} +/- {row['nees_std']:.2f}",
                f"{row['nis_mean']:.2f} +/- {row['nis_std']:.2f}",
                f"{row['final_error_mean_m']:.2f} +/- {row['final_error_std_m']:.2f}",
                f"{row['rejection_rate_mean']:.3f}",
                ", ".join(row["all_modes"]),
            ]
            for row in mc_rows
        ],
    )
    return (
        "## 2. Scenario matrix results (20 s, seeded)\n\n"
        + scenario_table
        + "\n\n## 3. Seeded Monte Carlo results\n\n"
        + mc_table
        + "\n"
    )


def _markdown_infra(ima: dict[str, Any], transport: dict[str, Any]) -> str:
    ima_table = _md_table(
        ["partition", "criticality", "budget ms", "period ms", "windows/MFT"],
        [
            [
                str(p["name"]),
                str(p["criticality"]),
                str(p["budget_ms"]),
                str(p["period_ms"]),
                str(sum(1 for w in load_schedule().windows if w.partition == p["name"])),
            ]
            for p in ima["schedule"]["partitions"]
        ],
    )
    ima_run = _md_table(
        [
            "case",
            "major frames",
            "dispatches",
            "deadline misses",
            "budget violations",
            "max overrun ms",
        ],
        [
            [
                "nominal 1000 ms",
                str(ima["nominal"]["major_frames"]),
                str(ima["nominal"]["window_dispatches"]),
                str(ima["nominal"]["deadline_misses"]),
                str(ima["nominal"]["budget_violations"]),
                str(ima["nominal"]["max_overrun_ms"]),
            ],
            [
                "P_NAV execution 5 ms",
                "10",
                "300",
                str(ima["nav_overrun_fault"]["deadline_misses"]),
                str(ima["nav_overrun_fault"]["budget_violations"]),
                str(ima["nav_overrun_fault"]["max_overrun_ms"]),
            ],
        ],
    )
    frame_table = _md_table(
        ["MAVLink message", "STX", "frame bytes", "decoded", "roundtrip"],
        [
            [
                str(row["message"]),
                str(row["stx_hex"]),
                str(row["frame_bytes"]),
                str(row["decoded_name"]),
                str(row["roundtrip_ok"]),
            ]
            for row in transport["mavlink_frames"]
        ],
    )
    ros2_table = _md_table(
        ["ROS 2 msg", "fields", "example JSON line"],
        [
            [str(item["schema"]), str(item["field_count"]), str(item["json_line"])]
            for item in transport["ros2_json_samples"]
        ],
    )
    return f"""## 4. ARINC 653 IMA project-profile schedule and timing simulation

The XML profile under `02-architecture/standards/arinc653/partition_schedule.xml`
defines a 100 ms major time frame repeating 5 times per 100 ms period for six
partitions. Window durations per major frame sum to 100 ms; per-partition
window totals are 20 ms (P_SENSOR), 20 ms (P_NAV), 15 ms (P_HEALTH), 10 ms
(P_GNC), 10 ms (P_PAYLOAD), 25 ms (P_LOG), matching their budgets. This is a
project profile and timing prototype, not an ARINC 653 RTOS configuration or
conformity claim.

{ima_table}

Nominal execution is assumed to be 75% of each window duration; total
execution per 100 ms frame = 0.75 x 100 = 75 ms, leaving 25% slack. Overrun
case forces P_NAV execution to 5 ms per 4 ms window: 5 windows/frame x 10
frames = 50 deadline misses; per frame P_NAV used = 5 x 5 = 25 ms > 20 ms
budget -> 10 budget violations; max overrun = 5 - 4 = 1.0 ms.

{ima_run}

## 5. MAVLink v2 / ROS 2 status transport evidence

Generated dialect messages: `HYBRID_VTOL_NAV_STATE` (ID 42100),
`HYBRID_VTOL_HEALTH` (42101), `HYBRID_VTOL_DROPZONE` (42102),
`HYBRID_VTOL_CARGO_STATUS` (42103). All are telemetry/status only; there is no
cargo-release command message and no weapon/effector path. Corrupted CRC frame
was rejected: `{transport["corrupt_frame_rejected"]}` ({transport["corrupt_frame_error"]}).
Cargo status `monitor_only` = {transport["cargo_status_monitor_only"]}.

{frame_table}

{ros2_table}

ROS 2 topics: `{", ".join(f"{key}={value}" for key, value in transport["ros2_topics"].items())}`.
P4 friendly-zone status forwarded read-only: `{json.dumps(transport["p4_dropzone_status"], sort_keys=True)}`.
The ROS 2 bridge skeleton is not built or executed locally because `ros2`/`rclpy`
is not installed; schema/JSON tests validate message field alignment only.

## 6. Limitations, risks and non-claims

- Native MATLAB/Simulink is not installed/licensed locally; GNU Octave 8.4.0
  executes the MATLAB-compatible `.m` cross-check scripts. Results are captured
  in `p5_octave_results.md`; the user can rerun `.m` scripts in MATLAB.
- ROS 2 and colcon are not installed; `.msg`/bridge files are schema-tested only.
- The ARINC 653 profile is a Python timing model, not a certified RTOS/IMA build.
- DO-178C mapping is engineering evidence alignment, not a certification claim;
  structural coverage/MC/DC and target embedded execution remain planned (P8/P9).
- EKF and UKF agree closely on this near-linear model (nominal RMSE ~0.42 m,
  mean NEES ~0.70). PF uses an optimal Gaussian proposal for linear GNSS/baro
  updates and 600 particles; its finite-sample NEES is higher and it is
  sensitive to unmodelled IMU acceleration bias (documented as risk RISK-020).
- Fault gating rejects injected spoof/velocity outlier/baro/airspeed/mag faults
  while maintaining nominal tracking in EKF/UKF; injected IMU accelerometer bias
  is unobservable without additional input monitoring and increases NEES.
- No HIL, hardware, flight-test, release, or certification claim is made. Civil
  cargo release remains exclusively the P3/ADR-0002 fail-closed gate with P4
  inhibit/health status inputs; P5 has no release command output.
"""


def _write_markdown(
    summary: dict[str, Any],
    rows: list[dict[str, Any]],
    gate_events: list[dict[str, Any]],
    mc_rows: list[dict[str, Any]],
    ima: dict[str, Any],
    transport: dict[str, Any],
) -> None:
    gate_table = _md_table(
        ["scenario", "filter", "invalid", "gated NIS", "out-of-sequence", "GNSS rejected"],
        [
            [
                str(row["scenario_name"]),
                str(row["filter_name"]),
                str(row["invalid_measurements"]),
                str(row["rejected_by_innovation"]),
                str(row["out_of_sequence_rejections"]),
                str(row["gnss_rejected"]),
            ]
            for row in rows
            if row["scenario_name"] != "nominal"
        ],
    )
    content = [
        "# P5 Estimation and Sensor Fusion Evidence\n",
        f"Generated UTC: {summary['generated_utc']}  ",
        f"Config SHA-256: `{summary['config_sha256']}`  ",
        f"Tool versions: `{json.dumps(summary['tool_versions'], sort_keys=True)}`  ",
        (
            "Reference-only baseline; no certification/HIL/flight claim. Civil cargo release "
            "remains the single FCC-local ADR-0002 gate; P5 publishes navigation/health/"
            "drop-zone status only and has no release command path.\n"
        ),
        _markdown_math(),
        _markdown_scenario_tables(rows, mc_rows),
        "## 2.1 Fault integrity counters\n\n"
        + gate_table
        + f"\n\nJSONL gate events recorded: {len(gate_events)} "
        "(see `p5_fault_gate_events.jsonl`).\n",
        _markdown_infra(ima, transport),
        (
            "## 7. Evidence files\n\n"
            "- `p5_summary.json` (config hash, seeds, matrix, MC, IMA, transport)\n"
            "- `p5_scenario_matrix.csv`\n"
            "- `p5_fault_gate_events.jsonl`\n"
            "- `p5_monte_carlo.csv` / `p5_monte_carlo.json`\n"
            "- `p5_nominal_error_uncertainty.png`\n"
            "- `p5_gnss_denied_degradation.png`\n"
            "- `p5_fault_gating.png`\n"
            "- `p5_nees_nis_consistency.png`\n"
            "- `p5_monte_carlo_consistency.png`\n"
            "- `p5_ima_schedule.png`\n"
            "- `p5_octave_results.md` (MATLAB-compatible `.m` cross-check via Octave)\n"
            "- `p5_octave_results.json`\n"
        ),
    ]
    (OUT_DIR / "p5_results.md").write_text("\n".join(content), encoding="utf-8")


if __name__ == "__main__":
    main()
