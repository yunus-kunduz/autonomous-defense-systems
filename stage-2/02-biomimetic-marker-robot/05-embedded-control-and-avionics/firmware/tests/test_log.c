/* SPDX-License-Identifier: MIT */
#include <string.h>

#include "mkr_crc.h"
#include "mkr_log.h"
#include "test_runner.h"
#include "test_support.h"

void test_crc_vectors(void)
{
    const uint8_t check[] = "123456789";
    const uint8_t zero[4] = {0u, 0u, 0u, 0u};
    const uint8_t one = 0xA5u;

    CHECK_EQ_INT(mkr_crc32(check, 9u), 0xCBF43926u);
    CHECK_EQ_INT(mkr_crc16_ccitt(check, 9u), 0x29B1u);
    CHECK_EQ_INT(mkr_crc32(NULL, 9u), 0u);
    CHECK_EQ_INT(mkr_crc16_ccitt(NULL, 9u), 0u);
    CHECK_EQ_INT(mkr_crc32(zero, 4u), 0x2144DF1Cu);
    CHECK(mkr_crc32(&one, 1u) != 0u);
}

void test_log_capacity_and_corruption(void)
{
    mkr_log_t log;
    mkr_log_record_t record;
    mkr_log_record_t first;
    uint32_t index = 0u;

    CHECK_EQ_INT(log_append(NULL, MKR_LOG_BOOT, MKR_LOG_SEVERITY_INFO, 0u, 0u, 0u),
                 MKR_ERR_INVALID);
    log_init(&log);
    CHECK_EQ_INT(log_count(&log), 0);
    CHECK(log_verify(&log));
    for (index = 0u; index < (uint32_t)MKR_LOG_CAPACITY; ++index) {
        CHECK_EQ_INT(log_append(&log, MKR_LOG_BOOT, MKR_LOG_SEVERITY_INFO, index, 0u,
                                1000u + index),
                     MKR_OK);
    }
    CHECK_EQ_INT(log_count(&log), MKR_LOG_CAPACITY);
    CHECK(log_verify(&log));

    /* A critical record evicts one non-critical record first. */
    CHECK_EQ_INT(log_append(&log, MKR_LOG_RELEASE, MKR_LOG_SEVERITY_CRITICAL, 7u, 9u, 5000u),
                 MKR_OK);
    CHECK_EQ_INT(log_count(&log), MKR_LOG_CAPACITY);
    CHECK_EQ_INT(log_dropped_info(&log), 1);
    CHECK_EQ_INT(log_dropped_critical(&log), 0);
    CHECK(log_verify(&log));
    CHECK(log_at(&log, (uint32_t)MKR_LOG_CAPACITY - 1u, &record));
    CHECK_EQ_INT(record.code, MKR_LOG_RELEASE);
    CHECK_EQ_INT(record.detail_a, 7);
    CHECK_EQ_INT(record.id, MKR_LOG_CAPACITY + 1u);
    CHECK(!log_at(&log, (uint32_t)MKR_LOG_CAPACITY, &record));
    CHECK(!log_at(&log, 0u, NULL));

    /* With every slot critical, a new critical record evicts the oldest one;
     * a non-critical record cannot displace critical evidence. */
    log_init(&log);
    for (index = 0u; index < (uint32_t)MKR_LOG_CAPACITY; ++index) {
        CHECK_EQ_INT(log_append(&log, MKR_LOG_FAULT, MKR_LOG_SEVERITY_CRITICAL, index, 1u,
                                6000u + index),
                     MKR_OK);
    }
    CHECK_EQ_INT(log_append(&log, MKR_LOG_TAMPER, MKR_LOG_SEVERITY_CRITICAL, 99u, 0u, 7000u),
                 MKR_OK);
    CHECK_EQ_INT(log_count(&log), MKR_LOG_CAPACITY);
    CHECK_EQ_INT(log_dropped_info(&log), 0);
    CHECK_EQ_INT(log_dropped_critical(&log), 1);
    CHECK(log_verify(&log));
    CHECK_EQ_INT(log_append(&log, MKR_LOG_BOOT, MKR_LOG_SEVERITY_INFO, 0u, 0u, 7001u),
                 MKR_ERR_BUSY);
    CHECK_EQ_INT(log_dropped_info(&log), 1);
    CHECK_EQ_INT(log_dropped_critical(&log), 1);
    CHECK_EQ_INT(log_count(&log), MKR_LOG_CAPACITY);

    /* Per-record CRC detects any mutation of stored evidence. */
    CHECK(log_at(&log, 0u, &first));
    record = first;
    CHECK(record.crc32 == log_crc32(&record));
    record.detail_b ^= 1u;
    CHECK(record.crc32 != log_crc32(&record));
    log.records[0].detail_b ^= 1u;
    CHECK(!log_verify(&log));
    log.records[0] = first;
    CHECK(log_verify(&log));
    CHECK(!log_verify(NULL));
    CHECK_EQ_INT(log_count(NULL), 0);
    CHECK_EQ_INT(log_dropped_info(NULL), 0);
    CHECK_EQ_INT(log_dropped_critical(NULL), 0);
    CHECK_EQ_INT(log_crc32(NULL), 0u);
}
