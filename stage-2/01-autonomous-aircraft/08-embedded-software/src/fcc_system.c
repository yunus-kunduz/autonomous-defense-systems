#include "fcc/fcc_system.h"

#define FCC_EVT_ARMED 8101u
#define FCC_EVT_SCHEDULER_FAULT 8102u
#define FCC_EVT_HEALTH_CHANGE 8103u
#define FCC_EVT_HAL_FAIL 8104u
#define FCC_EVT_CMD_REJECT 8105u
#define FCC_EVT_CMD_ACCEPT 8106u
#define FCC_EVT_TERM_LATCH 8107u
#define FCC_EVT_LATCH_RESET 8108u
#define FCC_EVT_OVERRIDE 8109u
#define FCC_EVT_RTB_REQUEST 8110u

static void system_log(fcc_system_t *system, fcc_log_severity_t severity, uint32_t event_id,
                       const char *code)
{
    (void)fcc_log_event(&system->log, system->utc_ms, system->monotonic_us, FCC_PART_HEALTH,
                        severity, event_id, code);
}

fcc_status_t fcc_system_init(fcc_system_t *system, const fcc_config_t *config,
                             const fcc_hal_t *hal, uint32_t run_id, uint64_t utc_start_ms)
{
    uint32_t timeout_ms;
    uint32_t max_missed;

    if ((system == NULL) || (config == NULL)) {
        return FCC_ERR_ARGUMENT;
    }
    system->config = *config;
    system->health_state = FCC_HEALTH_INVALID;
    fcc_scheduler_init(&system->scheduler);
    timeout_ms = (config->watchdog_timeout_ms >= 100u) ? config->watchdog_timeout_ms : 150u;
    max_missed = (config->watchdog_max_missed_frames >= 1u)
                     ? config->watchdog_max_missed_frames
                     : 2u;
    fcc_watchdog_init(&system->watchdog, timeout_ms, max_missed);
    fcc_log_init(&system->log, run_id, config->valid ? config->config_hash : 0u);
    fcc_hal_safe_command(&system->last_command);
    system->hal = hal;
    system->armed = false;
    system->termination_latched = false;
    system->manual_override = false;
    system->rtb_requested = false;
    system->command_last_nonce = 0u;
    system->frame_index = 0u;
    system->run_id = run_id;
    system->monotonic_us = 0u;
    system->utc_ms = utc_start_ms;
    return FCC_OK;
}

fcc_status_t fcc_system_arm(fcc_system_t *system)
{
    if (system == NULL) {
        return FCC_ERR_ARGUMENT;
    }
    if (!system->config.valid) {
        system_log(system, FCC_LOG_CRITICAL, FCC_EVT_CMD_REJECT, "ARM_CONFIG_INVALID");
        return FCC_ERR_STATE;
    }
    if (system->termination_latched || system->watchdog.fault_latched) {
        system_log(system, FCC_LOG_WARNING, FCC_EVT_CMD_REJECT, "ARM_LATCHED");
        return FCC_ERR_STATE;
    }
    system->armed = true;
    system_log(system, FCC_LOG_INFO, FCC_EVT_ARMED, "ARMED");
    return FCC_OK;
}

static bool role_is_authorised_for_reset(fcc_role_t role)
{
    return (role == FCC_ROLE_OPERATOR) || (role == FCC_ROLE_TEST_CONDUCTOR) ||
           (role == FCC_ROLE_MAINTENANCE);
}

fcc_status_t fcc_system_apply_command(fcc_system_t *system,
                                      const fcc_authenticated_command_t *command,
                                      const uint8_t *key, size_t key_length, uint64_t now_ms,
                                      fcc_role_t expected_role)
{
    fcc_status_t status;

    if ((system == NULL) || (command == NULL) || (key == NULL) || (key_length == 0u)) {
        return FCC_ERR_ARGUMENT;
    }
    status = fcc_command_verify(command, key, key_length, now_ms, FCC_COMMAND_MAX_AGE_MS,
                                expected_role, &system->command_last_nonce);
    if (status != FCC_OK) {
        system_log(system, FCC_LOG_CRITICAL, FCC_EVT_CMD_REJECT, "CMD_AUTH_REJECT");
        return status;
    }
    system_log(system, FCC_LOG_INFO, FCC_EVT_CMD_ACCEPT, "CMD_ACCEPTED");
    switch (command->action) {
    case FCC_CMD_OVERRIDE:
        system->manual_override = true;
        system_log(system, FCC_LOG_WARNING, FCC_EVT_OVERRIDE, "MANUAL_OVERRIDE");
        return FCC_OK;
    case FCC_CMD_RTB:
        system->rtb_requested = true;
        system_log(system, FCC_LOG_INFO, FCC_EVT_RTB_REQUEST, "RTB_REQUESTED");
        return FCC_OK;
    case FCC_CMD_TERMINATION: {
        fcc_status_t write_status = FCC_OK;
        system->termination_latched = true;
        fcc_hal_safe_command(&system->last_command);
        if ((system->hal != NULL) && (system->hal->write_actuators != NULL)) {
            write_status = system->hal->write_actuators(system->hal->context,
                                                        &system->last_command);
        }
        system_log(system, FCC_LOG_CRITICAL, FCC_EVT_TERM_LATCH, "TERMINATION_LATCHED");
        if (write_status != FCC_OK) {
            fcc_watchdog_force_fault(&system->watchdog, FCC_WATCHDOG_FAULT_HAL);
            system_log(system, FCC_LOG_CRITICAL, FCC_EVT_HAL_FAIL, "HAL_SAFE_WRITE_FAIL");
            return FCC_ERR_HAL;
        }
        return FCC_OK;
    }
    case FCC_CMD_RESET_LATCH:
        system_log(system, FCC_LOG_WARNING, FCC_EVT_CMD_REJECT, "RESET_NEEDS_GROUND_AUTH");
        return FCC_ERR_STATE;
    default:
        return FCC_ERR_ARGUMENT;
    }
}

fcc_status_t fcc_system_reset_latch(fcc_system_t *system, bool on_ground, bool authorised,
                                    fcc_role_t role)
{
    fcc_status_t watchdog_status;

    if (system == NULL) {
        return FCC_ERR_ARGUMENT;
    }
    if (!on_ground) {
        system_log(system, FCC_LOG_WARNING, FCC_EVT_CMD_REJECT, "RESET_NOT_ON_GROUND");
        return FCC_ERR_STATE;
    }
    if (!authorised || !role_is_authorised_for_reset(role)) {
        system_log(system, FCC_LOG_CRITICAL, FCC_EVT_CMD_REJECT, "RESET_UNAUTHORISED");
        return FCC_ERR_AUTH;
    }
    system->termination_latched = false;
    system->manual_override = false;
    system->rtb_requested = false;
    system->armed = false;
    fcc_hal_safe_command(&system->last_command);
    watchdog_status = fcc_watchdog_reset(&system->watchdog, true, true);
    system_log(system, FCC_LOG_INFO, FCC_EVT_LATCH_RESET, "LATCH_RESET");
    return watchdog_status;
}

fcc_status_t fcc_system_step(fcc_system_t *system, const fcc_system_inputs_t *inputs,
                             const uint32_t *execution_us_by_partition)
{
    fcc_health_inputs_t health_inputs;
    fcc_health_state_t previous_health;
    uint32_t previous_faults;
    uint32_t required_mask;
    uint32_t new_faults;
    fcc_status_t scheduler_status;
    fcc_status_t command_status = FCC_OK;
    fcc_status_t result;
    bool gate_ok;

    if ((system == NULL) || (inputs == NULL)) {
        return FCC_ERR_ARGUMENT;
    }
    previous_health = system->health_state;
    health_inputs = inputs->health_inputs;
    health_inputs.config_valid = system->config.valid;
    system->health_state = fcc_health_evaluate(&health_inputs);
    if (system->health_state != previous_health) {
        system_log(system, FCC_LOG_CAUTION, FCC_EVT_HEALTH_CHANGE, "HEALTH_CHANGE");
    }
    scheduler_status = fcc_scheduler_run_frame(&system->scheduler, execution_us_by_partition,
                                               NULL, 0u, NULL);
    previous_faults = system->watchdog.fault_flags;
    required_mask = (inputs->required_mask == 0u) ? 0x3Fu : inputs->required_mask;
    (void)fcc_watchdog_step(&system->watchdog, inputs->frame_elapsed_ms, inputs->heartbeat_mask,
                            required_mask, scheduler_status == FCC_OK, system->health_state,
                            system->config.valid);
    new_faults = system->watchdog.fault_flags & (~previous_faults);
    if (new_faults != 0u) {
        if ((new_faults & FCC_WATCHDOG_FAULT_SCHEDULER) != 0u) {
            system_log(system, FCC_LOG_CRITICAL, FCC_EVT_SCHEDULER_FAULT,
                       "SCHEDULER_TIMING_FAULT");
        }
        if ((new_faults &
             (FCC_WATCHDOG_FAULT_TIMEOUT | FCC_WATCHDOG_FAULT_HEARTBEAT |
              FCC_WATCHDOG_FAULT_HEALTH | FCC_WATCHDOG_FAULT_CONFIG)) != 0u) {
            system_log(system, FCC_LOG_CRITICAL, FCC_EVT_SCHEDULER_FAULT, "WATCHDOG_FAULT");
        }
    }
    gate_ok = system->armed && !system->termination_latched &&
              fcc_watchdog_gate_ok(&system->watchdog) &&
              (system->health_state != FCC_HEALTH_CRITICAL) &&
              (system->health_state != FCC_HEALTH_INVALID);
    system->last_command = inputs->requested_command;
    command_status = fcc_hal_clamp_command(&system->last_command, &system->config, gate_ok);
    result = command_status;
    if (system->hal != NULL && system->hal->write_actuators != NULL) {
        fcc_status_t hal_status =
            system->hal->write_actuators(system->hal->context, &system->last_command);
        if (hal_status != FCC_OK) {
            fcc_watchdog_force_fault(&system->watchdog, FCC_WATCHDOG_FAULT_HAL);
            system_log(system, FCC_LOG_CRITICAL, FCC_EVT_HAL_FAIL, "HAL_WRITE_FAIL");
            result = FCC_ERR_HAL;
        }
    }
    system->frame_index++;
    system->monotonic_us += FCC_MAJOR_FRAME_US;
    system->utc_ms += (FCC_MAJOR_FRAME_US / 1000u);
    if ((result != FCC_ERR_HAL) && (scheduler_status != FCC_OK)) {
        result = scheduler_status;
    }
    return result;
}
