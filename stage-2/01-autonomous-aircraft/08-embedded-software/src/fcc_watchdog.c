#include "fcc/fcc_watchdog.h"

void fcc_watchdog_init(fcc_watchdog_t *watchdog, uint32_t timeout_ms,
                       uint32_t max_missed_frames)
{
    if (watchdog == NULL) {
        return;
    }
    watchdog->timeout_ms = timeout_ms;
    watchdog->max_missed_frames = max_missed_frames;
    watchdog->consecutive_missed_frames = 0u;
    watchdog->total_missed_frames = 0u;
    watchdog->last_missed_mask = 0u;
    watchdog->fault_flags = FCC_WATCHDOG_FAULT_NONE;
    watchdog->fault_latched = false;
    watchdog->gate_ok = false;
    watchdog->frame_count = 0u;
}

void fcc_watchdog_force_fault(fcc_watchdog_t *watchdog, uint32_t fault_flags)
{
    if (watchdog == NULL) {
        return;
    }
    watchdog->fault_flags |= fault_flags;
    if (fault_flags != FCC_WATCHDOG_FAULT_NONE) {
        watchdog->fault_latched = true;
    }
    watchdog->gate_ok = !watchdog->fault_latched;
}

fcc_status_t fcc_watchdog_step(fcc_watchdog_t *watchdog, uint32_t frame_elapsed_ms,
                               uint32_t heartbeat_mask, uint32_t required_mask,
                               bool scheduler_ok, fcc_health_state_t health,
                               bool config_valid)
{
    uint32_t missing_mask;

    if ((watchdog == NULL) || (watchdog->timeout_ms == 0u) ||
        (watchdog->max_missed_frames == 0u)) {
        return FCC_ERR_ARGUMENT;
    }
    watchdog->frame_count++;
    if (frame_elapsed_ms > watchdog->timeout_ms) {
        watchdog->fault_flags |= FCC_WATCHDOG_FAULT_TIMEOUT;
        watchdog->fault_latched = true;
    }
    missing_mask = required_mask & (~heartbeat_mask);
    if (missing_mask != 0u) {
        watchdog->last_missed_mask = missing_mask;
        watchdog->consecutive_missed_frames++;
        watchdog->total_missed_frames++;
        if (watchdog->consecutive_missed_frames > watchdog->max_missed_frames) {
            watchdog->fault_flags |= FCC_WATCHDOG_FAULT_HEARTBEAT;
            watchdog->fault_latched = true;
        }
    } else {
        watchdog->last_missed_mask = 0u;
        watchdog->consecutive_missed_frames = 0u;
    }
    if (!scheduler_ok) {
        watchdog->fault_flags |= FCC_WATCHDOG_FAULT_SCHEDULER;
        watchdog->fault_latched = true;
    }
    if ((health == FCC_HEALTH_CRITICAL) || (health == FCC_HEALTH_INVALID)) {
        watchdog->fault_flags |= FCC_WATCHDOG_FAULT_HEALTH;
        watchdog->fault_latched = true;
    }
    if (!config_valid) {
        watchdog->fault_flags |= FCC_WATCHDOG_FAULT_CONFIG;
        watchdog->fault_latched = true;
    }
    watchdog->gate_ok = !watchdog->fault_latched;
    return watchdog->fault_latched ? FCC_ERR_STATE : FCC_OK;
}

bool fcc_watchdog_gate_ok(const fcc_watchdog_t *watchdog)
{
    if (watchdog == NULL) {
        return false;
    }
    return watchdog->gate_ok && !watchdog->fault_latched;
}

fcc_status_t fcc_watchdog_reset(fcc_watchdog_t *watchdog, bool on_ground,
                                bool authorised_by_operator)
{
    if (watchdog == NULL) {
        return FCC_ERR_ARGUMENT;
    }
    if (!on_ground) {
        return FCC_ERR_STATE;
    }
    if (!authorised_by_operator) {
        return FCC_ERR_AUTH;
    }
    watchdog->fault_flags = FCC_WATCHDOG_FAULT_NONE;
    watchdog->fault_latched = false;
    watchdog->consecutive_missed_frames = 0u;
    watchdog->last_missed_mask = 0u;
    /* The gate must be re-opened by a subsequent healthy step. */
    watchdog->gate_ok = false;
    return FCC_OK;
}
