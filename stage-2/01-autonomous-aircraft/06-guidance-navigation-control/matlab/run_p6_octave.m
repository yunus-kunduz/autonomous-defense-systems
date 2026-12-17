% P6 MATLAB-compatible numeric cross-check (run in MATLAB or GNU Octave).
% Reference-only guidance/envelope/energy/DAA/landing arithmetic; no
% cargo-release, weapon, effector, or targeting path is present.

clear; clc;
script_path = mfilename('fullpath');
matlab_dir = fileparts(script_path);
phase_dir = fileparts(matlab_dir);
project_root = fileparts(phase_dir);
out_dir = fullfile(project_root, '12-results-and-evidence', 'p6');
if ~exist(out_dir, 'dir')
    mkdir(out_dir);
end

wrap_pi = @(angle) mod(angle + pi, 2 * pi) - pi;
clamp_value = @(value, low, high) min(max(value, low), high);

% 1. Leg geometry: start (0,0), end (300,400), position (120,100) in NED (N,E).
start = [0; 0];
leg_end = [300; 400];
position = [120; 100];
leg = leg_end - start;
leg_length = norm(leg);
unit_leg = leg / leg_length;
rel = position - start;
along = dot(rel, unit_leg);
cross = unit_leg(1) * rel(2) - unit_leg(2) * rel(1);

% 2. Route guidance cross-track correction (northbound leg, 20 m right of track).
wp_end = [500; 0];
wp_start = [0; 0];
wp_pos = [100; 20];
wp_unit = (wp_end - wp_start) / norm(wp_end - wp_start);
wp_rel = wp_pos - wp_start;
wp_cross = wp_unit(1) * wp_rel(2) - wp_unit(2) * wp_rel(1);
cross_track_gain = 0.020;
waypoint_speed = 20.0;
correction = atan2(cross_track_gain * wp_cross, waypoint_speed);
leg_course = atan2(wp_end(2) - wp_start(2), wp_end(1) - wp_start(1));
guidance_course = wrap_pi(leg_course - correction);
guidance_heading_error = wrap_pi(guidance_course - 0.0);

% 3. Envelope clamp: desired 200 m / 45 m/s / heading 4*pi -> 120 m / 30 m/s / 0.
limited_altitude = clamp_value(200.0, 10.0, 120.0);
limited_speed = clamp_value(45.0, 0.0, 30.0);
limited_heading = wrap_pi(4.0 * pi);
altitude_limited_flag = abs(limited_altitude - 200.0) > 1e-9;
speed_limited_flag = abs(limited_speed - 45.0) > 1e-9;

% 4. Energy/range policy at 60 m with 250 Wh remaining (reserve 15% of 1600 Wh).
capacity_wh = 1600.0;
reserve_fraction = 0.15;
specific_range = 12.0;
energy_remaining = 250.0;
altitude_m = 60.0;
density = 1.225 * exp(-altitude_m / 8500.0);
density_factor = clamp_value((1.225 / density)^0.15, 0.70, 1.30);
reserve_wh = capacity_wh * reserve_fraction;
usable_wh = max(energy_remaining - reserve_wh, 0.0);
energy_range_m = usable_wh * specific_range * density_factor;
energy_margin_m = energy_range_m - 0.0;
rtb_margin_m = 500.0;
reserve_warning_m = 1000.0;
energy_rtb_flag = energy_margin_m <= rtb_margin_m;
energy_reserve_low_flag = (~energy_rtb_flag) && (energy_margin_m <= reserve_warning_m);

% 5. DAA head-on CPA and vertical/horizontal resolution vector.
own_pos = [0; 0; -60];
own_vel = [20; 0; 0];
int_pos = [100; 0; -60];
int_vel = [-20; 0; 0];
rel_pos = int_pos - own_pos;
rel_vel = int_vel - own_vel;
rel_h = [rel_pos(1); rel_pos(2); 0];
rel_v = [rel_vel(1); rel_vel(2); 0];
denom = dot(rel_v, rel_v);
if denom < 1e-9
    t_cpa = 0.0;
else
    t_cpa = max(-dot(rel_h, rel_v) / denom, 0.0);
end
cpa_h = norm(rel_h + rel_v * t_cpa);
cpa_v = abs(rel_pos(3) + rel_vel(3) * t_cpa);
daa_separation_m = hypot(cpa_h, cpa_v);
warning_sep = 40.0;
vertical_sep = 25.0;
daa_warning_flag = (cpa_h < warning_sep) && (cpa_v < vertical_sep);
away = (own_pos - int_pos) / norm(own_pos - int_pos);
horizontal_gap = max(warning_sep - cpa_h, 0.0) + warning_sep * 0.25;
vertical_gap = max(vertical_sep - cpa_v, 0.0);
resolution = away * horizontal_gap;
if vertical_gap > 0.0
    resolution = resolution + [0; 0; -vertical_gap];
end
recommended_heading = wrap_pi(atan2(resolution(2), resolution(1)));
recommended_altitude = -own_pos(3) - resolution(3);

% 6. Precision landing deviations: pad (60,30), course 0, position (10,33,alt 20).
pad = [60; 30];
course = 0.0;
approach_pos = [10; 33];
landing_rel = approach_pos - pad;
course_unit = [cos(course); sin(course)];
right_unit = [-sin(course); cos(course)];
landing_along = dot(landing_rel, course_unit);
landing_lateral = dot(landing_rel, right_unit);
before_pad = max(-landing_along, 0.0);
glide_angle = 6.0 * pi / 180.0;
desired_altitude = before_pad * tan(glide_angle);
landing_altitude = 20.0;
glide_deviation = landing_altitude - desired_altitude;

% 7. Transition corridor flags at eta 0.8 with 20 m/s (ok), 8 m/s (low), 35 m/s (high).
eta = 0.8;
corridor_ok = (20.0 >= 12.0) && (20.0 <= 30.0);
corridor_low_flag = (8.0 < 12.0) && (eta > 0.60);
corridor_high_flag = (35.0 > 30.0) && (eta > 0.60);

results = struct();
results.leg_length_m = leg_length;
results.along_track_m = along;
results.cross_track_m = cross;
results.guidance_cross_track_m = wp_cross;
results.guidance_correction_rad = correction;
results.guidance_course_rad = guidance_course;
results.guidance_heading_error_rad = guidance_heading_error;
results.envelope_limited_altitude_m = limited_altitude;
results.envelope_limited_speed_mps = limited_speed;
results.envelope_limited_heading_rad = limited_heading;
results.envelope_altitude_limited_flag = double(altitude_limited_flag);
results.envelope_speed_limited_flag = double(speed_limited_flag);
results.energy_reserve_wh = reserve_wh;
results.energy_usable_wh = usable_wh;
results.energy_density_factor = density_factor;
results.energy_range_m = energy_range_m;
results.energy_margin_m = energy_margin_m;
results.energy_rtb_flag = double(energy_rtb_flag);
results.energy_reserve_low_flag = double(energy_reserve_low_flag);
results.daa_t_cpa_s = t_cpa;
results.daa_cpa_horizontal_m = cpa_h;
results.daa_cpa_vertical_m = cpa_v;
results.daa_separation_m = daa_separation_m;
results.daa_warning_flag = double(daa_warning_flag);
results.daa_resolution_ned_m = resolution';
results.daa_recommended_heading_rad = recommended_heading;
results.daa_recommended_altitude_m = recommended_altitude;
results.landing_along_track_m = landing_along;
results.landing_lateral_m = landing_lateral;
results.landing_desired_altitude_m = desired_altitude;
results.landing_glide_deviation_m = glide_deviation;
results.transition_corridor_ok = double(corridor_ok);
results.transition_corridor_low_flag = double(corridor_low_flag);
results.transition_corridor_high_flag = double(corridor_high_flag);

json_text = jsonencode(results);
json_path = fullfile(out_dir, 'p6_octave_results.json');
fid = fopen(json_path, 'w');
fprintf(fid, '%s\n', json_text);
fclose(fid);

fprintf('# P6 MATLAB-compatible numeric cross-check (GNU Octave / MATLAB)\n\n');
fprintf('Reference-only cross-check; no certification, hardware, flight-test, or release-authorization claim.\n\n');
fprintf('| Quantity | Value |\n|---|---|\n');
fprintf('| Leg length | %.6f m |\n', leg_length);
fprintf('| Along-track error | %.6f m |\n', along);
fprintf('| Cross-track error | %.6f m |\n', cross);
fprintf('| Guidance cross-track | %.6f m |\n', wp_cross);
fprintf('| Guidance correction | %.9f rad |\n', correction);
fprintf('| Guidance course | %.9f rad |\n', guidance_course);
fprintf('| Guidance heading error | %.9f rad |\n', guidance_heading_error);
fprintf('| Envelope limited altitude | %.6f m |\n', limited_altitude);
fprintf('| Envelope limited speed | %.6f m/s |\n', limited_speed);
fprintf('| Envelope limited heading | %.6f rad |\n', limited_heading);
fprintf('| Energy reserve | %.6f Wh |\n', reserve_wh);
fprintf('| Energy usable | %.6f Wh |\n', usable_wh);
fprintf('| Energy density factor | %.9f |\n', density_factor);
fprintf('| Energy range | %.6f m |\n', energy_range_m);
fprintf('| Energy margin | %.6f m |\n', energy_margin_m);
fprintf('| DAA t_cpa | %.6f s |\n', t_cpa);
fprintf('| DAA cpa horizontal | %.6f m |\n', cpa_h);
fprintf('| DAA cpa vertical | %.6f m |\n', cpa_v);
fprintf('| DAA separation | %.6f m |\n', daa_separation_m);
fprintf('| DAA resolution north | %.6f m |\n', resolution(1));
fprintf('| DAA resolution east | %.6f m |\n', resolution(2));
fprintf('| DAA resolution down | %.6f m |\n', resolution(3));
fprintf('| DAA recommended heading | %.6f rad |\n', recommended_heading);
fprintf('| DAA recommended altitude | %.6f m |\n', recommended_altitude);
fprintf('| Landing along-track | %.6f m |\n', landing_along);
fprintf('| Landing lateral | %.6f m |\n', landing_lateral);
fprintf('| Landing desired altitude | %.6f m |\n', desired_altitude);
fprintf('| Landing glide deviation | %.6f m |\n', glide_deviation);
fprintf('| Transition corridor ok (20 m/s) | %d |\n', corridor_ok);
fprintf('| Transition corridor low flag (8 m/s) | %d |\n', corridor_low_flag);
fprintf('| Transition corridor high flag (35 m/s) | %d |\n', corridor_high_flag);
fprintf('\nJSON output: `12-results-and-evidence/p6/p6_octave_results.json`.\n');
