# Power, Energy, BMS and Thermal Design (P4)

- **Baseline:** P4 (2026-12-18)
- **Status:** Complete — host analytical reference baseline; no bench, UN 38.3/IEC 62133, environmental chamber, EMC, or field test executed. CDR input with open actions OA-01/OA-02/OA-04/OA-07/OA-08 carried forward.
- **Related:** [Power and energy report](power_energy_report.md), [Battery and BMS design](battery_bms/battery_bms_design.md), [BMS state machine](battery_bms/bms_state_machine.md), [Mission energy report](mission_energy/mission_energy_report.md), [Thermal report](thermal/thermal_analysis_report.md), [Charging, connectors and wiring](electrical/charging_connectors_wiring.md), [ECR-0001](../../01-requirements/change-requests/ECR-0001-thermal-discharge-limit.md), [P4 CDR checklist](cdr_input/p4_cdr_checklist.md), [P4 verification summary](../../12-results-and-evidence/p4/p4_verification_summary.md)

## 1. Summary

P4 closes the P2 preliminary power, energy, BMS and thermal allocations at host analytical level. The pack remains a replaceable 6S1P 18650-class Li-ion pack: 22.2 V nominal, 3.0 Ah, 66.6 Wh, 300 g allocation. With 85 % usable depth of discharge and a 20 % reserve of nominal pack energy, the mission-available energy is **43.29 Wh**. The 45 min nominal mission needs **27.65 Wh** (margin **56.6 %**); the 90 min eco mission needs **35.41 Wh** (margin **22.3 %**). The 72 h standby budget is **7.20 Wh** at 100 mW average.

The detailed load budget refines the P2 placeholder modes to standby 0.10 W, idle 15 W, eco 24 W, nominal 36 W, high 55 W and placement 45 W (pack-side allocations). BMS continuous/peak margins are **41.1 % / 135.2 %** against the worst-case 10.63 A peak allocation (216 W motor envelope plus 20 W avionics at 22.2 V). The sensor-node ER14505-class primary cell uses **0.321 Wh** over 30 days against 4.838 Wh derated usable energy (6.6 %).

The thermal lumped model confirms that at +55 °C ambient the sealed enclosure cannot hold the battery below +55 °C: predicted battery temperature is **57.36 °C in eco**, **58.09 °C in nominal**, and **59.29 °C in high** (high mode is prohibited above 50 °C ambient). The design therefore uses a **60 °C cell discharge cutoff with warning at 55 °C and derating from 50 °C**, formalised as proposed [ECR-0001](../../01-requirements/change-requests/ECR-0001-thermal-discharge-limit.md); the SRS baseline is unchanged until that ECR is approved. Charging remains inhibited outside 0–45 °C. At −20 °C, a 10 W battery heater with an insulated bay preheats the pack to −5 °C in **9.5 min** using **1.59 Wh** (from the charger before the mission; pack-powered preheat is CONOPS-limited).

## 2. Scope boundary

This phase preserves the civil/industrial scope fixed in [ADR-0001](../../00-program-management/decisions/ADR-0001-product-scope-and-safety-boundary.md) and the visible, recoverable marker payload with a single fail-closed placement gate in [ADR-0002](../../00-program-management/decisions/ADR-0002-visible-recoverable-marker-payload.md). No mine, explosive, incendiary, pyrotechnic actuator, hidden or injury-causing debris, weapon, effector, targeting/engagement function, covert placement, destructive anti-tamper, or second release path is introduced. P4 adds no payload actuation path: the BMS can only inhibit arming, motion and placement through health flags; payload latches remain closed on power loss and are controlled only by the P2/P3 single placement gate.

## 3. Deliverables

| Deliverable | Path | Result |
| :--- | :--- | :--- |
| Power and energy report | [`power_energy_report.md`](power_energy_report.md) | Integrated P4 results, architecture, limitations and CONOPS rules |
| Battery and BMS design | [`battery_bms/battery_bms_design.md`](battery_bms/battery_bms_design.md) | 6S1P pack model, cell/BMS selection envelope, 20-row protection matrix, sensor-node budget |
| BMS state machine | [`battery_bms/bms_state_machine.md`](battery_bms/bms_state_machine.md), [`data/bms_transitions.csv`](data/bms_transitions.csv) | 10 states, 24 transitions, invariants and failure behaviour |
| Mission energy report | [`mission_energy/mission_energy_report.md`](mission_energy/mission_energy_report.md), [`data/mission_profiles.csv`](data/mission_profiles.csv), [`data/power_budget.csv`](data/power_budget.csv) | Mode budget, M45/M90 profiles, endurance, standby and scenario margins |
| Thermal analysis report | [`thermal/thermal_analysis_report.md`](thermal/thermal_analysis_report.md), [`data/thermal_nodes.csv`](data/thermal_nodes.csv) | Lumped steady-state/transient model, hot/cold ambient results, ECR-0001 |
| Charging, connector and wiring design | [`electrical/charging_connectors_wiring.md`](electrical/charging_connectors_wiring.md), [`data/wiring_schedule.csv`](data/wiring_schedule.csv) | 10 circuits, AWG/fuse/connector/voltage-drop/current-density checks |
| P4 analysis reference model | [`analysis/run_p4_analysis.py`](analysis/run_p4_analysis.py) | Python stdlib; regenerates results JSON and all P4 CSVs; inputs hashed |
| P4 analysis results | [`data/p4_analysis_results.json`](data/p4_analysis_results.json) | Machine-readable battery, load, mission, standby, thermal, BMS, wiring and scenario results |
| Design parameters | [`data/power_parameters.json`](data/power_parameters.json) | Source-of-truth P4 electrical, thermal, BMS and wiring inputs (schema 1.0) |
| Thermal clarification | [`../../01-requirements/change-requests/ECR-0001-thermal-discharge-limit.md`](../../01-requirements/change-requests/ECR-0001-thermal-discharge-limit.md) | Proposed discharge limit 60 °C cell / warning 55 °C / derate 50 °C / high mode prohibited above 50 °C ambient; pending approval |
| P4 traceability | [`data/p4_traceability.csv`](data/p4_traceability.csv) | 12 P4 artefact-to-requirement links |
| P4 CDR checklist | [`cdr_input/p4_cdr_checklist.md`](cdr_input/p4_cdr_checklist.md) | Exit-criteria, deliverable, safety-boundary and open-action checks |
| P4 evidence summary | [`../../12-results-and-evidence/p4/p4_verification_summary.md`](../../12-results-and-evidence/p4/p4_verification_summary.md) | Commands, numeric results, test inventory, limitations |

## 4. Key results

| Check | Result | Evidence |
| :--- | :--- | :--- |
| Pack | 6S1P, 22.2 V, 3.0 Ah, 66.6 Wh; usable 56.61 Wh; reserve 13.32 Wh (23.5 % of usable); mission-available **43.29 Wh**; 130 mΩ, sag 1.95 V at 15 A / 3.25 V at 25 A | `p4_analysis_results.json` |
| Load budget | standby 0.10 W, idle 15 W, eco 24 W, nominal 36 W, high 55 W, placement 45 W; worst-case peak 10.63 A; BMS 15 A continuous margin 41.1 %, 25 A peak margin 135.2 % | `power_budget.csv` |
| 45 min nominal mission | **27.65 Wh**, margin **56.6 %** over the 43.29 Wh mission-available energy | `mission_profiles.csv` |
| 90 min eco mission | **35.41 Wh**, margin **22.3 %** | `mission_profiles.csv` |
| 72 h standby | 100 mW average, **7.20 Wh**; 72 h standby + 45 min nominal mission still has 30.5 % margin; 72 h standby + 90 min eco mission has 1.9 % margin → recharge required | `p4_analysis_results.json` |
| Endurance | eco 108.2 min (capped at 90), nominal 72.2 min, high 47.2 min (time-limited); standby 432 h | `power_budget.csv` |
| Cold / hot scenarios | −20 °C external preheat: 45 min margin **20.8 %**; pack-powered preheat 14.8 %; 90 min cold not supported; +55 °C 45 min margin 48.7 % | `p4_analysis_results.json` |
| Thermal at +55 °C | battery **57.36 °C eco**, **58.09 °C nominal**, **59.29 °C high**; high mode prohibited >50 °C ambient; surface up to **61.77 °C nominal** → touch guards required; 60 °C cell limit needs ECR-0001 | `thermal_nodes.csv` |
| Cold start | 10 W heater, 320 J/K pack, 5 K/W bay; 1.59 Wh preheat to −5 °C in 9.5 min; 3.0 W maintain, 3.0 Wh per 60 min | `p4_analysis_results.json` |
| Sensor node | ER14505-class 3.6 V 2.4 Ah = 8.64 Wh; derated usable 4.838 Wh; 30-day use **0.321 Wh** (6.6 %), margin 1409 % | `p4_analysis_results.json` |
| BMS | 20 protection rows (OV/UV/OC/short/imbalance/temperature/precharge/SoC/SoH/fuse/contactor/telemetry); independent hardware comparator and fuse; 10-state/24-transition state machine | `bms_protection_matrix.csv` |
| Wiring | 10 circuits; max power drop 0.60 % (WIR-002) ≤ 2 %; max signal drop 0.80 % (WIR-006) ≤ 1 %; max current density 3.20 A/mm² ≤ 4 A/mm² | `wiring_schedule.csv` |

## 5. Open actions carried forward

| ID | Action | Owner | Due | Risk |
| :--- | :--- | :--- | :--- | :--- |
| OA-01 | Approve or reject ECR-0001 (60 °C cell discharge cutoff, warning 55 °C, derate 50 °C, high mode prohibited >50 °C ambient); execute thermal chamber test at −20/+55 °C; if ECR rejected, +55 °C operation cannot be closed within SYS-PWR-003 as written | Systems + Safety + Power | CDR / P9 | RISK-025, RISK-031 |
| OA-02 | Confirm supplier cell/BMS mass (300 g pack allocation), actuator mass/power, avionics power and capacity at −20/+55 °C; no supplier data selected | Power + Systems | CDR | RISK-003, RISK-007, RISK-026 |
| OA-04 | Execute external bench, UN 38.3/IEC 62133, thermal chamber, EMC, HIL, endurance and field verification; none executed | V&V + Systems | P9–P12 | RISK-007, RISK-008, RISK-019 |
| OA-05 | Select actuator ≥ 2.0 N·m continuous / ≥ 3.0 N·m peak within 25 g or restrict gait duty; P4 peak current envelope 216 W assumes the P3/P2 allocation | Mechanical + Power | CDR | RISK-026 |
| OA-07 | Production sealing, gasket, breather, IP67 plan and material coupons remain open; thermal model assumes sealed enclosure with no fan | Manufacturing + Materials | CDR / P9 | RISK-015, RISK-030 |
| OA-08 | Detailed FEA/CFD, full 3D CAD/CAM and first-article inspection remain open; P4 thermal model is lumped analytical only | Mechanical + V&V | CDR / P9 | RISK-019 |
| OA-09 | BMS protection coordination and fault-injection test: hardware comparator, contactor weld, FET short, NTC open/short, fuse coordination, precharge, telemetry loss; no BMS hardware or HIL test executed | Power + Safety + V&V | P5 / P9 | RISK-007, RISK-032 |
| OA-10 | Cold-weather CONOPS and heater control verification: external preheat, heater thermostat, BMS charge inhibit <0 °C, −20 °C capacity and voltage-sag bench test | Power + Systems + V&V | P9 | RISK-006, RISK-033 |

## 6. Honesty rule

All P4 numbers are host-side analytical reference calculations using engineering allocations; bench, chamber and external tests are not executed and no external evidence is claimed. No battery cell, BMS, heater, connector, fuse, charger, thermal chamber, UN 38.3, IEC 62133, EMC, HIL, endurance or field test was executed. No supplier datasheet is selected or claimed. No compliance, certification or production-release claim is made. ECR-0001 is **proposed**, not approved; the SRS baseline is unchanged.
