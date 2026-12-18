/* SPDX-License-Identifier: MIT
 * Project 02 real-time firmware baseline - common types.
 */
#ifndef MKR_TYPES_H
#define MKR_TYPES_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#define MKR_ARRAY_LEN(array) (sizeof(array) / sizeof((array)[0]))

typedef enum {
    MKR_OK = 0,
    MKR_ERR_INVALID = -1,
    MKR_ERR_RANGE = -2,
    MKR_ERR_STALE = -3,
    MKR_ERR_TIMEOUT = -4,
    MKR_ERR_FAULT = -5,
    MKR_ERR_DENIED = -6,
    MKR_ERR_CRC = -7,
    MKR_ERR_SEQUENCE = -8,
    MKR_ERR_BUSY = -9,
    MKR_ERR_AUTH = -10
} mkr_status_t;

typedef uint64_t mkr_time_us_t;

static inline float mkr_clampf(float value, float low, float high)
{
    if (value < low) {
        return low;
    }
    if (value > high) {
        return high;
    }
    return value;
}

static inline float mkr_absf(float value)
{
    return (value < 0.0f) ? -value : value;
}

#endif /* MKR_TYPES_H */
