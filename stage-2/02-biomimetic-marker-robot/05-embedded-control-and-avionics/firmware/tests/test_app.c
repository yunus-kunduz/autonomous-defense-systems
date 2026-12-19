/* SPDX-License-Identifier: MIT */
#include <math.h>
#include <string.h>

#include "mkr_app.h"
#include "mkr_hal.h"
#include "test_runner.h"
#include "test_support.h"

typedef struct {
    uint32_t bms_seq;
    uint16_t ipc_seq;
    bool hb_level;
} app_feed_t;

static mkr_status_t app_run_at(mkr_app_t *app, uint64_t now_us)
{
    if (now_us >= app->now_us) {
        hal_advance_us(now_us - app->now_us);
    }
    return app_run_cycle(app, now_us);
}

static void feed_bms(mkr_app_t *app, app_feed_t *feed, uint64_t now_us)
{
    mkr_bms_telemetry_t telemetry;

    (void)memset(&telemetry, 0, sizeof(telemetry));
    feed->bms_seq += 1u;
    telemetry.pack_v = 22.2f;
    telemetry.current_a = 0.0f;
    telemetry.cell_temp_c = 25.0f;
    telemetry.soc_pct = 80.0f;
    telemetry.soh_pct = 98.0f;
    telemetry.protection_flags = 0u;
    telemetry.sequence = feed->bms_seq;
    telemetry.timestamp_us = now_us;
    bms_telemetry_seal(&telemetry);
    CHECK_EQ_INT(bms_ingest(&app->bms, &telemetry, now_us), MKR_OK);
}

static void feed_advisory(mkr_app_t *app, app_feed_t *feed, uint64_t now_us, float velocity)
{
    mkr_ipc_advisory_t advisory;
    uint8_t frame[MKR_IPC_MAX_FRAME_BYTES];
    size_t length = 0u;

    advisory.velocity_limit_m_s = velocity;
    advisory.site_confidence = 0.92f;
    advisory.clearance_m = 2.0f;
    advisory.site_id = 17u;
    advisory.flags = MKR_IPC_FLAG_SITE_VERIFIED | MKR_IPC_FLAG_PERCEPTION_VALID |
                     MKR_IPC_FLAG_LOCALIZATION_VALID | MKR_IPC_FLAG_OBSTACLE_CLEAR |
                     MKR_IPC_FLAG_AUTHORITY_VALID;
    feed->ipc_seq = (uint16_t)(feed->ipc_seq + 1u);
    if (feed->ipc_seq == 0u) {
        feed->ipc_seq = 1u;
    }
    length = ipc_pack_advisory_frame(feed->ipc_seq, now_us, &advisory, frame, sizeof(frame));
    CHECK(length > 0u);
    CHECK_EQ_INT(ipc_rx_frame(&app->ipc, frame, length, now_us), MKR_OK);
}

static void feed_heartbeat(mkr_app_t *app, app_feed_t *feed, uint64_t now_us)
{
    if (!app->ipc.have_hb_edge) {
        CHECK_EQ_INT(ipc_heartbeat_edge(&app->ipc, true, now_us), MKR_OK);
        feed->hb_level = true;
    }
    feed->hb_level = !feed->hb_level;
    CHECK_EQ_INT(ipc_heartbeat_edge(&app->ipc, feed->hb_level, now_us), MKR_OK);
    CHECK(ipc_soc_alive(&app->ipc));
}

static void feed_all(mkr_app_t *app, app_feed_t *feed, uint64_t now_us, float velocity)
{
    feed_bms(app, feed, now_us);
    feed_advisory(app, feed, now_us, velocity);
    feed_heartbeat(app, feed, now_us);
    CHECK_EQ_INT(app->bms.telemetry_valid, 1);
    CHECK(ipc_advisory_valid(&app->ipc));
}

static void app_start_active(mkr_app_t *app, app_feed_t *feed, uint64_t start_us)
{
    (void)memset(feed, 0, sizeof(*feed));
    CHECK_EQ_INT(app_init(app, start_us), MKR_OK);
    CHECK_EQ_INT(app_run_at(app, start_us), MKR_OK);
    CHECK_EQ_INT(app_mode(app), APP_MODE_IDLE_SAFE);
    feed_all(app, feed, start_us, 0.30f);
    CHECK_EQ_INT(app_request_active(app, true), MKR_OK);
    CHECK_EQ_INT(app_mode(app), APP_MODE_ACTIVE);
}

static void app_advance_active(mkr_app_t *app, app_feed_t *feed, uint64_t *now_us,
                               uint32_t cycles, float velocity)
{
    uint32_t index = 0u;

    for (index = 0u; index < cycles; ++index) {
        *now_us += 5000u;
        feed_all(app, feed, *now_us, velocity);
        CHECK_EQ_INT(app_run_at(app, *now_us), MKR_OK);
    }
}

static void set_all_gate_inputs(mkr_app_t *app, bool arm_request)
{
    mkr_pg_inputs_t *inputs = app_gate_inputs(app);
    uint8_t index = 0u;

    CHECK(inputs != NULL);
    if (inputs == NULL) {
        return;
    }
    inputs->inputs_fresh = true;
    inputs->site_verified = true;
    inputs->geofence_valid = true;
    inputs->clearance_clear = true;
    inputs->cell_present_locked = true;
    inputs->approval_valid = true;
    inputs->authority_link_valid = true;
    inputs->health_ok = true;
    inputs->localization_valid = true;
    inputs->stationary_stance = true;
    inputs->rail_continuity_ok = true;
    inputs->config_valid = true;
    inputs->no_critical_fault = true;
    inputs->tamper_clear = true;
    inputs->tamper_detected = false;
    inputs->bay_closed_seal_ok = true;
    inputs->bms_env_in_limits = true;
    inputs->payload_count_available = true;
    inputs->self_test_pass = true;
    inputs->operator_arm_request = arm_request;
    inputs->operator_cancel = false;
    inputs->arrived_at_site = false;
    inputs->approval_denied = false;
    inputs->estop = false;
    inputs->target_cell_valid = true;
    inputs->service_reset_confirmed = false;
    inputs->target_cell = 2u;
    inputs->approval_age_ms = 100u;
    inputs->approval_timeout_ms = 30000u;
    for (index = 0u; index < (uint8_t)MKR_CELL_COUNT; ++index) {
        inputs->presence[index] = true;
    }
}

void test_app_boot_and_scheduler(void)
{
    mkr_app_t app;
    mkr_app_t fresh;
    mkr_ipc_telemetry_t telemetry;
    uint64_t start = 1000000u;
    mkr_app_task_id_t task = APP_TASK_SAFETY;

    CHECK_EQ_INT(app_init(NULL, 0u), MKR_ERR_INVALID);
    CHECK_EQ_INT(app_run_cycle(NULL, 0u), MKR_ERR_INVALID);
    CHECK_EQ_INT(app_request_active(NULL, true), MKR_ERR_INVALID);
    CHECK_EQ_INT(app_mode(NULL), APP_MODE_FAULT);
    CHECK_EQ_INT(app_fault(NULL), APP_FAULT_CONFIG);
    CHECK(app_gate_inputs(NULL) == NULL);
    CHECK(app_gate_inputs_const(NULL) == NULL);
    app_emergency_stop(NULL);
    telemetry = app_telemetry(NULL);
    CHECK_NEAR(telemetry.battery_soc_pct, 0.0f, 1.0e-6);
    CHECK_NEAR(telemetry.velocity_m_s, 0.0f, 1.0e-6);
    CHECK_EQ_INT(telemetry.gate_state, 0);
    CHECK_EQ_INT(telemetry.mission_state, 0);
    CHECK_EQ_INT(telemetry.payload_count, 0);
    CHECK_EQ_INT(app_task_runs(NULL, APP_TASK_SAFETY), 0);

    CHECK_EQ_INT(app_init(&app, start), MKR_OK);
    CHECK_EQ_INT(app_mode(&app), APP_MODE_IDLE_SAFE);
    CHECK_EQ_INT(app_fault(&app), APP_FAULT_NONE);
    CHECK(app.initialized);
    CHECK(app.config_store.active_valid);
    CHECK_EQ_INT(app.bms.state, BMS_STATE_STANDBY);
    CHECK_EQ_INT(app.gate.state, PG_STATE_SAFE_LOCKED);
    CHECK(!hal_motor_enabled());
    CHECK(hal_motor_braked());
    CHECK(!hal_latch_rail_powered());
    CHECK_EQ_INT(hal_active_cell_mask(), 0);
    CHECK_EQ_INT(app.watchdog.timeout_ms, MKR_WATCHDOG_TIMEOUT_MS);
    CHECK(log_verify(&app.log));
    CHECK(log_count(&app.log) >= 2u);
    CHECK(app_gate_inputs(&app) == &app.gate_inputs);
    CHECK(app_gate_inputs_const(&app) == &app.gate_inputs);

    for (task = APP_TASK_SAFETY; (unsigned)task < (unsigned)MKR_APP_TASK_COUNT;
         task = (mkr_app_task_id_t)((unsigned)task + 1u)) {
        CHECK_EQ_INT(app_task_runs(&app, task), 0);
    }
    CHECK_EQ_INT(app_task_runs(&app, (mkr_app_task_id_t)99), 0);

    CHECK_EQ_INT(app_run_cycle(&app, start), MKR_OK);
    CHECK_EQ_INT(app.scheduler.cycle_count, 1);
    CHECK_EQ_INT(app.cycle_count, 1);
    CHECK_EQ_INT(app.watchdog.service_count, 1);
    CHECK_EQ_INT(app.watchdog.rejected_service_count, 0);
    CHECK_EQ_INT(hal_watchdog_kick_count(), 2);
    for (task = APP_TASK_SAFETY; (unsigned)task < (unsigned)MKR_APP_TASK_COUNT;
         task = (mkr_app_task_id_t)((unsigned)task + 1u)) {
        CHECK_EQ_INT(app_task_runs(&app, task), 1);
    }

    /* 200 Hz tasks run at 5 ms; slower tasks remain at their initial count. */
    CHECK_EQ_INT(app_run_cycle(&app, start + 5000u), MKR_OK);
    CHECK_EQ_INT(app.cycle_count, 2);
    CHECK_EQ_INT(app_task_runs(&app, APP_TASK_SAFETY), 2);
    CHECK_EQ_INT(app_task_runs(&app, APP_TASK_GAIT), 2);
    CHECK_EQ_INT(app_task_runs(&app, APP_TASK_MOTOR), 2);
    CHECK_EQ_INT(app_task_runs(&app, APP_TASK_WATCHDOG), 2);
    CHECK_EQ_INT(app_task_runs(&app, APP_TASK_GATE), 1);
    CHECK_EQ_INT(app_task_runs(&app, APP_TASK_SUPERVISOR), 1);
    CHECK_EQ_INT(app_task_runs(&app, APP_TASK_ENV), 1);
    CHECK_EQ_INT(app_task_runs(&app, APP_TASK_LINK), 1);

    CHECK_EQ_INT(app_run_cycle(&app, start + 10000u), MKR_OK);
    CHECK_EQ_INT(app.cycle_count, 3);
    CHECK_EQ_INT(app_task_runs(&app, APP_TASK_SAFETY), 3);

    /* In IDLE_SAFE arming is refused until BMS telemetry, SoC heartbeat and a
     * valid advisory are present; leaving active is a no-op in idle. */
    CHECK_EQ_INT(app_request_active(&app, false), MKR_OK);
    CHECK_EQ_INT(app_request_active(&app, true), MKR_ERR_DENIED);
    CHECK_EQ_INT(app_mode(&app), APP_MODE_IDLE_SAFE);
    CHECK(!hal_motor_enabled());
    CHECK(hal_motor_braked());

    telemetry = app_telemetry(&app);
    CHECK_NEAR(telemetry.battery_soc_pct, 0.0f, 1.0e-6);
    CHECK_NEAR(telemetry.velocity_m_s, 0.0f, 1.0e-6);
    CHECK_EQ_INT(telemetry.gate_state, PG_STATE_SAFE_LOCKED);
    CHECK_EQ_INT(telemetry.mission_state, APP_MODE_IDLE_SAFE);
    CHECK_EQ_INT(telemetry.payload_count, MKR_CELL_COUNT);
    CHECK_EQ_INT(telemetry.fault_flags, APP_FAULT_NONE);

    /* Rewinding time is a scheduler fault, not a silent no-op. */
    CHECK_EQ_INT(app_run_cycle(&app, start + 9999u), MKR_ERR_INVALID);
    CHECK_EQ_INT(app_mode(&app), APP_MODE_FAULT);
    CHECK_EQ_INT(app_fault(&app), APP_FAULT_SCHEDULER);
    CHECK_EQ_INT(app.cycle_count, 3);
    CHECK_EQ_INT(app_request_active(&app, true), MKR_ERR_DENIED);
    CHECK_EQ_INT(app_request_active(&app, false), MKR_ERR_DENIED);
    CHECK(motor_any_fault(&app.motor));
    CHECK(!hal_motor_enabled());
    CHECK(hal_motor_braked());

    /* A late invocation is a deadline miss and latches a scheduler fault. */
    CHECK_EQ_INT(app_init(&fresh, start + 100000u), MKR_OK);
    CHECK_EQ_INT(app_run_cycle(&fresh, start + 100000u), MKR_OK);
    CHECK_EQ_INT(app_run_cycle(&fresh, start + 107000u), MKR_ERR_TIMEOUT);
    CHECK_EQ_INT(app_mode(&fresh), APP_MODE_FAULT);
    CHECK_EQ_INT(app_fault(&fresh), APP_FAULT_SCHEDULER);
    CHECK(fresh.scheduler.deadline_miss_count > 0u);
    CHECK_EQ_INT(fresh.cycle_count, 2);
}

void test_app_active_soc_and_bms(void)
{
    mkr_app_t app;
    mkr_app_t app_bms;
    mkr_app_t app_soc;
    mkr_app_t app_env;
    app_feed_t feed;
    app_feed_t bms_feed;
    app_feed_t soc_feed;
    app_feed_t env_feed;
    mkr_ipc_telemetry_t telemetry;
    uint64_t start = 2000000u;
    uint64_t now = start;
    uint32_t index = 0u;

    app_start_active(&app, &feed, start);
    CHECK_EQ_INT(app.bms.state, BMS_STATE_PRECHARGE);
    CHECK_EQ_INT(app.gate.state, PG_STATE_SAFE_LOCKED);
    CHECK(hal_motor_enabled());
    CHECK(!hal_motor_braked());
    CHECK_EQ_INT(app.motor.joint[0].enabled, 1);
    CHECK_NEAR(app.velocity_limit_m_s, 0.30f, 1.0e-6);

    /* First 20 cycles (100 ms) establish precharge, discharge and env health. */
    for (index = 1u; index <= 20u; ++index) {
        now += 5000u;
        feed_all(&app, &feed, now, 0.30f);
        CHECK_EQ_INT(app_run_at(&app, now), MKR_OK);
        if (index == 4u) {
            CHECK_EQ_INT(app.bms.state, BMS_STATE_READY);
            CHECK(app.bms.contactor_closed);
            CHECK(!app.bms.discharge_fet);
            CHECK(hal_read_pin(HAL_PIN_CONTACTOR_CLOSE));
        }
        if (index == 8u) {
            CHECK_EQ_INT(app.bms.state, BMS_STATE_DISCHARGE);
            CHECK(app.bms.discharge_fet);
            CHECK(!app.bms.charge_fet);
            CHECK(app.bms.contactor_closed);
        }
    }
    CHECK_EQ_INT(app.bms.state, BMS_STATE_DISCHARGE);
    CHECK_EQ_INT(app.bms.telemetry.soc_pct, 80);
    CHECK_EQ_INT(app.gate_inputs.bms_env_in_limits, 1);
    CHECK(app.gait_phase > 0.0f);
    CHECK(app.motor.joint[1].pwm_duty > 0.0f);
    CHECK_EQ_INT(app_task_runs(&app, APP_TASK_SAFETY), 21);
    CHECK_EQ_INT(app_task_runs(&app, APP_TASK_ENV), 2);
    CHECK_EQ_INT(app_task_runs(&app, APP_TASK_LINK), 3);
    CHECK_EQ_INT(app.fault, APP_FAULT_NONE);

    telemetry = app_telemetry(&app);
    CHECK_NEAR(telemetry.battery_soc_pct, 80.0f, 1.0e-6);
    CHECK_NEAR(telemetry.velocity_m_s, 0.30f, 1.0e-6);
    CHECK_EQ_INT(telemetry.gate_state, PG_STATE_SAFE_LOCKED);
    CHECK_EQ_INT(telemetry.mission_state, APP_MODE_ACTIVE);
    CHECK_EQ_INT(telemetry.payload_count, 8);
    CHECK_EQ_INT(telemetry.fault_flags, APP_FAULT_NONE);

    /* SoC advisory above the configured limit is clamped to config max 0.3333. */
    app_advance_active(&app, &feed, &now, 10u, 0.60f);
    CHECK_NEAR(app.velocity_limit_m_s, app.config_store.active.max_velocity_m_s, 1.0e-6);
    CHECK_NEAR(app.velocity_limit_m_s, 0.3333f, 1.0e-4);

    /* Drive the single placement gate only through app gate inputs. */
    hal_sim_set_input(HAL_PIN_ARM_SWITCH_ARMED, true);
    set_all_gate_inputs(&app, true);
    now += 5000u; /* +155 ms */
    feed_all(&app, &feed, now, 0.60f);
    CHECK_EQ_INT(app_run_at(&app, now), MKR_OK);
    CHECK_EQ_INT(app.gate.state, PG_STATE_SAFE_LOCKED);
    now += 5000u; /* +160 ms */
    feed_all(&app, &feed, now, 0.60f);
    CHECK_EQ_INT(app_run_at(&app, now), MKR_OK);
    CHECK_EQ_INT(app.gate.state, PG_STATE_ARM_REQUESTED);
    CHECK_EQ_INT(app.gate.attempt_id, 1);
    CHECK(!hal_latch_rail_powered());
    CHECK_EQ_INT(hal_active_cell_mask(), 0);
    set_all_gate_inputs(&app, false);
    now += 5000u; /* +165 ms */
    feed_all(&app, &feed, now, 0.60f);
    CHECK_EQ_INT(app_run_at(&app, now), MKR_OK);
    now += 5000u; /* +170 ms */
    feed_all(&app, &feed, now, 0.60f);
    CHECK_EQ_INT(app_run_at(&app, now), MKR_OK);
    now += 5000u; /* +175 ms */
    feed_all(&app, &feed, now, 0.60f);
    CHECK_EQ_INT(app_run_at(&app, now), MKR_OK);
    now += 5000u; /* +180 ms: gate tick */
    feed_all(&app, &feed, now, 0.60f);
    CHECK_EQ_INT(app_run_at(&app, now), MKR_OK);
    CHECK_EQ_INT(app.gate.state, PG_STATE_ARMED);
    CHECK(hal_latch_rail_powered());
    CHECK_EQ_INT(hal_active_cell_mask(), 0);
    CHECK_EQ_INT(app_request_active(&app, false), MKR_ERR_BUSY);
    CHECK_EQ_INT(app_mode(&app), APP_MODE_ACTIVE);

    /* Cancel the armed attempt: gate clears energy, then returns to safe. */
    CHECK(app_gate_inputs(&app) != NULL);
    if (app_gate_inputs(&app) != NULL) {
        app_gate_inputs(&app)->operator_cancel = true;
    }
    app_advance_active(&app, &feed, &now, 4u, 0.60f); /* +200 ms: gate tick */
    CHECK_EQ_INT(app.gate.state, PG_STATE_DENIED);
    CHECK(!hal_latch_rail_powered());
    CHECK_EQ_INT(hal_active_cell_mask(), 0);
    set_all_gate_inputs(&app, false);
    app_advance_active(&app, &feed, &now, 4u, 0.60f); /* +220 ms: gate tick */
    CHECK_EQ_INT(app.gate.state, PG_STATE_SAFE_LOCKED);
    CHECK_EQ_INT(app_request_active(&app, false), MKR_OK);
    CHECK_EQ_INT(app_mode(&app), APP_MODE_IDLE_SAFE);
    CHECK(!hal_motor_enabled());
    CHECK(hal_motor_braked());
    CHECK(app_gate_inputs(&app)->operator_cancel);
    CHECK(!app_gate_inputs(&app)->operator_arm_request);

    /* BMS telemetry loss: 300 ms timeout latches BMS and faults the MCU. */
    app_start_active(&app_bms, &bms_feed, 10000000u);
    now = 10000000u;
    app_advance_active(&app_bms, &bms_feed, &now, 8u, 0.30f);
    CHECK_EQ_INT(app_bms.bms.state, BMS_STATE_DISCHARGE);
    for (index = 0u; index < 100u; ++index) {
        mkr_status_t status = MKR_OK;
        now += 5000u;
        feed_advisory(&app_bms, &bms_feed, now, 0.30f);
        feed_heartbeat(&app_bms, &bms_feed, now);
        status = app_run_at(&app_bms, now);
        if (now == (10000000u + 360000u)) {
            CHECK_EQ_INT(status, MKR_ERR_FAULT);
            break;
        }
        CHECK_EQ_INT(status, MKR_OK);
    }
    CHECK_EQ_INT(app_bms.fault, APP_FAULT_BMS);
    CHECK_EQ_INT(app_mode(&app_bms), APP_MODE_FAULT);
    CHECK(!app_bms.bms.telemetry_valid);
    CHECK_EQ_INT(app_bms.bms.missed_frames, MKR_BMS_MISSED_FRAMES);
    CHECK_EQ_INT(app_bms.bms.state, BMS_STATE_FAULT_LATCHED);
    CHECK(app_bms.bms.fault_latched);
    CHECK(!app_bms.bms.discharge_fet);
    CHECK(!app_bms.bms.contactor_closed);
    CHECK(app_bms.gate_inputs.estop);
    CHECK(motor_any_fault(&app_bms.motor));
    CHECK(!hal_motor_enabled());

    /* SoC advisory/heartbeat loss: stale advisory faults the MCU before the
     * 300 ms heartbeat window expires; every actuator output is removed. */
    app_start_active(&app_soc, &soc_feed, 20000000u);
    now = 20000000u;
    app_advance_active(&app_soc, &soc_feed, &now, 8u, 0.30f);
    CHECK_EQ_INT(app_soc.bms.state, BMS_STATE_DISCHARGE);
    for (index = 0u; index < 100u; ++index) {
        mkr_status_t status = MKR_OK;
        now += 5000u;
        feed_bms(&app_soc, &soc_feed, now);
        status = app_run_at(&app_soc, now);
        if (now == (20000000u + 200000u)) {
            CHECK_EQ_INT(status, MKR_ERR_FAULT);
            break;
        }
        CHECK_EQ_INT(status, MKR_OK);
    }
    CHECK_EQ_INT(app_soc.fault, APP_FAULT_SOC);
    CHECK_EQ_INT(app_mode(&app_soc), APP_MODE_FAULT);
    CHECK(!ipc_advisory_valid(&app_soc.ipc));
    CHECK(app_soc.ipc.stale_events >= 1u);
    CHECK(app_soc.ipc.soc_alive);
    CHECK(app_soc.bms.telemetry_valid);
    CHECK_EQ_INT(app_soc.bms.state, BMS_STATE_DISCHARGE);
    CHECK(!hal_motor_enabled());
    CHECK(hal_motor_braked());
    CHECK(motor_any_fault(&app_soc.motor));

    /* Open bay seal while active faults the environment safety path. */
    app_start_active(&app_env, &env_feed, 30000000u);
    now = 30000000u;
    app_advance_active(&app_env, &env_feed, &now, 8u, 0.30f);
    CHECK_EQ_INT(app_env.fault, APP_FAULT_NONE);
    hal_sim_set_input(HAL_PIN_BAY_CLOSED_N, false);
    now += 5000u;
    feed_all(&app_env, &env_feed, now, 0.30f);
    CHECK_EQ_INT(app_run_at(&app_env, now), MKR_ERR_FAULT);
    CHECK_EQ_INT(app_env.fault, APP_FAULT_ENV);
    CHECK_EQ_INT(app_mode(&app_env), APP_MODE_FAULT);
    CHECK(!app_env.gate_inputs.bay_closed_seal_ok);
    CHECK(motor_any_fault(&app_env.motor));
    CHECK(!hal_motor_enabled());
}

void test_app_estop_and_tamper(void)
{
    mkr_app_t app;
    mkr_app_t app_estop;
    mkr_app_t app_tamper;
    mkr_ipc_telemetry_t telemetry;
    uint64_t start = 4000000u;
    uint64_t now = 0u;

    /* Software emergency stop latches fault and blocks active/idle transitions. */
    CHECK_EQ_INT(app_init(&app, start), MKR_OK);
    CHECK_EQ_INT(app_run_at(&app, start), MKR_OK);
    app_emergency_stop(&app);
    CHECK_EQ_INT(app_mode(&app), APP_MODE_FAULT);
    CHECK_EQ_INT(app_fault(&app), APP_FAULT_ESTOP);
    CHECK(app.gate_inputs.estop);
    CHECK(!app.gate_inputs.no_critical_fault);
    CHECK(app.gate_inputs.operator_cancel);
    CHECK(!app.gate_inputs.operator_arm_request);
    CHECK(motor_any_fault(&app.motor));
    CHECK(!hal_motor_enabled());
    CHECK(hal_motor_braked());
    CHECK_EQ_INT(app_request_active(&app, true), MKR_ERR_DENIED);
    CHECK_EQ_INT(app_request_active(&app, false), MKR_ERR_DENIED);
    CHECK_EQ_INT(app.motor.joint[0].fault_code, MOTOR_FAULT_ESTOP);
    telemetry = app_telemetry(&app);
    CHECK_EQ_INT(telemetry.fault_flags, APP_FAULT_ESTOP);
    CHECK_EQ_INT(telemetry.mission_state, APP_MODE_FAULT);

    /* Physical E-stop read by the 200 Hz safety task latches the same fault. */
    CHECK_EQ_INT(app_init(&app_estop, start + 1000000u), MKR_OK);
    CHECK_EQ_INT(app_run_at(&app_estop, start + 1000000u), MKR_OK);
    hal_sim_set_input(HAL_PIN_ESTOP_N, false);
    CHECK_EQ_INT(app_run_at(&app_estop, start + 1005000u), MKR_ERR_FAULT);
    CHECK_EQ_INT(app_estop.fault, APP_FAULT_ESTOP);
    CHECK_EQ_INT(app_mode(&app_estop), APP_MODE_FAULT);
    CHECK(app_estop.gate_inputs.estop);
    CHECK(!hal_motor_enabled());
    CHECK(hal_motor_braked());
    CHECK_EQ_INT(app_estop.gate.state, PG_STATE_SAFE_LOCKED);

    /* Physical tamper found by safety becomes a tamper fault; the gate then
     * zeroizes its keys and locks out the release path on its next tick. */
    CHECK_EQ_INT(app_init(&app_tamper, start + 2000000u), MKR_OK);
    now = start + 2000000u;
    CHECK_EQ_INT(app_run_at(&app_tamper, now), MKR_OK);
    hal_sim_set_input(HAL_PIN_TAMPER_N, false);
    now += 5000u;
    CHECK_EQ_INT(app_run_at(&app_tamper, now), MKR_ERR_FAULT);
    CHECK_EQ_INT(app_tamper.fault, APP_FAULT_TAMPER);
    CHECK_EQ_INT(app_mode(&app_tamper), APP_MODE_FAULT);
    CHECK(app_tamper.gate_inputs.tamper_detected);
    CHECK(!app_tamper.gate_inputs.tamper_clear);
    CHECK_EQ_INT(app_tamper.gate.state, PG_STATE_SAFE_LOCKED);
    CHECK(motor_any_fault(&app_tamper.motor));
    now += 5000u;
    CHECK_EQ_INT(app_run_at(&app_tamper, now), MKR_ERR_FAULT);
    now += 5000u;
    CHECK_EQ_INT(app_run_at(&app_tamper, now), MKR_ERR_FAULT);
    now += 5000u; /* +20 ms: placement gate task runs */
    CHECK_EQ_INT(app_run_at(&app_tamper, now), MKR_ERR_FAULT);
    CHECK_EQ_INT(app_tamper.gate.state, PG_STATE_FAULT_LOCKED);
    CHECK_EQ_INT(app_tamper.gate.last_fault_reason, PG_FAULT_TAMPER);
    CHECK(app_tamper.gate.keys_zeroized);
    CHECK(!hal_latch_rail_powered());
    CHECK_EQ_INT(hal_active_cell_mask(), 0);
    CHECK_EQ_INT(app_tamper.fault, APP_FAULT_TAMPER);
    CHECK(log_verify(&app_tamper.log));
    telemetry = app_telemetry(&app_tamper);
    CHECK_EQ_INT(telemetry.gate_state, PG_STATE_FAULT_LOCKED);
    CHECK_EQ_INT(telemetry.fault_flags, APP_FAULT_TAMPER);
    CHECK_EQ_INT(telemetry.payload_count, MKR_CELL_COUNT);
}

void test_app_watchdog_fault(void)
{
    mkr_app_t app;
    mkr_app_t app_deadline;
    uint64_t start = 5000000u;

    /* Missing the 20 ms watchdog service window faults before any task kick. */
    CHECK_EQ_INT(app_init(&app, start), MKR_OK);
    CHECK_EQ_INT(app_run_at(&app, start), MKR_OK);
    CHECK_EQ_INT(app_run_at(&app, start + 25000u), MKR_ERR_TIMEOUT);
    CHECK_EQ_INT(app_mode(&app), APP_MODE_FAULT);
    CHECK_EQ_INT(app_fault(&app), APP_FAULT_WATCHDOG);
    CHECK(app.watchdog.rejected_service_count >= 1u);
    CHECK(app.scheduler.deadline_miss_count > 0u);
    CHECK(motor_any_fault(&app.motor));
    CHECK(!hal_motor_enabled());
    CHECK(hal_motor_braked());
    CHECK(app.gate_inputs.estop);
    CHECK(!app.gate_inputs.no_critical_fault);
    CHECK_EQ_INT(app.cycle_count, 2);
    CHECK_EQ_INT(app_request_active(&app, true), MKR_ERR_DENIED);
    CHECK_EQ_INT(app_mode(&app), APP_MODE_FAULT);

    /* A scheduler deadline miss within the watchdog window faults the scheduler. */
    CHECK_EQ_INT(app_init(&app_deadline, start + 1000000u), MKR_OK);
    CHECK_EQ_INT(app_run_at(&app_deadline, start + 1000000u), MKR_OK);
    CHECK_EQ_INT(app_run_at(&app_deadline, start + 1007000u), MKR_ERR_TIMEOUT);
    CHECK_EQ_INT(app_deadline.fault, APP_FAULT_SCHEDULER);
    CHECK_EQ_INT(app_mode(&app_deadline), APP_MODE_FAULT);
    CHECK(app_deadline.scheduler.deadline_miss_count > 0u);
    CHECK(app_deadline.watchdog.rejected_service_count >= 1u);
    CHECK(motor_any_fault(&app_deadline.motor));
    CHECK_EQ_INT(app_deadline.cycle_count, 2);
}

void test_app_bay_seal_recovers(void)
{
    mkr_app_t app;
    uint64_t now = 6000000u;

    CHECK_EQ_INT(app_init(&app, now), MKR_OK);
    CHECK_EQ_INT(app_run_cycle(&app, now), MKR_OK);
    CHECK_EQ_INT(app_mode(&app), APP_MODE_IDLE_SAFE);
    CHECK(app.gate_inputs.bay_closed_seal_ok);

    hal_sim_set_input(HAL_PIN_BAY_CLOSED_N, false);
    now += 5000u;
    CHECK_EQ_INT(app_run_cycle(&app, now), MKR_OK);
    CHECK(!app.gate_inputs.bay_closed_seal_ok);
    CHECK_EQ_INT(app.fault, APP_FAULT_NONE);

    /* Closing the bay restores the seal input; it must not stay latched false
     * until reboot. */
    hal_sim_set_input(HAL_PIN_BAY_CLOSED_N, true);
    now += 5000u;
    CHECK_EQ_INT(app_run_cycle(&app, now), MKR_OK);
    CHECK(app.gate_inputs.bay_closed_seal_ok);
    CHECK_EQ_INT(app.fault, APP_FAULT_NONE);
}
