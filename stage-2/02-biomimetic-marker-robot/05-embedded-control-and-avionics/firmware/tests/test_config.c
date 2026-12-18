/* SPDX-License-Identifier: MIT */
#include <math.h>
#include <string.h>

#include "mkr_config_store.h"
#include "test_runner.h"
#include "test_support.h"

static mkr_config_image_t valid_image(void)
{
    mkr_config_image_t image;

    config_store_defaults(&image);
    image.payload_manifest_crc32 = 0x50415931u;
    image.site_list_crc32 = 0x51E7E001u;
    image.geofence_crc32 = 0x6E0F0011u;
    image.calibration_crc32 = 0xCA11B001u;
    (void)config_store_seal(&image);
    return image;
}

void test_config_store_validation(void)
{
    mkr_config_image_t image = valid_image();

    CHECK_EQ_INT(config_store_validate(&image), MKR_OK);
    CHECK_EQ_INT(config_store_validate(NULL), MKR_ERR_INVALID);
    CHECK_EQ_INT(config_store_seal(NULL), MKR_ERR_INVALID);

    image.magic ^= 1u;
    CHECK_EQ_INT(config_store_validate(&image), MKR_ERR_INVALID);
    image = valid_image();
    image.schema_version = 2u;
    CHECK_EQ_INT(config_store_validate(&image), MKR_ERR_INVALID);
    image = valid_image();
    image.config_version = 0u;
    CHECK_EQ_INT(config_store_validate(&image), MKR_ERR_INVALID);
    image = valid_image();
    image.hardware_rev = 2u;
    CHECK_EQ_INT(config_store_validate(&image), MKR_ERR_INVALID);
    image = valid_image();
    image.payload_manifest_crc32 = 0u;
    (void)config_store_seal(&image);
    CHECK_EQ_INT(config_store_validate(&image), MKR_ERR_INVALID);
    image = valid_image();
    image.site_list_crc32 = 0u;
    (void)config_store_seal(&image);
    CHECK_EQ_INT(config_store_validate(&image), MKR_ERR_INVALID);
    image = valid_image();
    image.geofence_crc32 = 0u;
    (void)config_store_seal(&image);
    CHECK_EQ_INT(config_store_validate(&image), MKR_ERR_INVALID);
    image = valid_image();
    image.calibration_crc32 = 0u;
    (void)config_store_seal(&image);
    CHECK_EQ_INT(config_store_validate(&image), MKR_ERR_INVALID);

    image = valid_image();
    image.crc32 ^= 1u;
    CHECK_EQ_INT(config_store_validate(&image), MKR_ERR_CRC);
    image = valid_image();
    image.approval_timeout_ms = 4999u;
    (void)config_store_seal(&image);
    CHECK_EQ_INT(config_store_validate(&image), MKR_ERR_RANGE);
    image.approval_timeout_ms = 60001u;
    (void)config_store_seal(&image);
    CHECK_EQ_INT(config_store_validate(&image), MKR_ERR_RANGE);
    image.approval_timeout_ms = 5000u;
    (void)config_store_seal(&image);
    CHECK_EQ_INT(config_store_validate(&image), MKR_OK);
    image.approval_timeout_ms = 60000u;
    (void)config_store_seal(&image);
    CHECK_EQ_INT(config_store_validate(&image), MKR_OK);

    image = valid_image();
    image.max_velocity_m_s = 0.049f;
    (void)config_store_seal(&image);
    CHECK_EQ_INT(config_store_validate(&image), MKR_ERR_RANGE);
    image.max_velocity_m_s = 0.601f;
    (void)config_store_seal(&image);
    CHECK_EQ_INT(config_store_validate(&image), MKR_ERR_RANGE);
    image.max_velocity_m_s = NAN;
    (void)config_store_seal(&image);
    CHECK_EQ_INT(config_store_validate(&image), MKR_ERR_RANGE);
    image.max_velocity_m_s = 0.05f;
    (void)config_store_seal(&image);
    CHECK_EQ_INT(config_store_validate(&image), MKR_OK);
    image.max_velocity_m_s = 0.6f;
    (void)config_store_seal(&image);
    CHECK_EQ_INT(config_store_validate(&image), MKR_OK);

    image = valid_image();
    image.site_tolerance_m = 0.049f;
    (void)config_store_seal(&image);
    CHECK_EQ_INT(config_store_validate(&image), MKR_ERR_RANGE);
    image.site_tolerance_m = 0.151f;
    (void)config_store_seal(&image);
    CHECK_EQ_INT(config_store_validate(&image), MKR_ERR_RANGE);
    image.site_tolerance_m = 0.05f;
    (void)config_store_seal(&image);
    CHECK_EQ_INT(config_store_validate(&image), MKR_OK);
    image.site_tolerance_m = 0.15f;
    (void)config_store_seal(&image);
    CHECK_EQ_INT(config_store_validate(&image), MKR_OK);

    image = valid_image();
    image.slope_limit_deg = 0.0f;
    (void)config_store_seal(&image);
    CHECK_EQ_INT(config_store_validate(&image), MKR_ERR_RANGE);
    image.slope_limit_deg = 15.1f;
    (void)config_store_seal(&image);
    CHECK_EQ_INT(config_store_validate(&image), MKR_ERR_RANGE);
    image.slope_limit_deg = 15.0f;
    (void)config_store_seal(&image);
    CHECK_EQ_INT(config_store_validate(&image), MKR_OK);
}

void test_config_store_atomic_commit(void)
{
    mkr_config_store_t store;
    mkr_config_image_t good = valid_image();
    mkr_config_image_t bad = valid_image();

    bad.crc32 ^= 0xFFFFFFFFu;
    CHECK_EQ_INT(config_store_init(NULL), MKR_ERR_INVALID);
    CHECK_EQ_INT(config_store_init(&store), MKR_OK);
    CHECK(!config_store_active_valid(&store));
    CHECK(config_store_active(&store) == NULL);
    CHECK_EQ_INT(config_store_commit(&store), MKR_ERR_DENIED);
    CHECK_EQ_INT(store.rejected_loads, 1);

    CHECK_EQ_INT(config_store_load(&store, &bad), MKR_ERR_CRC);
    CHECK(!store.pending_valid);
    CHECK_EQ_INT(store.rejected_loads, 2);
    CHECK_EQ_INT(store.accepted_loads, 0);

    CHECK_EQ_INT(config_store_load(&store, &good), MKR_OK);
    CHECK(store.pending_valid);
    CHECK(!store.active_valid);
    CHECK_EQ_INT(store.accepted_loads, 1);
    CHECK_EQ_INT(config_store_commit(&store), MKR_OK);
    CHECK_EQ_INT(store.commits, 1);
    CHECK(!store.pending_valid);
    CHECK(store.active_valid);
    CHECK(config_store_active_valid(&store));
    CHECK(config_store_active(&store) == &store.active);
    CHECK_EQ_INT(store.active.config_version, 1);

    /* A failed candidate load must not disturb the active image. */
    CHECK_EQ_INT(config_store_load(&store, &bad), MKR_ERR_CRC);
    CHECK(!store.pending_valid);
    CHECK_EQ_INT(config_store_commit(&store), MKR_ERR_DENIED);
    CHECK(config_store_active_valid(&store));
    CHECK_EQ_INT(store.active.config_version, 1);
    CHECK_EQ_INT(store.commits, 1);

    /* A newer valid candidate only becomes active on explicit commit. */
    good.config_version = 2u;
    good.max_velocity_m_s = 0.25f;
    (void)config_store_seal(&good);
    CHECK_EQ_INT(config_store_load(&store, &good), MKR_OK);
    CHECK_EQ_INT(store.active.config_version, 1);
    CHECK_EQ_INT(store.pending.config_version, 2);
    /* Tamper with pending before commit: commit must reject and keep old active. */
    store.pending.max_velocity_m_s = 0.55f;
    CHECK_EQ_INT(config_store_commit(&store), MKR_ERR_DENIED);
    CHECK(!store.pending_valid);
    CHECK_EQ_INT(store.active.config_version, 1);
    CHECK(config_store_active_valid(&store));

    CHECK_EQ_INT(config_store_load(&store, &good), MKR_OK);
    CHECK_EQ_INT(config_store_commit(&store), MKR_OK);
    CHECK_EQ_INT(store.active.config_version, 2);
    CHECK_NEAR(store.active.max_velocity_m_s, 0.25f, 1.0e-6);
    CHECK_EQ_INT(store.commits, 2);
    CHECK(!config_store_active_valid(NULL));
    CHECK(config_store_active(NULL) == NULL);
}
