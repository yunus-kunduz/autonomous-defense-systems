# Industrial Manufacturing and 3D-Printing Strategy (Preliminary, P1)

- **Baseline:** P1 (2026-12-18)
- **Scope:** Preliminary manufacturing, material, DFM/DFA, and additive-manufacturing strategy for the biomimetic marker robot. Detailed CAD, drawings, STL/G-code outputs, tolerances, and cost estimates are produced in P2/P3 and reviewed at PDR/CDR.
- **Status:** Strategy and process definition only. No part has been machined, printed, assembled, or tested. No supplier is engaged and no production-readiness claim is made.

## 1. Product and production assumptions

- Single industrial product baseline, not a mandatory swarm. Production is planned as:
  1. **Engineering unit (EV-01):** machined/printed prototype for fit, kinematics, and payload-mechanism verification.
  2. **Design-verification units (DV-01…DV-03):** refined units for environmental, EMC, drop, endurance, and payload-release testing.
  3. **Pilot batch (10–100 units):** reproducible build with work instructions, first-article inspection, serial/lot traceability, and supplier quality.
- Target envelope: 20–30 cm class hexapod, 1.0–2.0 kg including 6–12 markers/sensor nodes (20–30% payload), 18 leg DOF, sealed IP67 enclosure when closed.
- Structural concept: 7075-T6 aluminium chassis plates and joint brackets, carbon-fibre composite tubes/plates where stiffness-per-mass matters, engineering-polymer (PA12/PA-CF/TPU) covers, seals, and non-structural brackets. Safety-critical load paths are metal or composite, not printed polymer.
- Manufacturing must support field service: replaceable legs/feet, battery, payload cassette, seals, and marker cells with standard tools.

## 2. Manufacturing process tree

```text
Customer / mission requirements
        │
        ▼
Design baseline (P2/P3)
  ├── CAD-as-code (OpenSCAD/Python) + parametric assembly
  ├── FEA / kinematics / tolerance stack
  ├── DFM/DFA/DfAM review
  └── BOM + drawing/specification package
        │
        ├───────────────────────────────┬───────────────────────────────┐
        ▼                               ▼                               ▼
METAL PARTS                      POLYMER / COMPOSITE PARTS        ELECTRONICS
  ├── 7075-T6 CNC milling          ├── FDM prototype (PLA/PETG/       ├── PCB design (KiCad-class)
  │   (plates, hip/femur/tibia      │   ABS/ASA/PA-CF/TPU)           ├── PCB fabrication (4–6 layer)
  │   brackets, cassette)          ├── SLS/MJF PA12 pilot parts      ├── SMT/PCBA + AOI/X-ray
  ├── CNC turning (shafts,         ├── SLA tough-resin fine parts    ├── conformal coating
  │   bushings, standoffs)         ├── TPU gaskets/bumpers           ├── cable/harness assembly
  ├── laser cutting/bending        ├── CFRP tube/plate (roll-wrap    └── ICT/FCT + EMC pre-check
  │   (sheet brackets, guards)     │   or prepreg layup)
  ├── DMLS/SLM (complex brackets,  └── bonded inserts / heat-set
  │   AlSi10Mg/Ti6Al4V)                threaded inserts
  ├── deburr, anodize/passivate
  └── CMM/visual/thread inspection
        │                               │                               │
        └───────────────────────────────┴───────────────────────────────┘
                                        ▼
                              SUBASSEMBLY
  ├── Leg module (actuator + gearbox + bearing + encoder + foot)
  ├── Chassis module (plates, standoffs, seals, cable routing)
  ├── Payload cassette (cells, latch, presence/lock sensors, interlock)
  ├── Avionics module (MCU board, SoC module, power board, radio)
  └── Battery pack (cells, BMS, fuse, connector, thermal pad)
                                        │
                                        ▼
                              INTEGRATION & TEST
  ├── Fit check / wiring continuity / torque audit
  ├── Sensor calibration (IMU, joints, camera, LiDAR/ToF)
  ├── Payload-cell map and interlock test (non-releasing test fixture)
  ├── IP67 leak test, insulation/hipot, functional self-test
  ├── Acceptance test record + serial/lot marking
  └── Packaging / shipping (battery transport rules)
```

## 3. Material and process selection matrix

| Part family | Baseline material | Process | Why | Key controls |
| :--- | :--- | :--- | :--- | :--- |
| Chassis plates, hip/femur brackets, payload cassette frame | 7075-T6 aluminium | 3/4/5-axis CNC milling; deburr; Type II/III anodize | High strength-to-weight, fatigue resistance, dimensional stability, repairable | Material certificate, grain direction, corner radii, thread depth, anodize thickness, CMM critical dimensions |
| Leg links/tubes | Carbon-fibre composite (3K twill/epoxy roll-wrapped tube) with bonded aluminium end fittings | Cut, bond, cure, inspect | Stiffness per mass, damping, replaceable | Fibre orientation, bond-line control, surface prep, cure schedule, tap test/visual, proof load |
| Shafts, pins, bushings, standoffs | 7075-T6, 304/316 stainless, bronze/PTFE-lined bushings | CNC turning; passivation for stainless | Wear/corrosion resistance, precise fit | Diameter/tolerance, surface finish, hardness, fit class, lubrication |
| Joint bearings | Sealed miniature ball bearings (for example 683/688ZZ class) or polymer bushings | Purchased standard part | Low friction, dust resistance, replaceability | Supplier cert, clearance, seal integrity, contamination control |
| Fasteners | A2/A4 stainless or 12.9 black-oxide socket screws; brass heat-set inserts / helical inserts in polymer | Purchased; torque-controlled assembly | Positive locking, serviceability, corrosion control | Threadlocker spec, torque values, insert pull-out test, fastener lot traceability |
| Covers, sensor housings, marker-node shells | PA12 (SLS/MJF) for pilot parts; PA-CF or PETG/ASA (FDM) for prototypes; PC/ABS injection molding at scale | Additive first; injection molding after design freeze | Complex geometry, integrated features, low tooling cost at low volume | Layer orientation, wall thickness, dimensional tolerance, UV/creep, gasket groove, post-processing |
| Gaskets, bumpers, feet | TPU 95A (FDM) or compression-moulded silicone | FDM prototype; production tooling later | Sealing, vibration isolation, grip | Shore hardness, compression set, print orientation, leak test |
| Marker stakes | 6061-T6 or 7075-T6 tube/rod with orange powder coat or anodize + retro-reflective band; blunt tip | CNC turning/milling; powder coat | Visible, durable, recoverable, non-injuring | Blunt geometry, coating adhesion, reflective class, pull-out/removal force, unique ID marking |
| Sensor-node housing | PA12/MJF or PC/ABS; potted electronics; primary lithium cell | SLS/MJF or injection molding; potting | Sealed, low-cost, recoverable | IP67, cell holder, potting voids, ID label, no energetic material |
| PCB | FR4 high-Tg, 4–6 layers, 1 oz copper, ENIG | Fabrication + SMT/PCBA | Signal integrity, EMC, thermal | Impedance control, stack-up, AOI/X-ray, ICT/FCT, conformal coat |
| Battery pack | Li-ion/Li-Po cells with BMS, fuse, thermal pad, sealed connector | Pack assembly + test | Energy density, safety, serviceability | Cell matching, UN 38.3/IEC 62133 external tests, BMS calibration, insulation/hipot |

## 4. Metal manufacturing

### 4.1 CNC milling (primary structural route)

- **Material:** 7075-T6 plate/bar, certified to a recognised standard; grain direction and flatness recorded.
- **Machines:** 3-axis for plates/covers; 4-axis for rotated features; 5-axis for complex hip/femur brackets if justified by tolerance or setup reduction.
- **Design rules:** minimum internal corner radius ≥ cutter radius (typically 1.5–3 mm); pocket depth-to-width ratio ≤ 3:1 where possible; wall thickness ≥ 0.8–1.2 mm for loaded walls; avoid sharp external corners; provide clamping tabs and fixture holes.
- **Tolerances (baseline, to be finalized in P3):** critical bearing bores H7/H8; shaft fits h6/g6; general dimensions ±0.1 mm; flatness 0.05 mm per 50 mm; hole position ±0.05 mm for mating patterns. Non-critical cosmetic dimensions ±0.2 mm.
- **Surface treatment:** deburr all edges; Type II anodize 10–15 µm (or Type III hard anodize on wear surfaces); mask threads/bearing bores; laser-mark serial/part ID.
- **Inspection:** first-article CMM for critical features, thread gauges, visual for burrs/cracks, hardness/material certificate review.

### 4.2 CNC turning

- Shafts, pins, standoffs, bushings, and marker-stake bodies.
- Achievable tolerance ±0.02 mm; surface finish Ra 0.8–1.6 µm on bearing/shaft seats.
- Use circlip grooves, flats, and keyways as needed; chamfer lead-ins; control runout ≤ 0.03 mm for rotating parts.

### 4.3 Sheet metal and laser cutting

- 1–2 mm 5052/6061 aluminium or 304 stainless for guards, brackets, and mounting plates.
- Laser cut + deburr + bend; bend radius ≥ material thickness; hole-to-bend distance ≥ 2× thickness.
- Use captive nuts/rivnuts or welded bosses where service access is limited; avoid blind fasteners in sealed volumes.

### 4.4 Metal additive manufacturing (DMLS/SLM)

- Use only where topology optimisation or internal channels justify it (for example complex hip brackets or heat-sink housings).
- Materials: AlSi10Mg (lightweight, good thermal), Ti6Al4V (high strength, wear), 316L (corrosion).
- Controls: build orientation, support removal, stress relief, HIP where required, surface finish, CT or destructive section for critical parts.
- Printed metal parts are not assumed fatigue-qualified; critical load paths require analysis and test in P3/P9.

### 4.5 Composite parts

- Roll-wrapped CFRP tubes for leg links or booms; bonded aluminium end fittings with surface abrade/clean/prime/adhesive (aerospace-grade structural epoxy).
- Bond overlap length ≥ 1.5× tube diameter; cure per adhesive datasheet; inspect bond line and tap-test; proof-load coupons and assemblies.
- Avoid drilled holes in highly loaded composite tubes; use bonded/clamped fittings or local reinforcement.
- Carbon dust is conductive and an inhalation hazard; machining/wet-sanding requires dust extraction and PPE.

### 4.6 Fasteners, bearings, and positive locking

- Prefer standard, replaceable hardware; avoid custom threads.
- Use threadlocker (medium-strength removable for service, high-strength for permanent joints) and torque seal on safety-critical fasteners.
- Positive locking: nylon-insert locknuts, Nord-Lock washers, safety wire where vibration is severe, or captive screws.
- Bearing seats: press fit or retained with shoulder + retaining compound; avoid preload that damages seals.
- Every safety-critical fastener has a specified torque, threadlocker, and inspection mark in the build traveller.

## 5. Polymer and 3D-printing manufacturing

### 5.1 Process selection

| Process | Typical material | Use | Minimum feature | Tolerance | Notes |
| :--- | :--- | :--- | :--- | :--- | :--- |
| FDM/FFF | PLA, PETG, ABS/ASA, PA-CF, TPU 95A | Prototypes, fixtures, low-volume covers, gaskets, feet | 0.4 mm nozzle; wall ≥ 1.2 mm; layer 0.16–0.28 mm | ±0.3 mm or ±0.3% (larger of) | Anisotropic; avoid loading across layer lines; PA-CF needs hardened nozzle and drying |
| SLS/MJF | PA12, PA11, TPU | Pilot-production covers, brackets, sensor-node housings, ducting | Wall ≥ 0.8–1.0 mm; feature ≥ 0.5 mm | ±0.2 mm or ±0.2% | Isotropic-ish, good for complex geometry; surface porous, needs sealing for IP67 |
| SLA/DLP | Tough/engineering resin | Fine features, prototypes, lens holders, gasket masters | Feature ≥ 0.2 mm; wall ≥ 0.6 mm | ±0.1–0.2 mm | Brittle unless tough resin; UV/weather aging; not for sustained load |
| Injection molding | PC/ABS, PA66-GF, TPU, silicone | Mass production after design freeze | Draft 1–2°, wall 1.5–3 mm | ±0.1–0.2 mm | Requires tooling investment; not planned before pilot-batch validation |

### 5.2 DfAM rules

- **Wall thickness:** FDM ≥ 1.2 mm (2–3 perimeters); SLS/MJF ≥ 0.8–1.0 mm; SLA ≥ 0.6 mm. Loaded bosses need ≥ 2× wall thickness.
- **Holes:** design undersize by 0.15–0.25 mm for FDM, 0.1–0.2 mm for SLS, then drill/ream critical holes. Use teardrop/oval holes for FDM overhangs.
- **Clearances:** 0.3 mm sliding clearance for printed mating parts; 0.15–0.2 mm snap-fit clearance; test coupons per material/printer.
- **Overhangs:** ≤ 45° from vertical without support; orient parts to put layer lines perpendicular to principal load; avoid supports in sealing grooves and bearing seats.
- **Inserts:** heat-set brass inserts for repeated fastening in FDM/PA-CF; ultrasonic inserts for injection-molded parts; design boss diameter ≥ 2× insert diameter and depth ≥ insert length + 0.5 mm.
- **Sealing:** printed surfaces are not sealing surfaces; use machined/faced sealing grooves, O-rings, gaskets, and a breather membrane. SLS parts need infiltration/sealing if used as a wet-side wall.
- **Marking:** embossed/engraved part number, revision, material, and print orientation code; serial/lot on a label or laser mark where possible.
- **Post-processing:** remove supports, sand/bead-blast, vapor-smooth (ABS/ASA only with controlled equipment), anneal if specified, inspect critical dimensions, test-fit.

### 5.3 Print profiles and reproducibility

For each printed part, P3 will version a print-profile record:

- printer model and nozzle diameter;
- material brand/type/batch and drying condition;
- layer height, line width, wall count, infill pattern/density;
- print orientation and support strategy;
- temperatures, cooling, speed;
- post-processing and annealing;
- measured critical dimensions and coupon test results.

The profile is stored as CSV/YAML alongside the CAD source, and generated G-code is kept out of version control when it is machine-specific (regenerate from the profile).

## 6. 3D-print output code plan (P3 deliverable)

The project will use **CAD-as-code** so that printable parts are reproducible without proprietary GUI files:

```text
03-mechanical-design-and-manufacturing/
├── cad/
│   ├── chassis.scad              # parametric chassis plate/stack
│   ├── leg_module.scad           # hip/femur/tibia/foot parametric parts
│   ├── payload_cassette.scad     # 6-12 cell cassette, latch, sensor pockets
│   ├── sensor_node.scad          # sealed sensor-node housing
│   ├── electronics_tray.scad     # MCU/SoC/power board mounting
│   └── parameters.yaml           # dimensions, clearances, material profiles
├── scripts/
│   ├── generate_stls.py          # headless OpenSCAD/Python STL export + manifest
│   ├── validate_meshes.py        # watertight, manifold, min-wall, bbox checks
│   └── generate_print_profiles.py
├── exports/
│   ├── stl/                      # generated STL files (versioned or release artefact)
│   ├── step/                     # optional STEP export for metal suppliers
│   └── print_profiles.csv        # per-part print parameters
└── drawings/
    ├── metal_parts/              # PDF/DXF drawings and specifications
    └── assembly/                 # assembly instructions and torque tables
```

**Output requirements:**

- Parametric source is the authority; STLs are generated artefacts with a manifest containing source hash, generator version, bounding box, triangle count, and watertight/manifold status.
- Every STL is checked for watertightness, self-intersection, minimum wall, and build-volume fit; failures block release.
- The script works headlessly; if OpenSCAD is unavailable, a Python mesh generator or pre-generated STL with a recorded limitation is used, and the limitation is stated in evidence.
- Print profiles and material certificates are linked to part revision and serial/lot.
- Metal parts receive 2D drawings with dimensions, tolerances, material, surface treatment, and inspection requirements; STEP files are provided to CNC suppliers.
- The P3 evidence report lists which parts were generated/validated and which remain supplier-dependent.

## 7. Electronics manufacturing

- **PCB:** 4–6 layer, high-Tg FR4, 1 oz copper, ENIG finish, controlled impedance for camera/LiDAR/radio interfaces; keep motor-drive and sensitive analog/RF domains separated; star ground and shielding cans where needed.
- **PCBA:** SMT with AOI and X-ray for BGA/QFN; ICT and functional test (FCT); conformal coating (acrylic or silicone) with connector masking; strain relief for cables.
- **Connectors:** keyed, locking, IP67-rated where exposed; avoid exposed pins; color/keys to prevent mis-mating; service loops.
- **Battery pack:** matched cells, spot-welded/nickel-strip or welded tabs, fuse, BMS, temperature sensor, thermal pad, flame-retardant wrap, sealed connector; pack-level charge/discharge/insulation test.
- **EMC:** motor leads twisted/shielded, ferrites/RC snubbers, filtered feedthroughs, enclosure bonding, and a pre-compliance test plan. External EMC chamber test is mandatory before any compliance claim.

## 8. Assembly, calibration, and acceptance test

1. **Incoming inspection:** material certificates, dimensional check of critical features, bearing/fastener lot check, PCB AOI, battery cell matching.
2. **Subassembly:** leg modules (actuator/gearbox/bearing/encoder/foot), chassis stack, payload cassette, avionics tray, battery pack, harness.
3. **Integration:** torque fasteners per table, route/secure cables, install seals, verify connector locking, install firmware/configuration.
4. **Calibration:** IMU bias/scale, joint zero/limits, foot force zero, camera intrinsics/extrinsics, LiDAR/ToF extrinsic, battery SoC, site-list/geofence load.
5. **Payload test:** cell map, presence/lock sensors, physical interlock, non-releasing test fixture, release confirmation (with a dummy marker in a safe fixture), one-marker-per-release and latch-out.
6. **Environmental/electrical:** IP67 leak test (pressure decay or immersion), insulation/hipot, ground bond, power-on self-test, thermal soak.
7. **Acceptance:** functional walk, obstacle stop, E-stop, watchdog, link loss, RTH/safe stop, log export; record serial, firmware hash, configuration hash, test results, operator, date.
8. **Packaging:** remove/isolate battery per transport rules, moisture barrier, shock padding, labels, and shipping documents.

## 9. Quality, traceability, and supplier control

- **Serialisation:** robot, leg module, payload cassette, battery pack, PCB assembly, and marker/sensor node carry unique serials/lots.
- **Build traveller:** records every operation, torque value, test result, and non-conformance.
- **Supplier qualification:** approved supplier list, ISO 9001 or equivalent preferred, material certificates, first-article inspection, periodic audits.
- **Non-conformance/CAPA:** quarantine, root-cause analysis, corrective action, re-inspection, and configuration record.
- **Calibration:** test equipment (torque wrench, calipers, CMM, leak tester, power supply, scope) calibrated and traceable.
- **Configuration management:** BOM/revision control, CAD/firmware/test-card versioning, change impact review, evidence hashes.
- **Pilot batch:** first-article inspection, process capability for critical dimensions, assembly fixtures, training, and yield tracking.

## 10. Production scale-up and limitations

- P1/P2 define the process; P3 produces the engineering CAD/STL and metal specifications; P9/P12 define inspection and external test evidence.
- Injection-mould tooling, die-casting, automated SMT line, and a certified production system are **not** part of this baseline. Pilot-batch quantities (10–100) use CNC, SLS/MJF, FDM, and manual/benchtop assembly.
- Cost, cycle time, tooling investment, supplier lead time, and production yield are not estimated at P1; they are P3/P12 deliverables.
- The product is not certified, qualified, or approved for any market. External environmental, EMC, battery, machinery-safety, radio, and field tests are required before any compliance or production claim.
- Any manufacturing change to a safety-critical part (frame, leg load path, payload latch, battery enclosure) requires impact analysis, updated drawings/BOM, and re-verification.
