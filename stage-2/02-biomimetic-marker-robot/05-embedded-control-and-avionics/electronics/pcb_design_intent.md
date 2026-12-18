# Electronics and PCB Design Intent (P5)

- **Baseline:** P5 (2026-12-18), revision P5-RevA
- **Status:** Design intent only. No schematic, PCB layout, manufacturing file, BOM release or electrical bench test exists; no EMC, ESD, thermal or HIL verification has been executed. All boards remain **NOT RELEASED FOR PRODUCTION**.
- **Related:** [P2 electrical architecture](../../02-architecture/electrical-architecture/electrical_avionics_architecture.md), [P4 wiring schedule](../../04-power-and-energy/data/wiring_schedule.csv), [Firmware architecture](../architecture/firmware_architecture.md), [Target pin map](../firmware/target/target_pinmap.h), [Target HAL](../firmware/target/hal_target_stm32h7.c)

## 1. Board partition

The electronics baseline keeps high-current motor switching, payload energy, real-time safety logic, advisory compute and radio physically separated. The SoC has no trace, shared chip-select or connector pin to the latch rail or cell-driver array.

| Board | Planned content | Safety role | P5 status |
| :--- | :--- | :--- | :--- |
| HW-MCU | STM32H743/H747-class MCU, external watchdog, secure element, QSPI flash, CAN-FD transceiver ×6, isolated SPI payload interface, I²C BMS/env, service UART/SWD behind sealed cover | Owns motor enable/commands, latch enable, gate state, watchdog service, logging | Pin map and HAL mapping drafted; no schematic/layout |
| HW-SOC carrier | Jetson Orin Nano / i.MX8-class module, camera CSI, LiDAR/ToF Ethernet/SPI, SPI slave link to MCU, heartbeat driver, thermal pad/spreader | Advisory compute only; no actuator/latch path | Architecture allocation; not laid out |
| HW-POWER | 6S pack input protection, main contactor, precharge, latch-rail AND gate and pulse timer, 12 V/5 V/3.3 V/1.8 V regulators, rail monitors, filters | Hardware E-stop/watchdog contactor drop; hardware latch-rail enable; brownout rail-off | P4 circuit allocations carried forward; no schematic/layout |
| HW-PAYLOAD | One-hot 8-cell driver array (12-channel footprint), arm-switch sense, isolated presence/lock/ID mux, per-cell current limit and clamp | Sole electrical energy path to payload latches; hardware AND/pulse/current limit | Circuit intent and connector constraints only |
| HW-ESTOP | Dual-channel E-stop loop, local E-stop button, contactor coil driver, watchdog reset gating | Removes VMOT and latch rail within ≤ 200 ms on stop/watchdog/power loss | Circuit intent only; no bench timing |
| HW-RADIO | Certified FHSS/sub-GHz or 2.4 GHz module, antenna matching/filter, UART/SPI to MCU | Encrypted command/telemetry transport; no emission-evasion mode | Module not selected; spectrum approval not obtained |
| HW-SENSORS | IMU, camera on SoC, LiDAR/ToF, GNSS/RTK, proximity safety ring, temperature/humidity/pressure/ingress sensors, visible status lights/beeper | Supplies fail-closed safety inputs; eye-safe visible illumination only | Allocations only; no schematic/layout |
| HW-TAMPER | Backup cell, intrusion switches, accelerometer, always-on latch logic | Non-destructive tamper latch, key zeroization, safe-lock within ≤ 1 s | Architecture allocation only; not implemented in P5 firmware baseline |

## 2. MCU pin and peripheral map (design intent)

The target pin map is defined in [`target_pinmap.h`](../firmware/target/target_pinmap.h). Logic levels are 3.3 V unless stated; all inputs are debounced or synchronised and read fail-safe.

| MCU pin | Net / HAL pin | Direction | Pull / default | Function and safety rule |
| :--- | :--- | :--- | :--- | :--- |
| PA0 | `ARM_SWITCH_ARMED` (`HAL_PIN_ARM_SWITCH_ARMED`) | Input | Pull-down | Physical arm switch pole A; open = not armed. Also feeds hardware latch-rail AND gate |
| PA1 | `ESTOP_N` (`HAL_PIN_ESTOP_N`) | Input | Pull-up | Dual-channel E-stop loop sense; low = stop latched |
| PA2 | `SOC_HEARTBEAT` (`HAL_PIN_SOC_HEARTBEAT`) | Input | Pull-down | SoC 10 Hz heartbeat/ownership pattern; missing edges → SoC loss |
| PA3 | `TAMPER_N` (`HAL_PIN_TAMPER_N`) | Input | Pull-up | Backup-domain tamper latch, active low; low → key zeroize + `FAULT_LOCKED` |
| PA4 | `BAY_CLOSED_N` (`HAL_PIN_BAY_CLOSED_N`) | Input | Pull-up | Service/payload bay seal switch, active low |
| PA5 | `LATCH_RAIL_SENSE` (`HAL_PIN_LATCH_RAIL_SENSE`) | Input | Pull-down | Divided VLATCH continuity/voltage feedback; expected state enforced |
| PB0 | `MOTOR_ENABLE` (`HAL_PIN_MOTOR_ENABLE`) | Output | Low at reset | Motor driver enable request; reset state disabled |
| PB1 | `MOTOR_BRAKE` (`HAL_PIN_MOTOR_BRAKE`) | Output | High at reset | Active-high dynamic brake; reset state braked |
| PB2 | `LATCH_ENABLE` (`HAL_PIN_LATCH_ENABLE`) | Output | Low at reset | MCU side of hardware latch-rail AND gate; only `payload_gate.c` may drive |
| PB3 | `PRECHARGE_ENABLE` (`HAL_PIN_PRECHARGE_ENABLE`) | Output | Low at reset | BMS precharge request; non-payload |
| PB4 | `CONTACTOR_CLOSE` (`HAL_PIN_CONTACTOR_CLOSE`) | Output | Low at reset | Main contactor close request, in series with hardware safety loop |
| PB5 | `STATUS_LED` (`HAL_PIN_STATUS_LED`) | Output | Low at reset | Visible status indicator, non-covert |
| PD0–PD7 | Cell select 0–7 (`hal_set_cell_driver`) | Output | Low at reset | One-hot cell-driver select; 0x00FF mask; only `payload_gate.c` may drive; hardware AND with pulse timer and rail |

Peripheral allocation: TIM1/TIM8/TIM2/TIM3/TIM4/TIM5/TIM15 provide 18 PWM compare channels at a planned 20 kHz equivalent (`ARR=8399`, 168 MHz timer clock); CAN-FD ×6 on FDCAN1/FDCAN2 plus external transceivers or a planned CAN-FD expander (final pin assignment open); I²C1 at 400 kHz for BMS telemetry; SPI1 for isolated payload presence/lock interface; SPI2 slave for SoC IPC; SPI3 for IMU; USART1/2 for GNSS and service; backup domain for tamper latch and always-on counters. Exact alternate-function pin assignments and clock tree are target-integration deliverables and are not claimed complete.

## 3. Safety-chain and payload-energy circuits

### 3.1 Latch rail and one-hot drivers

- `VLATCH` is produced only by a hardware **AND** of the physical arm switch (pole A) and the MCU `LATCH_ENABLE` line. With the arm switch open or MCU reset, the rail is unpowered regardless of software state.
- A hardware pulse timer limits any release attempt to ≤ 1.0 s. A per-cell current limiter/fuse limits current to ≤ 0.5 A; a flyback/TVS clamp protects driver transistors. With 5.0 V rail this bounds electrical pulse energy to **≤ 2.5 J** on one cell.
- The decoder accepts a 3-bit cell address plus a one-hot-permit from the MCU; the hardware rejects more than one active bit. Cell select lines are isolated from the SoC and from all service/test connectors.
- `LATCH_RAIL_SENSE` and per-cell current/voltage sense feed the MCU and the gate's `rail_continuity_ok` interlock. A rail expected-on but sense-low, or sense-on when expected-off, causes gate denial/fault and hardware rail removal.
- Presence and lock sensors per cell are sampled through an isolated SPI interface; a presence change during `RELEASE_READY`/`RELEASED` faults the gate. There is no software-controlled bypass and no second release path.

### 3.2 Motor contactor, E-stop and watchdog

- `VMOT` is switched by a normally-open main contactor. Its coil is in series with the dual-channel E-stop loop and the external independent watchdog's enabled output; MCU GPIO `CONTACTOR_CLOSE` alone cannot close it. E-stop, watchdog timeout, brownout or power loss opens the contactor within the ≤ 200 ms P2 allocation.
- An external watchdog supervises a heartbeat/pattern from the MCU; the MCU also initialises the internal IWDG at a 20 ms timeout as a secondary device. The MCU's own watchdog task is serviced only after all scheduler deadlines and safety checks pass. Timeouts de-energise motors, assert dynamic brakes and remove latch-rail permission.
- Motor phases use slew-rate-limited gate drivers, local bulk/ceramic decoupling, shielding/twisting and TVS clamps. At reset the motor driver enable is low and the brake is high (braked).
- Brownout supervisors monitor 3.3 V, 5 V, 12 V and VMOT; any out-of-tolerance rail removes motor and latch energy and holds latches mechanically closed.

### 3.3 Power distribution and grounding

| Rail / circuit | Source / protection | Loads | Design rule |
| :--- | :--- | :--- | :--- |
| VBAT 18.0–25.2 V | 6S1P pack, 30 A fuse, BMS 15 A continuous / 25 A peak 10 s / 40 A short trip | Contactor, latch AND gate, DC-DC inputs | 10 AWG main, 12 AWG motor bus per P4; reverse-polarity/TVS protection |
| VMOT | Contactor + E-stop/watchdog loop | 18 joint drivers | 12 AWG motor bus; local bulk capacitance; ≤ 30 A peak |
| VLATCH | Arm switch AND `LATCH_ENABLE` + pulse timer | One-hot cell drivers only | ≤ 0.5 A per active cell; ≤ 1.0 s; 20 AWG per P4; rail sense divider |
| 12 V / 5 V / 3.3 V / 1.8 V | Isolated/point-of-load regulators with filters | Sensors, radio, SoC carrier, MCU/logic | Star distribution; separate motor return; single-point chassis bond at HW-POWER |
| Backup tamper domain | Coin/primary backup cell with diode OR | Tamper switches, accelerometer, latch logic | Always-on when main pack removed; no path to actuators or latch rail |

Grounding partition: high-current motor return, power-converter return and logic/sensor reference are separated and joined at a single chassis bond on HW-POWER. Shielded motor/sensor harnesses terminate per P2 EMC rules. The enclosure and chassis provide the main shield reference; seams/covers are bonded.

## 4. PCB layout and manufacturability intent

- **Stackup (planned):** 6-layer FR-4, 1.6 mm nominal, ENIG finish; L1 components/high-speed, L2 solid ground, L3 signal, L4 power planes, L5 solid ground, L6 components/low-speed. Controlled-impedance CAN-FD pairs and single-ended SPI/clock routing rules to be confirmed in CAD.
- **MCU board:** crystal/oscillator close to MCU with guard ground; decoupling per supply pin; SWD/UART debug only behind sealed service cover and disabled in field; external watchdog close to MCU reset and contactor control; secure element on isolated local bus.
- **Power board:** minimise DC-DC hot loops; separate analog sense ground from switching return; place input fuse/TVS/reverse-polarity protection at connector entry; contactor and latch-AND gate physically separated from sensitive logic; creepage/clearance for 25.2 V and charger input to be verified in layout review.
- **Payload board:** per-cell channel identical layout; current-sense and clamp close to connector; latch-driver chip-select only from MCU isolated SPI; no test points on latch-enable or cell-driver nets accessible from the service cover.
- **SoC carrier:** high-speed camera/CSI and Ethernet/SPI length/return-path rules; thermal pad/spreader to chassis; SPI link and heartbeat lines routed away from switching regulators and motor phases; no connection to latch/payload nets.
- **EMC design controls (MIL-STD-461-oriented, not compliance):** input PI/EMI filter at battery/charger, TVS/ESD arrays at every external connector, common-mode chokes/ferrites on external harnesses, PWM slew/edge-rate limits, spread-spectrum clocks where permitted, antenna low-pass/harmonic filter, radio burst/duty limits, shielded/twisted motor and sensor harnesses. All 13 EMC methods remain `PLANNED_NOT_EXECUTED`; no shielding effectiveness, CE/RE/CS/RS compliance or certification claim is made.
- **Connectors:** IP67 sealed, keyed and latched circular connectors for battery, charger, sensors, payload and service; service USB-C/UART only behind a sealed service cover with tamper detection. Exact connector part numbers are not selected.

## 5. Verification checklist and limitations

| Check | Result | Basis |
| :--- | :--- | :--- |
| MCU/SoC partition prevents SoC access to motor/latch/payload nets | PASS (design rule) | Target pin map; no shared select/enable nets |
| Latch rail requires physical arm switch AND MCU `LATCH_ENABLE` | PASS (design intent) | Hardware AND gate + rail sense; not built or tested |
| One-hot cell drive and ≤ 1.0 s / ≤ 0.5 A limit | PASS (design intent) | Decoder/AND/pulse timer/current limit; no bench test |
| E-stop/watchdog drop VMOT and latch permission | PASS (design intent) | Dual-channel loop + external watchdog + IWDG; no bench timing |
| Reset defaults: motor disabled/braked, latch off, all cell drivers off | PASS (design intent) | Target HAL reset writes and pull defaults |
| Motor PWM mapping and pin definitions | Drafted | `target/target_pinmap.h`, `target/hal_target_stm32h7.c`; host syntax check only |
| Schematic capture, PCB layout, DRC/LVS, SI/PI, thermal, EMC, ESD | NOT EXECUTED | No EDA tool or board exists in this environment |
| Target compile, peripheral bring-up and timing | BLOCKED_NOT_EXECUTED | ARM toolchain and STM32CubeH7 package absent |
| Supplier component selection and BOM release | NOT EXECUTED | No supplier data selected; allocations only |

Open actions carried from P4 remain open: ECR-0001 approval and thermal chamber test (OA-01), supplier cell/BMS/actuator/avionics data (OA-02), external bench/qualification verification (OA-04), actuator torque/mass selection (OA-05), production sealing/IP67 (OA-07), detailed FEA/CFD/CAD/first article (OA-08), BMS protection coordination/fault injection (OA-09), cold-weather CONOPS/heater/charge-inhibit verification (OA-10). P5 adds: schedule schematic capture/layout and design review; select MCU, SoC module, sensors, radio, connectors and security element; target build and peripheral bring-up; EMC pre-compliance and ESD/transient bench testing.
