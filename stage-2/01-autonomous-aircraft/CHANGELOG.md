# Changelog

All notable changes to Stage 2 / Project 01 are recorded here. The project follows a phase-based baseline (P0–P10).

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
