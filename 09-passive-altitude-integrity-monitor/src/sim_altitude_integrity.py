"""Dependency-free passive altitude-integrity simulation entry point.

This script uses the deterministic scalar-altitude environment and never accesses a
barometer, pressure sensor, radar/lidar altimeter, GNSS receiver, network socket, flight
controller, or actuator. It is software simulation evidence only, not barometer, pressure,
altitude, hardware, bench, SITL, or field validation.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections.abc import Sequence
from pathlib import Path

from altitude_integrity.adapters import SimulatedAltitudeEnvironment
from altitude_integrity.core import (
    AltitudeSolverConfig,
    IntegrityConfig,
    IntegrityMode,
    MeasurementConfig,
    SourceHealthConfig,
)
from altitude_integrity.runtime import EvidenceLevel, FakeClock, RuntimeSession
from altitude_integrity.scenario import run_altitude


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run the deterministic passive altitude-integrity simulation."
    )
    parser.add_argument("--steps", type=int, default=100, help="maximum scan steps")
    parser.add_argument("--dt", type=float, default=0.25, help="scan interval in seconds")
    parser.add_argument("--seed", type=int, default=17, help="deterministic noise seed")
    parser.add_argument(
        "--initial-altitude-m",
        type=float,
        default=120.0,
        help="initial true local altitude in metres",
    )
    parser.add_argument(
        "--vertical-rate-mps",
        type=float,
        default=0.8,
        help="true vertical rate in metres per second",
    )
    parser.add_argument(
        "--noise-sigma-m",
        type=float,
        default=0.4,
        help="per-channel altitude noise sigma in metres",
    )
    parser.add_argument(
        "--uncertainty-m",
        type=float,
        default=0.6,
        help="declared one-sigma altitude uncertainty in metres",
    )
    parser.add_argument(
        "--outage-channel",
        default=None,
        help="optional barometric channel to drop during an outage",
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
        default="BAR2",
        help="barometric channel receiving the deterministic step bias",
    )
    parser.add_argument(
        "--fault-start",
        type=int,
        default=25,
        help="first step with the biased channel altitude",
    )
    parser.add_argument(
        "--fault-duration",
        type=int,
        default=12,
        help="number of steps with the biased channel altitude",
    )
    parser.add_argument(
        "--fault-bias-m",
        type=float,
        default=18.0,
        help="altitude bias injected during the step, in metres",
    )
    parser.add_argument(
        "--alert-altitude-std-m",
        type=float,
        default=1.0,
        help="altitude standard deviation that enters DEGRADED",
    )
    parser.add_argument(
        "--max-altitude-std-m",
        type=float,
        default=5.0,
        help="altitude standard deviation that latches UNTRUSTED",
    )
    parser.add_argument(
        "--altitude-jump-gate-m",
        type=float,
        default=10.0,
        help="single-scan altitude jump that latches UNTRUSTED",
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
            ("initial-altitude-m", args.initial_altitude_m),
            ("vertical-rate-mps", args.vertical_rate_mps),
            ("noise-sigma-m", args.noise_sigma_m),
            ("uncertainty-m", args.uncertainty_m),
            ("fault-bias-m", args.fault_bias_m),
            ("alert-altitude-std-m", args.alert_altitude_std_m),
            ("max-altitude-std-m", args.max_altitude_std_m),
            ("altitude-jump-gate-m", args.altitude_jump_gate_m),
        ):
            if not math.isfinite(value):
                raise ValueError(f"--{name} must be finite")
        if args.noise_sigma_m < 0.0:
            raise ValueError("--noise-sigma-m must be non-negative")
        if args.uncertainty_m <= 0.0:
            raise ValueError("--uncertainty-m must be positive")
        if args.fault_start < 0 or args.fault_duration < 0:
            raise ValueError("fault start/duration must be non-negative")
        outages = _outage_steps(args.outage_start, args.outage_duration, "outage")
        if args.outage_channel is not None and not outages:
            raise ValueError("--outage-channel requires --outage-start and positive duration")
        if outages and args.outage_channel is None:
            raise ValueError("--outage-start requires --outage-channel")
        measurement_config = MeasurementConfig()
        solver_config = AltitudeSolverConfig()
        integrity_config = IntegrityConfig(
            alert_altitude_std_m=args.alert_altitude_std_m,
            max_altitude_std_m=args.max_altitude_std_m,
            altitude_jump_gate_m=args.altitude_jump_gate_m,
        )
        timestamp_offset = 0.0
        if args.stale_measurements:
            timestamp_offset = -10.0
        elif args.future_measurements:
            timestamp_offset = 5.0
        environment = SimulatedAltitudeEnvironment(
            initial_altitude_m=args.initial_altitude_m,
            vertical_rate_mps=args.vertical_rate_mps,
            noise_sigma_m=args.noise_sigma_m,
            observation_uncertainty_m=args.uncertainty_m,
            seed=args.seed,
            timestamp_offset_s=timestamp_offset,
            outage_channel_id=args.outage_channel,
            outage_steps=outages,
            faulty_channel_id=args.fault_channel,
            step_fault_start_step=args.fault_start,
            step_fault_duration_steps=args.fault_duration,
            step_fault_bias_m=args.fault_bias_m,
        )
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    clock = FakeClock(0.0)
    try:
        runtime = RuntimeSession.create(
            "ALTITUDE",
            scenario_id="altitude-integrity-demo",
            evidence_level=EvidenceLevel.SIM,
            clock=clock,
        )
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    try:
        runtime.events.emit(
            "entrypoint.start",
            component="sim_altitude_integrity",
            data={
                "steps": args.steps,
                "dt_s": args.dt,
                "seed": args.seed,
                "initial_altitude_m": args.initial_altitude_m,
                "vertical_rate_mps": args.vertical_rate_mps,
                "noise_sigma_m": args.noise_sigma_m,
                "observation_uncertainty_m": args.uncertainty_m,
                "outage_channel_id": args.outage_channel,
                "outage_steps": list(outages),
                "fault_channel": args.fault_channel,
                "fault_start": args.fault_start,
                "fault_duration": args.fault_duration,
                "fault_bias_m": args.fault_bias_m,
                "alert_altitude_std_m": args.alert_altitude_std_m,
                "max_altitude_std_m": args.max_altitude_std_m,
                "altitude_jump_gate_m": args.altitude_jump_gate_m,
                "timestamp_offset_s": timestamp_offset,
            },
        )
        runtime.supervisor.heartbeat()
        report = run_altitude(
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
        true_altitude: float | None = None
        altitude_error: float | None = None
        if snapshot.altitude_m is not None:
            true_altitude = environment.true_altitude_m(snapshot.timestamp_s)
            altitude_error = snapshot.altitude_m - true_altitude
        runtime.events.emit(
            "entrypoint.end",
            component="sim_altitude_integrity",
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
            "kind": "altitude-integrity-sim-summary",
            "run_id": runtime.config.run_id,
            "scenario_id": runtime.config.scenario_id,
            "code_revision": runtime.config.code_revision,
            "config_hash": runtime.config.fingerprint(),
            "evidence_level": runtime.config.evidence_level.value,
            "seed": args.seed,
            "steps": report.steps,
            "max_steps": args.steps,
            "dt_s": args.dt,
            "initial_altitude_m": args.initial_altitude_m,
            "vertical_rate_mps": args.vertical_rate_mps,
            "noise_sigma_m": args.noise_sigma_m,
            "observation_uncertainty_m": args.uncertainty_m,
            "timestamp_offset_s": timestamp_offset,
            "outage_channel_id": args.outage_channel,
            "outage_steps": list(outages),
            "fault_channel": args.fault_channel,
            "fault_start": args.fault_start,
            "fault_duration": args.fault_duration,
            "fault_bias_m": args.fault_bias_m,
            "alert_altitude_std_m": args.alert_altitude_std_m,
            "max_altitude_std_m": args.max_altitude_std_m,
            "altitude_jump_gate_m": args.altitude_jump_gate_m,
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
            "final_altitude_m": snapshot.altitude_m,
            "final_true_altitude_m": true_altitude,
            "final_altitude_error_m": altitude_error,
            "final_altitude_std_m": snapshot.altitude_std_m,
            "final_residual_rms_m": snapshot.residual_rms_m,
            "final_inlier_count": snapshot.inlier_count,
            "final_total_count": snapshot.total_count,
            "final_active_channels": list(snapshot.active_channels),
            "final_faulted_channels": list(snapshot.faulted_channels),
            "final_channel_ages_s": {
                channel_id: age for channel_id, age in snapshot.channel_ages_s
            },
            "event_log": str(runtime.event_path) if runtime.event_path is not None else None,
            "note": (
                "Pure simulated scalar-altitude integrity monitor; not barometer, pressure-"
                "sensor, radar/lidar-altimeter, GNSS, hardware, bench, SITL, field, or certified "
                "vertical-navigation evidence. It is read-only and has no barometer-driver, "
                "flight-controller, network, or actuator interface."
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
