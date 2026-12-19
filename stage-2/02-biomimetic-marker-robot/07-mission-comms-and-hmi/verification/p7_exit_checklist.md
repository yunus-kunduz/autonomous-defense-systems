# P7 Exit Checklist — Mission Autonomy, Operator Station, Communications and Failsafe

- **Baseline:** P7 (2026-12-18), revision P7-RevA
- **Status:** Host-simulation reference evidence; exit criteria self-assessed for internal phase gating only
- **Related:** [P7 README](../README.md), [P7 verification summary](../../12-results-and-evidence/p7/p7_verification_summary.md), [Acceptance criteria](../../01-requirements/acceptance-criteria/acceptance_criteria.md)

## 1. Exit criteria

| Criterion | Evidence | Result |
| :--- | :--- | :--- |
| Route, site and geofence planner passes nominal, no-go replan, geofence rejection, spacing rejection, low-energy replan and energy-infeasible scenarios | PL1 44.491 m / 2.134863 Wh / 8 sites; PL2 raw 16.401 m rejected and A* replan 23.000 m clear; PL3 `GEOFENCE_VIOLATION`; PL4 0.583 m `SPACING_VIOLATION`; PL5 5 sites 32.148 m / 1.464536 Wh; PL6 `ENERGY_INFEASIBLE` | PASS (host simulation) |
| HITL/HOTL authority with two-step approval, 30 s countdown and default-deny; invalid sequences and transfers fail closed | AU1 authorised at 12.0 s with 18.0 s remaining; AU2 30.1 s `APPROVAL_EXPIRED`; AU3 4/4 denied; AU4 allowlist S2–S5 with 4 conditions, 1 authorised / 5 denied; AU5 transfer 2.0 s / reclaim 1.5 s final HITL; AU6 4/4 `SAFE_STOP` | PASS (host simulation) |
| Operator HMI benchmarks: two-step approval ≤2 actions / ≤5 s; hold/RTH/E-stop ≤2 actions / ≤3 s; required fields, alert priority and stale-telemetry invalidation | Approval 2 / 2.55 s; HOLD 1 / 1.05 s; RTH 2 / 1.75 s; E-STOP 1 / 0.85 s; 9 fields; stale 2500 ms >2000 ms disables approval | PASS (fixed-latency host model) |
| Encrypted datalink and link manager: authenticated frame integrity, replay/stale/unauthorized rejection, key rotation/revocation/zeroization, health/hopping/duty/EIRP/latency budgets | Reference AEAD stand-in (not AES-GCM validation): 5/5 tamper rejected; 10/10 valid accepted, 8/8 attacks rejected; 50/50 epoch-1 frames verified, stale epoch/revoked/zeroized rejected; health 0.8437 ≥0.70; 16/16 channels; duty 2.048 % ≤5 %; EIRP 18 ≤20 dBm; latency 179.52 ms ≤500 ms; telemetry 500 ms | PASS (host reference model) |
| Failsafe/RTH/beacon deterministic on link loss, low energy, localization loss and critical fault; placement inhibited, locks closed, no auto-arm, no release command | Link-loss timeout 10 s; reserve floor 13.32 Wh; FS1/FS3 `RETURNING`, FS2/FS4/FS5/FS6 `SAFE_STOP_AND_BEACON`; all placement inhibited / locks closed / no release command | PASS (host simulation) |
| Simulation scenarios, 25-row matrix, results JSON, CSVs, SVG plots, traceability and limitations recorded; generator deterministic with input hashes | 25/25 scenarios PASS; 14 traceability rows; 7 CSV files; 3 SVG plots; parameter and generator SHA-256 recorded; validator byte-compares deterministic regeneration | PASS |
| Safety boundary preserved; no direct release authority, no second release path, operator cannot bypass gate/arm switch, no excluded functionality | P7 parameters all 11 safety flags true; validator scans required docs/JSON/CSV/code for forbidden identifiers; summary `release_authority=NONE_ADVISORY_ONLY_TO_P5_PLACEMENT_GATE`; `aes_gcm_validation=false`; `bench_or_field_evidence=NONE` | PASS |

## 2. P7 deliverables

| Deliverable | Present | Validated |
| :--- | :---: | :---: |
| P7 README, four engineering reports, scenario/limitations report and exit checklist | Yes | Validator checks required headings and phrases |
| `data/mission_parameters.json`, `data/p7_analysis_results.json`, seven CSV outputs | Yes | Schema, flags, hashes, independent recomputation, columns and rows validated |
| `analysis/run_p7_analysis.py` generator | Yes | Deterministic regeneration checked in a temporary copy; CI checks `git diff --exit-code` |
| Three SVG plots under `plots/` | Yes | Non-empty and host-simulation/reference labels checked |
| Traceability CSV (14 rows mapped to P1 SYS/SWR/SAF IDs) | Yes | Requirements exist in P1 docs and evidence paths exist |
| Validator `validate_mission.py` | Yes | Negative tamper tests in `test_mission.py` |
| P7 verification summary | Yes | Commands, numbers, 18-test inventory and limitations recorded |
| 18 new P7 tests | Yes | Total suite 117 tests |

## 3. Safety boundary checks

- No mine, explosive, incendiary, pyrotechnic actuator, hidden/injury-causing metal pieces, weapon, effector, targeting/engagement, covert placement or destructive anti-tamper function is introduced; the boundary validator and P7 validator scan required docs/JSON/CSV/code for forbidden identifier tokens.
- P7 adds **no direct release authority**: the planner, authority manager, operator HMI, link manager and failsafe logic hand off approvals or inhibit requests only; the P5 `payload_gate.c` single placement gate remains the only release path.
- The operator cannot bypass the gate or arm switch; HOTL is limited to allowlisted sites with all four conditions true; invalid approvals, sequences and transfers default deny or safe-stop.
- Stale telemetry (>2000 ms) invalidates the operator display and disables approval; relink never auto-arms and requires a fresh HITL sequence.
- Every failsafe case inhibits placement, keeps payload locks closed, forbids auto-arm on relink and issues zero release commands; the visible beacon is a logical recovery aid, not a release mechanism.
- The SoC boundary remains advisory only; P6 fail-closed site verification is consumed unchanged; the P5 single placement gate, ADR-0001/ADR-0002 scope and the SRS baseline remain unchanged; ECR-0001 remains proposed.
- The datalink reference uses `REFERENCE_AEAD_STANDIN_NOT_AES_GCM` and records `aes_gcm_validation=false`; no cryptographic validation or RF compliance claim is made.

## 4. Open actions

| ID | Action | Due | Risk |
| :--- | :--- | :--- | :--- |
| OA-01 | ECR-0001 approval/rejection; thermal chamber and touch-guard tests | CDR / P9 | RISK-025, RISK-031 |
| OA-02 | Supplier cell/BMS/actuator/avionics/sensor data selection | CDR | RISK-003, RISK-007, RISK-026 |
| OA-04 | External bench, battery, thermal, EMC, HIL, endurance and field verification | P9–P12 | RISK-007, RISK-008, RISK-019 |
| OA-05 | Actuator torque/mass selection or gait duty restriction | CDR | RISK-026 |
| OA-06 | 20° slope speed/requirement clarification and slope-mode acceptance | CDR / P9 | RISK-029 |
| OA-07 / OA-08 | Sealing/IP67, detailed FEA/CFD, full CAD/CAM and first-article inspection | CDR / P9 | RISK-015, RISK-019, RISK-030 |
| OA-09 / OA-10 | BMS fault injection; cold-weather CONOPS and heater verification | P9 | RISK-007, RISK-032, RISK-006, RISK-033 |
| OA-11 / OA-12 | Schematic/PCB/EDA and ARM target build/bring-up/timing/second analyzer | P9 | RISK-008, RISK-018 |
| OA-13 | Implement and verify AES-256-GCM, secure boot/update, key lifecycle/zeroization and tamper backup domain; P7 uses a reference AEAD stand-in only | P8–P9 | RISK-010, RISK-014, RISK-028 |
| OA-14 | SoC perception/planning service, SPI driver, ownership line and HIL integration | P8–P9 | RISK-008, RISK-022 |
| OA-15 / OA-16 | Physics/sensor-replay/HIL/outdoor campaigns; sensor/SoC part selection and power/thermal/EMC compatibility | P9–P12 | RISK-009, RISK-011, RISK-012, RISK-019, RISK-022, RISK-027, RISK-028 |
| OA-17 | Realize and verify mission planner, authority manager, operator HMI and link manager on target hardware; run human-factors/operator-in-the-loop and RF coexistence/spectrum tests; replace reference AEAD stand-in with validated AES-256-GCM | P8–P9 | RISK-013, RISK-014, RISK-018, RISK-019, RISK-020, RISK-021 |

## 5. Gate recommendation

**Self-assessed pass** for P7 at host-simulation reference level: all 25 seeded scenarios pass their thresholds, the reference AEAD stand-in rejects 5/5 tamper and 8/8 replay/stale/unauthorized/corrupt cases while explicitly recording that it is not AES-GCM validation, HMI action/time benchmarks are met in a fixed-latency model, all six failsafe cases inhibit placement with locks closed and zero release commands, and 18 P7 tests (117 total) pass with the P7 validator. This is **not** a certification, cryptographic validation, RF/spectrum compliance, human-factors, bench or field-evidence claim, and target execution is **not executed**. No bench, HIL, environmental, EMC or field test exists. P8 may proceed on the P5/P6/P7 reference baselines while carrying OA-01/OA-02/OA-04/OA-05/OA-06/OA-07/OA-08/OA-09/OA-10/OA-11/OA-12/OA-13/OA-14/OA-15/OA-16/OA-17.
