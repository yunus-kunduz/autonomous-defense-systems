/* SPDX-License-Identifier: MIT
 * Tripod gait planner, 3-DOF leg inverse kinematics and static-margin monitor.
 */
#ifndef MKR_GAIT_H
#define MKR_GAIT_H

#include <stdbool.h>
#include <stdint.h>

#include "mkr_config.h"
#include "mkr_types.h"

typedef enum {
    MKR_LEG_FL = 0,
    MKR_LEG_FR,
    MKR_LEG_ML,
    MKR_LEG_MR,
    MKR_LEG_RL,
    MKR_LEG_RR
} mkr_leg_t;

typedef enum {
    MKR_JOINT_YAW = 0,
    MKR_JOINT_FEMUR,
    MKR_JOINT_TIBIA
} mkr_joint_t;

typedef struct {
    float x_mm;
    float y_mm;
    float z_mm;
} mkr_vec3_t;

typedef struct {
    float coxa_radius_mm;
    float coxa_height_mm;
    float femur_mm;
    float tibia_mm;
    float stance_radius_mm;
    float stride_mm;
    float period_s;
    float lift_mm;
    float com_offset_mm;
    float min_margin_mm;
    float yaw_min_deg;
    float yaw_max_deg;
    float femur_min_deg;
    float femur_max_deg;
    float tibia_min_deg;
    float tibia_max_deg;
    float azimuth_deg[MKR_LEG_COUNT];
} mkr_gait_config_t;

typedef struct {
    float yaw_deg;
    float femur_deg;
    float tibia_deg;
    bool reachable;
} mkr_joint_target_t;

typedef struct {
    mkr_joint_target_t joint[MKR_LEG_COUNT][MKR_JOINTS_PER_LEG];
    mkr_vec3_t foot[MKR_LEG_COUNT];
    uint8_t stance_mask;
    uint8_t swing_mask;
    float phase;
    float static_margin_mm;
    bool stable;
} mkr_gait_frame_t;

typedef struct {
    mkr_gait_config_t config;
    bool initialized;
} mkr_gait_t;

void gait_default_config(mkr_gait_config_t *config);
mkr_status_t gait_init(mkr_gait_t *gait, const mkr_gait_config_t *config);
mkr_status_t gait_inverse_kinematics(const mkr_gait_t *gait, mkr_leg_t leg, mkr_vec3_t foot_mm,
                                     mkr_joint_target_t *target);
mkr_status_t gait_forward_kinematics(const mkr_gait_t *gait, mkr_leg_t leg,
                                     const mkr_joint_target_t *target, mkr_vec3_t *foot_mm);
mkr_status_t gait_plan_frame(mkr_gait_t *gait, float phase, mkr_gait_frame_t *frame);
float gait_static_margin_mm(const mkr_gait_frame_t *frame, float com_x_mm, float com_y_mm);

#endif /* MKR_GAIT_H */
