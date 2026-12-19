from __future__ import annotations

import math
from typing import Any

import pytest
from magnetic_heading.adapters import SimulatedMagneticEnvironment
from magnetic_heading.core.integrity import IntegrityConfig, IntegrityMode
from magnetic_heading.core.measurement import MeasurementConfig, SourceHealthConfig
from magnetic_heading.runtime import EventLevel, EvidenceLevel, FakeClock, RuntimeSession
from magnetic_heading.scenario import run_magnetic


def _session(clock: FakeClock) -> RuntimeSession:
    return RuntimeSession.create(
        "MAGNETIC",
        scenario_id="scenario-test",
        evidence_level=EvidenceLevel.SIM,
        code_revision="test-rev",
        clock=clock,
        stale_after_s=2.0,
    )


def test_default_scenario_exercises_fault_quarantine_and_recovery() -> None:
    clock = FakeClock(0.0)
    environment = SimulatedMagneticEnvironment(
        seed=17,
        initial_heading_deg=35.0,
        heading_rate_deg_per_s=1.0,
        declination_deg=4.0,
        field_strength_ut=20.0,
        noise_sigma_ut=0.15,
        observation_uncertainty_ut=0.22,
        step_fault_start_step=25,
        step_fault_duration_steps=12,
        step_fault_bias_bx_ut=7.0,
        step_fault_bias_by_ut=-5.0,
        faulty_channel_id="MAG2",
    )
    with _session(clock) as session:
        session.supervisor.heartbeat()
        report = run_magnetic(
            environment,
            session.supervisor,
            session.events,
            clock,
            dt_s=0.25,
            max_steps=100,
            wait_fn=clock.advance,
        )

    assert report.steps == 100
    assert report.final_state == "COMPLETE"
    assert report.degraded_reason is None
    assert report.highest_mode is IntegrityMode.DEGRADED
    assert report.fault_events == 1
    assert report.recovery_events == 1
    assert report.mode_events == 3
    assert report.accepted_measurements + report.rejected_measurements == 400
    assert report.accepted_measurements == 387
    assert report.rejected_measurements == 13
    snapshot = report.final_snapshot
    assert snapshot.mode is IntegrityMode.MONITORING
    assert snapshot.reason == "monitoring"
    assert snapshot.initialized is True
    assert snapshot.heading_deg is not None
    assert snapshot.heading_std_deg is not None
    assert snapshot.heading_std_deg > 0.0
    assert snapshot.field_strength_ut == pytest.approx(20.0, abs=1.0)
    true_heading = environment.true_heading_deg(snapshot.timestamp_s)
    error = (snapshot.heading_deg - true_heading + 180.0) % 360.0 - 180.0
    assert abs(error) < 5.0
    assert snapshot.faulted_channels == ()
    assert snapshot.active_channels == ("MAG0", "MAG1", "MAG2", "MAG3")

    emitted = session.events.events
    names = [event.event for event in emitted]
    assert names[0] == "magnetic.initialized"
    assert "magnetic.channel-fault-declared" in names
    assert "magnetic.channel-fault-cleared" in names
    assert "magnetic.mode-changed" in names
    assert "measurement.rejected" in names
    assert names.count("magnetic.scan") == report.steps
    assert names[-1] == "magnetic.end"
    initialized = next(event for event in emitted if event.event == "magnetic.initialized")
    assert initialized.level is EventLevel.INFO
    declared = next(event for event in emitted if event.event == "magnetic.channel-fault-declared")
    assert declared.level is EventLevel.ERROR
    assert declared.data["channel_id"] == "MAG2"
    cleared = next(event for event in emitted if event.event == "magnetic.channel-fault-cleared")
    assert cleared.level is EventLevel.WARNING
    assert cleared.data["channel_id"] == "MAG2"
    changed = next(
        event
        for event in emitted
        if event.event == "magnetic.mode-changed"
        and event.data.get("previous_mode") == "MONITORING"
    )
    assert changed.level is EventLevel.WARNING
    assert changed.data["mode"] == "DEGRADED"
    end = emitted[-1]
    assert end.level is EventLevel.INFO
    assert end.data["final_state"] == "COMPLETE"
    assert end.data["fault_events"] == 1
    assert end.data["recovery_events"] == 1
    assert end.data["final_mode"] == "MONITORING"
    assert end.data["final_faulted_channels"] == []
    assert all(event.run_id for event in emitted)


@pytest.mark.parametrize("fault_step", [0, 3])
def test_supervisor_fault_stops_loop_and_degrades(fault_step: int) -> None:
    clock = FakeClock(0.0)
    with _session(clock) as session:
        session.supervisor.heartbeat()
        report = run_magnetic(
            SimulatedMagneticEnvironment(),
            session.supervisor,
            session.events,
            clock,
            max_steps=30,
            wait_fn=clock.advance,
            inject_supervisor_fault_at_step=fault_step,
        )
    assert report.final_state == "DEGRADED"
    assert report.degraded_reason == "supervisor-fault"
    assert report.steps == fault_step + 1
    names = [event.event for event in session.events.events]
    assert "magnetic.degraded" in names
    assert names[-1] == "magnetic.end"
    degraded = next(event for event in session.events.events if event.event == "magnetic.degraded")
    assert degraded.level is EventLevel.WARNING
    assert degraded.data["reason"] == "supervisor-fault"
    assert degraded.data["detail"] == "injected-test-fault"
    assert session.events.events[-1].data["final_state"] == "DEGRADED"
    assert session.events.events[-1].level is EventLevel.WARNING


def test_untrusted_integrity_state_breaks_the_loop() -> None:
    clock = FakeClock(0.0)
    with _session(clock) as session:
        session.supervisor.heartbeat()
        report = run_magnetic(
            SimulatedMagneticEnvironment(),
            session.supervisor,
            session.events,
            clock,
            integrity_config=IntegrityConfig(max_heading_std_deg=0.1, alert_heading_std_deg=0.05),
            dt_s=0.25,
            max_steps=10,
            wait_fn=clock.advance,
        )
    assert report.steps == 1
    assert report.final_state == "UNTRUSTED"
    assert report.degraded_reason == "integrity-untrusted"
    assert report.highest_mode is IntegrityMode.UNTRUSTED
    assert report.final_snapshot.mode is IntegrityMode.UNTRUSTED
    assert report.final_snapshot.reason == "heading-uncertainty-exceeded"
    names = [event.event for event in session.events.events]
    assert "magnetic.untrusted-latched" in names
    assert names[-1] == "magnetic.end"
    latched = next(
        event for event in session.events.events if event.event == "magnetic.untrusted-latched"
    )
    assert latched.level is EventLevel.ERROR
    assert session.events.events[-1].data["final_state"] == "UNTRUSTED"
    assert session.events.events[-1].data["highest_mode"] == "UNTRUSTED"
    assert session.events.events[-1].level is EventLevel.WARNING


def test_run_with_stale_measurements_ends_initializing() -> None:
    clock = FakeClock(0.0)
    environment = SimulatedMagneticEnvironment(timestamp_offset_s=-10.0)
    with _session(clock) as session:
        session.supervisor.heartbeat()
        report = run_magnetic(
            environment,
            session.supervisor,
            session.events,
            clock,
            dt_s=0.25,
            max_steps=2,
            wait_fn=clock.advance,
        )
    assert report.steps == 2
    assert report.final_state == "INITIALIZING"
    assert report.degraded_reason is None
    assert report.highest_mode is IntegrityMode.INITIALIZING
    assert report.accepted_measurements == 0
    assert report.rejected_measurements == 8
    assert report.mode_events == 0
    assert report.final_snapshot.mode is IntegrityMode.INITIALIZING
    assert report.final_snapshot.reason == "awaiting-observations"
    assert session.events.events[-1].data["final_state"] == "INITIALIZING"
    assert session.events.events[-1].level is EventLevel.WARNING


def test_run_ending_in_persistent_degraded_reports_degraded() -> None:
    clock = FakeClock(0.0)
    environment = SimulatedMagneticEnvironment(
        step_fault_start_step=1,
        step_fault_duration_steps=10,
        step_fault_bias_bx_ut=7.0,
        step_fault_bias_by_ut=-5.0,
        faulty_channel_id="MAG2",
    )
    with _session(clock) as session:
        session.supervisor.heartbeat()
        report = run_magnetic(
            environment,
            session.supervisor,
            session.events,
            clock,
            dt_s=0.25,
            max_steps=5,
            wait_fn=clock.advance,
        )
    assert report.steps == 5
    assert report.final_state == "DEGRADED"
    assert report.degraded_reason is None
    assert report.fault_events == 1
    assert report.recovery_events == 0
    assert report.highest_mode is IntegrityMode.DEGRADED
    assert report.final_snapshot.mode is IntegrityMode.DEGRADED
    assert report.final_snapshot.reason == "channel-excluded"
    assert report.final_snapshot.faulted_channels == ("MAG2",)
    assert report.final_snapshot.active_channels == ("MAG0", "MAG1", "MAG3")
    assert session.events.events[-1].data["final_state"] == "DEGRADED"
    assert session.events.events[-1].level is EventLevel.WARNING


def test_run_accepts_custom_channels_and_health_config() -> None:
    clock = FakeClock(0.0)
    environment = SimulatedMagneticEnvironment(
        channels=("A0", "A1", "A2"),
        faulty_channel_id=None,
        noise_sigma_ut=0.0,
    )
    with _session(clock) as session:
        session.supervisor.heartbeat()
        report = run_magnetic(
            environment,
            session.supervisor,
            session.events,
            clock,
            environment.channels,
            measurement_config=MeasurementConfig(),
            health_config=SourceHealthConfig(source_timeout_s=1.0),
            dt_s=0.25,
            max_steps=2,
            wait_fn=clock.advance,
        )
    assert report.final_state == "COMPLETE"
    assert report.accepted_measurements == 6
    assert report.final_snapshot.active_channels == ("A0", "A1", "A2")


def test_run_relays_outage_channel_status_and_ages() -> None:
    clock = FakeClock(0.0)
    environment = SimulatedMagneticEnvironment(
        faulty_channel_id=None,
        outage_channel_id="MAG1",
        outage_steps=(1, 2, 3),
        noise_sigma_ut=0.0,
    )
    with _session(clock) as session:
        session.supervisor.heartbeat()
        report = run_magnetic(
            environment,
            session.supervisor,
            session.events,
            clock,
            dt_s=0.25,
            max_steps=5,
            wait_fn=clock.advance,
            health_config=SourceHealthConfig(source_timeout_s=0.5),
        )
    assert report.final_state == "COMPLETE"
    assert report.accepted_measurements == 4 + 3 * 3 + 4
    scan_events = [event for event in session.events.events if event.event == "magnetic.scan"]
    assert len(scan_events) == 5
    assert scan_events[1].data["online_channels"] == [
        "MAG0",
        "MAG1",
        "MAG2",
        "MAG3",
    ]
    assert scan_events[3].data["channel_status"]["MAG1"] == "stale"
    assert scan_events[4].data["channel_status"]["MAG1"] == "online"


def test_run_uses_default_sleep_when_wait_fn_absent(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = FakeClock(0.0)
    calls: list[float] = []
    monkeypatch.setattr(
        "magnetic_heading.scenario.time.sleep",
        lambda seconds: calls.append(seconds),
    )
    with _session(clock) as session:
        session.supervisor.heartbeat()
        report = run_magnetic(
            SimulatedMagneticEnvironment(),
            session.supervisor,
            session.events,
            clock,
            max_steps=1,
        )
    assert report.steps == 1
    assert calls == [0.25]


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"dt_s": 0.0}, "dt_s"),
        ({"dt_s": math.nan}, "dt_s"),
        ({"dt_s": math.inf}, "dt_s"),
        ({"max_steps": 0}, "max_steps"),
        ({"max_steps": True}, "max_steps"),
        ({"max_steps": 1.5}, "max_steps"),
        ({"inject_supervisor_fault_at_step": -1}, "inject_supervisor_fault_at_step"),
        ({"inject_supervisor_fault_at_step": True}, "inject_supervisor_fault_at_step"),
        ({"inject_supervisor_fault_at_step": 1.5}, "inject_supervisor_fault_at_step"),
    ],
)
def test_run_magnetic_rejects_invalid_arguments(kwargs: dict[str, Any], message: str) -> None:
    clock = FakeClock(0.0)
    with _session(clock) as session:
        session.supervisor.heartbeat()
        with pytest.raises(ValueError, match=message):
            run_magnetic(
                SimulatedMagneticEnvironment(),
                session.supervisor,
                session.events,
                clock,
                wait_fn=clock.advance,
                **kwargs,
            )
