# P3 Structural Analysis Report

- **Baseline:** P3-RevA (2026-12-18)
- **Implementation:** [`../analysis/run_p3_analysis.py`](../analysis/run_p3_analysis.py) → `analyze_structure`, material and case data in [`../data/design_parameters.json`](../data/design_parameters.json), results in [`../data/p3_analysis_results.json`](../data/p3_analysis_results.json) → `structural`
- **Method:** closed-form beam, shear, bearing, and energy hand calculations executed on host (Python stdlib).
- **Evidence level:** Analytical reference only. **No FEA solver was used.** This is not bench, drop, vibration, fatigue, environmental, or field evidence.

## 1. Materials and allowable basis

| Material | Density (g/cm³) | E (GPa) | Strength used (MPa) | Notes |
| :--- | :---: | :---: | :---: | :--- |
| CFRP quasi-isotropic plate | 1.55 | 70 (×0.5 effective = 35) | 600 bending | 2.0 mm plate, effective modulus factor 0.5 for laminate/knock-down |
| CFRP roll-wrapped tube | 1.55 | 70 | 600 bending | 3K twill/epoxy, Ø12 × Ø10 |
| 7075-T6 | 2.81 | 71.7 | 503 yield; 400 bearing allowable | Coxa brackets, ring, payload frame, end fittings |
| 17-4PH H900 | 7.8 | 197 | 1000 yield; 600 shear yield | Ø6 joint pins |
| A2-70 stainless | 7.9 | 200 | 450 proof; 260 shear | M3 × 10 socket screws (stress area 5.03 mm²) |

Required safety factor against yield/allowable: **≥ 2.0**. No statistical allowables, environmental knock-down (temperature/humidity/UV), fatigue S-N curves, or composite ply failure criteria are applied; these are first-order sizing screens.

## 2. Load cases

| Case | Definition | Basis |
| :--- | :--- | :--- |
| Static leg load | 6.54 N/leg (2.0 kg × 9.81 / 6 legs × 2 for tripod load share) | 2.0 kg total, tripod stance |
| Design operating leg load | 16.4 N/leg (6.54 × 2.5 dynamic factor) | Uneven terrain / acceleration |
| Drop impact leg load | 165 N/leg | 0.5 m drop, 6 orientations, 10 cycles, conservative energy/snubber distribution |
| Joint impact moment | 16.5 N·m | 165 N × 100 mm effective lever arm |
| Chassis plate equivalent load | 30 N central, 140 mm simply supported span, 170 mm width | Payload + electronics + dynamic screen |
| Drop energy | 2.0 kg × 9.81 × 0.5 m = 9.81 J | 0.5 m drop requirement |

## 3. Results

### 3.1 Chassis lower shear plate (CFRP quasi-isotropic, 2.0 mm)

- I = b t³ / 12 = 170 × 2.0³ / 12 = 113.33 mm⁴; E_eff = 35 000 MPa.
- δ = P L³ / (48 E I) = 30 × 140³ / (48 × 35 000 × 113.33) = **0.4324 mm** vs 0.5 mm limit (margin 0.0676 mm).
- M = P L / 4 = 1050 N·mm; σ = M c / I = **9.27 MPa**; SF = 600 / 9.27 = **64.8**.
- Result: **PASS** (deflection-limited). This screen does not capture local hardpoint bearing, bolted joint slip, cut-out stress concentration, or plate buckling; detailed FEA is OA-08.

### 3.2 CFRP leg tubes (Ø12 × Ø10 mm)

- I = π (D⁴ − d⁴) / 64 = 527.0 mm⁴; c = 6.0 mm; E = 70 000 MPa.

| Tube | Length | Load case | Bending moment | Stress | Tip deflection (cantilever) | SF vs 600 MPa | Status |
| :--- | :---: | :--- | ---: | ---: | ---: | ---: | :--- |
| Femur | 110 mm | Operating 16.4 N | 1.804 N·m | 20.54 MPa | 0.197 mm | 29.2 | PASS |
| Femur | 110 mm | Impact 165 N | 18.15 N·m | 206.64 MPa | 1.984 mm | **2.90** | PASS |
| Tibia | 145 mm | Operating 16.4 N | 2.378 N·m | 27.07 MPa | 0.452 mm | 22.2 | PASS |
| Tibia | 145 mm | Impact 165 N | 23.925 N·m | **272.39 MPa** | 4.545 mm | **2.20** | PASS |

The cantilever tip-deflection model is conservative for a tube loaded through end fittings and bonded joints; bond-line, end-fitting lug, cross-pin, and local tube crushing are checked only by the fitting/bond proof requirement (500 N axial pull per lot, planned). The impact stress 272 MPa is below the 600 MPa bending strength with SF 2.20, and below typical CFRP compressive strength 450 MPa (SF 1.65); compression-side local buckling and damage tolerance are not modelled.

### 3.3 Joint pin (Ø6 mm, 17-4PH H900, 10 mm lug span, 16.5 N·m impact moment)

- Couple force F = M / span = 16.5 / 0.010 = 1650 N.
- Double shear: τ = F / (2 A) = 1650 / (2 × 28.27) = **29.18 MPa**; SF vs 600 MPa shear yield = **20.56**.
- Bearing: σ_b = F / (d × t) = 1650 / (6 × 10) = **27.50 MPa**.
- Conservative bending (moment on pin treated as M/2 over half-section): σ = (M/2) / (π d³ / 32) = 8250 / 21.21 = **389.05 MPa**; SF vs 1000 MPa yield = **2.57**.
- Result: **PASS**. The bending idealisation is conservative; pin clearance/impact loading, stress concentration at retaining grooves, and fretting are not modelled.

### 3.4 Fasteners and bracket

- M3 × 10 A2-70, 4 per leg mount, impact leg load 165 N → 41.25 N/screw; τ = 41.25 / 5.03 = **8.20 MPa**; SF = 260 / 8.20 = **31.7**. PASS. Preload, joint slip, and loosening under vibration are addressed by threadlocker/Nord-Lock and witness marks (planned inspection), not by this stress check.
- 7075-T6 coxa bracket lug (6 mm thick, Ø6 pin): bearing σ = 165 / (6 × 6) = 4.58 MPa vs 400 MPa allowable → SF **87.3**. PASS. Bracket global bending/thread pull-out is not explicitly checked and is carried in OA-08 FEA.

### 3.5 0.5 m drop energy balance

| Energy sink | Calculation | Energy |
| :--- | :--- | ---: |
| Drop energy | 2.0 kg × 9.81 × 0.5 m | 9.810 J |
| Six foot-pad compressions | 6 × ½ × 165 N × 12 mm | 5.940 J |
| Leg elastic bending (6 legs, femur + tibia tip deflections) | 6 × ½ × 165 N × (1.984 + 4.545) mm | 3.232 J |
| Residual to chassis/bumper/other deformation | 9.810 − 5.940 − 3.232 | 0.638 J (6.5 %) |

- Result: **PASS** (positive residual, no energy deficit). A 0.638 J residual absorption by the chassis/bumpers is plausible but not demonstrated; the foot-pad stroke and leg bending are linearised and the simultaneous six-leg equal-load assumption is optimistic for corner/edge drops. Real 6-orientation × 10-cycle drop validation remains OA-04/OA-08.

## 4. Summary and open actions

| Case | SF / margin | Criterion | Status |
| :--- | :---: | :---: | :--- |
| Chassis plate deflection | 0.432 mm | ≤ 0.5 mm | PASS |
| Chassis plate stress SF | 64.8 | ≥ 2.0 | PASS |
| Femur tube impact SF | 2.90 | ≥ 2.0 | PASS |
| Tibia tube impact SF | 2.20 | ≥ 2.0 | PASS |
| Joint pin bending SF | 2.57 | ≥ 2.0 | PASS |
| Joint pin shear SF | 20.6 | ≥ 2.0 | PASS |
| M3 fastener shear SF | 31.7 | ≥ 2.0 | PASS |
| Coxa bracket bearing SF | 87.3 | ≥ 2.0 | PASS |
| Drop energy residual | +0.638 J | ≥ 0 J | PASS |

**Limitations/open actions:** closed-form checks only; no FEA, modal, fatigue, buckling, bolted-joint preload/slip, bond-line, composite damage, or transient drop analysis. Detailed FEA and physical drop/vibration tests are OA-08/OA-04. The 0.638 J residual (6.5 %) means the drop energy closure is sensitive to pad stroke (12 mm assumed) and leg joint compliance; the foot-pad stroke is a design requirement on the TPU pad, not a tested property.
