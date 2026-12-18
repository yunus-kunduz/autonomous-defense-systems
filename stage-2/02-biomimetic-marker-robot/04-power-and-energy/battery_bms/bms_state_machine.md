# BMS State Machine (SM-PWR-001, P4)

- **Baseline:** P4 (2026-12-18)
- **Status:** Host analytical state-machine specification; no firmware, BMS hardware, HIL or fault-injection test executed
- **Machine-readable transitions:** [`../data/bms_transitions.csv`](../data/bms_transitions.csv)
- **Related:** [Battery and BMS design](battery_bms_design.md), [Power and energy report](../power_energy_report.md), [ICD](../../02-architecture/icd/icd.md)

## 1. Purpose and boundary

`SM-PWR-001` governs battery charge, discharge, precharge, derating and latched-fault behaviour. It reports health and protection flags to the MCU over I2C (ICD-002) and can open the main path through the BMS FETs and, for motor power, the hardware contactor loop. It has **no authority** over payload latches: the single placement gate, physical arm switch, latch AND gate and pulse limiter remain in the P2/P3 payload domain. A BMS fault only inhibits arming, motion and placement and keeps latches closed.

## 2. States (10)

| State | Meaning | Main path | Telemetry health |
| :--- | :--- | :--- | :--- |
| OFF | Pack removed or shipping isolation; no outputs | Open | Invalid / no telemetry |
| SHIP | Ship mode, minimal leakage, discharge FET off | Open | Invalid (wake only) |
| STANDBY | Pack present, self-test pass, outputs off | Open | Valid, not ready-for-discharge |
| PRECHARGE | Precharge resistor limiting inrush | Precharge path | Valid, precharge |
| READY | Contactor closed / bus precharged, no load | Closed | Valid, ready |
| DISCHARGE | Load enabled, current within limits | Closed | Valid, discharging |
| CHARGE | Charge FET enabled, discharge FET off | Charge path | Valid, charging |
| DERATED | Discharge current limited to 5 A; cell ≥ 50 °C or SoC < 20 % | Closed | Valid, degraded |
| FAULT_LATCHED | Protection trip latched; path open; service required | Open | Invalid; fault flags |
| SERVICE | Authorised service/diagnosis; outputs off | Open | Service mode |

## 3. Transitions (24)

| ID | From | To | Trigger | Guard | Action |
| :--- | :--- | :--- | :--- | :--- | :--- |
| T01 | OFF | STANDBY | Pack inserted | Self-test pass, temperature within limits | Enable telemetry, discharge FET off |
| T02 | STANDBY | PRECHARGE | Discharge request | SoC ≥ 10 %, no latched fault, contactor feedback open | Close precharge path, start 2 s timer |
| T03 | PRECHARGE | READY | Bus ≥ 18 V | Within 2 s, no overcurrent | Close main contactor, open precharge |
| T04 | PRECHARGE | FAULT_LATCHED | Timeout or bus low | 2 s elapsed or bus < 18 V | Open precharge, latch fault |
| T05 | READY | DISCHARGE | Load enable | Contactor closed, temperature within discharge window | Enable discharge FET, publish health valid |
| T06 | DISCHARGE | READY | Load disable | Current < 1 A | Disable discharge FET, keep contactor per request |
| T07 | READY | CHARGE | Charger detected | 0–45 °C, no latched fault, imbalance ≤ 50 mV | Enable charge FET, disable discharge FET |
| T08 | CHARGE | READY | Charge complete | Current < 0.1 A at 25.2 V | Disable charge FET, balance if needed |
| T09 | CHARGE | FAULT_LATCHED | Overvoltage/overtemperature/overcurrent | Threshold exceeded | Open charge FET, latch fault |
| T10 | DISCHARGE | DERATED | Cell ≥ 50 °C or SoC < 20 % | No critical fault | Limit current to 5 A, warn, request return |
| T11 | DERATED | DISCHARGE | Cell < 45 °C and SoC ≥ 25 % | Temperature and SoC recovered | Restore normal current limit |
| T12 | DERATED | FAULT_LATCHED | Cell ≥ 60 °C | Cutoff threshold | Open contactor, latch fault, locks closed |
| T13 | ANY | FAULT_LATCHED | Undervoltage/overcurrent/short/imbalance/sensor fault | Hardware or firmware threshold | Open path, latch fault, log |
| T14 | FAULT_LATCHED | SERVICE | Service authentication | Authorised service, cause recorded | Allow diagnosis, outputs off |
| T15 | SERVICE | STANDBY | Service complete | Self-test pass, fault cleared | Clear latched fault, outputs off |
| T16 | STANDBY | SHIP | Ship command | SoC 30–50 %, no fault | Disable discharge FET, enable ship mode |
| T17 | SHIP | STANDBY | Wake input | Pack present, self-test pass | Enable telemetry |
| T18 | STANDBY | OFF | Pack removed | No current | Save SoC/SoH, all outputs off |
| T19 | CHARGE | STANDBY | Charger removed | Current < 0.1 A | Disable charge FET, outputs off |
| T20 | DISCHARGE | FAULT_LATCHED | SoC < 5 % | Safe-stop threshold | Open contactor, latch fault, locks closed |
| T21 | READY | FAULT_LATCHED | Contactor feedback mismatch | Aux contact disagrees for 200 ms | Open path, latch fault |
| T22 | DERATED | READY | Load disable | Current < 1 A | Disable discharge FET, keep derate flag |
| T23 | FAULT_LATCHED | OFF | Pack removed | Service record saved | All outputs off |
| T24 | OFF | SERVICE | Service connection | Authorised service | Enable diagnosis only |

## 4. Invariants and failure behaviour

1. **No simultaneous charge and discharge:** charge FET and discharge FET are never enabled together; dead time ≥ 10 ms.
2. **Safe default:** OFF, SHIP, FAULT_LATCHED and SERVICE keep the main path open and the latch rail unpowered; payload latches remain mechanically closed.
3. **Independent hardware authority:** overvoltage, undervoltage, overcurrent, short-circuit and overtemperature comparators can open the path even if the BMS MCU or firmware hangs; the 30 A fuse backs up the short-circuit trip.
4. **Charge window:** charging is inhibited outside 0–45 °C cell temperature and when imbalance > 50 mV or SoH < 80 %.
5. **Discharge window:** discharge is inhibited below −20 °C or above 60 °C cell (ECR-0001 proposed), derated from 50 °C, and high-power mode is prohibited above 50 °C ambient.
6. **Latching faults:** all protection trips latch; recovery requires authorised service (T14→T15), not a remote command.
7. **Telemetry loss:** three missed 300 ms frames set the health flag invalid; the MCU inhibits arming and enters safe stop; the BMS does not rely on the MCU for protection.
8. **Precharge:** main contactor closes only after bus ≥ 18 V within 2 s; otherwise a latched fault is set.
9. **Contactor weld:** aux-contact mismatch for 200 ms sets a latched fault and opens the path; a welded contactor is detected before the next arming.
10. **No payload authority:** the BMS never writes `LATCH_ENABLE` or a cell driver; the most it can do is remove a health permission.

## 5. Verification status

The state machine is checked for reachability, complete transitions and invariants by the P4 validator and tests at specification level only. No firmware was built, no BMS hardware exists, and no HIL, fault-injection, short-circuit, overcharge, over-discharge or thermal-runaway test was executed; host specification checks are not executed hardware evidence. Fault-injection verification is tracked as OA-09/RISK-032 and external battery safety testing as OA-04/RISK-007.
