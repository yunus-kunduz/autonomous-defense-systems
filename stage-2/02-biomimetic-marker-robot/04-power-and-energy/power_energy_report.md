# P4 Power, Energy, BMS and Thermal Report

- **Baseline:** P4 (2026-12-18)
- **Status:** Host analytical reference baseline; no bench, chamber, UN 38.3/IEC 62133, EMC, HIL or field test executed
- **Machine-readable companion:** [`data/p4_analysis_results.json`](data/p4_analysis_results.json), [`data/power_budget.csv`](data/power_budget.csv), [`data/mission_profiles.csv`](data/mission_profiles.csv), [`data/thermal_nodes.csv`](data/thermal_nodes.csv), [`data/bms_protection_matrix.csv`](data/bms_protection_matrix.csv), [`data/wiring_schedule.csv`](data/wiring_schedule.csv)
- **Related:** [Battery/BMS design](battery_bms/battery_bms_design.md), [Mission energy](mission_energy/mission_energy_report.md), [Thermal](thermal/thermal_analysis_report.md), [Wiring](electrical/charging_connectors_wiring.md), [ECR-0001](../../01-requirements/change-requests/ECR-0001-thermal-discharge-limit.md)

## 1. Summary

P4 converts the P2 preliminary budgets into an executable power, energy, BMS and thermal reference model. The battery remains a 6S1P 18650-class Li-ion pack (22.2 V nominal, 3.0 Ah, 66.6 Wh, 300 g allocation). The model applies an 85 % usable depth of discharge and a 20 % reserve of nominal energy, giving 43.29 Wh mission-available. The 45 min nominal mission uses 27.65 Wh (56.6 % margin) and the 90 min eco mission uses 35.41 Wh (22.3 % margin). The 72 h standby budget is 7.20 Wh.

The refined load budget reduces the P2 placeholder modes to standby 0.10 W, idle 15 W, eco 24 W, nominal 36 W, high 55 W and placement 45 W. The worst-case peak current allocation (216 W motors plus 20 W avionics at 22.2 V) is 10.63 A, leaving 41.1 % margin to the 15 A BMS continuous limit and 135.2 % to the 25 A peak limit.

The thermal model resolves the P2 hot-ambient issue only through a proposed requirement clarification: at +55 °C ambient the battery reaches 57.36 °C in eco and 58.09 °C in nominal, so a 60 °C cell discharge cutoff (warning 55 °C, derate 50 °C, high mode prohibited above 50 °C ambient) is required. [ECR-0001](../../01-requirements/change-requests/ECR-0001-thermal-discharge-limit.md) records the proposal; it is **not approved** and no SRS baseline change is made in P4. At −20 °C a 10 W heater preheats the insulated pack to −5 °C in 9.5 min (1.59 Wh), after which 3.0 W maintains the bay.

## 2. Architecture

```text
6S1P Li-ion pack (HW-BATT: 22.2 V nom, 18.0-25.2 V, 3.0 Ah, 66.6 Wh, 300 g)
  |  cell voltage x6, pack current, 2x NTC, BMS MCU + independent HW comparator
  |  charge FET / discharge FET / precharge / fuse 30 A
  +--> main contactor (HW-ESTOP + watchdog, <=200 ms) --> VMOT --> 18 joint actuators
  +--> latch AND gate (arm switch AND LATCH_ENABLE) --> VLATCH --> one-hot payload drivers
  +--> DC-DC: 12 V / 5 V / 3.3 V / 1.8 V --> MCU, SoC, sensors, radio, payload board
  +--> 10 W battery heater (thermostat, charge-port preheat) --> insulated battery bay
  +--> BMS telemetry (I2C, 10 Hz, 300 ms period) --> MCU health/inhibit only
```

The BMS has no payload release authority. It reports health and opens the main path on fault; the P2/P3 single placement gate, physical arm switch and latch AND gate remain the only way to energise a payload latch. On brownout or power loss the main contactor opens, the latch rail is unpowered and all latches remain mechanically closed.

## 3. Power budget

| Mode | SoC (W) | Motors (W) | Sensors/radio (W) | MCU/misc (W) | Converter (W) | Payload (W) | Total (W) | Current at 22.2 V (A) | Endurance (min) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| standby | 0.0 | 0.0 | 0.06 | 0.02 | 0.02 | 0.0 | **0.10** | 0.005 | 432 h |
| idle | 3.0 | 8.0 | 2.0 | 1.0 | 1.0 | 0.0 | **15.0** | 0.676 | 173.2 |
| eco | 3.5 | 16.0 | 3.0 | 1.0 | 0.5 | 0.0 | **24.0** | 1.081 | 108.2 |
| nominal | 7.5 | 24.0 | 3.0 | 1.0 | 0.5 | 0.0 | **36.0** | 1.622 | 72.2 |
| high | 15.0 | 34.0 | 4.0 | 1.0 | 1.0 | 0.0 | **55.0** | 2.477 | 47.2 |
| placement | 8.0 | 30.0 | 4.0 | 1.0 | 1.0 | 1.0 | **45.0** | 2.027 | 57.7 |

Eco endurance is 108.2 min analytically; the energy manager caps eco at 90 min to preserve margin. High mode is time-limited (47.2 min analytical endurance) and prohibited above 50 °C ambient. All mode values are engineering allocations pending P5/P6 measured loads; converter losses are included in the converter column.

### 3.1 Current and protection margins

| Item | Value | Margin |
| :--- | ---: | ---: |
| Worst-case peak current (216 W motor envelope + 20 W avionics at 22.2 V) | 10.63 A | — |
| BMS continuous limit | 15.0 A | +41.1 % |
| BMS peak limit (10 s) | 25.0 A | +135.2 % |
| Main fuse rating | 30.0 A | backs up BMS short-circuit trip at 40 A / 100 µs |
| Battery connector / main wire | 30 A sealed 2-pin / 10 AWG | current density 2.85 A/mm² ≤ 4 A/mm² |
| Pack resistance | 130 mΩ | sag 1.95 V at 15 A, 3.25 V at 25 A |
| Terminal at continuous / peak | 20.25 V / 18.95 V | above 18.0 V cutoff |

The 5 V latch rail pulse (≤ 0.5 A for ≤ 1.0 s, 2.5 J) is supplied by the separate AND-gated latch rail and does not pass through the motor contactor.

## 4. Mission energy

Full profiles are in [`mission_energy/mission_energy_report.md`](mission_energy/mission_energy_report.md). Scenario margins:

| Scenario | Available (Wh) | Mission (Wh) | Margin | Disposition |
| :--- | ---: | ---: | ---: | :--- |
| M45 nominal at 25 °C | 43.29 | 27.65 | **+56.6 %** | Pass |
| M90 eco at 25 °C | 43.29 | 35.41 | **+22.3 %** | Pass |
| M45 at +55 °C, eco derate (ageing 0.95) | 41.13 | 27.65 | +48.7 % | Pass with ECR-0001 |
| M45 at −20 °C, external preheat (cold×ageing 0.855) | 37.01 | 30.65 | **+20.8 %** | Pass with CONOPS preheat |
| M45 at −20 °C, pack-powered preheat | 37.01 | 32.24 | +14.8 % | Below 20 %; external preheat required |
| M90 eco at −20 °C | 37.01 | 39.91 | −7.2 % | Not supported; limit to M45 |
| M45 after 72 h standby | 36.09 | 27.65 | +30.5 % | Pass |
| M90 after 72 h standby | 36.09 | 35.41 | +1.9 % | Recharge before 90 min mission |

**CONOPS rules:** (1) a 90 min mission starts from a full charge or after ≤ 24 h standby; (2) a 45 min nominal mission is supported after 72 h standby; (3) a cold mission uses charger-side preheat (or accepts reduced margin); (4) 90 min cold missions are not supported; (5) high mode is limited to short bursts and prohibited above 50 °C ambient.

## 5. BMS and sensor node

The BMS model has 20 protection/telemetry rows covering cell overvoltage, undervoltage, overcurrent levels 1/2, short circuit, imbalance, charge and discharge temperature windows, precharge timeout, SoC reserve/return/safe-stop, SoH, fuse, contactor feedback and telemetry loss. The 10-state/24-transition state machine is in [`battery_bms/bms_state_machine.md`](battery_bms/bms_state_machine.md). Independent hardware protection (comparator, fuse, contactor loop) remains authoritative if the BMS MCU hangs.

The sensor-node ER14505-class primary cell (3.6 V, 2.4 Ah, 8.64 Wh) has 4.838 Wh derated usable energy after a 0.7 usable fraction and 0.8 temperature derating. The 30-day budget (5 µA-class sleep, 0.2 mW sensor, 0.1 mW MCU, 24 s/day transmit at 30 mA, 60 s/day receive at 8 mA, 85 % regulator efficiency) is 0.321 Wh, 6.6 % of derated usable energy. The budget is analytical; no cell discharge or low-power sleep test was executed.

## 6. Thermal

The lumped model (surface 0.22 m², h_eff 14.5 W/m²K, R_surface 0.313 K/W, R_chassis-surface 0.05 K/W, battery-to-chassis 15 K/W, battery-to-ambient 5 K/W, 320 J/K pack) predicts:

| Ambient | Mode | Enclosure heat (W) | Surface (°C) | Battery (°C) | Cell limit 60 °C | Status |
| ---: | :--- | ---: | ---: | ---: | :--- | :--- |
| +25 °C | eco | 13.6 | 29.3 | 27.4 | Pass | Pass |
| +25 °C | nominal | 21.6 | 31.8 | 28.1 | Pass | Pass |
| +25 °C | high | 34.8 | 35.9 | 29.3 | Pass | Pass |
| +55 °C | eco | 13.6 | 59.3 | 57.4 | Pass | Pass with ECR-0001 |
| +55 °C | nominal | 21.6 | 61.8 | 58.1 | Pass | Pass with ECR-0001; touch guard |
| +55 °C | high | 34.8 | 65.9 | 59.3 | Below 60 but policy prohibits high >50 °C ambient | RESTRICTED |
| −20 °C | cold start | — | — | −5 target | Heater 10 W | Preheat 1.59 Wh / 9.5 min |

**Hot-ambient disposition:** the sealed enclosure has no active cooling (IP67). At +55 °C ambient the battery is at 57.4–58.1 °C in eco/nominal, so the P2 discharge limit of +55 °C as a cell-temperature limit cannot be met. P4 proposes ECR-0001: BMS discharge allowed to 60 °C cell, warning at 55 °C, continuous derating from 50 °C, high mode prohibited above 50 °C ambient, charging remains 0–45 °C. If the ECR is rejected, +55 °C operation is not compliant and OA-01 remains open. Surface temperatures above 55 °C require guards and hot-surface labels (RISK-031).

**Cold disposition:** the 10 W heater brings the insulated pack from −20 °C to −5 °C in 570.7 s (1.59 Wh); maintaining −5 °C needs 3.0 W. Charger-side preheat preserves the 20 % mission margin; pack-powered preheat drops the 45 min mission margin to 14.8 %, and 90 min cold missions are not supported. Charging is inhibited below 0 °C.

## 7. Charging, connectors and wiring

The charger is CC/CV, 1.5 A (0.5C), 25.2 V, 2.5 h nominal, with independent charge-temperature window 0–45 °C, reverse-polarity protection, TVS and a 5 A input fuse. Charging is through a separate keyed 3-pin sealed connector; the battery main connector is a 2-pin sealed 30 A keyed connector. No user-accessible live terminals.

The 10-circuit wiring schedule uses 10 AWG main, 12 AWG motor bus, 20 AWG latch, 18 AWG avionics/charger, 26–30 AWG signals. Maximum power voltage drop is 0.60 % (WIR-002) against a 2 % limit; maximum signal drop is 0.80 % (WIR-006) against a 1 % limit; maximum current density is 3.20 A/mm² (WIR-002) against 4 A/mm². Fuses: 30 A main, 15 A motor bus, 1 A latch, 3 A avionics, 5 A charger, 0.1–1 A signal branches. Creepage/clearance for 60 V DC pollution degree 2: ≥ 1.5 mm clearance, ≥ 3.0 mm creepage; conformal coating on power board.

## 8. Limitations

- All results are analytical allocations: no cell datasheet, BMS IC, heater, connector, fuse, charger, or wire sample was selected or measured.
- The thermal model is steady-state lumped-parameter plus a first-order battery cold transient; no CFD, detailed 3-D thermal network, solar load, contact resistance, altitude or humidity condensation model was executed, and no thermal chamber test exists.
- The energy model excludes battery ageing beyond a fixed 0.95 factor, cell-to-cell imbalance, self-discharge, cold voltage sag transient, and mission load measurement; P5/P6/P9 must replace allocations with measurements.
- ECR-0001 is proposed only; the SRS baseline is unchanged. No +55 °C compliance claim is made until the ECR is approved and chamber-tested.
- No UN 38.3, IEC 62133, EMC, HIL, endurance, drop, salt-fog or field test was executed. OA-01, OA-02, OA-04, OA-05, OA-07, OA-08, OA-09 and OA-10 remain open.
