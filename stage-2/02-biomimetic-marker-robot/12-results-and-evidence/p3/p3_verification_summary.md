# P3 verification summary

- **Phase:** P3 — Mechanical design, kinematics/gait, materials, tolerance, BOM and manufacturing (CDR input)
- **Date:** 2026-12-18
- **Evidence level:** Host analytical reference models, generated CAD geometry (CAD-as-code STL), documentary manufacturing specifications, and host-side validation only.
- **Gate result:** P3 self-assessed PASS for CDR input (see [CDR input checklist](../../03-mechanical-design-and-manufacturing/cdr_input/cdr_checklist.md)); open actions OA-01, OA-02, OA-04…OA-08 carried to P4/CDR and P9–P12.
- **No physical evidence:** No FEA solver, CAD kernel, slicer/G-code, prototype print, coupon test, bond proof, shock/vibration rig, inverted release, environmental chamber, EMC chamber, drop, endurance, or field test was executed in P3. No certification, MIL-STD compliance, or production-release claim is made.

## 1. Executed commands and results

Run from `stage-2/02-biomimetic-marker-robot/` on system Python 3.12.3 (stdlib generators/validators/tests).

| Check | Command | Result |
| :--- | :--- | :--- |
| STL generation | `python3 03-mechanical-design-and-manufacturing/cad/generate_stls.py` | PASS — 18 binary STLs, 67 printed units/robot; all watertight, manifold, single shell, outward normals, fit 220 × 220 × 250 mm; total solid volume 114 693.538 mm³; `exports/stl_manifest.json` written |
| P3 analysis | `python3 03-mechanical-design-and-manufacturing/analysis/run_p3_analysis.py` | PASS — `P3 analysis: flat margin=36.699 mm; max reach util=0.81736; max torque=1.8346 Nm; structure_pass=True; payload_pass=True; tolerance_pass=True; mass=1.9816 kg payload=22.68%` |
| Reference drawings/registers | `python3 03-mechanical-design-and-manufacturing/manufacturing/generate_drawings.py` | PASS — 8 SVG drawings, `metal_parts.csv` (9 rows), `dfm_dfa_checks.csv` (16 checks) |
| Mechanical validator | `python3 11-configuration-and-toolchain/scripts/validate_mechanical.py` | PASS — `Mechanical validation passed.` |
| Test suite | `python3 -m pytest 11-configuration-and-toolchain/tests -q` | PASS — 41 passed (14 P0/P1 + 12 P2 + 15 P3) |
| Lint / format / type check | `make PYTHON=../01-autonomous-aircraft/.venv/bin/python RUFF=../01-autonomous-aircraft/.venv/bin/ruff MYPY=../01-autonomous-aircraft/.venv/bin/mypy check` | See Section 4 and CI; P3 Python generators are stdlib-only and included in lint/typecheck scope |
| Toolchain probe | `python3 11-configuration-and-toolchain/scripts/check_toolchain.py --output … --json-output …` | Committed report remains the system-interpreter report (`/usr/bin/python3`, `required=PASS`, `optional_missing=27`); CI regenerates under its own interpreter |

The CI workflow [`.github/workflows/stage-2-02-ci.yml`](../../../.github/workflows/stage-2-02-ci.yml) runs `make lint`, `make typecheck`, `make validate` (baseline, traceability, architecture, mechanical validators), `make check-toolchain`, and `make test` on Python 3.10, 3.11, and 3.12, plus a Python 3.12 boundary-audit job.

## 2. What the mechanical validator checks

`11-configuration-and-toolchain/scripts/validate_mechanical.py` is a dependency-free Python 3.10–3.12 stdlib tool. It validates:

1. **Document completeness:** 24 required P3 documents/data/generator files exist and are non-empty; required section headings and honesty phrases are present.
2. **STL manifest and meshes:** exactly 18 printed part definitions (PRT-001…PRT-018) summing to 67 units; generator/parameter SHA-256 match current files; every STL is re-parsed triangle-by-triangle (binary format size check, finite vertices, edge-manifold watertightness, consistent directed edges, single shell, positive signed volume / outward normals, degenerate-triangle count); recomputed triangle count, volume, bounding box against build volume, and solid mass (density × volume) match the manifest; STL SHA-256 and byte size match.
3. **Print profiles:** 18 rows covering PRT-001…PRT-018, all fields non-empty, quantity/material/STL match the manifest, 0.4 mm nozzle, valid layer height/walls/infill/temperatures, minimum wall ≥ 1.2 mm and feature ≥ 0.8 mm, supports `none`, total quantity 67.
4. **BOM and mass:** 48 sequential BOM lines, unique part IDs, component and requirement IDs present, line totals match unit × quantity, printed part unit mass/quantity match STL manifest, total mass 1981.556 g (matches result JSON, ≤ 2000 g), payload category 449.4 g = 22.68 % within 20–30 %, actuators equal 18 × 25 g, marker/sensor-node roll-ups match.
5. **Kinematics and gait:** flat 100 mm stride tripod gait joint limits OK, static margin 36.699 mm ≥ 30 mm, reach utilisation ≤ 0.95, link clearance > 0, peak static Jacobian torque 1.8346 N·m within 3.0 N·m peak target but continuous target exceedance recorded as open OA-05; gait modes flat, slope adapted 40 mm (37.463 mm), slope standing (54.783 mm) pass; full-stride 20° slope (11.482 mm) remains flagged as not passing with a controller prohibition; IK/FK grid ≥ 210 tested / ≥ 207 feasible, round-trip error ≤ 1e-6 mm, reach utilisation ≤ 0.95; step poses pass joint limits and reach; nominal speed 0.3333 m/s within configured maximum.
6. **Structure:** chassis plate deflection recomputed from closed form ≤ 0.5 mm and matches result; CFRP femur/tibia impact stress recomputed and SF ≥ 2.0; joint pin shear/bending SF ≥ 2.0; fasteners and coxa bracket bearing pass; drop energy balance recomputed from drop, pad, and leg elastic energies and residual ≥ 0.
7. **Payload retention/release:** shock force, latch shear capacity, retention SF ≥ 2.0, vibration SF ≥ 2.0, net actuation force recomputed > 0, stored spring energy ≤ 0.05 J/marker, inverted exit residual positive, exit speed/time recomputed, confirmation timeout ≤ 2.0 s and exit time ≤ timeout, recoil recomputed ≤ 0.05 m/s, one-hot single-cell release statement retains one incoming transition to RELEASED, shock ≥ 30 g and vibration ≥ 10 g rms.
8. **Tolerance stacks:** TOL-001…TOL-005 recomputed from parameters (axial play, foot repeatability including backlash, cell bore clearance, marker height, latch protrusion); worst-case nominal/tolerance/bounds match CSV within 0.002 mm, bounds inside spec limits, RSS ≤ worst case and positive, `passes` true in CSV and JSON.
9. **Artefacts and boundary:** 11 P3 traceability rows with existing files and non-empty requirement/method/status; 9 metal-part rows; exactly 8 named SVG drawings each marked `REFERENCE DRAWING` and `NOT RELEASED FOR PRODUCTION`; 16 DFM/DFA checks with 12 PASS / 4 OPEN; forbidden identifier regex applied to backticked tokens in all P3 markdown, JSON string values/keys, and CSV cells; input hashes in `p3_analysis_results.json` current against `design_parameters.json`, `stl_manifest.json`, and `run_p3_analysis.py`.

## 3. Executed analytical checks recorded in P3

| Check | Result | Basis |
| :--- | :--- | :--- |
| Flat tripod gait (100 mm stride, T = 0.6 s, R = 200 mm, 20 mm CoM offset) | Min static margin 36.699 mm ≥ 30 mm (zero offset 56.699 mm); max reach utilisation 0.8174 ≤ 0.95; joint limits OK (yaw −20.3…+20.3°, femur +10.9…+35.6°, tibia −93.0…−60.2°); min link clearance 65.0 mm; support area ≥ 51 961.5 mm²; nominal speed 0.3333 m/s; max stride at 0.6 m/s = 180 mm | Host 3-DOF leg IK/FK + full-cycle tripod reference model |
| Joint sizing from gait | Peak static Jacobian torque with 16.4 N/leg + 20 % traction: yaw 0.443, femur 1.835, tibia 1.564 N·m; max speeds ≈ 37/38/33 rpm; max accel (boundary samples excluded) 40.6/78.1/45.3 rad/s² | Numerical Jacobian; exceeds P2 1.2 N·m continuous target → OA-05; peak < 3.0 N·m target |
| IK/FK grid | 210 tested, 207 feasible; max round-trip error 6.5 × 10⁻¹⁴ mm; max reach utilisation 0.8685 | Host grid over radius 170–260 mm, height 0–120 mm, 3 legs |
| Step posture | 100 mm step front pair on step at coxa height 105 mm (reach 0.671) and raised 150 mm (0.791), clear swing (0.791); joint limits OK | Static IK feasibility only; no dynamic step-climb simulation |
| 20° slope stability | Standing 54.783 mm; adapted 40 mm stride 37.463 mm at 0.1333 m/s (PASS); full 100 mm stride 11.482 mm < 30 mm (FAIL → prohibited, OA-06) | 80 mm CG height → 29.12 mm projection shift + 20 mm CoM offset |
| Chassis plate | 0.4324 mm ≤ 0.5 mm deflection (I = 113.33 mm⁴, E_eff = 35 GPa, 30 N, 140 mm span); bending 9.265 MPa, SF 64.76 | Closed-form simply supported beam; no FEA |
| CFRP leg tubes | Ø12/Ø10 mm, I = 527.0 mm⁴, E = 70 GPa: femur operating 20.54 MPa / 0.197 mm, impact 165 N → 206.64 MPa / 1.984 mm / SF 2.90; tibia operating 27.07 MPa / 0.452 mm, impact → 272.39 MPa / 4.545 mm / SF 2.20 | Closed-form cantilever; no FEA |
| Joint pin | Ø6 mm 17-4PH H900, 10 mm lug span, 16.5 N·m → 1650 N couple: double shear 29.18 MPa (SF 20.56), bearing 27.5 MPa, conservative bending 389.05 MPa (yield SF 2.57) | Closed-form; no FEA/fatigue |
| Fasteners / bracket | M3 A2-70 ×4 per leg: 41.25 N each → 8.20 MPa, SF 31.7; 7075-T6 coxa bracket lug bearing 4.58 MPa vs 400 MPa allowable, SF 87.27 | Closed-form |
| Drop energy | 0.5 m drop 9.81 J = foot pads 5.940 J + leg elastic 3.232 J + residual 0.638 J (6.51 %) ≥ 0 | Linearised energy balance; no drop test |
| Payload retention | 60.5 g worst cell: 30 g shock 17.81 N vs 240 N two-pin pawl capacity → SF 13.48 (min protrusion SF 8.98); 10 g rms vibration 5.93 N → SF 40.44 | Closed-form; no shock/vibration test |
| Payload actuation / energy | Solenoid 0.9 N − return spring 0.35 N − friction 0.15 N = 0.40 N net; guide 0.02 J + hinge 0.03 J = 0.05 J ≤ 0.05 J/marker; max electrical pulse 2.5 J (5 V × 0.5 A × 1.0 s) | Closed-form; no release test |
| Orientation-independent exit and recoil | Inverted: gravity 0.01484 J + friction 0.00297 J → residual 0.00219 J, exit 0.269 m/s in 0.186 s ≤ 2.0 s confirmation timeout; horizontal nominal 0.750 m/s in 0.067 s; guide impulse 0.0492 kg·m/s → body recoil 0.0248 m/s ≤ 0.05 m/s | Energy/impulse balance; no inverted-release test |
| Tolerance stacks | TOL-001 0.01–0.11 mm within 0–0.12; TOL-002 ±1.971 mm worst (RSS ±1.073) within ±3.0; TOL-003 0.05–0.35 mm within 0.05–0.40; TOL-004 height 234.1–235.9 mm ≥ 200; TOL-005 protrusion 0.8–1.6 mm ≥ 0.6 | Worst-case linear + RSS; no measured process capability |
| BOM and mass | 48 lines, 1981.556 g ≤ 2000 g (18.444 g headroom); payload 449.400 g = 22.68 % within 20–30 %; printed parts 67 units across 18 STLs; allocations for actuators (450 g), avionics (270 g), battery (300 g) unconfirmed | STL solid-volume upper bounds + geometry + allocations |
| CAD/STL | 18 binary STLs; all watertight/manifold/single shell/outward/fit; total solid volume 114 693.538 mm³; SHA-256 in manifest | Pure-Python 2.5D extrusion + ear-clip triangulation |
| DFM/DFA | 16 checks: 12 PASS, 4 OPEN (DFA-005 moulding draft/tooling; DFA-006 supplier mass/load; DFA-007 sealing/lubricant; DFA-008 hot ambient) | Documentary review only |

## 4. P3 test inventory (15 new tests)

`11-configuration-and-toolchain/tests/test_mechanical.py`:

1. `test_mechanical_validation_passes` — clean repository passes.
2. `test_stl_manifest_declares_18_parts_67_units_and_current_hashes` — 18 parts / 67 units, all mesh flags, SHA-256 match.
3. `test_corrupted_stl_manifest_hash_and_geometry_are_rejected` — flipping an STL byte is rejected on hash mismatch.
4. `test_tampered_manifest_volume_is_rejected` — forged volume is rejected on recomputation.
5. `test_invalid_print_profile_is_rejected` — wrong nozzle, supports, and infill rejected.
6. `test_bom_overweight_and_low_payload_are_rejected` — heavier actuators and lighter markers rejected.
7. `test_missing_payload_category_is_rejected` — payload category removed rejected.
8. `test_tolerance_stack_failure_and_stale_hash_are_rejected` — stale parameter hash, TOL-003 out-of-spec, and TOL-004 failed flag rejected.
9. `test_flat_and_slope_static_margin_failures_are_rejected` — flat margin below 30 mm and hidden full-stride slope pass rejected.
10. `test_hidden_actuator_torque_exceedance_is_rejected` — peak torque > 3.0 N·m and hidden continuous-target exceedance rejected.
11. `test_structural_safety_factor_and_drop_energy_failures_are_rejected` — impact load increase recomputed and rejected.
12. `test_payload_retention_energy_and_timeout_failures_are_rejected` — timeout > 2.0 s, stored energy > 0.05 J, latch capacity/retention mismatch rejected.
13. `test_non_positive_payload_force_and_recoil_are_rejected` — negative net force and excessive recoil rejected.
14. `test_forbidden_identifier_in_p3_document_is_rejected` — forbidden backticked identifier in P3 markdown rejected.
15. `test_missing_p3_document_is_rejected` — missing P3 evidence summary rejected.
Existing baseline tests were updated intentionally: risk rows 28 → 30 (RISK-029 slope adaptive gait margin, RISK-030 printed-polymer durability), and P0–P3 are asserted Complete while P4–P12 remain Planned.

## 5. Limitations and open items

- All P3 numbers are host-side analytical reference calculations, generated CAD geometry, and inspection results. They are not FEA solver output, not bench or environmental test data, not EMC evidence, and not field evidence.
- No CAD kernel, FEA solver, or slicer is installed locally; STL parts are simplified 2.5D extrusions without ribs, bosses, draft, fillets, or sealing details. Metal drawings are reference-only, marked NOT RELEASED FOR PRODUCTION.
- Gait peak static Jacobian torque (1.83 N·m) exceeds the P2 1.2 N·m continuous target (OA-05); inertial, friction, impact, and gearbox losses are not modelled, so actuator sizing is not closed.
- 20° slope full 100 mm stride static margin is 11.48 mm < 30 mm internal target; the baseline prohibits full-stride slope walking and restricts slope stride to ≤ 40 mm (37.46 mm margin, 0.133 m/s) until posture adaptation is verified (OA-06). Slope speed is therefore below the 0.3 m/s flat nominal speed; requirement clarification/ECR is tracked.
- Mass allocates 25 g/unit actuators, 270 g avionics, and 300 g battery without supplier data (OA-02); headroom is 18.4 g (0.92 %), so +1 g/actuator consumes nearly all of it.
- Printed polymers are prototype processes; UV/creep/temperature/impact coupons, production process selection (SLS/MJF, injection/compression moulding), moulding draft/tooling, gasket compatibility, and IP67 validation remain open (OA-07).
- +55 °C hot-ambient conflict with the +55 °C battery discharge limit (OA-01) is not resolved in P3; the 7075-T6 ring/plate heat-spreading area is assumed but not thermally analysed.
- Closed-form structural checks (no FEA, modal, fatigue, buckling, bolted-joint, bond-line, or transient drop analysis), physical prototype, print coupon, bond proof, shock/vibration/drop, inverted release, endurance, environmental, EMC, and field tests all remain **NOT_EXECUTED** (OA-04, OA-08).
- No certification, MIL-STD-810H/IP67/MIL-STD-461 compliance, qualification, or production-readiness claim is made.
