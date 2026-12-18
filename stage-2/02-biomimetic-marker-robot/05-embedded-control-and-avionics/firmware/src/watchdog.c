/* SPDX-License-Identifier: MIT */
#include "mkr_watchdog.h"

#include "mkr_hal.h"

mkr_status_t wd_init(mkr_watchdog_t *watchdog, uint32_t timeout_ms)
{
    if ((watchdog == NULL) || (timeout_ms == 0u)) {
        return MKR_ERR_INVALID;
    }
    watchdog->timeout_ms = timeout_ms;
    watchdog->service_count = 0u;
    watchdog->rejected_service_count = 0u;
    watchdog->last_service_ok = false;
    watchdog->initialized = true;
    hal_watchdog_set_timeout_ms(timeout_ms);
    hal_watchdog_kick();
    return MKR_OK;
}

mkr_status_t wd_service(mkr_watchdog_t *watchdog, bool safety_cycle_ok)
{
    if ((watchdog == NULL) || !watchdog->initialized) {
        return MKR_ERR_INVALID;
    }
    if (!safety_cycle_ok) {
        watchdog->rejected_service_count += 1u;
        watchdog->last_service_ok = false;
        return MKR_ERR_DENIED;
    }
    if (hal_watchdog_expired()) {
        watchdog->rejected_service_count += 1u;
        watchdog->last_service_ok = false;
        return MKR_ERR_TIMEOUT;
    }
    hal_watchdog_kick();
    watchdog->service_count += 1u;
    watchdog->last_service_ok = true;
    return MKR_OK;
}

bool wd_expired(const mkr_watchdog_t *watchdog)
{
    return (watchdog == NULL) || !watchdog->initialized || hal_watchdog_expired();
}

uint32_t wd_service_count(const mkr_watchdog_t *watchdog)
{
    return (watchdog == NULL) ? 0u : watchdog->service_count;
}

uint32_t wd_rejected_service_count(const mkr_watchdog_t *watchdog)
{
    return (watchdog == NULL) ? 0u : watchdog->rejected_service_count;
}
