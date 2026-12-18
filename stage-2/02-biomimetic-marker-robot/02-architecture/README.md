# P2 — System, Mechanical, Electrical and Software Architecture (PDR)

- **Status:** Complete — 2026-12-18 (PDR checklist passed; open actions OA-01…OA-04 tracked for P3/P4)
- **Purpose:** System, mechanical, electrical, and software architecture; interface control document (ICD); gait, mission/authority, and single placement-gate state machines; EMC applicability matrix; kinematic concept and trade study; preliminary DFM/DFA plan; updated mass/power/thermal budgets.
- **Exit criterion:** PDR checklist passed; every interface, mode, failure behaviour, and safety boundary traced to P1; boundary audit clean.
- **Subsequent phase:** P3 — mechanical design, kinematics, materials and manufacturing; CDR input.

## P2 deliverables

| Deliverable | Path | Notes |
| :--- | :--- | :--- |
| System architecture | [`system-architecture/system_architecture.md`](system-architecture/system_architecture.md) | Context, component decomposition, runtime partition, safety layers, failure behaviour matrix |
| Mechanical architecture | [`mechanical-architecture/mechanical_architecture.md`](mechanical-architecture/mechanical_architecture.md) | Hexapod geometry, leg modules, structure/materials, sealing, payload cassette, marker/sensor-node concept |
| Kinematic concept and trade studies | [`trade-studies/kinematic_trade_study.md`](trade-studies/kinematic_trade_study.md) | Hexapod 4.10 vs quadruped 3.35 vs wheel-leg 2.80; actuator 4.30; processor 4.30; workspace and static-margin checks |
| Electrical and avionics architecture | [`electrical-architecture/electrical_avionics_architecture.md`](electrical-architecture/electrical_avionics_architecture.md) | Power tree, BMS, contactor/E-stop, latch rail AND gate, computing partition, EMC/thermal design controls |
| Software architecture | [`software-architecture/software_architecture.md`](software-architecture/software_architecture.md) | MCU/SoC partition, component responsibilities, data/control flows, safety/security controls, verification approach |
| Interface control document (ICD) | [`icd/icd.md`](icd/icd.md), [`icd/icd_signals.csv`](icd/icd_signals.csv) | 33 controlled signals/interfaces with endpoints, ranges, rates, timeouts, fail-safe defaults |
| State machines | [`state-machines/state-machines.md`](state-machines/state-machines.md), [`state-machines/state_machines.json`](state-machines/state_machines.json) | `SM-PG-001` single placement gate (8 states / 13 transitions / 3 globals), `SM-MA-001` mission/authority (15/34/2), `SM-GAIT-001` gait (12/19/2) |
| EMC applicability matrix | [`emc/emc_applicability_matrix.md`](emc/emc_applicability_matrix.md), [`emc/emc_applicability_matrix.csv`](emc/emc_applicability_matrix.csv) | 13 MIL-STD-461-style methods; all applicable tests `PLANNED_NOT_EXECUTED`; RS105 tailored out |
| Preliminary DFM/DFA plan | [`dfm-dfa/dfm_dfa_plan.md`](dfm-dfa/dfm_dfa_plan.md) | Process tree, metal/composite/polymer/electronics rules, additive rules, assembly/calibration/quality plan, P3 output list |
| Mass, power, thermal budgets | [`budgets/preliminary_budgets.md`](budgets/preliminary_budgets.md), [`budgets/preliminary_budgets.json`](budgets/preliminary_budgets.json) | 2.0 kg total / 1.55 kg dry / 0.45 kg payload (22.5%); 66.6 Wh pack; 94.7/61.0/45.8 min; 72 h standby 8.64 Wh; thermal OA-01 |
| Architecture traceability | [`traceability/architecture_traceability.md`](traceability/architecture_traceability.md), [`traceability/component_traceability.csv`](traceability/component_traceability.csv) | 36 components; all 36 SYS / 33 SWR / 23 SAF allocated; validator checks |
| PDR checklist | [`pdr/pdr_checklist.md`](pdr/pdr_checklist.md) | Self-assessed documentary/analytical gate; open actions OA-01…OA-04 |
| Architecture baseline ADR | [`../00-program-management/decisions/ADR-0003-architecture-baseline-and-safety-partition.md`](../00-program-management/decisions/ADR-0003-architecture-baseline-and-safety-partition.md) | Kinematic/actuator/processor selection and safety partition |
| P2 evidence | [`../12-results-and-evidence/p2/p2_verification_summary.md`](../12-results-and-evidence/p2/p2_verification_summary.md) | Validator/test outputs reproduced in CI |

## Scope boundary

This phase preserves the civil/industrial scope fixed in [ADR-0001](../00-program-management/decisions/ADR-0001-product-scope-and-safety-boundary.md) and the visible, recoverable marker payload with a single fail-closed placement gate in [ADR-0002](../00-program-management/decisions/ADR-0002-visible-recoverable-marker-payload.md). No mine, explosive, incendiary, pyrotechnic actuator, hidden or injury-causing debris, weapon, effector, targeting/engagement function, covert placement, destructive anti-tamper, or second release path exists in this architecture; the boundary validator enforces this on P2 documents and machine-readable data.

## Status rule

Simulation and host-reference results are labelled as such. No bench, environmental, EMC, drop, or field evidence is claimed until it is executed and recorded with article serial, facility, procedure, date, operator, and result. P2 contains design/analysis/inspection artefacts only.

## Open actions carried to P3/P4

- **OA-01:** thermal/requirements overlap at +55 °C ambient vs battery discharge limit; P4 thermal model, BMS threshold definition, requirement clarification/ECR, hot-ambient derating.
- **OA-02:** confirm aggressive mass allocations (2.0 kg total, 25 g/actuator, 0.18 kg chassis, 0.45 kg payload) in P3 CAD/FEA/BOM/supplier data.
- **OA-03:** P3 kinematics/gait model, static stability, FEA, tolerance stack, CAD-as-code, STLs, print profiles, metal drawings; verify far-stroke reach (90.3%) and 100 mm step.
- **OA-04:** P3–P12 simulation, host/HIL, bench, environmental, EMC, drop, payload-release, endurance, and field verification with external partners.
