"""P7 deterministic scenario catalogue and pass/fail checks."""

from __future__ import annotations

from typing import Any

import pytest

from mission_autonomy import (
    SCENARIO_NAMES,
    build_scenario_catalogue,
    run_all_scenarios,
    run_scenario,
    scenario_by_name,
)
from mission_autonomy.simulation import ScenarioResult


def _forbidden_keys(payload: object) -> list[str]:
    found: list[str] = []

    def walk(value: object) -> None:
        if isinstance(value, dict):
            for key, child in value.items():
                lowered = str(key).lower()
                for token in (
                    "cargo_release",
                    "release_cargo",
                    "weapon",
                    "effector",
                    "fire",
                    "target",
                ):
                    if token in lowered:
                        found.append(lowered)
                walk(child)
        elif isinstance(value, (list, tuple)):
            for child in value:
                walk(child)

    walk(payload)
    return found


def test_scenario_catalogue_has_fourteen_unique_deterministic_definitions() -> None:
    catalogue = build_scenario_catalogue()
    assert tuple(definition.name for definition in catalogue) == SCENARIO_NAMES
    assert len(catalogue) == 14
    assert len(set(SCENARIO_NAMES)) == 14
    for definition in catalogue:
        assert definition.seed == 20261217
        assert definition.duration_s > 0.0
        assert definition.dt_s > 0.0
        steps = round(definition.duration_s / definition.dt_s)
        assert steps * definition.dt_s == pytest.approx(definition.duration_s)
        assert scenario_by_name(definition.name) is not None
    with pytest.raises(KeyError):
        scenario_by_name("not_a_real_scenario")


def test_all_scenarios_execute_and_every_check_passes() -> None:
    results = run_all_scenarios()
    assert tuple(results) == SCENARIO_NAMES
    total_steps = 0
    total_events = 0
    for name in SCENARIO_NAMES:
        result = results[name]
        assert isinstance(result, ScenarioResult)
        assert len(result.times) == len(result.outputs)
        total_steps += len(result.times)
        total_events += len(result.events)
        assert result.metrics.get("all_checks_pass") is True
        checks = result.metrics.get("checks")
        assert isinstance(checks, dict)
        assert checks, f"{name} must expose non-empty checks"
        assert all(bool(value) for value in checks.values()), f"{name} failed: {checks}"
        assert result.metrics.get("steps") == len(result.times)
        assert result.metrics.get("event_count") == len(result.events)
        final = result.final
        assert final.valid is True
        assert "PAYLOAD_MONITOR_ONLY" in final.hmi.flags
        assert _forbidden_keys(final.as_dict()) == []
        assert _forbidden_keys(result.metrics) == []
    assert total_steps == 176
    assert total_events == 216


def test_scenario_runs_are_byte_level_deterministic() -> None:
    first = run_scenario(scenario_by_name("hmi_benchmark_alerts"))
    second = run_scenario(scenario_by_name("hmi_benchmark_alerts"))
    assert first.times == second.times
    assert first.outputs == second.outputs
    assert first.events == second.events
    assert first.metrics == second.metrics
    assert first.as_summary_dict() == second.as_summary_dict()

    mission_first = run_scenario(scenario_by_name("manual_takeover_termination"))
    mission_second = run_scenario(scenario_by_name("manual_takeover_termination"))
    assert mission_first.final.authority.state == mission_second.final.authority.state
    assert mission_first.final.manual.latched == mission_second.final.manual.latched


def test_scenario_specific_safety_outcomes_are_preserved() -> None:
    results = run_all_scenarios()

    datalink = results["datalink_loss_rtb"]
    loss_times = [
        t
        for t, output in zip(datalink.times, datalink.outputs, strict=True)
        if not output.failsafe.link.link_ok
    ]
    assert loss_times[0] == pytest.approx(3.5)
    assert datalink.final.failsafe.action == "RTB"
    assert datalink.final.failsafe.backup_site_id == "HOME-PAD"

    weather = results["weather_geofence_priority"]
    final = weather.final
    assert final.failsafe.action == "CONTAINMENT"
    assert final.failsafe.priority == 4
    assert {trigger.source for trigger in final.failsafe.triggers} == {"GEOFENCE", "WEATHER"}

    energy = results["energy_emergency_land"]
    assert energy.final.failsafe.action == "EMERGENCY_LAND"
    assert energy.final.failsafe.backup_site_id == "EMERG-SAFE-1"

    manual = results["manual_takeover_termination"]
    states = [output.manual.latched for output in manual.outputs]
    assert any(states)
    assert manual.final.manual.latched is False
    assert manual.final.manual.last_feedback == "GROUND_RESET_AUTHORIZED"

    hmi = results["hmi_benchmark_alerts"]
    assert max(output.hmi.display_latency_ms for output in hmi.outputs) <= 200.0
    assert all(
        sum(1 for alert in output.hmi.alerts if alert.severity != "CRITICAL") <= 8
        for output in hmi.outputs
    )
    metric: Any = hmi.metrics.get("max_command_actions")
    assert metric == 2
    assert hmi.metrics.get("max_command_elapsed_s") == pytest.approx(2.9)

    fleet = results["fleet_sharing_civil_standalone"]
    sequence: list[str] = []
    for output in fleet.outputs:
        status = output.mission.fleet_sharing_status
        if not sequence or sequence[-1] != status:
            sequence.append(status)
    assert sequence == ["UNAVAILABLE", "NOMINAL", "DEGRADED", "UNAVAILABLE"] or sequence == [
        "NOMINAL",
        "DEGRADED",
        "UNAVAILABLE",
    ]
