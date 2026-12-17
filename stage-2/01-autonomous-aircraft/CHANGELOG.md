# Changelog

All notable changes to Stage 2 / Project 01 are recorded here. The project follows a phase-based baseline (P0–P10).

## [Unreleased] — P4 sensors, fault injection, and health monitoring — 2026-12-17

### Added

- P4 Python package `sensor_health` (`04-environment-and-sensors`, distribution `hybrid-vtol-p4 0.1.0`): deterministic seeded sensor models (IMU, GNSS/RTK, barometer, pitot, magnetometer, camera/fiducial, LiDAR, weather/obstacle radar, ADS-B/Remote ID, civil payload), 19 `FaultKind` transformations, and geodetic helpers.
- Acquisition validation: sample-and-hold freshness/timeout, stale/future timestamp checks, name/range/rate checks, freeze detection, GNSS position-jump plausibility, magnetometer norm/interference, ADS-B duplicate track, and camera `frame_counter` validation.
- Health monitoring: immediate critical/degraded classification, fault latching, 3-sample recovery debounce, degraded-mode reporting, and event logging.
- Friendly drop-zone sensor verifier (`dropzone.py`): mandatory site ID, RTK `FIXED`/radius, marker quality, LiDAR occupancy clear, operator confirmation, and weighted confidence; fail-closed with no release command.
- Civil payload monitor (`payload.py`): lock/actuator/safe-arm/mass/CG/quality monitoring; emits `warnings` and `release_inhibit_flags` only.
- Actuator and structural monitoring (`actuation.py`): first-order actuator model with jam/saturation/slow/bias/feedback-mismatch faults; overcurrent, saturation, tracking fault, and vibration warning/critical detection.
- 21-scenario deterministic test catalogue (`scenario.py`) and 96 pytest tests under `04-environment-and-sensors/tests/`.
- Evidence script `04-environment-and-sensors/scripts/run_p4_analysis.py` and artefacts under `12-results-and-evidence/p4/`: results report, summary JSON, scenario CSV, fault-event JSONL, five plots, and GNU Octave cross-check report.
- MATLAB-compatible `.m` numeric cross-check `04-environment-and-sensors/matlab/run_p4_octave.m` executed with GNU Octave 8.4.0.
- Risk register RISK-019 (slow IMU bias/drift deferred to P5/P9 estimation/redundancy) and P4 status updates on related risks; acceptance criteria P4 gate marked complete.

### Verification

- P4 tests: **96 passed**; Ruff format/check and strict mypy clean for P4 source, tests, and evidence script.
- Scenario matrix: **21 scenarios**, **10,521 steps** at `dt = 0.02 s` (50 Hz), **235** logged events; all 21 scenarios end `NOMINAL`; nominal friendly 501/501 steps, min confidence 0.9727, zero payload flags.
- Representative results: IMU dropout 73 invalid steps / recovered 4.54 s; GNSS spoof 100 invalid steps / friendly 401/501 / min conf 0.7268; GNSS RTK degraded friendly 401/501 with health `NOMINAL`; baro/pitot stuck 113 invalid steps / `CRITICAL`; camera low light health `NOMINAL` but friendly 301/501; LiDAR occupied/dropout friendly 333/501 with min conf 0.8821 (mandatory occupancy cue); operator absent/wrong site friendly 0/501; cargo lock/actuator/overcurrent/structural `CRITICAL` and mass/CG/quality `DEGRADED` with correct inhibit/fault flags and recovery.
- GNU Octave 8.4.0 numeric `.m` execution: freshness/freeze and recovery 4.54 s match Python; spoof distance `84.023806 m > 20 m`; actuator jam `7.2000 A`; nominal friendly confidence `0.983051`; operator-absent `0.883051` and LiDAR-occupied `0.889881` both `friendly = 0` (mandatory cues override confidence).
- MATLAB/Simulink: not installed/licensed; P4 has no Simulink model and **no MATLAB/Simulink execution is claimed** (P3 Simulink gap remains RISK-009).
- P4 boundary: health/inhibit flags only; no cargo-release command API and no weapon/effector/targeting path.

## [Unreleased] — P3 + civil relief cargo release — 2026-12-17

### Added

- Civil relief cargo-release capability under ADR-0002: verified friendly drop zone, authenticated HITL two-step approval, fail-closed release interlocks, physical safe/arm, post-release mass/CG handling, and no weapon/effector path.
- Requirements: revised `SYS-PLT-004` and `SWR-PLT-002`; added `SYS-PLT-006`–`009`, `SWR-PLT-003`–`006`, `SAF-019`–`022`; traceability now 43 SYS / 31 SWR / 22 SAF.
- CONOPS relief cargo-drop scenario (`OPS-SCN-05`) and friendly drop-zone operational domain.
- Architecture updates: `DROPZONE`/`CARGO` components, `IF-CARGO` ICD, `CARGO_RELEASE` flight phase, cargo-release state machine, risk register RISK-015–018.
- P3 Python reference package `03-flight-dynamics-and-aerodynamics/src/hybrid_vtol/`: 6-DOF plant, blended aero, atmosphere/wind, trim, simulation, friendly drop-zone verifier and cargo-release state machine.
- P3 tests (`03-flight-dynamics-and-aerodynamics/tests`) and evidence script `scripts/run_p3_analysis.py`.
- MATLAB-compatible `.m` scripts under `03-flight-dynamics-and-aerodynamics/matlab/` executed in GNU Octave 8.4.0.
- Unexecuted MATLAB/Simulink model builder/runner (`build_hybrid_vtol_simulink.m`, `run_hybrid_vtol_simulink.m`) with explicit [toolchain status](12-results-and-evidence/p3/p3_matlab_simulink_status.md).
- P3 evidence: [results](12-results-and-evidence/p3/p3_results.md), JSON summary, CSV matrix, four plots, Octave cross-check.

### Verification

- Python P3 tests: **66 passed**.
- P3 reference results: hover release 10 kg at t = 10 s -> peak altitude deviation 0.1083 m, final offset 0.000025 m; transition final speed 22.000 m/s at 60.000 m; 30-case release-gate matrix with 0 non-nominal allowed.
- GNU Octave 8.4.0 numeric `.m` execution: trim values agree to displayed precision; release peak deviation 0.108330 m vs Python 0.108313 m.
- MATLAB/Simulink: not installed/licensed; `matlab` command not found; **no Simulink execution claimed**.
- Traceability and architecture-boundary validators pass; Ruff/strict mypy clean for P3 package/tests/scripts.

## [Unreleased] — P0–P2 baseline — 2026-12-16

### Added

- Stage 2 / Project 01 skeleton under `stage-2/01-autonomous-aircraft/` with area READMEs for P0–P10.
- Dependency-free toolchain capability probe (`check_toolchain.py`) with Markdown/JSON report and tests.
- Stage 2 CI workflow (`.github/workflows/stage-2-ci.yml`) and project `Makefile`.
- Product scope and safety boundary ADR (ADR-0001), roadmap, risk register, and traceability CSV/README.
- CONOPS, 39 system requirements (`SYS-*`), 27 software requirements (`SWR-*`), 18 safety requirements (`SAF-*`), and acceptance criteria.
- System architecture, software architecture, AUTOSAR-like component design, Interface Control Document (ICD), and flight/authority/failsafe state machines.
- Traceability and architecture-boundary validators with tests, plus P0–P2 evidence summary.

### Verification

- `make check` in `stage-2/01-autonomous-aircraft/`: lint, strict mypy, traceability/architecture validators, and 3 pytest tests pass.
- Toolchain probe: required tools PASS; MATLAB/Simulink, scientific Python stack, CMake, Ninja, and Octave are recorded as missing/optional limitations.

### Scope note

- Unarmed civil/industrial hybrid VTOL baseline only. No weapon/effector, SMS target-data, LAR/fire-envelope, targeting, combat MUM-T, or firing/activation interface exists.
- No simulation, hardware, HIL, Iron Bird, or flight-test execution is claimed in this baseline.
