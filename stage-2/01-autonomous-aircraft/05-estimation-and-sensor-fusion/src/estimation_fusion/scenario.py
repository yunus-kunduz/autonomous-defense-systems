"""Deterministic P5 sensor-fusion scenarios, metrics, and Monte Carlo campaign."""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from typing import Literal

import numpy as np
from sensor_health import DropZoneCueResult, HealthReport

from .filters import (
    EstimatorMode,
    FilterMetrics,
    NavigationEKF,
    NavigationFilter,
    NavigationUKF,
    ParticleFilter,
    UpdateResult,
)
from .models import (
    STATE_DIM,
    FloatArray,
    Measurement,
    MeasurementKind,
    ProcessNoiseConfig,
    SensorNoiseConfig,
    initial_covariance,
    initial_state,
    positive_definite,
    state_transition,
    wrap_angle,
    wrap_angle_array,
)

FilterKind = Literal["EKF", "UKF", "PF"]
FILTER_KINDS: tuple[FilterKind, ...] = ("EKF", "UKF", "PF")
HEALTH_SENSOR_FOR_KIND: dict[MeasurementKind, str] = {
    "gnss": "gnss",
    "baro": "baro",
    "airspeed": "pitot",
    "magnetometer": "mag",
}
FAULT_SENSORS = ("gnss", "baro", "airspeed", "magnetometer", "imu")


@dataclass(frozen=True)
class ScenarioFault:
    """One deterministic P5 measurement/input fault window [start_s, end_s)."""

    sensor: str
    kind: str
    start_s: float
    end_s: float
    magnitude: float = 0.0
    label: str = ""

    def __post_init__(self) -> None:
        if self.sensor not in FAULT_SENSORS:
            raise ValueError(f"Unknown scenario fault sensor: {self.sensor}")
        if self.kind not in {
            "DROPOUT",
            "BIAS",
            "SPOOF",
            "VELOCITY_OUTLIER",
            "INTERFERENCE",
            "ACCEL_BIAS",
        }:
            raise ValueError(f"Unknown scenario fault kind: {self.kind}")
        if self.start_s < 0.0 or self.end_s <= self.start_s:
            raise ValueError("Fault window must satisfy 0 <= start_s < end_s")

    def active(self, time_s: float) -> bool:
        return self.start_s <= time_s < self.end_s


@dataclass(frozen=True)
class ScenarioDefinition:
    """Configuration for one deterministic P5 simulation scenario."""

    name: str
    description: str
    duration_s: float = 20.0
    dt_s: float = 0.02
    seed: int = 20261217
    faults: tuple[ScenarioFault, ...] = ()
    sensor_config: SensorNoiseConfig = field(default_factory=SensorNoiseConfig)
    process_config: ProcessNoiseConfig = field(default_factory=ProcessNoiseConfig)
    n_particles: int = 600
    pf_roughening_scale: float = 0.2

    def __post_init__(self) -> None:
        if self.duration_s <= 0.0 or self.dt_s <= 0.0:
            raise ValueError("duration_s and dt_s must be positive")
        if self.seed < 0:
            raise ValueError("seed must be non-negative")
        if self.n_particles < 10:
            raise ValueError("n_particles must be at least 10")
        by_sensor: dict[str, list[ScenarioFault]] = {}
        for fault in self.faults:
            if fault.end_s > self.duration_s + 1e-9:
                raise ValueError(f"Fault {fault.label or fault.kind} exceeds scenario duration")
            previous = by_sensor.setdefault(fault.sensor, [])
            for existing in previous:
                if fault.start_s < existing.end_s and existing.start_s < fault.end_s:
                    raise ValueError(f"Overlapping P5 fault windows for sensor {fault.sensor}")
            previous.append(fault)

    def active_fault(self, sensor: str, time_s: float) -> ScenarioFault | None:
        for fault in self.faults:
            if fault.sensor == sensor and fault.active(time_s):
                return fault
        return None


@dataclass(frozen=True)
class ScenarioSummary:
    """Scalar metrics for one filter/scenario run."""

    scenario_name: str
    filter_name: str
    duration_s: float
    dt_s: float
    seed: int
    steps: int
    rmse_position_m: float
    rmse_velocity_mps: float
    rmse_heading_deg: float
    mean_nees: float
    median_nees: float
    max_nees: float
    mean_nis: float | None
    accepted_updates: int
    rejected_updates: int
    rejected_by_innovation: int
    invalid_measurements: int
    out_of_sequence_rejections: int
    gnss_accepted: int
    gnss_rejected: int
    max_position_uncertainty_m: float
    final_position_uncertainty_m: float
    max_confidence_index: float
    min_confidence_index: float
    final_confidence_index: float
    final_mode: str
    modes_seen: tuple[str, ...]
    nominal_steps: int
    degraded_gnss_steps: int
    dead_reckoning_steps: int
    invalid_steps: int
    final_position_error_m: float
    final_velocity_error_mps: float
    final_heading_error_deg: float


@dataclass(frozen=True)
class ScenarioResult:
    """Time histories and scalar metrics from one scenario/filter run."""

    definition: ScenarioDefinition
    filter_name: str
    time_s: FloatArray
    truth_states: FloatArray
    estimates: FloatArray
    covariance_traces: FloatArray
    covariance_diagonal: FloatArray
    position_uncertainty_m: FloatArray
    confidence_index: FloatArray
    nees: FloatArray
    modes: tuple[EstimatorMode, ...]
    covariance_final: FloatArray
    metrics: FilterMetrics
    nis_history: tuple[float, ...]
    update_outcomes: tuple[UpdateResult, ...]
    summary: ScenarioSummary

    @property
    def error_states(self) -> FloatArray:
        errors = self.estimates - self.truth_states
        errors[:, 6] = wrap_angle_array(errors[:, 6])
        return errors


@dataclass(frozen=True)
class MonteCarloSummary:
    """Aggregated metrics over seeded Monte Carlo runs."""

    scenario_name: str
    filter_kind: str
    seeds: tuple[int, ...]
    runs: int
    position_rmse_mean_m: float
    position_rmse_std_m: float
    velocity_rmse_mean_mps: float
    velocity_rmse_std_mps: float
    nees_mean: float
    nees_std: float
    nis_mean: float
    nis_std: float
    final_error_mean_m: float
    final_error_std_m: float
    max_uncertainty_mean_m: float
    rejection_rate_mean: float
    all_modes: tuple[str, ...]

    def as_dict(self) -> dict[str, object]:
        return {
            "scenario": self.scenario_name,
            "filter": self.filter_kind,
            "seeds": list(self.seeds),
            "runs": self.runs,
            "position_rmse_mean_m": round(self.position_rmse_mean_m, 6),
            "position_rmse_std_m": round(self.position_rmse_std_m, 6),
            "velocity_rmse_mean_mps": round(self.velocity_rmse_mean_mps, 6),
            "velocity_rmse_std_mps": round(self.velocity_rmse_std_mps, 6),
            "nees_mean": round(self.nees_mean, 6),
            "nees_std": round(self.nees_std, 6),
            "nis_mean": round(self.nis_mean, 6),
            "nis_std": round(self.nis_std, 6),
            "final_error_mean_m": round(self.final_error_mean_m, 6),
            "final_error_std_m": round(self.final_error_std_m, 6),
            "max_uncertainty_mean_m": round(self.max_uncertainty_mean_m, 6),
            "rejection_rate_mean": round(self.rejection_rate_mean, 6),
            "all_modes": list(self.all_modes),
        }


INITIAL_ERROR_OFFSET = np.array([6.0, -5.0, 4.0, -0.4, 0.3, -0.2, 0.04, -0.004], dtype=np.float64)


def initial_estimate() -> FloatArray:
    """Filter initial state: truth plus a deterministic modest initial error."""
    estimate: FloatArray = initial_state() + INITIAL_ERROR_OFFSET
    estimate[6] = wrap_angle(float(estimate[6]))
    return estimate


def truth_acceleration(time_s: float) -> FloatArray:
    """Smooth deterministic truth acceleration profile in NED [m/s^2]."""
    accel: FloatArray = np.array(
        [
            0.9 * math.sin(0.35 * time_s),
            0.7 * math.cos(0.27 * time_s),
            0.15 * math.sin(0.50 * time_s),
        ],
        dtype=np.float64,
    )
    return accel


def _nominal_measurement(
    kind: MeasurementKind,
    time_s: float,
    truth: FloatArray,
    rng: np.random.Generator,
    config: SensorNoiseConfig,
) -> Measurement:
    if kind == "gnss":
        pos_sigma = np.array(
            [
                config.gnss_horizontal_sigma_m,
                config.gnss_horizontal_sigma_m,
                config.gnss_vertical_sigma_m,
            ],
            dtype=np.float64,
        )
        pos = truth[:3] + np.asarray(rng.normal(0.0, pos_sigma), dtype=np.float64)
        vel_sigma = config.gnss_velocity_sigma_mps
        vel = truth[3:6] + np.asarray(rng.normal(0.0, vel_sigma, 3), dtype=np.float64)
        return Measurement("gnss", time_s, tuple(float(v) for v in (*pos, *vel)), True, "gnss")
    if kind == "baro":
        baro_noise = float(rng.normal(0.0, config.baro_sigma_m))
        return Measurement("baro", time_s, (-float(truth[2]) + baro_noise,), True, "baro")
    if kind == "airspeed":
        air_n = float(truth[3]) - config.wind_n_mps
        air_e = float(truth[4]) - config.wind_e_mps
        airspeed = math.hypot(air_n, air_e) + float(rng.normal(0.0, config.airspeed_sigma_mps))
        return Measurement("airspeed", time_s, (float(airspeed),), True, "pitot")
    mag_noise = float(rng.normal(0.0, config.magnetometer_sigma_rad))
    heading = wrap_angle(float(truth[6]) + config.magnetic_declination_rad + mag_noise)
    return Measurement("magnetometer", time_s, (heading,), True, "mag")


def _apply_measurement_fault(
    measurement: Measurement,
    fault: ScenarioFault | None,
) -> Measurement:
    if fault is None:
        return measurement
    if fault.kind == "DROPOUT":
        return replace(measurement, valid=False, source=f"{measurement.source}:DROPOUT")
    values = list(measurement.values)
    magnitude = fault.magnitude
    if fault.kind == "SPOOF" and measurement.kind == "gnss":
        values[0] += magnitude
        values[1] += 0.25 * magnitude
        values[2] += 0.10 * magnitude
        values[3] += magnitude / 4.0
        values[4] += magnitude / 8.0
        values[5] += magnitude / 20.0
    elif fault.kind == "VELOCITY_OUTLIER" and measurement.kind == "gnss":
        values[3] += magnitude
        values[4] -= 0.5 * magnitude
    elif fault.kind == "BIAS":
        values[0] += magnitude
    elif fault.kind == "INTERFERENCE" and measurement.kind == "magnetometer":
        values[0] = wrap_angle(values[0] + magnitude)
    return Measurement(
        measurement.kind,
        measurement.timestamp_s,
        tuple(float(v) for v in values),
        True,
        f"{measurement.source}:{fault.kind}",
    )


def measurement_is_healthy(measurement: Measurement, health_report: HealthReport) -> bool:
    """Consume P4 HealthReport flags at the P5 estimator boundary.

    This helper only *consumes* P4 validity/fault status; it never creates a
    release command or a second cargo-release path.
    """
    sensor = HEALTH_SENSOR_FOR_KIND[measurement.kind]
    if sensor in health_report.invalid_sensors:
        return False
    return sensor not in health_report.sensor_faults


def dropzone_status_from_p4(result: DropZoneCueResult) -> dict[str, object]:
    """Forward P4 friendly-zone status as read-only evidence for telemetry."""
    return {
        "friendly": result.friendly,
        "confidence": round(result.friendly_confidence, 6),
        "marker_quality": None
        if result.marker_quality is None
        else round(result.marker_quality, 6),
        "occupancy_quality": None
        if result.occupancy_quality is None
        else round(result.occupancy_quality, 6),
        "reasons": list(result.reasons),
    }


def _build_filter(definition: ScenarioDefinition, filter_kind: FilterKind) -> NavigationFilter:
    initial = initial_estimate()
    covariance = initial_covariance()
    if filter_kind == "EKF":
        return NavigationEKF(
            definition.process_config,
            definition.sensor_config,
            initial,
            covariance,
        )
    if filter_kind == "UKF":
        return NavigationUKF(
            definition.process_config,
            definition.sensor_config,
            initial,
            covariance,
        )
    if filter_kind == "PF":
        return ParticleFilter(
            definition.process_config,
            definition.sensor_config,
            initial,
            covariance,
            n_particles=definition.n_particles,
            seed=definition.seed + 1000,
            roughening_scale=definition.pf_roughening_scale,
        )
    raise ValueError(f"Unknown filter kind: {filter_kind}")


def _nees_at(truth: FloatArray, filter_state: FloatArray, covariance: FloatArray) -> float:
    if not positive_definite(covariance):
        return math.nan
    error = truth - filter_state
    error[6] = wrap_angle(float(error[6]))
    try:
        solved = np.asarray(np.linalg.solve(covariance, error), dtype=np.float64)
    except np.linalg.LinAlgError:
        return math.nan
    value = float(error @ solved) / float(STATE_DIM)
    return value if math.isfinite(value) else math.nan


def _measurement_schedule(step: int) -> tuple[MeasurementKind, ...]:
    kinds: list[MeasurementKind] = []
    if step % 10 == 0:
        kinds.append("gnss")
    if step % 5 == 0:
        kinds.extend(("baro", "airspeed", "magnetometer"))
    return tuple(kinds)


def _summarise_result(
    definition: ScenarioDefinition,
    filter_kind: str,
    truth_states: FloatArray,
    estimates: FloatArray,
    modes: tuple[EstimatorMode, ...],
    uncertainty: FloatArray,
    confidence: FloatArray,
    nees: FloatArray,
    metrics: FilterMetrics,
) -> ScenarioSummary:
    errors = estimates - truth_states
    heading_errors = wrap_angle_array(errors[:, 6])
    position_errors = errors[:, :3]
    velocity_errors = errors[:, 3:6]
    rmse_position = math.sqrt(float(np.mean(np.sum(position_errors**2, axis=1))))
    rmse_velocity = math.sqrt(float(np.mean(np.sum(velocity_errors**2, axis=1))))
    rmse_heading_deg = math.degrees(math.sqrt(float(np.mean(heading_errors**2))))
    finite_nees = nees[np.isfinite(nees)]
    mean_nees = float(np.mean(finite_nees)) if finite_nees.size else math.nan
    median_nees = float(np.median(finite_nees)) if finite_nees.size else math.nan
    max_nees = float(np.max(finite_nees)) if finite_nees.size else math.nan
    mode_values = [mode.value for mode in modes]
    final_error = float(np.linalg.norm(position_errors[-1]))
    final_velocity_error = float(np.linalg.norm(velocity_errors[-1]))
    final_heading_error_deg = abs(math.degrees(float(heading_errors[-1])))
    return ScenarioSummary(
        scenario_name=definition.name,
        filter_name=filter_kind,
        duration_s=definition.duration_s,
        dt_s=definition.dt_s,
        seed=definition.seed,
        steps=int(truth_states.shape[0]),
        rmse_position_m=rmse_position,
        rmse_velocity_mps=rmse_velocity,
        rmse_heading_deg=rmse_heading_deg,
        mean_nees=mean_nees,
        median_nees=median_nees,
        max_nees=max_nees,
        mean_nis=metrics.mean_nis,
        accepted_updates=metrics.accepted_updates,
        rejected_updates=metrics.rejected_updates,
        rejected_by_innovation=metrics.rejected_by_innovation,
        invalid_measurements=metrics.invalid_measurements,
        out_of_sequence_rejections=metrics.out_of_sequence_rejections,
        gnss_accepted=metrics.gnss_accepted,
        gnss_rejected=metrics.gnss_rejected,
        max_position_uncertainty_m=float(np.max(uncertainty)),
        final_position_uncertainty_m=float(uncertainty[-1]),
        max_confidence_index=float(np.max(confidence)),
        min_confidence_index=float(np.min(confidence)),
        final_confidence_index=float(confidence[-1]),
        final_mode=mode_values[-1],
        modes_seen=tuple(dict.fromkeys(mode_values)),
        nominal_steps=mode_values.count(EstimatorMode.NOMINAL.value),
        degraded_gnss_steps=mode_values.count(EstimatorMode.DEGRADED_GNSS.value),
        dead_reckoning_steps=mode_values.count(EstimatorMode.DEAD_RECKONING.value),
        invalid_steps=mode_values.count(EstimatorMode.INVALID.value),
        final_position_error_m=final_error,
        final_velocity_error_mps=final_velocity_error,
        final_heading_error_deg=final_heading_error_deg,
    )


def run_scenario(
    definition: ScenarioDefinition,
    filter_kind: FilterKind = "EKF",
    health_report: HealthReport | None = None,
) -> ScenarioResult:
    """Run one deterministic scenario/filter pair and return full time history."""
    if filter_kind not in FILTER_KINDS:
        raise ValueError(f"Unknown filter kind: {filter_kind}")
    rng = np.random.default_rng(definition.seed)
    nav_filter = _build_filter(definition, filter_kind)
    truth = initial_state()
    steps = round(definition.duration_s / definition.dt_s)
    time_s = np.zeros(steps, dtype=np.float64)
    truth_states = np.zeros((steps, STATE_DIM), dtype=np.float64)
    estimates = np.zeros((steps, STATE_DIM), dtype=np.float64)
    covariance_traces = np.zeros(steps, dtype=np.float64)
    covariance_diagonal = np.zeros((steps, STATE_DIM), dtype=np.float64)
    uncertainty = np.zeros(steps, dtype=np.float64)
    confidence = np.zeros(steps, dtype=np.float64)
    nees = np.zeros(steps, dtype=np.float64)
    modes: list[EstimatorMode] = []
    nis_history: list[float] = []
    outcomes: list[UpdateResult] = []
    for step in range(steps):
        time_now = step * definition.dt_s
        time_s[step] = time_now
        scheduled = _measurement_schedule(step)
        for kind in scheduled:
            measurement = _nominal_measurement(kind, time_now, truth, rng, definition.sensor_config)
            fault = definition.active_fault(kind, time_now)
            measurement = _apply_measurement_fault(measurement, fault)
            if health_report is not None and not measurement_is_healthy(measurement, health_report):
                measurement = replace(measurement, valid=False, source="p4_health_inhibit")
            outcome = nav_filter.update(measurement)
            outcomes.append(outcome)
            if outcome.accepted:
                nis_history.append(outcome.nis)
        truth_states[step] = truth
        estimates[step] = nav_filter.state
        covariance_traces[step] = float(np.trace(nav_filter.covariance))
        covariance_diagonal[step] = np.diag(nav_filter.covariance)
        uncertainty[step] = nav_filter.uncertainty_m
        confidence[step] = nav_filter.confidence_index
        nees[step] = _nees_at(truth, nav_filter.state, nav_filter.covariance)
        modes.append(nav_filter.mode())
        if step + 1 < steps:
            accel_true = truth_acceleration(time_now)
            accel_meas = accel_true + np.asarray(
                rng.normal(
                    0.0,
                    definition.process_config.accel_sigma_mps2,
                    3,
                ),
                dtype=np.float64,
            )
            imu_fault = definition.active_fault("imu", time_now)
            if imu_fault is not None and imu_fault.kind == "ACCEL_BIAS":
                accel_meas[0] += imu_fault.magnitude
            nav_filter.predict(accel_meas, definition.dt_s)
            truth = state_transition(truth, accel_true, definition.dt_s)
    modes_tuple = tuple(modes)
    summary = _summarise_result(
        definition,
        filter_kind,
        truth_states,
        estimates,
        modes_tuple,
        uncertainty,
        confidence,
        nees,
        nav_filter.metrics,
    )
    return ScenarioResult(
        definition=definition,
        filter_name=filter_kind,
        time_s=time_s,
        truth_states=truth_states,
        estimates=estimates,
        covariance_traces=covariance_traces,
        covariance_diagonal=covariance_diagonal,
        position_uncertainty_m=uncertainty,
        confidence_index=confidence,
        nees=nees,
        modes=modes_tuple,
        covariance_final=nav_filter.covariance.copy(),
        metrics=nav_filter.metrics,
        nis_history=tuple(nis_history),
        update_outcomes=tuple(outcomes),
        summary=summary,
    )


def build_scenario_catalogue() -> tuple[ScenarioDefinition, ...]:
    """Return the deterministic P5 scenario matrix."""
    return (
        ScenarioDefinition(
            "nominal",
            "All sensors valid; nominal seeded noise and gentle manoeuvre.",
        ),
        ScenarioDefinition(
            "gnss_denied",
            "GNSS validity lost from 5 to 15 s; baro/airspeed/heading + dead reckoning.",
            faults=(ScenarioFault("gnss", "DROPOUT", 5.0, 15.0, label="gnss_denied"),),
        ),
        ScenarioDefinition(
            "gnss_spoof",
            "GNSS spoof jump (~84 m) from 6 to 10 s with valid flag still true.",
            faults=(ScenarioFault("gnss", "SPOOF", 6.0, 10.0, 80.0, "gnss_spoof"),),
        ),
        ScenarioDefinition(
            "gnss_velocity_outlier",
            "GNSS velocity outlier (+60/-30 m/s) from 8 to 9 s; gate must reject.",
            faults=(ScenarioFault("gnss", "VELOCITY_OUTLIER", 8.0, 9.0, 60.0, "gnss_vel_outlier"),),
        ),
        ScenarioDefinition(
            "gnss_short_dropout",
            "Short GNSS dropout from 6 to 8 s followed by recovery.",
            faults=(ScenarioFault("gnss", "DROPOUT", 6.0, 8.0, label="gnss_short_dropout"),),
        ),
        ScenarioDefinition(
            "baro_bias",
            "Barometric altitude bias +25 m from 5 to 12 s; gate must reject.",
            faults=(ScenarioFault("baro", "BIAS", 5.0, 12.0, 25.0, "baro_bias"),),
        ),
        ScenarioDefinition(
            "airspeed_bias",
            "Airspeed/pitot bias +8 m/s from 5 to 10 s; gate must reject.",
            faults=(ScenarioFault("airspeed", "BIAS", 5.0, 10.0, 8.0, "airspeed_bias"),),
        ),
        ScenarioDefinition(
            "mag_interference",
            "Magnetometer heading interference +1.2 rad from 5 to 9 s; gate must reject.",
            faults=(
                ScenarioFault("magnetometer", "INTERFERENCE", 5.0, 9.0, 1.2, "mag_interference"),
            ),
        ),
        ScenarioDefinition(
            "high_noise",
            "All sensors valid but GNSS/air-data noise elevated.",
            sensor_config=SensorNoiseConfig(
                gnss_horizontal_sigma_m=6.0,
                gnss_vertical_sigma_m=8.0,
                gnss_velocity_sigma_mps=0.8,
                baro_sigma_m=1.5,
                airspeed_sigma_mps=2.0,
                magnetometer_sigma_rad=0.08,
            ),
        ),
        ScenarioDefinition(
            "imu_accel_bias",
            "Unmodelled north acceleration bias +0.6 m/s^2 from 5 to 15 s.",
            faults=(ScenarioFault("imu", "ACCEL_BIAS", 5.0, 15.0, 0.6, "imu_accel_bias"),),
        ),
    )


def scenario_by_name(name: str) -> ScenarioDefinition:
    for definition in build_scenario_catalogue():
        if definition.name == name:
            return definition
    raise KeyError(f"Unknown P5 scenario: {name}")


def run_monte_carlo(
    definition: ScenarioDefinition,
    filter_kind: FilterKind,
    seeds: tuple[int, ...],
) -> MonteCarloSummary:
    """Run seeded Monte Carlo seeds and aggregate consistency/error metrics."""
    if not seeds:
        raise ValueError("At least one Monte Carlo seed is required")
    summaries: list[ScenarioSummary] = []
    for seed in seeds:
        result = run_scenario(replace(definition, seed=seed), filter_kind)
        summaries.append(result.summary)
    position_rmse = np.array([item.rmse_position_m for item in summaries], dtype=np.float64)
    velocity_rmse = np.array([item.rmse_velocity_mps for item in summaries], dtype=np.float64)
    nees_values = np.array([item.mean_nees for item in summaries], dtype=np.float64)
    nis_values = np.array(
        [0.0 if item.mean_nis is None else item.mean_nis for item in summaries],
        dtype=np.float64,
    )
    final_errors = np.array([item.final_position_error_m for item in summaries], dtype=np.float64)
    max_uncertainty = np.array(
        [item.max_position_uncertainty_m for item in summaries], dtype=np.float64
    )
    rejection_rates = np.array(
        [
            item.rejected_updates / max(1, item.rejected_updates + item.accepted_updates)
            for item in summaries
        ],
        dtype=np.float64,
    )
    modes: list[str] = []
    for item in summaries:
        for mode in item.modes_seen:
            if mode not in modes:
                modes.append(mode)
    return MonteCarloSummary(
        scenario_name=definition.name,
        filter_kind=filter_kind,
        seeds=seeds,
        runs=len(seeds),
        position_rmse_mean_m=float(np.mean(position_rmse)),
        position_rmse_std_m=float(np.std(position_rmse)),
        velocity_rmse_mean_mps=float(np.mean(velocity_rmse)),
        velocity_rmse_std_mps=float(np.std(velocity_rmse)),
        nees_mean=float(np.mean(nees_values)),
        nees_std=float(np.std(nees_values)),
        nis_mean=float(np.mean(nis_values)),
        nis_std=float(np.std(nis_values)),
        final_error_mean_m=float(np.mean(final_errors)),
        final_error_std_m=float(np.std(final_errors)),
        max_uncertainty_mean_m=float(np.mean(max_uncertainty)),
        rejection_rate_mean=float(np.mean(rejection_rates)),
        all_modes=tuple(modes),
    )
