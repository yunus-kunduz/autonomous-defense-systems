#!/usr/bin/env python3
"""Run the P3 reference simulations and write evidence artefacts.

Outputs are written under 12-results-and-evidence/p3/:
- p3_summary.json
- p3_results.md
- p3_release_gate_matrix.csv
- p3_hover_release.png
- p3_transition.png
- p3_aero_trim_sweep.png
- p3_release_gate.png
"""

from __future__ import annotations

import csv
import json
import platform
import sys
from collections.abc import Callable
from dataclasses import asdict, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from hybrid_vtol import (
    CargoReleaseController,
    ReleaseEnvelope,
    ReleaseInputs,
    SimulationResult,
    VehicleParams,
    WindEnvironment,
    evaluate_release_request,
    hover_trim,
    nominal_drop_zone_evidence,
    nominal_release_inputs,
    scenario_metrics,
    simulate,
    wing_trim,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = PROJECT_ROOT / "12-results-and-evidence" / "p3"


def _build_release_cases(envelope: ReleaseEnvelope) -> list[tuple[str, str, ReleaseInputs]]:
    base = nominal_release_inputs(envelope)
    zone = nominal_drop_zone_evidence(envelope)
    cases: list[tuple[str, str, ReleaseInputs]] = [
        ("nominal", "All friendly-zone, HITL, envelope, lock and health conditions valid", base),
        (
            "site_unknown",
            "Site ID not in pre-briefed friendly list",
            replace(base, drop_zone=replace(zone, site_id="UNKNOWN-SITE")),
        ),
        (
            "rtk_outside_flag",
            "RTK reports outside drop-zone boundary",
            replace(base, drop_zone=replace(zone, rtk_within_zone=False)),
        ),
        (
            "rtk_distance_far",
            "RTK distance exceeds configured zone radius",
            replace(base, drop_zone=replace(zone, rtk_distance_m=45.0)),
        ),
        (
            "marker_mismatch",
            "Visual marker ID does not match pre-briefed fiducial",
            replace(base, drop_zone=replace(zone, marker_id="FIDUCIAL-99")),
        ),
        (
            "marker_quality_low",
            "Marker quality below threshold",
            replace(base, drop_zone=replace(zone, marker_quality=0.50)),
        ),
        (
            "zone_occupied",
            "Drop area observed occupied",
            replace(base, drop_zone=replace(zone, occupancy="OCCUPIED")),
        ),
        (
            "zone_unknown",
            "Drop area occupancy unknown",
            replace(base, drop_zone=replace(zone, occupancy="UNKNOWN")),
        ),
        (
            "zone_operator_no",
            "Operator has not confirmed zone identity",
            replace(base, drop_zone=replace(zone, operator_confirmed=False)),
        ),
        (
            "operator_confirm_no",
            "Release operator confirmation absent",
            replace(base, operator_zone_confirmed=False),
        ),
        (
            "safe_arm_safe",
            "Physical safe/arm interlock remains SAFE_LOCKED",
            replace(base, safe_arm_state="SAFE_LOCKED"),
        ),
        (
            "lock_unlocked",
            "Cargo latch reports UNLOCKED",
            replace(base, cargo_lock_state="UNLOCKED"),
        ),
        ("lock_invalid", "Cargo lock validity false", replace(base, cargo_lock_valid=False)),
        ("mass_over", "Cargo mass above configured limit", replace(base, cargo_mass_kg=30.0)),
        (
            "cg_over",
            "Cargo CG offset above configured limit",
            replace(base, cargo_cg_offset_m=0.32),
        ),
        (
            "hitl_not_requested",
            "HITL release request not asserted",
            replace(base, hitl_requested=False),
        ),
        (
            "hitl_approval_invalid",
            "HITL approval authentication invalid",
            replace(base, hitl_approval_valid=False),
        ),
        (
            "hitl_approval_expired",
            "HITL approval older than validity window",
            replace(base, approval_age_s=61.0),
        ),
        (
            "hitl_two_step_missing",
            "HITL two-step confirmation incomplete",
            replace(base, two_step_confirmed=False),
        ),
        ("hitl_id_missing", "HITL approval ID missing", replace(base, approval_id="")),
        (
            "phase_cruise",
            "Aircraft not in CARGO_RELEASE phase",
            replace(base, flight_phase="CRUISE"),
        ),
        ("altitude_low", "Altitude below release envelope", replace(base, altitude_m=9.0)),
        ("altitude_high", "Altitude above release envelope", replace(base, altitude_m=95.0)),
        ("speed_high", "Speed above release envelope", replace(base, speed_mps=9.0)),
        ("wind_high", "Wind above release envelope", replace(base, wind_mps=12.0)),
        ("health_critical", "Critical health fault active", replace(base, health_critical=True)),
        ("authority_invalid", "Authority invalid", replace(base, authority_valid=False)),
        ("datalink_invalid", "Datalink invalid", replace(base, datalink_valid=False)),
        (
            "actuator_fault",
            "Release actuator reports FAULT",
            replace(base, actuator_feedback="FAULT"),
        ),
        (
            "already_released",
            "Release already latched for this flight",
            replace(base, already_released=True),
        ),
    ]
    return cases


def _run_state_machine(envelope: ReleaseEnvelope) -> list[dict[str, Any]]:
    base = nominal_release_inputs(envelope)
    controller = CargoReleaseController(envelope)
    sequence: list[dict[str, object]] = []
    step_inputs: list[tuple[str, ReleaseInputs]] = [
        ("request_arm_zone", base),
        ("zone_ready", base),
        ("operator_and_hitl_request", base),
        ("authenticated_approval", base),
        ("actuator_feedback_released", replace(base, actuator_feedback="RELEASED")),
        ("second_release_attempt", base),
    ]
    for index, (label, inputs) in enumerate(step_inputs, start=1):
        step = controller.step(inputs)
        sequence.append(
            {
                "step": index,
                "label": label,
                "state": step.state.value,
                "allow_release": step.allow_release,
                "command": step.command,
                "reasons": list(step.reasons),
                "release_count": controller.release_count,
            }
        )
    return sequence


def _plot_hover_release(hover: SimulationResult, release: SimulationResult, out_path: Path) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(12, 8), constrained_layout=True)
    t_hover = hover.time_s
    t_release = release.time_s
    axes[0, 0].plot(t_hover, hover.altitude_m, label="hover hold", color="tab:blue")
    axes[0, 0].plot(
        t_release, release.altitude_m, label="cargo release 10 kg @ 10 s", color="tab:orange"
    )
    axes[0, 0].axvline(10.0, color="0.4", linestyle="--", linewidth=1.0, label="release time")
    axes[0, 0].set_title("Altitude")
    axes[0, 0].set_xlabel("time [s]")
    axes[0, 0].set_ylabel("altitude [m]")
    axes[0, 0].grid(True, alpha=0.3)
    axes[0, 0].legend(fontsize=8)

    axes[0, 1].plot(t_release, release.forward_speed_mps, color="tab:green")
    axes[0, 1].set_title("Forward speed (symmetric numerical residual)")
    axes[0, 1].set_xlabel("time [s]")
    axes[0, 1].set_ylabel("u [m/s]")
    axes[0, 1].grid(True, alpha=0.3)

    axes[1, 0].plot(t_release, release.thrust_vtol_n, label="VTOL thrust", color="tab:red")
    axes[1, 0].plot(
        t_release, release.mass_kg * 9.80665, label="weight m*g", color="tab:purple", linestyle="--"
    )
    axes[1, 0].axvline(10.0, color="0.4", linestyle="--", linewidth=1.0)
    axes[1, 0].set_title("VTOL thrust and weight step")
    axes[1, 0].set_xlabel("time [s]")
    axes[1, 0].set_ylabel("force [N]")
    axes[1, 0].grid(True, alpha=0.3)
    axes[1, 0].legend(fontsize=8)

    axes[1, 1].plot(t_release, np.degrees(release.euler_rad[:, 1]), label="pitch theta")
    axes[1, 1].plot(t_release, np.degrees(release.euler_rad[:, 0]), label="roll phi")
    axes[1, 1].set_title("Attitude (symmetric numerical residual)")
    axes[1, 1].set_xlabel("time [s]")
    axes[1, 1].set_ylabel("angle [deg]")
    axes[1, 1].grid(True, alpha=0.3)
    axes[1, 1].legend(fontsize=8)

    fig.suptitle("P3 hover trim and civil cargo-release mass step")
    fig.savefig(out_path, dpi=140)
    plt.close(fig)


def _plot_transition(
    result: SimulationResult, target_speed_fn: Callable[[float], float], out_path: Path
) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(12, 8), constrained_layout=True)
    t = result.time_s
    axes[0, 0].plot(t, result.altitude_m, color="tab:blue")
    axes[0, 0].axhline(60.0, color="0.4", linestyle="--", linewidth=1.0, label="target 60 m")
    axes[0, 0].set_title("Altitude")
    axes[0, 0].set_xlabel("time [s]")
    axes[0, 0].set_ylabel("altitude [m]")
    axes[0, 0].grid(True, alpha=0.3)
    axes[0, 0].legend(fontsize=8)

    target_speed = np.array([float(target_speed_fn(time_s)) for time_s in t])
    axes[0, 1].plot(t, result.forward_speed_mps, label="actual u", color="tab:green")
    axes[0, 1].plot(t, target_speed, label="target u", color="0.4", linestyle="--")
    axes[0, 1].set_title("Forward speed")
    axes[0, 1].set_xlabel("time [s]")
    axes[0, 1].set_ylabel("u [m/s]")
    axes[0, 1].grid(True, alpha=0.3)
    axes[0, 1].legend(fontsize=8)

    axes[1, 0].plot(t, result.eta, label="wing blend eta", color="tab:orange")
    axes[1, 0].set_ylim(-0.05, 1.05)
    axes[1, 0].set_title("Hover-to-wing blend")
    axes[1, 0].set_xlabel("time [s]")
    axes[1, 0].set_ylabel("eta")
    axes[1, 0].grid(True, alpha=0.3)
    axes[1, 0].legend(fontsize=8)

    axes[1, 1].plot(t, result.thrust_vtol_n, label="VTOL thrust", color="tab:red")
    axes[1, 1].plot(t, result.thrust_forward_n, label="forward thrust", color="tab:cyan")
    axes[1, 1].set_title("Thrust split")
    axes[1, 1].set_xlabel("time [s]")
    axes[1, 1].set_ylabel("force [N]")
    axes[1, 1].grid(True, alpha=0.3)
    axes[1, 1].legend(fontsize=8)

    fig.suptitle("P3 transition: hover -> wing-borne at 22 m/s and 60 m")
    fig.savefig(out_path, dpi=140)
    plt.close(fig)


def _plot_trim_sweep(params: VehicleParams, out_path: Path) -> None:
    speeds = np.linspace(12.0, 34.0, 45)
    trims = [wing_trim(params, airspeed_mps=float(speed), altitude_m=60.0) for speed in speeds]
    required_thrust = [trim.required_forward_thrust_n for trim in trims]
    alpha = [trim.alpha_deg for trim in trims]
    ld = [trim.lift_to_drag for trim in trims]
    fig, axes = plt.subplots(1, 3, figsize=(14, 4.2), constrained_layout=True)
    axes[0].plot(speeds, required_thrust, color="tab:red")
    axes[0].set_title("Wing-borne trim thrust")
    axes[0].set_xlabel("airspeed [m/s]")
    axes[0].set_ylabel("required thrust [N]")
    axes[0].grid(True, alpha=0.3)
    axes[1].plot(speeds, alpha, color="tab:blue")
    axes[1].set_title("Wing-borne trim alpha")
    axes[1].set_xlabel("airspeed [m/s]")
    axes[1].set_ylabel("alpha [deg]")
    axes[1].grid(True, alpha=0.3)
    axes[2].plot(speeds, ld, color="tab:green")
    axes[2].set_title("Wing-borne trim L/D")
    axes[2].set_xlabel("airspeed [m/s]")
    axes[2].set_ylabel("L/D")
    axes[2].grid(True, alpha=0.3)
    fig.suptitle("P3 simplified wing trim sweep at 60 m (105 kg)")
    fig.savefig(out_path, dpi=140)
    plt.close(fig)


def _plot_release_gate(matrix: list[dict[str, Any]], threshold: float, out_path: Path) -> None:
    labels = [str(row["case_id"]) for row in matrix]
    confidence = [float(row["friendly_confidence"]) for row in matrix]
    allowed = [bool(row["allow_release"]) for row in matrix]
    colors = ["tab:green" if flag else "tab:red" for flag in allowed]
    fig, ax = plt.subplots(figsize=(11, 10), constrained_layout=True)
    y_positions = np.arange(len(labels))
    ax.barh(y_positions, confidence, color=colors, alpha=0.85)
    ax.axvline(
        threshold,
        color="black",
        linestyle="--",
        linewidth=1.2,
        label=f"confidence threshold = {threshold:.2f}",
    )
    ax.set_yticks(y_positions)
    ax.set_yticklabels(labels, fontsize=8)
    ax.set_xlim(0.0, 1.05)
    ax.set_xlabel("friendly drop-zone confidence")
    ax.set_title("P3 friendly-zone / cargo-release gate scenario matrix (green = release allowed)")
    ax.grid(True, axis="x", alpha=0.3)
    ax.legend(fontsize=8)
    fig.savefig(out_path, dpi=140)
    plt.close(fig)


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    params = VehicleParams()
    envelope = ReleaseEnvelope()

    htrim = hover_trim(params)
    wtrim = wing_trim(params, airspeed_mps=22.0, altitude_m=60.0)

    hover_result = simulate(params, duration_s=30.0, dt_s=0.01)
    hover_metrics = scenario_metrics(hover_result, target_altitude_m=50.0)

    release_result = simulate(
        params,
        duration_s=30.0,
        dt_s=0.01,
        release_time_s=10.0,
        release_mass_kg=params.cargo_mass_kg,
    )
    release_metrics = scenario_metrics(release_result, target_altitude_m=50.0)

    def eta_schedule(time_s: float) -> float:
        return float(np.clip((time_s - 12.0) / 10.0, 0.0, 1.0))

    def target_speed_schedule(time_s: float) -> float:
        return float(np.clip((time_s - 3.0) * (22.0 / 12.0), 0.0, 22.0))

    transition_result = simulate(
        params,
        duration_s=45.0,
        dt_s=0.01,
        eta_schedule=eta_schedule,
        target_speed_schedule=target_speed_schedule,
        target_altitude_schedule=lambda _t: 60.0,
        initial_altitude_m=60.0,
    )
    transition_metrics = scenario_metrics(transition_result, target_altitude_m=60.0)

    wind = WindEnvironment(
        base_wind_ned_mps=(4.0, 0.0, 0.0), gust_amplitude_mps=1.0, gust_frequency_hz=0.2
    )
    wind_release_result = simulate(
        params,
        duration_s=30.0,
        dt_s=0.01,
        wind=wind,
        release_time_s=10.0,
        release_mass_kg=params.cargo_mass_kg,
    )
    wind_release_metrics = scenario_metrics(wind_release_result, target_altitude_m=50.0)

    cases = _build_release_cases(envelope)
    matrix: list[dict[str, Any]] = []
    for case_id, description, inputs in cases:
        decision = evaluate_release_request(inputs, envelope)
        matrix.append(
            {
                "case_id": case_id,
                "description": description,
                "allow_release": decision.allow_release,
                "friendly_confidence": decision.zone.friendly_confidence,
                "zone_is_friendly": decision.zone.is_friendly,
                "reasons": list(decision.reasons),
            }
        )
    non_nominal_allowed = [
        row["case_id"] for row in matrix if row["case_id"] != "nominal" and row["allow_release"]
    ]
    if non_nominal_allowed:
        raise RuntimeError(f"Fail-open release gate detected for: {non_nominal_allowed}")
    if not matrix[0]["allow_release"]:
        raise RuntimeError("Nominal release case was unexpectedly inhibited")

    sequence = _run_state_machine(envelope)

    csv_path = OUT_DIR / "p3_release_gate_matrix.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "case_id",
                "description",
                "allow_release",
                "friendly_confidence",
                "zone_is_friendly",
                "reasons",
            ],
        )
        writer.writeheader()
        for row in matrix:
            writer.writerow({**row, "reasons": "; ".join(str(reason) for reason in row["reasons"])})

    _plot_hover_release(hover_result, release_result, OUT_DIR / "p3_hover_release.png")
    _plot_transition(transition_result, target_speed_schedule, OUT_DIR / "p3_transition.png")
    _plot_trim_sweep(params, OUT_DIR / "p3_aero_trim_sweep.png")
    _plot_release_gate(matrix, envelope.min_friendly_confidence, OUT_DIR / "p3_release_gate.png")

    summary: dict[str, Any] = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "python_version": sys.version.split()[0],
        "platform": platform.platform(),
        "numpy_version": np.__version__,
        "parameters": asdict(params),
        "release_envelope": asdict(envelope),
        "hover_trim": asdict(htrim),
        "wing_trim_22_mps_60m": asdict(wtrim),
        "scenarios": {
            "hover_hold": hover_metrics.as_dict(),
            "hover_cargo_release_10kg": release_metrics.as_dict(),
            "transition_to_wing": transition_metrics.as_dict(),
            "hover_release_wind_gust": wind_release_metrics.as_dict(),
        },
        "release_gate_matrix": matrix,
        "state_machine_sequence": sequence,
        "all_non_nominal_release_cases_inhibited": len(non_nominal_allowed) == 0,
        "notes": [
            "P3 reference model uses virtual body moments; control-surface allocation is deferred to P6.",
            "Trim and simulation values are engineering baseline results, not certified aircraft data.",
            "Simulink model generation/execution requires MATLAB+Simulink and is tracked separately.",
        ],
    }
    (OUT_DIR / "p3_summary.json").write_text(
        json.dumps(summary, indent=2, default=str) + "\n", encoding="utf-8"
    )

    lines: list[str] = []
    lines.append("# P3 — Flight Dynamics, Trim, and Civil Cargo-Release Evidence\n")
    lines.append(f"- Generated (UTC): `{summary['generated_at_utc']}`")
    lines.append(
        f"- Python: `{summary['python_version']}`, NumPy: `{summary['numpy_version']}`, platform: `{summary['platform']}`"
    )
    lines.append("- Reference model: `03-flight-dynamics-and-aerodynamics/src/hybrid_vtol`")
    lines.append(
        "- Parameters: 105 kg MTOW (95 kg empty + 10 kg relief cargo), wing area 4.0 m², span 7.0 m; see JSON for full set.\n"
    )

    lines.append("## 1. Trim results\n")
    lines.append(
        "| Trim | Mass [kg] | Speed [m/s] | Lift/Thrust | Drag [N] | L/D | alpha [deg] | Elevator trim [deg] |"
    )
    lines.append("| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    lines.append(
        f"| Hover VTOL | {htrim.mass_kg:.2f} | 0.0 | VTOL thrust {htrim.vtol_thrust_n:.2f} N | 0.00 | n/a | 0.00 | 0.00 |"
    )
    lines.append(
        f"| Wing-borne | {params.total_mass_kg:.2f} | {wtrim.airspeed_mps:.1f} | Lift {wtrim.lift_n:.2f} N | {wtrim.drag_n:.2f} | {wtrim.lift_to_drag:.2f} | {wtrim.alpha_deg:.3f} | {wtrim.elevator_trim_deg:.3f} |"
    )
    lines.append("")
    lines.append(
        f"Hover thrust margin: **{htrim.thrust_margin_n:.2f} N**; hover thrust fraction: **{htrim.thrust_fraction:.4f}** of max VTOL thrust.\n"
    )

    lines.append("## 2. Simulation scenarios\n")
    lines.append(
        "| Scenario | Duration [s] | Final altitude [m] | Max altitude deviation [m] | Final forward speed [m/s] | Max abs pitch [deg] | Post-release max altitude deviation [m] | Final mass [kg] |"
    )
    lines.append("| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    scenario_rows = [
        ("Hover hold (50 m)", hover_metrics),
        ("Hover + 10 kg cargo release @ 10 s", release_metrics),
        ("Hover + release with 4 m/s wind + gust", wind_release_metrics),
        ("Transition hover -> wing (22 m/s, 60 m)", transition_metrics),
    ]
    for name, metric in scenario_rows:
        post = (
            "n/a"
            if metric.post_release_max_altitude_deviation_m is None
            else f"{metric.post_release_max_altitude_deviation_m:.4f}"
        )
        lines.append(
            f"| {name} | {metric.duration_s:.1f} | {metric.final_altitude_m:.3f} | {metric.max_altitude_deviation_from_target_m:.4f} | {metric.final_forward_speed_mps:.3f} | {metric.max_abs_pitch_deg:.3f} | {post} | {metric.final_mass_kg:.2f} |"
        )
    lines.append("")
    if (
        release_metrics.post_release_max_altitude_deviation_m is not None
        and release_metrics.post_release_final_altitude_deviation_m is not None
    ):
        lines.append(
            f"Cargo-release transient (no wind): peak altitude deviation after release **{release_metrics.post_release_max_altitude_deviation_m:.4f} m**, "
            f"final offset **{release_metrics.post_release_final_altitude_deviation_m:.6f} m**; mass steps from 105.0 kg to 95.0 kg at t = 10.0 s.\n"
        )
    if wind_release_metrics.post_release_max_altitude_deviation_m is not None:
        lines.append(
            f"Wind/gust release: peak altitude deviation from target **{wind_release_metrics.max_altitude_deviation_from_target_m:.4f} m**, "
            f"horizontal drift **{wind_release_metrics.horizontal_drift_m:.3f} m** (uncontrolled horizontal position; the P3 controller holds altitude/attitude).\n"
        )

    lines.append("![Hover and cargo release](p3_hover_release.png)\n")
    lines.append("![Hover-to-wing transition](p3_transition.png)\n")
    lines.append("![Wing trim sweep](p3_aero_trim_sweep.png)\n")

    lines.append("## 3. Friendly drop-zone and release-gate scenario matrix\n")
    lines.append(
        f"Cases: **{len(matrix)}**; nominal allowed: **{matrix[0]['allow_release']}**; non-nominal cases allowed: **{len(non_nominal_allowed)}** (must be 0).\n"
    )
    lines.append(
        "| Case | Release allowed | Friendly confidence | Zone friendly | Inhibit/failure reasons | Description |"
    )
    lines.append("| :--- | :---: | ---: | :---: | :--- | :--- |")
    for row in matrix:
        reasons = ", ".join(str(reason) for reason in row["reasons"]) if row["reasons"] else "—"
        lines.append(
            f"| `{row['case_id']}` | {'YES' if row['allow_release'] else 'NO'} | {float(row['friendly_confidence']):.3f} | {row['zone_is_friendly']} | {reasons} | {row['description']} |"
        )
    lines.append("")
    lines.append(
        "Note: `operator_zone_confirmed` and `hitl_approval_*` are independent mandatory guards. A high weighted confidence never overrides a failed mandatory cue.\n"
    )
    lines.append("![Release gate matrix](p3_release_gate.png)\n")

    lines.append("## 4. Cargo-release state-machine sequence\n")
    lines.append("| Step | Event | State | Allow release | Command | Release count | Reasons |")
    lines.append("| ---: | :--- | :--- | :---: | :--- | ---: | :--- |")
    for row in sequence:
        reasons = ", ".join(str(reason) for reason in row["reasons"]) if row["reasons"] else "—"
        lines.append(
            f"| {row['step']} | {row['label']} | `{row['state']}` | {row['allow_release']} | `{row['command']}` | {row['release_count']} | {reasons} |"
        )
    lines.append("")

    lines.append("## 5. Model equations and limitations\n")
    lines.append(
        "The Python reference model integrates nonlinear 6-DOF rigid-body equations in body axes with RK4 (`dt = 0.01 s`):"
    )
    lines.append("")
    lines.append("- `m (v̇_b + ω × v_b) = F_aero + F_prop + R_bnᵀ [0, 0, m g]ᵀ`")
    lines.append("- `I ω̇ + ω × (I ω) = M_aero + M_virtual` with inertia scaled by current mass")
    lines.append(
        "- Euler-angle kinematics for `φ, θ, ψ` and NED position kinematics `ṗ_ned = R_bn v_b`"
    )
    lines.append(
        "- Exponential density model, deterministic base wind + gust, blended wing `eta ∈ [0, 1]`"
    )
    lines.append(
        "- First-order thrust lag (`τ = 0.25 s`) and virtual body moments with PID-style altitude/speed/attitude control"
    )
    lines.append("")
    lines.append("Limitations / deferred work:")
    lines.append("")
    lines.append(
        "- Aerodynamic build-up is a first-order baseline, not a validated wind-tunnel model; no rotor dynamics, tilt actuation, structural flexibility, or detailed propulsion maps yet."
    )
    lines.append(
        "- Control-surface allocation is deferred to P6; P3 uses virtual body moments while surface deflections remain zero."
    )
    lines.append(
        "- Horizontal position is uncontrolled in hover wind; this is a P3 baseline limitation, not an operational navigation claim."
    )
    lines.append("- No real flight, HIL, Iron Bird, or certification claim is made.")
    lines.append("")

    (OUT_DIR / "p3_results.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote P3 evidence to {OUT_DIR}")
    print(f"scenario matrix: {len(matrix)} cases; non-nominal allowed: {len(non_nominal_allowed)}")
    print(
        f"release transient: peak altitude deviation {release_metrics.post_release_max_altitude_deviation_m} m"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
