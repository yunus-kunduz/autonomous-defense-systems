# Acceptance Criteria and Phase Gates

- **Baseline:** P1 (2026-12-16)
- **Purpose:** Define objective evidence required before a phase is marked complete and before later verification claims are made.

## Verification levels

| Code | Level | Meaning |
| :--- | :--- | :--- |
| A | Analysis | Mathematical derivation, trade study, mass/energy/coverage analysis, or static review |
| I | Inspection | Document/architecture/ICD/code review with traceable checklist |
| S | Simulation | Executed MIL/SIL/Monte Carlo or reference-model simulation with seeded, reproducible outputs |
| T | Test | Executed bench, HIL, Iron Bird, or flight test under controlled procedures |
| D | Demonstration | Operator/HMI task demonstration or end-to-end scenario demonstration |

A simulation result is never labelled as a bench or flight result. Missing tools are recorded as limitations or waivers rather than substituted claims.

## Phase-gate criteria

| Phase | Acceptance criteria | Required evidence | Status |
| :--- | :--- | :--- | :--- |
| P0 | Skeleton exists for all project areas; toolchain probe runs; missing tools are explicit; CI baseline and toolchain test pass | `toolchain_report.md/json`, `pytest` result, CI workflow | Complete (2026-12-16) |
| P1 | CONOPS, SYS/SWR/SAF requirements, risk register, ADR scope boundary, acceptance criteria, and traceability CSV exist; traceability validator passes | Requirement documents, `traceability_matrix.csv`, validator test | Complete (2026-12-16) |
| P2 | System/software architecture, FACE/IMA design, ICD, and flight/authority state machines exist; each SYS interface, mode, and failure behaviour is addressed; no excluded interface present | Architecture/ICD/state-machine docs, review checklist, boundary check | Complete (2026-12-16) |
| P3 | 6-DOF hybrid VTOL model and environment documented; equations/parameters and trim points reported; Python/MATLAB results cross-checked if MATLAB available, otherwise gap recorded; friendly drop-zone verification and fail-closed civil cargo-release gate scenario matrix included | Model source, parameter/config files, plots, simulation report (`12-results-and-evidence/p3/p3_results.md`, `p3_summary.json`, `p3_octave_results.md`, `p3_matlab_simulink_status.md`) | Complete (2026-12-17; MATLAB/Simulink unexecuted and recorded) |
| P4 | Sensor/fault/health models implemented for required sensors; fault scenarios reproducible; friendly drop-zone cue/occupancy models and cargo/payload monitoring have no weapon/effector release path | Scenario catalogue (`p4_scenario_matrix.csv`), fault-injection/health logs (`p4_fault_events.jsonl`), health outputs (`p4_results.md`, `p4_summary.json`), plots, Octave numeric cross-check (`p4_octave_results.md`), 96 pytest tests | Complete (2026-12-17; 21 scenarios; MATLAB/Simulink not executed and recorded) |
| P5 | EKF/UKF/particle filter evidence with covariance/NEES/NIS/RMSE metrics; GNSS-denied and fault cases pass thresholds; Monte Carlo seeds recorded; standards profiles and safety boundary checked | Filter report (`p5_results.md`, `p5_summary.json`, `p5_scenario_matrix.csv`), six plots, gate-event JSONL, Monte Carlo CSV/JSON, Octave numeric cross-check (`p5_octave_results.md/json`), 36 pytest tests, FACE/ARINC 653/MAVLink/ROS 2/DO-178C project profiles | Complete (2026-12-17; 10 scenarios x 3 filters, 8-seed Monte Carlo; MATLAB/Simulink, ROS 2 runtime and certified toolchains not executed and recorded; PF limitation RISK-020) |
| P6 | Closed-loop GNC/FMS/transition/landing/DAA/geofence tests pass configured margins; envelope protection and abort behaviours verified | Closed-loop report (`p6_results.md`, `p6_summary.json`, `p6_scenario_matrix.csv`), four plots, event JSONL, Octave numeric cross-check (`p6_octave_results.md/json`), 33 pytest tests, safety-boundary adapter tests | Complete (2026-12-17; 13 deterministic scenarios, all checks pass, 0 geofence breaches, 51,367 steps; MATLAB/Simulink, ROS 2 runtime and certified toolchains not executed and recorded; surface-saturation/actuator-dynamics limitation RISK-022) |
| P7 | Scenario tests pass for HITL/HOTL authority, approval countdown, datalink loss, energy reserve, RTB, multi-platform civil sharing, HMI workload benchmark | Scenario results, state/event logs, HMI benchmark | Complete (2026-12-17; 14 deterministic scenarios, 28 pytest tests, 176 steps, 216 events, all checks pass; four plots, JSON/CSV/JSONL/Markdown evidence, Octave numeric cross-check, FACE/DO-178C P7 updates; scripted HMI benchmark, non-integrated external bridges and unexecuted MATLAB/Simulink/ROS 2/certified toolchains recorded as limitations RISK-021/RISK-023) |
| P8 | C/C++ components build with strict warnings; unit tests and static analysis pass; deterministic constraints and interface traceability verified | Build logs, test/coverage/static-analysis reports | Planned |
| P9 | MIL/SIL campaigns and specified Monte Carlo runs reproducible; HIL/Iron Bird procedures complete; every test has pass/fail criteria | Verification reports, evidence index, procedures/test cards | Planned |
| P10 | FMEA/FTA/safety/security review complete; ICD/flight-test cards baselined; residual risks accepted/escalated; no unresolved excluded-scope finding | Safety/security case, release checklist, baseline manifest | Planned |

## Quantitative thresholds to confirm before execution

The following thresholds are baseline acceptance targets and may be refined through change control:

- **P5 filter consistency baseline:** NEES and NIS reported per scenario/filter; EKF/UKF nominal position RMSE <= 2 m, mean NEES in the 0.5–2.0 consistency band, bounded covariance in all scenarios, injected GNSS spoof/outlier/baro/airspeed/mag faults gated, and GNSS-denied mode transitions through `DEGRADED_GNSS` with recovery to `NOMINAL`; 8-seed Monte Carlo recorded. Observed P5 baseline: EKF/UKF nominal RMSE 0.419 m / mean NEES 0.695; GNSS-denied RMSE 1.455 m / NEES 0.906; spoof RMSE 0.527 m / 22 gated; Monte Carlo EKF/UKF NEES ~0.83–0.9 and bounded errors. PF finite-sample NEES inflation (~3.6–5.2 MC mean) and IMU-bias sensitivity are documented limitations (RISK-020), not hidden.
- **P6 transition/landing:** transitions remain within configured attitude/airspeed/height-loss limits; landing abort/go-around triggers respond before configured safety boundaries. Observed P6 baseline: `transition_nominal` 59.818–60.249 m altitude, 0 aborts, HOVER->WING at 5.0 s, WING->HOVER at 40.0 s; `transition_abort` health fault at 12 s -> 336 abort-to-hover steps, max eta 0.467; `landing_nominal` vertical 0.202 m/s, horizontal 0.003 m/s, pad position error 0.019 m, confidence 0.990; occupied-pad and wind-limit cases `GO_AROUND` with 0 precision-lock steps/no touchdown; unfriendly-pad case `DIVERT` to alternate ~200 m; envelope scenario clamps 200 m/45 m/s command to 120 m/30 m/s with actual peak 124.221 m/30.009 m/s; all 13 scenarios pass. Reference-only; simplified actuator dynamics/rate limits remain RISK-022.
- **P3 cargo-release baseline:** hover cargo-release mass step stays within the configured simulated altitude-deviation bound (`< 0.25 m` in the P3 reference scenario); every non-nominal case in the friendly-zone/release-gate scenario matrix is inhibited; physical/HIL release hardware is not claimed by simulation.
- **P4 sensor/health baseline:** nominal scenario has zero invalid sensor steps, zero payload inhibit flags, and friendly-zone status for all steps; every non-nominal scenario in the 21-scenario matrix recovers to `NOMINAL` by scenario end and produces an observable health, friendly-zone, payload, actuator, or structural effect; friendly-zone mandatory cues override weighted confidence; P4 payload/health outputs contain no release command.
- **P7 HMI:** operator override/RTB/termination command within at most two actions and three seconds in benchmark scenarios. Observed P7 baseline: `hmi_benchmark_alerts` passes with `max_command_actions=2`, `max_command_elapsed_s=2.9`, display latency 120–200 ms (cap applied), all critical alerts preserved and noncritical visible alerts capped at 8; link loss at 3.5 s selects RTB to `HOME-PAD`; geofence `CONTAINMENT` priority 4 outranks weather RTB priority 6; energy emergency `EMERGENCY_LAND` priority 2 outranks RTB priority 6; expired 4 s approval countdown executes RTB at the deadline; termination latch clears only on authorised on-ground reset. Scripted benchmark only, not a human-factors trial.
- **P9 fault campaign:** all specified fault/weather categories have executed scenarios with pass/fail and seed/configuration provenance.

## Definition of done for a phase report

A phase report is accepted only if it lists: completed artefacts, commands/tests actually run, numeric results or evidence paths, unresolved limitations, safety-boundary check, and the next phase entry task.
