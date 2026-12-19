from __future__ import annotations

import math

import pytest
from rf_perimeter.core import (
    BearingSample,
    Covariance2D,
    FusionConfig,
    FusionError,
    MeasurementConfig,
    MeasurementGate,
    Point2D,
    SensorHealthConfig,
    SensorHealthMonitor,
    SensorNode,
    angular_difference,
    bearing_between,
    distance_between,
    fuse_bearings,
    offset_point,
    require_finite,
    validate_node_registry,
    wrap_angle,
)


def _node_map(*nodes: SensorNode) -> dict[str, SensorNode]:
    return {node.sensor_id: node for node in nodes}


def _sample(
    node: SensorNode, target: Point2D, timestamp_s: float = 0.0, sigma: float = 0.02
) -> BearingSample:
    return BearingSample(node.sensor_id, bearing_between(node.position, target), timestamp_s, sigma)


def test_wrap_angle_is_half_open_and_rejects_bad_values() -> None:
    assert wrap_angle(0.0) == 0.0
    assert wrap_angle(math.pi) == -math.pi
    assert wrap_angle(-math.pi) == -math.pi
    assert math.isclose(wrap_angle(3.0 * math.pi / 2.0), -math.pi / 2.0)
    assert math.isclose(wrap_angle(-3.0 * math.pi / 2.0), math.pi / 2.0)
    for bad in (math.nan, math.inf, True, "1.0"):
        with pytest.raises(ValueError):
            wrap_angle(bad)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        require_finite(math.inf, "value")
    with pytest.raises(ValueError):
        require_finite(False, "value")


def test_point_geometry_uses_north_east_compass_bearings() -> None:
    origin = Point2D(0.0, 0.0)
    north = Point2D(10.0, 0.0)
    east = Point2D(0.0, 10.0)
    south = Point2D(-10.0, 0.0)
    west = Point2D(0.0, -10.0)

    assert math.isclose(distance_between(origin, north), 10.0)
    assert math.isclose(bearing_between(origin, north), 0.0)
    assert math.isclose(bearing_between(origin, east), math.pi / 2.0)
    assert math.isclose(abs(bearing_between(origin, south)), math.pi)
    assert math.isclose(bearing_between(origin, west), -math.pi / 2.0)
    assert math.isclose(angular_difference(-math.pi + 0.1, math.pi - 0.1), 0.2)
    translated = offset_point(origin, 2.0, -3.0)
    assert translated == Point2D(2.0, -3.0)

    with pytest.raises(ValueError):
        bearing_between(origin, origin)
    with pytest.raises(ValueError):
        Point2D(math.nan, 0.0)
    with pytest.raises(ValueError):
        Point2D(0.0, True)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        offset_point(origin, math.inf, 0.0)


def test_sensor_node_and_bearing_sample_validation() -> None:
    node = SensorNode("S1", Point2D(0.0, 0.0), 50.0)
    assert node.max_range_m == 50.0
    with pytest.raises(ValueError):
        SensorNode(" ", Point2D(0.0, 0.0))
    with pytest.raises(ValueError):
        SensorNode("S1", Point2D(0.0, 0.0), 0.0)
    with pytest.raises(ValueError):
        SensorNode("S1", Point2D(0.0, 0.0), math.inf)

    sample = BearingSample(" S1 ".strip(), 3.0 * math.pi, 1.0, 0.1, 0.5)
    assert math.isclose(sample.bearing_rad, -math.pi)

    with pytest.raises(ValueError):
        BearingSample("", 0.0, 1.0)
    with pytest.raises(ValueError):
        BearingSample("S1", math.nan, 1.0)
    with pytest.raises(ValueError):
        BearingSample("S1", 0.0, math.inf)
    with pytest.raises(ValueError):
        BearingSample("S1", 0.0, 1.0, 0.0)
    with pytest.raises(ValueError):
        BearingSample("S1", 0.0, 1.0, 0.1, 0.0)
    with pytest.raises(ValueError):
        BearingSample("S1", 0.0, 1.0, 0.1, 1.1)


def test_measurement_and_health_config_validation() -> None:
    assert MeasurementConfig().stale_after_s == 1.0
    with pytest.raises(ValueError):
        MeasurementConfig(stale_after_s=0.0)
    with pytest.raises(ValueError):
        MeasurementConfig(max_sigma_rad=0.0)
    with pytest.raises(ValueError):
        MeasurementConfig(min_quality=0.0)
    with pytest.raises(ValueError):
        MeasurementConfig(min_quality=1.1)
    with pytest.raises(ValueError):
        SensorHealthConfig(node_timeout_s=0.0)
    with pytest.raises(ValueError):
        SensorHealthConfig(node_timeout_s=math.nan)


def test_node_registry_rejects_empty_and_duplicate_ids() -> None:
    node = SensorNode("S1", Point2D(0.0, 0.0))
    assert validate_node_registry([node]) == {"S1": node}
    with pytest.raises(ValueError, match="duplicate"):
        validate_node_registry([node, node])
    with pytest.raises(ValueError, match="at least one"):
        validate_node_registry([])


def test_measurement_gate_accepts_and_rejects_with_reason_codes() -> None:
    node = SensorNode("S1", Point2D(0.0, 0.0))
    gate = MeasurementGate(
        {"S1": node}, MeasurementConfig(stale_after_s=1.0, max_sigma_rad=0.2, min_quality=0.5)
    )
    assert gate.nodes == {"S1": node}
    assert gate.config.max_sigma_rad == 0.2

    good = BearingSample("S1", 0.1, 9.5, 0.05, 1.0)
    unknown = BearingSample("S9", 0.1, 9.5, 0.05, 1.0)
    future = BearingSample("S1", 0.1, 10.01, 0.05, 1.0)
    stale = BearingSample("S1", 0.1, 8.9, 0.05, 1.0)
    wide = BearingSample("S1", 0.1, 9.5, 0.3, 1.0)
    poor = BearingSample("S1", 0.1, 9.5, 0.05, 0.2)

    result = gate.filter([good, unknown, future, stale, wide, poor], 10.0)
    assert result.accepted == (good,)
    assert [item.reason for item in result.rejected] == [
        "sensor-unknown",
        "timestamp-in-future",
        "measurement-stale",
        "sigma-too-large",
        "quality-too-low",
    ]

    invalid_clock = gate.filter([good], math.nan)
    assert invalid_clock.accepted == ()
    assert invalid_clock.rejected[0].reason == "clock-invalid"

    edge = gate.filter([BearingSample("S1", 0.0, 10.0)], 10.0)
    assert len(edge.accepted) == 1

    with pytest.raises(ValueError):
        MeasurementGate({})


def test_sensor_health_monitor_tracks_online_stale_and_unknown() -> None:
    nodes = {
        "S1": SensorNode("S1", Point2D(0.0, 0.0)),
        "S2": SensorNode("S2", Point2D(0.0, 10.0)),
    }
    monitor = SensorHealthMonitor(nodes, SensorHealthConfig(node_timeout_s=2.0))
    assert monitor.status(0.0) == {"S1": "unknown", "S2": "unknown"}
    assert monitor.online_ids(0.0) == ()
    assert monitor.online_count(0.0) == 0

    monitor.observe("S1", 1.0)
    assert monitor.status(1.0) == {"S1": "online", "S2": "unknown"}
    assert monitor.online_ids(1.0) == ("S1",)
    assert monitor.online_count(1.0) == 1
    monitor.observe("S1", 2.0)
    assert monitor.status(4.0)["S1"] == "online"
    assert monitor.status(4.1)["S1"] == "stale"

    with pytest.raises(ValueError):
        monitor.observe("S9", 2.0)
    with pytest.raises(ValueError):
        monitor.observe("S1", 1.5)
    with pytest.raises(ValueError):
        monitor.status(math.nan)


def test_covariance_properties_and_validation() -> None:
    covariance = Covariance2D(north_var_m2=4.0, north_east_cov_m2=0.0, east_var_m2=1.0)
    assert covariance.semi_major_m == pytest.approx(2.0)
    assert covariance.semi_minor_m == pytest.approx(1.0)
    assert covariance.max_std_m == pytest.approx(2.0)
    rotated = Covariance2D(2.0, 1.0, 2.0)
    assert rotated.semi_major_m == pytest.approx(math.sqrt(3.0))
    assert rotated.semi_minor_m == pytest.approx(1.0)
    zero = Covariance2D(0.0, 0.0, 0.0)
    assert zero.max_std_m == 0.0

    with pytest.raises(ValueError):
        Covariance2D(-1.0, 0.0, 1.0)
    with pytest.raises(ValueError):
        Covariance2D(1.0, 0.0, -1.0)
    with pytest.raises(ValueError):
        Covariance2D(1.0, 2.0, 1.0)
    with pytest.raises(ValueError):
        Covariance2D(math.nan, 0.0, 1.0)


def test_fusion_config_validation() -> None:
    with pytest.raises(ValueError):
        FusionConfig(min_sensors=1)
    with pytest.raises(ValueError):
        FusionConfig(min_sensors=True)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        FusionConfig(max_iterations=0)
    with pytest.raises(ValueError):
        FusionConfig(max_iterations=True)  # type: ignore[arg-type]
    for field_name in (
        "convergence_m",
        "max_residual_rad",
        "inlier_sigma_k",
        "huber_k",
        "max_position_sigma_m",
        "min_baseline_m",
        "min_geometry_ratio",
    ):
        kwargs = {field_name: 0.0}
        with pytest.raises(ValueError):
            FusionConfig(**kwargs)  # type: ignore[arg-type]


def test_fuse_bearings_exact_two_and_multi_sensor() -> None:
    a = SensorNode("A", Point2D(0.0, 0.0))
    b = SensorNode("B", Point2D(0.0, 20.0))
    c = SensorNode("C", Point2D(25.0, 10.0))
    nodes = _node_map(a, b, c)
    target = Point2D(15.0, 5.0)

    pair = fuse_bearings((_sample(a, target), _sample(b, target)), nodes)
    assert pair.position.north_m == pytest.approx(15.0, abs=1e-6)
    assert pair.position.east_m == pytest.approx(5.0, abs=1e-6)
    assert math.sqrt(pair.rms_residual_rad**2) < 1e-6
    assert pair.iterations >= 1
    assert pair.condition_ratio > 0.0
    assert pair.covariance.semi_major_m > 0.0
    assert len(pair.samples) == 2

    fused = fuse_bearings((_sample(a, target), _sample(b, target), _sample(c, target)), nodes)
    assert fused.position.north_m == pytest.approx(15.0, abs=1e-5)
    assert fused.position.east_m == pytest.approx(5.0, abs=1e-5)
    assert len(fused.samples) == 3
    assert fused.rms_residual_rad < 1e-5


def test_fuse_bearings_rejects_invalid_inputs_and_geometry() -> None:
    a = SensorNode("A", Point2D(0.0, 0.0))
    b = SensorNode("B", Point2D(0.0, 20.0))
    nodes = _node_map(a, b)
    target = Point2D(15.0, 5.0)
    sample_a = _sample(a, target)
    sample_b = _sample(b, target)

    with pytest.raises(FusionError) as insufficient:
        fuse_bearings((sample_a,), nodes)
    assert insufficient.value.reason == "insufficient-sensors"

    with pytest.raises(FusionError) as duplicate:
        fuse_bearings((sample_a, sample_a), nodes)
    assert duplicate.value.reason == "duplicate-sensor"

    unknown = BearingSample("X", 0.0, 0.0)
    with pytest.raises(FusionError) as unknown_error:
        fuse_bearings((sample_a, unknown), nodes)
    assert unknown_error.value.reason == "unknown-sensor"

    coincident = _node_map(a, SensorNode("B", Point2D(0.0, 0.0)))
    with pytest.raises(FusionError) as coincident_error:
        fuse_bearings((_sample(a, target), BearingSample("B", 0.1, 0.0)), coincident)
    assert coincident_error.value.reason == "coincident-sensors"

    short = _node_map(a, SensorNode("B", Point2D(0.0, 0.5)))
    with pytest.raises(FusionError) as short_error:
        fuse_bearings((_sample(a, target), _sample(short["B"], target)), short)
    assert short_error.value.reason == "baseline-too-short"

    parallel = _node_map(a, SensorNode("B", Point2D(10.0, 0.0)))
    far_target = Point2D(100.0, 0.0)
    with pytest.raises(FusionError) as geometry:
        fuse_bearings(
            (_sample(parallel["A"], far_target), _sample(parallel["B"], far_target)), parallel
        )
    assert geometry.value.reason == "poor-geometry"

    # Three parallel bearings exercise the no-valid-pair path in initial pair selection.
    c = SensorNode("C", Point2D(20.0, 0.0))
    parallel_three = _node_map(parallel["A"], parallel["B"], c)
    with pytest.raises(FusionError) as no_pair:
        fuse_bearings(
            (
                _sample(parallel_three["A"], far_target),
                _sample(parallel_three["B"], far_target),
                _sample(parallel_three["C"], far_target),
            ),
            parallel_three,
        )
    assert no_pair.value.reason == "poor-geometry"

    with pytest.raises(FusionError) as uncertainty:
        fuse_bearings((sample_a, sample_b), nodes, FusionConfig(max_position_sigma_m=0.001))
    assert uncertainty.value.reason == "uncertainty-too-large"


def test_fuse_bearings_rejects_outlier_and_keeps_consistent_subset() -> None:
    a = SensorNode("A", Point2D(0.0, 0.0))
    b = SensorNode("B", Point2D(0.0, 20.0))
    c = SensorNode("C", Point2D(25.0, 10.0))
    d = SensorNode("D", Point2D(-20.0, 15.0))
    nodes = _node_map(a, b, c, d)
    target = Point2D(15.0, 5.0)
    good = [_sample(a, target), _sample(b, target), _sample(c, target)]
    outlier = BearingSample("D", bearing_between(d.position, target) + 0.7, 0.0, 0.02)

    result = fuse_bearings((*good, outlier), nodes)
    assert result.position.north_m == pytest.approx(15.0, abs=1e-5)
    assert result.position.east_m == pytest.approx(5.0, abs=1e-5)
    assert len(result.samples) == 3
    assert "D" not in {sample.sensor_id for sample in result.samples}
    assert result.rms_residual_rad < 1e-5


def test_fuse_bearings_biased_bearing_does_not_capture_initial_pair() -> None:
    nodes_list = (
        SensorNode("A", Point2D(0.0, 0.0)),
        SensorNode("B", Point2D(0.0, 20.0)),
        SensorNode("C", Point2D(25.0, 10.0)),
        SensorNode("D", Point2D(-20.0, 15.0)),
        SensorNode("E", Point2D(30.0, -10.0)),
    )
    nodes = _node_map(*nodes_list)
    target = Point2D(15.0, 5.0)
    biased = BearingSample("C", bearing_between(nodes["C"].position, target) + 0.8, 0.0, 0.02)
    samples = tuple(
        biased if node.sensor_id == "C" else _sample(node, target) for node in nodes_list
    )

    result = fuse_bearings(samples, nodes)
    assert result.position.north_m == pytest.approx(15.0, abs=1e-5)
    assert result.position.east_m == pytest.approx(5.0, abs=1e-5)
    assert "C" not in {sample.sensor_id for sample in result.samples}


def test_fuse_bearings_accepts_noisy_measurements_within_uncertainty() -> None:
    a = SensorNode("A", Point2D(0.0, 0.0))
    b = SensorNode("B", Point2D(0.0, 30.0))
    c = SensorNode("C", Point2D(35.0, 15.0))
    nodes = _node_map(a, b, c)
    target = Point2D(20.0, 8.0)
    samples = (
        BearingSample("A", bearing_between(a.position, target) + 0.002, 0.0, 0.02),
        BearingSample("B", bearing_between(b.position, target) - 0.003, 0.0, 0.02),
        BearingSample("C", bearing_between(c.position, target) + 0.001, 0.0, 0.02),
    )
    result = fuse_bearings(samples, nodes)
    assert distance_between(result.position, target) < 0.5
    assert result.rms_residual_rad < 0.01
