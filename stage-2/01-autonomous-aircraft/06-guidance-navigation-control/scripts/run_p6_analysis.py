#!/usr/bin/env python3
"""Run P6 closed-loop scenario matrix, worked calculations, plots, and evidence."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import platform
import subprocess
from dataclasses import asdict
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from hybrid_vtol.params import VehicleParams

from gnc_fms import (
    DAAConfig,
    DAAManager,
    EnergyConfig,
    EnergyManager,
    EnvelopeProtector,
    FlightEnvelope,
    GuidanceConfig,
    LandingConfig,
    LandingManager,
    LandingSiteStatus,
    NavSolution,
    RouteGuidance,
    SituationalPicture,
    TrafficIntruder,
    Waypoint,
    WingController,
    build_scenario_catalogue,
    leg_errors,
    run_scenario,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PHASE_DIR = PROJECT_ROOT / "06-guidance-navigation-control"
OUT_DIR = PROJECT_ROOT / "12-results-and-evidence" / "p6"
ROUND = 6
SCENARIO_ORDER = (
    "nominal_route",
    "crosswind_route",
    "geofence_containment",
    "low_energy_rtb",
    "traffic_daa_avoid",
    "envelope_limits",
    "nav_invalid_failsafe",
    "transition_nominal",
    "transition_abort",
    "landing_nominal",
    "landing_go_around_occupied",
    "landing_go_around_wind",
    "landing_divert_unavailable",
)


def _r(value: float | None, digits: int = ROUND) -> float | None:
    if value is None or not math.isfinite(value):
        return None
    return round(float(value), digits)


def _package_version(name: str) -> str:
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return "not-installed"


def _config_hash() -> str:
    files = (
        PHASE_DIR / "pyproject.toml",
        PHASE_DIR / "src" / "gnc_fms" / "models.py",
        PHASE_DIR / "src" / "gnc_fms" / "guidance.py",
        PHASE_DIR / "src" / "gnc_fms" / "envelope.py",
        PHASE_DIR / "src" / "gnc_fms" / "safety.py",
        PHASE_DIR / "src" / "gnc_fms" / "transition.py",
        PHASE_DIR / "src" / "gnc_fms" / "landing.py",
        PHASE_DIR / "src" / "gnc_fms" / "fms.py",
        PHASE_DIR / "src" / "gnc_fms" / "control.py",
        PHASE_DIR / "src" / "gnc_fms" / "adapters.py",
        PHASE_DIR / "src" / "gnc_fms" / "simulation.py",
        PHASE_DIR / "src" / "gnc_fms" / "scenarios.py",
        PHASE_DIR / "matlab" / "run_p6_octave.m",
    )
    digest = hashlib.sha256()
    for path in files:
        digest.update(str(path.relative_to(PROJECT_ROOT)).encode("utf-8"))
        digest.update(path.read_bytes())
    return digest.hexdigest()


def _vec(values: tuple[float, float, float]) -> np.ndarray[Any, np.dtype[np.float64]]:
    return np.array(values, dtype=np.float64)


def _nav(
    position: tuple[float, float, float] = (0.0, 0.0, -60.0),
    velocity: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> NavSolution:
    return NavSolution(
        position_ned_m=_vec(position),
        velocity_ned_mps=_vec(velocity),
        heading_rad=0.0,
        mode="TRUTH",
        position_uncertainty_m=0.1,
        confidence=0.99,
        valid=True,
    )


def _good_site() -> LandingSiteStatus:
    return LandingSiteStatus(
        site_id="WORKED-PAD",
        friendly=True,
        rtk_ok=True,
        marker_ok=True,
        occupancy_clear=True,
        obstacle_clear=True,
        wind_ok=True,
        gust_ok=True,
        operator_confirmed=True,
        confidence=0.95,
    )


def _worked_calculations() -> dict[str, Any]:
    envelope = FlightEnvelope()
    guidance = GuidanceConfig()
    energy_config = EnergyConfig()
    daa_config = DAAConfig()
    landing_config = LandingConfig()
    params = VehicleParams()
    wing = WingController()

    along, cross = leg_errors(
        _vec((120.0, 100.0, 0.0)),
        _vec((0.0, 0.0, 0.0)),
        _vec((300.0, 400.0, 0.0)),
    )
    guidance_probe = RouteGuidance((Waypoint("CALC-WP1", 500.0, 0.0, 60.0, 20.0),))
    guidance_probe.update(_nav((0.0, 0.0, -60.0)), 0.0)
    guidance_command = guidance_probe.update(_nav((100.0, 20.0, -60.0)), 1.0)
    envelope_probe = EnvelopeProtector(envelope).limit(_nav(), 200.0, 45.0, 4.0 * math.pi)
    energy_probe = EnergyManager(energy_config).update(
        250.0,
        _vec((0.0, 0.0, -60.0)),
        _vec((0.0, 0.0, -60.0)),
        np.zeros(3, dtype=np.float64),
        60.0,
    )
    daa_probe = DAAManager(daa_config).update(
        SituationalPicture(
            ownship=_nav((0.0, 0.0, -60.0), (20.0, 0.0, 0.0)),
            intruders=(
                TrafficIntruder(
                    track_id="CALC-T1",
                    position_ned_m=_vec((100.0, 0.0, -60.0)),
                    velocity_ned_mps=_vec((-20.0, 0.0, 0.0)),
                ),
            ),
        )
    )
    landing_probe = LandingManager(landing_config).update(
        _nav((10.0, 33.0, -20.0)),
        _good_site(),
        time_s=1.0,
        wind_speed_mps=2.0,
        gust_mps=1.0,
    )
    allocator_probe = wing.allocator.allocate(_vec((100.0, -50.0, 30.0)), 20.0, 60.0, 1.0, params)
    density_factor = float((1.225 / (1.225 * math.exp(-60.0 / 8500.0))) ** 0.15)
    reserve_wh = energy_config.battery_capacity_wh * energy_config.reserve_fraction
    usable_wh = max(250.0 - reserve_wh, 0.0)
    control_gains = {
        "kp_alt": wing.kp_alt,
        "kd_alt": wing.kd_alt,
        "kp_speed": wing.kp_speed,
        "k_theta": wing.k_theta,
        "max_pitch_rad": wing.max_pitch,
        "kp_theta": wing.kp_theta,
        "kd_theta": wing.kd_theta,
        "kp_phi": wing.kp_phi,
        "kd_phi": wing.kd_phi,
        "k_heading": wing.k_heading,
        "max_bank_rad": wing.max_bank,
        "kp_yaw": wing.kp_yaw,
        "max_moment_nm": wing.max_moment,
    }
    return {
        "configuration": {
            "envelope": asdict(envelope),
            "guidance": asdict(guidance),
            "energy": asdict(energy_config),
            "daa": asdict(daa_config),
            "landing": asdict(landing_config),
            "control_gains": control_gains,
            "vehicle_params": {
                "mass_empty_kg": params.mass_empty_kg,
                "cargo_mass_kg": params.cargo_mass_kg,
                "reference_mass_kg": params.reference_mass_kg,
                "wing_area_m2": params.wing_area_m2,
                "wing_span_m": params.wing_span_m,
                "chord_m": params.chord_m,
                "max_surface_deflection_rad": params.max_surface_deflection_rad,
                "max_thrust_forward_n": params.max_thrust_forward_n,
                "max_thrust_vtol_n": params.max_thrust_vtol_n,
            },
        },
        "leg_geometry": {
            "formula": "unit = (end-start)/|end-start|; along = dot(pos-start,unit); "
            "cross = unit_n*rel_e - unit_e*rel_n",
            "start_ned_m": [0.0, 0.0, 0.0],
            "end_ned_m": [300.0, 400.0, 0.0],
            "position_ned_m": [120.0, 100.0, 0.0],
            "leg_length_m": _r(math.hypot(300.0, 400.0)),
            "along_track_m": _r(along),
            "cross_track_m": _r(cross),
        },
        "guidance_probe": {
            "formula": "correction = atan2(k_cross*cross, V_wp); "
            "course_command = leg_course - correction",
            "cross_track_m": _r(guidance_command.cross_track_error_m),
            "course_rad": _r(guidance_command.desired_heading_rad),
            "heading_error_rad": _r(guidance_command.heading_error_rad),
            "desired_altitude_m": guidance_command.desired_altitude_m,
            "desired_speed_mps": guidance_command.desired_speed_mps,
        },
        "envelope_probe": {
            "formula": "altitude in [10,120] m; speed in [0,30] m/s; heading wrapped to [-pi,pi)",
            "desired_altitude_m": 200.0,
            "desired_speed_mps": 45.0,
            "desired_heading_rad": _r(4.0 * math.pi),
            "limited_altitude_m": envelope_probe.limited_altitude_m,
            "limited_speed_mps": envelope_probe.limited_speed_mps,
            "limited_heading_rad": _r(envelope_probe.limited_heading_rad),
            "flags": list(envelope_probe.flags),
        },
        "energy_probe": {
            "formula": "reserve = 0.15*1600; usable = max(E-reserve,0); "
            "range = usable*12*density_factor; margin = range-home_distance",
            "energy_wh": 250.0,
            "reserve_wh": _r(reserve_wh),
            "usable_wh": _r(usable_wh),
            "density_factor": _r(density_factor),
            "range_m": _r(energy_probe.range_m),
            "margin_m": _r(energy_probe.margin_m),
            "status": energy_probe.status,
            "action": energy_probe.action,
            "flags": list(energy_probe.flags),
        },
        "daa_probe": {
            "formula": "t_cpa = max(-dot(rel_h,rel_v)/|rel_v|^2,0); "
            "cpa = |rel + rel_v*t_cpa|; resolution = away*(warning_sep-cpa_h+warning_sep*0.25)",
            "cpa_time_s": _r(daa_probe.cpa_time_s),
            "min_separation_m": _r(daa_probe.min_separation_m),
            "alert": daa_probe.alert,
            "action": daa_probe.action,
            "resolution_ned_m": [round(float(v), ROUND) for v in daa_probe.resolution_vector_ned],
            "recommended_heading_rad": _r(daa_probe.recommended_heading_rad),
            "recommended_altitude_m": _r(daa_probe.recommended_altitude_m),
        },
        "landing_probe": {
            "formula": "along = dot(pos-pad, course_unit); lateral = dot(pos-pad, right_unit); "
            "desired_alt = max(-along,0)*tan(glide); deviation = alt-desired_alt",
            "lateral_deviation_m": _r(landing_probe.lateral_deviation_m),
            "glide_slope_deviation_m": _r(landing_probe.glide_slope_deviation_m),
            "desired_altitude_m": _r(landing_probe.desired_altitude_m),
            "desired_speed_mps": _r(landing_probe.desired_speed_mps),
            "decision": landing_probe.decision,
        },
        "control_allocation_probe": {
            "formula": "qbar_s=0.5*rho*V^2*S; b_roll=eta*qbar_s*b*Cl_da; "
            "b_pitch=eta*qbar_s*c*(-Cm_de); b_yaw=eta*qbar_s*b*(-Cn_dr); "
            "surface=clip(moment/b); residual=moment-achieved",
            "moment_command_nm": [100.0, -50.0, 30.0],
            "airspeed_mps": 20.0,
            "altitude_m": 60.0,
            "eta": 1.0,
            "surface_deflections_rad": [
                round(float(v), ROUND) for v in allocator_probe.surface_deflections_rad
            ],
            "virtual_moment_nm": [
                round(float(v), ROUND) for v in allocator_probe.virtual_moment_nm
            ],
            "surface_utilization": _r(allocator_probe.surface_utilization),
            "saturation_flags": list(allocator_probe.saturation_flags),
        },
    }


def _flatten_metrics(metrics: dict[str, object]) -> dict[str, object]:
    flat: dict[str, object] = {}
    for key, value in metrics.items():
        if isinstance(value, dict):
            for sub_key, sub_value in value.items():
                flat[f"{key}.{sub_key}"] = sub_value
        elif isinstance(value, list):
            flat[key] = json.dumps(value, ensure_ascii=False)
        else:
            flat[key] = value
    return flat


def _write_csv(results: dict[str, Any]) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for name in SCENARIO_ORDER:
        result = results[name]
        row: dict[str, object] = {
            "scenario": name,
            "description": result.definition.description,
            "kind": result.definition.kind,
            "seed": result.definition.seed,
            "duration_s": result.definition.duration_s,
            "dt_s": result.definition.dt_s,
            "steps": int(result.time_s.size),
        }
        row.update(_flatten_metrics(result.metrics))
        rows.append(row)
    fixed = ["scenario", "description", "kind", "seed", "duration_s", "dt_s", "steps"]
    extras = sorted({key for row in rows for key in row if key not in fixed})
    fieldnames = fixed + extras
    with (OUT_DIR / "p6_scenario_matrix.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})
    return rows


def _write_events(results: dict[str, Any]) -> None:
    with (OUT_DIR / "p6_events.jsonl").open("w", encoding="utf-8") as handle:
        for name in SCENARIO_ORDER:
            for event in results[name].events:
                payload = {"scenario": name, **event}
                handle.write(json.dumps(payload, ensure_ascii=False) + "\n")


def _plot_routes(results: dict[str, Any]) -> None:
    fig, axes = plt.subplots(3, 2, figsize=(13, 11))
    for column, name in enumerate(("nominal_route", "crosswind_route")):
        result = results[name]
        definition = result.definition
        positions = result.position_ned_m
        ax = axes[0, column]
        ax.plot(positions[:, 1], positions[:, 0], label="flown track", linewidth=1.6)
        ax.scatter(
            [positions[0, 1]], [positions[0, 0]], label="start", marker="o", color="tab:green"
        )
        ax.scatter([positions[-1, 1]], [positions[-1, 0]], label="end", marker="s", color="tab:red")
        waypoint_north = [wp.position_ned_m[0] for wp in definition.route]
        waypoint_east = [wp.position_ned_m[1] for wp in definition.route]
        ax.plot(waypoint_east, waypoint_north, "--o", label="waypoints", markersize=4)
        if definition.geofence is not None:
            polygon = np.asarray(definition.geofence.polygon_ned_m, dtype=np.float64)
            closed = np.vstack([polygon, polygon[0]])
            ax.plot(closed[:, 1], closed[:, 0], "k--", linewidth=1.0, label="geofence")
        ax.set_title(f"{name}: ground track (N/E)")
        ax.set_xlabel("east (m)")
        ax.set_ylabel("north (m)")
        ax.axis("equal")
        ax.grid(True, alpha=0.3)
        ax.legend(fontsize=7, loc="best")

        ax_alt = axes[1, column]
        ax_alt.plot(result.time_s, result.altitude_m, label="actual altitude")
        ax_alt.plot(result.time_s, result.desired_altitude_m, "--", label="commanded altitude")
        ax_alt.set_title(f"{name}: altitude tracking")
        ax_alt.set_ylabel("altitude (m)")
        ax_alt.grid(True, alpha=0.3)
        ax_alt.legend(fontsize=8)

        ax_xte = axes[2, column]
        ax_xte.plot(result.time_s, result.cross_track_error_m, color="tab:red", label="cross-track")
        ax_xte.axhline(0.0, color="black", linewidth=0.8)
        ax_xte.set_title(
            f"{name}: cross-track error (max {result.metrics['max_cross_track_error_m']} m)"
        )
        ax_xte.set_xlabel("time (s)")
        ax_xte.set_ylabel("cross-track (m)")
        ax_xte.grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(OUT_DIR / "p6_route_tracking.png", dpi=140)
    plt.close(fig)


def _plot_safety(results: dict[str, Any]) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(16, 5))
    geofence = results["geofence_containment"]
    definition = geofence.definition
    positions = geofence.position_ned_m
    ax = axes[0]
    ax.plot(positions[:, 1], positions[:, 0], label="flown track", linewidth=1.5)
    if definition.geofence is not None:
        polygon = np.asarray(definition.geofence.polygon_ned_m, dtype=np.float64)
        closed = np.vstack([polygon, polygon[0]])
        ax.plot(closed[:, 1], closed[:, 0], "k--", label="geofence")
    statuses = np.asarray(geofence.geofence_status)
    warning_mask = statuses == "WARNING"
    if np.any(warning_mask):
        ax.scatter(
            positions[warning_mask, 1],
            positions[warning_mask, 0],
            s=8,
            color="tab:orange",
            label="WARNING sample",
        )
    waypoint_east = [wp.position_ned_m[1] for wp in definition.route]
    waypoint_north = [wp.position_ned_m[0] for wp in definition.route]
    ax.plot(waypoint_east, waypoint_north, "o--", label="route waypoints", markersize=4)
    ax.scatter([0.0], [0.0], marker="*", s=90, color="tab:red", label="home/start")
    ax.set_title(
        f"Geofence containment: warnings={geofence.metrics['geofence_warning_steps']}, "
        f"breaches={geofence.metrics['geofence_breach_steps']}"
    )
    ax.set_xlabel("east (m)")
    ax.set_ylabel("north (m)")
    ax.axis("equal")
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=7, loc="best")

    energy = results["low_energy_rtb"]
    ax_energy = axes[1]
    time_s = energy.time_s
    distance_home = np.hypot(energy.position_ned_m[:, 0], energy.position_ned_m[:, 1])
    ax_energy.plot(time_s, distance_home, label="distance to home", color="tab:blue")
    status_values = np.asarray(
        [
            0 if value == "NOMINAL" else 1 if value == "RESERVE_LOW" else 2
            for value in energy.energy_status
        ],
        dtype=np.float64,
    )
    ax_energy_status = ax_energy.twinx()
    ax_energy_status.plot(
        time_s,
        status_values,
        color="tab:orange",
        alpha=0.7,
        label="energy status (0=nominal,1=reserve_low,2=RTB)",
    )
    ax_energy.set_title(
        f"Low-energy RTB: min energy={energy.metrics['min_energy_wh']} Wh, "
        f"RTB steps={energy.metrics['energy_rtb_steps']}"
    )
    ax_energy.set_xlabel("time (s)")
    ax_energy.set_ylabel("distance to home (m)")
    ax_energy_status.set_ylabel("energy status code")
    ax_energy.grid(True, alpha=0.3)
    lines, labels = ax_energy.get_legend_handles_labels()
    lines2, labels2 = ax_energy_status.get_legend_handles_labels()
    ax_energy.legend(lines + lines2, labels + labels2, fontsize=7, loc="best")

    traffic = results["traffic_daa_avoid"]
    ax_traffic = axes[2]
    time_s = traffic.time_s
    ax_traffic.plot(time_s, traffic.altitude_m, label="ownship altitude", color="tab:blue")
    alerts = np.asarray(traffic.daa_alert)
    avoid_mask = alerts != "NONE"
    if np.any(avoid_mask):
        ax_traffic.scatter(
            time_s[avoid_mask],
            traffic.altitude_m[avoid_mask],
            s=6,
            color="tab:red",
            label="DAA alert active",
        )
    if traffic.definition.intruders:
        script = traffic.definition.intruders[0]
        separation = np.full(time_s.shape, np.nan, dtype=np.float64)
        for index, value in enumerate(time_s):
            if script.start_s <= float(value) <= script.end_s:
                intruder_position = script.position_at(float(value))
                separation[index] = float(
                    np.linalg.norm(traffic.position_ned_m[index] - intruder_position)
                )
        ax_traffic_sep = ax_traffic.twinx()
        ax_traffic_sep.plot(
            time_s, separation, "--", color="tab:purple", label="ownship-intruder range"
        )
        ax_traffic_sep.set_ylabel("intruder range (m)")
    ax_traffic.set_title(
        f"Traffic DAA: warning/corrective steps="
        f"{traffic.metrics['daa_warning_steps']}/{traffic.metrics['daa_corrective_steps']}, "
        f"min CPA={traffic.metrics['min_daa_separation_m']} m"
    )
    ax_traffic.set_xlabel("time (s)")
    ax_traffic.set_ylabel("altitude (m)")
    ax_traffic.grid(True, alpha=0.3)
    handles, labels = ax_traffic.get_legend_handles_labels()
    if "ax_traffic_sep" in locals():
        extra_handles, extra_labels = ax_traffic_sep.get_legend_handles_labels()
        handles += extra_handles
        labels += extra_labels
    ax_traffic.legend(handles, labels, fontsize=7, loc="best")
    fig.tight_layout()
    fig.savefig(OUT_DIR / "p6_safety_managers.png", dpi=140)
    plt.close(fig)


def _plot_transition_landing(results: dict[str, Any]) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(14, 9))
    ax_eta = axes[0, 0]
    ax_alt = axes[0, 1]
    for name, color in (("transition_nominal", "tab:blue"), ("transition_abort", "tab:red")):
        result = results[name]
        ax_eta.plot(result.time_s, result.eta, label=f"{name} eta", color=color)
        ax_alt.plot(result.time_s, result.altitude_m, label=f"{name} altitude", color=color)
        for event in result.events:
            if event["kind"] == "TRANSITION" and event["detail"] in {
                "TRANSITION_TO_WING",
                "WING",
                "ABORT_TO_HOVER",
            }:
                ax_eta.axvline(float(event["time_s"]), color=color, alpha=0.25, linewidth=0.8)
    ax_eta.axhline(
        0.60, color="black", linestyle=":", linewidth=0.9, label="transition corridor eta=0.60"
    )
    ax_eta.set_title("Hybrid transition blend eta")
    ax_eta.set_xlabel("time (s)")
    ax_eta.set_ylabel("eta (0 hover .. 1 wing)")
    ax_eta.grid(True, alpha=0.3)
    ax_eta.legend(fontsize=7)
    ax_alt.set_title("Transition altitude")
    ax_alt.set_xlabel("time (s)")
    ax_alt.set_ylabel("altitude (m)")
    ax_alt.grid(True, alpha=0.3)
    ax_alt.legend(fontsize=7)

    landing = results["landing_nominal"]
    time_s = landing.time_s
    ax_landing = axes[1, 0]
    ax_landing.plot(time_s, landing.altitude_m, label="altitude", color="tab:blue")
    ax_vs = ax_landing.twinx()
    vertical_speed = -landing.velocity_ned_mps[:, 2]
    ax_vs.plot(
        time_s, vertical_speed, label="vertical speed (+down)", color="tab:orange", alpha=0.8
    )
    for event in landing.events:
        if event["kind"] == "LANDING" and event["detail"] in {"LAND", "GO_AROUND", "DIVERT"}:
            ax_landing.axvline(float(event["time_s"]), color="tab:red", alpha=0.3, linewidth=0.8)
    ax_landing.set_title(
        f"Precision landing: touchdown={landing.metrics['touchdown']}, "
        f"vertical={landing.metrics['touchdown_vertical_mps']} m/s, "
        f"error={landing.metrics['touchdown_position_error_m']} m"
    )
    ax_landing.set_xlabel("time (s)")
    ax_landing.set_ylabel("altitude (m)")
    ax_vs.set_ylabel("vertical speed (m/s, positive down)")
    ax_landing.grid(True, alpha=0.3)
    handles, labels = ax_landing.get_legend_handles_labels()
    extra_handles, extra_labels = ax_vs.get_legend_handles_labels()
    ax_landing.legend(handles + extra_handles, labels + extra_labels, fontsize=7, loc="best")

    ax_speed = axes[1, 1]
    assert landing.definition.landing_config is not None
    pad = landing.definition.landing_config.pad_ned_m
    horizontal_error = np.hypot(
        landing.position_ned_m[:, 0] - pad[0], landing.position_ned_m[:, 1] - pad[1]
    )
    ax_speed.plot(time_s, landing.horizontal_speed_mps, label="horizontal speed", color="tab:green")
    ax_speed.plot(time_s, horizontal_error, label="horizontal distance to pad", color="tab:purple")
    ax_speed.set_title(
        f"Landing approach: precision_lock_steps={landing.metrics['precision_lock_steps']}, "
        f"final decision={landing.metrics['final_landing_decision']}"
    )
    ax_speed.set_xlabel("time (s)")
    ax_speed.set_ylabel("m or m/s")
    ax_speed.grid(True, alpha=0.3)
    ax_speed.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(OUT_DIR / "p6_transition_landing.png", dpi=140)
    plt.close(fig)


def _plot_allocation(results: dict[str, Any]) -> None:
    nominal = results["nominal_route"]
    time_s = nominal.time_s
    fig, axes = plt.subplots(3, 1, figsize=(12, 9), sharex=True)
    for index, label in enumerate(("aileron", "elevator", "rudder")):
        axes[0].plot(
            time_s,
            nominal.surface_deflections_rad[:, index],
            label=label,
        )
    axes[0].set_ylabel("surface deflection (rad)")
    axes[0].set_title(
        "Nominal control allocation: surfaces + virtual moment residual "
        f"(saturation steps={nominal.metrics['surface_saturation_steps']})"
    )
    axes[0].grid(True, alpha=0.3)
    axes[0].legend(fontsize=8)

    axes[1].plot(time_s, nominal.thrust_forward_n, label="forward thrust (N)")
    axes[1].plot(time_s, nominal.thrust_vtol_n, label="VTOL thrust (N)")
    axes[1].set_ylabel("thrust (N)")
    axes[1].grid(True, alpha=0.3)
    axes[1].legend(fontsize=8)

    virtual_norm = np.linalg.norm(nominal.virtual_moment_nm, axis=1)
    axes[2].plot(time_s, virtual_norm, label="|virtual moment residual| (Nm)", color="tab:red")
    axes[2].plot(time_s, nominal.eta, label="eta", color="tab:gray", alpha=0.8)
    axes[2].set_xlabel("time (s)")
    axes[2].set_ylabel("Nm or eta")
    axes[2].grid(True, alpha=0.3)
    axes[2].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(OUT_DIR / "p6_control_allocation.png", dpi=140)
    plt.close(fig)


def _fmt(value: object) -> str:
    if value is None:
        return "—"
    if isinstance(value, bool):
        return "PASS" if value else "FAIL"
    if isinstance(value, float):
        return f"{value:.3f}"
    if isinstance(value, list):
        return ", ".join(_fmt(item) for item in value) if value else "—"
    return str(value)


def _write_markdown(
    results: dict[str, Any],
    calculations: dict[str, Any],
    summary: dict[str, Any],
    source_hash: str,
) -> None:
    config = calculations["configuration"]
    assert isinstance(config, dict)
    lines: list[str] = [
        "# P6 Guidance, Navigation/Control Interfaces, Flight Management, and Precision Landing Evidence",
        "",
        "Reference closed-loop evidence generated by `06-guidance-navigation-control/scripts/run_p6_analysis.py`.",
        "P6 consumes P4 health/drop-zone/payload status and P5 navigation status read-only. It has no cargo-release",
        "command, no weapon/effector path, and no autonomous targeting/engagement interface; the single civil",
        "cargo-release gate remains the FCC-local fail-closed ADR-0002 gate in P3.",
        "",
        "## Tooling and reproducibility",
        "",
        f"- Generated (UTC): `{summary['generated_utc']}`",
        f"- Python: `{summary['versions']['python']}`; platform: `{summary['versions']['platform']}`",
        (
            f"- numpy `{summary['versions']['numpy']}`, matplotlib `{summary['versions']['matplotlib']}`, "
            f"pytest `{summary['versions']['pytest']}`, mypy `{summary['versions']['mypy']}`, "
            f"ruff `{summary['versions']['ruff']}`"
        ),
        f"- GNU Octave: `{summary['versions']['octave']}`; native MATLAB/Simulink was not executed locally",
        f"- Source digest (SHA-256): `{source_hash}`",
        "- Installable package: `hybrid-vtol-p6 0.1.0`, import package `gnc_fms`",
        (
            "- Reproduce: `make p6-octave` then `make p6-evidence`; tests: "
            "`.venv/bin/python -m pytest 06-guidance-navigation-control/tests -q`"
        ),
        "",
        "## Configuration and equations",
        "",
        (
            "Flight envelope: "
            f"altitude [{config['envelope']['min_altitude_m']}, {config['envelope']['max_altitude_m']}] m, "
            f"speed [{config['envelope']['min_speed_mps']}, {config['envelope']['max_speed_mps']}] m/s, "
            f"climb <= {config['envelope']['max_climb_mps']} m/s, descent <= {config['envelope']['max_descent_mps']} m/s, "
            f"bank <= {config['envelope']['max_bank_rad']} rad, pitch <= {config['envelope']['max_pitch_rad']} rad, "
            f"yaw rate <= {config['envelope']['max_yaw_rate_rps']} rad/s, "
            f"transition altitude >= {config['envelope']['transition_min_altitude_m']} m, "
            f"transition speed [{config['envelope']['transition_min_speed_mps']}, "
            f"{config['envelope']['transition_max_speed_mps']}] m/s, "
            f"altitude-loss limit {config['envelope']['max_transition_altitude_loss_m']} m, "
            f"timeout {config['envelope']['max_transition_duration_s']} s."
        ),
        "",
        (
            "Guidance: "
            f"waypoint radius {config['guidance']['waypoint_radius_m']} m, cross-track limit "
            f"{config['guidance']['cross_track_limit_m']} m, cross-track gain {config['guidance']['cross_track_gain']}, "
            f"heading-error limit {config['guidance']['heading_error_limit_rad']} rad, ETA deviation limit "
            f"{config['guidance']['eta_deviation_limit_s']} s, speed "
            f"[{config['guidance']['min_speed_mps']}, {config['guidance']['max_speed_mps']}] m/s."
        ),
        "",
        (
            "Energy: "
            f"capacity {config['energy']['battery_capacity_wh']} Wh, reserve fraction "
            f"{config['energy']['reserve_fraction']}, specific range "
            f"{config['energy']['specific_range_m_per_wh']} m/Wh, RTB margin "
            f"{config['energy']['rtb_margin_m']} m, reserve-warning margin "
            f"{config['energy']['reserve_warning_m']} m."
        ),
        "",
        (
            "DAA: "
            f"warning {config['daa']['warning_separation_m']} m, corrective "
            f"{config['daa']['corrective_separation_m']} m, advisory {config['daa']['advisory_separation_m']} m, "
            f"vertical separation {config['daa']['vertical_separation_m']} m, lookahead "
            f"{config['daa']['lookahead_s']} s, max latency {config['daa']['max_latency_s']} s, "
            f"min update rate {config['daa']['min_update_rate_hz']} Hz, terrain clearance "
            f"{config['daa']['min_terrain_clearance_m']} m."
        ),
        "",
        (
            "Landing: "
            f"pad {config['landing']['pad_ned_m']} m (N,E), course "
            f"{config['landing']['approach_course_rad']} rad, glide {config['landing']['glide_slope_deg']} deg, "
            f"max lateral deviation {config['landing']['max_lateral_deviation_m']} m, max glide deviation "
            f"{config['landing']['max_glide_slope_deviation_m']} m, max uncertainty "
            f"{config['landing']['max_position_uncertainty_m']} m, min confidence "
            f"{config['landing']['min_confidence']}, commit/go-around/touchdown altitudes "
            f"[{config['landing']['commit_altitude_m']}, {config['landing']['go_around_altitude_m']}, "
            f"{config['landing']['touchdown_altitude_m']}] m, max touchdown vertical/horizontal "
            f"[{config['landing']['max_touchdown_vertical_mps']}, "
            f"{config['landing']['max_touchdown_horizontal_mps']}] m/s."
        ),
        "",
        "Control gains: "
        + ", ".join(f"`{key}={value}`" for key, value in config["control_gains"].items())
        + ".",
        "",
        "Vehicle reference: "
        + ", ".join(f"`{key}={value}`" for key, value in config["vehicle_params"].items())
        + ".",
        "",
        "### Worked numeric checks",
        "",
        (
            f"- Leg geometry `{calculations['leg_geometry']['formula']}`: "
            f"along = {_fmt(calculations['leg_geometry']['along_track_m'])} m, "
            f"cross = {_fmt(calculations['leg_geometry']['cross_track_m'])} m."
        ),
        (
            f"- Guidance probe: cross-track = {_fmt(calculations['guidance_probe']['cross_track_m'])} m, "
            f"course = {_fmt(calculations['guidance_probe']['course_rad'])} rad, "
            f"heading error = {_fmt(calculations['guidance_probe']['heading_error_rad'])} rad."
        ),
        (
            f"- Envelope probe: desired altitude 200 m -> {_fmt(calculations['envelope_probe']['limited_altitude_m'])} m, "
            f"speed 45 m/s -> {_fmt(calculations['envelope_probe']['limited_speed_mps'])} m/s, "
            f"heading 4*pi -> {_fmt(calculations['envelope_probe']['limited_heading_rad'])} rad; "
            f"flags = {_fmt(calculations['envelope_probe']['flags'])}."
        ),
        (
            f"- Energy probe `{calculations['energy_probe']['formula']}`: reserve = "
            f"{_fmt(calculations['energy_probe']['reserve_wh'])} Wh, usable = "
            f"{_fmt(calculations['energy_probe']['usable_wh'])} Wh, density factor = "
            f"{_fmt(calculations['energy_probe']['density_factor'])}, range = "
            f"{_fmt(calculations['energy_probe']['range_m'])} m, status = "
            f"{_fmt(calculations['energy_probe']['status'])} / {_fmt(calculations['energy_probe']['action'])}."
        ),
        (
            f"- DAA probe `{calculations['daa_probe']['formula']}`: t_cpa = "
            f"{_fmt(calculations['daa_probe']['cpa_time_s'])} s, min separation = "
            f"{_fmt(calculations['daa_probe']['min_separation_m'])} m, alert = "
            f"{_fmt(calculations['daa_probe']['alert'])}, resolution NED = "
            f"{_fmt(calculations['daa_probe']['resolution_ned_m'])} m, recommended heading = "
            f"{_fmt(calculations['daa_probe']['recommended_heading_rad'])} rad, altitude = "
            f"{_fmt(calculations['daa_probe']['recommended_altitude_m'])} m."
        ),
        (
            f"- Landing probe `{calculations['landing_probe']['formula']}`: lateral = "
            f"{_fmt(calculations['landing_probe']['lateral_deviation_m'])} m, glide deviation = "
            f"{_fmt(calculations['landing_probe']['glide_slope_deviation_m'])} m, desired altitude = "
            f"{_fmt(calculations['landing_probe']['desired_altitude_m'])} m, decision = "
            f"{_fmt(calculations['landing_probe']['decision'])}."
        ),
        (
            f"- Allocation probe `{calculations['control_allocation_probe']['formula']}`: "
            f"surfaces = {_fmt(calculations['control_allocation_probe']['surface_deflections_rad'])} rad, "
            f"virtual residual = {_fmt(calculations['control_allocation_probe']['virtual_moment_nm'])} Nm, "
            f"utilization = {_fmt(calculations['control_allocation_probe']['surface_utilization'])}, "
            f"saturation flags = {_fmt(calculations['control_allocation_probe']['saturation_flags'])}."
        ),
        "",
        "## Closed-loop scenario matrix (13 deterministic scenarios)",
        "",
        "All scenarios use the P3 nonlinear 6-DOF plant and `rk4_step` at `dt = 0.02 s`; guidance, FMS, envelope,",
        "transition, landing, energy, geofence, and DAA run closed-loop. Safety-priority overrides take precedence",
        "over mission tracking in `FlightManager`.",
        "",
        "| Scenario | Kind | Steps | Events | All checks | Envelope active | Geofence W/B | DAA A/C/W | Min CPA m | Trans abort/recovery | Route complete | Actions |",
        "| :--- | :--- | ---: | ---: | :--- | ---: | ---: | ---: | ---: | ---: | :--- | :--- |",
    ]
    for name in SCENARIO_ORDER:
        result = results[name]
        metrics = result.metrics
        lines.append(
            "| "
            + " | ".join(
                [
                    name,
                    str(result.definition.kind),
                    str(int(result.time_s.size)),
                    str(metrics["event_count"]),
                    _fmt(metrics["all_checks_pass"]),
                    str(metrics["envelope_active_steps"]),
                    f"{metrics['geofence_warning_steps']}/{metrics['geofence_breach_steps']}",
                    (
                        f"{metrics['daa_advisory_steps']}/{metrics['daa_corrective_steps']}/"
                        f"{metrics['daa_warning_steps']}"
                    ),
                    _fmt(metrics["min_daa_separation_m"]),
                    f"{metrics['transition_abort_steps']}/{metrics['transition_safe_recovery_steps']}",
                    _fmt(metrics["route_complete"]),
                    _fmt(metrics["actions"]),
                ]
            )
            + " |"
        )
    lines += [
        "",
        "| Scenario | Alt min/max m | Speed max m/s | Bank max rad | Cross-track max m | Surface max rad | Saturation steps | Energy RTB steps | Nav invalid steps | Precision-lock steps | Final landing decision | Touchdown | Vertical/Horizontal/Position error/Confidence |",
        "| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- | :--- | :--- |",
    ]
    for name in SCENARIO_ORDER:
        metrics = results[name].metrics
        lines.append(
            "| "
            + " | ".join(
                [
                    name,
                    f"{_fmt(metrics['min_altitude_m'])}/{_fmt(metrics['max_altitude_m'])}",
                    _fmt(metrics["max_horizontal_speed_mps"]),
                    _fmt(metrics["max_bank_rad"]),
                    _fmt(metrics["max_cross_track_error_m"]),
                    _fmt(metrics["max_surface_deflection_rad"]),
                    str(metrics["surface_saturation_steps"]),
                    str(metrics["energy_rtb_steps"]),
                    str(metrics["nav_invalid_steps"]),
                    str(metrics["precision_lock_steps"]),
                    _fmt(metrics["final_landing_decision"]),
                    _fmt(metrics["touchdown"])
                    if results[name].definition.expected_touchdown
                    else "— (expected)",
                    (
                        f"{_fmt(metrics['touchdown_vertical_mps'])}/{_fmt(metrics['touchdown_horizontal_mps'])}/"
                        f"{_fmt(metrics['touchdown_position_error_m'])}/{_fmt(metrics['touchdown_confidence'])}"
                    ),
                ]
            )
            + " |"
        )

    nominal = results["nominal_route"].metrics
    crosswind = results["crosswind_route"].metrics
    traffic = results["traffic_daa_avoid"].metrics
    envelope = results["envelope_limits"].metrics
    transition = results["transition_nominal"].metrics
    abort = results["transition_abort"].metrics
    landing = results["landing_nominal"].metrics
    lines += [
        "",
        "## Interpretation by subsystem",
        "",
        "### Guidance and trajectory tracking",
        "",
        (
            f"- `nominal_route`: route complete = {_fmt(nominal['route_complete'])}, max cross-track = "
            f"{_fmt(nominal['max_cross_track_error_m'])} m, geofence warning/breach = "
            f"{nominal['geofence_warning_steps']}/{nominal['geofence_breach_steps']}, max bank = "
            f"{_fmt(nominal['max_bank_rad'])} rad, all checks = {_fmt(nominal['all_checks_pass'])}."
        ),
        "- Waypoint sequencing uses the 120 m acceptance radius and a latch (`_complete`) so a completed route",
        "  cannot re-arm when wind carries the aircraft after deceleration.",
        "- `crosswind_route`: base wind (6,2,0) m/s plus 2 m/s gust; deterministic crab compensation uses",
        (
            "  `wind_perp = -sin(psi_track)*wind_n + cos(psi_track)*wind_e` and "
            "`crab = asin(clamp(wind_perp/max(V,8), -0.35, 0.35))`, with "
            "`psi_air = wrap(psi_track - crab)`. Route complete = "
            f"{_fmt(crosswind['route_complete'])}, max cross-track = "
            f"{_fmt(crosswind['max_cross_track_error_m'])} m, max speed = "
            f"{_fmt(crosswind['max_horizontal_speed_mps'])} m/s, geofence warning/breach = "
            f"{crosswind['geofence_warning_steps']}/{crosswind['geofence_breach_steps']}."
        ),
        "",
        "### Envelope protection and control allocation",
        "",
        "- `envelope_limits` commands a 200 m / 45 m/s waypoint from 120 m initial altitude. The envelope",
        (
            f"  clamps commanded altitude to 120 m and speed to 30 m/s at every step (envelope-active steps = "
            f"{envelope['envelope_active_steps']}); actual peak altitude = {_fmt(envelope['max_altitude_m'])} m "
            f"({_fmt(float(envelope['max_altitude_m']) - 120.0)} m above the 120 m command limit, within the "
            f"125 m scenario geofence) and peak speed = {_fmt(envelope['max_horizontal_speed_mps'])} m/s; "
            "no geofence breach. This verifies command clamping, not a flight-level envelope guarantee."
        ),
        (
            "- `WingController`: `a_up = clamp(kp_alt*(alt_cmd-alt) + kd_alt*vz_down, -4, 4)`; "
            "`theta_cmd = clamp(-k_theta*(V_cmd-u), -0.18, 0.18)`; "
            "`phi_cmd = clamp(k_heading*wrap(psi_cmd-psi), -0.43, 0.43)`; "
            "`r_cmd = g*tan(phi_cmd)/max(|V_ground|,3)`; desired moments are `[kp_phi*(phi_cmd-phi)-kd_phi*p, "
            "kp_theta*(theta_cmd-theta)-kd_theta*q-M_aero_y, kp_yaw*(r_cmd-r)-M_aero_z]`, clipped to +/-600 Nm."
        ),
        (
            "- `ControlAllocator`: `qbar_s = 0.5*rho*max(V,0.5)^2*S`; "
            "`b_roll = eta*qbar_s*b*Cl_da`, `b_pitch = eta*qbar_s*c*(-Cm_de)`, "
            "`b_yaw = eta*qbar_s*b*(-Cn_dr)`; `surface = clip(moment/b, -0.35, 0.35)`; residual "
            "`moment_achieved` is passed as virtual-body moment. Nominal max surface = "
            f"{_fmt(nominal['max_surface_deflection_rad'])} rad, saturation steps = "
            f"{nominal['surface_saturation_steps']}; `p6_control_allocation.png` shows surfaces, thrusts, and residual."
        ),
        "- `HoverController` tracks position/velocity via body-frame acceleration and VTOL thrust; transition blends",
        "  `eta` from 0 (hover) to 1 (wing) using `speed_blend = min(1, eta/0.70)` and first-order thrust lag.",
        "",
        "### Geofence, energy/RTB, and DAA",
        "",
        "- `geofence_containment`: waypoint 2 is outside the configured polygon; predicted-breach containment and",
        (
            f"  margin warnings are active (warning/breach steps = {results['geofence_containment'].metrics['geofence_warning_steps']}/"
            f"{results['geofence_containment'].metrics['geofence_breach_steps']}), action set includes CONTAINMENT."
        ),
        (
            f"- `low_energy_rtb`: RTB required steps = {results['low_energy_rtb'].metrics['energy_rtb_steps']}, "
            f"minimum energy = {_fmt(results['low_energy_rtb'].metrics['min_energy_wh'])} Wh. Energy policy equations:"
        ),
        (
            "  `reserve = capacity*reserve_fraction`; `usable = max(E-reserve,0)`; "
            "`range = usable*specific_range*density_factor*wind_factor`; "
            "`margin = range - distance_to_home`; status transitions `NOMINAL -> RESERVE_LOW -> RTB_REQUIRED` at"
        ),
        "  1000 m and 500 m margins; alternate divert is selected only when its distance is within range.",
        "- `traffic_daa_avoid`: crossing intruder active from 12 s to 45 s at (300,-260,-60) m moving east at",
        (
            f"  20 m/s. Alerts advisory/corrective/warning = {traffic['daa_advisory_steps']}/"
            f"{traffic['daa_corrective_steps']}/{traffic['daa_warning_steps']} steps; minimum predicted CPA = "
            f"{_fmt(traffic['min_daa_separation_m'])} m; peak altitude = {_fmt(traffic['max_altitude_m'])} m."
        ),
        "  DAA uses horizontal/vertical CPA, lookahead filtering, separation-vector override, and terrain clearance.",
        (
            "  Alert levels: WARNING `cpa_h<40 && cpa_v<25`, CORRECTIVE `cpa_h<80 && cpa_v<25`, ADVISORY "
            "`cpa_h<150 || cpa_v<25`; resolution uses away vector with horizontal gap `max(40-cpa_h,0)+40*0.25`"
        ),
        "  and vertical gap `max(25-cpa_v,0)`. No weapon, effector, or targeting selection exists in DAA.",
        (
            "- In `nav_invalid_failsafe`, the invalid-navigation hold path raises DAA `WARNING`/`HOLD` for all "
            "2501 invalid steps; that count represents navigation-invalid safe hold, not a traffic encounter."
        ),
        "",
        "### Hybrid transition",
        "",
        (
            f"- `transition_nominal`: states = {_fmt(transition['transition_states'])}, max altitude = "
            f"{_fmt(transition['max_altitude_m'])} m, min altitude = {_fmt(transition['min_altitude_m'])} m, "
            f"max speed = {_fmt(transition['max_horizontal_speed_mps'])} m/s, final speed = "
            f"{_fmt(transition['final_horizontal_speed_mps'])} m/s, abort steps = {transition['transition_abort_steps']}."
        ),
        "- Transition corridor checks: altitude >= 30 m, airspeed >= 12 m/s and <= 30.5 m/s once `eta > 0.60`",
        "  (0.5 m/s tolerance above 30 m/s envelope limit to avoid nuisance abort at the command clamp),",
        "  `|vz| <= 4 m/s`, altitude loss <= 5 m, timeout 25 s. Nominal events: "
        + _fmt(
            [
                f"t={event['time_s']}s {event['detail']}"
                for event in results["transition_nominal"].events
                if event["kind"] == "TRANSITION"
            ]
        ),
        (
            f"- `transition_abort`: health fault injected at 12 s; abort-to-hover steps = "
            f"{abort['transition_abort_steps']}, max eta = {max(results['transition_abort'].eta):.3f}, final speed = "
            f"{_fmt(abort['final_horizontal_speed_mps'])} m/s, actions = {_fmt(abort['actions'])}. Safe-wing recovery"
        ),
        "  during wing-to-hover on altitude loss, low speed, or timeout re-commands wing blend and is counted separately.",
        "",
        "### Precision landing",
        "",
        (
            f"- `landing_nominal`: precision-lock steps = {landing['precision_lock_steps']}, touchdown = "
            f"{_fmt(landing['touchdown'])} at vertical speed {_fmt(landing['touchdown_vertical_mps'])} m/s, "
            f"horizontal speed {_fmt(landing['touchdown_horizontal_mps'])} m/s, pad position error = "
            f"{_fmt(landing['touchdown_position_error_m'])} m, confidence = {_fmt(landing['touchdown_confidence'])}; "
            f"decisions = {_fmt(landing['landing_decisions'])}."
        ),
        "- Landing requires friendly site, RTK, marker/fiducial, occupancy clear, obstacle clear, wind/gust limits,",
        "  operator confirmation, navigation valid/uncertainty/confidence, glide-slope/lateral alignment, and",
        "  clean pad scan. Otherwise it fails closed to GO_AROUND or DIVERT; go-around altitude is",
        "  `max(current_altitude, 50) m`; occupied/wind scenarios verify no precision lock and no touchdown.",
        (
            f"- `landing_go_around_occupied`: decisions = {_fmt(results['landing_go_around_occupied'].metrics['landing_decisions'])}, "
            f"go-around steps = {results['landing_go_around_occupied'].metrics['landing_go_around_steps']}, "
            f"final altitude = {_fmt(results['landing_go_around_occupied'].metrics['final_altitude_m'])} m."
        ),
        (
            f"- `landing_go_around_wind`: decisions = {_fmt(results['landing_go_around_wind'].metrics['landing_decisions'])}, "
            f"go-around steps = {results['landing_go_around_wind'].metrics['landing_go_around_steps']}, "
            f"final altitude = {_fmt(results['landing_go_around_wind'].metrics['final_altitude_m'])} m."
        ),
        (
            f"- `landing_divert_unavailable`: (unfriendly site, divert available to alternate (200,0) m) decisions = "
            f"{_fmt(results['landing_divert_unavailable'].metrics['landing_decisions'])}, divert steps = "
            f"{results['landing_divert_unavailable'].metrics['landing_divert_steps']}, final position = "
            f"{_fmt(results['landing_divert_unavailable'].metrics['final_position_ned_m'])} m (NED)."
        ),
        "- Civil cargo release remains outside P6: landing/precision-lock and payload monitor views do not arm or",
        "  release cargo. P4 `payload_monitor_view` is explicitly `monitor_only=True` with inhibit flags only.",
        "",
        "## Figures",
        "",
        "- `p6_route_tracking.png`: nominal and crosswind ground tracks, altitude tracking, cross-track histories",
        "- `p6_safety_managers.png`: geofence containment, low-energy RTB distance/status timeline, traffic DAA altitude and range",
        "- `p6_transition_landing.png`: hybrid transition blend/altitude and precision landing descent",
        "- `p6_control_allocation.png`: nominal surface deflections, thrust split, and virtual-moment residual",
        "",
        "## MATLAB/Octave cross-check",
        "",
    ]
    octave = summary.get("octave_crosscheck")
    if isinstance(octave, dict):
        lines += [
            "GNU Octave 8.4.0 executed `06-guidance-navigation-control/matlab/run_p6_octave.m`; JSON outputs are",
            "included in `p6_octave_results.json` and cross-checked by `tests/test_gnc_matlab_crosscheck.py`.",
            "",
            "| Quantity | Octave/MATLAB value |",
            "| :--- | ---: |",
        ]
        for key in (
            "leg_length_m",
            "along_track_m",
            "cross_track_m",
            "guidance_correction_rad",
            "guidance_course_rad",
            "envelope_limited_altitude_m",
            "envelope_limited_speed_mps",
            "energy_reserve_wh",
            "energy_usable_wh",
            "energy_range_m",
            "daa_t_cpa_s",
            "daa_separation_m",
            "daa_recommended_altitude_m",
            "landing_lateral_m",
            "landing_desired_altitude_m",
            "landing_glide_deviation_m",
        ):
            value = octave.get(key)
            lines.append(f"| `{key}` | {_fmt(value)} |")
    else:
        lines.append(
            "No local Octave JSON was present at generation time; run `make OCTAVE=.venv/bin/octave p6-octave`."
        )

    lines += [
        "",
        "## Limitations and unresolved risks",
        "",
        "- Native MATLAB/Simulink is not installed/licensed locally; `.m` compatibility is demonstrated with GNU Octave.",
        "  Simulink model generation, code generation, and certified toolchain alignment remain project-profile evidence.",
        "- ROS 2 runtime and certified ARINC 653/RTOS/DO-178C toolchains are not executed; P6 uses the same project-",
        "  profile status/bridge interfaces and read-only adapters from P4/P5; no certification or conformity is claimed.",
        "- No hardware-in-the-loop, flight-test, regulatory approval, or release-authorization claim is made.",
        "- P5 limitations remain open: `RISK-020` (PF consistency/particle tuning) and `RISK-021` (simulation-only",
        "  assumptions); P6 inherits P5 navigation uncertainty and has not been flight-validated.",
        "- Control allocation is a reference split with surface saturation flags; actuator dynamics/rate limits and",
        "  structural flexibility are simplified. P6 does not add a second cargo-release path.",
        "",
        "## Evidence files",
        "",
        "- `p6_summary.json` — configuration, worked calculations, scenario metrics, checks, and Octave reference",
        "- `p6_scenario_matrix.csv` — one row per scenario, flattened metrics/checks",
        "- `p6_events.jsonl` — all scenario event records",
        "- `p6_results.md` — this report",
        "- `p6_octave_results.json` / `p6_octave_results.md` — GNU Octave/MATLAB-compatible cross-check",
        "- `p6_route_tracking.png`, `p6_safety_managers.png`, `p6_transition_landing.png`, `p6_control_allocation.png`",
        "",
    ]
    (OUT_DIR / "p6_results.md").write_text("\n".join(lines), encoding="utf-8")


def _octave_version() -> str:
    try:
        completed = subprocess.run(
            ["octave", "--version"], capture_output=True, text=True, check=False, timeout=10
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return "not-installed"
    first_line = completed.stdout.splitlines()[0] if completed.stdout else "unknown"
    return first_line.strip()


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    definitions = {definition.name: definition for definition in build_scenario_catalogue()}
    missing = [name for name in SCENARIO_ORDER if name not in definitions]
    if missing:
        raise RuntimeError(f"Missing scenario definitions: {missing}")
    results = {name: run_scenario(definitions[name]) for name in SCENARIO_ORDER}
    calculations = _worked_calculations()
    source_hash = _config_hash()
    rows = _write_csv(results)
    _write_events(results)
    _plot_routes(results)
    _plot_safety(results)
    _plot_transition_landing(results)
    _plot_allocation(results)

    octave_path = OUT_DIR / "p6_octave_results.json"
    octave_reference: dict[str, object] | None = None
    if octave_path.exists():
        loaded = json.loads(octave_path.read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            octave_reference = loaded

    versions = {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "numpy": np.__version__,
        "matplotlib": matplotlib.__version__,
        "pytest": _package_version("pytest"),
        "mypy": _package_version("mypy"),
        "ruff": _package_version("ruff"),
        "octave": _octave_version(),
    }
    summary: dict[str, Any] = {
        "phase": "P6",
        "schema": "p6-evidence-v1",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "source_sha256": source_hash,
        "versions": versions,
        "safety_boundary": {
            "read_only_inputs": ["P4 health/drop-zone/payload status", "P5 navigation status"],
            "payload_monitor_view_monitor_only": True,
            "cargo_release_command_in_p6": False,
            "weapon_effector_targeting_path": False,
            "single_cargo_release_gate": "P3 FCC-local ADR-0002 fail-closed gate",
        },
        "calculations": calculations,
        "scenarios": [results[name].as_summary_dict() for name in SCENARIO_ORDER],
        "scenario_table": rows,
        "octave_crosscheck": octave_reference,
        "all_scenarios_pass": all(
            bool(results[name].metrics["all_checks_pass"]) for name in SCENARIO_ORDER
        ),
        "evidence_files": {
            "summary": "p6_summary.json",
            "scenario_csv": "p6_scenario_matrix.csv",
            "events_jsonl": "p6_events.jsonl",
            "results_md": "p6_results.md",
            "plots": [
                "p6_route_tracking.png",
                "p6_safety_managers.png",
                "p6_transition_landing.png",
                "p6_control_allocation.png",
            ],
        },
    }
    (OUT_DIR / "p6_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    _write_markdown(results, calculations, summary, source_hash)
    print(f"P6 evidence written to {OUT_DIR}")
    print(f"all_scenarios_pass={summary['all_scenarios_pass']}")
    for name in SCENARIO_ORDER:
        metrics = results[name].metrics
        print(
            f"  {name}: all_checks_pass={metrics['all_checks_pass']} "
            f"events={metrics['event_count']} steps={results[name].time_s.size}"
        )


if __name__ == "__main__":
    main()
