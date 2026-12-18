# V-Model Process, Review Gates and TRL Progression

- **Baseline:** P1 (2026-12-18)
- **Purpose:** Define the industrial development lifecycle used by Project 02: requirements and architecture decomposition on the left side of the V, implementation and integration at the bottom, and verification/validation against the original requirements on the right side. The process is derived from the V-model used in safety-critical industrial and defence programmes, but this project is **not** a certified or qualified development environment.

## 1. Lifecycle stages and phase mapping

| V-model stage | Purpose | Project phases | Review gate | Principal artefacts |
| :--- | :--- | :--- | :--- | :--- |
| 1. Concept and system engineering | Operational concept, stakeholder needs, measurable requirements, preliminary architecture and plans | P0, P1, P2 | SRR (end P1), PDR (end P2) | CONOPS, SRS/SWR/SAF, traceability, architecture, ICD, risk register, DFM/DFA plan |
| 2. Simulation and digital twin (MIL/SIL) | Validate kinematics, gait, power, perception, autonomy, and payload gate before physical prototypes | P3, P4, P6, P7, P8 | CDR input/exit (P5) and simulation review | Kinematics/gait models, CAD/STL, power/thermal models, SLAM/autonomy scenarios, payload-gate state machine, simulation evidence |
| 3. Critical design and subsystem prototyping (CDR) | Freeze detailed design, build/verify subsystem prototypes, run HIL for timing and interfaces | P5, P9 (bench/HIL portion) | CDR (end P5), TRR (end P9) | Detailed CAD/drawings/BOM, C11 firmware, PCB/electronics design, host tests/coverage, HIL test cards |
| 4. Integration and field testing (TRL 4 → 7) | Integrate subsystems, run environmental/EMC/drop tests, then controlled field trials | P9, P10, P12 | TRR and field-readiness review | Test cards/procedures, environmental/EMC/drop campaign dossiers, safety case, field test plan, external evidence |
| 5. Qualification and production readiness (TRL 8 → 9) | Qualify the product, complete production documentation, supplier quality, and approvals | P10, P11, P12 (external) | PRR / qualification review | Qualification reports, pilot-production plan, inspection/acceptance procedures, regulatory/insurance approvals, configuration baseline |

## 2. Review gates

### SRR — System Requirements Review (end of P1)

Entry: P0 complete. Exit criteria:

- CONOPS covers missions, roles, operational domain, placement gate, failsafe, and exclusions.
- SYS/SWR/SAF requirements are unique, measurable, verification-method tagged, and traced.
- Every SYS requirement is linked to at least one SWR and one SAF; every SWR/SAF parent matches the matrix.
- Risk register, ADR-0001 scope boundary, ADR-0002 payload gate, acceptance criteria, and V-model definition exist.
- Boundary validator confirms no mine/explosive/pyrotechnic/weapon/effector/targeting/engagement/covert-placement function.

### PDR — Preliminary Design Review (end of P2)

Entry: SRR passed. Exit criteria:

- System, mechanical, electrical, and software architecture and ICD are complete and traced to P1.
- Gait, mission/authority, and single placement-gate state machines are defined, including failure/abort transitions.
- Kinematic concept and trade study (hexapod baseline; alternatives) accepted.
- EMC applicability matrix and preliminary DFM/DFA/manufacturing plan exist.
- Updated mass, power, and thermal budgets are credible; risks updated; no unresolved excluded-scope finding.

### CDR — Critical Design Review (end of P5)

Entry: PDR passed; P3/P4 design baselines available. Exit criteria:

- Detailed mechanical design, CAD-as-code/STL outputs, print profiles, metal drawings/specifications, BOM, and tolerance stack complete.
- Structural, kinematic, power, thermal, and payload-release analyses reported with margins.
- Real-time C11 firmware baseline builds/tests cleanly on host; scheduler, watchdog, motor control, BMS, logging, and payload gate verified; target limitations explicit.
- Electronics/PCB design intent and dual-processor partition complete; EMC/thermal design reviewed.
- DFM/DFA review and manufacturing process tree accepted; risks updated.

### TRR — Test Readiness Review (end of P9)

Entry: CDR passed; P6–P8 baselines available. Exit criteria:

- MIL/SIL/digital-twin scenarios and Monte Carlo campaigns are reproducible with seeds/provenance.
- Requirement coverage is reported; all test cards include preconditions, steps, pass/fail/abort criteria, and safety controls.
- HIL/bench, environmental, EMC, drop/impact, payload-release, endurance, and field test procedures are complete.
- Any physical/external test not executed is explicitly marked NOT_EXECUTED; no simulation result is relabelled.
- Safety/security case and release checklist (P10) are ready or explicitly scheduled.

### PRR — Production/Qualification Readiness Review (end of P12)

Entry: TRR passed and external validation executed. Exit criteria:

- External HIL, environmental, EMC, drop, payload-release, endurance, and field results exist with laboratory/partner reports.
- Pilot-production readiness: supplier qualification, first-article inspection, process capability, work instructions, acceptance test, traceability, and service plan.
- Regulatory/spectrum/insurance/end-use approvals obtained for the target market.
- Independent safety/security review and applicable standards compliance confirmed.
- **This repository does not claim PRR completion.** P12 only prepares the external campaign/action package and states that execution is blocked.

## 3. TRL planning estimates

| Phase | Internal TRL estimate | Basis |
| :--- | :--- | :--- |
| P0–P1 | TRL 1–2 | Basic principles and requirements/concept formulated |
| P2 | TRL 2–3 | Analytical/experimental proof of concept; architecture and preliminary design |
| P3–P5 | TRL 3–4 | Component/subsystem analytical and laboratory validation; CAD, gait, power, firmware host baseline |
| P6–P8 | TRL 4–5 | Integrated reference/simulation environment; payload gate and autonomy scenarios |
| P9 | TRL 5–6 | Relevant-environment test readiness; physical HIL/bench execution still external |
| P10–P12 | TRL 6–8 target with external tests | Prototype/environmental/EMC/field evidence required; TRL 8–9 cannot be claimed by planning artefacts |

TRL values are internal planning estimates, not an independent assessment. They shall be revised when external evidence exists.

## 4. Verification and validation rules

1. Each requirement has a verification method (A/I/S/T/D) and a planned evidence path.
2. Simulation evidence is labelled with the model version, seed, configuration, and limitations.
3. Test evidence is labelled with article serial, facility, instrumentation, procedure, date, operator, and result.
4. A lower-level test does not automatically satisfy a higher-level requirement; traceability and coverage are explicit.
5. Safety-critical functions (E-stop, watchdog, payload interlock, tamper safe-lock) require independent verification and, where applicable, hardware tests.
6. Changes after a gate require impact analysis, traceability update, risk review, and re-approval.

## 5. Configuration and change control

- Requirements, architecture, ICD, CAD, firmware, test cards, and evidence are version-controlled with unique IDs.
- The traceability matrix is the authoritative SYS→SWR/SAF link record; the validators enforce parent consistency.
- A change to the payload, mission, or safety boundary requires a new ADR and safety/legal review before implementation.
- Generated artefacts (STL, G-code, plots, reports) carry the source commit/configuration hash when the evidence pipeline is implemented.

## 6. Industrial manufacturing integration

P1 defines the manufacturing strategy and process tree in [industrial_manufacturing_strategy.md](../../00-program-management/manufacturing/industrial_manufacturing_strategy.md). P2 refines the DFM/DFA plan; P3 produces CAD-as-code, STL/G-code outputs, metal drawings, and the BOM; P9/P12 define inspection, first-article, environmental/EMC, and pilot-production evidence. Manufacturing readiness is reviewed at PDR, CDR, TRR, and PRR.
