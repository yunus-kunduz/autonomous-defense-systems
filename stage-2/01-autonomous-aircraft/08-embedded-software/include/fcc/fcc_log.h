#ifndef FCC_LOG_H
#define FCC_LOG_H

#include "fcc/fcc_types.h"

#define FCC_LOG_CAPACITY 128u
#define FCC_LOG_CODE_LEN 24u

typedef enum {
    FCC_LOG_INFO = 0,
    FCC_LOG_CAUTION = 1,
    FCC_LOG_WARNING = 2,
    FCC_LOG_CRITICAL = 3
} fcc_log_severity_t;

typedef struct {
    uint64_t seq;
    uint64_t utc_ms;
    uint64_t monotonic_us;
    uint32_t event_id;
    uint32_t config_hash;
    uint32_t run_id;
    uint16_t source;
    uint8_t severity;
    char code[FCC_LOG_CODE_LEN];
} fcc_log_record_t;

typedef struct {
    fcc_log_record_t records[FCC_LOG_CAPACITY];
    uint32_t count;
    uint32_t overflow_count;
    uint32_t critical_dropped;
    uint64_t next_seq;
    uint32_t config_hash;
    uint32_t run_id;
} fcc_log_t;

void fcc_log_init(fcc_log_t *log, uint32_t run_id, uint32_t config_hash);
fcc_status_t fcc_log_event(fcc_log_t *log, uint64_t utc_ms, uint64_t monotonic_us,
                           fcc_partition_t source, fcc_log_severity_t severity,
                           uint32_t event_id, const char *code);
uint32_t fcc_log_count(const fcc_log_t *log);
const fcc_log_record_t *fcc_log_at(const fcc_log_t *log, uint32_t index);

#endif
