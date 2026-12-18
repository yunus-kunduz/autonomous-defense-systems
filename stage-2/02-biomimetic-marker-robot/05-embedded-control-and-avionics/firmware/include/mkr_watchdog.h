/* SPDX-License-Identifier: MIT
 * Independent watchdog service gate.
 */
#ifndef MKR_WATCHDOG_H
#define MKR_WATCHDOG_H

#include <stdbool.h>
#include <stdint.h>

#include "mkr_types.h"

typedef struct {
    uint32_t timeout_ms;
    uint32_t service_count;
    uint32_t rejected_service_count;
    bool last_service_ok;
    bool initialized;
} mkr_watchdog_t;

mkr_status_t wd_init(mkr_watchdog_t *watchdog, uint32_t timeout_ms);
mkr_status_t wd_service(mkr_watchdog_t *watchdog, bool safety_cycle_ok);
bool wd_expired(const mkr_watchdog_t *watchdog);
uint32_t wd_service_count(const mkr_watchdog_t *watchdog);
uint32_t wd_rejected_service_count(const mkr_watchdog_t *watchdog);

#endif /* MKR_WATCHDOG_H */
