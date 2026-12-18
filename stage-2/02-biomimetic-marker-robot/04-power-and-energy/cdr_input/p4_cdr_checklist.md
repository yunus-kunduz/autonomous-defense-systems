# P4 CDR Input Checklist — Power, Energy, BMS and Thermal

- **Baseline:** P4 (2026-12-18)
- **Status:** Self-assessed PASS for CDR input at host analytical level; no bench, chamber, UN 38.3/IEC 62133, EMC, HIL or field evidence
- **Related:** [P4 README](../README.md), [P4 verification summary](../../../12-results-and-evidence/p4/p4_verification_summary.md), [ECR-0001](../../../01-requirements/change-requests/ECR-0001-thermal-discharge-limit.md)

## 1. Exit criteria

P4 exit criterion from the phase README: *Energy budget with ≥ 20 % margin and reserve; BMS protections modelled; thermal limits consistent with environmental requirements.*

| Exit item | Result | Evidence |
| :--- | :--- | :--- |
| Energy budget with ≥ 20 % margin and reserve | M45 nominal 27.65 Wh, margin **56.6 %**; M90 eco 35.405 Wh, margin **22.3 %**; 20 % reserve (13.32 Wh) held; cold external-preheat M45 20.8 %; hot M45 48.7 % | `p4_analysis_results.json`, `mission_profiles.csv` |
| BMS protections modelled | 20 protection/telemetry rows; 10-state/24-transition state machine; independent hardware comparator, fuse, contactor; 0–45 °C charge / −20–60 °C discharge (ECR proposed) | `bms_protection_matrix.csv`, `bms_transitions.csv`, `bms_state_machine.md` |
| Thermal limits consistent with environmental requirements | Battery 57.36 °C eco / 58.09 °C nominal at +55 °C ambient, below proposed 60 °C cell limit; high mode prohibited >50 °C ambient; −20 °C preheat to −5 °C in 9.5 min / 1.59 Wh | `thermal_nodes.csv`, `thermal_analysis_report.md`, `ECR-0001` |
| Consistency condition | ECR-0001 is **proposed**, not approved; if rejected, +55 °C operation is not compliant and OA-01 remains open | `ECR-0001` |

## 2. P4 deliverables

| Deliverable | Present | Checked |
| :--- | :--- | :--- |
| Power/energy report | Yes | Numbers match generated results |
| Battery/BMS design | Yes | Pack model, protection matrix, sensor-node budget |
| BMS state machine | Yes | 10 states, 24 transitions, invariants, reachability |
| Mission energy report | Yes | M45/M90 profiles, scenario matrix, CONOPS rules |
| Thermal report | Yes | Steady-state nodes, cold transient, ECR, limitations |
| Charging/connector/wiring report | Yes | 10 circuits, drops, densities, fuses, connectors |
| Analysis generator | Yes | Stdlib-only, deterministic, input hashes recorded |
| Results JSON + CSVs | Yes | Recomputed by validator |
| P4 traceability | Yes | 12 artefact-to-requirement links |
| ECR-0001 | Yes | Proposed, baseline unchanged |
| P4 verification summary | Yes | Commands, outputs, tests, limitations |

## 3. Safety boundary checks

| Check | Result |
| :--- | :--- |
| Single placement gate preserved; no second release path | PASS |
| BMS has no payload release authority; can only inhibit via health flags | PASS |
| Latches closed on brownout/power loss; latch rail AND-gated and pulse-limited | PASS |
| No mine, explosive, incendiary, pyrotechnic, hidden debris, weapon, effector, targeting, covert or destructive anti-tamper function added | PASS |
| Charge inhibited outside 0–45 °C; discharge bounded at −20/60 °C (ECR proposed) | PASS (analytical) |
| High mode prohibited above 50 °C ambient; thermal guards required for >55 °C surfaces | PASS (design rule; guards not built/tested) |
| No certification/compliance claim; no bench/chamber/field evidence claimed | PASS |

## 4. Open actions

| ID | Action | Due |
| :--- | :--- | :--- |
| OA-01 | Approve/reject ECR-0001; thermal chamber test at −20/+25/+50/+55 °C; hot-surface guard verification | CDR / P9 |
| OA-02 | Supplier cell/BMS mass, resistance, capacity, temperature data; replace allocations | CDR |
| OA-04 | External bench, UN 38.3/IEC 62133, chamber, EMC, HIL, endurance, field verification | P9–P12 |
| OA-05 | Actuator continuous/peak torque and mass selection (P3 carry-over) | CDR |
| OA-07 | Production sealing/gasket/breather/IP67 plan (P3 carry-over) | CDR / P9 |
| OA-08 | Detailed FEA/CFD, full 3D CAD/CAM, first-article inspection (P3 carry-over) | CDR / P9 |
| OA-09 | BMS protection coordination and fault-injection test (hardware comparator, contactor weld, FET short, NTC fault, fuse, precharge, telemetry loss) | P5 / P9 |
| OA-10 | Cold-weather CONOPS/heater/charge-inhibit bench and chamber verification | P9 |

## 5. Gate recommendation

**Self-assessed PASS for CDR input at host analytical level**, conditional on ECR-0001 approval for +55 °C operation and on supplier data (OA-02). No certification, compliance, bench, environmental, EMC, HIL, endurance or field claim is made. P4 does not close OA-01 until the ECR is approved and chamber-tested; it converts the P2 preliminary concern into a quantified model with a bounded proposed requirement change, BMS thresholds and a verification plan.
