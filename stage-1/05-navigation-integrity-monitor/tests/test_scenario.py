from __future__ import annotations

import math
from typing import Any

import pytest
from nav_integrity.adapters import (
    ScriptedNavigationSource,
    SimulatedNavigationEnvironment,
    default_sensor_specs,
)
from nav_integrity.core.integrity import IntegrityMode
from nav_integrity.core.measurement import NavigationSample, SensorKind, SensorSpec
from nav_integrity.runtime import EvidenceLevel, FakeClock, RuntimeSession
from nav_integrity.scenario import run_navigation


def _session(clock: FakeClock) -> RuntimeSession:
    return RuntimeSession.create(
        "NAVINT",
        scenario_id="scenario-test",
        evidence_level=EvidenceLevel.SIM,
        code_revision="test-rev",
        clock=clock,
        stale_after_s=2.0,
    )


def _sensors() -> dict[str, SensorSpec]:
    return {spec.sensor_id: spec for spec in default_sensor_specs()}


def _sample(
    sensor_id: str,
    kind: SensorKind,
    timestamp_s: float,
    north: float = 0.0,
    east: float = 0.0,
    sigma: float = 1.0,
) -> NavigationSample:
    return NavigationSample(sensor_id, kind, timestamp_s, north, east, sigma, 0.99)


def test_default_scenario_exercises_fault_and_recovery() -> None:
    clock = FakeClock(0.0)
    environment = SimulatedNavigationEnvironment(
        gnss_step_fault_start_step=25,
        gnss_step_fault_duration_steps=12,
        gnss_step_offset_north_m=30.0,
    )
    with _session(clock) as session:
        session.supervisor.heartbeat()
        report = run_navigation(
            environment,
            session.supervisor,
            session.events,
            clock,
            _sensors(),
            dt_s=0.5,
            max_steps=60,
            wait_fn=clock.advance,
        )

    assert report.final_state == "COMPLETE"
    assert report.degraded_reason is None
    assert report.highest_mode is IntegrityMode.DEGRADED
    assert report.fault_events == 1
    assert report.recovery_events == 1
    assert report.mode_events >= 2
    assert report.accepted_measurements + report.rejected_measurements == 120
    assert report.rejected_measurements > 0
    assert report.final_snapshot.mode is IntegrityMode.NOMINAL
    assert report.final_snapshot.gnss_fault is False
    assert report.final_snapshot.position is not None
    truth = environment.true_position(report.final_snapshot.timestamp_s)
    assert report.final_snapshot.position.distance_to(truth) < 3.0

    emitted = session.events.events
    names = [event.event for event in emitted]
    assert names[0] == "navigation.initialized"
    assert "navigation.fault-declared" in names
    assert "navigation.fault-cleared" in names
    assert "measurement.rejected" in names
    assert names.count("navigation.scan") == report.steps
    assert names[-1] == "navigation.end"
    end = emitted[-1]
    assert end.data["final_state"] == "COMPLETE"
    assert end.data["fault_events"] == 1
    assert end.data["final_mode"] == "NOMINAL"
    assert all(event.run_id for event in emitted)


@pytest.mark.parametrize("fault_step", [0, 3])
def test_supervisor_fault_stops_the_loop_and_degrades(fault_step: int) -> None:
    clock = FakeClock(0.0)
    with _session(clock) as session:
        session.supervisor.heartbeat()
        report = run_navigation(
            SimulatedNavigationEnvironment(),
            session.supervisor,
            session.events,
            clock,
            _sensors(),
            max_steps=30,
            wait_fn=clock.advance,
            inject_supervisor_fault_at_step=fault_step,
        )

    assert report.final_state == "DEGRADED"
    assert report.degraded_reason == "supervisor-fault"
    assert report.steps == fault_step + 1
    names = [event.event for event in session.events.events]
    assert "navigation.degraded" in names
    assert names[-1] == "navigation.end"
    assert session.events.events[-1].data["final_state"] == "DEGRADED"


def test_untrusted_integrity_state_breaks_the_loop() -> None:
    clock = FakeClock(0.0)
    source = ScriptedNavigationSource(
        [
            [
                _sample("GNSS", SensorKind.GNSS_POSITION, 0.0),
                _sample("ODOM", SensorKind.ODOMETRY_VELOCITY, 0.0, sigma=0.1),
            ]
        ]
    )
    with _session(clock) as session:
        session.supervisor.heartbeat()
        report = run_navigation(
            source,
            session.supervisor,
            session.events,
            clock,
            _sensors(),
            dt_s=2.0,
            max_steps=10,
            wait_fn=clock.advance,
        )

    assert report.final_state == "UNTRUSTED"
    assert report.degraded_reason == "integrity-untrusted"
    assert report.final_snapshot.mode is IntegrityMode.UNTRUSTED
    names = [event.event for event in session.events.events]
    assert "navigation.untrusted-latched" in names
    assert names[-1] == "navigation.end"


def test_stale_scripted_measurements_leave_monitor_initializing() -> None:
    clock = FakeClock(0.0)
    source = ScriptedNavigationSource(
        [
            [
                _sample("GNSS", SensorKind.GNSS_POSITION, -10.0),
                _sample("ODOM", SensorKind.ODOMETRY_VELOCITY, -10.0, sigma=0.1),
            ]
        ]
    )
    with _session(clock) as session:
        session.supervisor.heartbeat()
        report = run_navigation(
            source,
            session.supervisor,
            session.events,
            clock,
            _sensors(),
            max_steps=3,
            wait_fn=clock.advance,
        )

    assert report.final_state == "INITIALIZING"
    assert report.accepted_measurements == 0
    assert report.rejected_measurements == 2
    assert report.final_snapshot.mode is IntegrityMode.INITIALIZING
    reasons = [
        event.data["reason"]
        for event in session.events.events
        if event.event == "measurement.rejected"
    ]
    assert reasons == ["measurement-stale", "measurement-stale"]


def test_empty_source_leaves_monitor_initializing() -> None:
    clock = FakeClock(0.0)
    with _session(clock) as session:
        session.supervisor.heartbeat()
        report = run_navigation(
            ScriptedNavigationSource([]),
            session.supervisor,
            session.events,
            clock,
            _sensors(),
            max_steps=4,
            wait_fn=clock.advance,
        )

    assert report.final_state == "INITIALIZING"
    assert report.accepted_measurements == 0
    assert report.rejected_measurements == 0
    assert report.steps == 4


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"dt_s": 0.0}, "dt_s must be finite and positive"),
        ({"dt_s": math.nan}, "dt_s must be finite and positive"),
        ({"max_steps": 0}, "max_steps must be a positive integer"),
        ({"max_steps": True}, "max_steps must be a positive integer"),
        (
            {"inject_supervisor_fault_at_step": -1},
            "inject_supervisor_fault_at_step must be a non-negative integer",
        ),
        (
            {"inject_supervisor_fault_at_step": True},
            "inject_supervisor_fault_at_step must be a non-negative integer",
        ),
    ],
)
def test_run_navigation_rejects_invalid_arguments(kwargs: dict[str, Any], message: str) -> None:
    clock = FakeClock(0.0)
    with _session(clock) as session:
        session.supervisor.heartbeat()
        with pytest.raises(ValueError, match=message):
            run_navigation(
                SimulatedNavigationEnvironment(),
                session.supervisor,
                session.events,
                clock,
                _sensors(),
                wait_fn=clock.advance,
                **kwargs,
            )
