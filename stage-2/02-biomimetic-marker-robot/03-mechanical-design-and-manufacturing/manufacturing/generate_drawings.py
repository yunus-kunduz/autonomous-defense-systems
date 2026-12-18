#!/usr/bin/env python3
"""Generate P3 reference manufacturing drawings (SVG) and metal/DFM registers.

Drawings are simplified reference sheets generated from P3 design parameters.
They are not production-released CAM drawings and contain no proprietary CAD
kernel output. Dimension and tolerance verification is a CDR/P9 activity.
"""

from __future__ import annotations

import argparse
import csv
import math
from pathlib import Path
from typing import Sequence

MECH_DIR = Path(__file__).resolve().parents[1]
DRAWINGS_DIR = MECH_DIR / "manufacturing" / "drawings"
DATA_DIR = MECH_DIR / "data"


def _svg_document(title: str, body: list[str]) -> str:
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="700" viewBox="0 0 1000 700">',
        '<rect x="0" y="0" width="1000" height="700" fill="#ffffff"/>',
        '<rect x="20" y="20" width="960" height="660" fill="none" stroke="#111" stroke-width="2"/>',
        f'<text x="40" y="52" font-family="monospace" font-size="20" font-weight="bold">{title}</text>',
        '<text x="40" y="72" font-family="monospace" font-size="12" fill="#a00">REFERENCE DRAWING - P3 RevA - NOT RELEASED FOR PRODUCTION - VERIFY IN CAD/CAM BEFORE MACHINING</text>',
        '<g font-family="monospace" font-size="13" fill="#111">',
    ]
    lines.extend(body)
    lines.extend(
        [
            "</g>",
            '<rect x="650" y="540" width="320" height="130" fill="none" stroke="#111" stroke-width="1.5"/>',
            '<text x="660" y="562" font-family="monospace" font-size="13">PROJECT 02 - P3 MECHANICAL</text>',
            '<text x="660" y="582" font-family="monospace" font-size="13">UNITS: mm   THIRD ANGLE PROJECTION</text>',
            '<text x="660" y="602" font-family="monospace" font-size="13">GENERAL TOL: ISO 2768-m unless noted</text>',
            '<text x="660" y="622" font-family="monospace" font-size="13">SURFACE: Ra 1.6 um machined; deburr all edges</text>',
            '<text x="660" y="642" font-family="monospace" font-size="13">DATUM: A = primary mounting face</text>',
            '<text x="660" y="662" font-family="monospace" font-size="13">SHEET 1/1   REV P3-RevA</text>',
            "</svg>",
        ]
    )
    return "\n".join(lines) + "\n"


def _model_space(
    width: float,
    height: float,
    scale: float = 3.0,
    origin_x: float = 120.0,
    origin_y: float = 540.0,
) -> tuple[float, float, float, float]:
    return origin_x, origin_y, width * scale, height * scale


def _rect_px(
    x_mm: float, y_mm: float, w_mm: float, h_mm: float, scale: float, ox: float, oy: float
) -> tuple[float, float, float, float]:
    return ox + x_mm * scale, oy - (y_mm + h_mm) * scale, w_mm * scale, h_mm * scale


def _dim_h(x1: float, x2: float, y: float, label: str) -> list[str]:
    return [
        f'<line x1="{x1:.1f}" y1="{y:.1f}" x2="{x2:.1f}" y2="{y:.1f}" stroke="#0055aa" stroke-width="1"/>',
        f'<line x1="{x1:.1f}" y1="{y - 5:.1f}" x2="{x1:.1f}" y2="{y + 5:.1f}" stroke="#0055aa" stroke-width="1"/>',
        f'<line x1="{x2:.1f}" y1="{y - 5:.1f}" x2="{x2:.1f}" y2="{y + 5:.1f}" stroke="#0055aa" stroke-width="1"/>',
        f'<text x="{(x1 + x2) / 2:.1f}" y="{y - 8:.1f}" text-anchor="middle" fill="#0055aa">{label}</text>',
    ]


def _dim_v(x: float, y1: float, y2: float, label: str) -> list[str]:
    return [
        f'<line x1="{x:.1f}" y1="{y1:.1f}" x2="{x:.1f}" y2="{y2:.1f}" stroke="#0055aa" stroke-width="1"/>',
        f'<line x1="{x - 5:.1f}" y1="{y1:.1f}" x2="{x + 5:.1f}" y2="{y1:.1f}" stroke="#0055aa" stroke-width="1"/>',
        f'<line x1="{x - 5:.1f}" y1="{y2:.1f}" x2="{x + 5:.1f}" y2="{y2:.1f}" stroke="#0055aa" stroke-width="1"/>',
        f'<text x="{x - 8:.1f}" y="{(y1 + y2) / 2:.1f}" text-anchor="end" fill="#0055aa">{label}</text>',
    ]


def _plate_drawing() -> str:
    scale, ox, oy = 3.4, 150.0, 500.0
    w, h = 170.0, 140.0
    x, y, pw, ph = _rect_px(-w / 2, -h / 2, w, h, scale, ox, oy)
    body = [
        f'<rect x="{x:.1f}" y="{y:.1f}" width="{pw:.1f}" height="{ph:.1f}" fill="none" stroke="#111" stroke-width="2"/>',
        '<text x="40" y="110" font-weight="bold">TOP VIEW - 2.0 mm CFRP quasi-isotropic plate</text>',
    ]
    for leg_index in range(6):
        angle = math.radians(30.0 + leg_index * 60.0)
        cx = ox + 65.0 * math.cos(angle) * scale
        cy = oy - 65.0 * math.sin(angle) * scale
        body.append(
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{9.0 * scale:.1f}" fill="none" stroke="#111" stroke-dasharray="4,3"/>'
        )
        body.append(
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{3.0 * scale:.1f}" fill="none" stroke="#111"/>'
        )
        for dx, dy in ((8, 8), (-8, 8), (8, -8), (-8, -8)):
            bx = cx + dx * scale
            by = cy + dy * scale
            body.append(
                f'<circle cx="{bx:.1f}" cy="{by:.1f}" r="{1.4 * scale:.1f}" fill="none" stroke="#111"/>'
            )
    for label, cx, cy, r in (
        ("H1", -55, -35, 2.0),
        ("H2", 55, -35, 2.0),
        ("H3", -55, 35, 2.0),
        ("H4", 55, 35, 2.0),
        ("C1", 0, 0, 8.0),
    ):
        px = ox + cx * scale
        py = oy - cy * scale
        body.append(
            f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{r * scale:.1f}" fill="none" stroke="#111"/>'
        )
        body.append(f'<text x="{px + 5:.1f}" y="{py - 5:.1f}">{label}</text>')
    body.extend(_dim_h(x, x + pw, 120.0, "170.0 +/-0.2"))
    body.extend(_dim_v(x - 30.0, y, y + ph, "140.0 +/-0.2"))
    notes = [
        "NOTES:",
        "1. Material: CFRP quasi-isotropic 2.0 mm, 55% fibre volume, sealed cut edges.",
        "2. 6 coxa hardpoints on R65.0 +/-0.05 at 30/90/150/210/270/330 deg; 4x M3 clearance per hardpoint.",
        "3. Datum A = top face; flatness 0.15 mm; hole position 0.15 mm MMC.",
        "4. Bond/bolt 7075-T6 upper ring PRT-MET-003; no sharp edges.",
        "5. Mass target 58 g; inspect by CMM/optical comparator first article.",
    ]
    for index, note in enumerate(notes):
        body.append(f'<text x="560" y="{120 + index * 22}">{note}</text>')
    return _svg_document("PRT-MET-001 Chassis Lower Shear Plate", body)


def _bracket_drawing() -> str:
    scale, ox, oy = 12.0, 170.0, 500.0
    body = [
        '<text x="40" y="110" font-weight="bold">FRONT VIEW</text>',
        f'<rect x="{ox:.1f}" y="{oy - 14 * scale:.1f}" width="{24 * scale:.1f}" height="{14 * scale:.1f}" fill="none" stroke="#111" stroke-width="2"/>',
        f'<circle cx="{ox + 12 * scale:.1f}" cy="{oy - 7 * scale:.1f}" r="{3 * scale:.1f}" fill="none" stroke="#111"/>',
        '<text x="40" y="300" font-weight="bold">SIDE VIEW</text>',
        f'<rect x="{ox + 400:.1f}" y="{oy - 22 * scale:.1f}" width="{14 * scale:.1f}" height="{22 * scale:.1f}" fill="none" stroke="#111" stroke-width="2"/>',
        f'<line x1="{ox + 400:.1f}" y1="{oy - 7 * scale:.1f}" x2="{ox + 400 + 14 * scale:.1f}" y2="{oy - 7 * scale:.1f}" stroke="#111" stroke-dasharray="5,3"/>',
    ]
    body.extend(_dim_h(ox, ox + 24 * scale, 140.0, "24.0 +/-0.05"))
    body.extend(_dim_v(ox - 30.0, oy - 14 * scale, oy, "14.0 +/-0.05"))
    notes = [
        "NOTES:",
        "1. Material: 7075-T6 aluminium plate, CNC milled, hard anodise Type III 25 um.",
        "2. Pin bore Dia 6.0 H7 (+0.012/0) through, perpendicular to datum A within 0.02 mm.",
        "3. 4x M3x0.5 tapped depth 8 mm, class 6H, on 16 x 12 bolt pattern.",
        "4. Edge break 0.3 mm; no sharp corners; bearing bore Ra 0.8 um.",
        "5. Mass target 9.0 g each; 6 identical parts per robot.",
        "6. Mating pin PRT-MET-005 17-4PH H900 Dia 6 h6; light press fit with retaining compound.",
    ]
    for index, note in enumerate(notes):
        body.append(f'<text x="560" y="{300 + index * 22}">{note}</text>')
    return _svg_document("PRT-MET-002 Coxa Mounting Bracket", body)


def _ring_drawing() -> str:
    scale, ox, oy = 4.5, 140.0, 500.0
    body = [
        '<text x="40" y="110" font-weight="bold">TOP VIEW - pocketed hardpoint ring</text>',
        f'<rect x="{ox:.1f}" y="{oy - 90 * scale:.1f}" width="{120 * scale:.1f}" height="{90 * scale:.1f}" fill="none" stroke="#111" stroke-width="2"/>',
        f'<rect x="{ox + 15 * scale:.1f}" y="{oy - 75 * scale:.1f}" width="{90 * scale:.1f}" height="{60 * scale:.1f}" fill="none" stroke="#111" stroke-dasharray="6,4"/>',
        '<text x="150" y="440" font-size="12">pocket depth 4.0 mm (6.0 mm rim)</text>',
    ]
    body.extend(_dim_h(ox, ox + 120 * scale, 130.0, "120.0 +/-0.1"))
    body.extend(_dim_v(ox - 30.0, oy - 90 * scale, oy, "90.0 +/-0.1"))
    notes = [
        "NOTES:",
        "1. Material: 7075-T6, CNC 3-axis milling, chem film per MIL-DTL-5541 Type II class 3.",
        "2. Thickness 6.0 mm; pocket 90 x 60 x 4.0 depth; corner radii R5.",
        "3. 6x M3 mounting holes match PRT-MET-001; 4x M2.5 electronics standoffs.",
        "4. Flatness 0.10 mm; deburr; mass target 28 g.",
        "5. Thermal contact face to SoC heat spreader Ra 1.6 um.",
    ]
    for index, note in enumerate(notes):
        body.append(f'<text x="560" y="{200 + index * 22}">{note}</text>')
    return _svg_document("PRT-MET-003 Upper Chassis Ring / Hardpoint", body)


def _payload_frame_drawing() -> str:
    scale, ox, oy = 4.6, 130.0, 500.0
    body = [
        '<text x="40" y="110" font-weight="bold">TOP VIEW - 8-cell cassette frame (4 columns x 2 stacked cells)</text>',
        f'<rect x="{ox:.1f}" y="{oy - 126 * scale:.1f}" width="{156 * scale:.1f}" height="{126 * scale:.1f}" fill="none" stroke="#111" stroke-width="2"/>',
    ]
    for row in range(2):
        for col in range(4):
            bx = ox + (12 + col * 30) * scale
            by = oy - (12 + (row + 1) * 30) * scale
            body.append(
                f'<rect x="{bx:.1f}" y="{by:.1f}" width="{30 * scale:.1f}" height="{30 * scale:.1f}" fill="none" stroke="#111" stroke-dasharray="4,3"/>'
            )
    body.extend(_dim_h(ox, ox + 156 * scale, 120.0, "156.0 +/-0.15"))
    body.extend(_dim_v(ox - 30.0, oy - 126 * scale, oy, "126.0 +/-0.15"))
    notes = [
        "NOTES:",
        "1. Material: 7075-T6 plate, CNC milled, chem film; thickness 4.0 mm.",
        "2. 8 cell bays envelope 150 x 30 x 16 mm (2 layers x 4 bays); keyed guides PRT-008.",
        "3. Latch pivot holes Dia 2.6 H8; 2 per cell; latch-out features per cell.",
        "4. Mass target 18 g; bay gasket groove 2.2 x 1.15 mm on lower face.",
        "5. Handle/cassette service pull tab; no sharp edges; serialised assembly.",
    ]
    for index, note in enumerate(notes):
        body.append(f'<text x="560" y="{220 + index * 22}">{note}</text>')
    return _svg_document("PRT-MET-004 Payload Cassette Frame", body)


def _tube_drawing(part_id: str, name: str, length: float, mass: float) -> str:
    scale = 4.0
    ox, oy = 140.0, 360.0
    px_length = length * scale
    body = [
        '<text x="40" y="110" font-weight="bold">SIDE VIEW - roll-wrapped CFRP tube</text>',
        f'<rect x="{ox:.1f}" y="{oy - 12 * scale:.1f}" width="{px_length:.1f}" height="{12 * scale:.1f}" fill="none" stroke="#111" stroke-width="2"/>',
        f'<line x1="{ox:.1f}" y1="{oy - 10 * scale:.1f}" x2="{ox + px_length:.1f}" y2="{oy - 10 * scale:.1f}" stroke="#111" stroke-dasharray="5,3"/>',
        f'<line x1="{ox:.1f}" y1="{oy - 2 * scale:.1f}" x2="{ox + px_length:.1f}" y2="{oy - 2 * scale:.1f}" stroke="#111" stroke-dasharray="5,3"/>',
    ]
    body.extend(_dim_h(ox, ox + px_length, 150.0, f"{length:.1f} +/-0.2"))
    body.extend(_dim_v(ox - 30.0, oy - 12 * scale, oy, "12.0 OD +/-0.05"))
    notes = [
        "NOTES:",
        "1. Material: roll-wrapped 3K twill CFRP tube, epoxy, 55-60% fibre volume.",
        "2. Size: OD 12.0 +0.00/-0.05 mm, ID 10.0 +/-0.05 mm, length as dimensioned.",
        "3. Cut square within 0.2 mm; seal cut ends with epoxy; no delamination.",
        "4. Bond 7075-T6 end fittings PRT-MET-008 with structural epoxy, abrasion + degrease first.",
        "5. Galvanic isolation: insulating primer at aluminium-CFRP interface.",
        f"6. Mass target {mass:.2f} g each; 6 identical parts per robot.",
        "7. Inspect by visual, dimensional, and 2x proof bend coupon per lot.",
    ]
    for index, note in enumerate(notes):
        body.append(f'<text x="560" y="{360 + index * 22}">{note}</text>')
    return _svg_document(f"{part_id} {name}", body)


def _fitting_drawing() -> str:
    scale, ox, oy = 14.0, 170.0, 480.0
    body = [
        '<text x="40" y="110" font-weight="bold">END FITTING - TURNED/BONDED INSERT AND CLEVIS</text>',
        f'<rect x="{ox:.1f}" y="{oy - 10 * scale:.1f}" width="{8 * scale:.1f}" height="{10 * scale:.1f}" fill="none" stroke="#111" stroke-width="2"/>',
        f'<rect x="{ox + 8 * scale:.1f}" y="{oy - 14 * scale:.1f}" width="{16 * scale:.1f}" height="{14 * scale:.1f}" fill="none" stroke="#111" stroke-width="2"/>',
        f'<circle cx="{ox + 16 * scale:.1f}" cy="{oy - 7 * scale:.1f}" r="{3 * scale:.1f}" fill="none" stroke="#111"/>',
    ]
    body.extend(_dim_h(ox, ox + 24 * scale, 140.0, "24.0 +/-0.1"))
    notes = [
        "NOTES:",
        "1. Material: 7075-T6, CNC turned/milled, hard anodise.",
        "2. Bond spigot Dia 9.95 +/-0.02 into CFRP tube ID 10.0; bond gap 0.05-0.10 mm.",
        "3. Cross-pin Dia 2.0 A2-70 through spigot + tube, staked/threadlocker after cure.",
        "4. Clevis bore Dia 6.0 H7 for joint pin; no burrs in bond area.",
        "5. Mass target 3.95 g per set; 6 sets per robot.",
        "6. Bond proof: 500 N axial pull sample per lot; no slip.",
    ]
    for index, note in enumerate(notes):
        body.append(f'<text x="560" y="{280 + index * 22}">{note}</text>')
    return _svg_document("PRT-MET-008 Leg End Fitting Set", body)


def _joint_pin_drawing() -> str:
    scale, ox, oy = 16.0, 150.0, 360.0
    body = [
        '<text x="40" y="110" font-weight="bold">SIDE VIEW - joint pin Dia 6 h6</text>',
        f'<rect x="{ox:.1f}" y="{oy - 6 * scale:.1f}" width="{30 * scale:.1f}" height="{6 * scale:.1f}" fill="none" stroke="#111" stroke-width="2"/>',
        f'<rect x="{ox:.1f}" y="{oy - 7.2 * scale:.1f}" width="{3 * scale:.1f}" height="{7.2 * scale:.1f}" fill="none" stroke="#111"/>',
        f'<rect x="{ox + 27 * scale:.1f}" y="{oy - 7.2 * scale:.1f}" width="{3 * scale:.1f}" height="{7.2 * scale:.1f}" fill="none" stroke="#111"/>',
    ]
    body.extend(_dim_h(ox, ox + 30 * scale, 150.0, "30.0 +/-0.05"))
    body.extend(_dim_v(ox - 30.0, oy - 6 * scale, oy, "Dia 6.0 h6"))
    notes = [
        "NOTES:",
        "1. Material: 17-4PH stainless, H900 condition, passivated ASTM A967.",
        "2. Dia 6.0 h6 (0/-0.008), Ra 0.4 um journal; head Dia 8.0 x 2.4 mm.",
        "3. Retaining groove 1.2 mm wide for E-clip at both ends.",
        "4. Inspect dimensions 100%; no cracks (visual/fluorescent per lot).",
        "5. Structural drop case: SF 2.57 yield in conservative bending (P3 analysis).",
    ]
    for index, note in enumerate(notes):
        body.append(f'<text x="560" y="{280 + index * 22}">{note}</text>')
    return _svg_document("PRT-MET-005 Joint Pin 6 x 30", body)


def write_metal_parts() -> None:
    rows = [
        {
            "part_id": "PRT-MET-001",
            "part_name": "Chassis lower shear plate",
            "material": "CFRP quasi-isotropic",
            "stock": "2.0 mm CFRP sheet",
            "process": "Waterjet/CNC route",
            "finish": "Sealed edges",
            "quantity": 1,
            "mass_g": 58.0,
            "critical_dimensions": "170 x 140 x 2.0; 6 hardpoints R65 +/-0.05",
            "tolerance": "ISO 2768-m; hole position 0.15",
            "datum": "A = top face",
            "inspection": "CMM/optical first article",
            "notes": "Reference drawing PRT-MET-001_chassis_plate.svg",
        },
        {
            "part_id": "PRT-MET-002",
            "part_name": "Coxa mounting bracket",
            "material": "7075-T6",
            "stock": "7075-T6 plate 18 mm",
            "process": "CNC milling 3-axis",
            "finish": "Hard anodise Type III 25 um",
            "quantity": 6,
            "mass_g": 9.0,
            "critical_dimensions": "24 x 22 x 14; Dia 6 H7 bore; 4x M3x0.5 depth 8",
            "tolerance": "ISO 2768-f; bore H7; perpendicularity 0.02",
            "datum": "A = mounting face",
            "inspection": "Bore plug gauge + CMM",
            "notes": "Reference drawing PRT-MET-002_coxa_bracket.svg",
        },
        {
            "part_id": "PRT-MET-003",
            "part_name": "Upper chassis ring / hardpoint frame",
            "material": "7075-T6",
            "stock": "7075-T6 plate 8 mm",
            "process": "CNC milling 3-axis",
            "finish": "Chem film MIL-DTL-5541 Type II class 3",
            "quantity": 1,
            "mass_g": 28.0,
            "critical_dimensions": "120 x 90 x 6; pocket 90 x 60 x 4",
            "tolerance": "ISO 2768-m; flatness 0.10",
            "datum": "A = lower mounting face",
            "inspection": "CMM + flatness",
            "notes": "Reference drawing PRT-MET-003_upper_ring.svg",
        },
        {
            "part_id": "PRT-MET-004",
            "part_name": "Payload cassette frame",
            "material": "7075-T6",
            "stock": "7075-T6 plate 6 mm",
            "process": "CNC milling 3-axis",
            "finish": "Chem film",
            "quantity": 1,
            "mass_g": 18.0,
            "critical_dimensions": "156 x 126 x 4; 8 cell bays; latch pivot Dia 2.6 H8",
            "tolerance": "ISO 2768-m; bay position 0.15",
            "datum": "A = top face",
            "inspection": "CMM + gauge",
            "notes": "Reference drawing PRT-MET-004_payload_frame.svg",
        },
        {
            "part_id": "PRT-MET-005",
            "part_name": "Joint pin 6 x 30",
            "material": "17-4PH H900",
            "stock": "Dia 8 bar",
            "process": "CNC turning",
            "finish": "Passivate ASTM A967",
            "quantity": 18,
            "mass_g": 6.5,
            "critical_dimensions": "Dia 6 h6; 30 +/-0.05; groove 1.2",
            "tolerance": "Dia 6 h6; Ra 0.4",
            "datum": "A = pin axis",
            "inspection": "100% micrometer + visual",
            "notes": "Reference drawing PRT-MET-005_joint_pin.svg; mass included in PRT-MET-005 kit",
        },
        {
            "part_id": "PRT-MET-006",
            "part_name": "CFRP femur tube",
            "material": "CFRP roll-wrapped",
            "stock": "Dia 12 x Dia 10 tube",
            "process": "Cut to length + bond fittings",
            "finish": "Sealed cut ends",
            "quantity": 6,
            "mass_g": 5.89,
            "critical_dimensions": "OD 12.0, ID 10.0, length 110.0 +/-0.2",
            "tolerance": "OD +0/-0.05; length +/-0.2",
            "datum": "A = tube axis",
            "inspection": "Dimensional + visual + proof coupon",
            "notes": "Reference drawing PRT-MET-006_femur_tube.svg",
        },
        {
            "part_id": "PRT-MET-007",
            "part_name": "CFRP tibia tube",
            "material": "CFRP roll-wrapped",
            "stock": "Dia 12 x Dia 10 tube",
            "process": "Cut to length + bond fittings",
            "finish": "Sealed cut ends",
            "quantity": 6,
            "mass_g": 7.76,
            "critical_dimensions": "OD 12.0, ID 10.0, length 145.0 +/-0.2",
            "tolerance": "OD +0/-0.05; length +/-0.2",
            "datum": "A = tube axis",
            "inspection": "Dimensional + visual + proof coupon",
            "notes": "Reference drawing PRT-MET-007_tibia_tube.svg",
        },
        {
            "part_id": "PRT-MET-008",
            "part_name": "Leg end fitting set",
            "material": "7075-T6",
            "stock": "7075-T6 bar/plate",
            "process": "CNC turning/milling + epoxy bond",
            "finish": "Hard anodise + insulating primer",
            "quantity": 6,
            "mass_g": 3.95,
            "critical_dimensions": "Spigot Dia 9.95 +/-0.02; clevis bore Dia 6 H7; 24 length",
            "tolerance": "ISO 2768-f; bore H7",
            "datum": "A = spigot axis",
            "inspection": "Dimensional + 500 N bond proof per lot",
            "notes": "Reference drawing PRT-MET-008_leg_end_fitting.svg",
        },
        {
            "part_id": "PRT-MET-009",
            "part_name": "Sealed thin-section joint bearing",
            "material": "SS 440C / PTFE seals",
            "stock": "Purchased 6 x 12 x 4 mm",
            "process": "Purchase",
            "finish": "Sealed, pre-greased",
            "quantity": 18,
            "mass_g": 1.4,
            "critical_dimensions": "6 x 12 x 4 mm; C0 radial clearance class",
            "tolerance": "Supplier catalogue",
            "datum": "A = bore axis",
            "inspection": "Supplier CoC + fit check",
            "notes": "One per joint pivot; actuator gearbox carries output bearing; supplier load rating to confirm",
        },
    ]
    path = DATA_DIR / "metal_parts.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def write_dfm_checks() -> None:
    rows = [
        {
            "check_id": "DFM-001",
            "area": "Additive",
            "check": "Minimum printed wall >= 1.2 mm and feature >= 0.8 mm",
            "rule": "printer min_wall_mm_fdm=1.2, min_feature=0.8",
            "result": "PASS",
            "evidence_or_action": "All 18 printed part thicknesses >= 1.5 mm; hole diameters >= 2.2 mm; see print_profiles.csv",
        },
        {
            "check_id": "DFM-002",
            "area": "Additive",
            "check": "All printed parts fit 220 x 220 x 250 mm build volume in selected orientation",
            "rule": "bbox <= build volume",
            "result": "PASS",
            "evidence_or_action": "stl_manifest.json all_fit_build_volume=true",
        },
        {
            "check_id": "DFM-003",
            "area": "Additive",
            "check": "STL meshes watertight, manifold, outward normals, single shell",
            "rule": "mesh validation",
            "result": "PASS",
            "evidence_or_action": "stl_manifest.json all_watertight=true, all_manifold=true, shell_count=1",
        },
        {
            "check_id": "DFM-004",
            "area": "Additive",
            "check": "No unsupported overhangs >45 deg without support",
            "rule": "print orientation",
            "result": "PASS",
            "evidence_or_action": "Extruded prismatic parts printed flat/axial; supports=none in print_profiles.csv",
        },
        {
            "check_id": "DFM-005",
            "area": "Additive",
            "check": "Sealing surfaces are moulded/compression-moulded, not FDM",
            "rule": "IP67 gasket rule",
            "result": "PASS",
            "evidence_or_action": "PRT-007/018 prototype gaskets marked prototype fit only; production silicone/TPU moulded",
        },
        {
            "check_id": "DFM-006",
            "area": "Metal",
            "check": "7075-T6 parts use 3-axis accessible features and standard tools",
            "rule": "CNC DFM",
            "result": "PASS",
            "evidence_or_action": "Chassis ring, bracket, cassette frame designed with open pockets and through holes",
        },
        {
            "check_id": "DFM-007",
            "area": "Metal",
            "check": "CFRP tubes use standard OD/ID and bonded end fittings with cross-pin",
            "rule": "tube DFM",
            "result": "PASS",
            "evidence_or_action": "PRT-MET-006/007/008 specification and bond proof requirement",
        },
        {
            "check_id": "DFM-008",
            "area": "Metal",
            "check": "Critical tolerances commensurate with function and standard fits",
            "rule": "tolerance stack",
            "result": "PASS",
            "evidence_or_action": "5 stacks pass worst-case; see tolerance_stack.csv",
        },
        {
            "check_id": "DFA-001",
            "area": "Assembly",
            "check": "Six leg modules identical; part count reduced",
            "rule": "commonality",
            "result": "PASS",
            "evidence_or_action": "Leg structure and actuator identical x6; 18 bearings, 6 brackets",
        },
        {
            "check_id": "DFA-002",
            "area": "Assembly",
            "check": "Positive-locked fasteners and defined torque/threadlocker",
            "rule": "fastener retention",
            "result": "PASS",
            "evidence_or_action": "M3 A2-70 + threadlocker/Nord-Lock, witness marks; metal_parts_specification.md",
        },
        {
            "check_id": "DFA-003",
            "area": "Assembly",
            "check": "No hidden or single-fault unsafe release path",
            "rule": "single placement gate",
            "result": "PASS",
            "evidence_or_action": "Latch normally closed; latch rail hardware AND arm switch + MCU enable; one incoming RELEASED transition",
        },
        {
            "check_id": "DFA-004",
            "area": "Assembly",
            "check": "Service access to E-stop, arm switch, battery, payload without tools/with simple tool",
            "rule": "serviceability",
            "result": "PASS",
            "evidence_or_action": "Guarded E-stop/arm switch on exterior; battery cassette replaceable; markers recoverable by hand tool",
        },
        {
            "check_id": "DFA-005",
            "area": "Manufacturing",
            "check": "Injection-moulding draft/undercut review complete",
            "rule": "production tooling DFM",
            "result": "OPEN",
            "evidence_or_action": "OA-07: moulding draft, gate locations, and tooling review deferred to design freeze / pilot production; printed prototypes have no draft requirement",
        },
        {
            "check_id": "DFA-006",
            "area": "Manufacturing",
            "check": "Supplier mass and load rating confirmation for actuators, bearings, battery",
            "rule": "supplier data",
            "result": "OPEN",
            "evidence_or_action": "OA-02: 25 g/unit actuator, avionics, battery, and bearing ratings require supplier/PCB data; RISK-003/RISK-026",
        },
        {
            "check_id": "DFA-007",
            "area": "Manufacturing",
            "check": "Sealing validation and lubricant compatibility for IP67 materials",
            "rule": "environmental sealing",
            "result": "OPEN",
            "evidence_or_action": "OA-07: elastomer/fluid compatibility and IP67 test planned P9/external; printed gaskets are prototype only",
        },
        {
            "check_id": "DFA-008",
            "area": "Manufacturing",
            "check": "Hot-ambient thermal derating closure for +55 C ambient",
            "rule": "SYS-PWR-003 / SYS-ENV-001 conflict",
            "result": "OPEN",
            "evidence_or_action": "OA-01 continues from P2; P3 identified chassis as heat spreader but +55 C ambient cell limit conflict remains P4/ECR",
        },
    ]
    path = DATA_DIR / "dfm_dfa_checks.csv"
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def generate(output_dir: Path = DRAWINGS_DIR) -> list[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    drawings = {
        "PRT-MET-001_chassis_plate.svg": _plate_drawing(),
        "PRT-MET-002_coxa_bracket.svg": _bracket_drawing(),
        "PRT-MET-003_upper_ring.svg": _ring_drawing(),
        "PRT-MET-004_payload_frame.svg": _payload_frame_drawing(),
        "PRT-MET-005_joint_pin.svg": _joint_pin_drawing(),
        "PRT-MET-006_femur_tube.svg": _tube_drawing("PRT-MET-006", "CFRP Femur Tube", 110.0, 5.89),
        "PRT-MET-007_tibia_tube.svg": _tube_drawing("PRT-MET-007", "CFRP Tibia Tube", 145.0, 7.76),
        "PRT-MET-008_leg_end_fitting.svg": _fitting_drawing(),
    }
    written: list[Path] = []
    for name, content in drawings.items():
        path = output_dir / name
        path.write_text(content, encoding="utf-8")
        written.append(path)
    return written


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=DRAWINGS_DIR)
    args = parser.parse_args(argv)
    paths = generate(args.output_dir)
    write_metal_parts()
    write_dfm_checks()
    print(f"Generated {len(paths)} reference SVG drawings, metal_parts.csv, dfm_dfa_checks.csv")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
