"""Dependency-free passive attitude-integrity simulation entry point.

This script uses the deterministic Euler-attitude environment and never accesses an IMU,
gyroscope, accelerometer, magnetometer, network socket, flight controller, or actuator.
It is software simulation evidence only, not IMU, inertial-sensor, attitude, hardware,
bench, SITL, or field validation.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections.abc import Sequence
from pathlib import Path

from attitude_integrity.adapters import SimulatedAttitudeEnvironment
from attitude_integrity.core import (
    AttitudeSolverConfig,
    IntegrityConfig,
    IntegrityMode,
    MeasurementConfig,
    SourceHealthConfig,
    quaternion_angle_rad,
    quaternion_from_euler,
)
from attitude_integrity.runtime import EvidenceLevel, FakeClock, RuntimeSession
from attitude_integrity.scenario import run_attitude


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run the deterministic passive attitude-integrity simulation."
    )
    parser.add_argument("--steps", type=int, default=100, help="maximum scan steps")
    parser.add_argument("--dt", type=float, default=0.25, help="scan interval in seconds")
    parser.add_argument("--seed", type=int, default=17, help="deterministic noise seed")
    parser.add_argument(
        "--initial-roll-rad",
        type=float,
        default=0.08,
        help="initial true roll angle in radians",
    )
    parser.add_argument(
        "--initial-pitch-rad",
        type=float,
        default=-0.04,
        help="initial true pitch angle in radians",
    )
    parser.add_argument(
        "--initial-yaw-rad",
        type=float,
        default=0.20,
        help="initial true yaw angle in radians",
    )
    parser.add_argument(
        "--roll-rate-rad-s",
        type=float,
        default=0.03,
        help="true roll rate in radians per second",
    )
    parser.add_argument(
        "--pitch-rate-rad-s",
        type=float,
        default=0.02,
        help="true pitch rate in radians per second",
    )
    parser.add_argument(
        "--yaw-rate-rad-s",
        type=float,
        default=0.06,
        help="true yaw rate in radians per second",
    )
    parser.add_argument(
        "--noise-sigma-rad",
        type=float,
        default=0.008,
        help="per-channel attitude noise sigma in radians",
    )
    parser.add_argument(
        "--uncertainty-rad",
        type=float,
        default=0.012,
        help="declared one-sigma attitude uncertainty in radians",
    )
    parser.add_argument(
        "--outage-channel",
        default=None,
        help="optional inertial channel to drop during an outage",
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
        default="IMU2",
        help="inertial channel receiving the deterministic yaw step bias",
    )
    parser.add_argument(
        "--fault-start",
        type=int,
        default=25,
        help="first step with the biased channel attitude",
    )
    parser.add_argument(
        "--fault-duration",
        type=int,
        default=12,
        help="number of steps with the biased channel attitude",
    )
    parser.add_argument(
        "--fault-bias-rad",
        type=float,
        default=0.45,
        help="yaw bias injected during the step, in radians",
    )
    parser.add_argument(
        "--alert-attitude-std-rad",
        type=float,
        default=0.05,
        help="attitude standard deviation that enters DEGRADED",
    )
    parser.add_argument(
        "--max-attitude-std-rad",
        type=float,
        default=0.20,
        help="attitude standard deviation that latches UNTRUSTED",
    )
    parser.add_argument(
        "--attitude-jump-gate-rad",
        type=float,
        default=0.75,
        help="single-scan attitude jump that latches UNTRUSTED",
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


def _attitude_error_rad(
    environment: SimulatedAttitudeEnvironment,
    timestamp_s: float,
    roll_rad: float,
    pitch_rad: float,
    yaw_rad: float,
) -> tuple[float, float, float, float]:
    true_roll, true_pitch, true_yaw = environment.true_attitude_rad(timestamp_s)
    estimate = quaternion_from_euler(roll_rad, pitch_rad, yaw_rad)
    truth = quaternion_from_euler(true_roll, true_pitch, true_yaw)
    error = quaternion_angle_rad(estimate, truth)
    return true_roll, true_pitch, true_yaw, error


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.steps <= 0:
            raise ValueError("--steps must be positive")
        if not math.isfinite(args.dt) or args.dt <= 0.0:
            raise ValueError("--dt must be finite and positive")
        for name, value in (
            ("initial-roll-rad", args.initial_roll_rad),
            ("initial-pitch-rad", args.initial_pitch_rad),
            ("initial-yaw-rad", args.initial_yaw_rad),
            ("roll-rate-rad-s", args.roll_rate_rad_s),
            ("pitch-rate-rad-s", args.pitch_rate_rad_s),
            ("yaw-rate-rad-s", args.yaw_rate_rad_s),
            ("noise-sigma-rad", args.noise_sigma_rad),
            ("uncertainty-rad", args.uncertainty_rad),
            ("fault-bias-rad", args.fault_bias_rad),
            ("alert-attitude-std-rad", args.alert_attitude_std_rad),
            ("max-attitude-std-rad", args.max_attitude_std_rad),
            ("attitude-jump-gate-rad", args.attitude_jump_gate_rad),
        ):
            if not math.isfinite(value):
                raise ValueError(f"--{name} must be finite")
        if args.noise_sigma_rad < 0.0:
            raise ValueError("--noise-sigma-rad must be non-negative")
        if args.uncertainty_rad <= 0.0:
            raise ValueError("--uncertainty-rad must be positive")
        if args.fault_start < 0 or args.fault_duration < 0:
            raise ValueError("fault start/duration must be non-negative")
        outages = _outage_steps(args.outage_start, args.outage_duration, "outage")
        if args.outage_channel is not None and not outages:
            raise ValueError("--outage-channel requires --outage-start and positive duration")
        if outages and args.outage_channel is None:
            raise ValueError("--outage-start requires --outage-channel")
        measurement_config = MeasurementConfig()
        solver_config = AttitudeSolverConfig()
        integrity_config = IntegrityConfig(
            alert_attitude_std_rad=args.alert_attitude_std_rad,
            max_attitude_std_rad=args.max_attitude_std_rad,
            attitude_jump_gate_rad=args.attitude_jump_gate_rad,
        )
        timestamp_offset = 0.0
        if args.stale_measurements:
            timestamp_offset = -10.0
        elif args.future_measurements:
            timestamp_offset = 5.0
        environment = SimulatedAttitudeEnvironment(
            initial_roll_rad=args.initial_roll_rad,
            initial_pitch_rad=args.initial_pitch_rad,
            initial_yaw_rad=args.initial_yaw_rad,
            roll_rate_rad_s=args.roll_rate_rad_s,
            pitch_rate_rad_s=args.pitch_rate_rad_s,
            yaw_rate_rad_s=args.yaw_rate_rad_s,
            noise_sigma_rad=args.noise_sigma_rad,
            observation_uncertainty_rad=args.uncertainty_rad,
            seed=args.seed,
            timestamp_offset_s=timestamp_offset,
            outage_channel_id=args.outage_channel,
            outage_steps=outages,
            faulty_channel_id=args.fault_channel,
            step_fault_start_step=args.fault_start,
            step_fault_duration_steps=args.fault_duration,
            step_fault_bias_rad=args.fault_bias_rad,
        )
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    clock = FakeClock(0.0)
    try:
        runtime = RuntimeSession.create(
            "ATTITUDE",
            scenario_id="attitude-integrity-demo",
            evidence_level=EvidenceLevel.SIM,
            clock=clock,
        )
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    try:
        runtime.events.emit(
            "entrypoint.start",
            component="sim_attitude_integrity",
            data={
                "steps": args.steps,
                "dt_s": args.dt,
                "seed": args.seed,
                "initial_roll_rad": args.initial_roll_rad,
                "initial_pitch_rad": args.initial_pitch_rad,
                "initial_yaw_rad": args.initial_yaw_rad,
                "roll_rate_rad_s": args.roll_rate_rad_s,
                "pitch_rate_rad_s": args.pitch_rate_rad_s,
                "yaw_rate_rad_s": args.yaw_rate_rad_s,
                "noise_sigma_rad": args.noise_sigma_rad,
                "observation_uncertainty_rad": args.uncertainty_rad,
                "outage_channel_id": args.outage_channel,
                "outage_steps": list(outages),
                "fault_channel": args.fault_channel,
                "fault_start": args.fault_start,
                "fault_duration": args.fault_duration,
                "fault_bias_rad": args.fault_bias_rad,
                "alert_attitude_std_rad": args.alert_attitude_std_rad,
                "max_attitude_std_rad": args.max_attitude_std_rad,
                "attitude_jump_gate_rad": args.attitude_jump_gate_rad,
                "timestamp_offset_s": timestamp_offset,
            },
        )
        runtime.supervisor.heartbeat()
        report = run_attitude(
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
        true_roll: float | None = None
        true_pitch: float | None = None
        true_yaw: float | None = None
        attitude_error: float | None = None
        if (
            snapshot.roll_rad is not None
            and snapshot.pitch_rad is not None
            and snapshot.yaw_rad is not None
        ):
            true_roll, true_pitch, true_yaw, attitude_error = _attitude_error_rad(
                environment,
                snapshot.timestamp_s,
                snapshot.roll_rad,
                snapshot.pitch_rad,
                snapshot.yaw_rad,
            )
        runtime.events.emit(
            "entrypoint.end",
            component="sim_attitude_integrity",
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
            "kind": "attitude-integrity-sim-summary",
            "run_id": runtime.config.run_id,
            "scenario_id": runtime.config.scenario_id,
            "code_revision": runtime.config.code_revision,
            "config_hash": runtime.config.fingerprint(),
            "evidence_level": runtime.config.evidence_level.value,
            "seed": args.seed,
            "steps": report.steps,
            "max_steps": args.steps,
            "dt_s": args.dt,
            "initial_roll_rad": args.initial_roll_rad,
            "initial_pitch_rad": args.initial_pitch_rad,
            "initial_yaw_rad": args.initial_yaw_rad,
            "roll_rate_rad_s": args.roll_rate_rad_s,
            "pitch_rate_rad_s": args.pitch_rate_rad_s,
            "yaw_rate_rad_s": args.yaw_rate_rad_s,
            "noise_sigma_rad": args.noise_sigma_rad,
            "observation_uncertainty_rad": args.uncertainty_rad,
            "timestamp_offset_s": timestamp_offset,
            "outage_channel_id": args.outage_channel,
            "outage_steps": list(outages),
            "fault_channel": args.fault_channel,
            "fault_start": args.fault_start,
            "fault_duration": args.fault_duration,
            "fault_bias_rad": args.fault_bias_rad,
            "alert_attitude_std_rad": args.alert_attitude_std_rad,
            "max_attitude_std_rad": args.max_attitude_std_rad,
            "attitude_jump_gate_rad": args.attitude_jump_gate_rad,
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
            "final_roll_rad": snapshot.roll_rad,
            "final_pitch_rad": snapshot.pitch_rad,
            "final_yaw_rad": snapshot.yaw_rad,
            "final_true_roll_rad": true_roll,
            "final_true_pitch_rad": true_pitch,
            "final_true_yaw_rad": true_yaw,
            "final_attitude_error_rad": attitude_error,
            "final_attitude_std_rad": snapshot.attitude_std_rad,
            "final_residual_rms_rad": snapshot.residual_rms_rad,
            "final_inlier_count": snapshot.inlier_count,
            "final_total_count": snapshot.total_count,
            "final_active_channels": list(snapshot.active_channels),
            "final_faulted_channels": list(snapshot.faulted_channels),
            "final_channel_ages_s": {
                channel_id: age for channel_id, age in snapshot.channel_ages_s
            },
            "event_log": str(runtime.event_path) if runtime.event_path is not None else None,
            "note": (
                "Pure simulated attitude and inertial-channel integrity monitor; not IMU, "
                "gyroscope, accelerometer, inertial-sensor, magnetometer, hardware, bench, "
                "SITL, field, or certified attitude/navigation evidence. It is read-only "
                "and has no IMU-driver, flight-controller, network, or actuator interface."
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
