from __future__ import annotations

import math

import pytest
from magnetic_heading.adapters import default_channel_ids
from magnetic_heading.core.heading import (
    HeadingSolution,
    HeadingSolverConfig,
    horizontal_field_vector,
)
from magnetic_heading.core.integrity import (
    IntegrityConfig,
    IntegrityMode,
    MagneticEvent,
    MagneticHeadingMonitor,
    MagneticSnapshot,
    higher_mode,
)
from magnetic_heading.core.measurement import MagneticObservation, MeasurementConfig


def _scan(
    heading_deg: float,
    now_s: float,
    *,
    biases: dict[str, tuple[float, float]] | None = None,
    timestamp_s: float | None = None,
    uncertainty_ut: float = 0.2,
    channels: tuple[str, ...] | None = None,
    declination_deg: float = 0.0,
    field_strength_ut: float = 20.0,
) -> list[MagneticObservation]:
    channel_ids = channels if channels is not None else default_channel_ids()
    bx, by = horizontal_field_vector(heading_deg, declination_deg, field_strength_ut)
    offset_map = biases or {}
    timestamp = now_s if timestamp_s is None else timestamp_s
    observations: list[MagneticObservation] = []
    for channel in channel_ids:
        dbx, dby = offset_map.get(channel, (0.0, 0.0))
        observations.append(
            MagneticObservation(
                node_id=channel,
                timestamp_s=timestamp,
                bx_ut=bx + dbx,
                by_ut=by + dby,
                uncertainty_ut=uncertainty_ut,
            )
        )
    return observations


def _monitor(
    *,
    channels: tuple[str, ...] | None = None,
    measurement_config: MeasurementConfig | None = None,
    solver_config: HeadingSolverConfig | None = None,
    integrity_config: IntegrityConfig | None = None,
) -> MagneticHeadingMonitor:
    return MagneticHeadingMonitor(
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
        fault_residual_ut=2.0,
        recovery_residual_ut=1.0,
        max_heading_std_deg=10,
        alert_heading_std_deg=2,
        heading_jump_gate_deg=45,
    )
    assert config.fault_declare_after_rejects == 3
    assert config.recovery_hits == 4
    assert config.fault_residual_ut == 2.0
    assert config.recovery_residual_ut == 1.0
    assert config.max_heading_std_deg == 10.0
    assert config.alert_heading_std_deg == 2.0
    assert config.heading_jump_gate_deg == 45.0
    assert IntegrityConfig(alert_heading_std_deg=0.0).alert_heading_std_deg == 0.0


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"fault_declare_after_rejects": 0}, "fault_declare_after_rejects"),
        ({"fault_declare_after_rejects": True}, "fault_declare_after_rejects"),
        ({"fault_declare_after_rejects": 2.0}, "fault_declare_after_rejects"),
        ({"recovery_hits": 0}, "recovery_hits"),
        ({"recovery_hits": False}, "recovery_hits"),
        ({"fault_residual_ut": 0.0}, "fault_residual_ut"),
        ({"fault_residual_ut": math.inf}, "fault_residual_ut"),
        ({"recovery_residual_ut": 0.0}, "recovery_residual_ut"),
        (
            {"recovery_residual_ut": 2.0, "fault_residual_ut": 1.5},
            "recovery_residual_ut",
        ),
        ({"max_heading_std_deg": 0.0}, "max_heading_std_deg"),
        ({"max_heading_std_deg": math.nan}, "max_heading_std_deg"),
        ({"alert_heading_std_deg": -0.1}, "alert_heading_std_deg"),
        (
            {"alert_heading_std_deg": 6.0, "max_heading_std_deg": 5.0},
            "alert_heading_std_deg",
        ),
        ({"heading_jump_gate_deg": 0.0}, "heading_jump_gate_deg"),
        ({"heading_jump_gate_deg": 181.0}, "heading_jump_gate_deg"),
        ({"heading_jump_gate_deg": math.inf}, "heading_jump_gate_deg"),
    ],
)
def test_integrity_config_rejects_invalid_values(kwargs: dict[str, object], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        IntegrityConfig(**kwargs)  # type: ignore[arg-type]


def _valid_snapshot(**overrides: object) -> MagneticSnapshot:
    values: dict[str, object] = {
        "timestamp_s": 1.0,
        "initialized": True,
        "mode": IntegrityMode.MONITORING,
        "reason": "monitoring",
        "heading_deg": 35.0,
        "heading_std_deg": 0.3,
        "residual_rms_ut": 0.0,
        "field_strength_ut": 20.0,
        "inlier_count": 4,
        "total_count": 4,
        "active_channels": ("MAG0", "MAG1", "MAG2", "MAG3"),
        "faulted_channels": (),
        "channel_ages_s": (("MAG0", 0.0), ("MAG1", 0.0)),
    }
    values.update(overrides)
    return MagneticSnapshot(**values)  # type: ignore[arg-type]


def test_magnetic_snapshot_validates_and_normalizes_valid_values() -> None:
    snapshot = _valid_snapshot(
        heading_deg=35,
        channel_ages_s=[("MAG0", 0), ("MAG1", None)],
    )
    assert snapshot.heading_deg == 35.0
    assert snapshot.channel_ages_s == (("MAG0", 0.0), ("MAG1", None))
    uninitialized = _valid_snapshot(
        initialized=False,
        mode=IntegrityMode.INITIALIZING,
        reason="awaiting-observations",
        heading_deg=None,
        heading_std_deg=None,
        residual_rms_ut=None,
        field_strength_ut=None,
        inlier_count=0,
        total_count=0,
        active_channels=(),
    )
    assert uninitialized.initialized is False
    assert uninitialized.channel_ages_s[0] == ("MAG0", 0.0)


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"timestamp_s": math.nan}, "timestamp_s"),
        ({"initialized": 1}, "initialized"),
        ({"mode": "MONITORING"}, "mode"),
        ({"reason": "  "}, "reason"),
        ({"heading_deg": None}, "heading"),
        ({"heading_std_deg": None}, "heading"),
        ({"residual_rms_ut": None}, "residual"),
        ({"field_strength_ut": None}, "residual"),
        ({"heading_deg": 360.0}, "heading_deg"),
        ({"heading_deg": -1.0}, "heading_deg"),
        ({"heading_std_deg": -1.0}, "heading_std_deg"),
        ({"residual_rms_ut": -1.0}, "residual_rms_ut"),
        ({"field_strength_ut": 0.0}, "field_strength_ut"),
        (
            {
                "initialized": False,
                "reason": "init",
                "heading_deg": 0.0,
                "heading_std_deg": None,
                "residual_rms_ut": None,
                "field_strength_ut": None,
                "inlier_count": 0,
                "total_count": 0,
            },
            "uninitialized",
        ),
        (
            {
                "initialized": False,
                "reason": "init",
                "heading_deg": None,
                "heading_std_deg": None,
                "residual_rms_ut": None,
                "field_strength_ut": None,
                "inlier_count": 1,
                "total_count": 0,
            },
            "zero inliers",
        ),
        (
            {
                "initialized": False,
                "reason": "init",
                "heading_deg": None,
                "heading_std_deg": None,
                "residual_rms_ut": None,
                "field_strength_ut": None,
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
        ({"active_channels": ("MAG0", "MAG0")}, "active_channels"),
        ({"faulted_channels": (" ",)}, "faulted_channels"),
        ({"faulted_channels": ("MAG0", "MAG0")}, "faulted_channels"),
        ({"channel_ages_s": (("", 0.0),)}, "channel age"),
        ({"channel_ages_s": (("MAG0", 0.0), ("MAG0", 1.0))}, "duplicate"),
        ({"channel_ages_s": (("MAG0", -1.0),)}, "non-negative"),
        ({"channel_ages_s": (("MAG0", math.nan),)}, "finite"),
    ],
)
def test_magnetic_snapshot_rejects_invalid_fields(
    overrides: dict[str, object], message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        _valid_snapshot(**overrides)


def test_magnetic_event_validates_fields() -> None:
    snapshot = _valid_snapshot()
    event = MagneticEvent("mode-changed", snapshot, IntegrityMode.MONITORING, "MAG1")
    assert event.kind == "mode-changed"
    assert event.previous_mode is IntegrityMode.MONITORING
    assert MagneticEvent("scan", snapshot).channel_id is None
    for kwargs, message in (
        ({"kind": ""}, "kind"),
        ({"snapshot": object()}, "snapshot"),
        ({"previous_mode": "MONITORING"}, "previous_mode"),
        ({"channel_id": ""}, "channel_id"),
        ({"channel_id": 5}, "channel_id"),
    ):
        values: dict[str, object] = {"kind": "scan", "snapshot": snapshot, **kwargs}
        with pytest.raises(ValueError, match=message):
            MagneticEvent(**values)  # type: ignore[arg-type]


def test_monitor_properties_and_reset() -> None:
    monitor = _monitor(
        measurement_config=MeasurementConfig(stale_after_s=1.0),
        solver_config=HeadingSolverConfig(max_vector_residual_ut=2.0),
        integrity_config=IntegrityConfig(heading_jump_gate_deg=50.0),
    )
    assert monitor.channel_ids == default_channel_ids()
    assert monitor.measurement_config.stale_after_s == 1.0
    assert monitor.solver_config.max_vector_residual_ut == 2.0
    assert monitor.integrity_config.heading_jump_gate_deg == 50.0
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
    assert empty.snapshot.heading_deg is None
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
    assert snapshot.heading_deg == pytest.approx(30.0, abs=1.0e-6)
    assert snapshot.heading_std_deg == pytest.approx((0.2 / 2.0) / 20.0 * 180.0 / math.pi)
    assert snapshot.residual_rms_ut == pytest.approx(0.0, abs=1.0e-12)
    assert snapshot.field_strength_ut == pytest.approx(20.0)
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
    observations = _scan(30.0, 0.0, biases={"MAG2": (7.0, -5.0)})
    update = monitor.process(observations, 0.0)
    assert update.snapshot.mode is IntegrityMode.DEGRADED
    assert update.snapshot.reason == "measurement-rejected"
    assert update.snapshot.initialized is True
    assert update.snapshot.inlier_count == 3
    assert update.snapshot.total_count == 4
    assert [obs.node_id for obs in update.accepted_observations] == ["MAG0", "MAG1", "MAG3"]
    assert [(item.sample.node_id, item.reason) for item in update.rejected_observations] == [
        ("MAG2", "residual-gate")
    ]
    assert [event.kind for event in update.events] == ["initialized", "mode-changed"]
    assert update.snapshot.channel_ages_s[2] == ("MAG2", None)


def test_process_initial_declares_fault_when_threshold_is_one() -> None:
    monitor = _monitor(integrity_config=IntegrityConfig(fault_declare_after_rejects=1))
    update = monitor.process(_scan(30.0, 0.0, biases={"MAG2": (7.0, -5.0)}), 0.0)
    assert update.snapshot.mode is IntegrityMode.DEGRADED
    assert update.snapshot.reason == "channel-excluded"
    assert update.snapshot.faulted_channels == ("MAG2",)
    assert [(event.kind, event.channel_id) for event in update.events] == [
        ("initialized", None),
        ("channel-fault-declared", "MAG2"),
        ("mode-changed", None),
    ]


def test_process_initial_residual_gate_can_latch_when_no_channel_accepted() -> None:
    monitor = _monitor(
        channels=("MAG0", "MAG1", "MAG2"),
        integrity_config=IntegrityConfig(fault_residual_ut=0.05, recovery_residual_ut=0.04),
    )
    observations = [
        MagneticObservation("MAG0", 0.0, 20.0, 0.0, 0.2),
        MagneticObservation("MAG1", 0.0, 19.8, 0.2, 0.2),
        MagneticObservation("MAG2", 0.0, 19.8, -0.2, 0.2),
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
    stale = MagneticObservation("MAG2", -10.0, healthy[2].bx_ut, healthy[2].by_ut, 0.2)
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
    monitor = _monitor(solver_config=HeadingSolverConfig(max_field_ut=10.0))
    observations = _scan(30.0, 0.0)
    update = monitor.process(observations, 0.0)
    assert update.snapshot.mode is IntegrityMode.UNTRUSTED
    assert update.snapshot.reason == "solver-invalid-field-magnitude"
    assert update.accepted_observations == ()
    assert [item.reason for item in update.rejected_observations] == [
        "solver-invalid-field-magnitude"
    ] * 4
    assert update.events[0].kind == "untrusted-latched"
    assert update.events[0].previous_mode is IntegrityMode.INITIALIZING
    assert monitor.latched_untrusted is True


def test_process_initial_uncertainty_exceedance_latches_untrusted() -> None:
    monitor = _monitor(
        integrity_config=IntegrityConfig(max_heading_std_deg=0.2, alert_heading_std_deg=0.1)
    )
    observations = _scan(30.0, 0.0)
    update = monitor.process(observations, 0.0)
    assert update.snapshot.mode is IntegrityMode.UNTRUSTED
    assert update.snapshot.reason == "heading-uncertainty-exceeded"
    assert update.accepted_observations == ()
    assert [item.reason for item in update.rejected_observations] == [
        "heading-uncertainty-exceeded"
    ] * 4
    assert update.events[0].kind == "untrusted-latched"
    assert monitor.latched_untrusted is True


def test_process_initial_high_uncertainty_enters_degraded_without_latching() -> None:
    monitor = _monitor(
        integrity_config=IntegrityConfig(alert_heading_std_deg=0.1, max_heading_std_deg=5.0)
    )
    update = monitor.process(_scan(30.0, 0.0), 0.0)
    assert update.snapshot.mode is IntegrityMode.DEGRADED
    assert update.snapshot.reason == "heading-uncertainty-high"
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
    assert update.snapshot.heading_deg == pytest.approx(31.0, abs=1.0e-6)
    assert update.snapshot.channel_ages_s == tuple(
        (channel, 0.0) for channel in default_channel_ids()
    )
    assert update.events == ()


def test_process_single_rejected_channel_degrades_then_recovers_mode() -> None:
    monitor = _monitor()
    monitor.process(_scan(30.0, 0.0), 0.0)
    healthy = _scan(30.0, 0.5)
    stale = MagneticObservation("MAG2", -10.0, healthy[2].bx_ut, healthy[2].by_ut, 0.2)
    degraded = monitor.process([healthy[0], healthy[1], stale, healthy[3]], 0.5)
    assert degraded.snapshot.mode is IntegrityMode.DEGRADED
    assert degraded.snapshot.reason == "measurement-rejected"
    assert degraded.rejected_observations[0].reason == "measurement-stale"
    assert degraded.snapshot.channel_ages_s[2] == ("MAG2", 0.5)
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
    bias = {"MAG2": (7.0, -5.0)}
    first_bad = monitor.process(_scan(30.0, 1.0, biases=bias), 1.0)
    assert first_bad.snapshot.mode is IntegrityMode.DEGRADED
    assert first_bad.snapshot.reason == "measurement-rejected"
    assert first_bad.snapshot.faulted_channels == ()
    assert [obs.node_id for obs in first_bad.accepted_observations] == ["MAG0", "MAG1", "MAG3"]
    assert [(item.sample.node_id, item.reason) for item in first_bad.rejected_observations] == [
        ("MAG2", "residual-gate")
    ]
    assert first_bad.events[0].kind == "mode-changed"

    second_bad = monitor.process(_scan(30.0, 2.0, biases=bias), 2.0)
    assert second_bad.snapshot.mode is IntegrityMode.DEGRADED
    assert second_bad.snapshot.reason == "channel-excluded"
    assert second_bad.snapshot.faulted_channels == ("MAG2",)
    assert [obs.node_id for obs in second_bad.accepted_observations] == ["MAG0", "MAG1", "MAG3"]
    assert [(item.sample.node_id, item.reason) for item in second_bad.rejected_observations] == [
        ("MAG2", "residual-gate")
    ]
    assert [(event.kind, event.channel_id) for event in second_bad.events] == [
        ("channel-fault-declared", "MAG2")
    ]
    assert second_bad.snapshot.channel_ages_s[2] == ("MAG2", 2.0)

    still_bad = monitor.process(_scan(30.0, 3.0, biases=bias), 3.0)
    assert still_bad.snapshot.mode is IntegrityMode.DEGRADED
    assert still_bad.snapshot.reason == "channel-excluded"
    assert still_bad.snapshot.faulted_channels == ("MAG2",)
    assert [(item.sample.node_id, item.reason) for item in still_bad.rejected_observations] == [
        ("MAG2", "residual-gate")
    ]
    assert still_bad.snapshot.channel_ages_s[2] == ("MAG2", 3.0)
    assert still_bad.events == ()

    quarantine_one = monitor.process(_scan(30.0, 4.0), 4.0)
    assert quarantine_one.snapshot.mode is IntegrityMode.DEGRADED
    assert quarantine_one.snapshot.reason == "channel-excluded"
    assert quarantine_one.snapshot.faulted_channels == ("MAG2",)
    assert [obs.node_id for obs in quarantine_one.accepted_observations] == [
        "MAG0",
        "MAG1",
        "MAG3",
    ]
    assert [
        (item.sample.node_id, item.reason) for item in quarantine_one.rejected_observations
    ] == [("MAG2", "fault-quarantine")]
    assert quarantine_one.events == ()

    recovered = monitor.process(_scan(30.0, 5.0), 5.0)
    assert recovered.snapshot.mode is IntegrityMode.MONITORING
    assert recovered.snapshot.reason == "monitoring"
    assert recovered.snapshot.faulted_channels == ()
    assert [obs.node_id for obs in recovered.accepted_observations] == list(default_channel_ids())
    assert recovered.rejected_observations == ()
    assert [(event.kind, event.channel_id) for event in recovered.events] == [
        ("channel-fault-cleared", "MAG2"),
        ("mode-changed", None),
    ]
    assert recovered.events[1].previous_mode is IntegrityMode.DEGRADED


def test_process_recovery_hits_must_be_consecutive() -> None:
    monitor = _monitor()
    monitor.process(_scan(30.0, 0.0), 0.0)
    bias = {"MAG2": (7.0, -5.0)}
    monitor.process(_scan(30.0, 1.0, biases=bias), 1.0)
    monitor.process(_scan(30.0, 2.0, biases=bias), 2.0)
    first_good = monitor.process(_scan(30.0, 3.0), 3.0)
    assert first_good.rejected_observations[0].reason == "fault-quarantine"
    assert first_good.snapshot.faulted_channels == ("MAG2",)
    bad_again = monitor.process(_scan(30.0, 4.0, biases=bias), 4.0)
    assert bad_again.rejected_observations[0].reason == "residual-gate"
    assert bad_again.snapshot.faulted_channels == ("MAG2",)
    first_good_again = monitor.process(_scan(30.0, 5.0), 5.0)
    assert first_good_again.rejected_observations[0].reason == "fault-quarantine"
    assert first_good_again.snapshot.faulted_channels == ("MAG2",)
    recovered = monitor.process(_scan(30.0, 6.0), 6.0)
    assert recovered.snapshot.faulted_channels == ()
    assert recovered.snapshot.mode is IntegrityMode.MONITORING


def test_process_quarantined_fault_can_lead_to_latched_solver_failure() -> None:
    monitor = _monitor()
    monitor.process(_scan(30.0, 0.0), 0.0)
    bias = {"MAG2": (7.0, -5.0)}
    monitor.process(_scan(30.0, 1.0, biases=bias), 1.0)
    declared = monitor.process(_scan(30.0, 2.0, biases=bias), 2.0)
    assert declared.snapshot.faulted_channels == ("MAG2",)
    latched = monitor.process(_scan(30.0, 3.0)[:2], 3.0)
    assert latched.snapshot.mode is IntegrityMode.UNTRUSTED
    assert latched.snapshot.reason == "solver-insufficient-observations"
    assert latched.accepted_observations == ()
    assert [item.reason for item in latched.rejected_observations] == [
        "solver-insufficient-observations"
    ] * 2
    assert latched.events[0].kind == "untrusted-latched"
    assert monitor.latched_untrusted is True


def test_process_heading_jump_latches_untrusted_and_monitor_stays_latched() -> None:
    monitor = _monitor()
    monitor.process(_scan(30.0, 0.0), 0.0)
    jumped = monitor.process(_scan(150.0, 0.5), 0.5)
    assert jumped.snapshot.mode is IntegrityMode.UNTRUSTED
    assert jumped.snapshot.reason == "heading-jump"
    assert jumped.accepted_observations == ()
    assert [item.reason for item in jumped.rejected_observations] == ["heading-jump"] * 4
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
        measurement_config=MeasurementConfig(max_uncertainty_ut=10.0),
        integrity_config=IntegrityConfig(alert_heading_std_deg=1.0, max_heading_std_deg=2.0),
    )
    first = monitor.process(_scan(30.0, 0.0), 0.0)
    assert first.snapshot.mode is IntegrityMode.MONITORING
    uncertain = monitor.process(_scan(30.0, 0.5, uncertainty_ut=4.0), 0.5)
    assert uncertain.snapshot.mode is IntegrityMode.UNTRUSTED
    assert uncertain.snapshot.reason == "heading-uncertainty-exceeded"
    assert uncertain.accepted_observations == ()
    assert [item.reason for item in uncertain.rejected_observations] == [
        "heading-uncertainty-exceeded"
    ] * 4
    assert uncertain.events[0].kind == "untrusted-latched"
    assert monitor.latched_untrusted is True


def test_process_steady_state_insufficient_inliers_latches_solver_failure() -> None:
    channels = ("MAG0", "MAG1", "MAG2")
    monitor = _monitor(
        channels=channels,
        solver_config=HeadingSolverConfig(min_inliers=3, max_vector_residual_ut=1.0),
    )
    monitor.process(_scan(30.0, 0.0, channels=channels), 0.0)
    biased = _scan(30.0, 0.5, channels=channels, biases={"MAG2": (7.0, -5.0)})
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
    fake = HeadingSolution(
        heading_deg=30.0,
        heading_std_deg=0.0,
        residual_rms_ut=0.0,
        field_strength_ut=20.0,
        inlier_count=4,
        total_count=4,
        bx_ut=20.0 * math.cos(math.radians(30.0)),
        by_ut=-20.0 * math.sin(math.radians(30.0)),
    )
    uncertain = HeadingSolution(
        heading_deg=30.0,
        heading_std_deg=2.0,
        residual_rms_ut=0.0,
        field_strength_ut=20.0,
        inlier_count=4,
        total_count=4,
        bx_ut=20.0 * math.cos(math.radians(30.0)),
        by_ut=-20.0 * math.sin(math.radians(30.0)),
    )
    assert monitor._mode_reason(fake, (), IntegrityMode.MONITORING) == "monitoring"
    assert monitor._mode_reason(uncertain, (), IntegrityMode.DEGRADED) == "heading-uncertainty-high"
    assert monitor._mode_reason(fake, (), IntegrityMode.DEGRADED) == "degraded"


def test_monitor_snapshot_faulted_channels_present_when_initialized() -> None:
    monitor = _monitor()
    monitor.process(_scan(30.0, 0.0), 0.0)
    bias = {"MAG2": (7.0, -5.0)}
    monitor.process(_scan(30.0, 1.0, biases=bias), 1.0)
    update = monitor.process(_scan(30.0, 2.0, biases=bias), 2.0)
    assert update.snapshot.faulted_channels == ("MAG2",)
    assert update.snapshot.active_channels == ("MAG0", "MAG1", "MAG3")
    assert update.snapshot.inlier_count == 3
    assert update.snapshot.residual_rms_ut == pytest.approx(0.0, abs=1.0e-12)
