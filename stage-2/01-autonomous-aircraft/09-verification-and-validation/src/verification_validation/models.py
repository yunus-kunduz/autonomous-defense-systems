"""Typed verification records, test cards, and campaign summaries for P9."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

TEST_LEVELS: tuple[str, ...] = ("MIL", "SIL", "HIL", "IRON_BIRD", "FLIGHT")
CARD_STATUSES: tuple[str, ...] = ("EXECUTED", "PLANNED", "NOT_EXECUTED", "BLOCKED")
RESULT_STATUSES: tuple[str, ...] = ("PASS", "FAIL")
MONTE_CARLO_CATEGORIES: tuple[str, ...] = (
    "nominal",
    "wind",
    "low_energy",
    "gnss_outage",
    "geofence_intrusion",
    "traffic_conflict",
)
ExecutionStatus = Literal["EXECUTED", "PLANNED", "NOT_EXECUTED", "BLOCKED"]
ResultStatus = Literal["PASS", "FAIL"]


def _require_text(value: str, field: str) -> None:
    if not value.strip():
        raise ValueError(f"{field} must be non-empty")


def _require_unique(values: tuple[str, ...], field: str) -> None:
    if not values:
        raise ValueError(f"{field} must not be empty")
    if len(set(values)) != len(values):
        raise ValueError(f"{field} contains duplicate entries")
    if any(not value.strip() for value in values):
        raise ValueError(f"{field} contains an empty entry")


@dataclass(frozen=True)
class TestCard:
    """Traceable test card or procedure for one verification activity."""

    test_id: str
    title: str
    level: str
    requirements: tuple[str, ...]
    purpose: str
    preconditions: tuple[str, ...]
    steps: tuple[str, ...]
    pass_criteria: tuple[str, ...]
    abort_criteria: tuple[str, ...]
    status: str = "PLANNED"
    evidence: str = ""
    notes: str = ""

    def __post_init__(self) -> None:
        _require_text(self.test_id, "test_id")
        _require_text(self.title, "title")
        _require_text(self.purpose, "purpose")
        if self.level not in TEST_LEVELS:
            raise ValueError(f"Unsupported test level: {self.level}")
        if self.status not in CARD_STATUSES:
            raise ValueError(f"Unsupported card status: {self.status}")
        _require_unique(self.requirements, "requirements")
        _require_unique(self.preconditions, "preconditions")
        _require_unique(self.steps, "steps")
        _require_unique(self.pass_criteria, "pass_criteria")
        _require_unique(self.abort_criteria, "abort_criteria")
        if any(
            not item.strip() for item in (*self.preconditions, *self.steps, *self.abort_criteria)
        ):
            raise ValueError("Test card lists must not contain empty entries")
        if any(not item.strip() for item in self.requirements):
            raise ValueError("requirements must not contain empty entries")
        if self.level in {"HIL", "IRON_BIRD", "FLIGHT"} and self.status not in {
            "PLANNED",
            "NOT_EXECUTED",
            "BLOCKED",
        }:
            raise ValueError(
                "HIL/Iron Bird/flight cards cannot claim execution without bench evidence"
            )
        if self.status != "PLANNED" and self.level in {"MIL", "SIL"} and not self.evidence.strip():
            raise ValueError("Executed MIL/SIL cards require an evidence reference")

    def as_dict(self) -> dict[str, object]:
        return {
            "test_id": self.test_id,
            "title": self.title,
            "level": self.level,
            "requirements": list(self.requirements),
            "purpose": self.purpose,
            "preconditions": list(self.preconditions),
            "steps": list(self.steps),
            "pass_criteria": list(self.pass_criteria),
            "abort_criteria": list(self.abort_criteria),
            "status": self.status,
            "evidence": self.evidence,
            "notes": self.notes,
        }


@dataclass(frozen=True)
class TestResult:
    """Outcome of one executed MIL or SIL test."""

    test_id: str
    level: str
    status: str
    scenario: str
    steps: int
    metrics: dict[str, object]
    evidence: str
    notes: str = ""

    def __post_init__(self) -> None:
        _require_text(self.test_id, "test_id")
        _require_text(self.scenario, "scenario")
        if self.level not in {"MIL", "SIL"}:
            raise ValueError("Only MIL/SIL results can be recorded as executed")
        if self.status not in RESULT_STATUSES:
            raise ValueError(f"Unsupported result status: {self.status}")
        if self.steps < 0:
            raise ValueError("steps must be non-negative")

    @property
    def passed(self) -> bool:
        return self.status == "PASS"

    def as_dict(self) -> dict[str, object]:
        return {
            "test_id": self.test_id,
            "level": self.level,
            "status": self.status,
            "scenario": self.scenario,
            "steps": self.steps,
            "metrics": self.metrics,
            "evidence": self.evidence,
            "notes": self.notes,
        }


@dataclass(frozen=True)
class MonteCarloConfig:
    """Deterministic configuration for the reduced-order P9 campaign."""

    seed: int = 20261217
    trials: int = 2000
    dt_s: float = 2.0
    max_time_s: float = 180.0

    def __post_init__(self) -> None:
        if self.trials < 1:
            raise ValueError("trials must be positive")
        if not math.isfinite(self.dt_s) or self.dt_s <= 0.0:
            raise ValueError("dt_s must be positive and finite")
        if not math.isfinite(self.max_time_s) or self.max_time_s < self.dt_s:
            raise ValueError("max_time_s must be at least one step")
        if self.seed < 0:
            raise ValueError("seed must be non-negative")


@dataclass(frozen=True)
class MonteCarloRecord:
    """One deterministic reduced-order integration trial."""

    trial_id: int
    seed: int
    category: str
    passed: bool
    mission_complete: bool
    safe_outcome: bool
    duration_s: float
    distance_m: float
    final_energy_wh: float
    min_energy_margin_m: float
    reserve_breach: bool
    geofence_breaches: int
    geofence_triggered: bool
    max_cross_track_m: float
    rtb_triggered: bool
    gnss_detected: bool
    daa_triggered: bool
    min_intruder_separation_m: float | None
    wind_mps: float
    gust_mps: float
    initial_energy_wh: float
    failure_reasons: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, object]:
        return {
            "trial_id": self.trial_id,
            "seed": self.seed,
            "category": self.category,
            "passed": self.passed,
            "mission_complete": self.mission_complete,
            "safe_outcome": self.safe_outcome,
            "duration_s": round(self.duration_s, 3),
            "distance_m": round(self.distance_m, 3),
            "final_energy_wh": round(self.final_energy_wh, 3),
            "min_energy_margin_m": round(self.min_energy_margin_m, 3),
            "reserve_breach": self.reserve_breach,
            "geofence_breaches": self.geofence_breaches,
            "geofence_triggered": self.geofence_triggered,
            "max_cross_track_m": round(self.max_cross_track_m, 3),
            "rtb_triggered": self.rtb_triggered,
            "gnss_detected": self.gnss_detected,
            "daa_triggered": self.daa_triggered,
            "min_intruder_separation_m": None
            if self.min_intruder_separation_m is None
            else round(self.min_intruder_separation_m, 3),
            "wind_mps": round(self.wind_mps, 3),
            "gust_mps": round(self.gust_mps, 3),
            "initial_energy_wh": round(self.initial_energy_wh, 3),
            "failure_reasons": list(self.failure_reasons),
        }


@dataclass(frozen=True)
class CategorySummary:
    """Aggregated pass rate and margins for one Monte Carlo category."""

    category: str
    trials: int
    passed: int
    success_rate: float
    mean_final_energy_wh: float
    worst_energy_margin_m: float
    mean_max_cross_track_m: float
    geofence_breaches: int
    geofence_triggered: int
    rtb_triggered: int
    gnss_detected: int
    daa_triggered: int
    min_intruder_separation_m: float | None

    def as_dict(self) -> dict[str, object]:
        return {
            "category": self.category,
            "trials": self.trials,
            "passed": self.passed,
            "success_rate": round(self.success_rate, 6),
            "mean_final_energy_wh": round(self.mean_final_energy_wh, 3),
            "worst_energy_margin_m": round(self.worst_energy_margin_m, 3),
            "mean_max_cross_track_m": round(self.mean_max_cross_track_m, 3),
            "geofence_breaches": self.geofence_breaches,
            "geofence_triggered": self.geofence_triggered,
            "rtb_triggered": self.rtb_triggered,
            "gnss_detected": self.gnss_detected,
            "daa_triggered": self.daa_triggered,
            "min_intruder_separation_m": None
            if self.min_intruder_separation_m is None
            else round(self.min_intruder_separation_m, 3),
        }


@dataclass(frozen=True)
class CampaignSummary:
    """Aggregate outcome of the P9 Monte Carlo campaign."""

    config: MonteCarloConfig
    records: tuple[MonteCarloRecord, ...]
    categories: tuple[CategorySummary, ...]

    @property
    def trials(self) -> int:
        return len(self.records)

    @property
    def passed(self) -> int:
        return sum(1 for record in self.records if record.passed)

    @property
    def success_rate(self) -> float:
        return self.passed / self.trials if self.trials else 0.0

    @property
    def failed_trial_ids(self) -> tuple[int, ...]:
        return tuple(record.trial_id for record in self.records if not record.passed)

    def as_dict(self, include_records: bool = False) -> dict[str, object]:
        payload: dict[str, object] = {
            "seed": self.config.seed,
            "trials": self.trials,
            "passed": self.passed,
            "failed": self.trials - self.passed,
            "success_rate": round(self.success_rate, 6),
            "dt_s": self.config.dt_s,
            "max_time_s": self.config.max_time_s,
            "categories": [item.as_dict() for item in self.categories],
        }
        if include_records:
            payload["records"] = [record.as_dict() for record in self.records]
        return payload


@dataclass(frozen=True)
class SilResult:
    """Host SIL component-integration result for the P8 C11 baseline."""

    build_ok: bool
    c_checks: int
    c_failures: int
    scenario_count: int
    scenario_checks: dict[str, bool]
    metrics: dict[str, object]
    notes: str

    @property
    def passed(self) -> bool:
        return (
            self.build_ok
            and self.c_failures == 0
            and self.c_checks >= 900
            and self.scenario_count == 12
            and bool(self.scenario_checks)
            and all(self.scenario_checks.values())
        )

    def as_dict(self) -> dict[str, object]:
        return {
            "build_ok": self.build_ok,
            "c_checks": self.c_checks,
            "c_failures": self.c_failures,
            "scenario_count": self.scenario_count,
            "scenario_checks": dict(self.scenario_checks),
            "all_scenario_checks_pass": all(self.scenario_checks.values()),
            "metrics": self.metrics,
            "notes": self.notes,
        }
