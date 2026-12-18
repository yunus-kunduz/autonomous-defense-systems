# Preliminary DFM / DFA Plan (P2)

- **Baseline:** P2 (2026-12-18)
- **Status:** Preliminary manufacturability and assembly plan for PDR; detailed CAD, drawings, CAD-as-code, STL exports, print profiles, BOM, tolerance stack, and FAI occur in P3 and later phases
- **Parent strategy:** [Industrial manufacturing and 3D-printing strategy](../../00-program-management/manufacturing/industrial_manufacturing_strategy.md)
- **Related:** [Mechanical architecture](../mechanical-architecture/mechanical_architecture.md), [Electrical architecture](../electrical-architecture/electrical_avionics_architecture.md), [Risk register](../../00-program-management/risk-register/risk_register.md)

## 1. Manufacturing strategy summary

The product is one industrial-grade robot baseline, not a swarm. Production is organised as: (1) engineering prototype (1 unit), (2) pilot batch (typically 10 units, up to 100 with tooling), and (3) external scale-up only after qualification. P2 defines the process tree, part-family processes, preliminary DFM/DFA rules, inspection points, and build sequence; P3 must prove them with CAD-as-code, STL/print-profile generation, metal drawings/specifications, tolerance stack, and a DFM/DFA checklist signed against actual parts.

### 1.1 Process tree

```text
Project 02 manufacturing
├── Metal parts
│   ├── 7075-T6 CNC milling: chassis, electronics tray, coxa/femur brackets, payload frame
│   ├── 7075-T6 turning: bearing seats, spacers, latch pins
│   ├── Sheet/formed metal: shields, brackets, contact plates (if required)
│   └── Surface finish: hard anodise (chassis), chem film/conversion coat, passivation (stainless)
├── Composite parts
│   ├── Carbon-fibre tube/plate cutting: leg links, covers
│   └── Bonding/insertion: aluminium end fittings, galvanic isolation, bonded inserts
├── Polymer / additive parts
│   ├── FDM/FFF engineering polymers: PA-CF, PETG, ASA, TPU (feet, guides, prototypes, low-volume covers)
│   ├── Production polymer: injection moulding or CNC for marker housings, latch parts, covers after design freeze
│   └── Print control: orientation, layer height, infill, walls, supports, drying, test coupons
├── Electronics
│   ├── PCB fabrication and PCBA: MCU board, SoC carrier, power board, payload board, leg controllers
│   ├── Conformal coating, inspection, programming, functional test
│   └── Harness: crimp, shield termination, continuity/HiPot (where applicable), labelling
├── Payload cells (markers/sensor nodes)
│   ├── Marker body/housing, hinge/spring, ID label, retro-reflective band
│   └── Sensor-node electronics, primary Li-SOCl2 cell, seal, functional test
└── Assembly, calibration, quality
    ├── Subassembly: leg modules, payload cassette, battery pack, electronics tray
    ├── Final assembly, fastener torque/threadlocker, seal fit, leak check
    ├── Calibration: joint zero/limits, IMU, sensors, payload cell map, arm switch/latch test fixture
    ├── Acceptance test: self-test, E-stop, watchdog, payload gate negative tests, communication
    └── Traceability: serial/lot, material cert/CoC, build traveller, test records, NCR/CAPA
```

## 2. Part families and preliminary process allocation

| Part family | Baseline material / process | Key DFM rules | Key inspection / traceability |
| :--- | :--- | :--- | :--- |
| Chassis, trays, structural brackets | 7075-T6 CNC, hard anodise | Minimum internal radius ≥ cutter radius (e.g. 3 mm for 6 mm cutter); avoid deep thin pockets; wall thickness ≥ 1.2–1.5 mm (confirm FEA); tool access for every pocket from top/bottom; tapped holes with sufficient engagement; datum scheme A/B/C; deburr and edge break 0.2–0.5 mm | CMM/first-article dimensional inspection; material cert; serial/lot; anodise thickness/coating check |
| Bearing seats / pins / spacers | 7075-T6 or stainless turning | Tolerances tied to bearing fit; surface finish Ra ≤ 1.6 µm at bearing seats; chamfers for assembly lead-in; avoid sharp edges | First-article measurement; fit check; material cert |
| Carbon-fibre leg links | CFRP tube/plate + aluminium fittings, bonded/mechanical joint | Cut with dust extraction; sealed cut edges; isolate carbon from aluminium (glass/polymer interface) to prevent galvanic corrosion; bond-line design and cure schedule; no drilling through load-critical fibres without reinforcement | Bond pull/sample test per lot; dimensional check; visual/ultrasonic where applicable |
| Leg links / brackets (prototype) | 7075-T6 CNC or PA-CF printed for fit checks only | Prototype-printed load parts are not flight/field hardware unless validated; orientation for fibre direction; test coupons with each build | Mark prototype vs production; coupon test; dimensional check |
| Covers, guides, latch parts | PA-CF/PETG/ASA printed prototype; injection-moulded or CNC production | Print orientation for load path; minimum wall 1.2–2.0 mm; draft ≥ 1° for moulding; uniform wall; avoid warp-prone long flat sections; latch sliding surfaces in POM/PA or low-friction inserts; no brittle snap fits in safety-critical retention | Coupon/creep/UV/moisture test plan; dimensional check; latch cycle test |
| Seals/gaskets | Silicone/EPDM O-rings/cut gaskets; ePTFE breather | Groove dimensions per seal supplier; compression set allowance; continuous seal path; no sharp edges crossing seal; service-replaceable | Seal supplier cert; leak test 100% on assembled robot (IP67 verification test at P9) |
| Feet | TPU/overmoulded or replaceable pad | Grip pattern, blunt edges, replaceable wear part, drain-free | Hardness check; wear inspection |
| Markers / sensor-node housings | High-visibility polymer (moulded or printed), retro-reflective band, spring-steel hinge | Blunt geometry, no sharp points, UV-stabilised material, visible ID, recovery tool access, bounded spring energy ≤ 0.05 J, cell sealed | Height ≥ 200 mm check; stored-energy/spring inspection; ID/visibility check; recovery demonstration |
| PCBA | ETM/industrial PCB, conformal coat, locked connectors | Component keep-out for EMC, thermal relief, test points, fiducials, polarity/keying; placement for heat spreading; no fine-pitch BGA without X-ray plan; locked connectors and strain relief | AOI/X-ray according to supplier; ICT/flying probe; firmware flash; functional test; conformal-coat inspection |
| Harness | Shielded/twisted, labelled, keyed connectors | Minimum bend radius; service loops; strain relief; shield termination per EMC plan; colour/label by interface; no solder-only joints in vibration areas | Continuity/isolation test; pull test; label/serial record |

## 3. Additive manufacturing rules and P3 print-profile deliverables

P2 defines the printing rules; P3 must generate the actual print profiles CSV and STL files from CAD-as-code.

### 3.1 Baseline rules

- **Materials:** PA-CF or equivalent for structural prototypes/guides; PETG for general covers/brackets; ASA for UV/outdoor covers; TPU for feet/pads; production high-volume polymer parts move to injection moulding after design freeze. No unqualified printed part is used for a safety-critical load path.
- **Orientation:** orient layer lines perpendicular to primary tensile/bending load; avoid loading layer interfaces in peel; place holes with axes in-plane where possible; flat base for bed adhesion.
- **Layer height / walls / infill:** baseline prototype profile 0.20 mm layer (0.12–0.16 mm for fine features), ≥ 4 perimeters, 30–50% gyroid/triangular infill for structural parts, 100% solid for latch/sealing guides; dimensions compensated for shrinkage.
- **Supports:** minimise supports in sealing surfaces, bearing bores, latch tracks, and mating faces; use soluble or engineered support where needed; post-process support removal and inspect.
- **Drying / process:** dry filament per manufacturer; control ambient humidity; record printer/nozzle/temperature/profile; one test coupon per build for dimensional/mechanical checks.
- **Post-processing:** deburr, ream holes to tolerance, clean threads, inspect for layer delamination, UV-seal or coat where required; no loose powder/stringing in sealed volume.

### 3.2 P3 print deliverables

For every printed part, P3 must deliver: OpenSCAD/Python CAD source, exported STL, print-profile row (material, nozzle, layer height, walls, infill pattern/percentage, orientation, supports, temperature, post-processing), mesh validity check (watertight, manifold, normals, dimensions), and a coupon/test plan. A local OpenSCAD/slicer is not installed (RISK-018); P3 must generate STLs reproducibly using available Python/OpenSCAD-compatible code or record the limitation and use an alternative verified generator.

## 4. Metal-part manufacturing guidance (P2 allocation; P3 drawings/specifications)

- **7075-T6 CNC chassis/brackets:** 5-axis or 3-axis with multiple setups; datum scheme referenced to leg-mount pattern and payload bay; critical tolerances (leg mount hole pattern position ≤ 0.05–0.10 mm, bearing bores, payload latch seats) identified in P3 tolerance stack. Stress-relieve/straighten after machining if needed; avoid sharp re-entrant corners; hard anodise Type III or specified coating with masking on grounding/electrical contact surfaces.
- **Carbon-fibre tube/plate:** specify fibre type, layup/orientation, wall thickness, cut length/tolerance, bonding procedure, and end-fitting design. Provide suppliers with bond-surface preparation and cure requirements. Consider galvanic isolation at aluminium interfaces.
- **Fasteners and bearings:** purchase to standard (ISO/DIN) with material certificate and lot traceability for safety-critical fasteners; positive locking (threadlocker, prevailing-torque nuts, Nord-Lock or safety wire) specified per joint in P3; torque values defined and marked.
- **Sheet/formed parts:** specify alloy/temper, bend radius, K-factor, hole-to-bend distance, flat pattern; deburr and finish.
- **DMLS/SLM metal additive:** reserved for complex brackets if needed; not baseline for primary structure. If used in P3, specify powder, orientation, HIP/stress relief, support removal, and CT/inspection plan.

## 5. DFA (design for assembly) plan

### 5.1 Architecture-level DFA decisions already taken

- Six identical leg modules reduce part count and spare inventory; each leg is removable with keyed connector and accessible fasteners.
- Keyed, polarised connectors everywhere; no two harnesses share a keying that allows cross-plugging.
- Payload cassette is a field-replaceable serialised assembly; cells are individually replaceable only in service.
- Battery pack is a sealed, keyed, replaceable module; no loose cells in the field.
- Service access for seals, filters/breather, fuses, and connectors is defined behind a sealed cover; E-stop and arm switch are externally accessible without tools.
- Fasteners are standardised by size/grade as far as possible; positive locking is specified; captive fasteners or retained screws are preferred on service covers.

### 5.2 Preliminary DFA rules for P3

| Rule | Target | Verification |
| :--- | :--- | :--- |
| Module serviceability | Replace a leg module, battery, or payload cassette within 10 min using ≤ 2 tool sizes | P3 assembly sequence review + P9 demonstration |
| Fastener count and commonality | Minimise fastener count; standardise sizes; no loose washers in sealed volume | BOM/count review at CDR |
| Poka-yoke | Keyed mounts/connectors, asymmetric bolt patterns, visual orientation marks, torque witness marks | Design review / FAI |
| Error-proof payload service | Cell latches/carriers keyed; cell IDs verified by software after reload; bay cannot close if cell mis-seated | Drawing + P8 service test |
| Harness routing | Pre-formed/labelled harness, strain relief, no crossing of hot or moving joints, shielded termination | Mock-up/harness drawing review in P3/P5 |
| Tool access | Straight tool access to every fastener; no hidden fasteners behind load parts | CAD clearance check in P3 |
| Assembly sequence | Subassemblies buildable and testable before final integration; sealed module leak-tested before top-level close | P3 assembly plan |
| Mass and balance | Final assembly weight/CoM measured against budget; balance-adjustment provision | P3/P4 weighing at build |

## 6. Assembly, calibration, and quality plan

1. **Incoming inspection:** material certs/CoC (7075-T6, CFRP, polymers, battery, fasteners/bearings), dimensional sampling, PCB/PCBA AOI/functional check, cell ID and BMS verification, visual inspection.
2. **Subassembly:** leg module build (actuator, bearing, encoder, foot, leg controller), payload cassette build (latches, sensors, arm switch, test fixture), battery pack leak/insulation check, electronics tray assembly with thermal pads, harness continuity.
3. **Final assembly:** chassis, leg mounts, electronics, battery, payload cassette, covers/gaskets, breather, E-stop, arm switch, antenna; threadlocker and torque per drawing; witness marks; seal inspection.
4. **Leak/ingress check:** 100% assembled enclosure leak test (pressure-decay or equivalent) as production screening; formal IP67 qualification is an external P9/P12 test.
5. **Calibration:** joint encoder zero and limits, IMU, camera/sensor extrinsics, foot force zero, payload cell map/IDs, arm switch/latch continuity, BMS/SOC reference.
6. **Acceptance test (serialised):** boot/self-test, E-stop motor-power removal, watchdog timeout, SoC-heartbeat loss, arm-switch rail removal, payload gate negative cases (each interlock false/unknown/stale), single-cell test release with fixture only, communications, logging export; pass/fail record stored with serial.
7. **Traceability:** serial/lot for chassis, leg modules, actuators, payload cassette, battery, PCBA, markers/sensor nodes; build traveller with operator/date/torque/calibration/test records; non-conformance and CAPA process; approved supplier list (ASL) and change control.

## 7. Preliminary DFM/DFA risk and open items

- **RISK-016 manufacturing:** 7075-T6 machining cost/tolerance, CFRP consistency, print anisotropy/creep/UV, counterfeit/out-of-spec components. Mitigation: ASL, incoming inspection, print coupons, lot traceability, pilot-batch FAI.
- **RISK-017 quality/assembly:** torque, threadlocker, contamination, wiring errors. Mitigation: work instructions, visual/functional checkpoints, traveller, acceptance test, CAPA.
- **RISK-018 toolchain:** CAD/FEA/slicer tools absent locally. P3 must generate CAD/STL/mesh validation and print profiles reproducibly and record any limitation/waiver.
- **RISK-023 industrial scale-up:** no production claim; cost/tooling analysis and pilot-batch qualification are planned for P3/P12.
- **P2-to-P3 deliverables:** CAD-as-code for all custom parts, STL exports + mesh validation, print profiles CSV, metal-part drawings/specifications, BOM, tolerance stack, assembly sequence, and DFM/DFA checklist. No CAD, STL, print profile, drawing, BOM, or FAI exists yet in P2.
