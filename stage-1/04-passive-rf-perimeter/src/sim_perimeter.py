"""Dependency-free passive RF perimeter simulation entry point.

This script uses the deterministic simulated sensor environment and never opens sockets,
GPIO, RF front ends, or effectors. It is software simulation evidence only, not RF
hardware, bench, or field evidence.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections.abc import Sequence
from pathlib import Path

from rf_perimeter.adapters import SimulatedRfEnvironment, default_emitters, default_sensor_nodes
from rf_perimeter.core import (
    AlertLevel,
    MeasurementConfig,
    PerimeterConfig,
    SensorHealthConfig,
    TrackerConfig,
)
from rf_perimeter.runtime import EvidenceLevel, FakeClock, RuntimeSession
from rf_perimeter.scenario import run_perimeter


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run the deterministic passive RF perimeter simulation."
    )
    parser.add_argument("--steps", type=int, default=80, help="maximum scan steps")
    parser.add_argument("--dt", type=float, default=0.5, help="scan interval in seconds")
    parser.add_argument("--seed", type=int, default=7, help="deterministic noise seed")
    parser.add_argument(
        "--noise-rad", type=float, default=0.015, help="bearing noise sigma in radians"
    )
    parser.add_argument(
        "--outage-sensor",
        action="append",
        default=[],
        help="sensor ID to silence (repeatable)",
    )
    timestamp_group = parser.add_mutually_exclusive_group()
    timestamp_group.add_argument(
        "--stale-measurements",
        action="store_true",
        help="timestamp every report ten seconds in the past",
    )
    timestamp_group.add_argument(
        "--future-measurements",
        action="store_true",
        help="timestamp every report five seconds in the future",
    )
    parser.add_argument("--output", help="optional path for the JSON run summary")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.steps <= 0:
            raise ValueError("--steps must be positive")
        if not math.isfinite(args.dt) or args.dt <= 0.0:
            raise ValueError("--dt must be finite and positive")
        if not math.isfinite(args.noise_rad) or args.noise_rad < 0.0:
            raise ValueError("--noise-rad must be finite and non-negative")
        unknown_outage = set(args.outage_sensor) - {
            node.sensor_id for node in default_sensor_nodes()
        }
        if unknown_outage:
            raise ValueError(f"unknown outage sensor IDs: {sorted(unknown_outage)}")
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    clock = FakeClock(0.0)
    try:
        runtime = RuntimeSession.create(
            "RFPERIM",
            scenario_id="rf-perimeter-demo",
            evidence_level=EvidenceLevel.SIM,
            stale_after_s=1.5,
            clock=clock,
        )
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    try:
        nodes = default_sensor_nodes()
        emitters = default_emitters()
        timestamp_offset = 0.0
        if args.stale_measurements:
            timestamp_offset = -10.0
        elif args.future_measurements:
            timestamp_offset = 5.0
        environment = SimulatedRfEnvironment(
            nodes,
            emitters,
            noise_sigma_rad=args.noise_rad,
            seed=args.seed,
            outage_sensor_ids=args.outage_sensor,
            timestamp_offset_s=timestamp_offset,
        )
        runtime.events.emit(
            "entrypoint.start",
            component="sim_perimeter",
            data={
                "steps": args.steps,
                "dt_s": args.dt,
                "seed": args.seed,
                "noise_sigma_rad": args.noise_rad,
                "outage_sensors": sorted(set(args.outage_sensor)),
                "timestamp_offset_s": timestamp_offset,
                "emitters": [
                    {
                        "emitter_id": emitter.emitter_id,
                        "start_north_m": emitter.start.north_m,
                        "start_east_m": emitter.start.east_m,
                        "velocity_north_mps": emitter.velocity_north_mps,
                        "velocity_east_mps": emitter.velocity_east_mps,
                    }
                    for emitter in emitters
                ],
            },
        )
        runtime.supervisor.heartbeat()
        report = run_perimeter(
            environment,
            runtime.supervisor,
            runtime.events,
            clock,
            environment.nodes,
            measurement_config=MeasurementConfig(),
            health_config=SensorHealthConfig(node_timeout_s=2.0),
            tracker_config=TrackerConfig(),
            perimeter_config=PerimeterConfig(),
            dt_s=args.dt,
            max_steps=args.steps,
            wait_fn=clock.advance,
        )
        runtime.events.emit(
            "entrypoint.end",
            component="sim_perimeter",
            data={
                "final_state": report.final_state,
                "degraded_reason": report.degraded_reason,
                "highest_alert": report.highest_alert.value,
                "tracks_confirmed": report.tracks_confirmed,
                "alert_events": report.alert_events,
            },
        )
        summary: dict[str, object] = {
            "schema_version": "1.0",
            "kind": "rf-perimeter-sim-summary",
            "run_id": runtime.config.run_id,
            "scenario_id": runtime.config.scenario_id,
            "code_revision": runtime.config.code_revision,
            "config_hash": runtime.config.fingerprint(),
            "evidence_level": runtime.config.evidence_level.value,
            "seed": args.seed,
            "steps": report.steps,
            "max_steps": args.steps,
            "dt_s": args.dt,
            "noise_sigma_rad": args.noise_rad,
            "final_state": report.final_state,
            "degraded_reason": report.degraded_reason,
            "accepted_measurements": report.accepted_measurements,
            "rejected_measurements": report.rejected_measurements,
            "tracks_created": report.tracks_created,
            "tracks_confirmed": report.tracks_confirmed,
            "tracks_lost": report.tracks_lost,
            "alert_events": report.alert_events,
            "highest_alert": report.highest_alert.value,
            "active_track_count": len(report.active_tracks),
            "tracks": [
                {
                    "track_id": track.track_id,
                    "state": track.state.value,
                    "north_m": track.position.north_m,
                    "east_m": track.position.east_m,
                    "velocity_north_mps": track.velocity_north_mps,
                    "velocity_east_mps": track.velocity_east_mps,
                    "max_position_sigma_m": track.covariance.max_std_m,
                    "hits": track.hits,
                    "misses": track.misses,
                    "sensor_ids": list(track.sensor_ids),
                }
                for track in report.active_tracks
            ],
            "event_log": str(runtime.event_path) if runtime.event_path is not None else None,
            "note": (
                "Pure passive bearing-only simulation; not RF hardware, bench, or field "
                "evidence. No transmit, jamming, or effector action is present."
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
            if report.final_state == "COMPLETE"
            and report.highest_alert is AlertLevel.ALERT
            and report.tracks_confirmed >= 1
            else 1
        )
    finally:
        runtime.close()


if __name__ == "__main__":
    raise SystemExit(main())
