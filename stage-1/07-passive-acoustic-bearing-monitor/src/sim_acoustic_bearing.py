"""Dependency-free passive acoustic-bearing simulation entry point.

This script uses the deterministic planar-wavefront TDOA environment and never opens a
microphone, audio device, network socket, RF interface, or actuator. It is software
simulation evidence only, not acoustic, hardware, bench, or field validation.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections.abc import Sequence
from pathlib import Path

from acoustic_bearing.adapters import SimulatedAcousticEnvironment
from acoustic_bearing.core import (
    BearingSolverConfig,
    IntegrityConfig,
    IntegrityMode,
    MeasurementConfig,
    SourceHealthConfig,
)
from acoustic_bearing.runtime import EvidenceLevel, FakeClock, RuntimeSession
from acoustic_bearing.scenario import run_acoustic


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run the deterministic passive acoustic-bearing simulation."
    )
    parser.add_argument("--steps", type=int, default=100, help="maximum scan steps")
    parser.add_argument("--dt", type=float, default=0.25, help="scan interval in seconds")
    parser.add_argument("--seed", type=int, default=17, help="deterministic noise seed")
    parser.add_argument(
        "--initial-bearing-deg",
        type=float,
        default=35.0,
        help="initial true far-field bearing clockwise from north",
    )
    parser.add_argument(
        "--bearing-rate-deg-per-s",
        type=float,
        default=1.0,
        help="true bearing rate in degrees per second",
    )
    parser.add_argument(
        "--noise-sigma-tdoa-s",
        type=float,
        default=25.0e-6,
        help="TDOA measurement noise sigma in seconds",
    )
    parser.add_argument(
        "--uncertainty-s",
        type=float,
        default=40.0e-6,
        help="declared one-sigma TDOA uncertainty in seconds",
    )
    parser.add_argument(
        "--speed-of-sound-m-per-s",
        type=float,
        default=343.0,
        help="planar wavefront speed of sound in metres per second",
    )
    parser.add_argument(
        "--outage-channel",
        default=None,
        help="optional microphone channel to drop during an outage",
    )
    parser.add_argument(
        "--outage-start",
        type=int,
        default=None,
        help="first step of the selected microphone outage",
    )
    parser.add_argument(
        "--outage-duration",
        type=int,
        default=0,
        help="number of steps of the selected microphone outage",
    )
    parser.add_argument(
        "--fault-channel",
        default="MIC2",
        help="microphone channel receiving the deterministic step bias",
    )
    parser.add_argument(
        "--fault-start",
        type=int,
        default=25,
        help="first step with the biased channel TDOA",
    )
    parser.add_argument(
        "--fault-duration",
        type=int,
        default=12,
        help="number of steps with the biased channel TDOA",
    )
    parser.add_argument(
        "--fault-bias-s",
        type=float,
        default=0.003,
        help="TDOA bias injected on the faulty channel during the step, in seconds",
    )
    parser.add_argument(
        "--alert-bearing-std-deg",
        type=float,
        default=5.0,
        help="bearing standard deviation that enters DEGRADED",
    )
    parser.add_argument(
        "--max-bearing-std-deg",
        type=float,
        default=15.0,
        help="bearing standard deviation that latches UNTRUSTED",
    )
    parser.add_argument(
        "--bearing-jump-gate-deg",
        type=float,
        default=60.0,
        help="single-scan bearing jump that latches UNTRUSTED",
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
            ("initial-bearing-deg", args.initial_bearing_deg),
            ("bearing-rate-deg-per-s", args.bearing_rate_deg_per_s),
            ("noise-sigma-tdoa-s", args.noise_sigma_tdoa_s),
            ("uncertainty-s", args.uncertainty_s),
            ("speed-of-sound-m-per-s", args.speed_of_sound_m_per_s),
            ("fault-bias-s", args.fault_bias_s),
            ("alert-bearing-std-deg", args.alert_bearing_std_deg),
            ("max-bearing-std-deg", args.max_bearing_std_deg),
            ("bearing-jump-gate-deg", args.bearing_jump_gate_deg),
        ):
            if not math.isfinite(value):
                raise ValueError(f"--{name} must be finite")
        if args.noise_sigma_tdoa_s < 0.0:
            raise ValueError("--noise-sigma-tdoa-s must be non-negative")
        if args.uncertainty_s <= 0.0:
            raise ValueError("--uncertainty-s must be positive")
        if args.speed_of_sound_m_per_s <= 0.0:
            raise ValueError("--speed-of-sound-m-per-s must be positive")
        if args.fault_start < 0 or args.fault_duration < 0:
            raise ValueError("fault start/duration must be non-negative")
        outages = _outage_steps(args.outage_start, args.outage_duration, "outage")
        if args.outage_channel is not None and not outages:
            raise ValueError("--outage-channel requires --outage-start and positive duration")
        if outages and args.outage_channel is None:
            raise ValueError("--outage-start requires --outage-channel")
        measurement_config = MeasurementConfig()
        solver_config = BearingSolverConfig(speed_of_sound_m_per_s=args.speed_of_sound_m_per_s)
        integrity_config = IntegrityConfig(
            alert_bearing_std_deg=args.alert_bearing_std_deg,
            max_bearing_std_deg=args.max_bearing_std_deg,
            bearing_jump_gate_deg=args.bearing_jump_gate_deg,
        )
        timestamp_offset = 0.0
        if args.stale_measurements:
            timestamp_offset = -10.0
        elif args.future_measurements:
            timestamp_offset = 5.0
        environment = SimulatedAcousticEnvironment(
            initial_bearing_deg=args.initial_bearing_deg,
            bearing_rate_deg_per_s=args.bearing_rate_deg_per_s,
            speed_of_sound_m_per_s=args.speed_of_sound_m_per_s,
            noise_sigma_tdoa_s=args.noise_sigma_tdoa_s,
            observation_uncertainty_s=args.uncertainty_s,
            seed=args.seed,
            timestamp_offset_s=timestamp_offset,
            outage_channel_id=args.outage_channel,
            outage_steps=outages,
            faulty_channel_id=args.fault_channel,
            step_fault_start_step=args.fault_start,
            step_fault_duration_steps=args.fault_duration,
            step_fault_bias_s=args.fault_bias_s,
        )
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    clock = FakeClock(0.0)
    try:
        runtime = RuntimeSession.create(
            "ACOUSTIC",
            scenario_id="acoustic-bearing-demo",
            evidence_level=EvidenceLevel.SIM,
            clock=clock,
        )
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    try:
        runtime.events.emit(
            "entrypoint.start",
            component="sim_acoustic_bearing",
            data={
                "steps": args.steps,
                "dt_s": args.dt,
                "seed": args.seed,
                "initial_bearing_deg": args.initial_bearing_deg,
                "bearing_rate_deg_per_s": args.bearing_rate_deg_per_s,
                "noise_sigma_tdoa_s": args.noise_sigma_tdoa_s,
                "observation_uncertainty_s": args.uncertainty_s,
                "speed_of_sound_m_per_s": args.speed_of_sound_m_per_s,
                "outage_channel_id": args.outage_channel,
                "outage_steps": list(outages),
                "fault_channel": args.fault_channel,
                "fault_start": args.fault_start,
                "fault_duration": args.fault_duration,
                "fault_bias_s": args.fault_bias_s,
                "alert_bearing_std_deg": args.alert_bearing_std_deg,
                "max_bearing_std_deg": args.max_bearing_std_deg,
                "bearing_jump_gate_deg": args.bearing_jump_gate_deg,
                "timestamp_offset_s": timestamp_offset,
            },
        )
        runtime.supervisor.heartbeat()
        report = run_acoustic(
            environment,
            runtime.supervisor,
            runtime.events,
            clock,
            environment.microphones,
            environment.reference_id,
            measurement_config=measurement_config,
            solver_config=solver_config,
            integrity_config=integrity_config,
            health_config=SourceHealthConfig(source_timeout_s=2.5),
            dt_s=args.dt,
            max_steps=args.steps,
            wait_fn=clock.advance,
        )
        snapshot = report.final_snapshot
        true_bearing: float | None = None
        bearing_error: float | None = None
        if snapshot.bearing_deg is not None:
            true_bearing = environment.true_bearing_deg(snapshot.timestamp_s)
            bearing_error = (snapshot.bearing_deg - true_bearing + 180.0) % 360.0 - 180.0
        runtime.events.emit(
            "entrypoint.end",
            component="sim_acoustic_bearing",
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
            "kind": "acoustic-bearing-sim-summary",
            "run_id": runtime.config.run_id,
            "scenario_id": runtime.config.scenario_id,
            "code_revision": runtime.config.code_revision,
            "config_hash": runtime.config.fingerprint(),
            "evidence_level": runtime.config.evidence_level.value,
            "seed": args.seed,
            "steps": report.steps,
            "max_steps": args.steps,
            "dt_s": args.dt,
            "initial_bearing_deg": args.initial_bearing_deg,
            "bearing_rate_deg_per_s": args.bearing_rate_deg_per_s,
            "noise_sigma_tdoa_s": args.noise_sigma_tdoa_s,
            "observation_uncertainty_s": args.uncertainty_s,
            "speed_of_sound_m_per_s": args.speed_of_sound_m_per_s,
            "timestamp_offset_s": timestamp_offset,
            "outage_channel_id": args.outage_channel,
            "outage_steps": list(outages),
            "fault_channel": args.fault_channel,
            "fault_start": args.fault_start,
            "fault_duration": args.fault_duration,
            "fault_bias_s": args.fault_bias_s,
            "alert_bearing_std_deg": args.alert_bearing_std_deg,
            "max_bearing_std_deg": args.max_bearing_std_deg,
            "bearing_jump_gate_deg": args.bearing_jump_gate_deg,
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
            "final_bearing_deg": snapshot.bearing_deg,
            "final_true_bearing_deg": true_bearing,
            "final_bearing_error_deg": bearing_error,
            "final_bearing_std_deg": snapshot.bearing_std_deg,
            "final_residual_rms_s": snapshot.residual_rms_s,
            "final_inlier_count": snapshot.inlier_count,
            "final_active_channels": list(snapshot.active_channels),
            "final_faulted_channels": list(snapshot.faulted_channels),
            "final_channel_ages_s": {
                channel_id: age for channel_id, age in snapshot.channel_ages_s
            },
            "event_log": str(runtime.event_path) if runtime.event_path is not None else None,
            "note": (
                "Pure simulated planar-wavefront TDOA acoustic-bearing monitor; not audio, "
                "microphone, acoustic-hardware, bench, field, RF, or effector evidence. It "
                "is read-only and has no audio-capture, network, or actuator interface."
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
