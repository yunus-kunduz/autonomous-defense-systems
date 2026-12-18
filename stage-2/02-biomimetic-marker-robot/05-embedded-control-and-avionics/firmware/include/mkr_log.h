/* SPDX-License-Identifier: MIT
 * Fixed-capacity, critical-preserving event log with per-record CRC.
 */
#ifndef MKR_LOG_H
#define MKR_LOG_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "mkr_config.h"
#include "mkr_types.h"

typedef enum {
    MKR_LOG_BOOT = 1,
    MKR_LOG_ARM_REQUEST,
    MKR_LOG_ARMED,
    MKR_LOG_APPROVAL_PENDING,
    MKR_LOG_RELEASE,
    MKR_LOG_DENY,
    MKR_LOG_FAULT,
    MKR_LOG_TAMPER,
    MKR_LOG_FAULT_CLEAR,
    MKR_LOG_CONFIG,
    MKR_LOG_SAFE_LOCKED,
    MKR_LOG_CODE_COUNT
} mkr_log_code_t;

typedef enum {
    MKR_LOG_SEVERITY_INFO = 0,
    MKR_LOG_SEVERITY_WARNING,
    MKR_LOG_SEVERITY_CRITICAL
} mkr_log_severity_t;

typedef struct {
    uint32_t id;
    uint64_t timestamp_us;
    uint8_t code;
    uint8_t severity;
    uint16_t reserved;
    uint32_t detail_a;
    uint32_t detail_b;
    uint32_t crc32;
} mkr_log_record_t;

typedef struct {
    mkr_log_record_t records[MKR_LOG_CAPACITY];
    uint32_t count;
    uint32_t next_id;
    uint32_t dropped_info;
    uint32_t dropped_critical;
    uint32_t corrupt_records;
    bool initialized;
} mkr_log_t;

void log_init(mkr_log_t *log);
mkr_status_t log_append(mkr_log_t *log, mkr_log_code_t code, mkr_log_severity_t severity,
                        uint32_t detail_a, uint32_t detail_b, uint64_t timestamp_us);
uint32_t log_crc32(const mkr_log_record_t *record);
bool log_verify(const mkr_log_t *log);
uint32_t log_count(const mkr_log_t *log);
uint32_t log_dropped_info(const mkr_log_t *log);
uint32_t log_dropped_critical(const mkr_log_t *log);
bool log_at(const mkr_log_t *log, uint32_t index, mkr_log_record_t *record);

#endif /* MKR_LOG_H */
