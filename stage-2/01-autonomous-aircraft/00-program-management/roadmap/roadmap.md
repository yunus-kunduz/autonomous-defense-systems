# Project 01 Roadmap — P0 to P10

The roadmap follows the V-model: left-side definition of CONOPS, requirements, architecture, and component design; right-side verification through unit/simulation tests, MIL/SIL/HIL, Iron Bird procedures, and flight-test readiness artefacts.

| Phase | V-model focus | Planned outputs | Exit criterion | Status |
| :--- | :--- | :--- | :--- | :--- |
| P0 | Program/toolchain | Project skeleton, toolchain probe, CI workflow, README/roadmap/risk register, ADR-0001 | Required tools probed and recorded; gaps explicit; tests pass | Complete |
| P1 | Requirements | CONOPS, SYS/SWR/SAF requirements, acceptance criteria, traceability, risk register | Requirement IDs, verification method, and initial trace links reviewed | Complete |
| P2 | Architecture | System/software architecture, AUTOSAR-like component design, ICD, flight state machine | Interfaces, modes, failure behaviour, and safety boundaries traced to requirements | Complete |
| P3 | Plant/component design | 6-DOF hybrid VTOL model, aero/propulsion/actuator model, environment, trim analyses, friendly drop-zone/cargo-release gate and hover-release simulation | Equations/parameters documented; Python 6-DOF reference and Octave/MATLAB-compatible `.m` numeric results cross-checked; MATLAB/Simulink unexecuted with gap explicitly recorded | Complete — 2026-12-17 (MATLAB/Simulink limitation recorded) |
| P4 | Sensor/health design | Sensor models, fault injection, health monitoring, payload/cargo quality monitoring and friendly-zone sensor cues | Fault scenarios and validity rules traceable to NAV/PLT requirements | Planned |
| P5 | Estimation design | EKF/UKF/particle-filter implementations, consistency and Monte Carlo evidence | Numerical results with NEES/NIS/RMSE and graceful degradation evidence | Planned |
| P6 | GNC/FMS design | Guidance/control, transition, envelope protection, 4D trajectory, landing, DAA, geofence | Closed-loop simulations and robustness/envelope verification | Planned |
| P7 | Mission/autonomy design | Phase/task manager, HMI concept, authority/HITL/HOTL, failsafe and datalink-loss logic | Scenario tests for authority, datalink loss, energy reserve, RTB, landing decision | Planned |
| P8 | Implementation | Embedded C/C++ components, HAL, deterministic scheduler, AUTOSAR-like artefacts, static analysis | Buildable/testable software baseline with requirement traceability | Planned |
| P9 | Integration/verification | MIL/SIL harness, Monte Carlo campaigns, HIL plan, Iron Bird procedures, test cards | Reproducible test reports, coverage, and simulation/bench evidence index | Planned |
| P10 | Validation/release | FMEA/FTA, safety/security case, regulatory-readiness notes, ICD/test-card baseline, release package | V&V evidence complete for baseline; residual risks accepted or escalated | Planned |

## Current baseline

- **P0 complete:** skeleton, toolchain probe and report, CI workflow, Makefile.
- **P1 complete (amended 2026-12-17):** CONOPS, **43** system requirements, **31** software requirements, **22** safety requirements, acceptance criteria, risk register (18 risks), ADR-0001 + ADR-0002, traceability CSV with friendly drop-zone/civil relief cargo release.
- **P2 complete:** system/software architecture, AUTOSAR-like design, ICD with `IF-CARGO`, flight/authority/failsafe and cargo-release state machines.
- **P3 complete (reference baseline, 2026-12-17):** nonlinear 6-DOF Python plant/controller/environment, trim analyses, hover/transition/cargo-release simulations, 30-case friendly-zone/release-gate scenario matrix, plots, JSON/Markdown evidence, MATLAB-compatible `.m` numeric scripts executed in GNU Octave 8.4.0, and an unexecuted MATLAB/Simulink model builder/runner with status log. MATLAB/Simulink remains unavailable; no Simulink execution is claimed.
- **Next:** P4 sensor models, fault injection, health monitoring, and friendly-zone sensor cue models; first action is to derive sensor/fault requirements from the `IF-CARGO`/friendly-zone and existing `IF-SENS`/`IF-NAV` interfaces and add reproducible P4 tests.

## Phase reporting rule

Each phase report shall state completed artefacts, commands/tests actually executed, numeric results or evidence paths, unresolved limitations, and the next phase's entry task.
