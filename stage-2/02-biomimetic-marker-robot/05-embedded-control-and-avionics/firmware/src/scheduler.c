/* SPDX-License-Identifier: MIT */
#include "mkr_scheduler.h"

#include "mkr_hal.h"

static bool task_config_valid(const mkr_task_t *task)
{
    return (task->fn != NULL) && (task->period_us > 0u) && (task->budget_us > 0u) &&
           (task->budget_us < task->period_us);
}

mkr_status_t sched_init(mkr_scheduler_t *scheduler, mkr_task_t *tasks, size_t count,
                        uint64_t start_us)
{
    size_t index = 0u;

    if ((scheduler == NULL) || (tasks == NULL) || (count == 0u)) {
        return MKR_ERR_INVALID;
    }
    for (index = 0u; index < count; ++index) {
        if (!task_config_valid(&tasks[index])) {
            return MKR_ERR_INVALID;
        }
        tasks[index].next_run_us = start_us;
        tasks[index].run_count = 0u;
        tasks[index].deadline_miss_count = 0u;
        tasks[index].budget_overrun_count = 0u;
        tasks[index].max_exec_us = 0u;
    }
    scheduler->tasks = tasks;
    scheduler->count = count;
    scheduler->start_us = start_us;
    scheduler->cycle_count = 0u;
    scheduler->deadline_miss_count = 0u;
    scheduler->initialized = true;
    return MKR_OK;
}

static void task_advance_schedule(mkr_task_t *task, uint64_t now_us)
{
    if (now_us < task->next_run_us) {
        return;
    }
    while (task->next_run_us <= now_us) {
        task->next_run_us += (uint64_t)task->period_us;
    }
}

mkr_status_t sched_run_cycle(mkr_scheduler_t *scheduler, uint64_t now_us)
{
    size_t index = 0u;
    bool overrun = false;

    if ((scheduler == NULL) || !scheduler->initialized || (scheduler->tasks == NULL)) {
        return MKR_ERR_INVALID;
    }

    for (index = 0u; index < scheduler->count; ++index) {
        mkr_task_t *task = &scheduler->tasks[index];
        uint64_t exec_start_us = 0u;
        uint64_t exec_us = 0u;

        if (now_us < task->next_run_us) {
            continue;
        }
        if (now_us > task->next_run_us) {
            task->deadline_miss_count += 1u;
            scheduler->deadline_miss_count += 1u;
            overrun = true;
        }

        exec_start_us = hal_now_us();
        task->fn(task->context);
        exec_us = hal_now_us() - exec_start_us;
        if (exec_us > (uint64_t)task->max_exec_us) {
            task->max_exec_us = (uint32_t)exec_us;
        }
        task->run_count += 1u;

        if (exec_us > (uint64_t)task->budget_us) {
            task->budget_overrun_count += 1u;
            task->deadline_miss_count += 1u;
            scheduler->deadline_miss_count += 1u;
            overrun = true;
        }
        task_advance_schedule(task, now_us);
    }
    scheduler->cycle_count += 1u;
    return overrun ? MKR_ERR_TIMEOUT : MKR_OK;
}

bool sched_all_deadlines_met(const mkr_scheduler_t *scheduler)
{
    return (scheduler != NULL) && scheduler->initialized && (scheduler->deadline_miss_count == 0u);
}

uint32_t sched_cycle_count(const mkr_scheduler_t *scheduler)
{
    return (scheduler == NULL) ? 0u : scheduler->cycle_count;
}
