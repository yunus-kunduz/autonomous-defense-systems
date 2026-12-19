from __future__ import annotations

import math

import pytest
from timing_integrity.core.filter import FilterConfig, FilterError, Innovation
from timing_integrity.core.integrity import (
    IntegrityConfig,
    IntegrityEvent,
    IntegrityMode,
    IntegritySnapshot,
    IntegrityUpdate,
    TimingIntegrityMonitor,
    higher_mode,
)
from timing_integrity.core.measurement import (
    MeasurementConfig,
    SourceSpec,
    TimingSample,
    TimingSourceKind,
)


def _sources() -> tuple[SourceSpec, ...]:
    return (
        SourceSpec("PPS", TimingSourceKind.REFERENCE),
        SourceSpec("TOD", TimingSourceKind.BACKUP),
    )


def _sample(
    source_id: str = "PPS",
    now_s: float = 0.0,
    offset_s: float = 0.0,
    *,
    kind: TimingSourceKind | None = None,
    uncertainty_s: float = 0.0004,
    timestamp_s: float | None = None,
) -> TimingSample:
    if kind is None:
        kind = (
            TimingSourceKind.REFERENCE if source_id in {"PPS", "PPS2"} else TimingSourceKind.BACKUP
        )
    return TimingSample(
        source_id=source_id,
        kind=kind,
        timestamp_s=now_s if timestamp_s is None else timestamp_s,
        offset_s=offset_s,
        uncertainty_s=uncertainty_s,
        quality=1.0,
    )


def _monitor(
    *,
    filter_config: FilterConfig | None = None,
    **config_kwargs: object,
) -> TimingIntegrityMonitor:
    return TimingIntegrityMonitor(
        _sources(),
        filter_config=filter_config,
        integrity_config=IntegrityConfig(**config_kwargs),  # type: ignore[arg-type]
    )


def test_config_defaults_and_custom_values() -> None:
    config = IntegrityConfig()
    assert config.offset_gate_chi2 == 10.8276
    assert config.protection_level_factor == 3.0
    assert config.alert_limit_s == 0.005
    assert config.untrusted_offset_std_s == 0.01
    assert config.holdover_after_s == 0.75
    assert config.max_holdover_s == 10.0
    assert config.fault_declare_after_rejects == 2
    assert config.recovery_hits == 3
    custom = IntegrityConfig(1, 2, 3, 4, 0.5, 5, 1, 2)
    assert custom.offset_gate_chi2 == 1.0
    assert custom.protection_level_factor == 2.0
    assert custom.alert_limit_s == 3.0
    assert custom.untrusted_offset_std_s == 4.0
    assert custom.holdover_after_s == 0.5
    assert custom.max_holdover_s == 5.0
    assert custom.fault_declare_after_rejects == 1
    assert custom.recovery_hits == 2
    for value in (
        custom.offset_gate_chi2,
        custom.protection_level_factor,
        custom.alert_limit_s,
        custom.untrusted_offset_std_s,
        custom.holdover_after_s,
        custom.max_holdover_s,
    ):
        assert isinstance(value, float)
    assert IntegrityConfig(max_holdover_s=0.75, holdover_after_s=0.75).max_holdover_s == 0.75
    one_factor = IntegrityConfig(protection_level_factor=1)
    assert isinstance(one_factor.protection_level_factor, float)
    assert IntegrityConfig(recovery_hits=1).recovery_hits == 1
    coerced = IntegrityConfig(
        offset_gate_chi2=10,
        protection_level_factor=3,
        alert_limit_s=1,
        untrusted_offset_std_s=2,
        holdover_after_s=1,
        max_holdover_s=2,
    )
    for value in (
        coerced.offset_gate_chi2,
        coerced.protection_level_factor,
        coerced.alert_limit_s,
        coerced.untrusted_offset_std_s,
        coerced.holdover_after_s,
        coerced.max_holdover_s,
    ):
        assert isinstance(value, float)


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"offset_gate_chi2": 0.0}, "offset_gate_chi2"),
        ({"offset_gate_chi2": -1.0}, "offset_gate_chi2"),
        ({"offset_gate_chi2": math.nan}, "offset_gate_chi2"),
        ({"protection_level_factor": 0.0}, "protection_level_factor"),
        ({"protection_level_factor": math.inf}, "protection_level_factor"),
        ({"alert_limit_s": 0.0}, "alert_limit_s"),
        ({"alert_limit_s": -1.0}, "alert_limit_s"),
        ({"untrusted_offset_std_s": 0.0}, "untrusted_offset_std_s"),
        ({"untrusted_offset_std_s": math.nan}, "untrusted_offset_std_s"),
        ({"holdover_after_s": 0.0}, "holdover_after_s"),
        ({"holdover_after_s": math.inf}, "holdover_after_s"),
        ({"max_holdover_s": 0.0}, "max_holdover_s"),
        ({"max_holdover_s": math.nan}, "max_holdover_s"),
        ({"max_holdover_s": 0.5, "holdover_after_s": 0.75}, "greater than or equal"),
        ({"fault_declare_after_rejects": 0}, "fault_declare_after_rejects"),
        ({"fault_declare_after_rejects": True}, "fault_declare_after_rejects"),
        ({"fault_declare_after_rejects": 1.5}, "fault_declare_after_rejects"),
        ({"recovery_hits": 0}, "recovery_hits"),
        ({"recovery_hits": True}, "recovery_hits"),
        ({"recovery_hits": 2.0}, "recovery_hits"),
    ],
)
def test_config_rejects_invalid_values(kwargs: dict[str, object], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        IntegrityConfig(**kwargs)  # type: ignore[arg-type]


def test_higher_mode_orders_degradation() -> None:
    assert higher_mode(IntegrityMode.LOCKED, IntegrityMode.LOCKED) is IntegrityMode.LOCKED
    assert higher_mode(IntegrityMode.INITIALIZING, IntegrityMode.LOCKED) is IntegrityMode.LOCKED
    assert higher_mode(IntegrityMode.LOCKED, IntegrityMode.INITIALIZING) is IntegrityMode.LOCKED
    assert higher_mode(IntegrityMode.HOLDOVER, IntegrityMode.INITIALIZING) is IntegrityMode.HOLDOVER
    assert higher_mode(IntegrityMode.UNTRUSTED, IntegrityMode.HOLDOVER) is IntegrityMode.UNTRUSTED
    assert higher_mode(IntegrityMode.HOLDOVER, IntegrityMode.UNTRUSTED) is IntegrityMode.UNTRUSTED


def test_snapshot_validates_fields() -> None:
    snapshot = IntegritySnapshot(
        1,
        False,
        IntegrityMode.INITIALIZING,
        "awaiting",
        None,
        None,
        0,
        0,
        0,
        (),
        False,
        False,
        None,
        None,
    )
    assert snapshot.timestamp_s == 1.0
    for value in (
        snapshot.timestamp_s,
        snapshot.offset_std_s,
        snapshot.drift_std_s_per_s,
        snapshot.protection_level_s,
    ):
        assert isinstance(value, float)
    snapshot = IntegritySnapshot(
        1.0,
        True,
        IntegrityMode.LOCKED,
        "locked",
        0.0,
        0.0,
        0.1,
        0.2,
        0.3,
        (),
        False,
        False,
        0.0,
        None,
    )
    assert snapshot.protection_level_s == 0.3
    base: dict[str, object] = {
        "timestamp_s": 0.0,
        "initialized": False,
        "mode": IntegrityMode.INITIALIZING,
        "reason": "x",
        "offset_s": None,
        "drift_s_per_s": None,
        "offset_std_s": 0.0,
        "drift_std_s_per_s": 0.0,
        "protection_level_s": 0.0,
        "faulted_sources": (),
        "reference_fault": False,
        "holdover_active": False,
        "reference_age_s": None,
        "backup_age_s": None,
    }
    for field_name, value, message in (
        ("timestamp_s", math.nan, "timestamp_s"),
        ("offset_std_s", -1.0, "non-negative"),
        ("offset_std_s", math.nan, "offset_std_s"),
        ("drift_std_s_per_s", -1.0, "non-negative"),
        ("drift_std_s_per_s", math.inf, "drift_std_s_per_s"),
        ("protection_level_s", -0.1, "non-negative"),
        ("protection_level_s", math.nan, "protection_level_s"),
        ("reason", "", "reason"),
        ("reason", "  ", "reason"),
    ):
        data = dict(base)
        data[field_name] = value
        with pytest.raises(ValueError, match=message):
            IntegritySnapshot(**data)  # type: ignore[arg-type]


def test_event_and_update_dataclasses() -> None:
    snapshot = _monitor().process((), 0.0).snapshot
    event = IntegrityEvent("initialized", snapshot, "PPS", IntegrityMode.INITIALIZING)
    assert event.source_id == "PPS"
    update = IntegrityUpdate(snapshot, (), (), (event,))
    assert update.snapshot is snapshot
    assert update.events == (event,)


def test_monitor_properties_are_copies_and_defaults() -> None:
    monitor = _monitor()
    assert monitor.config == IntegrityConfig()
    assert monitor.filter_config == FilterConfig()
    sources = monitor.sources
    assert sources == {spec.source_id: spec for spec in _sources()}
    sources.pop("PPS")
    assert "PPS" in monitor.sources


def test_monitor_honors_custom_measurement_and_filter_config() -> None:
    filter_config = FilterConfig(max_dt_s=1.0)
    monitor = TimingIntegrityMonitor(
        _sources(),
        measurement_config=MeasurementConfig(stale_after_s=0.1),
        filter_config=filter_config,
    )
    assert monitor.filter_config == filter_config
    monitor.process((_sample(now_s=0.0),), 0.0)
    stale = _sample(now_s=0.2, timestamp_s=0.0)
    update = monitor.process((stale,), 0.2)
    assert update.accepted == ()
    assert update.rejected[0].sample is stale
    assert update.rejected[0].reason == "measurement-stale"


def test_monitor_rejects_empty_or_reference_missing_registry() -> None:
    with pytest.raises(ValueError, match="at least one"):
        TimingIntegrityMonitor(())
    with pytest.raises(ValueError, match="REFERENCE"):
        TimingIntegrityMonitor((SourceSpec("TOD", TimingSourceKind.BACKUP),))


def test_initial_empty_scan_is_initializing() -> None:
    update = _monitor().process((), 0.0)
    snapshot = update.snapshot
    assert update.accepted == ()
    assert update.rejected == ()
    assert update.events == ()
    assert snapshot.initialized is False
    assert snapshot.mode is IntegrityMode.INITIALIZING
    assert snapshot.reason == "awaiting-reference"
    assert snapshot.offset_s is None
    assert snapshot.drift_s_per_s is None
    assert snapshot.offset_std_s == 0.0
    assert snapshot.drift_std_s_per_s == 0.0
    assert snapshot.protection_level_s == 0.0
    assert snapshot.faulted_sources == ()
    assert snapshot.reference_fault is False
    assert snapshot.holdover_active is False
    assert snapshot.reference_age_s is None
    assert snapshot.backup_age_s is None


def test_reference_initialization_locks_and_emits_events() -> None:
    monitor = _monitor()
    sample = _sample(offset_s=0.001, now_s=0.0)
    update = monitor.process((sample,), 0.0)
    snapshot = update.snapshot
    assert update.accepted == (sample,)
    assert update.rejected == ()
    assert [event.kind for event in update.events] == ["initialized", "mode-changed"]
    assert update.events[0].source_id == "PPS"
    assert update.events[0].previous_mode is None
    assert update.events[1].source_id is None
    assert update.events[1].previous_mode is IntegrityMode.INITIALIZING
    assert snapshot.initialized is True
    assert snapshot.mode is IntegrityMode.LOCKED
    assert snapshot.reason == "locked"
    assert snapshot.offset_s == 0.001
    assert snapshot.drift_s_per_s == 0.0
    assert snapshot.offset_std_s == 0.0005
    assert snapshot.drift_std_s_per_s == 0.0002
    assert snapshot.protection_level_s == 0.0015
    assert snapshot.faulted_sources == ()
    assert snapshot.reference_fault is False
    assert snapshot.holdover_active is False
    assert snapshot.reference_age_s == 0.0
    assert snapshot.backup_age_s is None


def test_backup_before_initialization_is_rejected() -> None:
    monitor = _monitor()
    backup = _sample("TOD", 0.0, kind=TimingSourceKind.BACKUP)
    update = monitor.process((backup,), 0.0)
    assert update.accepted == ()
    assert len(update.rejected) == 1
    assert update.rejected[0].sample is backup
    assert update.rejected[0].reason == "filter-not-initialized"
    assert update.snapshot.mode is IntegrityMode.INITIALIZING


def test_reference_is_processed_before_backup_and_backup_updates_snapshot() -> None:
    monitor = _monitor()
    backup = _sample("TOD", 0.0, offset_s=0.0002)
    reference = _sample("PPS", 0.0, offset_s=0.001)
    update = monitor.process((backup, reference), 0.0)
    assert update.accepted == (reference, backup)
    assert update.snapshot.mode is IntegrityMode.LOCKED
    assert update.snapshot.backup_age_s == 0.0
    assert update.snapshot.reference_age_s == 0.0
    assert [event.kind for event in update.events] == ["initialized", "mode-changed"]
    assert update.events[0].snapshot is update.snapshot


def test_normal_update_without_mode_change_has_no_events() -> None:
    monitor = _monitor()
    monitor.process((_sample(now_s=0.0, offset_s=0.0),), 0.0)
    update = monitor.process((_sample(now_s=0.5, offset_s=0.0001),), 0.5)
    assert len(update.accepted) == 1
    assert update.rejected == ()
    assert update.events == ()
    assert update.snapshot.mode is IntegrityMode.LOCKED


def test_reference_fault_quarantine_recovery_lifecycle() -> None:
    monitor = _monitor()
    monitor.process((_sample(now_s=0.0),), 0.0)

    first = monitor.process((_sample(now_s=0.5, offset_s=1.0),), 0.5)
    assert [event.kind for event in first.events] == ["mode-changed"]
    assert first.events[0].previous_mode is IntegrityMode.LOCKED
    assert first.snapshot.mode is IntegrityMode.HOLDOVER
    assert first.snapshot.reason == "measurement-rejected"
    assert first.snapshot.reference_age_s == 0.5
    assert first.snapshot.holdover_active is False
    assert first.rejected[0].reason == "innovation-gate"
    assert first.snapshot.faulted_sources == ()

    second = monitor.process((_sample(now_s=1.0, offset_s=1.0),), 1.0)
    assert [event.kind for event in second.events] == ["fault-declared"]
    assert second.events[0].source_id == "PPS"
    assert second.snapshot.mode is IntegrityMode.HOLDOVER
    assert second.snapshot.reason == "reference-excluded"
    assert second.snapshot.reference_fault is True
    assert second.snapshot.faulted_sources == ("PPS",)
    assert second.snapshot.holdover_active is True

    active_bad = monitor.process((_sample(now_s=1.5, offset_s=1.0),), 1.5)
    assert active_bad.events == ()
    assert active_bad.rejected[0].reason == "innovation-gate"
    assert active_bad.snapshot.reason == "reference-excluded"

    for timestep in (2.0, 2.5):
        quarantined = monitor.process((_sample(now_s=timestep),), timestep)
        assert quarantined.accepted == ()
        assert quarantined.rejected[0].reason == "fault-quarantine"
        assert quarantined.events == ()
        assert quarantined.snapshot.reference_fault is True

    cleared = monitor.process((_sample(now_s=3.0),), 3.0)
    assert [event.kind for event in cleared.events] == ["fault-cleared", "mode-changed"]
    assert cleared.events[0].source_id == "PPS"
    assert cleared.events[1].previous_mode is IntegrityMode.HOLDOVER
    assert cleared.snapshot.mode is IntegrityMode.LOCKED
    assert cleared.snapshot.reason == "locked"
    assert cleared.snapshot.reference_fault is False
    assert cleared.snapshot.faulted_sources == ()
    assert cleared.snapshot.holdover_active is False
    assert cleared.snapshot.reference_age_s == 0.0
    assert cleared.snapshot.backup_age_s is None
    assert len(cleared.accepted) == 1
    after_recovery = monitor.process((_sample(now_s=3.5, offset_s=1.0),), 3.5)
    assert after_recovery.rejected[0].reason == "innovation-gate"
    assert after_recovery.snapshot.reference_fault is False
    assert after_recovery.snapshot.faulted_sources == ()
    redeclared = monitor.process((_sample(now_s=4.0, offset_s=1.0),), 4.0)
    assert redeclared.snapshot.reference_fault is True
    assert [event.kind for event in redeclared.events] == ["fault-declared"]


def test_recovery_hits_reset_after_bad_sample() -> None:
    monitor = _monitor()
    monitor.process((_sample(now_s=0.0),), 0.0)
    monitor.process((_sample(now_s=0.5, offset_s=1.0),), 0.5)
    declared = monitor.process((_sample(now_s=1.0, offset_s=1.0),), 1.0)
    assert declared.snapshot.reference_fault is True
    for timestep in (1.5, 2.0):
        result = monitor.process((_sample(now_s=timestep),), timestep)
        assert result.rejected[0].reason == "fault-quarantine"
    interrupted = monitor.process((_sample(now_s=2.5, offset_s=1.0),), 2.5)
    assert interrupted.rejected[0].reason == "innovation-gate"
    for timestep in (3.0, 3.5):
        result = monitor.process((_sample(now_s=timestep),), timestep)
        assert result.rejected[0].reason == "fault-quarantine"
        assert result.snapshot.reference_fault is True
    final = monitor.process((_sample(now_s=4.0),), 4.0)
    assert final.snapshot.reference_fault is False
    assert final.snapshot.mode is IntegrityMode.LOCKED
    assert "fault-cleared" in [event.kind for event in final.events]


def test_backup_fault_excludes_backup_and_recovers() -> None:
    monitor = _monitor()
    monitor.process((_sample(now_s=0.0),), 0.0)
    bad = _sample("TOD", 0.5, offset_s=1.0)
    first = monitor.process((_sample(now_s=0.5), bad), 0.5)
    assert first.snapshot.mode is IntegrityMode.HOLDOVER
    assert first.snapshot.reason == "measurement-rejected"
    assert first.rejected[0].sample == bad
    assert first.rejected[0].reason == "innovation-gate"

    second = monitor.process((_sample(now_s=1.0), _sample("TOD", 1.0, offset_s=1.0)), 1.0)
    assert [event.kind for event in second.events] == ["fault-declared"]
    assert second.events[0].source_id == "TOD"
    assert second.snapshot.mode is IntegrityMode.HOLDOVER
    assert second.snapshot.reason == "backup-excluded"
    assert second.snapshot.reference_fault is False
    assert second.snapshot.faulted_sources == ("TOD",)
    assert second.snapshot.holdover_active is False

    for index, timestep in enumerate((1.5, 2.0), start=1):
        result = monitor.process(
            (_sample(now_s=timestep), _sample("TOD", timestep)),
            timestep,
        )
        assert result.snapshot.faulted_sources == ("TOD",)
        assert len(result.rejected) == 1
        assert result.rejected[0].reason == "fault-quarantine"
        assert index in {1, 2}

    cleared = monitor.process(
        (_sample(now_s=2.5), _sample("TOD", 2.5)),
        2.5,
    )
    assert [event.kind for event in cleared.events] == ["fault-cleared", "mode-changed"]
    assert cleared.snapshot.mode is IntegrityMode.LOCKED
    assert cleared.snapshot.faulted_sources == ()
    assert len(cleared.accepted) == 2


def test_holdover_after_reference_silence_and_recovery() -> None:
    monitor = _monitor()
    monitor.process((_sample(now_s=0.0),), 0.0)
    still_locked = monitor.process((), 0.5)
    assert still_locked.snapshot.mode is IntegrityMode.LOCKED
    assert still_locked.snapshot.reason == "locked"
    assert still_locked.snapshot.reference_age_s == 0.5
    stale = monitor.process((), 1.0)
    assert [event.kind for event in stale.events] == ["mode-changed"]
    assert stale.snapshot.mode is IntegrityMode.HOLDOVER
    assert stale.snapshot.reason == "holdover-stale"
    assert stale.snapshot.holdover_active is True
    assert stale.snapshot.reference_age_s == 1.0
    recovered = monitor.process((_sample(now_s=1.5),), 1.5)
    assert recovered.snapshot.mode is IntegrityMode.LOCKED
    assert [event.kind for event in recovered.events] == ["mode-changed"]
    assert recovered.events[0].previous_mode is IntegrityMode.HOLDOVER


def test_alert_limit_protection_level_downgrades_to_holdover() -> None:
    monitor = _monitor(alert_limit_s=0.001, protection_level_factor=3.0)
    # Initial offset sigma is 0.0005 s -> protection level 0.0015 s > 0.001 s.
    update = monitor.process((_sample(now_s=0.0),), 0.0)
    assert update.snapshot.mode is IntegrityMode.HOLDOVER
    assert update.snapshot.reason == "protection-level"
    assert update.snapshot.holdover_active is False
    assert [event.kind for event in update.events] == ["initialized", "mode-changed"]


def test_latched_holdover_exceeded_rejects_later_samples() -> None:
    monitor = _monitor(holdover_after_s=0.75, max_holdover_s=2.0)
    monitor.process((_sample(now_s=0.0),), 0.0)
    holdover = monitor.process((), 1.5)
    assert holdover.snapshot.mode is IntegrityMode.HOLDOVER
    latched = monitor.process((), 2.01)
    assert [event.kind for event in latched.events] == [
        "untrusted-latched",
        "mode-changed",
    ]
    assert all(event.snapshot is latched.snapshot for event in latched.events)
    assert latched.events[0].previous_mode is None
    assert latched.events[1].previous_mode is IntegrityMode.HOLDOVER
    assert latched.snapshot.mode is IntegrityMode.UNTRUSTED
    assert latched.snapshot.reason == "holdover-exceeded"
    assert latched.snapshot.holdover_active is False
    assert latched.snapshot.reference_age_s == 2.01

    fresh = _sample(now_s=2.5)
    stale = _sample(now_s=2.5, timestamp_s=-10.0)
    after_latch = monitor.process((fresh, stale), 2.5)
    assert after_latch.accepted == ()
    assert after_latch.events == ()
    assert after_latch.snapshot.mode is IntegrityMode.UNTRUSTED
    assert after_latch.snapshot.reason == "untrusted-latched"
    rejected_reasons = {item.sample: item.reason for item in after_latch.rejected}
    assert rejected_reasons == {
        fresh: "monitor-untrusted",
        stale: "measurement-stale",
    }


def test_covariance_exceeded_latches_immediately() -> None:
    monitor = _monitor(untrusted_offset_std_s=0.0001)
    update = monitor.process((_sample(now_s=0.0),), 0.0)
    assert [event.kind for event in update.events] == [
        "initialized",
        "untrusted-latched",
        "mode-changed",
    ]
    assert update.events[1].previous_mode is None
    assert update.events[2].previous_mode is IntegrityMode.INITIALIZING
    assert update.snapshot.mode is IntegrityMode.UNTRUSTED
    assert update.snapshot.reason == "covariance-exceeded"
    assert update.snapshot.holdover_active is False
    assert len(update.accepted) == 1
    assert all(event.snapshot is update.snapshot for event in update.events)

    follow_up = _sample(now_s=0.5)
    after = monitor.process((follow_up,), 0.5)
    assert after.accepted == ()
    assert after.rejected[0].sample is follow_up
    assert after.rejected[0].reason == "monitor-untrusted"
    assert after.snapshot.mode is IntegrityMode.UNTRUSTED
    assert after.snapshot.reason == "untrusted-latched"


def test_invalid_clock_latches_untrusted_and_preserves_rejections() -> None:
    monitor = _monitor()
    monitor.process((_sample(now_s=0.0),), 0.0)
    sample = _sample(now_s=0.5)
    update = monitor.process((sample,), math.nan)
    assert update.accepted == ()
    assert update.rejected[0].sample == sample
    assert update.rejected[0].reason == "clock-invalid"
    assert [event.kind for event in update.events] == ["untrusted-latched"]
    assert update.events[0].snapshot is update.snapshot
    assert update.events[0].previous_mode is IntegrityMode.LOCKED
    assert update.snapshot.mode is IntegrityMode.UNTRUSTED
    assert update.snapshot.reason == "clock-invalid"
    assert update.snapshot.timestamp_s == 0.0
    assert update.snapshot.holdover_active is False
    assert update.snapshot.offset_s is not None

    still_invalid = monitor.process((), math.inf)
    assert still_invalid.events[0].previous_mode is IntegrityMode.UNTRUSTED
    assert still_invalid.events[0].snapshot is still_invalid.snapshot
    assert still_invalid.snapshot.reason == "clock-invalid"

    again = monitor.process((), 1.0)
    assert again.snapshot.mode is IntegrityMode.UNTRUSTED
    assert again.snapshot.reason == "untrusted-latched"
    assert again.events == ()


def test_invalid_clock_before_initialization_latches_uninitialized() -> None:
    update = _monitor().process((_sample(now_s=0.0),), math.inf)
    assert update.snapshot.initialized is False
    assert update.snapshot.timestamp_s == 0.0
    assert update.snapshot.mode is IntegrityMode.UNTRUSTED
    assert update.snapshot.reason == "clock-invalid"
    assert update.snapshot.offset_s is None
    assert update.snapshot.reference_age_s is None
    assert update.snapshot.backup_age_s is None
    assert update.snapshot.faulted_sources == ()


def test_backward_clock_prediction_latches_filter_failure() -> None:
    monitor = _monitor()
    monitor.process((_sample(now_s=2.0),), 2.0)
    sample = _sample(now_s=1.999)
    update = monitor.process((sample,), 1.999)
    assert update.accepted == ()
    assert update.rejected[0].sample == sample
    assert update.rejected[0].reason == "filter-time-backwards"
    assert [event.kind for event in update.events] == ["untrusted-latched"]
    assert update.events[0].snapshot is update.snapshot
    assert update.events[0].previous_mode is IntegrityMode.LOCKED
    assert update.snapshot.mode is IntegrityMode.UNTRUSTED
    assert update.snapshot.reason == "filter-time-backwards"
    assert update.snapshot.timestamp_s == 1.999
    latched_again = monitor.process((), 2.5)
    assert latched_again.rejected == ()
    assert latched_again.snapshot.mode is IntegrityMode.UNTRUSTED
    assert latched_again.snapshot.reason == "untrusted-latched"
    invalid_after_failure = monitor.process((), math.nan)
    assert invalid_after_failure.events[0].previous_mode is IntegrityMode.UNTRUSTED
    assert invalid_after_failure.snapshot.timestamp_s == 1.999
    assert invalid_after_failure.snapshot.reason == "clock-invalid"


def test_large_prediction_gap_latches_filter_failure() -> None:
    monitor = _monitor(filter_config=FilterConfig(max_dt_s=1.0))
    monitor.process((_sample(now_s=0.0),), 0.0)
    sample = _sample(now_s=2.0)
    update = monitor.process((sample,), 2.0)
    assert update.rejected[0].reason == "filter-dt-too-large"
    assert update.events[0].kind == "untrusted-latched"
    assert update.snapshot.mode is IntegrityMode.UNTRUSTED
    assert update.snapshot.reason == "filter-dt-too-large"


def test_filter_error_while_evaluating_samples_rejects_without_latching(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monitor = _monitor()
    monitor.process((_sample(now_s=0.0),), 0.0)

    def fail_innovation(offset_s: float, sigma_s: float) -> None:
        raise FilterError("synthetic", "forced")

    monkeypatch.setattr(monitor._filter, "offset_innovation", fail_innovation)
    reference = _sample(now_s=0.5)
    backup = _sample("TOD", 0.5)
    update = monitor.process((backup, reference), 0.5)
    assert update.accepted == ()
    assert [item.reason for item in update.rejected] == ["filter-error", "filter-error"]
    assert [item.sample for item in update.rejected] == [reference, backup]
    assert update.snapshot.mode is IntegrityMode.HOLDOVER
    assert update.snapshot.reason == "measurement-rejected"
    assert update.snapshot.offset_s is not None


def test_reset_clears_latch_and_fault_state() -> None:
    monitor = _monitor(holdover_after_s=0.75, max_holdover_s=1.0)
    monitor.process((_sample(now_s=0.0),), 0.0)
    monitor.process((_sample(now_s=0.5, offset_s=1.0),), 0.5)
    monitor.process((_sample(now_s=1.0, offset_s=1.0),), 1.0)
    latched = monitor.process((), 2.0)
    assert latched.snapshot.mode is IntegrityMode.UNTRUSTED
    monitor.reset()
    after_reset = monitor.process((), 2.5)
    assert after_reset.snapshot.mode is IntegrityMode.INITIALIZING
    assert after_reset.snapshot.reason == "awaiting-reference"
    assert after_reset.snapshot.faulted_sources == ()
    assert after_reset.events == ()
    fresh = monitor.process((_sample(now_s=2.5),), 2.5)
    assert [event.kind for event in fresh.events] == ["initialized", "mode-changed"]
    assert fresh.snapshot.mode is IntegrityMode.LOCKED
    assert fresh.snapshot.faulted_sources == ()
    assert fresh.snapshot.reference_fault is False


def test_reset_clears_active_fault_and_latch() -> None:
    monitor = _monitor(holdover_after_s=0.75, max_holdover_s=1.0)
    monitor.process((_sample(now_s=0.0),), 0.0)
    monitor.process((_sample(now_s=0.5, offset_s=1.0),), 0.5)
    declared = monitor.process((_sample(now_s=1.0, offset_s=1.0),), 1.0)
    assert declared.snapshot.reference_fault is True
    monitor.reset()
    fresh = monitor.process((_sample(now_s=0.1, offset_s=0.0),), 0.1)
    assert fresh.snapshot.reference_fault is False
    assert fresh.snapshot.mode is IntegrityMode.LOCKED
    assert fresh.snapshot.reference_age_s == 0.0
    first_bad = monitor.process((_sample(now_s=0.6, offset_s=1.0),), 0.6)
    assert first_bad.rejected[0].reason == "innovation-gate"
    assert first_bad.snapshot.reference_fault is False
    second_bad = monitor.process((_sample(now_s=1.1, offset_s=1.0),), 1.1)
    assert second_bad.snapshot.reference_fault is True
    assert [event.kind for event in second_bad.events] == ["fault-declared"]


def test_ordering_with_multiple_reference_sources() -> None:
    monitor = TimingIntegrityMonitor(
        (
            SourceSpec("PPS2", TimingSourceKind.REFERENCE),
            SourceSpec("PPS", TimingSourceKind.REFERENCE),
            SourceSpec("TOD", TimingSourceKind.BACKUP),
        )
    )
    reference2 = _sample("PPS2", 0.0, offset_s=0.0004)
    reference1 = _sample("PPS", 0.0, offset_s=0.0001)
    backup = _sample("TOD", 0.0)
    update = monitor.process((backup, reference2, reference1), 0.0)
    assert [sample.source_id for sample in update.accepted] == ["PPS", "PPS2", "TOD"]


def test_non_reference_order_does_not_precede_reference_sources() -> None:
    monitor = TimingIntegrityMonitor(
        (
            SourceSpec("A-BACKUP", TimingSourceKind.BACKUP),
            SourceSpec("Z-REF", TimingSourceKind.REFERENCE),
            SourceSpec("M-REF", TimingSourceKind.REFERENCE),
        )
    )
    backup = TimingSample("A-BACKUP", TimingSourceKind.BACKUP, 0.0, 0.0, 0.0004, 1.0)
    z_ref = TimingSample("Z-REF", TimingSourceKind.REFERENCE, 0.0, 0.0, 0.0004, 1.0)
    m_ref = TimingSample("M-REF", TimingSourceKind.REFERENCE, 0.0, 0.0, 0.0004, 1.0)
    update = monitor.process((backup, z_ref, m_ref), 0.0)
    assert [sample.source_id for sample in update.accepted] == [
        "M-REF",
        "Z-REF",
        "A-BACKUP",
    ]


def test_reset_restores_initial_timestamp_for_clock_invalid_snapshot() -> None:
    monitor = _monitor()
    monitor.process((_sample(now_s=2.0),), 2.0)
    monitor.reset()
    invalid = monitor.process((), math.nan)
    assert invalid.snapshot.timestamp_s == 0.0
    assert invalid.snapshot.initialized is False
    assert invalid.snapshot.mode is IntegrityMode.UNTRUSTED
    assert invalid.snapshot.reason == "clock-invalid"


def test_integrity_threshold_boundaries_are_inclusive_and_strict() -> None:
    # Strict '>' checks: exactly at each configured limit must not degrade or latch.
    stale_boundary = _monitor()
    stale_boundary.process((_sample(now_s=0.0),), 0.0)
    at_holdover = stale_boundary.process((), 0.75)
    assert at_holdover.snapshot.mode is IntegrityMode.LOCKED
    assert at_holdover.snapshot.reason == "locked"
    assert at_holdover.snapshot.holdover_active is False

    covariance_boundary = TimingIntegrityMonitor(
        _sources(),
        filter_config=FilterConfig(initial_offset_sigma_s=0.5),
        integrity_config=IntegrityConfig(
            untrusted_offset_std_s=0.5,
            alert_limit_s=2.0,
        ),
    )
    at_untrusted_std = covariance_boundary.process((_sample(now_s=0.0),), 0.0)
    assert at_untrusted_std.snapshot.offset_std_s == 0.5
    assert at_untrusted_std.snapshot.mode is IntegrityMode.LOCKED

    protection_boundary = TimingIntegrityMonitor(
        _sources(),
        filter_config=FilterConfig(initial_offset_sigma_s=0.5),
        integrity_config=IntegrityConfig(
            alert_limit_s=1.5,
            protection_level_factor=3.0,
            untrusted_offset_std_s=1.0,
        ),
    )
    at_alert_limit = protection_boundary.process((_sample(now_s=0.0),), 0.0)
    assert at_alert_limit.snapshot.protection_level_s == 1.5
    assert at_alert_limit.snapshot.mode is IntegrityMode.LOCKED
    assert at_alert_limit.snapshot.reason == "locked"

    max_holdover_boundary = _monitor(holdover_after_s=0.75, max_holdover_s=1.0)
    max_holdover_boundary.process((_sample(now_s=0.0),), 0.0)
    at_max_holdover = max_holdover_boundary.process((), 1.0)
    assert at_max_holdover.snapshot.mode is IntegrityMode.HOLDOVER
    assert at_max_holdover.snapshot.reason == "holdover-stale"
    assert at_max_holdover.snapshot.holdover_active is True
    past_max_holdover = max_holdover_boundary.process((), 1.0001)
    assert past_max_holdover.snapshot.mode is IntegrityMode.UNTRUSTED
    assert past_max_holdover.snapshot.reason == "holdover-exceeded"


def test_innovation_gate_accepts_exact_chi_square_boundary(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monitor = _monitor(offset_gate_chi2=1.0)
    monitor.process((_sample(now_s=0.0),), 0.0)
    sample = _sample(now_s=0.5)
    monkeypatch.setattr(
        monitor._filter,
        "offset_innovation",
        lambda offset_s, sigma_s: Innovation("offset", 0.0, 1.0, 1.0),
    )
    accepted = monitor.process((sample,), 0.5)
    assert accepted.accepted == (sample,)
    assert accepted.rejected == ()
    assert accepted.snapshot.mode is IntegrityMode.LOCKED

    quarantined = _monitor(
        offset_gate_chi2=1.0,
        fault_declare_after_rejects=1,
        recovery_hits=1,
    )
    quarantined.process((_sample(now_s=0.0),), 0.0)
    monkeypatch.setattr(
        quarantined._filter,
        "offset_innovation",
        lambda offset_s, sigma_s: Innovation("offset", 0.0, 1.0, 2.0),
    )
    bad = _sample(now_s=0.5, offset_s=1.0)
    declared = quarantined.process((bad,), 0.5)
    assert declared.snapshot.faulted_sources == ("PPS",)
    assert declared.events[0].kind == "fault-declared"

    monkeypatch.setattr(
        quarantined._filter,
        "offset_innovation",
        lambda offset_s, sigma_s: Innovation("offset", 0.0, 1.0, 1.0),
    )
    recover = _sample(now_s=1.0)
    cleared = quarantined.process((recover,), 1.0)
    assert cleared.accepted == (recover,)
    assert cleared.snapshot.faulted_sources == ()
    assert [event.kind for event in cleared.events] == ["fault-cleared", "mode-changed"]


def test_accepted_sample_resets_rejection_streak_before_next_fault() -> None:
    monitor = _monitor()
    monitor.process((_sample(now_s=0.0),), 0.0)
    accepted = monitor.process((_sample(now_s=0.5, offset_s=0.0001),), 0.5)
    assert accepted.accepted != ()
    first_bad = monitor.process((_sample(now_s=1.0, offset_s=1.0),), 1.0)
    assert first_bad.rejected[0].reason == "innovation-gate"
    assert first_bad.snapshot.faulted_sources == ()
    assert [event.kind for event in first_bad.events] == ["mode-changed"]
    second_bad = monitor.process((_sample(now_s=1.5, offset_s=1.0),), 1.5)
    assert second_bad.snapshot.faulted_sources == ("PPS",)
    assert [event.kind for event in second_bad.events] == ["fault-declared"]
