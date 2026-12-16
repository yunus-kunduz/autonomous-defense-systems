from __future__ import annotations

import math

import pytest
from altitude_integrity.adapters import default_channel_ids
from altitude_integrity.core.altitude import AltitudeSolution, AltitudeSolverConfig
from altitude_integrity.core.integrity import (
    AltitudeEvent,
    AltitudeIntegrityMonitor,
    AltitudeSnapshot,
    IntegrityConfig,
    IntegrityMode,
    higher_mode,
)
from altitude_integrity.core.measurement import AltitudeObservation, MeasurementConfig


def _scan(
    altitude_m: float,
    now_s: float,
    *,
    offsets: dict[str, float] | None = None,
    timestamp_s: float | None = None,
    uncertainty_m: float = 0.2,
    channels: tuple[str, ...] | None = None,
) -> list[AltitudeObservation]:
    channel_ids = channels if channels is not None else default_channel_ids()
    offset_map = offsets or {}
    timestamp = now_s if timestamp_s is None else timestamp_s
    observations: list[AltitudeObservation] = []
    for channel in channel_ids:
        observations.append(
            AltitudeObservation(
                node_id=channel,
                timestamp_s=timestamp,
                altitude_m=altitude_m + offset_map.get(channel, 0.0),
                uncertainty_m=uncertainty_m,
            )
        )
    return observations


def _monitor(
    *,
    channels: tuple[str, ...] | None = None,
    measurement_config: MeasurementConfig | None = None,
    solver_config: AltitudeSolverConfig | None = None,
    integrity_config: IntegrityConfig | None = None,
) -> AltitudeIntegrityMonitor:
    return AltitudeIntegrityMonitor(
        channels if channels is not None else default_channel_ids(),
        measurement_config=measurement_config,
        solver_config=solver_config,
        integrity_config=integrity_config,
    )


def test_integrity_modes_and_higher_mode() -> None:
    assert [mode.value for mode in IntegrityMode] == [
        "INITIALIZING",
        "MONITORING",
        "DEGRADED",
        "UNTRUSTED",
    ]
    assert (
        higher_mode(IntegrityMode.INITIALIZING, IntegrityMode.MONITORING)
        is IntegrityMode.MONITORING
    )
    assert higher_mode(IntegrityMode.UNTRUSTED, IntegrityMode.DEGRADED) is IntegrityMode.UNTRUSTED
    assert (
        higher_mode(IntegrityMode.MONITORING, IntegrityMode.MONITORING) is IntegrityMode.MONITORING
    )
    with pytest.raises(ValueError, match="IntegrityMode"):
        higher_mode(IntegrityMode.MONITORING, "MONITORING")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="IntegrityMode"):
        higher_mode("MONITORING", IntegrityMode.MONITORING)  # type: ignore[arg-type]


def test_integrity_config_validates_and_normalizes() -> None:
    config = IntegrityConfig(
        fault_declare_after_rejects=3,
        recovery_hits=4,
        fault_residual_m=2.0,
        recovery_residual_m=1.0,
        max_altitude_std_m=10,
        alert_altitude_std_m=2,
        altitude_jump_gate_m=45,
    )
    assert config.fault_declare_after_rejects == 3
    assert config.recovery_hits == 4
    assert config.fault_residual_m == 2.0
    assert config.recovery_residual_m == 1.0
    assert config.max_altitude_std_m == 10.0
    assert config.alert_altitude_std_m == 2.0
    assert config.altitude_jump_gate_m == 45.0
    assert IntegrityConfig(alert_altitude_std_m=0.0).alert_altitude_std_m == 0.0


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"fault_declare_after_rejects": 0}, "fault_declare_after_rejects"),
        ({"fault_declare_after_rejects": True}, "fault_declare_after_rejects"),
        ({"fault_declare_after_rejects": 2.0}, "fault_declare_after_rejects"),
        ({"recovery_hits": 0}, "recovery_hits"),
        ({"recovery_hits": False}, "recovery_hits"),
        ({"fault_residual_m": 0.0}, "fault_residual_m"),
        ({"fault_residual_m": math.inf}, "fault_residual_m"),
        ({"recovery_residual_m": 0.0}, "recovery_residual_m"),
        (
            {"recovery_residual_m": 2.0, "fault_residual_m": 1.5},
            "recovery_residual_m",
        ),
        ({"max_altitude_std_m": 0.0}, "max_altitude_std_m"),
        ({"max_altitude_std_m": math.nan}, "max_altitude_std_m"),
        ({"alert_altitude_std_m": -0.1}, "alert_altitude_std_m"),
        (
            {"alert_altitude_std_m": 6.0, "max_altitude_std_m": 5.0},
            "alert_altitude_std_m",
        ),
        ({"altitude_jump_gate_m": 0.0}, "altitude_jump_gate_m"),
        ({"altitude_jump_gate_m": -1.0}, "altitude_jump_gate_m"),
        ({"altitude_jump_gate_m": math.inf}, "altitude_jump_gate_m"),
    ],
)
def test_integrity_config_rejects_invalid_values(kwargs: dict[str, object], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        IntegrityConfig(**kwargs)  # type: ignore[arg-type]


def _valid_snapshot(**overrides: object) -> AltitudeSnapshot:
    values: dict[str, object] = {
        "timestamp_s": 1.0,
        "initialized": True,
        "mode": IntegrityMode.MONITORING,
        "reason": "monitoring",
        "altitude_m": 30.0,
        "altitude_std_m": 0.3,
        "residual_rms_m": 0.0,
        "inlier_count": 4,
        "total_count": 4,
        "active_channels": ("BAR0", "BAR1", "BAR2", "BAR3"),
        "faulted_channels": (),
        "channel_ages_s": (("BAR0", 0.0), ("BAR1", 0.0)),
    }
    values.update(overrides)
    return AltitudeSnapshot(**values)  # type: ignore[arg-type]


def test_altitude_snapshot_validates_and_normalizes_valid_values() -> None:
    snapshot = _valid_snapshot(
        altitude_m=30,
        channel_ages_s=[("BAR0", 0), ("BAR1", None)],
    )
    assert snapshot.altitude_m == 30.0
    assert snapshot.channel_ages_s == (("BAR0", 0.0), ("BAR1", None))
    uninitialized = _valid_snapshot(
        initialized=False,
        mode=IntegrityMode.INITIALIZING,
        reason="awaiting-observations",
        altitude_m=None,
        altitude_std_m=None,
        residual_rms_m=None,
        inlier_count=0,
        total_count=0,
        active_channels=(),
    )
    assert uninitialized.initialized is False
    assert uninitialized.channel_ages_s[0] == ("BAR0", 0.0)


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"timestamp_s": math.nan}, "timestamp_s"),
        ({"initialized": 1}, "initialized"),
        ({"mode": "MONITORING"}, "mode"),
        ({"reason": "  "}, "reason"),
        ({"altitude_m": None}, "altitude"),
        ({"altitude_std_m": None}, "altitude"),
        ({"residual_rms_m": None}, "residual"),
        ({"altitude_m": math.nan}, "altitude_m"),
        ({"altitude_m": math.inf}, "altitude_m"),
        ({"altitude_std_m": -1.0}, "altitude_std_m"),
        ({"residual_rms_m": -1.0}, "residual_rms_m"),
        (
            {
                "initialized": False,
                "reason": "init",
                "altitude_m": 0.0,
                "altitude_std_m": None,
                "residual_rms_m": None,
                "inlier_count": 0,
                "total_count": 0,
            },
            "uninitialized",
        ),
        (
            {
                "initialized": False,
                "reason": "init",
                "altitude_m": None,
                "altitude_std_m": None,
                "residual_rms_m": None,
                "inlier_count": 1,
                "total_count": 0,
            },
            "zero inliers",
        ),
        (
            {
                "initialized": False,
                "reason": "init",
                "altitude_m": None,
                "altitude_std_m": None,
                "residual_rms_m": None,
                "inlier_count": 0,
                "total_count": 1,
            },
            "zero inliers",
        ),
        ({"inlier_count": True}, "inlier_count"),
        ({"inlier_count": 1.5}, "inlier_count"),
        ({"total_count": True}, "total_count"),
        ({"inlier_count": -1}, "non-negative"),
        ({"total_count": -1}, "non-negative"),
        (
            {"inlier_count": 4, "total_count": 0},
            "positive total_count",
        ),
        ({"inlier_count": 5, "total_count": 4}, "inlier_count"),
        ({"active_channels": ("",)}, "active_channels"),
        ({"active_channels": ("BAR0", "BAR0")}, "active_channels"),
        ({"faulted_channels": (" ",)}, "faulted_channels"),
        ({"faulted_channels": ("BAR0", "BAR0")}, "faulted_channels"),
        ({"channel_ages_s": (("", 0.0),)}, "channel age"),
        ({"channel_ages_s": (("BAR0", 0.0), ("BAR0", 1.0))}, "duplicate"),
        ({"channel_ages_s": (("BAR0", -1.0),)}, "non-negative"),
        ({"channel_ages_s": (("BAR0", math.nan),)}, "finite"),
    ],
)
def test_altitude_snapshot_rejects_invalid_fields(
    overrides: dict[str, object], message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        _valid_snapshot(**overrides)


def test_altitude_event_validates_fields() -> None:
    snapshot = _valid_snapshot()
    event = AltitudeEvent("mode-changed", snapshot, IntegrityMode.MONITORING, "BAR1")
    assert event.kind == "mode-changed"
    assert event.previous_mode is IntegrityMode.MONITORING
    assert AltitudeEvent("scan", snapshot).channel_id is None
    for kwargs, message in (
        ({"kind": ""}, "kind"),
        ({"snapshot": object()}, "snapshot"),
        ({"previous_mode": "MONITORING"}, "previous_mode"),
        ({"channel_id": ""}, "channel_id"),
        ({"channel_id": 5}, "channel_id"),
    ):
        values: dict[str, object] = {"kind": "scan", "snapshot": snapshot, **kwargs}
        with pytest.raises(ValueError, match=message):
            AltitudeEvent(**values)  # type: ignore[arg-type]


def test_monitor_properties_and_reset() -> None:
    monitor = _monitor(
        measurement_config=MeasurementConfig(stale_after_s=1.0),
        solver_config=AltitudeSolverConfig(max_residual_m=2.0),
        integrity_config=IntegrityConfig(altitude_jump_gate_m=50.0),
    )
    assert monitor.channel_ids == default_channel_ids()
    assert monitor.measurement_config.stale_after_s == 1.0
    assert monitor.solver_config.max_residual_m == 2.0
    assert monitor.integrity_config.altitude_jump_gate_m == 50.0
    assert monitor.latched_untrusted is False
    assert monitor.initialized is False
    assert monitor.health.channel_ids == default_channel_ids()
    monitor.process(_scan(30.0, 0.0), 0.0)
    monitor.reset()
    assert monitor.initialized is False
    assert monitor.latched_untrusted is False
    assert monitor.process((), 0.0).snapshot.mode is IntegrityMode.INITIALIZING


def test_process_stays_initializing_with_insufficient_observations() -> None:
    monitor = _monitor()
    empty = monitor.process((), 0.0)
    assert empty.snapshot.mode is IntegrityMode.INITIALIZING
    assert empty.snapshot.reason == "awaiting-observations"
    assert empty.snapshot.initialized is False
    assert empty.snapshot.altitude_m is None
    assert empty.accepted_observations == ()
    assert empty.rejected_observations == ()
    assert empty.events == ()
    assert empty.snapshot.channel_ages_s == tuple(
        (channel, None) for channel in default_channel_ids()
    )
    two = monitor.process(_scan(30.0, 0.0)[:2], 0.0)
    assert two.snapshot.mode is IntegrityMode.INITIALIZING
    assert two.snapshot.reason == "awaiting-observations"
    assert two.accepted_observations == ()
    assert len(two.rejected_observations) == 2
    assert all(item.reason == "solver-not-ready" for item in two.rejected_observations)
    assert two.events == ()


def test_process_initializes_on_healthy_scan_with_events() -> None:
    monitor = _monitor()
    observations = _scan(30.0, 0.0)
    update = monitor.process(observations, 0.0)
    snapshot = update.snapshot
    assert snapshot.mode is IntegrityMode.MONITORING
    assert snapshot.reason == "monitoring"
    assert snapshot.initialized is True
    assert snapshot.altitude_m == pytest.approx(30.0, abs=1.0e-6)
    assert snapshot.altitude_std_m == pytest.approx(0.1)
    assert snapshot.residual_rms_m == pytest.approx(0.0, abs=1.0e-12)
    assert snapshot.inlier_count == 4
    assert snapshot.total_count == 4
    assert snapshot.active_channels == default_channel_ids()
    assert snapshot.faulted_channels == ()
    assert snapshot.channel_ages_s == tuple((channel, 0.0) for channel in default_channel_ids())
    assert update.accepted_observations == tuple(observations)
    assert update.rejected_observations == ()
    assert [event.kind for event in update.events] == ["initialized", "mode-changed"]
    assert update.events[0].channel_id is None
    assert update.events[1].previous_mode is IntegrityMode.INITIALIZING
    assert monitor.initialized is True
    assert monitor.latched_untrusted is False


def test_process_initial_bad_channel_is_rejected_and_degrades() -> None:
    monitor = _monitor()
    observations = _scan(30.0, 0.0, offsets={"BAR2": 18.0})
    update = monitor.process(observations, 0.0)
    assert update.snapshot.mode is IntegrityMode.DEGRADED
    assert update.snapshot.reason == "measurement-rejected"
    assert update.snapshot.initialized is True
    assert update.snapshot.inlier_count == 3
    assert update.snapshot.total_count == 4
    assert [obs.node_id for obs in update.accepted_observations] == ["BAR0", "BAR1", "BAR3"]
    assert [(item.sample.node_id, item.reason) for item in update.rejected_observations] == [
        ("BAR2", "residual-gate")
    ]
    assert [event.kind for event in update.events] == ["initialized", "mode-changed"]
    assert update.snapshot.channel_ages_s[2] == ("BAR2", None)


def test_process_initial_declares_fault_when_threshold_is_one() -> None:
    monitor = _monitor(integrity_config=IntegrityConfig(fault_declare_after_rejects=1))
    update = monitor.process(_scan(30.0, 0.0, offsets={"BAR2": 18.0}), 0.0)
    assert update.snapshot.mode is IntegrityMode.DEGRADED
    assert update.snapshot.reason == "channel-excluded"
    assert update.snapshot.faulted_channels == ("BAR2",)
    assert [(event.kind, event.channel_id) for event in update.events] == [
        ("initialized", None),
        ("channel-fault-declared", "BAR2"),
        ("mode-changed", None),
    ]


def test_process_initial_residual_gate_can_latch_when_no_channel_accepted() -> None:
    monitor = _monitor(
        channels=("BAR0", "BAR1", "BAR2"),
        solver_config=AltitudeSolverConfig(min_inliers=3, max_residual_m=100.0),
        integrity_config=IntegrityConfig(fault_residual_m=0.05, recovery_residual_m=0.04),
    )
    observations = [
        AltitudeObservation("BAR0", 0.0, 30.0, 0.2),
        AltitudeObservation("BAR1", 0.0, 130.0, 0.2),
        AltitudeObservation("BAR2", 0.0, 130.0, 0.2),
    ]
    update = monitor.process(observations, 0.0)
    assert update.snapshot.mode is IntegrityMode.UNTRUSTED
    assert update.snapshot.reason == "residual-gate"
    assert update.accepted_observations == ()
    assert [item.reason for item in update.rejected_observations] == ["residual-gate"] * 3
    assert update.events[0].kind == "untrusted-latched"


def test_process_partial_gate_rejection_degrades_but_initializes() -> None:
    monitor = _monitor()
    healthy = _scan(30.0, 0.0)
    stale = AltitudeObservation("BAR2", -10.0, healthy[2].altitude_m, healthy[2].uncertainty_m)
    observations = [healthy[0], healthy[1], stale, healthy[3]]
    update = monitor.process(observations, 0.0)
    assert update.snapshot.mode is IntegrityMode.DEGRADED
    assert update.snapshot.reason == "measurement-rejected"
    assert update.snapshot.initialized is True
    assert update.snapshot.inlier_count == 3
    assert update.accepted_observations == (healthy[0], healthy[1], healthy[3])
    assert len(update.rejected_observations) == 1
    assert update.rejected_observations[0].reason == "measurement-stale"
    assert [event.kind for event in update.events] == ["initialized", "mode-changed"]
    assert update.events[1].snapshot.mode is IntegrityMode.DEGRADED
    assert update.events[1].previous_mode is IntegrityMode.INITIALIZING


def test_process_invalid_clock_latches_untrusted_and_keeps_last_timestamp() -> None:
    monitor = _monitor()
    monitor.process(_scan(30.0, 0.0), 0.0)
    observations = _scan(30.0, 0.0)
    update = monitor.process(observations, math.nan)
    assert update.snapshot.mode is IntegrityMode.UNTRUSTED
    assert update.snapshot.reason == "clock-invalid"
    assert update.snapshot.timestamp_s == 0.0
    assert update.snapshot.initialized is False
    assert update.accepted_observations == ()
    assert [item.reason for item in update.rejected_observations] == ["clock-invalid"] * 4
    assert len(update.events) == 1
    assert update.events[0].kind == "untrusted-latched"
    assert update.events[0].previous_mode is IntegrityMode.MONITORING
    assert monitor.latched_untrusted is True


def test_process_solver_failure_during_initialization_latches_untrusted() -> None:
    monitor = _monitor(solver_config=AltitudeSolverConfig(max_altitude_m=20.0))
    observations = _scan(30.0, 0.0)
    update = monitor.process(observations, 0.0)
    assert update.snapshot.mode is IntegrityMode.UNTRUSTED
    assert update.snapshot.reason == "solver-altitude-out-of-range"
    assert update.accepted_observations == ()
    assert [item.reason for item in update.rejected_observations] == [
        "solver-altitude-out-of-range"
    ] * 4
    assert update.events[0].kind == "untrusted-latched"
    assert update.events[0].previous_mode is IntegrityMode.INITIALIZING
    assert monitor.latched_untrusted is True


def test_process_initial_uncertainty_exceedance_latches_untrusted() -> None:
    monitor = _monitor(
        integrity_config=IntegrityConfig(max_altitude_std_m=0.05, alert_altitude_std_m=0.01)
    )
    observations = _scan(30.0, 0.0)
    update = monitor.process(observations, 0.0)
    assert update.snapshot.mode is IntegrityMode.UNTRUSTED
    assert update.snapshot.reason == "altitude-uncertainty-exceeded"
    assert update.accepted_observations == ()
    assert [item.reason for item in update.rejected_observations] == [
        "altitude-uncertainty-exceeded"
    ] * 4
    assert update.events[0].kind == "untrusted-latched"
    assert monitor.latched_untrusted is True


def test_process_initial_high_uncertainty_enters_degraded_without_latching() -> None:
    monitor = _monitor(
        integrity_config=IntegrityConfig(alert_altitude_std_m=0.05, max_altitude_std_m=5.0)
    )
    update = monitor.process(_scan(30.0, 0.0), 0.0)
    assert update.snapshot.mode is IntegrityMode.DEGRADED
    assert update.snapshot.reason == "altitude-uncertainty-high"
    assert update.snapshot.initialized is True
    assert len(update.accepted_observations) == 4
    assert [event.kind for event in update.events] == ["initialized", "mode-changed"]
    assert update.events[1].snapshot.mode is IntegrityMode.DEGRADED
    assert monitor.latched_untrusted is False


def test_process_healthy_steady_state_updates_ages_without_events() -> None:
    monitor = _monitor()
    monitor.process(_scan(30.0, 0.0), 0.0)
    update = monitor.process(_scan(31.0, 0.5), 0.5)
    assert update.snapshot.mode is IntegrityMode.MONITORING
    assert update.snapshot.reason == "monitoring"
    assert update.snapshot.altitude_m == pytest.approx(31.0, abs=1.0e-6)
    assert update.snapshot.channel_ages_s == tuple(
        (channel, 0.0) for channel in default_channel_ids()
    )
    assert update.events == ()


def test_process_single_rejected_channel_degrades_then_recovers_mode() -> None:
    monitor = _monitor()
    monitor.process(_scan(30.0, 0.0), 0.0)
    healthy = _scan(30.0, 0.5)
    stale = AltitudeObservation("BAR2", -10.0, healthy[2].altitude_m, healthy[2].uncertainty_m)
    degraded = monitor.process([healthy[0], healthy[1], stale, healthy[3]], 0.5)
    assert degraded.snapshot.mode is IntegrityMode.DEGRADED
    assert degraded.snapshot.reason == "measurement-rejected"
    assert degraded.rejected_observations[0].reason == "measurement-stale"
    assert degraded.snapshot.channel_ages_s[2] == ("BAR2", 0.5)
    assert [event.kind for event in degraded.events] == ["mode-changed"]
    assert degraded.events[0].previous_mode is IntegrityMode.MONITORING
    recovered = monitor.process(_scan(30.0, 1.0), 1.0)
    assert recovered.snapshot.mode is IntegrityMode.MONITORING
    assert recovered.snapshot.reason == "monitoring"
    assert [event.kind for event in recovered.events] == ["mode-changed"]
    assert recovered.events[0].previous_mode is IntegrityMode.DEGRADED


def test_process_initialized_empty_scan_latches_solver_insufficient() -> None:
    monitor = _monitor()
    monitor.process(_scan(30.0, 0.0), 0.0)
    update = monitor.process((), 0.5)
    assert update.snapshot.mode is IntegrityMode.UNTRUSTED
    assert update.snapshot.reason == "solver-insufficient-observations"
    assert update.accepted_observations == ()
    assert update.rejected_observations == ()
    assert update.events[0].kind == "untrusted-latched"
    assert update.events[0].previous_mode is IntegrityMode.MONITORING


def test_process_channel_fault_declaration_quarantine_and_recovery() -> None:
    monitor = _monitor()
    monitor.process(_scan(30.0, 0.0), 0.0)
    bias = {"BAR2": 18.0}
    first_bad = monitor.process(_scan(30.0, 1.0, offsets=bias), 1.0)
    assert first_bad.snapshot.mode is IntegrityMode.DEGRADED
    assert first_bad.snapshot.reason == "measurement-rejected"
    assert first_bad.snapshot.faulted_channels == ()
    assert [obs.node_id for obs in first_bad.accepted_observations] == ["BAR0", "BAR1", "BAR3"]
    assert [(item.sample.node_id, item.reason) for item in first_bad.rejected_observations] == [
        ("BAR2", "residual-gate")
    ]
    assert first_bad.events[0].kind == "mode-changed"

    second_bad = monitor.process(_scan(30.0, 2.0, offsets=bias), 2.0)
    assert second_bad.snapshot.mode is IntegrityMode.DEGRADED
    assert second_bad.snapshot.reason == "channel-excluded"
    assert second_bad.snapshot.faulted_channels == ("BAR2",)
    assert [obs.node_id for obs in second_bad.accepted_observations] == ["BAR0", "BAR1", "BAR3"]
    assert [(item.sample.node_id, item.reason) for item in second_bad.rejected_observations] == [
        ("BAR2", "residual-gate")
    ]
    assert [(event.kind, event.channel_id) for event in second_bad.events] == [
        ("channel-fault-declared", "BAR2")
    ]
    assert second_bad.snapshot.channel_ages_s[2] == ("BAR2", 2.0)

    still_bad = monitor.process(_scan(30.0, 3.0, offsets=bias), 3.0)
    assert still_bad.snapshot.mode is IntegrityMode.DEGRADED
    assert still_bad.snapshot.reason == "channel-excluded"
    assert still_bad.snapshot.faulted_channels == ("BAR2",)
    assert [(item.sample.node_id, item.reason) for item in still_bad.rejected_observations] == [
        ("BAR2", "residual-gate")
    ]
    assert still_bad.snapshot.channel_ages_s[2] == ("BAR2", 3.0)
    assert still_bad.events == ()

    quarantine_one = monitor.process(_scan(30.0, 4.0), 4.0)
    assert quarantine_one.snapshot.mode is IntegrityMode.DEGRADED
    assert quarantine_one.snapshot.reason == "channel-excluded"
    assert quarantine_one.snapshot.faulted_channels == ("BAR2",)
    assert [obs.node_id for obs in quarantine_one.accepted_observations] == [
        "BAR0",
        "BAR1",
        "BAR3",
    ]
    assert [
        (item.sample.node_id, item.reason) for item in quarantine_one.rejected_observations
    ] == [("BAR2", "fault-quarantine")]
    assert quarantine_one.events == ()

    recovered = monitor.process(_scan(30.0, 5.0), 5.0)
    assert recovered.snapshot.mode is IntegrityMode.MONITORING
    assert recovered.snapshot.reason == "monitoring"
    assert recovered.snapshot.faulted_channels == ()
    assert [obs.node_id for obs in recovered.accepted_observations] == list(default_channel_ids())
    assert recovered.rejected_observations == ()
    assert [(event.kind, event.channel_id) for event in recovered.events] == [
        ("channel-fault-cleared", "BAR2"),
        ("mode-changed", None),
    ]
    assert recovered.events[1].previous_mode is IntegrityMode.DEGRADED


def test_process_recovery_hits_must_be_consecutive() -> None:
    monitor = _monitor()
    monitor.process(_scan(30.0, 0.0), 0.0)
    bias = {"BAR2": 18.0}
    monitor.process(_scan(30.0, 1.0, offsets=bias), 1.0)
    monitor.process(_scan(30.0, 2.0, offsets=bias), 2.0)
    first_good = monitor.process(_scan(30.0, 3.0), 3.0)
    assert first_good.rejected_observations[0].reason == "fault-quarantine"
    assert first_good.snapshot.faulted_channels == ("BAR2",)
    bad_again = monitor.process(_scan(30.0, 4.0, offsets=bias), 4.0)
    assert bad_again.rejected_observations[0].reason == "residual-gate"
    assert bad_again.snapshot.faulted_channels == ("BAR2",)
    first_good_again = monitor.process(_scan(30.0, 5.0), 5.0)
    assert first_good_again.rejected_observations[0].reason == "fault-quarantine"
    assert first_good_again.snapshot.faulted_channels == ("BAR2",)
    recovered = monitor.process(_scan(30.0, 6.0), 6.0)
    assert recovered.snapshot.faulted_channels == ()
    assert recovered.snapshot.mode is IntegrityMode.MONITORING


def test_process_quarantined_fault_can_lead_to_latched_solver_failure() -> None:
    monitor = _monitor()
    monitor.process(_scan(30.0, 0.0), 0.0)
    bias = {"BAR2": 18.0}
    monitor.process(_scan(30.0, 1.0, offsets=bias), 1.0)
    declared = monitor.process(_scan(30.0, 2.0, offsets=bias), 2.0)
    assert declared.snapshot.faulted_channels == ("BAR2",)
    latched = monitor.process(_scan(30.0, 3.0)[:2], 3.0)
    assert latched.snapshot.mode is IntegrityMode.UNTRUSTED
    assert latched.snapshot.reason == "solver-insufficient-observations"
    assert latched.accepted_observations == ()
    assert [item.reason for item in latched.rejected_observations] == [
        "solver-insufficient-observations"
    ] * 2
    assert latched.events[0].kind == "untrusted-latched"
    assert monitor.latched_untrusted is True


def test_process_altitude_jump_latches_untrusted_and_monitor_stays_latched() -> None:
    monitor = _monitor()
    monitor.process(_scan(30.0, 0.0), 0.0)
    jumped = monitor.process(_scan(150.0, 0.5), 0.5)
    assert jumped.snapshot.mode is IntegrityMode.UNTRUSTED
    assert jumped.snapshot.reason == "altitude-jump"
    assert jumped.accepted_observations == ()
    assert [item.reason for item in jumped.rejected_observations] == ["altitude-jump"] * 4
    assert jumped.events[0].kind == "untrusted-latched"
    assert jumped.events[0].previous_mode is IntegrityMode.MONITORING
    assert monitor.latched_untrusted is True

    after_latch = monitor.process(_scan(30.0, 1.0), 1.0)
    assert after_latch.snapshot.mode is IntegrityMode.UNTRUSTED
    assert after_latch.snapshot.reason == "untrusted-latched"
    assert after_latch.snapshot.timestamp_s == 1.0
    assert after_latch.accepted_observations == ()
    assert [item.reason for item in after_latch.rejected_observations] == ["monitor-untrusted"] * 4
    assert after_latch.events == ()


def test_process_steady_state_uncertainty_exceedance_latches() -> None:
    monitor = _monitor(
        measurement_config=MeasurementConfig(max_uncertainty_m=10.0),
        integrity_config=IntegrityConfig(alert_altitude_std_m=1.0, max_altitude_std_m=2.0),
    )
    first = monitor.process(_scan(30.0, 0.0), 0.0)
    assert first.snapshot.mode is IntegrityMode.MONITORING
    uncertain = monitor.process(_scan(30.0, 0.5, uncertainty_m=4.4), 0.5)
    assert uncertain.snapshot.mode is IntegrityMode.UNTRUSTED
    assert uncertain.snapshot.reason == "altitude-uncertainty-exceeded"
    assert uncertain.accepted_observations == ()
    assert [item.reason for item in uncertain.rejected_observations] == [
        "altitude-uncertainty-exceeded"
    ] * 4
    assert uncertain.events[0].kind == "untrusted-latched"
    assert monitor.latched_untrusted is True


def test_process_steady_state_insufficient_inliers_latches_solver_failure() -> None:
    channels = ("BAR0", "BAR1", "BAR2")
    monitor = _monitor(
        channels=channels,
        solver_config=AltitudeSolverConfig(min_inliers=3, max_residual_m=1.0),
    )
    monitor.process(_scan(30.0, 0.0, channels=channels), 0.0)
    biased = _scan(30.0, 0.5, channels=channels, offsets={"BAR2": 18.0})
    update = monitor.process(biased, 0.5)
    assert update.snapshot.mode is IntegrityMode.UNTRUSTED
    assert update.snapshot.reason == "solver-insufficient-inliers"
    assert update.accepted_observations == ()
    assert [item.reason for item in update.rejected_observations] == [
        "solver-insufficient-inliers"
    ] * 3
    assert update.events[0].kind == "untrusted-latched"


def test_monitor_mode_reason_fallback_path() -> None:
    monitor = _monitor()
    monitor.process(_scan(30.0, 0.0), 0.0)
    fake = AltitudeSolution(
        altitude_m=30.0,
        altitude_std_m=0.0,
        residual_rms_m=0.0,
        inlier_count=4,
        total_count=4,
    )
    uncertain = AltitudeSolution(
        altitude_m=30.0,
        altitude_std_m=2.0,
        residual_rms_m=0.0,
        inlier_count=4,
        total_count=4,
    )
    assert monitor._mode_reason(fake, (), IntegrityMode.MONITORING) == "monitoring"
    assert (
        monitor._mode_reason(uncertain, (), IntegrityMode.DEGRADED) == "altitude-uncertainty-high"
    )
    assert monitor._mode_reason(fake, (), IntegrityMode.DEGRADED) == "degraded"


def test_monitor_snapshot_faulted_channels_present_when_initialized() -> None:
    monitor = _monitor()
    monitor.process(_scan(30.0, 0.0), 0.0)
    bias = {"BAR2": 18.0}
    monitor.process(_scan(30.0, 1.0, offsets=bias), 1.0)
    update = monitor.process(_scan(30.0, 2.0, offsets=bias), 2.0)
    assert update.snapshot.faulted_channels == ("BAR2",)
    assert update.snapshot.active_channels == ("BAR0", "BAR1", "BAR3")
    assert update.snapshot.inlier_count == 3
    assert update.snapshot.residual_rms_m == pytest.approx(0.0, abs=1.0e-12)
