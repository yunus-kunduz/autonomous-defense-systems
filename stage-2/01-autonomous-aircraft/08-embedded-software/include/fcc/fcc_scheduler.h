#ifndef FCC_SCHEDULER_H
#define FCC_SCHEDULER_H

#include "fcc/fcc_types.h"

typedef struct {
    fcc_partition_t partition;
    uint32_t offset_us;
    uint32_t duration_us;
} fcc_window_t;

typedef struct {
    fcc_partition_t partition;
    uint32_t period_us;
    uint32_t budget_us;
} fcc_partition_spec_t;

typedef struct {
    uint32_t frame_index;
    uint8_t window_index;
    fcc_partition_t partition;
    uint32_t offset_us;
    uint32_t duration_us;
    uint32_t execution_us;
    bool deadline_miss;
} fcc_window_trace_t;

typedef struct {
    uint32_t frames_completed;
    uint32_t dispatches;
    uint32_t deadline_misses;
    uint32_t budget_violations;
    uint32_t max_overrun_us;
    uint32_t overruns[FCC_PARTITION_COUNT];
    uint32_t dispatches_by_partition[FCC_PARTITION_COUNT];
    uint32_t misses_by_partition[FCC_PARTITION_COUNT];
    uint32_t elapsed_us;
    bool timing_fault;
} fcc_scheduler_t;

void fcc_scheduler_init(fcc_scheduler_t *scheduler);
const fcc_window_t *fcc_scheduler_window_table(uint32_t *count);
const fcc_partition_spec_t *fcc_scheduler_partition_table(void);
fcc_status_t fcc_scheduler_run_frame(fcc_scheduler_t *scheduler,
                                     const uint32_t *execution_us_by_partition,
                                     fcc_window_trace_t *trace, size_t trace_capacity,
                                     size_t *trace_count);

#endif
