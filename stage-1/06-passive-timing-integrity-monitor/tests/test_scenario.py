from __future__ import annotations

import math
from typing import Any

import pytest
from timing_integrity.adapters import (
    ScriptedTimingSource,
    SimulatedTimingEnvironment,
    default_source_specs,
)
from timing_integrity.core.integrity import IntegrityConfig, IntegrityMode
from timing_integrity.core.measurement import (
    SourceSpec,
    TimingSample,
    TimingSourceKind,
)
from timing_integrity.runtime import EventLevel, EvidenceLevel, FakeClock, RuntimeSession
from timing_integrity.scenario import run_timing


def _session(clock: FakeClock) -> RuntimeSession:
    return RuntimeSession.create(
        "TIMINGINT",
        scenario_id="scenario-test",
        evidence_level=EvidenceLevel.SIM,
        code_revision="test-rev",
        clock=clock,
        stale_after_s=2.0,
    )


def _sources() -> dict[str, SourceSpec]:
    return {spec.source_id: spec for spec in default_source_specs()}


def _sample(
    source_id: str,
    kind: TimingSourceKind,
    timestamp_s: float,
    offset_s: float = 0.0,
) -> TimingSample:
    return TimingSample(source_id, kind, timestamp_s, offset_s, 0.0004, 0.99)


def test_default_scenario_exercises_fault_holdover_and_recovery() -> None:
    clock = FakeClock(0.0)
    environment = SimulatedTimingEnvironment(
        reference_step_fault_start_step=25,
        reference_step_fault_duration_steps=12,
        reference_step_offset_s=0.02,
    )
    with _session(clock) as session:
        session.supervisor.heartbeat()
        report = run_timing(
            environment,
            session.supervisor,
            session.events,
            clock,
            _sources(),
            dt_s=0.5,
            max_steps=60,
            wait_fn=clock.advance,
        )

    assert report.steps == 60
    assert report.final_state == "COMPLETE"
    assert report.degraded_reason is None
    assert report.highest_mode is IntegrityMode.HOLDOVER
    assert report.fault_events == 1
    assert report.recovery_events == 1
    assert report.holdover_events == 1
    assert report.mode_events >= 3
    assert report.accepted_measurements + report.rejected_measurements == 120
    assert report.rejected_measurements == 14
    assert report.final_snapshot.mode is IntegrityMode.LOCKED
    assert report.final_snapshot.reason == "locked"
    assert report.final_snapshot.reference_fault is False
    assert report.final_snapshot.holdover_active is False
    assert report.final_snapshot.offset_s is not None
    error = report.final_snapshot.offset_s - environment.true_offset(
        report.final_snapshot.timestamp_s
    )
    assert abs(error) < 0.005

    emitted = session.events.events
    names = [event.event for event in emitted]
    assert names[0] == "timing.initialized"
    assert "timing.fault-declared" in names
    assert "timing.fault-cleared" in names
    assert "timing.mode-changed" in names
    assert "measurement.rejected" in names
    assert names.count("timing.scan") == report.steps
    assert names[-1] == "timing.end"
    initialized = next(event for event in emitted if event.event == "timing.initialized")
    assert initialized.level is EventLevel.INFO
    assert initialized.data["source_id"] == "PPS"
    declared = next(event for event in emitted if event.event == "timing.fault-declared")
    assert declared.level is EventLevel.ERROR
    assert declared.data["source_id"] == "PPS"
    changed = next(
        event
        for event in emitted
        if event.event == "timing.mode-changed" and event.data.get("previous_mode") == "LOCKED"
    )
    assert changed.level is EventLevel.WARNING
    assert changed.data["mode"] == "HOLDOVER"
    cleared = next(event for event in emitted if event.event == "timing.fault-cleared")
    assert cleared.level is EventLevel.WARNING
    assert cleared.data["source_id"] == "PPS"
    end = emitted[-1]
    assert end.level is EventLevel.INFO
    assert end.data["final_state"] == "COMPLETE"
    assert end.data["fault_events"] == 1
    assert end.data["recovery_events"] == 1
    assert end.data["final_mode"] == "LOCKED"
    assert end.data["final_reference_fault"] is False
    assert all(event.run_id for event in emitted)


@pytest.mark.parametrize("fault_step", [0, 3])
def test_supervisor_fault_stops_the_loop_and_degrades(fault_step: int) -> None:
    clock = FakeClock(0.0)
    with _session(clock) as session:
        session.supervisor.heartbeat()
        report = run_timing(
            SimulatedTimingEnvironment(),
            session.supervisor,
            session.events,
            clock,
            _sources(),
            max_steps=30,
            wait_fn=clock.advance,
            inject_supervisor_fault_at_step=fault_step,
        )

    assert report.final_state == "DEGRADED"
    assert report.degraded_reason == "supervisor-fault"
    assert report.steps == fault_step + 1
    names = [event.event for event in session.events.events]
    assert "timing.degraded" in names
    assert names[-1] == "timing.end"
    degraded = next(event for event in session.events.events if event.event == "timing.degraded")
    assert degraded.level is EventLevel.WARNING
    assert degraded.data["reason"] == "supervisor-fault"
    assert session.events.events[-1].data["final_state"] == "DEGRADED"
    assert session.events.events[-1].level is EventLevel.WARNING


def test_untrusted_integrity_state_breaks_the_loop() -> None:
    clock = FakeClock(0.0)
    with _session(clock) as session:
        session.supervisor.heartbeat()
        report = run_timing(
            SimulatedTimingEnvironment(),
            session.supervisor,
            session.events,
            clock,
            _sources(),
            integrity_config=IntegrityConfig(untrusted_offset_std_s=0.0001),
            dt_s=0.5,
            max_steps=10,
            wait_fn=clock.advance,
        )

    assert report.steps == 1
    assert report.final_state == "UNTRUSTED"
    assert report.degraded_reason == "integrity-untrusted"
    assert report.highest_mode is IntegrityMode.UNTRUSTED
    assert report.final_snapshot.mode is IntegrityMode.UNTRUSTED
    assert report.final_snapshot.reason == "covariance-exceeded"
    names = [event.event for event in session.events.events]
    assert "timing.untrusted-latched" in names
    assert names[-1] == "timing.end"
    latched = next(
        event for event in session.events.events if event.event == "timing.untrusted-latched"
    )
    assert latched.level is EventLevel.ERROR
    assert session.events.events[-1].data["final_state"] == "UNTRUSTED"
    assert session.events.events[-1].data["highest_mode"] == "UNTRUSTED"


def test_run_ending_in_holdover_reports_holdover_state() -> None:
    clock = FakeClock(0.0)
    source = ScriptedTimingSource(
        [
            [_sample("PPS", TimingSourceKind.REFERENCE, 0.0)],
            [],
            [],
        ]
    )
    with _session(clock) as session:
        session.supervisor.heartbeat()
        report = run_timing(
            source,
            session.supervisor,
            session.events,
            clock,
            _sources(),
            dt_s=0.5,
            max_steps=3,
            wait_fn=clock.advance,
        )

    assert report.steps == 3
    assert report.final_state == "HOLDOVER"
    assert report.degraded_reason is None
    assert report.highest_mode is IntegrityMode.HOLDOVER
    assert report.holdover_events == 1
    assert report.final_snapshot.mode is IntegrityMode.HOLDOVER
    assert report.final_snapshot.reason == "holdover-stale"
    assert report.final_snapshot.holdover_active is True
    assert report.final_snapshot.reference_age_s == pytest.approx(1.0)
    assert session.events.events[-1].data["final_holdover_active"] is True


def test_stale_scripted_measurements_leave_monitor_initializing() -> None:
    clock = FakeClock(0.0)
    source = ScriptedTimingSource(
        [
            [
                _sample("PPS", TimingSourceKind.REFERENCE, -10.0),
                _sample("TOD", TimingSourceKind.BACKUP, -10.0),
            ]
        ]
    )
    with _session(clock) as session:
        session.supervisor.heartbeat()
        report = run_timing(
            source,
            session.supervisor,
            session.events,
            clock,
            _sources(),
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
    rejected_event = next(
        event for event in session.events.events if event.event == "measurement.rejected"
    )
    assert rejected_event.level is EventLevel.WARNING
    assert rejected_event.data["source_id"] == "PPS"
    assert rejected_event.data["kind"] == "reference"


def test_future_timestamp_is_rejected() -> None:
    clock = FakeClock(0.0)
    source = ScriptedTimingSource([[_sample("PPS", TimingSourceKind.REFERENCE, 1.0)]])
    with _session(clock) as session:
        session.supervisor.heartbeat()
        report = run_timing(
            source,
            session.supervisor,
            session.events,
            clock,
            _sources(),
            max_steps=1,
            wait_fn=clock.advance,
        )
    assert report.final_state == "INITIALIZING"
    assert report.rejected_measurements == 1
    rejected = next(
        event for event in session.events.events if event.event == "measurement.rejected"
    )
    assert rejected.data["reason"] == "timestamp-in-future"


def test_empty_source_leaves_monitor_initializing_and_uses_default_wait() -> None:
    clock = FakeClock(0.0)
    with _session(clock) as session:
        session.supervisor.heartbeat()
        report = run_timing(
            ScriptedTimingSource([]),
            session.supervisor,
            session.events,
            clock,
            _sources(),
            dt_s=0.0001,
            max_steps=1,
        )

    assert report.final_state == "INITIALIZING"
    assert report.accepted_measurements == 0
    assert report.rejected_measurements == 0
    assert report.steps == 1
    assert report.highest_mode is IntegrityMode.INITIALIZING


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"dt_s": 0.0}, "dt_s must be finite and positive"),
        ({"dt_s": -1.0}, "dt_s must be finite and positive"),
        ({"dt_s": math.nan}, "dt_s must be finite and positive"),
        ({"dt_s": math.inf}, "dt_s must be finite and positive"),
        ({"max_steps": 0}, "max_steps must be a positive integer"),
        ({"max_steps": True}, "max_steps must be a positive integer"),
        ({"max_steps": 1.5}, "max_steps must be a positive integer"),
        (
            {"inject_supervisor_fault_at_step": -1},
            "inject_supervisor_fault_at_step must be a non-negative integer",
        ),
        (
            {"inject_supervisor_fault_at_step": True},
            "inject_supervisor_fault_at_step must be a non-negative integer",
        ),
        (
            {"inject_supervisor_fault_at_step": 1.5},
            "inject_supervisor_fault_at_step must be a non-negative integer",
        ),
    ],
)
def test_run_timing_rejects_invalid_arguments(kwargs: dict[str, Any], message: str) -> None:
    clock = FakeClock(0.0)
    with _session(clock) as session:
        session.supervisor.heartbeat()
        with pytest.raises(ValueError, match=message):
            run_timing(
                SimulatedTimingEnvironment(),
                session.supervisor,
                session.events,
                clock,
                _sources(),
                wait_fn=clock.advance,
                **kwargs,
            )
