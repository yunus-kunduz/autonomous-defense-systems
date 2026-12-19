from __future__ import annotations

import math
from typing import Any

import pytest
from acoustic_bearing.adapters import SimulatedAcousticEnvironment
from acoustic_bearing.core.geometry import MicrophoneSpec
from acoustic_bearing.core.integrity import IntegrityConfig, IntegrityMode
from acoustic_bearing.core.measurement import MeasurementConfig, SourceHealthConfig
from acoustic_bearing.runtime import EventLevel, EvidenceLevel, FakeClock, RuntimeSession
from acoustic_bearing.scenario import run_acoustic


def _session(clock: FakeClock) -> RuntimeSession:
    return RuntimeSession.create(
        "ACOUSTIC",
        scenario_id="scenario-test",
        evidence_level=EvidenceLevel.SIM,
        code_revision="test-rev",
        clock=clock,
        stale_after_s=2.0,
    )


def test_default_scenario_exercises_fault_quarantine_and_recovery() -> None:
    clock = FakeClock(0.0)
    environment = SimulatedAcousticEnvironment(
        seed=17,
        step_fault_start_step=25,
        step_fault_duration_steps=12,
        step_fault_bias_s=0.003,
        faulty_channel_id="MIC2",
    )
    with _session(clock) as session:
        session.supervisor.heartbeat()
        report = run_acoustic(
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
    assert report.accepted_measurements + report.rejected_measurements == 300
    assert report.rejected_measurements == 13
    snapshot = report.final_snapshot
    assert snapshot.mode is IntegrityMode.MONITORING
    assert snapshot.reason == "monitoring"
    assert snapshot.initialized is True
    assert snapshot.bearing_deg is not None
    assert snapshot.bearing_std_deg is not None
    assert snapshot.bearing_std_deg > 0.0
    true_bearing = environment.true_bearing_deg(snapshot.timestamp_s)
    error = (snapshot.bearing_deg - true_bearing + 180.0) % 360.0 - 180.0
    assert abs(error) < 5.0
    assert snapshot.faulted_channels == ()
    assert snapshot.active_channels == ("MIC1", "MIC2", "MIC3")

    emitted = session.events.events
    names = [event.event for event in emitted]
    assert names[0] == "acoustic.initialized"
    assert "acoustic.channel-fault-declared" in names
    assert "acoustic.channel-fault-cleared" in names
    assert "acoustic.mode-changed" in names
    assert "measurement.rejected" in names
    assert names.count("acoustic.scan") == report.steps
    assert names[-1] == "acoustic.end"
    initialized = next(event for event in emitted if event.event == "acoustic.initialized")
    assert initialized.level is EventLevel.INFO
    declared = next(event for event in emitted if event.event == "acoustic.channel-fault-declared")
    assert declared.level is EventLevel.ERROR
    assert declared.data["channel_id"] == "MIC2"
    cleared = next(event for event in emitted if event.event == "acoustic.channel-fault-cleared")
    assert cleared.level is EventLevel.WARNING
    assert cleared.data["channel_id"] == "MIC2"
    changed = next(
        event
        for event in emitted
        if event.event == "acoustic.mode-changed"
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
    assert all(event.run_id for event in emitted)


@pytest.mark.parametrize("fault_step", [0, 3])
def test_supervisor_fault_stops_loop_and_degrades(fault_step: int) -> None:
    clock = FakeClock(0.0)
    with _session(clock) as session:
        session.supervisor.heartbeat()
        report = run_acoustic(
            SimulatedAcousticEnvironment(),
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
    assert "acoustic.degraded" in names
    assert names[-1] == "acoustic.end"
    degraded = next(event for event in session.events.events if event.event == "acoustic.degraded")
    assert degraded.level is EventLevel.WARNING
    assert degraded.data["reason"] == "supervisor-fault"
    assert degraded.data["detail"] == "injected-test-fault"
    assert session.events.events[-1].data["final_state"] == "DEGRADED"
    assert session.events.events[-1].level is EventLevel.WARNING


def test_untrusted_integrity_state_breaks_the_loop() -> None:
    clock = FakeClock(0.0)
    with _session(clock) as session:
        session.supervisor.heartbeat()
        report = run_acoustic(
            SimulatedAcousticEnvironment(),
            session.supervisor,
            session.events,
            clock,
            integrity_config=IntegrityConfig(max_bearing_std_deg=0.1, alert_bearing_std_deg=0.05),
            dt_s=0.25,
            max_steps=10,
            wait_fn=clock.advance,
        )
    assert report.steps == 1
    assert report.final_state == "UNTRUSTED"
    assert report.degraded_reason == "integrity-untrusted"
    assert report.highest_mode is IntegrityMode.UNTRUSTED
    assert report.final_snapshot.mode is IntegrityMode.UNTRUSTED
    assert report.final_snapshot.reason == "bearing-uncertainty-exceeded"
    names = [event.event for event in session.events.events]
    assert "acoustic.untrusted-latched" in names
    assert names[-1] == "acoustic.end"
    latched = next(
        event for event in session.events.events if event.event == "acoustic.untrusted-latched"
    )
    assert latched.level is EventLevel.ERROR
    assert session.events.events[-1].data["final_state"] == "UNTRUSTED"
    assert session.events.events[-1].data["highest_mode"] == "UNTRUSTED"
    assert session.events.events[-1].level is EventLevel.WARNING


def test_run_with_stale_measurements_ends_initializing() -> None:
    clock = FakeClock(0.0)
    environment = SimulatedAcousticEnvironment(timestamp_offset_s=-10.0)
    with _session(clock) as session:
        session.supervisor.heartbeat()
        report = run_acoustic(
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
    assert report.rejected_measurements == 6
    assert report.mode_events == 0
    assert report.final_snapshot.mode is IntegrityMode.INITIALIZING
    assert report.final_snapshot.reason == "awaiting-observations"
    assert session.events.events[-1].data["final_state"] == "INITIALIZING"
    assert session.events.events[-1].level is EventLevel.WARNING


def test_run_ending_in_persistent_degraded_reports_degraded() -> None:
    clock = FakeClock(0.0)
    environment = SimulatedAcousticEnvironment(
        step_fault_start_step=1,
        step_fault_duration_steps=10,
        step_fault_bias_s=0.003,
        faulty_channel_id="MIC2",
    )
    with _session(clock) as session:
        session.supervisor.heartbeat()
        report = run_acoustic(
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
    assert report.final_snapshot.faulted_channels == ("MIC2",)
    assert session.events.events[-1].data["final_state"] == "DEGRADED"
    assert session.events.events[-1].level is EventLevel.WARNING


def test_run_accepts_custom_array_and_health_config() -> None:
    clock = FakeClock(0.0)
    custom = (
        MicrophoneSpec("A0", 0.0, 0.0),
        MicrophoneSpec("A1", 1.0, 0.0),
        MicrophoneSpec("A2", 0.0, 1.0),
    )
    environment = SimulatedAcousticEnvironment(
        microphones=custom,
        reference_id="A0",
        faulty_channel_id=None,
        noise_sigma_tdoa_s=0.0,
    )
    with _session(clock) as session:
        session.supervisor.heartbeat()
        report = run_acoustic(
            environment,
            session.supervisor,
            session.events,
            clock,
            custom,
            "A0",
            measurement_config=MeasurementConfig(),
            health_config=SourceHealthConfig(source_timeout_s=1.0),
            dt_s=0.25,
            max_steps=2,
            wait_fn=clock.advance,
        )
    assert report.final_state == "COMPLETE"
    assert report.accepted_measurements == 4
    assert report.final_snapshot.active_channels == ("A1", "A2")


def test_run_uses_default_sleep_when_wait_fn_absent(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = FakeClock(0.0)
    calls: list[float] = []
    monkeypatch.setattr(
        "acoustic_bearing.scenario.time.sleep",
        lambda seconds: calls.append(seconds),
    )
    with _session(clock) as session:
        session.supervisor.heartbeat()
        report = run_acoustic(
            SimulatedAcousticEnvironment(),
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
def test_run_acoustic_rejects_invalid_arguments(kwargs: dict[str, Any], message: str) -> None:
    clock = FakeClock(0.0)
    with _session(clock) as session:
        session.supervisor.heartbeat()
        with pytest.raises(ValueError, match=message):
            run_acoustic(
                SimulatedAcousticEnvironment(),
                session.supervisor,
                session.events,
                clock,
                wait_fn=clock.advance,
                **kwargs,
            )
