"""Pure replay harness for the helmet C-UAS trigger logic.

A CSV row is ``timestamp_s,area_px,distance_m``. Empty area/distance cells mean the
target or range reading was missing at that timestamp. The harness uses the same core
classes as the detector, so it can validate trigger behavior without a camera.
"""

from __future__ import annotations

import argparse
import csv
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

from .core.distance import DistanceConfig, DistanceSnapshot, DistanceTracker
from .core.looming import LoomingConfig, LoomingTracker
from .core.trigger import TriggerConfig, TriggerDecision, TriggerInputs, evaluate_trigger


@dataclass(frozen=True)
class ReplaySample:
    timestamp_s: float
    area_px: float | None
    distance_m: float | None


@dataclass(frozen=True)
class ReplayStep:
    timestamp_s: float
    looming: bool
    distance: DistanceSnapshot
    decision: TriggerDecision
    fired_after: bool


def run_replay(
    samples: Iterable[ReplaySample],
    *,
    trigger_config: TriggerConfig = TriggerConfig(),
    looming_config: LoomingConfig = LoomingConfig(),
    distance_config: DistanceConfig = DistanceConfig(),
) -> list[ReplayStep]:
    """Feed a sequence through the same trackers used by the live detector."""

    looming = LoomingTracker(looming_config)
    distance = DistanceTracker(distance_config)
    fired = False
    steps: list[ReplayStep] = []

    for sample in samples:
        if sample.area_px is None:
            distance.clear()
        else:
            distance.update(sample.distance_m, sample.timestamp_s)
        snapshot = distance.snapshot(sample.timestamp_s)
        is_looming = looming.update(sample.area_px)
        decision = evaluate_trigger(
            TriggerInputs(looming=is_looming, fired=fired, distance=snapshot),
            trigger_config,
        )
        if decision.fire:
            fired = True
        steps.append(
            ReplayStep(
                timestamp_s=sample.timestamp_s,
                looming=is_looming,
                distance=snapshot,
                decision=decision,
                fired_after=fired,
            )
        )
    return steps


def _optional_float(value: str | None) -> float | None:
    if value is None or not value.strip():
        return None
    return float(value)


def load_csv(path: str | Path) -> list[ReplaySample]:
    samples: list[ReplaySample] = []
    with Path(path).open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            if not row or not any(value.strip() for value in row.values() if value):
                continue
            try:
                samples.append(
                    ReplaySample(
                        timestamp_s=float(row["timestamp_s"]),
                        area_px=_optional_float(row.get("area_px")),
                        distance_m=_optional_float(row.get("distance_m")),
                    )
                )
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(f"invalid replay row: {row}") from exc
    return samples


def _step_to_dict(step: ReplayStep) -> dict[str, object]:
    return {
        "timestamp_s": step.timestamp_s,
        "looming": step.looming,
        "distance_m": step.distance.distance_m,
        "closing_speed_mps": step.distance.closing_speed_mps,
        "ttc_s": step.distance.ttc_s,
        "fresh": step.distance.fresh,
        "fire": step.decision.fire,
        "reason": step.decision.reason,
        "fired_after": step.fired_after,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Replay C-UAS trigger inputs through the core")
    parser.add_argument("csv", help="CSV with timestamp_s,area_px,distance_m columns")
    args = parser.parse_args(argv)

    for index, step in enumerate(run_replay(load_csv(args.csv))):
        print(json.dumps({"index": index, **_step_to_dict(step)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
