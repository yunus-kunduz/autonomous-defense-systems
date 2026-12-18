# Acceptance Criteria and Phase Gates

- **Baseline:** P2 (2026-12-18)
- **Purpose:** Define objective evidence required before a phase is marked complete and before any verification claim is made. This baseline is a civil/industrial design and planning baseline; it does not claim a certified, compliant, or field-qualified product.

## Verification levels

| Code | Level | Meaning |
| :--- | :--- | :--- |
| A | Analysis | Mathematical derivation, trade study, mass/energy/coverage analysis, or static review |
| I | Inspection | Document/architecture/ICD/code/CAD review with traceable checklist |
| S | Simulation | Executed MIL/SIL/Monte Carlo or reference-model simulation with seeded, reproducible outputs |
| T | Test | Executed bench, HIL, environmental, EMC, drop, or field test under controlled procedures |
| D | Demonstration | Operator/HMI task demonstration or end-to-end scenario demonstration |

A simulation result is never labelled as a bench, environmental, or field result. Missing tools are recorded as limitations or waivers rather than substituted claims. The V-model review gates (SRR, PDR, CDR, TRR, PRR) and TRL planning estimates are defined in [V-model gates](../v-model/v_model_gates.md).

## Phase-gate criteria

| Phase | Acceptance criteria | Required evidence | Status |
| :--- | :--- | :--- | :--- |
| P0 | Skeleton exists for all phase directories; toolchain probe runs; required tools pass and missing optional tools are explicit; toolchain and baseline tests pass | `toolchain_report.md/json`, `pytest` result, CI workflow | Complete (2026-12-18) |
| P1 | CONOPS, SRS/SWR/SAF requirements, risk register, ADR scope boundary and payload ADR, acceptance criteria, V-model gates, manufacturing strategy, and traceability CSV exist; traceability and boundary validators pass | Requirement documents, ADR-0001/ADR-0002, `traceability_matrix.csv`, validator outputs/tests | Complete (2026-12-18; 36 SYS, 33 SWR, 23 SAF; 79 SYS-SWR and 55 SYS-SAF links; every SYS linked to SWR and SAF; 24 risks; boundary validator PASS; 14 baseline/toolchain tests) |
| P2 | System, mechanical, electrical, and software architecture, ICD, gait/mission/placement-gate state machines, EMC applicability matrix, kinematic concept/trade study, and preliminary DFM/DFA plan exist; interfaces, modes, failure behaviour, and safety boundary are traced to P1; PDR checklist passed | Architecture/ICD/state-machine docs, EMC applicability matrix, DFM/DFA plan, PDR checklist, boundary validation | Complete (2026-12-18; 36 components trace 36 SYS/33 SWR/23 SAF; ICD 33 signals; 3 state machines validated; 13 EMC methods planned/tailored with no compliance claim; preliminary DFM/DFA plan; budgets 2.0 kg / 66.6 Wh with open actions OA-01/OA-02; 28 risks; PDR checklist PASS; boundary validator PASS; architecture validator PASS; 28 tests) |
| P3 | Hexapod kinematics/gait and static-stability model executes; structural/load analysis reported with safety factors; CAD-as-code and generated STLs for all 3D-printed polymer parts are reproducible and mesh-valid; print profiles (material, layer height, infill, orientation, supports) and metal manufacturing specifications/drawings exist; tolerance stack and DFM/DFA review complete; payload retention/release analysis reported | Kinematics/gait report and seeds, FEA/analysis report, CAD source and STL exports, print-profile CSV, metal part specifications/drawings, BOM, DFM/DFA checklist | Planned (entry: P2 complete) |
| P4 | Battery/BMS model, load profile, power budget, thermal analysis, endurance/standby calculation, sensor-node primary-cell sizing, and wiring/connector design reported; endurance and reserve supported by analysis/simulation with ≥20% margin | Power budget table, BMS model/tests, thermal report, energy/endurance evidence JSON/Markdown | Planned (entry: P2 complete) |
| P5 | Real-time C11 firmware baseline builds with strict warnings; host unit tests, static analysis, rule scan, and coverage pass; scheduler/watchdog/motor/BMS/payload-gate logic verified on host; dual-processor partition and IPC design complete; CDR checklist passed | Build/test/coverage/static-analysis reports, host simulation results, partition/architecture update, CDR checklist | Planned (entry: P3/P4 baselines) |
| P6 | GNSS-denied localization/SLAM and obstacle/site-verification scenarios meet thresholds (≤2% drift, ≤0.10 m loop closure, ≥0.20 m clearance, ≤0.15 m placement tolerance); terrain-adaptive gait/slip recovery scenarios pass; negative site-verification cases fail closed | Scenario matrix, seeded simulation summary/JSON, plots, limitation notes | Planned (entry: P3/P5 baselines) |
| P7 | Route/site/geofence planner, HITL/HOTL authority, approval countdown/default-deny, operator HMI, encrypted link, and failsafe/RTH/beacon scenarios pass; HMI approval/hold/RTH/E-stop benchmarks met | Scenario matrix/events, HMI benchmark, comms/security test evidence (reference/simulation level) | Planned (entry: P6 baseline) |
| P8 | Single placement gate is fail-closed in all negative cases; release exactly one cell, confirm, latch out, and require re-arm; inverted-release and retention analysis reported; anti-tamper zeroization/safe-lock reference passes; secure boot/update and SBOM reference produced; boundary audit clean | Payload gate state/transition tests, negative-case matrix, retention/release analysis, tamper tests, SBOM, boundary audit JSON | Planned (entry: P5/P7 baselines) |
| P9 | MIL/SIL/digital-twin scenarios are reproducible with seeded provenance; Monte Carlo runs and requirement coverage reported; HIL/bench/environmental/EMC/drop/field test cards and procedures complete with pass/abort criteria; unexecuted physical cards explicitly NOT_EXECUTED | Verification report/summary, scenario/coverage CSV, test cards, procedures, provenance, boundary scan | Planned (entry: P5–P8 baselines) |
| P10 | FMEA/FTA and STRIDE assessments complete; reference safety/security case written; compliance roadmap and external-gap list explicit; release checklist/manifest with artifact hashes complete; residual risks escalated | FMEA/FTA/threat CSVs, safety case, compliance roadmap, release checklist/manifest, provenance/artifact index | Planned (entry: P9 baseline) |
| P11 | End-to-end SYS/SWR/SAF traceability audit has zero unexplained gaps; SBOM, host secure-update verifier, host C SIL bridge feasibility, and boundary audit are deterministic and honestly scoped; no excluded interface or second release path | Traceability CSV/summary, SBOM, update envelope/verification, SIL bridge summary, boundary audit, provenance/artifact index | Planned (entry: P10 baseline) |
| P12 | External campaign dossiers (HIL/bench, environmental, EMC, drop/impact, payload-release, endurance, field), target toolchain/qualification plan, security remediation roadmap, regulatory/partner/insurance action tracker, and readiness gates are complete and traceable; zero external executions claimed; disposition states execution blocked | Campaign plan/readiness, toolchain plan, security roadmap, regulatory actions, readiness gates/evaluation, boundary audit, provenance/artifact index | Planned (entry: P11 baseline) |

## Quantitative thresholds and baseline targets

The following thresholds are P1 acceptance targets. They may be refined only through change control with traceability updated. They are requirements to be validated in P2–P9; none is a demonstrated result at P1.

- **Platform envelope and mass:** body ≤ 300 × 250 × 180 mm stowed; ground clearance ≥ 40 mm; total mass 1.0–2.0 kg including full payload; payload 20–30% of total mass; 6–12 markers/sensor nodes.
- **Mobility:** step/obstacle ≥ 100 mm in ≤ 3 s; slope ≥ 20°; gap ≥ 120 mm; narrow passage ≥ 250 mm; nominal speed ≥ 0.3 m/s (max configured 0.6 m/s).
- **Impact:** 0.5 m drop onto rigid surface across six orientations and ten consecutive cycles without loss of function, loose fasteners, or injury-causing debris.
- **Payload retention/release:** retain under 10 g rms vibration and 30 g shock; release exactly one unit with zero launch recoil in any body orientation; release confirmation within a configured timeout (to be fixed at P3, target ≤ 2 s).
- **Marker visibility/recoverability:** high-visibility orange and/or retro-reflective; ≥ 200 mm above ground when placed; blunt, non-injurious, no energetic material; removable by hand with a simple tool.
- **Energy/endurance:** active mission ≥ 45 min (target 45–90 min) with full payload and ≥ 20% reserve; robot standby ≥ 72 h; sensor-node standby ≥ 30 days; power-distribution margin ≥ 20% at worst-case continuous plus peak actuator load.
- **Electrical safety limits:** charge inhibited outside 0–45 °C; discharge inhibited outside −20 to +55 °C; BMS overcharge, over-discharge, overcurrent, short-circuit, and cell-temperature protections.
- **Localization and placement:** relative drift ≤ 2% of path length and loop-closure error ≤ 0.10 m in a mapped 20 × 20 m test environment; placement position error ≤ 0.15 m; site slope ≤ 15°; geofence/no-go enforced.
- **Obstacle/person safety:** detect 0.1–3.0 m; moving clearance ≥ 0.20 m; automatic stop within 0.15 m; safe stop on perception loss.
- **Failsafe timing:** link-loss timeout default 10 s; E-stop motor power cutoff ≤ 200 ms; watchdog safe state and payload lock ≤ 200 ms; anti-tamper key zeroization and safe-lock ≤ 1 s.
- **Communications:** telemetry at least every 0.5 s; command acknowledgement ≤ 500 ms; nominal open-field range ≥ 500 m (design target, not measured); burst duty cycle within approved limits.
- **HMI:** HITL two-step placement approval ≤ 2 actions and ≤ 5 s; hold/RTH/E-stop ≤ 2 actions and ≤ 3 s; approval countdown default 30 s with default-deny on expiry.
- **Environment:** IP67 with bay closed; operating −20 to +55 °C; storage −30 to +70 °C; 95% non-condensing humidity; external qualification targets to MIL-STD-810H methods 516.8, 514.8, 506.6, 509.7 and MIL-STD-461-style EMC matrix (compliance only after external testing).
- **Logging:** UTC timestamps, unique IDs, configuration hash, critical-preserving buffer, ≥ 72 h mission log retention, exportable evidence.
- **No prohibited functions:** zero mine/explosive/pyrotechnic actuator/hidden injury-causing debris/weapon/effector/targeting/engagement/covert-placement identifiers or interfaces; no second release path; boundary audit at every phase gate.

## P0/P1 executed verification summary (2026-12-18)

## P2 executed verification summary (2026-12-18)

- Architecture validator (`validate_architecture.py`) PASS: all 20 required P2 documents/data files and 12 architecture directories exist; required sections present; state machines valid (PG linear release chain with all 11 release interlocks, mission/authority handoff guard, gait ≥3 stance legs and tripod partition); 36 components cover every SYS/SWR/SAF and agree with P1 parent links; ICD 33 signals with known endpoints, timeouts, and fail-safe defaults; 13 EMC methods with allowed statuses only; budgets recomputed (mass, payload fraction, kinematics, endurance/reserve, standby, sensor-node, peak current, thermal rise); DFM/PDR content checks pass; forbidden backticked identifiers absent.
- Baseline/traceability validators PASS; traceability matrix remains 36 SYS / 33 SWR / 23 SAF with 79 SYS→SWR and 55 SYS→SAF links.
- P2 test suite: 12 new architecture/state-machine/ICD/EMC/budget/boundary tests; all execute on host Python 3.10–3.12 with stdlib tooling (plus pytest for the test runner).
- P2 results are analysis/inspection only. No CAD/STL/FEA, gait simulation, firmware build, EMC chamber test, thermal chamber test, HIL, drop, payload-release, endurance, or field test was executed. The +55 °C thermal boundary conflict (OA-01) and aggressive mass allocation (OA-02) remain open for P3/P4.

- Toolchain probe executed with Python 3.12.3: required tools PASS; optional CAD/additive/electronics/robotics-simulation/ARM/EMC tools recorded as missing where absent.
- Traceability validator PASS: 36 SYS rows, 33 SWR and 23 SAF definitions, all parent columns match the matrix, every SYS linked to at least one SWR and one SAF, no orphan requirements.
- Baseline/boundary validator PASS: required documents and phase directories exist; 36 SYS across 8 categories; verification codes valid; boundary phrases present; forbidden backticked identifiers absent.
- Test suite: 14 tests (toolchain, traceability, baseline/boundary) executed with pytest; results are recorded in the project README/CHANGELOG.
- Not executed: any mechanical CAD/STL generation, structural/kinematic simulation, C firmware build, robotics simulation, HIL, environmental, EMC, drop, or field test. These are planned for P2–P12 and external partners.
