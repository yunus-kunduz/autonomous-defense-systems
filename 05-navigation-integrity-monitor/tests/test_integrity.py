from __future__ import annotations

from typing import Any

import pytest
from nav_integrity.core.filter import FilterConfig, NavigationFilter
from nav_integrity.core.geometry import Vector2
from nav_integrity.core.integrity import (
    IntegrityConfig,
    IntegrityMode,
    IntegritySnapshot,
    NavigationIntegrityMonitor,
    higher_mode,
)
from nav_integrity.core.measurement import (
    MeasurementConfig,
    NavigationSample,
    SensorKind,
    SensorSpec,
)


def _gnss(
    timestamp_s: float,
    north: float = 0.0,
    east: float = 0.0,
    sigma: float = 1.0,
) -> NavigationSample:
    return NavigationSample(
        "GNSS",
        SensorKind.GNSS_POSITION,
        timestamp_s,
        north,
        east,
        sigma,
        0.99,
    )


def _odom(
    timestamp_s: float,
    north: float = 4.0,
    east: float = 0.0,
    sigma: float = 0.1,
) -> NavigationSample:
    return NavigationSample(
        "ODOM",
        SensorKind.ODOMETRY_VELOCITY,
        timestamp_s,
        north,
        east,
        sigma,
        0.99,
    )


def _monitor(
    *,
    integrity_config: IntegrityConfig | None = None,
    measurement_config: MeasurementConfig | None = None,
    filter_config: FilterConfig | None = None,
) -> NavigationIntegrityMonitor:
    return NavigationIntegrityMonitor(
        [
            SensorSpec("GNSS", SensorKind.GNSS_POSITION),
            SensorSpec("ODOM", SensorKind.ODOMETRY_VELOCITY),
        ],
        measurement_config=measurement_config,
        filter_config=filter_config,
        integrity_config=integrity_config,
    )


def test_nominal_update_initializes_and_fuses_both_sources() -> None:
    monitor = _monitor()
    update = monitor.process([_gnss(0.0), _odom(0.0)], 0.0)

    assert update.snapshot.initialized
    assert update.snapshot.mode is IntegrityMode.NOMINAL
    assert update.snapshot.reason == "nominal"
    assert update.snapshot.position is not None
    assert update.snapshot.position.north == pytest.approx(0.0)
    assert update.snapshot.velocity is not None
    assert update.snapshot.velocity.north > 0.0
    assert update.snapshot.gnss_fault is False
    assert update.snapshot.dead_reckoning is False
    assert len(update.accepted) == 2
    assert update.rejected == ()
    assert [event.kind for event in update.events] == ["initialized", "mode-changed"]

    second = monitor.process([_gnss(0.5, 2.0), _odom(0.5)], 0.5)
    assert second.snapshot.mode is IntegrityMode.NOMINAL
    assert len(second.accepted) == 2
    assert second.events == ()


def test_position_rejected_then_declared_fault_then_recovered() -> None:
    monitor = _monitor()
    monitor.process([_gnss(0.0), _odom(0.0)], 0.0)
    monitor.process([_gnss(0.5, 2.0), _odom(0.5)], 0.5)

    first_bad = monitor.process([_gnss(1.0, 50.0), _odom(1.0)], 1.0)
    assert first_bad.snapshot.mode is IntegrityMode.DEGRADED
    assert first_bad.snapshot.reason == "measurement-rejected"
    assert first_bad.snapshot.faulted_sensors == ()
    assert [item.reason for item in first_bad.rejected] == ["innovation-gate"]

    declared = monitor.process([_gnss(1.5, 50.0), _odom(1.5)], 1.5)
    assert declared.snapshot.mode is IntegrityMode.DEGRADED
    assert declared.snapshot.reason == "gnss-excluded"
    assert declared.snapshot.faulted_sensors == ("GNSS",)
    assert declared.snapshot.gnss_fault is True
    assert declared.snapshot.dead_reckoning is False
    assert [event.kind for event in declared.events] == ["fault-declared"]

    still_dead_reckoning = monitor.process([_gnss(2.5, 50.0), _odom(2.5)], 2.5)
    assert still_dead_reckoning.snapshot.dead_reckoning is True

    quarantined_one = monitor.process([_gnss(3.0, 12.0), _odom(3.0)], 3.0)
    assert quarantined_one.snapshot.mode is IntegrityMode.DEGRADED
    assert [item.reason for item in quarantined_one.rejected] == ["fault-quarantine"]
    assert len(quarantined_one.accepted) == 1

    quarantined_two = monitor.process([_gnss(3.5, 14.0), _odom(3.5)], 3.5)
    assert [item.reason for item in quarantined_two.rejected] == ["fault-quarantine"]

    recovered = monitor.process([_gnss(4.0, 16.0), _odom(4.0)], 4.0)
    assert recovered.snapshot.mode is IntegrityMode.NOMINAL
    assert recovered.snapshot.faulted_sensors == ()
    assert recovered.snapshot.gnss_fault is False
    assert len(recovered.accepted) == 2
    assert [event.kind for event in recovered.events] == ["fault-cleared", "mode-changed"]

    final = monitor.process([_gnss(4.5, 18.0), _odom(4.5)], 4.5)
    assert final.snapshot.mode is IntegrityMode.NOMINAL


def test_velocity_fault_is_excluded_and_recovers() -> None:
    monitor = _monitor()
    monitor.process([_gnss(0.0), _odom(0.0)], 0.0)
    monitor.process([_gnss(0.5, 2.0), _odom(0.5, 100.0)], 0.5)
    declared = monitor.process([_gnss(1.0, 4.0), _odom(1.0, 100.0)], 1.0)

    assert declared.snapshot.faulted_sensors == ("ODOM",)
    assert declared.snapshot.reason == "odometry-excluded"
    assert declared.snapshot.gnss_fault is False
    assert [event.kind for event in declared.events] == ["fault-declared"]

    monitor.process([_gnss(1.5, 6.0), _odom(1.5)], 1.5)
    monitor.process([_gnss(2.0, 8.0), _odom(2.0)], 2.0)
    recovered = monitor.process([_gnss(2.5, 10.0), _odom(2.5)], 2.5)
    assert recovered.snapshot.mode is IntegrityMode.NOMINAL
    assert recovered.snapshot.faulted_sensors == ()
    assert [event.kind for event in recovered.events] == ["fault-cleared", "mode-changed"]


def test_absolute_staleness_degrades_and_recovers_with_position() -> None:
    monitor = _monitor()
    monitor.process([_gnss(0.0), _odom(0.0)], 0.0)
    fresh = monitor.process([], 0.5)
    assert fresh.snapshot.mode is IntegrityMode.NOMINAL
    assert fresh.snapshot.absolute_age_s == pytest.approx(0.5)

    stale = monitor.process([], 2.0)
    assert stale.snapshot.mode is IntegrityMode.DEGRADED
    assert stale.snapshot.reason == "absolute-stale"
    assert stale.snapshot.dead_reckoning is True
    assert stale.snapshot.absolute_age_s == pytest.approx(2.0)
    assert any(event.kind == "mode-changed" for event in stale.events)

    recovered = monitor.process([_gnss(2.0, 8.0), _odom(2.0)], 2.0)
    assert recovered.snapshot.mode is IntegrityMode.NOMINAL
    assert recovered.snapshot.dead_reckoning is False


def test_protection_level_exceedance_degrades() -> None:
    monitor = _monitor(
        integrity_config=IntegrityConfig(
            alert_limit_m=0.1,
            untrusted_position_std_m=50.0,
        )
    )
    update = monitor.process([_gnss(0.0), _odom(0.0)], 0.0)
    assert update.snapshot.mode is IntegrityMode.DEGRADED
    assert update.snapshot.reason == "protection-level"
    assert update.snapshot.protection_level_m > 0.1


def test_covariance_exceedance_latches_untrusted_until_reset() -> None:
    monitor = _monitor()
    monitor.process([_gnss(0.0), _odom(0.0)], 0.0)
    for timestamp in (2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0):
        update = monitor.process([], timestamp)
        if update.snapshot.mode is IntegrityMode.UNTRUSTED:
            break
    assert update.snapshot.mode is IntegrityMode.UNTRUSTED
    assert update.snapshot.reason == "covariance-exceeded"
    assert update.snapshot.gnss_fault is False
    assert [event.kind for event in update.events] == [
        "untrusted-latched",
        "mode-changed",
    ]

    rejected = monitor.process([_gnss(12.0, 48.0), _odom(12.0)], 12.0)
    assert rejected.snapshot.mode is IntegrityMode.UNTRUSTED
    assert rejected.snapshot.reason == "untrusted-latched"
    assert rejected.accepted == ()
    assert [item.reason for item in rejected.rejected] == [
        "monitor-untrusted",
        "monitor-untrusted",
    ]

    monitor.reset()
    recovered = monitor.process([_gnss(13.0, 52.0), _odom(13.0)], 13.0)
    assert recovered.snapshot.mode is IntegrityMode.NOMINAL
    assert len(recovered.accepted) == 2


def test_invalid_clock_latches_untrusted() -> None:
    monitor = _monitor()
    update = monitor.process([_gnss(0.0), _odom(0.0)], float("nan"))
    assert update.snapshot.mode is IntegrityMode.UNTRUSTED
    assert update.snapshot.reason == "clock-invalid"
    assert update.accepted == ()
    assert [item.sample.sensor_id for item in update.rejected] == ["GNSS", "ODOM"]
    assert [item.reason for item in update.rejected] == ["clock-invalid", "clock-invalid"]
    assert [event.kind for event in update.events] == ["untrusted-latched"]
    assert update.events[0].snapshot is update.snapshot
    assert update.events[0].previous_mode is IntegrityMode.INITIALIZING
    assert update.events[0].sensor_id is None

    later = monitor.process([_gnss(1.0), _odom(1.0)], 1.0)
    assert later.snapshot.mode is IntegrityMode.UNTRUSTED
    assert [item.reason for item in later.rejected] == [
        "monitor-untrusted",
        "monitor-untrusted",
    ]
    assert later.events == ()


def test_velocity_before_initialization_is_rejected() -> None:
    monitor = _monitor()
    update = monitor.process([_odom(0.0)], 0.0)
    assert update.snapshot.mode is IntegrityMode.INITIALIZING
    assert update.snapshot.reason == "awaiting-position"
    assert update.snapshot.initialized is False
    assert update.snapshot.position is None
    assert update.snapshot.velocity is None
    assert update.snapshot.position_std_m == 0.0
    assert update.snapshot.velocity_std_mps == 0.0
    assert update.snapshot.protection_level_m == 0.0
    assert update.snapshot.faulted_sensors == ()
    assert update.snapshot.gnss_fault is False
    assert update.snapshot.dead_reckoning is False
    assert update.snapshot.absolute_age_s is None
    assert update.snapshot.odometry_age_s is None
    assert update.accepted == ()
    assert [item.reason for item in update.rejected] == ["filter-not-initialized"]


def test_gate_rejections_stay_out_of_filter_and_degrade() -> None:
    monitor = _monitor(measurement_config=MeasurementConfig(stale_after_s=0.1))
    monitor.process([_gnss(0.0), _odom(0.0)], 0.0)
    update = monitor.process([_gnss(0.0), _odom(0.0)], 1.0)
    assert update.snapshot.mode is IntegrityMode.DEGRADED
    assert update.snapshot.reason == "measurement-rejected"
    assert update.accepted == ()
    assert [item.reason for item in update.rejected] == [
        "measurement-stale",
        "measurement-stale",
    ]


def test_untrusted_latch_survives_prediction_error() -> None:
    monitor = _monitor()
    monitor.process([_gnss(0.0), _odom(0.0)], 0.0)
    update = monitor.process([_gnss(3.0), _odom(3.0)], 3.0)
    assert update.snapshot.mode is IntegrityMode.UNTRUSTED
    assert update.snapshot.reason == "filter-dt-too-large"
    assert update.accepted == ()
    assert [item.reason for item in update.rejected] == [
        "filter-dt-too-large",
        "filter-dt-too-large",
    ]
    assert [item.sample.sensor_id for item in update.rejected] == ["GNSS", "ODOM"]
    assert [event.kind for event in update.events] == ["untrusted-latched"]
    assert update.events[0].snapshot is update.snapshot
    assert update.events[0].previous_mode is IntegrityMode.NOMINAL
    assert update.events[0].sensor_id is None

    still_latched = monitor.process([_gnss(3.5), _odom(3.5)], 3.5)
    assert still_latched.snapshot.mode is IntegrityMode.UNTRUSTED
    assert still_latched.snapshot.reason == "untrusted-latched"
    assert still_latched.accepted == ()
    assert [item.reason for item in still_latched.rejected] == [
        "monitor-untrusted",
        "monitor-untrusted",
    ]
    assert [item.sample.sensor_id for item in still_latched.rejected] == ["GNSS", "ODOM"]
    assert still_latched.events == ()


def test_higher_mode_orders_severity() -> None:
    assert higher_mode(IntegrityMode.NOMINAL, IntegrityMode.DEGRADED) is IntegrityMode.DEGRADED
    assert higher_mode(IntegrityMode.UNTRUSTED, IntegrityMode.DEGRADED) is IntegrityMode.UNTRUSTED
    assert higher_mode(IntegrityMode.INITIALIZING, IntegrityMode.NOMINAL) is IntegrityMode.NOMINAL
    assert higher_mode(IntegrityMode.NOMINAL, IntegrityMode.NOMINAL) is IntegrityMode.NOMINAL


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"position_gate_chi2": 0.0}, "position_gate_chi2 must be positive"),
        ({"velocity_gate_chi2": 0.0}, "velocity_gate_chi2 must be positive"),
        ({"protection_level_factor": 0.0}, "protection_level_factor must be positive"),
        ({"alert_limit_m": 0.0}, "alert_limit_m must be positive"),
        ({"untrusted_position_std_m": 0.0}, "untrusted_position_std_m must be positive"),
        ({"absolute_stale_after_s": 0.0}, "absolute_stale_after_s must be positive"),
        (
            {"fault_declare_after_rejects": 0},
            "fault_declare_after_rejects must be a positive integer",
        ),
        ({"recovery_hits": 0}, "recovery_hits must be a positive integer"),
    ],
)
def test_integrity_config_rejects_invalid_values(kwargs: dict[str, Any], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        IntegrityConfig(**kwargs)


def test_integrity_config_rejects_non_integer_counts() -> None:
    with pytest.raises(ValueError, match="fault_declare_after_rejects"):
        IntegrityConfig(fault_declare_after_rejects=1.5)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="recovery_hits"):
        IntegrityConfig(recovery_hits=True)


def test_snapshot_validation() -> None:
    with pytest.raises(ValueError, match="reason must not be empty"):
        _snapshot(reason=" ")
    with pytest.raises(ValueError, match="timestamp_s must be finite"):
        _snapshot(timestamp_s=float("nan"))
    with pytest.raises(ValueError, match="position_std_m must be finite"):
        _snapshot(position_std_m=float("inf"))
    with pytest.raises(ValueError, match="uncertainty values must be non-negative"):
        _snapshot(position_std_m=-1.0)


def _snapshot(
    *,
    timestamp_s: float = 0.0,
    reason: str = "nominal",
    position_std_m: float = 1.0,
) -> IntegritySnapshot:
    return IntegritySnapshot(
        timestamp_s=timestamp_s,
        initialized=True,
        mode=IntegrityMode.NOMINAL,
        reason=reason,
        position=Vector2(0.0, 0.0),
        velocity=Vector2(0.0, 0.0),
        position_std_m=position_std_m,
        velocity_std_mps=1.0,
        protection_level_m=3.0,
        faulted_sensors=(),
        gnss_fault=False,
        dead_reckoning=False,
        absolute_age_s=0.0,
        odometry_age_s=0.0,
    )


def test_monitor_rejects_invalid_registry_and_exposes_config() -> None:
    with pytest.raises(ValueError, match="duplicate sensor_id"):
        NavigationIntegrityMonitor(
            [
                SensorSpec("GNSS", SensorKind.GNSS_POSITION),
                SensorSpec("GNSS", SensorKind.GNSS_POSITION),
            ]
        )
    monitor = _monitor(integrity_config=IntegrityConfig(recovery_hits=2))
    assert monitor.config.recovery_hits == 2
    assert monitor.filter_config == FilterConfig()
    assert set(monitor.sensors) == {"GNSS", "ODOM"}


def test_exact_untrusted_and_protection_limits_are_not_exceeded() -> None:
    monitor = _monitor(
        integrity_config=IntegrityConfig(
            alert_limit_m=60.0,
            protection_level_factor=3.0,
            untrusted_position_std_m=20.0,
        ),
        filter_config=FilterConfig(initial_position_sigma_m=20.0),
    )
    update = monitor.process([_gnss(0.0)], 0.0)

    assert update.snapshot.position_std_m == 20.0
    assert update.snapshot.protection_level_m == 60.0
    assert update.snapshot.mode is IntegrityMode.NOMINAL
    assert update.snapshot.reason == "nominal"


def test_sorted_processing_and_event_metadata_are_stable() -> None:
    monitor = _monitor()
    odom = _odom(0.0)
    gnss = _gnss(0.0)
    initialized = monitor.process([odom, gnss], 0.0)

    assert initialized.accepted == (gnss, odom)
    assert [(event.kind, event.sensor_id, event.previous_mode) for event in initialized.events] == [
        ("initialized", "GNSS", None),
        ("mode-changed", None, IntegrityMode.INITIALIZING),
    ]

    first_bad = monitor.process([_gnss(0.5, 50.0)], 0.5)
    assert [(event.kind, event.sensor_id, event.previous_mode) for event in first_bad.events] == [
        ("mode-changed", None, IntegrityMode.NOMINAL)
    ]
    assert first_bad.rejected[0].sample.sensor_id == "GNSS"

    declared = monitor.process([_gnss(1.0, 50.0)], 1.0)
    assert [(event.kind, event.sensor_id, event.previous_mode) for event in declared.events] == [
        ("fault-declared", "GNSS", None)
    ]

    for timestamp in (1.5, 2.0):
        quarantined = monitor.process([_gnss(timestamp, 8.0 + timestamp)], timestamp)
        assert [item.reason for item in quarantined.rejected] == ["fault-quarantine"]
        assert all(item.sample.sensor_id == "GNSS" for item in quarantined.rejected)

    recovered = monitor.process([_gnss(2.5, 10.0)], 2.5)
    assert [(event.kind, event.sensor_id, event.previous_mode) for event in recovered.events] == [
        ("fault-cleared", "GNSS", None),
        ("mode-changed", None, IntegrityMode.DEGRADED),
    ]


def test_reset_clears_reject_streak_before_reinitialization() -> None:
    monitor = _monitor(
        integrity_config=IntegrityConfig(fault_declare_after_rejects=2, recovery_hits=2)
    )
    monitor.process([_gnss(0.0), _odom(0.0)], 0.0)
    rejected = monitor.process([_gnss(0.5, 50.0)], 0.5)
    assert [item.reason for item in rejected.rejected] == ["innovation-gate"]

    monitor.reset()
    monitor.process([_gnss(0.0), _odom(0.0)], 0.0)
    after_reset = monitor.process([_gnss(0.5, 50.0)], 0.5)
    assert after_reset.snapshot.faulted_sensors == ()
    assert [item.reason for item in after_reset.rejected] == ["innovation-gate"]
    assert all(event.kind != "fault-declared" for event in after_reset.events)


def test_innovation_gate_equality_is_accepted() -> None:
    probe = NavigationFilter()
    probe.initialize(Vector2(0.0, 0.0), 0.0)
    probe.predict(0.5)
    distance_sq = probe.position_innovation(Vector2(1.0, 0.0), 1.0).mahalanobis_sq

    monitor = _monitor(
        integrity_config=IntegrityConfig(position_gate_chi2=distance_sq),
    )
    monitor.process([_gnss(0.0)], 0.0)
    boundary = monitor.process([_gnss(0.5, 1.0)], 0.5)

    assert boundary.snapshot.mode is IntegrityMode.NOMINAL
    assert boundary.snapshot.reason == "nominal"
    assert len(boundary.accepted) == 1
    assert boundary.rejected == ()


def test_acceptance_clears_reject_streak() -> None:
    monitor = _monitor(
        integrity_config=IntegrityConfig(fault_declare_after_rejects=2, recovery_hits=2)
    )
    monitor.process([_gnss(0.0), _odom(0.0)], 0.0)
    first = monitor.process([_gnss(0.5, 50.0), _odom(0.5)], 0.5)
    assert [item.reason for item in first.rejected] == ["innovation-gate"]
    accepted = monitor.process([_gnss(1.0, 4.0), _odom(1.0)], 1.0)
    assert len(accepted.accepted) == 2
    second = monitor.process([_gnss(1.5, 50.0), _odom(1.5)], 1.5)
    assert second.snapshot.faulted_sensors == ()
    assert [item.reason for item in second.rejected] == ["innovation-gate"]


def test_inconsistent_sample_resets_recovery_hits() -> None:
    monitor = _monitor(
        integrity_config=IntegrityConfig(fault_declare_after_rejects=2, recovery_hits=2)
    )
    monitor.process([_gnss(0.0), _odom(0.0)], 0.0)
    monitor.process([_gnss(0.5, 50.0), _odom(0.5)], 0.5)
    declared = monitor.process([_gnss(1.0, 50.0), _odom(1.0)], 1.0)
    assert declared.snapshot.faulted_sensors == ("GNSS",)

    first_hit = monitor.process([_gnss(1.5, 6.0), _odom(1.5)], 1.5)
    assert [item.reason for item in first_hit.rejected] == ["fault-quarantine"]

    bad = monitor.process([_gnss(2.0, 50.0), _odom(2.0)], 2.0)
    assert [item.reason for item in bad.rejected] == ["innovation-gate"]
    assert bad.snapshot.faulted_sensors == ("GNSS",)

    second_hit = monitor.process([_gnss(2.5, 10.0), _odom(2.5)], 2.5)
    assert second_hit.snapshot.faulted_sensors == ("GNSS",)
    assert [item.reason for item in second_hit.rejected] == ["fault-quarantine"]

    recovered = monitor.process([_gnss(3.0, 12.0), _odom(3.0)], 3.0)
    assert recovered.snapshot.faulted_sensors == ()
    assert recovered.snapshot.mode is IntegrityMode.NOMINAL


def test_repeated_fault_cycle_resets_streaks_and_recovery_hits() -> None:
    monitor = _monitor(
        integrity_config=IntegrityConfig(fault_declare_after_rejects=2, recovery_hits=2)
    )
    monitor.process([_gnss(0.0), _odom(0.0)], 0.0)
    monitor.process([_gnss(0.5, 50.0), _odom(0.5)], 0.5)
    first_fault = monitor.process([_gnss(1.0, 50.0), _odom(1.0)], 1.0)
    assert first_fault.snapshot.faulted_sensors == ("GNSS",)
    assert [item.reason for item in first_fault.rejected] == ["innovation-gate"]

    first_hit = monitor.process([_gnss(1.5, 6.0), _odom(1.5)], 1.5)
    assert [item.reason for item in first_hit.rejected] == ["fault-quarantine"]
    first_recovery = monitor.process([_gnss(2.0, 8.0), _odom(2.0)], 2.0)
    assert first_recovery.snapshot.faulted_sensors == ()
    assert first_recovery.snapshot.mode is IntegrityMode.NOMINAL
    assert [event.kind for event in first_recovery.events] == [
        "fault-cleared",
        "mode-changed",
    ]

    second_cycle_first = monitor.process([_gnss(2.5, 60.0), _odom(2.5)], 2.5)
    assert [item.reason for item in second_cycle_first.rejected] == ["innovation-gate"]
    second_fault = monitor.process([_gnss(3.0, 60.0), _odom(3.0)], 3.0)
    assert second_fault.snapshot.faulted_sensors == ("GNSS",)
    assert [item.reason for item in second_fault.rejected] == ["innovation-gate"]

    second_hit = monitor.process([_gnss(3.5, 14.0), _odom(3.5)], 3.5)
    assert [item.reason for item in second_hit.rejected] == ["fault-quarantine"]
    second_recovery = monitor.process([_gnss(4.0, 16.0), _odom(4.0)], 4.0)
    assert second_recovery.snapshot.faulted_sensors == ()
    assert second_recovery.snapshot.mode is IntegrityMode.NOMINAL
    assert [event.kind for event in second_recovery.events] == [
        "fault-cleared",
        "mode-changed",
    ]


def test_snapshot_tracks_absolute_and_odometry_ages_separately() -> None:
    monitor = _monitor()
    monitor.process([_gnss(0.0), _odom(0.0)], 0.0)
    update = monitor.process([_odom(1.0, 4.0)], 1.0)

    assert update.snapshot.mode is IntegrityMode.NOMINAL
    assert update.snapshot.absolute_age_s == 1.0
    assert update.snapshot.odometry_age_s == 0.0


def test_processing_order_uses_measurement_kind_not_sensor_id() -> None:
    monitor = NavigationIntegrityMonitor(
        [
            SensorSpec("ZGNSS", SensorKind.GNSS_POSITION),
            SensorSpec("AODOM", SensorKind.ODOMETRY_VELOCITY),
        ]
    )
    gnss = NavigationSample("ZGNSS", SensorKind.GNSS_POSITION, 0.0, 0.0, 0.0, 1.0, 0.99)
    odom = NavigationSample("AODOM", SensorKind.ODOMETRY_VELOCITY, 0.0, 4.0, 0.0, 0.1, 0.99)
    update = monitor.process([odom, gnss], 0.0)

    assert update.accepted == (gnss, odom)
    assert [event.sensor_id for event in update.events] == ["ZGNSS", None]
