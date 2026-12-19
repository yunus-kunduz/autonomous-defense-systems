from __future__ import annotations

import json
import math
from pathlib import Path

import pytest
from ibvs_uav.adapters import RecordingPayloadActuator, ScriptedTelemetrySource
from ibvs_uav.replay import TelemetrySample, load_csv
from ibvs_uav.runtime import (
    EventLog,
    EvidenceLevel,
    FakeClock,
    RuntimeConfig,
    Supervisor,
    SupervisorConfig,
)
from ibvs_uav.scenario import run_scenario


def _config(scenario_id: str = "scenario") -> RuntimeConfig:
    return RuntimeConfig(
        run_id="run-scenario",
        scenario_id=scenario_id,
        evidence_level=EvidenceLevel.REPLAY,
        stale_after_s=0.5,
        code_revision="abc1234",
    )


def test_scripted_telemetry_and_recording_payload() -> None:
    samples = [TelemetrySample(0.0, 0.0, 10.0, 0.0)]
    source = ScriptedTelemetrySource(samples)
    payload = RecordingPayloadActuator()

    assert source.poll() == samples[0]
    assert source.poll() is None
    assert source.consumed == 1
    payload.set_armed(True)
    payload.set_armed(False)
    assert payload.commands == [True, False]
    assert payload.armed is False


def test_scenario_tracks_low_target_then_reports_terminal() -> None:
    clock = FakeClock(0.0)
    config = _config("approach")
    events = EventLog(config, clock)
    supervisor = Supervisor(SupervisorConfig(stale_after_s=0.5), clock)
    telemetry = ScriptedTelemetrySource(
        [
            TelemetrySample(0.0, 0.0, 25.0, 0.0),
            TelemetrySample(0.0, 0.0, 4.0, 0.0),
            TelemetrySample(0.0, 0.0, 2.5, 0.0),
        ]
    )
    payload = RecordingPayloadActuator()

    report = run_scenario(10.0, 0.0, telemetry, payload, supervisor, events)

    assert report.steps == 3
    assert report.armed_steps == 2
    assert report.terminal is True
    assert report.final_state.value == "TERMINAL"
    assert report.safe_reason is None
    assert len(report.commands) == 3
    assert payload.commands[-1] is False
    assert [event.event for event in events.events].count("mission.step") == 3
    assert any(event.event == "mission.terminal" for event in events.events)
    steps = [event for event in events.events if event.event == "mission.step"]
    assert steps[0].data["visible"] is False
    assert steps[1].data["payload"] == "ARMED"


def test_scenario_exhausted_source_ends_safely() -> None:
    clock = FakeClock(0.0)
    events = EventLog(_config("short"), clock)
    supervisor = Supervisor(SupervisorConfig(stale_after_s=0.5), clock)
    telemetry = ScriptedTelemetrySource([TelemetrySample(0.0, 0.0, 4.0, 0.0)])
    payload = RecordingPayloadActuator()

    report = run_scenario(10.0, 0.0, telemetry, payload, supervisor, events)

    assert report.steps == 1
    assert report.terminal is False
    assert report.safe_reason is None
    assert payload.commands == [True, False]
    assert any(event.event == "mission.end" for event in events.events)


def test_scenario_target_loss_returns_track_to_search() -> None:
    clock = FakeClock(0.0)
    events = EventLog(_config("target-loss"), clock)
    supervisor = Supervisor(SupervisorConfig(stale_after_s=0.5), clock)
    telemetry = ScriptedTelemetrySource(
        [
            TelemetrySample(0.0, 0.0, 4.0, 0.0),
            TelemetrySample(0.0, 100.0, 4.0, 0.0),
        ]
    )
    payload = RecordingPayloadActuator()

    report = run_scenario(10.0, 0.0, telemetry, payload, supervisor, events)

    assert report.steps == 2
    assert report.final_state.value == "SEARCH"
    assert payload.armed is False


def test_scenario_stale_supervisor_forces_safe() -> None:
    clock = FakeClock(0.0)
    events = EventLog(_config("stale"), clock)
    supervisor = Supervisor(SupervisorConfig(stale_after_s=0.5), clock)

    class SlowTelemetry:
        def poll(self) -> TelemetrySample:
            clock.advance(1.0)
            return TelemetrySample(0.0, 0.0, 4.0, 0.0)

    payload = RecordingPayloadActuator()
    report = run_scenario(10.0, 0.0, SlowTelemetry(), payload, supervisor, events)

    assert report.steps == 0
    assert report.safe_reason == "STALE"
    assert payload.commands == [False]
    assert any(event.event == "mission.safe" for event in events.events)


def test_scenario_rejects_invalid_telemetry_and_limits() -> None:
    clock = FakeClock(0.0)
    events = EventLog(_config("invalid"), clock)
    supervisor = Supervisor(SupervisorConfig(stale_after_s=0.5), clock)
    payload = RecordingPayloadActuator()
    telemetry = ScriptedTelemetrySource([TelemetrySample(0.0, 0.0, math.nan, 0.0)])

    report = run_scenario(10.0, 0.0, telemetry, payload, supervisor, events)

    assert report.steps == 0
    assert report.safe_reason == "invalid-telemetry"
    assert payload.commands == [False]
    with pytest.raises(ValueError):
        run_scenario(10.0, 0.0, telemetry, payload, supervisor, events, max_steps=0)
    with pytest.raises(ValueError):
        run_scenario(math.nan, 0.0, telemetry, payload, supervisor, events)


def test_scenario_max_steps_is_a_safe_exit() -> None:
    clock = FakeClock(0.0)
    events = EventLog(_config("loop"), clock)
    supervisor = Supervisor(SupervisorConfig(stale_after_s=0.5), clock)

    class EndlessTelemetry:
        def poll(self) -> TelemetrySample:
            return TelemetrySample(0.0, 0.0, 25.0, 0.0)

    payload = RecordingPayloadActuator()
    report = run_scenario(
        10.0,
        0.0,
        EndlessTelemetry(),
        payload,
        supervisor,
        events,
        max_steps=3,
    )

    assert report.steps == 3
    assert report.safe_reason == "max-steps"
    assert payload.commands[-1] is False
    assert any(event.event == "mission.safe" for event in events.events)


def test_scenario_events_are_strict_jsonl() -> None:
    clock = FakeClock(0.0)
    lines: list[str] = []
    events = EventLog(_config("jsonl"), clock, sink=lines.append)
    supervisor = Supervisor(SupervisorConfig(stale_after_s=0.5), clock)
    telemetry = ScriptedTelemetrySource([TelemetrySample(0.0, 0.0, 4.0, 0.0)])

    run_scenario(
        10.0,
        0.0,
        telemetry,
        RecordingPayloadActuator(),
        supervisor,
        events,
    )

    decoded = [json.loads(line) for line in lines]
    assert decoded
    assert decoded[0]["schema_version"] == "1.0"
    assert decoded[0]["scenario_id"] == "jsonl"
    assert decoded[0]["config_hash"] == events.events[0].config_hash


FIXTURES = Path(__file__).resolve().parents[1] / "scenarios"


def test_scenario_fixture_approach_reaches_terminal() -> None:
    clock = FakeClock(0.0)
    events = EventLog(_config("fixture-approach"), clock)
    supervisor = Supervisor(SupervisorConfig(stale_after_s=0.5), clock)
    telemetry = ScriptedTelemetrySource(load_csv(FIXTURES / "approach_center.csv"))
    payload = RecordingPayloadActuator()

    report = run_scenario(10.0, 0.0, telemetry, payload, supervisor, events)

    assert report.steps == 4
    assert report.armed_steps == 2
    assert report.terminal is True
    assert report.safe_reason is None
    assert payload.commands[-1] is False


def test_scenario_fixture_offset_target_stays_safe() -> None:
    clock = FakeClock(0.0)
    events = EventLog(_config("fixture-offset"), clock)
    supervisor = Supervisor(SupervisorConfig(stale_after_s=0.5), clock)
    telemetry = ScriptedTelemetrySource(load_csv(FIXTURES / "offset_target.csv"))
    payload = RecordingPayloadActuator()

    report = run_scenario(10.0, 0.0, telemetry, payload, supervisor, events)

    assert report.steps == 3
    assert report.armed_steps == 0
    assert report.terminal is False
    assert all(command.vx_mps == 1.0 for command in report.commands)
    assert payload.armed is False


def test_scenario_fixture_telemetry_loss_ends_safely() -> None:
    clock = FakeClock(0.0)
    events = EventLog(_config("fixture-loss"), clock)
    supervisor = Supervisor(SupervisorConfig(stale_after_s=0.5), clock)
    telemetry = ScriptedTelemetrySource(load_csv(FIXTURES / "telemetry_loss.csv"))
    payload = RecordingPayloadActuator()

    report = run_scenario(10.0, 0.0, telemetry, payload, supervisor, events)

    assert report.steps == 2
    assert report.terminal is False
    assert report.safe_reason is None
    assert payload.commands[-1] is False
