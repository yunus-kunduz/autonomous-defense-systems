#include "fcc/fcc_scheduler.h"

/*
 * Static project-profile schedule mirroring
 * 02-architecture/standards/arinc653/partition_schedule.xml.
 * Times are microseconds; the major frame is 100 ms and repeats five 20 ms
 * partition periods per frame. This is a project profile, not a certified
 * ARINC 653 RTOS configuration.
 */
static const fcc_partition_spec_t PARTITION_SPECS[FCC_PARTITION_COUNT] = {
    {FCC_PART_SENSOR, 20000u, 20000u},
    {FCC_PART_NAV, 20000u, 20000u},
    {FCC_PART_HEALTH, 20000u, 15000u},
    {FCC_PART_GNC, 20000u, 10000u},
    {FCC_PART_PAYLOAD, 20000u, 10000u},
    {FCC_PART_LOG, 20000u, 25000u},
};

static const fcc_window_t WINDOWS[FCC_WINDOW_COUNT] = {
    {FCC_PART_SENSOR, 0u, 4000u},
    {FCC_PART_NAV, 4000u, 4000u},
    {FCC_PART_HEALTH, 8000u, 3000u},
    {FCC_PART_GNC, 11000u, 2000u},
    {FCC_PART_PAYLOAD, 13000u, 2000u},
    {FCC_PART_LOG, 15000u, 5000u},
    {FCC_PART_SENSOR, 20000u, 4000u},
    {FCC_PART_NAV, 24000u, 4000u},
    {FCC_PART_HEALTH, 28000u, 3000u},
    {FCC_PART_GNC, 31000u, 2000u},
    {FCC_PART_PAYLOAD, 33000u, 2000u},
    {FCC_PART_LOG, 35000u, 5000u},
    {FCC_PART_SENSOR, 40000u, 4000u},
    {FCC_PART_NAV, 44000u, 4000u},
    {FCC_PART_HEALTH, 48000u, 3000u},
    {FCC_PART_GNC, 51000u, 2000u},
    {FCC_PART_PAYLOAD, 53000u, 2000u},
    {FCC_PART_LOG, 55000u, 5000u},
    {FCC_PART_SENSOR, 60000u, 4000u},
    {FCC_PART_NAV, 64000u, 4000u},
    {FCC_PART_HEALTH, 68000u, 3000u},
    {FCC_PART_GNC, 71000u, 2000u},
    {FCC_PART_PAYLOAD, 73000u, 2000u},
    {FCC_PART_LOG, 75000u, 5000u},
    {FCC_PART_SENSOR, 80000u, 4000u},
    {FCC_PART_NAV, 84000u, 4000u},
    {FCC_PART_HEALTH, 88000u, 3000u},
    {FCC_PART_GNC, 91000u, 2000u},
    {FCC_PART_PAYLOAD, 93000u, 2000u},
    {FCC_PART_LOG, 95000u, 5000u},
};

void fcc_scheduler_init(fcc_scheduler_t *scheduler)
{
    uint32_t index;

    if (scheduler == NULL) {
        return;
    }
    scheduler->frames_completed = 0u;
    scheduler->dispatches = 0u;
    scheduler->deadline_misses = 0u;
    scheduler->budget_violations = 0u;
    scheduler->max_overrun_us = 0u;
    scheduler->elapsed_us = 0u;
    scheduler->timing_fault = false;
    for (index = 0u; index < FCC_PARTITION_COUNT; index++) {
        scheduler->overruns[index] = 0u;
        scheduler->dispatches_by_partition[index] = 0u;
        scheduler->misses_by_partition[index] = 0u;
    }
}

const fcc_window_t *fcc_scheduler_window_table(uint32_t *count)
{
    if (count != NULL) {
        *count = FCC_WINDOW_COUNT;
    }
    return WINDOWS;
}

const fcc_partition_spec_t *fcc_scheduler_partition_table(void)
{
    return PARTITION_SPECS;
}

fcc_status_t fcc_scheduler_run_frame(fcc_scheduler_t *scheduler,
                                     const uint32_t *execution_us_by_partition,
                                     fcc_window_trace_t *trace, size_t trace_capacity,
                                     size_t *trace_count)
{
    uint64_t used_us[FCC_PARTITION_COUNT] = {0u, 0u, 0u, 0u, 0u, 0u};
    uint32_t window_index;
    uint32_t partition_index;
    bool frame_fault = false;

    if (scheduler == NULL) {
        return FCC_ERR_ARGUMENT;
    }
    if ((trace != NULL) && ((trace_capacity < FCC_WINDOW_COUNT) || (trace_count == NULL))) {
        return FCC_ERR_ARGUMENT;
    }
    if ((trace == NULL) && (trace_count != NULL)) {
        return FCC_ERR_ARGUMENT;
    }
    for (window_index = 0u; window_index < FCC_WINDOW_COUNT; window_index++) {
        const fcc_window_t *window = &WINDOWS[window_index];
        uint32_t execution_us;
        bool deadline_miss;
        uint32_t overrun_us;

        if (execution_us_by_partition == NULL) {
            execution_us = (window->duration_us / 4u) * 3u;
        } else {
            execution_us = execution_us_by_partition[(uint32_t)window->partition];
        }
        deadline_miss = execution_us > window->duration_us;
        overrun_us = deadline_miss ? (execution_us - window->duration_us) : 0u;

        scheduler->dispatches++;
        scheduler->dispatches_by_partition[(uint32_t)window->partition]++;
        used_us[(uint32_t)window->partition] += (uint64_t)execution_us;
        if (deadline_miss) {
            scheduler->deadline_misses++;
            scheduler->misses_by_partition[(uint32_t)window->partition]++;
            scheduler->overruns[(uint32_t)window->partition] += overrun_us;
            if (overrun_us > scheduler->max_overrun_us) {
                scheduler->max_overrun_us = overrun_us;
            }
            frame_fault = true;
        }
        if (trace != NULL) {
            trace[window_index].frame_index = scheduler->frames_completed;
            trace[window_index].window_index = (uint8_t)window_index;
            trace[window_index].partition = window->partition;
            trace[window_index].offset_us = window->offset_us;
            trace[window_index].duration_us = window->duration_us;
            trace[window_index].execution_us = execution_us;
            trace[window_index].deadline_miss = deadline_miss;
        }
    }
    for (partition_index = 0u; partition_index < FCC_PARTITION_COUNT; partition_index++) {
        if (used_us[partition_index] > (uint64_t)PARTITION_SPECS[partition_index].budget_us) {
            scheduler->budget_violations++;
            frame_fault = true;
        }
    }
    scheduler->frames_completed++;
    scheduler->elapsed_us += FCC_MAJOR_FRAME_US;
    if (frame_fault) {
        scheduler->timing_fault = true;
    }
    if (trace != NULL) {
        *trace_count = FCC_WINDOW_COUNT;
    }
    return frame_fault ? FCC_ERR_TIMING : FCC_OK;
}
