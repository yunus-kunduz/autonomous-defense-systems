% P5 MATLAB-compatible numeric cross-check (run in MATLAB or GNU Octave).
% Reference-only model; no cargo-release/weapon/effector path.

clear; clc;
script_path = mfilename('fullpath');
matlab_dir = fileparts(script_path);
phase_dir = fileparts(matlab_dir);
project_root = fileparts(phase_dir);
out_dir = fullfile(project_root, '12-results-and-evidence', 'p5');
if ~exist(out_dir, 'dir')
    mkdir(out_dir);
end

dt = 0.02;
n = 8;
F = eye(n);
F(1,4) = dt; F(2,5) = dt; F(3,6) = dt; F(7,8) = dt;
G = zeros(n, 3);
G(1:3, 1:3) = 0.5 * dt^2 * eye(3);
G(4:6, 1:3) = dt * eye(3);

sigma_a = 0.8;
sigma_r = 0.002;
sigma_psi = 0.0005;
Q = zeros(n, n);
for axis = 1:3
    Q(axis, axis) = sigma_a^2 * dt^4 / 4;
    Q(axis, 3 + axis) = sigma_a^2 * dt^3 / 2;
    Q(3 + axis, axis) = sigma_a^2 * dt^3 / 2;
    Q(3 + axis, 3 + axis) = sigma_a^2 * dt^2;
end
Q(7, 7) = (sigma_psi * dt)^2;
Q(8, 8) = sigma_r^2;

% Measurement functions and Jacobians at a sample state.
x = [100; 200; -50; 12; 2; -0.5; 0.3; 0.02];
wind_n = 3.0;
wind_e = -1.5;
declination = 0.04;
wrap_pi = @(angle) mod(angle + pi, 2 * pi) - pi;
h_gnss = x(1:6);
h_baro = -x(3);
h_air = hypot(x(4) - wind_n, x(5) - wind_e);
h_mag = wrap_pi(x(7) + declination);
H_gnss = [eye(6), zeros(6, 2)];
H_baro = zeros(1, n); H_baro(3) = -1;
H_air = zeros(1, n);
H_air(4) = (x(4) - wind_n) / h_air;
H_air(5) = (x(5) - wind_e) / h_air;
H_mag = zeros(1, n); H_mag(7) = 1;

% One EKF GNSS update cross-check.
x0 = x + [6; -5; 4; -0.4; 0.3; -0.2; 0.04; -0.004];
x0(7) = wrap_pi(x0(7));
P0 = diag([25, 25, 25, 4, 4, 4, 0.05, 0.01]);
z = x(1:6) + [1.0; -0.7; 0.9; 0.1; -0.05; 0.08];
R = diag([1.5^2, 1.5^2, 2.5^2, 0.2^2, 0.2^2, 0.2^2]);
H = H_gnss;
S = H * P0 * H' + R;
y = z - H * x0;
nis = y' * (S \ y);
K = (S \ (H * P0))';
x_post = x0 + K * y;
x_post(7) = wrap_pi(x_post(7));
IKH = eye(n) - K * H;
P_post = IKH * P0 * IKH' + K * R * K';
post_trace = trace(P_post);
post_uncertainty = sqrt(trace(P_post(1:3, 1:3)));

gate_df1 = 10.827566;
gate_df6 = 22.457745;

results = struct();
results.dt_s = dt;
results.q_pp = Q(1, 1);
results.q_pv = Q(1, 4);
results.q_vv = Q(4, 4);
results.q_psi = Q(7, 7);
results.q_r = Q(8, 8);
results.h_gnss = h_gnss';
results.h_baro = h_baro;
results.h_air = h_air;
results.h_mag = h_mag;
results.h_air_dn = H_air(4);
results.h_air_de = H_air(5);
results.update_nis = nis;
results.post_state = x_post';
results.post_trace = post_trace;
results.post_uncertainty_m = post_uncertainty;
results.gate_df1 = gate_df1;
results.gate_df6 = gate_df6;
results.wrap_check = wrap_pi(3 * pi);

json_text = jsonencode(results);
json_path = fullfile(out_dir, 'p5_octave_results.json');
fid = fopen(json_path, 'w');
fprintf(fid, '%s\n', json_text);
fclose(fid);

fprintf('# P5 MATLAB-compatible numeric cross-check (GNU Octave / MATLAB)\n\n');
fprintf('Reference-only cross-check; no certification, hardware or flight-test claim.\n\n');
fprintf('| Quantity | Value |\n|---|---|\n');
fprintf('| dt | %.6f s |\n', dt);
fprintf('| q_pp | %.6e |\n', results.q_pp);
fprintf('| q_pv | %.6e |\n', results.q_pv);
fprintf('| q_vv | %.6e |\n', results.q_vv);
fprintf('| q_psi | %.6e |\n', results.q_psi);
fprintf('| q_r | %.6e |\n', results.q_r);
fprintf('| h_airspeed | %.6f m/s |\n', results.h_air);
fprintf('| H_airspeed_vn | %.6f |\n', results.h_air_dn);
fprintf('| H_airspeed_ve | %.6f |\n', results.h_air_de);
fprintf('| EKF update NIS | %.6f |\n', results.update_nis);
fprintf('| EKF update trace(P) | %.6f |\n', results.post_trace);
fprintf('| EKF update uncertainty | %.6f m |\n', results.post_uncertainty_m);
fprintf('| post pn | %.6f m |\n', x_post(1));
fprintf('| post pe | %.6f m |\n', x_post(2));
fprintf('| post pd | %.6f m |\n', x_post(3));
fprintf('| post psi | %.6f rad |\n', x_post(7));
fprintf('| wrap(3*pi) | %.6f rad |\n', results.wrap_check);
fprintf('| chi2 99.9%% df=1 | %.6f |\n', gate_df1);
fprintf('| chi2 99.9%% df=6 | %.6f |\n', gate_df6);
fprintf('\nJSON output: `12-results-and-evidence/p5/p5_octave_results.json`.\n');
