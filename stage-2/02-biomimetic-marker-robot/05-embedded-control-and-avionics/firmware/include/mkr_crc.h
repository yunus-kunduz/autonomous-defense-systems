/* SPDX-License-Identifier: MIT
 * CRC helpers shared by configuration, IPC and log records.
 */
#ifndef MKR_CRC_H
#define MKR_CRC_H

#include <stddef.h>
#include <stdint.h>

uint32_t mkr_crc32(const uint8_t *data, size_t len);
uint16_t mkr_crc16_ccitt(const uint8_t *data, size_t len);

#endif /* MKR_CRC_H */
