# P3 Tolerance Stack Report

- **Baseline:** P3-RevA (2026-12-18)
- **Implementation:** [`../analysis/run_p3_analysis.py`](../analysis/run_p3_analysis.py) → `analyze_tolerances`; inputs in [`../data/design_parameters.json`](../data/design_parameters.json) → `tolerance_inputs`; exported to [`../data/tolerance_stack.csv`](../data/tolerance_stack.csv)
- **Method:** Worst-case linear stack (sum of absolute contributor tolerances) and statistical root-sum-square (RSS) for reference. No Monte Carlo or measured process-capability data exists at P3. Worst-case is the acceptance basis.

## 1. Input tolerance basis

- General machining: ISO 2768-m unless noted; critical fits ISO 2768-f / H7 / 6h6 as called out on reference drawings.
- Printed prototype parts: ±0.3 mm or ±0.3 % (larger of) baseline; reamed or drilled fits controlled by post-processing. Printed-part tolerances are **not** used as release fits in safety-critical stacks; production parts are machined or moulded with the tolerances below.
- Bearing 6 × 12 × 4 mm sealed bearing width tolerance ±0.01 mm (supplier class assumption to confirm).
- Joint backlash allocation 0.3° per joint (gear/mesh/bearing play); not yet measured.
- Cell envelope tolerance ±0.1 mm (purchased ER14505-class cell); reamed bore 14.70 ± 0.05 mm.
- Marker height contributors: base 4.0 ± 0.1, lower 100.0 ± 0.3, upper 130.0 ± 0.3, hinge offset 1.0 ± 0.2 mm.
- Latch pawl protrusion contributors: pawl ±0.1, cell slot position ±0.15, lever pivot ±0.05, bracket ±0.1 mm.

## 2. Stack results

| Stack | Description | Nominal | Worst-case tolerance | Worst min…max | RSS tolerance | RSS min…max | Spec limits | Result |
| :--- | :--- | ---: | ---: | :---: | ---: | :---: | :---: | :--- |
| **TOL-001** | Leg joint axial play = housing depth 7.56 ± 0.02 − bearing width 7.0 ± 0.01 − shim 0.50 ± 0.02 | 0.060 mm | ±0.050 mm | 0.010…0.110 mm | ±0.030 mm | 0.030…0.090 mm | 0.00…0.12 mm | **PASS** |
| **TOL-002** | Foot position radial repeatability: mount 0.05, femur length 0.15, tibia length 0.20, coxa-yaw backlash 0.707, femur backlash 0.759, tibia backlash 0.105 mm | 0.000 mm | ±1.971 mm | −1.971…+1.971 mm | ±1.073 mm | −1.073…+1.073 mm | ±3.0 mm | **PASS** |
| **TOL-003** | Sensor-node cell bore diametral clearance = bore 14.70 ± 0.05 − cell 14.50 ± 0.10 | 0.200 mm | ±0.150 mm | 0.050…0.350 mm | ±0.112 mm | 0.088…0.312 mm | 0.05…0.40 mm | **PASS** |
| **TOL-004** | Marker standing height = base 4.0 + lower 100.0 + upper 130.0 + hinge 1.0 (tolerances 0.1/0.3/0.3/0.2) | 235.0 mm | ±0.90 mm | 234.1…235.9 mm | ±0.480 mm | 234.52…235.48 mm | ≥ 200 mm (max 240) | **PASS** |
| **TOL-005** | Payload latch pawl protrusion = pawl ±0.1, cell slot ±0.15, lever pivot ±0.05, bracket ±0.1 | 1.20 mm | ±0.40 mm | 0.80…1.60 mm | ±0.212 mm | 0.988…1.412 mm | 0.60…1.80 mm | **PASS** |

## 3. Stack derivations and notes

### TOL-001 — joint axial play
Nominal = 7.56 − 7.0 − 0.50 = 0.06 mm. Worst-case = 0.02 + 0.01 + 0.02 = 0.05 mm → 0.01–0.11 mm, inside the 0–0.12 mm target (no preload loss, no binding). RSS = √(0.02² + 0.01² + 0.02²) = 0.03 mm. This keeps the bearing captured without axial clamp distortion; a 0.5 mm shim selected from 0.48/0.50/0.52 mm grades can hold the nominal if supplier width varies.

### TOL-002 — foot position radial repeatability
Backlash angular contributions are linearised at the nominal stance posture: coxa yaw at radius (200 − 65) = 135 mm → 135·sin(0.3°) = 0.707 mm; femur at effective 145 mm → 145·sin(0.3°) = 0.759 mm; tibia at 20 mm out-of-plane lever → 20·sin(0.3°) = 0.105 mm. Length and mount contributors add linearly: 0.05 + 0.15 + 0.20 + 0.707 + 0.759 + 0.105 = 1.971 mm ≤ 3.0 mm. RSS = 1.073 mm. The 3 mm target supports the ≤ 0.15 m site-placement error with margin for localization; the stack does not include foot-pad compliance, ground slope, or leg-flexure deflection (additional 0.45 mm tibia operating deflection), which are P6/P9 calibration items.

### TOL-003 — cell bore clearance
Worst-case clearance = 0.20 ± 0.15 = 0.05…0.35 mm, inside 0.05–0.40 mm; the lower bound equals the 0.05 mm minimum so a cell at maximum material and a bore at minimum material can still slide with the specified 0.02 J guide spring (0.4 N average over 25 mm), but friction sensitivity is high. The 0.05 mm lower bound has **zero margin**; production reaming and cell incoming inspection are critical (DFM/DFA open item for process capability). At the upper bound 0.40 mm, cell rattle in the guide is constrained by the cell guide length and end stop; vibration test is required (OA-04).

### TOL-004 — marker standing height
Worst-case minimum 235.0 − 0.9 = 234.1 mm, far above the 200 mm requirement, giving 34.1 mm margin for ground unevenness and hinge take-up. The stack is intentionally generous because the mast sections are cut/extruded parts with ±0.3 mm tolerance.

### TOL-005 — latch pawl protrusion
Worst-case minimum protrusion 1.20 − 0.40 = 0.80 mm ≥ 0.60 mm minimum; the shear capacity in the payload report uses the nominal 1.2 mm (4.8 mm² two-pin area), so even at minimum protrusion the area is 3.2 mm² → 160 N capacity, still SF 9.0 under 30 g shock (60.5 g cell → 17.8 N). Worst-case maximum 1.60 mm remains within the 1.8 mm slot clearance; the lever return spring must overcome 0.15 N friction and cell-slot drag (accounted in actuation margin 0.40 N).

## 4. Limitations and actions

- Tolerance values are design allocations, not measured process capabilities; supplier bearing and cell tolerance classes must be confirmed (OA-02).
- No formal GD&T stack with bonus tolerance/MMC, thermal expansion, or wear growth is calculated; worst-case linear is conservative for independent contributors but does not cover wear/backlash growth over life.
- Worst-case foot error 1.97 mm and marker height are analytic; no first-article measurement exists. First-article inspection (CMM/plug gauge) is defined in the [metal parts specification](../manufacturing/metal_parts_specification.md) and remains unexecuted.
- TOL-003 has zero margin at the minimum clearance; production process capability study (reamed bore Cpk) is required before design freeze (OA-07).
