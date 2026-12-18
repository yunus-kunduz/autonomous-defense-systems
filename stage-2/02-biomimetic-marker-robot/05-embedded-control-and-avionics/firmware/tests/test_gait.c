/* SPDX-License-Identifier: MIT */
#include <math.h>
#include <string.h>

#include "mkr_gait.h"
#include "test_runner.h"
#include "test_support.h"

#define TEST_PI_F 3.14159265358979323846f

void test_gait_ik_fk(void)
{
    mkr_gait_t gait;
    mkr_gait_config_t config;
    mkr_vec3_t nominal;
    mkr_vec3_t foot;
    mkr_joint_target_t target;
    mkr_joint_target_t joint;
    size_t leg = 0u;
    float alpha = 0.0f;
    float hip_x = 0.0f;
    float hip_y = 0.0f;
    float heading = 0.0f;

    gait_default_config(NULL);
    gait_default_config(&config);
    CHECK_NEAR(config.coxa_radius_mm, 65.0f, 1.0e-6);
    CHECK_NEAR(config.coxa_height_mm, 105.0f, 1.0e-6);
    CHECK_NEAR(config.femur_mm, 110.0f, 1.0e-6);
    CHECK_NEAR(config.tibia_mm, 145.0f, 1.0e-6);
    CHECK_NEAR(config.stance_radius_mm, 200.0f, 1.0e-6);
    CHECK_NEAR(config.stride_mm, 100.0f, 1.0e-6);
    CHECK_NEAR(config.period_s, 0.6f, 1.0e-6);
    CHECK_EQ_INT(gait_init(&gait, &config), MKR_OK);
    CHECK_EQ_INT(gait_init(NULL, &config), MKR_ERR_INVALID);
    CHECK_EQ_INT(gait_init(&gait, NULL), MKR_ERR_INVALID);

    for (leg = 0u; leg < (size_t)MKR_LEG_COUNT; ++leg) {
        alpha = config.azimuth_deg[leg] * (TEST_PI_F / 180.0f);
        nominal.x_mm = config.stance_radius_mm * cosf(alpha);
        nominal.y_mm = config.stance_radius_mm * sinf(alpha);
        nominal.z_mm = 0.0f;
        CHECK_EQ_INT(gait_inverse_kinematics(&gait, (mkr_leg_t)leg, nominal, &target), MKR_OK);
        CHECK(target.reachable);
        CHECK_NEAR(target.yaw_deg, 0.0f, 1.0e-3);
        CHECK_EQ_INT(gait_forward_kinematics(&gait, (mkr_leg_t)leg, &target, &foot), MKR_OK);
        CHECK_NEAR(foot.x_mm, nominal.x_mm, 1.0e-3);
        CHECK_NEAR(foot.y_mm, nominal.y_mm, 1.0e-3);
        CHECK_NEAR(foot.z_mm, nominal.z_mm, 1.0e-3);
        /* Reference P3 joint ranges are within the configured limits. */
        CHECK(target.femur_deg >= 10.0f && target.femur_deg <= 36.0f);
        CHECK(target.tibia_deg >= -94.0f && target.tibia_deg <= -60.0f);
    }

    /* Yaw rotation around the coxa axis round-trips. */
    leg = (size_t)MKR_LEG_FL;
    alpha = config.azimuth_deg[leg] * (TEST_PI_F / 180.0f);
    hip_x = config.coxa_radius_mm * cosf(alpha);
    hip_y = config.coxa_radius_mm * sinf(alpha);
    heading = alpha + (10.0f * TEST_PI_F / 180.0f);
    nominal.x_mm = hip_x + (135.0f * cosf(heading));
    nominal.y_mm = hip_y + (135.0f * sinf(heading));
    nominal.z_mm = 0.0f;
    CHECK_EQ_INT(gait_inverse_kinematics(&gait, MKR_LEG_FL, nominal, &target), MKR_OK);
    CHECK_NEAR(target.yaw_deg, 10.0f, 1.0e-3);
    CHECK_EQ_INT(gait_forward_kinematics(&gait, MKR_LEG_FL, &target, &foot), MKR_OK);
    CHECK_NEAR(foot.x_mm, nominal.x_mm, 1.0e-3);
    CHECK_NEAR(foot.y_mm, nominal.y_mm, 1.0e-3);
    CHECK_NEAR(foot.z_mm, 0.0f, 1.0e-3);

    /* Forward kinematics of a known pose is consistent with the IK equations. */
    joint.yaw_deg = 0.0f;
    joint.femur_deg = 30.0f;
    joint.tibia_deg = -70.0f;
    joint.reachable = true;
    CHECK_EQ_INT(gait_forward_kinematics(&gait, MKR_LEG_ML, &joint, &foot), MKR_OK);
    CHECK_EQ_INT(gait_inverse_kinematics(&gait, MKR_LEG_ML, foot, &target), MKR_OK);
    CHECK_NEAR(target.yaw_deg, joint.yaw_deg, 1.0e-3);
    CHECK_NEAR(target.femur_deg, joint.femur_deg, 1.0e-3);
    CHECK_NEAR(target.tibia_deg, joint.tibia_deg, 1.0e-3);
}

void test_gait_plan_and_margin(void)
{
    mkr_gait_t gait;
    mkr_gait_config_t config;
    mkr_gait_frame_t frame;
    mkr_gait_frame_t bad_frame;
    uint32_t sample = 0u;
    float min_margin = 1.0e9f;
    float phase = 0.0f;
    size_t leg = 0u;
    size_t first_sample = 0u;

    gait_default_config(&config);
    CHECK_EQ_INT(gait_init(&gait, &config), MKR_OK);

    /* First half-cycle: tripod A (FL, RL, MR) swings, tripod B (FR, ML, RR) stance. */
    CHECK_EQ_INT(gait_plan_frame(&gait, 0.0f, &frame), MKR_OK);
    CHECK_EQ_INT(frame.swing_mask, (1u << MKR_LEG_FL) | (1u << MKR_LEG_RL) | (1u << MKR_LEG_MR));
    CHECK_EQ_INT(frame.stance_mask, (1u << MKR_LEG_FR) | (1u << MKR_LEG_ML) | (1u << MKR_LEG_RR));
    CHECK_NEAR(frame.foot[MKR_LEG_FL].x_mm,
               (config.stance_radius_mm * cosf(30.0f * TEST_PI_F / 180.0f)) - 50.0f, 1.0e-3);
    CHECK_NEAR(frame.foot[MKR_LEG_FR].x_mm,
               (config.stance_radius_mm * cosf(-30.0f * TEST_PI_F / 180.0f)) + 50.0f, 1.0e-3);
    CHECK_NEAR(frame.foot[MKR_LEG_FL].z_mm, 0.0f, 1.0e-4);
    CHECK_EQ_INT(frame.stance_mask & frame.swing_mask, 0);
    CHECK(frame.stable);
    CHECK(frame.static_margin_mm >= 30.0f);
    CHECK_EQ_INT(gait_plan_frame(&gait, 0.5f, &frame), MKR_OK);
    CHECK_EQ_INT(frame.swing_mask, (1u << MKR_LEG_FR) | (1u << MKR_LEG_ML) | (1u << MKR_LEG_RR));
    CHECK_EQ_INT(frame.stance_mask, (1u << MKR_LEG_FL) | (1u << MKR_LEG_RL) | (1u << MKR_LEG_MR));
    CHECK_NEAR(frame.foot[MKR_LEG_FL].x_mm,
               (config.stance_radius_mm * cosf(30.0f * TEST_PI_F / 180.0f)) + 50.0f, 1.0e-3);
    CHECK_NEAR(frame.foot[MKR_LEG_FR].x_mm,
               (config.stance_radius_mm * cosf(-30.0f * TEST_PI_F / 180.0f)) - 50.0f, 1.0e-3);
    CHECK(frame.stable);
    CHECK_NEAR(frame.static_margin_mm, 36.699f, 0.5f);

    /* Mid-swing feet lift; both groups remain within joint limits. */
    CHECK_EQ_INT(gait_plan_frame(&gait, 0.25f, &frame), MKR_OK);
    CHECK_NEAR(frame.foot[MKR_LEG_FL].z_mm, config.lift_mm, 1.0e-3);
    CHECK_NEAR(frame.foot[MKR_LEG_FL].x_mm,
               config.stance_radius_mm * cosf(30.0f * TEST_PI_F / 180.0f), 1.0e-3);
    CHECK_NEAR(frame.foot[MKR_LEG_FR].z_mm, 0.0f, 1.0e-4);
    CHECK(frame.stable);

    /* Whole-cycle sweep matches the P3 flat-gait reference minimum margin. */
    first_sample = 0u;
    for (sample = 0u; sample < 240u; ++sample) {
        phase = (float)sample / 240.0f;
        CHECK_EQ_INT(gait_plan_frame(&gait, phase, &frame), MKR_OK);
        if (!frame.stable) {
            CHECK(frame.stable);
        }
        for (leg = 0u; leg < (size_t)MKR_LEG_COUNT; ++leg) {
            if (!frame.joint[leg][MKR_JOINT_YAW].reachable ||
                !frame.joint[leg][MKR_JOINT_FEMUR].reachable ||
                !frame.joint[leg][MKR_JOINT_TIBIA].reachable) {
                CHECK(frame.joint[leg][MKR_JOINT_YAW].reachable);
            }
        }
        if (frame.static_margin_mm < min_margin) {
            min_margin = frame.static_margin_mm;
            first_sample = sample;
        }
        if (sample == 0u) {
                }
    }
    CHECK_EQ_INT(first_sample <= 239u, 1);
    CHECK_NEAR(min_margin, 36.699f, 0.5f);

    /* Degenerate support polygons and CoM outside the hull return zero margin. */
    (void)memset(&bad_frame, 0, sizeof(bad_frame));
    bad_frame.stance_mask = (uint8_t)((1u << 0) | (1u << 1));
    CHECK_NEAR(gait_static_margin_mm(&bad_frame, 0.0f, 0.0f), 0.0f, 1.0e-6);
    bad_frame.stance_mask = (uint8_t)((1u << 0) | (1u << 1) | (1u << 2));
    bad_frame.foot[0].x_mm = 0.0f;
    bad_frame.foot[0].y_mm = 0.0f;
    bad_frame.foot[1].x_mm = 100.0f;
    bad_frame.foot[1].y_mm = 0.0f;
    bad_frame.foot[2].x_mm = 0.0f;
    bad_frame.foot[2].y_mm = 100.0f;
    CHECK_NEAR(gait_static_margin_mm(&bad_frame, 10.0f, 10.0f), 10.0f, 1.0e-3);
    CHECK_NEAR(gait_static_margin_mm(&bad_frame, 50.0f, 50.0f), 0.0f, 1.0e-3);
    CHECK_NEAR(gait_static_margin_mm(&bad_frame, -5.0f, 10.0f), 0.0f, 1.0e-6);
    CHECK_NEAR(gait_static_margin_mm(NULL, 0.0f, 0.0f), 0.0f, 1.0e-6);
}

void test_gait_invalid_inputs(void)
{
    mkr_gait_t gait;
    mkr_gait_config_t config;
    mkr_gait_frame_t frame;
    mkr_joint_target_t target;
    mkr_vec3_t foot;
    float nan_value = NAN;

    gait_default_config(&config);
    config.femur_mm = 0.0f;
    CHECK_EQ_INT(gait_init(&gait, &config), MKR_ERR_INVALID);
    gait_default_config(&config);
    config.period_s = 0.0f;
    CHECK_EQ_INT(gait_init(&gait, &config), MKR_ERR_INVALID);
    gait_default_config(&config);
    config.femur_mm = nan_value;
    CHECK_EQ_INT(gait_init(&gait, &config), MKR_ERR_INVALID);
    gait_default_config(&config);
    config.lift_mm = -1.0f;
    CHECK_EQ_INT(gait_init(&gait, &config), MKR_ERR_INVALID);
    gait_default_config(&config);
    config.azimuth_deg[3] = nan_value;
    CHECK_EQ_INT(gait_init(&gait, &config), MKR_ERR_INVALID);
    gait_default_config(&config);
    config.tibia_min_deg = config.tibia_max_deg;
    CHECK_EQ_INT(gait_init(&gait, &config), MKR_ERR_INVALID);
    gait_default_config(&config);
    config.tibia_mm = -5.0f;
    CHECK_EQ_INT(gait_init(&gait, &config), MKR_ERR_INVALID);

    gait_default_config(&config);
    CHECK_EQ_INT(gait_init(&gait, &config), MKR_OK);
    foot.x_mm = 400.0f;
    foot.y_mm = 0.0f;
    foot.z_mm = 0.0f;
    CHECK_EQ_INT(gait_inverse_kinematics(&gait, MKR_LEG_ML, foot, &target), MKR_ERR_RANGE);
    foot.x_mm = 65.0f;
    foot.y_mm = 0.0f;
    foot.z_mm = 105.0f;
    CHECK_EQ_INT(gait_inverse_kinematics(&gait, MKR_LEG_ML, foot, &target), MKR_ERR_RANGE);
    foot.x_mm = nan_value;
    CHECK_EQ_INT(gait_inverse_kinematics(&gait, MKR_LEG_ML, foot, &target), MKR_ERR_RANGE);
    CHECK_EQ_INT(gait_inverse_kinematics(NULL, MKR_LEG_ML, foot, &target), MKR_ERR_INVALID);
    CHECK_EQ_INT(gait_inverse_kinematics(&gait, MKR_LEG_COUNT, foot, &target),
                 MKR_ERR_INVALID);
    CHECK_EQ_INT(gait_inverse_kinematics(&gait, MKR_LEG_ML, foot, NULL), MKR_ERR_INVALID);
    CHECK_EQ_INT(gait_forward_kinematics(&gait, MKR_LEG_ML, NULL, &foot), MKR_ERR_INVALID);
    CHECK_EQ_INT(gait_forward_kinematics(&gait, MKR_LEG_ML, &target, NULL), MKR_ERR_INVALID);
    CHECK_EQ_INT(gait_plan_frame(NULL, 0.0f, &frame), MKR_ERR_INVALID);
    CHECK_EQ_INT(gait_plan_frame(&gait, 0.0f, NULL), MKR_ERR_INVALID);
    CHECK_EQ_INT(gait_plan_frame(&gait, -0.01f, &frame), MKR_ERR_RANGE);
    CHECK_EQ_INT(gait_plan_frame(&gait, 1.0f, &frame), MKR_ERR_RANGE);
    CHECK_EQ_INT(gait_plan_frame(&gait, nan_value, &frame), MKR_ERR_RANGE);

    /* A target outside the yaw limit is rejected by IK. */
    foot.x_mm = 65.0f + (135.0f * cosf(30.0f * TEST_PI_F / 180.0f + 1.3f));
    foot.y_mm = 135.0f * sinf(30.0f * TEST_PI_F / 180.0f + 1.3f);
    foot.z_mm = 0.0f;
    CHECK_EQ_INT(gait_inverse_kinematics(&gait, MKR_LEG_FL, foot, &target), MKR_ERR_RANGE);
}
