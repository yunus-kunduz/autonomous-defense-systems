"""Receive-only UDP perimeter gateway entry point.

This entry point is compile- and fake-tested only. No physical RF sensor node, antenna,
UDP network deployment, bench, or field environment has been validated in this repository.
The gateway never transmits to sensors and has no jamming or effector interface.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from collections.abc import Sequence
from pathlib import Path

from rf_perimeter.adapters import default_sensor_nodes
from rf_perimeter.core import (
    MeasurementConfig,
    PerimeterConfig,
    Point2D,
    SensorHealthConfig,
    SensorNode,
    TrackerConfig,
    validate_node_registry,
)
from rf_perimeter.network_io import HardwareIOError, UdpSensorGateway
from rf_perimeter.runtime import EventLevel, EvidenceLevel, RuntimeSession
from rf_perimeter.scenario import run_perimeter

# Kept module-level so tests can replace the real-time wait without sleeping.
_sleep = time.sleep


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run the passive perimeter UDP gateway.")
    parser.add_argument("--bind", default="127.0.0.1", help="local UDP bind address")
    parser.add_argument("--port", type=int, default=5055, help="local UDP bind port")
    parser.add_argument("--steps", type=int, default=120, help="maximum scan steps")
    parser.add_argument("--dt", type=float, default=0.5, help="scan period in seconds")
    parser.add_argument("--timeout-s", type=float, default=0.05, help="socket receive timeout")
    parser.add_argument(
        "--sensor",
        action="append",
        default=[],
        help="sensor specification ID:NORTH_M:EAST_M (repeatable; defaults to the demo layout)",
    )
    parser.add_argument(
        "--evidence-level",
        choices=("bench", "field"),
        default="bench",
        help="requested evidence level; defaults to bench",
    )
    parser.add_argument("--output", help="optional path for the JSON run summary")
    return parser


def _parse_sensor_spec(spec: str) -> SensorNode:
    parts = spec.split(":")
    if len(parts) != 3:
        raise ValueError(f"sensor specification must be ID:NORTH_M:EAST_M, got {spec!r}")
    sensor_id, north_text, east_text = parts
    if not sensor_id.strip():
        raise ValueError("sensor ID must not be empty")
    try:
        north = float(north_text)
        east = float(east_text)
    except ValueError as exc:
        raise ValueError(f"sensor coordinates must be numeric, got {spec!r}") from exc
    return SensorNode(sensor_id.strip(), Point2D(north, east))


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.sensor:
            nodes = tuple(_parse_sensor_spec(spec) for spec in args.sensor)
        else:
            nodes = default_sensor_nodes()
        registry = validate_node_registry(nodes)
        if len(registry) < 2:
            raise ValueError("at least two sensor nodes are required for bearing fusion")
        if args.steps <= 0:
            raise ValueError("--steps must be positive")
        if not math.isfinite(args.dt) or args.dt <= 0.0:
            raise ValueError("--dt must be finite and positive")
        if not math.isfinite(args.timeout_s) or args.timeout_s < 0.0:
            raise ValueError("--timeout-s must be finite and non-negative")
        stale_after_s = max(1.0, 3.0 * args.dt)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    try:
        runtime = RuntimeSession.create(
            "RFPERIM",
            scenario_id="rf-perimeter-gateway",
            evidence_level=EvidenceLevel(args.evidence_level),
            stale_after_s=stale_after_s,
        )
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    gateway: UdpSensorGateway | None = None
    exit_code = 3
    try:
        try:
            gateway = UdpSensorGateway.open(
                args.bind,
                args.port,
                timeout_s=args.timeout_s,
            )
        except (HardwareIOError, ValueError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        runtime.events.emit(
            "entrypoint.start",
            component="gateway_perimeter",
            data={
                "bind": args.bind,
                "port": args.port,
                "steps": args.steps,
                "dt_s": args.dt,
                "evidence_level": runtime.config.evidence_level.value,
                "sensors": [
                    {
                        "sensor_id": node.sensor_id,
                        "north_m": node.position.north_m,
                        "east_m": node.position.east_m,
                    }
                    for node in nodes
                ],
            },
        )
        runtime.supervisor.heartbeat()
        report = run_perimeter(
            gateway,
            runtime.supervisor,
            runtime.events,
            runtime.clock,
            registry,
            measurement_config=MeasurementConfig(),
            health_config=SensorHealthConfig(node_timeout_s=max(2.0, 4.0 * args.dt)),
            tracker_config=TrackerConfig(),
            perimeter_config=PerimeterConfig(),
            dt_s=args.dt,
            max_steps=args.steps,
            wait_fn=_sleep,
        )
        decode_errors = gateway.drain_errors()
        for error in decode_errors:
            runtime.events.emit(
                "gateway.decode_error",
                component="gateway_perimeter",
                level=EventLevel.WARNING,
                data={"error": error},
            )
        runtime.events.emit(
            "entrypoint.end",
            component="gateway_perimeter",
            data={
                "final_state": report.final_state,
                "degraded_reason": report.degraded_reason,
                "highest_alert": report.highest_alert.value,
                "tracks_confirmed": report.tracks_confirmed,
                "alert_events": report.alert_events,
                "decode_error_count": len(decode_errors),
            },
        )
        summary: dict[str, object] = {
            "schema_version": "1.0",
            "kind": "rf-perimeter-gateway-summary",
            "run_id": runtime.config.run_id,
            "scenario_id": runtime.config.scenario_id,
            "code_revision": runtime.config.code_revision,
            "config_hash": runtime.config.fingerprint(),
            "evidence_level": runtime.config.evidence_level.value,
            "bind": args.bind,
            "port": args.port,
            "steps": report.steps,
            "max_steps": args.steps,
            "dt_s": args.dt,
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
            "decode_error_count": len(decode_errors),
            "event_log": str(runtime.event_path) if runtime.event_path is not None else None,
            "note": "UDP gateway run; not valid without physically deployed, observed RF sensor nodes.",
        }
        text = json.dumps(summary, indent=2, sort_keys=True, allow_nan=False) + "\n"
        if args.output:
            output = Path(args.output)
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(text, encoding="utf-8")
            print(output)
        else:
            sys.stdout.write(text)
        exit_code = 0 if report.final_state == "COMPLETE" else 1
    except HardwareIOError as exc:
        print(f"error: {exc}", file=sys.stderr)
        exit_code = 3
    finally:
        close_error: HardwareIOError | None = None
        if gateway is not None:
            try:
                gateway.close()
            except HardwareIOError as exc:
                close_error = exc
        runtime.close()
        if close_error is not None:
            print(f"error: {close_error}", file=sys.stderr)
            if exit_code in {0, 1}:
                exit_code = 3
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
