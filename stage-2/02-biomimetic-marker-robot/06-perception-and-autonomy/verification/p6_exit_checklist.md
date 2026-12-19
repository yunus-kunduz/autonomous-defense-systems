# P6 Exit Checklist — Perception, SLAM and Terrain-Adaptive Autonomy

- **Baseline:** P6 (2026-12-18), revision P6-RevA
- **Status:** Host-simulation reference evidence; exit criteria self-assessed for internal phase gating only
- **Related:** [P6 README](../README.md), [P6 verification summary](../../12-results-and-evidence/p6/p6_verification_summary.md), [Acceptance criteria](../../01-requirements/acceptance-criteria/acceptance_criteria.md)

## 1. Exit criteria

| Criterion | Evidence | Result |
| :--- | :--- | :--- |
| Relative drift ≤2 % of path length in mapped 20 m × 20 m reference scenario | `S1_gnss_denied_mapped_loop`: 0.022 % on 60.566 m | PASS (host simulation) |
| Loop-closure error ≤0.10 m | `S1`: 0.0133 m; loop gate 0.192 m / 3.666° | PASS (host simulation) |
| Obstacle stop/avoid with ≥0.20 m clearance | O1 0.35 m; O2 0.567 m | PASS (host simulation) |
| Emergency stop within 0.15 m | O3 initial 0.14 m → 40 ms; clearance 0.132 m optimistic / 0.092 m braking-aware (0.05–0.15 m envelope) | PASS (host simulation) |
| Terrain-adaptive gait/slip recovery scenarios pass | Flat 36.699 mm; 10° 37.473 mm; 20° 40 mm stride 37.463 mm, full stride 11.482 mm prohibited; slip 1.0 s; stuck-leg safe stop 0.8 s | PASS (kinematic/static host simulation) |
| Negative site-verification cases fail closed | 12/12 negative cases rejected; 3/3 positive accepted | PASS (host simulation) |
| Simulation scenarios, matrix, JSON/summary, plots and limitations recorded | 15-row matrix, results JSON, CSVs, 3 SVG plots, reports and limitations | PASS |

## 2. P6 deliverables

| Deliverable | Present | Validated |
| :--- | :---: | :---: |
| P6 README, five engineering reports, scenario/limitations report and exit checklist | Yes | Validator checks required headings and phrases |
| `data/perception_parameters.json`, `data/p6_analysis_results.json`, six CSV outputs | Yes | Hashes, recomputation, columns and rows validated |
| `analysis/run_p6_analysis.py` generator | Yes | Deterministic regeneration checked by `git diff --exit-code` |
| Three SVG plots under `plots/` | Yes | Non-empty and host-simulation/reference labels checked |
| Traceability CSV (14 rows mapped to P1 SYS/SWR/SAF IDs) | Yes | Requirements exist in P1 docs and evidence paths exist |
| Validator `validate_perception.py` | Yes | Negative tamper tests in `test_perception.py` |
| P6 verification summary | Yes | Commands, numbers, test inventory and limitations recorded |
| 18 new P6 tests | Yes | Total suite 93 tests |

## 3. Safety boundary checks

- No mine, explosive, incendiary, pyrotechnic actuator, hidden/injury-causing debris, weapon, effector, targeting/engagement, covert placement or destructive anti-tamper function is introduced; the boundary validator and P6 validator scan required docs/JSON/CSV for forbidden identifier tokens.
- The SoC perception/autonomy service is **advisory only** to the P5 MCU; no direct motor or payload authority, no second release path.
- Site verification is fail-closed: unknown, mismatched, geofence-violating, stale, invalid, over-tolerance, steep-slope, low-clearance or low-confidence cases are rejected.
- Payload locks remain closed through localization loss, perception loss, obstacle stop and stuck-leg safe stop; no release command is issued in any P6 scenario.
- ADR-0001/ADR-0002 scope and the P5 single placement gate remain unchanged; ECR-0001 remains proposed and the SRS baseline is unchanged.

## 4. Open actions

| ID | Action | Due | Risk |
| :--- | :--- | :--- | :--- |
| OA-01 | ECR-0001 approval/rejection; thermal chamber and touch-guard tests | CDR / P9 | RISK-025, RISK-031 |
| OA-02 | Supplier cell/BMS/actuator/avionics/sensor data selection | CDR | RISK-003, RISK-007, RISK-026 |
| OA-04 | External bench, battery, thermal, EMC, HIL, endurance and field verification | P9–P12 | RISK-007, RISK-008, RISK-019 |
| OA-05 | Actuator torque/mass selection or gait duty restriction | CDR | RISK-026 |
| OA-06 | 20° slope speed/requirement clarification and slope-mode acceptance | CDR / P7 | RISK-029 |
| OA-07 / OA-08 | Sealing/IP67, detailed FEA/CFD, full CAD/CAM and first-article inspection | CDR / P9 | RISK-015, RISK-019, RISK-030 |
| OA-09 / OA-10 | BMS fault injection; cold-weather CONOPS and heater verification | P9 | RISK-007, RISK-032, RISK-006, RISK-033 |
| OA-11 / OA-12 | Schematic/PCB/EDA and ARM target build/bring-up/timing/second analyzer | P9 | RISK-008, RISK-018 |
| OA-13 / OA-14 | Link crypto/secure boot/tamper backup; SoC service/SPI/HIL and reserved frames | P7–P9 | RISK-010, RISK-028, RISK-022 |
| OA-15 / OA-16 | Physics/sensor-replay/HIL/outdoor campaigns; sensor/SoC part selection and power/thermal/EMC compatibility | P9–P12 | RISK-009, RISK-011, RISK-012, RISK-019, RISK-022, RISK-027, RISK-028 |

## 5. Gate recommendation

**Self-assessed pass** for P6 at host-simulation reference level: all 15 scenarios pass their thresholds, 3/3 positive site cases are accepted, 12/12 negative cases are rejected fail-closed, and 18 P6 tests (93 total) pass with the P6 validator. This is **not** a certification, compliance or production claim, and **not executed** physical/HIL/field evidence. No bench, chamber, EMC or field test exists. P7 may proceed on the P6 reference baseline while carrying OA-01/OA-02/OA-04/OA-05/OA-06/OA-07/OA-08/OA-09/OA-10/OA-11/OA-12/OA-13/OA-14/OA-15/OA-16.
