#include "fcc/fcc_config.h"

#include <stdlib.h>
#include <string.h>

#define FCC_CONFIG_KEY_COUNT 20u
#define FCC_CONFIG_KEY_MAX 48u
#define FCC_CONFIG_VALUE_MAX 64u

typedef enum {
    KEY_SCHEMA_VERSION = 0,
    KEY_CONFIG_VERSION,
    KEY_MAJOR_FRAME_US,
    KEY_WATCHDOG_TIMEOUT_MS,
    KEY_WATCHDOG_MAX_MISSED_FRAMES,
    KEY_AIRCRAFT_MASS_KG,
    KEY_CG_OFFSET_M,
    KEY_MIN_AIRSPEED_MPS,
    KEY_MAX_AIRSPEED_MPS,
    KEY_MIN_ALTITUDE_M,
    KEY_MAX_ALTITUDE_M,
    KEY_MAX_BANK_RAD,
    KEY_MAX_PITCH_RAD,
    KEY_AILERON_LIMIT_RAD,
    KEY_ELEVATOR_LIMIT_RAD,
    KEY_RUDDER_LIMIT_RAD,
    KEY_TILT_MIN_RAD,
    KEY_TILT_MAX_RAD,
    KEY_MIN_NAV_CONFIDENCE,
    KEY_MAX_NAV_UNCERTAINTY_M
} config_key_id_t;

typedef struct {
    const char *name;
    config_key_id_t id;
    bool is_float;
} config_key_spec_t;

static const config_key_spec_t CONFIG_KEYS[FCC_CONFIG_KEY_COUNT] = {
    {"schema_version", KEY_SCHEMA_VERSION, false},
    {"config_version", KEY_CONFIG_VERSION, false},
    {"major_frame_us", KEY_MAJOR_FRAME_US, false},
    {"watchdog_timeout_ms", KEY_WATCHDOG_TIMEOUT_MS, false},
    {"watchdog_max_missed_frames", KEY_WATCHDOG_MAX_MISSED_FRAMES, false},
    {"aircraft_mass_kg", KEY_AIRCRAFT_MASS_KG, true},
    {"cg_offset_m", KEY_CG_OFFSET_M, true},
    {"min_airspeed_mps", KEY_MIN_AIRSPEED_MPS, true},
    {"max_airspeed_mps", KEY_MAX_AIRSPEED_MPS, true},
    {"min_altitude_m", KEY_MIN_ALTITUDE_M, true},
    {"max_altitude_m", KEY_MAX_ALTITUDE_M, true},
    {"max_bank_rad", KEY_MAX_BANK_RAD, true},
    {"max_pitch_rad", KEY_MAX_PITCH_RAD, true},
    {"aileron_limit_rad", KEY_AILERON_LIMIT_RAD, true},
    {"elevator_limit_rad", KEY_ELEVATOR_LIMIT_RAD, true},
    {"rudder_limit_rad", KEY_RUDDER_LIMIT_RAD, true},
    {"tilt_min_rad", KEY_TILT_MIN_RAD, true},
    {"tilt_max_rad", KEY_TILT_MAX_RAD, true},
    {"min_nav_confidence", KEY_MIN_NAV_CONFIDENCE, true},
    {"max_nav_uncertainty_m", KEY_MAX_NAV_UNCERTAINTY_M, true},
};

static bool is_space(char ch)
{
    return (ch == ' ') || (ch == '\t') || (ch == '\r');
}

static void copy_bounded(char *destination, size_t capacity, const char *source, size_t length)
{
    size_t index;
    size_t limit = length;

    if (limit >= capacity) {
        limit = capacity - 1u;
    }
    for (index = 0u; index < limit; index++) {
        destination[index] = source[index];
    }
    destination[limit] = '\0';
}

static bool parse_u32_value(const char *value, uint32_t *out)
{
    char *end = NULL;
    unsigned long parsed;

    if ((value == NULL) || (out == NULL) || (value[0] == '\0')) {
        return false;
    }
    parsed = strtoul(value, &end, 10);
    if ((end == value) || (end == NULL) || (*end != '\0') || (parsed > 0xFFFFFFFFUL)) {
        return false;
    }
    *out = (uint32_t)parsed;
    return true;
}

static bool parse_float_value(const char *value, float *out)
{
    char *end = NULL;
    float parsed;

    if ((value == NULL) || (out == NULL) || (value[0] == '\0')) {
        return false;
    }
    parsed = strtof(value, &end);
    if ((end == value) || (end == NULL) || (*end != '\0') || !fcc_float_is_finite(parsed)) {
        return false;
    }
    *out = parsed;
    return true;
}

static void hash_u32(uint32_t *hash, uint32_t value)
{
    uint32_t index;
    uint8_t byte;

    for (index = 0u; index < 4u; index++) {
        byte = (uint8_t)((value >> (8u * index)) & 0xFFu);
        *hash ^= (uint32_t)byte;
        *hash *= 16777619u;
    }
}

static void hash_float(uint32_t *hash, float value)
{
    union {
        float f;
        uint32_t u;
    } bits;

    bits.f = value;
    hash_u32(hash, bits.u);
}

void fcc_config_init_defaults(fcc_config_t *config)
{
    if (config == NULL) {
        return;
    }
    config->schema_version = 0u;
    config->config_version = 0u;
    config->aircraft_mass_kg = 0.0f;
    config->cg_offset_m = 0.0f;
    config->min_airspeed_mps = 0.0f;
    config->max_airspeed_mps = 0.0f;
    config->min_altitude_m = 0.0f;
    config->max_altitude_m = 0.0f;
    config->max_bank_rad = 0.0f;
    config->max_pitch_rad = 0.0f;
    config->aileron_limit_rad = 0.0f;
    config->elevator_limit_rad = 0.0f;
    config->rudder_limit_rad = 0.0f;
    config->tilt_min_rad = 0.0f;
    config->tilt_max_rad = 0.0f;
    config->min_nav_confidence = 0.0f;
    config->max_nav_uncertainty_m = 0.0f;
    config->major_frame_us = 0u;
    config->watchdog_timeout_ms = 0u;
    config->watchdog_max_missed_frames = 0u;
    config->valid = false;
    config->config_hash = 0u;
}

uint32_t fcc_config_hash(const fcc_config_t *config)
{
    uint32_t hash = 2166136261u;

    if (config == NULL) {
        return 0u;
    }
    hash_u32(&hash, config->schema_version);
    hash_u32(&hash, config->config_version);
    hash_float(&hash, config->aircraft_mass_kg);
    hash_float(&hash, config->cg_offset_m);
    hash_float(&hash, config->min_airspeed_mps);
    hash_float(&hash, config->max_airspeed_mps);
    hash_float(&hash, config->min_altitude_m);
    hash_float(&hash, config->max_altitude_m);
    hash_float(&hash, config->max_bank_rad);
    hash_float(&hash, config->max_pitch_rad);
    hash_float(&hash, config->aileron_limit_rad);
    hash_float(&hash, config->elevator_limit_rad);
    hash_float(&hash, config->rudder_limit_rad);
    hash_float(&hash, config->tilt_min_rad);
    hash_float(&hash, config->tilt_max_rad);
    hash_float(&hash, config->min_nav_confidence);
    hash_float(&hash, config->max_nav_uncertainty_m);
    hash_u32(&hash, config->major_frame_us);
    hash_u32(&hash, config->watchdog_timeout_ms);
    hash_u32(&hash, config->watchdog_max_missed_frames);
    return hash;
}

static fcc_status_t validate_internal(fcc_config_t *config, uint32_t expected_schema,
                                      uint32_t expected_version)
{
    if (config == NULL) {
        return FCC_ERR_ARGUMENT;
    }
    config->valid = false;
    if (config->schema_version != expected_schema || config->config_version != expected_version) {
        return FCC_ERR_VERSION;
    }
    if (config->major_frame_us != FCC_MAJOR_FRAME_US) {
        return FCC_ERR_RANGE;
    }
    if (!fcc_float_is_finite(config->aircraft_mass_kg) ||
        !fcc_float_is_finite(config->cg_offset_m) ||
        !fcc_float_is_finite(config->min_airspeed_mps) ||
        !fcc_float_is_finite(config->max_airspeed_mps) ||
        !fcc_float_is_finite(config->min_altitude_m) ||
        !fcc_float_is_finite(config->max_altitude_m) ||
        !fcc_float_is_finite(config->max_bank_rad) ||
        !fcc_float_is_finite(config->max_pitch_rad) ||
        !fcc_float_is_finite(config->aileron_limit_rad) ||
        !fcc_float_is_finite(config->elevator_limit_rad) ||
        !fcc_float_is_finite(config->rudder_limit_rad) ||
        !fcc_float_is_finite(config->tilt_min_rad) ||
        !fcc_float_is_finite(config->tilt_max_rad) ||
        !fcc_float_is_finite(config->min_nav_confidence) ||
        !fcc_float_is_finite(config->max_nav_uncertainty_m)) {
        return FCC_ERR_RANGE;
    }
    if ((config->aircraft_mass_kg < 1.0f) || (config->aircraft_mass_kg > 200.0f) ||
        (config->cg_offset_m < -0.5f) || (config->cg_offset_m > 0.5f)) {
        return FCC_ERR_RANGE;
    }
    if ((config->min_airspeed_mps < 0.0f) || (config->max_airspeed_mps > 80.0f) ||
        (config->max_airspeed_mps <= config->min_airspeed_mps)) {
        return FCC_ERR_RANGE;
    }
    if ((config->min_altitude_m < -500.0f) || (config->max_altitude_m > 15000.0f) ||
        (config->max_altitude_m <= config->min_altitude_m)) {
        return FCC_ERR_RANGE;
    }
    if ((config->max_bank_rad <= 0.0f) || (config->max_bank_rad > 1.5708f) ||
        (config->max_pitch_rad <= 0.0f) || (config->max_pitch_rad > 1.5708f)) {
        return FCC_ERR_RANGE;
    }
    if ((config->aileron_limit_rad <= 0.0f) || (config->aileron_limit_rad > 1.0f) ||
        (config->elevator_limit_rad <= 0.0f) || (config->elevator_limit_rad > 1.0f) ||
        (config->rudder_limit_rad <= 0.0f) || (config->rudder_limit_rad > 1.0f)) {
        return FCC_ERR_RANGE;
    }
    if ((config->tilt_min_rad < 0.0f) || (config->tilt_max_rad > 1.6f) ||
        (config->tilt_max_rad <= config->tilt_min_rad)) {
        return FCC_ERR_RANGE;
    }
    if ((config->min_nav_confidence < 0.0f) || (config->min_nav_confidence > 1.0f) ||
        (config->max_nav_uncertainty_m <= 0.0f) || (config->max_nav_uncertainty_m > 1000.0f)) {
        return FCC_ERR_RANGE;
    }
    if ((config->watchdog_timeout_ms < 100u) || (config->watchdog_timeout_ms > 1000u) ||
        (config->watchdog_max_missed_frames < 1u) ||
        (config->watchdog_max_missed_frames > 10u)) {
        return FCC_ERR_RANGE;
    }
    config->config_hash = fcc_config_hash(config);
    config->valid = true;
    return FCC_OK;
}

fcc_status_t fcc_config_validate(fcc_config_t *config, uint32_t expected_schema,
                                 uint32_t expected_version)
{
    return validate_internal(config, expected_schema, expected_version);
}

fcc_status_t fcc_config_parse(fcc_config_t *config, const char *text, size_t length,
                              uint32_t expected_version)
{
    size_t index = 0u;
    uint32_t seen = 0u;
    uint32_t value_count = 0u;

    if ((config == NULL) || (text == NULL) || (length == 0u) || (length > FCC_CONFIG_TEXT_MAX)) {
        return FCC_ERR_ARGUMENT;
    }
    fcc_config_init_defaults(config);
    while (index < length) {
        size_t line_start = index;
        size_t line_end;
        size_t equals = length;
        size_t key_start;
        size_t key_end;
        size_t value_start;
        size_t value_end;
        size_t key_length;
        size_t value_length;
        char key[FCC_CONFIG_KEY_MAX];
        char value[FCC_CONFIG_VALUE_MAX];
        uint32_t spec_index;
        bool key_found = false;

        while ((index < length) && (text[index] != '\n')) {
            index++;
        }
        line_end = index;
        if ((index < length) && (text[index] == '\n')) {
            index++;
        }
        while ((line_start < line_end) && is_space(text[line_start])) {
            line_start++;
        }
        while ((line_end > line_start) && is_space(text[line_end - 1u])) {
            line_end--;
        }
        if ((line_start == line_end) || (text[line_start] == '#')) {
            continue;
        }
        equals = line_start;
        while ((equals < line_end) && (text[equals] != '=')) {
            equals++;
        }
        if (equals >= line_end) {
            return FCC_ERR_FORMAT;
        }
        key_start = line_start;
        key_end = equals;
        while ((key_end > key_start) && is_space(text[key_end - 1u])) {
            key_end--;
        }
        value_start = equals + 1u;
        while ((value_start < line_end) && is_space(text[value_start])) {
            value_start++;
        }
        value_end = line_end;
        while ((value_end > value_start) && is_space(text[value_end - 1u])) {
            value_end--;
        }
        key_length = key_end - key_start;
        value_length = value_end - value_start;
        if ((key_length == 0u) || (key_length >= sizeof(key)) ||
            (value_length == 0u) || (value_length >= sizeof(value))) {
            return FCC_ERR_FORMAT;
        }
        copy_bounded(key, sizeof(key), &text[key_start], key_length);
        copy_bounded(value, sizeof(value), &text[value_start], value_length);
        for (spec_index = 0u; spec_index < FCC_CONFIG_KEY_COUNT; spec_index++) {
            if (strcmp(key, CONFIG_KEYS[spec_index].name) == 0) {
                key_found = true;
                break;
            }
        }
        if (!key_found) {
            return FCC_ERR_FORMAT;
        }
        if ((seen & (1u << spec_index)) != 0u) {
            return FCC_ERR_FORMAT;
        }
        seen |= (1u << spec_index);
        value_count++;
        if (CONFIG_KEYS[spec_index].is_float) {
            float parsed_value;
            if (!parse_float_value(value, &parsed_value)) {
                return FCC_ERR_FORMAT;
            }
            switch (CONFIG_KEYS[spec_index].id) {
            case KEY_AIRCRAFT_MASS_KG:
                config->aircraft_mass_kg = parsed_value;
                break;
            case KEY_CG_OFFSET_M:
                config->cg_offset_m = parsed_value;
                break;
            case KEY_MIN_AIRSPEED_MPS:
                config->min_airspeed_mps = parsed_value;
                break;
            case KEY_MAX_AIRSPEED_MPS:
                config->max_airspeed_mps = parsed_value;
                break;
            case KEY_MIN_ALTITUDE_M:
                config->min_altitude_m = parsed_value;
                break;
            case KEY_MAX_ALTITUDE_M:
                config->max_altitude_m = parsed_value;
                break;
            case KEY_MAX_BANK_RAD:
                config->max_bank_rad = parsed_value;
                break;
            case KEY_MAX_PITCH_RAD:
                config->max_pitch_rad = parsed_value;
                break;
            case KEY_AILERON_LIMIT_RAD:
                config->aileron_limit_rad = parsed_value;
                break;
            case KEY_ELEVATOR_LIMIT_RAD:
                config->elevator_limit_rad = parsed_value;
                break;
            case KEY_RUDDER_LIMIT_RAD:
                config->rudder_limit_rad = parsed_value;
                break;
            case KEY_TILT_MIN_RAD:
                config->tilt_min_rad = parsed_value;
                break;
            case KEY_TILT_MAX_RAD:
                config->tilt_max_rad = parsed_value;
                break;
            case KEY_MIN_NAV_CONFIDENCE:
                config->min_nav_confidence = parsed_value;
                break;
            case KEY_MAX_NAV_UNCERTAINTY_M:
                config->max_nav_uncertainty_m = parsed_value;
                break;
            default:
                return FCC_ERR_FORMAT;
            }
        } else {
            uint32_t parsed_value;
            if (!parse_u32_value(value, &parsed_value)) {
                return FCC_ERR_FORMAT;
            }
            switch (CONFIG_KEYS[spec_index].id) {
            case KEY_SCHEMA_VERSION:
                config->schema_version = parsed_value;
                break;
            case KEY_CONFIG_VERSION:
                config->config_version = parsed_value;
                break;
            case KEY_MAJOR_FRAME_US:
                config->major_frame_us = parsed_value;
                break;
            case KEY_WATCHDOG_TIMEOUT_MS:
                config->watchdog_timeout_ms = parsed_value;
                break;
            case KEY_WATCHDOG_MAX_MISSED_FRAMES:
                config->watchdog_max_missed_frames = parsed_value;
                break;
            default:
                return FCC_ERR_FORMAT;
            }
        }
    }
    if ((seen != ((1u << FCC_CONFIG_KEY_COUNT) - 1u)) || (value_count != FCC_CONFIG_KEY_COUNT)) {
        return FCC_ERR_FORMAT;
    }
    return validate_internal(config, FCC_CONFIG_SCHEMA_VERSION, expected_version);
}
