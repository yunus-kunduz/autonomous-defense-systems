/* SPDX-License-Identifier: MIT */
#include "mkr_payload_gate.h"

#include <string.h>

#include "mkr_hal.h"

static const char *const k_pg_state_names[PG_STATE_COUNT] = {
    "SAFE_LOCKED", "ARM_REQUESTED", "ARMED", "APPROVAL_PENDING",
    "RELEASE_READY", "RELEASED",     "DENIED", "FAULT_LOCKED"
};

static const char *const k_pg_interlock_names[PG_IL_COUNT] = {
    "site_verified_within_0p15m", "geofence_valid",
    "clearance_zone_clear",       "payload_cell_present_locked",
    "physical_arm_switch_armed",  "hitl_approval_valid_unexpired",
    "authority_and_link_valid",   "health_battery_seal_tamper_ok",
    "localization_valid",         "stationary_stance",
    "actuator_rail_enabled_continuity_ok"
};

static const char *const k_pg_transition_ids[MKR_PG_TRANSITION_COUNT] = {
    "PG-T01", "PG-T02", "PG-T03", "PG-T04", "PG-T05", "PG-T06", "PG-T07",
    "PG-T08", "PG-T09", "PG-T10", "PG-T11", "PG-T12", "PG-T13"
};

static const char *const k_pg_global_transition_ids[MKR_PG_GLOBAL_TRANSITION_COUNT] = {
    "PG-G01", "PG-G02", "PG-G03"
};

static bool pg_state_is_armed_window(mkr_pg_state_t state)
{
    return (state == PG_STATE_ARM_REQUESTED) || (state == PG_STATE_ARMED) ||
           (state == PG_STATE_APPROVAL_PENDING) || (state == PG_STATE_RELEASE_READY);
}

static void pg_log_event(mkr_pg_t *gate, mkr_log_code_t code, mkr_log_severity_t severity,
                         uint32_t detail_a, uint32_t detail_b, uint64_t now_us)
{
    if (gate->log != NULL) {
        (void)log_append(gate->log, code, severity, detail_a, detail_b, now_us);
    }
}

static void pg_clear_energy(mkr_pg_t *gate)
{
    uint8_t index = 0u;

    (void)hal_latch_enable_set(false);
    gate->rail_enabled = false;
    for (index = 0u; index < (uint8_t)MKR_CELL_COUNT; ++index) {
        (void)hal_set_cell_driver(index, false);
    }
    gate->active_mask = 0u;
    gate->pulse_driver_on = false;
    gate->pulse_applied = false;
}

static mkr_status_t pg_result_for_state(const mkr_pg_t *gate)
{
    if (gate->state == PG_STATE_FAULT_LOCKED) {
        return MKR_ERR_FAULT;
    }
    if (gate->state == PG_STATE_DENIED) {
        return MKR_ERR_DENIED;
    }
    return MKR_OK;
}

static void pg_enter_state(mkr_pg_t *gate, mkr_pg_state_t state, uint64_t now_us)
{
    gate->state = state;
    gate->state_entry_us = now_us;
}

static void pg_enter_denied(mkr_pg_t *gate, mkr_pg_deny_reason_t reason, uint64_t now_us)
{
    pg_clear_energy(gate);
    gate->deny_count += 1u;
    gate->last_deny_reason = (uint32_t)reason;
    gate->target_cell = 0xFFu;
    pg_enter_state(gate, PG_STATE_DENIED, now_us);
    pg_log_event(gate, MKR_LOG_DENY, MKR_LOG_SEVERITY_WARNING, (uint32_t)reason,
                 gate->attempt_id, now_us);
}

static void pg_enter_fault(mkr_pg_t *gate, mkr_pg_fault_reason_t reason, uint64_t now_us)
{
    pg_clear_energy(gate);
    gate->fault_count += 1u;
    gate->last_fault_reason = (uint32_t)reason;
    pg_enter_state(gate, PG_STATE_FAULT_LOCKED, now_us);
    pg_log_event(gate, MKR_LOG_FAULT, MKR_LOG_SEVERITY_CRITICAL, (uint32_t)reason,
                 gate->target_cell, now_us);
}

static void pg_snapshot_presence(mkr_pg_t *gate, const mkr_pg_inputs_t *inputs)
{
    uint8_t index = 0u;
    for (index = 0u; index < (uint8_t)MKR_CELL_COUNT; ++index) {
        gate->presence_snapshot[index] = inputs->presence[index];
    }
}

static bool arm_guards_ok(const mkr_pg_inputs_t *inputs)
{
    return inputs->inputs_fresh && inputs->config_valid &&
           inputs->no_critical_fault && inputs->tamper_clear && inputs->bay_closed_seal_ok &&
           inputs->bms_env_in_limits && inputs->cell_present_locked &&
           inputs->payload_count_available && inputs->localization_valid &&
           inputs->stationary_stance && (inputs->approval_timeout_ms > 0u) && !inputs->estop;
}

static bool site_guards_ok(const mkr_pg_t *gate, const mkr_pg_inputs_t *inputs)
{
    if (!inputs->inputs_fresh || !inputs->site_verified || !inputs->geofence_valid ||
        !inputs->clearance_clear || !inputs->stationary_stance || !inputs->localization_valid ||
        !inputs->cell_present_locked || !inputs->authority_link_valid ||
        !inputs->target_cell_valid || (inputs->target_cell >= (uint8_t)MKR_CELL_COUNT) ||
        !inputs->presence[inputs->target_cell] ||
        pg_latched_out(gate, inputs->target_cell)) {
        return false;
    }
    return true;
}

void pg_init(mkr_pg_t *gate, mkr_log_t *log, uint64_t now_us)
{
    if (gate == NULL) {
        return;
    }
    (void)memset(gate, 0, sizeof(*gate));
    gate->state = PG_STATE_SAFE_LOCKED;
    gate->log = log;
    gate->state_entry_us = now_us;
    gate->initialized = true;
    pg_clear_energy(gate);
}

const char *pg_state_name(mkr_pg_state_t state)
{
    if ((unsigned)state >= (unsigned)PG_STATE_COUNT) {
        return "UNKNOWN";
    }
    return k_pg_state_names[state];
}

const char *pg_interlock_name(mkr_pg_interlock_t interlock)
{
    if ((unsigned)interlock >= (unsigned)PG_IL_COUNT) {
        return "UNKNOWN";
    }
    return k_pg_interlock_names[interlock];
}

bool pg_interlock_valid(const mkr_pg_inputs_t *inputs, mkr_pg_interlock_t interlock,
                        uint64_t now_us)
{
    (void)now_us;
    if (inputs == NULL) {
        return false;
    }
    switch (interlock) {
    case PG_IL_SITE_VERIFIED:
        return inputs->inputs_fresh && inputs->site_verified;
    case PG_IL_GEOFENCE:
        return inputs->inputs_fresh && inputs->geofence_valid;
    case PG_IL_CLEARANCE:
        return inputs->inputs_fresh && inputs->clearance_clear;
    case PG_IL_CELL_PRESENT_LOCKED:
        return inputs->inputs_fresh && inputs->cell_present_locked &&
               inputs->target_cell_valid &&
               (inputs->target_cell < (uint8_t)MKR_CELL_COUNT) &&
               inputs->presence[inputs->target_cell];
    case PG_IL_ARM_SWITCH_ARMED:
        return hal_read_pin(HAL_PIN_ARM_SWITCH_ARMED);
    case PG_IL_HITL_APPROVAL:
        return inputs->inputs_fresh && inputs->approval_valid &&
               (inputs->approval_timeout_ms > 0u) &&
               (inputs->approval_age_ms <= inputs->approval_timeout_ms);
    case PG_IL_AUTHORITY_LINK:
        return inputs->inputs_fresh && inputs->authority_link_valid;
    case PG_IL_HEALTH:
        return inputs->inputs_fresh && inputs->health_ok && inputs->tamper_clear &&
               !inputs->tamper_detected && inputs->bay_closed_seal_ok &&
               inputs->bms_env_in_limits && inputs->no_critical_fault;
    case PG_IL_LOCALIZATION:
        return inputs->inputs_fresh && inputs->localization_valid;
    case PG_IL_STATIONARY:
        return inputs->inputs_fresh && inputs->stationary_stance;
    case PG_IL_RAIL_CONTINUITY:
        return inputs->inputs_fresh && inputs->rail_continuity_ok;
    case PG_IL_COUNT:
    default:
        return false;
    }
}

bool pg_all_release_interlocks(const mkr_pg_inputs_t *inputs, uint64_t now_us)
{
    int index = 0;

    if (inputs == NULL) {
        return false;
    }
    for (index = 0; index < (int)MKR_PG_INTERLOCK_COUNT; ++index) {
        if (!pg_interlock_valid(inputs, (mkr_pg_interlock_t)index, now_us)) {
            return false;
        }
    }
    return true;
}

static bool confirmation_ok(const mkr_pg_t *gate, const mkr_pg_inputs_t *inputs)
{
    uint8_t index = 0u;

    /* Presence data is only meaningful while the input set is fresh; a stale
     * frame must never confirm a release and latch a cell out. */
    if (!inputs->inputs_fresh) {
        return false;
    }
    if (gate->target_cell >= (uint8_t)MKR_CELL_COUNT) {
        return false;
    }
    if (inputs->presence[gate->target_cell]) {
        return false;
    }
    for (index = 0u; index < (uint8_t)MKR_CELL_COUNT; ++index) {
        if (index == gate->target_cell) {
            continue;
        }
        if (inputs->presence[index] != gate->presence_snapshot[index]) {
            return false;
        }
    }
    return true;
}

static bool presence_matches_snapshot(const mkr_pg_t *gate, const mkr_pg_inputs_t *inputs)
{
    uint8_t index = 0u;

    for (index = 0u; index < (uint8_t)MKR_CELL_COUNT; ++index) {
        if (inputs->presence[index] != gate->presence_snapshot[index]) {
            return false;
        }
    }
    return true;
}

static bool wrong_cell_lost(const mkr_pg_t *gate, const mkr_pg_inputs_t *inputs)
{
    uint8_t index = 0u;

    for (index = 0u; index < (uint8_t)MKR_CELL_COUNT; ++index) {
        if (index == gate->target_cell) {
            continue;
        }
        if ((gate->presence_snapshot[index] && !inputs->presence[index]) ||
            (!gate->presence_snapshot[index] && inputs->presence[index])) {
            return true;
        }
    }
    return false;
}

static bool other_cell_missing(const mkr_pg_t *gate, const mkr_pg_inputs_t *inputs)
{
    uint8_t index = 0u;

    for (index = 0u; index < (uint8_t)MKR_CELL_COUNT; ++index) {
        if (index == gate->target_cell) {
            continue;
        }
        if (gate->presence_snapshot[index] && !inputs->presence[index]) {
            return true;
        }
    }
    return false;
}

static bool release_guards_ok(const mkr_pg_t *gate, const mkr_pg_inputs_t *inputs,
                              uint64_t now_us)
{
    return inputs->config_valid && !inputs->tamper_detected &&
           (gate->target_cell < (uint8_t)MKR_CELL_COUNT) &&
           pg_all_release_interlocks(inputs, now_us);
}

mkr_status_t pg_step(mkr_pg_t *gate, const mkr_pg_inputs_t *inputs, uint64_t now_us)
{
    uint64_t elapsed_us = 0u;
    uint64_t approval_elapsed_us = 0u;

    if ((gate == NULL) || !gate->initialized || (inputs == NULL)) {
        return MKR_ERR_INVALID;
    }

    if (inputs->tamper_detected) {
        if (gate->state != PG_STATE_FAULT_LOCKED) {
            gate->keys_zeroized = true;
            pg_log_event(gate, MKR_LOG_TAMPER, MKR_LOG_SEVERITY_CRITICAL, gate->attempt_id,
                         gate->target_cell, now_us);
            pg_enter_fault(gate, PG_FAULT_TAMPER, now_us);
        }
        return MKR_ERR_FAULT;
    }

    if (gate->state == PG_STATE_FAULT_LOCKED) {
        if (inputs->service_reset_confirmed &&
            !hal_read_pin(HAL_PIN_ARM_SWITCH_ARMED)) {
            pg_clear_energy(gate);
            pg_enter_state(gate, PG_STATE_SAFE_LOCKED, now_us);
            pg_log_event(gate, MKR_LOG_FAULT_CLEAR, MKR_LOG_SEVERITY_WARNING,
                         gate->last_fault_reason, gate->attempt_id, now_us);
            return MKR_OK;
        }
        return MKR_ERR_FAULT;
    }

    if (!hal_read_pin(HAL_PIN_ARM_SWITCH_ARMED)) {
        if (gate->state != PG_STATE_SAFE_LOCKED) {
            pg_clear_energy(gate);
            pg_enter_state(gate, PG_STATE_SAFE_LOCKED, now_us);
            pg_log_event(gate, MKR_LOG_DENY, MKR_LOG_SEVERITY_WARNING,
                         (uint32_t)PG_DENY_SERVICE, gate->attempt_id, now_us);
        }
        return MKR_OK;
    }

    if ((inputs->estop || !inputs->no_critical_fault || !inputs->tamper_clear) &&
        (pg_state_is_armed_window(gate->state) || gate->state == PG_STATE_RELEASED ||
         gate->state == PG_STATE_DENIED)) {
        pg_clear_energy(gate);
        gate->deny_count += 1u;
        gate->last_deny_reason = (uint32_t)PG_DENY_CRITICAL;
        pg_enter_state(gate, PG_STATE_SAFE_LOCKED, now_us);
        pg_log_event(gate, MKR_LOG_DENY, MKR_LOG_SEVERITY_WARNING,
                     (uint32_t)PG_DENY_CRITICAL, gate->attempt_id, now_us);
        return MKR_ERR_DENIED;
    }

    switch (gate->state) {
    case PG_STATE_SAFE_LOCKED:
        if (inputs->operator_arm_request) {
            if (gate->keys_zeroized) {
                /* Tamper zeroization requires service re-provisioning (re-init). */
                pg_enter_denied(gate, PG_DENY_SERVICE, now_us);
            } else if (arm_guards_ok(inputs)) {
                gate->attempt_id += 1u;
                gate->target_cell = 0xFFu;
                gate->pulse_applied = false;
                pg_snapshot_presence(gate, inputs);
                pg_enter_state(gate, PG_STATE_ARM_REQUESTED, now_us);
                pg_log_event(gate, MKR_LOG_ARM_REQUEST, MKR_LOG_SEVERITY_INFO,
                             gate->attempt_id, 0u, now_us);
            } else {
                pg_enter_denied(gate, PG_DENY_ARM_GUARD, now_us);
            }
        }
        break;

    case PG_STATE_ARM_REQUESTED:
        if (inputs->operator_cancel) {
            pg_enter_denied(gate, PG_DENY_CANCEL, now_us);
        } else if (!arm_guards_ok(inputs)) {
            pg_enter_denied(gate, PG_DENY_ARM_GUARD, now_us);
        } else if (!inputs->self_test_pass || !inputs->rail_continuity_ok) {
            pg_enter_denied(gate, PG_DENY_SELF_TEST, now_us);
        } else if (!hal_latch_enable_set(true)) {
            pg_enter_fault(gate, PG_FAULT_DRIVER, now_us);
        } else {
            gate->rail_enabled = true;
            pg_enter_state(gate, PG_STATE_ARMED, now_us);
            pg_log_event(gate, MKR_LOG_ARMED, MKR_LOG_SEVERITY_INFO, gate->attempt_id,
                         gate->attempt_id, now_us);
        }
        break;

    case PG_STATE_ARMED:
        if (inputs->operator_cancel) {
            pg_enter_denied(gate, PG_DENY_CANCEL, now_us);
        } else if (!arm_guards_ok(inputs)) {
            pg_enter_denied(gate, PG_DENY_ARM_GUARD, now_us);
        } else if (inputs->arrived_at_site) {
            if (site_guards_ok(gate, inputs)) {
                gate->target_cell = inputs->target_cell;
                pg_snapshot_presence(gate, inputs);
                gate->approval_start_us = now_us;
                pg_enter_state(gate, PG_STATE_APPROVAL_PENDING, now_us);
                pg_log_event(gate, MKR_LOG_APPROVAL_PENDING, MKR_LOG_SEVERITY_INFO,
                             gate->target_cell, gate->attempt_id, now_us);
            } else {
                pg_enter_denied(gate, PG_DENY_SITE_GUARD, now_us);
            }
        }
        break;

    case PG_STATE_APPROVAL_PENDING:
        approval_elapsed_us = now_us - gate->approval_start_us;
        if (inputs->operator_cancel || inputs->approval_denied) {
            pg_enter_denied(gate, PG_DENY_APPROVAL, now_us);
        } else if ((inputs->approval_timeout_ms == 0u) ||
                   (approval_elapsed_us >=
                    ((uint64_t)inputs->approval_timeout_ms * 1000u))) {
            pg_enter_denied(gate, PG_DENY_EXPIRED, now_us);
        } else if (!release_guards_ok(gate, inputs, now_us)) {
            pg_enter_denied(gate, PG_DENY_INTERLOCK, now_us);
        } else if (gate->target_cell >= (uint8_t)MKR_CELL_COUNT) {
            pg_enter_denied(gate, PG_DENY_INTERLOCK, now_us);
        } else if (!hal_latch_enable_set(true) || (hal_active_cell_mask() != 0u)) {
            pg_enter_fault(gate, PG_FAULT_DRIVER, now_us);
        } else {
            gate->active_mask = 0u;
            gate->pulse_start_us = now_us;
            gate->pulse_applied = false;
            gate->pulse_driver_on = false;
            pg_snapshot_presence(gate, inputs);
            pg_enter_state(gate, PG_STATE_RELEASE_READY, now_us);
        }
        break;

    case PG_STATE_RELEASE_READY:
        if (!gate->pulse_applied) {
            if (!release_guards_ok(gate, inputs, now_us) ||
                !presence_matches_snapshot(gate, inputs)) {
                pg_enter_denied(gate, PG_DENY_INTERLOCK, now_us);
                break;
            }
            if (!hal_latch_enable_set(true) ||
                !hal_set_cell_driver(gate->target_cell, true)) {
                pg_enter_fault(gate, PG_FAULT_DRIVER, now_us);
                break;
            }
            gate->active_mask = hal_active_cell_mask();
            if (gate->active_mask != (uint8_t)(1u << gate->target_cell)) {
                pg_enter_fault(gate, PG_FAULT_DRIVER, now_us);
                break;
            }
            gate->pulse_start_us = now_us;
            gate->pulse_applied = true;
            gate->pulse_driver_on = true;
            gate->rail_enabled = true;
            pg_snapshot_presence(gate, inputs);
            break;
        }
        elapsed_us = now_us - gate->pulse_start_us;
        if (confirmation_ok(gate, inputs)) {
            (void)hal_set_cell_driver(gate->target_cell, false);
            gate->active_mask = 0u;
            gate->pulse_driver_on = false;
            gate->pulse_applied = false;
            (void)hal_latch_enable_set(false);
            gate->rail_enabled = false;
            gate->latched_out_mask =
                (uint8_t)(gate->latched_out_mask | (uint8_t)(1u << gate->target_cell));
            gate->release_count += 1u;
            pg_enter_state(gate, PG_STATE_RELEASED, now_us);
            pg_log_event(gate, MKR_LOG_RELEASE, MKR_LOG_SEVERITY_CRITICAL, gate->target_cell,
                         gate->release_count, now_us);
        } else if (wrong_cell_lost(gate, inputs)) {
            pg_enter_fault(gate, other_cell_missing(gate, inputs) ? PG_FAULT_WRONG_CELL
                                                                  : PG_FAULT_COUNT_MISMATCH,
                           now_us);
        } else if (elapsed_us >
                   ((uint64_t)(MKR_PG_CONFIRMATION_TIMEOUT_S * 1000000.0f))) {
            pg_enter_fault(gate, PG_FAULT_UNCONFIRMED, now_us);
        } else if (!release_guards_ok(gate, inputs, now_us)) {
            pg_enter_fault(gate, PG_FAULT_INTERLOCK_LOST, now_us);
        } else if (gate->pulse_driver_on &&
                   (elapsed_us >= (uint64_t)(MKR_PG_MAX_PULSE_S * 1000000.0f))) {
            (void)hal_set_cell_driver(gate->target_cell, false);
            gate->active_mask = 0u;
            gate->pulse_driver_on = false;
        }
        break;

    case PG_STATE_RELEASED:
        pg_clear_energy(gate);
        pg_enter_state(gate, PG_STATE_SAFE_LOCKED, now_us);
        pg_log_event(gate, MKR_LOG_SAFE_LOCKED, MKR_LOG_SEVERITY_INFO, gate->release_count,
                     gate->attempt_id, now_us);
        break;

    case PG_STATE_DENIED:
        pg_clear_energy(gate);
        pg_enter_state(gate, PG_STATE_SAFE_LOCKED, now_us);
        pg_log_event(gate, MKR_LOG_SAFE_LOCKED, MKR_LOG_SEVERITY_INFO, gate->last_deny_reason,
                     gate->attempt_id, now_us);
        break;

    case PG_STATE_FAULT_LOCKED:
    case PG_STATE_COUNT:
    default:
        break;
    }
    return pg_result_for_state(gate);
}

mkr_pg_state_t pg_state(const mkr_pg_t *gate)
{
    return (gate == NULL) ? PG_STATE_FAULT_LOCKED : gate->state;
}

uint8_t pg_active_cell_mask(const mkr_pg_t *gate)
{
    return (gate == NULL) ? 0u : gate->active_mask;
}

uint32_t pg_release_count(const mkr_pg_t *gate)
{
    return (gate == NULL) ? 0u : gate->release_count;
}

bool pg_latched_out(const mkr_pg_t *gate, uint8_t cell)
{
    if ((gate == NULL) || (cell >= (uint8_t)MKR_CELL_COUNT)) {
        return true;
    }
    return (gate->latched_out_mask & (uint8_t)(1u << cell)) != 0u;
}

bool pg_latch_rail_powered(const mkr_pg_t *gate)
{
    if (gate == NULL) {
        return false;
    }
    return hal_latch_rail_powered();
}

uint32_t pg_transition_count(void)
{
    return (uint32_t)MKR_ARRAY_LEN(k_pg_transition_ids);
}

uint32_t pg_global_transition_count(void)
{
    return (uint32_t)MKR_ARRAY_LEN(k_pg_global_transition_ids);
}
