"""Vehicle, aerodynamic, propulsion, and release-gate parameters for the P3 reference model."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class VehicleParams:
    """Reference parameters for an unarmed civil/industrial hybrid VTOL aircraft.

    Values are illustrative P3 engineering baseline numbers for simulation and
    trade-off studies; they are not certified aircraft data.
    """

    mass_empty_kg: float = 95.0
    cargo_mass_kg: float = 10.0
    reference_mass_kg: float = 105.0

    wing_area_m2: float = 4.0
    wing_span_m: float = 7.0
    chord_m: float = 0.57
    body_drag_area_m2: float = 0.8
    gravity_mps2: float = 9.80665
    rho0_kgpm3: float = 1.225
    scale_height_m: float = 8500.0

    inertia_ref_kgm2: tuple[float, float, float] = (220.0, 180.0, 340.0)

    max_thrust_forward_n: float = 600.0
    max_thrust_vtol_n: float = 1800.0
    max_surface_deflection_rad: float = 0.35
    thrust_tau_s: float = 0.25

    max_cargo_mass_kg: float = 25.0
    max_cg_offset_m: float = 0.25

    cl0: float = 0.25
    cl_alpha: float = 4.5
    cl_elevator: float = 0.35
    cd0: float = 0.035
    cd_k: float = 0.06
    body_cd: float = 0.6

    cy_beta: float = -0.35
    cy_rudder: float = 0.20

    cm0: float = 0.02
    cm_alpha: float = -0.40
    cm_q: float = -8.0
    cm_de: float = -0.90

    cl_beta: float = -0.08
    cl_p: float = -0.40
    cl_da: float = 0.15

    cn_beta: float = 0.08
    cn_r: float = -0.20
    cn_dr: float = -0.12

    @property
    def total_mass_kg(self) -> float:
        return self.mass_empty_kg + self.cargo_mass_kg

    def inertia_for_mass(self, mass_kg: float) -> tuple[float, float, float]:
        """Scale inertia from the reference mass; first-order mass-property model."""
        scale = max(mass_kg, 1.0) / self.reference_mass_kg
        return tuple(component * scale for component in self.inertia_ref_kgm2)  # type: ignore[return-value]


@dataclass(frozen=True)
class ReleaseEnvelope:
    """Civil relief cargo-release envelope and friendly drop-zone thresholds."""

    allowed_site_ids: tuple[str, ...] = ("RELIEF-ALPHA", "RELIEF-BRAVO")
    required_marker_id: str = "FIDUCIAL-7"
    min_marker_quality: float = 0.80
    min_friendly_confidence: float = 0.85
    zone_radius_m: float = 30.0
    allowed_phase: str = "CARGO_RELEASE"
    min_altitude_m: float = 15.0
    max_altitude_m: float = 80.0
    max_speed_mps: float = 8.0
    max_wind_mps: float = 10.0
    max_cargo_mass_kg: float = 25.0
    max_cg_offset_m: float = 0.25
    approval_validity_s: float = 60.0
