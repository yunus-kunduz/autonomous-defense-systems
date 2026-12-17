#include "fcc/fcc_health.h"

fcc_health_state_t fcc_health_evaluate(const fcc_health_inputs_t *inputs)
{
    if (inputs == NULL) {
        return FCC_HEALTH_INVALID;
    }
    if (!inputs->config_valid) {
        return FCC_HEALTH_INVALID;
    }
    if (!inputs->nav_valid || !inputs->actuator_valid || !inputs->power_ok ||
        !inputs->geofence_ok) {
        return FCC_HEALTH_CRITICAL;
    }
    if (!inputs->sensor_valid) {
        return FCC_HEALTH_DEGRADED;
    }
    return FCC_HEALTH_NOMINAL;
}
