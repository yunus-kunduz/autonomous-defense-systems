#include "fcc/fcc_config.h"
#include "fcc/fcc_hal.h"
#include "fcc/fcc_health.h"
#include "fcc/fcc_log.h"
#include "fcc/fcc_scheduler.h"
#include "fcc/fcc_security.h"
#include "fcc/fcc_system.h"
#include "fcc/fcc_types.h"
#include "fcc/fcc_watchdog.h"

#include <inttypes.h>
#include <math.h>
#include <stdio.h>
#include <string.h>

#define SCENARIO_TEXT_CAPACITY 4096u

static const uint8_t SCENARIO_KEY[16] = {'p', '8', '-', 't', 'e', 's', 't', '-', 'k', 'e',
                                         'y', '-', '0', '1', '!', '!'};

static bool load_text(char *buffer, size_t capacity, size_t *length)
{
    FILE *file;
    size_t read_length;
    int close_status;

    if ((buffer == NULL) || (capacity < 2u)) {
        return false;
    }
    file = fopen(FCC_TEST_CONFIG_PATH, "rb");
    if (file == NULL) {
        return false;
    }
    read_length = fread(buffer, 1u, capacity - 1u, file);
    close_status = fclose(file);
    if ((read_length == 0u) || (read_length >= capacity) || (close_status != 0)) {
        return false;
    }
    buffer[read_length] = '\0';
    if (length != NULL) {
        *length = read_length;
    }
    return true;
}

static fcc_status_t parse_default_config(fcc_config_t *config)
{
    char text[SCENARIO_TEXT_CAPACITY];
    size_t length = 0u;

    if (!load_text(text, sizeof(text), &length)) {
        return FCC_ERR_FORMAT;
    }
    return fcc_config_parse(config, text, length, FCC_CONFIG_VERSION);
}

static void healthy_inputs_init(fcc_system_inputs_t *inputs)
{
    inputs->health_inputs.sensor_valid = true;
    inputs->health_inputs.nav_valid = true;
    inputs->health_inputs.actuator_valid = true;
    inputs->health_inputs.power_ok = true;
    inputs->health_inputs.geofence_ok = true;
    inputs->health_inputs.config_valid = true;
    inputs->heartbeat_mask = 0x3Fu;
    inputs->required_mask = 0u;
    inputs->frame_elapsed_ms = 100u;
    inputs->requested_command.aileron_rad = 0.1f;
    inputs->requested_command.elevator_rad = -0.2f;
    inputs->requested_command.rudder_rad = 0.05f;
    inputs->requested_command.prop_thrust_norm = 0.5f;
    inputs->requested_command.vtol_thrust_norm = 0.2f;
    inputs->requested_command.tilt_rad = 0.7f;
    inputs->requested_command.valid = true;
    inputs->requested_command.clamped = false;
    inputs->requested_command.clamp_flags = 0u;
}

static void sign_command(fcc_authenticated_command_t *command, uint32_t action,
                         uint64_t timestamp_ms, uint64_t nonce)
{
    command->action = action;
    command->role = (uint32_t)FCC_ROLE_OPERATOR;
    command->timestamp_ms = timestamp_ms;
    command->nonce = nonce;
    (void)fcc_command_tag(SCENARIO_KEY, sizeof(SCENARIO_KEY), command, command->tag);
}

static void print_bool(bool value)
{
    printf("%s", value ? "true" : "false");
}

static void print_float(double value)
{
    printf("%.6f", value);
}

static const char *partition_name(fcc_partition_t partition)
{
    switch (partition) {
    case FCC_PART_SENSOR:
        return "P_SENSOR";
    case FCC_PART_NAV:
        return "P_NAV";
    case FCC_PART_HEALTH:
        return "P_HEALTH";
    case FCC_PART_GNC:
        return "P_GNC";
    case FCC_PART_PAYLOAD:
        return "P_PAYLOAD";
    case FCC_PART_LOG:
        return "P_LOG";
    default:
        return "UNKNOWN";
    }
}

int main(void)
{
    fcc_config_t config;
    fcc_status_t config_status;
    fcc_status_t load_status;

    load_status = parse_default_config(&config);
    config_status = fcc_config_validate(&config, FCC_CONFIG_SCHEMA_VERSION, FCC_CONFIG_VERSION);
    printf("{\n  \"scenarios\": {\n");

    /* 1. Configuration baseline. */
    printf("    \"config\": {\n");
    printf("      \"parse_status\": %d,\n", (int)load_status);
    printf("      \"validate_status\": %d,\n", (int)config_status);
    printf("      \"valid\": ");
    print_bool(config.valid);
    printf(",\n      \"config_hash\": %" PRIu32 ",\n", config.config_hash);
    printf("      \"schema_version\": %" PRIu32 ",\n", config.schema_version);
    printf("      \"config_version\": %" PRIu32 ",\n", config.config_version);
    printf("      \"major_frame_ms\": ");
    print_float((double)config.major_frame_us / 1000.0);
    printf(",\n      \"watchdog_timeout_ms\": %" PRIu32 ",\n", config.watchdog_timeout_ms);
    printf("      \"watchdog_max_missed_frames\": %" PRIu32 ",\n",
           config.watchdog_max_missed_frames);
    printf("      \"aircraft_mass_kg\": ");
    print_float((double)config.aircraft_mass_kg);
    printf("\n    },\n");

    /* 2. Nominal engagement: ten 100 ms frames. */
    {
        fcc_hal_sim_t sim;
        fcc_hal_t hal;
        fcc_system_t system;
        fcc_system_inputs_t inputs;
        fcc_status_t arm_status;
        fcc_status_t last_status = FCC_OK;
        fcc_status_t worst_status = FCC_OK;
        uint32_t index;

        fcc_hal_sim_init(&sim);
        hal = fcc_hal_sim_interface(&sim);
        healthy_inputs_init(&inputs);
        (void)fcc_system_init(&system, &config, &hal, 8001u, 1700000000000u);
        arm_status = fcc_system_arm(&system);
        for (index = 0u; index < 10u; index++) {
            last_status = fcc_system_step(&system, &inputs, NULL);
            if (last_status != FCC_OK) {
                worst_status = last_status;
            }
        }
        printf("    \"nominal_frame\": {\n");
        printf("      \"arm_status\": %d,\n", (int)arm_status);
        printf("      \"last_step_status\": %d,\n", (int)last_status);
        printf("      \"worst_step_status\": %d,\n", (int)worst_status);
        printf("      \"frames\": %" PRIu32 ",\n", system.frame_index);
        printf("      \"scheduler_frames\": %" PRIu32 ",\n",
               system.scheduler.frames_completed);
        printf("      \"dispatches\": %" PRIu32 ",\n", system.scheduler.dispatches);
        printf("      \"deadline_misses\": %" PRIu32 ",\n", system.scheduler.deadline_misses);
        printf("      \"budget_violations\": %" PRIu32 ",\n",
               system.scheduler.budget_violations);
        printf("      \"elapsed_ms\": ");
        print_float((double)system.scheduler.elapsed_us / 1000.0);
        printf(",\n      \"watchdog_gate_ok\": ");
        print_bool(fcc_watchdog_gate_ok(&system.watchdog));
        printf(",\n      \"output_valid\": ");
        print_bool(system.last_command.valid);
        printf(",\n      \"output_aileron_rad\": ");
        print_float((double)system.last_command.aileron_rad);
        printf(",\n      \"hal_write_count\": %" PRIu32 ",\n", sim.write_count);
        printf("      \"log_count\": %" PRIu32 ",\n", fcc_log_count(&system.log));
        printf("      \"config_hash\": %" PRIu32 ",\n", system.config.config_hash);
        printf("      \"utc_ms\": %" PRIu64 "\n", system.utc_ms);
        printf("    },\n");
    }

    /* 3. Scheduler overrun and system gate reaction. */
    {
        fcc_scheduler_t scheduler;
        fcc_window_trace_t trace[FCC_WINDOW_COUNT];
        size_t trace_count = 0u;
        const uint32_t executions[FCC_PARTITION_COUNT] = {3000u, 5000u, 2250u,
                                                          1500u, 1500u, 3750u};
        uint32_t index;
        fcc_status_t scheduler_status = FCC_OK;
        fcc_hal_sim_t sim;
        fcc_hal_t hal;
        fcc_system_t system;
        fcc_system_inputs_t inputs;
        fcc_status_t system_step_status;

        fcc_scheduler_init(&scheduler);
        for (index = 0u; index < 10u; index++) {
            scheduler_status = fcc_scheduler_run_frame(&scheduler, executions, trace,
                                                       FCC_WINDOW_COUNT, &trace_count);
        }
        fcc_hal_sim_init(&sim);
        hal = fcc_hal_sim_interface(&sim);
        healthy_inputs_init(&inputs);
        (void)fcc_system_init(&system, &config, &hal, 8002u, 1700000000000u);
        (void)fcc_system_arm(&system);
        system_step_status = fcc_system_step(&system, &inputs, executions);
        printf("    \"scheduler_overrun\": {\n");
        printf("      \"status\": %d,\n", (int)scheduler_status);
        printf("      \"frames\": %" PRIu32 ",\n", scheduler.frames_completed);
        printf("      \"dispatches\": %" PRIu32 ",\n", scheduler.dispatches);
        printf("      \"deadline_misses\": %" PRIu32 ",\n", scheduler.deadline_misses);
        printf("      \"budget_violations\": %" PRIu32 ",\n",
               scheduler.budget_violations);
        printf("      \"max_overrun_ms\": ");
        print_float((double)scheduler.max_overrun_us / 1000.0);
        printf(",\n      \"nav_deadline_misses\": %" PRIu32 ",\n",
               scheduler.misses_by_partition[FCC_PART_NAV]);
        printf("      \"nav_overrun_total_ms\": ");
        print_float((double)scheduler.overruns[FCC_PART_NAV] / 1000.0);
        printf(",\n      \"timing_fault\": ");
        print_bool(scheduler.timing_fault);
        printf(",\n      \"trace_count\": %zu,\n", trace_count);
        printf("      \"system_step_status\": %d,\n", (int)system_step_status);
        printf("      \"system_fault_flags\": %" PRIu32 ",\n",
               system.watchdog.fault_flags);
        printf("      \"system_gate_ok\": ");
        print_bool(fcc_watchdog_gate_ok(&system.watchdog));
        printf(",\n      \"system_output_valid\": ");
        print_bool(system.last_command.valid);
        printf("\n    },\n");
    }

    /* 4. Heartbeat loss beyond tolerance. */
    {
        fcc_hal_sim_t sim;
        fcc_hal_t hal;
        fcc_system_t system;
        fcc_system_inputs_t inputs;
        fcc_status_t statuses[3] = {FCC_OK, FCC_OK, FCC_OK};
        uint32_t index;

        fcc_hal_sim_init(&sim);
        hal = fcc_hal_sim_interface(&sim);
        healthy_inputs_init(&inputs);
        inputs.heartbeat_mask = 0x37u;
        (void)fcc_system_init(&system, &config, &hal, 8003u, 1700000000000u);
        (void)fcc_system_arm(&system);
        for (index = 0u; index < 3u; index++) {
            statuses[index] = fcc_system_step(&system, &inputs, NULL);
        }
        printf("    \"heartbeat_miss\": {\n");
        printf("      \"step_statuses\": [%d, %d, %d],\n", (int)statuses[0], (int)statuses[1],
               (int)statuses[2]);
        printf("      \"max_missed_frames\": %" PRIu32 ",\n",
               config.watchdog_max_missed_frames);
        printf("      \"consecutive_missed_frames\": %" PRIu32 ",\n",
               system.watchdog.consecutive_missed_frames);
        printf("      \"total_missed_frames\": %" PRIu32 ",\n",
               system.watchdog.total_missed_frames);
        printf("      \"last_missed_mask\": %" PRIu32 ",\n",
               system.watchdog.last_missed_mask);
        printf("      \"fault_flags\": %" PRIu32 ",\n", system.watchdog.fault_flags);
        printf("      \"gate_ok\": ");
        print_bool(fcc_watchdog_gate_ok(&system.watchdog));
        printf(",\n      \"output_valid\": ");
        print_bool(system.last_command.valid);
        printf("\n    },\n");
    }

    /* 5. Watchdog timeout. */
    {
        fcc_hal_sim_t sim;
        fcc_hal_t hal;
        fcc_system_t system;
        fcc_system_inputs_t inputs;
        fcc_status_t status;

        fcc_hal_sim_init(&sim);
        hal = fcc_hal_sim_interface(&sim);
        healthy_inputs_init(&inputs);
        inputs.frame_elapsed_ms = 151u;
        (void)fcc_system_init(&system, &config, &hal, 8004u, 1700000000000u);
        (void)fcc_system_arm(&system);
        status = fcc_system_step(&system, &inputs, NULL);
        printf("    \"watchdog_timeout\": {\n");
        printf("      \"step_status\": %d,\n", (int)status);
        printf("      \"frame_elapsed_ms\": %" PRIu32 ",\n", inputs.frame_elapsed_ms);
        printf("      \"timeout_ms\": %" PRIu32 ",\n", system.watchdog.timeout_ms);
        printf("      \"fault_flags\": %" PRIu32 ",\n", system.watchdog.fault_flags);
        printf("      \"gate_ok\": ");
        print_bool(fcc_watchdog_gate_ok(&system.watchdog));
        printf(",\n      \"output_valid\": ");
        print_bool(system.last_command.valid);
        printf("\n    },\n");
    }

    /* 6. Health critical and degraded states. */
    {
        fcc_hal_sim_t sim;
        fcc_hal_t hal;
        fcc_system_t critical_system;
        fcc_system_t degraded_system;
        fcc_system_inputs_t inputs;
        fcc_status_t critical_status;
        fcc_status_t degraded_status;

        fcc_hal_sim_init(&sim);
        hal = fcc_hal_sim_interface(&sim);
        healthy_inputs_init(&inputs);
        inputs.health_inputs.actuator_valid = false;
        (void)fcc_system_init(&critical_system, &config, &hal, 8005u, 1700000000000u);
        (void)fcc_system_arm(&critical_system);
        critical_status = fcc_system_step(&critical_system, &inputs, NULL);
        healthy_inputs_init(&inputs);
        inputs.health_inputs.sensor_valid = false;
        (void)fcc_system_init(&degraded_system, &config, &hal, 8006u, 1700000000000u);
        (void)fcc_system_arm(&degraded_system);
        degraded_status = fcc_system_step(&degraded_system, &inputs, NULL);
        printf("    \"health_supervisor\": {\n");
        printf("      \"critical\": {\"step_status\": %d, \"health_state\": %d, "
               "\"fault_flags\": %" PRIu32 ", \"gate_ok\": ",
               (int)critical_status, (int)critical_system.health_state,
               critical_system.watchdog.fault_flags);
        print_bool(fcc_watchdog_gate_ok(&critical_system.watchdog));
        printf(", \"output_valid\": ");
        print_bool(critical_system.last_command.valid);
        printf("},\n");
        printf("      \"degraded\": {\"step_status\": %d, \"health_state\": %d, "
               "\"fault_flags\": %" PRIu32 ", \"gate_ok\": ",
               (int)degraded_status, (int)degraded_system.health_state,
               degraded_system.watchdog.fault_flags);
        print_bool(fcc_watchdog_gate_ok(&degraded_system.watchdog));
        printf(", \"output_valid\": ");
        print_bool(degraded_system.last_command.valid);
        printf("}\n    },\n");
    }

    /* 7. Invalid configuration blocks arming. */
    {
        char text[SCENARIO_TEXT_CAPACITY];
        size_t length = 0u;
        char *version_field;
        fcc_config_t invalid_config;
        fcc_status_t parse_status;
        fcc_hal_sim_t sim;
        fcc_hal_t hal;
        fcc_system_t system;
        fcc_system_inputs_t inputs;
        fcc_status_t arm_status;
        fcc_status_t step_status;

        fcc_config_init_defaults(&invalid_config);
        parse_status = FCC_ERR_FORMAT;
        if (load_text(text, sizeof(text), &length)) {
            version_field = strstr(text, "config_version=1");
            if (version_field != NULL) {
                version_field[15] = '2';
            }
            parse_status = fcc_config_parse(&invalid_config, text, length,
                                            FCC_CONFIG_VERSION);
        }
        fcc_hal_sim_init(&sim);
        hal = fcc_hal_sim_interface(&sim);
        healthy_inputs_init(&inputs);
        (void)fcc_system_init(&system, &invalid_config, &hal, 8007u, 1700000000000u);
        arm_status = fcc_system_arm(&system);
        step_status = fcc_system_step(&system, &inputs, NULL);
        printf("    \"invalid_config\": {\n");
        printf("      \"parse_status\": %d,\n", (int)parse_status);
        printf("      \"valid\": ");
        print_bool(invalid_config.valid);
        printf(",\n      \"arm_status\": %d,\n", (int)arm_status);
        printf("      \"step_status\": %d,\n", (int)step_status);
        printf("      \"fault_flags\": %" PRIu32 ",\n", system.watchdog.fault_flags);
        printf("      \"gate_ok\": ");
        print_bool(fcc_watchdog_gate_ok(&system.watchdog));
        printf(",\n      \"output_valid\": ");
        print_bool(system.last_command.valid);
        printf("\n    },\n");
    }

    /* 8. Authenticated command verification. */
    {
        fcc_authenticated_command_t command;
        uint64_t last_nonce = 0u;
        fcc_status_t valid_status;
        fcc_status_t replay_status;
        fcc_status_t wrong_role_status;
        fcc_status_t stale_status;
        fcc_status_t future_status;
        fcc_status_t tampered_status;
        fcc_authenticated_command_t tampered;
        fcc_status_t null_status;

        sign_command(&command, FCC_CMD_TERMINATION, 1000u, 1u);
        null_status = fcc_command_verify(NULL, SCENARIO_KEY, sizeof(SCENARIO_KEY), 1000u, 3000u,
                                         FCC_ROLE_OPERATOR, &last_nonce);
        valid_status = fcc_command_verify(&command, SCENARIO_KEY, sizeof(SCENARIO_KEY), 1000u,
                                          3000u, FCC_ROLE_OPERATOR, &last_nonce);
        replay_status = fcc_command_verify(&command, SCENARIO_KEY, sizeof(SCENARIO_KEY), 1000u,
                                           3000u, FCC_ROLE_OPERATOR, &last_nonce);
        wrong_role_status =
            fcc_command_verify(&command, SCENARIO_KEY, sizeof(SCENARIO_KEY), 1000u, 3000u,
                               FCC_ROLE_TEST_CONDUCTOR, NULL);
        stale_status = fcc_command_verify(&command, SCENARIO_KEY, sizeof(SCENARIO_KEY), 5000u,
                                          3000u, FCC_ROLE_OPERATOR, NULL);
        future_status = fcc_command_verify(&command, SCENARIO_KEY, sizeof(SCENARIO_KEY), 999u,
                                           3000u, FCC_ROLE_OPERATOR, NULL);
        tampered = command;
        tampered.tag[0] ^= 0xFFu;
        tampered_status = fcc_command_verify(&tampered, SCENARIO_KEY, sizeof(SCENARIO_KEY),
                                             1000u, 3000u, FCC_ROLE_OPERATOR, NULL);
        printf("    \"command_auth\": {\n");
        printf("      \"null_status\": %d,\n", (int)null_status);
        printf("      \"valid_status\": %d,\n", (int)valid_status);
        printf("      \"replay_status\": %d,\n", (int)replay_status);
        printf("      \"wrong_role_status\": %d,\n", (int)wrong_role_status);
        printf("      \"stale_status\": %d,\n", (int)stale_status);
        printf("      \"future_status\": %d,\n", (int)future_status);
        printf("      \"tampered_status\": %d,\n", (int)tampered_status);
        printf("      \"last_nonce\": %" PRIu64 "\n", last_nonce);
        printf("    },\n");
    }

    /* 9. Termination latch, ground reset, and re-arm. */
    {
        fcc_hal_sim_t sim;
        fcc_hal_t hal;
        fcc_system_t system;
        fcc_system_inputs_t inputs;
        fcc_authenticated_command_t command;
        fcc_status_t apply_status;
        fcc_status_t step_status;
        fcc_status_t reset_air_status;
        fcc_status_t reset_unauth_status;
        fcc_status_t reset_role_status;
        fcc_status_t reset_ok_status;
        fcc_status_t rearm_status;
        fcc_status_t post_reset_step_status;
        bool latched_after_termination;
        bool valid_while_latched;

        fcc_hal_sim_init(&sim);
        hal = fcc_hal_sim_interface(&sim);
        healthy_inputs_init(&inputs);
        (void)fcc_system_init(&system, &config, &hal, 8008u, 1700000000000u);
        (void)fcc_system_arm(&system);
        (void)fcc_system_step(&system, &inputs, NULL);
        sign_command(&command, FCC_CMD_TERMINATION, 1000u, 1u);
        apply_status = fcc_system_apply_command(&system, &command, SCENARIO_KEY,
                                                sizeof(SCENARIO_KEY), 1000u, FCC_ROLE_OPERATOR);
        latched_after_termination = system.termination_latched;
        step_status = fcc_system_step(&system, &inputs, NULL);
        valid_while_latched = system.last_command.valid;
        reset_air_status = fcc_system_reset_latch(&system, false, true, FCC_ROLE_OPERATOR);
        reset_unauth_status = fcc_system_reset_latch(&system, true, false, FCC_ROLE_OPERATOR);
        reset_role_status = fcc_system_reset_latch(&system, true, true, FCC_ROLE_NONE);
        reset_ok_status = fcc_system_reset_latch(&system, true, true, FCC_ROLE_OPERATOR);
        rearm_status = fcc_system_arm(&system);
        post_reset_step_status = fcc_system_step(&system, &inputs, NULL);
        printf("    \"termination_reset\": {\n");
        printf("      \"apply_status\": %d,\n", (int)apply_status);
        printf("      \"latched_after_termination\": ");
        print_bool(latched_after_termination);
        printf(",\n      \"step_status_while_latched\": %d,\n", (int)step_status);
        printf("      \"output_valid_while_latched\": ");
        print_bool(valid_while_latched);
        printf(",\n      \"reset_air_status\": %d,\n", (int)reset_air_status);
        printf("      \"reset_unauth_status\": %d,\n", (int)reset_unauth_status);
        printf("      \"reset_role_status\": %d,\n", (int)reset_role_status);
        printf("      \"reset_ok_status\": %d,\n", (int)reset_ok_status);
        printf("      \"rearm_status\": %d,\n", (int)rearm_status);
        printf("      \"post_reset_step_status\": %d,\n", (int)post_reset_step_status);
        printf("      \"armed_after_reset\": ");
        print_bool(system.armed);
        printf(",\n      \"output_valid_after_reset\": ");
        print_bool(system.last_command.valid);
        printf(",\n      \"hal_output_valid\": ");
        print_bool(sim.last_command.valid);
        printf(",\n      \"hal_write_count\": %" PRIu32 ",\n", sim.write_count);
        printf("      \"log_count\": %" PRIu32 "\n", fcc_log_count(&system.log));
        printf("    },\n");
    }

    /* 10. Log priority and overflow behaviour. */
    {
        fcc_log_t log_mixed;
        fcc_log_t log_critical;
        uint32_t index;
        fcc_status_t drop_info_status;
        fcc_status_t replace_critical_status;
        fcc_status_t overflow_critical_status;
        const fcc_log_record_t *first_mixed;
        const fcc_log_record_t *first_critical;

        fcc_log_init(&log_mixed, 8010u, config.config_hash);
        for (index = 0u; index < FCC_LOG_CAPACITY; index++) {
            (void)fcc_log_event(&log_mixed, (uint64_t)index, (uint64_t)index * 100u,
                                FCC_PART_LOG, FCC_LOG_INFO, index, "INFO");
        }
        drop_info_status = fcc_log_event(&log_mixed, 999u, 99900u, FCC_PART_LOG, FCC_LOG_INFO,
                                         999u, "DROP_INFO");
        replace_critical_status =
            fcc_log_event(&log_mixed, 1000u, 100000u, FCC_PART_HEALTH, FCC_LOG_CRITICAL,
                          1000u, "CRIT_REPLACE");
        fcc_log_init(&log_critical, 8011u, config.config_hash);
        for (index = 0u; index < FCC_LOG_CAPACITY; index++) {
            (void)fcc_log_event(&log_critical, (uint64_t)index, (uint64_t)index,
                                FCC_PART_HEALTH, FCC_LOG_CRITICAL, index, "CRIT");
        }
        overflow_critical_status =
            fcc_log_event(&log_critical, 500u, 500u, FCC_PART_HEALTH, FCC_LOG_CRITICAL,
                          900u, "CRIT_OVERFLOW");
        first_mixed = fcc_log_at(&log_mixed, 0u);
        first_critical = fcc_log_at(&log_critical, 0u);
        printf("    \"log_priority\": {\n");
        printf("      \"drop_info_status\": %d,\n", (int)drop_info_status);
        printf("      \"replace_critical_status\": %d,\n", (int)replace_critical_status);
        printf("      \"mixed_overflow_count\": %" PRIu32 ",\n", log_mixed.overflow_count);
        printf("      \"mixed_critical_dropped\": %" PRIu32 ",\n",
               log_mixed.critical_dropped);
        printf("      \"mixed_count\": %" PRIu32 ",\n", fcc_log_count(&log_mixed));
        printf("      \"mixed_first_severity\": %u,\n",
               (unsigned)(first_mixed != NULL ? first_mixed->severity : 0u));
        printf("      \"mixed_first_seq\": %" PRIu64 ",\n",
               (first_mixed != NULL ? first_mixed->seq : 0u));
        printf("      \"overflow_critical_status\": %d,\n",
               (int)overflow_critical_status);
        printf("      \"all_critical_overflow_count\": %" PRIu32 ",\n",
               log_critical.overflow_count);
        printf("      \"all_critical_dropped\": %" PRIu32 ",\n",
               log_critical.critical_dropped);
        printf("      \"all_critical_first_seq\": %" PRIu64 "\n",
               (first_critical != NULL ? first_critical->seq : 0u));
        printf("    },\n");
    }

    /* 11. Envelope clamping and non-finite command rejection. */
    {
        fcc_hal_sim_t sim;
        fcc_hal_t hal;
        fcc_system_t system;
        fcc_system_inputs_t inputs;
        fcc_status_t clamp_status;
        fcc_status_t nan_status;
        fcc_actuator_cmd_t clamped;
        fcc_actuator_cmd_t nan_output;

        fcc_hal_sim_init(&sim);
        hal = fcc_hal_sim_interface(&sim);
        healthy_inputs_init(&inputs);
        inputs.requested_command.aileron_rad = 10.0f;
        inputs.requested_command.elevator_rad = -10.0f;
        inputs.requested_command.rudder_rad = 10.0f;
        inputs.requested_command.prop_thrust_norm = 2.0f;
        inputs.requested_command.vtol_thrust_norm = -1.0f;
        inputs.requested_command.tilt_rad = 10.0f;
        (void)fcc_system_init(&system, &config, &hal, 8012u, 1700000000000u);
        (void)fcc_system_arm(&system);
        clamp_status = fcc_system_step(&system, &inputs, NULL);
        clamped = system.last_command;

        fcc_hal_sim_init(&sim);
        hal = fcc_hal_sim_interface(&sim);
        healthy_inputs_init(&inputs);
        inputs.requested_command.aileron_rad = NAN;
        (void)fcc_system_init(&system, &config, &hal, 8013u, 1700000000000u);
        (void)fcc_system_arm(&system);
        nan_status = fcc_system_step(&system, &inputs, NULL);
        nan_output = system.last_command;
        printf("    \"envelope_clamp\": {\n");
        printf("      \"clamp_status\": %d,\n", (int)clamp_status);
        printf("      \"clamped\": ");
        print_bool(clamped.clamped);
        printf(",\n      \"clamp_flags\": %" PRIu32 ",\n", clamped.clamp_flags);
        printf("      \"aileron_rad\": ");
        print_float((double)clamped.aileron_rad);
        printf(",\n      \"elevator_rad\": ");
        print_float((double)clamped.elevator_rad);
        printf(",\n      \"rudder_rad\": ");
        print_float((double)clamped.rudder_rad);
        printf(",\n      \"prop_thrust_norm\": ");
        print_float((double)clamped.prop_thrust_norm);
        printf(",\n      \"vtol_thrust_norm\": ");
        print_float((double)clamped.vtol_thrust_norm);
        printf(",\n      \"tilt_rad\": ");
        print_float((double)clamped.tilt_rad);
        printf(",\n      \"nan_status\": %d,\n", (int)nan_status);
        printf("      \"nan_output_valid\": ");
        print_bool(nan_output.valid);
        printf("\n    },\n");
    }

    /* 12. Static schedule profile exported for XML cross-check. */
    {
        const fcc_window_t *windows;
        const fcc_partition_spec_t *specs;
        uint32_t window_count = 0u;
        uint32_t index;

        windows = fcc_scheduler_window_table(&window_count);
        specs = fcc_scheduler_partition_table();
        printf("    \"schedule\": {\n");
        printf("      \"major_frame_ms\": ");
        print_float((double)FCC_MAJOR_FRAME_US / 1000.0);
        printf(",\n      \"partitions\": [");
        for (index = 0u; index < FCC_PARTITION_COUNT; index++) {
            if (index > 0u) {
                printf(", ");
            }
            printf("{\"name\": \"%s\", \"budget_ms\": ", partition_name(specs[index].partition));
            print_float((double)specs[index].budget_us / 1000.0);
            printf(", \"period_ms\": ");
            print_float((double)specs[index].period_us / 1000.0);
            printf("}");
        }
        printf("],\n      \"windows\": [");
        for (index = 0u; index < window_count; index++) {
            if (index > 0u) {
                printf(", ");
            }
            printf("{\"partition\": \"%s\", \"offset_ms\": ", partition_name(windows[index].partition));
            print_float((double)windows[index].offset_us / 1000.0);
            printf(", \"duration_ms\": ");
            print_float((double)windows[index].duration_us / 1000.0);
            printf("}");
        }
        printf("]\n    }\n");
    }

    printf("  }\n}\n");
    return 0;
}
