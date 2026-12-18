# P3 Additive Manufacturing Print Profiles

- **Baseline:** P3-RevA (2026-12-18)
- **Machine-readable export:** [`../data/print_profiles.csv`](../data/print_profiles.csv) (18 parts; generated from [`../exports/stl_manifest.json`](../exports/stl_manifest.json))
- **Geometry:** [`../cad/generate_stls.py`](../cad/generate_stls.py), binary STLs in [`../exports/stl/`](../exports/stl/)
- **Status:** Baseline print profiles defined and mesh-validated; **no slicer is installed, no G-code was generated, and no part was printed or tested.**

## 1. Printer and process baseline

- Printer class: FDM, 0.4 mm nozzle, 220 × 220 × 250 mm build volume, heated bed, enclosure recommended for ASA/PA-CF.
- Baseline line width 0.45 mm; baseline wall count 4; minimum wall 1.2 mm (TPU 1.5–1.8 mm, gaskets 1.5 mm, pads 1.8 mm); minimum feature 0.8 mm; hole undersize compensation 0.2 mm drilled/reamed where fits matter.
- Dimensional tolerance for printed prototypes: ±0.3 mm or ±0.3 % (larger of); reamed bores/pivots controlled per drawing or fit gauge.
- Supports: **none** for all parts (prismatic geometry oriented to avoid overhangs > 45°); brim recommended for tall/narrow parts (PRT-013 sensor body, PRT-004 guard) for bed adhesion.
- Solid STL mass is used as a conservative upper bound in the BOM; actual printed mass will be lower for infill < 100 %.

## 2. Profile table

| Part | Name | Qty | Material | Nozzle (mm) | Layer (mm) | Walls | Infill | Orientation | Supports | Nozzle/Bed (°C) |
| :--- | :--- | ---: | :--- | ---: | ---: | ---: | :--- | :--- | :--- | :---: |
| PRT-001 | Foot pad | 6 | TPU_95A | 0.4 | 0.20 | 3 | gyroid 35 % | flat on pad face, Z = 18 mm | none | 225/50 |
| PRT-002 | Leg controller cover | 6 | PA_CF | 0.4 | 0.20 | 4 | gyroid 100 % | flat on outer face, Z = 2 mm | none | 290/100 |
| PRT-003 | Service panel cover | 1 | ASA | 0.4 | 0.20 | 4 | gyroid 100 % | flat on outer face, Z = 2.5 mm | none | 255/100 |
| PRT-004 | E-stop guard ring | 1 | PA_CF | 0.4 | 0.20 | 4 | gyroid 60 % | ring axis vertical, Z = 10 mm | none | 290/100 |
| PRT-005 | Arm switch guard | 1 | PA_CF | 0.4 | 0.20 | 4 | gyroid 100 % | flat on outer face, Z = 5 mm | none | 290/100 |
| PRT-006 | Status light diffuser | 1 | PETG | 0.4 | 0.20 | 4 | rectilinear 100 % | flat on face, Z = 2 mm | none | 240/80 |
| PRT-007 | Payload bay gasket | 1 | TPU_95A | 0.4 | 0.20 | 4 | rectilinear 100 % | flat on face, Z = 1.5 mm | none | 225/50 |
| PRT-008 | Payload cell guide | 8 | PA_CF | 0.4 | 0.20 | 4 | rectilinear 100 % | flat on side, Z = 3 mm | none | 290/100 |
| PRT-009 | Payload latch lever | 8 | PA_CF | 0.4 | 0.12 | 4 | rectilinear 100 % | flat on side, Z = 4 mm | none | 290/100 |
| PRT-010 | Marker base plate | 4 | ASA | 0.4 | 0.20 | 4 | gyroid 35 % | flat on base face, Z = 4 mm | none | 255/100 |
| PRT-011 | Marker lower body | 4 | ASA | 0.4 | 0.20 | 4 | gyroid 35 % | flat on 100×26 face, Z = 8 mm | none | 255/100 |
| PRT-012 | Marker upper mast | 4 | ASA | 0.4 | 0.20 | 4 | gyroid 35 % | flat on 130×20 face, Z = 5 mm | none | 255/100 |
| PRT-013 | Sensor node body | 4 | ASA | 0.4 | 0.20 | 4 | gyroid 50 % | axis vertical (Z = 62 mm cell axis) | none | 255/100 |
| PRT-014 | Sensor node cap | 4 | ASA | 0.4 | 0.20 | 4 | gyroid 100 % | flat on outer face, Z = 5 mm | none | 255/100 |
| PRT-015 | Sensor node mast lower | 4 | ASA | 0.4 | 0.20 | 4 | gyroid 35 % | flat on 90×16 face, Z = 4 mm | none | 255/100 |
| PRT-016 | Sensor node mast upper | 4 | ASA | 0.4 | 0.20 | 4 | gyroid 35 % | flat on 120×16 face, Z = 4 mm | none | 255/100 |
| PRT-017 | Chassis bumper | 2 | TPU_95A | 0.4 | 0.20 | 3 | gyroid 35 % | flat on 44×14 face, Z = 10 mm | none | 225/50 |
| PRT-018 | Sensor node cap gasket | 4 | TPU_95A | 0.4 | 0.20 | 4 | rectilinear 100 % | flat on face, Z = 1.5 mm | none | 225/50 |

Total printed quantity: **67 units per robot** (18 distinct part definitions).

## 3. Drying, post-processing and production process path

| Part | Process path | Drying | Post-processing |
| :--- | :--- | :--- | :--- |
| PRT-001 | FDM TPU prototype / compression-moulded TPU or silicone production | 50 °C / 4 h | Trim stringing, inspect ribs/socket, 24 h compression-set check |
| PRT-002 | FDM PA-CF prototype / SLS-MJF PA12 pilot | 80 °C / 8 h | Ream M2.5 screw holes, inspect layer bonding |
| PRT-003 | FDM ASA prototype / injection moulding after design freeze | 70 °C / 6 h | Ream holes, inspect sealing lip, UV-stable exterior |
| PRT-004 | FDM PA-CF prototype / SLS-MJF PA12 pilot | 80 °C / 8 h | Deburr inner guard edge, verify 2 mm finger clearance |
| PRT-005 | FDM PA-CF prototype / SLS-MJF PA12 pilot | 80 °C / 8 h | Ream holes, clean switch slot, verify keyed arm-switch fit |
| PRT-006 | FDM PETG translucent | 65 °C / 4 h | Clean lens faces, verify visible light output (no IR-only marking) |
| PRT-007 | FDM TPU prototype / compression-moulded silicone production | 50 °C / 4 h | Inspect surface; prototype fit check only; production silicone gasket |
| PRT-008 | FDM PA-CF prototype / SLS-MJF PA12 pilot / POM moulding production | 80 °C / 8 h | Deburr sliding edges, low-friction guides, inspect straightness |
| PRT-009 | FDM PA-CF prototype / POM injection moulding production | 80 °C / 8 h | Ream pivot bore to H8 fit, inspect latch nose, cycle/wear coupon required |
| PRT-010 | FDM ASA prototype / injection moulding production | 70 °C / 6 h | Ream hinge holes, inspect blunt edges, orange UV-stable material |
| PRT-011 | FDM ASA prototype / injection moulding production | 70 °C / 6 h | Ream hinge bores, inspect blunt edges, UV-stable orange ASA |
| PRT-012 | FDM ASA prototype / injection moulding production | 70 °C / 6 h | Ream hinge bore, apply retro-reflective band, blunt tip radius ≥ 2 mm |
| PRT-013 | FDM ASA prototype / SLS-MJF PA12 pilot / injection moulding production | 70 °C / 6 h | Ream cell bore to 14.70 ± 0.05 mm, inspect cell fit; production sealed by O-rings/potting |
| PRT-014 | FDM ASA prototype / SLS-MJF PA12 pilot / injection moulding production | 70 °C / 6 h | Ream screw holes, inspect seal land, lid fastened with stainless screws + gasket |
| PRT-015 | FDM ASA prototype / injection moulding production | 70 °C / 6 h | Ream hinge bore, inspect blunt edges |
| PRT-016 | FDM ASA prototype / injection moulding production | 70 °C / 6 h | Ream hinge bore, inspect blunt tip, apply retro-reflective band |
| PRT-017 | FDM TPU prototype / compression-moulded TPU production | 50 °C / 4 h | Inspect flex, replaceable impact bumper |
| PRT-018 | FDM TPU prototype / compression-moulded silicone production | 50 °C / 4 h | Inspect surface; prototype fit check only; production silicone gasket |

## 4. Mesh validation

From `stl_manifest.json` (recomputed by `validate_mechanical.py` and tests):

- 18 binary STL files; each is watertight (every edge shared by exactly two triangles), manifold, single connected shell, positive signed volume / outward normals.
- All bounding boxes fit the 220 × 220 × 250 mm build volume in the selected orientation.
- Total solid volume 114 693.538 mm³; per-part SHA-256 and byte counts recorded for reproducibility.
- STL geometry is a simplified 2.5D extrusion (no ribs, bosses, draft, fillets, or snap features); the print profiles are process-intent baselines, not validated G-code. Slicing, support/overhang verification, stringing/warping trials, and dimensional coupon prints are **NOT EXECUTED** (no slicer, no printer in baseline environment).

## 5. Production and qualification notes

- FDM is the prototype route for form/fit and early mechanical checks. Production intent after design freeze is injection moulding for ASA/POM/PETG lens parts and compression moulding for silicone/TPU gaskets, pads and bumpers; PA-CF/PA12 functional prototypes via SLS/MJF.
- Printed-part anisotropy (weak Z-layer bonding), creep under sustained latch/return-spring load, UV degradation of ASA outside, and moisture uptake of PA-CF are not qualified. Material and coupon test plan is OA-07 (RISK-016, RISK-030).
- Sealing surfaces (PRT-007, PRT-018) are prototype fit-check gaskets only and are not claimed IP67; production moulded seals and IP67 testing are P9/P12 external actions (OA-04, OA-07).
- Gaskets and pads printed in TPU at 1.5–1.8 mm are acceptable for fit checks, not for compression-set or fluid compatibility qualification.
