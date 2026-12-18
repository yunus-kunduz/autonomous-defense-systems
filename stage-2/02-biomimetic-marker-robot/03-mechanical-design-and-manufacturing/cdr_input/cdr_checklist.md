# P3 CDR Input Checklist

- **Baseline:** P3-RevA (2026-12-18)
- **Review context:** P3 provides the mechanical/manufacturing input to the Critical Design Review (CDR) held at the end of P5 per [v_model_gates.md](../../01-requirements/v-model/v_model_gates.md) and [acceptance_criteria.md](../../01-requirements/acceptance-criteria/acceptance_criteria.md).
- **Result:** **P3 self-assessed PASS for CDR input**, with open actions OA-01, OA-02, OA-04…OA-08 carried. This is a documentary/analytical/inspection gate, not an independent audit; CDR is not yet held and no physical, environmental, EMC, drop, or field evidence exists.

## 1. Entry criteria

| # | Criterion | Evidence | Result |
| :--- | :--- | :--- | :--- |
| E1 | P0–P2 complete and under configuration control | Roadmap/CHANGELOG; P2 evidence; 26 tests | PASS |
| E2 | P1 requirement baseline unchanged (36 SYS / 33 SWR / 23 SAF) | `validate_traceability.py`, `validate_baseline.py` | PASS |
| E3 | P3 design parameters frozen as P3-RevA | `data/design_parameters.json`, input hashes in results | PASS |

## 2. P3 deliverables against exit criteria

| # | Exit criterion | Artefact(s) | Result |
| :--- | :--- | :--- | :--- |
| D1 | Hexapod kinematics and gait reference model executes with IK/FK, joint limits, reach, self-clearance, and full tripod cycle | [`run_p3_analysis.py`](../analysis/run_p3_analysis.py), [`kinematics_gait_report.md`](../kinematics_and_gait/kinematics_gait_report.md), `p3_analysis_results.json` → `kinematics_and_gait` | PASS — flat margin 36.70 mm ≥ 30 mm, reach 81.7 % ≤ 95 %, joint limits OK, link clearance 65.0 mm, IK round-trip 6.5 × 10⁻¹⁴ mm |
| D2 | Static stability includes CoM offset, full stride, and 20° slope; shortfalls recorded honestly | `kinematics_and_gait` → `gait_modes` | PASS with restriction — flat 36.70 mm; 20° slope standing 54.78 mm, adapted 40 mm stride 37.46 mm, full 100 mm stride 11.48 mm < 30 mm prohibited (OA-06) |
| D3 | Step/obstacle feasibility screen for 100 mm step | `kinematics_and_gait` → `step_poses` | PASS (static posture screen only; dynamic step test pending P6/P9) |
| D4 | Actuator speed/torque sizing against gait | `kinematics_and_gait` → `max_actuator_torque_nm`, `actuator_targets` | PASS with open action — peak 1.83 N·m < 3.0 N·m peak target but > 1.2 N·m P2 continuous target (OA-05) |
| D5 | Structural/load analysis reported with safety factors and drop energy balance | [`structural_analysis_report.md`](../structural/structural_analysis_report.md), `p3_analysis_results.json` → `structural` | PASS (closed-form only) — all cases SF ≥ 2.0, plate 0.432 mm ≤ 0.5 mm, drop residual +0.638 J; no FEA (OA-08) |
| D6 | CAD-as-code generator and generated STLs for all 3D-printed polymer parts are reproducible and mesh-valid | [`generate_stls.py`](../cad/generate_stls.py), [`stl_manifest.json`](../exports/stl_manifest.json), 18 STLs in `exports/stl/` | PASS — 18 parts / 67 units, watertight/manifold/single-shell/outward, build-volume fit, SHA-256 recorded; partial 2.5D geometry |
| D7 | Print profiles (material, layer height, infill, orientation, supports, temperatures, post-processing) for all printed parts | [`print_profiles.md`](../manufacturing/print_profiles.md), `data/print_profiles.csv` | PASS — 18/18 complete; no slicer/G-code (not installed) |
| D8 | Metal manufacturing drawings/specifications (7075-T6 CNC, carbon tube, fasteners, bearings) | [`metal_parts_specification.md`](../manufacturing/metal_parts_specification.md), 8 SVG reference drawings in `manufacturing/drawings/` | PASS with release caveat — 9-part register, datums/tolerances, torque, inspection, bond proof; marked NOT RELEASED FOR PRODUCTION |
| D9 | Marker/dispenser detail design and retention/release analysis | [`payload_retention_release_report.md`](../payload/payload_retention_release_report.md), `p3_analysis_results.json` → `payload_retention_release` | PASS — retention SF 13.5 (30 g), vibration SF 40.4 (10 g rms), net actuation 0.40 N, stored energy 0.05 J, inverted exit 0.269 m/s in 0.186 s ≤ 2.0 s, recoil 0.0248 m/s |
| D10 | Tolerance stack analysis | [`tolerance_stack_report.md`](../tolerance/tolerance_stack_report.md), `data/tolerance_stack.csv` | PASS — 5/5 worst-case stacks pass (axial play 0.01–0.11 mm; foot error ±1.97 mm ≤ 3 mm; cell clearance 0.05–0.35 mm; marker height ≥ 234.1 mm; latch protrusion ≥ 0.8 mm) |
| D11 | Bottom-up BOM and mass roll-up | [`bom_and_mass_budget.md`](../bom/bom_and_mass_budget.md), `data/bom.csv` | PASS with allocation caveat — 1.9816 kg ≤ 2.0 kg; payload 449.4 g = 22.68 %; 18.4 g headroom; actuator/avionics/battery allocations not supplier-confirmed (OA-02) |
| D12 | DFM/DFA review complete with open items recorded | [`dfm_dfa_review.md`](../manufacturing/dfm_dfa_review.md), `data/dfm_dfa_checks.csv` | PASS with open actions — 12 PASS, 4 OPEN (OA-01/OA-02/OA-05/OA-07/OA-08) |
| D13 | Traceability of P3 artefacts to requirements and safety boundary audit clean | [`data/p3_traceability.csv`](../data/p3_traceability.csv), `validate_mechanical.py` | PASS — 11 P3 links; forbidden backticked identifiers absent; exclusion statements preserved |
| D14 | Reproducible outputs and tests | `validate_mechanical.py`, `test_mechanical.py`, `p3_verification_summary.md` | PASS — generators rerun deterministically; validator and tests pass on Python 3.10–3.12 stdlib |

## 3. Safety boundary checks

- [x] No mine, explosive, incendiary, pyrotechnic actuator, hidden or injury-causing debris, weapon, effector, targeting/engagement function, covert placement, destructive anti-tamper, or second release path in any P3 part, material, drawing, profile, or analysis.
- [x] Payload remains visible (orange/retro-reflective), recoverable by hand/simple tool, blunt, non-hazardous, with no energetic material; markers stand 235 mm nominal (234.1 mm minimum) ≥ 200 mm.
- [x] Single placement gate preserved: normally-closed spring latch, one-hot cell selection, bounded ≤ 0.5 A / ≤ 1.0 s pulse, 2.0 s release confirmation, latch-out requiring re-arm; latch rail hardware AND of physical arm switch and MCU enable.
- [x] Stored mechanical energy per marker ≤ 0.05 J (0.02 J guide + 0.03 J hinge); maximum electrical latch pulse energy 2.5 J on the bounded rail; no active launch or pyrotechnic alternative.
- [x] Release orientation independence analysed: worst-case inverted exit residual +0.0022 J at 60.5 g cell, exit 0.269 m/s in 0.186 s ≤ 2.0 s; body recoil 0.0248 m/s ≤ 0.05 m/s.
- [x] Retention under 30 g shock and 10 g rms vibration meets SF ≥ 2.0 with two-pin pawl latch (SF 13.5 / 40.4 nominal; 9.0 at minimum protrusion under shock).
- [x] No tool-only/destructive access to service items; E-stop and arm switch are exterior guarded controls; battery and payload are serviceable without destroying the robot.
- [x] Reference drawings/profiles carry explicit NOT RELEASED FOR PRODUCTION and no-certification/no-compliance caveats; no bench, environmental, EMC, drop, or field evidence claimed.

## 4. Open actions (not blocking P3 completion; required for CDR/design freeze)

| ID | Action | Owner | Due | Risk |
| :--- | :--- | :--- | :--- | :--- |
| OA-01 | Resolve +55 °C ambient vs +55 °C discharge limit with P4 thermal model, BMS thresholds, and ECR | Power + Systems + Safety | P4 / CDR | RISK-025, RISK-006 |
| OA-02 | Confirm supplier mass/torque/load data for actuator (25 g), avionics, battery, bearings; rebalance BOM if over | Mechanical + Systems | CDR | RISK-003, RISK-026, RISK-027 |
| OA-04 | Execute external simulation, HIL, bench, environmental, EMC, drop, payload-release, endurance, and field verification | V&V + Systems | P9–P12 | RISK-008, RISK-019, RISK-020, RISK-024 |
| OA-05 | Select actuator with ≥ 2.0 N·m continuous / ≥ 3.0 N·m peak at ≤ 25 g or restrict gait duty/acceleration (gait peak 1.83 N·m > 1.2 N·m continuous target) | Mechanical + Locomotion | CDR | RISK-026, RISK-027 |
| OA-06 | Restrict 20° slope stride ≤ 40 mm (margin 37.46 mm, 0.133 m/s) until posture adaptation verified; review slope speed requirement | Locomotion + Systems | P6 / CDR | RISK-001, RISK-027 |
| OA-07 | Close production process/tooling review, material coupons (UV/creep/temperature/impact/friction), gasket compatibility and IP67 plan | Manufacturing + Materials | CDR / P9 | RISK-015, RISK-016, RISK-030 |
| OA-08 | Perform detailed FEA/modal/fatigue/bolted-joint analysis and pad force-displacement/drop tests; replace 2.5D STL with full 3D CAD and CAM drawings | Mechanical + V&V | CDR / P9 | RISK-002, RISK-004, RISK-019 |

## 5. Gate recommendation

P3 meets its exit criteria at the analytical/CAD-as-code/inspection level. The mechanical/manufacturing baseline is accepted as **CDR input** with explicit limitations: closed-form structure (no FEA), simplified 2.5D printed-part STLs, reference-only metal drawings, allocation-based masses for actuators/avionics/battery, restricted 20° slope stride, and gait peak torque above the P2 continuous target. P4 (power, energy, BMS, thermal) may start immediately; CDR itself remains at the end of P5 after P4/P5 baselines close OA-01, OA-02, OA-05, OA-07, and OA-08. No certification, compliance, qualification, or production-readiness claim is made.
