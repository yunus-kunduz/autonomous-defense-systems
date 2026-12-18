/* SPDX-License-Identifier: MIT
 * Typed, versioned, CRC-32 framed SPI IPC between application SoC and MCU.
 *
 * The SoC sends advisory requests only. The MCU owns all actuator and payload
 * authority; stale, replayed, malformed or out-of-range frames are discarded
 * and invalidate the advisory state fail-closed.
 */
#ifndef MKR_IPC_H
#define MKR_IPC_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "mkr_config.h"
#include "mkr_types.h"

#define MKR_IPC_MAGIC0 0x4Du
#define MKR_IPC_MAGIC1 0x4Bu
#define MKR_IPC_HEADER_BYTES 16u
#define MKR_IPC_CRC_BYTES 4u
#define MKR_IPC_ADVISORY_PAYLOAD_BYTES 16u
#define MKR_IPC_TELEMETRY_PAYLOAD_BYTES 24u
#define MKR_IPC_MAX_PAYLOAD_BYTES 42u

#define MKR_IPC_FLAG_SITE_VERIFIED 0x0001u
#define MKR_IPC_FLAG_PERCEPTION_VALID 0x0002u
#define MKR_IPC_FLAG_LOCALIZATION_VALID 0x0004u
#define MKR_IPC_FLAG_OBSTACLE_CLEAR 0x0008u
#define MKR_IPC_FLAG_AUTHORITY_VALID 0x0010u
#define MKR_IPC_FLAG_RTH_REQUESTED 0x0020u
#define MKR_IPC_FLAG_HOLD_REQUESTED 0x0040u
#define MKR_IPC_FLAG_APPROVAL_PRESENT 0x0080u
#define MKR_IPC_FLAG_MASK 0x00FFu

typedef enum {
    MKR_IPC_MSG_TELEMETRY = 1,
    MKR_IPC_MSG_ADVISORY = 2,
    MKR_IPC_MSG_SITE_STATUS = 3,
    MKR_IPC_MSG_ACK = 4
} mkr_ipc_msg_type_t;

typedef struct {
    mkr_ipc_msg_type_t type;
    uint16_t sequence;
    uint64_t timestamp_us;
    uint8_t payload_length;
    uint8_t payload[MKR_IPC_MAX_PAYLOAD_BYTES];
} mkr_ipc_frame_t;

typedef struct {
    float velocity_limit_m_s;
    float site_confidence;
    float clearance_m;
    uint16_t site_id;
    uint16_t flags;
} mkr_ipc_advisory_t;

typedef struct {
    float pose_x_m;
    float pose_y_m;
    float yaw_rad;
    float velocity_m_s;
    float battery_soc_pct;
    uint8_t gate_state;
    uint8_t mission_state;
    uint8_t payload_count;
    uint8_t fault_flags;
} mkr_ipc_telemetry_t;

typedef struct {
    bool initialized;
    bool have_rx;
    uint16_t last_rx_seq;
    mkr_time_us_t last_rx_us;
    mkr_ipc_advisory_t advisory;
    bool advisory_valid;
    bool have_hb_edge;
    bool last_hb_level;
    mkr_time_us_t hb_edges[4];
    uint32_t hb_edge_index;
    bool soc_alive;
    uint32_t soc_loss_events;
    uint32_t frames_ok;
    uint32_t crc_errors;
    uint32_t sequence_errors;
    uint32_t range_errors;
    uint32_t stale_events;
    uint32_t invalid_frames;
} mkr_ipc_t;

void ipc_init(mkr_ipc_t *ipc, uint64_t now_us);
size_t ipc_encode_frame(uint8_t *out, size_t out_capacity, const mkr_ipc_frame_t *frame);
mkr_status_t ipc_decode_frame(const uint8_t *data, size_t length, mkr_ipc_frame_t *frame);
size_t ipc_pack_advisory_frame(uint16_t sequence, uint64_t timestamp_us,
                               const mkr_ipc_advisory_t *advisory, uint8_t *out,
                               size_t out_capacity);
size_t ipc_pack_telemetry_frame(uint16_t sequence, uint64_t timestamp_us,
                                const mkr_ipc_telemetry_t *telemetry, uint8_t *out,
                                size_t out_capacity);
mkr_status_t ipc_rx_frame(mkr_ipc_t *ipc, const uint8_t *data, size_t length, uint64_t now_us);
mkr_status_t ipc_heartbeat_edge(mkr_ipc_t *ipc, bool level, uint64_t now_us);
void ipc_supervise(mkr_ipc_t *ipc, uint64_t now_us);
bool ipc_soc_alive(const mkr_ipc_t *ipc);
bool ipc_advisory_valid(const mkr_ipc_t *ipc);
const mkr_ipc_advisory_t *ipc_advisory(const mkr_ipc_t *ipc);

#endif /* MKR_IPC_H */
