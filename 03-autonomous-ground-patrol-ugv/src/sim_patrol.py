"""Deterministic pure-Python patrol simulation entry point.

This script uses the kinematic plant adapter and never opens serial ports, GPIO, or motor
drivers. It is software simulation evidence only, not bench or field evidence.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from patrol_ugv.adapters import SimulatedPlant
from patrol_ugv.core import (
    CircleGeofence,
    DriveConfig,
    ObstacleConfig,
    PatrolConfig,
    PatrolRoute,
    Point2D,
    Pose,
    SafetyConfig,
    Waypoint,
)
from patrol_ugv.runtime import EvidenceLevel, FakeClock, RuntimeSession
from patrol_ugv.scenario import run_patrol


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run the deterministic patrol UGV simulation.")
    parser.add_argument("--steps", type=int, default=800, help="maximum control steps")
    parser.add_argument("--dt", type=float, default=0.1, help="simulation step in seconds")
    parser.add_argument("--battery-v", type=float, default=12.4, help="initial battery voltage")
    parser.add_argument("--range-m", type=float, default=10.0, help="constant forward range")
    parser.add_argument("--tilt-rad", type=float, default=0.0, help="constant tilt magnitude")
    parser.add_argument("--no-range", action="store_true", help="simulate a missing range sensor")
    parser.add_argument("--output", help="optional path for the JSON run summary")
    return parser


def _route() -> PatrolRoute:
    return PatrolRoute(
        waypoints=(
            Waypoint(5.0, 0.0, tolerance_m=0.4, dwell_s=0.2),
            Waypoint(5.0, 5.0, tolerance_m=0.4, dwell_s=0.2),
            Waypoint(0.0, 5.0, tolerance_m=0.4, dwell_s=0.2),
        ),
        home=Point2D(0.0, 0.0),
    )


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    clock = FakeClock(0.0)
    try:
        runtime = RuntimeSession.create(
            "PATROL",
            scenario_id="ugv-sim-square",
            evidence_level=EvidenceLevel.SIM,
            clock=clock,
        )
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    try:
        plant = SimulatedPlant(
            drive=DriveConfig(),
            pose=Pose(0.0, 0.0, 0.0),
            battery_v=args.battery_v,
            tilt_rad=args.tilt_rad,
            range_m=None if args.no_range else args.range_m,
        )
        runtime.events.emit(
            "entrypoint.start",
            component="sim_patrol",
            data={
                "steps": args.steps,
                "dt_s": args.dt,
                "battery_v": args.battery_v,
                "range_m": None if args.no_range else args.range_m,
                "tilt_rad": args.tilt_rad,
            },
        )
        runtime.supervisor.heartbeat()
        report = run_patrol(
            _route(),
            plant,
            runtime.supervisor,
            runtime.events,
            clock,
            geofence=CircleGeofence(center_north_m=2.5, center_east_m=2.5, radius_m=10.0),
            safety_config=SafetyConfig(),
            obstacle_config=ObstacleConfig(),
            patrol_config=PatrolConfig(),
            drive_config=DriveConfig(),
            dt_s=args.dt,
            max_steps=args.steps,
            return_tolerance_m=0.4,
            wait_fn=clock.advance,
        )
        runtime.events.emit(
            "entrypoint.end",
            component="sim_patrol",
            data={
                "final_state": report.final_state,
                "safe_reason": report.safe_reason,
                "route_complete": report.route_complete,
                "returned_home": report.returned_home,
                "steps": report.steps,
            },
        )
        summary: dict[str, object] = {
            "schema_version": "1.0",
            "kind": "ugv-sim-summary",
            "run_id": runtime.config.run_id,
            "scenario_id": runtime.config.scenario_id,
            "code_revision": runtime.config.code_revision,
            "config_hash": runtime.config.fingerprint(),
            "evidence_level": runtime.config.evidence_level.value,
            "steps": report.steps,
            "max_steps": args.steps,
            "final_state": report.final_state,
            "safe_reason": report.safe_reason,
            "route_complete": report.route_complete,
            "returned_home": report.returned_home,
            "command_count": len(report.commands),
            "final_pose": {
                "north_m": plant.pose.north_m,
                "east_m": plant.pose.east_m,
                "yaw_rad": plant.pose.yaw_rad,
            },
            "event_log": str(runtime.event_path) if runtime.event_path is not None else None,
            "note": "Pure kinematic simulation only; not hardware, bench, or field evidence.",
        }
        text = json.dumps(summary, indent=2, sort_keys=True, allow_nan=False) + "\n"
        if args.output:
            output = Path(args.output)
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(text, encoding="utf-8")
            print(output)
        else:
            sys.stdout.write(text)
        return 0 if report.returned_home and report.route_complete else 1
    finally:
        runtime.close()


if __name__ == "__main__":
    raise SystemExit(main())
