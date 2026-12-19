"""Hardware patrol entry point for the serial rover adapter.

This entry point is compile- and fake-tested only. No serial motor controller, GPS/IMU, or
physical UGV has been validated in this repository. The connected microcontroller must provide
local-frame pose telemetry and enforce an independent watchdog/stop path.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections.abc import Sequence
from pathlib import Path

from patrol_ugv.core import (
    CircleGeofence,
    DriveConfig,
    ObstacleConfig,
    PatrolConfig,
    PatrolRoute,
    Point2D,
    SafetyConfig,
    Waypoint,
)
from patrol_ugv.hardware_io import HardwareIOError, SerialRover
from patrol_ugv.runtime import EvidenceLevel, RuntimeSession
from patrol_ugv.scenario import run_patrol

# Kept module-level so tests can replace the real-time wait without sleeping.
_sleep = time.sleep


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run the patrol UGV over a serial link.")
    parser.add_argument("--port", required=True, help="serial device, e.g. /dev/ttyUSB0")
    parser.add_argument("--steps", type=int, default=800, help="maximum control steps")
    parser.add_argument("--dt", type=float, default=0.1, help="control period in seconds")
    parser.add_argument("--baudrate", type=int, default=115200)
    parser.add_argument(
        "--evidence-level",
        choices=("bench", "field"),
        default="bench",
        help="requested evidence level; defaults to bench",
    )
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
    try:
        runtime = RuntimeSession.create(
            "PATROL",
            scenario_id="ugv-hardware-square",
            evidence_level=EvidenceLevel(args.evidence_level),
        )
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    rover: SerialRover | None = None
    try:
        try:
            rover = SerialRover.open(args.port, baudrate=args.baudrate)
        except HardwareIOError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        runtime.events.emit(
            "entrypoint.start",
            component="hardware_patrol",
            data={
                "port": args.port,
                "baudrate": args.baudrate,
                "steps": args.steps,
                "dt_s": args.dt,
                "evidence_level": runtime.config.evidence_level.value,
            },
        )
        runtime.supervisor.heartbeat()
        report = run_patrol(
            _route(),
            rover,
            runtime.supervisor,
            runtime.events,
            runtime.clock,
            geofence=CircleGeofence(center_north_m=2.5, center_east_m=2.5, radius_m=10.0),
            safety_config=SafetyConfig(),
            obstacle_config=ObstacleConfig(),
            patrol_config=PatrolConfig(),
            drive_config=DriveConfig(),
            dt_s=args.dt,
            max_steps=args.steps,
            return_tolerance_m=0.4,
            wait_fn=_sleep,
        )
        runtime.events.emit(
            "entrypoint.end",
            component="hardware_patrol",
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
            "kind": "ugv-hardware-summary",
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
            "event_log": str(runtime.event_path) if runtime.event_path is not None else None,
            "note": "Hardware run; not valid without a physically connected, observed vehicle.",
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
    except HardwareIOError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 3
    finally:
        if rover is not None:
            try:
                rover.stop()
            except HardwareIOError:
                pass
            rover.close()
        runtime.close()


if __name__ == "__main__":
    raise SystemExit(main())
