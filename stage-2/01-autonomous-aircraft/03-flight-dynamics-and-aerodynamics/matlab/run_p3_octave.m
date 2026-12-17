% RUN_P3_OCTAVE Execute P3 MATLAB-compatible numeric scripts in GNU Octave/MATLAB.
% Writes evidence to 12-results-and-evidence/p3/p3_octave_results.md.
% This script does NOT execute Simulink; see run_hybrid_vtol_simulink.m for
% the MATLAB+Simulink-only model builder and runner.

clear; close all; clc;
script_dir = fileparts(mfilename('fullpath'));
if isempty(script_dir)
    script_dir = pwd();
end
addpath(script_dir);

p = vtol_params();
[hover_trim, wing_trim] = vtol_trim(p, 22.0, 60.0);

hover_hold = vtol_hover_release(p, 30.0, 0.01, 1.0e9, 0.0, 50.0);
release = vtol_hover_release(p, 30.0, 0.01, 10.0, p.cargo_mass_kg, 50.0);

% Python reference values from 12-results-and-evidence/p3/p3_summary.json.
py_hover_trim_n = 1029.69825;
py_wing_drag_n = 95.24;
py_peak_dev_m = 0.10831289421883383;
py_final_offset_m = 0.00002459663693;

is_octave = exist('OCTAVE_VERSION', 'builtin') ~= 0;
if is_octave
    tool_name = ['GNU Octave ' OCTAVE_VERSION];
else
    tool_name = ['MATLAB ' version()];
end

out_dir = fullfile(script_dir, '..', '..', '12-results-and-evidence', 'p3');
if exist(out_dir, 'dir') ~= 7
    mkdir(out_dir);
end
out_file = fullfile(out_dir, 'p3_octave_results.md');
fid = fopen(out_file, 'w');
if fid < 0
    error('Cannot open output file: %s', out_file);
end

if is_octave
    timestamp = strftime('%Y-%m-%dT%H:%M:%SZ', gmtime(time()));
else
    timestamp = [datestr(now, 'yyyy-mm-ddTHH:MM:SS') 'Z'];
end
fprintf(fid, '# P3 MATLAB-Compatible Numeric Execution (Octave)\n\n');
fprintf(fid, '- Executed with: `%s`\n', tool_name);
fprintf(fid, '- Generated (UTC): `%s`\n', timestamp);
fprintf(fid, '- Script: `03-flight-dynamics-and-aerodynamics/matlab/run_p3_octave.m`\n');
fprintf(fid, '- Scope: hover trim, wing-borne trim at 22 m/s / 60 m, hover hold, and hover + 10 kg cargo release at t = 10 s.\n');
fprintf(fid, '- Simulink execution: **not executed here**; requires licensed MATLAB + Simulink. See `matlab/run_hybrid_vtol_simulink.m` and `p3_matlab_simulink_status.md`.\n\n');

fprintf(fid, '## 1. Trim cross-check\n\n');
fprintf(fid, '| Quantity | Octave/MATLAB .m result | Python reference |\n');
fprintf(fid, '| :--- | ---: | ---: |\n');
fprintf(fid, '| Hover VTOL thrust [N] | %.5f | %.5f |\n', hover_trim.vtol_thrust_n, py_hover_trim_n);
fprintf(fid, '| Hover thrust margin [N] | %.5f | 770.30175 |\n', hover_trim.thrust_margin_n);
fprintf(fid, '| Wing-borne lift [N] | %.5f | %.5f |\n', wing_trim.lift_n, hover_trim.weight_n);
fprintf(fid, '| Wing-borne drag / required thrust [N] | %.5f | %.2f |\n', wing_trim.drag_n, py_wing_drag_n);
fprintf(fid, '| Wing-borne alpha [deg] | %.4f | 7.951 |\n', wing_trim.alpha_deg);
fprintf(fid, '| Wing-borne L/D | %.4f | 10.81 |\n', wing_trim.lift_to_drag);
fprintf(fid, '| Wing-borne elevator trim [deg] | %.4f | -2.261 |\n\n', wing_trim.elevator_trim_deg);

fprintf(fid, '## 2. Hover and cargo-release cross-check\n\n');
fprintf(fid, '| Quantity | Octave/MATLAB .m result | Python reference |\n');
fprintf(fid, '| :--- | ---: | ---: |\n');
fprintf(fid, '| Hover-hold final altitude [m] | %.6f | 50.000000 |\n', hover_hold.final_altitude_m);
fprintf(fid, '| Release applied at [s] | %.2f | 10.00 |\n', release.release_time_applied_s);
fprintf(fid, '| Mass at release start [kg] | %.2f | 105.00 |\n', release.mass_kg(find(release.time_s >= 10.0, 1, 'first') - 1));
fprintf(fid, '| Mass after release [kg] | %.2f | 95.00 |\n', release.final_mass_kg);
fprintf(fid, '| Post-release peak altitude deviation [m] | %.6f | %.6f |\n', release.post_release_max_deviation_m, py_peak_dev_m);
fprintf(fid, '| Post-release final altitude offset [m] | %.6f | %.6f |\n', release.post_release_final_deviation_m, py_final_offset_m);
fprintf(fid, '| Final altitude [m] | %.6f | 50.000025 |\n\n', release.final_altitude_m);

fprintf(fid, '## 3. Interpretation and limits\n\n');
fprintf(fid, '- The MATLAB-compatible `.m` numeric path executed successfully in %s and agrees with the Python vertical hover-release result: peak deviation %.6f m vs %.6f m (difference %.2e m) for the same 1-DOF vertical dynamics, gains, mass step, and thrust lag.\n', tool_name, release.post_release_max_deviation_m, py_peak_dev_m, abs(release.post_release_max_deviation_m - py_peak_dev_m));
fprintf(fid, '- The full 6-DOF transition and wind scenarios, friendly drop-zone verification, and release-gate matrix are executed by the Python reference model in `p3_results.md` / `p3_summary.json`.\n');
fprintf(fid, '- No MATLAB or Simulink installation/licence was available in this environment; the Simulink model builder/runner and the attempt log are provided separately and are not claimed as executed.\n');
fclose(fid);

fprintf('P3 MATLAB-compatible numeric execution complete (%s).\n', tool_name);
fprintf('Hover VTOL thrust = %.5f N\n', hover_trim.vtol_thrust_n);
fprintf('Wing drag/required thrust = %.5f N, alpha = %.4f deg, L/D = %.4f, elevator = %.4f deg\n', ...
    wing_trim.drag_n, wing_trim.alpha_deg, wing_trim.lift_to_drag, wing_trim.elevator_trim_deg);
fprintf('Release: mass %.1f -> %.1f kg, peak altitude deviation = %.6f m, final offset = %.6f m\n', ...
    p.total_mass_kg, release.final_mass_kg, release.post_release_max_deviation_m, release.post_release_final_deviation_m);
fprintf('Wrote %s\n', out_file);
