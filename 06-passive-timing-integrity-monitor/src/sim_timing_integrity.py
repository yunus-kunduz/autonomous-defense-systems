"""Dependency-free timing-integrity simulation entry point.

This script uses the deterministic simulated timing-offset environment and never opens a
receiver, serial port, network socket, system-clock API, or actuator. It is software
simulation evidence only, not PPS, NTP, RF, bench, or field validation.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections.abc import Sequence
from pathlib import Path

from timing_integrity.adapters import (
    SimulatedTimingEnvironment,
    default_source_specs,
)
from timing_integrity.core import (
    FilterConfig,
    IntegrityConfig,
    IntegrityMode,
    MeasurementConfig,
    SourceHealthConfig,
)
from timing_integrity.runtime import EvidenceLevel, FakeClock, RuntimeSession
from timing_integrity.scenario import run_timing


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run the deterministic passive timing-integrity simulation."
    )
    parser.add_argument("--steps", type=int, default=100, help="maximum scan steps")
    parser.add_argument("--dt", type=float, default=0.5, help="scan interval in seconds")
    parser.add_argument("--seed", type=int, default=17, help="deterministic noise seed")
    parser.add_argument(
        "--reference-noise-s",
        type=float,
        default=0.0004,
        help="primary reference offset noise sigma in seconds",
    )
    parser.add_argument(
        "--backup-noise-s",
        type=float,
        default=0.0008,
        help="backup reference offset noise sigma in seconds",
    )
    parser.add_argument(
        "--base-offset-s",
        type=float,
        default=0.0,
        help="initial true source-minus-local offset in seconds",
    )
    parser.add_argument(
        "--drift-s-per-s",
        type=float,
        default=0.0,
        help="true local oscillator drift in seconds per second",
    )
    parser.add_argument(
        "--reference-outage-start",
        type=int,
        default=None,
        help="first step with no primary reference report",
    )
    parser.add_argument(
        "--reference-outage-duration",
        type=int,
        default=0,
        help="number of steps with no primary reference report",
    )
    parser.add_argument(
        "--backup-outage-start",
        type=int,
        default=None,
        help="first step with no backup reference report",
    )
    parser.add_argument(
        "--backup-outage-duration",
        type=int,
        default=0,
        help="number of steps with no backup reference report",
    )
    parser.add_argument(
        "--reference-step-at",
        type=int,
        default=25,
        help="first step with a biased primary reference offset",
    )
    parser.add_argument(
        "--reference-step-duration",
        type=int,
        default=12,
        help="number of steps with the biased primary reference offset",
    )
    parser.add_argument(
        "--reference-step-offset-s",
        type=float,
        default=0.02,
        help="primary reference offset bias during the step fault, in seconds",
    )
    parser.add_argument(
        "--holdover-after-s",
        type=float,
        default=0.75,
        help="age since the last accepted primary reference that enters holdover",
    )
    parser.add_argument(
        "--max-holdover-s",
        type=float,
        default=10.0,
        help="maximum holdover age before latching UNTRUSTED",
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
        if not math.isfinite(args.reference_noise_s) or args.reference_noise_s < 0.0:
            raise ValueError("--reference-noise-s must be finite and non-negative")
        if not math.isfinite(args.backup_noise_s) or args.backup_noise_s < 0.0:
            raise ValueError("--backup-noise-s must be finite and non-negative")
        for name, value in (
            ("base-offset-s", args.base_offset_s),
            ("drift-s-per-s", args.drift_s_per_s),
            ("reference-step-offset-s", args.reference_step_offset_s),
            ("holdover-after-s", args.holdover_after_s),
            ("max-holdover-s", args.max_holdover_s),
        ):
            if not math.isfinite(value):
                raise ValueError(f"--{name} must be finite")
        if args.reference_step_at < 0 or args.reference_step_duration < 0:
            raise ValueError("reference step fault step/duration must be non-negative")
        if args.holdover_after_s <= 0.0 or args.max_holdover_s <= 0.0:
            raise ValueError("holdover limits must be positive")
        if args.max_holdover_s < args.holdover_after_s:
            raise ValueError("--max-holdover-s must be >= --holdover-after-s")
        reference_outages = _outage_steps(
            args.reference_outage_start,
            args.reference_outage_duration,
            "reference",
        )
        backup_outages = _outage_steps(
            args.backup_outage_start,
            args.backup_outage_duration,
            "backup",
        )
        measurement_config = MeasurementConfig()
        filter_config = FilterConfig()
        integrity_config = IntegrityConfig(
            holdover_after_s=args.holdover_after_s,
            max_holdover_s=args.max_holdover_s,
        )
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    clock = FakeClock(0.0)
    try:
        runtime = RuntimeSession.create(
            "TIMINGINT",
            scenario_id="timing-integrity-demo",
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
    environment = SimulatedTimingEnvironment(
        base_offset_s=args.base_offset_s,
        drift_s_per_s=args.drift_s_per_s,
        reference_noise_sigma_s=args.reference_noise_s,
        backup_noise_sigma_s=args.backup_noise_s,
        seed=args.seed,
        timestamp_offset_s=timestamp_offset,
        reference_outage_steps=reference_outages,
        backup_outage_steps=backup_outages,
        reference_step_fault_start_step=args.reference_step_at,
        reference_step_fault_duration_steps=args.reference_step_duration,
        reference_step_offset_s=args.reference_step_offset_s,
    )
    try:
        runtime.events.emit(
            "entrypoint.start",
            component="sim_timing_integrity",
            data={
                "steps": args.steps,
                "dt_s": args.dt,
                "seed": args.seed,
                "reference_noise_sigma_s": args.reference_noise_s,
                "backup_noise_sigma_s": args.backup_noise_s,
                "reference_outage_steps": list(reference_outages),
                "backup_outage_steps": list(backup_outages),
                "reference_step_at": args.reference_step_at,
                "reference_step_duration": args.reference_step_duration,
                "reference_step_offset_s": args.reference_step_offset_s,
                "holdover_after_s": args.holdover_after_s,
                "max_holdover_s": args.max_holdover_s,
                "timestamp_offset_s": timestamp_offset,
            },
        )
        runtime.supervisor.heartbeat()
        report = run_timing(
            environment,
            runtime.supervisor,
            runtime.events,
            clock,
            {spec.source_id: spec for spec in default_source_specs()},
            measurement_config=measurement_config,
            filter_config=filter_config,
            integrity_config=integrity_config,
            health_config=SourceHealthConfig(source_timeout_s=2.5),
            dt_s=args.dt,
            max_steps=args.steps,
            wait_fn=clock.advance,
        )
        snapshot = report.final_snapshot
        final_error: float | None = None
        if snapshot.offset_s is not None:
            final_error = snapshot.offset_s - environment.true_offset(snapshot.timestamp_s)
        runtime.events.emit(
            "entrypoint.end",
            component="sim_timing_integrity",
            data={
                "final_state": report.final_state,
                "degraded_reason": report.degraded_reason,
                "final_mode": snapshot.mode.value,
                "final_reason": snapshot.reason,
                "fault_events": report.fault_events,
                "recovery_events": report.recovery_events,
                "holdover_events": report.holdover_events,
            },
        )
        summary: dict[str, object] = {
            "schema_version": "1.0",
            "kind": "timing-integrity-sim-summary",
            "run_id": runtime.config.run_id,
            "scenario_id": runtime.config.scenario_id,
            "code_revision": runtime.config.code_revision,
            "config_hash": runtime.config.fingerprint(),
            "evidence_level": runtime.config.evidence_level.value,
            "seed": args.seed,
            "steps": report.steps,
            "max_steps": args.steps,
            "dt_s": args.dt,
            "reference_noise_sigma_s": args.reference_noise_s,
            "backup_noise_sigma_s": args.backup_noise_s,
            "base_offset_s": args.base_offset_s,
            "drift_s_per_s": args.drift_s_per_s,
            "timestamp_offset_s": timestamp_offset,
            "reference_outage_steps": list(reference_outages),
            "backup_outage_steps": list(backup_outages),
            "reference_step_at": args.reference_step_at,
            "reference_step_duration": args.reference_step_duration,
            "reference_step_offset_s": args.reference_step_offset_s,
            "holdover_after_s": args.holdover_after_s,
            "max_holdover_s": args.max_holdover_s,
            "final_state": report.final_state,
            "degraded_reason": report.degraded_reason,
            "accepted_measurements": report.accepted_measurements,
            "rejected_measurements": report.rejected_measurements,
            "mode_events": report.mode_events,
            "fault_events": report.fault_events,
            "recovery_events": report.recovery_events,
            "holdover_events": report.holdover_events,
            "highest_mode": report.highest_mode.value,
            "final_mode": snapshot.mode.value,
            "final_reason": snapshot.reason,
            "final_initialized": snapshot.initialized,
            "final_offset_s": snapshot.offset_s,
            "final_drift_s_per_s": snapshot.drift_s_per_s,
            "final_offset_error_s": final_error,
            "final_offset_std_s": snapshot.offset_std_s,
            "final_drift_std_s_per_s": snapshot.drift_std_s_per_s,
            "final_protection_level_s": snapshot.protection_level_s,
            "final_faulted_sources": list(snapshot.faulted_sources),
            "final_reference_fault": snapshot.reference_fault,
            "final_holdover_active": snapshot.holdover_active,
            "final_reference_age_s": snapshot.reference_age_s,
            "final_backup_age_s": snapshot.backup_age_s,
            "event_log": str(runtime.event_path) if runtime.event_path is not None else None,
            "note": (
                "Pure simulated timing-offset integrity monitor; not PPS, NTP, RF, "
                "receiver, bench, or field evidence. It is read-only and has no "
                "system-clock write, network, or actuator interface."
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
            0 if report.final_state == "COMPLETE" and snapshot.mode is IntegrityMode.LOCKED else 1
        )
    finally:
        runtime.close()


if __name__ == "__main__":
    raise SystemExit(main())
