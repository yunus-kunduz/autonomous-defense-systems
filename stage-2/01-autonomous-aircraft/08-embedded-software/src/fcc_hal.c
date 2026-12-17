#include "fcc/fcc_hal.h"

void fcc_hal_safe_command(fcc_actuator_cmd_t *command)
{
    if (command == NULL) {
        return;
    }
    command->aileron_rad = 0.0f;
    command->elevator_rad = 0.0f;
    command->rudder_rad = 0.0f;
    command->prop_thrust_norm = 0.0f;
    command->vtol_thrust_norm = 0.0f;
    command->tilt_rad = 0.0f;
    command->valid = false;
    command->clamped = false;
    command->clamp_flags = 0u;
}

static float clamp_channel(float value, float minimum, float maximum, uint32_t flag,
                           uint32_t *flags)
{
    if (value < minimum) {
        *flags |= flag;
        return minimum;
    }
    if (value > maximum) {
        *flags |= flag;
        return maximum;
    }
    return value;
}

fcc_status_t fcc_hal_clamp_command(fcc_actuator_cmd_t *command, const fcc_config_t *config,
                                   bool gate_ok)
{
    uint32_t flags = 0u;

    if ((command == NULL) || (config == NULL)) {
        return FCC_ERR_ARGUMENT;
    }
    command->clamped = false;
    command->clamp_flags = 0u;
    if (!gate_ok || !command->valid) {
        fcc_hal_safe_command(command);
        return FCC_ERR_STATE;
    }
    if (!fcc_float_is_finite(command->aileron_rad) ||
        !fcc_float_is_finite(command->elevator_rad) ||
        !fcc_float_is_finite(command->rudder_rad) ||
        !fcc_float_is_finite(command->prop_thrust_norm) ||
        !fcc_float_is_finite(command->vtol_thrust_norm) ||
        !fcc_float_is_finite(command->tilt_rad)) {
        fcc_hal_safe_command(command);
        return FCC_ERR_RANGE;
    }
    command->aileron_rad =
        clamp_channel(command->aileron_rad, -config->aileron_limit_rad,
                      config->aileron_limit_rad, FCC_CLAMP_AILERON, &flags);
    command->elevator_rad =
        clamp_channel(command->elevator_rad, -config->elevator_limit_rad,
                      config->elevator_limit_rad, FCC_CLAMP_ELEVATOR, &flags);
    command->rudder_rad =
        clamp_channel(command->rudder_rad, -config->rudder_limit_rad,
                      config->rudder_limit_rad, FCC_CLAMP_RUDDER, &flags);
    command->prop_thrust_norm =
        clamp_channel(command->prop_thrust_norm, 0.0f, 1.0f, FCC_CLAMP_PROP, &flags);
    command->vtol_thrust_norm =
        clamp_channel(command->vtol_thrust_norm, 0.0f, 1.0f, FCC_CLAMP_VTOL, &flags);
    command->tilt_rad = clamp_channel(command->tilt_rad, config->tilt_min_rad,
                                      config->tilt_max_rad, FCC_CLAMP_TILT, &flags);
    command->clamped = flags != 0u;
    command->clamp_flags = flags;
    return FCC_OK;
}

void fcc_hal_sim_init(fcc_hal_sim_t *sim)
{
    if (sim == NULL) {
        return;
    }
    fcc_hal_safe_command(&sim->last_command);
    sim->write_count = 0u;
    sim->rejected_count = 0u;
    sim->fail_next = false;
}

fcc_status_t fcc_hal_sim_write(void *context, const fcc_actuator_cmd_t *command)
{
    fcc_hal_sim_t *sim = (fcc_hal_sim_t *)context;

    if ((sim == NULL) || (command == NULL)) {
        return FCC_ERR_ARGUMENT;
    }
    if (sim->fail_next) {
        sim->fail_next = false;
        sim->rejected_count++;
        return FCC_ERR_HAL;
    }
    sim->last_command = *command;
    sim->write_count++;
    return FCC_OK;
}

fcc_hal_t fcc_hal_sim_interface(fcc_hal_sim_t *sim)
{
    fcc_hal_t interface;

    interface.context = sim;
    interface.write_actuators = fcc_hal_sim_write;
    return interface;
}
