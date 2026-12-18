/* SPDX-License-Identifier: MIT
 * Single placement gate (SM-PG-001): the sole release path.
 *
 * Only this module may request the latch rail or energise a cell driver.
 * Every release interlock is fail-closed; a missing, stale, false or invalid
 * input resolves to DENIED or FAULT_LOCKED, never to release.
 */
#ifndef MKR_PAYLOAD_GATE_H
#define MKR_PAYLOAD_GATE_H

#include <stdbool.h>
#include <stdint.h>

#include "mkr_config.h"
#include "mkr_log.h"
#include "mkr_types.h"

typedef enum {
    PG_STATE_SAFE_LOCKED = 0,
    PG_STATE_ARM_REQUESTED,
    PG_STATE_ARMED,
    PG_STATE_APPROVAL_PENDING,
    PG_STATE_RELEASE_READY,
    PG_STATE_RELEASED,
    PG_STATE_DENIED,
    PG_STATE_FAULT_LOCKED,
    PG_STATE_COUNT
} mkr_pg_state_t;

typedef enum {
    PG_IL_SITE_VERIFIED = 0,
    PG_IL_GEOFENCE,
    PG_IL_CLEARANCE,
    PG_IL_CELL_PRESENT_LOCKED,
    PG_IL_ARM_SWITCH_ARMED,
    PG_IL_HITL_APPROVAL,
    PG_IL_AUTHORITY_LINK,
    PG_IL_HEALTH,
    PG_IL_LOCALIZATION,
    PG_IL_STATIONARY,
    PG_IL_RAIL_CONTINUITY,
    PG_IL_COUNT
} mkr_pg_interlock_t;

typedef enum {
    PG_DENY_NONE = 0,
    PG_DENY_ARM_GUARD,
    PG_DENY_SELF_TEST,
    PG_DENY_SITE_GUARD,
    PG_DENY_APPROVAL,
    PG_DENY_INTERLOCK,
    PG_DENY_EXPIRED,
    PG_DENY_CANCEL,
    PG_DENY_CRITICAL,
    PG_DENY_SERVICE
} mkr_pg_deny_reason_t;

typedef enum {
    PG_FAULT_NONE = 0,
    PG_FAULT_TAMPER,
    PG_FAULT_UNCONFIRMED,
    PG_FAULT_WRONG_CELL,
    PG_FAULT_DRIVER,
    PG_FAULT_INTERLOCK_LOST,
    PG_FAULT_COUNT_MISMATCH
} mkr_pg_fault_reason_t;

typedef struct {
    bool inputs_fresh;
    bool site_verified;
    bool geofence_valid;
    bool clearance_clear;
    bool cell_present_locked;
    bool approval_valid;
    bool authority_link_valid;
    bool health_ok;
    bool localization_valid;
    bool stationary_stance;
    bool rail_continuity_ok;
    bool config_valid;
    bool no_critical_fault;
    bool tamper_clear;
    bool tamper_detected;
    bool bay_closed_seal_ok;
    bool bms_env_in_limits;
    bool payload_count_available;
    bool self_test_pass;
    bool operator_arm_request;
    bool operator_cancel;
    bool arrived_at_site;
    bool approval_denied;
    bool estop;
    bool target_cell_valid;
    bool service_reset_confirmed;
    uint8_t target_cell;
    uint32_t approval_age_ms;
    uint32_t approval_timeout_ms;
    bool presence[MKR_CELL_COUNT];
} mkr_pg_inputs_t;

typedef struct {
    mkr_pg_state_t state;
    mkr_log_t *log;
    uint8_t target_cell;
    uint8_t active_mask;
    uint8_t latched_out_mask;
    uint32_t release_count;
    uint32_t deny_count;
    uint32_t fault_count;
    uint32_t attempt_id;
    uint32_t last_deny_reason;
    uint32_t last_fault_reason;
    mkr_time_us_t state_entry_us;
    mkr_time_us_t approval_start_us;
    mkr_time_us_t pulse_start_us;
    bool presence_snapshot[MKR_CELL_COUNT];
    bool pulse_applied;
    bool pulse_driver_on;
    bool rail_enabled;
    bool keys_zeroized;
    bool initialized;
} mkr_pg_t;

void pg_init(mkr_pg_t *gate, mkr_log_t *log, uint64_t now_us);
mkr_status_t pg_step(mkr_pg_t *gate, const mkr_pg_inputs_t *inputs, uint64_t now_us);
mkr_pg_state_t pg_state(const mkr_pg_t *gate);
const char *pg_state_name(mkr_pg_state_t state);
const char *pg_interlock_name(mkr_pg_interlock_t interlock);
bool pg_interlock_valid(const mkr_pg_inputs_t *inputs, mkr_pg_interlock_t interlock,
                        uint64_t now_us);
bool pg_all_release_interlocks(const mkr_pg_inputs_t *inputs, uint64_t now_us);
uint8_t pg_active_cell_mask(const mkr_pg_t *gate);
uint32_t pg_release_count(const mkr_pg_t *gate);
bool pg_latched_out(const mkr_pg_t *gate, uint8_t cell);
bool pg_latch_rail_powered(const mkr_pg_t *gate);
uint32_t pg_transition_count(void);
uint32_t pg_global_transition_count(void);

#endif /* MKR_PAYLOAD_GATE_H */
