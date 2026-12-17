#include "fcc/fcc_config.h"
#include "fcc/fcc_hal.h"
#include "fcc/fcc_health.h"
#include "fcc/fcc_log.h"
#include "fcc/fcc_scheduler.h"
#include "fcc/fcc_security.h"
#include "fcc/fcc_system.h"
#include "fcc/fcc_types.h"
#include "fcc/fcc_watchdog.h"

#include <float.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int g_checks = 0;
static int g_failures = 0;

#define CHECK(condition)                                                                   \
    do {                                                                                   \
        g_checks++;                                                                        \
        if (!(condition)) {                                                                \
            g_failures++;                                                                  \
            fprintf(stderr, "FAIL %s:%d: %s\n", __FILE__, __LINE__, #condition);          \
        }                                                                                  \
    } while (0)

#define CHECK_STATUS(expression, expected)                                                 \
    do {                                                                                   \
        fcc_status_t check_status_value = (expression);                                    \
        g_checks++;                                                                        \
        if (check_status_value != (expected)) {                                            \
            g_failures++;                                                                  \
            fprintf(stderr, "FAIL %s:%d: %s -> %d, expected %d\n", __FILE__, __LINE__,    \
                    #expression, (int)check_status_value, (int)(expected));                \
        }                                                                                  \
    } while (0)

static const uint8_t TEST_KEY[16] = {'p', '8', '-', 't', 'e', 's', 't', '-', 'k', 'e',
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

static bool replace_text(char *text, size_t capacity, const char *needle,
                         const char *replacement)
{
    char *position = strstr(text, needle);
    size_t offset;
    size_t needle_length;
    size_t replacement_length;
    size_t tail_length;

    if (position == NULL) {
        return false;
    }
    offset = (size_t)(position - text);
    needle_length = strlen(needle);
    replacement_length = strlen(replacement);
    tail_length = strlen(text + offset + needle_length);
    if ((offset + replacement_length + tail_length + 1u) > capacity) {
        return false;
    }
    memmove(text + offset + replacement_length, text + offset + needle_length,
            tail_length + 1u);
    memcpy(text + offset, replacement, replacement_length);
    return true;
}

static fcc_status_t parse_default_config(fcc_config_t *config)
{
    char text[FCC_CONFIG_TEXT_MAX];
    size_t length = 0u;

    if (!load_text(text, sizeof(text), &length)) {
        return FCC_ERR_FORMAT;
    }
    return fcc_config_parse(config, text, length, FCC_CONFIG_VERSION);
}

static size_t hex_nibble(char ch)
{
    if ((ch >= '0') && (ch <= '9')) {
        return (size_t)(ch - '0');
    }
    if ((ch >= 'a') && (ch <= 'f')) {
        return (size_t)(10 + (ch - 'a'));
    }
    return (size_t)(10 + (ch - 'A'));
}

static bool bytes_equal_hex(const uint8_t *data, size_t length, const char *hex)
{
    size_t index;

    if (strlen(hex) != (2u * length)) {
        return false;
    }
    for (index = 0u; index < length; index++) {
        size_t high = hex_nibble(hex[2u * index]);
        size_t low = hex_nibble(hex[(2u * index) + 1u]);
        uint8_t expected = (uint8_t)((high << 4) | low);
        if (data[index] != expected) {
            return false;
        }
    }
    return true;
}

static fcc_health_inputs_t healthy_inputs(void)
{
    fcc_health_inputs_t inputs;

    inputs.sensor_valid = true;
    inputs.nav_valid = true;
    inputs.actuator_valid = true;
    inputs.power_ok = true;
    inputs.geofence_ok = true;
    inputs.config_valid = true;
    return inputs;
}

static fcc_system_inputs_t nominal_system_inputs(void)
{
    fcc_system_inputs_t inputs;

    inputs.health_inputs = healthy_inputs();
    inputs.heartbeat_mask = 0x3Fu;
    inputs.required_mask = 0u;
    inputs.frame_elapsed_ms = 100u;
    inputs.requested_command.aileron_rad = 0.1f;
    inputs.requested_command.elevator_rad = -0.2f;
    inputs.requested_command.rudder_rad = 0.05f;
    inputs.requested_command.prop_thrust_norm = 0.5f;
    inputs.requested_command.vtol_thrust_norm = 0.2f;
    inputs.requested_command.tilt_rad = 0.7f;
    inputs.requested_command.valid = true;
    inputs.requested_command.clamped = false;
    inputs.requested_command.clamp_flags = 0u;
    return inputs;
}

static void expect_config_range(fcc_config_t config)
{
    CHECK_STATUS(fcc_config_validate(&config, FCC_CONFIG_SCHEMA_VERSION, FCC_CONFIG_VERSION),
                 FCC_ERR_RANGE);
    CHECK(!config.valid);
}

static void test_types_and_config(void)
{
    fcc_config_t config;
    fcc_config_t changed;
    char text[FCC_CONFIG_TEXT_MAX];
    size_t length = 0u;

    CHECK(strcmp(fcc_status_string(FCC_OK), "OK") == 0);
    CHECK(strcmp(fcc_status_string(FCC_ERR_ARGUMENT), "ARGUMENT") == 0);
    CHECK(strcmp(fcc_status_string(FCC_ERR_RANGE), "RANGE") == 0);
    CHECK(strcmp(fcc_status_string(FCC_ERR_VERSION), "VERSION") == 0);
    CHECK(strcmp(fcc_status_string(FCC_ERR_FORMAT), "FORMAT") == 0);
    CHECK(strcmp(fcc_status_string(FCC_ERR_AUTH), "AUTH") == 0);
    CHECK(strcmp(fcc_status_string(FCC_ERR_STALE), "STALE") == 0);
    CHECK(strcmp(fcc_status_string(FCC_ERR_REPLAY), "REPLAY") == 0);
    CHECK(strcmp(fcc_status_string(FCC_ERR_STATE), "STATE") == 0);
    CHECK(strcmp(fcc_status_string(FCC_ERR_TIMING), "TIMING") == 0);
    CHECK(strcmp(fcc_status_string(FCC_ERR_TIMEOUT), "TIMEOUT") == 0);
    CHECK(strcmp(fcc_status_string(FCC_ERR_HAL), "HAL") == 0);
    CHECK(strcmp(fcc_status_string(FCC_ERR_OVERFLOW), "OVERFLOW") == 0);
    CHECK(strcmp(fcc_status_string((fcc_status_t)99), "UNKNOWN") == 0);
    CHECK(strcmp(fcc_health_string(FCC_HEALTH_NOMINAL), "NOMINAL") == 0);
    CHECK(strcmp(fcc_health_string(FCC_HEALTH_DEGRADED), "DEGRADED") == 0);
    CHECK(strcmp(fcc_health_string(FCC_HEALTH_CRITICAL), "CRITICAL") == 0);
    CHECK(strcmp(fcc_health_string(FCC_HEALTH_INVALID), "INVALID") == 0);
    CHECK(strcmp(fcc_health_string((fcc_health_state_t)77), "UNKNOWN") == 0);
    CHECK(fcc_float_is_finite(1.5f));
    CHECK(fcc_float_is_finite(-FLT_MAX));
    CHECK(!fcc_float_is_finite(NAN));
    CHECK(!fcc_float_is_finite(INFINITY));
    CHECK(!fcc_float_is_finite(-INFINITY));

    fcc_config_init_defaults(NULL);
    fcc_config_init_defaults(&config);
    CHECK(!config.valid);
    CHECK(fcc_config_hash(NULL) == 0u);
    CHECK_STATUS(parse_default_config(&config), FCC_OK);
    CHECK(config.valid);
    CHECK(config.config_hash != 0u);
    CHECK(config.schema_version == FCC_CONFIG_SCHEMA_VERSION);
    CHECK(config.config_version == FCC_CONFIG_VERSION);
    CHECK(config.major_frame_us == FCC_MAJOR_FRAME_US);
    CHECK(config.watchdog_timeout_ms == 150u);
    CHECK(config.config_hash == fcc_config_hash(&config));

    CHECK(!load_text(NULL, sizeof(text), &length));
    CHECK(!load_text(text, 1u, &length));
    CHECK(load_text(text, sizeof(text), NULL));
    CHECK_STATUS(fcc_config_parse(NULL, text, 10u, FCC_CONFIG_VERSION), FCC_ERR_ARGUMENT);
    CHECK_STATUS(fcc_config_parse(&config, NULL, 10u, FCC_CONFIG_VERSION), FCC_ERR_ARGUMENT);
    CHECK_STATUS(fcc_config_parse(&config, text, 0u, FCC_CONFIG_VERSION), FCC_ERR_ARGUMENT);
    CHECK_STATUS(fcc_config_parse(&config, text, FCC_CONFIG_TEXT_MAX + 1u, FCC_CONFIG_VERSION),
                 FCC_ERR_ARGUMENT);
    CHECK_STATUS(fcc_config_validate(NULL, 1u, 1u), FCC_ERR_ARGUMENT);

    CHECK(load_text(text, sizeof(text), NULL));
    CHECK(replace_text(text, sizeof(text), "config_version=1", "config_version=2"));
    CHECK_STATUS(fcc_config_parse(&config, text, strlen(text), FCC_CONFIG_VERSION),
                 FCC_ERR_VERSION);
    CHECK(!config.valid);

    CHECK(load_text(text, sizeof(text), NULL));
    CHECK(replace_text(text, sizeof(text), "schema_version=1", "schema_version=2"));
    CHECK_STATUS(fcc_config_parse(&config, text, strlen(text), FCC_CONFIG_VERSION),
                 FCC_ERR_VERSION);

    CHECK(load_text(text, sizeof(text), NULL));
    CHECK(replace_text(text, sizeof(text), "aircraft_mass_kg=25.0", "aircraft_mass_kg=0.5"));
    CHECK_STATUS(fcc_config_parse(&config, text, strlen(text), FCC_CONFIG_VERSION),
                 FCC_ERR_RANGE);

    CHECK(load_text(text, sizeof(text), NULL));
    CHECK(replace_text(text, sizeof(text), "aircraft_mass_kg=25.0", "aircraft_mass_kg=notanumber"));
    CHECK_STATUS(fcc_config_parse(&config, text, strlen(text), FCC_CONFIG_VERSION),
                 FCC_ERR_FORMAT);

    CHECK(load_text(text, sizeof(text), NULL));
    CHECK(replace_text(text, sizeof(text), "major_frame_us=100000", "major_frame_us=abc"));
    CHECK_STATUS(fcc_config_parse(&config, text, strlen(text), FCC_CONFIG_VERSION),
                 FCC_ERR_FORMAT);

    CHECK(load_text(text, sizeof(text), NULL));
    CHECK(replace_text(text, sizeof(text), "aircraft_mass_kg=25.0", "aircraft_mass_kg=NaN"));
    CHECK_STATUS(fcc_config_parse(&config, text, strlen(text), FCC_CONFIG_VERSION),
                 FCC_ERR_FORMAT);

    CHECK(load_text(text, sizeof(text), NULL));
    CHECK(replace_text(text, sizeof(text), "aircraft_mass_kg=25.0", "aircraft_mass_kg"));
    CHECK_STATUS(fcc_config_parse(&config, text, strlen(text), FCC_CONFIG_VERSION),
                 FCC_ERR_FORMAT);

    CHECK(load_text(text, sizeof(text), NULL));
    {
        size_t base = strlen(text);
        if ((base + 16u) < sizeof(text)) {
            memcpy(text + base, "unknown_key=1\n", 15u);
            CHECK_STATUS(fcc_config_parse(&config, text, base + 14u, FCC_CONFIG_VERSION),
                         FCC_ERR_FORMAT);
        }
    }

    CHECK(load_text(text, sizeof(text), NULL));
    {
        size_t base = strlen(text);
        memcpy(text + base, "schema_version=1\n", 17u);
        CHECK_STATUS(fcc_config_parse(&config, text, base + 17u, FCC_CONFIG_VERSION),
                     FCC_ERR_FORMAT);
    }

    CHECK(load_text(text, sizeof(text), NULL));
    memcpy(text, "\n# comment only\n", 16u);
    CHECK_STATUS(fcc_config_parse(&config, text, 16u, FCC_CONFIG_VERSION), FCC_ERR_FORMAT);
    memcpy(text, "a=b\n", 5u);
    CHECK_STATUS(fcc_config_parse(&config, text, 4u, FCC_CONFIG_VERSION), FCC_ERR_FORMAT);
    memcpy(text, "=1\n", 4u);
    CHECK_STATUS(fcc_config_parse(&config, text, 3u, FCC_CONFIG_VERSION), FCC_ERR_FORMAT);
    memcpy(text, "key=\n", 6u);
    CHECK_STATUS(fcc_config_parse(&config, text, 5u, FCC_CONFIG_VERSION), FCC_ERR_FORMAT);

    CHECK_STATUS(parse_default_config(&config), FCC_OK);

    changed = config;
    changed.major_frame_us = 0u;
    expect_config_range(changed);
    changed = config;
    changed.aircraft_mass_kg = NAN;
    expect_config_range(changed);
    changed = config;
    changed.cg_offset_m = INFINITY;
    expect_config_range(changed);
    changed = config;
    changed.min_airspeed_mps = NAN;
    expect_config_range(changed);
    changed = config;
    changed.max_airspeed_mps = NAN;
    expect_config_range(changed);
    changed = config;
    changed.min_altitude_m = NAN;
    expect_config_range(changed);
    changed = config;
    changed.max_altitude_m = NAN;
    expect_config_range(changed);
    changed = config;
    changed.max_bank_rad = NAN;
    expect_config_range(changed);
    changed = config;
    changed.max_pitch_rad = NAN;
    expect_config_range(changed);
    changed = config;
    changed.aileron_limit_rad = NAN;
    expect_config_range(changed);
    changed = config;
    changed.elevator_limit_rad = NAN;
    expect_config_range(changed);
    changed = config;
    changed.rudder_limit_rad = NAN;
    expect_config_range(changed);
    changed = config;
    changed.tilt_min_rad = NAN;
    expect_config_range(changed);
    changed = config;
    changed.tilt_max_rad = NAN;
    expect_config_range(changed);
    changed = config;
    changed.min_nav_confidence = NAN;
    expect_config_range(changed);
    changed = config;
    changed.max_nav_uncertainty_m = NAN;
    expect_config_range(changed);

    changed = config;
    changed.aircraft_mass_kg = 0.5f;
    expect_config_range(changed);
    changed = config;
    changed.aircraft_mass_kg = 201.0f;
    expect_config_range(changed);
    changed = config;
    changed.cg_offset_m = -0.6f;
    expect_config_range(changed);
    changed = config;
    changed.cg_offset_m = 0.6f;
    expect_config_range(changed);
    changed = config;
    changed.min_airspeed_mps = -1.0f;
    expect_config_range(changed);
    changed = config;
    changed.max_airspeed_mps = 81.0f;
    expect_config_range(changed);
    changed = config;
    changed.max_airspeed_mps = changed.min_airspeed_mps;
    expect_config_range(changed);
    changed = config;
    changed.min_altitude_m = -501.0f;
    expect_config_range(changed);
    changed = config;
    changed.max_altitude_m = 15001.0f;
    expect_config_range(changed);
    changed = config;
    changed.max_altitude_m = changed.min_altitude_m;
    expect_config_range(changed);
    changed = config;
    changed.max_bank_rad = 0.0f;
    expect_config_range(changed);
    changed = config;
    changed.max_bank_rad = 2.0f;
    expect_config_range(changed);
    changed = config;
    changed.max_pitch_rad = 0.0f;
    expect_config_range(changed);
    changed = config;
    changed.max_pitch_rad = 2.0f;
    expect_config_range(changed);
    changed = config;
    changed.aileron_limit_rad = 0.0f;
    expect_config_range(changed);
    changed = config;
    changed.aileron_limit_rad = 1.1f;
    expect_config_range(changed);
    changed = config;
    changed.elevator_limit_rad = 0.0f;
    expect_config_range(changed);
    changed = config;
    changed.elevator_limit_rad = 1.1f;
    expect_config_range(changed);
    changed = config;
    changed.rudder_limit_rad = 0.0f;
    expect_config_range(changed);
    changed = config;
    changed.rudder_limit_rad = 1.1f;
    expect_config_range(changed);
    changed = config;
    changed.tilt_min_rad = -0.1f;
    expect_config_range(changed);
    changed = config;
    changed.tilt_max_rad = 1.7f;
    expect_config_range(changed);
    changed = config;
    changed.tilt_max_rad = changed.tilt_min_rad;
    expect_config_range(changed);
    changed = config;
    changed.min_nav_confidence = -0.1f;
    expect_config_range(changed);
    changed = config;
    changed.min_nav_confidence = 1.1f;
    expect_config_range(changed);
    changed = config;
    changed.max_nav_uncertainty_m = 0.0f;
    expect_config_range(changed);
    changed = config;
    changed.max_nav_uncertainty_m = 1001.0f;
    expect_config_range(changed);
    changed = config;
    changed.watchdog_timeout_ms = 99u;
    expect_config_range(changed);
    changed = config;
    changed.watchdog_timeout_ms = 1001u;
    expect_config_range(changed);
    changed = config;
    changed.watchdog_max_missed_frames = 0u;
    expect_config_range(changed);
    changed = config;
    changed.watchdog_max_missed_frames = 11u;
    expect_config_range(changed);

    changed = config;
    changed.schema_version = 2u;
    CHECK_STATUS(fcc_config_validate(&changed, FCC_CONFIG_SCHEMA_VERSION, FCC_CONFIG_VERSION),
                 FCC_ERR_VERSION);
    changed = config;
    changed.config_version = 2u;
    CHECK_STATUS(fcc_config_validate(&changed, FCC_CONFIG_SCHEMA_VERSION, FCC_CONFIG_VERSION),
                 FCC_ERR_VERSION);
    CHECK_STATUS(fcc_config_validate(&config, FCC_CONFIG_SCHEMA_VERSION, FCC_CONFIG_VERSION),
                 FCC_OK);
}

static void test_health(void)
{
    fcc_health_inputs_t inputs = healthy_inputs();

    CHECK(fcc_health_evaluate(NULL) == FCC_HEALTH_INVALID);
    CHECK(fcc_health_evaluate(&inputs) == FCC_HEALTH_NOMINAL);
    inputs.sensor_valid = false;
    CHECK(fcc_health_evaluate(&inputs) == FCC_HEALTH_DEGRADED);
    inputs.sensor_valid = true;
    inputs.nav_valid = false;
    CHECK(fcc_health_evaluate(&inputs) == FCC_HEALTH_CRITICAL);
    inputs.nav_valid = true;
    inputs.actuator_valid = false;
    CHECK(fcc_health_evaluate(&inputs) == FCC_HEALTH_CRITICAL);
    inputs.actuator_valid = true;
    inputs.power_ok = false;
    CHECK(fcc_health_evaluate(&inputs) == FCC_HEALTH_CRITICAL);
    inputs.power_ok = true;
    inputs.geofence_ok = false;
    CHECK(fcc_health_evaluate(&inputs) == FCC_HEALTH_CRITICAL);
    inputs.geofence_ok = true;
    inputs.config_valid = false;
    CHECK(fcc_health_evaluate(&inputs) == FCC_HEALTH_INVALID);
}

static void test_scheduler(void)
{
    fcc_scheduler_t scheduler;
    fcc_window_trace_t trace[FCC_WINDOW_COUNT];
    uint32_t window_count = 0u;
    size_t count = 0u;
    const fcc_window_t *windows;
    const fcc_partition_spec_t *specs;
    uint32_t index;
    uint32_t expected_offset = 0u;

    fcc_scheduler_init(NULL);
    fcc_scheduler_init(&scheduler);
    windows = fcc_scheduler_window_table(&window_count);
    CHECK(windows != NULL);
    CHECK(window_count == FCC_WINDOW_COUNT);
    CHECK(fcc_scheduler_window_table(NULL) == windows);
    specs = fcc_scheduler_partition_table();
    CHECK(specs != NULL);
    CHECK(specs[0].period_us == 20000u);
    CHECK(specs[FCC_PART_LOG].budget_us == 25000u);
    for (index = 0u; index < window_count; index++) {
        CHECK(windows[index].offset_us == expected_offset);
        expected_offset += windows[index].duration_us;
    }
    CHECK(expected_offset == FCC_MAJOR_FRAME_US);

    CHECK_STATUS(fcc_scheduler_run_frame(NULL, NULL, NULL, 0u, NULL), FCC_ERR_ARGUMENT);
    CHECK_STATUS(fcc_scheduler_run_frame(&scheduler, NULL, trace, FCC_WINDOW_COUNT - 1u, &count),
                 FCC_ERR_ARGUMENT);
    CHECK_STATUS(fcc_scheduler_run_frame(&scheduler, NULL, trace, FCC_WINDOW_COUNT, NULL),
                 FCC_ERR_ARGUMENT);
    count = 0u;
    CHECK_STATUS(fcc_scheduler_run_frame(&scheduler, NULL, NULL, 0u, &count), FCC_ERR_ARGUMENT);

    count = 0u;
    for (index = 0u; index < 10u; index++) {
        CHECK_STATUS(fcc_scheduler_run_frame(&scheduler, NULL, trace, FCC_WINDOW_COUNT, &count),
                     FCC_OK);
        CHECK(count == FCC_WINDOW_COUNT);
        CHECK(trace[0].frame_index == index);
        CHECK(trace[0].window_index == 0u);
        CHECK(trace[0].partition == FCC_PART_SENSOR);
        CHECK(trace[0].execution_us == 3000u);
        CHECK(!trace[0].deadline_miss);
        CHECK(trace[1].execution_us == 3000u);
        CHECK(trace[2].execution_us == 2250u);
        CHECK(trace[3].execution_us == 1500u);
        CHECK(trace[5].execution_us == 3750u);
    }
    CHECK(scheduler.frames_completed == 10u);
    CHECK(scheduler.dispatches == 300u);
    CHECK(scheduler.deadline_misses == 0u);
    CHECK(scheduler.budget_violations == 0u);
    CHECK(scheduler.elapsed_us == 1000000u);
    CHECK(!scheduler.timing_fault);

    fcc_scheduler_init(&scheduler);
    {
        const uint32_t executions[FCC_PARTITION_COUNT] = {3000u, 5000u, 2250u,
                                                          1500u, 1500u, 3750u};
        for (index = 0u; index < 10u; index++) {
            fcc_status_t status = fcc_scheduler_run_frame(&scheduler, executions, trace,
                                                          FCC_WINDOW_COUNT, &count);
            CHECK(status == FCC_ERR_TIMING);
        }
        CHECK(scheduler.frames_completed == 10u);
        CHECK(scheduler.deadline_misses == 50u);
        CHECK(scheduler.budget_violations == 10u);
        CHECK(scheduler.max_overrun_us == 1000u);
        CHECK(scheduler.misses_by_partition[FCC_PART_NAV] == 50u);
        CHECK(scheduler.overruns[FCC_PART_NAV] == 50000u);
        CHECK(scheduler.dispatches_by_partition[FCC_PART_NAV] == 50u);
        CHECK(scheduler.timing_fault);
        CHECK(trace[1].deadline_miss);
        CHECK(trace[2].deadline_miss == false);
    }
}

static void test_watchdog(void)
{
    fcc_watchdog_t watchdog;

    fcc_watchdog_init(NULL, 150u, 2u);
    fcc_watchdog_force_fault(NULL, 1u);
    CHECK(!fcc_watchdog_gate_ok(NULL));
    CHECK_STATUS(fcc_watchdog_step(NULL, 100u, 0x3Fu, 0x3Fu, true, FCC_HEALTH_NOMINAL, true),
                 FCC_ERR_ARGUMENT);
    CHECK_STATUS(fcc_watchdog_reset(NULL, true, true), FCC_ERR_ARGUMENT);

    fcc_watchdog_init(&watchdog, 0u, 2u);
    CHECK_STATUS(fcc_watchdog_step(&watchdog, 100u, 0x3Fu, 0x3Fu, true, FCC_HEALTH_NOMINAL, true),
                 FCC_ERR_ARGUMENT);
    fcc_watchdog_init(&watchdog, 150u, 0u);
    CHECK_STATUS(fcc_watchdog_step(&watchdog, 100u, 0x3Fu, 0x3Fu, true, FCC_HEALTH_NOMINAL, true),
                 FCC_ERR_ARGUMENT);

    fcc_watchdog_init(&watchdog, 150u, 2u);
    CHECK(!watchdog.gate_ok);
    CHECK_STATUS(fcc_watchdog_step(&watchdog, 100u, 0x3Fu, 0x3Fu, true, FCC_HEALTH_NOMINAL, true),
                 FCC_OK);
    CHECK(fcc_watchdog_gate_ok(&watchdog));
    CHECK(watchdog.frame_count == 1u);

    CHECK_STATUS(fcc_watchdog_step(&watchdog, 100u, 0x37u, 0x3Fu, true, FCC_HEALTH_NOMINAL, true),
                 FCC_OK);
    CHECK(watchdog.consecutive_missed_frames == 1u);
    CHECK(watchdog.total_missed_frames == 1u);
    CHECK(watchdog.last_missed_mask == 0x08u);
    CHECK(fcc_watchdog_gate_ok(&watchdog));
    CHECK_STATUS(fcc_watchdog_step(&watchdog, 100u, 0x3Fu, 0x3Fu, true, FCC_HEALTH_NOMINAL, true),
                 FCC_OK);
    CHECK(watchdog.consecutive_missed_frames == 0u);
    CHECK(watchdog.last_missed_mask == 0u);

    CHECK_STATUS(fcc_watchdog_step(&watchdog, 100u, 0x37u, 0x3Fu, true, FCC_HEALTH_NOMINAL, true),
                 FCC_OK);
    CHECK_STATUS(fcc_watchdog_step(&watchdog, 100u, 0x37u, 0x3Fu, true, FCC_HEALTH_NOMINAL, true),
                 FCC_OK);
    CHECK((watchdog.fault_flags & FCC_WATCHDOG_FAULT_HEARTBEAT) == 0u);
    CHECK_STATUS(fcc_watchdog_step(&watchdog, 100u, 0x37u, 0x3Fu, true, FCC_HEALTH_NOMINAL, true),
                 FCC_ERR_STATE);
    CHECK((watchdog.fault_flags & FCC_WATCHDOG_FAULT_HEARTBEAT) != 0u);
    CHECK(!fcc_watchdog_gate_ok(&watchdog));
    CHECK_STATUS(fcc_watchdog_reset(&watchdog, false, true), FCC_ERR_STATE);
    CHECK_STATUS(fcc_watchdog_reset(&watchdog, true, false), FCC_ERR_AUTH);
    CHECK_STATUS(fcc_watchdog_reset(&watchdog, true, true), FCC_OK);
    CHECK(!watchdog.fault_latched);
    CHECK(!watchdog.gate_ok);
    CHECK(watchdog.fault_flags == FCC_WATCHDOG_FAULT_NONE);
    CHECK_STATUS(fcc_watchdog_step(&watchdog, 100u, 0x3Fu, 0x3Fu, true, FCC_HEALTH_NOMINAL, true),
                 FCC_OK);
    CHECK(fcc_watchdog_gate_ok(&watchdog));
    CHECK_STATUS(fcc_watchdog_reset(&watchdog, true, true), FCC_OK);

    fcc_watchdog_init(&watchdog, 150u, 2u);
    CHECK_STATUS(fcc_watchdog_step(&watchdog, 151u, 0x3Fu, 0x3Fu, true, FCC_HEALTH_NOMINAL, true),
                 FCC_ERR_STATE);
    CHECK((watchdog.fault_flags & FCC_WATCHDOG_FAULT_TIMEOUT) != 0u);

    fcc_watchdog_init(&watchdog, 150u, 2u);
    CHECK_STATUS(fcc_watchdog_step(&watchdog, 100u, 0x3Fu, 0x3Fu, false, FCC_HEALTH_NOMINAL, true),
                 FCC_ERR_STATE);
    CHECK((watchdog.fault_flags & FCC_WATCHDOG_FAULT_SCHEDULER) != 0u);

    fcc_watchdog_init(&watchdog, 150u, 2u);
    CHECK_STATUS(
        fcc_watchdog_step(&watchdog, 100u, 0x3Fu, 0x3Fu, true, FCC_HEALTH_CRITICAL, true),
        FCC_ERR_STATE);
    CHECK((watchdog.fault_flags & FCC_WATCHDOG_FAULT_HEALTH) != 0u);

    fcc_watchdog_init(&watchdog, 150u, 2u);
    CHECK_STATUS(
        fcc_watchdog_step(&watchdog, 100u, 0x3Fu, 0x3Fu, true, FCC_HEALTH_INVALID, true),
        FCC_ERR_STATE);
    CHECK((watchdog.fault_flags & FCC_WATCHDOG_FAULT_HEALTH) != 0u);

    fcc_watchdog_init(&watchdog, 150u, 2u);
    CHECK_STATUS(fcc_watchdog_step(&watchdog, 100u, 0x3Fu, 0x3Fu, true, FCC_HEALTH_NOMINAL, false),
                 FCC_ERR_STATE);
    CHECK((watchdog.fault_flags & FCC_WATCHDOG_FAULT_CONFIG) != 0u);

    fcc_watchdog_init(&watchdog, 150u, 2u);
    fcc_watchdog_force_fault(&watchdog, 0u);
    CHECK(!watchdog.fault_latched);
    fcc_watchdog_force_fault(&watchdog, FCC_WATCHDOG_FAULT_HAL);
    CHECK(watchdog.fault_latched);
    CHECK(!fcc_watchdog_gate_ok(&watchdog));
}

static void test_security(void)
{
    uint8_t digest[FCC_SHA256_DIGEST_SIZE];
    uint8_t mac[FCC_HMAC_SHA256_DIGEST_SIZE];
    uint8_t key20[20];
    uint8_t key_long[131];
    uint8_t tag[FCC_COMMAND_TAG_SIZE];
    fcc_authenticated_command_t command;
    uint64_t last_nonce = 0u;
    size_t index;

    CHECK_STATUS(fcc_sha256(NULL, 0u, NULL), FCC_ERR_ARGUMENT);
    CHECK_STATUS(fcc_sha256((const uint8_t *)"abc", 3u, NULL), FCC_ERR_ARGUMENT);
    CHECK_STATUS(fcc_sha256(NULL, 3u, digest), FCC_ERR_ARGUMENT);
    CHECK_STATUS(fcc_sha256((const uint8_t *)"abc", 3u, digest), FCC_OK);
    CHECK(bytes_equal_hex(digest, sizeof(digest),
                          "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"));
    CHECK_STATUS(fcc_sha256(NULL, 0u, digest), FCC_OK);
    CHECK(bytes_equal_hex(digest, sizeof(digest),
                          "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"));
    {
        const char *vector =
            "abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq";
        CHECK_STATUS(fcc_sha256((const uint8_t *)vector, strlen(vector), digest), FCC_OK);
        CHECK(bytes_equal_hex(
            digest, sizeof(digest),
            "248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1"));
    }

    CHECK_STATUS(fcc_hmac_sha256(NULL, 0u, NULL, 1u, mac), FCC_ERR_ARGUMENT);
    CHECK_STATUS(fcc_hmac_sha256(NULL, 1u, (const uint8_t *)"x", 1u, mac), FCC_ERR_ARGUMENT);
    CHECK_STATUS(fcc_hmac_sha256((const uint8_t *)"k", 1u, NULL, 1u, NULL), FCC_ERR_ARGUMENT);
    for (index = 0u; index < sizeof(key20); index++) {
        key20[index] = 0x0bu;
    }
    CHECK_STATUS(fcc_hmac_sha256(key20, sizeof(key20), (const uint8_t *)"Hi There", 8u, mac),
                 FCC_OK);
    CHECK(bytes_equal_hex(mac, sizeof(mac),
                          "b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7"));
    CHECK_STATUS(fcc_hmac_sha256((const uint8_t *)"Jefe", 4u,
                                 (const uint8_t *)"what do ya want for nothing?", 28u, mac),
                 FCC_OK);
    CHECK(bytes_equal_hex(mac, sizeof(mac),
                          "5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843"));
    for (index = 0u; index < sizeof(key_long); index++) {
        key_long[index] = 0xaau;
    }
    CHECK_STATUS(fcc_hmac_sha256(key_long, sizeof(key_long),
                                 (const uint8_t *)"Test Using Larger Than Block-Size Key - Hash Key First",
                                 54u, mac),
                 FCC_OK);
    CHECK(bytes_equal_hex(mac, sizeof(mac),
                          "60e431591ee0b67f0d8a26aacbf5b77f8e0bc6213728c5140546040f0ee37f54"));
    CHECK_STATUS(fcc_hmac_sha256(NULL, 0u, (const uint8_t *)"x", 1u, mac), FCC_OK);

    command.action = FCC_CMD_TERMINATION;
    command.role = FCC_ROLE_OPERATOR;
    command.timestamp_ms = 1000u;
    command.nonce = 1u;
    CHECK_STATUS(fcc_command_tag(NULL, sizeof(TEST_KEY), &command, tag), FCC_ERR_ARGUMENT);
    CHECK_STATUS(fcc_command_tag(TEST_KEY, sizeof(TEST_KEY), NULL, tag), FCC_ERR_ARGUMENT);
    CHECK_STATUS(fcc_command_tag(TEST_KEY, sizeof(TEST_KEY), &command, NULL), FCC_ERR_ARGUMENT);
    CHECK_STATUS(fcc_command_tag(TEST_KEY, sizeof(TEST_KEY), &command, command.tag), FCC_OK);
    memcpy(tag, command.tag, sizeof(tag));

    CHECK_STATUS(fcc_command_verify(NULL, TEST_KEY, sizeof(TEST_KEY), 1000u, 3000u,
                                    FCC_ROLE_OPERATOR, &last_nonce),
                 FCC_ERR_ARGUMENT);
    CHECK_STATUS(fcc_command_verify(&command, NULL, sizeof(TEST_KEY), 1000u, 3000u,
                                    FCC_ROLE_OPERATOR, &last_nonce),
                 FCC_ERR_ARGUMENT);
    CHECK_STATUS(fcc_command_verify(&command, TEST_KEY, 0u, 1000u, 3000u, FCC_ROLE_OPERATOR,
                                    &last_nonce),
                 FCC_ERR_ARGUMENT);
    command.action = 0u;
    CHECK_STATUS(fcc_command_verify(&command, TEST_KEY, sizeof(TEST_KEY), 1000u, 3000u,
                                    FCC_ROLE_OPERATOR, &last_nonce),
                 FCC_ERR_ARGUMENT);
    command.action = 5u;
    CHECK_STATUS(fcc_command_verify(&command, TEST_KEY, sizeof(TEST_KEY), 1000u, 3000u,
                                    FCC_ROLE_OPERATOR, &last_nonce),
                 FCC_ERR_ARGUMENT);
    command.action = FCC_CMD_TERMINATION;
    CHECK_STATUS(fcc_command_verify(&command, TEST_KEY, sizeof(TEST_KEY), 1000u, 3000u,
                                    FCC_ROLE_TEST_CONDUCTOR, &last_nonce),
                 FCC_ERR_AUTH);
    command.timestamp_ms = 1001u;
    CHECK_STATUS(fcc_command_verify(&command, TEST_KEY, sizeof(TEST_KEY), 1000u, 3000u,
                                    FCC_ROLE_OPERATOR, &last_nonce),
                 FCC_ERR_STALE);
    command.timestamp_ms = 0u;
    CHECK_STATUS(fcc_command_verify(&command, TEST_KEY, sizeof(TEST_KEY), 3001u, 3000u,
                                    FCC_ROLE_OPERATOR, &last_nonce),
                 FCC_ERR_STALE);
    command.timestamp_ms = 1000u;
    last_nonce = 1u;
    CHECK_STATUS(fcc_command_verify(&command, TEST_KEY, sizeof(TEST_KEY), 1000u, 3000u,
                                    FCC_ROLE_OPERATOR, &last_nonce),
                 FCC_ERR_REPLAY);
    CHECK(last_nonce == 1u);
    last_nonce = 0u;
    command.tag[0] ^= 0xFFu;
    CHECK_STATUS(fcc_command_verify(&command, TEST_KEY, sizeof(TEST_KEY), 1000u, 3000u,
                                    FCC_ROLE_OPERATOR, &last_nonce),
                 FCC_ERR_AUTH);
    CHECK(last_nonce == 0u);
    memcpy(command.tag, tag, sizeof(tag));
    CHECK_STATUS(fcc_command_verify(&command, TEST_KEY, sizeof(TEST_KEY), 1000u, 3000u,
                                    FCC_ROLE_OPERATOR, &last_nonce),
                 FCC_OK);
    CHECK(last_nonce == 1u);
    CHECK_STATUS(fcc_command_verify(&command, TEST_KEY, sizeof(TEST_KEY), 1000u, 3000u,
                                    FCC_ROLE_OPERATOR, NULL),
                 FCC_OK);
}

static void test_log(void)
{
    fcc_log_t log;
    uint32_t index;
    const fcc_log_record_t *record;

    fcc_log_init(NULL, 1u, 2u);
    CHECK(fcc_log_count(NULL) == 0u);
    CHECK(fcc_log_at(NULL, 0u) == NULL);
    fcc_log_init(&log, 7u, 0x12345678u);
    CHECK(fcc_log_count(&log) == 0u);
    CHECK(fcc_log_at(&log, 0u) == NULL);
    CHECK_STATUS(fcc_log_event(NULL, 1u, 2u, FCC_PART_HEALTH, FCC_LOG_INFO, 1u, "X"),
                 FCC_ERR_ARGUMENT);
    CHECK_STATUS(fcc_log_event(&log, 1u, 2u, FCC_PART_HEALTH, FCC_LOG_INFO, 1u, NULL),
                 FCC_ERR_ARGUMENT);
    CHECK_STATUS(fcc_log_event(&log, 1u, 2u, FCC_PART_HEALTH, FCC_LOG_INFO, 1u, ""),
                 FCC_ERR_ARGUMENT);
    CHECK_STATUS(fcc_log_event(&log, 1u, 2u, FCC_PART_HEALTH, FCC_LOG_INFO, 1u,
                               "123456789012345678901234"),
                 FCC_ERR_ARGUMENT);
    CHECK_STATUS(fcc_log_event(&log, 1u, 2u, FCC_PART_HEALTH, (fcc_log_severity_t)9, 1u, "X"),
                 FCC_ERR_ARGUMENT);
    CHECK_STATUS(fcc_log_event(&log, 100u, 200u, FCC_PART_GNC, FCC_LOG_CAUTION, 55u,
                               "NOMINAL_EVENT"),
                 FCC_OK);
    record = fcc_log_at(&log, 0u);
    CHECK(record != NULL);
    if (record != NULL) {
        CHECK(record->seq == 1u);
        CHECK(record->utc_ms == 100u);
        CHECK(record->monotonic_us == 200u);
        CHECK(record->event_id == 55u);
        CHECK(record->config_hash == 0x12345678u);
        CHECK(record->run_id == 7u);
        CHECK(record->source == (uint16_t)FCC_PART_GNC);
        CHECK(record->severity == (uint8_t)FCC_LOG_CAUTION);
        CHECK(strcmp(record->code, "NOMINAL_EVENT") == 0);
    }

    fcc_log_init(&log, 9u, 0xABCDEF01u);
    for (index = 0u; index < FCC_LOG_CAPACITY; index++) {
        CHECK_STATUS(fcc_log_event(&log, (uint64_t)index, (uint64_t)index * 100u,
                                   FCC_PART_LOG, FCC_LOG_INFO, index, "INFO"),
                     FCC_OK);
    }
    CHECK(fcc_log_count(&log) == FCC_LOG_CAPACITY);
    CHECK(log.overflow_count == 0u);
    CHECK_STATUS(fcc_log_event(&log, 999u, 99900u, FCC_PART_LOG, FCC_LOG_INFO, 999u, "DROP"),
                 FCC_ERR_OVERFLOW);
    CHECK(log.overflow_count == 1u);
    CHECK(log.critical_dropped == 0u);
    CHECK_STATUS(fcc_log_event(&log, 1000u, 100000u, FCC_PART_HEALTH, FCC_LOG_CRITICAL, 1000u,
                               "CRITICAL_REPLACE"),
                 FCC_ERR_OVERFLOW);
    CHECK(log.overflow_count == 2u);
    CHECK(log.critical_dropped == 0u);
    record = fcc_log_at(&log, 0u);
    CHECK(record != NULL);
    if (record != NULL) {
        CHECK(record->severity == (uint8_t)FCC_LOG_CRITICAL);
        CHECK(record->event_id == 1000u);
        CHECK(record->seq == (uint64_t)(FCC_LOG_CAPACITY + 2u));
        CHECK(strcmp(record->code, "CRITICAL_REPLACE") == 0);
    }

    fcc_log_init(&log, 10u, 0x0BADF00Du);
    for (index = 0u; index < FCC_LOG_CAPACITY; index++) {
        CHECK_STATUS(fcc_log_event(&log, (uint64_t)index, (uint64_t)index,
                                   FCC_PART_HEALTH, FCC_LOG_CRITICAL, index, "CRIT"),
                     FCC_OK);
    }
    CHECK_STATUS(fcc_log_event(&log, 500u, 500u, FCC_PART_HEALTH, FCC_LOG_CRITICAL, 500u,
                               "CRIT_OVERFLOW"),
                 FCC_ERR_OVERFLOW);
    CHECK(log.critical_dropped == 1u);
    CHECK(log.overflow_count == 1u);
    record = fcc_log_at(&log, 0u);
    CHECK(record != NULL);
    if (record != NULL) {
        CHECK(record->seq == (uint64_t)(FCC_LOG_CAPACITY + 1u));
        CHECK(record->event_id == 500u);
    }
    CHECK(fcc_log_at(&log, FCC_LOG_CAPACITY) == NULL);
}

static void test_hal(void)
{
    fcc_hal_sim_t sim;
    fcc_hal_t interface;
    fcc_actuator_cmd_t command;
    fcc_config_t config;

    CHECK_STATUS(parse_default_config(&config), FCC_OK);
    fcc_hal_safe_command(NULL);
    fcc_hal_sim_init(NULL);
    fcc_hal_sim_init(&sim);
    interface = fcc_hal_sim_interface(&sim);
    CHECK(interface.context == &sim);
    CHECK(interface.write_actuators != NULL);
    CHECK_STATUS(interface.write_actuators(NULL, &command), FCC_ERR_ARGUMENT);
    CHECK_STATUS(interface.write_actuators(&sim, NULL), FCC_ERR_ARGUMENT);
    CHECK_STATUS(fcc_hal_clamp_command(NULL, &config, true), FCC_ERR_ARGUMENT);
    CHECK_STATUS(fcc_hal_clamp_command(&command, NULL, true), FCC_ERR_ARGUMENT);

    command.aileron_rad = 0.1f;
    command.elevator_rad = 0.1f;
    command.rudder_rad = 0.1f;
    command.prop_thrust_norm = 0.5f;
    command.vtol_thrust_norm = 0.5f;
    command.tilt_rad = 0.5f;
    command.valid = true;
    CHECK_STATUS(fcc_hal_clamp_command(&command, &config, false), FCC_ERR_STATE);
    CHECK(!command.valid);
    CHECK(command.aileron_rad == 0.0f);
    command.valid = false;
    CHECK_STATUS(fcc_hal_clamp_command(&command, &config, true), FCC_ERR_STATE);
    CHECK(!command.valid);

    command.valid = true;
    command.aileron_rad = NAN;
    CHECK_STATUS(fcc_hal_clamp_command(&command, &config, true), FCC_ERR_RANGE);
    CHECK(!command.valid);
    command.valid = true;
    command.aileron_rad = 0.0f;
    command.elevator_rad = INFINITY;
    CHECK_STATUS(fcc_hal_clamp_command(&command, &config, true), FCC_ERR_RANGE);
    command.valid = true;
    command.elevator_rad = 0.0f;
    command.rudder_rad = -INFINITY;
    CHECK_STATUS(fcc_hal_clamp_command(&command, &config, true), FCC_ERR_RANGE);
    command.valid = true;
    command.rudder_rad = 0.0f;
    command.prop_thrust_norm = NAN;
    CHECK_STATUS(fcc_hal_clamp_command(&command, &config, true), FCC_ERR_RANGE);
    command.valid = true;
    command.prop_thrust_norm = 0.0f;
    command.vtol_thrust_norm = INFINITY;
    CHECK_STATUS(fcc_hal_clamp_command(&command, &config, true), FCC_ERR_RANGE);
    command.valid = true;
    command.vtol_thrust_norm = 0.0f;
    command.tilt_rad = NAN;
    CHECK_STATUS(fcc_hal_clamp_command(&command, &config, true), FCC_ERR_RANGE);

    command.valid = true;
    command.aileron_rad = 0.0f;
    command.elevator_rad = 0.0f;
    command.rudder_rad = 0.0f;
    command.prop_thrust_norm = 0.5f;
    command.vtol_thrust_norm = 0.5f;
    command.tilt_rad = 0.5f;
    CHECK_STATUS(fcc_hal_clamp_command(&command, &config, true), FCC_OK);
    CHECK(!command.clamped);
    CHECK(command.clamp_flags == 0u);

    command.aileron_rad = -10.0f;
    command.elevator_rad = -10.0f;
    command.rudder_rad = -10.0f;
    command.prop_thrust_norm = -1.0f;
    command.vtol_thrust_norm = -1.0f;
    command.tilt_rad = -1.0f;
    CHECK_STATUS(fcc_hal_clamp_command(&command, &config, true), FCC_OK);
    CHECK(command.clamped);
    CHECK((command.clamp_flags & FCC_CLAMP_AILERON) != 0u);
    CHECK((command.clamp_flags & FCC_CLAMP_ELEVATOR) != 0u);
    CHECK((command.clamp_flags & FCC_CLAMP_RUDDER) != 0u);
    CHECK((command.clamp_flags & FCC_CLAMP_PROP) != 0u);
    CHECK((command.clamp_flags & FCC_CLAMP_VTOL) != 0u);
    CHECK((command.clamp_flags & FCC_CLAMP_TILT) != 0u);
    CHECK(command.aileron_rad == -config.aileron_limit_rad);
    CHECK(command.elevator_rad == -config.elevator_limit_rad);
    CHECK(command.rudder_rad == -config.rudder_limit_rad);
    CHECK(command.prop_thrust_norm == 0.0f);
    CHECK(command.vtol_thrust_norm == 0.0f);
    CHECK(command.tilt_rad == config.tilt_min_rad);

    command.aileron_rad = 10.0f;
    command.elevator_rad = 10.0f;
    command.rudder_rad = 10.0f;
    command.prop_thrust_norm = 2.0f;
    command.vtol_thrust_norm = 2.0f;
    command.tilt_rad = 10.0f;
    CHECK_STATUS(fcc_hal_clamp_command(&command, &config, true), FCC_OK);
    CHECK(command.clamped);
    CHECK(command.aileron_rad == config.aileron_limit_rad);
    CHECK(command.elevator_rad == config.elevator_limit_rad);
    CHECK(command.rudder_rad == config.rudder_limit_rad);
    CHECK(command.prop_thrust_norm == 1.0f);
    CHECK(command.vtol_thrust_norm == 1.0f);
    CHECK(command.tilt_rad == config.tilt_max_rad);

    sim.fail_next = true;
    CHECK_STATUS(fcc_hal_sim_write(&sim, &command), FCC_ERR_HAL);
    CHECK(sim.rejected_count == 1u);
    CHECK(sim.write_count == 0u);
    CHECK_STATUS(fcc_hal_sim_write(&sim, &command), FCC_OK);
    CHECK(sim.write_count == 1u);
    CHECK(sim.last_command.aileron_rad == command.aileron_rad);
    CHECK(fcc_hal_sim_interface(NULL).context == NULL);
}

static void test_system(void)
{
    fcc_config_t config;
    fcc_hal_sim_t sim;
    fcc_hal_t interface;
    fcc_system_t system;
    fcc_system_inputs_t inputs;
    fcc_authenticated_command_t command;
    uint64_t now_ms = 1000u;
    uint32_t index;

    CHECK_STATUS(parse_default_config(&config), FCC_OK);
    fcc_hal_sim_init(&sim);
    interface = fcc_hal_sim_interface(&sim);
    CHECK_STATUS(fcc_system_init(NULL, &config, &interface, 1u, 1000000u), FCC_ERR_ARGUMENT);
    CHECK_STATUS(fcc_system_init(&system, NULL, &interface, 1u, 1000000u), FCC_ERR_ARGUMENT);
    CHECK_STATUS(fcc_system_init(&system, &config, &interface, 42u, 1000000u), FCC_OK);
    CHECK_STATUS(fcc_system_arm(NULL), FCC_ERR_ARGUMENT);
    CHECK_STATUS(fcc_system_arm(&system), FCC_OK);
    CHECK(system.armed);
    CHECK(system.utc_ms == 1000000u);
    CHECK(fcc_system_step(NULL, NULL, NULL) == FCC_ERR_ARGUMENT);
    CHECK(fcc_system_step(&system, NULL, NULL) == FCC_ERR_ARGUMENT);

    inputs = nominal_system_inputs();
    for (index = 0u; index < 10u; index++) {
        CHECK_STATUS(fcc_system_step(&system, &inputs, NULL), FCC_OK);
    }
    CHECK(system.frame_index == 10u);
    CHECK(system.scheduler.frames_completed == 10u);
    CHECK(system.scheduler.dispatches == 300u);
    CHECK(system.utc_ms == 1001000u);
    CHECK(system.monotonic_us == 1000000u);
    CHECK(system.last_command.valid);
    CHECK(system.last_command.aileron_rad == inputs.requested_command.aileron_rad);
    CHECK(sim.write_count == 10u);
    CHECK(sim.last_command.valid);
    CHECK(fcc_watchdog_gate_ok(&system.watchdog));

    inputs.requested_command.aileron_rad = 10.0f;
    inputs.requested_command.elevator_rad = -10.0f;
    inputs.requested_command.rudder_rad = 10.0f;
    inputs.requested_command.prop_thrust_norm = 2.0f;
    inputs.requested_command.vtol_thrust_norm = -1.0f;
    inputs.requested_command.tilt_rad = 10.0f;
    CHECK_STATUS(fcc_system_step(&system, &inputs, NULL), FCC_OK);
    CHECK(system.last_command.clamped);
    CHECK(system.last_command.aileron_rad == config.aileron_limit_rad);
    CHECK(system.last_command.elevator_rad == -config.elevator_limit_rad);
    CHECK(system.last_command.rudder_rad == config.rudder_limit_rad);
    CHECK(system.last_command.prop_thrust_norm == 1.0f);
    CHECK(system.last_command.vtol_thrust_norm == 0.0f);
    CHECK(system.last_command.tilt_rad == config.tilt_max_rad);
    inputs = nominal_system_inputs();

    inputs.health_inputs.sensor_valid = false;
    CHECK_STATUS(fcc_system_step(&system, &inputs, NULL), FCC_OK);
    CHECK(system.health_state == FCC_HEALTH_DEGRADED);
    CHECK(system.last_command.valid);
    inputs = nominal_system_inputs();

    CHECK_STATUS(fcc_system_reset_latch(NULL, true, true, FCC_ROLE_OPERATOR), FCC_ERR_ARGUMENT);
    CHECK_STATUS(fcc_system_reset_latch(&system, false, true, FCC_ROLE_OPERATOR), FCC_ERR_STATE);
    CHECK_STATUS(fcc_system_reset_latch(&system, true, false, FCC_ROLE_OPERATOR), FCC_ERR_AUTH);
    CHECK_STATUS(fcc_system_reset_latch(&system, true, true, FCC_ROLE_NONE), FCC_ERR_AUTH);
    CHECK_STATUS(fcc_system_reset_latch(&system, true, false, FCC_ROLE_NONE), FCC_ERR_AUTH);
    CHECK_STATUS(fcc_system_reset_latch(&system, true, true, FCC_ROLE_OPERATOR), FCC_OK);
    CHECK(!system.armed);
    CHECK_STATUS(fcc_system_arm(&system), FCC_OK);

    /* Scheduler overrun latches watchdog and closes the output gate. */
    fcc_hal_sim_init(&sim);
    CHECK_STATUS(fcc_system_init(&system, &config, &interface, 43u, 0u), FCC_OK);
    CHECK_STATUS(fcc_system_arm(&system), FCC_OK);
    inputs = nominal_system_inputs();
    {
        const uint32_t executions[FCC_PARTITION_COUNT] = {3000u, 5000u, 2250u,
                                                          1500u, 1500u, 3750u};
        CHECK_STATUS(fcc_system_step(&system, &inputs, executions), FCC_ERR_TIMING);
    }
    CHECK((system.watchdog.fault_flags & FCC_WATCHDOG_FAULT_SCHEDULER) != 0u);
    CHECK(!fcc_watchdog_gate_ok(&system.watchdog));
    CHECK(!system.last_command.valid);
    CHECK_STATUS(fcc_system_arm(&system), FCC_ERR_STATE);

    /* Heartbeat loss through the integrated system. */
    fcc_hal_sim_init(&sim);
    CHECK_STATUS(fcc_system_init(&system, &config, &interface, 44u, 0u), FCC_OK);
    CHECK_STATUS(fcc_system_arm(&system), FCC_OK);
    inputs = nominal_system_inputs();
    inputs.heartbeat_mask = 0x37u;
    CHECK_STATUS(fcc_system_step(&system, &inputs, NULL), FCC_OK);
    CHECK_STATUS(fcc_system_step(&system, &inputs, NULL), FCC_OK);
    CHECK_STATUS(fcc_system_step(&system, &inputs, NULL), FCC_ERR_STATE);
    CHECK((system.watchdog.fault_flags & FCC_WATCHDOG_FAULT_HEARTBEAT) != 0u);
    CHECK(!system.last_command.valid);

    /* Watchdog timeout through the integrated system. */
    fcc_hal_sim_init(&sim);
    CHECK_STATUS(fcc_system_init(&system, &config, &interface, 45u, 0u), FCC_OK);
    CHECK_STATUS(fcc_system_arm(&system), FCC_OK);
    inputs = nominal_system_inputs();
    inputs.frame_elapsed_ms = 151u;
    CHECK_STATUS(fcc_system_step(&system, &inputs, NULL), FCC_ERR_STATE);
    CHECK((system.watchdog.fault_flags & FCC_WATCHDOG_FAULT_TIMEOUT) != 0u);
    CHECK(!system.last_command.valid);

    /* Critical health through the integrated system. */
    fcc_hal_sim_init(&sim);
    CHECK_STATUS(fcc_system_init(&system, &config, &interface, 46u, 0u), FCC_OK);
    CHECK_STATUS(fcc_system_arm(&system), FCC_OK);
    inputs = nominal_system_inputs();
    inputs.health_inputs.actuator_valid = false;
    CHECK_STATUS(fcc_system_step(&system, &inputs, NULL), FCC_ERR_STATE);
    CHECK(system.health_state == FCC_HEALTH_CRITICAL);
    CHECK((system.watchdog.fault_flags & FCC_WATCHDOG_FAULT_HEALTH) != 0u);
    CHECK(!system.last_command.valid);

    /* HAL write failure latches fault and inhibits output. */
    fcc_hal_sim_init(&sim);
    CHECK_STATUS(fcc_system_init(&system, &config, &interface, 47u, 0u), FCC_OK);
    CHECK_STATUS(fcc_system_arm(&system), FCC_OK);
    inputs = nominal_system_inputs();
    sim.fail_next = true;
    CHECK_STATUS(fcc_system_step(&system, &inputs, NULL), FCC_ERR_HAL);
    CHECK((system.watchdog.fault_flags & FCC_WATCHDOG_FAULT_HAL) != 0u);
    CHECK(!fcc_watchdog_gate_ok(&system.watchdog));

    /* Invalid configuration blocks arming and keeps output safe. */
    {
        fcc_config_t invalid = config;
        invalid.valid = false;
        fcc_hal_sim_init(&sim);
        CHECK_STATUS(fcc_system_init(&system, &invalid, &interface, 48u, 0u), FCC_OK);
        CHECK_STATUS(fcc_system_arm(&system), FCC_ERR_STATE);
        CHECK(!system.armed);
        inputs = nominal_system_inputs();
        CHECK_STATUS(fcc_system_step(&system, &inputs, NULL), FCC_ERR_STATE);
        CHECK((system.watchdog.fault_flags & FCC_WATCHDOG_FAULT_CONFIG) != 0u);
        CHECK(!system.last_command.valid);
    }

    /* Authenticated command handling and termination latch. */
    fcc_hal_sim_init(&sim);
    CHECK_STATUS(fcc_system_init(&system, &config, &interface, 49u, 0u), FCC_OK);
    CHECK_STATUS(fcc_system_arm(&system), FCC_OK);
    inputs = nominal_system_inputs();
    CHECK_STATUS(fcc_system_step(&system, &inputs, NULL), FCC_OK);
    command.action = FCC_CMD_TERMINATION;
    command.role = FCC_ROLE_OPERATOR;
    command.timestamp_ms = 1000u;
    command.nonce = 1u;
    CHECK_STATUS(fcc_command_tag(TEST_KEY, sizeof(TEST_KEY), &command, command.tag), FCC_OK);
    CHECK_STATUS(fcc_system_apply_command(NULL, &command, TEST_KEY, sizeof(TEST_KEY), now_ms,
                                          FCC_ROLE_OPERATOR),
                 FCC_ERR_ARGUMENT);
    CHECK_STATUS(fcc_system_apply_command(&system, NULL, TEST_KEY, sizeof(TEST_KEY), now_ms,
                                          FCC_ROLE_OPERATOR),
                 FCC_ERR_ARGUMENT);
    CHECK_STATUS(fcc_system_apply_command(&system, &command, NULL, sizeof(TEST_KEY), now_ms,
                                          FCC_ROLE_OPERATOR),
                 FCC_ERR_ARGUMENT);
    CHECK_STATUS(fcc_system_apply_command(&system, &command, TEST_KEY, 0u, now_ms,
                                          FCC_ROLE_OPERATOR),
                 FCC_ERR_ARGUMENT);
    CHECK_STATUS(fcc_system_apply_command(&system, &command, TEST_KEY, sizeof(TEST_KEY), now_ms,
                                          FCC_ROLE_TEST_CONDUCTOR),
                 FCC_ERR_AUTH);
    CHECK_STATUS(fcc_system_apply_command(&system, &command, TEST_KEY, sizeof(TEST_KEY), 9000u,
                                          FCC_ROLE_OPERATOR),
                 FCC_ERR_STALE);
    command.tag[3] ^= 0x01u;
    CHECK_STATUS(fcc_system_apply_command(&system, &command, TEST_KEY, sizeof(TEST_KEY), now_ms,
                                          FCC_ROLE_OPERATOR),
                 FCC_ERR_AUTH);
    CHECK_STATUS(fcc_command_tag(TEST_KEY, sizeof(TEST_KEY), &command, command.tag), FCC_OK);
    CHECK_STATUS(fcc_system_apply_command(&system, &command, TEST_KEY, sizeof(TEST_KEY), now_ms,
                                          FCC_ROLE_OPERATOR),
                 FCC_OK);
    CHECK(system.termination_latched);
    CHECK(!system.last_command.valid);
    CHECK(!sim.last_command.valid);
    CHECK_STATUS(fcc_system_step(&system, &inputs, NULL), FCC_ERR_STATE);
    CHECK(!system.last_command.valid);
    CHECK_STATUS(fcc_system_reset_latch(&system, false, true, FCC_ROLE_OPERATOR), FCC_ERR_STATE);
    CHECK_STATUS(fcc_system_reset_latch(&system, true, true, FCC_ROLE_OPERATOR), FCC_OK);
    CHECK(!system.termination_latched);
    CHECK(!system.armed);
    CHECK_STATUS(fcc_system_arm(&system), FCC_OK);
    CHECK_STATUS(fcc_system_step(&system, &inputs, NULL), FCC_OK);
    CHECK(system.last_command.valid);

    /* Override and RTB commands are accepted; reset-latch command needs ground procedure. */
    command.action = FCC_CMD_OVERRIDE;
    command.timestamp_ms = 1000u;
    command.nonce = 2u;
    CHECK_STATUS(fcc_command_tag(TEST_KEY, sizeof(TEST_KEY), &command, command.tag), FCC_OK);
    CHECK_STATUS(fcc_system_apply_command(&system, &command, TEST_KEY, sizeof(TEST_KEY), now_ms,
                                          FCC_ROLE_OPERATOR),
                 FCC_OK);
    CHECK(system.manual_override);
    command.action = FCC_CMD_RTB;
    command.nonce = 3u;
    CHECK_STATUS(fcc_command_tag(TEST_KEY, sizeof(TEST_KEY), &command, command.tag), FCC_OK);
    CHECK_STATUS(fcc_system_apply_command(&system, &command, TEST_KEY, sizeof(TEST_KEY), now_ms,
                                          FCC_ROLE_OPERATOR),
                 FCC_OK);
    CHECK(system.rtb_requested);
    command.action = FCC_CMD_RESET_LATCH;
    command.nonce = 4u;
    CHECK_STATUS(fcc_command_tag(TEST_KEY, sizeof(TEST_KEY), &command, command.tag), FCC_OK);
    CHECK_STATUS(fcc_system_apply_command(&system, &command, TEST_KEY, sizeof(TEST_KEY), now_ms,
                                          FCC_ROLE_OPERATOR),
                 FCC_ERR_STATE);

    /* Termination command HAL failure path. */
    fcc_hal_sim_init(&sim);
    CHECK_STATUS(fcc_system_init(&system, &config, &interface, 50u, 0u), FCC_OK);
    command.action = FCC_CMD_TERMINATION;
    command.timestamp_ms = 1000u;
    command.nonce = 1u;
    CHECK_STATUS(fcc_command_tag(TEST_KEY, sizeof(TEST_KEY), &command, command.tag), FCC_OK);
    sim.fail_next = true;
    CHECK_STATUS(fcc_system_apply_command(&system, &command, TEST_KEY, sizeof(TEST_KEY), now_ms,
                                          FCC_ROLE_OPERATOR),
                 FCC_ERR_HAL);
    CHECK((system.watchdog.fault_flags & FCC_WATCHDOG_FAULT_HAL) != 0u);
    CHECK(system.termination_latched);
}

int main(void)
{
    test_types_and_config();
    test_health();
    test_scheduler();
    test_watchdog();
    test_security();
    test_log();
    test_hal();
    test_system();
    printf("P8 C tests: %d checks, %d failures\n", g_checks, g_failures);
    return (g_failures == 0) ? 0 : 1;
}
