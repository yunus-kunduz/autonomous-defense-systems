# Results and Evidence (P3 onward)

This directory holds generated reports, plots, simulation summaries, and the evidence index. Evidence entries include:

- Requirement and test IDs where applicable.
- Tool and model/software versions, configuration hash where available, and deterministic seed/configuration.
- Whether the result is analysis, simulation, bench, HIL, Iron Bird, or flight test.
- Pass/fail status and known limitations.

## P3 evidence (executed 2026-12-17)

| Artefact | Content | Status |
| :--- | :--- | :--- |
| [p3_results.md](p3/p3_results.md) | P3 reference report: trim, scenarios, plots, 30-case release-gate matrix, state-machine sequence, equations/limitations | Executed (Python 3.12.3, NumPy 2.5.5, Matplotlib 3.11.2, `dt = 0.01 s`) |
| [p3_summary.json](p3/p3_summary.json) | Machine-readable parameters, trim, scenario metrics, release matrix, state sequence | Executed |
| [p3_release_gate_matrix.csv](p3/p3_release_gate_matrix.csv) | Friendly drop-zone / cargo-release interlock matrix (30 cases) | Executed; 1 nominal allowed, 29 non-nominal inhibited |
| [p3_hover_release.png](p3/p3_hover_release.png) | Hover trim and 10 kg cargo-release mass-step response | Executed simulation plot |
| [p3_transition.png](p3/p3_transition.png) | Hover-to-wing transition (altitude, speed, blend, thrust split) | Executed simulation plot |
| [p3_aero_trim_sweep.png](p3/p3_aero_trim_sweep.png) | Wing trim thrust/alpha/L/D sweep at 60 m | Executed analysis plot |
| [p3_release_gate.png](p3/p3_release_gate.png) | Friendly-zone confidence/release decision matrix | Executed analysis plot |
| [p3_octave_results.md](p3/p3_octave_results.md) | GNU Octave 8.4.0 execution of MATLAB-compatible `.m` numeric scripts (trim + hover release cross-check) | Executed in Octave 8.4.0 |
| [p3_matlab_simulink_status.md](p3/p3_matlab_simulink_status.md) | MATLAB/Simulink availability probe and exact attempt logs | No MATLAB/Simulink execution claimed; gap recorded (RISK-009) |

Reproduction commands from `stage-2/01-autonomous-aircraft/`:

```bash
.venv/bin/python -m pytest 03-flight-dynamics-and-aerodynamics/tests -q
.venv/bin/python 03-flight-dynamics-and-aerodynamics/scripts/run_p3_analysis.py
(cd 03-flight-dynamics-and-aerodynamics/matlab && octave --no-gui --quiet run_p3_octave.m)
```

P3 limitations: first-order aero/propulsion baseline, virtual body moments (allocation deferred to P6), uncontrolled horizontal hover position under wind, and no MATLAB/Simulink run. No hardware, HIL, Iron Bird, or flight-test result is claimed.

## P4 evidence (executed 2026-12-17)

| Artefact | Content | Status |
| :--- | :--- | :--- |
| [p4_results.md](p4/p4_results.md) | P4 reference report: sensor/fault models, validation and health rules, friendly-zone formula, 21-scenario matrix, numerical findings, plots, limitations | Executed (Python 3.12.3, NumPy 2.5.5, Matplotlib 3.11.2, `dt = 0.02 s`, seed `20261217`) |
| [p4_summary.json](p4/p4_summary.json) | Machine-readable runtime, sensor/drop-zone/payload/actuator configs, 21 scenario records, aggregate checks, Octave cross-check metadata | Executed |
| [p4_scenario_matrix.csv](p4/p4_scenario_matrix.csv) | Scenario matrix (health, recovery, friendly steps/confidence, payload inhibit/actuator/structural flags) | Executed; 21 scenarios, all final `NOMINAL` |
| [p4_fault_events.jsonl](p4/p4_fault_events.jsonl) | Time-stamped fault-injection and health-transition event log | Executed; 235 events |
| [p4_health_recovery.png](p4/p4_health_recovery.png) | Health state/recovery traces for IMU dropout, GNSS spoof, stuck air-data, actuator jam | Executed simulation plot |
| [p4_gnss_spoof_dropzone.png](p4/p4_gnss_spoof_dropzone.png) | GNSS spoof distance jump and friendly-zone confidence/friendly-false interval | Executed simulation plot |
| [p4_dropzone_cues.png](p4/p4_dropzone_cues.png) | Minimum friendly confidence across confused-cue/fault scenarios (mandatory cue failures in red) | Executed simulation plot |
| [p4_actuator_structural.png](p4/p4_actuator_structural.png) | Actuator jam current/position, structural vibration thresholds, feedback mismatch | Executed simulation plot |
| [p4_payload_monitor.png](p4/p4_payload_monitor.png) | Civil payload health/inhibit response to lock, actuator, mass/CG, and quality faults | Executed simulation plot |
| [p4_octave_results.md](p4/p4_octave_results.md) | GNU Octave 8.4.0 execution of MATLAB-compatible `.m` numeric cross-check (validity, recovery, actuator, friendly-zone) | Executed in Octave 8.4.0 |

Reproduction commands from `stage-2/01-autonomous-aircraft/`:

```bash
.venv/bin/python -m pytest 04-environment-and-sensors/tests -q
.venv/bin/python 04-environment-and-sensors/scripts/run_p4_analysis.py
(cd 04-environment-and-sensors/matlab && octave --no-gui --quiet run_p4_octave.m)
```

P4 limitations: reference simulation only; deterministic seeded Gaussian noise and first-order fault transformations; slow IMU bias/drift deferred to P5/P9 (RISK-019); no hardware/HIL/Iron Bird/flight-test/certification claim; P4 emits health/inhibit flags only and has no release command; native MATLAB/Simulink remains unexecuted (RISK-009).

## P5 evidence (executed 2026-12-17)

| Artefact | Content | Status |
| :--- | :--- | :--- |
| [p5_results.md](p5/p5_results.md) | P5 report: model equations, Q/R/gate numerics, 10 scenarios x 3 filters, fault counters, 8-seed Monte Carlo, IMA timing, MAVLink/ROS 2 transport, limitations | Executed (Python 3.12.3, NumPy 2.5.5, Matplotlib 3.11.2, pymavlink 2.4.50, `dt = 0.02 s`) |
| [p5_summary.json](p5/p5_summary.json) | Config SHA-256, tool versions, scenario matrix, seeds, Monte Carlo, IMA and transport records | Executed |
| [p5_scenario_matrix.csv](p5/p5_scenario_matrix.csv) | Scenario x filter metrics (RMSE, NEES, NIS, rejection/invalid counts, modes) | Executed; 30 rows (10 scenarios x EKF/UKF/PF) |
| [p5_fault_gate_events.jsonl](p5/p5_fault_gate_events.jsonl) | Time-stamped rejected/gated measurement events | Executed |
| [p5_monte_carlo.csv](p5/p5_monte_carlo.csv) / [p5_monte_carlo.json](p5/p5_monte_carlo.json) | Seeded Monte Carlo statistics for `nominal`, `gnss_denied`, `gnss_spoof` x 3 filters, 8 seeds | Executed |
| [p5_nominal_error_uncertainty.png](p5/p5_nominal_error_uncertainty.png) | Nominal position error, uncertainty, confidence | Executed simulation plot |
| [p5_gnss_denied_degradation.png](p5/p5_gnss_denied_degradation.png) | 5–15 s GNSS-denied error/uncertainty degradation and recovery | Executed simulation plot |
| [p5_fault_gating.png](p5/p5_fault_gating.png) | NIS gating for spoof, baro bias, airspeed bias, magnetometer interference | Executed simulation plot |
| [p5_nees_nis_consistency.png](p5/p5_nees_nis_consistency.png) | Nominal NEES and accepted NIS consistency | Executed simulation plot |
| [p5_monte_carlo_consistency.png](p5/p5_monte_carlo_consistency.png) | Monte Carlo RMSE and NEES mean/std | Executed simulation plot |
| [p5_ima_schedule.png](p5/p5_ima_schedule.png) | ARINC 653 project-profile 100 ms major-frame timeline and budget use | Executed timing simulation plot |
| [p5_octave_results.md](p5/p5_octave_results.md) / [p5_octave_results.json](p5/p5_octave_results.json) | GNU Octave 8.4.0 execution of MATLAB-compatible `.m` numeric cross-check (F/Q, measurement/Jacobian, EKF update NIS/trace) | Executed in Octave 8.4.0; compared with Python in `test_matlab_crosscheck.py` |

Reproduction commands from `stage-2/01-autonomous-aircraft/`:

```bash
.venv/bin/python -m pytest 05-estimation-and-sensor-fusion/tests -q
.venv/bin/python 05-estimation-and-sensor-fusion/scripts/run_p5_analysis.py
(cd 05-estimation-and-sensor-fusion/matlab && octave --no-gui --quiet run_p5_octave.m > ../../12-results-and-evidence/p5/p5_octave_results.md)
```

P5 limitations: reference simulation only; 8-state model without wind/attitude/IMU-bias states; PF finite-sample NEES inflation and IMU accelerometer bias sensitivity (RISK-020); native MATLAB/Simulink not installed/licensed (`.m` scripts Octave-tested; RISK-009); ROS 2/colcon/rclpy not installed (schema/JSON tests only); ARINC 653/FACE/DO-178C artefacts are project profiles/engineering mappings, not RTOS/certification claims; no hardware/HIL/Iron Bird/flight-test claim; no cargo-release command or weapon/effector path in P5.

## P6 evidence (executed 2026-12-17)

| Artefact | Content | Status |
| :--- | :--- | :--- |
| [p6_results.md](p6/p6_results.md) | P6 report: configuration/equations, worked checks, 13-scenario closed-loop matrix, guidance/control/allocation, geofence/energy/DAA, transition, precision landing, Octave cross-check, limitations | Executed (Python 3.12.3, NumPy 2.5.5, Matplotlib 3.11.2, P3 6-DOF plant, `dt = 0.02 s`, seed `20261217`) |
| [p6_summary.json](p6/p6_summary.json) | Source SHA-256, tool versions, safety boundary, worked calculations, scenario metrics/checks, Octave reference | Executed; all 13 scenarios pass checks |
| [p6_scenario_matrix.csv](p6/p6_scenario_matrix.csv) | Scenario matrix (13 rows): steps, events, envelope/geofence/DAA/transition/landing/energy/control-allocation metrics and checks | Executed; 51,367 steps total, 0 geofence breaches |
| [p6_events.jsonl](p6/p6_events.jsonl) | Time-stamped scenario events (FMS actions, transitions, landing decisions, etc.) | Executed |
| [p6_route_tracking.png](p6/p6_route_tracking.png) | Nominal/crosswind ground tracks, waypoints/geofence, altitude tracking, cross-track histories | Executed simulation plot |
| [p6_safety_managers.png](p6/p6_safety_managers.png) | Geofence containment, low-energy RTB distance/status timeline, traffic DAA altitude and intruder range | Executed simulation plot |
| [p6_transition_landing.png](p6/p6_transition_landing.png) | Hybrid transition eta/altitude nominal vs abort; landing descent, vertical speed, pad distance | Executed simulation plot |
| [p6_control_allocation.png](p6/p6_control_allocation.png) | Nominal surface deflections, forward/VTOL thrust, virtual-moment residual and eta | Executed simulation plot |
| [p6_octave_results.md](p6/p6_octave_results.md) / [p6_octave_results.json](p6/p6_octave_results.json) | GNU Octave 8.4.0 execution of MATLAB-compatible `.m` numeric cross-check (leg geometry, guidance, envelope, energy, DAA CPA/resolution, landing deviations, transition corridor) | Executed in GNU Octave 8.4.0; compared with Python in `tests/test_gnc_matlab_crosscheck.py` |

Reproduction commands from `stage-2/01-autonomous-aircraft/`:

```bash
.venv/bin/python -m pytest 06-guidance-navigation-control/tests -q
.venv/bin/python 06-guidance-navigation-control/scripts/run_p6_analysis.py
octave --no-gui --quiet 06-guidance-navigation-control/matlab/run_p6_octave.m > 12-results-and-evidence/p6/p6_octave_results.md
```

P6 limitations: reference simulation only; P3 6-DOF plant with simplified actuator dynamics/rate limits and rigid-body assumptions, deterministic wind/gust/intruder scripts, P5-style navigation status adapters rather than full filter-in-the-loop; nominal surface saturation frequent (1674 steps, RISK-022); P6 consumes P4/P5 status read-only and adds no cargo-release command, weapon/effector path, or targeting interface; single FCC-local ADR-0002 cargo-release gate remains in P3; native MATLAB/Simulink, ROS 2 runtime, and certified ARINC 653/DO-178C toolchains are not executed (RISK-009/RISK-021); no hardware/HIL/Iron Bird/flight-test/certification claim.

## P7 evidence (executed 2026-12-17)

| Artefact | Content | Status |
| :--- | :--- | :--- |
| [p7_results.md](p7/p7_results.md) | P7 report: link-health/failsafe/countdown/HMI/mission equations, worked numeric checks, 14-scenario deterministic matrix, authority/failsafe/HMI/fleet/termination highlights, Octave cross-check, limitations | Executed (Python 3.12.3, Matplotlib 3.11.2, `dt` per scenario, no randomness; source SHA-256 recorded) |
| [p7_summary.json](p7/p7_summary.json) | Source SHA-256, tool versions, configuration/equations, safety boundary, scenario metrics/checks, Octave reference | Executed; 14/14 scenarios pass checks |
| [p7_scenario_matrix.csv](p7/p7_scenario_matrix.csv) | Scenario matrix (14 rows): kind, steps, events, failsafe steps, final authority/failsafe/phase/source, backup site, checks | Executed; 176 steps total, 216 events |
| [p7_events.jsonl](p7/p7_events.jsonl) | Time-stamped authority, approval, takeover/reclaim, failsafe, termination, HMI, fleet, and mission events | Executed |
| [p7_authority_timeline.png](p7/p7_authority_timeline.png) | Authority states, approval countdown, takeover/reclaim, invalid-safe latch, termination latch timelines | Executed simulation plot |
| [p7_failsafe_arbitration.png](p7/p7_failsafe_arbitration.png) | Failsafe priority map, link-health decay, geofence/weather and energy arbitration, dual-trigger timeline | Executed simulation plot |
| [p7_mission_fleet.png](p7/p7_mission_fleet.png) | Mission phases, civil fleet sharing transitions, task rotation, and sensor allocation | Executed simulation plot |
| [p7_hmi_benchmark.png](p7/p7_hmi_benchmark.png) | Alert prioritisation/suppression, latency cap, burst severity/acknowledgement, command timing limits | Executed simulation plot |
| [p7_octave_results.md](p7/p7_octave_results.md) / [p7_octave_results.json](p7/p7_octave_results.json) | GNU Octave 8.4.0 execution of MATLAB-compatible `.m` numeric cross-check (link health, priority arbitration, countdown/default fallback, HMI latency, mission priorities/allocation, energy thresholds) | Executed in GNU Octave 8.4.0; compared with Python in `tests/test_p7_matlab_crosscheck.py` |

Reproduction commands from `stage-2/01-autonomous-aircraft/`:

```bash
.venv/bin/python -m pytest 07-mission-autonomy-and-failsafe/tests -q
octave --no-gui --quiet 07-mission-autonomy-and-failsafe/matlab/run_p7_octave.m > 12-results-and-evidence/p7/p7_octave_results.md
.venv/bin/python 07-mission-autonomy-and-failsafe/scripts/run_p7_analysis.py
```

P7 limitations: deterministic supervision/state-machine reference simulation only; P6 consumed through a fail-closed read-only adapter (no full P6-in-the-loop mission simulation); scripted HMI benchmark, not a human-factors trial or measured avionics latency; external MAVLink/ROS 2 bridges not integrated in P7 evidence; P7 adds no cargo-release command, second release path, weapon/effector path, or targeting/engagement interface; single FCC-local ADR-0002 cargo-release gate remains in P3; native MATLAB/Simulink, ROS 2 runtime, and certified ARINC 653/DO-178C toolchains are not executed (RISK-009/RISK-021/RISK-023); no hardware/HIL/Iron Bird/flight-test/certification claim.

## P8 evidence (executed 2026-12-17)

| Artefact | Content | Status |
| :--- | :--- | :--- |
| [p8_results.md](p8/p8_results.md) | P8 report: scope/safety boundary, GCC/Make/gcov provenance, 12-scenario results, worked scheduler/watchdog/security/log/clamp calculations, coverage, standards mapping, limits | Executed (host/reference C11; GCC 13.3.0, GNU Make 4.3, gcov 13.3.0, Python 3.12.3; source SHA-256 and config hash `4289100197` recorded) |
| [p8_summary.json](p8/p8_summary.json) | Machine-readable toolchain, compiler flags, config hash, source digest, C-test/static results, scenario payload, coverage, boundary check, checks | Executed; `all_passed=true` |
| [p8_scenario_matrix.csv](p8/p8_scenario_matrix.csv) | Scenario matrix (12 rows): pass/fail, status, key metric/value, notes | Executed; 12/12 pass |
| [p8_static_rules.txt](p8/p8_static_rules.txt) | Host MISRA-oriented rule scan + compiler flags + forbidden-boundary-token check | Executed; PASS (18 files / 55 functions, 0 violations, 0 forbidden tokens) |
| [p8_coverage.md](p8/p8_coverage.md) / [p8_coverage.json](p8/p8_coverage.json) | Host gcov per-file and total line/branch/call coverage + thresholds | Executed; lines 97.60% (893/915), branches taken 91.16% (567/622); **not DO-178C qualified, not MC/DC, not target coverage** |
| [p8_c_tests.txt](p8/p8_c_tests.txt) | Captured C unit-test summary | Executed; 909 checks / 0 failures |
| [p8_schedule_watchdog.png](p8/p8_schedule_watchdog.png) | 100 ms static schedule windows and watchdog/output gate response | Executed plot |
| [p8_coverage.png](p8/p8_coverage.png) | Per-module host gcov line/branch-taken coverage | Executed plot |
| [p8_scenario_summary.png](p8/p8_scenario_summary.png) | P_NAV 5000 us overrun counters and watchdog fault masks | Executed plot |

Reproduction commands from `stage-2/01-autonomous-aircraft/`:

```bash
make -C 08-embedded-software all
make -C 08-embedded-software test
make -C 08-embedded-software static
make -C 08-embedded-software coverage
make PYTHON=.venv/bin/python p8-check
.venv/bin/python -m pytest 08-embedded-software/tests -q
make PYTHON=.venv/bin/python p8-evidence
```

P8 limitations: host/reference C11 build only (GCC 13.3.0/GNU Make 4.3/gcov 13.3.0) with a simulated HAL and synthetic health/command inputs; no target compiler/embedded hardware/RTOS-IMA execution, hardware watchdog, full P3–P7-to-C MIL/SIL loop, or target timing/memory/ABI evidence; CMake/Ninja, clang/clang-tidy, cppcheck, valgrind, ROS 2, native MATLAB/Simulink, certified ARINC 653 RTOS/IMA, and DO-178C qualification/coverage tools are not executed (RISK-024/RISK-021); host gcov is not DO-178C-qualified coverage, not MC/DC, and not target coverage (`DO178C-COV-02` remains planned); no crypto/TEE/secure-boot/update or penetration test; P8 adds no cargo-release field/path, second release path, or weapon/effector/targeting/engagement interface (actuator frame contains flight-control/propulsion/VTOL/tilt channels only; static boundary scan reports 0 hits); single FCC-local ADR-0002 cargo-release gate remains in P3. **No certification, FACE conformity, ARINC 653 RTOS compatibility, HIL/Iron Bird, or flight-test result is claimed.**

## P9 evidence (executed 2026-12-17)

| Artefact | Content | Status |
| :--- | :--- | :--- |
| [p9_results.md](p9/p9_results.md) | P9 report: scope/safety boundary, provenance, MIL 27/27, P8 host SIL, 2000-trial reduced-order Monte Carlo with worked calculations, 50/50 requirement coverage, boundary scan, limitations | Executed (host/reference MIL + host SIL + reduced-order screening; Python 3.12.3/NumPy 2.5.5/Matplotlib 3.11.2, GCC 13.3.0/GNU Make 4.3) |
| [p9_summary.json](p9/p9_summary.json) / [p9_provenance.json](p9/p9_provenance.json) | Machine-readable checks, counts, seed/config/source SHA-256, tool versions, evidence list | Executed; `all_passed=true`; seed `20261217` |
| [p9_test_cards.csv](p9/p9_test_cards.csv) | 45 requirement-traceable cards (MIL 28, SIL 4, HIL 4, Iron Bird 5, Flight 4) with status/evidence and pass/abort criteria | Executed: 32 MIL/SIL executed, 13 HIL/Iron Bird/flight NOT_EXECUTED |
| [p9_mil_results.csv](p9/p9_mil_results.csv) / [p9_mil_results.json](p9/p9_mil_results.json) | P6 (13) and P7 (14) deterministic scenario results and metrics | Executed; 27/27 pass |
| [p9_monte_carlo_summary.csv](p9/p9_monte_carlo_summary.csv) / [p9_monte_carlo_trials.csv](p9/p9_monte_carlo_trials.csv) | Six-category summary and 2000 individual trial records (seed, metrics, failure reasons) | Executed; 2000/2000 screening pass; zero geofence/reserve breaches |
| [p9_requirement_coverage.csv](p9/p9_requirement_coverage.csv) / [p9_boundary_scan.json](p9/p9_boundary_scan.json) | P9-tracked requirement-to-card coverage and AST executable-identifier boundary scan | Executed; 50/50 requirements; 0 forbidden identifiers |
| [p9_hil_iron_bird_procedures.md](p9/p9_hil_iron_bird_procedures.md) | Planned HIL (4), Iron Bird (5), and flight-test (4) procedures | **NOT_EXECUTED** procedural baseline |
| [p9_monte_carlo_rates.png](p9/p9_monte_carlo_rates.png), [p9_energy_margin.png](p9/p9_energy_margin.png), [p9_cross_track.png](p9/p9_cross_track.png) | Per-category pass rates, worst remaining energy margin, and cross-track distribution/mean | Executed plots |

Reproduction commands from `stage-2/01-autonomous-aircraft/`:

```bash
.venv/bin/pip install --no-deps -e ./09-verification-and-validation
make PYTHON=.venv/bin/python p9-check
.venv/bin/python -m pytest 09-verification-and-validation/tests -q
make PYTHON=.venv/bin/python p9-evidence
```

P9 limitations: host/reference MIL and host component SIL only; no full P3–P7-to-C closed-loop SIL, target RTOS/IMA execution, HIL, Iron Bird, flight test, certification, or release authorization; 2000-trial Monte Carlo is reduced-order kinematic screening with P6 managers (bounded weather/fault categories), **not P3 6-DOF Monte Carlo** and not an operational reliability claim; 100% screening pass rate does not imply airworthiness; HIL/Iron Bird/flight cards are procedures only (`RISK-025`); P9 adds no second cargo-release path and no weapon/effector/targeting/engagement interface (AST boundary scan 0 findings); the single FCC-local ADR-0002 cargo-release gate remains in P3.

## P10 evidence (executed 2026-12-18)

| Artefact | Content | Status |
| :--- | :--- | :--- |
| [p10_results.md](p10/p10_results.md) | P10 report: safety-requirement validation, 22-mode FMEA, two exact FTA trees with cut sets/Birnbaum importance, 15-threat STRIDE model, 13 regulatory items, ICD/test-card baseline, boundary audit, release checklist, worked calculations, limitations | Executed (host/reference engineering assessment; Python 3.12.3, Matplotlib 3.11.2; release disposition `REFERENCE_BASELINE_COMPLETE_WITH_EXTERNAL_GAPS`) |
| [p10_summary.json](p10/p10_summary.json) / [p10_provenance.json](p10/p10_provenance.json) | Machine-readable checks/counts, source/input SHA-256, phase source digests, tool versions, evidence list | Executed; `all_passed=true`; P10 source/input digest recorded |
| [p10_safety_case.md](p10/p10_safety_case.md) / [p10_release_checklist.md](p10/p10_release_checklist.md) / [p10_release_notes.md](p10/p10_release_notes.md) | GSN-style safety case with 7 goals, 16-item release checklist, and reference release notes | Executed; checklist PASS 4 / PASS_WITH_LIMITATION 8 / EXTERNAL_ACTION_REQUIRED 4; operational release authorized `false`; certification/airworthiness claimed `false` |
| [p10_safety_requirements.csv](p10/p10_safety_requirements.csv), [p10_fmea.csv](p10/p10_fmea.csv), [p10_fta_cut_sets.csv](p10/p10_fta_cut_sets.csv), [p10_fta_importance.csv](p10/p10_fta_importance.csv), [p10_threat_model.csv](p10/p10_threat_model.csv), [p10_regulatory_readiness.csv](p10/p10_regulatory_readiness.csv), [p10_release_checklist.csv](p10/p10_release_checklist.csv) | Detailed P10 assessment tables | Executed; 22 SAF (21 reference-evidenced, 1 procedure-only SAF-015, P9 explicit card coverage 22/22 with SAF-022 tagged by NOT_EXECUTED IB-04/FT-03); FMEA 22 modes (RPN 3546 -> 1580, 55.44% reduction; residual HIGH FM-12/FM-17); FTA `TOP-LOC` 9.799631e-05/h and `TOP-UNINTENDED-RELEASE` 6.800420e-11/h (min order 2); STRIDE 15 threats (score 231 -> 137, 40.69% reduction; residual HIGH/CRITICAL TH-03/TH-08/TH-09/TH-10/TH-13); regulatory 5 project-ready/8 external |
| [p10_artifact_index.csv](p10/p10_artifact_index.csv), [p10_boundary_audit.json](p10/p10_boundary_audit.json), [p10_release_manifest.json](p10/p10_release_manifest.json) | 109-artefact SHA-256 index, combined P2/P8/P9/P10 boundary audit, release manifest | Executed; boundary audit PASS (product scan 71 files/48,537 identifiers, P10 package 8 files/3,110 identifiers, 0 findings); no second cargo-release path and no excluded interface |
| [p10_fmea_rpn.png](p10/p10_fmea_rpn.png), [p10_fta_cut_sets.png](p10/p10_fta_cut_sets.png), [p10_security_risk_heatmap.png](p10/p10_security_risk_heatmap.png), [p10_readiness_summary.png](p10/p10_readiness_summary.png) | FMEA initial/residual RPN, FTA cut-set contributions, STRIDE risk heatmap, readiness/checklist summary | Executed plots |

Reproduction commands from `stage-2/01-autonomous-aircraft/`:

```bash
.venv/bin/pip install --no-deps -e ./10-safety-and-security
make PYTHON=.venv/bin/python p10-check
.venv/bin/python -m pytest 10-safety-and-security/tests -q
make PYTHON=.venv/bin/python p10-evidence
```

P10 limitations: reference engineering safety/security assessment only; FMEA RPNs and FTA probabilities are illustrative allocations, not field reliability data; 21/22 safety requirements have reference evidence and SAF-015 is procedure-only (Iron Bird/EMC NOT_EXECUTED); SAF-022 is not explicitly tagged by P9 cards; residual HIGH FMEA modes FM-12/FM-17 and residual HIGH/CRITICAL threats TH-03/TH-08/TH-09/TH-10/TH-13 are escalated external actions; target crypto/TEE, key management/HSM, secure boot/update, signed supply chain, independent penetration testing, target/qualified coverage, target RTOS/IMA timing, hardware watchdog, full P3–P7-to-C SIL, 13 HIL/Iron Bird/flight cards (NOT_EXECUTED), and regulatory/airspace/spectrum approvals remain open (`RISK-026`/`RISK-027`/`RISK-024`/`RISK-025`); P10 adds no second cargo-release path and no weapon/effector/targeting/engagement interface. **No certification, airworthiness, operational release, hardware, HIL/Iron Bird, or flight-test claim is made.**

## P11 evidence (executed 2026-12-18)

| Artefact | Content | Status |
| :--- | :--- | :--- |
| [p11_results.md](p11/p11_results.md) | P11 report: scope/safety boundary, traceability audit, reference SBOM, host secure-update verification, P3–P7-to-P8 C SIL bridge feasibility, boundary audit, provenance and limitations | Executed (host/reference assurance hardening; Python 3.12.3, GCC 13.3.0, GNU Make 4.3; disposition `ASSURANCE_HARDENING_REFERENCE_COMPLETE_WITH_EXTERNAL_GAPS`) |
| [p11_summary.json](p11/p11_summary.json) / [p11_provenance.json](p11/p11_provenance.json) | Machine-readable checks/counts, source/input SHA-256, phase source digests, tool versions, evidence list | Executed; `all_passed=true`; P11 source/input digest recorded |
| [p11_requirement_traceability.csv](p11/p11_requirement_traceability.csv) / [p11_traceability_summary.json](p11/p11_traceability_summary.json) | End-to-end SYS/SWR/SAF traceability rows, coverage counts, parent-column/matrix audit, gaps/issues | Executed; 96/96 requirements covered (43 SYS, 31 SWR, 22 SAF), 100%; direct P9 card coverage SYS 31/43, SWR 18/31, SAF 22/22; 12 SYS closed via SWR and 13 SWR via registered test/evidence links; 0 gaps, 0 issues, 0 doc/matrix mismatches; 31/31 SWR implementation links |
| [p11_sbom.json](p11/p11_sbom.json) | Deterministic CycloneDX 1.5-compatible subset SBOM for P3–P11 first-party packages/sources and declared third-party dependencies | Executed; 13 components (9 first-party including P8 C11 library, 4 third-party: matplotlib, numpy, pymavlink, scipy); deterministic rebuild; reference tooling only, no vulnerability claim |
| [p11_update_envelope.json](p11/p11_update_envelope.json) / [p11_update_verification.json](p11/p11_update_verification.json) | Signed host reference update envelope (2 artifacts) and fail-closed verification result with negative cases | Executed; envelope accepted with all 7 checks true; 6/6 negative cases rejected (payload tamper, re-signed artifact hash tamper, rollback, revoked key, path traversal build guard, duplicate path guard); public RFC 8032 test-vector key only, not production crypto/HSM/secure boot |
| [p11_sil_bridge_results.csv](p11/p11_sil_bridge_results.csv) / [p11_sil_bridge_summary.json](p11/p11_sil_bridge_summary.json) | Per-frame C-vs-Python comparison and summary for P3 trim, sampled P6 scenarios, saturation sweep, and health/watchdog gate cases | Executed; `HOST_COMPONENT_SIL_FEASIBILITY_ONLY`; 7 scenarios / 137 frames, 137 matched, 0 mismatches, max abs error 0.0; 2 clamp events and gate-closed health frames exercised; host component feasibility only, not full P3–P7-to-C SIL/target/HIL |
| [p11_boundary_audit.json](p11/p11_boundary_audit.json) | P11 AST identifier boundary scan plus consumed P10 boundary snapshot | Executed; PASS, 0 P11 findings, no second cargo-release path and no weapon/effector/targeting/engagement interface |
| [p11_artifact_index.csv](p11/p11_artifact_index.csv) | P11 baseline input/source and core evidence SHA-256 index | Executed; 57 entries (11 baseline inputs, 38 baseline source files, 8 core P11 evidence files) |

Reproduction commands from `stage-2/01-autonomous-aircraft/`:

```bash
.venv/bin/pip install --no-deps -e ./13-assurance-hardening
make PYTHON=.venv/bin/python p11-check
.venv/bin/python -m pytest 13-assurance-hardening/tests -q
make PYTHON=.venv/bin/python p11-evidence
```

P11 limitations: host/reference assurance-hardening baseline only; traceability closure uses 13 registered package-test/evidence links for SWRs without executed P9 cards and 12 SYS via-SWR links (direct P9 card coverage remains 31/43 SYS, 18/31 SWR, 22/22 SAF; 13 HIL/Iron Bird/flight cards remain NOT_EXECUTED); Ed25519/update verification is a pure-Python RFC 8032 reference model with a public test-vector key, not certified/side-channel-hardened crypto, HSM/TEE, secure boot, or production key management; SBOM is a stdlib CycloneDX 1.5-compatible subset, not a certified SBOM tool or vulnerability assessment; the C SIL bridge is host component feasibility only (P3 trim + sampled P6 commands into P8 `fcc_system_step`), not full P3–P7-to-C SIL, target RTOS/IMA execution, HIL, Iron Bird, or flight test; P11 adds no second cargo-release path and no weapon/effector/targeting/engagement interface. **No certification, airworthiness, operational release, hardware, HIL/Iron Bird, or flight-test claim is made.**

## P12 evidence (executed 2026-12-18)

| Artefact | Content | Status |
| :--- | :--- | :--- |
| [p12_results.md](p12/p12_results.md) | P12 report: scope/safety boundary, 13-card campaign dossier, target toolchain/coverage/SIL plan, security remediation roadmap, regulatory/programme tracker, readiness gates, boundary audit, provenance and limitations | Executed (planning baseline; Python 3.12.3; disposition `EXTERNAL_VALIDATION_READINESS_PACKAGE_COMPLETE_EXECUTION_BLOCKED`; `external_validation_executed=false`) |
| [p12_summary.json](p12/p12_summary.json) / [p12_provenance.json](p12/p12_provenance.json) | Machine-readable checks/counts, source/baseline-input SHA-256, consumed phase evidence hashes, tool versions, evidence list | Executed; `all_passed=true`; P12 source/input digest recorded |
| [p12_campaign_plan.csv](p12/p12_campaign_plan.csv) / [p12_campaign_readiness.json](p12/p12_campaign_readiness.json) | One planned campaign dossier per P9 `NOT_EXECUTED` card with facility, article, instrumentation, personnel, approvals, data package, entry/exit/abort criteria, dependencies and risks | Executed (planning); 13/13 cards covered once (HIL 4, IRON_BIRD 5, FLIGHT 4), 0 executed, 0 execution claims; all `PLANNED_NOT_EXECUTED` / `EXECUTION_BLOCKED_EXTERNAL`; P9 remains 32 EXECUTED / 13 NOT_EXECUTED |
| [p12_toolchain_plan.csv](p12/p12_toolchain_plan.csv) | 7 target toolchain/verification items (TC-01..TC-07): target compiler/BSP/tool qualification, certified ARINC 653 RTOS/IMA, qualified MC/DC coverage, target timing/memory/hardware watchdog, full P3–P7-to-C SIL, native MATLAB/Simulink + ROS 2, DO-178C DAL/IDAL/independent review | Executed (planning); 7/7 items, 0 execution claims; linked DO-178C objectives and risk IDs resolve |
| [p12_security_roadmap.csv](p12/p12_security_roadmap.csv) | 7 security remediation actions (SEC-01..SEC-07): secure boot/update, key management/HSM/TEE, signed supply chain/SBOM, independent penetration test, target replay/RF-link validation, security operations/incident response, supplier/binary/runtime boundary audit | Executed (planning); 7/7 actions, 0 execution claims; covers residual HIGH/CRITICAL TH-03/08/09/10/13 and all 12 P10 external-validation threats |
| [p12_regulatory_actions.csv](p12/p12_regulatory_actions.csv) | 8 P10 external regulatory actions (REG-06..REG-13) plus 6 programme actions (EXT-01..EXT-06 incl. independent safety review/DAL-IDAL, partner data, target toolchain campaign, campaign execution, security validation/pen test, certification/authority engagement) | Executed (planning); 14/14 actions, 0 completed/0 execution claims; linked campaigns and risks resolve |
| [p12_readiness_gates.csv](p12/p12_readiness_gates.csv) / [p12_readiness_evaluation.json](p12/p12_readiness_evaluation.json) | 9 readiness gates and fail-closed planning evaluation | Executed; 5 `PLANNING_COMPLETE_EXECUTION_BLOCKED`, 3 `PASS_REFERENCE`, 1 `BLOCKED_EXTERNAL`; evaluation `all_passed=true` |
| [p12_boundary_audit.json](p12/p12_boundary_audit.json) | P12 AST identifier boundary scan plus consumed P10/P11 boundary snapshots | Executed; PASS, 11 files/3,429 identifiers/0 P12 findings; P10/P11 snapshots PASS; no second cargo-release path and no weapon/effector/targeting/engagement interface |
| [p12_artifact_index.csv](p12/p12_artifact_index.csv) | P12 baseline inputs, P12 package sources, and core evidence SHA-256 index | Executed; 38 entries (17 baseline inputs, 13 P12 sources, 8 core evidence files) |

Reproduction commands from `stage-2/01-autonomous-aircraft/`:

```bash
.venv/bin/pip install --no-deps -e ./14-external-validation-readiness
make PYTHON=.venv/bin/python p12-check
.venv/bin/python -m pytest 14-external-validation-readiness/tests -q
make PYTHON=.venv/bin/python p12-evidence
```

P12 limitations: local planning/evidence-readiness baseline only; all 13 P9 HIL/Iron Bird/flight cards remain NOT_EXECUTED and all P12 campaigns/actions remain planned — no HIL, Iron Bird, flight, target-toolchain, impact-level, penetration-test, certification, airworthiness or operational-release execution is claimed; duration, cost, named personnel and named partner/authority assignments are undefined because no partner, facility, operator or authority is engaged; P11 SBOM/update/SIL outputs remain host/reference only and are consumed read-only; P12 adds no second cargo-release path and no weapon/effector/targeting/engagement interface. **No certification, airworthiness, operational release, hardware, HIL/Iron Bird, or flight-test claim is made.**

For the historical P0–P2 document baseline see [p0-p2-baseline-evidence.md](p0-p2-baseline-evidence.md).
