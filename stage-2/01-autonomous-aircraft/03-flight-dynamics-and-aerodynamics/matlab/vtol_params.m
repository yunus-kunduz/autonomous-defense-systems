function p = vtol_params()
%VTOL_PARAMS Reference P3 hybrid VTOL parameters (MATLAB/Octave compatible).
% These illustrative baseline values match the Python reference model,
% 03-flight-dynamics-and-aerodynamics/src/hybrid_vtol/params.py.

p = struct();
p.mass_empty_kg = 95.0;
p.cargo_mass_kg = 10.0;
p.reference_mass_kg = 105.0;
p.total_mass_kg = p.mass_empty_kg + p.cargo_mass_kg;
p.wing_area_m2 = 4.0;
p.wing_span_m = 7.0;
p.chord_m = 0.57;
p.body_drag_area_m2 = 0.8;
p.gravity_mps2 = 9.80665;
p.rho0_kgpm3 = 1.225;
p.scale_height_m = 8500.0;
p.inertia_ref_kgm2 = [220.0, 180.0, 340.0];
p.max_thrust_forward_n = 600.0;
p.max_thrust_vtol_n = 1800.0;
p.max_surface_deflection_rad = 0.35;
p.thrust_tau_s = 0.25;
p.max_cargo_mass_kg = 25.0;
p.max_cg_offset_m = 0.25;

p.cl0 = 0.25;
p.cl_alpha = 4.5;
p.cl_elevator = 0.35;
p.cd0 = 0.035;
p.cd_k = 0.06;
p.body_cd = 0.6;
p.cy_beta = -0.35;
p.cy_rudder = 0.20;
p.cm0 = 0.02;
p.cm_alpha = -0.40;
p.cm_q = -8.0;
p.cm_de = -0.90;
p.cl_beta = -0.08;
p.cl_p = -0.40;
p.cl_da = 0.15;
p.cn_beta = 0.08;
p.cn_r = -0.20;
p.cn_dr = -0.12;

% P3 reference altitude controller gains (hover vertical channel).
p.kp_alt = 0.8;
p.kd_alt = 2.2;
end
