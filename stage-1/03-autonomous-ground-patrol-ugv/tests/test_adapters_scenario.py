from __future__ import annotations

import math

import pytest
from patrol_ugv.adapters import ScriptedPlant, SimulatedPlant
from patrol_ugv.core import (
    CircleGeofence,
    DriveConfig,
    PatrolConfig,
    PatrolRoute,
    Point2D,
    Pose,
    RangeSample,
    SafetyConfig,
    SafetyTelemetry,
    Waypoint,
    WheelSpeeds,
)
from patrol_ugv.runtime import EventLog, EvidenceLevel, FakeClock, RuntimeConfig, Supervisor
from patrol_ugv.scenario import PatrolReport, run_patrol


def _runtime(clock: FakeClock, *, stale_after_s: float = 0.5) -> tuple[EventLog, Supervisor]:
    config = RuntimeConfig(
        run_id="scenario-run",
        scenario_id="ugv-test",
        evidence_level=EvidenceLevel.SIM,
        stale_after_s=stale_after_s,
        code_revision="abc1234",
    )
    return EventLog(config, clock), Supervisor(config.supervisor_config(), clock)


def _route() -> PatrolRoute:
    return PatrolRoute(
        waypoints=(
            Waypoint(1.0, 0.0, tolerance_m=0.2, dwell_s=0.1),
            Waypoint(1.0, 1.0, tolerance_m=0.2),
        ),
        home=Point2D(0.0, 0.0),
    )


def _run(
    plant: ScriptedPlant | SimulatedPlant,
    *,
    clock: FakeClock | None = None,
    stale_after_s: float = 0.5,
    heartbeat: bool = True,
    max_steps: int = 500,
    dt_s: float = 0.1,
    geofence: CircleGeofence | None = None,
) -> tuple[PatrolReport, EventLog, FakeClock]:
    actual_clock = clock if clock is not None else FakeClock(0.0)
    events, supervisor = _runtime(actual_clock, stale_after_s=stale_after_s)
    if heartbeat:
        supervisor.heartbeat()
    report = run_patrol(
        _route(),
        plant,
        supervisor,
        events,
        actual_clock,
        geofence=geofence or CircleGeofence(center_north_m=1.0, center_east_m=1.0, radius_m=10.0),
        safety_config=SafetyConfig(stale_after_s=stale_after_s),
        patrol_config=PatrolConfig(),
        drive_config=DriveConfig(),
        dt_s=dt_s,
        max_steps=max_steps,
        return_tolerance_m=0.3,
        wait_fn=actual_clock.advance,
    )
    return report, events, actual_clock


def test_scripted_plant_exposes_sequences_and_records_commands() -> None:
    telemetry = SafetyTelemetry(0.0, 0.0, 0.0, 0.0, 12.0, 0.0)
    sample = RangeSample(2.0, 0.0)
    plant = ScriptedPlant([telemetry], [sample])

    assert plant.read_telemetry(0.0) == telemetry
    assert plant.read_range(0.0) == sample
    assert plant.read_telemetry(0.1) is None
    assert plant.read_range(0.1) is None
    assert plant.read_telemetry(0.2) is None

    wheels = WheelSpeeds(0.1, 0.2)
    plant.apply_wheels(wheels)
    plant.stop()
    plant.step(0.1)
    assert plant.commands == [wheels]
    assert plant.stop_calls == 1
    assert plant.steps == 1

    with pytest.raises(ValueError):
        plant.step(-0.1)

    empty = ScriptedPlant([telemetry])
    assert empty.read_range(0.0) is None


def test_simulated_plant_telemetry_range_motion_and_stop() -> None:
    plant = SimulatedPlant(pose=Pose(0.0, 0.0, 0.0), battery_v=12.1, tilt_rad=0.2, range_m=4.0)
    telemetry = plant.read_telemetry(1.0)
    assert telemetry == SafetyTelemetry(1.0, 0.0, 0.0, 0.0, 12.1, 0.2)
    assert plant.read_range(1.0) == RangeSample(4.0, 1.0)
    assert plant.stop_calls == 0

    plant.apply_wheels(WheelSpeeds(0.4, 0.4))
    plant.step(0.5)
    assert plant.pose.north_m == pytest.approx(0.2)
    assert plant.pose.east_m == pytest.approx(0.0)
    assert plant.steps == 1
    assert plant.commands == [WheelSpeeds(0.4, 0.4)]

    plant.stop()
    plant.step(0.5)
    assert plant.pose.north_m == pytest.approx(0.2)
    assert plant.stop_calls == 1

    with pytest.raises(ValueError):
        plant.step(0.0)
    with pytest.raises(ValueError):
        plant.step(math.nan)

    blind = SimulatedPlant(range_m=None)
    assert blind.read_range(0.0) is None


def test_successful_patrol_returns_home_and_emits_events() -> None:
    plant = SimulatedPlant(range_m=5.0)
    report, events, _ = _run(plant)

    assert report.returned_home is True
    assert report.route_complete is True
    assert report.final_state == "IDLE"
    assert report.safe_reason is None
    assert report.steps > 1
    assert len(report.commands) == len(plant.commands)
    names = event_names(events)
    assert names[0] == "patrol.start"
    assert names.count("patrol.step") == len(report.commands)
    assert "patrol.return" in names
    assert names[-2:] == ["patrol.complete", "patrol.end"]
    assert events.events[-1].data["reason"] == "returned-home"
    assert events.events[-1].data["returned_home"] is True


def event_names(events: EventLog) -> list[str]:
    return [event.event for event in events.events]


@pytest.mark.parametrize(
    ("plant_kwargs", "expected_reason"),
    [
        ({"battery_v": 10.0}, "battery-low"),
        ({"tilt_rad": 0.9}, "tilt-limit"),
        ({"range_m": 0.3}, "obstacle-stop"),
        ({"range_m": None}, "range-missing"),
    ],
)
def test_safety_faults_stop_before_any_motor_command(
    plant_kwargs: dict[str, object], expected_reason: str
) -> None:
    plant = SimulatedPlant(**plant_kwargs)  # type: ignore[arg-type]
    report, events, _ = _run(plant, max_steps=20)

    assert report.final_state == "SAFE"
    assert report.safe_reason == expected_reason
    assert report.returned_home is False
    assert report.route_complete is False
    assert report.steps == 1
    assert report.commands == ()
    assert plant.commands == []
    assert plant.stop_calls == 1
    assert event_names(events) == ["patrol.safe", "patrol.end"]
    assert events.events[0].data["reason"] == expected_reason


def test_geofence_breach_stops_before_motion() -> None:
    plant = SimulatedPlant(pose=Pose(20.0, 0.0, 0.0), range_m=5.0)
    report, _, _ = _run(plant, max_steps=20)

    assert report.final_state == "SAFE"
    assert report.safe_reason == "geofence-breach"
    assert report.commands == ()
    assert plant.stop_calls == 1


def test_supervisor_must_heartbeat_before_first_command() -> None:
    plant = SimulatedPlant(range_m=5.0)
    report, events, _ = _run(plant, heartbeat=False, max_steps=20)

    assert report.final_state == "SAFE"
    assert report.safe_reason == "supervisor-stale"
    assert report.commands == ()
    assert plant.stop_calls == 1
    assert event_names(events) == ["patrol.safe", "patrol.end"]
    assert events.events[0].data["detail"] == "no-heartbeat"


def test_stale_and_missing_and_future_telemetry_fail_safe() -> None:
    valid = SafetyTelemetry(0.0, 0.0, 0.0, 0.0, 12.0, 0.0)
    stale_plant = ScriptedPlant([valid, valid], [RangeSample(5.0, 0.0), RangeSample(5.0, 0.1)])
    stale_report, _, _ = _run(stale_plant, stale_after_s=0.05, max_steps=5)
    assert stale_report.safe_reason == "telemetry-stale"
    assert stale_report.steps == 2
    assert len(stale_report.commands) == 1

    missing_report, _, _ = _run(ScriptedPlant([]), max_steps=5)
    assert missing_report.safe_reason == "telemetry-missing"
    assert missing_report.commands == ()

    future = SafetyTelemetry(1.0, 0.0, 0.0, 0.0, 12.0, 0.0)
    future_report, _, _ = _run(ScriptedPlant([future], [RangeSample(5.0, 0.0)]), max_steps=5)
    assert future_report.safe_reason == "telemetry-timestamp-in-future"


def test_max_steps_returns_safe_stop() -> None:
    plant = SimulatedPlant(range_m=5.0)
    report, events, _ = _run(plant, max_steps=2)

    assert report.steps == 2
    assert report.final_state == "SAFE"
    assert report.safe_reason == "max-steps"
    assert report.returned_home is False
    assert plant.stop_calls == 1
    assert events.events[-2].event == "patrol.safe"
    assert events.events[-1].event == "patrol.end"
    assert events.events[-1].data["reason"] == "max-steps"


def test_scenario_validates_arguments() -> None:
    plant = SimulatedPlant()
    clock = FakeClock(0.0)
    events, supervisor = _runtime(clock)
    supervisor.heartbeat()

    with pytest.raises(ValueError):
        run_patrol(_route(), plant, supervisor, events, clock, dt_s=0.0)
    with pytest.raises(ValueError):
        run_patrol(_route(), plant, supervisor, events, clock, max_steps=0)
    with pytest.raises(ValueError):
        run_patrol(_route(), plant, supervisor, events, clock, return_tolerance_m=0.0)


def test_scenario_default_wait_is_sleep(monkeypatch: pytest.MonkeyPatch) -> None:
    waits: list[float] = []
    monkeypatch.setattr("patrol_ugv.scenario.time.sleep", waits.append)
    plant = SimulatedPlant(range_m=5.0)
    report, _, _ = _run(plant, max_steps=1)
    assert report.safe_reason == "max-steps"
