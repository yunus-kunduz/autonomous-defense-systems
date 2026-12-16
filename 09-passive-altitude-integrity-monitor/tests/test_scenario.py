from __future__ import annotations

import math
from typing import Any, cast

import pytest
from altitude_integrity.adapters import SimulatedAltitudeEnvironment
from altitude_integrity.core.integrity import IntegrityConfig, IntegrityMode
from altitude_integrity.core.measurement import MeasurementConfig, SourceHealthConfig
from altitude_integrity.runtime import EventLevel, EvidenceLevel, FakeClock, RuntimeSession
from altitude_integrity.scenario import run_altitude


def _session(clock: FakeClock) -> RuntimeSession:
    return RuntimeSession.create(
        "ALTITUDE",
        scenario_id="scenario-test",
        evidence_level=EvidenceLevel.SIM,
        code_revision="test-rev",
        clock=clock,
        stale_after_s=2.0,
    )


def test_default_scenario_exercises_fault_quarantine_and_recovery() -> None:
    clock = FakeClock(0.0)
    environment = SimulatedAltitudeEnvironment(
        seed=17,
        initial_altitude_m=120.0,
        vertical_rate_mps=0.8,
        noise_sigma_m=0.4,
        observation_uncertainty_m=0.6,
        step_fault_start_step=25,
        step_fault_duration_steps=12,
        step_fault_bias_m=18.0,
        faulty_channel_id="BAR2",
    )
    with _session(clock) as session:
        session.supervisor.heartbeat()
        report = run_altitude(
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
    assert snapshot.altitude_m is not None
    assert snapshot.altitude_std_m is not None
    assert snapshot.altitude_std_m > 0.0
    true_altitude = environment.true_altitude_m(snapshot.timestamp_s)
    error = snapshot.altitude_m - true_altitude
    assert abs(error) < 1.0
    assert snapshot.faulted_channels == ()
    assert snapshot.active_channels == ("BAR0", "BAR1", "BAR2", "BAR3")

    emitted = session.events.events
    names = [event.event for event in emitted]
    assert names[0] == "altitude.initialized"
    assert "altitude.channel-fault-declared" in names
    assert "altitude.channel-fault-cleared" in names
    assert "altitude.mode-changed" in names
    assert "measurement.rejected" in names
    assert names.count("altitude.scan") == report.steps
    assert names[-1] == "altitude.end"
    initialized = next(event for event in emitted if event.event == "altitude.initialized")
    assert initialized.level is EventLevel.INFO
    declared = next(event for event in emitted if event.event == "altitude.channel-fault-declared")
    assert declared.level is EventLevel.ERROR
    assert declared.data["channel_id"] == "BAR2"
    cleared = next(event for event in emitted if event.event == "altitude.channel-fault-cleared")
    assert cleared.level is EventLevel.WARNING
    assert cleared.data["channel_id"] == "BAR2"
    changed = next(
        event
        for event in emitted
        if event.event == "altitude.mode-changed"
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
        report = run_altitude(
            SimulatedAltitudeEnvironment(),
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
    assert "altitude.degraded" in names
    assert names[-1] == "altitude.end"
    degraded = next(event for event in session.events.events if event.event == "altitude.degraded")
    assert degraded.level is EventLevel.WARNING
    assert degraded.data["reason"] == "supervisor-fault"
    assert degraded.data["detail"] == "injected-test-fault"
    assert session.events.events[-1].data["final_state"] == "DEGRADED"
    assert session.events.events[-1].level is EventLevel.WARNING


def test_untrusted_integrity_state_breaks_the_loop() -> None:
    clock = FakeClock(0.0)
    with _session(clock) as session:
        session.supervisor.heartbeat()
        report = run_altitude(
            SimulatedAltitudeEnvironment(),
            session.supervisor,
            session.events,
            clock,
            integrity_config=IntegrityConfig(max_altitude_std_m=0.1, alert_altitude_std_m=0.05),
            dt_s=0.25,
            max_steps=10,
            wait_fn=clock.advance,
        )
    assert report.steps == 1
    assert report.final_state == "UNTRUSTED"
    assert report.degraded_reason == "integrity-untrusted"
    assert report.highest_mode is IntegrityMode.UNTRUSTED
    assert report.final_snapshot.mode is IntegrityMode.UNTRUSTED
    assert report.final_snapshot.reason == "altitude-uncertainty-exceeded"
    names = [event.event for event in session.events.events]
    assert "altitude.untrusted-latched" in names
    assert names[-1] == "altitude.end"
    latched = next(
        event for event in session.events.events if event.event == "altitude.untrusted-latched"
    )
    assert latched.level is EventLevel.ERROR
    assert session.events.events[-1].data["final_state"] == "UNTRUSTED"
    assert session.events.events[-1].data["highest_mode"] == "UNTRUSTED"
    assert session.events.events[-1].level is EventLevel.WARNING


def test_run_with_stale_measurements_ends_initializing() -> None:
    clock = FakeClock(0.0)
    environment = SimulatedAltitudeEnvironment(timestamp_offset_s=-10.0)
    with _session(clock) as session:
        session.supervisor.heartbeat()
        report = run_altitude(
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
    environment = SimulatedAltitudeEnvironment(
        step_fault_start_step=1,
        step_fault_duration_steps=10,
        step_fault_bias_m=18.0,
        faulty_channel_id="BAR2",
    )
    with _session(clock) as session:
        session.supervisor.heartbeat()
        report = run_altitude(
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
    assert report.final_snapshot.faulted_channels == ("BAR2",)
    assert report.final_snapshot.active_channels == ("BAR0", "BAR1", "BAR3")
    assert session.events.events[-1].data["final_state"] == "DEGRADED"
    assert session.events.events[-1].level is EventLevel.WARNING


def test_run_accepts_custom_channels_and_health_config() -> None:
    clock = FakeClock(0.0)
    environment = SimulatedAltitudeEnvironment(
        channels=("A0", "A1", "A2"),
        faulty_channel_id=None,
        noise_sigma_m=0.0,
    )
    with _session(clock) as session:
        session.supervisor.heartbeat()
        report = run_altitude(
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
    environment = SimulatedAltitudeEnvironment(
        faulty_channel_id=None,
        outage_channel_id="BAR1",
        outage_steps=(1, 2, 3),
        noise_sigma_m=0.0,
    )
    with _session(clock) as session:
        session.supervisor.heartbeat()
        report = run_altitude(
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
    scan_events = [event for event in session.events.events if event.event == "altitude.scan"]
    assert len(scan_events) == 5
    assert scan_events[1].data["online_channels"] == [
        "BAR0",
        "BAR1",
        "BAR2",
        "BAR3",
    ]
    status3 = cast(dict[str, str], scan_events[3].data["channel_status"])
    status4 = cast(dict[str, str], scan_events[4].data["channel_status"])
    assert status3["BAR1"] == "stale"
    assert status4["BAR1"] == "online"


def test_run_uses_default_sleep_when_wait_fn_absent(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = FakeClock(0.0)
    calls: list[float] = []
    monkeypatch.setattr(
        "altitude_integrity.scenario.time.sleep",
        lambda seconds: calls.append(seconds),
    )
    with _session(clock) as session:
        session.supervisor.heartbeat()
        report = run_altitude(
            SimulatedAltitudeEnvironment(),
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
def test_run_altitude_rejects_invalid_arguments(kwargs: dict[str, Any], message: str) -> None:
    clock = FakeClock(0.0)
    with _session(clock) as session:
        session.supervisor.heartbeat()
        with pytest.raises(ValueError, match=message):
            run_altitude(
                SimulatedAltitudeEnvironment(),
                session.supervisor,
                session.events,
                clock,
                wait_fn=clock.advance,
                **kwargs,
            )
