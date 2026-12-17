function model = build_hybrid_vtol_simulink(model_name)
%BUILD_HYBRID_VTOL_SIMULINK Build the P3 vertical hover/cargo-release smoke model.
% Requires MATLAB + Simulink (not GNU Octave). The model is an openable
% closed-loop altitude-hold plant with a mass Step at t = 10 s to reproduce
% the 105 kg -> 95 kg relief-cargo release transient. The full 6-DOF
% transition and release-gate logic are validated in the Python reference and
% MATLAB-compatible .m numeric scripts.
%
% Usage:
%   model = build_hybrid_vtol_simulink();
%   model = build_hybrid_vtol_simulink('hybrid_vtol_cargo_release');
%
% After building, save with save_system(model, 'hybrid_vtol_cargo_release.slx').

if nargin < 1 || isempty(model_name)
    model_name = 'hybrid_vtol_cargo_release';
end

if exist('new_system', 'builtin') == 0 && exist('new_system', 'file') == 0
    error('Simulink is not available: new_system was not found. Install licensed MATLAB + Simulink.');
end
if bdIsLoaded(model_name)
    close_system(model_name, 0);
end

new_system(model_name);
set_param(model_name, 'Solver', 'ode4', 'FixedStep', '0.01', 'StopTime', '30.0');

% Plant constants: reference P3 parameters.
kp_alt = 0.8;
kd_alt = 2.2;
g = 9.80665;
mass_before = 105.0;
mass_after = 95.0;
release_time = 10.0;
target_altitude = 50.0;

add_block('simulink/Sources/Constant', [model_name '/h_ref'], ...
    'Value', num2str(target_altitude), 'Position', [30 30 90 60]);
add_block('simulink/Sources/Constant', [model_name '/g_const'], ...
    'Value', num2str(g), 'Position', [30 250 90 280]);
add_block('simulink/Sources/Step', [model_name '/MassStep'], ...
    'Time', num2str(release_time), 'Before', num2str(mass_before), ...
    'After', num2str(mass_after), 'Position', [30 340 90 370]);

add_block('simulink/Math Operations/Sum', [model_name '/Sum_e'], ...
    'Inputs', '+-', 'Position', [140 30 170 80]);
add_block('simulink/Math Operations/Gain', [model_name '/Kp_e'], ...
    'Gain', num2str(kp_alt), 'Position', [220 30 270 70]);
add_block('simulink/Math Operations/Gain', [model_name '/Kd_v'], ...
    'Gain', num2str(kd_alt), 'Position', [220 130 270 170]);
add_block('simulink/Math Operations/Sum', [model_name '/Sum_acmd'], ...
    'Inputs', '+-', 'Position', [320 60 350 130]);
add_block('simulink/Math Operations/Sum', [model_name '/Sum_gplus'], ...
    'Inputs', '++', 'Position', [410 170 440 240]);
add_block('simulink/Math Operations/Product', [model_name '/Prod_T'], ...
    'Inputs', '**', 'Position', [500 260 540 320]);
add_block('simulink/Math Operations/Divide', [model_name '/Div_T_over_m'], ...
    'Position', [590 280 630 330]);
add_block('simulink/Math Operations/Sum', [model_name '/Sum_accel'], ...
    'Inputs', '+-', 'Position', [690 230 720 290]);

add_block('simulink/Continuous/Integrator', [model_name '/Int_v'], ...
    'InitialCondition', '0', 'Position', [790 230 830 270]);
add_block('simulink/Continuous/Integrator', [model_name '/Int_h'], ...
    'InitialCondition', num2str(target_altitude), 'Position', [900 230 940 270]);

add_block('simulink/Sinks/Scope', [model_name '/Scope_h'], ...
    'Position', [1030 20 1070 60]);
add_block('simulink/Sinks/To Workspace', [model_name '/ToWorkspace_h'], ...
    'VariableName', 'h_out', 'SaveFormat', 'Structure With Time', ...
    'Position', [1030 220 1090 250]);
add_block('simulink/Sinks/To Workspace', [model_name '/ToWorkspace_v'], ...
    'VariableName', 'v_out', 'SaveFormat', 'Structure With Time', ...
    'Position', [1030 280 1090 310]);
add_block('simulink/Sinks/To Workspace', [model_name '/ToWorkspace_T'], ...
    'VariableName', 'T_out', 'SaveFormat', 'Structure With Time', ...
    'Position', [1030 340 1090 370]);

% Connections: altitude loop, mass-dependent thrust, and vertical dynamics.
add_line(model_name, 'h_ref/1', 'Sum_e/1', 'autorouting', 'on');
add_line(model_name, 'Int_h/1', 'Sum_e/2', 'autorouting', 'on');
add_line(model_name, 'Sum_e/1', 'Kp_e/1', 'autorouting', 'on');
add_line(model_name, 'Int_v/1', 'Kd_v/1', 'autorouting', 'on');
add_line(model_name, 'Kp_e/1', 'Sum_acmd/1', 'autorouting', 'on');
add_line(model_name, 'Kd_v/1', 'Sum_acmd/2', 'autorouting', 'on');
add_line(model_name, 'g_const/1', 'Sum_gplus/1', 'autorouting', 'on');
add_line(model_name, 'Sum_acmd/1', 'Sum_gplus/2', 'autorouting', 'on');
add_line(model_name, 'Sum_gplus/1', 'Prod_T/1', 'autorouting', 'on');
add_line(model_name, 'MassStep/1', 'Prod_T/2', 'autorouting', 'on');
add_line(model_name, 'Prod_T/1', 'Div_T_over_m/1', 'autorouting', 'on');
add_line(model_name, 'MassStep/1', 'Div_T_over_m/2', 'autorouting', 'on');
add_line(model_name, 'Div_T_over_m/1', 'Sum_accel/1', 'autorouting', 'on');
add_line(model_name, 'g_const/1', 'Sum_accel/2', 'autorouting', 'on');
add_line(model_name, 'Sum_accel/1', 'Int_v/1', 'autorouting', 'on');
add_line(model_name, 'Int_v/1', 'Int_h/1', 'autorouting', 'on');
add_line(model_name, 'Int_h/1', 'Scope_h/1', 'autorouting', 'on');
add_line(model_name, 'Int_h/1', 'ToWorkspace_h/1', 'autorouting', 'on');
add_line(model_name, 'Int_v/1', 'ToWorkspace_v/1', 'autorouting', 'on');
add_line(model_name, 'Prod_T/1', 'ToWorkspace_T/1', 'autorouting', 'on');

model = model_name;
end
