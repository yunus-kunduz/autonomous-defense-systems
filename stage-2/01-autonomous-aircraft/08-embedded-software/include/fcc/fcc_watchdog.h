#ifndef FCC_WATCHDOG_H
#define FCC_WATCHDOG_H

#include "fcc/fcc_types.h"

#define FCC_WATCHDOG_FAULT_NONE 0u
#define FCC_WATCHDOG_FAULT_SCHEDULER (1u << 0)
#define FCC_WATCHDOG_FAULT_TIMEOUT (1u << 1)
#define FCC_WATCHDOG_FAULT_HEARTBEAT (1u << 2)
#define FCC_WATCHDOG_FAULT_HEALTH (1u << 3)
#define FCC_WATCHDOG_FAULT_CONFIG (1u << 4)
#define FCC_WATCHDOG_FAULT_HAL (1u << 5)

typedef struct {
    uint32_t timeout_ms;
    uint32_t max_missed_frames;
    uint32_t consecutive_missed_frames;
    uint32_t total_missed_frames;
    uint32_t last_missed_mask;
    uint32_t fault_flags;
    bool fault_latched;
    bool gate_ok;
    uint32_t frame_count;
} fcc_watchdog_t;

void fcc_watchdog_init(fcc_watchdog_t *watchdog, uint32_t timeout_ms,
                       uint32_t max_missed_frames);
fcc_status_t fcc_watchdog_step(fcc_watchdog_t *watchdog, uint32_t frame_elapsed_ms,
                               uint32_t heartbeat_mask, uint32_t required_mask,
                               bool scheduler_ok, fcc_health_state_t health,
                               bool config_valid);
bool fcc_watchdog_gate_ok(const fcc_watchdog_t *watchdog);
fcc_status_t fcc_watchdog_reset(fcc_watchdog_t *watchdog, bool on_ground,
                                bool authorised_by_operator);
void fcc_watchdog_force_fault(fcc_watchdog_t *watchdog, uint32_t fault_flags);

#endif
