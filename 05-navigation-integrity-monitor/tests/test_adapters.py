from __future__ import annotations

from typing import cast

import pytest
from nav_integrity.adapters import (
    ScriptedNavigationSource,
    SimulatedNavigationEnvironment,
    _validated_steps,
    default_sensor_specs,
)
from nav_integrity.core.measurement import NavigationSample, SensorKind


def test_default_sensor_specs_are_passive_gnss_and_odometry() -> None:
    specs = default_sensor_specs()
    assert [(spec.sensor_id, spec.kind) for spec in specs] == [
        ("GNSS", SensorKind.GNSS_POSITION),
        ("ODOM", SensorKind.ODOMETRY_VELOCITY),
    ]


def test_scripted_source_returns_scans_then_empty() -> None:
    sample = NavigationSample("GNSS", SensorKind.GNSS_POSITION, 0.0, 0.0, 0.0, 1.0)
    source = ScriptedNavigationSource([[sample], []])
    assert tuple(source.scan(0.0)) == (sample,)
    assert tuple(source.scan(1.0)) == ()
    assert tuple(source.scan(2.0)) == ()


def test_environment_truth_and_velocity() -> None:
    environment = SimulatedNavigationEnvironment(
        start_north_m=10.0,
        start_east_m=-2.0,
        velocity_north_mps=3.0,
        velocity_east_mps=-1.0,
    )
    assert environment.true_position(2.0).distance_to(environment.true_position(2.0)) == 0.0
    assert environment.true_position(2.0).north == pytest.approx(16.0)
    assert environment.true_position(2.0).east == pytest.approx(-4.0)
    assert environment.true_velocity().distance_to(environment.true_velocity()) == 0.0


def test_environment_scan_is_deterministic_for_a_seed() -> None:
    left = SimulatedNavigationEnvironment(seed=42, timestamp_offset_s=1.0)
    right = SimulatedNavigationEnvironment(seed=42, timestamp_offset_s=1.0)
    left_samples = left.scan(2.0)
    right_samples = right.scan(2.0)
    assert [sample.north for sample in left_samples] == [sample.north for sample in right_samples]
    assert [sample.timestamp_s for sample in left_samples] == [3.0, 3.0]
    assert left_samples[0].sigma == pytest.approx(1.2)
    assert left_samples[1].sigma == pytest.approx(0.15)


def test_environment_zero_noise_uses_positive_sigma_floor() -> None:
    environment = SimulatedNavigationEnvironment(
        gnss_noise_sigma_m=0.0,
        odometry_noise_sigma_mps=0.0,
        velocity_north_mps=0.0,
    )
    gnss, odometry = environment.scan(0.0)
    assert gnss.sigma == 0.05
    assert odometry.sigma == 0.02
    assert gnss.north == 0.0
    assert odometry.north == 0.0


def test_environment_outages_remove_only_the_selected_source() -> None:
    environment = SimulatedNavigationEnvironment(
        gnss_outage_steps=(0, 1),
        odometry_outage_steps=(0, 2),
    )
    assert environment.scan(0.0) == []
    assert [sample.sensor_id for sample in environment.scan(0.5)] == ["ODOM"]
    assert [sample.sensor_id for sample in environment.scan(1.0)] == ["GNSS"]


def test_environment_step_fault_is_active_for_its_window() -> None:
    environment = SimulatedNavigationEnvironment(
        gnss_noise_sigma_m=0.0,
        odometry_noise_sigma_mps=0.0,
        gnss_step_fault_start_step=1,
        gnss_step_fault_duration_steps=2,
        gnss_step_offset_north_m=10.0,
        gnss_step_offset_east_m=5.0,
    )
    first = environment.scan(0.0)[0]
    assert first.north == pytest.approx(0.0)
    assert first.east == pytest.approx(0.0)
    second = environment.scan(0.5)[0]
    assert second.north == pytest.approx(12.0)
    assert second.east == pytest.approx(5.0)
    third = environment.scan(1.0)[0]
    assert third.north == pytest.approx(14.0)
    assert third.east == pytest.approx(5.0)
    fourth = environment.scan(1.5)[0]
    assert fourth.north == pytest.approx(6.0)
    assert fourth.east == pytest.approx(0.0)


def test_environment_rejects_invalid_geometry_and_noise() -> None:
    with pytest.raises(ValueError, match="start_north_m must be finite"):
        SimulatedNavigationEnvironment(start_north_m=float("inf"))
    with pytest.raises(ValueError, match="start_east_m must be finite"):
        SimulatedNavigationEnvironment(start_east_m=float("nan"))
    with pytest.raises(ValueError, match="velocity_north_mps must be finite"):
        SimulatedNavigationEnvironment(velocity_north_mps=float("nan"))
    with pytest.raises(ValueError, match="velocity_east_mps must be finite"):
        SimulatedNavigationEnvironment(velocity_east_mps=float("inf"))
    with pytest.raises(ValueError, match="gnss_noise_sigma_m must be non-negative"):
        SimulatedNavigationEnvironment(gnss_noise_sigma_m=-1.0)
    with pytest.raises(ValueError, match="odometry_noise_sigma_mps must be non-negative"):
        SimulatedNavigationEnvironment(odometry_noise_sigma_mps=-1.0)
    with pytest.raises(ValueError, match="timestamp_offset_s must be finite"):
        SimulatedNavigationEnvironment(timestamp_offset_s=float("nan"))


def test_environment_rejects_invalid_seed_and_step_fault_configuration() -> None:
    with pytest.raises(ValueError, match="seed must be an integer"):
        SimulatedNavigationEnvironment(seed=True)
    with pytest.raises(ValueError, match="seed must be an integer"):
        SimulatedNavigationEnvironment(seed=cast(int, 1.5))
    with pytest.raises(ValueError, match="gnss_step_fault_start_step"):
        SimulatedNavigationEnvironment(gnss_step_fault_start_step=-1)
    with pytest.raises(ValueError, match="gnss_step_fault_duration_steps"):
        SimulatedNavigationEnvironment(gnss_step_fault_duration_steps=-1)
    with pytest.raises(ValueError, match="gnss_step_fault_duration_steps"):
        SimulatedNavigationEnvironment(gnss_step_fault_duration_steps=cast(int, True))
    with pytest.raises(ValueError, match="duration requires a start step"):
        SimulatedNavigationEnvironment(gnss_step_fault_duration_steps=2)
    with pytest.raises(ValueError, match="gnss_step_offset_north_m must be finite"):
        SimulatedNavigationEnvironment(gnss_step_offset_north_m=float("inf"))
    with pytest.raises(ValueError, match="gnss_step_offset_east_m must be finite"):
        SimulatedNavigationEnvironment(gnss_step_offset_east_m=float("nan"))


def test_environment_rejects_invalid_outage_steps_and_scan_time() -> None:
    with pytest.raises(ValueError, match="outage steps must be non-negative integers"):
        SimulatedNavigationEnvironment(gnss_outage_steps=(cast(int, True),))
    with pytest.raises(ValueError, match="outage steps must be non-negative integers"):
        SimulatedNavigationEnvironment(gnss_outage_steps=(-1,))
    with pytest.raises(ValueError, match="now_s must be finite"):
        SimulatedNavigationEnvironment().scan(float("nan"))
    with pytest.raises(ValueError, match="now_s must be finite"):
        SimulatedNavigationEnvironment().true_position(float("inf"))


def test_validated_steps_sorts_deduplicates_and_validates() -> None:
    assert _validated_steps([3, 1, 3, 0]) == (0, 1, 3)
    assert _validated_steps([]) == ()
    with pytest.raises(ValueError, match="outage steps"):
        _validated_steps([0.5])  # type: ignore[list-item]
