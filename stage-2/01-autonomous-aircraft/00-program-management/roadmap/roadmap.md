# Project 01 Roadmap — P0 to P10

The roadmap follows the V-model: left-side definition of CONOPS, requirements, architecture, and component design; right-side verification through unit/simulation tests, MIL/SIL/HIL, Iron Bird procedures, and flight-test readiness artefacts.

| Phase | V-model focus | Planned outputs | Exit criterion | Status |
| :--- | :--- | :--- | :--- | :--- |
| P0 | Program/toolchain | Project skeleton, toolchain probe, CI workflow, README/roadmap/risk register, ADR-0001 | Required tools probed and recorded; gaps explicit; tests pass | Complete |
| P1 | Requirements | CONOPS, SYS/SWR/SAF requirements, acceptance criteria, traceability, risk register | Requirement IDs, verification method, and initial trace links reviewed | Complete |
| P2 | Architecture | System/software architecture, FACE/IMA component and partition design, ICD, flight state machine | Interfaces, modes, failure behaviour, and safety boundaries traced to requirements | Complete |
| P3 | Plant/component design | 6-DOF hybrid VTOL model, aero/propulsion/actuator model, environment, trim analyses, friendly drop-zone/cargo-release gate and hover-release simulation | Equations/parameters documented; Python 6-DOF reference and Octave/MATLAB-compatible `.m` numeric results cross-checked; MATLAB/Simulink unexecuted with gap explicitly recorded | Complete — 2026-12-17 (MATLAB/Simulink limitation recorded) |
| P4 | Sensor/health design | Sensor models, fault injection, health monitoring, payload/cargo quality monitoring, friendly-zone sensor cues, actuator/structural fault models | Fault scenarios and validity rules traceable to NAV/PLT requirements | Complete — 2026-12-17 (21 scenarios, 96 tests, Octave numeric cross-check; MATLAB/Simulink limitation recorded) |
| P5 | Estimation design | EKF/UKF/particle-filter implementations, consistency and Monte Carlo evidence, FACE/IMA/MAVLink/ROS 2/DO-178C project profiles | Numerical results with NEES/NIS/RMSE and graceful degradation evidence | Complete — 2026-12-17 (10 scenarios x 3 filters, 8-seed Monte Carlo, 36 tests, Octave cross-check; native MATLAB/Simulink, ROS 2 and certified toolchains limitation recorded) |
| P6 | GNC/FMS design | Guidance/control, transition, envelope protection, 4D trajectory, landing, DAA, geofence | Closed-loop simulations and robustness/envelope verification | Planned |
| P7 | Mission/autonomy design | Phase/task manager, HMI concept, authority/HITL/HOTL, failsafe and datalink-loss logic | Scenario tests for authority, datalink loss, energy reserve, RTB, landing decision | Planned |
| P8 | Implementation | Embedded C/C++ components, HAL, deterministic scheduler, FACE/IMA and DO-178C-aligned artefacts, static analysis | Buildable/testable software baseline with requirement traceability | Planned |
| P9 | Integration/verification | MIL/SIL harness, Monte Carlo campaigns, HIL plan, Iron Bird procedures, test cards | Reproducible test reports, coverage, and simulation/bench evidence index | Planned |
| P10 | Validation/release | FMEA/FTA, safety/security case, regulatory-readiness notes, ICD/test-card baseline, release package | V&V evidence complete for baseline; residual risks accepted or escalated | Planned |

## Current baseline

- **P0 complete:** skeleton, toolchain probe and report, CI workflow, Makefile.
- **P1 complete (amended 2026-12-17):** CONOPS, **43** system requirements, **31** software requirements, **22** safety requirements, acceptance criteria, risk register (18 risks at P1; 19 after P4; 21 after P5), ADR-0001 + ADR-0002, traceability CSV with friendly drop-zone/civil relief cargo release.
- **P2 complete:** system/software architecture, FACE/IMA design, ICD with `IF-CARGO`, flight/authority/failsafe and cargo-release state machines.
- **P3 complete (reference baseline, 2026-12-17):** nonlinear 6-DOF Python plant/controller/environment, trim analyses, hover/transition/cargo-release simulations, 30-case friendly-zone/release-gate scenario matrix, plots, JSON/Markdown evidence, MATLAB-compatible `.m` numeric scripts executed in GNU Octave 8.4.0, and an unexecuted MATLAB/Simulink model builder/runner with status log. MATLAB/Simulink remains unavailable; no Simulink execution is claimed.
- **P4 complete (reference baseline, 2026-12-17):** `sensor_health` package with 10 deterministic seeded sensor models, 19 fault kinds, acquisition validation, health aggregation/debounced recovery, friendly-zone cue/occupancy verification, civil payload/cargo monitoring, actuator and structural fault models; 21-scenario/10,521-step matrix, 96 tests, 235 logged events, plots, JSON/CSV/JSONL/Markdown evidence, and MATLAB-compatible `.m` numeric cross-check executed in GNU Octave 8.4.0. P4 emits health/inhibit flags only and has no release command. MATLAB/Simulink remains unavailable; no Simulink execution is claimed.
- **P5 complete (reference baseline, 2026-12-17):** `estimation_fusion` package with 8-state EKF (Joseph), UKF, particle filter, GNSS/baro/airspeed/magnetometer models, innovation gating and mode/confidence logic; 10 scenarios x 3 filters and 8-seed Monte Carlo; P4 read-only health/drop-zone consumption; ARINC 653 project-profile timing model; FACE UoP register, DO-178C evidence matrix, MAVLink v2 dialect codec, ROS 2 `.msg`/read-only bridge skeleton; 36 tests; six evidence plots and JSON/CSV/JSONL/Markdown; MATLAB-compatible `.m` cross-check executed in GNU Octave 8.4.0. PF finite-sample NEES/IMU-bias sensitivity recorded as RISK-020. Native MATLAB/Simulink, ROS 2 runtime, and certified ARINC 653/DO-178C toolchains remain unexecuted; no certification/HIL/flight claim.
- **Next:** P6 guidance, navigation, control, and flight management design (closed-loop GNC/FMS/transition/landing/envelope protection). First action is to consume P5 `nav.*` state/covariance/confidence/mode and P4 health/drop-zone status as read-only inputs, preserving the single FCC-local ADR-0002 cargo-release gate and excluded-scope boundary.

## Phase reporting rule

Each phase report shall state completed artefacts, commands/tests actually executed, numeric results or evidence paths, unresolved limitations, and the next phase's entry task.
