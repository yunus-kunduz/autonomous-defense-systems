# Encrypted Datalink and Link Manager

- **Baseline:** P7 (2026-12-18), revision P7-RevA
- **Status:** Host-reference protocol model only; uses a reference AEAD stand-in, not validated AES-256-GCM, and contains no RF or field measurement
- **Related:** [P7 README](../README.md), [Failsafe, RTH and beacon](../failsafe/failsafe_rth_beacon.md), [`mission_parameters.json`](../data/mission_parameters.json), [`link_events.csv`](../data/link_events.csv)

## 1. Scope and boundary

The datalink layer carries authenticated operator commands (HOLD, RTH, E-STOP, RESUME, ARM_REQUEST, APPROVAL_STEP_1, APPROVAL_STEP_2, INHIBIT) and telemetry between the operator station and the robot. It is responsible for frame integrity, replay/freshness checks, command authorization and link-health reporting. It has **no direct release authority**: `ARM_REQUEST` and approval commands are handoff inputs to the P7 authority state machine and the P5 single placement gate; the link manager cannot energize the payload, and it has no emission-evasion or hidden-communication mode. All operation is visible and non-covert; EIRP, duty cycle and range are bounded configuration targets subject to spectrum approval, not measured emissions. The P7 link layer is a protocol-state host reference; it is not integrated with a radio transceiver, antenna, MCU or SoC.

## 2. Frame and reference AEAD stand-in

The reference frame contains a versioned header (`version`, `device_id`, `epoch`, `seq`, `timestamp_ms`), header-bound associated data, a 12-byte nonce, encrypted payload, a 16-byte authentication tag and a whole-body CRC-32. Keys are 32 bytes per device, with an epoch counter that increments on rotation. The maximum protocol payload is 128 bytes; the modelled telemetry/command frame is 64 bytes.

**Important honesty statement:** the host generator does **not** implement AES-256-GCM. `REFERENCE_AEAD_STANDIN_NOT_AES_GCM` is a deterministic stdlib stand-in combining a SHA-256 counter-mode keystream with an HMAC-SHA256 truncated to 16 bytes over AAD, nonce and ciphertext, plus CRC-32. It exists to exercise frame-integrity and protocol-state logic only and provides **no cryptographic validation claim**. The real firmware implementation must use a validated AES-256-GCM library on target as tracked by OA-13; P5 did not implement it and P7 does not claim it.

| Frame field | Size / value |
| :--- | :--- |
| Key | 32 bytes per device, epoch-bound |
| Nonce | 12 bytes |
| Authentication tag | 16 bytes (stand-in truncation) |
| CRC | 32 bits |
| Max payload | 128 bytes |
| Modelled frame | 64 bytes |
| Telemetry rate | 2 Hz (500 ms period, limit ≤500 ms) |
| Command rate / link model | 10 Hz |

`LK1_aead_frame_integrity` (seed 731) encrypts/decrypts a 30-byte command payload: ciphertext differs from plaintext, roundtrip equals plaintext, the 32/12/16-byte key/nonce/tag sizes match, `aes_gcm_validation` is false, and **5/5 tamper cases are rejected** — tampered tag, tampered ciphertext, wrong device key and tampered header AAD return `AUTH_FAILED` after CRC is recomputed to isolate the AEAD check, while corrupt CRC returns `CRC_MISMATCH` at the framing layer.

## 3. Replay, key lifecycle and link-manager results

`LK2_replay_stale_unauthorized_reject` (seed 732) sends 10 valid sequence-numbered commands at 100 ms spacing and accepts **10/10**. It then rejects **8/8 attack cases** and logs each event in [`link_events.csv`](../data/link_events.csv): replayed sequence (`REPLAY_DETECTED`), duplicate frame (`DUPLICATE_FRAME`), stale timestamp (`STALE_COMMAND`; command timeout 1000 ms), future timestamp beyond the 100 ms clock-skew limit (`FUTURE_TIMESTAMP`), unlisted operation (`UNAUTHORIZED_COMMAND`), mismatched session (`SESSION_MISMATCH`), tampered tag (`AUTH_FAILED`) and corrupt CRC (`CRC_MISMATCH`). The replay window is 64 sequence numbers. Rejection never falls back to an unauthenticated parse and never forwards a command to the authority or gate.

`LK3_key_rotation_revocation_zeroization` (seed 733) verifies **50/50** epoch-1 frames before rotation, accepts a new epoch-2 frame under the rotated key, rejects the old epoch with `KEY_EPOCH_STALE`, rejects a revoked device with `KEY_REVOKED`, and rejects use of an all-zero zeroized key with `KEY_ZEROIZED_OR_INVALID`. These are state-machine checks in Python; physical key storage, secure element zeroization time (≤1 s target) and tamper backup-domain behavior remain unimplemented and are tracked by OA-13 and P8.

| Scenario | Check | Result | Status |
| :--- | :--- | :--- | :--- |
| `LK1_aead_frame_integrity` | Roundtrip + 5 tamper cases | 5/5 rejected; stand-in, not AES-GCM validation | PASS |
| `LK2_replay_stale_unauthorized_reject` | 10 valid commands + 8 attack cases | 10/10 accepted, 8/8 rejected | PASS |
| `LK3_key_rotation_revocation_zeroization` | 50 epoch-1 frames, epoch 2, stale epoch, revocation, zeroized key | 50/50, all negative cases rejected | PASS |

## 4. Link health, duty cycle and latency

`LK4_link_health_hopping_duty_latency` (seed 734) runs 200 frames at 10 Hz (20 s) with modelled RSSI −78 dBm ± 2 dB, 1 % packet-loss probability, command latency 180 ms ± 15 ms jitter, and a 16-channel hop sequence constrained to change channel every frame. Seeded realization: 200/200 frames delivered (0 lost), mean RSSI −77.99 dBm, mean latency **179.52 ms** (≤500 ms), delivery score 1.0, latency score 0.641, signal score 0.7337 and aggregate health score **0.8437** (threshold ≥0.70). All **16/16** channels are used, consecutive channels differ, and all channels are in range 0–15. Telemetry period is **500 ms** (limit ≤500 ms).

The duty-cycle calculation uses 10 Hz × 64 bytes × 8 bits / 250 kbit/s = **2.048 %** (limit ≤5 %). Nominal EIRP is **18.0 dBm** (limit ≤20 dBm) and nominal range is **500.0 m** (design target ≥500 m). Telemetry freshness, command acknowledgement (≤500 ms target) and link-loss timeout (10 s, see [Failsafe](../failsafe/failsafe_rth_beacon.md)) are configured from the same parameter file. The health score at 0.8437 reflects the synthetic seed; it is not a measured RF link budget, and the 1 % loss model happened to deliver all 200 frames under this seed.

## 5. Limitations and not-executed scope

This is a **host-reference protocol model only**: not AES-256-GCM, not a radio, not a spectrum measurement, not a penetration test, not a regulatory approval and not field evidence. No transceiver, antenna, frequency synthesizer, spectrum analyzer, interference source, jamming test, RF range test, key-storage hardware, secure element or tamper test was used. Channel hopping is a seeded integer sequence, not an FHSS timing/synchronization model; range, duty cycle and EIRP are configured design targets and are **not measured emissions**; the 1 % packet-loss and RSSI/latency distributions are synthetic. No RF bench, HIL, environmental, EMC or field test was executed; **no bench or field evidence exists**. Real AES-256-GCM integration, key lifecycle/zeroization in hardware, regulatory spectrum review, coexistence/EMC and penetration testing remain open (OA-13, OA-17, RISK-014, RISK-020).
