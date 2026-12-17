#include "fcc/fcc_types.h"

#include <float.h>

const char *fcc_status_string(fcc_status_t status)
{
    switch (status) {
    case FCC_OK:
        return "OK";
    case FCC_ERR_ARGUMENT:
        return "ARGUMENT";
    case FCC_ERR_RANGE:
        return "RANGE";
    case FCC_ERR_VERSION:
        return "VERSION";
    case FCC_ERR_FORMAT:
        return "FORMAT";
    case FCC_ERR_AUTH:
        return "AUTH";
    case FCC_ERR_STALE:
        return "STALE";
    case FCC_ERR_REPLAY:
        return "REPLAY";
    case FCC_ERR_STATE:
        return "STATE";
    case FCC_ERR_TIMING:
        return "TIMING";
    case FCC_ERR_TIMEOUT:
        return "TIMEOUT";
    case FCC_ERR_HAL:
        return "HAL";
    case FCC_ERR_OVERFLOW:
        return "OVERFLOW";
    default:
        return "UNKNOWN";
    }
}

const char *fcc_health_string(fcc_health_state_t state)
{
    switch (state) {
    case FCC_HEALTH_NOMINAL:
        return "NOMINAL";
    case FCC_HEALTH_DEGRADED:
        return "DEGRADED";
    case FCC_HEALTH_CRITICAL:
        return "CRITICAL";
    case FCC_HEALTH_INVALID:
        return "INVALID";
    default:
        return "UNKNOWN";
    }
}

bool fcc_float_is_finite(float value)
{
    /* NaN fails the self-comparison; +/- infinity fails the FLT_MAX bounds. */
    return (value == value) && (value >= -FLT_MAX) && (value <= FLT_MAX);
}
