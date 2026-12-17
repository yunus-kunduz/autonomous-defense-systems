"""Deterministic P4 scenario harness, fault-injection log, and scenario catalogue."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from .actuation import (
    ActuatorConfig,
    ActuatorFaultEvent,
    ActuatorFaultKind,
    ActuatorHealthMonitor,
    ActuatorModel,
    StructuralHealthMonitor,
)
from .dropzone import DropZoneCueResult, DropZoneSensorConfig, FriendlyZoneSensorVerifier
from .health import HealthMonitor, HealthReport
from .models import (
    DEFAULT_SENSOR_SPECS,
    FaultEvent,
    FaultKind,
    FaultSchedule,
    SensorReading,
    default_sensors,
    latlon_horizontal_distance_m,
)
from .payload import PayloadMonitor, PayloadStatus
from .validation import SensorStatus, SensorValidator

HEALTH_RANK = {"NOMINAL": 0, "DEGRADED": 1, "CRITICAL": 2, "INVALID": 3}


@dataclass(frozen=True)
class VibrationFaultEvent:
    """Time-windowed structural vibration anomaly injection."""

    start_s: float
    end_s: float
    magnitude: float = 7.0

    def __post_init__(self) -> None:
        if self.start_s < 0.0:
            raise ValueError("Vibration fault start_s must be non-negative")
        if self.end_s <= self.start_s:
            raise ValueError("Vibration fault end_s must be greater than start_s")

    def active(self, time_s: float) -> bool:
        return self.start_s <= time_s < self.end_s


@dataclass(frozen=True)
class ScenarioDefinition:
    """One reproducible sensor/health scenario definition."""

    name: str
    description: str
    duration_s: float = 10.0
    dt_s: float = 0.02
    seed: int = 20261217
    faults: tuple[FaultEvent, ...] = ()
    actuator_faults: tuple[ActuatorFaultEvent, ...] = ()
    vibration_faults: tuple[VibrationFaultEvent, ...] = ()
    operator_confirmed: bool = True
    site_id: str = "RELIEF-ALPHA"
    actuator_step_s: float = 2.0
    actuator_low_rad: float = -0.10
    actuator_high_rad: float = 0.10

    def __post_init__(self) -> None:
        if self.duration_s <= 0.0 or self.dt_s <= 0.0 or self.dt_s > self.duration_s:
            raise ValueError("Scenario duration and dt must be positive and dt <= duration")
        if self.actuator_step_s < 0.0:
            raise ValueError("actuator_step_s must be non-negative")
        FaultSchedule(self.faults)
        for event in self.actuator_faults:
            if not (0.0 <= event.start_s < event.end_s):
                raise ValueError("Actuator fault window must be within non-negative time")
        for vibration_event in self.vibration_faults:
            if not (0.0 <= vibration_event.start_s < vibration_event.end_s):
                raise ValueError("Vibration fault window must be within non-negative time")


@dataclass
class ScenarioResult:
    """Time-series and summary outputs from one P4 scenario run."""

    definition: ScenarioDefinition
    time_s: NDArray[np.float64]
    health_overall: list[str]
    payload_health: list[str]
    health_active_faults: list[tuple[str, ...]]
    sensor_valid_history: dict[str, list[bool]]
    gnss_distance_m: NDArray[np.float64]
    dropzone_friendly: NDArray[np.bool_]
    dropzone_confidence: NDArray[np.float64]
    payload_inhibit_flags: list[tuple[str, ...]]
    actuator_command_rad: NDArray[np.float64]
    actuator_feedback_rad: NDArray[np.float64]
    actuator_current_a: NDArray[np.float64]
    actuator_faults_by_step: list[tuple[str, ...]]
    vibration_rms_mps2: NDArray[np.float64]
    structural_faults_by_step: list[tuple[str, ...]]
    events: list[dict[str, object]]
    final_health: HealthReport
    final_dropzone: DropZoneCueResult
    final_payload: PayloadStatus
    worst_health: str
    recovered_to_nominal_s: float | None
    sensor_first_invalid_s: dict[str, float | None]
    sensor_last_invalid_s: dict[str, float | None]
    sensor_invalid_steps: dict[str, int]
    min_dropzone_confidence: float
    dropzone_friendly_steps: int
    final_friendly: bool
    max_actuator_current_a: float
    max_actuator_tracking_error_rad: float
    max_vibration_rms_mps2: float
    actuator_faults_seen: tuple[str, ...]
    structural_faults_seen: tuple[str, ...]
    payload_inhibit_seen: tuple[str, ...]
    payload_health_seen: tuple[str, ...]


def _active_actuator_event(
    events: Sequence[ActuatorFaultEvent], time_s: float
) -> ActuatorFaultEvent | None:
    for event in events:
        if event.active(time_s):
            return event
    return None


def _active_vibration_event(
    events: Sequence[VibrationFaultEvent], time_s: float
) -> VibrationFaultEvent | None:
    for event in events:
        if event.active(time_s):
            return event
    return None


def _fault_id(event: FaultEvent) -> str:
    return event.fault_id or f"{event.sensor}-{event.kind.value}-{event.start_s:.2f}"


def run_scenario(definition: ScenarioDefinition) -> ScenarioResult:
    """Execute one deterministic scenario at 50 Hz default rate."""

    dt = definition.dt_s
    steps = round(definition.duration_s / dt) + 1
    time_values = [index * dt for index in range(steps)]
    sensors = default_sensors(definition.seed)
    validators = {name: SensorValidator(spec) for name, spec in DEFAULT_SENSOR_SPECS.items()}
    schedule = FaultSchedule(definition.faults)
    health_monitor = HealthMonitor(DEFAULT_SENSOR_SPECS, recovery_samples=3)
    dropzone_config = DropZoneSensorConfig()
    dropzone_verifier = FriendlyZoneSensorVerifier(dropzone_config)
    payload_monitor = PayloadMonitor()
    actuator_config = ActuatorConfig()
    actuator = ActuatorModel(actuator_config, initial_position_rad=definition.actuator_low_rad)
    actuator_monitor = ActuatorHealthMonitor(actuator_config)
    structural_monitor = StructuralHealthMonitor()
    vibration_rng = np.random.default_rng(definition.seed + 9001)

    health_states: list[str] = []
    payload_health: list[str] = []
    health_active_faults: list[tuple[str, ...]] = []
    sensor_valid_history: dict[str, list[bool]] = {name: [] for name in sensors}
    gnss_distance_values: list[float] = []
    dropzone_friendly_values: list[bool] = []
    dropzone_confidence_values: list[float] = []
    payload_inhibit_values: list[tuple[str, ...]] = []
    actuator_command_values: list[float] = []
    actuator_feedback_values: list[float] = []
    actuator_current_values: list[float] = []
    actuator_faults_by_step: list[tuple[str, ...]] = []
    vibration_values: list[float] = []
    structural_faults_by_step: list[tuple[str, ...]] = []
    events: list[dict[str, object]] = []

    active_sensor_prev: dict[str, FaultEvent | None] = {name: None for name in sensors}
    active_actuator_prev: ActuatorFaultEvent | None = None
    active_vibration_prev: VibrationFaultEvent | None = None
    previous_overall: str | None = None
    previous_friendly: bool | None = None
    previous_payload_flags: tuple[str, ...] | None = None
    previous_payload_health: str | None = None

    last_report: HealthReport | None = None
    last_dropzone: DropZoneCueResult | None = None
    last_payload: PayloadStatus | None = None

    for index, time_s in enumerate(time_values):
        statuses: dict[str, SensorStatus] = {}
        raw_readings: dict[str, SensorReading | None] = {}
        for name, model in sensors.items():
            active_fault = schedule.active_fault(name, time_s)
            previous_fault = active_sensor_prev[name]
            if active_fault != previous_fault:
                if previous_fault is not None:
                    events.append(
                        {
                            "time_s": round(time_s, 6),
                            "type": "fault_injection_ended",
                            "sensor": name,
                            "kind": previous_fault.kind.value,
                            "fault_id": _fault_id(previous_fault),
                        }
                    )
                if active_fault is not None:
                    events.append(
                        {
                            "time_s": round(time_s, 6),
                            "type": "fault_injection_started",
                            "sensor": name,
                            "kind": active_fault.kind.value,
                            "magnitude": float(active_fault.magnitude),
                            "text_value": active_fault.text_value,
                            "fault_id": _fault_id(active_fault),
                        }
                    )
                active_sensor_prev[name] = active_fault
            reading = model.sample(time_s, active_fault)
            raw_readings[name] = reading
            status = validators[name].validate(reading, time_s)
            statuses[name] = status
            sensor_valid_history[name].append(status.valid)

        gnss_reading = raw_readings.get("gnss")
        gnss_distance = float("nan")
        if gnss_reading is not None:
            raw_lat = gnss_reading.values.get("lat_deg")
            raw_lon = gnss_reading.values.get("lon_deg")
            if (
                isinstance(raw_lat, (int, float))
                and isinstance(raw_lon, (int, float))
                and math.isfinite(float(raw_lat))
                and math.isfinite(float(raw_lon))
            ):
                gnss_distance = latlon_horizontal_distance_m(
                    dropzone_config.site_lat_deg,
                    dropzone_config.site_lon_deg,
                    float(raw_lat),
                    float(raw_lon),
                )
        gnss_distance_values.append(gnss_distance)

        command = (
            definition.actuator_low_rad
            if time_s < definition.actuator_step_s
            else definition.actuator_high_rad
        )
        active_actuator = _active_actuator_event(definition.actuator_faults, time_s)
        if active_actuator != active_actuator_prev:
            if active_actuator_prev is not None:
                events.append(
                    {
                        "time_s": round(time_s, 6),
                        "type": "actuator_fault_ended",
                        "kind": active_actuator_prev.kind.value,
                    }
                )
            if active_actuator is not None:
                events.append(
                    {
                        "time_s": round(time_s, 6),
                        "type": "actuator_fault_started",
                        "kind": active_actuator.kind.value,
                        "magnitude": float(active_actuator.magnitude),
                    }
                )
            active_actuator_prev = active_actuator
        telemetry = actuator.step(
            command,
            dt,
            active_actuator.to_fault() if active_actuator is not None else None,
            time_s=time_s,
        )
        actuator_faults = actuator_monitor.update(telemetry)
        actuator_command_values.append(telemetry.command_rad)
        actuator_feedback_values.append(telemetry.feedback_position_rad)
        actuator_current_values.append(telemetry.current_a)
        actuator_faults_by_step.append(actuator_faults)

        active_vibration = _active_vibration_event(definition.vibration_faults, time_s)
        if active_vibration != active_vibration_prev:
            if active_vibration_prev is not None:
                events.append(
                    {
                        "time_s": round(time_s, 6),
                        "type": "vibration_fault_ended",
                        "magnitude": float(active_vibration_prev.magnitude),
                    }
                )
            if active_vibration is not None:
                events.append(
                    {
                        "time_s": round(time_s, 6),
                        "type": "vibration_fault_started",
                        "magnitude": float(active_vibration.magnitude),
                    }
                )
            active_vibration_prev = active_vibration
        vibration = 0.45 + float(vibration_rng.normal(0.0, 0.04))
        if active_vibration is not None:
            vibration += active_vibration.magnitude
        structural_faults = structural_monitor.update(vibration)
        vibration_values.append(vibration)
        structural_faults_by_step.append(structural_faults)

        dropzone = dropzone_verifier.verify(
            definition.site_id,
            statuses["gnss"],
            statuses["camera"],
            statuses["lidar"],
            definition.operator_confirmed,
        )
        dropzone_friendly_values.append(dropzone.friendly)
        dropzone_confidence_values.append(dropzone.friendly_confidence)
        if index == 0 or dropzone.friendly != previous_friendly:
            events.append(
                {
                    "time_s": round(time_s, 6),
                    "type": "dropzone_status",
                    "friendly": dropzone.friendly,
                    "confidence": round(dropzone.friendly_confidence, 6),
                    "reasons": list(dropzone.reasons),
                }
            )
            previous_friendly = dropzone.friendly

        payload = payload_monitor.evaluate(statuses["payload"])
        payload_flags = payload.release_inhibit_flags
        payload_inhibit_values.append(payload_flags)
        payload_health.append(payload.health)
        if index == 0 or payload_flags != previous_payload_flags:
            events.append(
                {
                    "time_s": round(time_s, 6),
                    "type": "payload_inhibit_changed",
                    "health": payload.health,
                    "flags": list(payload_flags),
                }
            )
            previous_payload_flags = payload_flags
        if index == 0 or payload.health != previous_payload_health:
            events.append(
                {
                    "time_s": round(time_s, 6),
                    "type": "payload_health_changed",
                    "health": payload.health,
                }
            )
            previous_payload_health = payload.health

        report = health_monitor.update(
            statuses,
            actuator_faults=actuator_faults,
            structural_faults=structural_faults,
            payload_faults=payload.health_faults,
        )
        health_states.append(report.overall)
        health_active_faults.append(report.active_faults)
        if report.new_faults:
            events.append(
                {
                    "time_s": round(time_s, 6),
                    "type": "health_fault_raised",
                    "faults": list(report.new_faults),
                    "overall": report.overall,
                }
            )
        if report.cleared_faults:
            events.append(
                {
                    "time_s": round(time_s, 6),
                    "type": "health_fault_cleared",
                    "faults": list(report.cleared_faults),
                    "overall": report.overall,
                }
            )
        if report.overall != previous_overall:
            events.append(
                {
                    "time_s": round(time_s, 6),
                    "type": "health_status_changed",
                    "overall": report.overall,
                    "degraded_modes": list(report.degraded_modes),
                }
            )
            previous_overall = report.overall

        last_report = report
        last_dropzone = dropzone
        last_payload = payload

    if last_report is None or last_dropzone is None or last_payload is None:
        raise RuntimeError("Scenario produced no steps")

    time_array = np.asarray(time_values, dtype=np.float64)
    worst_rank = max(HEALTH_RANK[state] for state in health_states)
    worst_health = next(state for state, rank in HEALTH_RANK.items() if rank == worst_rank)

    recovered_to_nominal_s: float | None = None
    non_nominal_indices = [idx for idx, state in enumerate(health_states) if state != "NOMINAL"]
    if non_nominal_indices and health_states[-1] == "NOMINAL":
        last_bad = non_nominal_indices[-1]
        if last_bad + 1 < len(health_states):
            recovered_to_nominal_s = float(time_array[last_bad + 1])

    sensor_first_invalid_s: dict[str, float | None] = {}
    sensor_last_invalid_s: dict[str, float | None] = {}
    sensor_invalid_steps: dict[str, int] = {}
    for name, history in sensor_valid_history.items():
        invalid_indices = [idx for idx, valid in enumerate(history) if not valid]
        sensor_invalid_steps[name] = len(invalid_indices)
        sensor_first_invalid_s[name] = (
            float(time_array[invalid_indices[0]]) if invalid_indices else None
        )
        sensor_last_invalid_s[name] = (
            float(time_array[invalid_indices[-1]]) if invalid_indices else None
        )

    command_array = np.asarray(actuator_command_values, dtype=np.float64)
    feedback_array = np.asarray(actuator_feedback_values, dtype=np.float64)
    tracking_error = np.abs(feedback_array - command_array)
    actuator_faults_seen = tuple(
        sorted({fault for step_faults in actuator_faults_by_step for fault in step_faults})
    )
    structural_faults_seen = tuple(
        sorted({fault for step_faults in structural_faults_by_step for fault in step_faults})
    )
    payload_inhibit_seen = tuple(
        sorted({flag for flags in payload_inhibit_values for flag in flags})
    )

    return ScenarioResult(
        definition=definition,
        time_s=time_array,
        health_overall=health_states,
        payload_health=payload_health,
        health_active_faults=health_active_faults,
        sensor_valid_history=sensor_valid_history,
        gnss_distance_m=np.asarray(gnss_distance_values, dtype=np.float64),
        dropzone_friendly=np.asarray(dropzone_friendly_values, dtype=np.bool_),
        dropzone_confidence=np.asarray(dropzone_confidence_values, dtype=np.float64),
        payload_inhibit_flags=payload_inhibit_values,
        actuator_command_rad=command_array,
        actuator_feedback_rad=feedback_array,
        actuator_current_a=np.asarray(actuator_current_values, dtype=np.float64),
        actuator_faults_by_step=actuator_faults_by_step,
        vibration_rms_mps2=np.asarray(vibration_values, dtype=np.float64),
        structural_faults_by_step=structural_faults_by_step,
        events=events,
        final_health=last_report,
        final_dropzone=last_dropzone,
        final_payload=last_payload,
        worst_health=worst_health,
        recovered_to_nominal_s=recovered_to_nominal_s,
        sensor_first_invalid_s=sensor_first_invalid_s,
        sensor_last_invalid_s=sensor_last_invalid_s,
        sensor_invalid_steps=sensor_invalid_steps,
        min_dropzone_confidence=float(np.min(dropzone_confidence_values)),
        dropzone_friendly_steps=int(np.sum(dropzone_friendly_values)),
        final_friendly=bool(dropzone_friendly_values[-1]),
        max_actuator_current_a=float(np.max(actuator_current_values)),
        max_actuator_tracking_error_rad=float(np.max(tracking_error)),
        max_vibration_rms_mps2=float(np.max(vibration_values)),
        actuator_faults_seen=actuator_faults_seen,
        structural_faults_seen=structural_faults_seen,
        payload_inhibit_seen=payload_inhibit_seen,
        payload_health_seen=tuple(sorted(set(payload_health))),
    )


def build_scenario_catalogue() -> tuple[ScenarioDefinition, ...]:
    """Return the deterministic P4 fault/scenario matrix."""

    return (
        ScenarioDefinition(
            name="nominal_mission",
            description="Nominal 10-sensor suite, friendly zone cues, and cargo lock",
        ),
        ScenarioDefinition(
            name="imu_dropout",
            description="IMU packet dropout 3.0-4.5 s",
            faults=(FaultEvent("imu", FaultKind.DROPOUT, 3.0, 4.5, fault_id="IMU-DROP-1"),),
        ),
        ScenarioDefinition(
            name="gnss_spoof_jump",
            description="GNSS/RTK spoof jump of 80 m 3.0-5.0 s",
            faults=(
                FaultEvent(
                    "gnss",
                    FaultKind.SPOOF,
                    3.0,
                    5.0,
                    magnitude=80.0,
                    fault_id="GNSS-SPOOF-1",
                ),
            ),
        ),
        ScenarioDefinition(
            name="gnss_dropout",
            description="GNSS/RTK dropout 3.0-5.0 s",
            faults=(FaultEvent("gnss", FaultKind.DROPOUT, 3.0, 5.0, fault_id="GNSS-DROP-1"),),
        ),
        ScenarioDefinition(
            name="gnss_rtk_degraded",
            description="GNSS valid but RTK fix degrades to FLOAT 3.0-5.0 s",
            faults=(
                FaultEvent(
                    "gnss",
                    FaultKind.RTK_DEGRADED,
                    3.0,
                    5.0,
                    text_value="FLOAT",
                    fault_id="GNSS-RTK-1",
                ),
            ),
        ),
        ScenarioDefinition(
            name="baro_stuck_pitot_blocked",
            description="Barometer and pitot frozen 2.0-4.5 s (air-data fault)",
            faults=(
                FaultEvent("baro", FaultKind.STUCK, 2.0, 4.5, fault_id="BARO-STUCK-1"),
                FaultEvent("pitot", FaultKind.STUCK, 2.0, 4.5, fault_id="PITOT-STUCK-1"),
            ),
        ),
        ScenarioDefinition(
            name="mag_interference",
            description="Magnetometer interference of 200 uT 2.0-4.0 s",
            faults=(
                FaultEvent(
                    "mag",
                    FaultKind.INTERFERENCE,
                    2.0,
                    4.0,
                    magnitude=200.0,
                    fault_id="MAG-INT-1",
                ),
            ),
        ),
        ScenarioDefinition(
            name="camera_low_light",
            description="Camera fiducial quality degrades to 0.35 2.0-6.0 s",
            faults=(
                FaultEvent(
                    "camera",
                    FaultKind.LOW_QUALITY,
                    2.0,
                    6.0,
                    magnitude=0.35,
                    fault_id="CAM-QUAL-1",
                ),
            ),
        ),
        ScenarioDefinition(
            name="camera_wrong_marker_dropout",
            description="Wrong fiducial 2.0-3.5 s then camera dropout 4.0-5.5 s",
            faults=(
                FaultEvent(
                    "camera",
                    FaultKind.WRONG_MARKER,
                    2.0,
                    3.5,
                    text_value="FIDUCIAL-99",
                    fault_id="CAM-MARKER-1",
                ),
                FaultEvent("camera", FaultKind.DROPOUT, 4.0, 5.5, fault_id="CAM-DROP-1"),
            ),
        ),
        ScenarioDefinition(
            name="lidar_occupied_dropout",
            description="Drop area occupied 2.0-4.0 s then LiDAR dropout 4.5-6.0 s",
            faults=(
                FaultEvent("lidar", FaultKind.OCCUPIED, 2.0, 4.0, fault_id="LIDAR-OCC-1"),
                FaultEvent("lidar", FaultKind.DROPOUT, 4.5, 6.0, fault_id="LIDAR-DROP-1"),
            ),
        ),
        ScenarioDefinition(
            name="operator_not_confirmed",
            description="All sensors nominal but operator zone confirmation absent",
            operator_confirmed=False,
        ),
        ScenarioDefinition(
            name="wrong_site_id",
            description="Pre-briefed site ID mismatch (RELIEF-CHARLIE)",
            site_id="RELIEF-CHARLIE",
        ),
        ScenarioDefinition(
            name="cargo_lock_fault",
            description="Cargo lock/latch reports FAULT 2.0-5.0 s",
            faults=(
                FaultEvent("payload", FaultKind.LOCK_FAULT, 2.0, 5.0, fault_id="CARGO-LOCK-1"),
            ),
        ),
        ScenarioDefinition(
            name="cargo_actuator_fault",
            description="Cargo release-actuator feedback reports FAULT 2.0-5.0 s",
            faults=(
                FaultEvent(
                    "payload",
                    FaultKind.ACTUATOR_FAULT,
                    2.0,
                    5.0,
                    fault_id="CARGO-ACT-1",
                ),
            ),
        ),
        ScenarioDefinition(
            name="cargo_mass_cg_limits",
            description="Cargo mass 30 kg 2.0-4.0 s then CG offset 0.40 m 4.5-6.0 s",
            faults=(
                FaultEvent(
                    "payload",
                    FaultKind.MASS_OUT_OF_LIMITS,
                    2.0,
                    4.0,
                    magnitude=30.0,
                    fault_id="CARGO-MASS-1",
                ),
                FaultEvent(
                    "payload",
                    FaultKind.CG_OUT_OF_LIMITS,
                    4.5,
                    6.0,
                    magnitude=0.40,
                    fault_id="CARGO-CG-1",
                ),
            ),
        ),
        ScenarioDefinition(
            name="payload_quality_low",
            description="Civil payload data quality degrades to 0.30 2.0-5.0 s",
            faults=(
                FaultEvent(
                    "payload",
                    FaultKind.LOW_QUALITY,
                    2.0,
                    5.0,
                    magnitude=0.30,
                    fault_id="PAYLOAD-QUAL-1",
                ),
            ),
        ),
        ScenarioDefinition(
            name="actuator_jam",
            description="Elevator actuator jam/overcurrent 3.0-5.0 s",
            actuator_faults=(ActuatorFaultEvent(ActuatorFaultKind.JAM, 3.0, 5.0),),
        ),
        ScenarioDefinition(
            name="actuator_saturation",
            description="Elevator actuator forced to +limit (internal saturation) 3.0-5.0 s",
            actuator_faults=(
                ActuatorFaultEvent(ActuatorFaultKind.SATURATION, 3.0, 5.0, magnitude=1.0),
            ),
        ),
        ScenarioDefinition(
            name="actuator_feedback_mismatch",
            description="Elevator feedback bias of +0.08 rad 3.0-5.0 s",
            actuator_faults=(
                ActuatorFaultEvent(ActuatorFaultKind.FEEDBACK_MISMATCH, 3.0, 5.0, magnitude=0.08),
            ),
        ),
        ScenarioDefinition(
            name="actuator_slow_response",
            description="Elevator response slows 10x during command step 2.0-4.5 s",
            actuator_faults=(ActuatorFaultEvent(ActuatorFaultKind.SLOW, 2.0, 4.5, magnitude=9.0),),
        ),
        ScenarioDefinition(
            name="structural_vibration_high",
            description="Airframe vibration anomaly 7.5 m/s2 RMS 3.0-5.0 s",
            vibration_faults=(VibrationFaultEvent(3.0, 5.0, magnitude=7.5),),
        ),
    )
