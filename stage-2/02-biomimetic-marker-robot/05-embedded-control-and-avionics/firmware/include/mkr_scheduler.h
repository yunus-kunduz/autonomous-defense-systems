/* SPDX-License-Identifier: MIT
 * Deterministic fixed-rate scheduler with per-task deadline monitoring.
 */
#ifndef MKR_SCHEDULER_H
#define MKR_SCHEDULER_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "mkr_types.h"

typedef void (*mkr_task_fn_t)(void *context);

typedef struct {
    const char *name;
    uint32_t rate_hz;
    uint32_t period_us;
    uint32_t budget_us;
    mkr_task_fn_t fn;
    void *context;
    uint64_t next_run_us;
    uint32_t run_count;
    uint32_t deadline_miss_count;
    uint32_t budget_overrun_count;
    uint32_t max_exec_us;
    bool safety_relevant;
} mkr_task_t;

typedef struct {
    mkr_task_t *tasks;
    size_t count;
    uint64_t start_us;
    uint32_t cycle_count;
    uint32_t deadline_miss_count;
    bool initialized;
} mkr_scheduler_t;

mkr_status_t sched_init(mkr_scheduler_t *scheduler, mkr_task_t *tasks, size_t count,
                        uint64_t start_us);
mkr_status_t sched_run_cycle(mkr_scheduler_t *scheduler, uint64_t now_us);
bool sched_all_deadlines_met(const mkr_scheduler_t *scheduler);
uint32_t sched_cycle_count(const mkr_scheduler_t *scheduler);

#endif /* MKR_SCHEDULER_H */
