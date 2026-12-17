#include "fcc/fcc_log.h"

void fcc_log_init(fcc_log_t *log, uint32_t run_id, uint32_t config_hash)
{
    if (log == NULL) {
        return;
    }
    log->count = 0u;
    log->overflow_count = 0u;
    log->critical_dropped = 0u;
    log->next_seq = 1u;
    log->config_hash = config_hash;
    log->run_id = run_id;
}

static bool code_is_valid(const char *code)
{
    size_t index = 0u;

    if (code == NULL) {
        return false;
    }
    while (code[index] != '\0') {
        if (index >= (FCC_LOG_CODE_LEN - 1u)) {
            return false;
        }
        index++;
    }
    return index > 0u;
}

static void fill_record(fcc_log_record_t *record, const fcc_log_t *log, uint64_t utc_ms,
                        uint64_t monotonic_us, fcc_partition_t source,
                        fcc_log_severity_t severity, uint32_t event_id, const char *code,
                        uint64_t seq)
{
    size_t index = 0u;

    record->seq = seq;
    record->utc_ms = utc_ms;
    record->monotonic_us = monotonic_us;
    record->event_id = event_id;
    record->config_hash = log->config_hash;
    record->run_id = log->run_id;
    record->source = (uint16_t)source;
    record->severity = (uint8_t)severity;
    while ((code[index] != '\0') && (index < (FCC_LOG_CODE_LEN - 1u))) {
        record->code[index] = code[index];
        index++;
    }
    record->code[index] = '\0';
}

fcc_status_t fcc_log_event(fcc_log_t *log, uint64_t utc_ms, uint64_t monotonic_us,
                           fcc_partition_t source, fcc_log_severity_t severity,
                           uint32_t event_id, const char *code)
{
    uint32_t index;
    uint32_t replace_index;
    bool found_replacement;
    uint64_t sequence;

    if ((log == NULL) || !code_is_valid(code) ||
        ((uint32_t)severity > (uint32_t)FCC_LOG_CRITICAL)) {
        return FCC_ERR_ARGUMENT;
    }
    sequence = log->next_seq;
    log->next_seq++;
    if (log->count < FCC_LOG_CAPACITY) {
        fill_record(&log->records[log->count], log, utc_ms, monotonic_us, source, severity,
                    event_id, code, sequence);
        log->count++;
        return FCC_OK;
    }
    log->overflow_count++;
    if (severity != FCC_LOG_CRITICAL) {
        return FCC_ERR_OVERFLOW;
    }
    replace_index = 0u;
    found_replacement = false;
    for (index = 0u; index < log->count; index++) {
        if (log->records[index].severity < (uint8_t)FCC_LOG_CRITICAL) {
            replace_index = index;
            found_replacement = true;
            break;
        }
    }
    if (!found_replacement) {
        for (index = 1u; index < log->count; index++) {
            if (log->records[index].seq < log->records[replace_index].seq) {
                replace_index = index;
            }
        }
        log->critical_dropped++;
    }
    fill_record(&log->records[replace_index], log, utc_ms, monotonic_us, source, severity,
                event_id, code, sequence);
    return FCC_ERR_OVERFLOW;
}

uint32_t fcc_log_count(const fcc_log_t *log)
{
    if (log == NULL) {
        return 0u;
    }
    return log->count;
}

const fcc_log_record_t *fcc_log_at(const fcc_log_t *log, uint32_t index)
{
    if ((log == NULL) || (index >= log->count)) {
        return NULL;
    }
    return &log->records[index];
}
