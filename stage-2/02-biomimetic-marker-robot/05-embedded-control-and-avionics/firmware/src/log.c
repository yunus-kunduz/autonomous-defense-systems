/* SPDX-License-Identifier: MIT */
#include "mkr_log.h"

#include <string.h>

static uint32_t crc32_update(uint32_t crc, uint8_t byte)
{
    uint32_t value = crc ^ (uint32_t)byte;
    uint8_t bit = 0u;

    for (bit = 0u; bit < 8u; ++bit) {
        if ((value & 1u) != 0u) {
            value = (value >> 1) ^ 0xEDB88320u;
        } else {
            value >>= 1;
        }
    }
    return value;
}

static uint32_t log_crc_fields(uint32_t id, uint64_t timestamp_us, uint8_t code, uint8_t severity,
                               uint32_t detail_a, uint32_t detail_b)
{
    uint8_t bytes[24];
    uint32_t crc = 0xFFFFFFFFu;
    size_t index = 0u;

    bytes[0] = (uint8_t)(id & 0xFFu);
    bytes[1] = (uint8_t)((id >> 8) & 0xFFu);
    bytes[2] = (uint8_t)((id >> 16) & 0xFFu);
    bytes[3] = (uint8_t)((id >> 24) & 0xFFu);
    bytes[4] = (uint8_t)(timestamp_us & 0xFFu);
    bytes[5] = (uint8_t)((timestamp_us >> 8) & 0xFFu);
    bytes[6] = (uint8_t)((timestamp_us >> 16) & 0xFFu);
    bytes[7] = (uint8_t)((timestamp_us >> 24) & 0xFFu);
    bytes[8] = (uint8_t)((timestamp_us >> 32) & 0xFFu);
    bytes[9] = (uint8_t)((timestamp_us >> 40) & 0xFFu);
    bytes[10] = (uint8_t)((timestamp_us >> 48) & 0xFFu);
    bytes[11] = (uint8_t)((timestamp_us >> 56) & 0xFFu);
    bytes[12] = code;
    bytes[13] = severity;
    bytes[14] = (uint8_t)(detail_a & 0xFFu);
    bytes[15] = (uint8_t)((detail_a >> 8) & 0xFFu);
    bytes[16] = (uint8_t)((detail_a >> 16) & 0xFFu);
    bytes[17] = (uint8_t)((detail_a >> 24) & 0xFFu);
    bytes[18] = (uint8_t)(detail_b & 0xFFu);
    bytes[19] = (uint8_t)((detail_b >> 8) & 0xFFu);
    bytes[20] = (uint8_t)((detail_b >> 16) & 0xFFu);
    bytes[21] = (uint8_t)((detail_b >> 24) & 0xFFu);
    bytes[22] = 0u;
    bytes[23] = 0u;
    for (index = 0u; index < sizeof(bytes); ++index) {
        crc = crc32_update(crc, bytes[index]);
    }
    return crc ^ 0xFFFFFFFFu;
}

void log_init(mkr_log_t *log)
{
    if (log == NULL) {
        return;
    }
    (void)memset(log, 0, sizeof(*log));
    log->next_id = 1u;
    log->initialized = true;
}

uint32_t log_crc32(const mkr_log_record_t *record)
{
    if (record == NULL) {
        return 0u;
    }
    return log_crc_fields(record->id, record->timestamp_us, record->code, record->severity,
                          record->detail_a, record->detail_b);
}

static bool record_valid(const mkr_log_record_t *record)
{
    return (record->id != 0u) && (record->crc32 == log_crc32(record));
}

static void remove_record(mkr_log_t *log, uint32_t index)
{
    uint32_t move_count = log->count - index - 1u;
    if (move_count > 0u) {
        (void)memmove(&log->records[index], &log->records[index + 1u],
                      (size_t)move_count * sizeof(log->records[0]));
    }
    log->count -= 1u;
}

mkr_status_t log_append(mkr_log_t *log, mkr_log_code_t code, mkr_log_severity_t severity,
                        uint32_t detail_a, uint32_t detail_b, uint64_t timestamp_us)
{
    uint32_t index = 0u;

    if ((log == NULL) || !log->initialized) {
        return MKR_ERR_INVALID;
    }
    if (log->count >= (uint32_t)MKR_LOG_CAPACITY) {
        bool found = false;
        for (index = 0u; index < log->count; ++index) {
            if (log->records[index].severity != (uint8_t)MKR_LOG_SEVERITY_CRITICAL) {
                remove_record(log, index);
                log->dropped_info += 1u;
                found = true;
                break;
            }
        }
        if (!found) {
            if (severity != MKR_LOG_SEVERITY_CRITICAL) {
                log->dropped_info += 1u;
                return MKR_ERR_BUSY;
            }
            remove_record(log, 0u);
            log->dropped_critical += 1u;
        }
    }
    {
        mkr_log_record_t *record = &log->records[log->count];
        (void)memset(record, 0, sizeof(*record));
        record->id = log->next_id;
        record->timestamp_us = timestamp_us;
        record->code = (uint8_t)code;
        record->severity = (uint8_t)severity;
        record->detail_a = detail_a;
        record->detail_b = detail_b;
        record->crc32 =
            log_crc_fields(record->id, record->timestamp_us, record->code, record->severity,
                           record->detail_a, record->detail_b);
        log->next_id += 1u;
        log->count += 1u;
    }
    return MKR_OK;
}

bool log_verify(const mkr_log_t *log)
{
    uint32_t index = 0u;

    if ((log == NULL) || !log->initialized) {
        return false;
    }
    for (index = 0u; index < log->count; ++index) {
        if (!record_valid(&log->records[index])) {
            return false;
        }
    }
    return true;
}

uint32_t log_count(const mkr_log_t *log)
{
    return (log == NULL) ? 0u : log->count;
}

uint32_t log_dropped_info(const mkr_log_t *log)
{
    return (log == NULL) ? 0u : log->dropped_info;
}

uint32_t log_dropped_critical(const mkr_log_t *log)
{
    return (log == NULL) ? 0u : log->dropped_critical;
}

bool log_at(const mkr_log_t *log, uint32_t index, mkr_log_record_t *record)
{
    if ((log == NULL) || !log->initialized || (record == NULL) || (index >= log->count)) {
        return false;
    }
    *record = log->records[index];
    return true;
}

