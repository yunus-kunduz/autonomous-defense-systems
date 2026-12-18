# Battery, BMS and Sensor-Node Energy Design

- **Baseline:** P4 (2026-12-18)
- **Status:** Host analytical reference design; no cell, BMS, heater or primary-cell sample selected, purchased or tested
- **Related:** [Power and energy report](../power_energy_report.md), [BMS state machine](bms_state_machine.md), [Thermal report](../thermal/thermal_analysis_report.md), [ECR-0001](../../../01-requirements/change-requests/ECR-0001-thermal-discharge-limit.md)

## 1. Battery pack model

| Parameter | Value | Basis |
| :--- | ---: | :--- |
| Configuration | 6S1P | 6 series cells, 1 parallel string |
| Chemistry | Li-ion 18650-class | Replaceable sealed pack, keyed connector |
| Cell nominal voltage | 3.7 V | 22.2 V pack nominal |
| Cell capacity | 3.0 Ah | 66.6 Wh nominal |
| Cell mass allocation | 46 g × 6 = 276 g | Pack allocation 300 g including BMS, case, connectors, thermal pad |
| Cell internal resistance allocation | 20 mΩ/cell | 6 × 20 = 120 mΩ |
| Interconnect + BMS resistance allocation | 4 + 6 = 10 mΩ | Pack total **130 mΩ** |
| Pack voltage range | 18.0–25.2 V | 6 × 3.0–4.2 V |
| Usable depth of discharge | 85 % | 56.61 Wh usable |
| Reserve of nominal energy | 20 % | 13.32 Wh (23.5 % of usable) |
| Mission-available energy | **43.29 Wh** | Usable − reserve |
| Mass allocation | 300 g | Matches P3 BOM (`PRT-004` battery allocation) |
| Specific energy | 222 Wh/kg | Pack-level allocation |
| Continuous / peak / short-circuit current | 15 A / 25 A (10 s) / 40 A (100 µs) | BMS limits; main fuse 30 A |
| Charge | 1.5 A (0.5C), 25.2 V CV, 2.5 h nominal | CC/CV, 90 % charge efficiency |
| Discharge efficiency | 95 % | Allocation; not measured |
| Voltage sag at 15 A / 25 A | 1.95 V / 3.25 V | Terminal 20.25 V / 18.95 V, above 18.0 V cutoff |
| Cold capacity factor | 0.90 | With heater at ≥ −5 °C; allocation |
| Ageing capacity factor | 0.95 | End-of-mission-life allocation |

**Cell selection envelope (not yet selected):** 18650-class Li-ion, ≥ 3.0 Ah, ≥ 15 A continuous discharge, ≥ 25 A 10 s pulse, ≥ 90 % capacity at −5 °C after heater, charge 0–45 °C, discharge −20 to +60 °C cell (subject to ECR-0001), UN 38.3 transport and IEC 62133 cell/pack test evidence required before selection. No supplier cell, BMS, heater, connector or charger is selected: the cell is not selected, mass, resistance, capacity and temperature factors are allocations and **not measured**.

**Pack mechanical/thermal:** replaceable sealed pack with retention latch, keyed polarity, 2-pin sealed 30 A main connector, 3-pin sealed 5 A charge connector, 2 × NTC on cell group, thermal pad to the insulated bay wall, 10 W polyimide heater on the cell group, no user-accessible live terminals. The battery bay is thermally isolated from the chassis (15 K/W to chassis, 5 K/W to ambient, 320 J/K pack) so electronics heat does not drive the cells. The bay has a pressure-equalising ePTFE breather consistent with P3.

## 2. BMS architecture

The BMS is a 6-series protection and telemetry module with:

- per-cell voltage sensing (6 channels) and passive balancing (30 mA class);
- pack current shunt (bidirectional, ±30 A range) and coulomb-counting SoC;
- 2 × NTC cell-group temperature plus board temperature;
- charge FET, discharge FET, precharge path (10 Ω, 2 s timeout) and independent hardware comparator for overvoltage, undervoltage, overcurrent/short-circuit and overtemperature;
- independent 30 A main fuse and a normally-open main contactor in the motor rail (hardware E-stop/watchdog path, ≤ 200 ms);
- I2C telemetry to the MCU at 10 Hz (300 ms period), reporting pack voltage, current, cell voltages, temperatures, SoC, SoH and protection flags;
- no payload release authority: the BMS can only set health/inhibit flags; the latch rail remains gated by the physical arm switch AND `LATCH_ENABLE` and is unpowered in SAFE_LOCKED.

The BMS state machine is specified in [`bms_state_machine.md`](bms_state_machine.md) and [`../data/bms_transitions.csv`](../data/bms_transitions.csv).

## 3. BMS protection matrix

The machine-readable matrix is [`../data/bms_protection_matrix.csv`](../data/bms_protection_matrix.csv) (20 rows). Summary:

| ID | Function | Threshold | Delay | Action | Requirement |
| :--- | :--- | :--- | :--- | :--- | :--- |
| BMS-OV-WARN | Cell overvoltage warning | 4.15 V/cell | none | Warn, reduce charge current | SYS-PWR-003 |
| BMS-OV-TRIP | Cell overvoltage trip | 4.25 V/cell | 100 ms | Open charge FET, latch fault | SYS-PWR-003, SAF-012 |
| BMS-OV-REL | Overvoltage release | 4.10 V/cell | 5 s below | Charge only after service/self-test | SYS-PWR-003 |
| BMS-UV-WARN | Cell undervoltage warning | 3.00 V/cell | none | Warn, command return-to-home | SYS-PWR-002, SAF-006 |
| BMS-UV-TRIP | Cell undervoltage trip | 2.80 V/cell | 100 ms | Open discharge FET, latch fault, locks closed | SYS-PWR-003, SAF-012 |
| BMS-UV-REL | Undervoltage release | 3.00 V/cell | after charge | Allow discharge after service | SYS-PWR-003 |
| BMS-OC-L1 | Overcurrent level 1 | 18 A | 10 s | Derate, warn, log | SYS-PWR-003/004 |
| BMS-OC-L2 | Overcurrent level 2 | 25 A | 1 s | Open contactor, latch fault | SYS-PWR-003, SAF-012 |
| BMS-SC | Short circuit | 40 A | 100 µs | Hardware comparator opens path; fuse backup | SYS-PWR-003, SAF-012 |
| BMS-IMB | Cell imbalance | 50 mV | 5 s | Warn, inhibit charge, service | SYS-PWR-003 |
| BMS-CHG-TEMP | Charge temperature window | 0–45 °C | 1 s | Inhibit charge, warn | SYS-PWR-003, SAF-018 |
| BMS-DIS-TEMP | Discharge temperature window | −20 to 60 °C | 1 s | Derate >50 °C, cutoff 60 °C | SYS-PWR-003, SAF-018 |
| BMS-PRE | Precharge timeout | ≥ 18 V in 2.0 s | 2 s | Open contactor, latch fault | SYS-PWR-004, SAF-007 |
| BMS-SOC-RES | Reserve warning | 20 % SoC | 1 s | Warn, stop placement, plan return | SYS-PWR-002, SAF-006 |
| BMS-SOC-RTH | Return-home threshold | 10 % SoC | 1 s | Command return-to-home | SYS-PWR-002, SAF-006 |
| BMS-SOC-STOP | Safe-stop threshold | 5 % SoC | 1 s | Safe stop, locks closed, beacon | SYS-PWR-002, SAF-006 |
| BMS-SOH | State-of-health warning | 80 % SoH | per charge | Warn, limit mission, service | SYS-PWR-003 |
| BMS-FUSE | Main fuse | 30 A | time-current | Backup interrupt, service replacement | SYS-PWR-003, SAF-012 |
| BMS-CONTACTOR | Contactor feedback | aux mismatch | 200 ms | Open path, latch fault | SAF-007, SAF-009 |
| BMS-COMM | Telemetry loss | 300 ms period | 3 missed frames | Inhibit arming, safe stop | SAF-012, SAF-018 |

**Discharge temperature note:** the 60 °C cutoff and 50–60 °C derating implement the proposed [ECR-0001](../../../01-requirements/change-requests/ECR-0001-thermal-discharge-limit.md). Until it is approved, the baseline SYS-PWR-003 text (+55 °C discharge limit) is not changed and +55 °C ambient operation cannot be claimed compliant.

## 4. Sensor-node primary cell

| Parameter | Value |
| :--- | ---: |
| Cell class | Li-SOCl2 ER14505-class, 3.6 V, 2.4 Ah |
| Cell energy | 8.64 Wh |
| Usable fraction | 0.70 → 6.048 Wh |
| Temperature derating | 0.80 → **4.838 Wh** derated usable |
| Sleep current | 10 µA → 36 µW |
| Sensor average | 0.2 mW |
| MCU average | 0.1 mW |
| Regulator efficiency | 0.85 |
| Base 30-day energy (sleep + sensor + MCU) | 0.285 Wh |
| Radio: 30 mA × 24 s/day transmit, 8 mA × 60 s/day receive | 0.036 Wh over 30 days |
| **Total 30-day energy** | **0.321 Wh** |
| Fraction of derated usable | **6.6 %** |
| Pass | Yes — 4.517 Wh remaining |

The sensor-node primary cell is non-rechargeable and sealed in the node housing. The 30-day budget is analytical; no cell discharge, low-power sleep, radio duty-cycle or temperature test was executed. P8/P9 must verify sleep current and radio energy with a prototype.

## 5. Limitations and open actions

- No supplier cell, BMS IC, protection FET, fuse, heater, connector or charger is selected; all parameters are allocations.
- No UN 38.3, IEC 62133, abuse, thermal-runaway, overcharge/over-discharge, short-circuit, crush, vibration or drop test was executed.
- BMS protection coordination, contactor weld, FET short, NTC open/short, fuse coordination, precharge and telemetry-loss fault injection remain untested (OA-09/RISK-032).
- Cold-temperature capacity, heater thermostat and charge-inhibit behaviour remain untested (OA-10/RISK-033).
- ECR-0001 is proposed only; the 60 °C cell limit is not yet an approved requirement (OA-01/RISK-025).
