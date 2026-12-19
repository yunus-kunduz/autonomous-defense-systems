/* SPDX-License-Identifier: MIT */
#include "mkr_motor.h"

#include <math.h>
#include <string.h>

#include "mkr_gait.h"
#include "mkr_hal.h"

typedef struct {
    float min_deg;
    float max_deg;
} motor_joint_limit_t;

/* Per-joint-type travel limits from the P3 mechanical baseline
 * (03-mechanical-design-and-manufacturing/data/design_parameters.json,
 * joint_limits_deg): yaw +/-45, femur -20..100, tibia -160..-30. The joint
 * index inside a leg follows MKR_JOINT_YAW/FEMUR/TIBIA. */
static const motor_joint_limit_t k_joint_limits[MKR_JOINTS_PER_LEG] = {
    {-45.0f, 45.0f},
    {-20.0f, 100.0f},
    {-160.0f, -30.0f},
};

/* Generic fallback for a future joint type without a table entry; the
 * P3-verified per-type table above is always preferred. */
static const motor_joint_limit_t k_joint_limit_fallback = {-160.0f, 160.0f};

static void apply_joint_limits(mkr_motor_joint_t *joint, uint8_t joint_index)
{
    uint8_t kind = (uint8_t)(joint_index % (uint8_t)MKR_JOINTS_PER_LEG);

    if (kind < (uint8_t)MKR_ARRAY_LEN(k_joint_limits)) {
        joint->min_position_deg = k_joint_limits[kind].min_deg;
        joint->max_position_deg = k_joint_limits[kind].max_deg;
    } else {
        joint->min_position_deg = k_joint_limit_fallback.min_deg;
        joint->max_position_deg = k_joint_limit_fallback.max_deg;
    }
}

static bool joint_index_valid(uint8_t joint)
{
    return joint < (uint8_t)MKR_JOINT_COUNT;
}

static void set_fault(mkr_motor_t *motor, mkr_motor_joint_t *joint, mkr_motor_fault_t code)
{
    if (!joint->fault) {
        joint->fault = true;
        joint->fault_code = code;
        joint->pwm_duty = 0.0f;
        motor->fault_count += 1u;
    }
    joint->enabled = false;
    joint->braked = true;
    hal_motor_set_enabled(false);
    hal_motor_set_brake(true);
}

void motor_default_config(mkr_motor_config_t *config)
{
    if (config == NULL) {
        return;
    }
    (void)memset(config, 0, sizeof(*config));
    config->kp = 0.035f;
    config->kd = 0.004f;
    config->max_current_a = 2.0f;
    config->derate_temp_c = 65.0f;
    config->max_temp_c = 75.0f;
    config->max_velocity_dps = 300.0f;
    config->max_pwm_slew_per_s = 5.0f;
}

mkr_status_t motor_init(mkr_motor_t *motor, const mkr_motor_config_t *config)
{
    uint8_t index = 0u;

    if ((motor == NULL) || (config == NULL)) {
        return MKR_ERR_INVALID;
    }
    if ((config->kp <= 0.0f) || (config->kd < 0.0f) || (config->max_current_a <= 0.0f) ||
        (config->max_velocity_dps <= 0.0f) || (config->max_pwm_slew_per_s <= 0.0f) ||
        (config->derate_temp_c >= config->max_temp_c)) {
        return MKR_ERR_INVALID;
    }
    (void)memset(motor, 0, sizeof(*motor));
    for (index = 0u; index < (uint8_t)MKR_JOINT_COUNT; ++index) {
        mkr_motor_joint_t *joint = &motor->joint[index];
        joint->kp = config->kp;
        joint->kd = config->kd;
        joint->max_current_a = config->max_current_a;
        joint->current_limit_a = config->max_current_a;
        joint->derate_temp_c = config->derate_temp_c;
        joint->max_temp_c = config->max_temp_c;
        joint->max_velocity_dps = config->max_velocity_dps;
        joint->max_pwm_slew_per_s = config->max_pwm_slew_per_s;
        apply_joint_limits(joint, index);
        joint->enabled = false;
        joint->braked = true;
        joint->fault_code = MOTOR_FAULT_NONE;
    }
    motor->initialized = true;
    hal_motor_set_enabled(false);
    hal_motor_set_brake(true);
    return MKR_OK;
}

mkr_status_t motor_set_target(mkr_motor_t *motor, uint8_t joint_index, float target_deg)
{
    mkr_motor_joint_t *joint = NULL;

    if ((motor == NULL) || !motor->initialized || !joint_index_valid(joint_index)) {
        return MKR_ERR_INVALID;
    }
    joint = &motor->joint[joint_index];
    if (joint->fault) {
        return MKR_ERR_FAULT;
    }
    if ((target_deg < joint->min_position_deg) || (target_deg > joint->max_position_deg) ||
        !isfinite(target_deg)) {
        return MKR_ERR_RANGE;
    }
    joint->target_deg = target_deg;
    return MKR_OK;
}

void motor_update_feedback(mkr_motor_t *motor, uint8_t joint_index, float position_deg,
                           float velocity_dps, float current_a, float temperature_c)
{
    mkr_motor_joint_t *joint = NULL;

    if ((motor == NULL) || !motor->initialized || !joint_index_valid(joint_index)) {
        return;
    }
    joint = &motor->joint[joint_index];
    if (!isfinite(position_deg) || !isfinite(velocity_dps) || !isfinite(current_a) ||
        !isfinite(temperature_c)) {
        set_fault(motor, joint, MOTOR_FAULT_LIMIT);
        return;
    }
    joint->position_deg = position_deg;
    joint->velocity_dps = velocity_dps;
    joint->current_a = current_a;
    joint->temperature_c = temperature_c;
    joint->derated = temperature_c >= joint->derate_temp_c;
    if (joint->derated) {
        joint->current_limit_a = joint->max_current_a * 0.5f;
    } else {
        joint->current_limit_a = joint->max_current_a;
    }
    if (mkr_absf(current_a) > joint->max_current_a) {
        set_fault(motor, joint, MOTOR_FAULT_OVERCURRENT);
    } else if (temperature_c > joint->max_temp_c) {
        set_fault(motor, joint, MOTOR_FAULT_OVERTEMP);
    } else if (mkr_absf(velocity_dps) > joint->max_velocity_dps) {
        set_fault(motor, joint, MOTOR_FAULT_OVERVELOCITY);
    }
}

mkr_status_t motor_step(mkr_motor_t *motor, float dt_s)
{
    uint8_t index = 0u;
    bool any_fault = false;

    if ((motor == NULL) || !motor->initialized || !isfinite(dt_s) || (dt_s <= 0.0f)) {
        return MKR_ERR_INVALID;
    }
    for (index = 0u; index < (uint8_t)MKR_JOINT_COUNT; ++index) {
        mkr_motor_joint_t *joint = &motor->joint[index];
        float error = 0.0f;
        float desired_current = 0.0f;
        float desired_duty = 0.0f;
        float max_delta = 0.0f;

        if (joint->fault) {
            any_fault = true;
            joint->pwm_duty = 0.0f;
            hal_motor_set_pwm(index, 0.0f);
            continue;
        }
        if (!joint->enabled || joint->braked) {
            joint->pwm_duty = 0.0f;
            hal_motor_set_pwm(index, 0.0f);
            continue;
        }
        error = joint->target_deg - joint->position_deg;
        desired_current = (joint->kp * error) - (joint->kd * joint->velocity_dps);
        desired_current = mkr_clampf(desired_current, -joint->current_limit_a,
                                     joint->current_limit_a);
        desired_duty = desired_current / joint->max_current_a;
        desired_duty = mkr_clampf(desired_duty, -1.0f, 1.0f);
        max_delta = joint->max_pwm_slew_per_s * dt_s;
        joint->pwm_duty += mkr_clampf(desired_duty - joint->pwm_duty, -max_delta, max_delta);
        joint->pwm_duty = mkr_clampf(joint->pwm_duty, -1.0f, 1.0f);
        /* Keep the sign: the HAL contract is signed [-1, 1] so a reverse
         * command is not turned into positive feedback. */
        hal_motor_set_pwm(index, joint->pwm_duty);
    }
    return any_fault ? MKR_ERR_FAULT : MKR_OK;
}

void motor_enable(mkr_motor_t *motor, bool enable)
{
    uint8_t index = 0u;

    if ((motor == NULL) || !motor->initialized) {
        return;
    }
    if (enable && motor_any_fault(motor)) {
        enable = false;
    }
    for (index = 0u; index < (uint8_t)MKR_JOINT_COUNT; ++index) {
        mkr_motor_joint_t *joint = &motor->joint[index];
        joint->enabled = enable && !joint->fault;
        joint->braked = !joint->enabled;
    }
    hal_motor_set_enabled(enable);
    hal_motor_set_brake(!enable);
}

void motor_emergency_stop(mkr_motor_t *motor)
{
    uint8_t index = 0u;

    if (motor == NULL) {
        return;
    }
    for (index = 0u; index < (uint8_t)MKR_JOINT_COUNT; ++index) {
        mkr_motor_joint_t *joint = &motor->joint[index];
        set_fault(motor, joint, MOTOR_FAULT_ESTOP);
        hal_motor_set_pwm(index, 0.0f);
    }
    hal_motor_set_enabled(false);
    hal_motor_set_brake(true);
}

mkr_status_t motor_clear_faults(mkr_motor_t *motor, bool service_reset)
{
    uint8_t index = 0u;

    if ((motor == NULL) || !motor->initialized) {
        return MKR_ERR_INVALID;
    }
    if (!service_reset) {
        return MKR_ERR_AUTH;
    }
    for (index = 0u; index < (uint8_t)MKR_JOINT_COUNT; ++index) {
        mkr_motor_joint_t *joint = &motor->joint[index];
        joint->fault = false;
        joint->fault_code = MOTOR_FAULT_NONE;
        joint->enabled = false;
        joint->braked = true;
        joint->pwm_duty = 0.0f;
        joint->current_limit_a = joint->max_current_a;
    }
    hal_motor_set_enabled(false);
    hal_motor_set_brake(true);
    return MKR_OK;
}

bool motor_any_fault(const mkr_motor_t *motor)
{
    uint8_t index = 0u;

    if (motor == NULL) {
        return true;
    }
    for (index = 0u; index < (uint8_t)MKR_JOINT_COUNT; ++index) {
        if (motor->joint[index].fault) {
            return true;
        }
    }
    return false;
}
