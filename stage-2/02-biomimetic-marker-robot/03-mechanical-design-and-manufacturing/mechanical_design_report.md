# P3 Mechanical Design Report

- **Baseline:** P3-RevA (2026-12-18)
- **Status:** Complete for CDR input — analytical reference design and CAD-as-code geometry; not released for production
- **Source of truth:** [`data/design_parameters.json`](../data/design_parameters.json)
- **Related:** [kinematics and gait](../kinematics_and_gait/kinematics_gait_report.md), [structural analysis](../structural/structural_analysis_report.md), [BOM and mass](../bom/bom_and_mass_budget.md), [tolerance stack](../tolerance/tolerance_stack_report.md), [payload retention/release](../payload/payload_retention_release_report.md), [print profiles](../manufacturing/print_profiles.md), [metal specification](../manufacturing/metal_parts_specification.md), [DFM/DFA review](../manufacturing/dfm_dfa_review.md)

## 1. Design summary

The P3 mechanical baseline is a 2.0 kg-class, 300 × 250 × 180 mm stowed hexapod with six identical 3-DOF leg modules, an 8-cell payload cassette (4 visible markers + 4 sensor nodes nominal), a 2.0 mm quasi-isotropic CFRP lower shear plate, 7075-T6 hardpoints and coxa brackets, roll-wrapped CFRP leg tubes with bonded 7075-T6 end fittings, and printed engineering-polymer covers, guides, guards, gaskets, marker bodies and foot pads. All 18 printed parts are defined as code and exported as binary STL; metal parts have reference SVG drawings and a manufacturing specification.

P3 refines the P2 concept in three areas:

1. **Leg geometry:** the 65 mm radial coxa-axis offset is included and the nominal stance radius is increased from the P2 planar 155 mm estimate to **200 mm** so that the complete 100 mm-stride tripod cycle with a 20 mm CoM offset retains **36.70 mm** static margin (target ≥ 30 mm). The resulting maximum reach utilisation is 81.7 % of 255 mm, below the P2 far-stroke value of 90.3 % because the foot circle was widened.
2. **Structure and materials:** the lower chassis plate is a 2.0 mm quasi-isotropic CFRP shear plate (effective modulus factor 0.5, E_eff = 35 GPa) with six 7075-T6 coxa brackets, a 7075-T6 upper hardpoint ring, and a 7075-T6 payload cassette frame. Leg tubes are 12 × 10 mm CFRP; joint pins are 6 mm 17-4PH H900; pivot bearings are 6 × 12 × 4 mm sealed thin-section bearings.
3. **Payload mechanism:** the normally-closed two-pin pawl latch is retained, sized in POM-equivalent shear for 30 g shock (SF 13.5), released by a bounded one-hot micro-solenoid pulse through the single placement gate, with a 25 mm guide ejection stroke and ≤ 0.05 J stored spring energy per marker.

The P3 geometry supersedes the P2 planar 155 mm foot-circle reference in [mechanical_architecture.md](../../02-architecture/mechanical-architecture/mechanical_architecture.md) for detailed design; P2 remains the historical architecture baseline, and the P3 [BOM and mass budget](../bom/bom_and_mass_budget.md) supersedes the P2 mass allocation for mechanical mass roll-up. Power, energy, and thermal allocations remain P2/P4.

## 2. Coordinate system and architecture

- Body frame origin at the chassis geometric centre at ground level; +X forward, +Y left, +Z up (unchanged from P2).
- Coxa pitch axes at z = 105 mm on a 65 mm radius, azimuths FL 30°, FR −30°, ML 90°, MR −90°, RL 150°, RR −150°.
- Femur 110 mm, tibia 145 mm, max reach 255 mm, min reach 35 mm; joint limits coxa yaw ±45°, femur pitch −20…100°, tibia pitch −160…−30°.
- Tripod gait groups A = {FL, RL, MR}, B = {FR, RR, ML}, period 0.6 s, nominal stride 100 mm, swing lift 30 mm.
- Stowed envelope target 300 × 250 × 180 mm; ground clearance 60 mm (requirement ≥ 40 mm); chassis stack height 34 mm.

## 3. Subsystem description

### 3.1 Chassis and hardpoints

| Item | Description | Material / process | Qty | Mass each (g) |
| :--- | :--- | :--- | :---: | ---: |
| PRT-MET-001 | Lower shear plate 170 × 140 × 2.0 mm with lightening cut-outs, six coxa hardpoint patterns on R65.0, electronics payload-frame mounts | CFRP quasi-isotropic, waterjet/CNC routed, sealed edges | 1 | 58.0 |
| PRT-MET-002 | Coxa mounting bracket 24 × 22 × 14 mm, Ø6 H7 pin bore, 4× M3 tapped | 7075-T6, CNC milled, hard anodise Type III | 6 | 9.0 |
| PRT-MET-003 | Upper hardpoint ring 120 × 90 × 6 mm with 90 × 60 × 4 mm electronics pocket | 7075-T6, CNC milled, chem film | 1 | 28.0 |
| PRT-MET-004 | Payload cassette frame 156 × 126 × 4 mm, 8 cell bays (4 columns × 2 stacked), latch pivots | 7075-T6, CNC milled, chem film | 1 | 18.0 |
| PRT-MET-005 | Fastener and joint-pin kit: M2.5/M3 A2-70 screws, washers, threadlocker, 18× Ø6 × 30 17-4PH pins, dowels | Purchased + CNC turned | 1 kit | 18.0 |
| PRT-MET-009 | Joint bearings 6 × 12 × 4 mm sealed | SS 440C / PTFE seals, purchased | 18 | 1.4 |

The lower plate carries in-plane leg shear and out-of-plane electronics/payload load; the 7075 ring stiffens the electronics bay and provides the SoC heat-spreader interface; the payload frame bolts to the ring and carries the eight cell guides and latch levers. The 30 N central effective load and 140 mm simply supported span are a conservative deflection screen (Section 4).

### 3.2 Leg module (×6 identical)

| Item | Description | Material / process | Qty per leg | Mass each (g) |
| :--- | :--- | :--- | :---: | ---: |
| PRT-MET-006 | Femur tube Ø12 × Ø10 × 110 mm | CFRP roll-wrapped, cut + bond | 1 | 5.89 |
| PRT-MET-007 | Tibia tube Ø12 × Ø10 × 145 mm | CFRP roll-wrapped, cut + bond | 1 | 7.76 |
| PRT-MET-008 | End-fitting set (femur hip/knee and tibia knee/foot, bonded and cross-pinned) | 7075-T6, CNC turning/milling, hard anodise + insulating primer | 1 set | 3.95 |
| PRT-MET-009 | Sealed joint bearings | SS 440C, 6 × 12 × 4 mm | 3 | 1.4 |
| PRT-001 | Compliant foot pad with blunt geometry and 12 mm compliant stroke | TPU 95A prototype / moulded production | 1 | 8.171 (solid STL) |
| PRT-002 | Leg controller service cover | PA-CF prototype / SLS-MJF pilot | 1 | 1.431 (solid STL) |
| PRT-ACT-001 | Integrated joint actuator (BLDC + planetary + encoder), allocation | Supplier unit | 3 | 25.0 allocation |

Joint pivots use a 6 mm pin through 7075-T6 lugs and a 6 mm bore sealed bearing; each actuator gearbox carries its own output bearing. The 65 mm coxa offset places the coxa yaw axis on the chassis hardpoint; the foot pad is the only ground contact and its TPU rib pattern limits contact pressure and rebound. The P3 CAD geometry does not model the actuator envelope or cable routing; envelope clearance is an integration check at CDR/P5.

### 3.3 Payload cassette and cells

| Item | Description | Material / process | Qty | Mass each (g) |
| :--- | :--- | :--- | :---: | ---: |
| PRT-008 | Cell guide, keyed low-friction channel, 150 mm cell length | PA-CF prototype / POM production | 8 | 0.936 (solid STL) |
| PRT-009 | Normally-closed spring latch lever with two Ø2 pawl pins, 1.2 mm nominal protrusion | PA-CF prototype / POM production | 8 | 1.047 (solid STL) |
| PRT-PAY-001 | Low-power latch micro-solenoid (≤ 0.5 A, ≤ 1.0 s pulse) | Purchased | 8 | 3.8 allocation |
| PRT-PAY-002 | Cell presence/lock sensor + harness | Purchased | 8 | 1.5 allocation |
| PRT-PAY-003 | Latch pin, return spring, guide spring set (guide spring 0.02 J) | SS / music wire | 8 | 1.0 allocation |
| PRT-007 | Payload bay gasket (prototype fit check) | TPU 95A prototype / moulded silicone production | 1 | 9.478 (solid STL) |

Cell envelope is 150 × 30 × 16 mm (two stacked layers of 4 bays); each cell is 56.25 g nominal, with the sensor node as worst case at 60.35 g BOM mass (60.5 g allocation). The solenoid drives the latch lever about a Ø2.6 pivot; the lever protrudes 1.2 mm into the cell slot at two pins and is held by a 0.35 N return spring. Release requires the latch rail AND gate plus arm switch and the single `SM-PG-001` release chain. The cell exits under a 0.02 J guide spring over 25 mm; the hinge spring (0.03 J) is internal to the marker and deploys the mast after the cell is clear, so it does not react against the robot body. Detailed mechanics and margins are in [payload retention/release](../payload/payload_retention_release_report.md).

### 3.4 Markers and sensor nodes

Both payload types are visible, recoverable, blunt, non-hazardous units with the same 150 × 30 × 16 mm cell envelope; the sensor-node body carries an ER14505-class Li-SOCl2 primary cell (Ø14.5 ± 0.1 × 50.5 mm, 19 g) in a reamed Ø14.70 ± 0.05 mm bore.

| Item | Description | Material / process | Qty | Unit mass (g) |
| :--- | :--- | :--- | :---: | ---: |
| PRT-010 | Marker base plate, 4 mm thick, blunt corners, high-visibility surface | ASA prototype / moulded production | 4 | 15.752 printed |
| PRT-011 | Marker lower body, 100 mm section with retro-reflective band groove | ASA | 4 | 17.263 printed |
| PRT-012 | Marker upper mast, 130 mm section with hinge spring pocket | ASA | 4 | 10.947 printed |
| PRT-PAY-004 | Marker hardware kit: hinge pin, springs (≤ 0.03 J hinge), reflective band, ID label, feet | Purchased/assembly | 4 | 8.04 allocation |
| PRT-013 | Sensor-node body with ER14505 bore and keyed latch slot | ASA prototype / SLS-MJF pilot / moulded production | 4 | 14.140 printed |
| PRT-014 | Sensor-node cap | ASA | 4 | 1.869 printed |
| PRT-015 | Sensor-node mast lower | ASA | 4 | 4.951 printed |
| PRT-016 | Sensor-node mast upper | ASA | 4 | 6.470 printed |
| PRT-018 | Sensor-node cap gasket (prototype) | TPU 95A / moulded silicone production | 4 | 0.298 printed |
| PRT-BAT-004 | Li-SOCl2 ER14505-class primary cell, 3.6 V 2.4 Ah class | Purchased sealed cell | 4 | 19.0 allocation |
| PRT-PAY-005 | Sensor-node electronics, antenna, screws, seal | PCB assembly / RF / SS | 4 | 13.62 allocation |

Marker standing height is 4 + 100 + 130 + 1 = 235 mm nominal, worst-case stack minimum 234.1 mm (≥ 200 mm). The marker printed mass is 43.962 g + 8.04 g hardware = 52.00 g; the sensor node is 27.728 g printed + 19.0 g cell + 13.62 g electronics = 60.35 g. Both are below the 56.25 g nominal / 60.5 g allocation used in P2 when averaged (4 × 52.00 + 4 × 60.35 = 449.4 g). The visible mast, reflective band, identification label and recoverable base satisfy marker visibility/recoverability; nothing is buried or camouflaged.

### 3.5 Covers, guards, seals, E-stop and arm switch

| Item | Description | Material / process | Qty | Mass each (g) |
| :--- | :--- | :--- | :---: | ---: |
| PRT-003 | Exterior service panel cover with gasket land | ASA prototype / moulded production | 1 | 15.700 |
| PRT-004 | Guarded E-stop ring, prevents accidental actuation but allows deliberate press | PA-CF prototype / SLS-MJF pilot | 1 | 5.366 |
| PRT-005 | Keyed arm-switch guard | PA-CF | 1 | 6.064 |
| PRT-006 | Visible status light diffuser | PETG translucent prototype / moulded PC production | 1 | 1.520 |
| PRT-017 | Replaceable impact bumper ×2 | TPU 95A prototype / moulded TPU production | 2 | 5.676 |
| PRT-EST-001 | E-stop switch + contact block, dual-channel safety loop | Purchased industrial switch assembly | 1 | 12.0 allocation |
| PRT-EST-002 | Keyed arm switch + hardware, in latch rail AND gate | Purchased switch assembly | 1 | 8.0 allocation |
| PRT-MISC-001 | Seals, ePTFE breather membrane, labels, witness marks | Purchased | 1 kit | 12.0 allocation |

The E-stop and arm switch are externally accessible behind guards; the arm switch is a physical key-operated series element in the latch rail AND gate. The ePTFE breather equalises pressure without water ingress; prototype FDM gaskets are for fit checks only, and production gaskets are compression-moulded silicone/TPU (OA-07). IP67 is not demonstrated at P3.

## 4. Structural screens (summary)

Closed-form screens from `run_p3_analysis.py` (all pass, SF ≥ 2.0; details in [structural analysis](../structural/structural_analysis_report.md)):

| Check | Load case | Result | Limit / allowable |
| :--- | :--- | :--- | :--- |
| CFRP lower plate deflection | 30 N central load, 140 mm span, E_eff 35 GPa | 0.432 mm | ≤ 0.5 mm |
| CFRP lower plate bending stress | Same | 9.27 MPa | 600 MPa, SF 64.8 |
| CFRP tibia tube impact | 165 N cantilever, 145 mm | 272.4 MPa, SF 2.20 | ≥ 2.0 required |
| CFRP femur tube impact | 165 N cantilever, 110 mm | 206.6 MPa, SF 2.90 | ≥ 2.0 |
| Joint pin Ø6 17-4PH H900 | 16.5 N·m joint impact moment, 10 mm lug span | 389 MPa bending, SF 2.57; shear SF 20.6 | ≥ 2.0 |
| M3 A2-70 coxa fasteners (×4 per leg mount) | 165 N impact leg load | 8.2 MPa shear, SF 31.7 | ≥ 2.0 |
| 7075-T6 coxa bracket bearing | 165 N impact leg load | 4.58 MPa, SF 87.3 | ≥ 2.0 |
| 0.5 m drop energy | 2.0 kg, 6 orientations, 10 cycles | 5.94 J pads + 3.23 J leg elastic; 0.64 J (6.5 %) residual to chassis/bumpers | ≥ 0 residual |

These are hand calculations, not FEA; stress concentrations, composite lay-up details, fatigue, fastener preload/embedding, and dynamic drop transient are unmodelled (OA-08).

## 5. CAD-as-code and geometry outputs

- `cad/generate_stls.py` builds each printed part as a 2.5D prismatic profile (2D polygon with circular holes, ear-clip triangulation, top/bottom caps, extruded side walls) using only the Python standard library.
- 18 part definitions produce 67 printed units per robot. The manifest records triangle/vertex counts, bounding boxes, volume, surface area, solid mass (density × volume, conservative upper bound), watertight/manifold/outward-normal/single-shell flags, build-volume fit, STL SHA-256 and byte size.
- All 18 STLs are watertight, edge-manifold, single-shell, outward-oriented and fit the 220 × 220 × 250 mm printer envelope. Total solid volume is 114 693.538 mm³.
- Known simplifications: parts are prismatic extrusions — ribs, draft, fillets, snap features, screw bosses and internal channels are not represented in the STL; mass is a solid upper bound; no actuator, harness, or bearing geometry is included. Production CAD with full 3D features is a CDR/P5 follow-up; the current outputs meet the P3 CAD-as-code/STL reproducibility and mesh-validity requirement.

## 6. Manufacturing and assembly strategy

- **Machined metal:** 7075-T6 coxa brackets, upper ring, payload frame, end fittings, joint pins, with 3-axis accessible features, standard tools, datum A on mounting faces, H7/6h fits and documented inspection (see [metal parts specification](../manufacturing/metal_parts_specification.md)).
- **Composite:** 2.0 mm quasi-isotropic CFRP lower plate (routed, sealed edges) and roll-wrapped 3K twill CFRP tubes bonded to 7075-T6 end fittings with structural epoxy, abrasion preparation, insulating primer to limit galvanic coupling, and cross-pins; 500 N bond proof sample per lot.
- **Additive prototype:** all 18 polymer parts have complete print profiles (material, process, nozzle 0.4 mm, layer height 0.16–0.24 mm, 3–5 walls, infill 25–100 %, orientation, supports, temperatures, drying, post-processing) in [print profiles](../manufacturing/print_profiles.md) and `data/print_profiles.csv`. No slicer or G-code was produced.
- **Production path:** after design freeze, PA-CF parts move to SLS/MJF PA12 or POM injection moulding where wear/fit matters (guides, latches), ASA covers/markers to injection moulding, TPU/silicone gaskets, pads and bumpers to compression moulding. Draft, gate, tooling, and cost review is OA-07; no mould tooling is released.
- **Assembly:** six identical leg modules; positive-locked fasteners (threadlocker + witness marks, torque table in metal specification); serialised payload cassette and marker IDs; functional checks for latch return, cell presence, arm-switch gate and E-stop loop. Build traveller and acceptance test detail are carried to P5/P9; P3 defines the mechanical torque/fit/inspection requirements.
- **DFM/DFA:** 16 checks recorded in `data/dfm_dfa_checks.csv` and reviewed in [DFM/DFA review](../manufacturing/dfm_dfa_review.md): 12 PASS, 4 OPEN (supplier mass/load data, moulding draft/tooling, seal/lubricant compatibility, hot-ambient derating).

## 7. Interfaces and consistency with P2

- **Mechanical interfaces:** leg modules mount to six coxa hardpoints on R65.0; payload cassette frame mounts to the upper ring and lower plate; covers seal to the gasket land; E-stop/arm switch are external guarded controls. The ICD mechanical interface definitions (ICD-001…ICD-007) remain unchanged; the P3 geometry adds dimensions and tolerances.
- **Payload/interlock interface:** cell presence/lock sensors, one-hot latch pulse, bounded 1.0 s / 0.5 A pulse, release confirmation ≤ 2.0 s, and the physical arm switch in the latch rail AND gate are unchanged from P2 `SM-PG-001` and ICD-022…ICD-027. No second release path exists.
- **Mass and power:** the P3 BOM closes at 1.9816 kg including 449.4 g payload (22.68 %); the 25 g/unit actuator allocation (450 g) and avionics/battery allocations remain unverified supplier assumptions (OA-02). Gait peak torque 1.83 N·m exceeds the P2 1.2 N·m continuous target and is carried as OA-05. The +55 °C thermal conflict (OA-01) is unaffected by P3 except for the added 7075-T6 heat-spreading ring/plate, which is not thermally analysed until P4.

## 8. Limitations

- No CAD kernel (OpenSCAD/FreeCAD), FEA solver, or slicer is installed; P3 uses stdlib geometry and closed-form calculations. No mesh convergence, contact, buckling, composite failure, fatigue, or modal analysis exists.
- STL parts are simplified 2.5D extrusions and do not include ribs, bosses, draft, fillets, or sealing details; they demonstrate reproducible CAD-as-code and print profiles, not production-ready 3D CAD.
- Reference drawings are simplified dimensioned sheets marked NOT RELEASED FOR PRODUCTION; final CAM drawings, GD&T, and first-article inspection require a CAD/CAM toolchain.
- No physical prototype, print coupon, bond sample, drop, vibration, sealing, or life test has been executed. All such evidence remains planned under OA-04/OA-07/OA-08.
