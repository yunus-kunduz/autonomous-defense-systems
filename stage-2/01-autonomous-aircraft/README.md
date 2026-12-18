# Project 01 — Autonomous Hybrid VTOL Aircraft

Industrial baseline for an **unarmed, civil/industrial hybrid fixed-wing/VTOL autonomous aircraft** with flight management, probabilistic sensor fusion, human-machine teaming, failsafe autonomy, and a verification path through SIL, HIL, Iron Bird, and field-test readiness.

> **Safety and scope boundary**
>
> This project is an unarmed civil/industrial product baseline. It does **not** include weapon or effector integration, SMS target data, LAR/fire-envelope computation, autonomous targeting or engagement, combat MUM-T coordination, or firing/activation outputs. A dedicated **civil relief cargo-release** capability is permitted only with a verified friendly drop zone, authenticated HITL two-step approval, fail-closed release interlocks, and a physical safe/arm interlock; see [ADR-0001](00-program-management/decisions/ADR-0001-product-scope-and-safety-boundary.md) and [ADR-0002](00-program-management/decisions/ADR-0002-civil-relief-cargo-release.md).
>
> This repository does not claim a certified aircraft, completed hardware, or executed flight tests. Real flight testing requires an authorised operator, regulatory/airspace approvals, a safety case, and an industry partner.

## Current status

| Phase | Scope | Status |
| :--- | :--- | :--- |
| P0 | Skeleton, toolchain verification, configuration control | Complete |
| P1 | CONOPS, system/software/safety requirements, acceptance criteria, traceability | Complete |
| P2 | System/software architecture, FACE/IMA component and partition design, ICD, state machines | Complete |
| P3 | Hybrid VTOL flight dynamics, aerodynamics, environment, trim, friendly drop-zone/cargo-release gate and simulation evidence | Complete (reference baseline; MATLAB/Simulink limitation recorded) |
| P4 | Sensor models, health monitoring, fault injection, friendly-zone sensor cues, payload/actuator/structural monitoring | Complete (reference baseline; 21-scenario matrix, 96 tests, Octave cross-check; MATLAB/Simulink limitation recorded) |
| P5 | Probabilistic estimation and sensor fusion | Complete (reference baseline; 10 scenarios x 3 filters, 8-seed Monte Carlo, 36 tests, Octave cross-check, FACE/IMA/MAVLink/ROS 2/DO-178C profiles; tool limitations recorded) |
| P6 | Guidance, navigation, control, flight management, envelope protection | Complete (reference baseline; 13 closed-loop scenarios, 33 tests, four plots, Octave cross-check, read-only P4/P5 adapters; tool/actuator-dynamics limitations recorded) |
| P7 | Mission autonomy, human-machine teaming, operator interface, civil multi-platform coordination | Complete (reference baseline; 14 deterministic scenarios, 28 tests, four plots, Octave cross-check, read-only P6 status adapter; HMI benchmark and tool limitations recorded) |
| P8 | Embedded C/C++ software, HAL, FACE/IMA and DO-178C-aligned realisation, static analysis | Complete (host/reference C11 baseline; 9 modules, 20-key config schema, 909 C checks, 12 scenarios, 9 pytest tests, 18-file static scan, gcov 97.60% lines/91.16% branches taken; target/certified toolchain and HIL limitations recorded) |
| P9 | MIL/SIL/HIL verification, Monte Carlo campaigns, Iron Bird procedures | Complete (host/reference baseline; 45 test cards, 27/27 P6/P7 MIL scenarios, P8 host SIL pass, 2000/2000 reduced-order Monte Carlo trials, 50/50 P9-tracked requirements, boundary AST scan 0 findings; HIL/Iron Bird/flight cards NOT_EXECUTED and toolchain limitations recorded) |
| P10 | Safety, security, regulatory-readiness assessment, release checklist and manifest | Complete (reference baseline; 22-mode FMEA, 2 exact FTA trees, 22/22 safety requirements traced with 21/22 reference-evidenced, SAF-015 procedure-only and SAF-022 tagged by NOT_EXECUTED P9 cards IB-04/FT-03, 15-threat STRIDE model, 13 regulatory items (5 project-ready/8 external actions), 16-item release checklist, 109-artefact SHA-256 index, boundary audit PASS, 16 tests; disposition `REFERENCE_BASELINE_COMPLETE_WITH_EXTERNAL_GAPS` — not certified/operational; external gaps recorded) |
| P11 | Assurance hardening: SYS/SWR/SAF traceability audit, host secure-update/SBOM reference, P3–P7-to-P8 C SIL feasibility | Complete (reference baseline; 96/96 requirements covered (43/43 SYS, 31/31 SWR, 22/22 SAF) with direct P9 card coverage SYS 31/43, SWR 18/31, SAF 22/22 plus 13 registered test/evidence links and 12 via-SWR links, 0 gaps/issues/doc-matrix mismatches; deterministic CycloneDX 1.5-compatible SBOM 13 components; host Ed25519 update envelope valid with 6/6 negative cases rejected; host component SIL bridge 7 scenarios/137 frames zero mismatch; boundary audit PASS, 13 tests; `HOST_COMPONENT_SIL_FEASIBILITY_ONLY` — not certified crypto/secure boot/HSM/certified SBOM/full P3–P7-to-C SIL/target/HIL; external gaps recorded) |
| P12 | External-validation readiness: HIL/Iron Bird/flight campaign dossier, target toolchain/coverage/SIL plan, security remediation roadmap, regulatory/partner action tracker | Complete (planning baseline; 13/13 P9 NOT_EXECUTED cards covered once (HIL 4, IRON_BIRD 5, FLIGHT 4), 0 executed / 0 execution claims; 7 target toolchain items; 7 security actions covering TH-03/08/09/10/13 and all 12 P10 external-validation threats; 14 external actions (8 regulatory + 6 programme); 9 readiness gates (5 planning-complete/execution-blocked, 3 reference-pass, 1 external-blocked); boundary audit PASS, 13 tests; `EXTERNAL_VALIDATION_READINESS_PACKAGE_COMPLETE_EXECUTION_BLOCKED` — no HIL/Iron Bird/flight/target/pen-test/certification execution claimed) |

## Product definition

- **Platform:** hybrid fixed-wing + VTOL uncrewed aircraft with hover, transition, and wing-borne cruise phases.
- **Missions:** civil/industrial BVLOS cargo/logistics, inspection, mapping, environmental monitoring, search-and-rescue support, and disaster-relief cargo drop.
- **Operational concept:** remotely supervised autonomy with explicit HITL/HOTL authority, operator override, geofence/altitude-corridor compliance, detect-and-avoid, and deterministic failsafe behaviour.
- **Payload scope:** civil cameras, LiDAR, cargo-lock/mass/CG monitoring, and HITL-approved civil relief cargo release over a verified friendly drop zone. Release is fail-closed on unknown/low-confidence zone evidence, missing approval, invalid lock/mass/CG, occupied/unknown drop area, envelope violation, critical fault, or lost authority/datalink. There is no weapon or effector release path.

## Repository layout

```text
01-autonomous-aircraft/
├── 00-program-management/          # Roadmap, risks, ADRs, traceability
├── 01-requirements/                # CONOPS, SYS/SWR/SAF requirements, acceptance criteria
├── 02-architecture/                # System/software architecture, FACE/IMA design, ICD, state machines
├── 03-flight-dynamics-and-aerodynamics/   # P3: 6-DOF hybrid VTOL, aero, propulsion, environment
├── 04-environment-and-sensors/            # P4: sensor models, health monitoring, fault injection
├── 05-estimation-and-sensor-fusion/       # P5: EKF/UKF/particle filter, consistency, Monte Carlo
├── 06-guidance-navigation-control/        # P6: GNC, flight management, envelope protection, landing
├── 07-mission-autonomy-and-failsafe/      # P7: mission autonomy, HMI, authority, failsafe
├── 08-embedded-software/                  # P8: C11 FCC library, HAL, scheduler, config, security, log, static analysis
├── 09-verification-and-validation/        # P9: MIL/SIL/HIL, Monte Carlo, Iron Bird procedures
├── 10-safety-and-security/                # P10: FMEA/FTA, threat model, safety/security case
├── 11-configuration-and-toolchain/        # Toolchain checks, configs, scripts, tests
├── 12-results-and-evidence/               # Generated reports, plots, V&V evidence index
├── 13-assurance-hardening/                # P11 traceability audit, SBOM, secure-update reference, host SIL bridge
└── 14-external-validation-readiness/      # P12 HIL/Iron Bird/flight, toolchain, security and regulatory readiness plans
```

## Quick checks

From this directory, using the project virtual environment for the P3–P12 verification/evidence stack:

```bash
# P3 Python tests and reproducible evidence
.venv/bin/python -m pytest 03-flight-dynamics-and-aerodynamics/tests -q
.venv/bin/python 03-flight-dynamics-and-aerodynamics/scripts/run_p3_analysis.py

# P4 Python tests and reproducible evidence
.venv/bin/python -m pytest 04-environment-and-sensors/tests -q
.venv/bin/python 04-environment-and-sensors/scripts/run_p4_analysis.py

# Toolchain probe (use .venv Python to see the installed scientific stack)
.venv/bin/python 11-configuration-and-toolchain/scripts/check_toolchain.py \
  --output 11-configuration-and-toolchain/toolchain-verification/toolchain_report.md \
  --json-output 11-configuration-and-toolchain/toolchain-verification/toolchain_report.json

# Validators and toolchain tests
.venv/bin/python 11-configuration-and-toolchain/scripts/validate_traceability.py
.venv/bin/python 11-configuration-and-toolchain/scripts/validate_architecture.py
.venv/bin/python -m pytest 11-configuration-and-toolchain/tests -q

# MATLAB-compatible numeric scripts (GNU Octave installed in this environment)
(cd 03-flight-dynamics-and-aerodynamics/matlab && octave --no-gui --quiet run_p3_octave.m)
(cd 04-environment-and-sensors/matlab && octave --no-gui --quiet run_p4_octave.m)

# P5 Python tests, evidence, and MATLAB-compatible Octave cross-check
.venv/bin/python -m pytest 05-estimation-and-sensor-fusion/tests -q
.venv/bin/python 05-estimation-and-sensor-fusion/scripts/run_p5_analysis.py
(cd 05-estimation-and-sensor-fusion/matlab && octave --no-gui --quiet run_p5_octave.m > ../../12-results-and-evidence/p5/p5_octave_results.md)

# P6 Python tests, closed-loop evidence, and MATLAB-compatible Octave cross-check
.venv/bin/python -m pytest 06-guidance-navigation-control/tests -q
.venv/bin/python 06-guidance-navigation-control/scripts/run_p6_analysis.py
octave --no-gui --quiet 06-guidance-navigation-control/matlab/run_p6_octave.m > 12-results-and-evidence/p6/p6_octave_results.md

# P7 Python tests, mission/authority/failsafe/HMI evidence, and MATLAB-compatible Octave cross-check
.venv/bin/python -m pytest 07-mission-autonomy-and-failsafe/tests -q
.venv/bin/python 07-mission-autonomy-and-failsafe/scripts/run_p7_analysis.py
octave --no-gui --quiet 07-mission-autonomy-and-failsafe/matlab/run_p7_octave.m > 12-results-and-evidence/p7/p7_octave_results.md

# P8 C11 strict build, C unit tests, scenarios, static scan, host coverage, pytest wrapper, and evidence
make PYTHON=.venv/bin/python p8-check
.venv/bin/python -m pytest 08-embedded-software/tests -q
make PYTHON=.venv/bin/python p8-evidence

# P9 MIL/SIL verification package, test cards, reduced-order Monte Carlo, boundary audit, and evidence
.venv/bin/pip install --no-deps -e ./09-verification-and-validation
make PYTHON=.venv/bin/python p9-check
.venv/bin/python -m pytest 09-verification-and-validation/tests -q
make PYTHON=.venv/bin/python p9-evidence

# P10 safety/security/release package, tests, and reproducible evidence
.venv/bin/pip install --no-deps -e ./10-safety-and-security
make PYTHON=.venv/bin/python p10-check
.venv/bin/python -m pytest 10-safety-and-security/tests -q
make PYTHON=.venv/bin/python p10-evidence

# P11 assurance-hardening package, traceability audit, SBOM/update reference, host C SIL bridge, and evidence
.venv/bin/pip install --no-deps -e ./13-assurance-hardening
make PYTHON=.venv/bin/python p11-check
.venv/bin/python -m pytest 13-assurance-hardening/tests -q
make PYTHON=.venv/bin/python p11-evidence

# P12 external-validation readiness package, campaign/toolchain/security/regulatory plans, and evidence
.venv/bin/pip install --no-deps -e ./14-external-validation-readiness
make PYTHON=.venv/bin/python p12-check
.venv/bin/python -m pytest 14-external-validation-readiness/tests -q
make PYTHON=.venv/bin/python p12-evidence
```

The toolchain report is a point-in-time capability probe. In the current environment:

- **Available:** Python 3.12, project `.venv` with NumPy/SciPy/Matplotlib/pytest/Hypothesis/mypy/Ruff/pymavlink, GCC/G++ 13.3.0, GNU Make 4.3, gcov 13.3.0, Git, GNU Octave 8.4.0.
- **Missing:** MATLAB/Simulink and licence; CMake/Ninja; clang/clang-tidy, cppcheck, valgrind; ROS 2/rclpy/colcon; certified ARINC 653 RTOS/IMA and DO-178C coverage tools; target embedded hardware. MATLAB-compatible `.m` scripts are provided and executed in GNU Octave 8.4.0; the Simulink model builder/runner is provided but **not executed**, and no Simulink, ROS 2 runtime, target-hardware, or certified-tool result is claimed; see [P3 MATLAB/Simulink status](12-results-and-evidence/p3/p3_matlab_simulink_status.md), [P8 results](12-results-and-evidence/p8/p8_results.md), and [P9 results](12-results-and-evidence/p9/p9_results.md). HIL, Iron Bird, and flight-test cards in P9 are **NOT_EXECUTED** procedures requiring bench/hardware/approvals; the P9 Monte Carlo is reduced-order kinematic screening, not P3 6-DOF Monte Carlo. P10 is a reference safety/security assessment and release package with explicit external gaps (`REFERENCE_BASELINE_COMPLETE_WITH_EXTERNAL_GAPS`), not certification, airworthiness, or operational release; see [P10 results](12-results-and-evidence/p10/p10_results.md) and [P10 release notes](12-results-and-evidence/p10/p10_release_notes.md). P11 is a host/reference assurance-hardening baseline (`ASSURANCE_HARDENING_REFERENCE_COMPLETE_WITH_EXTERNAL_GAPS`): its Ed25519/update verifier is a pure-Python reference model (not certified crypto, HSM/TEE, or secure boot), its SBOM is a stdlib CycloneDX 1.5-compatible subset (not a certified SBOM tool or vulnerability assessment), and its C SIL bridge is host component feasibility only (`HOST_COMPONENT_SIL_FEASIBILITY_ONLY`), not full P3–P7-to-C SIL, target RTOS/IMA execution, HIL, Iron Bird, or flight test; see [P11 results](12-results-and-evidence/p11/p11_results.md). P12 is a local planning/evidence-readiness baseline (`EXTERNAL_VALIDATION_READINESS_PACKAGE_COMPLETE_EXECUTION_BLOCKED`) that packages the 13 P9 NOT_EXECUTED campaigns, target toolchain/coverage/SIL plan, security remediation roadmap and regulatory/partner actions; all 13 cards remain NOT_EXECUTED and no HIL, Iron Bird, flight, target-toolchain, penetration-test or certification execution is claimed; see [P12 results](12-results-and-evidence/p12/p12_results.md).
- Scientific Python packages are installed in the ignored project `.venv` (`.venv/bin/python`); the system `python3` toolchain probe may still report them missing unless CI has installed them.

P3 evidence: [p3_results.md](12-results-and-evidence/p3/p3_results.md), [p3_summary.json](12-results-and-evidence/p3/p3_summary.json), [p3_octave_results.md](12-results-and-evidence/p3/p3_octave_results.md).

P4 evidence: [p4_results.md](12-results-and-evidence/p4/p4_results.md), [p4_summary.json](12-results-and-evidence/p4/p4_summary.json), [p4_scenario_matrix.csv](12-results-and-evidence/p4/p4_scenario_matrix.csv), [p4_fault_events.jsonl](12-results-and-evidence/p4/p4_fault_events.jsonl), [p4_octave_results.md](12-results-and-evidence/p4/p4_octave_results.md).

P5 evidence: [p5_results.md](12-results-and-evidence/p5/p5_results.md), [p5_summary.json](12-results-and-evidence/p5/p5_summary.json), [p5_scenario_matrix.csv](12-results-and-evidence/p5/p5_scenario_matrix.csv), [p5_fault_gate_events.jsonl](12-results-and-evidence/p5/p5_fault_gate_events.jsonl), [p5_monte_carlo.csv](12-results-and-evidence/p5/p5_monte_carlo.csv), [p5_octave_results.md](12-results-and-evidence/p5/p5_octave_results.md).

P6 evidence: [p6_results.md](12-results-and-evidence/p6/p6_results.md), [p6_summary.json](12-results-and-evidence/p6/p6_summary.json), [p6_scenario_matrix.csv](12-results-and-evidence/p6/p6_scenario_matrix.csv), [p6_events.jsonl](12-results-and-evidence/p6/p6_events.jsonl), [p6_octave_results.md](12-results-and-evidence/p6/p6_octave_results.md), [p6_route_tracking.png](12-results-and-evidence/p6/p6_route_tracking.png), [p6_safety_managers.png](12-results-and-evidence/p6/p6_safety_managers.png), [p6_transition_landing.png](12-results-and-evidence/p6/p6_transition_landing.png), [p6_control_allocation.png](12-results-and-evidence/p6/p6_control_allocation.png).

P7 evidence: [p7_results.md](12-results-and-evidence/p7/p7_results.md), [p7_summary.json](12-results-and-evidence/p7/p7_summary.json), [p7_scenario_matrix.csv](12-results-and-evidence/p7/p7_scenario_matrix.csv), [p7_events.jsonl](12-results-and-evidence/p7/p7_events.jsonl), [p7_octave_results.md](12-results-and-evidence/p7/p7_octave_results.md), [p7_authority_timeline.png](12-results-and-evidence/p7/p7_authority_timeline.png), [p7_failsafe_arbitration.png](12-results-and-evidence/p7/p7_failsafe_arbitration.png), [p7_mission_fleet.png](12-results-and-evidence/p7/p7_mission_fleet.png), [p7_hmi_benchmark.png](12-results-and-evidence/p7/p7_hmi_benchmark.png).

P8 evidence: [p8_results.md](12-results-and-evidence/p8/p8_results.md), [p8_summary.json](12-results-and-evidence/p8/p8_summary.json), [p8_scenario_matrix.csv](12-results-and-evidence/p8/p8_scenario_matrix.csv), [p8_static_rules.txt](12-results-and-evidence/p8/p8_static_rules.txt), [p8_coverage.md](12-results-and-evidence/p8/p8_coverage.md), [p8_coverage.json](12-results-and-evidence/p8/p8_coverage.json), [p8_schedule_watchdog.png](12-results-and-evidence/p8/p8_schedule_watchdog.png), [p8_coverage.png](12-results-and-evidence/p8/p8_coverage.png), [p8_scenario_summary.png](12-results-and-evidence/p8/p8_scenario_summary.png).

P9 evidence: [p9_results.md](12-results-and-evidence/p9/p9_results.md), [p9_summary.json](12-results-and-evidence/p9/p9_summary.json), [p9_provenance.json](12-results-and-evidence/p9/p9_provenance.json), [p9_test_cards.csv](12-results-and-evidence/p9/p9_test_cards.csv), [p9_mil_results.csv](12-results-and-evidence/p9/p9_mil_results.csv), [p9_monte_carlo_summary.csv](12-results-and-evidence/p9/p9_monte_carlo_summary.csv), [p9_monte_carlo_trials.csv](12-results-and-evidence/p9/p9_monte_carlo_trials.csv), [p9_requirement_coverage.csv](12-results-and-evidence/p9/p9_requirement_coverage.csv), [p9_boundary_scan.json](12-results-and-evidence/p9/p9_boundary_scan.json), [p9_hil_iron_bird_procedures.md](12-results-and-evidence/p9/p9_hil_iron_bird_procedures.md), [p9_monte_carlo_rates.png](12-results-and-evidence/p9/p9_monte_carlo_rates.png), [p9_energy_margin.png](12-results-and-evidence/p9/p9_energy_margin.png), [p9_cross_track.png](12-results-and-evidence/p9/p9_cross_track.png).

P10 evidence: [p10_results.md](12-results-and-evidence/p10/p10_results.md), [p10_summary.json](12-results-and-evidence/p10/p10_summary.json), [p10_safety_case.md](12-results-and-evidence/p10/p10_safety_case.md), [p10_release_checklist.md](12-results-and-evidence/p10/p10_release_checklist.md), [p10_release_notes.md](12-results-and-evidence/p10/p10_release_notes.md), [p10_release_manifest.json](12-results-and-evidence/p10/p10_release_manifest.json), [p10_provenance.json](12-results-and-evidence/p10/p10_provenance.json), [p10_artifact_index.csv](12-results-and-evidence/p10/p10_artifact_index.csv), [p10_boundary_audit.json](12-results-and-evidence/p10/p10_boundary_audit.json), [p10_fmea.csv](12-results-and-evidence/p10/p10_fmea.csv), [p10_fta_cut_sets.csv](12-results-and-evidence/p10/p10_fta_cut_sets.csv), [p10_threat_model.csv](12-results-and-evidence/p10/p10_threat_model.csv), [p10_regulatory_readiness.csv](12-results-and-evidence/p10/p10_regulatory_readiness.csv), [p10_release_checklist.csv](12-results-and-evidence/p10/p10_release_checklist.csv), [p10_fmea_rpn.png](12-results-and-evidence/p10/p10_fmea_rpn.png), [p10_fta_cut_sets.png](12-results-and-evidence/p10/p10_fta_cut_sets.png), [p10_security_risk_heatmap.png](12-results-and-evidence/p10/p10_security_risk_heatmap.png), [p10_readiness_summary.png](12-results-and-evidence/p10/p10_readiness_summary.png).

P11 evidence: [p11_results.md](12-results-and-evidence/p11/p11_results.md), [p11_summary.json](12-results-and-evidence/p11/p11_summary.json), [p11_requirement_traceability.csv](12-results-and-evidence/p11/p11_requirement_traceability.csv), [p11_traceability_summary.json](12-results-and-evidence/p11/p11_traceability_summary.json), [p11_sbom.json](12-results-and-evidence/p11/p11_sbom.json), [p11_update_envelope.json](12-results-and-evidence/p11/p11_update_envelope.json), [p11_update_verification.json](12-results-and-evidence/p11/p11_update_verification.json), [p11_sil_bridge_results.csv](12-results-and-evidence/p11/p11_sil_bridge_results.csv), [p11_sil_bridge_summary.json](12-results-and-evidence/p11/p11_sil_bridge_summary.json), [p11_boundary_audit.json](12-results-and-evidence/p11/p11_boundary_audit.json), [p11_artifact_index.csv](12-results-and-evidence/p11/p11_artifact_index.csv), [p11_provenance.json](12-results-and-evidence/p11/p11_provenance.json).

P12 evidence: [p12_results.md](12-results-and-evidence/p12/p12_results.md), [p12_summary.json](12-results-and-evidence/p12/p12_summary.json), [p12_campaign_plan.csv](12-results-and-evidence/p12/p12_campaign_plan.csv), [p12_campaign_readiness.json](12-results-and-evidence/p12/p12_campaign_readiness.json), [p12_toolchain_plan.csv](12-results-and-evidence/p12/p12_toolchain_plan.csv), [p12_security_roadmap.csv](12-results-and-evidence/p12/p12_security_roadmap.csv), [p12_regulatory_actions.csv](12-results-and-evidence/p12/p12_regulatory_actions.csv), [p12_readiness_gates.csv](12-results-and-evidence/p12/p12_readiness_gates.csv), [p12_readiness_evaluation.json](12-results-and-evidence/p12/p12_readiness_evaluation.json), [p12_boundary_audit.json](12-results-and-evidence/p12/p12_boundary_audit.json), [p12_artifact_index.csv](12-results-and-evidence/p12/p12_artifact_index.csv), [p12_provenance.json](12-results-and-evidence/p12/p12_provenance.json).

## Key entry points

- [CONOPS](01-requirements/conops/conops.md)
- [System requirements](01-requirements/system-requirements/system_requirements.md)
- [Software requirements](01-requirements/software-requirements/software_requirements.md)
- [Safety requirements](01-requirements/safety-requirements/safety_requirements.md)
- [Traceability matrix](00-program-management/traceability/traceability_matrix.csv)
- [ADR-0002 — Civil relief cargo release](00-program-management/decisions/ADR-0002-civil-relief-cargo-release.md)
- [System architecture](02-architecture/system-architecture/system_architecture.md)
- [Software architecture](02-architecture/software-architecture/software_architecture.md)
- [FACE/IMA component design](02-architecture/face-ima-design/face_ima_design.md)
- [Interface Control Document](02-architecture/interfaces/ICD.md)
- [Flight state machine](02-architecture/state-machines/flight_state_machine.md)
- [P3 flight dynamics model and README](03-flight-dynamics-and-aerodynamics/README.md)
- [P3 results and evidence](12-results-and-evidence/p3/p3_results.md)
- [P3 MATLAB/Simulink/Octave status](12-results-and-evidence/p3/p3_matlab_simulink_status.md)
- [P4 environment and sensors README](04-environment-and-sensors/README.md)
- [P4 results and evidence](12-results-and-evidence/p4/p4_results.md)
- [P4 Octave numeric cross-check](12-results-and-evidence/p4/p4_octave_results.md)
- [P5 estimation and sensor fusion README](05-estimation-and-sensor-fusion/README.md)
- [P5 results and evidence](12-results-and-evidence/p5/p5_results.md)
- [P5 Octave numeric cross-check](12-results-and-evidence/p5/p5_octave_results.md)
- [P6 GNC/FMS README](06-guidance-navigation-control/README.md)
- [P6 results and evidence](12-results-and-evidence/p6/p6_results.md)
- [P6 Octave numeric cross-check](12-results-and-evidence/p6/p6_octave_results.md)
- [P7 mission autonomy/failsafe README](07-mission-autonomy-and-failsafe/README.md)
- [P7 results and evidence](12-results-and-evidence/p7/p7_results.md)
- [P7 Octave numeric cross-check](12-results-and-evidence/p7/p7_octave_results.md)
- [P8 embedded software/HAL/scheduler README](08-embedded-software/README.md)
- [P8 results and evidence](12-results-and-evidence/p8/p8_results.md)
- [P8 structural coverage (host gcov reference)](12-results-and-evidence/p8/p8_coverage.md)
- [P9 verification and validation README](09-verification-and-validation/README.md)
- [P9 results and evidence](12-results-and-evidence/p9/p9_results.md)
- [P9 HIL/Iron Bird/flight procedures (NOT_EXECUTED)](12-results-and-evidence/p9/p9_hil_iron_bird_procedures.md)
- [P10 safety and security README](10-safety-and-security/README.md)
- [P10 results and evidence](12-results-and-evidence/p10/p10_results.md)
- [P10 safety case](12-results-and-evidence/p10/p10_safety_case.md)
- [P10 release checklist](12-results-and-evidence/p10/p10_release_checklist.md)
- [P10 release manifest/provenance](12-results-and-evidence/p10/p10_release_manifest.json)
- [P11 assurance hardening README](13-assurance-hardening/README.md)
- [P11 results and evidence](12-results-and-evidence/p11/p11_results.md)
- [P11 traceability audit](12-results-and-evidence/p11/p11_requirement_traceability.csv)
- [P11 reference SBOM](12-results-and-evidence/p11/p11_sbom.json)
- [P11 host secure-update verification](12-results-and-evidence/p11/p11_update_verification.json)
- [P11 host component SIL bridge summary](12-results-and-evidence/p11/p11_sil_bridge_summary.json)
- [P12 external-validation readiness README](14-external-validation-readiness/README.md)
- [P12 results and evidence](12-results-and-evidence/p12/p12_results.md)
- [P12 campaign dossier](12-results-and-evidence/p12/p12_campaign_plan.csv)
- [P12 target toolchain/coverage/SIL plan](12-results-and-evidence/p12/p12_toolchain_plan.csv)
- [P12 security remediation roadmap](12-results-and-evidence/p12/p12_security_roadmap.csv)
- [P12 regulatory and programme action tracker](12-results-and-evidence/p12/p12_regulatory_actions.csv)
- [P12 readiness gates](12-results-and-evidence/p12/p12_readiness_gates.csv)
- [FACE/IMA/MAVLink/ROS 2/DO-178C standards profiles](02-architecture/standards/README.md)
- [Toolchain verification report](11-configuration-and-toolchain/toolchain-verification/toolchain_report.md)
