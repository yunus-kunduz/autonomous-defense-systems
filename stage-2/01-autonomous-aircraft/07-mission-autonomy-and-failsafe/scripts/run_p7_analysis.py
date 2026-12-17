#!/usr/bin/env python3
"""Run P7 deterministic scenarios, worked calculations, plots, and evidence."""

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

from mission_autonomy import (
    AUTHORITY_STATES,
    FAILSAFE_ACTIONS,
    FAILSAFE_PRIORITY,
    SCENARIO_NAMES,
    AuthorityConfig,
    AuthorityManager,
    AutonomyInputs,
    FailsafeConfig,
    FailsafeInputs,
    FailsafeManager,
    HmiConfig,
    HmiManager,
    ManualConfig,
    OperatorCommand,
    P6StatusView,
    build_scenario_catalogue,
    compute_daa_authority,
    run_all_scenarios,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PHASE_DIR = PROJECT_ROOT / "07-mission-autonomy-and-failsafe"
OUT_DIR = PROJECT_ROOT / "12-results-and-evidence" / "p7"
ROUND = 6


def _r(value: float | None, digits: int = ROUND) -> float | None:
    if value is None or not math.isfinite(value):
        return None
    return round(float(value), digits)


def _json_default(value: object) -> object:
    if isinstance(value, (set, frozenset)):
        return sorted(value)
    if isinstance(value, Path):
        return str(value)
    raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")


def _package_version(name: str) -> str:
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return "not-installed"


def _source_digest() -> str:
    files = [PHASE_DIR / "pyproject.toml"]
    files.extend(sorted((PHASE_DIR / "src" / "mission_autonomy").glob("*.py")))
    files.append(PHASE_DIR / "matlab" / "run_p7_octave.m")
    files.append(Path(__file__).resolve())
    digest = hashlib.sha256()
    for path in files:
        digest.update(str(path.relative_to(PROJECT_ROOT)).encode("utf-8"))
        digest.update(path.read_bytes())
    return digest.hexdigest()


def _octave_version() -> str:
    try:
        result = subprocess.run(
            ["octave", "--version"],
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return "not-installed"
    lines = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    return lines[0] if lines else "not-installed"


def _flatten_metrics(metrics: dict[str, object]) -> dict[str, object]:
    flat: dict[str, object] = {}
    for key, value in metrics.items():
        if isinstance(value, dict):
            for sub_key, sub_value in value.items():
                if isinstance(sub_value, (list, dict)):
                    flat[f"{key}.{sub_key}"] = json.dumps(
                        sub_value, ensure_ascii=False, default=_json_default
                    )
                else:
                    flat[f"{key}.{sub_key}"] = sub_value
        elif isinstance(value, (list, dict)):
            flat[key] = json.dumps(value, ensure_ascii=False, default=_json_default)
        else:
            flat[key] = value
    return flat


def _write_csv(results: dict[str, Any]) -> None:
    rows: list[dict[str, object]] = []
    for name in SCENARIO_NAMES:
        result = results[name]
        row: dict[str, object] = {
            "scenario": name,
            "description": result.definition.description,
            "kind": result.definition.kind,
            "seed": result.definition.seed,
            "duration_s": result.definition.duration_s,
            "dt_s": result.definition.dt_s,
            "steps": len(result.times),
        }
        row.update(_flatten_metrics(result.metrics))
        rows.append(row)
    fixed = ["scenario", "description", "kind", "seed", "duration_s", "dt_s", "steps"]
    extras = sorted({key for row in rows for key in row if key not in fixed})
    fieldnames = fixed + extras
    with (OUT_DIR / "p7_scenario_matrix.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def _write_events(results: dict[str, Any]) -> None:
    with (OUT_DIR / "p7_events.jsonl").open("w", encoding="utf-8") as handle:
        for name in SCENARIO_NAMES:
            for event in results[name].events:
                payload = {"scenario": name, **asdict(event)}
                handle.write(json.dumps(payload, ensure_ascii=False, default=_json_default) + "\n")


def _command(kind: str, time_s: float, **extra: Any) -> OperatorCommand:
    payload: dict[str, Any] = {
        "command_id": f"WORK-{kind}-{time_s}",
        "kind": kind,
        "operator_id": "OP-01",
        "authenticated": True,
        "actions_count": 1,
        "elapsed_s": 0.5,
        "timestamp_s": time_s,
        "nonce": f"N-WORK-{kind}-{time_s}",
        "role": "OPERATOR",
    }
    payload.update(extra)
    return OperatorCommand(**payload)


def _worked_calculations(results: dict[str, Any]) -> dict[str, Any]:
    failsafe = FailsafeManager()
    fcfg = FailsafeConfig()

    def link_probe(age: float, packet: float, auth: float, valid: bool = True) -> dict[str, Any]:
        inputs = FailsafeInputs(
            time_s=0.0,
            datalink_valid=valid,
            datalink_age_s=age,
            datalink_packet_ok_rate=packet,
            datalink_auth_ok_rate=auth,
        )
        health = failsafe.link_health(inputs)
        return {
            "age_s": age,
            "packet_ok_rate": packet,
            "auth_ok_rate": auth,
            "valid": health.valid,
            "age_score": _r(health.age_score),
            "score": _r(health.score),
            "link_ok": health.link_ok,
        }

    sample = link_probe(1.5, 0.80, 0.90)
    lost = link_probe(3.6, 0.20, 0.95)
    invalid = link_probe(0.0, 1.0, 1.0, valid=False)

    weather = results["weather_geofence_priority"]
    weather_triggers = [asdict(trigger) for trigger in weather.final.failsafe.triggers]

    authority_work = AuthorityManager(
        AuthorityConfig(initial_mode="HITL", countdown_s=2.0, default_action="LAND_PREAPPROVED")
    )
    authority_work.update(AutonomyInputs(time_s=0.0, requested_phase="MISSION"), link_ok=True)
    manager_request = authority_work.update(
        AutonomyInputs(time_s=0.5, requested_phase="MISSION"),
        link_ok=True,
        command=_command("REQUEST_ACTION", 0.5, requested_action="RTB"),
    )
    manager_expired = authority_work.update(
        AutonomyInputs(time_s=2.5, requested_phase="MISSION"),
        link_ok=True,
    )

    authority_work2 = AuthorityManager(
        AuthorityConfig(initial_mode="HITL", countdown_s=4.0, default_action="RTB")
    )
    authority_work2.update(AutonomyInputs(time_s=0.0, requested_phase="MISSION"), link_ok=True)
    authority_work2.update(
        AutonomyInputs(time_s=2.0, requested_phase="MISSION"),
        link_ok=True,
        command=_command("REQUEST_ACTION", 2.0, requested_action="RTB"),
    )
    remaining_55 = authority_work2.update(
        AutonomyInputs(time_s=5.5, requested_phase="MISSION"), link_ok=True
    ).countdown_s
    expired_60 = authority_work2.update(
        AutonomyInputs(time_s=6.0, requested_phase="MISSION"), link_ok=True
    )

    hmi = HmiManager()
    latency_values = {str(count): _r(hmi.compute_latency_ms(count)) for count in (0, 3, 8, 12, 16)}

    vlos_conflict = AutonomyInputs(
        time_s=0.0,
        requested_phase="MISSION",
        operational_mode="VLOS",
        p6=P6StatusView(
            daa_alert="WARNING",
            daa_action="AVOID",
            daa_min_separation_m=18.0,
        ),
    )
    nominal = results["mission_nominal"].final
    daa_authority = results["daa_avoid_bvlos"].final.hmi.daa_authority

    return {
        "link_health_formula": (
            "age_score=clamp(1-max(age-grace,0)/(age_limit-grace),0,1); "
            "score=0.6*age_score+0.25*packet_ok+0.15*auth_ok; "
            "link_ok=valid and age<=age_limit and score>=score_limit"
        ),
        "link_health_parameters": asdict(fcfg),
        "link_health_sample": sample,
        "link_health_lost_sample": lost,
        "link_health_invalid_sample": invalid,
        "failsafe_priority_map": dict(FAILSAFE_PRIORITY),
        "failsafe_arbitration": {
            "formula": "selected = min(active triggers by (priority, source order, action, reason))",
            "active_triggers": weather_triggers,
            "selected_action": weather.final.failsafe.action,
            "selected_priority": weather.final.failsafe.priority,
            "selected_source": weather.final.failsafe.trigger_source,
        },
        "approval_countdown": {
            "formula": (
                "deadline = request_time + countdown; remaining = max(deadline - t,0); "
                "at t >= deadline execute default_action; invalid site target falls back to HOLD"
            ),
            "countdown_s": 2.0,
            "deadline_s": 2.5,
            "state_after_request": manager_request.state,
            "countdown_at_request_s": _r(manager_request.countdown_s),
            "expired_at_s": 2.5,
            "expired_action": manager_expired.executed_action,
            "site_fallback_flags": list(manager_expired.flags),
            "four_second_remaining_at_5_5_s": _r(remaining_55),
            "four_second_expired_at_6_s": {
                "executed_action": expired_60.executed_action,
                "state": expired_60.state,
                "flags": [
                    flag
                    for flag in expired_60.flags
                    if flag in {"COUNTDOWN_EXPIRED", "DEFAULT_ACTION_EXECUTED"}
                ],
            },
        },
        "hmi_latency_formula": (
            "min(200, 120 + 8 * visible_alerts); critical alerts never suppressed; "
            "noncritical visible <= 8"
        ),
        "hmi_latency_ms_by_visible_count": latency_values,
        "hmi_config": asdict(HmiConfig()),
        "mission_priority": {
            "formula": (
                "enabled tasks for phase sorted by (priority, task_id); resources allocated "
                "to active task required sensors first"
            ),
            "final_active_task": nominal.mission.active_task_id,
            "priority_list": list(nominal.mission.task_priority_list),
            "sensor_allocation": [list(item) for item in nominal.mission.sensor_allocation],
            "allocation_valid": nominal.mission.allocation_valid,
            "rotate_formula": (
                "approved task change cyclically rotates active-phase task order and "
                "re-ranks priorities 1..n"
            ),
        },
        "energy_thresholds": {
            "formula": (
                "critical if fraction<=0.10 or margin<=0; early RTB if p6 action RTB/"
                "status RTB_REQUIRED or margin<=500 m"
            ),
            "critical_fraction": fcfg.critical_energy_fraction,
            "early_return_margin_m": fcfg.early_return_margin_m,
            "emergency_scenario_action": results["energy_emergency_land"].final.failsafe.action,
            "emergency_scenario_site": results[
                "energy_emergency_land"
            ].final.failsafe.backup_site_id,
        },
        "daa_authority": {
            "vlos_clear": compute_daa_authority(AutonomyInputs(time_s=0.0), True),
            "vlos_conflict": compute_daa_authority(vlos_conflict, True),
            "bvlos_conflict_scenario": daa_authority,
            "note": "separation recommendation/manoeuvre authority only; no targeting or engagement path",
        },
        "authority_defaults": asdict(AuthorityConfig()),
        "failsafe_config": asdict(FailsafeConfig()),
        "manual_policy": asdict(ManualConfig().policy),
    }


def _plot_authority(results: dict[str, Any]) -> None:
    names = [
        "hitl_approval_approved",
        "hitl_countdown_expired",
        "authority_transfer_reclaim",
        "authority_invalid_failsafe",
        "manual_takeover_termination",
        "hmi_benchmark_alerts",
    ]
    state_codes = {state: index for index, state in enumerate(AUTHORITY_STATES)}
    fig, axes = plt.subplots(3, 2, figsize=(13.5, 10.5), constrained_layout=True)
    for ax, name in zip(axes.flat, names, strict=True):
        result = results[name]
        times = list(result.times)
        states = [state_codes[output.authority.state] for output in result.outputs]
        ax.step(
            times, states, where="post", color="tab:blue", linewidth=1.8, label="authority state"
        )
        ax.set_yticks(list(state_codes.values()))
        ax.set_yticklabels(list(state_codes.keys()), fontsize=7)
        ax.set_ylim(-0.3, len(state_codes) - 0.7)
        ax.set_title(name, fontsize=9)
        ax.set_xlabel("time (s)", fontsize=8)
        ax.tick_params(labelsize=7)
        ax.grid(True, alpha=0.3)
        ax2 = ax.twinx()
        countdowns = [output.authority.countdown_s for output in result.outputs]
        ax2.step(
            times,
            countdowns,
            where="post",
            color="tab:red",
            alpha=0.7,
            linewidth=1.2,
            label="countdown (s)",
        )
        ax2.set_ylabel("approval countdown (s)", color="tab:red", fontsize=7)
        ax2.tick_params(axis="y", labelcolor="tab:red", labelsize=7)
        ax.legend(fontsize=6, loc="upper left")
        ax2.legend(fontsize=6, loc="upper right")
    fig.suptitle("P7 authority, approval countdown, takeover, reclaim, and latch timelines")
    fig.savefig(OUT_DIR / "p7_authority_timeline.png", dpi=150)
    plt.close(fig)


def _plot_failsafe(results: dict[str, Any]) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(13.5, 9.5), constrained_layout=True)
    ordered = sorted(FAILSAFE_ACTIONS, key=lambda action: (FAILSAFE_PRIORITY[action], action))
    ax = axes[0, 0]
    priorities = [FAILSAFE_PRIORITY[action] for action in ordered]
    colors = [
        "tab:red" if action in {"TERMINATE", "EMERGENCY_LAND"} else "tab:blue" for action in ordered
    ]
    ax.barh(ordered, priorities, color=colors, alpha=0.8)
    ax.invert_yaxis()
    ax.set_xlabel("priority (1 = highest)")
    ax.set_title("Failsafe action priority map (all active triggers logged)")
    ax.set_xticks(range(1, 10))
    ax.grid(True, axis="x", alpha=0.3)
    for index, value in enumerate(priorities):
        ax.text(value + 0.1, index, str(value), va="center", fontsize=7)

    ax = axes[0, 1]
    link_result = results["datalink_loss_rtb"]
    ax.plot(
        link_result.times,
        [output.failsafe.link.score for output in link_result.outputs],
        marker="o",
        ms=3,
        label="link score",
    )
    ax.axhline(
        FailsafeConfig().score_limit, color="tab:red", linestyle="--", label="score_limit=0.35"
    )
    ax.set_title("datalink_loss_rtb: GCS link-health score")
    ax.set_xlabel("time (s)")
    ax.set_ylabel("score (0..1)")
    ax.set_ylim(0, 1.05)
    ax.grid(True, alpha=0.3)
    ax2 = ax.twinx()
    ax2.plot(
        link_result.times,
        [output.failsafe.link.age_s for output in link_result.outputs],
        color="tab:orange",
        marker="s",
        ms=3,
        label="age (s)",
    )
    ax2.axhline(
        FailsafeConfig().age_limit_s, color="tab:orange", linestyle=":", label="age_limit=3.0 s"
    )
    ax2.set_ylabel("datalink age (s)", color="tab:orange")
    ax.legend(fontsize=7, loc="lower left")
    ax2.legend(fontsize=7, loc="upper right")

    ax = axes[1, 0]
    labels: list[str] = []
    trigger_priorities: list[int] = []
    trigger_colors: list[str] = []
    for scenario in ("weather_geofence_priority", "energy_emergency_land"):
        final = results[scenario].final
        for trigger in final.failsafe.triggers:
            labels.append(f"{scenario}\n{trigger.source}:{trigger.action}")
            trigger_priorities.append(trigger.priority)
            trigger_colors.append(
                "tab:green"
                if trigger.action == final.failsafe.action
                and trigger.source == final.failsafe.trigger_source
                else "tab:gray"
            )
    y_pos = list(range(len(labels)))
    ax.barh(y_pos, trigger_priorities, color=trigger_colors, alpha=0.8)
    ax.set_yticks(y_pos)
    ax.set_yticklabels(labels, fontsize=6)
    ax.invert_yaxis()
    ax.set_xlabel("priority (lower wins; green = selected source/action)")
    ax.set_title("Trigger arbitration: geofence vs weather; energy emergency")
    ax.grid(True, axis="x", alpha=0.3)

    ax = axes[1, 1]
    dual = results["datalink_loss_energy_low"]
    energy_markers = [
        1 if any(t.source == "ENERGY" for t in output.failsafe.triggers) else 0
        for output in dual.outputs
    ]
    link_markers = [
        1 if any(t.source == "DATALINK" for t in output.failsafe.triggers) else 0
        for output in dual.outputs
    ]
    ax.step(dual.times, energy_markers, where="post", label="ENERGY RTB trigger", color="tab:blue")
    ax.step(
        dual.times,
        [value * 0.8 for value in link_markers],
        where="post",
        label="DATALINK RTB trigger (offset)",
        color="tab:red",
    )
    ax.set_yticks([0.0, 0.8, 1.0])
    ax.set_yticklabels(["inactive", "inactive", "active"])
    ax.set_xlabel("time (s)")
    ax.set_title("datalink_loss_energy_low: both triggers active, ENERGY selected")
    ax.legend(fontsize=7, loc="lower right")
    ax.grid(True, alpha=0.3)

    fig.suptitle("P7 failsafe priority arbitration and deterministic datalink-loss backup plans")
    fig.savefig(OUT_DIR / "p7_failsafe_arbitration.png", dpi=150)
    plt.close(fig)


def _plot_mission_fleet(results: dict[str, Any]) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(13.5, 9.0), constrained_layout=True)

    ax = axes[0, 0]
    nominal = results["mission_nominal"]
    phases = list(dict.fromkeys(output.mission.phase for output in nominal.outputs))
    phase_codes = {phase: index for index, phase in enumerate(phases)}
    ax.step(
        nominal.times,
        [phase_codes[output.mission.phase] for output in nominal.outputs],
        where="post",
        color="tab:blue",
    )
    ax.set_yticks(list(phase_codes.values()))
    ax.set_yticklabels(list(phase_codes.keys()), fontsize=8)
    ax.set_xlabel("time (s)")
    ax.set_title("mission_nominal: phase progression and priority task allocation")
    ax.grid(True, alpha=0.3)

    ax = axes[0, 1]
    fleet = results["fleet_sharing_civil_standalone"]
    fleet_levels = {"NOMINAL": 0, "DEGRADED": 1, "UNAVAILABLE": 2}
    ax.step(
        fleet.times,
        [fleet_levels[output.mission.fleet_sharing_status] for output in fleet.outputs],
        where="post",
        color="tab:purple",
        label="fleet sharing status",
    )
    ax.set_yticks([0, 1, 2])
    ax.set_yticklabels(["NOMINAL", "DEGRADED", "UNAVAILABLE"])
    ax.set_xlabel("time (s)")
    ax.set_title("fleet_sharing_civil_standalone: NOMINAL -> DEGRADED -> UNAVAILABLE")
    ax.grid(True, alpha=0.3)

    ax = axes[1, 0]
    transfer = results["authority_transfer_reclaim"]
    tasks = sorted(
        {
            output.mission.active_task_id
            for output in transfer.outputs
            if output.mission.active_task_id
        }
    )
    task_levels = {task: index for index, task in enumerate(tasks)} or {"NONE": 0}
    ax.step(
        transfer.times,
        [task_levels[output.mission.active_task_id] for output in transfer.outputs],
        where="post",
        color="tab:green",
        label="active task",
    )
    ax.set_yticks(list(task_levels.values()))
    ax.set_yticklabels(list(task_levels.keys()))
    ax.set_xlabel("time (s)")
    ax.set_title("authority_transfer_reclaim: approved task rotation after HOTL reclaim")
    ax.grid(True, alpha=0.3)

    ax = axes[1, 1]
    final = nominal.final
    task_ids = list(final.mission.task_priority_list)
    alloc_counts = [
        sum(1 for _resource, task in final.mission.sensor_allocation if task == task_id)
        for task_id in task_ids
    ]
    ax.barh(task_ids, alloc_counts, color="tab:cyan", alpha=0.85)
    ax.set_xlabel("allocated resources")
    ax.set_title("mission_nominal: task priority order and resource allocation")
    ax.set_xticks(range(4))
    ax.grid(True, axis="x", alpha=0.3)
    for index, count in enumerate(alloc_counts):
        ax.text(count + 0.05, index, f"{count} resource(s)", va="center", fontsize=7)

    fig.suptitle(
        "P7 mission phases, task priority/allocation, civil fleet sharing, and task rotation"
    )
    fig.savefig(OUT_DIR / "p7_mission_fleet.png", dpi=150)
    plt.close(fig)


def _plot_hmi(results: dict[str, Any]) -> None:
    hmi = results["hmi_benchmark_alerts"]
    fig, axes = plt.subplots(2, 2, figsize=(13.5, 9.0), constrained_layout=True)

    ax = axes[0, 0]
    ax.plot(
        hmi.times,
        [o.hmi.alert_count for o in hmi.outputs],
        marker="o",
        ms=2,
        label="candidate alerts",
    )
    ax.plot(
        hmi.times,
        [len(o.hmi.alerts) for o in hmi.outputs],
        marker="s",
        ms=2,
        label="visible alerts",
    )
    ax.plot(
        hmi.times,
        [o.hmi.dropped_alerts for o in hmi.outputs],
        marker="^",
        ms=2,
        label="dropped noncritical",
    )
    ax.set_xlabel("time (s)")
    ax.set_ylabel("alert count")
    ax.set_title("hmi_benchmark_alerts: prioritisation and noncritical suppression")
    ax.legend(fontsize=7)
    ax.grid(True, alpha=0.3)

    ax = axes[0, 1]
    ax.plot(
        hmi.times,
        [o.hmi.display_latency_ms for o in hmi.outputs],
        color="tab:red",
        marker="o",
        ms=2,
    )
    ax.axhline(HmiConfig().base_latency_ms, color="tab:gray", linestyle=":", label="base 120 ms")
    ax.axhline(HmiConfig().max_latency_ms, color="tab:red", linestyle="--", label="cap 200 ms")
    ax.set_xlabel("time (s)")
    ax.set_ylabel("display latency (ms)")
    ax.set_title("hmi_benchmark_alerts: display latency <= 200 ms")
    ax.set_ylim(100, 215)
    ax.legend(fontsize=7)
    ax.grid(True, alpha=0.3)

    ax = axes[1, 0]
    burst = next(o for t, o in zip(hmi.times, hmi.outputs, strict=True) if abs(t - 1.5) < 1e-6)
    severities = ["CRITICAL", "WARNING", "CAUTION", "INFO"]
    counts = [sum(1 for a in burst.hmi.alerts if a.severity == s) for s in severities]
    ack_counts = [
        sum(1 for a in burst.hmi.alerts if a.severity == s and a.acknowledged) for s in severities
    ]
    xs = list(range(len(severities)))
    ax.bar([x - 0.18 for x in xs], counts, width=0.36, label="visible", color="tab:blue", alpha=0.8)
    ax.bar(
        [x + 0.18 for x in xs],
        ack_counts,
        width=0.36,
        label="acknowledged",
        color="tab:green",
        alpha=0.8,
    )
    ax.set_xticks(xs)
    ax.set_xticklabels(severities, fontsize=7)
    ax.set_ylabel("alerts at burst t=1.5 s")
    ax.set_title(
        f"Burst frame: {burst.hmi.alert_count} candidates, {len(burst.hmi.alerts)} visible, "
        f"{burst.hmi.dropped_alerts} dropped"
    )
    ax.legend(fontsize=7)
    ax.grid(True, axis="y", alpha=0.3)

    ax = axes[1, 1]
    command_outputs = [
        (t, o)
        for t, o in zip(hmi.times, hmi.outputs, strict=True)
        if o.command_validation is not None
    ]
    elapseds = [
        o.command_validation.elapsed_s
        for _, o in command_outputs
        if o.command_validation is not None
    ]
    actions = [
        o.command_validation.actions_count
        for _, o in command_outputs
        if o.command_validation is not None
    ]
    ax.scatter(
        [t for t, _ in command_outputs],
        elapseds,
        color="tab:orange",
        label="command elapsed (s)",
        zorder=3,
    )
    ax.axhline(3.0, color="tab:red", linestyle="--", label="3.0 s limit")
    ax.set_ylim(0, 3.4)
    ax.set_xlabel("command time (s)")
    ax.set_ylabel("elapsed_s", color="tab:orange")
    ax.set_title("Scripted operator commands (<=2 actions, <=3 s, confirmation shown)")
    ax2 = ax.twinx()
    ax2.bar(
        [t for t, _ in command_outputs],
        actions,
        width=0.08,
        color="tab:blue",
        alpha=0.35,
        label="actions_count",
    )
    ax2.axhline(2, color="tab:blue", linestyle=":", label="2 action limit")
    ax2.set_ylim(0, 3)
    ax2.set_ylabel("actions_count", color="tab:blue")
    ax.legend(fontsize=6, loc="upper left")
    ax2.legend(fontsize=6, loc="upper right")
    ax.grid(True, alpha=0.3)
    for t, o in command_outputs:
        if o.command_validation is not None:
            ax.annotate(
                o.command_validation.kind,
                (t, o.command_validation.elapsed_s),
                fontsize=5,
                rotation=30,
                xytext=(0, 4),
                textcoords="offset points",
            )

    fig.suptitle("P7 operator HMI scripted benchmark (not a human-factors trial)")
    fig.savefig(OUT_DIR / "p7_hmi_benchmark.png", dpi=150)
    plt.close(fig)


def _fmt(value: object) -> str:
    if isinstance(value, bool):
        return "PASS" if value else "FAIL"
    if value is None:
        return "—"
    if isinstance(value, float):
        return f"{value:.6f}".rstrip("0").rstrip(".")
    if isinstance(value, (list, tuple)):
        return ", ".join(str(item) for item in value)
    return str(value)


def _write_markdown(summary: dict[str, Any], results: dict[str, Any]) -> None:
    calc = summary["calculations"]
    lines: list[str] = [
        "# P7 Mission Autonomy, Authority/HITL/HOTL, Failsafe, and Operator HMI Evidence",
        "",
        "Reference deterministic evidence generated by `07-mission-autonomy-and-failsafe/scripts/run_p7_analysis.py`.",
        "P7 consumes P6 `FmsCommand`/landing/transition/failsafe status read-only. It adds **no cargo-release command**,",
        "weapon/effector path, or autonomous targeting/engagement interface; the single civil cargo-release gate",
        "remains the FCC-local fail-closed ADR-0002 gate in P3.",
        "",
        "## Tooling and reproducibility",
        "",
        f"- Generated (UTC): `{summary['generated_utc']}`",
        f"- Python: `{summary['versions']['python']}`; platform: `{summary['versions']['platform']}`",
        (
            f"- matplotlib `{summary['versions']['matplotlib']}`, pytest `{summary['versions']['pytest']}`, "
            f"mypy `{summary['versions']['mypy']}`, ruff `{summary['versions']['ruff']}`"
        ),
        f"- GNU Octave: `{summary['versions']['octave']}`; native MATLAB/Simulink was not executed locally",
        f"- Source digest (SHA-256): `{summary['source_sha256']}`",
        f"- Installable package: `hybrid-vtol-p7 {summary['versions']['package']}`, import package `mission_autonomy`",
        (
            "- Reproduce: `make p7-octave` then `make p7-evidence`; tests: "
            "`.venv/bin/python -m pytest 07-mission-autonomy-and-failsafe/tests -q`"
        ),
        "",
        "## Configuration and equations",
        "",
        (
            f"- Link health: `{calc['link_health_formula']}`; defaults `grace={calc['link_health_parameters']['grace_s']} s`, "
            f"`age_limit={calc['link_health_parameters']['age_limit_s']} s`, "
            f"`score_limit={calc['link_health_parameters']['score_limit']}`, weights "
            f"`{calc['link_health_parameters']['age_weight']}/{calc['link_health_parameters']['packet_weight']}/"
            f"{calc['link_health_parameters']['auth_weight']}`."
        ),
        f"- Failsafe priority map: `{calc['failsafe_priority_map']}`; `{calc['failsafe_arbitration']['formula']}`.",
        (
            f"- Approval countdown: `{calc['approval_countdown']['formula']}`; default countdown 12 s, "
            "operator command limits at most 2 actions and 3 s."
        ),
        f"- HMI prioritisation: `{calc['hmi_latency_formula']}`.",
        f"- Mission priority/allocation: `{calc['mission_priority']['formula']}`; `{calc['mission_priority']['rotate_formula']}`.",
        f"- Energy thresholds: `{calc['energy_thresholds']['formula']}`.",
        f"- DAA authority: `{calc['daa_authority']['note']}`.",
        "",
        "### Worked numeric checks",
        "",
        (
            f"- Link sample at age 1.5 s, packet 0.80, auth 0.90: age_score = "
            f"`clamp(1 - (1.5-0.5)/(3.0-0.5),0,1) = {calc['link_health_sample']['age_score']}`; score = "
            f"`0.6*{calc['link_health_sample']['age_score']} + 0.25*0.80 + 0.15*0.90 = "
            f"{calc['link_health_sample']['score']}`; link_ok = {_fmt(calc['link_health_sample']['link_ok'])}."
        ),
        (
            f"- Link lost sample at age 3.6 s, packet 0.20, auth 0.95: age_score = "
            f"`{calc['link_health_lost_sample']['age_score']}`, score = "
            f"`{calc['link_health_lost_sample']['score']}`, link_ok = "
            f"{_fmt(calc['link_health_lost_sample']['link_ok'])}; invalid datalink yields score "
            f"`{calc['link_health_invalid_sample']['score']}` and link_ok = "
            f"{_fmt(calc['link_health_invalid_sample']['link_ok'])}."
        ),
        (
            "- Weather/geofence arbitration: active triggers = "
            f"`{[(t['source'], t['action'], t['priority']) for t in calc['failsafe_arbitration']['active_triggers']]}`; "
            f"selected = `{calc['failsafe_arbitration']['selected_source']}:{calc['failsafe_arbitration']['selected_action']}` "
            f"priority `{calc['failsafe_arbitration']['selected_priority']}`."
        ),
        (
            f"- Approval countdown probe: request at 0.5 s with 2 s countdown -> "
            f"`{calc['approval_countdown']['state_after_request']}`, remaining "
            f"`{calc['approval_countdown']['countdown_at_request_s']} s`; at deadline 2.5 s executed "
            f"`{calc['approval_countdown']['expired_action']}` with fallback flags "
            f"`{calc['approval_countdown']['site_fallback_flags']}`. Four-second case remaining at 5.5 s = "
            f"`{calc['approval_countdown']['four_second_remaining_at_5_5_s']} s`, at 6.0 s executed "
            f"`{calc['approval_countdown']['four_second_expired_at_6_s']['executed_action']}`."
        ),
        (
            f"- HMI latency `min(200, 120 + 8*visible)`: `{calc['hmi_latency_ms_by_visible_count']}` ms for visible "
            "counts 0, 3, 8, 12, 16; critical alerts are never suppressed even when latency reaches the 200 ms cap."
        ),
        (
            f"- Mission final active task `{calc['mission_priority']['final_active_task']}`, priority list "
            f"`{calc['mission_priority']['priority_list']}`, allocation `{calc['mission_priority']['sensor_allocation']}`, "
            f"allocation_valid = {_fmt(calc['mission_priority']['allocation_valid'])}."
        ),
        (
            f"- Energy emergency scenario selected `{calc['energy_thresholds']['emergency_scenario_action']}` at "
            f"`{calc['energy_thresholds']['emergency_scenario_site']}`; critical fraction "
            f"`{calc['energy_thresholds']['critical_fraction']}`, early-return margin "
            f"`{calc['energy_thresholds']['early_return_margin_m']} m`."
        ),
        (
            f"- DAA authority probes: VLOS clear = `{calc['daa_authority']['vlos_clear']}`, VLOS conflict = "
            f"`{calc['daa_authority']['vlos_conflict']}`, BVLOS conflict scenario = "
            f"`{calc['daa_authority']['bvlos_conflict_scenario']}`."
        ),
        "",
        "## Deterministic scenario matrix (14 scenarios)",
        "",
        "All scenarios are deterministic discrete-time scripts at the indicated `dt`; no randomness is used.",
        "Each row evaluates scenario-specific pass/fail checks from the actual state-machine outputs.",
        "",
        "| Scenario | Kind | Steps | Events | All checks | Failsafe steps | Final authority | Final failsafe | Trigger source | Final phase | Backup site |",
        "| :--- | :--- | ---: | ---: | :--- | ---: | :--- | :--- | :--- | :--- | :--- |",
    ]
    for name in SCENARIO_NAMES:
        result = results[name]
        final = result.final
        fs_steps = sum(1 for output in result.outputs if output.failsafe.active)
        lines.append(
            "| "
            + " | ".join(
                [
                    name,
                    result.definition.kind,
                    str(len(result.times)),
                    str(len(result.events)),
                    _fmt(result.metrics["all_checks_pass"]),
                    str(fs_steps),
                    final.authority.state,
                    final.failsafe.action,
                    final.failsafe.trigger_source,
                    final.mission.phase,
                    final.failsafe.backup_site_id or "—",
                ]
            )
            + " |"
        )
    lines += ["", "## Scenario checks and interpretation", ""]
    interpretation = [
        (
            "mission_nominal",
            (
                "Mission phase progression, priority task list, sensor allocation, and NOMINAL civil fleet "
                "sharing all pass; no failsafe or operator alerts occur."
            ),
        ),
        (
            "hitl_approval_approved",
            (
                "HITL RTB request enters APPROVAL_PENDING with generated approval ID; countdown decreases; "
                "authenticated approval executes RTB once and returns HITL_READY while the operator directive "
                "activates failsafe RTB."
            ),
        ),
        (
            "hitl_countdown_expired",
            (
                "Unanswered HITL RTB request expires at its 4 s deadline and executes the declared RTB default "
                "action; countdown is 0.5 s at t=5.5 s and expires at t=6.0 s."
            ),
        ),
        (
            "authority_transfer_reclaim",
            (
                "Authenticated takeover cancels pending approval and blocks RTB; reclaim with link valid "
                "transfers to HOTL, after which MISSION_TASK_CHANGE executes without approval and rotates "
                "active task TASK-A -> TASK-B."
            ),
        ),
        (
            "authority_invalid_failsafe",
            (
                "Invalid/ambiguous authority enters INVALID_SAFE, cancels pending approval, blocks commands, "
                "triggers HOLD with mission suspension, and does not auto-recover when authority becomes "
                "valid; explicit takeover is required."
            ),
        ),
        (
            "datalink_loss_rtb",
            (
                "Link age/packet/auth score decays below threshold and age exceeds 3 s; deterministic backup "
                "plan selects RTB to HOME-PAD at first loss t=3.5 s."
            ),
        ),
        (
            "datalink_loss_energy_low",
            (
                "Energy early-return RTB and datalink-loss RTB are both logged; deterministic source ordering "
                "selects ENERGY while executing RTB to HOME-PAD and avoiding unnecessary emergency landing."
            ),
        ),
        (
            "energy_emergency_land",
            (
                "Critical energy reserve outranks early-return RTB by priority 2 vs 6; selected action is "
                "EMERGENCY_LAND at emergency site EMERG-SAFE-1."
            ),
        ),
        (
            "weather_geofence_priority",
            (
                "Geofence containment priority 4 outranks weather RTB priority 6; both triggers are logged, "
                "mission tasks are suspended, and backup site HOME-PAD is recorded."
            ),
        ),
        (
            "daa_avoid_bvlos",
            (
                "BVLOS DAA conflict executes DAA_AVOID priority 3 under autonomous authority; display shows "
                "separation recommendation only, with no targeting/engagement path."
            ),
        ),
        (
            "landing_go_around",
            (
                "Landing go-around criterion executes GO_AROUND priority 5 with HOME-PAD backup and matching "
                "HMI landing status."
            ),
        ),
        (
            "manual_takeover_termination",
            (
                "Physical takeover persists after switch release; validated termination latches motor cutoff, "
                "neutral surfaces, zero VTOL thrust, and feedback; bad ground reset is rejected and authorised "
                "on-ground reset clears the latch."
            ),
        ),
        (
            "fleet_sharing_civil_standalone",
            (
                "Fleet sharing moves NOMINAL -> DEGRADED (non-civil EFFECTORS peer rejected) -> UNAVAILABLE "
                "standalone; mission/allocation and safety remain unaffected."
            ),
        ),
        (
            "hmi_benchmark_alerts",
            (
                "Scripted alert burst preserves all critical alerts, caps noncritical at 8, bounds display "
                "latency at <=200 ms, applies operator acknowledgement, and accepts the override/RTB/termination "
                "command sequence within <=2 actions and <=3 s with confirmation feedback."
            ),
        ),
    ]
    for name, text in interpretation:
        checks_obj = results[name].metrics.get("checks", {})
        checks = checks_obj if isinstance(checks_obj, dict) else {}
        failed = [key for key, value in checks.items() if not value]
        lines.append(
            f"- **{name}** — {text} Checks passed: `{len(checks) - len(failed)}/{len(checks)}`; "
            f"failed: `{failed or 'none'}`."
        )
    lines += ["", "## Detailed metrics highlights", ""]
    highlights = [
        (
            "mission_nominal",
            [
                "phase_sequence",
                "final_active_task",
                "priority_list",
                "sensor_allocation",
                "final_fleet_status",
                "final_standalone",
                "failsafe_active_steps",
                "final_alert_count",
            ],
        ),
        (
            "hitl_approval_approved",
            [
                "pending_steps",
                "countdown_at_2_5_s",
                "request_display_confirmation",
                "approve_display_confirmation",
                "final_executed_action",
                "final_phase",
            ],
        ),
        (
            "hitl_countdown_expired",
            [
                "pending_steps",
                "countdown_at_request_s",
                "countdown_before_expiry_s",
                "expired_default_action",
                "final_failsafe_action",
                "final_phase",
            ],
        ),
        (
            "authority_transfer_reclaim",
            [
                "initial_approval_id",
                "takeover_state",
                "rtb_while_manual_reason",
                "reclaim_state",
                "reclaim_transfer_state",
                "final_active_task",
            ],
        ),
        (
            "authority_invalid_failsafe",
            [
                "invalid_state_steps",
                "hold_during_invalid_steps",
                "rejected_command_reason",
                "final_authority_state",
                "final_failsafe_action",
                "final_phase",
            ],
        ),
        (
            "datalink_loss_rtb",
            [
                "first_link_loss_time_s",
                "link_score_at_loss",
                "final_link_score",
                "final_link_age_s",
                "final_failsafe_action",
                "backup_site",
            ],
        ),
        (
            "datalink_loss_energy_low",
            [
                "dual_trigger_steps",
                "final_trigger_sources",
                "final_trigger_actions",
                "final_failsafe_action",
                "backup_site",
            ],
        ),
        (
            "energy_emergency_land",
            [
                "final_priority",
                "final_failsafe_action",
                "final_trigger_source",
                "backup_site",
                "trigger_actions",
                "critical_alert_count",
            ],
        ),
        (
            "weather_geofence_priority",
            [
                "final_priority",
                "final_failsafe_action",
                "final_trigger_source",
                "trigger_count",
                "trigger_sources",
                "backup_site",
            ],
        ),
        (
            "daa_avoid_bvlos",
            [
                "final_priority",
                "final_failsafe_action",
                "final_trigger_source",
                "daa_authority",
                "daa_min_separation_m",
                "backup_site",
            ],
        ),
        (
            "landing_go_around",
            [
                "final_priority",
                "final_failsafe_action",
                "final_trigger_source",
                "hmi_landing_status",
                "backup_site",
            ],
        ),
        (
            "manual_takeover_termination",
            [
                "latched_steps",
                "termination_safing_feedback",
                "bad_reset_flags",
                "good_reset_flags",
                "final_authority_state",
                "final_failsafe_action",
            ],
        ),
        (
            "fleet_sharing_civil_standalone",
            [
                "fleet_status_sequence",
                "rejected_kind_steps",
                "final_fleet_status",
                "final_standalone",
                "final_active_task",
            ],
        ),
        (
            "hmi_benchmark_alerts",
            [
                "max_display_latency_ms",
                "min_display_latency_ms",
                "max_alert_count",
                "max_visible_alerts",
                "max_dropped_alerts",
                "accepted_command_kinds",
                "max_command_actions",
                "max_command_elapsed_s",
                "final_display_confirmation",
            ],
        ),
    ]
    for name, keys in highlights:
        metrics = results[name].metrics
        lines.append(
            "- **"
            + name
            + "**: "
            + "; ".join(f"`{key}={_fmt(metrics.get(key))}`" for key in keys)
            + "."
        )
    lines += [
        "",
        "## Scope notes and limitations",
        "",
        "- P7 is a deterministic supervision/state-machine reference simulation, not a flight-test, HIL, or certification result.",
        "- P6 is consumed through a fail-closed read-only adapter; no cargo-release command is present or tested as an output.",
        "- The HMI benchmark is a scripted alert/command benchmark only; it is not a human-factors trial or measured avionics latency.",
        "- External MAVLink/ROS 2 bridges are not integrated in this P7 evidence run; these scenarios cover the autonomy supervisor, authority, failsafe, manual-safety, and HMI models.",
        "- Native MATLAB/Simulink was not executed locally; GNU Octave executed the MATLAB-compatible cross-check script.",
        "",
        "## Figures",
        "",
        "- `p7_authority_timeline.png`: authority states, approval countdown, takeover/reclaim, invalid-safe, and termination latch timelines",
        "- `p7_failsafe_arbitration.png`: priority map, link-health decay, geofence/weather and energy arbitration, dual-trigger timeline",
        "- `p7_mission_fleet.png`: mission phase progression, fleet sharing transitions, task rotation, and resource allocation",
        "- `p7_hmi_benchmark.png`: alert prioritisation/suppression, latency cap, burst severity/acknowledgement, command timing limits",
        "",
        "## MATLAB/Octave cross-check",
        "",
    ]
    octave = summary.get("octave_crosscheck")
    if isinstance(octave, dict):
        lines += [
            "GNU Octave 8.4.0 executed `07-mission-autonomy-and-failsafe/matlab/run_p7_octave.m`; JSON outputs are",
            "included in `p7_octave_results.json` and cross-checked by `tests/test_p7_matlab_crosscheck.py`.",
            "",
            "| Quantity | Octave/MATLAB value |",
            "| :--- | ---: |",
        ]
        for key, value in octave.items():
            lines.append(f"| `{key}` | `{_fmt(value)}` |")
        lines.append("")
    else:
        lines += [
            "No local Octave JSON was present at generation time; run `make OCTAVE=octave p7-octave`.",
            "",
        ]
    lines += [
        "No certification, hardware, HIL/Iron Bird, flight-test, release-authorization, weapon/effector, or targeting claim is made.",
        "",
    ]
    (OUT_DIR / "p7_results.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    definitions = build_scenario_catalogue()
    results = run_all_scenarios()
    _write_csv(results)
    _write_events(results)
    _plot_authority(results)
    _plot_failsafe(results)
    _plot_mission_fleet(results)
    _plot_hmi(results)

    octave_path = OUT_DIR / "p7_octave_results.json"
    octave_reference: dict[str, object] | None = None
    if octave_path.exists():
        loaded = json.loads(octave_path.read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            octave_reference = loaded

    calculations = _worked_calculations(results)
    scenario_table: list[dict[str, object]] = []
    scenarios: dict[str, Any] = {}
    for name in SCENARIO_NAMES:
        result = results[name]
        scenario_table.append(
            {
                "scenario": name,
                "kind": result.definition.kind,
                "steps": len(result.times),
                "events": len(result.events),
                "all_checks_pass": result.metrics["all_checks_pass"],
            }
        )
        scenarios[name] = {
            "name": name,
            "description": result.definition.description,
            "kind": result.definition.kind,
            "seed": result.definition.seed,
            "duration_s": result.definition.duration_s,
            "dt_s": result.definition.dt_s,
            "steps": len(result.times),
            "events": len(result.events),
            "metrics": _flatten_metrics(result.metrics),
        }

    all_pass = all(bool(results[name].metrics["all_checks_pass"]) for name in SCENARIO_NAMES)
    summary: dict[str, Any] = {
        "phase": "P7",
        "schema": "p7-evidence-v1",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "source_sha256": _source_digest(),
        "versions": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "package": _package_version("hybrid-vtol-p7"),
            "matplotlib": _package_version("matplotlib"),
            "pytest": _package_version("pytest"),
            "mypy": _package_version("mypy"),
            "ruff": _package_version("ruff"),
            "octave": _octave_version(),
        },
        "safety_boundary": {
            "read_only_inputs": ["P6 FMS/landing/transition/safety status via fail-closed adapter"],
            "single_cargo_release_gate": "P3 FCC-local ADR-0002 fail-closed gate",
            "cargo_release_command_in_p7": False,
            "weapon_effector_targeting_path": False,
            "payload_display_monitor_only": True,
            "human_supervision_required": True,
            "conformity_claim": False,
        },
        "configuration": {
            "authority": calculations["authority_defaults"],
            "failsafe": calculations["failsafe_config"],
            "hmi": calculations["hmi_config"],
            "manual_policy": calculations["manual_policy"],
        },
        "calculations": calculations,
        "scenario_count": len(definitions),
        "scenario_table": scenario_table,
        "scenarios": scenarios,
        "totals": {
            "scenarios": len(definitions),
            "steps": sum(len(results[name].times) for name in SCENARIO_NAMES),
            "events": sum(len(results[name].events) for name in SCENARIO_NAMES),
        },
        "octave_crosscheck": octave_reference,
        "all_scenarios_pass": all_pass,
        "evidence_files": {
            "results_md": "p7_results.md",
            "summary_json": "p7_summary.json",
            "scenario_matrix_csv": "p7_scenario_matrix.csv",
            "events_jsonl": "p7_events.jsonl",
            "authority_timeline_png": "p7_authority_timeline.png",
            "failsafe_arbitration_png": "p7_failsafe_arbitration.png",
            "mission_fleet_png": "p7_mission_fleet.png",
            "hmi_benchmark_png": "p7_hmi_benchmark.png",
            "octave_results_md": "p7_octave_results.md",
            "octave_results_json": "p7_octave_results.json",
        },
    }
    (OUT_DIR / "p7_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False, default=_json_default) + "\n",
        encoding="utf-8",
    )
    _write_markdown(summary, results)


if __name__ == "__main__":
    main()
