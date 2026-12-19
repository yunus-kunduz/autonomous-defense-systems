/* SPDX-License-Identifier: MIT */
#include <math.h>
#include <string.h>

#include "mkr_hal.h"
#include "mkr_log.h"
#include "mkr_payload_gate.h"
#include "test_runner.h"
#include "test_support.h"

#define PG_T0 1000000u

static mkr_pg_inputs_t base_inputs(void)
{
    mkr_pg_inputs_t inputs;
    uint8_t index = 0u;

    (void)memset(&inputs, 0, sizeof(inputs));
    inputs.inputs_fresh = true;
    inputs.site_verified = true;
    inputs.geofence_valid = true;
    inputs.clearance_clear = true;
    inputs.cell_present_locked = true;
    inputs.approval_valid = true;
    inputs.authority_link_valid = true;
    inputs.health_ok = true;
    inputs.localization_valid = true;
    inputs.stationary_stance = true;
    inputs.rail_continuity_ok = true;
    inputs.config_valid = true;
    inputs.no_critical_fault = true;
    inputs.tamper_clear = true;
    inputs.bay_closed_seal_ok = true;
    inputs.bms_env_in_limits = true;
    inputs.payload_count_available = true;
    inputs.self_test_pass = true;
    inputs.operator_arm_request = false;
    inputs.operator_cancel = false;
    inputs.arrived_at_site = false;
    inputs.approval_denied = false;
    inputs.estop = false;
    inputs.target_cell_valid = true;
    inputs.service_reset_confirmed = false;
    inputs.target_cell = 2u;
    inputs.approval_age_ms = 100u;
    inputs.approval_timeout_ms = 30000u;
    for (index = 0u; index < (uint8_t)MKR_CELL_COUNT; ++index) {
        inputs.presence[index] = true;
    }
    return inputs;
}

static void init_gate(mkr_pg_t *gate, mkr_log_t *log, uint64_t now, bool arm_switch)
{
    hal_init();
    log_init(log);
    pg_init(gate, log, now);
    hal_sim_set_input(HAL_PIN_ARM_SWITCH_ARMED, arm_switch);
}

static void drive_to_armed_with(mkr_pg_t *gate, mkr_pg_inputs_t *inputs, mkr_log_t *log,
                                uint64_t now, const mkr_pg_inputs_t *seed)
{
    init_gate(gate, log, now, true);
    *inputs = *seed;
    inputs->operator_arm_request = true;
    CHECK_EQ_INT(pg_step(gate, inputs, now), MKR_OK);
    CHECK_EQ_INT(gate->state, PG_STATE_ARM_REQUESTED);
    inputs->operator_arm_request = false;
    CHECK_EQ_INT(pg_step(gate, inputs, now + 1000u), MKR_OK);
    CHECK_EQ_INT(gate->state, PG_STATE_ARMED);
    CHECK(pg_latch_rail_powered(gate));
}

static void drive_to_armed(mkr_pg_t *gate, mkr_pg_inputs_t *inputs, mkr_log_t *log,
                           uint64_t now)
{
    mkr_pg_inputs_t seed = base_inputs();
    drive_to_armed_with(gate, inputs, log, now, &seed);
}

static void drive_to_approval(mkr_pg_t *gate, mkr_pg_inputs_t *inputs, mkr_log_t *log,
                              uint64_t now, uint8_t target)
{
    drive_to_armed(gate, inputs, log, now);
    inputs->arrived_at_site = true;
    inputs->target_cell = target;
    CHECK_EQ_INT(pg_step(gate, inputs, now + 2000u), MKR_OK);
    CHECK_EQ_INT(gate->state, PG_STATE_APPROVAL_PENDING);
    CHECK_EQ_INT(gate->target_cell, target);
    CHECK(pg_latch_rail_powered(gate));
    CHECK_EQ_INT(pg_active_cell_mask(gate), 0);
}

static void drive_to_ready(mkr_pg_t *gate, mkr_pg_inputs_t *inputs, mkr_log_t *log,
                           uint64_t now, uint8_t target)
{
    drive_to_approval(gate, inputs, log, now, target);
    CHECK_EQ_INT(pg_step(gate, inputs, now + 3000u), MKR_OK);
    CHECK_EQ_INT(gate->state, PG_STATE_RELEASE_READY);
    CHECK_EQ_INT(pg_active_cell_mask(gate), 0);
    CHECK(!gate->pulse_applied);
    CHECK(pg_latch_rail_powered(gate));
}

static void drive_to_pulse_with_seed(mkr_pg_t *gate, mkr_pg_inputs_t *inputs, mkr_log_t *log,
                                     uint64_t now, const mkr_pg_inputs_t *seed, uint8_t target)
{
    drive_to_armed_with(gate, inputs, log, now, seed);
    inputs->arrived_at_site = true;
    inputs->target_cell = target;
    CHECK_EQ_INT(pg_step(gate, inputs, now + 2000u), MKR_OK);
    CHECK_EQ_INT(gate->state, PG_STATE_APPROVAL_PENDING);
    CHECK_EQ_INT(pg_step(gate, inputs, now + 3000u), MKR_OK);
    CHECK_EQ_INT(gate->state, PG_STATE_RELEASE_READY);
    CHECK_EQ_INT(pg_active_cell_mask(gate), 0);
    CHECK_EQ_INT(pg_step(gate, inputs, now + 4000u), MKR_OK);
    CHECK_EQ_INT(gate->state, PG_STATE_RELEASE_READY);
    CHECK(gate->pulse_applied);
    CHECK_EQ_INT(gate->active_mask, (uint8_t)(1u << target));
    CHECK_EQ_INT(hal_active_cell_mask(), (uint8_t)(1u << target));
    CHECK(pg_latch_rail_powered(gate));
    CHECK_EQ_INT(gate->pulse_start_us, now + 4000u);
    CHECK_EQ_INT(pg_release_count(gate), 0);
}

static void drive_to_pulse(mkr_pg_t *gate, mkr_pg_inputs_t *inputs, mkr_log_t *log,
                           uint64_t now, uint8_t target)
{
    mkr_pg_inputs_t seed = base_inputs();
    drive_to_pulse_with_seed(gate, inputs, log, now, &seed, target);
}

static uint32_t count_log_code(const mkr_log_t *log, mkr_log_code_t code)
{
    uint32_t count = 0u;
    uint32_t index = 0u;
    mkr_log_record_t record;

    for (index = 0u; index < log_count(log); ++index) {
        if (log_at(log, index, &record) && ((mkr_log_code_t)record.code == code)) {
            count += 1u;
        }
    }
    return count;
}

void test_pg_interlock_table(void)
{
    mkr_pg_t gate;
    mkr_log_t log;
    mkr_pg_inputs_t inputs = base_inputs();
    mkr_pg_inputs_t bad;
    int index = 0;

    hal_init();
    log_init(&log);
    pg_init(NULL, &log, PG_T0);
    pg_init(&gate, &log, PG_T0);
    CHECK_EQ_INT(gate.state, PG_STATE_SAFE_LOCKED);
    CHECK(!gate.rail_enabled);
    CHECK(!gate.pulse_applied);
    CHECK_EQ_INT(gate.active_mask, 0);
    CHECK(!gate.keys_zeroized);
    CHECK_EQ_INT(pg_state(NULL), PG_STATE_FAULT_LOCKED);
    CHECK_EQ_INT(pg_active_cell_mask(NULL), 0);
    CHECK_EQ_INT(pg_release_count(NULL), 0);
    CHECK(pg_latched_out(NULL, 0u));
    CHECK(pg_latched_out(&gate, (uint8_t)MKR_CELL_COUNT));
    CHECK(!pg_latched_out(&gate, 0u));
    CHECK(!pg_latch_rail_powered(NULL));
    CHECK_EQ_INT(pg_transition_count(), 13);
    CHECK_EQ_INT(pg_global_transition_count(), 3);
    CHECK_EQ_INT(MKR_PG_STATE_COUNT, 8);
    CHECK_EQ_INT(MKR_PG_INTERLOCK_COUNT, 11);
    CHECK_NEAR(MKR_PG_MAX_PULSE_S, 1.0f, 1.0e-6);
    CHECK_NEAR(MKR_PG_MAX_PULSE_CURRENT_A, 0.5f, 1.0e-6);
    CHECK_NEAR(MKR_PG_CONFIRMATION_TIMEOUT_S, 2.0f, 1.0e-6);
    CHECK_NEAR(MKR_PG_LATCH_RAIL_V, 5.0f, 1.0e-6);
    CHECK(strcmp(pg_state_name(PG_STATE_SAFE_LOCKED), "SAFE_LOCKED") == 0);
    CHECK(strcmp(pg_state_name(PG_STATE_COUNT), "UNKNOWN") == 0);
    CHECK(strcmp(pg_interlock_name(PG_IL_SITE_VERIFIED), "site_verified_within_0p15m") == 0);
    CHECK(strcmp(pg_interlock_name(PG_IL_COUNT), "UNKNOWN") == 0);
    CHECK_EQ_INT(pg_step(NULL, &inputs, PG_T0), MKR_ERR_INVALID);
    CHECK_EQ_INT(pg_step(&gate, NULL, PG_T0), MKR_ERR_INVALID);

    hal_sim_set_input(HAL_PIN_ARM_SWITCH_ARMED, true);
    for (index = 0; index < (int)MKR_PG_INTERLOCK_COUNT; ++index) {
        CHECK(pg_interlock_valid(&inputs, (mkr_pg_interlock_t)index, PG_T0));
    }
    CHECK(pg_all_release_interlocks(&inputs, PG_T0));
    CHECK(!pg_interlock_valid(NULL, PG_IL_SITE_VERIFIED, PG_T0));
    CHECK(!pg_interlock_valid(&inputs, PG_IL_COUNT, PG_T0));

    /* Freshness gates all non-physical release interlocks. */
    bad = inputs;
    bad.inputs_fresh = false;
    for (index = 0; index < (int)MKR_PG_INTERLOCK_COUNT; ++index) {
        if ((mkr_pg_interlock_t)index == PG_IL_ARM_SWITCH_ARMED) {
            CHECK(pg_interlock_valid(&bad, (mkr_pg_interlock_t)index, PG_T0));
        } else {
            CHECK(!pg_interlock_valid(&bad, (mkr_pg_interlock_t)index, PG_T0));
        }
    }
    CHECK(!pg_all_release_interlocks(&bad, PG_T0));

#define CHECK_ONLY_INTERLOCK(field, il_index)                                                \
    do {                                                                                     \
        bad = inputs;                                                                        \
        bad.field = false;                                                                   \
        for (int inner_ = 0; inner_ < (int)MKR_PG_INTERLOCK_COUNT; ++inner_) {              \
            if (inner_ == (il_index)) {                                                      \
                CHECK(!pg_interlock_valid(&bad, (mkr_pg_interlock_t)inner_, PG_T0));         \
            } else {                                                                         \
                CHECK(pg_interlock_valid(&bad, (mkr_pg_interlock_t)inner_, PG_T0));          \
            }                                                                                \
        }                                                                                    \
        CHECK(!pg_all_release_interlocks(&bad, PG_T0));                                      \
    } while (0)
    CHECK_ONLY_INTERLOCK(site_verified, PG_IL_SITE_VERIFIED);
    CHECK_ONLY_INTERLOCK(geofence_valid, PG_IL_GEOFENCE);
    CHECK_ONLY_INTERLOCK(clearance_clear, PG_IL_CLEARANCE);
    CHECK_ONLY_INTERLOCK(cell_present_locked, PG_IL_CELL_PRESENT_LOCKED);
    CHECK_ONLY_INTERLOCK(approval_valid, PG_IL_HITL_APPROVAL);
    CHECK_ONLY_INTERLOCK(authority_link_valid, PG_IL_AUTHORITY_LINK);
    CHECK_ONLY_INTERLOCK(health_ok, PG_IL_HEALTH);
    CHECK_ONLY_INTERLOCK(localization_valid, PG_IL_LOCALIZATION);
    CHECK_ONLY_INTERLOCK(stationary_stance, PG_IL_STATIONARY);
    CHECK_ONLY_INTERLOCK(rail_continuity_ok, PG_IL_RAIL_CONTINUITY);
#undef CHECK_ONLY_INTERLOCK

    bad = inputs;
    bad.target_cell = (uint8_t)MKR_CELL_COUNT;
    CHECK(!pg_interlock_valid(&bad, PG_IL_CELL_PRESENT_LOCKED, PG_T0));
    bad = inputs;
    bad.target_cell_valid = false;
    CHECK(!pg_interlock_valid(&bad, PG_IL_CELL_PRESENT_LOCKED, PG_T0));
    bad = inputs;
    bad.presence[2] = false;
    CHECK(!pg_interlock_valid(&bad, PG_IL_CELL_PRESENT_LOCKED, PG_T0));
    bad = inputs;
    bad.approval_age_ms = bad.approval_timeout_ms + 1u;
    CHECK(!pg_interlock_valid(&bad, PG_IL_HITL_APPROVAL, PG_T0));
    bad = inputs;
    bad.approval_age_ms = bad.approval_timeout_ms;
    CHECK(pg_interlock_valid(&bad, PG_IL_HITL_APPROVAL, PG_T0));
    bad = inputs;
    bad.approval_timeout_ms = 0u;
    CHECK(!pg_interlock_valid(&bad, PG_IL_HITL_APPROVAL, PG_T0));
    bad = inputs;
    bad.tamper_clear = false;
    CHECK(!pg_interlock_valid(&bad, PG_IL_HEALTH, PG_T0));
    bad = inputs;
    bad.tamper_detected = true;
    CHECK(!pg_interlock_valid(&bad, PG_IL_HEALTH, PG_T0));
    bad = inputs;
    bad.bay_closed_seal_ok = false;
    CHECK(!pg_interlock_valid(&bad, PG_IL_HEALTH, PG_T0));
    bad = inputs;
    bad.bms_env_in_limits = false;
    CHECK(!pg_interlock_valid(&bad, PG_IL_HEALTH, PG_T0));
    bad = inputs;
    bad.no_critical_fault = false;
    CHECK(!pg_interlock_valid(&bad, PG_IL_HEALTH, PG_T0));

    /* Physical arm switch is the fifth interlock and is read from hardware. */
    hal_sim_set_input(HAL_PIN_ARM_SWITCH_ARMED, false);
    CHECK(!pg_interlock_valid(&inputs, PG_IL_ARM_SWITCH_ARMED, PG_T0));
    CHECK(pg_interlock_valid(&inputs, PG_IL_SITE_VERIFIED, PG_T0));
    CHECK(!pg_all_release_interlocks(&inputs, PG_T0));
}

void test_pg_happy_path_and_fresh_arm(void)
{
    mkr_pg_t gate;
    mkr_log_t log;
    mkr_pg_inputs_t inputs = base_inputs();
    uint64_t now = PG_T0;
    uint32_t log_before = 0u;

    hal_init();
    log_init(&log);
    pg_init(&gate, &log, now);
    hal_sim_set_input(HAL_PIN_ARM_SWITCH_ARMED, true);
    CHECK(!hal_latch_rail_powered());
    CHECK_EQ_INT(hal_watchdog_kick_count(), 0);

    inputs.operator_arm_request = true;
    CHECK_EQ_INT(pg_step(&gate, &inputs, now), MKR_OK);
    CHECK_EQ_INT(gate.state, PG_STATE_ARM_REQUESTED);
    CHECK_EQ_INT(gate.attempt_id, 1);
    CHECK_EQ_INT(gate.target_cell, 0xFF);
    CHECK_EQ_INT(gate.rail_enabled, 0);
    CHECK(!hal_latch_rail_powered());
    CHECK_EQ_INT(pg_active_cell_mask(&gate), 0);
    CHECK_EQ_INT(count_log_code(&log, MKR_LOG_ARM_REQUEST), 1);
    CHECK_EQ_INT(count_log_code(&log, MKR_LOG_ARMED), 0);
    CHECK(log_verify(&log));

    inputs.operator_arm_request = false;
    CHECK_EQ_INT(pg_step(&gate, &inputs, now + 1000u), MKR_OK);
    CHECK_EQ_INT(gate.state, PG_STATE_ARMED);
    CHECK(gate.rail_enabled);
    CHECK(pg_latch_rail_powered(&gate));
    CHECK_EQ_INT(hal_active_cell_mask(), 0);
    CHECK_EQ_INT(count_log_code(&log, MKR_LOG_ARMED), 1);

    inputs.arrived_at_site = true;
    inputs.target_cell = 2u;
    CHECK_EQ_INT(pg_step(&gate, &inputs, now + 2000u), MKR_OK);
    CHECK_EQ_INT(gate.state, PG_STATE_APPROVAL_PENDING);
    CHECK_EQ_INT(gate.target_cell, 2);
    CHECK(pg_latch_rail_powered(&gate));
    CHECK_EQ_INT(pg_active_cell_mask(&gate), 0);
    CHECK_EQ_INT(count_log_code(&log, MKR_LOG_APPROVAL_PENDING), 1);

    CHECK_EQ_INT(pg_step(&gate, &inputs, now + 3000u), MKR_OK);
    CHECK_EQ_INT(gate.state, PG_STATE_RELEASE_READY);
    CHECK(gate.rail_enabled);
    CHECK(!gate.pulse_applied);
    CHECK(!gate.pulse_driver_on);
    CHECK_EQ_INT(gate.active_mask, 0);
    CHECK_EQ_INT(hal_active_cell_mask(), 0);
    CHECK(pg_latch_rail_powered(&gate));
    CHECK_EQ_INT(pg_release_count(&gate), 0);

    /* One-hot pulse is applied only on the guard re-check inside RELEASE_READY. */
    CHECK_EQ_INT(pg_step(&gate, &inputs, now + 4000u), MKR_OK);
    CHECK_EQ_INT(gate.state, PG_STATE_RELEASE_READY);
    CHECK(gate.pulse_applied);
    CHECK(gate.pulse_driver_on);
    CHECK_EQ_INT(gate.active_mask, (uint8_t)(1u << 2));
    CHECK_EQ_INT(hal_active_cell_mask(), (uint8_t)(1u << 2));
    CHECK_EQ_INT(gate.pulse_start_us, now + 4000u);
    CHECK_EQ_INT(pg_release_count(&gate), 0);

    /* Presence sensor confirms only the target cell left the bay. */
    log_before = log_count(&log);
    inputs.presence[2] = false;
    CHECK_EQ_INT(pg_step(&gate, &inputs, now + 9000u), MKR_OK);
    CHECK_EQ_INT(gate.state, PG_STATE_RELEASED);
    CHECK_EQ_INT(pg_release_count(&gate), 1);
    CHECK_EQ_INT(gate.release_count, 1);
    CHECK(pg_latched_out(&gate, 2u));
    CHECK(!pg_latched_out(&gate, 3u));
    CHECK_EQ_INT(gate.active_mask, 0);
    CHECK_EQ_INT(hal_active_cell_mask(), 0);
    CHECK(!gate.pulse_applied);
    CHECK(!gate.rail_enabled);
    CHECK(!hal_latch_rail_powered());
    CHECK_EQ_INT(count_log_code(&log, MKR_LOG_RELEASE), 1);
    CHECK(log_count(&log) > log_before);
    CHECK(log_verify(&log));

    CHECK_EQ_INT(pg_step(&gate, &inputs, now + 10000u), MKR_OK);
    CHECK_EQ_INT(gate.state, PG_STATE_SAFE_LOCKED);
    CHECK_EQ_INT(count_log_code(&log, MKR_LOG_SAFE_LOCKED), 1);
    CHECK(!hal_latch_rail_powered());
    CHECK_EQ_INT(hal_active_cell_mask(), 0);

    /* No release without a fresh arm request. */
    inputs.target_cell = 3u;
    CHECK_EQ_INT(pg_step(&gate, &inputs, now + 11000u), MKR_OK);
    CHECK_EQ_INT(gate.state, PG_STATE_SAFE_LOCKED);
    CHECK_EQ_INT(pg_release_count(&gate), 1);
    CHECK_EQ_INT(hal_active_cell_mask(), 0);

    /* A new arm request is accepted, but the already released cell cannot be chosen. */
    inputs.operator_arm_request = true;
    CHECK_EQ_INT(pg_step(&gate, &inputs, now + 12000u), MKR_OK);
    CHECK_EQ_INT(gate.state, PG_STATE_ARM_REQUESTED);
    CHECK_EQ_INT(gate.attempt_id, 2);
    inputs.operator_arm_request = false;
    CHECK_EQ_INT(pg_step(&gate, &inputs, now + 13000u), MKR_OK);
    CHECK_EQ_INT(gate.state, PG_STATE_ARMED);
    inputs.arrived_at_site = true;
    inputs.target_cell = 2u;
    CHECK_EQ_INT(pg_step(&gate, &inputs, now + 14000u), MKR_ERR_DENIED);
    CHECK_EQ_INT(gate.state, PG_STATE_DENIED);
    CHECK_EQ_INT(gate.last_deny_reason, PG_DENY_SITE_GUARD);
    CHECK_EQ_INT(gate.target_cell, 0xFF);
    CHECK(!hal_latch_rail_powered());
    CHECK_EQ_INT(pg_active_cell_mask(&gate), 0);
    CHECK_EQ_INT(pg_release_count(&gate), 1);
    CHECK_EQ_INT(pg_step(&gate, &inputs, now + 15000u), MKR_OK);
    CHECK_EQ_INT(gate.state, PG_STATE_SAFE_LOCKED);

    /* A different, present cell is allowed after a fresh arm and approval. */
    inputs.presence[2] = false;
    inputs.operator_arm_request = true;
    CHECK_EQ_INT(pg_step(&gate, &inputs, now + 16000u), MKR_OK);
    inputs.operator_arm_request = false;
    CHECK_EQ_INT(pg_step(&gate, &inputs, now + 17000u), MKR_OK);
    CHECK_EQ_INT(gate.state, PG_STATE_ARMED);
    inputs.target_cell = 3u;
    CHECK_EQ_INT(pg_step(&gate, &inputs, now + 18000u), MKR_OK);
    CHECK_EQ_INT(gate.state, PG_STATE_APPROVAL_PENDING);
    CHECK_EQ_INT(gate.target_cell, 3);
    inputs.operator_cancel = true;
    CHECK_EQ_INT(pg_step(&gate, &inputs, now + 19000u), MKR_ERR_DENIED);
    CHECK_EQ_INT(gate.state, PG_STATE_DENIED);
    CHECK_EQ_INT(gate.last_deny_reason, PG_DENY_APPROVAL);
    CHECK_EQ_INT(pg_release_count(&gate), 1);
    CHECK(pg_latched_out(&gate, 2u));
    CHECK(!pg_latched_out(&gate, 3u));
}

void test_pg_arm_guards(void)
{
    mkr_pg_t gate;
    mkr_log_t log;
    mkr_pg_inputs_t inputs;
    mkr_status_t status = MKR_OK;

#define TRY_ARM(modifier)                                                                    \
    do {                                                                                     \
        init_gate(&gate, &log, PG_T0, true);                                                 \
        inputs = base_inputs();                                                              \
        inputs.operator_arm_request = true;                                                  \
        modifier;                                                                            \
        status = pg_step(&gate, &inputs, PG_T0);                                             \
        CHECK_EQ_INT(status, MKR_ERR_DENIED);                                                \
        CHECK_EQ_INT(gate.state, PG_STATE_DENIED);                                           \
        CHECK_EQ_INT(gate.last_deny_reason, PG_DENY_ARM_GUARD);                              \
        CHECK_EQ_INT(gate.deny_count, 1);                                                    \
        CHECK_EQ_INT(gate.rail_enabled, 0);                                                  \
        CHECK(!gate.rail_enabled);                                                           \
        CHECK(!hal_latch_rail_powered());                                                    \
        CHECK_EQ_INT(pg_active_cell_mask(&gate), 0);                                         \
        CHECK_EQ_INT(hal_active_cell_mask(), 0);                                             \
        CHECK_EQ_INT(pg_release_count(&gate), 0);                                            \
        inputs.operator_arm_request = false;                                                 \
        status = pg_step(&gate, &inputs, PG_T0 + 1000u);                                     \
        CHECK((status == MKR_OK) || (status == MKR_ERR_DENIED));                             \
        CHECK_EQ_INT(gate.state, PG_STATE_SAFE_LOCKED);                                      \
        CHECK(!hal_latch_rail_powered());                                                    \
        CHECK_EQ_INT(hal_active_cell_mask(), 0);                                             \
    } while (0)

    TRY_ARM(inputs.inputs_fresh = false);
    TRY_ARM(inputs.config_valid = false);
    TRY_ARM(inputs.no_critical_fault = false);
    TRY_ARM(inputs.tamper_clear = false);
    TRY_ARM(inputs.bay_closed_seal_ok = false);
    TRY_ARM(inputs.bms_env_in_limits = false);
    TRY_ARM(inputs.cell_present_locked = false);
    TRY_ARM(inputs.payload_count_available = false);
    TRY_ARM(inputs.localization_valid = false);
    TRY_ARM(inputs.stationary_stance = false);
    TRY_ARM(inputs.approval_timeout_ms = 0u);
    TRY_ARM(inputs.estop = true);
#undef TRY_ARM

    /* No request or a SAFE physical arm switch cannot start an attempt. */
    init_gate(&gate, &log, PG_T0, true);
    inputs = base_inputs();
    CHECK_EQ_INT(pg_step(&gate, &inputs, PG_T0), MKR_OK);
    CHECK_EQ_INT(gate.state, PG_STATE_SAFE_LOCKED);
    CHECK_EQ_INT(gate.attempt_id, 0);
    CHECK_EQ_INT(gate.deny_count, 0);

    init_gate(&gate, &log, PG_T0, false);
    inputs = base_inputs();
    inputs.operator_arm_request = true;
    CHECK_EQ_INT(pg_step(&gate, &inputs, PG_T0), MKR_OK);
    CHECK_EQ_INT(gate.state, PG_STATE_SAFE_LOCKED);
    CHECK_EQ_INT(gate.attempt_id, 0);
    CHECK(!hal_latch_rail_powered());
    CHECK_EQ_INT(gate.deny_count, 0);

    /* ARM_REQUESTED self-test / rail continuity / cancel failures apply no energy. */
#define TRY_ARM_REQUESTED(modifier, expected_reason)                                         \
    do {                                                                                     \
        drive_to_armed(&gate, &inputs, &log, PG_T0);                                         \
        hal_sim_set_input(HAL_PIN_ARM_SWITCH_ARMED, false);                                  \
        inputs = base_inputs();                                                              \
        inputs.operator_arm_request = false;                                                 \
        CHECK_EQ_INT(pg_step(&gate, &inputs, PG_T0 + 500u), MKR_OK);                         \
        CHECK(!hal_latch_rail_powered());                                                    \
        gate.state = PG_STATE_ARM_REQUESTED;                                                 \
        gate.rail_enabled = false;                                                           \
        hal_sim_set_input(HAL_PIN_ARM_SWITCH_ARMED, true);                                   \
        inputs = base_inputs();                                                              \
        inputs.rail_continuity_ok = true;                                                    \
        inputs.self_test_pass = true;                                                        \
        modifier;                                                                            \
        status = pg_step(&gate, &inputs, PG_T0 + 2000u);                                     \
        CHECK_EQ_INT(status, MKR_ERR_DENIED);                                                \
        CHECK_EQ_INT(gate.state, PG_STATE_DENIED);                                           \
        CHECK_EQ_INT(gate.last_deny_reason, expected_reason);                                \
        CHECK(!hal_latch_rail_powered());                                                    \
        CHECK_EQ_INT(hal_active_cell_mask(), 0);                                             \
        CHECK_EQ_INT(gate.rail_enabled, 0);                                                  \
    } while (0)
    TRY_ARM_REQUESTED(inputs.operator_cancel = true, PG_DENY_CANCEL);
    TRY_ARM_REQUESTED(inputs.self_test_pass = false, PG_DENY_SELF_TEST);
    TRY_ARM_REQUESTED(inputs.rail_continuity_ok = false, PG_DENY_SELF_TEST);
    TRY_ARM_REQUESTED(inputs.bay_closed_seal_ok = false, PG_DENY_ARM_GUARD);
#undef TRY_ARM_REQUESTED

    /* Opening the physical arm switch or raising E-stop aborts without energy. */
    drive_to_armed(&gate, &inputs, &log, PG_T0);
    hal_sim_set_input(HAL_PIN_ARM_SWITCH_ARMED, false);
    CHECK_EQ_INT(pg_step(&gate, &inputs, PG_T0 + 2000u), MKR_OK);
    CHECK_EQ_INT(gate.state, PG_STATE_SAFE_LOCKED);
    CHECK(!hal_latch_rail_powered());

    drive_to_armed(&gate, &inputs, &log, PG_T0);
    inputs.estop = true;
    CHECK_EQ_INT(pg_step(&gate, &inputs, PG_T0 + 2000u), MKR_ERR_DENIED);
    CHECK_EQ_INT(gate.state, PG_STATE_SAFE_LOCKED);
    CHECK_EQ_INT(gate.last_deny_reason, PG_DENY_CRITICAL);
    CHECK(!hal_latch_rail_powered());
    CHECK_EQ_INT(hal_active_cell_mask(), 0);
}

void test_pg_site_and_approval_guards(void)
{
    mkr_pg_t gate;
    mkr_log_t log;
    mkr_pg_inputs_t inputs;
    mkr_status_t status = MKR_OK;

    /* Every site guard is required at the moment the robot claims site arrival. */
#define TRY_SITE(modifier, expected_reason)                                                  \
    do {                                                                                     \
        drive_to_armed(&gate, &inputs, &log, PG_T0);                                         \
        inputs.arrived_at_site = true;                                                       \
        inputs.target_cell = 2u;                                                             \
        modifier;                                                                            \
        status = pg_step(&gate, &inputs, PG_T0 + 2000u);                                     \
        CHECK_EQ_INT(status, MKR_ERR_DENIED);                                                \
        CHECK_EQ_INT(gate.state, PG_STATE_DENIED);                                           \
        CHECK_EQ_INT(gate.last_deny_reason, expected_reason);                                \
        CHECK_EQ_INT(gate.target_cell, 0xFF);                                                \
        CHECK(!hal_latch_rail_powered());                                                    \
        CHECK_EQ_INT(hal_active_cell_mask(), 0);                                             \
        CHECK_EQ_INT(pg_release_count(&gate), 0);                                            \
        CHECK_EQ_INT(pg_active_cell_mask(&gate), 0);                                         \
        inputs.operator_arm_request = false;                                                 \
        CHECK_EQ_INT(pg_step(&gate, &inputs, PG_T0 + 3000u), MKR_OK);                        \
        CHECK_EQ_INT(gate.state, PG_STATE_SAFE_LOCKED);                                      \
    } while (0)

    TRY_SITE(inputs.inputs_fresh = false, PG_DENY_ARM_GUARD);
    TRY_SITE(inputs.site_verified = false, PG_DENY_SITE_GUARD);
    TRY_SITE(inputs.geofence_valid = false, PG_DENY_SITE_GUARD);
    TRY_SITE(inputs.clearance_clear = false, PG_DENY_SITE_GUARD);
    TRY_SITE(inputs.stationary_stance = false, PG_DENY_ARM_GUARD);
    TRY_SITE(inputs.localization_valid = false, PG_DENY_ARM_GUARD);
    TRY_SITE(inputs.cell_present_locked = false, PG_DENY_ARM_GUARD);
    TRY_SITE(inputs.authority_link_valid = false, PG_DENY_SITE_GUARD);
    TRY_SITE(inputs.target_cell_valid = false, PG_DENY_SITE_GUARD);
    TRY_SITE(inputs.target_cell = (uint8_t)MKR_CELL_COUNT, PG_DENY_SITE_GUARD);
    TRY_SITE(inputs.presence[2] = false, PG_DENY_SITE_GUARD);
#undef TRY_SITE

    /* Cancellation in ARMED is denied with the cancel reason, without energy. */
    drive_to_armed(&gate, &inputs, &log, PG_T0);
    inputs.operator_cancel = true;
    CHECK_EQ_INT(pg_step(&gate, &inputs, PG_T0 + 2000u), MKR_ERR_DENIED);
    CHECK_EQ_INT(gate.state, PG_STATE_DENIED);
    CHECK_EQ_INT(gate.last_deny_reason, PG_DENY_CANCEL);
    CHECK(!hal_latch_rail_powered());

    /* A cell already released once can never be selected again. */
    drive_to_armed(&gate, &inputs, &log, PG_T0);
    gate.latched_out_mask = (uint8_t)(1u << 2);
    inputs.arrived_at_site = true;
    inputs.target_cell = 2u;
    CHECK_EQ_INT(pg_step(&gate, &inputs, PG_T0 + 2000u), MKR_ERR_DENIED);
    CHECK_EQ_INT(gate.state, PG_STATE_DENIED);
    CHECK_EQ_INT(gate.last_deny_reason, PG_DENY_SITE_GUARD);
    CHECK_EQ_INT(gate.target_cell, 0xFF);
    CHECK(!hal_latch_rail_powered());

    /* Approval window: cancel, explicit denial, expiry and interlock loss. */
#define TRY_APPROVAL(modifier, at_us, expected_reason, expected_status)                      \
    do {                                                                                     \
        drive_to_approval(&gate, &inputs, &log, PG_T0, 2u);                                  \
        modifier;                                                                            \
        status = pg_step(&gate, &inputs, at_us);                                             \
        CHECK_EQ_INT(status, expected_status);                                               \
        CHECK_EQ_INT(gate.state, PG_STATE_DENIED);                                           \
        CHECK_EQ_INT(gate.last_deny_reason, expected_reason);                                \
        CHECK_EQ_INT(gate.target_cell, 0xFF);                                                \
        CHECK(!hal_latch_rail_powered());                                                    \
        CHECK_EQ_INT(hal_active_cell_mask(), 0);                                             \
        CHECK_EQ_INT(pg_release_count(&gate), 0);                                            \
        CHECK_EQ_INT(pg_active_cell_mask(&gate), 0);                                         \
    } while (0)

    TRY_APPROVAL(inputs.operator_cancel = true, PG_T0 + 3000u, PG_DENY_APPROVAL,
                 MKR_ERR_DENIED);
    TRY_APPROVAL(inputs.approval_denied = true, PG_T0 + 3000u, PG_DENY_APPROVAL,
                 MKR_ERR_DENIED);
    TRY_APPROVAL(inputs.approval_timeout_ms = 0u, PG_T0 + 3000u, PG_DENY_EXPIRED,
                 MKR_ERR_DENIED);
    TRY_APPROVAL((void)0, PG_T0 + 2000u + 30000000u, PG_DENY_EXPIRED, MKR_ERR_DENIED);
    TRY_APPROVAL(inputs.inputs_fresh = false, PG_T0 + 3000u, PG_DENY_INTERLOCK,
                 MKR_ERR_DENIED);
    TRY_APPROVAL(inputs.site_verified = false, PG_T0 + 3000u, PG_DENY_INTERLOCK,
                 MKR_ERR_DENIED);
    TRY_APPROVAL(inputs.geofence_valid = false, PG_T0 + 3000u, PG_DENY_INTERLOCK,
                 MKR_ERR_DENIED);
    TRY_APPROVAL(inputs.clearance_clear = false, PG_T0 + 3000u, PG_DENY_INTERLOCK,
                 MKR_ERR_DENIED);
    TRY_APPROVAL(inputs.cell_present_locked = false, PG_T0 + 3000u, PG_DENY_INTERLOCK,
                 MKR_ERR_DENIED);
    TRY_APPROVAL(inputs.approval_valid = false, PG_T0 + 3000u, PG_DENY_INTERLOCK,
                 MKR_ERR_DENIED);
    TRY_APPROVAL(inputs.approval_age_ms = inputs.approval_timeout_ms + 1u, PG_T0 + 3000u,
                 PG_DENY_INTERLOCK, MKR_ERR_DENIED);
    TRY_APPROVAL(inputs.authority_link_valid = false, PG_T0 + 3000u, PG_DENY_INTERLOCK,
                 MKR_ERR_DENIED);
    TRY_APPROVAL(inputs.health_ok = false, PG_T0 + 3000u, PG_DENY_INTERLOCK,
                 MKR_ERR_DENIED);
    TRY_APPROVAL(inputs.localization_valid = false, PG_T0 + 3000u, PG_DENY_INTERLOCK,
                 MKR_ERR_DENIED);
    TRY_APPROVAL(inputs.stationary_stance = false, PG_T0 + 3000u, PG_DENY_INTERLOCK,
                 MKR_ERR_DENIED);
    TRY_APPROVAL(inputs.rail_continuity_ok = false, PG_T0 + 3000u, PG_DENY_INTERLOCK,
                 MKR_ERR_DENIED);
    TRY_APPROVAL(inputs.config_valid = false, PG_T0 + 3000u, PG_DENY_INTERLOCK,
                 MKR_ERR_DENIED);
    TRY_APPROVAL(inputs.presence[2] = false, PG_T0 + 3000u, PG_DENY_INTERLOCK,
                 MKR_ERR_DENIED);
    TRY_APPROVAL(inputs.bay_closed_seal_ok = false, PG_T0 + 3000u, PG_DENY_INTERLOCK,
                 MKR_ERR_DENIED);
    TRY_APPROVAL(inputs.bms_env_in_limits = false, PG_T0 + 3000u, PG_DENY_INTERLOCK,
                 MKR_ERR_DENIED);
#undef TRY_APPROVAL

    /* E-stop and critical fault during approval return to SAFE_LOCKED. */
    drive_to_approval(&gate, &inputs, &log, PG_T0, 2u);
    inputs.estop = true;
    CHECK_EQ_INT(pg_step(&gate, &inputs, PG_T0 + 3000u), MKR_ERR_DENIED);
    CHECK_EQ_INT(gate.state, PG_STATE_SAFE_LOCKED);
    CHECK_EQ_INT(gate.last_deny_reason, PG_DENY_CRITICAL);
    CHECK(!hal_latch_rail_powered());
    CHECK_EQ_INT(hal_active_cell_mask(), 0);

    drive_to_approval(&gate, &inputs, &log, PG_T0, 2u);
    inputs.no_critical_fault = false;
    CHECK_EQ_INT(pg_step(&gate, &inputs, PG_T0 + 3000u), MKR_ERR_DENIED);
    CHECK_EQ_INT(gate.state, PG_STATE_SAFE_LOCKED);
    CHECK_EQ_INT(gate.last_deny_reason, PG_DENY_CRITICAL);
    CHECK(!hal_latch_rail_powered());

    drive_to_approval(&gate, &inputs, &log, PG_T0, 2u);
    inputs.tamper_clear = false;
    CHECK_EQ_INT(pg_step(&gate, &inputs, PG_T0 + 3000u), MKR_ERR_DENIED);
    CHECK_EQ_INT(gate.state, PG_STATE_SAFE_LOCKED);
    CHECK_EQ_INT(gate.last_deny_reason, PG_DENY_CRITICAL);
    CHECK(!hal_latch_rail_powered());

    /* Physical arm switch removal at approval silently removes all energy. */
    drive_to_approval(&gate, &inputs, &log, PG_T0, 2u);
    hal_sim_set_input(HAL_PIN_ARM_SWITCH_ARMED, false);
    CHECK_EQ_INT(pg_step(&gate, &inputs, PG_T0 + 3000u), MKR_OK);
    CHECK_EQ_INT(gate.state, PG_STATE_SAFE_LOCKED);
    CHECK(!hal_latch_rail_powered());
    CHECK_EQ_INT(hal_active_cell_mask(), 0);
    CHECK_EQ_INT(gate.target_cell, 2);

    /* An approval that is still inside the timeout advances with no actuation. */
    drive_to_approval(&gate, &inputs, &log, PG_T0, 2u);
    CHECK_EQ_INT(pg_step(&gate, &inputs, PG_T0 + 2000u + 29999000u), MKR_OK);
    CHECK_EQ_INT(gate.state, PG_STATE_RELEASE_READY);
    CHECK_EQ_INT(gate.active_mask, 0);
    CHECK(!gate.pulse_applied);
}

void test_pg_release_ready_no_actuation_on_loss(void)
{
    mkr_pg_t gate;
    mkr_log_t log;
    mkr_pg_inputs_t inputs;

    /* Entering RELEASE_READY never energises a cell driver; the next step must
     * recheck every guard and the presence snapshot before actuation. */
#define TRY_READY_LOSS(modifier)                                                             \
    do {                                                                                     \
        drive_to_ready(&gate, &inputs, &log, PG_T0, 2u);                                      \
        modifier;                                                                            \
        CHECK_EQ_INT(pg_step(&gate, &inputs, PG_T0 + 4000u), MKR_ERR_DENIED);                \
        CHECK_EQ_INT(gate.state, PG_STATE_DENIED);                                           \
        CHECK_EQ_INT(gate.last_deny_reason, PG_DENY_INTERLOCK);                              \
        CHECK_EQ_INT(gate.target_cell, 0xFF);                                                \
        CHECK(!gate.pulse_applied);                                                          \
        CHECK(!gate.pulse_driver_on);                                                        \
        CHECK_EQ_INT(gate.active_mask, 0);                                                   \
        CHECK_EQ_INT(pg_active_cell_mask(&gate), 0);                                         \
        CHECK_EQ_INT(hal_active_cell_mask(), 0);                                             \
        CHECK(!hal_latch_rail_powered());                                                    \
        CHECK_EQ_INT(pg_release_count(&gate), 0);                                            \
    } while (0)

    TRY_READY_LOSS(inputs.inputs_fresh = false);
    TRY_READY_LOSS(inputs.site_verified = false);
    TRY_READY_LOSS(inputs.geofence_valid = false);
    TRY_READY_LOSS(inputs.clearance_clear = false);
    TRY_READY_LOSS(inputs.cell_present_locked = false);
    TRY_READY_LOSS(inputs.approval_valid = false);
    TRY_READY_LOSS(inputs.approval_timeout_ms = 0u);
    TRY_READY_LOSS(inputs.approval_age_ms = inputs.approval_timeout_ms + 1u);
    TRY_READY_LOSS(inputs.authority_link_valid = false);
    TRY_READY_LOSS(inputs.health_ok = false);
    TRY_READY_LOSS(inputs.localization_valid = false);
    TRY_READY_LOSS(inputs.stationary_stance = false);
    TRY_READY_LOSS(inputs.rail_continuity_ok = false);
    TRY_READY_LOSS(inputs.config_valid = false);
    TRY_READY_LOSS(inputs.presence[2] = false);
    TRY_READY_LOSS(inputs.presence[3] = false);
    TRY_READY_LOSS(inputs.bay_closed_seal_ok = false);
    TRY_READY_LOSS(inputs.bms_env_in_limits = false);
#undef TRY_READY_LOSS

    /* Losing tamper-clear is a critical denial back to SAFE_LOCKED. */
    drive_to_ready(&gate, &inputs, &log, PG_T0, 2u);
    inputs.tamper_clear = false;
    CHECK_EQ_INT(pg_step(&gate, &inputs, PG_T0 + 4000u), MKR_ERR_DENIED);
    CHECK_EQ_INT(gate.state, PG_STATE_SAFE_LOCKED);
    CHECK_EQ_INT(gate.last_deny_reason, PG_DENY_CRITICAL);
    CHECK(!gate.pulse_applied);
    CHECK_EQ_INT(gate.active_mask, 0);
    CHECK_EQ_INT(hal_active_cell_mask(), 0);
    CHECK(!hal_latch_rail_powered());

    /* E-stop and non-critical fault remove energy and return to SAFE_LOCKED. */
    drive_to_ready(&gate, &inputs, &log, PG_T0, 2u);
    inputs.estop = true;
    CHECK_EQ_INT(pg_step(&gate, &inputs, PG_T0 + 4000u), MKR_ERR_DENIED);
    CHECK_EQ_INT(gate.state, PG_STATE_SAFE_LOCKED);
    CHECK_EQ_INT(gate.last_deny_reason, PG_DENY_CRITICAL);
    CHECK_EQ_INT(hal_active_cell_mask(), 0);
    CHECK(!hal_latch_rail_powered());

    drive_to_ready(&gate, &inputs, &log, PG_T0, 2u);
    inputs.no_critical_fault = false;
    CHECK_EQ_INT(pg_step(&gate, &inputs, PG_T0 + 4000u), MKR_ERR_DENIED);
    CHECK_EQ_INT(gate.state, PG_STATE_SAFE_LOCKED);
    CHECK_EQ_INT(hal_active_cell_mask(), 0);
    CHECK(!hal_latch_rail_powered());

    /* Opening the physical arm switch removes energy without firing. */
    drive_to_ready(&gate, &inputs, &log, PG_T0, 2u);
    hal_sim_set_input(HAL_PIN_ARM_SWITCH_ARMED, false);
    CHECK_EQ_INT(pg_step(&gate, &inputs, PG_T0 + 4000u), MKR_OK);
    CHECK_EQ_INT(gate.state, PG_STATE_SAFE_LOCKED);
    CHECK_EQ_INT(hal_active_cell_mask(), 0);
    CHECK(!hal_latch_rail_powered());
    CHECK_EQ_INT(pg_release_count(&gate), 0);

    /* A presence flip during the approval-to-ready step prevents entry. */
    drive_to_approval(&gate, &inputs, &log, PG_T0, 2u);
    CHECK_EQ_INT(pg_step(&gate, &inputs, PG_T0 + 2500u), MKR_OK);
    CHECK_EQ_INT(gate.state, PG_STATE_RELEASE_READY);
    inputs.presence[4] = false;
    CHECK_EQ_INT(pg_step(&gate, &inputs, PG_T0 + 3000u), MKR_ERR_DENIED);
    CHECK_EQ_INT(gate.state, PG_STATE_DENIED);
    CHECK_EQ_INT(hal_active_cell_mask(), 0);
    CHECK(!hal_latch_rail_powered());
}

void test_pg_confirmation_faults(void)
{
    mkr_pg_t gate;
    mkr_log_t log;
    mkr_pg_inputs_t inputs;
    mkr_pg_inputs_t seed;
    uint64_t pulse_t = PG_T0 + 4000u;

    /* Correct target disappearance confirms exactly one release and latches it out. */
    drive_to_pulse(&gate, &inputs, &log, PG_T0, 2u);
    inputs.presence[2] = false;
    CHECK_EQ_INT(pg_step(&gate, &inputs, pulse_t + 5000u), MKR_OK);
    CHECK_EQ_INT(gate.state, PG_STATE_RELEASED);
    CHECK_EQ_INT(gate.release_count, 1);
    CHECK_EQ_INT(gate.active_mask, 0);
    CHECK_EQ_INT(hal_active_cell_mask(), 0);
    CHECK(!hal_latch_rail_powered());
    CHECK(!gate.pulse_applied);
    CHECK(!gate.pulse_driver_on);
    CHECK(pg_latched_out(&gate, 2u));
    CHECK(!pg_latched_out(&gate, 3u));
    CHECK_EQ_INT(count_log_code(&log, MKR_LOG_RELEASE), 1);
    CHECK_EQ_INT(pg_step(&gate, &inputs, pulse_t + 10000u), MKR_OK);
    CHECK_EQ_INT(gate.state, PG_STATE_SAFE_LOCKED);
    CHECK_EQ_INT(count_log_code(&log, MKR_LOG_SAFE_LOCKED), 1);

    /* A different cell disappearing while the target remains is a wrong-cell fault. */
    drive_to_pulse(&gate, &inputs, &log, PG_T0, 2u);
    inputs.presence[3] = false;
    CHECK_EQ_INT(pg_step(&gate, &inputs, pulse_t + 5000u), MKR_ERR_FAULT);
    CHECK_EQ_INT(gate.state, PG_STATE_FAULT_LOCKED);
    CHECK_EQ_INT(gate.last_fault_reason, PG_FAULT_WRONG_CELL);
    CHECK_EQ_INT(gate.release_count, 0);
    CHECK_EQ_INT(hal_active_cell_mask(), 0);
    CHECK(!hal_latch_rail_powered());
    CHECK(!gate.keys_zeroized);
    CHECK_EQ_INT(count_log_code(&log, MKR_LOG_RELEASE), 0);

    /* Simultaneous target loss and another bay change is also a wrong-cell fault. */
    drive_to_pulse(&gate, &inputs, &log, PG_T0, 2u);
    inputs.presence[2] = false;
    inputs.presence[4] = false;
    CHECK_EQ_INT(pg_step(&gate, &inputs, pulse_t + 5000u), MKR_ERR_FAULT);
    CHECK_EQ_INT(gate.state, PG_STATE_FAULT_LOCKED);
    CHECK_EQ_INT(gate.last_fault_reason, PG_FAULT_WRONG_CELL);
    CHECK_EQ_INT(gate.release_count, 0);
    CHECK_EQ_INT(hal_active_cell_mask(), 0);

    /* A bay that was empty at snapshot but appears after the pulse is a count mismatch. */
    seed = base_inputs();
    seed.presence[5] = false;
    drive_to_pulse_with_seed(&gate, &inputs, &log, PG_T0, &seed, 2u);
    inputs.presence[5] = true;
    CHECK_EQ_INT(pg_step(&gate, &inputs, pulse_t + 5000u), MKR_ERR_FAULT);
    CHECK_EQ_INT(gate.state, PG_STATE_FAULT_LOCKED);
    CHECK_EQ_INT(gate.last_fault_reason, PG_FAULT_COUNT_MISMATCH);
    CHECK_EQ_INT(hal_active_cell_mask(), 0);

    /* Without confirmation the pulse is removed at one second and faults at two. */
    drive_to_pulse(&gate, &inputs, &log, PG_T0, 2u);
    CHECK_EQ_INT(pg_step(&gate, &inputs, pulse_t + 999999u), MKR_OK);
    CHECK(gate.pulse_driver_on);
    CHECK_EQ_INT(gate.active_mask, 4);
    CHECK_EQ_INT(hal_active_cell_mask(), 4);
    CHECK_EQ_INT(pg_step(&gate, &inputs, pulse_t + 1000000u), MKR_OK);
    CHECK_EQ_INT(gate.state, PG_STATE_RELEASE_READY);
    CHECK(gate.pulse_applied);
    CHECK(!gate.pulse_driver_on);
    CHECK_EQ_INT(gate.active_mask, 0);
    CHECK_EQ_INT(hal_active_cell_mask(), 0);
    CHECK(gate.rail_enabled);
    CHECK_EQ_INT(pg_step(&gate, &inputs, pulse_t + 2000001u), MKR_ERR_FAULT);
    CHECK_EQ_INT(gate.state, PG_STATE_FAULT_LOCKED);
    CHECK_EQ_INT(gate.last_fault_reason, PG_FAULT_UNCONFIRMED);
    CHECK_EQ_INT(gate.release_count, 0);
    CHECK(!pg_latched_out(&gate, 2u));
    CHECK(!hal_latch_rail_powered());
    CHECK_EQ_INT(gate.active_mask, 0);

    /* Interlock loss after pulse application faults locked and clears all energy. */
    drive_to_pulse(&gate, &inputs, &log, PG_T0, 2u);
    inputs.rail_continuity_ok = false;
    CHECK_EQ_INT(pg_step(&gate, &inputs, pulse_t + 10000u), MKR_ERR_FAULT);
    CHECK_EQ_INT(gate.state, PG_STATE_FAULT_LOCKED);
    CHECK_EQ_INT(gate.last_fault_reason, PG_FAULT_INTERLOCK_LOST);
    CHECK_EQ_INT(pg_active_cell_mask(&gate), 0);
    CHECK_EQ_INT(hal_active_cell_mask(), 0);
    CHECK(!hal_latch_rail_powered());
    CHECK_EQ_INT(gate.release_count, 0);

    /* Fault lockout is stable without a service reset, and the fault persists. */
    CHECK_EQ_INT(pg_step(&gate, &inputs, pulse_t + 20000u), MKR_ERR_FAULT);
    CHECK_EQ_INT(gate.state, PG_STATE_FAULT_LOCKED);
    CHECK_EQ_INT(hal_active_cell_mask(), 0);
}

void test_pg_stale_confirmation_denied(void)
{
    mkr_pg_t gate;
    mkr_log_t log;
    mkr_pg_inputs_t inputs;
    uint64_t pulse_t = PG_T0 + 4000u;

    drive_to_pulse(&gate, &inputs, &log, PG_T0, 2u);

    /* Presence reports the target gone, but the input set is stale. The
     * confirmation path must be fail-closed: no release and no latch-out.
     * (With fresh inputs the same presence change releases; see
     * test_pg_confirmation_faults.) */
    inputs.inputs_fresh = false;
    inputs.presence[2] = false;
    CHECK_EQ_INT(pg_step(&gate, &inputs, pulse_t + 5000u), MKR_ERR_FAULT);
    CHECK_EQ_INT(gate.state, PG_STATE_FAULT_LOCKED);
    CHECK_EQ_INT(gate.last_fault_reason, PG_FAULT_INTERLOCK_LOST);
    CHECK_EQ_INT(gate.release_count, 0);
    CHECK_EQ_INT(pg_release_count(&gate), 0);
    CHECK(!pg_latched_out(&gate, 2u));
    CHECK_EQ_INT(gate.active_mask, 0);
    CHECK_EQ_INT(hal_active_cell_mask(), 0);
    CHECK(!hal_latch_rail_powered());
}

void test_pg_tamper_fault_and_reset(void)
{
    mkr_pg_t gate;
    mkr_log_t log;
    mkr_pg_inputs_t inputs;
    uint64_t pulse_t = PG_T0 + 4000u;

    /* Tamper during armed window zeroizes keys, clears energy and latches fault. */
    drive_to_armed(&gate, &inputs, &log, PG_T0);
    inputs.tamper_detected = true;
    CHECK_EQ_INT(pg_step(&gate, &inputs, PG_T0 + 2000u), MKR_ERR_FAULT);
    CHECK_EQ_INT(gate.state, PG_STATE_FAULT_LOCKED);
    CHECK_EQ_INT(gate.last_fault_reason, PG_FAULT_TAMPER);
    CHECK(gate.keys_zeroized);
    CHECK(!hal_latch_rail_powered());
    CHECK_EQ_INT(hal_active_cell_mask(), 0);
    CHECK_EQ_INT(count_log_code(&log, MKR_LOG_TAMPER), 1);
    CHECK_EQ_INT(count_log_code(&log, MKR_LOG_FAULT), 1);
    CHECK(log_verify(&log));

    /* Tamper during an active pulse immediately removes the driver energisation. */
    drive_to_pulse(&gate, &inputs, &log, PG_T0, 2u);
    CHECK_EQ_INT(hal_active_cell_mask(), 4);
    inputs.tamper_detected = true;
    CHECK_EQ_INT(pg_step(&gate, &inputs, pulse_t + 10000u), MKR_ERR_FAULT);
    CHECK_EQ_INT(gate.state, PG_STATE_FAULT_LOCKED);
    CHECK_EQ_INT(gate.last_fault_reason, PG_FAULT_TAMPER);
    CHECK(gate.keys_zeroized);
    CHECK_EQ_INT(hal_active_cell_mask(), 0);
    CHECK(!hal_latch_rail_powered());
    CHECK_EQ_INT(gate.release_count, 0);
    CHECK_EQ_INT(count_log_code(&log, MKR_LOG_TAMPER), 1);
    /* Repeated tamper does not append duplicate tamper evidence. */
    CHECK_EQ_INT(pg_step(&gate, &inputs, pulse_t + 20000u), MKR_ERR_FAULT);
    CHECK_EQ_INT(count_log_code(&log, MKR_LOG_TAMPER), 1);

    /* Service reset requires tamper clear, switch SAFE and explicit confirmation. */
    inputs.tamper_detected = false;
    inputs.service_reset_confirmed = false;
    CHECK_EQ_INT(pg_step(&gate, &inputs, pulse_t + 30000u), MKR_ERR_FAULT);
    CHECK_EQ_INT(gate.state, PG_STATE_FAULT_LOCKED);
    inputs.service_reset_confirmed = true;
    CHECK_EQ_INT(pg_step(&gate, &inputs, pulse_t + 31000u), MKR_ERR_FAULT);
    CHECK_EQ_INT(gate.state, PG_STATE_FAULT_LOCKED);
    hal_sim_set_input(HAL_PIN_ARM_SWITCH_ARMED, false);
    CHECK_EQ_INT(pg_step(&gate, &inputs, pulse_t + 32000u), MKR_OK);
    CHECK_EQ_INT(gate.state, PG_STATE_SAFE_LOCKED);
    CHECK_EQ_INT(count_log_code(&log, MKR_LOG_FAULT_CLEAR), 1);
    CHECK(gate.keys_zeroized);
    CHECK(!hal_latch_rail_powered());
    CHECK_EQ_INT(hal_active_cell_mask(), 0);

    /* Zeroized keys block a fresh arm request until service re-provisioning. */
    hal_sim_set_input(HAL_PIN_ARM_SWITCH_ARMED, true);
    inputs = base_inputs();
    inputs.operator_arm_request = true;
    inputs.service_reset_confirmed = false;
    CHECK_EQ_INT(pg_step(&gate, &inputs, pulse_t + 33000u), MKR_ERR_DENIED);
    CHECK_EQ_INT(gate.state, PG_STATE_DENIED);
    CHECK_EQ_INT(gate.last_deny_reason, PG_DENY_SERVICE);
    CHECK(!hal_latch_rail_powered());
    CHECK_EQ_INT(hal_active_cell_mask(), 0);
    inputs.operator_arm_request = false;
    CHECK_EQ_INT(pg_step(&gate, &inputs, pulse_t + 34000u), MKR_OK);
    CHECK_EQ_INT(gate.state, PG_STATE_SAFE_LOCKED);

    /* Re-initialisation models service re-provisioning and restores arm capability. */
    init_gate(&gate, &log, PG_T0, true);
    inputs = base_inputs();
    inputs.operator_arm_request = true;
    CHECK_EQ_INT(pg_step(&gate, &inputs, PG_T0), MKR_OK);
    CHECK_EQ_INT(gate.state, PG_STATE_ARM_REQUESTED);
    CHECK(!gate.keys_zeroized);

    /* A non-tamper fault can be reset without zeroization and refuses to CO again
     * when the service confirmation is absent. */
    drive_to_pulse(&gate, &inputs, &log, PG_T0, 2u);
    inputs.site_verified = false;
    CHECK_EQ_INT(pg_step(&gate, &inputs, pulse_t + 10000u), MKR_ERR_FAULT);
    CHECK_EQ_INT(gate.last_fault_reason, PG_FAULT_INTERLOCK_LOST);
    inputs.site_verified = true;
    inputs.service_reset_confirmed = true;
    hal_sim_set_input(HAL_PIN_ARM_SWITCH_ARMED, false);
    CHECK_EQ_INT(pg_step(&gate, &inputs, pulse_t + 11000u), MKR_OK);
    CHECK_EQ_INT(gate.state, PG_STATE_SAFE_LOCKED);
    CHECK(!gate.keys_zeroized);
    hal_sim_set_input(HAL_PIN_ARM_SWITCH_ARMED, true);
    inputs = base_inputs();
    inputs.operator_arm_request = true;
    CHECK_EQ_INT(pg_step(&gate, &inputs, pulse_t + 12000u), MKR_OK);
    CHECK_EQ_INT(gate.state, PG_STATE_ARM_REQUESTED);
}
