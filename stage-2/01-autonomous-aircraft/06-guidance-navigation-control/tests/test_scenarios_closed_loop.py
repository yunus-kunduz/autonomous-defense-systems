"""Closed-loop P6 scenario matrix verification on the P3 6-DOF plant."""

from __future__ import annotations

from collections.abc import Iterator

import numpy as np
import pytest

from gnc_fms import (
    ScenarioDefinition,
    ScenarioResult,
    build_scenario_catalogue,
    run_scenario,
    scenario_by_name,
)

EXPECTED_SCENARIOS = (
    "nominal_route",
    "crosswind_route",
    "geofence_containment",
    "low_energy_rtb",
    "traffic_daa_avoid",
    "envelope_limits",
    "nav_invalid_failsafe",
    "transition_nominal",
    "transition_abort",
    "landing_nominal",
    "landing_go_around_occupied",
    "landing_go_around_wind",
    "landing_divert_unavailable",
)


def _f(metrics: dict[str, object], key: str) -> float:
    value = metrics[key]
    assert isinstance(value, (int, float)) and not isinstance(value, bool), key
    return float(value)


def _i(metrics: dict[str, object], key: str) -> int:
    value = metrics[key]
    assert isinstance(value, int) and not isinstance(value, bool), key
    return value


def _b(metrics: dict[str, object], key: str) -> bool:
    value = metrics[key]
    assert isinstance(value, bool), key
    return value


def _list(metrics: dict[str, object], key: str) -> list[object]:
    value = metrics[key]
    assert isinstance(value, list), key
    return value


def _s(metrics: dict[str, object], key: str) -> str:
    value = metrics[key]
    assert isinstance(value, str), key
    return value


def _floats(metrics: dict[str, object], key: str) -> list[float]:
    values: list[float] = []
    for item in _list(metrics, key):
        assert isinstance(item, (int, float)) and not isinstance(item, bool), key
        values.append(float(item))
    return values


def _optional_f(metrics: dict[str, object], key: str) -> float | None:
    value = metrics[key]
    if value is None:
        return None
    assert isinstance(value, (int, float)) and not isinstance(value, bool), key
    return float(value)


@pytest.fixture(scope="module")
def results() -> Iterator[dict[str, ScenarioResult]]:
    computed = {
        definition.name: run_scenario(definition) for definition in build_scenario_catalogue()
    }
    yield computed


def test_scenario_catalogue_is_complete_and_unique() -> None:
    catalogue = build_scenario_catalogue()
    names = tuple(definition.name for definition in catalogue)
    assert names == EXPECTED_SCENARIOS
    assert len(set(names)) == len(names)
    assert all(definition.description for definition in catalogue)
    assert all(definition.duration_s > 0.0 for definition in catalogue)
    assert scenario_by_name("nominal_route").name == "nominal_route"
    with pytest.raises(KeyError):
        scenario_by_name("does_not_exist")
    with pytest.raises(ValueError):
        ScenarioDefinition("bad", "bad route", "route")
    with pytest.raises(ValueError):
        ScenarioDefinition("bad", "bad landing", "landing")
    with pytest.raises(ValueError):
        ScenarioDefinition("bad", "bad duration", "route", duration_s=0.0)


def test_all_scenario_checks_pass_and_traces_are_consistent(
    results: dict[str, ScenarioResult],
) -> None:
    for name, result in results.items():
        metrics = result.metrics
        assert _b(metrics, "all_checks_pass") is True, (name, metrics["checks"])
        assert result.time_s.size == result.position_ned_m.shape[0]
        assert result.position_ned_m.shape[1] == 3
        assert result.velocity_ned_mps.shape == result.position_ned_m.shape
        assert result.surface_deflections_rad.shape == result.position_ned_m.shape
        assert result.desired_altitude_m.shape == result.time_s.shape
        assert np.all(np.diff(result.time_s) > 0.0)
        assert np.all(np.isfinite(result.position_ned_m))
        assert np.all(np.isfinite(result.velocity_ned_mps))
        assert np.all(np.isfinite(result.euler_rad))
        assert np.all(np.isfinite(result.thrust_forward_n))
        assert np.all(np.isfinite(result.thrust_vtol_n))
        assert np.all(np.isfinite(result.surface_deflections_rad))
        assert np.all(np.abs(result.surface_deflections_rad) <= 0.35 + 1e-9)
        assert len(result.geofence_status) == result.time_s.size
        assert len(result.daa_alert) == result.time_s.size
        assert len(result.energy_status) == result.time_s.size
        assert len(result.landing_decision) == result.time_s.size
        assert len(result.transition_state) == result.time_s.size
        assert len(result.events) == _i(metrics, "event_count")
        for event in result.events:
            assert set(event) == {"time_s", "kind", "detail"}
        summary = result.as_summary_dict()
        assert summary["scenario"] == name
        assert summary["steps"] == result.time_s.size


def test_route_and_crosswind_tracking(results: dict[str, ScenarioResult]) -> None:
    nominal = results["nominal_route"].metrics
    assert _b(nominal, "route_complete") is True
    assert _i(nominal, "geofence_warning_steps") == 0
    assert _i(nominal, "geofence_breach_steps") == 0
    assert _i(nominal, "envelope_active_steps") == 0
    assert _i(nominal, "transition_abort_steps") == 0
    assert 59.0 <= _f(nominal, "min_altitude_m") <= 61.0
    assert _f(nominal, "max_altitude_m") <= 62.0
    assert _f(nominal, "max_horizontal_speed_mps") <= 24.0
    assert _f(nominal, "max_cross_track_error_m") <= 130.0
    assert "WING" in _list(nominal, "transition_states")
    assert _list(nominal, "actions") == ["TRACK_ROUTE"]
    assert _f(nominal, "max_bank_rad") <= 0.6
    assert _f(nominal, "max_pitch_rad") <= 0.35

    crosswind = results["crosswind_route"].metrics
    assert _b(crosswind, "route_complete") is True
    assert _i(crosswind, "geofence_warning_steps") == 0
    assert _i(crosswind, "geofence_breach_steps") == 0
    assert _i(crosswind, "transition_abort_steps") == 0
    assert _f(crosswind, "max_cross_track_error_m") <= 130.0
    assert _f(crosswind, "max_horizontal_speed_mps") <= 24.5
    assert 57.0 <= _f(crosswind, "min_altitude_m") <= 60.0
    assert _f(crosswind, "max_altitude_m") <= 63.0


def test_geofence_low_energy_and_envelope_scenarios(results: dict[str, ScenarioResult]) -> None:
    geofence = results["geofence_containment"].metrics
    assert _i(geofence, "geofence_breach_steps") == 0
    assert _i(geofence, "geofence_warning_steps") > 0
    assert "CONTAINMENT" in _list(geofence, "actions")
    assert "WARNING" in _list(geofence, "geofence_statuses")

    energy = results["low_energy_rtb"].metrics
    assert _i(energy, "energy_rtb_steps") > 0
    assert "RTB" in _list(energy, "actions")
    assert _f(energy, "min_energy_wh") < 1600.0
    assert _i(energy, "geofence_breach_steps") == 0

    envelope_result = results["envelope_limits"]
    envelope = envelope_result.metrics
    assert _i(envelope, "envelope_active_steps") == envelope_result.time_s.size
    assert _f(envelope, "max_horizontal_speed_mps") <= 30.1
    assert _f(envelope, "max_altitude_m") <= 125.0
    assert _i(envelope, "geofence_breach_steps") == 0
    assert _i(envelope, "transition_abort_steps") == 0
    assert _b(envelope, "route_complete") is True
    np.testing.assert_allclose(envelope_result.desired_altitude_m, 120.0, atol=1e-6)
    assert float(np.max(envelope_result.desired_speed_mps)) <= 30.0 + 1e-9


def test_nav_invalid_and_traffic_daa_scenarios(results: dict[str, ScenarioResult]) -> None:
    nav_invalid = results["nav_invalid_failsafe"].metrics
    assert _i(nav_invalid, "nav_invalid_steps") > 0
    assert _i(nav_invalid, "transition_abort_steps") > 0
    assert "HOLD" in _list(nav_invalid, "actions")
    assert _f(nav_invalid, "final_horizontal_speed_mps") <= 0.5
    assert _i(nav_invalid, "geofence_breach_steps") == 0
    assert _i(nav_invalid, "geofence_warning_steps") == 0
    assert "ABORT_TO_HOVER" in _list(nav_invalid, "transition_states")
    nav_result = results["nav_invalid_failsafe"]
    assert bool(nav_result.envelope_active[-1]) is True

    traffic = results["traffic_daa_avoid"].metrics
    assert _i(traffic, "daa_advisory_steps") > 0
    assert _i(traffic, "daa_corrective_steps") > 0
    assert _i(traffic, "daa_warning_steps") > 0
    assert "DAA_AVOID" in _list(traffic, "actions")
    assert "WARNING" in _list(traffic, "daa_alerts")
    min_sep = _optional_f(traffic, "min_daa_separation_m")
    assert min_sep is not None and min_sep >= 20.0
    assert _i(traffic, "geofence_breach_steps") == 0
    # The intruder crosses slightly above the route altitude, so the vertical
    # escape now descends away from it instead of always climbing; the escape
    # remains bounded and recovers toward the route altitude.
    assert _f(traffic, "min_altitude_m") <= 55.0
    assert _f(traffic, "min_altitude_m") >= 40.0
    assert _f(traffic, "max_altitude_m") <= 75.0
    assert _i(traffic, "transition_abort_steps") == 0


def test_transition_nominal_and_abort(results: dict[str, ScenarioResult]) -> None:
    nominal = results["transition_nominal"]
    nominal_metrics = nominal.metrics
    assert _i(nominal_metrics, "transition_abort_steps") == 0
    assert _i(nominal_metrics, "transition_safe_recovery_steps") == 0
    states = _list(nominal_metrics, "transition_states")
    assert "HOVER" in states
    assert "TRANSITION_TO_WING" in states
    assert "WING" in states
    assert "TRANSITION_TO_HOVER" in states
    assert _f(nominal_metrics, "max_altitude_m") <= 61.0
    assert _f(nominal_metrics, "min_altitude_m") >= 59.0
    assert _f(nominal_metrics, "max_horizontal_speed_mps") >= 21.0
    assert _f(nominal_metrics, "final_horizontal_speed_mps") <= 0.5
    eta = nominal.eta
    assert float(np.min(eta)) <= 0.01
    assert float(np.max(eta)) >= 0.98
    assert abs(float(eta[-1])) <= 0.02

    abort = results["transition_abort"]
    abort_metrics = abort.metrics
    assert _i(abort_metrics, "transition_abort_steps") > 0
    assert "ABORT_TO_HOVER" in _list(abort_metrics, "transition_states")
    assert "HOLD" in _list(abort_metrics, "actions")
    assert _f(abort_metrics, "max_horizontal_speed_mps") <= 15.0
    assert _f(abort_metrics, "final_horizontal_speed_mps") <= 0.5
    # Health fault is injected at 12 s while eta is still below full wing blend.
    assert float(abort.eta[-1]) <= 0.02
    assert float(np.max(abort.eta)) < 0.8


def test_precision_landing_and_go_around_divert(results: dict[str, ScenarioResult]) -> None:
    landing = results["landing_nominal"]
    metrics = landing.metrics
    assert _b(metrics, "touchdown") is True
    assert _i(metrics, "touchdown_events") == 1
    assert _i(metrics, "precision_lock_steps") > 0
    assert _s(metrics, "final_landing_decision") == "LAND"
    assert _list(metrics, "actions") == ["LAND", "LAND_APPROACH"]
    assert _i(metrics, "geofence_breach_steps") == 0
    assert _i(metrics, "envelope_active_steps") == 0
    position_error = _optional_f(metrics, "touchdown_position_error_m")
    vertical = _optional_f(metrics, "touchdown_vertical_mps")
    horizontal = _optional_f(metrics, "touchdown_horizontal_mps")
    confidence = _optional_f(metrics, "touchdown_confidence")
    assert position_error is not None and position_error <= 0.5
    assert vertical is not None and vertical <= 1.5
    assert horizontal is not None and horizontal <= 1.0
    assert confidence is not None and confidence >= 0.75
    assert _f(metrics, "final_altitude_m") <= 1.0
    assert _f(metrics, "final_horizontal_speed_mps") <= 1.0
    assert "LAND" in _list(metrics, "landing_decisions")
    assert "CONTINUE" in _list(metrics, "landing_decisions")

    occupied = results["landing_go_around_occupied"].metrics
    assert _i(occupied, "landing_go_around_steps") > 0
    assert _b(occupied, "touchdown") is False
    assert _list(occupied, "actions") == ["GO_AROUND"]
    assert _f(occupied, "final_altitude_m") >= 49.0
    assert _i(occupied, "precision_lock_steps") == 0

    wind = results["landing_go_around_wind"].metrics
    assert _i(wind, "landing_go_around_steps") > 0
    assert _b(wind, "touchdown") is False
    assert _list(wind, "actions") == ["GO_AROUND"]
    assert _f(wind, "final_altitude_m") >= 49.0
    assert _i(wind, "precision_lock_steps") == 0

    divert_result = results["landing_divert_unavailable"]
    divert = divert_result.metrics
    assert _i(divert, "landing_divert_steps") > 0
    assert _b(divert, "touchdown") is False
    assert _list(divert, "actions") == ["DIVERT"]
    assert _f(divert, "final_altitude_m") >= 49.0
    final_position = _floats(divert, "final_position_ned_m")
    assert len(final_position) == 3
    assert abs(final_position[0] - 200.0) <= 5.0
    assert abs(final_position[1] - 0.0) <= 5.0
