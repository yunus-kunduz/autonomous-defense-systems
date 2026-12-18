# Changelog — Stage 2 / Project 02

All notable changes to the biomimetic marker robot baseline are recorded here. The project follows a phase-gated V-model; each phase adds a reviewable artefact set.

## [P0/P1] — 2026-12-18

### Added — P0 programme baseline

- Project skeleton with phase directories `00`–`14` and a `Makefile` entry point.
- `11-configuration-and-toolchain/scripts/check_toolchain.py`: dependency-free capability probe covering runtime, build, analysis, embedded, mechanical CAD, additive manufacturing, electronics, middleware, simulation, model-based, and verification tools plus Python packages. Missing optional tools are recorded honestly.
- Toolchain verification report (Markdown + JSON) generation and toolchain tests.
- `.github/workflows/stage-2-02-ci.yml`: Python 3.10/3.11/3.12 toolchain probe, validators, and test suite.
- [Roadmap](00-program-management/roadmap/roadmap.md) P0–P12 with V-model gates, TRL planning estimates, and exit criteria.
- [Risk register](00-program-management/risk-register/risk_register.md) with 24 open risks (locomotion, mass, payload, energy, EMC, localization, security, manufacturing, verification, regulatory, human factors, supply chain).
- [ADR-0001](00-program-management/decisions/ADR-0001-product-scope-and-safety-boundary.md): civil/industrial marker robot scope and safety boundary; excludes mines, explosives, pyrotechnics, hidden injury-causing debris, weapons, effectors, targeting, engagement, covert placement, and a second release path.

### Added — P1 requirements baseline

- [CONOPS](01-requirements/conops/conops.md): five operational scenarios, operational domain, roles and authority (HITL/HOTL), normal mission flow, placement/failsafe concept, external interfaces, assumptions and limitations.
- [System requirements](01-requirements/system-requirements/system_requirements.md): 36 requirements in 8 categories (MEC, PWR, AVN, AUT, COM, ENV, PAY, OPS) with verification methods.
- [Software requirements](01-requirements/software-requirements/software_requirements.md): 33 requirements with parent SYS links and verification methods.
- [Safety requirements](01-requirements/safety-requirements/safety_requirements.md): 23 requirements with parent SYS links and verification methods.
- [Traceability matrix](00-program-management/traceability/traceability_matrix.csv): 36 SYS rows, 79 SYS→SWR links, 55 SYS→SAF links; every SYS linked to at least one SWR and one SAF.
- [Acceptance criteria](01-requirements/acceptance-criteria/acceptance_criteria.md): verification levels, phase-gate criteria P0–P12, and quantitative baseline thresholds.
- [V-model gates](01-requirements/v-model/v_model_gates.md): SRR/PDR/CDR/TRR/PRR definitions and TRL progression.
- [ADR-0002](00-program-management/decisions/ADR-0002-visible-recoverable-marker-payload.md): visible recoverable marker payload, non-pyrotechnic mechanism, single fail-closed placement gate, physical interlock, one-marker-per-release latch-out, recovery, and no covert operation.
- [Industrial manufacturing and 3D-printing strategy](00-program-management/manufacturing/industrial_manufacturing_strategy.md): process tree, material/process matrix, metal manufacturing (7075-T6 CNC, turning, sheet, DMLS/SLM, CFRP), polymer/additive rules, print-profile plan, CAD-as-code/STL plan for P3, electronics, assembly/calibration/acceptance, quality/traceability, and scale-up limitations.
- Validators: `validate_traceability.py` (ID/parent consistency, orphan detection, verification codes) and `validate_baseline.py` (required documents/directories, boundary phrases, forbidden identifier tokens, requirement counts, phase rows).
- Tests: 14 tests across toolchain, traceability, and baseline/boundary validation.

### Verification executed

- Toolchain probe: required tools PASS; optional gaps recorded.
- Traceability validator: PASS.
- Baseline/boundary validator: PASS.
- `pytest`: 14 tests passed.

### Not executed

No CAD/STL generation, structural or kinematic simulation, C firmware build, robotics simulation, HIL, environmental, EMC, drop, payload-release, endurance, or field test. These are planned for P2–P12 and external partners. No certification, qualification, or production-readiness claim is made.
