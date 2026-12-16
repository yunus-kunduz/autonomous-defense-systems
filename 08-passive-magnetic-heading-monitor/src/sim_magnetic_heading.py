"""Dependency-free passive magnetic-heading simulation entry point.

This script uses the deterministic horizontal-field environment and never accesses a
magnetometer, magnetic-field generator, network socket, RF interface, or actuator. It is
software simulation evidence only, not magnetic, hardware, bench, or field validation.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections.abc import Sequence
from pathlib import Path

from magnetic_heading.adapters import SimulatedMagneticEnvironment
from magnetic_heading.core import (
    HeadingSolverConfig,
    IntegrityConfig,
    IntegrityMode,
    MeasurementConfig,
    SourceHealthConfig,
)
from magnetic_heading.runtime import EvidenceLevel, FakeClock, RuntimeSession
from magnetic_heading.scenario import run_magnetic


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run the deterministic passive magnetic-heading simulation."
    )
    parser.add_argument("--steps", type=int, default=100, help="maximum scan steps")
    parser.add_argument("--dt", type=float, default=0.25, help="scan interval in seconds")
    parser.add_argument("--seed", type=int, default=17, help="deterministic noise seed")
    parser.add_argument(
        "--initial-heading-deg",
        type=float,
        default=35.0,
        help="initial true heading clockwise from true north",
    )
    parser.add_argument(
        "--heading-rate-deg-per-s",
        type=float,
        default=1.0,
        help="true heading rate in degrees per second",
    )
    parser.add_argument(
        "--declination-deg",
        type=float,
        default=4.0,
        help="east-positive magnetic declination in degrees",
    )
    parser.add_argument(
        "--field-strength-ut",
        type=float,
        default=20.0,
        help="horizontal magnetic field strength in microtesla",
    )
    parser.add_argument(
        "--noise-sigma-ut",
        type=float,
        default=0.15,
        help="per-component field noise sigma in microtesla",
    )
    parser.add_argument(
        "--uncertainty-ut",
        type=float,
        default=0.22,
        help="declared one-sigma component uncertainty in microtesla",
    )
    parser.add_argument(
        "--outage-channel",
        default=None,
        help="optional magnetometer channel to drop during an outage",
    )
    parser.add_argument(
        "--outage-start",
        type=int,
        default=None,
        help="first step of the selected channel outage",
    )
    parser.add_argument(
        "--outage-duration",
        type=int,
        default=0,
        help="number of steps of the selected channel outage",
    )
    parser.add_argument(
        "--fault-channel",
        default="MAG2",
        help="magnetometer channel receiving the deterministic step bias",
    )
    parser.add_argument(
        "--fault-start",
        type=int,
        default=25,
        help="first step with the biased channel field vector",
    )
    parser.add_argument(
        "--fault-duration",
        type=int,
        default=12,
        help="number of steps with the biased channel field vector",
    )
    parser.add_argument(
        "--fault-bias-bx-ut",
        type=float,
        default=7.0,
        help="body-forward field bias injected during the step, in microtesla",
    )
    parser.add_argument(
        "--fault-bias-by-ut",
        type=float,
        default=-5.0,
        help="body-right field bias injected during the step, in microtesla",
    )
    parser.add_argument(
        "--alert-heading-std-deg",
        type=float,
        default=1.0,
        help="heading standard deviation that enters DEGRADED",
    )
    parser.add_argument(
        "--max-heading-std-deg",
        type=float,
        default=5.0,
        help="heading standard deviation that latches UNTRUSTED",
    )
    parser.add_argument(
        "--heading-jump-gate-deg",
        type=float,
        default=30.0,
        help="single-scan heading jump that latches UNTRUSTED",
    )
    timestamp_group = parser.add_mutually_exclusive_group()
    timestamp_group.add_argument(
        "--stale-measurements",
        action="store_true",
        help="timestamp every observation ten seconds in the past",
    )
    timestamp_group.add_argument(
        "--future-measurements",
        action="store_true",
        help="timestamp every observation five seconds in the future",
    )
    parser.add_argument("--output", help="optional path for the JSON run summary")
    return parser


def _outage_steps(start: int | None, duration: int, name: str) -> tuple[int, ...]:
    if start is None:
        if duration != 0:
            raise ValueError(f"--{name}-duration requires --{name}-start")
        return ()
    if start < 0 or duration <= 0:
        raise ValueError(f"--{name}-start must be non-negative and duration positive")
    return tuple(range(start, start + duration))


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.steps <= 0:
            raise ValueError("--steps must be positive")
        if not math.isfinite(args.dt) or args.dt <= 0.0:
            raise ValueError("--dt must be finite and positive")
        for name, value in (
            ("initial-heading-deg", args.initial_heading_deg),
            ("heading-rate-deg-per-s", args.heading_rate_deg_per_s),
            ("declination-deg", args.declination_deg),
            ("field-strength-ut", args.field_strength_ut),
            ("noise-sigma-ut", args.noise_sigma_ut),
            ("uncertainty-ut", args.uncertainty_ut),
            ("fault-bias-bx-ut", args.fault_bias_bx_ut),
            ("fault-bias-by-ut", args.fault_bias_by_ut),
            ("alert-heading-std-deg", args.alert_heading_std_deg),
            ("max-heading-std-deg", args.max_heading_std_deg),
            ("heading-jump-gate-deg", args.heading_jump_gate_deg),
        ):
            if not math.isfinite(value):
                raise ValueError(f"--{name} must be finite")
        if args.field_strength_ut <= 0.0:
            raise ValueError("--field-strength-ut must be positive")
        if args.noise_sigma_ut < 0.0:
            raise ValueError("--noise-sigma-ut must be non-negative")
        if args.uncertainty_ut <= 0.0:
            raise ValueError("--uncertainty-ut must be positive")
        if args.fault_start < 0 or args.fault_duration < 0:
            raise ValueError("fault start/duration must be non-negative")
        outages = _outage_steps(args.outage_start, args.outage_duration, "outage")
        if args.outage_channel is not None and not outages:
            raise ValueError("--outage-channel requires --outage-start and positive duration")
        if outages and args.outage_channel is None:
            raise ValueError("--outage-start requires --outage-channel")
        measurement_config = MeasurementConfig()
        solver_config = HeadingSolverConfig(declination_deg=args.declination_deg)
        integrity_config = IntegrityConfig(
            alert_heading_std_deg=args.alert_heading_std_deg,
            max_heading_std_deg=args.max_heading_std_deg,
            heading_jump_gate_deg=args.heading_jump_gate_deg,
        )
        timestamp_offset = 0.0
        if args.stale_measurements:
            timestamp_offset = -10.0
        elif args.future_measurements:
            timestamp_offset = 5.0
        environment = SimulatedMagneticEnvironment(
            initial_heading_deg=args.initial_heading_deg,
            heading_rate_deg_per_s=args.heading_rate_deg_per_s,
            declination_deg=args.declination_deg,
            field_strength_ut=args.field_strength_ut,
            noise_sigma_ut=args.noise_sigma_ut,
            observation_uncertainty_ut=args.uncertainty_ut,
            seed=args.seed,
            timestamp_offset_s=timestamp_offset,
            outage_channel_id=args.outage_channel,
            outage_steps=outages,
            faulty_channel_id=args.fault_channel,
            step_fault_start_step=args.fault_start,
            step_fault_duration_steps=args.fault_duration,
            step_fault_bias_bx_ut=args.fault_bias_bx_ut,
            step_fault_bias_by_ut=args.fault_bias_by_ut,
        )
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    clock = FakeClock(0.0)
    try:
        runtime = RuntimeSession.create(
            "MAGNETIC",
            scenario_id="magnetic-heading-demo",
            evidence_level=EvidenceLevel.SIM,
            clock=clock,
        )
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    try:
        runtime.events.emit(
            "entrypoint.start",
            component="sim_magnetic_heading",
            data={
                "steps": args.steps,
                "dt_s": args.dt,
                "seed": args.seed,
                "initial_heading_deg": args.initial_heading_deg,
                "heading_rate_deg_per_s": args.heading_rate_deg_per_s,
                "declination_deg": args.declination_deg,
                "field_strength_ut": args.field_strength_ut,
                "noise_sigma_ut": args.noise_sigma_ut,
                "observation_uncertainty_ut": args.uncertainty_ut,
                "outage_channel_id": args.outage_channel,
                "outage_steps": list(outages),
                "fault_channel": args.fault_channel,
                "fault_start": args.fault_start,
                "fault_duration": args.fault_duration,
                "fault_bias_bx_ut": args.fault_bias_bx_ut,
                "fault_bias_by_ut": args.fault_bias_by_ut,
                "alert_heading_std_deg": args.alert_heading_std_deg,
                "max_heading_std_deg": args.max_heading_std_deg,
                "heading_jump_gate_deg": args.heading_jump_gate_deg,
                "timestamp_offset_s": timestamp_offset,
            },
        )
        runtime.supervisor.heartbeat()
        report = run_magnetic(
            environment,
            runtime.supervisor,
            runtime.events,
            clock,
            environment.channels,
            measurement_config=measurement_config,
            solver_config=solver_config,
            integrity_config=integrity_config,
            health_config=SourceHealthConfig(source_timeout_s=2.5),
            dt_s=args.dt,
            max_steps=args.steps,
            wait_fn=clock.advance,
        )
        snapshot = report.final_snapshot
        true_heading: float | None = None
        heading_error: float | None = None
        if snapshot.heading_deg is not None:
            true_heading = environment.true_heading_deg(snapshot.timestamp_s)
            heading_error = (snapshot.heading_deg - true_heading + 180.0) % 360.0 - 180.0
        runtime.events.emit(
            "entrypoint.end",
            component="sim_magnetic_heading",
            data={
                "final_state": report.final_state,
                "degraded_reason": report.degraded_reason,
                "final_mode": snapshot.mode.value,
                "final_reason": snapshot.reason,
                "fault_events": report.fault_events,
                "recovery_events": report.recovery_events,
            },
        )
        summary: dict[str, object] = {
            "schema_version": "1.0",
            "kind": "magnetic-heading-sim-summary",
            "run_id": runtime.config.run_id,
            "scenario_id": runtime.config.scenario_id,
            "code_revision": runtime.config.code_revision,
            "config_hash": runtime.config.fingerprint(),
            "evidence_level": runtime.config.evidence_level.value,
            "seed": args.seed,
            "steps": report.steps,
            "max_steps": args.steps,
            "dt_s": args.dt,
            "initial_heading_deg": args.initial_heading_deg,
            "heading_rate_deg_per_s": args.heading_rate_deg_per_s,
            "declination_deg": args.declination_deg,
            "field_strength_ut": args.field_strength_ut,
            "noise_sigma_ut": args.noise_sigma_ut,
            "observation_uncertainty_ut": args.uncertainty_ut,
            "timestamp_offset_s": timestamp_offset,
            "outage_channel_id": args.outage_channel,
            "outage_steps": list(outages),
            "fault_channel": args.fault_channel,
            "fault_start": args.fault_start,
            "fault_duration": args.fault_duration,
            "fault_bias_bx_ut": args.fault_bias_bx_ut,
            "fault_bias_by_ut": args.fault_bias_by_ut,
            "alert_heading_std_deg": args.alert_heading_std_deg,
            "max_heading_std_deg": args.max_heading_std_deg,
            "heading_jump_gate_deg": args.heading_jump_gate_deg,
            "final_state": report.final_state,
            "degraded_reason": report.degraded_reason,
            "accepted_measurements": report.accepted_measurements,
            "rejected_measurements": report.rejected_measurements,
            "mode_events": report.mode_events,
            "fault_events": report.fault_events,
            "recovery_events": report.recovery_events,
            "highest_mode": report.highest_mode.value,
            "final_mode": snapshot.mode.value,
            "final_reason": snapshot.reason,
            "final_initialized": snapshot.initialized,
            "final_heading_deg": snapshot.heading_deg,
            "final_true_heading_deg": true_heading,
            "final_heading_error_deg": heading_error,
            "final_heading_std_deg": snapshot.heading_std_deg,
            "final_residual_rms_ut": snapshot.residual_rms_ut,
            "final_field_strength_ut": snapshot.field_strength_ut,
            "final_inlier_count": snapshot.inlier_count,
            "final_total_count": snapshot.total_count,
            "final_active_channels": list(snapshot.active_channels),
            "final_faulted_channels": list(snapshot.faulted_channels),
            "final_channel_ages_s": {
                channel_id: age for channel_id, age in snapshot.channel_ages_s
            },
            "event_log": str(runtime.event_path) if runtime.event_path is not None else None,
            "note": (
                "Pure simulated horizontal-field magnetic-heading monitor; not magnetometer, "
                "magnetic-field-generation, anomaly-detection, hardware, bench, field, RF, or "
                "effector evidence. It is read-only and has no magnetometer-driver, network, "
                "field-generation, or actuator interface."
            ),
        }
        text = json.dumps(summary, indent=2, sort_keys=True, allow_nan=False) + "\n"
        if args.output:
            output = Path(args.output)
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(text, encoding="utf-8")
            print(output)
        else:
            sys.stdout.write(text)
        return (
            0
            if report.final_state == "COMPLETE" and snapshot.mode is IntegrityMode.MONITORING
            else 1
        )
    finally:
        runtime.close()


if __name__ == "__main__":
    raise SystemExit(main())
