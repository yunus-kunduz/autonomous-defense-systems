# Project 01 Roadmap — P0 to P10

The roadmap follows the V-model: left-side definition of CONOPS, requirements, architecture, and component design; right-side verification through unit/simulation tests, MIL/SIL/HIL, Iron Bird procedures, and flight-test readiness artefacts.

| Phase | V-model focus | Planned outputs | Exit criterion | Status |
| :--- | :--- | :--- | :--- | :--- |
| P0 | Program/toolchain | Project skeleton, toolchain probe, CI workflow, README/roadmap/risk register, ADR-0001 | Required tools probed and recorded; gaps explicit; tests pass | Complete |
| P1 | Requirements | CONOPS, SYS/SWR/SAF requirements, acceptance criteria, traceability, risk register | Requirement IDs, verification method, and initial trace links reviewed | Complete |
| P2 | Architecture | System/software architecture, AUTOSAR-like component design, ICD, flight state machine | Interfaces, modes, failure behaviour, and safety boundaries traced to requirements | Complete |
| P3 | Plant/component design | 6-DOF hybrid VTOL model, aero/propulsion/actuator model, environment, trim analyses | Equations/parameters documented; Python and MATLAB/Simulink models cross-checked where tools exist | Planned |
| P4 | Sensor/health design | Sensor models, fault injection, health monitoring, payload/cargo quality monitoring | Fault scenarios and validity rules traceable to NAV/PLT requirements | Planned |
| P5 | Estimation design | EKF/UKF/particle-filter implementations, consistency and Monte Carlo evidence | Numerical results with NEES/NIS/RMSE and graceful degradation evidence | Planned |
| P6 | GNC/FMS design | Guidance/control, transition, envelope protection, 4D trajectory, landing, DAA, geofence | Closed-loop simulations and robustness/envelope verification | Planned |
| P7 | Mission/autonomy design | Phase/task manager, HMI concept, authority/HITL/HOTL, failsafe and datalink-loss logic | Scenario tests for authority, datalink loss, energy reserve, RTB, landing decision | Planned |
| P8 | Implementation | Embedded C/C++ components, HAL, deterministic scheduler, AUTOSAR-like artefacts, static analysis | Buildable/testable software baseline with requirement traceability | Planned |
| P9 | Integration/verification | MIL/SIL harness, Monte Carlo campaigns, HIL plan, Iron Bird procedures, test cards | Reproducible test reports, coverage, and simulation/bench evidence index | Planned |
| P10 | Validation/release | FMEA/FTA, safety/security case, regulatory-readiness notes, ICD/test-card baseline, release package | V&V evidence complete for baseline; residual risks accepted or escalated | Planned |

## Current baseline

- **P0 complete:** skeleton, toolchain probe and report, CI workflow, Makefile.
- **P1 complete:** CONOPS, 39 system requirements, software/safety requirements, acceptance criteria, risk register, ADR-0001, traceability CSV.
- **P2 complete:** system/software architecture, AUTOSAR-like design, ICD, flight/authority state machines.
- **Next:** P3 hybrid VTOL flight dynamics and environment model; first action is to close the scientific-Python/MATLAB tool gap or record a waiver.

## Phase reporting rule

Each phase report shall state completed artefacts, commands/tests actually executed, numeric results or evidence paths, unresolved limitations, and the next phase's entry task.
