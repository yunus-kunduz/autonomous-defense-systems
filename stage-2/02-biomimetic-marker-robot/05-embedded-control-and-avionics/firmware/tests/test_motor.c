/* SPDX-License-Identifier: MIT */
#include <math.h>
#include <string.h>

#include "mkr_hal.h"
#include "mkr_motor.h"
#include "test_runner.h"
#include "test_support.h"

void test_motor_limits_and_step(void)
{
    mkr_motor_t motor;
    mkr_motor_config_t config;

    hal_init();
    motor_default_config(NULL);
    motor_default_config(&config);
    CHECK_NEAR(config.kp, 0.035f, 1.0e-6);
    CHECK_NEAR(config.max_current_a, 2.0f, 1.0e-6);
    CHECK_EQ_INT(motor_init(&motor, &config), MKR_OK);
    CHECK_EQ_INT(motor_init(NULL, &config), MKR_ERR_INVALID);
    CHECK_EQ_INT(motor_init(&motor, NULL), MKR_ERR_INVALID);
    CHECK(!hal_motor_enabled());
    CHECK(hal_motor_braked());
    CHECK(!motor_any_fault(&motor));
    CHECK(motor_any_fault(NULL));

    config.kp = 0.0f;
    CHECK_EQ_INT(motor_init(&motor, &config), MKR_ERR_INVALID);
    motor_default_config(&config);
    config.max_current_a = 0.0f;
    CHECK_EQ_INT(motor_init(&motor, &config), MKR_ERR_INVALID);
    motor_default_config(&config);
    config.max_velocity_dps = 0.0f;
    CHECK_EQ_INT(motor_init(&motor, &config), MKR_ERR_INVALID);
    motor_default_config(&config);
    config.max_pwm_slew_per_s = 0.0f;
    CHECK_EQ_INT(motor_init(&motor, &config), MKR_ERR_INVALID);
    motor_default_config(&config);
    config.derate_temp_c = config.max_temp_c;
    CHECK_EQ_INT(motor_init(&motor, &config), MKR_ERR_INVALID);

    motor_default_config(&config);
    CHECK_EQ_INT(motor_init(&motor, &config), MKR_OK);
    CHECK_EQ_INT(motor_set_target(&motor, 0u, 30.0f), MKR_OK);
    CHECK_EQ_INT(motor_set_target(&motor, 0u, 45.0f), MKR_OK);
    CHECK_EQ_INT(motor_set_target(&motor, 0u, -45.0f), MKR_OK);
    CHECK_EQ_INT(motor_set_target(&motor, 0u, 45.1f), MKR_ERR_RANGE);
    CHECK_EQ_INT(motor_set_target(&motor, 0u, -45.1f), MKR_ERR_RANGE);
    CHECK_EQ_INT(motor_set_target(&motor, 0u, NAN), MKR_ERR_RANGE);
    CHECK_EQ_INT(motor_set_target(&motor, (uint8_t)MKR_JOINT_COUNT, 0.0f), MKR_ERR_INVALID);
    CHECK_EQ_INT(motor_set_target(NULL, 0u, 0.0f), MKR_ERR_INVALID);
    CHECK_NEAR(motor.joint[0].target_deg, -45.0f, 1.0e-6);
    CHECK_EQ_INT(motor_step(&motor, 0.0f), MKR_ERR_INVALID);
    CHECK_EQ_INT(motor_step(&motor, -0.1f), MKR_ERR_INVALID);
    CHECK_EQ_INT(motor_step(&motor, NAN), MKR_ERR_INVALID);
    CHECK_EQ_INT(motor_step(NULL, 0.005f), MKR_ERR_INVALID);

    motor_enable(&motor, true);
    CHECK(hal_motor_enabled());
    CHECK(!hal_motor_braked());
    CHECK(motor.joint[0].enabled);
    CHECK(!motor.joint[0].braked);
    motor_update_feedback(&motor, 0u, 0.0f, 0.0f, 0.0f, 25.0f);
    CHECK_EQ_INT(motor.joint[0].position_deg, 0);
    CHECK_EQ_INT(motor_set_target(&motor, 0u, 30.0f), MKR_OK);
    CHECK_EQ_INT(motor_step(&motor, 0.005f), MKR_OK);
    CHECK_NEAR(motor.joint[0].pwm_duty, 0.025f, 1.0e-5);
    CHECK_NEAR(hal_motor_get_pwm(0u), 0.025f, 1.0e-5);
    CHECK_NEAR(hal_motor_get_pwm(1u), 0.0f, 1.0e-6);
    for (uint32_t step = 0u; step < 20u; ++step) {
        CHECK_EQ_INT(motor_step(&motor, 0.005f), MKR_OK);
    }
    CHECK_NEAR(motor.joint[0].pwm_duty, 0.525f, 1.0e-4);
    CHECK_NEAR(hal_motor_get_pwm(0u), 0.525f, 1.0e-4);

    /* Reverse command is slew-limited too. */
    motor_update_feedback(&motor, 0u, 30.0f, 0.0f, 0.0f, 25.0f);
    CHECK_EQ_INT(motor_set_target(&motor, 0u, 0.0f), MKR_OK);
    CHECK_EQ_INT(motor_step(&motor, 0.005f), MKR_OK);
    CHECK_NEAR(motor.joint[0].pwm_duty, 0.5f, 1.0e-4);
    CHECK_NEAR(hal_motor_get_pwm(0u), 0.5f, 1.0e-4);

    /* Derating halves the current limit at >=65 C; 75 C is still allowed. */
    motor_update_feedback(&motor, 0u, 30.0f, 0.0f, 0.5f, 65.0f);
    CHECK(motor.joint[0].derated);
    CHECK_NEAR(motor.joint[0].current_limit_a, 1.0f, 1.0e-6);
    motor_update_feedback(&motor, 0u, 30.0f, 0.0f, 2.0f, 75.0f);
    CHECK(motor.joint[0].derated);
    CHECK_EQ_INT(motor.joint[0].fault_code, MOTOR_FAULT_NONE);
    CHECK(!motor_any_fault(&motor));
    CHECK_EQ_INT(motor_set_target(&motor, 0u, 45.0f), MKR_OK);
    for (uint32_t step = 0u; step < 30u; ++step) {
        CHECK_EQ_INT(motor_step(&motor, 0.005f), MKR_OK);
    }
    /* Desired current error 15*0.035 = 0.525 A, derated limit 1.0 A, duty 0.2625. */
    CHECK_NEAR(motor.joint[0].pwm_duty, 0.2625f, 1.0e-4);

    /* Boundary velocity is accepted; one step above is a fault. */
    motor_update_feedback(&motor, 1u, 0.0f, 300.0f, 0.0f, 25.0f);
    CHECK(!motor.joint[1].fault);
    motor_update_feedback(&motor, 1u, 0.0f, 300.1f, 0.0f, 25.0f);
    CHECK(motor.joint[1].fault);
    CHECK_EQ_INT(motor.joint[1].fault_code, MOTOR_FAULT_OVERVELOCITY);
    CHECK(!hal_motor_enabled());
    CHECK(hal_motor_braked());
    CHECK_EQ_INT(motor_step(&motor, 0.005f), MKR_ERR_FAULT);
    CHECK_NEAR(hal_motor_get_pwm(1u), 0.0f, 1.0e-6);

    /* Null and invalid-index feedback are ignored or fault-safe. */
    motor_update_feedback(NULL, 0u, 0.0f, 0.0f, 0.0f, 25.0f);
    motor_update_feedback(&motor, (uint8_t)MKR_JOINT_COUNT, 0.0f, 0.0f, 0.0f, 25.0f);
    CHECK(!motor.joint[0].fault);
}

void test_motor_faults_and_reset(void)
{
    mkr_motor_t motor;
    mkr_motor_config_t config;
    uint8_t index = 0u;

    hal_init();
    motor_default_config(&config);
    CHECK_EQ_INT(motor_init(&motor, &config), MKR_OK);

    /* Overcurrent, over-temperature and non-finite feedback faults. */
    motor_update_feedback(&motor, 0u, 0.0f, 0.0f, 2.01f, 25.0f);
    CHECK(motor.joint[0].fault);
    CHECK_EQ_INT(motor.joint[0].fault_code, MOTOR_FAULT_OVERCURRENT);
    CHECK_EQ_INT(motor.fault_count, 1);
    CHECK(!motor.joint[0].enabled && motor.joint[0].braked);
    CHECK(!hal_motor_enabled());
    CHECK(hal_motor_braked());
    CHECK_EQ_INT(motor_set_target(&motor, 0u, 0.0f), MKR_ERR_FAULT);
    motor_update_feedback(&motor, 2u, 0.0f, 0.0f, 0.0f, 75.1f);
    CHECK(motor.joint[2].fault);
    CHECK_EQ_INT(motor.joint[2].fault_code, MOTOR_FAULT_OVERTEMP);
    motor_update_feedback(&motor, 3u, 0.0f, 0.0f, 0.0f, NAN);
    CHECK(motor.joint[3].fault);
    CHECK_EQ_INT(motor.joint[3].fault_code, MOTOR_FAULT_LIMIT);
    motor_update_feedback(&motor, 4u, NAN, 0.0f, 0.0f, 25.0f);
    CHECK(motor.joint[4].fault);
    CHECK_EQ_INT(motor.joint[4].fault_code, MOTOR_FAULT_LIMIT);
    CHECK_EQ_INT(motor.fault_count, 4);

    motor_enable(&motor, true);
    CHECK(!hal_motor_enabled());
    CHECK(hal_motor_braked());
    CHECK(!motor.joint[1].enabled);

    CHECK_EQ_INT(motor_clear_faults(&motor, false), MKR_ERR_AUTH);
    CHECK(motor_any_fault(&motor));
    CHECK_EQ_INT(motor_clear_faults(NULL, true), MKR_ERR_INVALID);
    CHECK_EQ_INT(motor_clear_faults(&motor, true), MKR_OK);
    CHECK(!motor_any_fault(&motor));
    for (index = 0u; index < (uint8_t)MKR_JOINT_COUNT; ++index) {
        CHECK(!motor.joint[index].fault);
        CHECK(!motor.joint[index].enabled);
        CHECK(motor.joint[index].braked);
        CHECK_EQ_INT(motor.joint[index].fault_code, MOTOR_FAULT_NONE);
        CHECK_NEAR(motor.joint[index].pwm_duty, 0.0f, 1.0e-6);
    }
    CHECK(!hal_motor_enabled());
    CHECK(hal_motor_braked());

    /* Emergency stop faults all joints and cannot be bypassed by enable. */
    motor_enable(&motor, true);
    motor_emergency_stop(&motor);
    CHECK(motor_any_fault(&motor));
    for (index = 0u; index < (uint8_t)MKR_JOINT_COUNT; ++index) {
        CHECK(motor.joint[index].fault);
        CHECK_EQ_INT(motor.joint[index].fault_code, MOTOR_FAULT_ESTOP);
    }
    CHECK_EQ_INT(motor.fault_count, 22);
    CHECK(!hal_motor_enabled());
    CHECK(hal_motor_braked());
    motor_enable(&motor, true);
    CHECK(!hal_motor_enabled());
    CHECK_EQ_INT(motor_step(&motor, 0.005f), MKR_ERR_FAULT);
    motor_emergency_stop(NULL);
    CHECK_EQ_INT(motor_clear_faults(&motor, true), MKR_OK);
    CHECK(!motor_any_fault(&motor));
    motor_enable(&motor, true);
    CHECK(hal_motor_enabled());
    CHECK(!hal_motor_braked());
    motor_enable(&motor, false);
    CHECK(!hal_motor_enabled());
    CHECK(hal_motor_braked());
    motor_enable(NULL, true);
}

void test_motor_per_joint_limits(void)
{
    mkr_motor_t motor;
    mkr_motor_config_t config;

    hal_init();
    motor_default_config(&config);
    CHECK_EQ_INT(motor_init(&motor, &config), MKR_OK);

    /* Limits follow the P3 joint_limits_deg table: yaw +/-45, femur -20..100,
     * tibia -160..-30, applied to every leg. */
    CHECK_NEAR(motor.joint[0].min_position_deg, -45.0f, 1.0e-6);
    CHECK_NEAR(motor.joint[0].max_position_deg, 45.0f, 1.0e-6);
    CHECK_NEAR(motor.joint[1].min_position_deg, -20.0f, 1.0e-6);
    CHECK_NEAR(motor.joint[1].max_position_deg, 100.0f, 1.0e-6);
    CHECK_NEAR(motor.joint[2].min_position_deg, -160.0f, 1.0e-6);
    CHECK_NEAR(motor.joint[2].max_position_deg, -30.0f, 1.0e-6);
    CHECK_NEAR(motor.joint[3].min_position_deg, -45.0f, 1.0e-6);
    CHECK_NEAR(motor.joint[4].max_position_deg, 100.0f, 1.0e-6);
    CHECK_NEAR(motor.joint[5].min_position_deg, -160.0f, 1.0e-6);

    CHECK_EQ_INT(motor_set_target(&motor, 0u, 45.0f), MKR_OK);
    CHECK_EQ_INT(motor_set_target(&motor, 0u, 45.1f), MKR_ERR_RANGE);
    CHECK_EQ_INT(motor_set_target(&motor, 1u, 100.0f), MKR_OK);
    CHECK_EQ_INT(motor_set_target(&motor, 1u, -20.0f), MKR_OK);
    CHECK_EQ_INT(motor_set_target(&motor, 1u, 100.1f), MKR_ERR_RANGE);
    CHECK_EQ_INT(motor_set_target(&motor, 1u, -20.1f), MKR_ERR_RANGE);
    CHECK_EQ_INT(motor_set_target(&motor, 2u, -30.0f), MKR_OK);
    CHECK_EQ_INT(motor_set_target(&motor, 2u, -160.0f), MKR_OK);
    CHECK_EQ_INT(motor_set_target(&motor, 2u, -29.9f), MKR_ERR_RANGE);
    CHECK_EQ_INT(motor_set_target(&motor, 2u, -160.1f), MKR_ERR_RANGE);
}

void test_motor_signed_pwm_to_hal(void)
{
    mkr_motor_t motor;
    mkr_motor_config_t config;
    uint32_t step = 0u;

    hal_init();
    motor_default_config(&config);
    CHECK_EQ_INT(motor_init(&motor, &config), MKR_OK);
    motor_enable(&motor, true);

    /* The HAL contract is signed [-1, 1], not a magnitude. */
    hal_motor_set_pwm(0u, 2.0f);
    CHECK_NEAR(hal_motor_get_pwm(0u), 1.0f, 1.0e-6);
    hal_motor_set_pwm(0u, -2.0f);
    CHECK_NEAR(hal_motor_get_pwm(0u), -1.0f, 1.0e-6);
    hal_motor_set_pwm(0u, 0.0f);

    /* Femur measured at +100 deg, commanded to -20 deg: the controller must
     * deliver a negative duty to the HAL, not |duty| (which would be positive
     * feedback). */
    motor_update_feedback(&motor, 1u, 100.0f, 0.0f, 0.0f, 25.0f);
    CHECK_EQ_INT(motor_set_target(&motor, 1u, -20.0f), MKR_OK);
    for (step = 0u; step < 45u; ++step) {
        CHECK_EQ_INT(motor_step(&motor, 0.005f), MKR_OK);
    }
    CHECK(motor.joint[1].pwm_duty < 0.0f);
    CHECK_NEAR(hal_motor_get_pwm(1u), motor.joint[1].pwm_duty, 1.0e-6);
    CHECK_NEAR(hal_motor_get_pwm(1u), -1.0f, 1.0e-4);

    /* Reversing the error reverses the signed output. */
    motor_update_feedback(&motor, 1u, -20.0f, 0.0f, 0.0f, 25.0f);
    CHECK_EQ_INT(motor_set_target(&motor, 1u, 100.0f), MKR_OK);
    CHECK_EQ_INT(motor_step(&motor, 0.005f), MKR_OK);
    CHECK_NEAR(motor.joint[1].pwm_duty, -0.975f, 1.0e-4);
    CHECK_NEAR(hal_motor_get_pwm(1u), -0.975f, 1.0e-4);
}
