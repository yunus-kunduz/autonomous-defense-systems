# Interface Control Document (ICD) — P2 Baseline

- **Baseline:** P2 (2026-12-18)
- **Status:** Preliminary interface baseline for PDR; pinouts, connector part numbers, and electrical/mechanical tolerances are finalized in P3/P4/P5
- **Machine-readable companion:** [`icd_signals.csv`](icd_signals.csv) (33 controlled signals/interfaces)
- **Related:** [System architecture](../system-architecture/system_architecture.md), [Electrical architecture](../electrical-architecture/electrical_avionics_architecture.md), [State machines](../state-machines/state-machines.md)

## 1. Purpose and control rules

This ICD is the single controlled list of interfaces between the robot hardware, software components, payload, and external operator. Every interface row has a source, destination, units/format, range/states, rate, maximum latency, timeout, safety relevance, and default fail-safe action. Interface changes require configuration control and re-validation of affected requirements and state-machine guards.

Safety-relevant interfaces default to the listed fail-safe action on timeout, invalid data, or loss of the sender. No interface other than the single placement gate path (`CMP-PAY` → `LATCH_PULSE`, ICD-018) can energise a payload cell actuator. The payload latch rail is additionally gated in hardware by the physical arm switch (ICD-004/005/007).

## 2. Mechanical interfaces

| Interface | Mating items | Baseline allocation | Verification status |
| :--- | :--- | :--- | :--- |
| Stowed body envelope | HW-CHASSIS, HW-LEG (folded) | ≤ 300 × 250 × 180 mm; ground clearance ≥ 40 mm (nominal 60 mm) | P3 CAD / P9 inspection; not executed |
| Leg-to-chassis mounts | HW-LEG ↔ HW-CHASSIS | 6 identical mounts at 60°; keyed dowel + positive-locked fastener | P3 drawing; not executed |
| Payload bay and cassette | HW-PAYLOAD ↔ HW-CHASSIS | Guided bottom/forward bay for 8 nominal cells (6–12 supported); bay-closed switch; gasket | P3 CAD; not executed |
| Marker cell seat | HW-MARKER ↔ HW-PAYLOAD | ≤ 150 × 30 × 16 mm folded cell envelope; ID tag, presence/lock sensor flags, latch engagement | P3 CAD; not executed |
| Electronics tray / thermal | HW-MCU, HW-SOC, HW-POWER, HW-RADIO, HW-SENSORS ↔ HW-CHASSIS | Standoffs, thermal pads to chassis, connector panel | P3/P4 thermal; not executed |
| E-stop and arm switch | HW-ESTOP, arm switch ↔ chassis | Visible, reachable, guarded; arm switch keyed/guard, two poles | P3/P5; not executed |
| Battery bay | HW-BATT ↔ HW-CHASSIS | Replaceable pack, retention latch, sealed keyed connector, NTC | P3/P4; not executed |
| Service/status panel | External ↔ robot | IP67 data/power connectors, sealed service USB-C/UART, status LEDs/beeper | P3/P5; not executed |

## 3. Power interfaces

| Interface | Signal(s) | Electrical allocation | Fail-safe rule |
| :--- | :--- | :--- | :--- |
| Battery input | ICD-001 `VBAT_PACK`, ICD-002 `BMS_TELEMETRY` | 18.0–25.2 V; 15 A continuous, 30 A peak; fuse + BMS | BMS/fuse opens on fault; arming inhibited on invalid telemetry |
| Motor rail | ICD-003 `VMOT_RAIL` | 18.0–25.2 V; 30 A peak | Main contactor opens on E-stop/watchdog/power loss within ≤ 200 ms |
| Latch rail | ICD-004 `VLATCH_RAIL`, ICD-005 `VLATCH_ENABLE` | 18.0–25.2 V (or regulated equivalent); ≤ 0.5 A active cell; ≤ 1.0 s pulse | Physical arm switch AND MCU enable; rail unpowered in SAFE_LOCKED |
| Regulated logic rails | Internal 12 V / 5 V / 3.3 V / 1.8 V; ICD-033 `POWER_RAIL_STATUS` | Allocated per P4 budget; isolated/decoupled per domain | Brownout removes motor and latch rail power; latches stay closed |
| E-stop loop | ICD-006 `ESTOP_LOOP` | Dual-channel hardware loop; dry contact/safety relay | Open loop drops contactors; local reset required |

## 4. Data interfaces

- **Actuator bus:** CAN-FD 5 Mbit/s between HW-MCU and six leg controllers (ICD-008/009/010), 200 Hz, CRC + rolling counter, 10 ms timeout.
- **MCU sensors:** SPI IMU (ICD-011), I2C/UART proximity ring (ICD-012), I2C environmental (ICD-013), SPI tamper (ICD-014), UART GNSS (ICD-025).
- **SoC sensors:** MIPI CSI-2 camera (ICD-026), Ethernet/SPI LiDAR/ToF (ICD-027).
- **MCU↔SoC IPC:** SPI 8 MHz framed CRC-32 (ICD-022/023), heartbeat and ownership GPIO (ICD-021/024), 50 Hz, 100 ms timeout, 300 ms heartbeat-detection window.
- **Radio link:** HW-RADIO ↔ HW-MCU UART/SPI at 20 Hz (ICD-028); operator-station commands/approvals (ICD-029) and telemetry (ICD-030); link-loss timeout 10 s; approval countdown default 30 s.
- **Service/log:** authenticated USB-C/service UART (ICD-031), status indicators (ICD-032).

## 5. Payload and interlock interfaces

Release interlocks are evaluated in `CMP-PAY` at 50 Hz and continuously held until the pulse completes. All of the following interfaces must be valid simultaneously before `APPROVAL_PENDING -> RELEASE_READY`:

- ICD-004/005: latch rail present and MCU enable consistent with hardware AND gate; ICD-007: physical arm switch ARMED; ICD-006: E-stop loop closed.
- ICD-015/016/017/020: target cell present, locked, uniquely identified, and bay closed/sealed.
- ICD-018/019: one-hot target driver selected and release confirmed by presence change within ≤ 2.0 s; unconfirmed release or extra removal → FAULT_LOCKED.
- ICD-012/013/014/011/002/025/022/023/028/029: proximity/clearance, environment/seal, tamper clear, localization valid, BMS in limits, authority/link valid, HITL/HOTL approval valid and unexpired, and stationary stance.

### 5.1 Interface signal table (from `icd_signals.csv`)

| ID | Signal | Interface | Source → Destination | Range / states | Rate (Hz) | Timeout (ms) | Safety | Default on timeout/invalid |
| :--- | :--- | :--- | :--- | :--- | :---: | :---: | :---: | :--- |
| ICD-001 | VBAT_PACK | Power harness J1 | HW-BATT → HW-POWER | 18.0-25.2 V; 15 A continuous, 30 A peak (BMS-limited) | 0 | 0 | yes | BMS opens discharge FET; main contactor opens; payload locks closed |
| ICD-002 | BMS_TELEMETRY | I2C 400 kHz | HW-BATT → HW-MCU | 0-30 V; -30..+30 A; -40..+100 degC; 0-100 %; bit flags | 10 | 300 | yes | Inhibit arming/placement; trigger RETURNING or SAFE_STOP |
| ICD-003 | VMOT_RAIL | Power distribution | HW-POWER → HW-ACTUATORS | 18.0-25.2 V; 30 A peak | 0 | 0 | yes | Contactor opens; motors de-energised/braked |
| ICD-004 | VLATCH_RAIL | Power distribution | HW-POWER → HW-PAYLOAD | 18.0-25.2 V (or 12 V regulated); <=0.5 A per active cell | 0 | 0 | yes | Rail de-energised; all latches closed |
| ICD-005 | VLATCH_ENABLE | Discrete logic + hardware AND gate | HW-MCU → HW-POWER | 0 = off; 1 = enabled only in APPROVAL_PENDING..RELEASE_READY | 50 | 20 | yes | Hardware AND gate removes rail power |
| ICD-006 | ESTOP_LOOP | Dual-channel hardware safety loop | HW-ESTOP → HW-POWER | Run = closed; Stop = open | 0 | 0 | yes | Contactors open within <=200 ms; motors unpowered; payload latched |
| ICD-007 | ARM_SWITCH_STATE | Discrete | HW-PAYLOAD → HW-MCU | 0 = SAFE; 1 = ARMED | 50 | 40 | yes | Treat as SAFE; remove rail; enter SAFE_LOCKED |
| ICD-008 | JOINT_CMD | CAN-FD 5 Mbit/s | HW-MCU → HW-ACTUATORS | Positions inside joint limits; \|vel\| <= 8 rad/s; torque <= actuator limit; 200 Hz | 200 | 10 | yes | Leg node brakes per safe state; MCU enters GAIT_FAULT |
| ICD-009 | JOINT_STATE | CAN-FD 5 Mbit/s | HW-ACTUATORS → HW-MCU | pos -pi..pi; \|vel\| <= 10 rad/s; current 0-10 A; temp -40..125 degC | 200 | 10 | yes | Missing node -> GAIT_FAULT / SAFE_STOP |
| ICD-010 | FOOT_FORCE | CAN-FD via leg controller | HW-SENSORS → HW-MCU | 0-50 N; contact valid bit; 200 Hz | 200 | 10 | yes | No swing without valid contact; SAFE_LOWER on loss |
| ICD-011 | IMU_DATA | SPI | HW-SENSORS → HW-MCU | accel +/-16 g; gyro +/-2000 dps; 200 Hz | 200 | 10 | yes | Stop motion if invalid >100 ms; estimator degrades |
| ICD-012 | PROX_SAFETY | I2C/UART | HW-SENSORS → HW-MCU | 20-1000 mm; emergency stop zone <=150 mm | 20 | 100 | yes | Stop motion; treat zone as occupied |
| ICD-013 | ENV_SENSE | I2C | HW-SENSORS → HW-MCU | -40..85 degC; 0-100 %RH; ingress 0/1 | 10 | 300 | yes | Inhibit arming/placement; log exceedance |
| ICD-014 | TAMPER_SENSE | GPIO + SPI accelerometer | HW-TAMPER → HW-MCU | 0/1 per zone; latched | 100 | 50 | yes | Tamper: zeroize keys, safe-lock actuators/payload, FAULT within <=1 s |
| ICD-015 | CELL_PRESENT | SPI isolated | HW-PAYLOAD → HW-MCU | bit=1 present; 6-12 populated cells | 50 | 50 | yes | Cell fault; FAULT_LOCKED on mismatch during release |
| ICD-016 | CELL_LOCKED | SPI isolated | HW-PAYLOAD → HW-MCU | bit=1 locked | 50 | 50 | yes | Inhibit arming/placement; FAULT_LOCKED on unexpected unlock |
| ICD-017 | CELL_ID | 1-Wire/NFC | HW-PAYLOAD → HW-MCU | 64-bit ID; type 0/1 | 2 | 1000 | yes | Reject arming; unknown cell blocks placement |
| ICD-018 | LATCH_PULSE | 12 x one-hot driver lines | HW-MCU → HW-PAYLOAD | At most one bit high; only from RELEASE_READY | 200 | 20 | yes | Hardware pulse limit; rail off; FAULT_LOCKED |
| ICD-019 | CELL_RELEASE_CONFIRM | SPI + discrete | HW-PAYLOAD → HW-MCU | Exactly one target cell absent within <=2.0 s | 100 | 2000 | yes | Unconfirmed release or extra removal -> FAULT_LOCKED |
| ICD-020 | BAY_CLOSED | Discrete | HW-PAYLOAD → HW-MCU | 1 = bay closed and sealed | 50 | 50 | yes | Inhibit arming/placement; log |
| ICD-021 | SOC_HEARTBEAT | GPIO pattern | HW-SOC → HW-MCU | Valid pattern within 300 ms window | 10 | 300 | yes | SoC loss: stop motion, locks closed, SAFE_STOP within <=200 ms of timeout |
| ICD-022 | IPC_TLM | SPI 8 MHz framed + CRC-32 | HW-MCU → HW-SOC | Framed <=64-byte message; seq u16 | 50 | 100 | yes | SoC treats robot data as advisory for display/planning only |
| ICD-023 | IPC_REQ | SPI 8 MHz framed + CRC-32 | HW-SOC → HW-MCU | velocity 0-0.6 m/s; site confidence 0-1; sequence + timestamp | 50 | 100 | yes | MCU ignores stale/advisory request; stops motion on missing perception heartbeat |
| ICD-024 | SOC_ALIVE_IO | Discrete | HW-MCU → HW-SOC | Pulse pattern; 1 = MCU owns actuators | 20 | 100 | yes | SoC inhibits motion requests when ownership line inactive |
| ICD-025 | GNSS_DATA | UART | HW-SENSORS → HW-MCU | fix 0-5; hdop 0-50; auth flags | 10 | 2000 | yes | GNSS loss -> VIO/SLAM only; invalid/spoofed fix not fused |
| ICD-026 | CAMERA_FRAME | MIPI CSI-2 | HW-SENSORS → HW-SOC | <=1920x1080 at 30 Hz | 30 | 200 | no | Perception degrades; MCU stops motion when perception invalid in motion |
| ICD-027 | LIDAR_TOF_SCAN | Ethernet/SPI | HW-SENSORS → HW-SOC | 0.1-3.0 m valid range; outside = invalid | 15 | 300 | yes | Obstacle perception invalid -> stop motion in motion states |
| ICD-028 | RADIO_FRAME | UART 921600 baud / SPI | HW-RADIO → HW-MCU | <=128-byte payload per frame | 20 | 1000 | yes | Link manager tracks loss; 10 s link-loss timeout triggers failsafe |
| ICD-029 | COMMAND_APPROVAL | Operator datalink | HW-OPSTATION → HW-RADIO | seq u32; timestamp; session; authority token | 10 | 1000 | yes | Reject unauthorised/stale/replayed; expired approval (default 30 s) -> DENY |
| ICD-030 | TELEMETRY | Operator datalink | HW-RADIO → HW-OPSTATION | Prioritised telemetry (JSON/CBOR) | 2 | 2000 | no | Operator station shows stale/link lost; stale data is never valid |
| ICD-031 | LOG_EXPORT | USB-C / service UART | HW-MCU → HW-OPSTATION | Critical-preserving buffer >=72 h mission log | 0 | 0 | no | Export blocked without service auth; no effect on safety state |
| ICD-032 | STATUS_INDICATORS | GPIO/PWM | HW-MCU → HW-SENSORS | Visible status: safe/armed/fault/link | 10 | 500 | no | Non-critical alert; not a release path |
| ICD-033 | POWER_RAIL_STATUS | ADC/GPIO | HW-POWER → HW-MCU | VMOT present 0/1; VLATCH present 0/1; current_A | 100 | 50 | yes | Discrepancy -> FAULT/SAFE_STOP; latch-rail expected state enforced |

## 6. Operator interfaces

| Operator function | Interface / actions | Quantitative requirement |
| :--- | :--- | :--- |
| Mission planning and display | Map/route/sites, robot pose, payload count/lock, battery, link health, camera view, prioritised alerts | Telemetry ≥ 2 Hz; stale/lost clearly indicated |
| HITL placement approval | Two-step authenticated approval (`APPROVAL_STEP_1`, `APPROVAL_STEP_2`) with visible countdown | ≤ 2 actions and ≤ 5 s; default 30 s countdown; default-deny on expiry |
| HOTL supervision | Pre-authorised site allowlist active, operator enable/disable, inhibit | All release interlocks still required; operator can inhibit at any time |
| Hold / return-to-home / emergency stop | Authenticated commands; robot E-stop is a physical button | Hold/RTH/E-stop ≤ 2 actions and ≤ 3 s; motor power removed ≤ 200 ms |
| Service/test | Authenticated service session, log export, test isolation fixture | Release inhibited in service; test fixture required to enable any cell driver |

## 7. Timeout and fail-safe rules

- Any missing, stale, invalid, out-of-range, or ambiguous safety-relevant input resolves to the default action in the table (deny, inhibit, stop, or safe-lock); never to release or continued motion.
- Timeout values (ms) are maximum application-layer detection budgets; hardware protection (BMS, fuse, E-stop contactor, independent watchdog, arm-switch AND gate, pulse timer) remains authoritative.
- IPC and CAN-FD frames use sequence numbers and CRCs; replay, bad CRC, stale timestamp, or unexpected sender results in rejection and the listed fail-safe action.
- The single placement gate requires all release interlocks simultaneously; expiry of approval or loss of any interlock before the pulse transitions to `DENIED`; loss during/after an attempted pulse transitions to `FAULT_LOCKED` unless the cell was confirmed removed within ≤ 2.0 s.

