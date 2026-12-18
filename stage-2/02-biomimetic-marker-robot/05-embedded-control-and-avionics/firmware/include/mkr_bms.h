/* SPDX-License-Identifier: MIT
 * BMS telemetry interface, precharge/contactor handshake and health gating.
 *
 * The BMS interface has no payload authority. It can only remove a health
 * permission; it can never assert the latch enable or a cell driver.
 */
#ifndef MKR_BMS_H
#define MKR_BMS_H

#include <stdbool.h>
#include <stdint.h>

#include "mkr_config.h"
#include "mkr_types.h"

typedef enum {
    BMS_STATE_OFF = 0,
    BMS_STATE_SHIP,
    BMS_STATE_STANDBY,
    BMS_STATE_PRECHARGE,
    BMS_STATE_READY,
    BMS_STATE_DISCHARGE,
    BMS_STATE_CHARGE,
    BMS_STATE_DERATED,
    BMS_STATE_FAULT_LATCHED,
    BMS_STATE_SERVICE,
    BMS_STATE_COUNT
} mkr_bms_state_t;

typedef struct {
    float pack_v;
    float current_a;
    float cell_temp_c;
    float soc_pct;
    float soh_pct;
    uint16_t protection_flags;
    uint32_t sequence;
    uint64_t timestamp_us;
    uint8_t crc8;
} mkr_bms_telemetry_t;

typedef struct {
    mkr_bms_state_t state;
    mkr_bms_telemetry_t telemetry;
    uint32_t last_sequence;
    mkr_time_us_t last_rx_us;
    uint32_t missed_frames;
    uint32_t crc_errors;
    uint32_t range_errors;
    uint32_t sequence_errors;
    uint64_t precharge_start_us;
    bool telemetry_valid;
    bool contactor_closed;
    bool precharge_enabled;
    bool discharge_fet;
    bool charge_fet;
    bool fault_latched;
    bool service_authorized;
    bool have_rx;
    bool initialized;
} mkr_bms_t;

uint8_t bms_crc8(const uint8_t *data, uint32_t len);
uint8_t bms_telemetry_crc(const mkr_bms_telemetry_t *telemetry);
void bms_telemetry_seal(mkr_bms_telemetry_t *telemetry);
mkr_status_t bms_init(mkr_bms_t *bms);
mkr_status_t bms_ingest(mkr_bms_t *bms, const mkr_bms_telemetry_t *telemetry, uint64_t now_us);
mkr_status_t bms_request_discharge(mkr_bms_t *bms, uint64_t now_us);
mkr_status_t bms_request_charge(mkr_bms_t *bms, uint64_t now_us);
mkr_status_t bms_service_entry(mkr_bms_t *bms, bool authorized);
mkr_status_t bms_service_complete(mkr_bms_t *bms, bool self_test_pass);
void bms_step(mkr_bms_t *bms, uint64_t now_us, float bus_v, bool load_enable);
bool bms_health_ok(const mkr_bms_t *bms);
bool bms_arming_permitted(const mkr_bms_t *bms);
bool bms_has_payload_authority(const mkr_bms_t *bms);
const char *bms_state_name(mkr_bms_state_t state);

#endif /* MKR_BMS_H */
