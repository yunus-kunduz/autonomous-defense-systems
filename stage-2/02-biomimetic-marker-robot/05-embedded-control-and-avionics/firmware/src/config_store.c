/* SPDX-License-Identifier: MIT */
#include "mkr_config_store.h"

#include <math.h>
#include <string.h>

#include "mkr_config.h"
#include "mkr_crc.h"

static void put_u16_le(uint8_t *dst, uint16_t value)
{
    dst[0] = (uint8_t)(value & 0xFFu);
    dst[1] = (uint8_t)((value >> 8) & 0xFFu);
}

static void put_u32_le(uint8_t *dst, uint32_t value)
{
    dst[0] = (uint8_t)(value & 0xFFu);
    dst[1] = (uint8_t)((value >> 8) & 0xFFu);
    dst[2] = (uint8_t)((value >> 16) & 0xFFu);
    dst[3] = (uint8_t)((value >> 24) & 0xFFu);
}

static void put_float_le(uint8_t *dst, float value)
{
    uint32_t bits = 0u;
    (void)memcpy(&bits, &value, sizeof(bits));
    put_u32_le(dst, bits);
}

static uint32_t config_image_crc(const mkr_config_image_t *image)
{
    uint8_t bytes[44];
    size_t offset = 0u;

    put_u32_le(&bytes[offset], image->magic);
    offset += 4u;
    put_u16_le(&bytes[offset], image->schema_version);
    offset += 2u;
    put_u16_le(&bytes[offset], image->config_version);
    offset += 2u;
    put_u32_le(&bytes[offset], image->hardware_rev);
    offset += 4u;
    put_u32_le(&bytes[offset], image->payload_manifest_crc32);
    offset += 4u;
    put_u32_le(&bytes[offset], image->site_list_crc32);
    offset += 4u;
    put_u32_le(&bytes[offset], image->geofence_crc32);
    offset += 4u;
    put_u32_le(&bytes[offset], image->calibration_crc32);
    offset += 4u;
    put_u32_le(&bytes[offset], image->approval_timeout_ms);
    offset += 4u;
    put_float_le(&bytes[offset], image->max_velocity_m_s);
    offset += 4u;
    put_float_le(&bytes[offset], image->site_tolerance_m);
    offset += 4u;
    put_float_le(&bytes[offset], image->slope_limit_deg);
    offset += 4u;
    return mkr_crc32(bytes, offset);
}

void config_store_defaults(mkr_config_image_t *image)
{
    if (image == NULL) {
        return;
    }
    (void)memset(image, 0, sizeof(*image));
    image->magic = MKR_CONFIG_MAGIC;
    image->schema_version = (uint16_t)MKR_CONFIG_SCHEMA_VERSION;
    image->config_version = 1u;
    image->hardware_rev = MKR_CONFIG_HW_REV;
    image->approval_timeout_ms = 30000u;
    image->max_velocity_m_s = 0.3333f;
    image->site_tolerance_m = 0.15f;
    image->slope_limit_deg = 15.0f;
    image->crc32 = config_image_crc(image);
}

mkr_status_t config_store_seal(mkr_config_image_t *image)
{
    if (image == NULL) {
        return MKR_ERR_INVALID;
    }
    image->crc32 = config_image_crc(image);
    return MKR_OK;
}

mkr_status_t config_store_validate(const mkr_config_image_t *image)
{
    if (image == NULL) {
        return MKR_ERR_INVALID;
    }
    if ((image->magic != MKR_CONFIG_MAGIC) ||
        (image->schema_version != (uint16_t)MKR_CONFIG_SCHEMA_VERSION) ||
        (image->config_version == 0u) || (image->hardware_rev != MKR_CONFIG_HW_REV)) {
        return MKR_ERR_INVALID;
    }
    if (image->crc32 != config_image_crc(image)) {
        return MKR_ERR_CRC;
    }
    if ((image->payload_manifest_crc32 == 0u) || (image->site_list_crc32 == 0u) ||
        (image->geofence_crc32 == 0u) || (image->calibration_crc32 == 0u)) {
        return MKR_ERR_INVALID;
    }
    if ((image->approval_timeout_ms < 5000u) || (image->approval_timeout_ms > 60000u)) {
        return MKR_ERR_RANGE;
    }
    if (!(isfinite(image->max_velocity_m_s) && (image->max_velocity_m_s >= 0.05f) &&
          (image->max_velocity_m_s <= 0.6f))) {
        return MKR_ERR_RANGE;
    }
    if (!(isfinite(image->site_tolerance_m) && (image->site_tolerance_m >= 0.05f) &&
          (image->site_tolerance_m <= 0.15f))) {
        return MKR_ERR_RANGE;
    }
    if (!(isfinite(image->slope_limit_deg) && (image->slope_limit_deg > 0.0f) &&
          (image->slope_limit_deg <= 15.0f))) {
        return MKR_ERR_RANGE;
    }
    return MKR_OK;
}

mkr_status_t config_store_init(mkr_config_store_t *store)
{
    if (store == NULL) {
        return MKR_ERR_INVALID;
    }
    (void)memset(store, 0, sizeof(*store));
    config_store_defaults(&store->pending);
    store->pending_valid = false;
    store->active_valid = false;
    store->initialized = true;
    return MKR_OK;
}

mkr_status_t config_store_load(mkr_config_store_t *store, const mkr_config_image_t *candidate)
{
    mkr_status_t status = MKR_OK;

    if ((store == NULL) || !store->initialized || (candidate == NULL)) {
        return MKR_ERR_INVALID;
    }
    status = config_store_validate(candidate);
    if (status != MKR_OK) {
        store->pending_valid = false;
        store->rejected_loads += 1u;
        return status;
    }
    store->pending = *candidate;
    store->pending_valid = true;
    store->accepted_loads += 1u;
    return MKR_OK;
}

mkr_status_t config_store_commit(mkr_config_store_t *store)
{
    if ((store == NULL) || !store->initialized) {
        return MKR_ERR_INVALID;
    }
    if (!store->pending_valid) {
        store->rejected_loads += 1u;
        return MKR_ERR_DENIED;
    }
    if (config_store_validate(&store->pending) != MKR_OK) {
        store->pending_valid = false;
        store->rejected_loads += 1u;
        return MKR_ERR_DENIED;
    }
    store->active = store->pending;
    store->active_valid = true;
    store->pending_valid = false;
    store->commits += 1u;
    return MKR_OK;
}

bool config_store_active_valid(const mkr_config_store_t *store)
{
    return (store != NULL) && store->initialized && store->active_valid &&
           (config_store_validate(&store->active) == MKR_OK);
}

const mkr_config_image_t *config_store_active(const mkr_config_store_t *store)
{
    if (!config_store_active_valid(store)) {
        return NULL;
    }
    return &store->active;
}
