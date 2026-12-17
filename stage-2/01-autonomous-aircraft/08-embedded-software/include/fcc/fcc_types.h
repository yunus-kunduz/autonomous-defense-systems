#ifndef FCC_TYPES_H
#define FCC_TYPES_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#define FCC_PARTITION_COUNT 6u
#define FCC_WINDOW_COUNT 30u
#define FCC_MAJOR_FRAME_US 100000u
#define FCC_MS_TO_US(ms) ((uint32_t)(ms) * 1000u)
#define FCC_ARRAY_LEN(array) (sizeof(array) / sizeof((array)[0]))

/* Clamp flag bits for fcc_actuator_cmd_t.clamp_flags. */
#define FCC_CLAMP_AILERON (1u << 0)
#define FCC_CLAMP_ELEVATOR (1u << 1)
#define FCC_CLAMP_RUDDER (1u << 2)
#define FCC_CLAMP_PROP (1u << 3)
#define FCC_CLAMP_VTOL (1u << 4)
#define FCC_CLAMP_TILT (1u << 5)

typedef enum {
    FCC_OK = 0,
    FCC_ERR_ARGUMENT = -1,
    FCC_ERR_RANGE = -2,
    FCC_ERR_VERSION = -3,
    FCC_ERR_FORMAT = -4,
    FCC_ERR_AUTH = -5,
    FCC_ERR_STALE = -6,
    FCC_ERR_REPLAY = -7,
    FCC_ERR_STATE = -8,
    FCC_ERR_TIMING = -9,
    FCC_ERR_TIMEOUT = -10,
    FCC_ERR_HAL = -11,
    FCC_ERR_OVERFLOW = -12
} fcc_status_t;

typedef enum {
    FCC_PART_SENSOR = 0,
    FCC_PART_NAV = 1,
    FCC_PART_HEALTH = 2,
    FCC_PART_GNC = 3,
    FCC_PART_PAYLOAD = 4,
    FCC_PART_LOG = 5
} fcc_partition_t;

typedef enum {
    FCC_HEALTH_NOMINAL = 0,
    FCC_HEALTH_DEGRADED = 1,
    FCC_HEALTH_CRITICAL = 2,
    FCC_HEALTH_INVALID = 3
} fcc_health_state_t;

typedef enum {
    FCC_ROLE_NONE = 0,
    FCC_ROLE_OPERATOR = 1,
    FCC_ROLE_TEST_CONDUCTOR = 2,
    FCC_ROLE_MAINTENANCE = 3
} fcc_role_t;

/* No cargo-release action exists in this embedded baseline. */
typedef enum {
    FCC_CMD_NONE = 0,
    FCC_CMD_OVERRIDE = 1,
    FCC_CMD_RTB = 2,
    FCC_CMD_TERMINATION = 3,
    FCC_CMD_RESET_LATCH = 4
} fcc_command_action_t;

/*
 * Actuator output frame. This frame intentionally contains only flight-control
 * and propulsion/VTOL/tilt channels; it has no cargo-release output field.
 */
typedef struct {
    float aileron_rad;
    float elevator_rad;
    float rudder_rad;
    float prop_thrust_norm;
    float vtol_thrust_norm;
    float tilt_rad;
    bool valid;
    bool clamped;
    uint32_t clamp_flags;
} fcc_actuator_cmd_t;

typedef struct {
    bool sensor_valid;
    bool nav_valid;
    bool actuator_valid;
    bool power_ok;
    bool geofence_ok;
    bool config_valid;
} fcc_health_inputs_t;

typedef struct {
    uint32_t action;
    uint32_t role;
    uint64_t timestamp_ms;
    uint64_t nonce;
    uint8_t tag[32];
} fcc_authenticated_command_t;

const char *fcc_status_string(fcc_status_t status);
const char *fcc_health_string(fcc_health_state_t state);
bool fcc_float_is_finite(float value);

#endif
