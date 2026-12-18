# Electrical and Avionics Architecture (P2 / PDR)

- **Baseline:** P2 (2026-12-18)
- **Status:** Architecture and allocation baseline; schematic capture, PCB layout, and bench tests are P5/P9 work
- **Related:** [ICD](../icd/icd.md), [EMC applicability matrix](../emc/emc_applicability_matrix.md), [Preliminary budgets](../budgets/preliminary_budgets.md)

## 1. Avionics overview

The electrical architecture is split into two processor domains, a protected battery/power distribution domain, an independent hardware safety domain, a payload interlock domain, and a sensor/radio domain. The real-time MCU owns every actuator and payload output; the application SoC is perception/compute only and has no direct electrical path to motor drivers or cell latch drivers.

```text
6S Li-ion pack (HW-BATT, 66.6 Wh, 15 A cont / 30 A peak BMS)
   |
   +-- fuse + reverse-polarity/transient protection
   |
   +--> main motor contactor (HW-ESTOP dual-channel loop) ---> VMOT 22.2 V nom --> 18 joint actuators
   |        ^ contactor coil driven by hardware safety loop
   |
   +--> latch rail AND gate (physical arm switch AND MCU LATCH_ENABLE) --> VLATCH --> one-hot cell drivers
   |
   +--> isolated/non-isolated DC-DC rails: 12 V, 5 V, 3.3 V, 1.8 V, sensor rails
            |--> HW-MCU (STM32H7 class + secure element + independent watchdog)
            |--> HW-SOC (Jetson Orin Nano / i.MX8 class, advisory only)
            |--> HW-RADIO, HW-SENSORS, HW-TAMPER (always-on backup domain), HW-OPSTATION interface
```

Power domains are separated to keep motor switching noise, actuator transients, and rail collapse out of logic, sensor, radio, and payload-gate circuits. Every safety-relevant digital bus has CRC/framing and timeout supervision as defined in the ICD.

## 2. Power distribution and battery

### 2.1 Battery pack (HW-BATT)

- 6S1P 18650-class Li-ion, 3.0 Ah, 22.2 V nominal (18.0–25.2 V), 66.6 Wh nominal; replaceable sealed pack with keyed connector.
- BMS: overcharge, over-discharge, overcurrent, short-circuit, and cell-temperature protection; SoC/SoH telemetry (ICD-002), 15 A continuous / 30 A peak; independent hardware fuse/protection remains authoritative even if the MCU is unresponsive.
- Temperature sensing: pack NTC(s) and board/motor/SoC sensors; charging inhibited outside 0–45 °C; discharge limit governance is flagged in OA-01 (see section 7).
- Mechanical: retention latch, sealed connector, keyed polarity, thermal pad/isolation to a dedicated bay, no user-accessible live terminals.

### 2.2 Power distribution board (HW-POWER)

- Input fuse, reverse-polarity protection, load-dump/TVS transient protection, inrush limiting.
- **Main motor contactor** for VMOT: normally open; coil energised only when the dual-channel E-stop loop is closed and the independent watchdog is satisfied. E-stop, watchdog timeout, or power loss opens the contactor within ≤ 200 ms and removes motor power (SYS-OPS-001, SAF-007, SAF-009). The contactor is not controlled by software alone.
- **Latch rail AND gate** for VLATCH: a hardware AND of (a) the physical key/guard arm switch in ARMED and (b) the MCU `LATCH_ENABLE` line. In `SAFE` the rail is physically unpowered regardless of software state. VLATCH powers only the selected cell driver and is limited to ≤ 0.5 A per active cell and ≤ 1.0 s by a hardware pulse limiter/timer (ICD-004/005/018).
- Regulated rails: 12 V (sensors/radio/valves if any), 5 V (SoC carrier/peripherals), 3.3 V/1.8 V (MCU, logic, I/O), with star/isolated distribution, local decoupling, and rail telemetry (ICD-033).
- Brownout supervisor: when any rail falls out of tolerance the latch rail is disabled, motor power is removed, and latches remain mechanically closed; recovery requires a full reset and self-test.
- Always-on tamper backup domain: small coin/primary cell powers intrusion switches and the tamper accelerometer when the main pack is removed, so tamper events are latched and keys zeroized (ICD-014).

### 2.3 Peak and continuous current

- High mode total load allocation: 55.9 W (SoC 15 W, motors 36 W, sensors/radio 3.8 W, MCU/misc 1.1 W) → ~2.5 A at 22.2 V average.
- Motor peak allocation: 216 W (18 joints transient) → ~9.7 A at 22.2 V plus avionics, below the 15 A continuous BMS limit; 30 A peak BMS provides transient headroom. Exact simultaneous peak current is a P4/P5 measurement item; the 30 A packs protect the 30 A peak BMS allocation.
- Payload pulse: ≤ 0.5 A for ≤ 1.0 s on one cell only.

## 3. Computing and avionics boards

### 3.1 Real-time MCU board (HW-MCU)

- STM32H7-class dual-core or single-core high-performance MCU, external independent watchdog, secure element/key storage, non-volatile log storage, isolated/debounced inputs, protected outputs.
- Interfaces: 6 × CAN-FD to leg controllers (5 Mbit/s, 200 Hz command/state), SPI to IMU, isolated SPI to payload presence/lock, I2C to BMS/environment sensors, UART to GNSS and radio, SPI framed IPC to SoC, discrete/GPIO for arm switch, E-stop, latch enable, heartbeat/ownership, rail status, status LEDs/beeper.
- Boot: verifies signed firmware and configuration checksum/version before enabling any actuator rail; invalid image/configuration blocks arming (SYS-AVN-003, SYS-OPS-003).
- Safety outputs: `LATCH_ENABLE` (hardware AND with arm switch), status indicators, watchdog service only after successful self-test; no external debug access in the field without service authentication.

### 3.2 Application SoC module (HW-SOC)

- Jetson Orin Nano or NXP i.MX8-class module on a carrier board with MIPI CSI-2 camera input, Ethernet/SPI LiDAR/ToF, and SPI link to the MCU; heat spreader/thermal pad to the 7075-T6 chassis or top plate.
- Runs perception, SLAM/VIO, obstacle/person detection, route/site planning, and site-verification confidence scoring; outputs advisory requests and confidence values only (ICD-022/023).
- Cannot drive motor or latch lines; no shared bus with latch-driver chip select; SoC reset or power loss is detected by the 10 Hz heartbeat GPIO, ownership line, and IPC timeout (ICD-021/024). MCU stops motion and locks payload within ≤ 200 ms of heartbeat timeout detection (300 ms window allocation).
- Power/thermal: allocated 5 W eco / 10 W nominal / 15 W high (module + carrier). Exact module selection (Jetson Orin Nano vs i.MX8 class) is a P3/P4 trade based on availability, power, thermal, and performance; the architecture accommodates either via the carrier-board interface.

### 3.3 Leg controllers and actuators (HW-ACTUATORS)

- Each leg has a compact controller (or three integrated joint drivers with a leg CAN-FD node) handling BLDC commutation/FOC, current/temperature/position limits, and CAN-FD reporting at 200 Hz.
- Commands are accepted only with valid sequence, CRC, and operating mode; missing/invalid frames cause dynamic braking/safe state per `CMP-MOTOR` and the gait state machine.
- Motor phase leads are twisted/shielded with controlled PWM slew/edge rate to limit CE102/RE102/CS114 emissions and susceptibility. Local ceramic/bulk capacitors and TVS protection are placed at each driver.

### 3.4 Payload electronics (HW-PAYLOAD)

- Per-cell one-hot driver array (12 channels maximum, 8 populated nominal): AND of decoder select, MCU pulse permit, and arm-switch rail; hardware pulse timer ≤ 1.0 s; current limit ≤ 0.5 A; flyback/TVS clamp on actuator coils.
- Presence sensing (optical/Hall) and lock switch/magnetic sensing per cell, sampled at 50 Hz and read via isolated SPI; 1-Wire/NFC cell ID.
- Physical arm switch: key/guard switch with two poles — one feeds the AND gate and one is read by the MCU; debounced; no software override.
- No other connector, test point, or bus grants access to the cell driver lines. Test-isolation mode requires an external authenticated fixture.

## 4. Sensors and radio

- **Sensors (HW-SENSORS):** IMU (SPI, 200 Hz), joint encoders (in actuators), foot force/contact (6 channels via leg controllers), camera (MIPI CSI-2 to SoC), 3D LiDAR/ToF (Ethernet/SPI to SoC), GNSS/RTK (UART to MCU as aiding), independent proximity safety ring (I2C/UART to MCU, 20 Hz, emergency stop zone ≤ 0.15 m), temperature/humidity/pressure/ingress sensors (I2C to MCU), visible status lights (PWM/GPIO), eye-safe visible-band illumination (no covert mode).
- **Radio (HW-RADIO):** license-compliant sub-GHz or 2.4 GHz frequency-hopping module (band, EIRP, duty cycle, and antenna subject to spectrum approval); encrypted frames with AES-256-GCM, per-device keys, sequence counters/replay protection, burst/duty limits; UART/SPI to MCU; antenna matching and harmonic filtering for CE106/CS103. No emission-evasion or stealth feature.

## 5. Safety and interlock circuits

| Circuit | Implementation | Fail-safe behaviour | Requirements |
| :--- | :--- | :--- | :--- |
| Motor contactor / E-stop loop | Dual-channel hardware loop with local E-stop button and operator-station stop command; contactor coil in series with independent watchdog | Opens within ≤ 200 ms on E-stop, watchdog, power loss, or critical hardware fault; motors de-energised | SYS-OPS-001, SAF-007, SAF-009 |
| Independent watchdog | External watchdog timer clocked by MCU heartbeat pattern and deadline supervision | Motor contactor drops and latch rail disables on timeout; latches spring-closed | SYS-AVN-001, SYS-OPS-001, SAF-007 |
| Latch rail AND gate | Physical arm switch in series with MCU `LATCH_ENABLE`; hardware pulse timer and current limit | Rail unpowered in SAFE or on MCU/software fault; no second path | SYS-PAY-002, SAF-002, SAF-003, SAF-008 |
| One-hot cell driver | Decoder + per-cell AND + current limit; software gate state machine selects exactly one | At most one cell energised; pulse bounded; extra removal/confirmation fault latches off | SYS-PAY-003, SAF-003, SAF-004 |
| Proximity safety ring | Independent sensor channel to MCU; 0.15 m emergency stop zone | Stop motion on occupied/unsafe zone; payload unaffected | SYS-AUT-003, SAF-010 |
| BMS + fuse + brownout supervisor | Battery pack BMS and independent fuse; rail monitors | Open battery path on overcurrent/short/thermal fault; latch rail off; latches closed | SYS-PWR-003/004, SAF-012 |
| Tamper domain (HW-TAMPER) | Always-on intrusion switches + accelerometer with backup cell | Key zeroization, actuator/payload safe-lock, `FAULT` within ≤ 1 s; non-destructive | SYS-COM-003, SAF-015 |

No software-controlled bypass, test-only release path, or second release path exists. The latch rail can only be energised in the single placement gate path, and the physical arm switch removes it in hardware from every state.

## 6. EMC and grounding design controls

The EMC applicability matrix (13 MIL-STD-461-style methods, with RS105 tailored out and CE106/CS103 tailored to radio bands) is in [emc_applicability_matrix.md](../emc/emc_applicability_matrix.md). P2 architecture design rules:

- **Shielding/bonding:** metal chassis acts as the main shield/ground reference; covers bonded at seams; filtered feed-throughs for power/signals crossing the enclosure; shielded/twisted motor and sensor harnesses; shield termination at both ends where appropriate with controlled chassis ground.
- **Emission control:** PWM slew/edge-rate limits, spread-spectrum clocks where permitted, DC-DC hot-loop minimisation, input PI/EMI filters on the battery/charger port, ferrites/common-mode chokes on external harnesses, antenna low-pass/harmonic filtering, and radio burst/duty limits.
- **Susceptibility/ESD:** TVS/ESD arrays at every connector, common-mode filtering, isolated CAN/SPI where needed, CRC + timeout supervision on safety buses, hardware watchdog and independent safety loop that remain fail-safe under injected RF/transient disturbances.
- **Grounding:** star/segmented ground for high-current motor return vs logic/sensor reference; single-point chassis bond at the power distribution board; no high-current motor current through signal reference planes.
- **Layout rules (P5):** keep DC-DC switching loops small; keep motor phase nodes short and away from IMU/radio/antenna; route CAN-FD as controlled differential pairs; place crystals/oscillators away from connectors; keep SoC and MCU clock domains separated from payload amplifier inputs.
- **Status:** **no EMC test has been executed.** All applicable EMC methods are `PLANNED_NOT_EXECUTED`; compliance will be claimed only after external chamber testing with the final enclosure, harness, antennas, and firmware modes.

## 7. Thermal design and hot-ambient issue

- **Path design:** SoC module heat conducts through a thermal pad/spreader to the 7075-T6 chassis top plate; MCU/Power board heat conducts through standoffs/thermal interface to the chassis; motor heat conducts into leg links/brackets. The battery sits in a thermally distinct bay with NTC feedback. No fan is used because IP67 sealing is mandatory.
- **Allocation:** internal dissipation 27.0 W eco / 41.9 W nominal / 55.9 W high; effective enclosure area ~0.22 m²; combined natural-convection + radiation coefficient ~14.5 W/m²K → surface resistance ~0.313 K/W → rise ~8.5 / 13.1 / 17.5 K. Internal gradients to battery/SoC add margin; these values are preliminary allocations, not a validated thermal model.
- **Open issue OA-01:** at +55 °C ambient, even eco-mode dissipation pushes the enclosure above +55 °C, which conflicts with the current SYS-PWR-003 discharge limit if interpreted as cell temperature, while SYS-ENV-001 requires operation at +55 °C. The baseline architecture therefore includes a hot-ambient derating mode (reduced SoC/motor load, shorter high-mode periods, thermal-based RTH) and requires P4 thermal analysis with a requirement clarification/ECR (e.g., BMS discharge cutoff definition and derated endurance limits at high ambient) before thermal closure is claimed. RISK-025 tracks this.
- **Thermal supervision:** `CMP-ENV`/`CMP-PWR` monitor pack, board, motor, and SoC temperatures; arming/placement is inhibited outside limits; sustained over-temperature triggers derating then `RETURNING`/`SAFE_STOP` with latches closed.

## 8. Preliminary electronics and connector bill

| Block | Baseline allocation | Interfaces |
| :--- | :--- | :--- |
| HW-MCU board | STM32H7-class MCU, external watchdog, secure element, CAN-FD ×6, memory, log flash | CAN-FD, SPI, I2C, UART, GPIO, IPC SPI |
| HW-SOC module + carrier | Jetson Orin Nano / i.MX8-class, camera/LiDAR interfaces, SPI link, heat spreader | MIPI CSI-2, Ethernet/SPI, IPC SPI, GPIO heartbeat/ownership |
| HW-POWER | Input protection, contactor, latch AND gate, DC-DC rails, filters, rail telemetry | Battery, contactor, latch rail, regulated rails |
| HW-PAYLOAD | Payload board: 12-channel one-hot drivers, arm-switch sense, presence/lock/ID mux, pulse limiter | Isolated SPI, one-hot latches, sensors, arm switch |
| HW-ESTOP | E-stop button, dual-channel loop, watchdog/contactor driver | Hardware loop, contactor coil, MCU status sense |
| HW-RADIO | Certified radio module, antenna matching/filter, secure link handled on MCU | UART/SPI, antenna |
| HW-SENSORS | IMU, camera module, LiDAR/ToF, GNSS/RTK, proximity ring, environmental sensor cluster, LEDs/beeper | SPI, CSI-2, Ethernet/SPI, UART, I2C, PWM/GPIO |
| HW-TAMPER | Switches, accelerometer, always-on backup cell and latch logic | GPIO/SPI to MCU, backup cell |
| Connectors | IP67 sealed circular connectors; keyed and locked; service USB-C/UART behind sealed service cover | Battery, charger, sensors, payload, service |

## 9. Open electrical items for P3–P5

- P3/P4: finalize actuator and SoC module selections against mass, torque, power, thermal, and supply risks; confirm battery pack and BMS supplier; close OA-01 thermal threshold issue.
- P4: refine current/power budget from datasheets; specify wire gauges, fuse ratings, connector pinouts, and isolation/creepage distances.
- P5: schematic/PCB design intent, watchdog and latch-AND-gate verification, boot verification, CAN-FD timing, EMC pre-compliance scans.
- No EMC, electrical bench, HIL, or environmental test is executed in P2.
