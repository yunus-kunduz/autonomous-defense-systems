/* SPDX-License-Identifier: MIT */
#include "mkr_gait.h"

#include <math.h>
#include <string.h>

#define MKR_PI_F 3.14159265358979323846f
#define MKR_DEG_PER_RAD (180.0f / MKR_PI_F)
#define MKR_RAD_PER_DEG (MKR_PI_F / 180.0f)

static float deg_to_rad(float degrees)
{
    return degrees * MKR_RAD_PER_DEG;
}

static float rad_to_deg(float radians)
{
    return radians * MKR_DEG_PER_RAD;
}

static float wrap_deg(float degrees)
{
    float wrapped = fmodf(degrees, 360.0f);
    if (wrapped > 180.0f) {
        wrapped -= 360.0f;
    } else if (wrapped < -180.0f) {
        wrapped += 360.0f;
    }
    return wrapped;
}

static bool leg_index_valid(mkr_leg_t leg)
{
    return (unsigned)leg < (unsigned)MKR_LEG_COUNT;
}

static bool tripod_a_member(mkr_leg_t leg)
{
    return (leg == MKR_LEG_FL) || (leg == MKR_LEG_RL) || (leg == MKR_LEG_MR);
}

void gait_default_config(mkr_gait_config_t *config)
{
    if (config == NULL) {
        return;
    }
    (void)memset(config, 0, sizeof(*config));
    config->coxa_radius_mm = 65.0f;
    config->coxa_height_mm = 105.0f;
    config->femur_mm = 110.0f;
    config->tibia_mm = 145.0f;
    config->stance_radius_mm = 200.0f;
    config->stride_mm = 100.0f;
    config->period_s = 0.6f;
    config->lift_mm = 30.0f;
    config->com_offset_mm = 20.0f;
    config->min_margin_mm = 30.0f;
    config->yaw_min_deg = -45.0f;
    config->yaw_max_deg = 45.0f;
    config->femur_min_deg = -20.0f;
    config->femur_max_deg = 100.0f;
    config->tibia_min_deg = -160.0f;
    config->tibia_max_deg = -30.0f;
    config->azimuth_deg[MKR_LEG_FL] = 30.0f;
    config->azimuth_deg[MKR_LEG_FR] = -30.0f;
    config->azimuth_deg[MKR_LEG_ML] = 90.0f;
    config->azimuth_deg[MKR_LEG_MR] = -90.0f;
    config->azimuth_deg[MKR_LEG_RL] = 150.0f;
    config->azimuth_deg[MKR_LEG_RR] = -150.0f;
}

mkr_status_t gait_init(mkr_gait_t *gait, const mkr_gait_config_t *config)
{
    if ((gait == NULL) || (config == NULL)) {
        return MKR_ERR_INVALID;
    }
    if (!(isfinite(config->coxa_radius_mm) && (config->coxa_radius_mm > 0.0f) &&
          isfinite(config->coxa_height_mm) && isfinite(config->femur_mm) &&
          (config->femur_mm > 0.0f) && isfinite(config->tibia_mm) &&
          (config->tibia_mm > 0.0f) && isfinite(config->stance_radius_mm) &&
          (config->stance_radius_mm > 0.0f) && isfinite(config->stride_mm) &&
          (config->stride_mm > 0.0f) && isfinite(config->period_s) &&
          (config->period_s > 0.0f) && isfinite(config->lift_mm) &&
          (config->lift_mm >= 0.0f) && isfinite(config->com_offset_mm) &&
          (config->com_offset_mm >= 0.0f) && isfinite(config->min_margin_mm) &&
          (config->min_margin_mm >= 0.0f) &&
          ((config->femur_mm + config->tibia_mm) >
           mkr_absf(config->femur_mm - config->tibia_mm)))) {
        return MKR_ERR_INVALID;
    }
    {
        size_t leg_index = 0u;
        for (leg_index = 0u; leg_index < (size_t)MKR_LEG_COUNT; ++leg_index) {
            if (!isfinite(config->azimuth_deg[leg_index])) {
                return MKR_ERR_INVALID;
            }
        }
    }
    if (!(isfinite(config->yaw_min_deg) && isfinite(config->yaw_max_deg) &&
          isfinite(config->femur_min_deg) && isfinite(config->femur_max_deg) &&
          isfinite(config->tibia_min_deg) && isfinite(config->tibia_max_deg)) ||
        (config->yaw_min_deg >= config->yaw_max_deg) ||
        (config->femur_min_deg >= config->femur_max_deg) ||
        (config->tibia_min_deg >= config->tibia_max_deg)) {
        return MKR_ERR_INVALID;
    }
    gait->config = *config;
    gait->initialized = true;
    return MKR_OK;
}

mkr_status_t gait_inverse_kinematics(const mkr_gait_t *gait, mkr_leg_t leg, mkr_vec3_t foot_mm,
                                     mkr_joint_target_t *target)
{
    const mkr_gait_config_t *cfg = NULL;
    float alpha = 0.0f;
    float hip_x = 0.0f;
    float hip_y = 0.0f;
    float dx = 0.0f;
    float dy = 0.0f;
    float horizontal = 0.0f;
    float dz = 0.0f;
    float distance = 0.0f;
    float l2 = 0.0f;
    float l3 = 0.0f;
    float lmax = 0.0f;
    float lmin = 0.0f;
    float cos_hip = 0.0f;
    float hip_angle = 0.0f;
    float yaw = 0.0f;
    float knee_r = 0.0f;
    float knee_z = 0.0f;
    float tibia = 0.0f;
    float femur_deg = 0.0f;
    float tibia_deg = 0.0f;
    float yaw_deg = 0.0f;

    if ((gait == NULL) || !gait->initialized || (target == NULL) || !leg_index_valid(leg)) {
        return MKR_ERR_INVALID;
    }
    if (!isfinite(foot_mm.x_mm) || !isfinite(foot_mm.y_mm) || !isfinite(foot_mm.z_mm)) {
        return MKR_ERR_RANGE;
    }
    cfg = &gait->config;
    alpha = deg_to_rad(cfg->azimuth_deg[leg]);
    hip_x = cfg->coxa_radius_mm * cosf(alpha);
    hip_y = cfg->coxa_radius_mm * sinf(alpha);
    dx = foot_mm.x_mm - hip_x;
    dy = foot_mm.y_mm - hip_y;
    horizontal = sqrtf((dx * dx) + (dy * dy));
    if (horizontal < 1.0e-4f) {
        return MKR_ERR_RANGE;
    }
    yaw = wrap_deg(rad_to_deg(atan2f(dy, dx) - alpha));
    dz = foot_mm.z_mm - cfg->coxa_height_mm;
    distance = sqrtf((horizontal * horizontal) + (dz * dz));
    l2 = cfg->femur_mm;
    l3 = cfg->tibia_mm;
    lmax = l2 + l3;
    lmin = mkr_absf(l2 - l3);
    if ((distance > (lmax - 1.0e-4f)) || (distance < (lmin + 1.0e-4f))) {
        return MKR_ERR_RANGE;
    }
    cos_hip = ((l2 * l2) + (distance * distance) - (l3 * l3)) / (2.0f * l2 * distance);
    cos_hip = mkr_clampf(cos_hip, -1.0f, 1.0f);
    hip_angle = atan2f(dz, horizontal) + acosf(cos_hip);
    knee_r = l2 * cosf(hip_angle);
    knee_z = cfg->coxa_height_mm + (l2 * sinf(hip_angle));
    tibia = atan2f(foot_mm.z_mm - knee_z, horizontal - knee_r);
    femur_deg = rad_to_deg(hip_angle);
    tibia_deg = rad_to_deg(tibia);
    yaw_deg = yaw;

    target->yaw_deg = yaw_deg;
    target->femur_deg = femur_deg;
    target->tibia_deg = tibia_deg;
    target->reachable =
        (yaw_deg >= cfg->yaw_min_deg) && (yaw_deg <= cfg->yaw_max_deg) &&
        (femur_deg >= cfg->femur_min_deg) && (femur_deg <= cfg->femur_max_deg) &&
        (tibia_deg >= cfg->tibia_min_deg) && (tibia_deg <= cfg->tibia_max_deg);
    if (!target->reachable) {
        return MKR_ERR_RANGE;
    }
    return MKR_OK;
}

mkr_status_t gait_forward_kinematics(const mkr_gait_t *gait, mkr_leg_t leg,
                                     const mkr_joint_target_t *target, mkr_vec3_t *foot_mm)
{
    const mkr_gait_config_t *cfg = NULL;
    float alpha = 0.0f;
    float yaw = 0.0f;
    float femur = 0.0f;
    float tibia = 0.0f;
    float knee_r = 0.0f;
    float knee_z = 0.0f;
    float radial = 0.0f;
    float hip_x = 0.0f;
    float hip_y = 0.0f;
    float heading = 0.0f;

    if ((gait == NULL) || !gait->initialized || (target == NULL) || (foot_mm == NULL) ||
        !leg_index_valid(leg)) {
        return MKR_ERR_INVALID;
    }
    cfg = &gait->config;
    alpha = deg_to_rad(cfg->azimuth_deg[leg]);
    yaw = deg_to_rad(target->yaw_deg);
    femur = deg_to_rad(target->femur_deg);
    tibia = deg_to_rad(target->tibia_deg);
    knee_r = cfg->femur_mm * cosf(femur);
    knee_z = cfg->coxa_height_mm + (cfg->femur_mm * sinf(femur));
    radial = knee_r + (cfg->tibia_mm * cosf(tibia));
    foot_mm->z_mm = knee_z + (cfg->tibia_mm * sinf(tibia));
    hip_x = cfg->coxa_radius_mm * cosf(alpha);
    hip_y = cfg->coxa_radius_mm * sinf(alpha);
    heading = alpha + yaw;
    foot_mm->x_mm = hip_x + (radial * cosf(heading));
    foot_mm->y_mm = hip_y + (radial * sinf(heading));
    return MKR_OK;
}

typedef struct {
    float x;
    float y;
} point2d_t;

static float cross2d(point2d_t origin, point2d_t a, point2d_t b)
{
    return ((a.x - origin.x) * (b.y - origin.y)) - ((a.y - origin.y) * (b.x - origin.x));
}

static int compare_points(point2d_t a, point2d_t b)
{
    if (a.x < b.x) {
        return -1;
    }
    if (a.x > b.x) {
        return 1;
    }
    if (a.y < b.y) {
        return -1;
    }
    if (a.y > b.y) {
        return 1;
    }
    return 0;
}

static size_t build_convex_hull(point2d_t *points, size_t count, point2d_t *hull)
{
    size_t index = 0u;
    size_t hull_count = 0u;
    size_t lower_limit = 0u;

    if (count < 3u) {
        return 0u;
    }
    for (index = 1u; index < count; ++index) {
        size_t inner = index;
        while ((inner > 0u) && (compare_points(points[inner - 1u], points[inner]) > 0)) {
            point2d_t temp = points[inner - 1u];
            points[inner - 1u] = points[inner];
            points[inner] = temp;
            inner -= 1u;
        }
    }

    for (index = 0u; index < count; ++index) {
        while ((hull_count >= 2u) &&
               (cross2d(hull[hull_count - 2u], hull[hull_count - 1u], points[index]) <= 0.0f)) {
            hull_count -= 1u;
        }
        hull[hull_count] = points[index];
        hull_count += 1u;
    }
    lower_limit = hull_count + 1u;
    for (index = count; index > 0u; --index) {
        point2d_t point = points[index - 1u];
        while ((hull_count >= lower_limit) &&
               (cross2d(hull[hull_count - 2u], hull[hull_count - 1u], point) <= 0.0f)) {
            hull_count -= 1u;
        }
        hull[hull_count] = point;
        hull_count += 1u;
    }
    return hull_count - 1u;
}

float gait_static_margin_mm(const mkr_gait_frame_t *frame, float com_x_mm, float com_y_mm)
{
    point2d_t points[MKR_LEG_COUNT];
    point2d_t hull[MKR_LEG_COUNT * 2u];
    size_t count = 0u;
    size_t hull_count = 0u;
    size_t index = 0u;
    float min_distance = 1.0e9f;
    point2d_t com;

    if (frame == NULL) {
        return 0.0f;
    }
    for (index = 0u; index < (size_t)MKR_LEG_COUNT; ++index) {
        if ((frame->stance_mask & (uint8_t)(1u << index)) != 0u) {
            points[count].x = frame->foot[index].x_mm;
            points[count].y = frame->foot[index].y_mm;
            count += 1u;
        }
    }
    if (count < 3u) {
        return 0.0f;
    }
    hull_count = build_convex_hull(points, count, hull);
    if (hull_count < 3u) {
        return 0.0f;
    }
    com.x = com_x_mm;
    com.y = com_y_mm;
    for (index = 0u; index < hull_count; ++index) {
        point2d_t a = hull[index];
        point2d_t b = hull[(index + 1u) % hull_count];
        float edge_x = b.x - a.x;
        float edge_y = b.y - a.y;
        float edge_len = sqrtf((edge_x * edge_x) + (edge_y * edge_y));
        float signed_area = 0.0f;
        float distance = 0.0f;

        if (edge_len < 1.0e-6f) {
            continue;
        }
        signed_area = cross2d(a, b, com);
        if (signed_area < 0.0f) {
            return 0.0f;
        }
        distance = signed_area / edge_len;
        if (distance < min_distance) {
            min_distance = distance;
        }
    }
    return min_distance;
}

mkr_status_t gait_plan_frame(mkr_gait_t *gait, float phase, mkr_gait_frame_t *frame)
{
    const mkr_gait_config_t *cfg = NULL;
    size_t leg_index = 0u;
    float group_phase = 0.0f;
    bool first_group_swings = false;

    if ((gait == NULL) || !gait->initialized || (frame == NULL)) {
        return MKR_ERR_INVALID;
    }
    if (!((phase >= 0.0f) && (phase < 1.0f))) {
        return MKR_ERR_RANGE;
    }
    cfg = &gait->config;
    (void)memset(frame, 0, sizeof(*frame));
    frame->phase = phase;
    first_group_swings = phase < 0.5f;
    group_phase = first_group_swings ? (phase / 0.5f) : ((phase - 0.5f) / 0.5f);

    for (leg_index = 0u; leg_index < (size_t)MKR_LEG_COUNT; ++leg_index) {
        mkr_leg_t leg = (mkr_leg_t)leg_index;
        bool swings = (tripod_a_member(leg) == first_group_swings);
        float alpha = deg_to_rad(cfg->azimuth_deg[leg_index]);
        float offset_x = 0.0f;
        float lift_z = 0.0f;
        mkr_vec3_t foot;
        mkr_joint_target_t target;

        if (swings) {
            offset_x = -0.5f * cfg->stride_mm * cosf(MKR_PI_F * group_phase);
            lift_z = cfg->lift_mm * sinf(MKR_PI_F * group_phase) *
                     sinf(MKR_PI_F * group_phase);
            frame->swing_mask = (uint8_t)(frame->swing_mask | (uint8_t)(1u << leg_index));
        } else {
            offset_x = (0.5f * cfg->stride_mm) - (cfg->stride_mm * group_phase);
            frame->stance_mask = (uint8_t)(frame->stance_mask | (uint8_t)(1u << leg_index));
        }
        foot.x_mm = (cfg->stance_radius_mm * cosf(alpha)) + offset_x;
        foot.y_mm = cfg->stance_radius_mm * sinf(alpha);
        foot.z_mm = lift_z;
        frame->foot[leg_index] = foot;
        if (gait_inverse_kinematics(gait, leg, foot, &target) != MKR_OK) {
            return MKR_ERR_RANGE;
        }
        frame->joint[leg_index][MKR_JOINT_YAW] = target;
        frame->joint[leg_index][MKR_JOINT_FEMUR] = target;
        frame->joint[leg_index][MKR_JOINT_TIBIA] = target;
    }
    {
        uint32_t sample = 0u;
        float min_margin = 1.0e9f;
        for (sample = 0u; sample < 36u; ++sample) {
            float angle = (float)sample * (2.0f * MKR_PI_F / 36.0f);
            float margin = gait_static_margin_mm(frame, cfg->com_offset_mm * cosf(angle),
                                                 cfg->com_offset_mm * sinf(angle));
            if (margin < min_margin) {
                min_margin = margin;
            }
        }
        frame->static_margin_mm = min_margin;
        frame->stable = (min_margin >= cfg->min_margin_mm) && (min_margin > 0.0f);
    }
    return MKR_OK;
}
