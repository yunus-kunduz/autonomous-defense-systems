from __future__ import annotations

import math

import pytest
from rf_perimeter.adapters import (
    ScriptedSensorFeed,
    SimulatedEmitter,
    SimulatedRfEnvironment,
    default_emitters,
    default_sensor_nodes,
)
from rf_perimeter.core import (
    AlertLevel,
    BearingSample,
    MeasurementConfig,
    PerimeterConfig,
    Point2D,
    SensorHealthConfig,
    SensorNode,
    TrackerConfig,
    bearing_between,
)
from rf_perimeter.runtime import EventLog, FakeClock, RuntimeConfig, Supervisor
from rf_perimeter.scenario import run_perimeter


def _nodes() -> dict[str, SensorNode]:
    return {node.sensor_id: node for node in default_sensor_nodes()}


def _samples_for(
    nodes: dict[str, SensorNode], target: Point2D, timestamp_s: float
) -> list[BearingSample]:
    return [
        BearingSample(sensor_id, bearing_between(node.position, target), timestamp_s, 0.015)
        for sensor_id, node in sorted(nodes.items())
    ]


def _runtime() -> tuple[FakeClock, Supervisor, EventLog, RuntimeConfig]:
    clock = FakeClock(0.0)
    config = RuntimeConfig(
        run_id="run-test",
        scenario_id="scenario-test",
        code_revision="abc1234",
        stale_after_s=2.0,
    )
    events = EventLog(config, clock)
    supervisor = Supervisor(config.supervisor_config(), clock)
    return clock, supervisor, events, config


def test_scripted_feed_and_simulated_emitter_validation() -> None:
    sample = BearingSample("S1", 0.1, 0.0)
    feed = ScriptedSensorFeed([[sample], []])
    assert feed.scan(0.0) == (sample,)
    assert feed.scan(1.0) == ()
    assert feed.scan(2.0) == ()

    emitter = SimulatedEmitter("E", Point2D(1.0, 2.0), 3.0, -4.0)
    assert emitter.position_at(2.0) == Point2D(7.0, -6.0)
    assert [item.emitter_id for item in default_emitters()] == ["E1", "E2"]
    assert [node.sensor_id for node in default_sensor_nodes()] == ["S1", "S2", "S3"]

    with pytest.raises(ValueError):
        SimulatedEmitter(" ", Point2D(0.0, 0.0))
    with pytest.raises(ValueError):
        SimulatedEmitter("E", Point2D(0.0, 0.0), math.nan, 0.0)
    with pytest.raises(ValueError):
        SimulatedEmitter("E", Point2D(0.0, 0.0), 0.0, math.inf)
    with pytest.raises(ValueError):
        emitter.position_at(math.nan)


def test_simulated_environment_validation_and_determinism() -> None:
    nodes = default_sensor_nodes()
    emitters = default_emitters()
    first = SimulatedRfEnvironment(nodes, emitters, noise_sigma_rad=0.015, seed=7)
    second = SimulatedRfEnvironment(nodes, emitters, noise_sigma_rad=0.015, seed=7)
    different = SimulatedRfEnvironment(nodes, emitters, noise_sigma_rad=0.015, seed=8)

    assert first.nodes == _nodes()
    assert [emitter.emitter_id for emitter in first.emitters] == ["E1", "E2"]
    first_scan = first.scan(0.0)
    second_scan = second.scan(0.0)
    assert len(first_scan) == 6
    assert [sample.bearing_rad for sample in first_scan] == [
        sample.bearing_rad for sample in second_scan
    ]
    assert [sample.bearing_rad for sample in first_scan] != [
        sample.bearing_rad for sample in different.scan(0.0)
    ]
    assert all(sample.timestamp_s == 0.0 for sample in first_scan)

    exact = SimulatedRfEnvironment(nodes, emitters, noise_sigma_rad=0.0, seed=1)
    assert all(sample.sigma_rad == 0.005 for sample in exact.scan(1.0))

    silenced = SimulatedRfEnvironment(nodes, emitters, outage_sensor_ids=("S1",))
    assert len(silenced.scan(0.5)) == 4

    stale = SimulatedRfEnvironment(nodes, emitters, timestamp_offset_s=-10.0)
    assert stale.scan(5.0)[0].timestamp_s == -5.0

    with pytest.raises(ValueError):
        SimulatedRfEnvironment(nodes, ())
    with pytest.raises(ValueError):
        SimulatedRfEnvironment(
            nodes,
            (
                SimulatedEmitter("E", Point2D(0.0, 0.0)),
                SimulatedEmitter("E", Point2D(1.0, 1.0)),
            ),
        )
    with pytest.raises(ValueError):
        SimulatedRfEnvironment(nodes, emitters, noise_sigma_rad=-0.1)
    with pytest.raises(ValueError):
        SimulatedRfEnvironment(nodes, emitters, seed=True)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        SimulatedRfEnvironment(nodes, emitters, timestamp_offset_s=math.nan)
    with pytest.raises(ValueError):
        SimulatedRfEnvironment(nodes, emitters, outage_sensor_ids=("S9",))


def test_simulated_environment_skips_coincident_and_out_of_range_targets() -> None:
    node = SensorNode("S1", Point2D(0.0, 0.0), 10.0)
    emitter = SimulatedEmitter("E", Point2D(0.0, 0.0))
    environment = SimulatedRfEnvironment([node], [emitter], noise_sigma_rad=0.0)
    assert environment.scan(0.0) == []

    far = SimulatedEmitter("E", Point2D(20.0, 0.0))
    environment = SimulatedRfEnvironment([node], [far], noise_sigma_rad=0.0)
    assert environment.scan(0.0) == []


def test_scenario_default_simulation_reaches_alert_and_emits_events() -> None:
    clock, supervisor, events, _config = _runtime()
    nodes = _nodes()
    environment = SimulatedRfEnvironment(default_sensor_nodes(), default_emitters(), seed=7)
    supervisor.heartbeat()

    report = run_perimeter(
        environment,
        supervisor,
        events,
        clock,
        nodes,
        measurement_config=MeasurementConfig(),
        health_config=SensorHealthConfig(node_timeout_s=2.0),
        tracker_config=TrackerConfig(),
        perimeter_config=PerimeterConfig(),
        dt_s=0.5,
        max_steps=80,
        wait_fn=clock.advance,
    )

    assert report.final_state == "COMPLETE"
    assert report.degraded_reason is None
    assert report.steps == 80
    assert report.accepted_measurements == 480
    assert report.rejected_measurements == 0
    assert report.tracks_created == 2
    assert report.tracks_confirmed == 2
    assert report.tracks_lost == 0
    assert report.alert_events >= 2
    assert report.highest_alert is AlertLevel.ALERT
    assert len(report.active_tracks) == 2
    event_names = [event.event for event in events.events]
    assert event_names[0] in {"track.created", "perimeter.scan"}
    assert event_names[-1] == "perimeter.end"
    assert "perimeter.alert" in event_names
    assert "track.created" in event_names
    assert "track.confirmed" in event_names
    assert "perimeter.end" in event_names


def test_scenario_rejects_stale_and_future_reports_without_tracks_or_alerts() -> None:
    for offset in (-10.0, 5.0):
        clock, supervisor, events, _config = _runtime()
        nodes = _nodes()
        environment = SimulatedRfEnvironment(
            default_sensor_nodes(),
            default_emitters(),
            seed=7,
            timestamp_offset_s=offset,
        )
        supervisor.heartbeat()
        report = run_perimeter(
            environment,
            supervisor,
            events,
            clock,
            nodes,
            max_steps=10,
            wait_fn=clock.advance,
        )
        assert report.final_state == "COMPLETE"
        assert report.accepted_measurements == 0
        assert report.rejected_measurements > 0
        assert report.tracks_created == 0
        assert report.tracks_confirmed == 0
        assert report.alert_events == 0
        assert report.highest_alert is AlertLevel.UNKNOWN
        assert any(event.event == "measurement.rejected" for event in events.events)


def test_scenario_supervisor_fault_degrades_and_stops_processing() -> None:
    clock, supervisor, events, config = _runtime()
    nodes = _nodes()
    samples = _samples_for(nodes, Point2D(5.0, 2.0), 0.0)
    feed = ScriptedSensorFeed([samples, samples, samples])
    supervisor.heartbeat()

    def fault_after_first_wait(seconds: float) -> None:
        clock.advance(seconds)
        supervisor.fault("gateway-thread-stalled")

    report = run_perimeter(
        feed,
        supervisor,
        events,
        clock,
        nodes,
        tracker_config=TrackerConfig(confirm_hits=1),
        dt_s=0.5,
        max_steps=5,
        wait_fn=fault_after_first_wait,
    )

    assert report.final_state == "DEGRADED"
    assert report.degraded_reason == "supervisor-fault"
    assert report.steps == 2
    assert any(event.event == "perimeter.degraded" for event in events.events)
    degraded = [event for event in events.events if event.event == "perimeter.degraded"][0]
    assert degraded.data["reason"] == "supervisor-fault"
    assert degraded.data["detail"] == "gateway-thread-stalled"


def test_scenario_alert_clears_when_track_coasts_and_is_lost() -> None:
    clock, supervisor, events, config = _runtime()
    nodes = _nodes()
    target = Point2D(5.0, 2.0)
    first_samples = _samples_for(nodes, target, 0.0)
    feed = ScriptedSensorFeed([first_samples])
    supervisor.heartbeat()
    report = run_perimeter(
        feed,
        supervisor,
        events,
        clock,
        nodes,
        tracker_config=TrackerConfig(confirm_hits=1, tentative_max_misses=1),
        dt_s=0.5,
        max_steps=7,
        wait_fn=clock.advance,
    )
    assert report.final_state == "COMPLETE"
    assert report.tracks_confirmed == 1
    assert report.tracks_lost == 1
    assert report.alert_events == 1
    assert any(event.event == "perimeter.clear" for event in events.events)
    assert any(event.event == "track.lost" for event in events.events)
    scan_events = [event for event in events.events if event.event == "perimeter.scan"]
    assert scan_events[-1].data["online_sensors"] == []


def test_scenario_explicit_wait_fn_and_validation_errors() -> None:
    clock, supervisor, events, _config = _runtime()
    nodes = _nodes()
    supervisor.heartbeat()
    waits: list[float] = []
    feed = ScriptedSensorFeed([])

    report = run_perimeter(
        feed,
        supervisor,
        events,
        clock,
        nodes,
        max_steps=2,
        dt_s=0.25,
        wait_fn=waits.append,
    )
    assert report.final_state == "COMPLETE"
    assert waits == [0.25, 0.25]
    assert clock.monotonic() == 0.0

    for kwargs in (
        {"dt_s": 0.0},
        {"dt_s": math.nan},
        {"max_steps": 0},
        {"max_steps": True},
    ):
        with pytest.raises(ValueError):
            run_perimeter(feed, supervisor, events, clock, nodes, **kwargs)  # type: ignore[arg-type]
