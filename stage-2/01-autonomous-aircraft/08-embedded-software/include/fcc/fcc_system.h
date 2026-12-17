#ifndef FCC_SYSTEM_H
#define FCC_SYSTEM_H

#include "fcc/fcc_config.h"
#include "fcc/fcc_hal.h"
#include "fcc/fcc_health.h"
#include "fcc/fcc_log.h"
#include "fcc/fcc_scheduler.h"
#include "fcc/fcc_security.h"
#include "fcc/fcc_types.h"
#include "fcc/fcc_watchdog.h"

#define FCC_COMMAND_MAX_AGE_MS 3000u

typedef struct {
    fcc_config_t config;
    fcc_health_state_t health_state;
    fcc_scheduler_t scheduler;
    fcc_watchdog_t watchdog;
    fcc_log_t log;
    fcc_actuator_cmd_t last_command;
    const fcc_hal_t *hal;
    bool armed;
    bool termination_latched;
    bool manual_override;
    bool rtb_requested;
    uint64_t command_last_nonce;
    uint32_t frame_index;
    uint32_t run_id;
    uint64_t monotonic_us;
    uint64_t utc_ms;
} fcc_system_t;

typedef struct {
    fcc_health_inputs_t health_inputs;
    uint32_t heartbeat_mask;
    uint32_t required_mask;
    uint32_t frame_elapsed_ms;
    fcc_actuator_cmd_t requested_command;
} fcc_system_inputs_t;

fcc_status_t fcc_system_init(fcc_system_t *system, const fcc_config_t *config,
                             const fcc_hal_t *hal, uint32_t run_id, uint64_t utc_start_ms);
fcc_status_t fcc_system_arm(fcc_system_t *system);
fcc_status_t fcc_system_step(fcc_system_t *system, const fcc_system_inputs_t *inputs,
                             const uint32_t *execution_us_by_partition);
fcc_status_t fcc_system_apply_command(fcc_system_t *system,
                                      const fcc_authenticated_command_t *command,
                                      const uint8_t *key, size_t key_length, uint64_t now_ms,
                                      fcc_role_t expected_role);
fcc_status_t fcc_system_reset_latch(fcc_system_t *system, bool on_ground, bool authorised,
                                    fcc_role_t role);

#endif
