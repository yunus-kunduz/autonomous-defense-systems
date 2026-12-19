from __future__ import annotations

import math

import pytest
from acoustic_bearing.adapters import default_microphone_array
from acoustic_bearing.core.geometry import BearingSolverConfig, MicrophoneSpec, predict_tdoa_s
from acoustic_bearing.core.integrity import (
    AcousticBearingMonitor,
    AcousticEvent,
    AcousticSnapshot,
    IntegrityConfig,
    IntegrityMode,
    higher_mode,
)
from acoustic_bearing.core.measurement import MeasurementConfig, TdoaObservation


def _scan(
    bearing_deg: float,
    now_s: float,
    *,
    biases: dict[str, float] | None = None,
    timestamp_s: float | None = None,
    uncertainty_s: float = 40.0e-6,
    microphones: tuple[MicrophoneSpec, ...] | None = None,
    reference_id: str = "MIC0",
    speed: float = 343.0,
) -> list[TdoaObservation]:
    mics = microphones if microphones is not None else default_microphone_array()
    by_id = {mic.node_id: mic for mic in mics}
    reference = by_id[reference_id]
    angle = math.radians(bearing_deg)
    unit_east = math.sin(angle)
    unit_north = math.cos(angle)
    offset_map = biases or {}
    timestamp = now_s if timestamp_s is None else timestamp_s
    observations: list[TdoaObservation] = []
    for mic in mics:
        if mic.node_id == reference_id:
            continue
        tdoa = predict_tdoa_s(reference, mic, unit_east, unit_north, speed)
        tdoa += offset_map.get(mic.node_id, 0.0)
        observations.append(
            TdoaObservation(
                node_id=mic.node_id,
                reference_id=reference_id,
                timestamp_s=timestamp,
                tdoa_s=tdoa,
                uncertainty_s=uncertainty_s,
            )
        )
    return observations


def _monitor(
    *,
    measurement_config: MeasurementConfig | None = None,
    solver_config: BearingSolverConfig | None = None,
    integrity_config: IntegrityConfig | None = None,
) -> AcousticBearingMonitor:
    return AcousticBearingMonitor(
        default_microphone_array(),
        "MIC0",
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
        fault_residual_s=0.001,
        recovery_residual_s=0.0005,
        max_bearing_std_deg=20,
        alert_bearing_std_deg=5,
        bearing_jump_gate_deg=45,
    )
    assert config.fault_declare_after_rejects == 3
    assert config.recovery_hits == 4
    assert config.fault_residual_s == 0.001
    assert config.recovery_residual_s == 0.0005
    assert config.max_bearing_std_deg == 20.0
    assert config.alert_bearing_std_deg == 5.0
    assert config.bearing_jump_gate_deg == 45.0
    assert IntegrityConfig(alert_bearing_std_deg=0.0).alert_bearing_std_deg == 0.0


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"fault_declare_after_rejects": 0}, "fault_declare_after_rejects"),
        ({"fault_declare_after_rejects": True}, "fault_declare_after_rejects"),
        ({"fault_declare_after_rejects": 2.0}, "fault_declare_after_rejects"),
        ({"recovery_hits": 0}, "recovery_hits"),
        ({"recovery_hits": False}, "recovery_hits"),
        ({"fault_residual_s": 0.0}, "fault_residual_s"),
        ({"fault_residual_s": math.inf}, "fault_residual_s"),
        ({"recovery_residual_s": 0.0}, "recovery_residual_s"),
        ({"recovery_residual_s": 0.0005, "fault_residual_s": 0.0004}, "recovery_residual_s"),
        ({"max_bearing_std_deg": 0.0}, "max_bearing_std_deg"),
        ({"max_bearing_std_deg": math.nan}, "max_bearing_std_deg"),
        ({"alert_bearing_std_deg": -0.1}, "alert_bearing_std_deg"),
        ({"alert_bearing_std_deg": 16.0, "max_bearing_std_deg": 15.0}, "alert_bearing_std_deg"),
        ({"bearing_jump_gate_deg": 0.0}, "bearing_jump_gate_deg"),
        ({"bearing_jump_gate_deg": 181.0}, "bearing_jump_gate_deg"),
        ({"bearing_jump_gate_deg": math.inf}, "bearing_jump_gate_deg"),
    ],
)
def test_integrity_config_rejects_invalid_values(kwargs: dict[str, object], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        IntegrityConfig(**kwargs)  # type: ignore[arg-type]


def _valid_snapshot(**overrides: object) -> AcousticSnapshot:
    values: dict[str, object] = {
        "timestamp_s": 1.0,
        "initialized": True,
        "mode": IntegrityMode.MONITORING,
        "reason": "monitoring",
        "bearing_deg": 35.0,
        "bearing_std_deg": 1.5,
        "residual_rms_s": 0.0,
        "inlier_count": 3,
        "active_channels": ("MIC1", "MIC2", "MIC3"),
        "faulted_channels": (),
        "channel_ages_s": (("MIC1", 0.0), ("MIC2", 0.0), ("MIC3", 0.0)),
    }
    values.update(overrides)
    return AcousticSnapshot(**values)  # type: ignore[arg-type]


def test_acoustic_snapshot_validates_and_normalizes_valid_values() -> None:
    snapshot = _valid_snapshot(
        bearing_deg=35,
        channel_ages_s=[("MIC1", 0), ("MIC2", None)],
    )
    assert snapshot.bearing_deg == 35.0
    assert snapshot.channel_ages_s == (("MIC1", 0.0), ("MIC2", None))
    uninitialized = _valid_snapshot(
        initialized=False,
        mode=IntegrityMode.INITIALIZING,
        reason="awaiting-observations",
        bearing_deg=None,
        bearing_std_deg=None,
        residual_rms_s=None,
        inlier_count=0,
        active_channels=(),
    )
    assert uninitialized.initialized is False
    assert uninitialized.channel_ages_s[0] == ("MIC1", 0.0)


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"timestamp_s": math.nan}, "timestamp_s"),
        ({"initialized": 1}, "initialized"),
        ({"mode": "MONITORING"}, "mode"),
        ({"reason": "  "}, "reason"),
        ({"bearing_deg": None}, "bearing"),
        ({"bearing_std_deg": None}, "bearing"),
        ({"residual_rms_s": None}, "residual"),
        ({"bearing_deg": 360.0}, "bearing_deg"),
        ({"bearing_deg": -1.0}, "bearing_deg"),
        ({"bearing_std_deg": -1.0}, "bearing_std_deg"),
        ({"residual_rms_s": -1.0}, "residual_rms_s"),
        (
            {
                "initialized": False,
                "reason": "init",
                "bearing_deg": 0.0,
                "bearing_std_deg": None,
                "residual_rms_s": None,
                "inlier_count": 0,
            },
            "uninitialized",
        ),
        (
            {
                "initialized": False,
                "reason": "init",
                "bearing_deg": None,
                "bearing_std_deg": None,
                "residual_rms_s": None,
                "inlier_count": 1,
            },
            "zero inliers",
        ),
        ({"inlier_count": True}, "inlier_count"),
        ({"inlier_count": 1.5}, "inlier_count"),
        ({"inlier_count": -1}, "non-negative"),
        ({"active_channels": ("",)}, "active_channels"),
        ({"active_channels": ("MIC1", "MIC1")}, "active_channels"),
        ({"faulted_channels": (" ",)}, "faulted_channels"),
        ({"faulted_channels": ("MIC1", "MIC1")}, "faulted_channels"),
        ({"channel_ages_s": (("", 0.0),)}, "channel age"),
        ({"channel_ages_s": (("MIC1", 0.0), ("MIC1", 1.0))}, "duplicate"),
        ({"channel_ages_s": (("MIC1", -1.0),)}, "non-negative"),
        ({"channel_ages_s": (("MIC1", math.nan),)}, "finite"),
    ],
)
def test_acoustic_snapshot_rejects_invalid_fields(
    overrides: dict[str, object], message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        _valid_snapshot(**overrides)


def test_acoustic_event_validates_fields() -> None:
    snapshot = _valid_snapshot()
    event = AcousticEvent("mode-changed", snapshot, IntegrityMode.MONITORING, "MIC1")
    assert event.kind == "mode-changed"
    assert event.previous_mode is IntegrityMode.MONITORING
    assert AcousticEvent("scan", snapshot).channel_id is None
    for kwargs, message in (
        ({"kind": ""}, "kind"),
        ({"snapshot": object()}, "snapshot"),
        ({"previous_mode": "MONITORING"}, "previous_mode"),
        ({"channel_id": ""}, "channel_id"),
        ({"channel_id": 5}, "channel_id"),
    ):
        values: dict[str, object] = {"kind": "scan", "snapshot": snapshot, **kwargs}
        with pytest.raises(ValueError, match=message):
            AcousticEvent(**values)  # type: ignore[arg-type]


def test_monitor_properties_and_reset() -> None:
    monitor = _monitor(
        measurement_config=MeasurementConfig(stale_after_s=1.0),
        solver_config=BearingSolverConfig(max_tdoa_residual_s=0.001),
        integrity_config=IntegrityConfig(bearing_jump_gate_deg=50.0),
    )
    assert monitor.microphones == default_microphone_array()
    assert monitor.reference_id == "MIC0"
    assert monitor.node_ids == ("MIC1", "MIC2", "MIC3")
    assert monitor.measurement_config.stale_after_s == 1.0
    assert monitor.solver_config.max_tdoa_residual_s == 0.001
    assert monitor.integrity_config.bearing_jump_gate_deg == 50.0
    assert monitor.latched_untrusted is False
    assert monitor.initialized is False
    assert monitor.health.channel_ids == ("MIC1", "MIC2", "MIC3")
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
    assert empty.snapshot.bearing_deg is None
    assert empty.accepted_observations == ()
    assert empty.rejected_observations == ()
    assert empty.events == ()
    assert empty.snapshot.channel_ages_s == (
        ("MIC1", None),
        ("MIC2", None),
        ("MIC3", None),
    )
    one = monitor.process(_scan(30.0, 0.0)[:1], 0.0)
    assert one.snapshot.mode is IntegrityMode.INITIALIZING
    assert one.snapshot.reason == "awaiting-observations"
    assert one.accepted_observations == ()
    assert len(one.rejected_observations) == 1
    assert one.rejected_observations[0].reason == "solver-not-ready"
    assert one.events == ()


def test_process_initializes_on_healthy_scan_with_events() -> None:
    monitor = _monitor()
    observations = _scan(30.0, 0.0)
    update = monitor.process(observations, 0.0)
    snapshot = update.snapshot
    assert snapshot.mode is IntegrityMode.MONITORING
    assert snapshot.reason == "monitoring"
    assert snapshot.initialized is True
    assert snapshot.bearing_deg == pytest.approx(30.0, abs=1.0e-6)
    assert snapshot.bearing_std_deg == pytest.approx(1.5, abs=0.2)
    assert snapshot.residual_rms_s == pytest.approx(0.0, abs=1.0e-12)
    assert snapshot.inlier_count == 3
    assert snapshot.active_channels == ("MIC1", "MIC2", "MIC3")
    assert snapshot.faulted_channels == ()
    assert snapshot.channel_ages_s == (("MIC1", 0.0), ("MIC2", 0.0), ("MIC3", 0.0))
    assert update.accepted_observations == tuple(observations)
    assert update.rejected_observations == ()
    assert [event.kind for event in update.events] == ["initialized", "mode-changed"]
    assert update.events[0].channel_id is None
    assert update.events[1].previous_mode is IntegrityMode.INITIALIZING
    assert monitor.initialized is True
    assert monitor.latched_untrusted is False


def test_process_partial_gate_rejection_degrades_but_initializes() -> None:
    monitor = _monitor()
    healthy = _scan(30.0, 0.0)
    stale = TdoaObservation("MIC2", "MIC0", -10.0, healthy[1].tdoa_s, 40.0e-6)
    observations = [healthy[0], stale, healthy[2]]
    update = monitor.process(observations, 0.0)
    assert update.snapshot.mode is IntegrityMode.DEGRADED
    assert update.snapshot.reason == "measurement-rejected"
    assert update.snapshot.initialized is True
    assert update.snapshot.inlier_count == 2
    assert update.accepted_observations == (healthy[0], healthy[2])
    assert len(update.rejected_observations) == 1
    assert update.rejected_observations[0].reason == "measurement-stale"
    assert [event.kind for event in update.events] == ["initialized", "mode-changed"]
    assert update.events[1].snapshot.mode is IntegrityMode.DEGRADED
    assert update.events[1].previous_mode is IntegrityMode.INITIALIZING


def test_process_initialization_rejects_residual_outlier_instead_of_accepting_all() -> None:
    monitor = _monitor()
    bias = {"MIC2": 0.003}
    update = monitor.process(_scan(30.0, 0.0, biases=bias), 0.0)
    assert update.snapshot.initialized is True
    assert update.snapshot.mode is IntegrityMode.DEGRADED
    assert update.snapshot.reason == "measurement-rejected"
    assert update.snapshot.inlier_count == 2
    assert [obs.node_id for obs in update.accepted_observations] == ["MIC1", "MIC3"]
    assert [(item.sample.node_id, item.reason) for item in update.rejected_observations] == [
        ("MIC2", "residual-gate")
    ]
    assert update.snapshot.channel_ages_s[1] == ("MIC2", None)
    # The first-fix rejection must advance the fault counter: a second biased scan
    # quarantines MIC2 instead of staying in MONITORING.
    second = monitor.process(_scan(30.0, 1.0, biases=bias), 1.0)
    assert second.snapshot.mode is IntegrityMode.DEGRADED
    assert second.snapshot.reason == "channel-excluded"
    assert second.snapshot.faulted_channels == ("MIC2",)
    assert second.snapshot.active_channels == ("MIC1", "MIC3")
    assert [(event.kind, event.channel_id) for event in second.events] == [
        ("channel-fault-declared", "MIC2")
    ]


def test_process_initialization_latches_when_all_observations_fail_residual_gate() -> None:
    monitor = _monitor(
        integrity_config=IntegrityConfig(fault_residual_s=1e-4, recovery_residual_s=5e-5)
    )
    biased = _scan(30.0, 0.0, biases={"MIC1": 0.0002, "MIC2": 0.0002, "MIC3": 0.0002})
    update = monitor.process(biased, 0.0)
    assert update.snapshot.mode is IntegrityMode.UNTRUSTED
    assert update.snapshot.reason == "residual-gate"
    assert update.snapshot.initialized is False
    assert update.accepted_observations == ()
    assert [item.reason for item in update.rejected_observations] == ["residual-gate"] * 3
    assert update.events[0].kind == "untrusted-latched"
    assert monitor.latched_untrusted is True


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
    assert [item.reason for item in update.rejected_observations] == ["clock-invalid"] * 3
    assert len(update.events) == 1
    assert update.events[0].kind == "untrusted-latched"
    assert update.events[0].previous_mode is IntegrityMode.MONITORING
    assert monitor.latched_untrusted is True


def test_process_solver_failure_during_initialization_latches_untrusted() -> None:
    monitor = _monitor()
    observations = [
        TdoaObservation("MIC1", "MIC0", 0.0, 0.01, 40.0e-6),
        TdoaObservation("MIC3", "MIC0", 0.0, 0.01, 40.0e-6),
    ]
    update = monitor.process(observations, 0.0)
    assert update.snapshot.mode is IntegrityMode.UNTRUSTED
    assert update.snapshot.reason == "solver-degenerate-solution"
    assert update.accepted_observations == ()
    assert [item.reason for item in update.rejected_observations] == [
        "solver-degenerate-solution"
    ] * 2
    assert update.events[0].kind == "untrusted-latched"
    assert update.events[0].previous_mode is IntegrityMode.INITIALIZING
    assert monitor.latched_untrusted is True


def test_process_initial_uncertainty_exceedance_latches_untrusted() -> None:
    monitor = _monitor(
        integrity_config=IntegrityConfig(max_bearing_std_deg=0.1, alert_bearing_std_deg=0.05)
    )
    observations = _scan(30.0, 0.0)
    update = monitor.process(observations, 0.0)
    assert update.snapshot.mode is IntegrityMode.UNTRUSTED
    assert update.snapshot.reason == "bearing-uncertainty-exceeded"
    assert update.accepted_observations == ()
    assert [item.reason for item in update.rejected_observations] == [
        "bearing-uncertainty-exceeded"
    ] * 3
    assert update.events[0].kind == "untrusted-latched"
    assert monitor.latched_untrusted is True


def test_process_initial_high_uncertainty_enters_degraded_without_latching() -> None:
    monitor = _monitor(
        integrity_config=IntegrityConfig(alert_bearing_std_deg=0.5, max_bearing_std_deg=15.0)
    )
    update = monitor.process(_scan(30.0, 0.0), 0.0)
    assert update.snapshot.mode is IntegrityMode.DEGRADED
    assert update.snapshot.reason == "uncertainty-high"
    assert update.snapshot.initialized is True
    assert len(update.accepted_observations) == 3
    assert [event.kind for event in update.events] == ["initialized", "mode-changed"]
    assert update.events[1].snapshot.mode is IntegrityMode.DEGRADED
    assert monitor.latched_untrusted is False


def test_process_healthy_steady_state_updates_ages_without_events() -> None:
    monitor = _monitor()
    monitor.process(_scan(30.0, 0.0), 0.0)
    update = monitor.process(_scan(31.0, 0.5), 0.5)
    assert update.snapshot.mode is IntegrityMode.MONITORING
    assert update.snapshot.reason == "monitoring"
    assert update.snapshot.bearing_deg == pytest.approx(31.0, abs=1.0e-6)
    assert update.snapshot.channel_ages_s == (
        ("MIC1", 0.0),
        ("MIC2", 0.0),
        ("MIC3", 0.0),
    )
    assert update.events == ()


def test_process_single_rejected_channel_degrades_then_recovers_mode() -> None:
    monitor = _monitor()
    monitor.process(_scan(30.0, 0.0), 0.0)
    healthy = _scan(30.0, 0.5)
    stale = TdoaObservation("MIC2", "MIC0", -10.0, healthy[1].tdoa_s, 40.0e-6)
    degraded = monitor.process([healthy[0], stale, healthy[2]], 0.5)
    assert degraded.snapshot.mode is IntegrityMode.DEGRADED
    assert degraded.snapshot.reason == "measurement-rejected"
    assert degraded.rejected_observations[0].reason == "measurement-stale"
    assert degraded.snapshot.channel_ages_s[1] == ("MIC2", 0.5)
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
    bias = {"MIC2": 0.003}
    first_bad = monitor.process(_scan(30.0, 1.0, biases=bias), 1.0)
    assert first_bad.snapshot.mode is IntegrityMode.DEGRADED
    assert first_bad.snapshot.reason == "measurement-rejected"
    assert first_bad.snapshot.faulted_channels == ()
    assert [obs.node_id for obs in first_bad.accepted_observations] == ["MIC1", "MIC3"]
    assert [(item.sample.node_id, item.reason) for item in first_bad.rejected_observations] == [
        ("MIC2", "residual-gate")
    ]
    assert first_bad.events[0].kind == "mode-changed"

    second_bad = monitor.process(_scan(30.0, 2.0, biases=bias), 2.0)
    assert second_bad.snapshot.mode is IntegrityMode.DEGRADED
    assert second_bad.snapshot.reason == "channel-excluded"
    assert second_bad.snapshot.faulted_channels == ("MIC2",)
    assert [obs.node_id for obs in second_bad.accepted_observations] == ["MIC1", "MIC3"]
    assert [(item.sample.node_id, item.reason) for item in second_bad.rejected_observations] == [
        ("MIC2", "residual-gate")
    ]
    assert [(event.kind, event.channel_id) for event in second_bad.events] == [
        ("channel-fault-declared", "MIC2")
    ]
    assert second_bad.snapshot.channel_ages_s[1] == ("MIC2", 2.0)

    still_bad = monitor.process(_scan(30.0, 3.0, biases=bias), 3.0)
    assert still_bad.snapshot.mode is IntegrityMode.DEGRADED
    assert still_bad.snapshot.reason == "channel-excluded"
    assert still_bad.snapshot.faulted_channels == ("MIC2",)
    assert [(item.sample.node_id, item.reason) for item in still_bad.rejected_observations] == [
        ("MIC2", "residual-gate")
    ]
    assert still_bad.snapshot.channel_ages_s[1] == ("MIC2", 3.0)
    assert still_bad.events == ()

    quarantine_one = monitor.process(_scan(30.0, 4.0), 4.0)
    assert quarantine_one.snapshot.mode is IntegrityMode.DEGRADED
    assert quarantine_one.snapshot.reason == "channel-excluded"
    assert quarantine_one.snapshot.faulted_channels == ("MIC2",)
    assert [obs.node_id for obs in quarantine_one.accepted_observations] == ["MIC1", "MIC3"]
    assert [
        (item.sample.node_id, item.reason) for item in quarantine_one.rejected_observations
    ] == [("MIC2", "fault-quarantine")]
    assert quarantine_one.events == ()

    recovered = monitor.process(_scan(30.0, 5.0), 5.0)
    assert recovered.snapshot.mode is IntegrityMode.MONITORING
    assert recovered.snapshot.reason == "monitoring"
    assert recovered.snapshot.faulted_channels == ()
    assert [obs.node_id for obs in recovered.accepted_observations] == ["MIC1", "MIC2", "MIC3"]
    assert recovered.rejected_observations == ()
    assert [(event.kind, event.channel_id) for event in recovered.events] == [
        ("channel-fault-cleared", "MIC2"),
        ("mode-changed", None),
    ]
    assert recovered.events[1].previous_mode is IntegrityMode.DEGRADED


def test_process_recovery_hits_must_be_consecutive() -> None:
    monitor = _monitor()
    monitor.process(_scan(30.0, 0.0), 0.0)
    bias = {"MIC2": 0.003}
    monitor.process(_scan(30.0, 1.0, biases=bias), 1.0)
    monitor.process(_scan(30.0, 2.0, biases=bias), 2.0)
    first_good = monitor.process(_scan(30.0, 3.0), 3.0)
    assert first_good.rejected_observations[0].reason == "fault-quarantine"
    assert first_good.snapshot.faulted_channels == ("MIC2",)
    bad_again = monitor.process(_scan(30.0, 4.0, biases=bias), 4.0)
    assert bad_again.rejected_observations[0].reason == "residual-gate"
    assert bad_again.snapshot.faulted_channels == ("MIC2",)
    first_good_again = monitor.process(_scan(30.0, 5.0), 5.0)
    assert first_good_again.rejected_observations[0].reason == "fault-quarantine"
    assert first_good_again.snapshot.faulted_channels == ("MIC2",)
    recovered = monitor.process(_scan(30.0, 6.0), 6.0)
    assert recovered.snapshot.faulted_channels == ()
    assert recovered.snapshot.mode is IntegrityMode.MONITORING


def test_process_quarantined_fault_can_lead_to_latched_solver_failure() -> None:
    monitor = _monitor()
    monitor.process(_scan(30.0, 0.0), 0.0)
    bias = {"MIC2": 0.003}
    monitor.process(_scan(30.0, 1.0, biases=bias), 1.0)
    declared = monitor.process(_scan(30.0, 2.0, biases=bias), 2.0)
    assert declared.snapshot.faulted_channels == ("MIC2",)
    # With MIC2 quarantined, a scan containing only one healthy channel cannot solve.
    latched = monitor.process(_scan(30.0, 3.0)[:1], 3.0)
    assert latched.snapshot.mode is IntegrityMode.UNTRUSTED
    assert latched.snapshot.reason == "solver-insufficient-observations"
    assert latched.accepted_observations == ()
    assert [item.reason for item in latched.rejected_observations] == [
        "solver-insufficient-observations"
    ]
    assert latched.events[0].kind == "untrusted-latched"
    assert monitor.latched_untrusted is True


def test_process_bearing_jump_latches_untrusted_and_monitor_stays_latched() -> None:
    monitor = _monitor()
    monitor.process(_scan(30.0, 0.0), 0.0)
    jumped = monitor.process(_scan(150.0, 0.5), 0.5)
    assert jumped.snapshot.mode is IntegrityMode.UNTRUSTED
    assert jumped.snapshot.reason == "bearing-jump"
    assert jumped.accepted_observations == ()
    assert [item.reason for item in jumped.rejected_observations] == ["bearing-jump"] * 3
    assert jumped.events[0].kind == "untrusted-latched"
    assert jumped.events[0].previous_mode is IntegrityMode.MONITORING
    assert monitor.latched_untrusted is True

    after_latch = monitor.process(_scan(30.0, 1.0), 1.0)
    assert after_latch.snapshot.mode is IntegrityMode.UNTRUSTED
    assert after_latch.snapshot.reason == "untrusted-latched"
    assert after_latch.snapshot.timestamp_s == 1.0
    assert after_latch.accepted_observations == ()
    assert [item.reason for item in after_latch.rejected_observations] == ["monitor-untrusted"] * 3
    assert after_latch.events == ()


def test_process_steady_state_uncertainty_exceedance_latches() -> None:
    monitor = _monitor(
        integrity_config=IntegrityConfig(alert_bearing_std_deg=0.5, max_bearing_std_deg=2.0)
    )
    first = monitor.process(_scan(30.0, 0.0), 0.0)
    assert first.snapshot.mode is IntegrityMode.DEGRADED
    # Larger declared uncertainty raises bearing std above max on the next scan.
    uncertain = monitor.process(_scan(30.0, 0.5, uncertainty_s=100.0e-6), 0.5)
    assert uncertain.snapshot.mode is IntegrityMode.UNTRUSTED
    assert uncertain.snapshot.reason == "bearing-uncertainty-exceeded"
    assert uncertain.accepted_observations == ()
    assert [item.reason for item in uncertain.rejected_observations] == [
        "bearing-uncertainty-exceeded"
    ] * 3
    assert uncertain.events[0].kind == "untrusted-latched"
    assert monitor.latched_untrusted is True


def test_process_steady_state_insufficient_inliers_latches_solver_failure() -> None:
    monitor = _monitor(solver_config=BearingSolverConfig(min_inliers=3))
    monitor.process(_scan(30.0, 0.0), 0.0)
    biased = _scan(30.0, 0.5, biases={"MIC2": 0.003})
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
    solution = monitor.process(_scan(30.0, 0.0), 0.0)
    assert solution.snapshot.bearing_std_deg is not None
    update = monitor.process(_scan(30.0, 0.0), 0.0)
    assert update.snapshot.mode is IntegrityMode.MONITORING
    # The fallback reason is only reachable through a direct private call.
    from acoustic_bearing.core.geometry import BearingSolution

    fake = BearingSolution(30.0, 0.0, 0.0, 3, 3, 0.5, math.sqrt(0.75))
    uncertain = BearingSolution(30.0, 6.0, 0.0, 3, 3, 0.5, math.sqrt(0.75))
    assert monitor._mode_reason(fake, (), IntegrityMode.MONITORING) == "monitoring"
    assert monitor._mode_reason(uncertain, (), IntegrityMode.DEGRADED) == "uncertainty-high"
    assert monitor._mode_reason(fake, (), IntegrityMode.DEGRADED) == "degraded"


def test_monitor_snapshot_faulted_channels_present_when_initialized() -> None:
    monitor = _monitor()
    monitor.process(_scan(30.0, 0.0), 0.0)
    bias = {"MIC2": 0.003}
    monitor.process(_scan(30.0, 1.0, biases=bias), 1.0)
    update = monitor.process(_scan(30.0, 2.0, biases=bias), 2.0)
    assert update.snapshot.faulted_channels == ("MIC2",)
    assert update.snapshot.active_channels == ("MIC1", "MIC3")
    assert update.snapshot.inlier_count == 2
    assert update.snapshot.residual_rms_s == pytest.approx(0.0, abs=1.0e-12)
