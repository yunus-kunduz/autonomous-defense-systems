/* SPDX-License-Identifier: MIT
 * 18-joint motor control with position, velocity, current and temperature limits.
 */
#ifndef MKR_MOTOR_H
#define MKR_MOTOR_H

#include <stdbool.h>
#include <stdint.h>

#include "mkr_config.h"
#include "mkr_types.h"

typedef enum {
    MOTOR_FAULT_NONE = 0,
    MOTOR_FAULT_OVERCURRENT,
    MOTOR_FAULT_OVERTEMP,
    MOTOR_FAULT_OVERVELOCITY,
    MOTOR_FAULT_ESTOP,
    MOTOR_FAULT_LIMIT
} mkr_motor_fault_t;

typedef struct {
    float kp;
    float kd;
    float max_current_a;
    float derate_temp_c;
    float max_temp_c;
    float max_velocity_dps;
    float max_pwm_slew_per_s;
} mkr_motor_config_t;

typedef struct {
    float position_deg;
    float velocity_dps;
    float current_a;
    float temperature_c;
    float target_deg;
    float pwm_duty;
    float current_limit_a;
    float kp;
    float kd;
    float max_current_a;
    float derate_temp_c;
    float max_temp_c;
    float max_velocity_dps;
    float max_pwm_slew_per_s;
    float min_position_deg;
    float max_position_deg;
    bool enabled;
    bool braked;
    bool derated;
    bool fault;
    mkr_motor_fault_t fault_code;
} mkr_motor_joint_t;

typedef struct {
    mkr_motor_joint_t joint[MKR_JOINT_COUNT];
    bool initialized;
    uint32_t fault_count;
} mkr_motor_t;

void motor_default_config(mkr_motor_config_t *config);
mkr_status_t motor_init(mkr_motor_t *motor, const mkr_motor_config_t *config);
mkr_status_t motor_set_target(mkr_motor_t *motor, uint8_t joint, float target_deg);
void motor_update_feedback(mkr_motor_t *motor, uint8_t joint, float position_deg,
                           float velocity_dps, float current_a, float temperature_c);
mkr_status_t motor_step(mkr_motor_t *motor, float dt_s);
void motor_enable(mkr_motor_t *motor, bool enable);
void motor_emergency_stop(mkr_motor_t *motor);
mkr_status_t motor_clear_faults(mkr_motor_t *motor, bool service_reset);
bool motor_any_fault(const mkr_motor_t *motor);

#endif /* MKR_MOTOR_H */
