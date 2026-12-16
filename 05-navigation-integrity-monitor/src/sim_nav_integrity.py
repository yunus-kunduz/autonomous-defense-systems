"""Dependency-free navigation-integrity simulation entry point.

This script uses the deterministic simulated GNSS/odometry environment and never opens a
receiver, serial port, network socket, or actuator. It is software simulation evidence only,
not a GNSS/RF, bench, or field validation.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections.abc import Sequence
from pathlib import Path

from nav_integrity.adapters import (
    SimulatedNavigationEnvironment,
    default_sensor_specs,
)
from nav_integrity.core import (
    FilterConfig,
    IntegrityConfig,
    IntegrityMode,
    MeasurementConfig,
    SensorHealthConfig,
)
from nav_integrity.runtime import EvidenceLevel, FakeClock, RuntimeSession
from nav_integrity.scenario import run_navigation


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run the deterministic navigation-integrity simulation."
    )
    parser.add_argument("--steps", type=int, default=100, help="maximum scan steps")
    parser.add_argument("--dt", type=float, default=0.5, help="scan interval in seconds")
    parser.add_argument("--seed", type=int, default=11, help="deterministic noise seed")
    parser.add_argument(
        "--gnss-noise-m", type=float, default=1.2, help="GNSS position noise sigma in metres"
    )
    parser.add_argument(
        "--odometry-noise-mps",
        type=float,
        default=0.15,
        help="odometry velocity noise sigma in metres/second",
    )
    parser.add_argument("--start-north-m", type=float, default=0.0)
    parser.add_argument("--start-east-m", type=float, default=0.0)
    parser.add_argument("--velocity-north-mps", type=float, default=4.0)
    parser.add_argument("--velocity-east-mps", type=float, default=0.0)
    parser.add_argument(
        "--gnss-outage-start",
        type=int,
        default=None,
        help="first step with no GNSS report",
    )
    parser.add_argument(
        "--gnss-outage-duration",
        type=int,
        default=0,
        help="number of steps with no GNSS report",
    )
    parser.add_argument(
        "--odometry-outage-start",
        type=int,
        default=None,
        help="first step with no odometry report",
    )
    parser.add_argument(
        "--odometry-outage-duration",
        type=int,
        default=0,
        help="number of steps with no odometry report",
    )
    parser.add_argument(
        "--gnss-step-at",
        type=int,
        default=25,
        help="first step with a biased GNSS step fault",
    )
    parser.add_argument(
        "--gnss-step-duration",
        type=int,
        default=12,
        help="number of steps with the biased GNSS step fault",
    )
    parser.add_argument(
        "--gnss-step-north-m",
        type=float,
        default=30.0,
        help="north GNSS bias during the step fault",
    )
    parser.add_argument(
        "--gnss-step-east-m",
        type=float,
        default=0.0,
        help="east GNSS bias during the step fault",
    )
    timestamp_group = parser.add_mutually_exclusive_group()
    timestamp_group.add_argument(
        "--stale-measurements",
        action="store_true",
        help="timestamp every measurement ten seconds in the past",
    )
    timestamp_group.add_argument(
        "--future-measurements",
        action="store_true",
        help="timestamp every measurement five seconds in the future",
    )
    parser.add_argument("--output", help="optional path for the JSON run summary")
    return parser


def _outage_steps(start: int | None, duration: int, name: str) -> tuple[int, ...]:
    if start is None:
        if duration != 0:
            raise ValueError(f"--{name}-outage-duration requires --{name}-outage-start")
        return ()
    if start < 0 or duration <= 0:
        raise ValueError(f"--{name}-outage-start must be non-negative and duration positive")
    return tuple(range(start, start + duration))


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.steps <= 0:
            raise ValueError("--steps must be positive")
        if not math.isfinite(args.dt) or args.dt <= 0.0:
            raise ValueError("--dt must be finite and positive")
        if not math.isfinite(args.gnss_noise_m) or args.gnss_noise_m < 0.0:
            raise ValueError("--gnss-noise-m must be finite and non-negative")
        if not math.isfinite(args.odometry_noise_mps) or args.odometry_noise_mps < 0.0:
            raise ValueError("--odometry-noise-mps must be finite and non-negative")
        for name, value in (
            ("start-north-m", args.start_north_m),
            ("start-east-m", args.start_east_m),
            ("velocity-north-mps", args.velocity_north_mps),
            ("velocity-east-mps", args.velocity_east_mps),
            ("gnss-step-north-m", args.gnss_step_north_m),
            ("gnss-step-east-m", args.gnss_step_east_m),
        ):
            if not math.isfinite(value):
                raise ValueError(f"--{name} must be finite")
        if args.gnss_step_at < 0 or args.gnss_step_duration < 0:
            raise ValueError("GNSS step fault step/duration must be non-negative")
        gnss_outages = _outage_steps(args.gnss_outage_start, args.gnss_outage_duration, "gnss")
        odometry_outages = _outage_steps(
            args.odometry_outage_start, args.odometry_outage_duration, "odometry"
        )
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    clock = FakeClock(0.0)
    try:
        runtime = RuntimeSession.create(
            "NAVINT",
            scenario_id="nav-integrity-demo",
            evidence_level=EvidenceLevel.SIM,
            clock=clock,
        )
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    timestamp_offset = 0.0
    if args.stale_measurements:
        timestamp_offset = -10.0
    elif args.future_measurements:
        timestamp_offset = 5.0
    environment = SimulatedNavigationEnvironment(
        start_north_m=args.start_north_m,
        start_east_m=args.start_east_m,
        velocity_north_mps=args.velocity_north_mps,
        velocity_east_mps=args.velocity_east_mps,
        gnss_noise_sigma_m=args.gnss_noise_m,
        odometry_noise_sigma_mps=args.odometry_noise_mps,
        seed=args.seed,
        timestamp_offset_s=timestamp_offset,
        gnss_outage_steps=gnss_outages,
        odometry_outage_steps=odometry_outages,
        gnss_step_fault_start_step=args.gnss_step_at,
        gnss_step_fault_duration_steps=args.gnss_step_duration,
        gnss_step_offset_north_m=args.gnss_step_north_m,
        gnss_step_offset_east_m=args.gnss_step_east_m,
    )
    try:
        runtime.events.emit(
            "entrypoint.start",
            component="sim_nav_integrity",
            data={
                "steps": args.steps,
                "dt_s": args.dt,
                "seed": args.seed,
                "gnss_noise_sigma_m": args.gnss_noise_m,
                "odometry_noise_sigma_mps": args.odometry_noise_mps,
                "gnss_outage_steps": list(gnss_outages),
                "odometry_outage_steps": list(odometry_outages),
                "gnss_step_at": args.gnss_step_at,
                "gnss_step_duration": args.gnss_step_duration,
                "timestamp_offset_s": timestamp_offset,
            },
        )
        runtime.supervisor.heartbeat()
        report = run_navigation(
            environment,
            runtime.supervisor,
            runtime.events,
            clock,
            {spec.sensor_id: spec for spec in default_sensor_specs()},
            measurement_config=MeasurementConfig(),
            filter_config=FilterConfig(),
            integrity_config=IntegrityConfig(),
            health_config=SensorHealthConfig(sensor_timeout_s=2.5),
            dt_s=args.dt,
            max_steps=args.steps,
            wait_fn=clock.advance,
        )
        snapshot = report.final_snapshot
        final_error: float | None = None
        if snapshot.position is not None:
            final_error = snapshot.position.distance_to(
                environment.true_position(snapshot.timestamp_s)
            )
        runtime.events.emit(
            "entrypoint.end",
            component="sim_nav_integrity",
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
            "kind": "nav-integrity-sim-summary",
            "run_id": runtime.config.run_id,
            "scenario_id": runtime.config.scenario_id,
            "code_revision": runtime.config.code_revision,
            "config_hash": runtime.config.fingerprint(),
            "evidence_level": runtime.config.evidence_level.value,
            "seed": args.seed,
            "steps": report.steps,
            "max_steps": args.steps,
            "dt_s": args.dt,
            "gnss_noise_sigma_m": args.gnss_noise_m,
            "odometry_noise_sigma_mps": args.odometry_noise_mps,
            "timestamp_offset_s": timestamp_offset,
            "gnss_outage_steps": list(gnss_outages),
            "odometry_outage_steps": list(odometry_outages),
            "gnss_step_at": args.gnss_step_at,
            "gnss_step_duration": args.gnss_step_duration,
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
            "final_north_m": None if snapshot.position is None else snapshot.position.north,
            "final_east_m": None if snapshot.position is None else snapshot.position.east,
            "final_velocity_north_mps": (
                None if snapshot.velocity is None else snapshot.velocity.north
            ),
            "final_velocity_east_mps": (
                None if snapshot.velocity is None else snapshot.velocity.east
            ),
            "final_position_error_m": final_error,
            "final_position_std_m": snapshot.position_std_m,
            "final_velocity_std_mps": snapshot.velocity_std_mps,
            "final_protection_level_m": snapshot.protection_level_m,
            "final_faulted_sensors": list(snapshot.faulted_sensors),
            "final_gnss_fault": snapshot.gnss_fault,
            "final_dead_reckoning": snapshot.dead_reckoning,
            "event_log": str(runtime.event_path) if runtime.event_path is not None else None,
            "note": (
                "Pure simulated GNSS/odometry navigation-integrity monitor; not GNSS, "
                "receiver, bench, or field evidence. It is read-only and has no vehicle "
                "control or actuator interface."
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
            0 if report.final_state == "COMPLETE" and snapshot.mode is IntegrityMode.NOMINAL else 1
        )
    finally:
        runtime.close()


if __name__ == "__main__":
    raise SystemExit(main())
