% P7 MATLAB-compatible numeric cross-check (run in MATLAB or GNU Octave).
% Reference-only link-health, failsafe arbitration, countdown, HMI latency,
% priority ordering, and energy policy arithmetic; no cargo-release,
% weapon, effector, or targeting path is present.

clear; clc;
script_path = mfilename('fullpath');
matlab_dir = fileparts(script_path);
phase_dir = fileparts(matlab_dir);
project_root = fileparts(phase_dir);
out_dir = fullfile(project_root, '12-results-and-evidence', 'p7');
if ~exist(out_dir, 'dir')
    mkdir(out_dir);
end

clamp_value = @(value, low, high) min(max(value, low), high);
clamp_unit = @(value) clamp_value(value, 0.0, 1.0);

% 1. GCS link-health scoring: grace 0.5 s, age limit 3.0 s, score limit 0.35.
grace_s = 0.5;
age_limit_s = 3.0;
score_limit = 0.35;
age_weight = 0.60;
packet_weight = 0.25;
auth_weight = 0.15;
span_s = age_limit_s - grace_s;

age_sample = 1.5;
packet_sample = 0.80;
auth_sample = 0.90;
age_score_sample = clamp_unit(1.0 - max(age_sample - grace_s, 0.0) / span_s);
link_score_sample = clamp_unit(age_weight * age_score_sample + ...
    packet_weight * packet_sample + auth_weight * auth_sample);
link_ok_sample = double((age_sample <= age_limit_s) && (link_score_sample >= score_limit));

age_lost = 3.6;
packet_lost = 0.20;
auth_lost = 0.95;
age_score_lost = clamp_unit(1.0 - max(age_lost - grace_s, 0.0) / span_s);
link_score_lost = clamp_unit(age_weight * age_score_lost + ...
    packet_weight * packet_lost + auth_weight * auth_lost);
link_ok_lost = double((age_lost <= age_limit_s) && (link_score_lost >= score_limit));

invalid_score = 0.0;
invalid_ok = 0.0;

% 2. Failsafe priority arbitration: all active triggers logged, lowest number wins.
trigger_priorities = [6, 4, 3, 6];
trigger_actions = {'RTB', 'CONTAINMENT', 'DAA_AVOID', 'RTB'};
trigger_sources = {'WEATHER', 'GEOFENCE', 'DAA', 'ENERGY'};
[selected_priority, selected_index] = min(trigger_priorities);
selected_action = trigger_actions{selected_index};
selected_source = trigger_sources{selected_index};
active_trigger_count = numel(trigger_priorities);
energy_priority = 2;
datalink_priority = 6;
energy_outranks_datalink = double(energy_priority < datalink_priority);

% 3. Approval countdown and default action.
countdown_s = 4.0;
request_time_s = 2.0;
deadline_s = request_time_s + countdown_s;
remaining_before_s = max(deadline_s - 5.5, 0.0);
expired_at_deadline = double(6.0 >= deadline_s);
default_action = 'RTB';
recovery_site_available = 0.0;
default_site_invalid = double(~recovery_site_available);
fallback_action = 'HOLD';

% 4. HMI display latency: min(200, 120 + 8 * visible_alerts).
base_latency_ms = 120.0;
per_alert_ms = 8.0;
max_latency_ms = 200.0;
visible_counts = [0, 3, 8, 12];
latency_ms = min(max_latency_ms, base_latency_ms + per_alert_ms * visible_counts);
max_noncritical_alerts = 8;
critical_alert_count = 2;
visible_with_critical = critical_alert_count + max_noncritical_alerts;
latency_with_critical_ms = min(max_latency_ms, base_latency_ms + per_alert_ms * visible_with_critical);

% 5. Mission priority ordering and sensor allocation on active task.
task_priorities = [2, 3, 1];
[task_priorities_sorted, task_order] = sort(task_priorities);
active_task_rank = task_priorities_sorted(1);
active_task_token = task_order(1);
required_sensor_count = 2;
allocated_sensor_count = 2;
allocation_valid = double(allocated_sensor_count >= required_sensor_count);
priority_rank_88 = 4;
priority_rank_66 = 6;
priority_rank_22 = 2;

% 6. Energy early-return and critical thresholds.
warning_fraction = 0.25;
warning_margin = 300.0;
critical_fraction = 0.10;
early_return_margin = 500.0;
warning_early_return = double(warning_margin <= early_return_margin);
warning_critical = double((warning_fraction <= critical_fraction) || (warning_margin <= 0.0));
critical_remaining_fraction = 0.08;
critical_margin = -150.0;
critical_emergency = double((critical_remaining_fraction <= critical_fraction) || (critical_margin <= 0.0));
critical_early_return = double(critical_remaining_fraction <= critical_fraction);

results = struct();
results.link_age_score_sample = age_score_sample;
results.link_score_sample = link_score_sample;
results.link_ok_sample = link_ok_sample;
results.link_age_score_lost = age_score_lost;
results.link_score_lost = link_score_lost;
results.link_ok_lost = link_ok_lost;
results.link_invalid_score = invalid_score;
results.link_invalid_ok = invalid_ok;
results.failsafe_selected_priority = selected_priority;
results.failsafe_selected_action = selected_action;
results.failsafe_selected_source = selected_source;
results.failsafe_active_trigger_count = active_trigger_count;
results.failsafe_energy_outranks_datalink = energy_outranks_datalink;
results.countdown_remaining_before_s = remaining_before_s;
results.countdown_expired_at_deadline = expired_at_deadline;
results.countdown_default_action = default_action;
results.countdown_default_site_invalid = default_site_invalid;
results.countdown_fallback_action = fallback_action;
results.hmi_latency_ms = latency_ms;
results.hmi_latency_with_critical_ms = latency_with_critical_ms;
results.mission_priority_sorted = task_priorities_sorted;
results.mission_active_task_rank = active_task_rank;
results.mission_active_task_token = active_task_token;
results.mission_allocation_valid = allocation_valid;
results.mission_priority_rank_88 = priority_rank_88;
results.mission_priority_rank_66 = priority_rank_66;
results.mission_priority_rank_22 = priority_rank_22;
results.energy_warning_early_return = warning_early_return;
results.energy_warning_critical = warning_critical;
results.energy_critical_emergency = critical_emergency;
results.energy_critical_early_return = critical_early_return;

json_text = jsonencode(results);
json_path = fullfile(out_dir, 'p7_octave_results.json');
fid = fopen(json_path, 'w');
fprintf(fid, '%s\n', json_text);
fclose(fid);

fprintf('# P7 MATLAB-compatible numeric cross-check (GNU Octave / MATLAB)\n\n');
fprintf('Reference-only cross-check; no certification, hardware, flight-test, or release-authorization claim.\n\n');
fprintf('| Quantity | Value |\n|---|---|\n');
fprintf('| Link age score sample (age 1.5 s) | %.6f |\n', age_score_sample);
fprintf('| Link health score sample | %.6f |\n', link_score_sample);
fprintf('| Link OK sample | %d |\n', link_ok_sample);
fprintf('| Link age score lost (age 3.6 s) | %.6f |\n', age_score_lost);
fprintf('| Link health score lost | %.6f |\n', link_score_lost);
fprintf('| Link OK lost | %d |\n', link_ok_lost);
fprintf('| Selected failsafe priority | %.6f |\n', selected_priority);
fprintf('| Selected failsafe action | %s |\n', selected_action);
fprintf('| Selected failsafe source | %s |\n', selected_source);
fprintf('| Active trigger count | %d |\n', active_trigger_count);
fprintf('| Remaining countdown at 5.5 s | %.6f s |\n', remaining_before_s);
fprintf('| Countdown expired at 6.0 s | %d |\n', expired_at_deadline);
fprintf('| Default action | %s |\n', default_action);
fprintf('| Fallback action when site invalid | %s |\n', fallback_action);
fprintf('| HMI latency at 0 alerts | %.6f ms |\n', latency_ms(1));
fprintf('| HMI latency at 3 alerts | %.6f ms |\n', latency_ms(2));
fprintf('| HMI latency at 8 alerts | %.6f ms |\n', latency_ms(3));
fprintf('| HMI latency at 12 alerts | %.6f ms |\n', latency_ms(4));
fprintf('| HMI latency with 2 critical + 8 noncritical | %.6f ms |\n', latency_with_critical_ms);
fprintf('| Mission sorted priorities | %d, %d, %d |\n', task_priorities_sorted(1), task_priorities_sorted(2), task_priorities_sorted(3));
fprintf('| Mission allocation valid | %d |\n', allocation_valid);
fprintf('| Energy warning early return | %d |\n', warning_early_return);
fprintf('| Energy warning critical | %d |\n', warning_critical);
fprintf('| Energy critical emergency | %d |\n', critical_emergency);
fprintf('| Energy critical early return trigger | %d |\n', critical_early_return);
fprintf('\nJSON output: `12-results-and-evidence/p7/p7_octave_results.json`.\n');
