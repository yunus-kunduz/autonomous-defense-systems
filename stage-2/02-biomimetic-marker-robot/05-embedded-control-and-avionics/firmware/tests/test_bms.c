/* SPDX-License-Identifier: MIT */
#include <math.h>
#include <string.h>

#include "mkr_bms.h"
#include "mkr_hal.h"
#include "test_runner.h"
#include "test_support.h"

static mkr_bms_telemetry_t make_telemetry(uint32_t sequence, uint64_t timestamp_us, float pack_v,
                                          float current_a, float temp_c, float soc_pct)
{
    mkr_bms_telemetry_t telemetry;

    (void)memset(&telemetry, 0, sizeof(telemetry));
    telemetry.pack_v = pack_v;
    telemetry.current_a = current_a;
    telemetry.cell_temp_c = temp_c;
    telemetry.soc_pct = soc_pct;
    telemetry.soh_pct = 98.0f;
    telemetry.protection_flags = 0u;
    telemetry.sequence = sequence;
    telemetry.timestamp_us = timestamp_us;
    bms_telemetry_seal(&telemetry);
    return telemetry;
}

static mkr_status_t feed(mkr_bms_t *bms, uint32_t *sequence, uint64_t now_us, float pack_v,
                         float current_a, float temp_c, float soc_pct)
{
    mkr_bms_telemetry_t telemetry;

    *sequence += 1u;
    telemetry = make_telemetry(*sequence, now_us, pack_v, current_a, temp_c, soc_pct);
    return bms_ingest(bms, &telemetry, now_us);
}

static void bring_up_discharge(mkr_bms_t *bms, uint32_t *sequence, uint64_t now_us)
{
    CHECK_EQ_INT(bms_init(bms), MKR_OK);
    CHECK_EQ_INT(feed(bms, sequence, now_us, 22.2f, 0.0f, 25.0f, 80.0f), MKR_OK);
    CHECK_EQ_INT(bms_request_discharge(bms, now_us), MKR_OK);
    bms_step(bms, now_us, 22.2f, true);
    CHECK_EQ_INT(bms->state, BMS_STATE_READY);
    bms_step(bms, now_us, 22.2f, true);
    CHECK_EQ_INT(bms->state, BMS_STATE_DISCHARGE);
    CHECK(bms->discharge_fet);
    CHECK(!bms->charge_fet);
}

void test_bms_crc_and_ingest(void)
{
    mkr_bms_t bms;
    mkr_bms_telemetry_t telemetry;
    uint8_t crc_low_timestamp = 0u;
    uint32_t seq = 0u;
    uint64_t now = 1000000u;

    hal_init();
    CHECK_EQ_INT(bms_init(NULL), MKR_ERR_INVALID);
    CHECK_EQ_INT(bms_init(&bms), MKR_OK);
    CHECK(!bms_health_ok(&bms));
    CHECK(!bms_arming_permitted(&bms));
    CHECK(!bms_has_payload_authority(&bms));
    CHECK(strcmp(bms_state_name(BMS_STATE_STANDBY), "STANDBY") == 0);
    CHECK(strcmp(bms_state_name(BMS_STATE_COUNT), "UNKNOWN") == 0);

    telemetry = make_telemetry(1u, now, 22.2f, 0.0f, 25.0f, 80.0f);
    crc_low_timestamp = telemetry.crc8;
    telemetry = make_telemetry(1u, now + (1ULL << 32), 22.2f, 0.0f, 25.0f, 80.0f);
    CHECK(telemetry.crc8 != crc_low_timestamp);
    telemetry = make_telemetry(1u, now, 22.2f, 0.0f, 25.0f, 80.0f);
    CHECK_EQ_INT(bms_ingest(NULL, &telemetry, now), MKR_ERR_INVALID);
    CHECK_EQ_INT(bms_ingest(&bms, NULL, now), MKR_ERR_INVALID);
    CHECK(telemetry.crc8 == bms_telemetry_crc(&telemetry));
    telemetry.cell_temp_c = 26.0f;
    CHECK_EQ_INT(bms_ingest(&bms, &telemetry, now), MKR_ERR_CRC);
    CHECK_EQ_INT(bms.crc_errors, 1);
    CHECK(!bms.telemetry_valid);
    bms_telemetry_seal(&telemetry);

    /* The same sequence is a replay after the first frame has been accepted. */
    CHECK_EQ_INT(feed(&bms, &seq, now, 22.2f, 0.0f, 25.0f, 80.0f), MKR_OK);
    CHECK_EQ_INT(feed(&bms, &seq, now, 22.2f, 0.0f, 25.0f, 80.0f), MKR_OK);
    CHECK_EQ_INT(bms_ingest(&bms, &bms.telemetry, now), MKR_ERR_SEQUENCE);
    CHECK_EQ_INT(bms.sequence_errors, 1);

    telemetry = make_telemetry(10u, now + 1000u, 22.2f, 0.0f, 25.0f, 80.0f);
    CHECK_EQ_INT(bms_ingest(&bms, &telemetry, now), MKR_ERR_RANGE);
    CHECK_EQ_INT(bms.range_errors, 1);
    telemetry = make_telemetry(10u, now - 300001u, 22.2f, 0.0f, 25.0f, 80.0f);
    CHECK_EQ_INT(bms_ingest(&bms, &telemetry, now), MKR_ERR_STALE);
    telemetry = make_telemetry(10u, now, 31.0f, 0.0f, 25.0f, 80.0f);
    CHECK_EQ_INT(bms_ingest(&bms, &telemetry, now), MKR_ERR_RANGE);
    telemetry = make_telemetry(10u, now, 22.2f, 0.0f, NAN, 80.0f);
    CHECK_EQ_INT(bms_ingest(&bms, &telemetry, now), MKR_ERR_RANGE);
    CHECK_EQ_INT(bms.range_errors, 3);
    CHECK_EQ_INT(feed(&bms, &seq, now, 22.2f, 0.0f, 25.0f, 80.0f), MKR_OK);
    CHECK(bms.telemetry_valid);
    CHECK(bms_health_ok(&bms));
    CHECK(bms_arming_permitted(&bms));

    /* Low SoC or out-of-range temperature inhibits arming, not telemetry. */
    CHECK_EQ_INT(feed(&bms, &seq, now, 22.2f, 0.0f, 25.0f, 9.9f), MKR_OK);
    CHECK(bms_health_ok(&bms));
    CHECK(!bms_arming_permitted(&bms));
    CHECK_EQ_INT(feed(&bms, &seq, now, 22.2f, 0.0f, -20.1f, 80.0f), MKR_OK);
    CHECK(!bms_arming_permitted(&bms));
    CHECK_EQ_INT(feed(&bms, &seq, now, 22.2f, 0.0f, 25.0f, 80.0f), MKR_OK);
    CHECK(bms_arming_permitted(&bms));

    CHECK_EQ_INT(bms_request_charge(&bms, now), MKR_OK);
    CHECK_EQ_INT(bms.state, BMS_STATE_CHARGE);
    CHECK(bms.charge_fet);
    CHECK(!bms.discharge_fet);
    CHECK(!bms.contactor_closed);
    /* -6 A exceeds the 5 A charge current limit even though it is negative. */
    CHECK_EQ_INT(feed(&bms, &seq, now, 24.0f, -6.0f, 25.0f, 80.0f), MKR_OK);
    CHECK_EQ_INT(bms.state, BMS_STATE_FAULT_LATCHED);
    CHECK(bms.fault_latched);
    CHECK(!bms.charge_fet);
    CHECK(!bms.discharge_fet);
}

void test_bms_state_flow(void)
{
    mkr_bms_t bms;
    uint32_t seq = 0u;
    uint64_t now = 1000000u;

    hal_init();
    CHECK_EQ_INT(bms_init(&bms), MKR_OK);
    CHECK_EQ_INT(feed(&bms, &seq, now, 22.2f, 0.0f, 25.0f, 80.0f), MKR_OK);
    CHECK_EQ_INT(bms_request_discharge(&bms, now), MKR_OK);
    CHECK_EQ_INT(bms.state, BMS_STATE_PRECHARGE);
    CHECK(bms.precharge_enabled);
    CHECK(!bms.contactor_closed);
    CHECK(hal_read_pin(HAL_PIN_PRECHARGE_ENABLE));
    CHECK(bms_health_ok(&bms));

    /* Bus not ready: hold precharge up to the timeout while telemetry stays fresh. */
    CHECK_EQ_INT(feed(&bms, &seq, now + 1000000u, 22.2f, 0.0f, 25.0f, 80.0f), MKR_OK);
    bms_step(&bms, now + 1000000u, 10.0f, true);
    CHECK_EQ_INT(bms.state, BMS_STATE_PRECHARGE);
    CHECK_EQ_INT(feed(&bms, &seq, now + 1999999u, 22.2f, 0.0f, 25.0f, 80.0f), MKR_OK);
    bms_step(&bms, now + 1999999u, 10.0f, true);
    CHECK_EQ_INT(bms.state, BMS_STATE_PRECHARGE);
    CHECK_EQ_INT(feed(&bms, &seq, now + 2000001u, 22.2f, 0.0f, 25.0f, 80.0f), MKR_OK);
    bms_step(&bms, now + 2000001u, 10.0f, true);
    CHECK_EQ_INT(bms.state, BMS_STATE_FAULT_LATCHED);
    CHECK(bms.fault_latched);
    CHECK(!bms.precharge_enabled);
    CHECK(!hal_read_pin(HAL_PIN_PRECHARGE_ENABLE));

    /* Successful precharge and discharge cycle. */
    hal_init();
    bms_init(&bms);
    seq = 0u;
    now = 2000000u;
    CHECK_EQ_INT(feed(&bms, &seq, now, 22.2f, 0.0f, 25.0f, 80.0f), MKR_OK);
    CHECK_EQ_INT(bms_request_discharge(&bms, now), MKR_OK);
    bms_step(&bms, now + 50000u, 22.2f, true);
    CHECK_EQ_INT(bms.state, BMS_STATE_READY);
    CHECK(bms.contactor_closed);
    CHECK(!bms.precharge_enabled);
    CHECK(hal_read_pin(HAL_PIN_CONTACTOR_CLOSE));
    CHECK(!hal_read_pin(HAL_PIN_PRECHARGE_ENABLE));
    bms_step(&bms, now + 50000u, 22.2f, true);
    CHECK_EQ_INT(bms.state, BMS_STATE_DISCHARGE);
    CHECK(bms.discharge_fet);
    CHECK(!bms.charge_fet);
    bms_step(&bms, now + 50000u, 22.2f, false);
    CHECK_EQ_INT(bms.state, BMS_STATE_READY);
    CHECK(!bms.discharge_fet);
    CHECK_EQ_INT(bms_request_discharge(&bms, now + 50000u), MKR_OK);
    CHECK_EQ_INT(bms.state, BMS_STATE_DISCHARGE);
    CHECK(bms.discharge_fet);
    CHECK_EQ_INT(bms_request_charge(&bms, now + 50000u), MKR_ERR_INVALID);

    bms_step(&bms, now + 50000u, 22.2f, false);
    CHECK_EQ_INT(bms.state, BMS_STATE_READY);
    CHECK_EQ_INT(bms_request_charge(&bms, now + 50000u), MKR_OK);
    CHECK_EQ_INT(bms.state, BMS_STATE_CHARGE);
    CHECK(bms.charge_fet);
    CHECK(!bms.discharge_fet);
    CHECK(!bms.contactor_closed);
    CHECK_EQ_INT(feed(&bms, &seq, now + 100000u, 25.2f, -1.5f, 25.0f, 90.0f), MKR_OK);
    CHECK_EQ_INT(bms.state, BMS_STATE_CHARGE);
    bms_step(&bms, now + 100000u, 25.2f, false);
    CHECK_EQ_INT(bms.state, BMS_STATE_CHARGE);
    CHECK_EQ_INT(feed(&bms, &seq, now + 200000u, 25.25f, -0.02f, 25.0f, 95.0f), MKR_OK);
    bms_step(&bms, now + 200000u, 25.25f, false);
    CHECK_EQ_INT(bms.state, BMS_STATE_READY);
    CHECK(!bms.charge_fet);
}

void test_bms_faults_and_service(void)
{
    mkr_bms_t bms;
    uint32_t seq = 0u;
    uint64_t now = 3000000u;

    hal_init();
    bring_up_discharge(&bms, &seq, now);

    /* 50 C derates, cooling with hysteresis restores, reserve SoC derates. */
    CHECK_EQ_INT(feed(&bms, &seq, now + 100000u, 22.2f, 10.0f, 52.0f, 80.0f), MKR_OK);
    CHECK_EQ_INT(bms.state, BMS_STATE_DERATED);
    CHECK(bms_health_ok(&bms));
    CHECK_EQ_INT(feed(&bms, &seq, now + 200000u, 22.2f, 10.0f, 46.0f, 80.0f), MKR_OK);
    CHECK_EQ_INT(bms.state, BMS_STATE_DERATED);
    CHECK_EQ_INT(feed(&bms, &seq, now + 300000u, 22.2f, 10.0f, 44.0f, 80.0f), MKR_OK);
    CHECK_EQ_INT(bms.state, BMS_STATE_DISCHARGE);
    CHECK_EQ_INT(feed(&bms, &seq, now + 400000u, 22.2f, 10.0f, 25.0f, 19.0f), MKR_OK);
    CHECK_EQ_INT(bms.state, BMS_STATE_DERATED);
    bms_step(&bms, now + 400000u, 22.2f, true);
    CHECK_EQ_INT(bms.state, BMS_STATE_DERATED);
    CHECK_EQ_INT(feed(&bms, &seq, now + 500000u, 22.2f, 10.0f, 25.0f, 4.9f), MKR_OK);
    CHECK_EQ_INT(bms.state, BMS_STATE_DERATED);
    bms_step(&bms, now + 500000u, 22.2f, true);
    CHECK_EQ_INT(bms.state, BMS_STATE_FAULT_LATCHED);
    CHECK(bms.fault_latched);
    CHECK(!bms.discharge_fet);
    CHECK(!bms.contactor_closed);

    CHECK_EQ_INT(bms_service_entry(&bms, false), MKR_ERR_AUTH);
    CHECK_EQ_INT(bms_service_entry(&bms, true), MKR_OK);
    CHECK_EQ_INT(bms.state, BMS_STATE_SERVICE);
    CHECK_EQ_INT(bms_service_complete(&bms, false), MKR_ERR_DENIED);
    CHECK_EQ_INT(bms.state, BMS_STATE_SERVICE);
    CHECK_EQ_INT(bms_service_complete(&bms, true), MKR_OK);
    CHECK_EQ_INT(bms.state, BMS_STATE_STANDBY);
    CHECK(!bms.fault_latched);
    CHECK(!bms.contactor_closed && !bms.discharge_fet && !bms.charge_fet);
    CHECK_EQ_INT(bms_service_entry(&bms, true), MKR_ERR_INVALID);

    /* Cutoff at 60 C latches immediately on ingest. */
    seq = 0u;
    bring_up_discharge(&bms, &seq, now);
    CHECK_EQ_INT(feed(&bms, &seq, now + 100000u, 22.2f, 5.0f, 60.0f, 80.0f), MKR_OK);
    CHECK_EQ_INT(bms.state, BMS_STATE_FAULT_LATCHED);
    CHECK(bms.fault_latched);
    CHECK(!bms.discharge_fet && !bms.contactor_closed);
    CHECK(!bms_health_ok(&bms));

    /* Charge window is 0..45 C; 46 C latches the charger off. */
    seq = 0u;
    hal_init();
    bms_init(&bms);
    CHECK_EQ_INT(feed(&bms, &seq, now, 22.2f, 0.0f, 25.0f, 80.0f), MKR_OK);
    CHECK_EQ_INT(bms_request_charge(&bms, now), MKR_OK);
    CHECK_EQ_INT(feed(&bms, &seq, now + 100000u, 24.0f, -1.0f, 46.0f, 80.0f), MKR_OK);
    CHECK_EQ_INT(bms.state, BMS_STATE_FAULT_LATCHED);
    CHECK(!bms.charge_fet);
}

void test_bms_telemetry_loss(void)
{
    mkr_bms_t bms;
    uint32_t seq = 0u;
    uint64_t now = 4000000u;

    hal_init();
    bring_up_discharge(&bms, &seq, now);
    CHECK(bms.telemetry_valid);
    bms_step(&bms, now + 300000u, 22.2f, true);
    CHECK(bms.telemetry_valid);
    CHECK_EQ_INT(bms.state, BMS_STATE_DISCHARGE);
    bms_step(&bms, now + 300001u, 22.2f, true);
    CHECK(!bms.telemetry_valid);
    CHECK_EQ_INT(bms.missed_frames, MKR_BMS_MISSED_FRAMES);
    CHECK_EQ_INT(bms.state, BMS_STATE_FAULT_LATCHED);
    CHECK(bms.fault_latched);
    CHECK(!bms.discharge_fet);
    CHECK(!bms.contactor_closed);
    CHECK(!hal_read_pin(HAL_PIN_CONTACTOR_CLOSE));
    CHECK(!bms_health_ok(&bms));
    CHECK(!bms_arming_permitted(&bms));
}

void test_bms_discharge_requires_contactor(void)
{
    mkr_bms_t bms;
    uint32_t seq = 0u;
    uint64_t now = 5000000u;

    hal_init();
    CHECK_EQ_INT(bms_init(&bms), MKR_OK);
    CHECK_EQ_INT(feed(&bms, &seq, now, 22.2f, 0.0f, 25.0f, 80.0f), MKR_OK);
    CHECK_EQ_INT(bms_request_charge(&bms, now), MKR_OK);
    CHECK_EQ_INT(bms.state, BMS_STATE_CHARGE);
    CHECK(!bms.contactor_closed);
    CHECK(!hal_read_pin(HAL_PIN_CONTACTOR_CLOSE));

    /* Charge complete returns to READY with the main contactor still open. */
    CHECK_EQ_INT(feed(&bms, &seq, now + 100000u, 25.2f, -0.02f, 25.0f, 95.0f), MKR_OK);
    bms_step(&bms, now + 100000u, 25.2f, false);
    CHECK_EQ_INT(bms.state, BMS_STATE_READY);
    CHECK(!bms.charge_fet);
    CHECK(!bms.contactor_closed);

    /* T05: load enable must not enable the discharge FET while the main
     * contactor is open. */
    CHECK_EQ_INT(feed(&bms, &seq, now + 200000u, 25.2f, -0.02f, 25.0f, 95.0f), MKR_OK);
    bms_step(&bms, now + 200000u, 25.2f, true);
    CHECK_EQ_INT(bms.state, BMS_STATE_READY);
    CHECK(!bms.discharge_fet);

    /* A READY discharge request with an open contactor re-runs precharge
     * instead of energising the FET on an open path. */
    CHECK_EQ_INT(bms_request_discharge(&bms, now + 200000u), MKR_OK);
    CHECK_EQ_INT(bms.state, BMS_STATE_PRECHARGE);
    CHECK(bms.precharge_enabled);
    CHECK(!bms.discharge_fet);
    CHECK(hal_read_pin(HAL_PIN_PRECHARGE_ENABLE));

    /* Precharge completion closes the contactor; only then may the FET turn on. */
    CHECK_EQ_INT(feed(&bms, &seq, now + 250000u, 25.2f, 0.0f, 25.0f, 95.0f), MKR_OK);
    bms_step(&bms, now + 250000u, 22.2f, true);
    CHECK_EQ_INT(bms.state, BMS_STATE_READY);
    CHECK(bms.contactor_closed);
    CHECK(!bms.discharge_fet);
    CHECK_EQ_INT(feed(&bms, &seq, now + 300000u, 25.2f, 0.0f, 25.0f, 95.0f), MKR_OK);
    bms_step(&bms, now + 300000u, 22.2f, true);
    CHECK_EQ_INT(bms.state, BMS_STATE_DISCHARGE);
    CHECK(bms.discharge_fet);
}
