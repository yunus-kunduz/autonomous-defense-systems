/* SPDX-License-Identifier: MIT */
#include "mkr_app.h"

#include <string.h>

#include "mkr_hal.h"

static void app_log(mkr_app_t *app, mkr_log_code_t code, mkr_log_severity_t severity,
                    uint32_t detail_a, uint32_t detail_b)
{
    (void)log_append(&app->log, code, severity, detail_a, detail_b, app->now_us);
}

static void app_latch_fault(mkr_app_t *app, mkr_app_fault_t reason)
{
    bool first_fault = (app->fault == APP_FAULT_NONE);

    if (first_fault) {
        app->fault = reason;
    } else if (app->fault != reason) {
        return;
    }
    app->mode = APP_MODE_FAULT;
    app->gate_inputs.estop = true;
    app->gate_inputs.no_critical_fault = false;
    app->gate_inputs.operator_arm_request = false;
    app->gate_inputs.operator_cancel = true;
    if ((reason == APP_FAULT_TAMPER) || (app->fault == APP_FAULT_TAMPER)) {
        app->gate_inputs.tamper_detected = true;
        app->gate_inputs.tamper_clear = false;
    }
    if (app->motor.initialized) {
        motor_emergency_stop(&app->motor);
    }
    hal_motor_set_enabled(false);
    hal_motor_set_brake(true);
    if (first_fault) {
        app_log(app, MKR_LOG_FAULT, MKR_LOG_SEVERITY_CRITICAL, (uint32_t)reason,
                (uint32_t)app->mode);
    }
}

static void app_task_safety(void *context)
{
    mkr_app_t *app = (mkr_app_t *)context;
    bool estop_n = false;
    bool tamper_n = false;
    bool bay_n = false;

    if ((app == NULL) || !app->initialized) {
        return;
    }
    estop_n = hal_read_pin(HAL_PIN_ESTOP_N);
    tamper_n = hal_read_pin(HAL_PIN_TAMPER_N);
    bay_n = hal_read_pin(HAL_PIN_BAY_CLOSED_N);
    app->gate_inputs.estop = app->gate_inputs.estop || !estop_n;
    app->gate_inputs.tamper_clear = app->gate_inputs.tamper_clear && tamper_n;
    app->gate_inputs.tamper_detected = app->gate_inputs.tamper_detected || !tamper_n;
    /* Live pin each cycle: a closed bay must restore the seal input instead of
     * latching false until reboot. */
    app->gate_inputs.bay_closed_seal_ok = bay_n;

    if (app->mode != APP_MODE_FAULT) {
        if (app->gate_inputs.estop) {
            app_latch_fault(app, APP_FAULT_ESTOP);
        } else if (app->gate_inputs.tamper_detected) {
            app_latch_fault(app, APP_FAULT_TAMPER);
        } else if (!app->gate_inputs.bay_closed_seal_ok && (app->mode == APP_MODE_ACTIVE)) {
            app_latch_fault(app, APP_FAULT_ENV);
        } else if (wd_expired(&app->watchdog)) {
            app_latch_fault(app, APP_FAULT_WATCHDOG);
        } else if (motor_any_fault(&app->motor)) {
            app_latch_fault(app, APP_FAULT_MOTOR);
        } else if (app->gate.state == PG_STATE_FAULT_LOCKED) {
            app_latch_fault(app, APP_FAULT_GATE);
        }
    }
}

static void app_task_gait(void *context)
{
    mkr_app_t *app = (mkr_app_t *)context;
    mkr_gait_frame_t frame;
    size_t leg = 0u;
    size_t joint = 0u;

    if ((app == NULL) || !app->initialized || (app->mode != APP_MODE_ACTIVE)) {
        return;
    }
    {
        float nominal_speed = 0.0f;
        float speed_scale = 0.0f;

        if (app->gait.config.period_s > 0.0f) {
            nominal_speed = (app->gait.config.stride_mm / 1000.0f) /
                            (app->gait.config.period_s * 0.5f);
        }
        if (nominal_speed > 0.0f) {
            speed_scale = mkr_clampf(app->velocity_limit_m_s / nominal_speed, 0.0f, 1.0f);
        }
        app->gait_phase += (0.005f * speed_scale) / app->gait.config.period_s;
        if (app->gait_phase >= 1.0f) {
            app->gait_phase -= 1.0f;
        }
    }
    if (gait_plan_frame(&app->gait, app->gait_phase, &frame) != MKR_OK) {
        app_latch_fault(app, APP_FAULT_GAIT);
        return;
    }
    if (!frame.stable) {
        app_latch_fault(app, APP_FAULT_GAIT);
        return;
    }
    for (leg = 0u; leg < (size_t)MKR_LEG_COUNT; ++leg) {
        for (joint = 0u; joint < (size_t)MKR_JOINTS_PER_LEG; ++joint) {
            uint8_t index = (uint8_t)((leg * (size_t)MKR_JOINTS_PER_LEG) + joint);
            mkr_joint_target_t target = frame.joint[leg][joint];
            float angle = 0.0f;
            if (joint == (size_t)MKR_JOINT_YAW) {
                angle = target.yaw_deg;
            } else if (joint == (size_t)MKR_JOINT_FEMUR) {
                angle = target.femur_deg;
            } else {
                angle = target.tibia_deg;
            }
            if (motor_set_target(&app->motor, index, angle) != MKR_OK) {
                app_latch_fault(app, APP_FAULT_GAIT);
                return;
            }
        }
    }
}

static void app_task_motor(void *context)
{
    mkr_app_t *app = (mkr_app_t *)context;
    mkr_status_t status = MKR_OK;

    if ((app == NULL) || !app->initialized) {
        return;
    }
    status = motor_step(&app->motor, 0.005f);
    if ((status != MKR_OK) && (app->mode == APP_MODE_ACTIVE)) {
        app_latch_fault(app, APP_FAULT_MOTOR);
    }
}

static void app_task_gate(void *context)
{
    mkr_app_t *app = (mkr_app_t *)context;
    mkr_pg_inputs_t inputs;
    mkr_status_t status = MKR_OK;

    if ((app == NULL) || !app->initialized) {
        return;
    }
    inputs = app->gate_inputs;
    if (app->mode == APP_MODE_ACTIVE) {
        inputs.no_critical_fault =
            inputs.no_critical_fault && (app->fault == APP_FAULT_NONE) && !motor_any_fault(&app->motor);
    } else {
        inputs.no_critical_fault = false;
        inputs.operator_arm_request = false;
        inputs.operator_cancel = true;
    }
    status = pg_step(&app->gate, &inputs, app->now_us);
    if ((status == MKR_ERR_FAULT) && (app->fault == APP_FAULT_NONE)) {
        app_latch_fault(app, APP_FAULT_GATE);
    }
}

static void app_task_supervisor(void *context)
{
    mkr_app_t *app = (mkr_app_t *)context;

    if ((app == NULL) || !app->initialized) {
        return;
    }
    ipc_supervise(&app->ipc, app->now_us);
    bms_step(&app->bms, app->now_us, 22.2f, app->mode == APP_MODE_ACTIVE);
    if (app->mode == APP_MODE_ACTIVE) {
        if (!ipc_soc_alive(&app->ipc)) {
            app_latch_fault(app, APP_FAULT_SOC);
        } else if (!bms_health_ok(&app->bms)) {
            app_latch_fault(app, APP_FAULT_BMS);
        }
    }
}

static void app_task_env(void *context)
{
    mkr_app_t *app = (mkr_app_t *)context;
    bool env_ok = false;

    if ((app == NULL) || !app->initialized) {
        return;
    }
    env_ok = app->bms.telemetry_valid &&
             (app->bms.telemetry.cell_temp_c >= MKR_BMS_DISCHARGE_MIN_C) &&
             (app->bms.telemetry.cell_temp_c <= MKR_BMS_DISCHARGE_CUTOFF_C);
    app->gate_inputs.bms_env_in_limits = env_ok;
    if ((app->mode == APP_MODE_ACTIVE) && !env_ok) {
        app_latch_fault(app, APP_FAULT_BMS);
    } else if ((app->mode == APP_MODE_ACTIVE) &&
               (app->bms.telemetry.soc_pct < MKR_BMS_SAFE_STOP_SOC_PCT)) {
        app_latch_fault(app, APP_FAULT_BMS);
    }
}

static void app_task_link(void *context)
{
    mkr_app_t *app = (mkr_app_t *)context;
    const mkr_ipc_advisory_t *advisory = NULL;

    if ((app == NULL) || !app->initialized) {
        return;
    }
    advisory = ipc_advisory(&app->ipc);
    if (advisory == NULL) {
        app->velocity_limit_m_s = 0.0f;
        if (app->mode == APP_MODE_ACTIVE) {
            app_latch_fault(app, APP_FAULT_SOC);
        }
    } else {
        const mkr_config_image_t *active = config_store_active(&app->config_store);
        float upper_limit = 0.6f;

        if ((active != NULL) && (active->max_velocity_m_s < upper_limit)) {
            upper_limit = active->max_velocity_m_s;
        }
        if (active == NULL) {
            upper_limit = 0.0f;
        }
        app->velocity_limit_m_s =
            mkr_clampf(advisory->velocity_limit_m_s, 0.0f, upper_limit);
    }
}

static void app_task_watchdog(void *context)
{
    mkr_app_t *app = (mkr_app_t *)context;
    bool safety_ok = false;
    mkr_status_t status = MKR_OK;

    if ((app == NULL) || !app->initialized) {
        return;
    }
    safety_ok = (app->mode != APP_MODE_FAULT) && (app->mode != APP_MODE_SAFE_STOP) &&
                sched_all_deadlines_met(&app->scheduler) && !motor_any_fault(&app->motor) &&
                (app->gate.state != PG_STATE_FAULT_LOCKED);
    status = wd_service(&app->watchdog, safety_ok);
    if (status != MKR_OK) {
        if (!sched_all_deadlines_met(&app->scheduler)) {
            app_latch_fault(app, APP_FAULT_SCHEDULER);
        } else if (app->mode != APP_MODE_SAFE_STOP) {
            app_latch_fault(app, APP_FAULT_WATCHDOG);
        }
    }
}

static void task_configure(mkr_task_t *task, const char *name, uint32_t rate_hz,
                           uint32_t budget_us, mkr_task_fn_t fn, mkr_app_t *app,
                           bool safety_relevant)
{
    (void)memset(task, 0, sizeof(*task));
    task->name = name;
    task->rate_hz = rate_hz;
    task->period_us = 1000000u / rate_hz;
    task->budget_us = budget_us;
    task->fn = fn;
    task->context = app;
    task->safety_relevant = safety_relevant;
}

mkr_status_t app_init(mkr_app_t *app, uint64_t start_us)
{
    mkr_gait_config_t gait_config;
    mkr_motor_config_t motor_config;
    mkr_config_image_t config_image;
    mkr_status_t status = MKR_OK;

    if (app == NULL) {
        return MKR_ERR_INVALID;
    }
    (void)memset(app, 0, sizeof(*app));
    hal_init();
    hal_advance_us(start_us);
    app->now_us = start_us;
    log_init(&app->log);
    app->gate_inputs.tamper_clear = true;
    app->gate_inputs.bay_closed_seal_ok = true;
    app->gate_inputs.inputs_fresh = false;
    app->mode = APP_MODE_BOOT;
    app->fault = APP_FAULT_NONE;
    app_log(app, MKR_LOG_BOOT, MKR_LOG_SEVERITY_INFO, 1u, 0u);

    status = config_store_init(&app->config_store);
    if (status == MKR_OK) {
        config_store_defaults(&config_image);
        config_image.payload_manifest_crc32 = 0x50415931u;
        config_image.site_list_crc32 = 0x51E7E001u;
        config_image.geofence_crc32 = 0x6E0F0011u;
        config_image.calibration_crc32 = 0xCA11B001u;
        status = config_store_seal(&config_image);
    }
    if (status == MKR_OK) {
        status = config_store_load(&app->config_store, &config_image);
    }
    if (status == MKR_OK) {
        status = config_store_commit(&app->config_store);
    }
    if (status != MKR_OK) {
        app->mode = APP_MODE_FAULT;
        app->fault = APP_FAULT_CONFIG;
        app_log(app, MKR_LOG_CONFIG, MKR_LOG_SEVERITY_CRITICAL, (uint32_t)status, 0u);
        return status;
    }
    app_log(app, MKR_LOG_CONFIG, MKR_LOG_SEVERITY_INFO,
            app->config_store.active.config_version,
            app->config_store.active.payload_manifest_crc32);

    status = bms_init(&app->bms);
    if (status == MKR_OK) {
        gait_default_config(&gait_config);
        status = gait_init(&app->gait, &gait_config);
    }
    if (status == MKR_OK) {
        ipc_init(&app->ipc, start_us);
        motor_default_config(&motor_config);
        status = motor_init(&app->motor, &motor_config);
    }
    if (status == MKR_OK) {
        pg_init(&app->gate, &app->log, start_us);
        status = wd_init(&app->watchdog, MKR_WATCHDOG_TIMEOUT_MS);
    }
    if (status != MKR_OK) {
        app->mode = APP_MODE_FAULT;
        app->fault = APP_FAULT_CONFIG;
        return status;
    }

    task_configure(&app->tasks[APP_TASK_SAFETY], "safety", MKR_TASK_SAFETY_RATE_HZ,
                   MKR_TASK_SAFETY_BUDGET_US, app_task_safety, app, true);
    task_configure(&app->tasks[APP_TASK_GAIT], "gait", MKR_TASK_GAIT_RATE_HZ,
                   MKR_TASK_GAIT_BUDGET_US, app_task_gait, app, true);
    task_configure(&app->tasks[APP_TASK_MOTOR], "motor", MKR_TASK_MOTOR_RATE_HZ,
                   MKR_TASK_MOTOR_BUDGET_US, app_task_motor, app, true);
    task_configure(&app->tasks[APP_TASK_GATE], "placement_gate", MKR_TASK_GATE_RATE_HZ,
                   MKR_TASK_GATE_BUDGET_US, app_task_gate, app, true);
    task_configure(&app->tasks[APP_TASK_SUPERVISOR], "supervisor", MKR_TASK_SUPERVISOR_RATE_HZ,
                   MKR_TASK_SUPERVISOR_BUDGET_US, app_task_supervisor, app, true);
    task_configure(&app->tasks[APP_TASK_ENV], "env_bms", MKR_TASK_ENV_RATE_HZ,
                   MKR_TASK_ENV_BUDGET_US, app_task_env, app, true);
    task_configure(&app->tasks[APP_TASK_LINK], "link", MKR_TASK_LINK_RATE_HZ,
                   MKR_TASK_LINK_BUDGET_US, app_task_link, app, false);
    task_configure(&app->tasks[APP_TASK_WATCHDOG], "watchdog", MKR_TASK_WATCHDOG_RATE_HZ,
                   MKR_TASK_WATCHDOG_BUDGET_US, app_task_watchdog, app, true);
    status = sched_init(&app->scheduler, app->tasks, (size_t)MKR_APP_TASK_COUNT, start_us);
    if (status != MKR_OK) {
        app->mode = APP_MODE_FAULT;
        app->fault = APP_FAULT_SCHEDULER;
        return status;
    }
    app->initialized = true;
    app->mode = APP_MODE_IDLE_SAFE;
    return MKR_OK;
}

mkr_status_t app_run_cycle(mkr_app_t *app, uint64_t now_us)
{
    mkr_status_t status = MKR_OK;

    if ((app == NULL) || !app->initialized) {
        return MKR_ERR_INVALID;
    }
    if (now_us < app->now_us) {
        app_latch_fault(app, APP_FAULT_SCHEDULER);
        return MKR_ERR_INVALID;
    }
    app->now_us = now_us;
    status = sched_run_cycle(&app->scheduler, now_us);
    if (status != MKR_OK) {
        app_latch_fault(app, APP_FAULT_SCHEDULER);
    }
    app->cycle_count += 1u;
    if ((app->fault != APP_FAULT_NONE) && (status == MKR_OK)) {
        return MKR_ERR_FAULT;
    }
    return status;
}

mkr_status_t app_request_active(mkr_app_t *app, bool request)
{
    if ((app == NULL) || !app->initialized) {
        return MKR_ERR_INVALID;
    }
    if (request) {
        if (app->mode == APP_MODE_ACTIVE) {
            return MKR_OK;
        }
        if (app->mode != APP_MODE_IDLE_SAFE) {
            return MKR_ERR_DENIED;
        }
        if (!config_store_active_valid(&app->config_store) || motor_any_fault(&app->motor) ||
            !bms_arming_permitted(&app->bms) || !ipc_soc_alive(&app->ipc) ||
            !ipc_advisory_valid(&app->ipc) || !hal_read_pin(HAL_PIN_ESTOP_N) ||
            !hal_read_pin(HAL_PIN_TAMPER_N) || !hal_read_pin(HAL_PIN_BAY_CLOSED_N) ||
            (app->gate.state != PG_STATE_SAFE_LOCKED)) {
            return MKR_ERR_DENIED;
        }
        if (bms_request_discharge(&app->bms, app->now_us) != MKR_OK) {
            return MKR_ERR_DENIED;
        }
        {
            const mkr_ipc_advisory_t *advisory = ipc_advisory(&app->ipc);
            if (advisory == NULL) {
                return MKR_ERR_DENIED;
            }
            app->velocity_limit_m_s = advisory->velocity_limit_m_s;
        }
        app->mode = APP_MODE_ACTIVE;
        app->gait_phase = 0.0f;
        app->gate_inputs.operator_cancel = false;
        app->gate_inputs.no_critical_fault = true;
        motor_enable(&app->motor, true);
        return MKR_OK;
    }
    if (app->mode == APP_MODE_IDLE_SAFE) {
        return MKR_OK;
    }
    if (app->mode != APP_MODE_ACTIVE) {
        return MKR_ERR_DENIED;
    }
    if (app->gate.state != PG_STATE_SAFE_LOCKED) {
        return MKR_ERR_BUSY;
    }
    app->mode = APP_MODE_IDLE_SAFE;
    app->gate_inputs.operator_cancel = true;
    app->gate_inputs.operator_arm_request = false;
    motor_enable(&app->motor, false);
    return MKR_OK;
}

void app_emergency_stop(mkr_app_t *app)
{
    if ((app == NULL) || !app->initialized) {
        return;
    }
    app->gate_inputs.estop = true;
    app_latch_fault(app, APP_FAULT_ESTOP);
}

mkr_app_mode_t app_mode(const mkr_app_t *app)
{
    return (app == NULL) ? APP_MODE_FAULT : app->mode;
}

mkr_app_fault_t app_fault(const mkr_app_t *app)
{
    return (app == NULL) ? APP_FAULT_CONFIG : app->fault;
}

mkr_pg_inputs_t *app_gate_inputs(mkr_app_t *app)
{
    return (app == NULL) ? NULL : &app->gate_inputs;
}

const mkr_pg_inputs_t *app_gate_inputs_const(const mkr_app_t *app)
{
    return (app == NULL) ? NULL : &app->gate_inputs;
}

mkr_ipc_telemetry_t app_telemetry(const mkr_app_t *app)
{
    mkr_ipc_telemetry_t telemetry;
    uint8_t index = 0u;
    uint8_t count = 0u;

    (void)memset(&telemetry, 0, sizeof(telemetry));
    if (app == NULL) {
        return telemetry;
    }
    if (app->bms.telemetry_valid) {
        telemetry.battery_soc_pct = app->bms.telemetry.soc_pct;
    }
    telemetry.velocity_m_s = app->velocity_limit_m_s;
    telemetry.gate_state = (uint8_t)app->gate.state;
    telemetry.mission_state = (uint8_t)app->mode;
    telemetry.fault_flags = (uint8_t)app->fault;
    for (index = 0u; index < (uint8_t)MKR_CELL_COUNT; ++index) {
        if (!pg_latched_out(&app->gate, index)) {
            count += 1u;
        }
    }
    telemetry.payload_count = count;
    return telemetry;
}

uint32_t app_task_runs(const mkr_app_t *app, mkr_app_task_id_t task)
{
    if ((app == NULL) || ((unsigned)task >= (unsigned)MKR_APP_TASK_COUNT)) {
        return 0u;
    }
    return app->tasks[(size_t)task].run_count;
}
