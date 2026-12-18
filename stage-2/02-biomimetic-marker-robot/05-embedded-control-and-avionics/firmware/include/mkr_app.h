/* SPDX-License-Identifier: MIT
 * Host-verifiable integration of the real-time MCU baseline.
 *
 * The application wires the deterministic scheduler, watchdog, gait/IK,
 * motor control, BMS interface, single placement gate, IPC, configuration
 * store and logger. It never asserts the latch rail or a cell driver
 * directly: all payload energy requests go through payload_gate.c.
 */
#ifndef MKR_APP_H
#define MKR_APP_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "mkr_bms.h"
#include "mkr_config.h"
#include "mkr_config_store.h"
#include "mkr_gait.h"
#include "mkr_ipc.h"
#include "mkr_log.h"
#include "mkr_motor.h"
#include "mkr_payload_gate.h"
#include "mkr_scheduler.h"
#include "mkr_types.h"
#include "mkr_watchdog.h"

#define MKR_APP_TASK_COUNT MKR_TASK_COUNT

typedef enum {
    APP_TASK_SAFETY = 0,
    APP_TASK_GAIT,
    APP_TASK_MOTOR,
    APP_TASK_GATE,
    APP_TASK_SUPERVISOR,
    APP_TASK_ENV,
    APP_TASK_LINK,
    APP_TASK_WATCHDOG
} mkr_app_task_id_t;

typedef enum {
    APP_MODE_BOOT = 0,
    APP_MODE_IDLE_SAFE,
    APP_MODE_ACTIVE,
    APP_MODE_SAFE_STOP,
    APP_MODE_FAULT
} mkr_app_mode_t;

typedef enum {
    APP_FAULT_NONE = 0,
    APP_FAULT_SCHEDULER,
    APP_FAULT_ESTOP,
    APP_FAULT_WATCHDOG,
    APP_FAULT_MOTOR,
    APP_FAULT_GAIT,
    APP_FAULT_SOC,
    APP_FAULT_BMS,
    APP_FAULT_GATE,
    APP_FAULT_TAMPER,
    APP_FAULT_ENV,
    APP_FAULT_CONFIG
} mkr_app_fault_t;

typedef struct {
    mkr_scheduler_t scheduler;
    mkr_task_t tasks[MKR_APP_TASK_COUNT];
    mkr_watchdog_t watchdog;
    mkr_gait_t gait;
    mkr_motor_t motor;
    mkr_bms_t bms;
    mkr_pg_t gate;
    mkr_config_store_t config_store;
    mkr_ipc_t ipc;
    mkr_log_t log;
    mkr_pg_inputs_t gate_inputs;
    mkr_app_mode_t mode;
    mkr_app_fault_t fault;
    mkr_time_us_t now_us;
    float gait_phase;
    float velocity_limit_m_s;
    uint16_t telemetry_sequence;
    uint32_t cycle_count;
    bool initialized;
} mkr_app_t;

mkr_status_t app_init(mkr_app_t *app, uint64_t start_us);
mkr_status_t app_run_cycle(mkr_app_t *app, uint64_t now_us);
mkr_status_t app_request_active(mkr_app_t *app, bool request);
void app_emergency_stop(mkr_app_t *app);
mkr_app_mode_t app_mode(const mkr_app_t *app);
mkr_app_fault_t app_fault(const mkr_app_t *app);
mkr_pg_inputs_t *app_gate_inputs(mkr_app_t *app);
const mkr_pg_inputs_t *app_gate_inputs_const(const mkr_app_t *app);
mkr_ipc_telemetry_t app_telemetry(const mkr_app_t *app);
uint32_t app_task_runs(const mkr_app_t *app, mkr_app_task_id_t task);

#endif /* MKR_APP_H */
