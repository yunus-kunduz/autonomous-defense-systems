/* SPDX-License-Identifier: MIT */
#include "mkr_ipc.h"

#include <string.h>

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

static void put_u64_le(uint8_t *dst, uint64_t value)
{
    uint8_t index = 0u;
    for (index = 0u; index < 8u; ++index) {
        dst[index] = (uint8_t)((value >> (8u * (uint64_t)index)) & 0xFFu);
    }
}

static uint16_t get_u16_le(const uint8_t *src)
{
    return (uint16_t)((uint16_t)src[0] | (uint16_t)((uint16_t)src[1] << 8));
}

static uint32_t get_u32_le(const uint8_t *src)
{
    return (uint32_t)src[0] | ((uint32_t)src[1] << 8) | ((uint32_t)src[2] << 16) |
           ((uint32_t)src[3] << 24);
}

static uint64_t get_u64_le(const uint8_t *src)
{
    uint64_t value = 0u;
    uint8_t index = 0u;
    for (index = 0u; index < 8u; ++index) {
        value |= ((uint64_t)src[index]) << (8u * (uint64_t)index);
    }
    return value;
}

static void put_float_le(uint8_t *dst, float value)
{
    uint32_t bits = 0u;
    (void)memcpy(&bits, &value, sizeof(bits));
    put_u32_le(dst, bits);
}

static float get_float_le(const uint8_t *src)
{
    uint32_t bits = get_u32_le(src);
    float value = 0.0f;
    (void)memcpy(&value, &bits, sizeof(value));
    return value;
}

void ipc_init(mkr_ipc_t *ipc, uint64_t now_us)
{
    size_t index = 0u;

    if (ipc == NULL) {
        return;
    }
    (void)memset(ipc, 0, sizeof(*ipc));
    for (index = 0u; index < 4u; ++index) {
        ipc->hb_edges[index] = UINT64_MAX;
    }
    ipc->last_rx_us = now_us;
    ipc->initialized = true;
}

size_t ipc_encode_frame(uint8_t *out, size_t out_capacity, const mkr_ipc_frame_t *frame)
{
    size_t total = 0u;
    uint32_t crc = 0u;

    if ((out == NULL) || (frame == NULL) || (frame->payload_length > MKR_IPC_MAX_PAYLOAD_BYTES)) {
        return 0u;
    }
    total = (size_t)MKR_IPC_HEADER_BYTES + (size_t)frame->payload_length +
            (size_t)MKR_IPC_CRC_BYTES;
    if (out_capacity < total) {
        return 0u;
    }
    out[0] = MKR_IPC_MAGIC0;
    out[1] = MKR_IPC_MAGIC1;
    out[2] = (uint8_t)MKR_IPC_VERSION;
    out[3] = (uint8_t)frame->type;
    put_u16_le(&out[4], frame->sequence);
    put_u16_le(&out[6], (uint16_t)frame->payload_length);
    put_u64_le(&out[8], frame->timestamp_us);
    if (frame->payload_length > 0u) {
        (void)memcpy(&out[MKR_IPC_HEADER_BYTES], frame->payload, frame->payload_length);
    }
    crc = mkr_crc32(out, (size_t)MKR_IPC_HEADER_BYTES + (size_t)frame->payload_length);
    put_u32_le(&out[total - (size_t)MKR_IPC_CRC_BYTES], crc);
    return total;
}

mkr_status_t ipc_decode_frame(const uint8_t *data, size_t length, mkr_ipc_frame_t *frame)
{
    uint16_t payload_length = 0u;
    uint32_t expected_crc = 0u;
    uint32_t actual_crc = 0u;
    size_t total = 0u;

    if ((data == NULL) || (frame == NULL)) {
        return MKR_ERR_INVALID;
    }
    if (length < ((size_t)MKR_IPC_HEADER_BYTES + (size_t)MKR_IPC_CRC_BYTES)) {
        return MKR_ERR_INVALID;
    }
    if ((data[0] != MKR_IPC_MAGIC0) || (data[1] != MKR_IPC_MAGIC1)) {
        return MKR_ERR_INVALID;
    }
    if (data[2] != (uint8_t)MKR_IPC_VERSION) {
        return MKR_ERR_INVALID;
    }
    payload_length = get_u16_le(&data[6]);
    if ((payload_length > (uint16_t)MKR_IPC_MAX_PAYLOAD_BYTES) ||
        (length != ((size_t)MKR_IPC_HEADER_BYTES + (size_t)payload_length +
                    (size_t)MKR_IPC_CRC_BYTES))) {
        return MKR_ERR_INVALID;
    }
    total = (size_t)MKR_IPC_HEADER_BYTES + (size_t)payload_length;
    expected_crc = get_u32_le(&data[total]);
    actual_crc = mkr_crc32(data, total);
    if (expected_crc != actual_crc) {
        return MKR_ERR_CRC;
    }
    (void)memset(frame, 0, sizeof(*frame));
    frame->type = (mkr_ipc_msg_type_t)data[3];
    frame->sequence = get_u16_le(&data[4]);
    frame->timestamp_us = get_u64_le(&data[8]);
    frame->payload_length = (uint8_t)payload_length;
    if (payload_length > 0u) {
        (void)memcpy(frame->payload, &data[MKR_IPC_HEADER_BYTES], payload_length);
    }
    return MKR_OK;
}

size_t ipc_pack_advisory_frame(uint16_t sequence, uint64_t timestamp_us,
                               const mkr_ipc_advisory_t *advisory, uint8_t *out,
                               size_t out_capacity)
{
    mkr_ipc_frame_t frame;

    if (advisory == NULL) {
        return 0u;
    }
    (void)memset(&frame, 0, sizeof(frame));
    frame.type = MKR_IPC_MSG_ADVISORY;
    frame.sequence = sequence;
    frame.timestamp_us = timestamp_us;
    frame.payload_length = (uint8_t)MKR_IPC_ADVISORY_PAYLOAD_BYTES;
    put_float_le(&frame.payload[0], advisory->velocity_limit_m_s);
    put_float_le(&frame.payload[4], advisory->site_confidence);
    put_float_le(&frame.payload[8], advisory->clearance_m);
    put_u16_le(&frame.payload[12], advisory->site_id);
    put_u16_le(&frame.payload[14], advisory->flags);
    return ipc_encode_frame(out, out_capacity, &frame);
}

size_t ipc_pack_telemetry_frame(uint16_t sequence, uint64_t timestamp_us,
                                const mkr_ipc_telemetry_t *telemetry, uint8_t *out,
                                size_t out_capacity)
{
    mkr_ipc_frame_t frame;

    if (telemetry == NULL) {
        return 0u;
    }
    (void)memset(&frame, 0, sizeof(frame));
    frame.type = MKR_IPC_MSG_TELEMETRY;
    frame.sequence = sequence;
    frame.timestamp_us = timestamp_us;
    frame.payload_length = (uint8_t)MKR_IPC_TELEMETRY_PAYLOAD_BYTES;
    put_float_le(&frame.payload[0], telemetry->pose_x_m);
    put_float_le(&frame.payload[4], telemetry->pose_y_m);
    put_float_le(&frame.payload[8], telemetry->yaw_rad);
    put_float_le(&frame.payload[12], telemetry->velocity_m_s);
    put_float_le(&frame.payload[16], telemetry->battery_soc_pct);
    frame.payload[20] = telemetry->gate_state;
    frame.payload[21] = telemetry->mission_state;
    frame.payload[22] = telemetry->payload_count;
    frame.payload[23] = telemetry->fault_flags;
    return ipc_encode_frame(out, out_capacity, &frame);
}

static bool advisory_range_ok(const mkr_ipc_advisory_t *advisory)
{
    if (!((advisory->velocity_limit_m_s >= 0.0f) && (advisory->velocity_limit_m_s <= 0.6f))) {
        return false;
    }
    if (!((advisory->site_confidence >= 0.0f) && (advisory->site_confidence <= 1.0f))) {
        return false;
    }
    if (!((advisory->clearance_m >= 0.0f) && (advisory->clearance_m <= 3.0f))) {
        return false;
    }
    if (advisory->site_id > 4095u) {
        return false;
    }
    if ((advisory->flags & (uint16_t)(~MKR_IPC_FLAG_MASK)) != 0u) {
        return false;
    }
    return true;
}

static bool sequence_is_newer(uint16_t sequence, uint16_t previous)
{
    uint16_t delta = (uint16_t)(sequence - previous);
    return (delta != 0u) && (delta < 0x8000u);
}

mkr_status_t ipc_rx_frame(mkr_ipc_t *ipc, const uint8_t *data, size_t length, uint64_t now_us)
{
    mkr_ipc_frame_t frame;
    mkr_status_t status = MKR_OK;

    if ((ipc == NULL) || !ipc->initialized) {
        return MKR_ERR_INVALID;
    }
    status = ipc_decode_frame(data, length, &frame);
    if (status != MKR_OK) {
        if (status == MKR_ERR_CRC) {
            ipc->crc_errors += 1u;
        } else {
            ipc->invalid_frames += 1u;
        }
        ipc->advisory_valid = false;
        return status;
    }
    if ((frame.type != MKR_IPC_MSG_ADVISORY) ||
        (frame.payload_length != (uint8_t)MKR_IPC_ADVISORY_PAYLOAD_BYTES)) {
        ipc->invalid_frames += 1u;
        ipc->advisory_valid = false;
        return MKR_ERR_INVALID;
    }
    if ((frame.sequence == 0u) ||
        (ipc->have_rx && !sequence_is_newer(frame.sequence, ipc->last_rx_seq))) {
        ipc->sequence_errors += 1u;
        ipc->advisory_valid = false;
        return MKR_ERR_SEQUENCE;
    }
    if (frame.timestamp_us > now_us) {
        ipc->range_errors += 1u;
        ipc->advisory_valid = false;
        return MKR_ERR_RANGE;
    }
    if ((now_us - frame.timestamp_us) > ((uint64_t)MKR_IPC_FRAME_TIMEOUT_MS * 1000u)) {
        ipc->stale_events += 1u;
        ipc->advisory_valid = false;
        return MKR_ERR_STALE;
    }
    {
        mkr_ipc_advisory_t advisory;
        advisory.velocity_limit_m_s = get_float_le(&frame.payload[0]);
        advisory.site_confidence = get_float_le(&frame.payload[4]);
        advisory.clearance_m = get_float_le(&frame.payload[8]);
        advisory.site_id = get_u16_le(&frame.payload[12]);
        advisory.flags = get_u16_le(&frame.payload[14]);
        if (!advisory_range_ok(&advisory)) {
            ipc->range_errors += 1u;
            ipc->advisory_valid = false;
            return MKR_ERR_RANGE;
        }
        ipc->advisory = advisory;
    }
    ipc->have_rx = true;
    ipc->last_rx_seq = frame.sequence;
    ipc->last_rx_us = now_us;
    ipc->advisory_valid = true;
    ipc->frames_ok += 1u;
    return MKR_OK;
}

static bool heartbeat_window_valid(const mkr_ipc_t *ipc, uint64_t now_us)
{
    uint32_t count = 0u;
    uint32_t index = 0u;
    uint64_t window_us = (uint64_t)MKR_IPC_HEARTBEAT_TIMEOUT_MS * 1000u;

    for (index = 0u; index < 4u; ++index) {
        if (ipc->hb_edges[index] == UINT64_MAX) {
            continue;
        }
        if ((now_us >= ipc->hb_edges[index]) &&
            ((now_us - ipc->hb_edges[index]) <= window_us)) {
            count += 1u;
        }
    }
    return count >= 2u;
}

mkr_status_t ipc_heartbeat_edge(mkr_ipc_t *ipc, bool level, uint64_t now_us)
{
    if ((ipc == NULL) || !ipc->initialized) {
        return MKR_ERR_INVALID;
    }
    if (ipc->have_hb_edge && (level == ipc->last_hb_level)) {
        return MKR_OK;
    }
    ipc->have_hb_edge = true;
    ipc->last_hb_level = level;
    ipc->hb_edges[ipc->hb_edge_index % 4u] = now_us;
    ipc->hb_edge_index += 1u;
    ipc->soc_alive = heartbeat_window_valid(ipc, now_us);
    return MKR_OK;
}

void ipc_supervise(mkr_ipc_t *ipc, uint64_t now_us)
{
    bool alive = false;

    if ((ipc == NULL) || !ipc->initialized) {
        return;
    }
    alive = heartbeat_window_valid(ipc, now_us);
    if (ipc->soc_alive && !alive) {
        ipc->soc_loss_events += 1u;
    }
    ipc->soc_alive = alive;
    if (ipc->have_rx &&
        ((now_us < ipc->last_rx_us) ||
         ((now_us - ipc->last_rx_us) > ((uint64_t)MKR_IPC_FRAME_TIMEOUT_MS * 1000u)))) {
        if (ipc->advisory_valid) {
            ipc->stale_events += 1u;
        }
        ipc->advisory_valid = false;
    }
}

bool ipc_soc_alive(const mkr_ipc_t *ipc)
{
    return (ipc != NULL) && ipc->initialized && ipc->soc_alive;
}

bool ipc_advisory_valid(const mkr_ipc_t *ipc)
{
    return (ipc != NULL) && ipc->initialized && ipc->advisory_valid;
}

const mkr_ipc_advisory_t *ipc_advisory(const mkr_ipc_t *ipc)
{
    if ((ipc == NULL) || !ipc->initialized || !ipc->advisory_valid) {
        return NULL;
    }
    return &ipc->advisory;
}
