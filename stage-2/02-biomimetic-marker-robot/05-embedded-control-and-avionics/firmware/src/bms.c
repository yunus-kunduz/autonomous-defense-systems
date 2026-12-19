/* SPDX-License-Identifier: MIT */
#include "mkr_bms.h"

#include <string.h>

#include "mkr_hal.h"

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

uint8_t bms_crc8(const uint8_t *data, uint32_t len)
{
    uint8_t crc = 0x00u;
    uint32_t index = 0u;

    if (data == NULL) {
        return 0u;
    }
    for (index = 0u; index < len; ++index) {
        uint8_t bit = 0u;
        crc = (uint8_t)(crc ^ data[index]);
        for (bit = 0u; bit < 8u; ++bit) {
            if ((crc & 0x80u) != 0u) {
                crc = (uint8_t)((uint8_t)(crc << 1u) ^ 0x07u);
            } else {
                crc = (uint8_t)(crc << 1u);
            }
        }
    }
    return crc;
}

uint8_t bms_telemetry_crc(const mkr_bms_telemetry_t *telemetry)
{
    uint8_t bytes[34];

    if (telemetry == NULL) {
        return 0u;
    }
    put_float_le(&bytes[0], telemetry->pack_v);
    put_float_le(&bytes[4], telemetry->current_a);
    put_float_le(&bytes[8], telemetry->cell_temp_c);
    put_float_le(&bytes[12], telemetry->soc_pct);
    put_float_le(&bytes[16], telemetry->soh_pct);
    bytes[20] = (uint8_t)(telemetry->protection_flags & 0xFFu);
    bytes[21] = (uint8_t)((telemetry->protection_flags >> 8) & 0xFFu);
    put_u32_le(&bytes[22], telemetry->sequence);
    put_u32_le(&bytes[26], (uint32_t)(telemetry->timestamp_us & 0xFFFFFFFFu));
    put_u32_le(&bytes[30], (uint32_t)((telemetry->timestamp_us >> 32) & 0xFFFFFFFFu));
    return bms_crc8(bytes, (uint32_t)sizeof(bytes));
}

void bms_telemetry_seal(mkr_bms_telemetry_t *telemetry)
{
    if (telemetry != NULL) {
        telemetry->crc8 = bms_telemetry_crc(telemetry);
    }
}

static void bms_outputs_off(mkr_bms_t *bms)
{
    bms->contactor_closed = false;
    bms->precharge_enabled = false;
    bms->discharge_fet = false;
    bms->charge_fet = false;
    hal_write_pin(HAL_PIN_PRECHARGE_ENABLE, false);
    hal_write_pin(HAL_PIN_CONTACTOR_CLOSE, false);
}

static void bms_latch_fault(mkr_bms_t *bms)
{
    bms->state = BMS_STATE_FAULT_LATCHED;
    bms->fault_latched = true;
    bms_outputs_off(bms);
}

mkr_status_t bms_init(mkr_bms_t *bms)
{
    if (bms == NULL) {
        return MKR_ERR_INVALID;
    }
    (void)memset(bms, 0, sizeof(*bms));
    bms->state = BMS_STATE_STANDBY;
    bms->last_sequence = 0u;
    bms->initialized = true;
    bms_outputs_off(bms);
    return MKR_OK;
}

static bool telemetry_ranges_ok(const mkr_bms_telemetry_t *telemetry, bool *range_error)
{
    bool ok = true;

    if (!((telemetry->pack_v >= 0.0f) && (telemetry->pack_v <= 30.0f)) ||
        !((telemetry->current_a >= -40.0f) && (telemetry->current_a <= 40.0f)) ||
        !((telemetry->cell_temp_c >= -40.0f) && (telemetry->cell_temp_c <= 100.0f)) ||
        !((telemetry->soc_pct >= 0.0f) && (telemetry->soc_pct <= 100.0f)) ||
        !((telemetry->soh_pct >= 0.0f) && (telemetry->soh_pct <= 100.0f))) {
        ok = false;
        *range_error = true;
    }
    return ok;
}

mkr_status_t bms_ingest(mkr_bms_t *bms, const mkr_bms_telemetry_t *telemetry, uint64_t now_us)
{
    bool range_error = false;

    if ((bms == NULL) || !bms->initialized || (telemetry == NULL)) {
        return MKR_ERR_INVALID;
    }
    if (bms_telemetry_crc(telemetry) != telemetry->crc8) {
        bms->crc_errors += 1u;
        return MKR_ERR_CRC;
    }
    if (telemetry->sequence <= bms->last_sequence) {
        bms->sequence_errors += 1u;
        return MKR_ERR_SEQUENCE;
    }
    if (telemetry->timestamp_us > now_us) {
        bms->range_errors += 1u;
        return MKR_ERR_RANGE;
    }
    if ((now_us - telemetry->timestamp_us) >
        ((uint64_t)MKR_BMS_TELEMETRY_TIMEOUT_MS * 1000u)) {
        return MKR_ERR_STALE;
    }
    if (!telemetry_ranges_ok(telemetry, &range_error)) {
        bms->range_errors += 1u;
        return MKR_ERR_RANGE;
    }
    bms->telemetry = *telemetry;
    bms->last_sequence = telemetry->sequence;
    bms->last_rx_us = now_us;
    bms->missed_frames = 0u;
    bms->telemetry_valid = true;
    bms->have_rx = true;

    if (bms->state == BMS_STATE_DISCHARGE) {
        if (telemetry->cell_temp_c >= MKR_BMS_DISCHARGE_CUTOFF_C) {
            bms_latch_fault(bms);
        } else if ((telemetry->cell_temp_c >= MKR_BMS_DISCHARGE_DERATE_C) ||
                   (telemetry->soc_pct < MKR_BMS_RESERVE_SOC_PCT)) {
            bms->state = BMS_STATE_DERATED;
        }
    } else if (bms->state == BMS_STATE_DERATED) {
        if (telemetry->cell_temp_c >= MKR_BMS_DISCHARGE_CUTOFF_C) {
            bms_latch_fault(bms);
        } else if ((telemetry->cell_temp_c < (MKR_BMS_DISCHARGE_DERATE_C - 5.0f)) &&
                   (telemetry->soc_pct >= (MKR_BMS_RESERVE_SOC_PCT + 5.0f))) {
            bms->state = BMS_STATE_DISCHARGE;
        }
    } else if (bms->state == BMS_STATE_CHARGE) {
        if ((telemetry->cell_temp_c < MKR_BMS_CHARGE_MIN_C) ||
            (telemetry->cell_temp_c > MKR_BMS_CHARGE_MAX_C) ||
            (telemetry->pack_v > 25.8f) || (mkr_absf(telemetry->current_a) > 5.0f)) {
            bms_latch_fault(bms);
        }
    }
    return MKR_OK;
}

static void bms_tick(mkr_bms_t *bms, uint64_t now_us)
{
    if (!bms->have_rx) {
        bms->telemetry_valid = false;
        return;
    }
    if ((now_us < bms->last_rx_us) ||
        ((now_us - bms->last_rx_us) >
         ((uint64_t)MKR_BMS_TELEMETRY_TIMEOUT_MS * 1000u))) {
        /* ICD-002: 300 ms timeout. At 10 Hz this is three missed frames. */
        bms->telemetry_valid = false;
        bms->missed_frames = (uint32_t)MKR_BMS_MISSED_FRAMES;
    } else {
        bms->missed_frames = 0u;
        bms->telemetry_valid = true;
    }
}

static bool discharge_temp_ok(float temp_c)
{
    return (temp_c >= -20.0f) && (temp_c <= MKR_BMS_DISCHARGE_CUTOFF_C);
}

/* T05 requires the main contactor closed (precharge complete) before the
 * discharge FET may be enabled. A charge cycle opens the contactor, so a
 * READY state reached from CHARGE is not a valid discharge path. */
static bool discharge_path_ready(const mkr_bms_t *bms)
{
    return bms->contactor_closed && !bms->precharge_enabled;
}

mkr_status_t bms_request_discharge(mkr_bms_t *bms, uint64_t now_us)
{
    if ((bms == NULL) || !bms->initialized) {
        return MKR_ERR_INVALID;
    }
    bms_tick(bms, now_us);
    if ((bms->state != BMS_STATE_STANDBY) && (bms->state != BMS_STATE_READY)) {
        return MKR_ERR_INVALID;
    }
    if (!bms_arming_permitted(bms) || bms->charge_fet) {
        return MKR_ERR_DENIED;
    }
    if (bms->state == BMS_STATE_READY) {
        if (discharge_path_ready(bms)) {
            bms->state = BMS_STATE_DISCHARGE;
            bms->precharge_enabled = false;
            bms->discharge_fet = true;
            bms->charge_fet = false;
            hal_write_pin(HAL_PIN_PRECHARGE_ENABLE, false);
            return MKR_OK;
        }
        /* The contactor is open (for example after charging): run precharge
         * again instead of energising the discharge FET on an open path. */
        bms->state = BMS_STATE_PRECHARGE;
        bms->precharge_start_us = now_us;
        bms->precharge_enabled = true;
        bms->contactor_closed = false;
        bms->discharge_fet = false;
        bms->charge_fet = false;
        hal_write_pin(HAL_PIN_PRECHARGE_ENABLE, true);
        hal_write_pin(HAL_PIN_CONTACTOR_CLOSE, false);
        return MKR_OK;
    }
    bms->state = BMS_STATE_PRECHARGE;
    bms->precharge_start_us = now_us;
    bms->precharge_enabled = true;
    bms->contactor_closed = false;
    bms->discharge_fet = false;
    bms->charge_fet = false;
    hal_write_pin(HAL_PIN_PRECHARGE_ENABLE, true);
    hal_write_pin(HAL_PIN_CONTACTOR_CLOSE, false);
    return MKR_OK;
}

mkr_status_t bms_request_charge(mkr_bms_t *bms, uint64_t now_us)
{
    if ((bms == NULL) || !bms->initialized) {
        return MKR_ERR_INVALID;
    }
    bms_tick(bms, now_us);
    if ((bms->state != BMS_STATE_READY) && (bms->state != BMS_STATE_STANDBY)) {
        return MKR_ERR_INVALID;
    }
    if (!bms->telemetry_valid || bms->fault_latched) {
        return MKR_ERR_DENIED;
    }
    if ((bms->telemetry.cell_temp_c < MKR_BMS_CHARGE_MIN_C) ||
        (bms->telemetry.cell_temp_c > MKR_BMS_CHARGE_MAX_C) ||
        (mkr_absf(bms->telemetry.current_a) > 0.5f)) {
        return MKR_ERR_DENIED;
    }
    bms->state = BMS_STATE_CHARGE;
    bms->discharge_fet = false;
    bms->charge_fet = true;
    bms->contactor_closed = false;
    bms->precharge_enabled = false;
    hal_write_pin(HAL_PIN_PRECHARGE_ENABLE, false);
    hal_write_pin(HAL_PIN_CONTACTOR_CLOSE, false);
    return MKR_OK;
}

mkr_status_t bms_service_entry(mkr_bms_t *bms, bool authorized)
{
    if ((bms == NULL) || !bms->initialized) {
        return MKR_ERR_INVALID;
    }
    if (!authorized) {
        return MKR_ERR_AUTH;
    }
    if (bms->state != BMS_STATE_FAULT_LATCHED) {
        return MKR_ERR_INVALID;
    }
    bms->state = BMS_STATE_SERVICE;
    bms_outputs_off(bms);
    return MKR_OK;
}

mkr_status_t bms_service_complete(mkr_bms_t *bms, bool self_test_pass)
{
    if ((bms == NULL) || !bms->initialized) {
        return MKR_ERR_INVALID;
    }
    if ((bms->state != BMS_STATE_SERVICE) || !self_test_pass) {
        return MKR_ERR_DENIED;
    }
    bms->state = BMS_STATE_STANDBY;
    bms->fault_latched = false;
    bms->missed_frames = 0u;
    bms_outputs_off(bms);
    return MKR_OK;
}

void bms_step(mkr_bms_t *bms, uint64_t now_us, float bus_v, bool load_enable)
{
    if ((bms == NULL) || !bms->initialized) {
        return;
    }
    bms_tick(bms, now_us);
    if (!bms->telemetry_valid &&
        ((bms->state == BMS_STATE_PRECHARGE) || (bms->state == BMS_STATE_READY) ||
         (bms->state == BMS_STATE_DISCHARGE) || (bms->state == BMS_STATE_DERATED) ||
         (bms->state == BMS_STATE_CHARGE))) {
        if (bms->state == BMS_STATE_PRECHARGE) {
            bms_outputs_off(bms);
        }
        bms_latch_fault(bms);
        return;
    }
    switch (bms->state) {
    case BMS_STATE_PRECHARGE:
        if (bms->precharge_enabled &&
            ((now_us - bms->precharge_start_us) >
             ((uint64_t)(MKR_BMS_PRECHARGE_TIMEOUT_S * 1000000.0f)))) {
            bms_latch_fault(bms);
        } else if (bus_v < MKR_BMS_PRECHARGE_MIN_BUS_V) {
            if ((now_us - bms->precharge_start_us) >
                ((uint64_t)(MKR_BMS_PRECHARGE_TIMEOUT_S * 1000000.0f))) {
                bms_latch_fault(bms);
            }
        } else {
            bms->state = BMS_STATE_READY;
            bms->precharge_enabled = false;
            bms->contactor_closed = true;
            hal_write_pin(HAL_PIN_PRECHARGE_ENABLE, false);
            hal_write_pin(HAL_PIN_CONTACTOR_CLOSE, true);
        }
        break;
    case BMS_STATE_READY:
        if (load_enable && bms->telemetry_valid && !bms->fault_latched &&
            discharge_temp_ok(bms->telemetry.cell_temp_c) && discharge_path_ready(bms)) {
            bms->state = BMS_STATE_DISCHARGE;
            bms->discharge_fet = true;
            bms->charge_fet = false;
        }
        break;
    case BMS_STATE_DISCHARGE:
        if (bms->telemetry.cell_temp_c >= MKR_BMS_DISCHARGE_CUTOFF_C) {
            bms_latch_fault(bms);
        } else if (bms->telemetry.soc_pct < MKR_BMS_SAFE_STOP_SOC_PCT) {
            bms_latch_fault(bms);
        } else if (!load_enable) {
            bms->state = BMS_STATE_READY;
            bms->discharge_fet = false;
        } else if ((bms->telemetry.cell_temp_c >= MKR_BMS_DISCHARGE_DERATE_C) ||
                   (bms->telemetry.soc_pct < MKR_BMS_RESERVE_SOC_PCT)) {
            bms->state = BMS_STATE_DERATED;
        }
        break;
    case BMS_STATE_DERATED:
        if (bms->telemetry.cell_temp_c >= MKR_BMS_DISCHARGE_CUTOFF_C) {
            bms_latch_fault(bms);
        } else if (bms->telemetry.soc_pct < MKR_BMS_SAFE_STOP_SOC_PCT) {
            bms_latch_fault(bms);
        } else if (!load_enable) {
            bms->state = BMS_STATE_READY;
            bms->discharge_fet = false;
        } else if ((bms->telemetry.cell_temp_c < (MKR_BMS_DISCHARGE_DERATE_C - 5.0f)) &&
                   (bms->telemetry.soc_pct >= (MKR_BMS_RESERVE_SOC_PCT + 5.0f))) {
            bms->state = BMS_STATE_DISCHARGE;
        }
        break;
    case BMS_STATE_CHARGE:
        if ((mkr_absf(bms->telemetry.current_a) < 0.05f) &&
            (bms->telemetry.pack_v >= 25.2f)) {
            bms->state = BMS_STATE_READY;
            bms->charge_fet = false;
        }
        break;
    case BMS_STATE_FAULT_LATCHED:
    case BMS_STATE_SERVICE:
    case BMS_STATE_OFF:
    case BMS_STATE_SHIP:
    case BMS_STATE_STANDBY:
    case BMS_STATE_COUNT:
    default:
        break;
    }
    if (bms->charge_fet && bms->discharge_fet) {
        bms_latch_fault(bms);
    }
    if (bms->charge_fet) {
        bms->discharge_fet = false;
    }
}

bool bms_health_ok(const mkr_bms_t *bms)
{
    if ((bms == NULL) || !bms->initialized) {
        return false;
    }
    if (!bms->telemetry_valid || bms->fault_latched) {
        return false;
    }
    return (bms->state != BMS_STATE_FAULT_LATCHED) && (bms->state != BMS_STATE_SERVICE) &&
           (bms->state != BMS_STATE_OFF) && (bms->state != BMS_STATE_SHIP);
}

bool bms_arming_permitted(const mkr_bms_t *bms)
{
    if (!bms_health_ok(bms)) {
        return false;
    }
    if (bms->telemetry.soc_pct < 10.0f) {
        return false;
    }
    return discharge_temp_ok(bms->telemetry.cell_temp_c);
}

bool bms_has_payload_authority(const mkr_bms_t *bms)
{
    (void)bms;
    return false;
}

const char *bms_state_name(mkr_bms_state_t state)
{
    switch (state) {
    case BMS_STATE_OFF:
        return "OFF";
    case BMS_STATE_SHIP:
        return "SHIP";
    case BMS_STATE_STANDBY:
        return "STANDBY";
    case BMS_STATE_PRECHARGE:
        return "PRECHARGE";
    case BMS_STATE_READY:
        return "READY";
    case BMS_STATE_DISCHARGE:
        return "DISCHARGE";
    case BMS_STATE_CHARGE:
        return "CHARGE";
    case BMS_STATE_DERATED:
        return "DERATED";
    case BMS_STATE_FAULT_LATCHED:
        return "FAULT_LATCHED";
    case BMS_STATE_SERVICE:
        return "SERVICE";
    case BMS_STATE_COUNT:
    default:
        return "UNKNOWN";
    }
}
