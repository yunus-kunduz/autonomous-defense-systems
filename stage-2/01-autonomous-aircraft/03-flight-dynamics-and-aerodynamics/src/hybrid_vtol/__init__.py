"""P3 reference hybrid VTOL dynamics, environment, and cargo-release models."""

from .aero import aero_forces_moments, air_data, density, rotation_body_to_ned
from .analysis import HoverTrim, ScenarioMetrics, WingTrim, hover_trim, scenario_metrics, wing_trim
from .environment import WindEnvironment
from .model import AircraftState, ControlInputs, derivatives
from .params import ReleaseEnvelope, VehicleParams
from .release import (
    CargoReleaseController,
    DropZoneAssessment,
    DropZoneEvidence,
    ReleaseDecision,
    ReleaseInputs,
    ReleaseState,
    ReleaseStep,
    assess_drop_zone,
    evaluate_release_request,
    nominal_drop_zone_evidence,
    nominal_release_inputs,
)
from .simulation import FlightController, SimulationResult, simulate

__all__ = [
    "AircraftState",
    "CargoReleaseController",
    "ControlInputs",
    "DropZoneAssessment",
    "DropZoneEvidence",
    "FlightController",
    "HoverTrim",
    "ReleaseDecision",
    "ReleaseEnvelope",
    "ReleaseInputs",
    "ReleaseState",
    "ReleaseStep",
    "ScenarioMetrics",
    "SimulationResult",
    "VehicleParams",
    "WindEnvironment",
    "WingTrim",
    "aero_forces_moments",
    "air_data",
    "assess_drop_zone",
    "density",
    "derivatives",
    "evaluate_release_request",
    "hover_trim",
    "nominal_drop_zone_evidence",
    "nominal_release_inputs",
    "rotation_body_to_ned",
    "scenario_metrics",
    "simulate",
    "wing_trim",
]
