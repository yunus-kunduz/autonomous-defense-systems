% P4 MATLAB-compatible numeric cross-check for sensor validity, health, and
% friendly-zone cue arithmetic. Executed with GNU Octave 8.4.0; no native
% MATLAB/Simulink execution is claimed.

fprintf('P4 numeric cross-check running on %s %s\n', 'Octave/MATLAB-compatible', version());

% 1) Freshness / timeout rule: age = t_now - t_last_valid; valid if age <= timeout.
timeout_s = 0.05;
t_last_valid = 2.98;
t_now = [3.02, 3.04];
age = t_now - t_last_valid;
fresh_valid = age <= timeout_s;
for k = 1:numel(t_now)
    fprintf('freshness: t_now=%.2f s, age=%.2f s, timeout=%.2f s -> valid=%d\n', ...
        t_now(k), age(k), timeout_s, fresh_valid(k));
end

% 2) Freeze / stuck rule: repeated values for >= 0.25 s are STUCK.
unchanged_since = 1.98;
stuck_threshold = 0.25;
t_stuck = [2.22, 2.24];
unchanged = t_stuck - unchanged_since;
is_stuck = unchanged >= stuck_threshold;
for k = 1:numel(t_stuck)
    fprintf('freeze: t=%.2f s, unchanged=%.2f s, threshold=%.2f s -> STUCK=%d\n', ...
        t_stuck(k), unchanged(k), stuck_threshold, is_stuck(k));
end

% 3) GNSS spoof plausibility: 80 m north offset, nominal north/east = 4/2 m.
north_spoof = 80.0 + 4.0;
east_spoof = 2.0;
distance_spoof = sqrt(north_spoof^2 + east_spoof^2);
jump_limit = 20.0;
jump_reject = distance_spoof > jump_limit;
fprintf('gnss_spoof: distance=%.6f m, limit=%.1f m -> reject=%d\n', ...
    distance_spoof, jump_limit, jump_reject);

% 4) Magnetometer plausibility: norm(22,-4,-38) valid; +200 uT on x invalid.
field_ok = [22.0, -4.0, -38.0];
field_bad = [222.0, -4.0, -38.0];
norm_ok = norm(field_ok);
norm_bad = norm(field_bad);
fprintf('mag: nominal norm=%.4f uT (20..100 valid=%d), interference norm=%.4f uT (valid=%d)\n', ...
    norm_ok, norm_ok >= 20.0 && norm_ok <= 100.0, norm_bad, ...
    norm_bad >= 20.0 && norm_bad <= 100.0);

% 5) Health recovery debounce: N_recovery = 3, dt = 0.02 s.
t_end = 4.50;
dt = 0.02;
recovery_samples = 3;
t_clear = t_end + (recovery_samples - 1) * dt;
fprintf('health_recovery: t_end=%.2f s, N=%d, dt=%.2f s -> t_clear=%.2f s\n', ...
    t_end, recovery_samples, dt, t_clear);

% 6) Actuator jam current: I = 1.2 + 5.0*abs(theta) + 5.5, theta = 0.10 rad.
theta = 0.10;
i_nominal = 1.2;
k_i = 5.0;
i_jam = 5.5;
i_overcurrent = 6.0;
i_total = i_nominal + k_i * abs(theta) + i_jam;
fprintf('actuator_jam: current=%.4f A, threshold=%.1f A -> fault=%d\n', ...
    i_total, i_overcurrent, i_total > i_overcurrent);

% 7) Actuator first-order step: alpha = 1 - exp(-dt/tau); tracking threshold 0.05 rad.
tau_normal = 0.08;
tau_slow = 0.08 * (1.0 + 9.0);
alpha_normal = 1.0 - exp(-dt / tau_normal);
alpha_slow = 1.0 - exp(-dt / tau_slow);
command_step = 0.20; % from -0.10 to +0.10 rad
tracking_threshold = 0.05;
fprintf('actuator_step: alpha_normal=%.6f, alpha_slow=%.6f\n', alpha_normal, alpha_slow);
for n = [1, 2, 4, 6, 8, 10]
    err_normal = command_step * (1.0 - alpha_normal)^n;
    err_slow = command_step * (1.0 - alpha_slow)^n;
    fprintf('  n=%2d samples (%.2f s): err_normal=%.5f rad (over=%.5f), err_slow=%.5f rad (over=%.5f)\n', ...
        n, n * dt, err_normal, max(err_normal - tracking_threshold, 0.0), ...
        err_slow, max(err_slow - tracking_threshold, 0.0));
end

% 8) Structural vibration thresholds.
vibration_rms = 7.50;
warning_level = 3.0;
critical_level = 6.0;
fprintf('structural: rms=%.2f m/s2 -> warning=%d, critical=%d\n', ...
    vibration_rms, vibration_rms >= warning_level, vibration_rms >= critical_level);

% 9) Friendly-zone confidence and mandatory cues.
% C = 0.25*site_ok + 0.25*rtk_ok + 0.30*marker_score
%     + 0.10*occupancy_score + 0.10*operator_ok
% friendly = site_ok & rtk_ok & marker_ok & occupancy_clear & operator_ok & C >= 0.85
case_names = {'nominal', 'operator_not_confirmed', 'rtk_float', ...
    'camera_low_quality', 'lidar_occupied', 'wrong_site_id', 'gnss_invalid'};
site_ok = [1, 1, 1, 1, 1, 0, 1];
rtk_ok = [1, 1, 0, 1, 1, 1, 0];
marker_ok = [1, 1, 1, 0, 1, 1, 1];
occupancy_ok = [1, 1, 1, 1, 0, 1, 1];
operator_ok = [1, 0, 1, 1, 1, 1, 1];
marker_quality = 0.966270;
occupancy_quality = 0.931695;
marker_score = marker_ok .* marker_quality;
occupancy_score = occupancy_ok .* occupancy_quality;
confidence = min(max(0.25 .* site_ok + 0.25 .* rtk_ok + 0.30 .* marker_score ...
    + 0.10 .* occupancy_score + 0.10 .* operator_ok, 0.0), 1.0);
friendly = site_ok & rtk_ok & marker_ok & occupancy_ok & operator_ok & (confidence >= 0.85);
for k = 1:numel(case_names)
    fprintf('friendly_case: %-22s confidence=%.6f friendly=%d\n', ...
        case_names{k}, confidence(k), friendly(k));
end

fprintf('P4_OCTAVE_CROSSCHECK_OK\n');
