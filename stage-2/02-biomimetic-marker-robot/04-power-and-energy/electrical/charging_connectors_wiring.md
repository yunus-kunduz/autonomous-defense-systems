# Charging, Connectors and Wiring Design

- **Baseline:** P4 (2026-12-18)
- **Status:** Host analytical reference design; no connector, fuse, wire, charger or bench measurement executed
- **Machine-readable:** [`../data/wiring_schedule.csv`](../data/wiring_schedule.csv), [`../data/p4_analysis_results.json`](../data/p4_analysis_results.json)
- **Related:** [Power and energy report](../power_energy_report.md), [Battery and BMS design](../battery_bms/battery_bms_design.md), [ICD](../../02-architecture/icd/icd.md)

## 1. Charging design

| Parameter | Value | Basis |
| :--- | ---: | :--- |
| Charger topology | CC/CV, external charger | Separate sealed charge connector |
| Charge current | 1.5 A (0.5C) | 3.0 Ah pack |
| Charge voltage | 25.2 V (4.20 V/cell) | 6S Li-ion |
| Nominal charge time | 2.5 h | 0–80 % CC/CV, allocation |
| Charge temperature window | 0–45 °C cell | SYS-PWR-003; BMS inhibits outside |
| Input fuse | 5 A | Charger port |
| Input protection | Reverse polarity, TVS, inrush limit | No user-accessible live terminals |
| Charge efficiency | 90 % | Allocation |
| Balancing | Passive, 30 mA class | BMS per-cell |
| Charge connector | 3-pin sealed 5 A keyed (V+, V−, sense/ID) | Separate from main 2-pin 30 A connector |

Charging stops on cell overvoltage (4.25 V trip), overtemperature (>45 °C), imbalance (>50 mV), timer expiry or charger removal. The charger is external and is not carried on the robot. A charge-port preheat path allows the 10 W battery heater to run from the charger before a cold mission; the heater is disabled from the pack during charge if the charge temperature window is violated.

## 2. Connector schedule

| Connector | Circuit | Pins | Rating | Keying / sealing | Notes |
| :--- | :--- | ---: | :--- | :--- | :--- |
| J1 main battery | Battery → power board | 2 | 30 A, 60 V DC | Keyed, IP67, locked | Cannot be mated reverse; no live exposed pins on robot side |
| J2 charge | Charger → battery | 3 | 5 A, 30 V DC | Keyed, IP67 | Separate from J1; reverse-polarity protected |
| J3 motor bus | Power board → leg controllers | 8 | 15 A | Keyed, IP67 | 6 power/return + 2 spare |
| J4 payload | Power board → payload board | 12 | 1 A | Keyed, IP67 | Latch rail, one-hot drivers, sensors |
| J5 avionics | Power board → MCU/SoC/radio | 12 | 3 A | Keyed, IP67 | 12 V/5 V/3.3 V, ground, sense |
| J6 sensor/radio | Sensors/antennas | 12 | 1 A | Keyed, IP67 | External antenna pigtails sealed |
| Service | USB-C/UART | 4 | 5 V | Behind sealed service cover | Authorised service only |

All external connectors are sealed circular connectors with strain relief, gold-plated contacts and keyed shells. The battery main connector is rated for the 25 A peak with margin; the charge connector is mechanically incompatible with the main battery connector to prevent mis-mating.

## 3. Wiring schedule

The schedule assumes one-way length and computes loop resistance as 2 × length × AWG resistance. Current density uses the AWG conductor area. Limits: 2 % power voltage drop, 1 % signal voltage drop, 4 A/mm² current density.

| ID | Circuit | Voltage (V) | Current (A) | AWG | Length (m) | Loop R (mΩ) | Drop (V) | Drop (%) | Density (A/mm²) | Fuse (A) | Result |
| :--- | :--- | ---: | ---: | :--- | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| WIR-001 | Battery main | 22.2 | 15.0 | 10 | 0.6 | 3.93 | 0.059 | 0.266 | 2.85 | 30 | PASS |
| WIR-002 | Motor bus | 22.2 | 10.6 | 12 | 1.2 | 12.51 | 0.133 | 0.597 | 3.20 | 15 | PASS |
| WIR-003 | Latch rail | 5.0 | 0.5 | 20 | 1.0 | 66.62 | 0.033 | 0.666 | 0.97 | 1 | PASS |
| WIR-004 | Avionics 12 V | 12.0 | 2.0 | 18 | 0.8 | 33.52 | 0.067 | 0.559 | 2.43 | 3 | PASS |
| WIR-005 | Charger input | 25.2 | 1.5 | 18 | 1.0 | 41.90 | 0.063 | 0.249 | 1.82 | 5 | PASS |
| WIR-006 | CAN-FD legs | 5.0 | 0.1 | 26 | 1.5 | 401.70 | 0.040 | 0.803 | 0.78 | 0.5 | PASS |
| WIR-007 | IPC SPI | 3.3 | 0.1 | 26 | 0.3 | 80.34 | 0.008 | 0.244 | 0.78 | 0.5 | PASS |
| WIR-008 | BMS I2C | 3.3 | 0.05 | 28 | 0.5 | 212.90 | 0.011 | 0.323 | 0.62 | 0.25 | PASS |
| WIR-009 | E-stop loop | 24.0 | 0.2 | 22 | 1.0 | 105.92 | 0.021 | 0.088 | 0.61 | 1 | PASS |
| WIR-010 | Tamper backup | 3.0 | 0.01 | 30 | 0.4 | 270.88 | 0.003 | 0.090 | 0.20 | 0.1 | PASS |

All 10 circuits pass the voltage-drop and current-density limits. Maximum power drop is 0.597 % (WIR-002) and maximum signal drop is 0.803 % (WIR-006). The main battery path uses 10 AWG with a 30 A fuse; the motor bus uses 12 AWG with a 15 A fuse; the latch rail uses 20 AWG with a 1 A fuse and remains separate from the motor bus.

## 4. Fusing and protection coordination

- **Main fuse 30 A:** backs up the BMS short-circuit trip (40 A / 100 µs); above the 25 A BMS peak so normal 10 s peaks do not nuisance-trip.
- **Motor bus 15 A:** protects the 12 AWG motor harness; the 10.63 A worst-case peak allocation leaves 41 % margin.
- **Latch rail 1 A:** protects the 20 AWG latch harness; the 0.5 A / 1.0 s pulse limiter bounds the load.
- **Avionics 3 A:** protects the 18 AWG 12 V branch; the 2 A nominal allocation has 50 % margin.
- **Charger 5 A:** protects the charge connector and 18 AWG charge harness; charge current is 1.5 A.
- **Signal branches 0.1–1 A:** board-level PTC or fuse; no signal branch can feed the motor or latch rails.
- **Contactor:** normally open, controlled by the dual-channel E-stop loop and independent watchdog; opens within ≤ 200 ms on E-stop, watchdog timeout or power loss.
- **Brownout supervisor:** removes motor power and latch rail, keeps latches mechanically closed; recovery requires full reset and self-test.

## 5. Grounding, isolation and EMC measures

- Single-point star ground at the power board; battery return, motor return and logic return meet at one point; chassis bonded to protective earth at one point.
- Isolated CAN-FD transceivers or common-mode chokes on leg harnesses; shielded motor cables with shield terminated at the power board; ferrites on external harnesses.
- DC-DC input/output filters, hot-loop minimisation, PWM edge-rate control and spread-spectrum clocks where permitted (consistent with the P2 EMC applicability matrix).
- Creepage/clearance for 60 V DC, pollution degree 2: ≥ 1.5 mm clearance and ≥ 3.0 mm creepage; conformal coating on the power board; keyed connectors prevent reverse polarity.
- No EMC pre-compliance or chamber test was executed; all EMC methods remain `PLANNED_NOT_EXECUTED` in the P2 matrix.

## 6. Limitations

All values are allocations; no connector, fuse, wire, charger or battery sample was selected or measured. No voltage-drop, current-density, thermal-rise, insulation, hipot, ESD, surge, reverse-polarity, charge/discharge, UN 38.3, IEC 62133, EMC or bench test was executed; bench evidence is not executed. Wire lengths, connector ratings and fuse time-current curves are estimates pending layout (P5) and bench verification (P9). OA-04/OA-09 remain open.
