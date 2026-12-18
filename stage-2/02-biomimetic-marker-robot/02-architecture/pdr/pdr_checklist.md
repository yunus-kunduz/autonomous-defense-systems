# PDR Checklist — Preliminary Design Review (End of P2)

- **Baseline:** P2 (2026-12-18)
- **Review gate:** PDR per [v_model_gates.md](../../01-requirements/v-model/v_model_gates.md) and [acceptance_criteria.md](../../01-requirements/acceptance-criteria/acceptance_criteria.md)
- **Result:** **PASS — P2 architecture baseline accepted for entry to P3**, with open actions OA-01…OA-04 tracked. This is a self-assessed documentary/analytical gate, not an independent audit, and includes no bench, environmental, EMC, HIL, or field evidence.

## 1. Entry criteria

| # | Criterion | Evidence | Result |
| :--- | :--- | :--- | :--- |
| E1 | P0 complete | Roadmap P0 Complete; toolchain report; CI workflow | PASS |
| E2 | P1 (SRR) complete | 36 SYS / 33 SWR / 23 SAF; traceability validator PASS; ADR-0001/ADR-0002; 14 P0/P1 tests | PASS |
| E3 | P1 requirements baseline under configuration control | `00-program-management/traceability/traceability_matrix.csv`, `CHANGELOG.md` | PASS |

## 2. P2 deliverables

| # | PDR exit criterion | Artefact(s) | Result |
| :--- | :--- | :--- | :--- |
| D1 | System architecture defines context, decomposition, runtime partition, operating modes, safety layers, failure behaviour, and requirement allocation | [system_architecture.md](../system-architecture/system_architecture.md), [ADR-0003](../../00-program-management/decisions/ADR-0003-architecture-baseline-and-safety-partition.md), [architecture_traceability.md](../traceability/architecture_traceability.md) | PASS |
| D2 | Mechanical architecture and kinematic concept defined with dimensions, workspace check, static stability, materials, payload cassette, markers, and sealing | [mechanical_architecture.md](../mechanical-architecture/mechanical_architecture.md), [kinematic_trade_study.md](../trade-studies/kinematic_trade_study.md) | PASS |
| D3 | Trade studies select kinematic baseline (hexapod), payload actuator (normally-closed latch + electromagnetic actuator), and processor partition (MCU + SoC) | [kinematic_trade_study.md](../trade-studies/kinematic_trade_study.md), ADR-0003 | PASS |
| D4 | Electrical/avionics architecture covers power tree, BMS, motor contactor/E-stop, latch rail AND gate, processor partition, safety circuits, EMC design controls, thermal paths | [electrical_avionics_architecture.md](../electrical-architecture/electrical_avionics_architecture.md) | PASS |
| D5 | Software architecture covers processor/task partition, component responsibilities, data/control flows, safety/security controls, boot/config/service, state-machine conformance, verification approach | [software_architecture.md](../software-architecture/software_architecture.md) | PASS |
| D6 | ICD controls 33 signals/interfaces across mechanical, power, data, payload/interlock, and operator interfaces, with ranges, rates, timeouts, and fail-safe defaults | [icd.md](../icd/icd.md), [icd_signals.csv](../icd/icd_signals.csv) | PASS |
| D7 | State machines define gait, mission/authority, and the single placement gate, including guards, global/failure transitions, invariants, HITL/HOTL authority, and no second release path | [state-machines.md](../state-machines/state-machines.md), [state_machines.json](../state-machines/state_machines.json) | PASS |
| D8 | EMC applicability matrix covers 13 MIL-STD-461-style methods with tailoring, design controls, planned verification, and honest status (no compliance claim) | [emc_applicability_matrix.md](../emc/emc_applicability_matrix.md), [emc_applicability_matrix.csv](../emc/emc_applicability_matrix.csv) | PASS |
| D9 | Preliminary DFM/DFA plan defines process tree, part families, metal/plastic/electronics rules, print-profile deliverables, assembly/calibration/quality, and P3 outputs | [dfm_dfa_plan.md](../dfm-dfa/dfm_dfa_plan.md), [industrial_manufacturing_strategy.md](../../00-program-management/manufacturing/industrial_manufacturing_strategy.md) | PASS |
| D10 | Updated mass, power/energy, standby, sensor-node, and thermal budgets reported with assumptions and findings | [preliminary_budgets.md](../budgets/preliminary_budgets.md), [preliminary_budgets.json](../budgets/preliminary_budgets.json) | PASS (preliminary allocation; OA-01/OA-02 open) |
| D11 | Risk register updated for P2 with new risks, mitigations, owners, and P2 review record | [risk_register.md](../../00-program-management/risk-register/risk_register.md) | PASS |
| D12 | Every component allocated to P1 requirements; all SYS/SWR/SAF covered; interface endpoints and state-machine guards reference defined items | [component_traceability.csv](../traceability/component_traceability.csv), architecture validator | PASS |
| D13 | Safety boundary audit clean; no forbidden identifier tokens in P2 docs or machine-readable data; exclusion statements remain present | `validate_baseline.py`, `validate_architecture.py`, CI boundary audit | PASS |
| D14 | Machine-readable P2 data parses and passes schema/invariant checks (state machines, traceability, ICD, EMC, budgets) | `validate_architecture.py` output and tests | PASS |

## 3. P2 safety boundary checks

- [x] No mine, explosive, incendiary, pyrotechnic, hidden/injury-causing debris, weapon, effector, targeting/engagement, covert-placement, destructive anti-tamper, or second release path in any P2 component, interface, or state machine.
- [x] Single placement gate (`SM-PG-001`) has one linear release path: `SAFE_LOCKED -> ARM_REQUESTED -> ARMED -> APPROVAL_PENDING -> RELEASE_READY -> RELEASED`, with `DENIED` and `FAULT_LOCKED`; no global transition enters `RELEASE_READY` or `RELEASED`.
- [x] `APPROVAL_PENDING -> RELEASE_READY` requires all 11 required release interlocks simultaneously; approval expires default-deny.
- [x] Exactly one cell selected one-hot; bounded pulse ≤ 1.0 s, ≤ 0.5 A; presence confirmation ≤ 2.0 s; latch-out and fresh arming required.
- [x] Physical arm switch AND MCU enable gates the latch rail; physical arm switch in SAFE removes rail power from every state.
- [x] Mission/authority and gait state machines cannot energise the latch rail; handoff to `PLACING` requires an armed gate and stable stance.
- [x] Payload is visible, recoverable, blunt, non-hazardous, hand-tool removable; markers stand ≥ 200 mm; no camouflage/covert feature.
- [x] Test-isolation mode cannot release without an external authenticated fixture; no test-only release command or debug bypass exists.

## 4. Open actions (tracked; not blocking P3 entry)

| ID | Action | Owner | Due | Risk link |
| :--- | :--- | :--- | :--- | :--- |
| OA-01 | Resolve +55 °C operation vs +55 °C discharge-limit overlap via P4 thermal model, BMS threshold definition, and requirement clarification/ECR; implement hot-ambient derating | Power + Systems + Safety | P4 / CDR | RISK-025, RISK-006 |
| OA-02 | Confirm mass allocations (2.0 kg total, 25 g/actuator, 0.18 kg chassis, 0.45 kg payload) with P3 CAD/FEA/BOM/supplier data; rebalance if over | Mechanical + Systems | P3 / CDR | RISK-003, RISK-026 |
| OA-03 | Build P3 kinematics/gait model, static-stability simulation, FEA, tolerance stack, CAD-as-code, STLs, print profiles, metal drawings; verify far-stroke reach margin (90.3%) and 100 mm step | Mechanical + Locomotion | P3 / CDR | RISK-001, RISK-018, RISK-027 |
| OA-04 | Execute P3–P12 simulation, host/HIL, bench, environmental, EMC, drop, payload-release, endurance, and field verification with external partners; no evidence exists yet | V&V + Systems | P9–P12 | RISK-008, RISK-019, RISK-020, RISK-024 |

## 5. Gate recommendation

P2 meets the PDR exit criteria at the architecture/analysis/inspection level: all required artefacts exist, traceability covers every P1 requirement, state machines and ICD are consistent and validated, budgets and risks are updated, and the boundary audit is clean. P3 may start the mechanical design, kinematics/gait reference model, CAD-as-code/STL/print-profile generation, and metal-part drawings/specifications, with OA-01…OA-04 carried in the P3 plan. No certification, compliance, qualification, or production-readiness claim is made.
