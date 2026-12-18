/* SPDX-License-Identifier: MIT */
#include "mkr_crc.h"

uint32_t mkr_crc32(const uint8_t *data, size_t len)
{
    uint32_t crc = 0xFFFFFFFFu;
    size_t index = 0u;
    uint8_t bit = 0u;

    if (data == NULL) {
        return 0u;
    }
    for (index = 0u; index < len; ++index) {
        crc ^= (uint32_t)data[index];
        for (bit = 0u; bit < 8u; ++bit) {
            if ((crc & 1u) != 0u) {
                crc = (crc >> 1) ^ 0xEDB88320u;
            } else {
                crc >>= 1;
            }
        }
    }
    return crc ^ 0xFFFFFFFFu;
}

uint16_t mkr_crc16_ccitt(const uint8_t *data, size_t len)
{
    uint16_t crc = 0xFFFFu;
    size_t index = 0u;
    uint8_t bit = 0u;

    if (data == NULL) {
        return 0u;
    }
    for (index = 0u; index < len; ++index) {
        crc ^= (uint16_t)((uint16_t)data[index] << 8);
        for (bit = 0u; bit < 8u; ++bit) {
            if ((crc & 0x8000u) != 0u) {
                crc = (uint16_t)((uint16_t)(crc << 1) ^ 0x1021u);
            } else {
                crc = (uint16_t)(crc << 1);
            }
        }
    }
    return crc;
}
