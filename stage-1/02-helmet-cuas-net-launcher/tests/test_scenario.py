from __future__ import annotations

import json
import math
from pathlib import Path

import pytest
from helmet_cuas.adapters import (
    FrameSample,
    RecordingLauncher,
    ScriptedFrameSource,
    ScriptedRangeSource,
)
from helmet_cuas.replay import load_csv
from helmet_cuas.runtime import (
    EventLog,
    EvidenceLevel,
    FakeClock,
    RuntimeConfig,
    Supervisor,
    SupervisorConfig,
)
from helmet_cuas.scenario import run_intercept


def _config(scenario_id: str = "scenario") -> RuntimeConfig:
    return RuntimeConfig(
        run_id="run-scenario",
        scenario_id=scenario_id,
        evidence_level=EvidenceLevel.REPLAY,
        stale_after_s=1.0,
        code_revision="abc1234",
    )


def test_scripted_sources_and_recording_launcher() -> None:
    frames = ScriptedFrameSource([FrameSample(0.0, 400.0)])
    ranges = ScriptedRangeSource([3.0])
    launcher = RecordingLauncher()

    assert frames.poll() == FrameSample(0.0, 400.0)
    assert frames.poll() is None
    assert frames.consumed == 1
    assert ranges.poll(0.0) == 3.0
    assert ranges.poll(0.1) is None
    assert launcher.pulse() is True
    assert launcher.pulses == 1


def test_intercept_fires_once_on_approaching_target() -> None:
    clock = FakeClock(0.0)
    events = EventLog(_config("approach"), clock)
    supervisor = Supervisor(SupervisorConfig(stale_after_s=1.0), clock)
    frames = ScriptedFrameSource(
        [
            FrameSample(0.0, 400.0),
            FrameSample(0.1, 500.0),
            FrameSample(0.2, 560.0),
            FrameSample(0.3, 600.0),
        ]
    )
    ranges = ScriptedRangeSource([3.8, 3.2, 2.6, 2.0])
    launcher = RecordingLauncher()

    report = run_intercept(frames, ranges, launcher, supervisor, events)

    assert report.steps == 4
    assert report.fired is True
    assert report.fire_step == 3
    assert report.reasons[-1] == "all-gates-passed"
    assert report.safe_reason is None
    assert launcher.pulses == 1
    assert [event.event for event in events.events].count("cuas.fire") == 1
    step = [event for event in events.events if event.event == "cuas.step"][-1]
    assert step.data["fire"] is True
    assert step.data["fired_after"] is True


def test_intercept_person_walk_does_not_fire() -> None:
    clock = FakeClock(0.0)
    events = EventLog(_config("person"), clock)
    supervisor = Supervisor(SupervisorConfig(stale_after_s=1.0), clock)
    frames = ScriptedFrameSource(
        [
            FrameSample(0.0, 400.0),
            FrameSample(0.1, 430.0),
            FrameSample(0.2, 460.0),
            FrameSample(0.3, 480.0),
        ]
    )
    ranges = ScriptedRangeSource([3.8, 3.65, 3.5, 3.35])
    launcher = RecordingLauncher()

    report = run_intercept(frames, ranges, launcher, supervisor, events)

    assert report.fired is False
    assert report.fire_step is None
    assert report.safe_reason is None
    assert launcher.pulses == 0
    assert any(event.event == "cuas.end" for event in events.events)


def test_intercept_stale_supervisor_blocks_launch() -> None:
    clock = FakeClock(0.0)
    events = EventLog(_config("stale"), clock)
    supervisor = Supervisor(SupervisorConfig(stale_after_s=0.5), clock)

    class SlowFrames:
        def poll(self) -> FrameSample:
            clock.advance(2.0)
            return FrameSample(0.0, 600.0)

    launcher = RecordingLauncher()
    report = run_intercept(
        SlowFrames(),
        ScriptedRangeSource([2.0]),
        launcher,
        supervisor,
        events,
    )

    assert report.steps == 0
    assert report.fired is False
    assert report.safe_reason == "STALE"
    assert launcher.pulses == 0
    assert any(event.event == "cuas.safe" for event in events.events)


def test_intercept_launcher_failure_is_reported() -> None:
    clock = FakeClock(0.0)
    events = EventLog(_config("launcher-failure"), clock)
    supervisor = Supervisor(SupervisorConfig(stale_after_s=1.0), clock)
    frames = ScriptedFrameSource(
        [
            FrameSample(0.0, 400.0),
            FrameSample(0.1, 500.0),
            FrameSample(0.2, 560.0),
            FrameSample(0.3, 600.0),
        ]
    )
    ranges = ScriptedRangeSource([3.8, 3.2, 2.6, 2.0])
    launcher = RecordingLauncher(accept=False)

    report = run_intercept(frames, ranges, launcher, supervisor, events)

    assert report.fired is False
    assert report.safe_reason == "launcher-failed"
    assert launcher.pulses == 1
    assert any(event.event == "cuas.launcher-fault" for event in events.events)


def test_intercept_invalid_timestamp_is_safe() -> None:
    clock = FakeClock(0.0)
    events = EventLog(_config("invalid-time"), clock)
    supervisor = Supervisor(SupervisorConfig(stale_after_s=1.0), clock)
    frames = ScriptedFrameSource([FrameSample(math.nan, 600.0)])
    launcher = RecordingLauncher()

    report = run_intercept(
        frames,
        ScriptedRangeSource([2.0]),
        launcher,
        supervisor,
        events,
    )

    assert report.steps == 0
    assert report.safe_reason == "invalid-frame-timestamp"
    assert launcher.pulses == 0


def test_intercept_missing_target_clears_tracking() -> None:
    clock = FakeClock(0.0)
    events = EventLog(_config("no-target"), clock)
    supervisor = Supervisor(SupervisorConfig(stale_after_s=1.0), clock)
    frames = ScriptedFrameSource([FrameSample(0.0, 400.0), FrameSample(0.1, None)])
    ranges = ScriptedRangeSource([3.0])
    launcher = RecordingLauncher()

    report = run_intercept(frames, ranges, launcher, supervisor, events)

    assert report.steps == 2
    assert report.fired is False
    assert report.reasons[-1] == "no-looming"
    assert launcher.pulses == 0


def test_intercept_max_steps_is_a_safe_exit() -> None:
    clock = FakeClock(0.0)
    events = EventLog(_config("loop"), clock)
    supervisor = Supervisor(SupervisorConfig(stale_after_s=1.0), clock)

    class EndlessFrames:
        def poll(self) -> FrameSample:
            return FrameSample(0.0, 400.0)

    class EndlessRanges:
        def poll(self, now_s: float) -> float:
            del now_s
            return 3.0

    launcher = RecordingLauncher()
    report = run_intercept(
        EndlessFrames(),
        EndlessRanges(),
        launcher,
        supervisor,
        events,
        max_steps=2,
    )

    assert report.steps == 2
    assert report.fired is False
    assert report.safe_reason == "max-steps"


def test_intercept_events_are_strict_jsonl() -> None:
    clock = FakeClock(0.0)
    lines: list[str] = []
    events = EventLog(_config("jsonl"), clock, sink=lines.append)
    supervisor = Supervisor(SupervisorConfig(stale_after_s=1.0), clock)
    frames = ScriptedFrameSource([FrameSample(0.0, 400.0), FrameSample(0.1, None)])

    run_intercept(
        frames,
        ScriptedRangeSource([3.0]),
        RecordingLauncher(),
        supervisor,
        events,
    )

    decoded = [json.loads(line) for line in lines]
    assert decoded
    assert decoded[0]["schema_version"] == "1.0"
    assert decoded[0]["scenario_id"] == "jsonl"
    assert decoded[0]["config_hash"] == events.events[0].config_hash


def test_intercept_rejects_invalid_step_limit() -> None:
    clock = FakeClock(0.0)
    events = EventLog(_config("limits"), clock)
    supervisor = Supervisor(SupervisorConfig(stale_after_s=1.0), clock)

    with pytest.raises(ValueError):
        run_intercept(
            ScriptedFrameSource([]),
            ScriptedRangeSource([]),
            RecordingLauncher(),
            supervisor,
            events,
            max_steps=0,
        )


FIXTURES = Path(__file__).resolve().parents[1] / "scenarios"


def _fixture_sources(name: str) -> tuple[ScriptedFrameSource, ScriptedRangeSource]:
    samples = load_csv(FIXTURES / name)
    return (
        ScriptedFrameSource(
            [FrameSample(sample.timestamp_s, sample.area_px) for sample in samples]
        ),
        ScriptedRangeSource([sample.distance_m for sample in samples]),
    )


def test_intercept_fixture_approaching_fires_once() -> None:
    clock = FakeClock(0.0)
    events = EventLog(_config("fixture-approach"), clock)
    supervisor = Supervisor(SupervisorConfig(stale_after_s=1.0), clock)
    frames, ranges = _fixture_sources("approaching.csv")
    launcher = RecordingLauncher()

    report = run_intercept(frames, ranges, launcher, supervisor, events)

    assert report.fired is True
    assert report.fire_step == 3
    assert report.safe_reason is None
    assert launcher.pulses == 1


def test_intercept_fixture_person_walk_does_not_fire() -> None:
    clock = FakeClock(0.0)
    events = EventLog(_config("fixture-person"), clock)
    supervisor = Supervisor(SupervisorConfig(stale_after_s=1.0), clock)
    frames, ranges = _fixture_sources("person_walk.csv")
    launcher = RecordingLauncher()

    report = run_intercept(frames, ranges, launcher, supervisor, events)

    assert report.fired is False
    assert report.safe_reason is None
    assert launcher.pulses == 0
    assert report.reasons[-1] == "no-looming"


def test_intercept_fixture_stale_tof_blocks_trigger() -> None:
    clock = FakeClock(0.0)
    events = EventLog(_config("fixture-stale"), clock)
    supervisor = Supervisor(SupervisorConfig(stale_after_s=1.0), clock)
    frames, ranges = _fixture_sources("stale_tof.csv")
    launcher = RecordingLauncher()

    report = run_intercept(frames, ranges, launcher, supervisor, events)

    assert report.fired is False
    assert report.reasons[-1] == "stale-distance"
    assert report.safe_reason is None
    assert launcher.pulses == 0


def test_intercept_non_finite_area_is_treated_as_missing() -> None:
    clock = FakeClock(0.0)
    events = EventLog(_config("invalid-area"), clock)
    supervisor = Supervisor(SupervisorConfig(stale_after_s=1.0), clock)
    frames = ScriptedFrameSource([FrameSample(0.0, math.nan)])
    launcher = RecordingLauncher()

    report = run_intercept(
        frames,
        ScriptedRangeSource([2.0]),
        launcher,
        supervisor,
        events,
    )

    assert report.steps == 1
    assert report.fired is False
    assert report.safe_reason is None
    assert launcher.pulses == 0
    step = next(event for event in events.events if event.event == "cuas.step")
    assert step.data["area_px"] is None
