#ifndef FCC_CONFIG_H
#define FCC_CONFIG_H

#include "fcc/fcc_types.h"

#define FCC_CONFIG_SCHEMA_VERSION 1u
#define FCC_CONFIG_VERSION 1u
#define FCC_CONFIG_TEXT_MAX 4096u

typedef struct {
    uint32_t schema_version;
    uint32_t config_version;
    float aircraft_mass_kg;
    float cg_offset_m;
    float min_airspeed_mps;
    float max_airspeed_mps;
    float min_altitude_m;
    float max_altitude_m;
    float max_bank_rad;
    float max_pitch_rad;
    float aileron_limit_rad;
    float elevator_limit_rad;
    float rudder_limit_rad;
    float tilt_min_rad;
    float tilt_max_rad;
    float min_nav_confidence;
    float max_nav_uncertainty_m;
    uint32_t major_frame_us;
    uint32_t watchdog_timeout_ms;
    uint32_t watchdog_max_missed_frames;
    bool valid;
    uint32_t config_hash;
} fcc_config_t;

void fcc_config_init_defaults(fcc_config_t *config);
fcc_status_t fcc_config_parse(fcc_config_t *config, const char *text, size_t length,
                              uint32_t expected_version);
fcc_status_t fcc_config_validate(fcc_config_t *config, uint32_t expected_schema,
                                 uint32_t expected_version);
uint32_t fcc_config_hash(const fcc_config_t *config);

#endif
