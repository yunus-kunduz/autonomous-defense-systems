/* SPDX-License-Identifier: MIT
 * Versioned, checksummed, range-checked configuration store with an atomic
 * pending-to-active commit. Invalid or incompatible images block arming.
 */
#ifndef MKR_CONFIG_STORE_H
#define MKR_CONFIG_STORE_H

#include <stdbool.h>
#include <stdint.h>

#include "mkr_types.h"

#define MKR_CONFIG_HW_REV 1u

typedef struct {
    uint32_t magic;
    uint16_t schema_version;
    uint16_t config_version;
    uint32_t hardware_rev;
    uint32_t payload_manifest_crc32;
    uint32_t site_list_crc32;
    uint32_t geofence_crc32;
    uint32_t calibration_crc32;
    uint32_t approval_timeout_ms;
    float max_velocity_m_s;
    float site_tolerance_m;
    float slope_limit_deg;
    uint32_t crc32;
} mkr_config_image_t;

typedef struct {
    mkr_config_image_t active;
    mkr_config_image_t pending;
    bool active_valid;
    bool pending_valid;
    uint32_t accepted_loads;
    uint32_t rejected_loads;
    uint32_t commits;
    bool initialized;
} mkr_config_store_t;

void config_store_defaults(mkr_config_image_t *image);
mkr_status_t config_store_seal(mkr_config_image_t *image);
mkr_status_t config_store_validate(const mkr_config_image_t *image);
mkr_status_t config_store_init(mkr_config_store_t *store);
mkr_status_t config_store_load(mkr_config_store_t *store, const mkr_config_image_t *candidate);
mkr_status_t config_store_commit(mkr_config_store_t *store);
bool config_store_active_valid(const mkr_config_store_t *store);
const mkr_config_image_t *config_store_active(const mkr_config_store_t *store);

#endif /* MKR_CONFIG_STORE_H */
