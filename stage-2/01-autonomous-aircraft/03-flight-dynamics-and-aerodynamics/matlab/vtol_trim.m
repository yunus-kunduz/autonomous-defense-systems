function [hover, wing] = vtol_trim(p, airspeed_mps, altitude_m)
%VTOL_TRIM Compute represented hover and wing-borne trim points.
% Matches the P3 Python trim calculations for cross-checking.

if nargin < 2
    airspeed_mps = 22.0;
end
if nargin < 3
    altitude_m = 60.0;
end

weight_n = p.total_mass_kg * p.gravity_mps2;
hover = struct();
hover.mass_kg = p.total_mass_kg;
hover.weight_n = weight_n;
hover.vtol_thrust_n = weight_n;
hover.thrust_margin_n = p.max_thrust_vtol_n - weight_n;
hover.thrust_fraction = weight_n / p.max_thrust_vtol_n;

rho = p.rho0_kgpm3 * exp(-altitude_m / p.scale_height_m);
qbar = 0.5 * rho * airspeed_mps^2;
cl = weight_n / (qbar * p.wing_area_m2);
alpha = (cl - p.cl0) / p.cl_alpha;
cd = p.cd0 + p.cd_k * cl^2;
lift = qbar * p.wing_area_m2 * cl;
drag = qbar * p.wing_area_m2 * cd;
elevator = -(p.cm0 + p.cm_alpha * alpha) / p.cm_de;
elevator = max(min(elevator, p.max_surface_deflection_rad), -p.max_surface_deflection_rad);

wing = struct();
wing.airspeed_mps = airspeed_mps;
wing.altitude_m = altitude_m;
wing.rho_kgpm3 = rho;
wing.qbar_pa = qbar;
wing.lift_coefficient = cl;
wing.alpha_deg = alpha * 180.0 / pi;
wing.drag_coefficient = cd;
wing.lift_n = lift;
wing.drag_n = drag;
wing.required_forward_thrust_n = drag;
wing.lift_to_drag = cl / cd;
wing.elevator_trim_deg = elevator * 180.0 / pi;
wing.vtol_thrust_n = 0.0;
end
