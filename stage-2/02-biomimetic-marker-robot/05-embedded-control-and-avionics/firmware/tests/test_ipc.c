/* SPDX-License-Identifier: MIT */
#include <math.h>
#include <string.h>

#include "mkr_ipc.h"
#include "test_runner.h"
#include "test_support.h"

static mkr_ipc_advisory_t valid_advisory(void)
{
    mkr_ipc_advisory_t advisory;

    advisory.velocity_limit_m_s = 0.30f;
    advisory.site_confidence = 0.92f;
    advisory.clearance_m = 1.25f;
    advisory.site_id = 42u;
    advisory.flags = MKR_IPC_FLAG_SITE_VERIFIED | MKR_IPC_FLAG_LOCALIZATION_VALID;
    return advisory;
}

static mkr_status_t pack_and_rx(mkr_ipc_t *ipc, uint16_t sequence, uint64_t timestamp_us,
                               const mkr_ipc_advisory_t *advisory, uint64_t now_us)
{
    uint8_t frame[64];
    size_t length = ipc_pack_advisory_frame(sequence, timestamp_us, advisory, frame,
                                            sizeof(frame));

    CHECK(length > 0u);
    CHECK(length <= MKR_IPC_MAX_FRAME_BYTES);
    return ipc_rx_frame(ipc, frame, length, now_us);
}

void test_ipc_codec(void)
{
    mkr_ipc_frame_t frame;
    mkr_ipc_frame_t decoded;
    mkr_ipc_telemetry_t telemetry;
    mkr_ipc_advisory_t advisory = valid_advisory();
    uint8_t buffer[80];
    uint8_t small[12];
    size_t length = 0u;
    (void)memset(&frame, 0, sizeof(frame));
    frame.type = MKR_IPC_MSG_ADVISORY;
    frame.sequence = 0x1234u;
    frame.timestamp_us = 0x0102030405060708u;
    frame.payload_length = 4u;
    frame.payload[0] = 0xDEu;
    frame.payload[1] = 0xADu;
    frame.payload[2] = 0xBEu;
    frame.payload[3] = 0xEFu;
    length = ipc_encode_frame(buffer, sizeof(buffer), &frame);
    CHECK_EQ_INT(length, MKR_IPC_HEADER_BYTES + 4u + MKR_IPC_CRC_BYTES);
    CHECK_EQ_INT(buffer[0], MKR_IPC_MAGIC0);
    CHECK_EQ_INT(buffer[1], MKR_IPC_MAGIC1);
    CHECK_EQ_INT(buffer[2], MKR_IPC_VERSION);
    CHECK_EQ_INT(buffer[3], MKR_IPC_MSG_ADVISORY);
    CHECK_EQ_INT(buffer[4], 0x34);
    CHECK_EQ_INT(buffer[5], 0x12);
    CHECK_EQ_INT(buffer[6], 4);
    CHECK_EQ_INT(buffer[7], 0);
    CHECK_EQ_INT(buffer[8], 0x08);
    CHECK_EQ_INT(buffer[15], 0x01);
    CHECK_EQ_INT(buffer[MKR_IPC_HEADER_BYTES], 0xDE);
    CHECK_EQ_INT(buffer[MKR_IPC_HEADER_BYTES + 3u], 0xEF);
    CHECK_EQ_INT(ipc_decode_frame(buffer, length, &decoded), MKR_OK);
    CHECK_EQ_INT(decoded.type, MKR_IPC_MSG_ADVISORY);
    CHECK_EQ_INT(decoded.sequence, 0x1234u);
    CHECK_EQ_INT(decoded.timestamp_us, 0x0102030405060708u);
    CHECK_EQ_INT(decoded.payload_length, 4);
    CHECK(memcmp(decoded.payload, frame.payload, 4u) == 0);

    CHECK_EQ_INT(ipc_encode_frame(buffer, sizeof(buffer), NULL), 0);
    CHECK_EQ_INT(ipc_encode_frame(NULL, sizeof(buffer), &frame), 0);
    CHECK_EQ_INT(ipc_encode_frame(small, sizeof(small), &frame), 0);
    frame.payload_length = (uint8_t)(MKR_IPC_MAX_PAYLOAD_BYTES + 1u);
    CHECK_EQ_INT(ipc_encode_frame(buffer, sizeof(buffer), &frame), 0);
    frame.payload_length = 4u;
    CHECK_EQ_INT(ipc_decode_frame(NULL, length, &decoded), MKR_ERR_INVALID);
    CHECK_EQ_INT(ipc_decode_frame(buffer, length, NULL), MKR_ERR_INVALID);
    CHECK_EQ_INT(ipc_decode_frame(buffer, length - 1u, &decoded), MKR_ERR_INVALID);
    buffer[0] = 0u;
    CHECK_EQ_INT(ipc_decode_frame(buffer, length, &decoded), MKR_ERR_INVALID);
    buffer[0] = MKR_IPC_MAGIC0;
    buffer[2] = 2u;
    CHECK_EQ_INT(ipc_decode_frame(buffer, length, &decoded), MKR_ERR_INVALID);
    buffer[2] = MKR_IPC_VERSION;
    buffer[6] = 43u;
    CHECK_EQ_INT(ipc_decode_frame(buffer, length, &decoded), MKR_ERR_INVALID);
    buffer[6] = 4u;
    buffer[length - 1u] ^= 0x01u;
    CHECK_EQ_INT(ipc_decode_frame(buffer, length, &decoded), MKR_ERR_CRC);

    length = ipc_pack_advisory_frame(7u, 1000u, &advisory, buffer, sizeof(buffer));
    CHECK_EQ_INT(length, MKR_IPC_HEADER_BYTES + MKR_IPC_ADVISORY_PAYLOAD_BYTES +
                            MKR_IPC_CRC_BYTES);
    CHECK_EQ_INT(ipc_pack_advisory_frame(7u, 1000u, NULL, buffer, sizeof(buffer)), 0);
    CHECK_EQ_INT(ipc_pack_advisory_frame(7u, 1000u, &advisory, buffer, 8u), 0);
    CHECK_EQ_INT(ipc_decode_frame(buffer, length, &decoded), MKR_OK);
    CHECK_EQ_INT(decoded.payload_length, MKR_IPC_ADVISORY_PAYLOAD_BYTES);

    (void)memset(&telemetry, 0, sizeof(telemetry));
    telemetry.pose_x_m = 1.5f;
    telemetry.pose_y_m = -2.5f;
    telemetry.yaw_rad = 0.25f;
    telemetry.velocity_m_s = 0.33f;
    telemetry.battery_soc_pct = 72.0f;
    telemetry.gate_state = 3u;
    telemetry.mission_state = 2u;
    telemetry.payload_count = 7u;
    telemetry.fault_flags = 0u;
    length = ipc_pack_telemetry_frame(8u, 2000u, &telemetry, buffer, sizeof(buffer));
    CHECK_EQ_INT(length, MKR_IPC_HEADER_BYTES + MKR_IPC_TELEMETRY_PAYLOAD_BYTES +
                            MKR_IPC_CRC_BYTES);
    CHECK_EQ_INT(ipc_pack_telemetry_frame(8u, 2000u, NULL, buffer, sizeof(buffer)), 0);
    CHECK_EQ_INT(ipc_decode_frame(buffer, length, &decoded), MKR_OK);
    CHECK_EQ_INT(decoded.type, MKR_IPC_MSG_TELEMETRY);
    CHECK_EQ_INT(decoded.payload_length, MKR_IPC_TELEMETRY_PAYLOAD_BYTES);
    CHECK_EQ_INT(decoded.payload[20], 3);
    CHECK_EQ_INT(decoded.payload[22], 7);
}

void test_ipc_validation(void)
{
    mkr_ipc_t ipc;
    mkr_ipc_advisory_t advisory = valid_advisory();
    mkr_ipc_advisory_t bad;
    mkr_ipc_telemetry_t telemetry;
    mkr_ipc_frame_t frame;
    uint8_t buffer[80];
    uint8_t corrupt[80];
    size_t length = 0u;
    const mkr_ipc_advisory_t *received = NULL;
    uint64_t now = 5000000u;

    ipc_init(&ipc, now);
    CHECK(!ipc_soc_alive(&ipc));
    CHECK(!ipc_advisory_valid(&ipc));
    CHECK(ipc_advisory(&ipc) == NULL);
    CHECK_EQ_INT(ipc_rx_frame(NULL, buffer, 10u, now), MKR_ERR_INVALID);

    CHECK_EQ_INT(pack_and_rx(&ipc, 1u, now - 10000u, &advisory, now), MKR_OK);
    CHECK(ipc_advisory_valid(&ipc));
    CHECK(ipc.frames_ok == 1u);
    received = ipc_advisory(&ipc);
    CHECK(received != NULL);
    if (received != NULL) {
        CHECK_NEAR(received->velocity_limit_m_s, 0.30f, 1.0e-6);
        CHECK_NEAR(received->site_confidence, 0.92f, 1.0e-6);
        CHECK_NEAR(received->clearance_m, 1.25f, 1.0e-6);
        CHECK_EQ_INT(received->site_id, 42);
        CHECK_EQ_INT(received->flags,
                     MKR_IPC_FLAG_SITE_VERIFIED | MKR_IPC_FLAG_LOCALIZATION_VALID);
    }

    CHECK_EQ_INT(pack_and_rx(&ipc, 1u, now, &advisory, now), MKR_ERR_SEQUENCE);
    CHECK(!ipc_advisory_valid(&ipc));
    CHECK_EQ_INT(ipc.sequence_errors, 1);
    CHECK_EQ_INT(pack_and_rx(&ipc, 0u, now, &advisory, now), MKR_ERR_SEQUENCE);
    CHECK_EQ_INT(pack_and_rx(&ipc, 2u, now + 1u, &advisory, now), MKR_ERR_RANGE);
    CHECK_EQ_INT(ipc.range_errors, 1);
    CHECK_EQ_INT(pack_and_rx(&ipc, 2u, now - 100001u, &advisory, now), MKR_ERR_STALE);
    CHECK_EQ_INT(ipc.stale_events, 1);
    CHECK(!ipc_advisory_valid(&ipc));
    CHECK_EQ_INT(pack_and_rx(&ipc, 2u, now - 100000u, &advisory, now), MKR_OK);
    CHECK(ipc_advisory_valid(&ipc));
    CHECK_EQ_INT(ipc_rx_frame(&ipc, NULL, 10u, now), MKR_ERR_INVALID);
    CHECK(!ipc_advisory_valid(&ipc));

    /* All advisory fields are range-checked fail-closed. */
    bad = valid_advisory();
    bad.velocity_limit_m_s = -0.01f;
    CHECK_EQ_INT(pack_and_rx(&ipc, 3u, now, &bad, now), MKR_ERR_RANGE);
    bad = valid_advisory();
    bad.velocity_limit_m_s = 0.61f;
    CHECK_EQ_INT(pack_and_rx(&ipc, 3u, now, &bad, now), MKR_ERR_RANGE);
    bad = valid_advisory();
    bad.velocity_limit_m_s = NAN;
    CHECK_EQ_INT(pack_and_rx(&ipc, 3u, now, &bad, now), MKR_ERR_RANGE);
    bad = valid_advisory();
    bad.site_confidence = 1.01f;
    CHECK_EQ_INT(pack_and_rx(&ipc, 3u, now, &bad, now), MKR_ERR_RANGE);
    bad = valid_advisory();
    bad.clearance_m = 3.01f;
    CHECK_EQ_INT(pack_and_rx(&ipc, 3u, now, &bad, now), MKR_ERR_RANGE);
    bad = valid_advisory();
    bad.site_id = 4096u;
    CHECK_EQ_INT(pack_and_rx(&ipc, 3u, now, &bad, now), MKR_ERR_RANGE);
    bad = valid_advisory();
    bad.flags = 0x0100u;
    CHECK_EQ_INT(pack_and_rx(&ipc, 3u, now, &bad, now), MKR_ERR_RANGE);
    CHECK(ipc.range_errors >= 7u);
    CHECK(!ipc_advisory_valid(&ipc));

    /* Boundary values are accepted. */
    bad = valid_advisory();
    bad.velocity_limit_m_s = 0.0f;
    bad.site_confidence = 0.0f;
    bad.clearance_m = 0.0f;
    bad.site_id = 0u;
    bad.flags = 0u;
    CHECK_EQ_INT(pack_and_rx(&ipc, 4u, now, &bad, now), MKR_OK);
    bad.velocity_limit_m_s = 0.6f;
    bad.site_confidence = 1.0f;
    bad.clearance_m = 3.0f;
    bad.site_id = 4095u;
    bad.flags = MKR_IPC_FLAG_MASK;
    CHECK_EQ_INT(pack_and_rx(&ipc, 5u, now, &bad, now), MKR_OK);

    /* Telemetry frames from the SoC direction are not accepted as advisory. */
    (void)memset(&telemetry, 0, sizeof(telemetry));
    length = ipc_pack_telemetry_frame(6u, now, &telemetry, buffer, sizeof(buffer));
    CHECK_EQ_INT(ipc_rx_frame(&ipc, buffer, length, now), MKR_ERR_INVALID);
    CHECK(!ipc_advisory_valid(&ipc));
    CHECK_EQ_INT(ipc.frames_ok, 4);

    /* CRC and framing errors invalidate the advisory state. */
    length = ipc_pack_advisory_frame(6u, now, &advisory, buffer, sizeof(buffer));
    (void)memcpy(corrupt, buffer, length);
    corrupt[length - 1u] ^= 0x80u;
    CHECK_EQ_INT(ipc_rx_frame(&ipc, corrupt, length, now), MKR_ERR_CRC);
    CHECK_EQ_INT(ipc.crc_errors, 1);
    CHECK(!ipc_advisory_valid(&ipc));
    CHECK_EQ_INT(ipc_rx_frame(&ipc, buffer, length - 1u, now), MKR_ERR_INVALID);
    CHECK_EQ_INT(ipc.invalid_frames, 3);

    /* Sequence wrap-around is accepted; zero and half-range jumps are not. */
    ipc_init(&ipc, now);
    CHECK_EQ_INT(pack_and_rx(&ipc, 65534u, now, &advisory, now), MKR_OK);
    CHECK_EQ_INT(pack_and_rx(&ipc, 1u, now, &advisory, now), MKR_OK);
    CHECK_EQ_INT(pack_and_rx(&ipc, 32769u, now, &advisory, now), MKR_ERR_SEQUENCE);

    /* Decode accepts any type, but rx only accepts advisory. */
    (void)memset(&frame, 0, sizeof(frame));
    frame.type = MKR_IPC_MSG_ACK;
    frame.sequence = 9u;
    frame.timestamp_us = now;
    frame.payload_length = MKR_IPC_ADVISORY_PAYLOAD_BYTES;
    (void)memset(frame.payload, 0, sizeof(frame.payload));
    length = ipc_encode_frame(buffer, sizeof(buffer), &frame);
    CHECK(length > 0u);
    CHECK_EQ_INT(ipc_rx_frame(&ipc, buffer, length, now), MKR_ERR_INVALID);
}

void test_ipc_heartbeat(void)
{
    mkr_ipc_t ipc;
    mkr_ipc_advisory_t advisory = valid_advisory();
    uint64_t now = 0u;

    ipc_init(&ipc, 0u);
    CHECK(!ipc_soc_alive(&ipc));
    ipc_supervise(&ipc, 0u);
    CHECK(!ipc_soc_alive(&ipc));
    CHECK_EQ_INT(ipc.soc_loss_events, 0);

    CHECK_EQ_INT(ipc_heartbeat_edge(&ipc, false, 100000u), MKR_OK);
    CHECK(!ipc_soc_alive(&ipc));
    CHECK_EQ_INT(ipc_heartbeat_edge(&ipc, true, 200000u), MKR_OK);
    CHECK(ipc_soc_alive(&ipc));
    CHECK_EQ_INT(ipc_heartbeat_edge(&ipc, true, 250000u), MKR_OK);
    CHECK_EQ_INT(ipc.hb_edge_index, 2);
    CHECK(ipc_soc_alive(&ipc));

    ipc_supervise(&ipc, 500001u);
    CHECK(!ipc_soc_alive(&ipc));
    CHECK_EQ_INT(ipc.soc_loss_events, 1);
    CHECK_EQ_INT(ipc_heartbeat_edge(&ipc, false, 510000u), MKR_OK);
    CHECK(!ipc_soc_alive(&ipc));
    CHECK_EQ_INT(ipc_heartbeat_edge(&ipc, true, 520000u), MKR_OK);
    CHECK(ipc_soc_alive(&ipc));
    CHECK_EQ_INT(ipc_heartbeat_edge(&ipc, true, 530000u), MKR_OK);
    CHECK_EQ_INT(ipc.hb_edge_index, 4);
    ipc_supervise(&ipc, 800001u);
    CHECK(ipc_soc_alive(&ipc));
    ipc_supervise(&ipc, 820001u);
    CHECK(!ipc_soc_alive(&ipc));
    CHECK_EQ_INT(ipc.soc_loss_events, 2);
    CHECK_EQ_INT(ipc_heartbeat_edge(NULL, true, 0u), MKR_ERR_INVALID);
    ipc_supervise(NULL, 0u);

    /* Advisory ages out independently of the heartbeat. */
    ipc_init(&ipc, now);
    CHECK_EQ_INT(pack_and_rx(&ipc, 1u, now, &advisory, now), MKR_OK);
    ipc_supervise(&ipc, now + 100000u);
    CHECK(ipc_advisory_valid(&ipc));
    ipc_supervise(&ipc, now + 100001u);
    CHECK(!ipc_advisory_valid(&ipc));
    CHECK_EQ_INT(ipc.stale_events, 1);
    ipc_supervise(&ipc, now + 200000u);
    CHECK_EQ_INT(ipc.stale_events, 1);
}
