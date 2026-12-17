"""MIL scenario wrappers consuming the P6 and P7 deterministic catalogues read-only."""

from __future__ import annotations

from gnc_fms.scenarios import build_scenario_catalogue as build_p6_catalogue
from gnc_fms.simulation import ScenarioDefinition as P6ScenarioDefinition
from gnc_fms.simulation import run_scenario as run_p6_scenario
from mission_autonomy.scenarios import build_scenario_catalogue as build_p7_catalogue
from mission_autonomy.simulation import run_scenario as run_p7_scenario

from .catalog import mil_test_id
from .models import TestResult


def _p6_definition(name: str) -> P6ScenarioDefinition:
    for definition in build_p6_catalogue():
        if definition.name == name:
            return definition
    raise KeyError(f"Unknown P6 scenario: {name}")


def run_p6_mil(name: str) -> TestResult:
    """Execute one P6 scenario and return a P9 MIL result."""

    definition = _p6_definition(name)
    result = run_p6_scenario(definition)
    metrics = dict(result.metrics)
    passed = bool(metrics.get("all_checks_pass", False))
    return TestResult(
        test_id=mil_test_id("P6", name),
        level="MIL",
        status="PASS" if passed else "FAIL",
        scenario=name,
        steps=int(result.time_s.size),
        metrics=metrics,
        evidence="12-results-and-evidence/p9/p9_mil_results.csv",
        notes=definition.description,
    )


def run_p7_mil(name: str) -> TestResult:
    """Execute one P7 scenario and return a P9 MIL result."""

    definitions = {definition.name: definition for definition in build_p7_catalogue()}
    if name not in definitions:
        raise KeyError(f"Unknown P7 scenario: {name}")
    definition = definitions[name]
    result = run_p7_scenario(definition)
    metrics = dict(result.metrics)
    passed = bool(metrics.get("all_checks_pass", False))
    return TestResult(
        test_id=mil_test_id("P7", name),
        level="MIL",
        status="PASS" if passed else "FAIL",
        scenario=name,
        steps=len(result.times),
        metrics=metrics,
        evidence="12-results-and-evidence/p9/p9_mil_results.csv",
        notes=definition.description,
    )


def p6_scenario_names() -> tuple[str, ...]:
    return tuple(definition.name for definition in build_p6_catalogue())


def p7_scenario_names() -> tuple[str, ...]:
    return tuple(definition.name for definition in build_p7_catalogue())


def run_all_mil() -> tuple[TestResult, ...]:
    """Run all P6 and P7 deterministic MIL scenarios in catalogue order."""

    results: list[TestResult] = []
    for name in p6_scenario_names():
        results.append(run_p6_mil(name))
    for name in p7_scenario_names():
        results.append(run_p7_mil(name))
    return tuple(results)
