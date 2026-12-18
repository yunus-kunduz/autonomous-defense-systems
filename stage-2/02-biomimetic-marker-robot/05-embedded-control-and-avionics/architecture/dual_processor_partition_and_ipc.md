# Dual-Processor Partition and IPC Design (P5)

- **Baseline:** P5 (2026-12-18), revision P5-RevA
- **Status:** Design complete for the P5 baseline; MCU-side framing, validation and heartbeat supervision verified on host only. SoC-side Linux service, SPI peripheral driver, target timing and HIL are **not executed**.
- **Related:** [Firmware architecture](firmware_architecture.md), [ICD](../../02-architecture/icd/icd.md), [ICD signals](../../02-architecture/icd/icd_signals.csv), [Software architecture](../../02-architecture/software-architecture/software_architecture.md), [PCB design intent](../electronics/pcb_design_intent.md)

## 1. Partition principle

The robot is split into an **authoritative real-time MCU domain** (STM32H743/H747-class, Arm Cortex-M7) and an **advisory application SoC domain** (Jetson Orin Nano or NXP i.MX8-class, Linux). The partition is enforced electrically and in software:

| Function | Real-time MCU | Application SoC | Operator station |
| :--- | :--- | :--- | :--- |
| Motor enable, brake, 18-joint PWM/command | **Owns** | None (no electrical path) | None |
| Single placement gate, latch rail request, one-hot cell drivers | **Owns** (only `payload_gate.c`) | None (no shared chip-select or latch path) | Requests and approves; cannot bypass gate or arm switch |
| BMS ingest, precharge/contactor handshake, charge/discharge requests | **Owns** interface | None | Displays health only |
| Watchdog, safe-state latching, E-stop/tamper/bay supervision | **Owns** | None | E-stop/hold/RTH request via encrypted link |
| Perception, SLAM/VIO, obstacle/person detection, site confidence, route/velocity advisory | Validates and limits every request | **Computes advisory only** | Display/confirmation |
| Mission/site planning proposals, RTH candidate | Accepts within MCU safety limits | **Computes advisory only** | Operator approval |
| Logging of safety events, approvals, releases, tamper, faults | **Owns** safety log | Reads telemetry | Exports via service session |
| Firmware update and service session | Authenticated local service only; not in P5 baseline | Signed OS/container update only | None |

The SoC cannot energise the latch rail, select a cell, enable motors or clear a latched fault. Loss, compromise or reset of the SoC degrades to a safe stop, never to an uncontrolled release.

## 2. Physical and logical interfaces

| Interface | Signals | Direction | Protocol / electrical intent | P5 status |
| :--- | :--- | :--- | :--- | :--- |
| SPI IPC | SCLK, MOSI, MISO, NSS, DRDY | Bidirectional, MCU slave / SoC master | Mode 0, 8 MHz planned, 16-byte header + payload + CRC-32 | Framing/validation host-tested; target SPI and SoC service not executed |
| SoC heartbeat/ownership | `SOC_HEARTBEAT` (ICD-021), ownership line (ICD-024) | SoC → MCU; MCU → SoC | 10 Hz square wave sampled by MCU; MCU asserts ownership when actuators are under its control | HAL pins mapped in target design; target not executed |
| BMS telemetry | `BMS_TELEMETRY` (ICD-002) | BMS → MCU | I²C 400 kHz, 10 Hz, CRC-8, 300 ms timeout | Host BMS model tested; hardware not executed |
| Leg controllers | CAN-FD ×6 (ICD-008/009 command/state) | MCU ↔ leg controllers | 5 Mbit/s, 200 Hz command/state frames | Architecture allocation only; CAN driver not in P5 host baseline |
| Sensors / radio / GNSS | SPI/I²C/UART | Sensor/radio → MCU or SoC as allocated in P2 | See P2 ICD | Not executed |

No SoC peripheral shares the latch-driver chip-select, cell-driver lines or motor-enable hardware path. The only bridge from the SoC into the safety domain is the validated SPI IPC plus the heartbeat GPIO; both are fail-closed inputs.

## 3. IPC frame format and validation

All values are little-endian. A frame is:

| Offset (bytes) | Size | Field | Rule |
| :---: | :---: | :--- | :--- |
| 0 | 2 | Magic `0x4D 0x4B` (`MK`) | Exact match required |
| 2 | 1 | Version (`1`) | Must equal `MKR_IPC_VERSION` |
| 3 | 1 | Message type | `TELEMETRY=1`, `ADVISORY=2`, `SITE_STATUS=3` (reserved), `ACK=4` (reserved) |
| 4 | 2 | Sequence | 16-bit unsigned; newer only when forward delta is 1..`0x7FFF`; replay and duplicates rejected |
| 6 | 2 | Payload length | Must equal remaining payload length and be ≤ 42 bytes |
| 8 | 8 | Timestamp (µs) | 64-bit monotonic MCU time; not in the future; age ≤ 100 ms for advisory acceptance |
| 16 | N | Payload | Typed layout by message type; N ≤ 42 |
| 16+N | 4 | CRC-32 | CRC-32/ISO-HDLC over header + payload |

Header size is **16 bytes**, CRC size **4 bytes**, maximum payload **42 bytes**, maximum frame **64 bytes**, giving a 62-byte worst-case frame within the 64-byte limit. Decoding rejects wrong magic, wrong version, truncated/overlong length, payload > 42 bytes and CRC mismatch. Sequence and timestamp checks are applied on receive; invalid frames increment `invalid_frames`, `crc_errors` or `sequence_errors` counters and never update advisory state.

### 3.1 Advisory payload (16 bytes, SoC → MCU)

| Offset | Type | Field | Valid range |
| :---: | :--- | :--- | :--- |
| 0 | float32 | `velocity_limit_m_s` | 0.0–0.6 m/s; further clamped by active config `max_velocity_m_s` |
| 4 | float32 | `site_confidence` | 0.0–1.0 |
| 8 | float32 | `clearance_m` | 0.0–3.0 m |
| 12 | uint16 | `site_id` | 0–4095 |
| 14 | uint16 | `flags` | Mask `0x00FF`: site verified, perception valid, localization valid, obstacle clear, authority valid, RTH requested, hold requested, approval present |

Out-of-range values, unknown flag bits, non-fresh timestamps, replayed sequence numbers, malformed length or CRC errors invalidate the advisory. An advisory is advisory only: the MCU placement gate still requires its own 11 interlocks and the SoC cannot assert the latch rail or a cell driver.

### 3.2 Telemetry payload (24 bytes, MCU → SoC)

| Offset | Type | Field |
| :---: | :--- | :--- |
| 0 | float32 | `pose_x_m` |
| 4 | float32 | `pose_y_m` |
| 8 | float32 | `yaw_rad` |
| 12 | float32 | `velocity_m_s` |
| 16 | float32 | `battery_soc_pct` |
| 20 | uint8 | `gate_state` (`SM-PG-001`) |
| 21 | uint8 | `mission_state` |
| 22 | uint8 | `payload_count` |
| 23 | uint8 | `fault_flags` |

Telemetry is read-only display/planning data. It never grants authority.

### 3.3 Message contract

| Message | Direction | Rate | Payload | Frame | Bandwidth | Timeout | Status |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | :--- |
| `ADVISORY` | SoC → MCU | 50 Hz | 16 B | 36 B | 1,800 B/s (14.4 kbit/s) | 100 ms | Implemented and host-tested |
| `TELEMETRY` | MCU → SoC | 50 Hz | 24 B | 44 B | 2,200 B/s (17.6 kbit/s) | 100 ms | Implemented and host-tested |
| `SITE_STATUS` | SoC → MCU | reserved | 24 B layout reserved | 44 B | 0 | — | Typed enum reserved for P6/P8; not encoded in P5 |
| `ACK` | MCU → SoC | reserved | 8 B layout reserved | 28 B | 0 | — | Typed enum reserved for P6/P8; not encoded in P5 |

Implemented IPC bandwidth is **4,000 B/s = 32.0 kbit/s**, **0.4 %** of the planned 8 Mbit/s SPI clock, leaving large headroom for the reserved frames and retries. Timings and sizes are also in [`p5_ipc_contract.csv`](../data/p5_ipc_contract.csv).

## 4. Heartbeat, freshness and failure handling

| Supervision item | Setting | Margin / rule | Failure response |
| :--- | :--- | :--- | :--- |
| Advisory frame freshness | 100 ms timeout (ICD-023) | 80 ms margin over the 20 ms 50 Hz period (5 frames per timeout) | Advisory invalid; MCU stops motion and latches `APP_FAULT_SOC` in `ACTIVE` |
| Advisory timestamp age | ≤ 100 ms | Future timestamp rejected | Frame discarded |
| Sequence | 16-bit monotonic, forward delta < 0x8000 | Duplicate/replay/old rejected | Frame discarded, `sequence_errors` incremented |
| SoC heartbeat GPIO | ≥ 2 edges in any 300 ms window at 10 Hz (ICD-021) | 100 ms edge margin (3 edges nominal vs 2 required) | `ipc_supervise()` marks SoC not alive; `ACTIVE` latches `APP_FAULT_SOC` |
| Heartbeat timeout | 300 ms | Three missed 10 Hz edges | Safe stop; latch rail removed via gate cancel |
| BMS telemetry | 300 ms at 10 Hz (ICD-002) | Three missed frames = 300 ms | BMS telemetry invalid; active states latch fault and remove outputs |
| SoC reset / power loss | Heartbeat stops, SPI frames stop | Both paths fail-closed independently | MCU holds safe state; no auto-arm on re-link |

Heartbeat edges are stored as a four-entry ring initialised to `UINT64_MAX` so empty slots are ignored. A heartbeat edge after a 300 ms gap clears liveness; liveness requires at least two timestamped edges inside the 300 ms window. The MCU never accepts an advisory merely because SPI traffic exists: both heartbeat liveness and a fresh valid advisory are required for `ACTIVE` operation.

## 5. Boot, ownership and authority handover

1. **MCU boot:** secure boot verification (P8/P9 target flow; not implemented in P5 host firmware) → hardware self-test → configuration validation/atomic commit → BMS init → gate `SAFE_LOCKED` → `IDLE_SAFE`. Motor driver is disabled and braked; latch rail and all cell drivers are off.
2. **SoC boot:** signed OS/container boot on Linux → starts perception/planning → begins 10 Hz heartbeat pattern and 50 Hz advisory frames. The SoC cannot request actuators directly; it only publishes advisory frames.
3. **Ownership:** the MCU asserts the ownership line only after its own safety checks pass and it is in `ACTIVE`; the SoC inhibits motion requests when ownership is inactive.
4. **Handover to `ACTIVE`:** MCU requires live SoC heartbeat, valid fresh advisory, valid configuration, BMS arming permission, healthy E-stop/tamper/bay and gate `SAFE_LOCKED`, then requests BMS discharge and enables motors. Gait phase is reset and scales by `velocity_limit / nominal_speed` (clamped 0–1).
5. **Loss of SoC:** heartbeat or advisory loss faults the MCU to safe stop, motors disabled/braked, gate cancel, latch rail off. Relink does not auto-arm; a new operator/MCU arming sequence is required.
6. **Placement:** the SoC's site-confidence and flags feed gate inputs only as advisory evidence. All 11 gate interlocks, physical arm switch sensing, local stationary stance, HITL approval, freshness and hardware rail continuity remain MCU-owned and fail-closed.

## 6. Protocol timing and load analysis

- Hyperperiod of the 50 Hz advisory/telemetry and 10 Hz heartbeat is 100 ms. Five advisory and five telemetry frames are expected per 100 ms, plus one heartbeat edge per 100 ms.
- Planned SPI clock 8 MHz supports 8 Mbit/s; 32 kbit/s payload+overhead is 0.4 % load. At 8 MHz a 44-byte frame takes about 44 µs on the wire; even with driver overhead the 400 µs link task budget and 20 ms frame period leave ample margin. This is an analytical estimate, not a measured SPI transfer time.
- The 100 ms frame timeout equals five 50 Hz periods; the 300 ms heartbeat timeout equals three 10 Hz periods. No timeout is shorter than the nominal frame/edge interval, avoiding single-jitter false trips while remaining within P2's ≤ 200 ms safe-stop allocation after detection.

## 7. Security and non-covert constraints

- The SoC advisory channel is authenticated only at frame integrity level (CRC-32) in this P5 baseline. Cryptographic authentication, AES-256-GCM link framing, signed boot/update and key lifecycle are P2 requirements but **not implemented in the P5 firmware baseline**; they are carried as P5 open actions and must be verified before field use.
- The MCU accepts no debug or test frame that bypasses the placement gate; there is no second release path.
- The IPC and HAL contain no emission-evasion, hidden-placement, destructive anti-tamper or hazardous-payload function. Tamper response is limited to zeroizing keys, safe-locking and latching `FAULT_LOCKED`.
