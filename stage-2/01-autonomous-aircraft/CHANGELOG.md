# Changelog

All notable changes to Stage 2 / Project 01 are recorded here. The project follows a phase-based baseline (P0–P10).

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
