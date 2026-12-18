# Changelog — Stage 2 / Project 02

All notable changes to the biomimetic marker robot baseline are recorded here. The project follows a phase-gated V-model; each phase adds a reviewable artefact set.

## [P2] — 2026-12-18

### Added — P2 architecture and PDR baseline

- [ADR-0003](00-program-management/decisions/ADR-0003-architecture-baseline-and-safety-partition.md): architecture baseline and safety partition — hexapod 6×3 DOF (weighted 4.10 vs quadruped 3.35 vs wheel-leg 2.80), normally-closed latch + low-power electromagnetic payload actuator (4.30 vs 4.15 motor/leadscrew), dual processor STM32H7 + Jetson Orin Nano/i.MX8 (4.30), MCU owns actuators/payload gate, SoC advisory only, latch rail hardware AND of physical arm switch and MCU `LATCH_ENABLE`.
- [System architecture](02-architecture/system-architecture/system_architecture.md): system context, hardware/software decomposition (36 components: 26 hardware, 10 software), runtime partition, operating modes, safety layers, failure behaviour matrix, requirement allocation.
- [Mechanical architecture](02-architecture/mechanical-architecture/mechanical_architecture.md): 300 × 250 × 180 mm envelope, 6 legs/18 DOF, L2 110 mm / L3 145 mm, 155 mm stance radius, 100 mm stroke, 0.6 s gait period, tripod groups, materials (7075-T6, CFRP, PA-CF/PETG/ASA/TPU), sealing concept, payload cassette (6–12 cells, nominal 8 × 56.25 g), visible ≥200 mm markers with retro-reflective band, blunt geometry and bounded spring energy ≤0.05 J.
- [Kinematic concept and trade study](02-architecture/trade-studies/kinematic_trade_study.md): geometry and workspace checks (neutral 73.4%, far-stroke 90.3%, near 58.2%, toe lift 47.1% of Lmax), static support triangle inradius 77.5 mm − 20 mm CoM offset = 57.5 mm ≥ 30 mm margin, nominal speed 0.333 m/s at T=0.6 s, actuator/processor trade matrices.
- [Electrical and avionics architecture](02-architecture/electrical-architecture/electrical_avionics_architecture.md): 6S1P 3.0 Ah 66.6 Wh pack, BMS 15 A continuous/30 A peak, power tree, motor contactor/E-stop, latch-rail AND gate, computing partition, EMC/grounding controls, thermal paths and +55 °C issue.
- [Software architecture](02-architecture/software-architecture/software_architecture.md): MCU FreeRTOS task partition (200 Hz control, 50 Hz IPC, 10 Hz heartbeat), SoC advisory pipeline, typed/versioned CRC-32 IPC, safety/security controls, boot/self-test/service reset, state-machine conformance, verification approach.
- [ICD](02-architecture/icd/icd.md) and [33-signal machine-readable table](02-architecture/icd/icd_signals.csv): mechanical, power, data, payload/interlock, and operator interfaces with ranges, rates, latencies, timeouts, and fail-safe defaults; `LATCH_PULSE` single-source rule and `LATCH_ENABLE`/`VLATCH_RAIL` interlocks.
- [State machines](02-architecture/state-machines/state-machines.md) and [JSON](02-architecture/state-machines/state_machines.json): `SM-PG-001` single placement gate (8 states, 13 transitions, 3 globals, 11 release interlocks; linear release chain only; global arm-safe removes rail power; tamper → `FAULT_LOCKED`; max pulse 1.0 s; confirm timeout 2.0 s), `SM-MA-001` mission/authority (15/34/2; HITL two-step + default-deny 30 s countdown, HOTL allowlist requiring all interlocks; no latch authority), `SM-GAIT-001` gait (12/19/2; six legs, tripod A/B partition, ≥3 stance, min 30 mm static margin, 200 Hz, 2 s recovery timeout).
- [EMC applicability matrix](02-architecture/emc/emc_applicability_matrix.md) and [CSV](02-architecture/emc/emc_applicability_matrix.csv): 13 MIL-STD-461-style methods (CE102/106/107, CS101/103/114/115/116, RE101/102, RS101/103/105), tailoring rationale, platform impact, design controls, planned verification; all applicable methods `PLANNED_NOT_EXECUTED`, RS105 tailored out, **no compliance claim**.
- [Preliminary DFM/DFA plan](02-architecture/dfm-dfa/dfm_dfa_plan.md): manufacturing process tree, metal (7075-T6 CNC/turning, CFRP, sheet, finishes), polymer/additive rules (PA-CF/PETG/ASA/TPU, orientation, layers, infill, coupons), electronics/harness, DFA rules, assembly/calibration/acceptance/quality/traceability, and P3 CAD-as-code/STL/print-profile/metal-drawing deliverables.
- [Preliminary budgets](02-architecture/budgets/preliminary_budgets.md) and [JSON](02-architecture/budgets/preliminary_budgets.json): mass 2.00 kg total / 1.55 kg dry / 0.45 kg payload (22.5%); 66.6 Wh pack, 80% usable DoD, 20% reserve, 42.624 Wh mission → eco 27.0 W/94.7 min, nominal 41.9 W/61.0 min, high 55.9 W/45.8 min; 72 h standby 0.12 W/8.64 Wh; sensor-node ER14505-class 30-day budget 0.36 Wh of 6.048 Wh usable; peak motor 216 W → ~10.6 A total < 30 A BMS peak; thermal area 0.22 m², h 14.5 W/m²K, R 0.313 K/W, rise 8.5/13.1/17.5 K; hot-ambient conflict flagged as OA-01/RISK-025.
- [Architecture traceability](02-architecture/traceability/architecture_traceability.md) and [36-component CSV](02-architecture/traceability/component_traceability.csv): all 36 SYS, 33 SWR, and 23 SAF allocated; 0 orphan requirements; SWR/SAF allocations consistent with P1 parent links.
- [PDR checklist](02-architecture/pdr/pdr_checklist.md): 14 deliverable checks PASS with self-assessment caveat; 8 safety-boundary checks; open actions OA-01 (thermal/requirement overlap), OA-02 (mass confirmation), OA-03 (3D kinematics/CAD/FEA/gait), OA-04 (external verification campaign).
- [Risk register](00-program-management/risk-register/risk_register.md) expanded from 24 to 28 risks (RISK-025 hot-ambient thermal, RISK-026 aggressive mass allocation, RISK-027 kinematic workspace/gait not simulated, RISK-028 dual-processor IPC/timing and module selection) with P2 review record and updated statuses.
- Validator: `11-configuration-and-toolchain/scripts/validate_architecture.py` (stdlib-only) checking P2 docs/sections, placement-gate linear release chain and all 11 interlocks, mission handoff guard, gait stance/tripod invariants, component traceability and P1 parent consistency, ICD endpoints/timeouts/`LATCH_PULSE`, EMC methods/statuses/no-compliance statement, budget recomputation (mass, payload fraction, kinematics, endurance/reserve, standby, sensor-node, peak current, thermal), DFM/PDR content, and forbidden backticked identifiers in P2 markdown.
- Tests: 12 new tests (`test_architecture.py`) covering clean validation and negative cases (second release path, missing interlock, pulse limits/arm-switch global, mission handoff guard, gait stance/tripod, alternate latch actuator, EMC compliance claim/missing method, budget violations, uncovered SAF, forbidden identifier); total suite 26 tests. `test_baseline.py` updated intentionally for 28 risks and P0–P2 complete.
- Roadmap, acceptance criteria, Makefile `validate`, CI workflow (`stage-2-02-ci.yml`), `02-architecture/README.md`, project README, and Stage 2 README updated for P2; P2 evidence summary added.

### Verification executed (P2)

- `validate_architecture.py`: PASS.
- `validate_traceability.py`: PASS.
- `validate_baseline.py`: PASS.
- `pytest`: 26 passed (14 P0/P1 + 12 P2).
- `ruff` and `mypy --strict`: PASS.

### Not executed (P2)

No CAD/STL, FEA, 3D gait/knee/actuator simulation, firmware build, target/HIL, bench, environmental chamber, EMC chamber, drop, payload-release, endurance, or field test was executed. P2 is architecture, hand calculations, and inspection only. No certification, MIL-STD compliance, or production-readiness claim is made. Open actions OA-01…OA-04 carry into P3/P4.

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
