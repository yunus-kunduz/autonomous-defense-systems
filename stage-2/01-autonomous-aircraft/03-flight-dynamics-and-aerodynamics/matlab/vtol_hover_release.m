function out = vtol_hover_release(p, duration_s, dt_s, release_time_s, release_mass_kg, target_alt_m)
%VTOL_HOVER_RELEASE Vertical hover + civil cargo-release mass-step cross-check.
% Octave/MATLAB-compatible reproduction of the P3 Python hover-release
% altitude channel (attitude level, no wind, thrust first-order lag).

if nargin < 2, duration_s = 30.0; end
if nargin < 3, dt_s = 0.01; end
if nargin < 4, release_time_s = 10.0; end
if nargin < 5, release_mass_kg = p.cargo_mass_kg; end
if nargin < 6, target_alt_m = 50.0; end

steps = round(duration_s / dt_s);
time_s = (0:steps)' * dt_s;
altitude_m = zeros(steps + 1, 1);
vertical_speed_up_mps = zeros(steps + 1, 1);
mass_kg = zeros(steps + 1, 1);
thrust_vtol_n = zeros(steps + 1, 1);

h = target_alt_m;
v_up = 0.0;
m = p.total_mass_kg;
thrust = m * p.gravity_mps2;
released = false;
release_applied_s = NaN;

for i = 1:(steps + 1)
    t = time_s(i);
    if (~released) && (t >= release_time_s) && (release_mass_kg > 0)
        m = max(m - release_mass_kg, p.mass_empty_kg);
        released = true;
        release_applied_s = t;
    end

    altitude_m(i) = h;
    vertical_speed_up_mps(i) = v_up;
    mass_kg(i) = m;
    thrust_vtol_n(i) = thrust;

    if i <= steps
        % Controller: vz_down = -v_up; a_up_cmd = kp*(h_ref-h) + kd*vz_down.
        a_up_cmd = p.kp_alt * (target_alt_m - h) - p.kd_alt * v_up;
        a_up_cmd = max(min(a_up_cmd, 4.0), -4.0);
        thrust_des = max(min(m * (p.gravity_mps2 + a_up_cmd), p.max_thrust_vtol_n), 0.0);
        if p.thrust_tau_s > 0
            blend = 1.0 - exp(-dt_s / p.thrust_tau_s);
        else
            blend = 1.0;
        end
        thrust = thrust + blend * (thrust_des - thrust);

        % RK4 for h_dot = v_up, v_up_dot = thrust/m - g over this step.
        k1_h = v_up;
        k1_v = thrust / m - p.gravity_mps2;
        k2_h = v_up + 0.5 * dt_s * k1_v;
        k2_v = k1_v;
        k3_h = v_up + 0.5 * dt_s * k2_v;
        k3_v = k1_v;
        k4_h = v_up + dt_s * k3_v;
        k4_v = k1_v;
        h = h + (dt_s / 6.0) * (k1_h + 2 * k2_h + 2 * k3_h + k4_h);
        v_up = v_up + (dt_s / 6.0) * (k1_v + 2 * k2_v + 2 * k3_v + k4_v);
    end
end

out = struct();
out.time_s = time_s;
out.altitude_m = altitude_m;
out.vertical_speed_up_mps = vertical_speed_up_mps;
out.mass_kg = mass_kg;
out.thrust_vtol_n = thrust_vtol_n;
out.released = released;
out.release_time_applied_s = release_applied_s;
out.final_altitude_m = altitude_m(end);
out.final_mass_kg = mass_kg(end);
if released
    rel_idx = find(time_s >= release_time_s, 1, 'first');
    altitude_at_release = altitude_m(rel_idx);
    post = altitude_m(rel_idx:end);
    out.altitude_at_release_m = altitude_at_release;
    out.post_release_max_deviation_m = max(abs(post - altitude_at_release));
    out.post_release_final_deviation_m = altitude_m(end) - altitude_at_release;
else
    out.altitude_at_release_m = NaN;
    out.post_release_max_deviation_m = NaN;
    out.post_release_final_deviation_m = NaN;
end
end
