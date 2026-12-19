"""Pure offline replay for IBVS geometry, guidance, and payload policy.

This module is intentionally independent of MAVLink, OpenCV, and SITL so a telemetry CSV
can be replayed on any machine. It is a software regression tool, not a flight simulator.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

from .core.geometry import Projection, body_frame_offsets, project_target
from .core.guidance import (
    GuidanceConfig,
    VelocityCommand,
    is_terminal,
    scan_command,
    tracking_command,
)
from .core.payload import PayloadPolicy, PayloadState


@dataclass(frozen=True)
class TelemetrySample:
    """One vehicle state sample in the local NED frame (metres/radians)."""

    north_m: float
    east_m: float
    altitude_m: float
    yaw_rad: float


@dataclass(frozen=True)
class ReplayStep:
    """Decision output for one telemetry sample."""

    projection: Projection | None
    visible: bool
    command: VelocityCommand
    payload: PayloadState
    terminal: bool


def run_replay(
    target_north_m: float,
    target_east_m: float,
    samples: Iterable[TelemetrySample],
    *,
    guidance: GuidanceConfig = GuidanceConfig(),
    payload_policy: PayloadPolicy = PayloadPolicy(),
) -> list[ReplayStep]:
    """Replay a target and telemetry sequence through the pure control policy."""

    steps: list[ReplayStep] = []
    for sample in samples:
        dx = target_north_m - sample.north_m
        dy = target_east_m - sample.east_m
        bx, by = body_frame_offsets(dx, dy, sample.yaw_rad)
        projection = project_target(bx, by, sample.altitude_m)
        visible = projection is not None and projection.in_frame

        if projection is not None and projection.in_frame:
            command = tracking_command(projection, guidance)
        else:
            command = scan_command(guidance)

        altitude_valid = math.isfinite(sample.altitude_m)
        horizontal_error = projection.errors()[0] if visible and projection else math.inf
        payload = payload_policy.desired_state(
            sample.altitude_m,
            horizontal_error,
            has_target=visible,
            altitude_valid=altitude_valid,
        )
        terminal = bool(
            visible
            and projection is not None
            and is_terminal(sample.altitude_m, projection.distance_m, guidance)
        )
        steps.append(
            ReplayStep(
                projection=projection,
                visible=visible,
                command=command,
                payload=payload,
                terminal=terminal,
            )
        )
    return steps


def load_csv(path: str | Path) -> list[TelemetrySample]:
    """Load ``north_m,east_m,altitude_m,yaw_rad`` rows from a CSV file."""

    samples: list[TelemetrySample] = []
    with Path(path).open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            if not row or not any(value.strip() for value in row.values() if value):
                continue
            try:
                samples.append(
                    TelemetrySample(
                        north_m=float(row["north_m"]),
                        east_m=float(row["east_m"]),
                        altitude_m=float(row["altitude_m"]),
                        yaw_rad=float(row["yaw_rad"]),
                    )
                )
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(f"invalid telemetry row: {row}") from exc
    return samples


def _step_to_dict(step: ReplayStep) -> dict[str, object]:
    projection = step.projection
    return {
        "visible": step.visible,
        "projection": None
        if projection is None
        else {
            "u": projection.u,
            "v": projection.v,
            "size_px": projection.size_px,
            "distance_m": projection.distance_m,
        },
        "command": {
            "vx_mps": step.command.vx_mps,
            "vy_mps": step.command.vy_mps,
            "vz_mps": step.command.vz_mps,
            "yaw_rate_deg_s": step.command.yaw_rate_deg_s,
        },
        "payload": step.payload.value,
        "terminal": step.terminal,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Replay IBVS telemetry through the pure core")
    parser.add_argument("csv", help="CSV with north_m,east_m,altitude_m,yaw_rad columns")
    parser.add_argument("--target-north", type=float, required=True)
    parser.add_argument("--target-east", type=float, required=True)
    args = parser.parse_args(argv)

    steps = run_replay(
        args.target_north,
        args.target_east,
        load_csv(args.csv),
    )
    for index, step in enumerate(steps):
        print(json.dumps({"index": index, **_step_to_dict(step)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
