# P3 — Mechanical Design, Kinematics, Materials and Manufacturing (CDR input)

- **Status:** Complete — 2026-12-18 (analytical/host-reference baseline; CDR input ready; open actions OA-01, OA-02, OA-04…OA-08 tracked)
- **Purpose:** Hexapod kinematics and gait reference model; static-stability and structural analysis; tolerance stack; BOM; CAD-as-code (Python stdlib) and generated STL files for 3D-printed parts; print profiles; metal manufacturing drawings/specifications (7075-T6 CNC, carbon tube, fasteners, bearings); marker/dispenser detail design; DFM/DFA review; CDR input.
- **Exit criterion:** Kinematics/gait simulation pass; structural margins reported; CAD/STL outputs reproducible and mesh-valid; metal/plastic process tree complete; payload retention/release analysis reported.
- **Gate result:** **P3 self-assessed PASS for CDR input** (host analytical models and generated CAD/STL inspection only; no FEA software, slicer, prototype, bench, environmental, EMC, drop, or field evidence). See [CDR input checklist](cdr_input/cdr_checklist.md) and [P3 verification summary](../../12-results-and-evidence/p3/p3_verification_summary.md).

## Scope boundary

This phase preserves the civil/industrial scope fixed in [ADR-0001](../../00-program-management/decisions/ADR-0001-product-scope-and-safety-boundary.md) and the visible, recoverable marker payload with a single fail-closed placement gate in [ADR-0002](../../00-program-management/decisions/ADR-0002-visible-recoverable-marker-payload.md). No mine, explosive, incendiary, pyrotechnic actuator, hidden or injury-causing debris, weapon, effector, targeting/engagement function, covert placement, destructive anti-tamper, or second release path is introduced in the mechanical design. The payload remains visible, recoverable, blunt, non-hazardous, and hand-tool removable; it uses bounded springs (≤ 0.05 J stored energy per marker) and a normally-closed latch with a single bounded release pulse.

## Deliverables

| Deliverable | Path | Result |
| :--- | :--- | :--- |
| Mechanical design report | [`mechanical_design_report.md`](mechanical_design_report.md) | Chassis, leg module, joints, payload cassette, markers, covers, materials, CAD architecture |
| Kinematics and gait report | [`kinematics_and_gait/kinematics_gait_report.md`](kinematics_and_gait/kinematics_gait_report.md) | 6×3 DOF IK/FK, full 100 mm stride tripod cycle, 0.333 m/s, flat static margin 36.7 mm, slope adaptive mode 37.5 mm at 40 mm stride; full-stride slope margin 11.5 mm recorded as restricted/open (OA-06) |
| Structural analysis report | [`structural/structural_analysis_report.md`](structural/structural_analysis_report.md) | Closed-form beam/shear/bearing checks and drop energy balance; all cases meet SF ≥ 2.0 and chassis deflection ≤ 0.5 mm; no FEA executed |
| Design parameters | [`data/design_parameters.json`](data/design_parameters.json) | Source-of-truth geometry, payload, materials, structural, tolerance inputs (schema 1.1) |
| P3 analysis reference model | [`analysis/run_p3_analysis.py`](analysis/run_p3_analysis.py) | Python stdlib; regenerates analysis JSON, BOM, print profiles, tolerance stack, traceability |
| P3 analysis results | [`data/p3_analysis_results.json`](data/p3_analysis_results.json) | Machine-readable kinematics, structural, payload, tolerance, mass, input hashes |
| CAD-as-code generator | [`cad/generate_stls.py`](cad/generate_stls.py) | Pure-Python 2.5D extrusion + ear-clip triangulation; 18 printed part definitions / 67 units per robot |
| Generated STL exports and manifest | [`exports/stl_manifest.json`](exports/stl_manifest.json), [`exports/stl/`](exports/stl/) | 18 binary STLs, all watertight, manifold, single shell, outward normals, fit 220 × 220 × 250 mm build volume; SHA-256 recorded |
| Print profiles | [`manufacturing/print_profiles.md`](manufacturing/print_profiles.md), [`data/print_profiles.csv`](data/print_profiles.csv) | Material, process, nozzle, layer height, walls, infill, orientation, supports, temperatures, drying, post-processing for all 18 parts; no slicer/G-code |
| Metal drawings and specification | [`manufacturing/metal_parts_specification.md`](manufacturing/metal_parts_specification.md), [`manufacturing/drawings/`](manufacturing/drawings/) | 8 SVG reference drawings; 7075-T6 CNC, CFRP tubes, 17-4PH pins, A2-70 fasteners, sealed bearings; NOT RELEASED FOR PRODUCTION |
| Metal drawings/DFM generator | [`manufacturing/generate_drawings.py`](manufacturing/generate_drawings.py) | Regenerates reference SVG drawings, `metal_parts.csv`, `dfm_dfa_checks.csv` |
| DFM/DFA review | [`manufacturing/dfm_dfa_review.md`](manufacturing/dfm_dfa_review.md) | 16 checks: 12 PASS, 4 OPEN tied to OA-02/OA-06/OA-07/OA-08 |
| BOM and mass budget | [`bom/bom_and_mass_budget.md`](bom/bom_and_mass_budget.md), [`data/bom.csv`](data/bom.csv) | 48 BOM lines, 1.9816 kg total (18.4 g headroom), payload 449.4 g = 22.68 % |
| Tolerance stack report | [`tolerance/tolerance_stack_report.md`](tolerance/tolerance_stack_report.md), [`data/tolerance_stack.csv`](data/tolerance_stack.csv) | 5 stacks (joint axial play, foot repeatability, cell bore, marker height, latch protrusion), all pass worst case |
| Payload retention/release report | [`payload/payload_retention_release_report.md`](payload/payload_retention_release_report.md) | Retention shock SF 13.5, vibration SF 73, actuator margin 0.40 N, stored energy 0.05 J, inverted exit 0.27 m/s in 0.19 s, recoil 0.023 m/s |
| P3 traceability | [`data/p3_traceability.csv`](data/p3_traceability.csv) | 11 P3 artefact-to-requirement links with verification method and evidence level |
| CDR input checklist | [`cdr_input/cdr_checklist.md`](cdr_input/cdr_checklist.md) | 14 deliverable checks PASS/partial with explicit open actions; 8 safety-boundary checks |
| P3 evidence summary | [`../../12-results-and-evidence/p3/p3_verification_summary.md`](../../12-results-and-evidence/p3/p3_verification_summary.md) | Commands, numeric results, test inventory, limitations |

## Reproduce

Run from `stage-2/02-biomimetic-marker-robot/` with Python 3.10–3.12 standard library:

```bash
python3 03-mechanical-design-and-manufacturing/cad/generate_stls.py
python3 03-mechanical-design-and-manufacturing/analysis/run_p3_analysis.py
python3 03-mechanical-design-and-manufacturing/manufacturing/generate_drawings.py
python3 11-configuration-and-toolchain/scripts/validate_mechanical.py
python3 -m pytest 11-configuration-and-toolchain/tests -q
```

Generated outputs are deterministic: the STL generator writes binary STLs and `stl_manifest.json` with source/parameter SHA-256; the analysis records the parameter, manifest, and script SHA-256. The mechanical validator re-parses every STL and recomputes closed-form checks, mass roll-up, and tolerance limits.

## Key results

| Check | Result | Evidence |
| :--- | :--- | :--- |
| Flat tripod gait (100 mm stride, T = 0.6 s, R = 200 mm) | Min static margin **36.70 mm** ≥ 30 mm (zero-offset 56.70 mm); max reach utilisation **81.7 %** ≤ 95 %; joint limits OK; min leg-link clearance **65.0 mm**; peak joint torque **1.83 N·m** | `p3_analysis_results.json` |
| 20° slope gait | Standing margin **54.78 mm**; adapted 40 mm stride **37.46 mm** at 0.133 m/s; full 100 mm stride **11.48 mm** < 30 mm target → prohibited in slope mode; controller must restrict slope stride (OA-06) | `p3_analysis_results.json` |
| Step posture | 100 mm step with body raised +10 mm swing clearance: max reach utilisation **79.1 %**, joint limits OK | `p3_analysis_results.json` |
| Structure | Chassis plate deflection **0.432 mm** ≤ 0.5 mm; tibia impact stress **272.4 MPa** vs 600 MPa (SF **2.20**); pin bending SF **2.57**; M3 fastener shear SF **31.7**; coxa bracket bearing SF **87.3**; 0.5 m drop energy balance closes with 0.64 J (6.5 %) left to chassis/bumpers | `p3_analysis_results.json` |
| CAD/STL | 18 parts, 67 printed units/robot, all watertight/manifold/single-shell/outward/fit; solid-mass upper bound used in BOM | `stl_manifest.json` |
| Payload retention/release | 30 g shock SF **13.5**; 10 g rms vibration SF **72.6**; solenoid net **0.40 N**; stored energy **0.05 J**; inverted exit speed **0.269 m/s** in **0.186 s** ≤ 2.0 s confirmation; body recoil **0.023 m/s** | `p3_analysis_results.json` |
| Tolerance stacks | All 5 pass worst case; foot repeatability 1.97 mm worst / 1.07 mm RSS ≤ 3.0 mm; cell clearance 0.05–0.35 mm; marker height ≥ 234.1 mm | `tolerance_stack.csv` |
| Mass | **1.9816 kg** ≤ 2.0 kg; payload **0.4494 kg = 22.68 %** within 20–30 %; 18.4 g headroom | `bom.csv` |

## Open actions for CDR / later phases

| ID | Action | Owner | Due | Risk |
| :--- | :--- | :--- | :--- | :--- |
| OA-01 | Resolve +55 °C ambient vs +55 °C discharge limit overlap with P4 thermal model, BMS thresholds, and ECR; chassis heat-spreading assumed in P3 but not thermally analysed | Power + Systems + Safety | P4 / CDR | RISK-025, RISK-006 |
| OA-02 | Confirm supplier mass/torque data for 25 g/unit actuators (18× = 450 g), avionics (270 g), battery (300 g), bearings; P3 BOM closes at 1.9816 kg using these allocations | Mechanical + Systems | CDR | RISK-003, RISK-026, RISK-027 |
| OA-04 | Execute external simulation, HIL, bench, environmental, EMC, drop, payload-release, endurance, and field verification; none executed | V&V + Systems | P9–P12 | RISK-008, RISK-019, RISK-020, RISK-024 |
| OA-05 | Gait peak joint torque 1.83 N·m exceeds P2 1.2 N·m continuous target; select actuator with ≥ 2.0 N·m continuous and ≥ 3.0 N·m peak at ≤ 25 g, or restrict gait acceleration/duty at CDR | Mechanical + Locomotion | CDR | RISK-026, RISK-027 |
| OA-06 | 20° slope full-stride static margin 11.5 mm < 30 mm; controller restricts slope stride ≤ 40 mm (37.5 mm margin, 0.133 m/s) until P6 posture adaptation is verified; review slope speed requirement | Locomotion + Systems | P6 / CDR | RISK-001, RISK-027 |
| OA-07 | Printed polymers are prototype processes; confirm production process (moulding/SLS-MJF), coupon allowables for UV/creep/temperature/impact, gasket seal validation, and IP67 test plan | Manufacturing + Materials | CDR / P9 | RISK-015, RISK-016, RISK-030 |
| OA-08 | Replace closed-form structural checks with detailed FEA/modal/fatigue/bolted-joint analysis and drop/vibration tests; no FEA was executed in P3 | Mechanical + V&V | CDR / P9 | RISK-002, RISK-004, RISK-019 |

## Honesty rule

All P3 numbers are host-side analytical reference calculations, generated CAD geometry, and inspection results. They are not FEA solver output, not bench or environmental test data, not EMC evidence, and not field evidence. No certification, compliance, or production-release claim is made; reference drawings are marked NOT RELEASED FOR PRODUCTION.
