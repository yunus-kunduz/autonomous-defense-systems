#!/usr/bin/env python3
"""Validate the P3 mechanical/manufacturing baseline and safety boundary for Project 02."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
import struct
import sys
from pathlib import Path
from typing import Any, Sequence

PROJECT_ROOT = Path(__file__).resolve().parents[2]
MECH = Path("03-mechanical-design-and-manufacturing")

REQUIRED_P3_DOCS: tuple[str, ...] = (
    f"{MECH}/README.md",
    f"{MECH}/mechanical_design_report.md",
    f"{MECH}/kinematics_and_gait/kinematics_gait_report.md",
    f"{MECH}/structural/structural_analysis_report.md",
    f"{MECH}/bom/bom_and_mass_budget.md",
    f"{MECH}/tolerance/tolerance_stack_report.md",
    f"{MECH}/payload/payload_retention_release_report.md",
    f"{MECH}/manufacturing/print_profiles.md",
    f"{MECH}/manufacturing/metal_parts_specification.md",
    f"{MECH}/manufacturing/dfm_dfa_review.md",
    f"{MECH}/cdr_input/cdr_checklist.md",
    f"{MECH}/analysis/run_p3_analysis.py",
    f"{MECH}/cad/generate_stls.py",
    f"{MECH}/manufacturing/generate_drawings.py",
    f"{MECH}/data/design_parameters.json",
    f"{MECH}/data/p3_analysis_results.json",
    f"{MECH}/data/bom.csv",
    f"{MECH}/data/print_profiles.csv",
    f"{MECH}/data/tolerance_stack.csv",
    f"{MECH}/data/p3_traceability.csv",
    f"{MECH}/data/metal_parts.csv",
    f"{MECH}/data/dfm_dfa_checks.csv",
    f"{MECH}/exports/stl_manifest.json",
    "12-results-and-evidence/p3/p3_verification_summary.md",
)

REQUIRED_HEADINGS: dict[str, tuple[str, ...]] = {
    f"{MECH}/README.md": (
        "## Scope boundary",
        "## Deliverables",
        "## Key results",
        "## Open actions",
    ),
    f"{MECH}/mechanical_design_report.md": (
        "## 1. Design summary",
        "## 2. Coordinate system and architecture",
        "## 3. Subsystem description",
        "## 6. Manufacturing and assembly strategy",
        "## 8. Limitations",
    ),
    f"{MECH}/kinematics_and_gait/kinematics_gait_report.md": (
        "## 1. Geometry and conventions",
        "## 3. Executed results — flat nominal gait",
        "## 4. IK/FK grid, workspace and step posture",
        "## 5. Slope gait and static stability",
    ),
    f"{MECH}/structural/structural_analysis_report.md": (
        "## 1. Materials and allowable basis",
        "## 2. Load cases",
        "## 3. Results",
        "## 4. Summary and open actions",
    ),
    f"{MECH}/bom/bom_and_mass_budget.md": (
        "## 1. Summary",
        "## 2. Allocated-mass sensitivity",
        "## 3. Bottom-up BOM lines",
    ),
    f"{MECH}/tolerance/tolerance_stack_report.md": (
        "## 2. Stack results",
        "## 3. Stack derivations and notes",
        "## 4. Limitations and actions",
    ),
    f"{MECH}/payload/payload_retention_release_report.md": (
        "## 1. Architecture and safety boundary",
        "## 2. Retention under shock and vibration",
        "## 3. Actuation and release force margin",
        "## 4. Stored energy and zero-launch release",
    ),
    f"{MECH}/manufacturing/print_profiles.md": ("## 2. Profile table", "## 4. Mesh validation"),
    f"{MECH}/manufacturing/metal_parts_specification.md": (
        "## 1. Part register",
        "## 4. Fastener torque and positive locking",
        "## 6. Inspection and quality plan",
        "## 7. Safety, handling, and release status",
    ),
    f"{MECH}/manufacturing/dfm_dfa_review.md": (
        "## 1. Check results",
        "## 5. Open actions before design freeze / pilot production",
    ),
    f"{MECH}/cdr_input/cdr_checklist.md": (
        "## 1. Entry criteria",
        "## 2. P3 deliverables against exit criteria",
        "## 3. Safety boundary checks",
        "## 4. Open actions",
        "## 5. Gate recommendation",
    ),
    "12-results-and-evidence/p3/p3_verification_summary.md": (
        "## 1. Executed commands and results",
        "## 4. P3 test inventory",
        "## 5. Limitations and open items",
    ),
}

REQUIRED_PHRASES: dict[str, tuple[str, ...]] = {
    f"{MECH}/mechanical_design_report.md": ("not fea", "not released for production"),
    f"{MECH}/structural/structural_analysis_report.md": ("no fea solver", "not bench"),
    f"{MECH}/bom/bom_and_mass_budget.md": ("allocations", "headroom"),
    f"{MECH}/manufacturing/print_profiles.md": ("no slicer", "not executed"),
    f"{MECH}/manufacturing/metal_parts_specification.md": (
        "not released for production",
        "first-article",
    ),
    f"{MECH}/manufacturing/dfm_dfa_review.md": ("12 pass", "4 open"),
    f"{MECH}/payload/payload_retention_release_report.md": (
        "not executed",
        "single placement gate",
    ),
    f"{MECH}/cdr_input/cdr_checklist.md": ("self-assessed pass", "no certification"),
}

BACKTICK_RE = re.compile(r"(?<!`)`([^`\n]+)`(?!`)")
FORBIDDEN_IDENTIFIER_RE = re.compile(
    r"(?:^|[._-])(mine|landmine|pyro|pyrotechnic|explosive|incendiary|weapon|effector|"
    r"targeting|engagement|munition|warhead|camo|camouflage|stealth|covert)(?:[._-]|$)",
    re.IGNORECASE,
)

EXPECTED_PRINTED_IDS = {f"PRT-{number:03d}" for number in range(1, 19)}
EXPECTED_METAL_IDS = {f"PRT-MET-{number:03d}" for number in range(1, 10)}

BOM_COLUMNS = [
    "bom_id",
    "part_id",
    "part_name",
    "category",
    "quantity",
    "material",
    "process",
    "unit_mass_g",
    "total_mass_g",
    "component_id",
    "requirement_ids",
    "data_source",
    "notes",
]
PROFILE_COLUMNS = [
    "part_id",
    "part_name",
    "file_stem",
    "stl_file",
    "quantity_per_robot",
    "material",
    "process",
    "thickness_mm",
    "printer_class",
    "nozzle_mm",
    "layer_height_mm",
    "walls",
    "infill_pattern",
    "infill_percent",
    "orientation",
    "supports",
    "nozzle_temp_c",
    "bed_temp_c",
    "drying",
    "post_processing",
    "min_wall_mm",
    "min_feature_mm",
    "notes",
]
TOLERANCE_COLUMNS = [
    "stack_id",
    "stack_name",
    "contributors",
    "nominal_mm",
    "worst_case_tol_mm",
    "rss_tol_mm",
    "worst_min_mm",
    "worst_max_mm",
    "rss_min_mm",
    "rss_max_mm",
    "spec_min_mm",
    "spec_max_mm",
    "passes",
]
TRACE_COLUMNS = [
    "artifact_id",
    "artifact",
    "path",
    "evidence_path",
    "requirements",
    "verification_method",
    "status",
]
METAL_COLUMNS = [
    "part_id",
    "part_name",
    "material",
    "stock",
    "process",
    "finish",
    "quantity",
    "mass_g",
    "critical_dimensions",
    "tolerance",
    "datum",
    "inspection",
    "notes",
]
DFM_COLUMNS = ["check_id", "area", "check", "rule", "result", "evidence_or_action"]


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _approx(actual: float, expected: float, tol: float = 0.01) -> bool:
    return abs(actual - expected) <= tol


def _load_json_object(path: Path, label: str, errors: list[str]) -> dict[str, Any] | None:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"{label}: cannot parse JSON ({exc})")
        return None
    if not isinstance(raw, dict):
        errors.append(f"{label}: top-level JSON must be an object")
        return None
    return raw


def _read_csv(
    path: Path, columns: list[str], label: str, errors: list[str]
) -> list[dict[str, str]] | None:
    try:
        with path.open(newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            if reader.fieldnames != columns:
                errors.append(f"{label}: unexpected CSV columns {reader.fieldnames}")
                return None
            rows = list(reader)
    except OSError as exc:
        errors.append(f"{label}: cannot read CSV ({exc})")
        return None
    if not rows:
        errors.append(f"{label}: CSV has no rows")
        return None
    return rows


def _scan_json_strings(value: Any, label: str, errors: list[str]) -> None:
    if isinstance(value, str):
        if FORBIDDEN_IDENTIFIER_RE.search(value):
            errors.append(f"{label}: forbidden identifier token in '{value[:80]}'")
    elif isinstance(value, dict):
        for key, item in value.items():
            if FORBIDDEN_IDENTIFIER_RE.search(str(key)):
                errors.append(f"{label}: forbidden identifier key '{key}'")
            _scan_json_strings(item, label, errors)
    elif isinstance(value, list):
        for item in value:
            _scan_json_strings(item, label, errors)


def _mesh_signature(path: Path, label: str, errors: list[str]) -> dict[str, Any] | None:
    try:
        data = path.read_bytes()
    except OSError as exc:
        errors.append(f"{label}: cannot read STL ({exc})")
        return None
    if len(data) < 84:
        errors.append(f"{label}: truncated STL (< 84 bytes)")
        return None
    count = struct.unpack_from("<I", data, 80)[0]
    if len(data) != 84 + 50 * count:
        errors.append(f"{label}: STL size {len(data)} inconsistent with triangle count {count}")
        return None
    if count < 4:
        errors.append(f"{label}: STL has too few triangles ({count})")
        return None

    edge_count: dict[tuple[tuple[float, float, float], tuple[float, float, float]], int] = {}
    directed: dict[tuple[tuple[float, float, float], tuple[float, float, float]], int] = {}
    parent: dict[tuple[float, float, float], tuple[float, float, float]] = {}

    def find(node: tuple[float, float, float]) -> tuple[float, float, float]:
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    def union(first: tuple[float, float, float], second: tuple[float, float, float]) -> None:
        root_a = find(first)
        root_b = find(second)
        if root_a != root_b:
            parent[root_b] = root_a

    xs: list[float] = []
    ys: list[float] = []
    zs: list[float] = []
    signed_volume6 = 0.0
    degenerate = 0
    for index in range(count):
        offset = 84 + 50 * index
        values = struct.unpack_from("<12fH", data, offset)
        v1 = (float(values[3]), float(values[4]), float(values[5]))
        v2 = (float(values[6]), float(values[7]), float(values[8]))
        v3 = (float(values[9]), float(values[10]), float(values[11]))
        if any(not math.isfinite(component) for component in (*v1, *v2, *v3)):
            errors.append(f"{label}: non-finite vertex in triangle {index}")
            return None
        xs.extend((v1[0], v2[0], v3[0]))
        ys.extend((v1[1], v2[1], v3[1]))
        zs.extend((v1[2], v2[2], v3[2]))
        cross_x = (v2[1] - v1[1]) * (v3[2] - v1[2]) - (v2[2] - v1[2]) * (v3[1] - v1[1])
        cross_y = (v2[2] - v1[2]) * (v3[0] - v1[0]) - (v2[0] - v1[0]) * (v3[2] - v1[2])
        cross_z = (v2[0] - v1[0]) * (v3[1] - v1[1]) - (v2[1] - v1[1]) * (v3[0] - v1[0])
        area2 = math.sqrt(cross_x * cross_x + cross_y * cross_y + cross_z * cross_z)
        if area2 < 1e-9:
            degenerate += 1
        signed_volume6 += (
            v1[0] * (v2[1] * v3[2] - v2[2] * v3[1])
            - v1[1] * (v2[0] * v3[2] - v2[2] * v3[0])
            + v1[2] * (v2[0] * v3[1] - v2[1] * v3[0])
        )
        keys = [
            (round(point[0], 4), round(point[1], 4), round(point[2], 4)) for point in (v1, v2, v3)
        ]
        for key in keys:
            parent.setdefault(key, key)
        for first, second in ((keys[0], keys[1]), (keys[1], keys[2]), (keys[2], keys[0])):
            edge = (first, second) if first < second else (second, first)
            edge_count[edge] = edge_count.get(edge, 0) + 1
            directed[(first, second)] = directed.get((first, second), 0) + 1
            union(first, second)

    watertight = all(value == 2 for value in edge_count.values())
    oriented = all(
        directed.get((first, second), 0) == 1 and directed.get((second, first), 0) == 1
        for first, second in edge_count
    )
    shells = len({find(node) for node in parent})
    volume = signed_volume6 / 6.0
    bbox_min = (min(xs), min(ys), min(zs))
    bbox_max = (max(xs), max(ys), max(zs))
    return {
        "triangle_count": count,
        "volume_mm3": volume,
        "watertight": watertight and degenerate == 0,
        "manifold": oriented,
        "outward_normals": volume > 0.0 and oriented,
        "shell_count": shells,
        "bbox_min": bbox_min,
        "bbox_max": bbox_max,
        "degenerate_triangles": degenerate,
    }


def _validate_stls(
    project_root: Path, params: dict[str, Any], manifest: dict[str, Any], errors: list[str]
) -> list[dict[str, Any]]:
    mech = project_root / MECH
    parts = manifest.get("parts")
    if not isinstance(parts, list) or len(parts) != 18:
        errors.append("stl_manifest.json: expected exactly 18 printed part definitions")
        return []
    summary = manifest.get("summary", {})
    if not isinstance(summary, dict):
        errors.append("stl_manifest.json: missing summary object")
        return []
    if (
        summary.get("part_definitions") != 18
        or summary.get("total_printed_quantity_per_robot") != 67
    ):
        errors.append("stl_manifest.json: summary counts must be 18 parts / 67 printed units")
    for flag in ("all_watertight", "all_manifold", "all_fit_build_volume"):
        if summary.get(flag) is not True:
            errors.append(f"stl_manifest.json: summary.{flag} must be true")

    generator = manifest.get("generator", {})
    generator_path = mech / "cad" / "generate_stls.py"
    if generator_path.is_file() and isinstance(generator, dict):
        if generator.get("source_sha256") != _sha256(generator_path):
            errors.append(
                "stl_manifest.json: generator source_sha256 does not match cad/generate_stls.py"
            )
    if generator_path.is_file():
        if generator.get("parameters_sha256") != _sha256(mech / "data" / "design_parameters.json"):
            errors.append(
                "stl_manifest.json: parameters_sha256 does not match design_parameters.json"
            )
    build = manifest.get("printer_envelope_mm", [])
    if not isinstance(build, list) or len(build) != 3:
        errors.append("stl_manifest.json: printer_envelope_mm must be a 3-element list")
        build = [220.0, 220.0, 250.0]

    materials = params.get("materials", {})
    part_ids: set[str] = set()
    quantity_sum = 0
    volume_sum = 0.0
    for part in parts:
        if not isinstance(part, dict):
            errors.append("stl_manifest.json: part entry is not an object")
            continue
        part_id = str(part.get("part_id", ""))
        part_ids.add(part_id)
        label = f"STL {part_id}"
        quantity_sum += int(part.get("quantity_per_robot", 0))
        stl_rel = str(part.get("stl_file", ""))
        stl_path = (mech / "exports" / stl_rel).resolve()
        if not stl_path.is_file():
            errors.append(f"{label}: missing STL file exports/{stl_rel}")
            continue
        digest = _sha256(stl_path)
        if digest != part.get("stl_sha256"):
            errors.append(f"{label}: SHA-256 mismatch against manifest")
        if stl_path.stat().st_size != part.get("stl_bytes"):
            errors.append(f"{label}: byte size mismatch against manifest")
        signature = _mesh_signature(stl_path, label, errors)
        if signature is None:
            continue
        if not signature["watertight"]:
            errors.append(
                f"{label}: mesh is not watertight/manifold-clean (degenerate={signature['degenerate_triangles']})"
            )
        if not signature["manifold"]:
            errors.append(f"{label}: mesh has inconsistent edge orientation (not manifold)")
        if not signature["outward_normals"]:
            errors.append(f"{label}: mesh normals are not outward (signed volume <= 0)")
        if signature["shell_count"] != 1:
            errors.append(f"{label}: mesh has {signature['shell_count']} shells, expected 1")
        if signature["triangle_count"] != part.get("triangle_count"):
            errors.append(f"{label}: triangle count mismatch against manifest")
        if not _approx(float(signature["volume_mm3"]), float(part.get("volume_mm3", -1)), 1.0):
            errors.append(
                f"{label}: recomputed volume {signature['volume_mm3']:.2f} != manifest {part.get('volume_mm3')}"
            )
        for axis, axis_name in enumerate(("X", "Y", "Z")):
            extent = signature["bbox_max"][axis] - signature["bbox_min"][axis]
            if extent > float(build[axis]) + 1e-3 or extent <= 0.0:
                errors.append(
                    f"{label}: bbox extent {axis_name}={extent:.1f} mm exceeds build volume {build[axis]}"
                )
        material_key = str(part.get("material_key", ""))
        material = materials.get(material_key)
        if not isinstance(material, dict) or "density_g_cm3" not in material:
            errors.append(f"{label}: unknown material_key '{material_key}'")
        else:
            expected_mass = (
                float(signature["volume_mm3"]) * float(material["density_g_cm3"]) / 1000.0
            )
            if not _approx(expected_mass, float(part.get("solid_mass_g", -1)), 0.01):
                errors.append(
                    f"{label}: recomputed solid mass {expected_mass:.3f} g != manifest {part.get('solid_mass_g')} g"
                )
        if part.get("watertight") is not True or part.get("manifold") is not True:
            errors.append(f"{label}: manifest flags watertight/manifold must be true")
        if part.get("outward_normals") is not True or part.get("fits_build_volume") is not True:
            errors.append(f"{label}: manifest flags outward_normals/fits_build_volume must be true")
        if part.get("shell_count") != 1:
            errors.append(f"{label}: manifest shell_count must be 1")
        profile = part.get("print_profile", {})
        if not isinstance(profile, dict) or not profile:
            errors.append(f"{label}: missing print_profile in manifest")
        volume_sum += float(signature["volume_mm3"])

    if part_ids != EXPECTED_PRINTED_IDS:
        errors.append(
            f"stl_manifest.json: printed part IDs mismatch (missing={sorted(EXPECTED_PRINTED_IDS - part_ids)})"
        )
    if quantity_sum != 67:
        errors.append(f"stl_manifest.json: quantity sum {quantity_sum} != 67")
    if not _approx(volume_sum, float(summary.get("total_solid_volume_mm3", -1)), 1.0):
        errors.append(
            "stl_manifest.json: total_solid_volume_mm3 does not match recomputed STL volumes"
        )
    return [part for part in parts if isinstance(part, dict)]


def _validate_profiles(
    project_root: Path, manifest_parts: list[dict[str, Any]], errors: list[str]
) -> None:
    path = project_root / MECH / "data" / "print_profiles.csv"
    rows = _read_csv(path, PROFILE_COLUMNS, "print_profiles.csv", errors)
    if rows is None:
        return
    manifest_by_id = {str(part["part_id"]): part for part in manifest_parts}
    if len(rows) != 18:
        errors.append(f"print_profiles.csv: expected 18 rows, got {len(rows)}")
    seen: set[str] = set()
    quantity_sum = 0
    for row in rows:
        part_id = row["part_id"]
        if part_id in seen:
            errors.append(f"print_profiles.csv: duplicate part_id {part_id}")
        seen.add(part_id)
        for column in PROFILE_COLUMNS:
            if not row[column].strip():
                errors.append(f"print_profiles.csv {part_id}: empty field '{column}'")
        if part_id not in manifest_by_id:
            errors.append(f"print_profiles.csv: {part_id} not present in STL manifest")
            continue
        part = manifest_by_id[part_id]
        if int(row["quantity_per_robot"]) != int(part["quantity_per_robot"]):
            errors.append(f"print_profiles.csv {part_id}: quantity mismatch against STL manifest")
        if row["stl_file"] != part["stl_file"]:
            errors.append(f"print_profiles.csv {part_id}: stl_file mismatch against STL manifest")
        if row["material"] != part["material"]:
            errors.append(f"print_profiles.csv {part_id}: material mismatch against STL manifest")
        if row["supports"].strip().lower() != "none":
            errors.append(
                f"print_profiles.csv {part_id}: supports must be 'none' for the baseline design"
            )
        try:
            nozzle = float(row["nozzle_mm"])
            layer = float(row["layer_height_mm"])
            walls = int(row["walls"])
            infill = float(row["infill_percent"])
            nozzle_temp = float(row["nozzle_temp_c"])
            bed_temp = float(row["bed_temp_c"])
            min_wall = float(row["min_wall_mm"])
            min_feature = float(row["min_feature_mm"])
            quantity = int(row["quantity_per_robot"])
        except ValueError:
            errors.append(f"print_profiles.csv {part_id}: non-numeric process field")
            continue
        quantity_sum += quantity
        if nozzle != 0.4:
            errors.append(f"print_profiles.csv {part_id}: nozzle must be 0.4 mm")
        if not 0.08 <= layer <= 0.3:
            errors.append(
                f"print_profiles.csv {part_id}: layer height {layer} outside 0.08-0.30 mm"
            )
        if walls < 2:
            errors.append(f"print_profiles.csv {part_id}: fewer than 2 walls")
        if not 25.0 <= infill <= 100.0:
            errors.append(f"print_profiles.csv {part_id}: infill {infill} outside 25-100 %")
        if nozzle_temp <= 180.0 or bed_temp <= 0.0:
            errors.append(f"print_profiles.csv {part_id}: implausible print temperatures")
        if min_wall < 1.2 or min_feature < 0.8:
            errors.append(f"print_profiles.csv {part_id}: violates minimum wall/feature rule")
    if seen != EXPECTED_PRINTED_IDS:
        errors.append("print_profiles.csv: part IDs do not match all 18 printed parts")
    if quantity_sum != 67:
        errors.append(f"print_profiles.csv: quantity sum {quantity_sum} != 67")


def _validate_bom(
    project_root: Path,
    params: dict[str, Any],
    manifest_parts: list[dict[str, Any]],
    results: dict[str, Any],
    errors: list[str],
) -> None:
    mech = project_root / MECH
    rows = _read_csv(mech / "data" / "bom.csv", BOM_COLUMNS, "bom.csv", errors)
    if rows is None:
        return
    manifest_by_id = {str(part["part_id"]): part for part in manifest_parts}
    seen_ids: set[str] = set()
    seen_parts: set[str] = set()
    total = 0.0
    category: dict[str, float] = {}
    printed_qty = 0
    for index, row in enumerate(rows, start=1):
        bom_id = row["bom_id"]
        if bom_id != f"BOM-{index:03d}":
            errors.append(f"bom.csv: expected BOM-{index:03d}, got {bom_id}")
        if bom_id in seen_ids:
            errors.append(f"bom.csv: duplicate {bom_id}")
        seen_ids.add(bom_id)
        part_id = row["part_id"]
        if part_id in seen_parts:
            errors.append(f"bom.csv: duplicate part_id {part_id}")
        seen_parts.add(part_id)
        if not row["component_id"].strip() or not row["requirement_ids"].strip():
            errors.append(f"bom.csv {bom_id}: component_id and requirement_ids are required")
        try:
            quantity = int(row["quantity"])
            unit = float(row["unit_mass_g"])
            line_total = float(row["total_mass_g"])
        except ValueError:
            errors.append(f"bom.csv {bom_id}: non-numeric quantity/mass")
            continue
        if quantity <= 0 or unit <= 0:
            errors.append(f"bom.csv {bom_id}: quantity and unit mass must be positive")
        if not _approx(unit * quantity, line_total, 0.02):
            errors.append(
                f"bom.csv {bom_id}: total mass {line_total} != unit x quantity {unit * quantity}"
            )
        total += line_total
        category[row["category"]] = category.get(row["category"], 0.0) + line_total
        if part_id in manifest_by_id:
            printed_qty += quantity
            part = manifest_by_id[part_id]
            if not _approx(unit, float(part["solid_mass_g"]), 0.002):
                errors.append(
                    f"bom.csv {bom_id}: printed part unit mass does not match STL solid mass"
                )
            if quantity != int(part["quantity_per_robot"]):
                errors.append(
                    f"bom.csv {bom_id}: printed part quantity does not match STL manifest"
                )
    if len(rows) != 48:
        errors.append(f"bom.csv: expected 48 BOM lines, got {len(rows)}")
    if printed_qty != 67:
        errors.append(f"bom.csv: printed part quantity sum {printed_qty} != 67")
    if not _approx(total, 1981.556, 0.02):
        errors.append(f"bom.csv: total mass {total:.3f} g does not match expected 1981.556 g")
    if total > 2000.0 + 1e-6:
        errors.append(f"bom.csv: total mass {total:.3f} g exceeds 2000 g ceiling")
    payload = category.get("PAYLOAD", 0.0)
    if payload <= 0.0:
        errors.append("bom.csv: missing PAYLOAD category")
    else:
        fraction = payload / total
        if not 0.20 <= fraction <= 0.30:
            errors.append(f"bom.csv: payload fraction {fraction:.4f} outside 20-30 %")
    if not _approx(category.get("ACTUATORS", 0.0), 450.0, 0.02):
        errors.append("bom.csv: ACTUATORS mass must equal 18 x 25 g = 450 g allocation")
    if not _approx(payload, 449.4, 0.05):
        errors.append(f"bom.csv: payload mass {payload:.3f} g does not match 449.4 g roll-up")

    mass = results.get("mass_rollup", {})
    if not isinstance(mass, dict):
        errors.append("p3_analysis_results.json: missing mass_rollup")
        return
    if not _approx(float(mass.get("total_mass_g", -1)), total, 0.02):
        errors.append("p3_analysis_results.json: mass_rollup total does not match bom.csv")
    if not _approx(float(mass.get("payload_mass_g", -1)), payload, 0.05):
        errors.append("p3_analysis_results.json: mass_rollup payload does not match bom.csv")
    if (
        mass.get("mass_target_passes") is not True
        or mass.get("payload_fraction_passes") is not True
    ):
        errors.append("p3_analysis_results.json: mass target/payload fraction must pass")
    if int(mass.get("bom_line_count", 0)) != len(rows):
        errors.append("p3_analysis_results.json: mass_rollup bom_line_count mismatch")
    # Marker/sensor-node unit masses against the configured counts.
    payload_cfg = params.get("payload", {})
    marker_total = sum(
        float(row["total_mass_g"])
        for row in rows
        if row["part_id"] in {"PRT-010", "PRT-011", "PRT-012", "PRT-PAY-004"}
    )
    sensor_total = sum(
        float(row["total_mass_g"])
        for row in rows
        if row["part_id"]
        in {"PRT-013", "PRT-014", "PRT-015", "PRT-016", "PRT-018", "PRT-BAT-004", "PRT-PAY-005"}
    )
    if (
        int(payload_cfg.get("marker_count", 0)) != 4
        or int(payload_cfg.get("sensor_node_count", 0)) != 4
    ):
        errors.append("design_parameters.json: expected 4 markers and 4 sensor nodes")
    if not _approx(marker_total, 208.008, 0.05) or not _approx(sensor_total, 241.392, 0.05):
        errors.append("bom.csv: marker/sensor-node totals do not match 4x52.002 g / 4x60.348 g")


def _validate_tolerances(
    project_root: Path, params: dict[str, Any], results: dict[str, Any], errors: list[str]
) -> None:
    rows = _read_csv(
        project_root / MECH / "data" / "tolerance_stack.csv",
        TOLERANCE_COLUMNS,
        "tolerance_stack.csv",
        errors,
    )
    if rows is None:
        return
    tol = params["tolerance_inputs"]
    kin = params["kinematics"]
    payload = params["payload"]
    expected: dict[str, tuple[float, float, float, float, float, float]] = {}

    nominal_001 = (
        float(tol["housing_depth_mm"])
        - float(tol["bearing_width_mm"])
        - float(tol["retaining_shim_mm"])
    )
    worst_001 = (
        float(tol["housing_depth_tol_mm"])
        + float(tol["bearing_width_tol_mm"])
        + float(tol["retaining_shim_tol_mm"])
    )
    expected["TOL-001"] = (
        nominal_001,
        worst_001,
        nominal_001 - worst_001,
        nominal_001 + worst_001,
        float(tol["axial_play_min_mm"]),
        float(tol["axial_play_max_mm"]),
    )

    backlash = math.radians(float(tol["joint_backlash_deg"]))
    worst_002 = (
        float(tol["leg_mount_position_mm"])
        + float(tol["femur_length_mm"])
        + float(tol["tibia_length_mm"])
        + (float(kin["nominal_stance_radius_mm"]) - float(kin["coxa_axis_radius_mm"]))
        * math.sin(backlash)
        + float(kin["tibia_length_mm"]) * math.sin(backlash)
        + 20.0 * math.sin(backlash)
    )
    target_002 = float(tol["foot_position_target_mm"])
    expected["TOL-002"] = (0.0, worst_002, -worst_002, worst_002, -target_002, target_002)

    nominal_003 = float(tol["cell_bore_diameter_mm"]) - float(
        payload["sensor_node_cell"]["diameter_mm"]
    )
    worst_003 = float(tol["cell_diameter_tolerance_mm"]) + float(tol["cell_bore_tol_mm"])
    expected["TOL-003"] = (
        nominal_003,
        worst_003,
        nominal_003 - worst_003,
        nominal_003 + worst_003,
        float(tol["cell_bore_clearance_min_mm"]),
        float(tol["cell_bore_clearance_max_mm"]),
    )

    height = tol["marker_height_contributors_mm"]
    nominal_004 = (
        float(height["base_thickness"])
        + float(height["lower_section"])
        + float(height["upper_section"])
        + float(height["hinge_offset"])
    )
    worst_004 = (
        float(height["base_tol"])
        + float(height["lower_tol"])
        + float(height["upper_tol"])
        + float(height["hinge_tol"])
    )
    expected["TOL-004"] = (
        nominal_004,
        worst_004,
        nominal_004 - worst_004,
        nominal_004 + worst_004,
        float(payload["marker_min_height_mm"]),
        nominal_004 + 5.0,
    )

    protrusion = tol["latch_protrusion_contributors_mm"]
    nominal_005 = float(protrusion["nominal_protrusion"])
    worst_005 = (
        float(protrusion["pawl_tol"])
        + float(protrusion["cell_slot_position_tol"])
        + float(protrusion["lever_pivot_tol"])
        + float(protrusion["bracket_tol"])
    )
    expected["TOL-005"] = (
        nominal_005,
        worst_005,
        nominal_005 - worst_005,
        nominal_005 + worst_005,
        float(tol["latch_min_protrusion_mm"]),
        nominal_005 + 0.6,
    )

    if [row["stack_id"] for row in rows] != [f"TOL-{number:03d}" for number in range(1, 6)]:
        errors.append("tolerance_stack.csv: stack IDs must be TOL-001..TOL-005 in order")
    for row in rows:
        stack_id = row["stack_id"]
        if row["passes"].strip().lower() != "true":
            errors.append(f"tolerance_stack.csv {stack_id}: stack must pass worst case")
        if stack_id not in expected:
            continue
        nominal, worst, low, high, lower_spec, upper_spec = expected[stack_id]
        try:
            values = (
                float(row["nominal_mm"]),
                float(row["worst_case_tol_mm"]),
                float(row["worst_min_mm"]),
                float(row["worst_max_mm"]),
                float(row["spec_min_mm"]),
                float(row["spec_max_mm"]),
            )
        except ValueError:
            errors.append(f"tolerance_stack.csv {stack_id}: non-numeric stack value")
            continue
        for actual, target, name in zip(
            values,
            (nominal, worst, low, high, lower_spec, upper_spec),
            ("nominal", "worst tolerance", "worst min", "worst max", "spec min", "spec max"),
        ):
            if not _approx(actual, target, 0.002):
                errors.append(
                    f"tolerance_stack.csv {stack_id}: {name} {actual} != recomputed {target:.4f}"
                )
        if low < float(row["spec_min_mm"]) - 1e-6 or high > float(row["spec_max_mm"]) + 1e-6:
            errors.append(f"tolerance_stack.csv {stack_id}: worst-case bounds outside spec limits")
        rss = float(row["rss_tol_mm"])
        if rss > worst + 1e-6 or rss <= 0.0:
            errors.append(
                f"tolerance_stack.csv {stack_id}: RSS tolerance must be positive and <= worst case"
            )

    # Cross-check the JSON tolerance stack results against the CSV.
    json_stacks = results.get("tolerance_stacks", [])
    if not isinstance(json_stacks, list) or len(json_stacks) != 5:
        errors.append("p3_analysis_results.json: expected 5 tolerance stacks")
        return
    by_id = {str(item.get("stack_id")): item for item in json_stacks if isinstance(item, dict)}
    for row in rows:
        item = by_id.get(row["stack_id"])
        if item is None:
            errors.append(f"p3_analysis_results.json: missing tolerance stack {row['stack_id']}")
            continue
        if item.get("passes") is not True:
            errors.append(f"p3_analysis_results.json {row['stack_id']}: passes must be true")
        if not _approx(
            float(item.get("worst_case_tol_mm", -1)), float(row["worst_case_tol_mm"]), 0.002
        ):
            errors.append(
                f"p3_analysis_results.json {row['stack_id']}: worst-case tolerance mismatch"
            )


def _validate_structure(params: dict[str, Any], results: dict[str, Any], errors: list[str]) -> None:
    structural = results.get("structural")
    if not isinstance(structural, dict):
        errors.append("p3_analysis_results.json: missing structural results")
        return
    if structural.get("all_cases_pass") is not True:
        errors.append("p3_analysis_results.json: structural all_cases_pass must be true")
    cases = params["structural_cases"]
    materials = params["materials"]
    plate = structural.get("chassis_plate", {})
    if not isinstance(plate, dict):
        errors.append("structural: missing chassis_plate")
        return
    if bool(plate.get("passes")) is not True:
        errors.append("structural: chassis plate case must pass")
    e_plate = (
        float(materials["CFRP_quasi_isotropic"]["youngs_modulus_gpa"])
        * 1000.0
        * float(cases["chassis_effective_modulus_factor"])
    )
    inertia_plate = (
        float(cases["chassis_plate_width_mm"])
        * float(cases["chassis_plate_thickness_mm"]) ** 3
        / 12.0
    )
    deflection = (
        float(cases["chassis_effective_loading_n"])
        * float(cases["chassis_plate_simply_supported_span_mm"]) ** 3
        / (48.0 * e_plate * inertia_plate)
    )
    if not _approx(float(plate.get("deflection_mm", -1)), deflection, 0.005):
        errors.append(
            "structural: chassis plate deflection does not match closed-form recomputation"
        )
    if deflection > float(cases["max_chassis_deflection_mm"]) + 1e-9:
        errors.append("structural: chassis plate deflection exceeds limit")
    if float(cases["max_chassis_deflection_mm"]) > 0.5 + 1e-9:
        errors.append("structural: deflection limit exceeds 0.5 mm")

    tube_cfg = materials["CFRP_rollwrapped"]
    inertia_tube = (
        math.pi / 64.0 * (float(cases["tube_outer_mm"]) ** 4 - float(cases["tube_inner_mm"]) ** 4)
    )
    tubes = structural.get("leg_tubes", {})
    if not isinstance(tubes, dict):
        errors.append("structural: missing leg_tubes")
        return
    for key, length in (
        ("femur_tube_110mm", float(params["kinematics"]["femur_length_mm"])),
        ("tibia_tube_145mm", float(params["kinematics"]["tibia_length_mm"])),
    ):
        entry = tubes.get(key, {})
        impact = entry.get("impact", {}) if isinstance(entry, dict) else {}
        if not isinstance(impact, dict) or impact.get("passes") is not True:
            errors.append(f"structural: {key} impact case must pass")
            continue
        stress = (
            float(cases["impact_leg_load_n"])
            * length
            * (float(cases["tube_outer_mm"]) / 2.0)
            / inertia_tube
        )
        if not _approx(float(impact.get("bending_stress_mpa", -1)), stress, 0.5):
            errors.append(
                f"structural: {key} impact stress does not match closed-form recomputation"
            )
        safety = float(tube_cfg["bending_strength_mpa"]) / stress
        if safety < float(cases["safety_factor_yield"]):
            errors.append(f"structural: {key} impact safety factor {safety:.2f} below 2.0")

    pin = structural.get("joint_pin", {})
    if not isinstance(pin, dict) or pin.get("passes") is not True:
        errors.append("structural: joint pin case must pass")
    else:
        shear = float(pin.get("double_shear_stress_mpa", 1e9))
        if shear <= 0.0 or shear > float(pin.get("shear_yield_mpa", 0.0)):
            errors.append("structural: joint pin shear stress invalid")
        if float(pin.get("safety_factor_yield", 0.0)) < float(cases["safety_factor_yield"]):
            errors.append("structural: joint pin bending safety factor below 2.0")
    for key in ("fasteners_m3", "coxa_bracket_bearing"):
        entry = structural.get(key, {})
        if not isinstance(entry, dict) or entry.get("passes") is not True:
            errors.append(f"structural: {key} must pass")

    drop = structural.get("drop_energy_balance", {})
    if not isinstance(drop, dict) or drop.get("passes") is not True:
        errors.append("structural: drop energy balance must close with non-negative residual")
    else:
        drop_energy = 2.0 * 9.81 * float(cases["drop_height_m"])
        pad_energy = (
            6
            * 0.5
            * float(cases["impact_leg_load_n"])
            * float(cases["foot_pad_stroke_mm"])
            / 1000.0
        )
        tibia_key = "tibia_tube_145mm"
        femur_key = "femur_tube_110mm"
        leg_elastic = (
            6
            * 0.5
            * float(cases["impact_leg_load_n"])
            * (
                float(tubes[tibia_key]["impact"]["deflection_mm"])
                + float(tubes[femur_key]["impact"]["deflection_mm"])
            )
            / 1000.0
        )
        residual = drop_energy - pad_energy - leg_elastic
        if not _approx(float(drop.get("drop_energy_j", -1)), drop_energy, 0.01):
            errors.append("structural: drop energy mismatch")
        if not _approx(float(drop.get("residual_chassis_bumper_energy_j", -1)), residual, 0.02):
            errors.append("structural: drop residual energy mismatch")
        if residual < 0.0:
            errors.append("structural: drop residual energy is negative")


def _validate_kinematics(
    params: dict[str, Any], results: dict[str, Any], errors: list[str]
) -> None:
    kin_cfg = params["kinematics"]
    kin = results.get("kinematics_and_gait")
    if not isinstance(kin, dict):
        errors.append("p3_analysis_results.json: missing kinematics_and_gait")
        return
    flat = kin.get("flat_gait", {})
    if not isinstance(flat, dict):
        errors.append("kinematics: missing flat_gait")
        return
    if bool(flat.get("joint_limits_ok")) is not True or flat.get("joint_limit_violations"):
        errors.append("kinematics: flat gait has joint limit violations")
    margin = float(flat.get("min_static_margin_mm", -1.0))
    if margin < float(kin_cfg["min_static_margin_mm"]):
        errors.append(f"kinematics: flat static margin {margin:.2f} mm below 30 mm")
    if not _approx(margin, 36.699, 0.2):
        errors.append(f"kinematics: flat static margin {margin} does not match baseline 36.699 mm")
    if float(flat.get("max_reach_utilisation", 2.0)) > float(kin_cfg["max_reach_utilisation"]):
        errors.append("kinematics: flat gait reach utilisation exceeds 0.95")
    if float(flat.get("min_leg_link_clearance_mm", 0.0)) < 20.0:
        errors.append("kinematics: leg-to-leg link clearance below 20 mm")
    torques = flat.get("max_actuator_torque_nm", {})
    if not isinstance(torques, dict) or set(torques) != {"yaw", "femur", "tibia"}:
        errors.append("kinematics: missing joint torque results")
    else:
        peak = max(float(value) for value in torques.values())
        if peak > float(kin.get("actuator_targets", {}).get("peak_torque_target_nm", 3.0)) + 1e-6:
            errors.append("kinematics: peak joint torque exceeds 3.0 Nm peak target")
        if not _approx(peak, 1.8346, 0.05):
            errors.append(f"kinematics: peak joint torque {peak} does not match baseline 1.8346 Nm")
        if peak <= float(kin_cfg.get("max_configured_speed_m_s", 999)):
            pass
    targets = kin.get("actuator_targets", {})
    if not isinstance(targets, dict):
        errors.append("kinematics: missing actuator_targets")
    else:
        if targets.get("continuous_target_met") is not False:
            errors.append(
                "kinematics: actuator continuous target exceedance must be recorded as open"
            )
        if "OA-05" not in str(targets.get("open_action", "")):
            errors.append("kinematics: actuator open action must reference OA-05")

    modes = kin.get("gait_modes", {})
    if not isinstance(modes, dict):
        errors.append("kinematics: missing gait_modes")
        return
    flat_mode = modes.get("flat_nominal_100mm_stride", {})
    slope_adapted = modes.get("slope_20deg_adapted_40mm_stride", {})
    slope_full = modes.get("slope_20deg_full_100mm_stride", {})
    slope_standing = modes.get("slope_20deg_standing", {})
    for name, entry in (
        ("flat_nominal_100mm_stride", flat_mode),
        ("slope_20deg_adapted_40mm_stride", slope_adapted),
        ("slope_20deg_standing", slope_standing),
    ):
        if not isinstance(entry, dict) or entry.get("passes") is not True:
            errors.append(f"kinematics: gait mode {name} must pass")
        elif float(entry.get("min_static_margin_mm", -1.0)) < float(
            kin_cfg["min_static_margin_mm"]
        ):
            errors.append(f"kinematics: gait mode {name} margin below 30 mm")
    if not isinstance(slope_full, dict):
        errors.append("kinematics: missing full-stride slope mode")
    else:
        if slope_full.get("passes") is not False:
            errors.append(
                "kinematics: full-stride 20 deg slope mode must remain flagged as not passing the 30 mm margin"
            )
        full_margin = float(slope_full.get("min_static_margin_mm", 999.0))
        if not 0.0 < full_margin < float(kin_cfg["min_static_margin_mm"]):
            errors.append("kinematics: full-stride slope margin must be positive but below 30 mm")
        if not _approx(full_margin, 11.482, 0.3):
            errors.append(
                f"kinematics: full-stride slope margin {full_margin} does not match baseline 11.482 mm"
            )
        if "PROHIBITED" not in str(slope_full.get("controller_disposition", "")).upper():
            errors.append("kinematics: full-stride slope mode must state controller prohibition")
        adapted_margin = (
            float(slope_adapted.get("min_static_margin_mm", -1.0))
            if isinstance(slope_adapted, dict)
            else -1.0
        )
        if not _approx(adapted_margin, 37.463, 0.3):
            errors.append(
                f"kinematics: adapted slope margin {adapted_margin} does not match baseline 37.463 mm"
            )

    grid = kin.get("ik_grid", {})
    if not isinstance(grid, dict):
        errors.append("kinematics: missing ik_grid")
    else:
        if int(grid.get("feasible_points", 0)) < 200 or int(grid.get("tested_points", 0)) < 210:
            errors.append("kinematics: IK grid coverage below baseline (210 tested / 207 feasible)")
        if float(grid.get("max_roundtrip_error_mm", 1.0)) > 1e-6:
            errors.append("kinematics: IK/FK round-trip error exceeds 1e-6 mm")
        if float(grid.get("max_reach_utilisation", 2.0)) > float(kin_cfg["max_reach_utilisation"]):
            errors.append("kinematics: IK grid reach utilisation exceeds 0.95")
    poses = kin.get("step_poses", [])
    if not isinstance(poses, list) or len(poses) < 3:
        errors.append("kinematics: step pose list incomplete")
    else:
        for pose in poses:
            if not isinstance(pose, dict) or pose.get("joint_limits_ok") is not True:
                errors.append(
                    f"kinematics: step pose {pose.get('pose') if isinstance(pose, dict) else '?'} fails joint limits"
                )
            elif float(pose.get("max_reach_utilisation", 2.0)) > float(
                kin_cfg["max_reach_utilisation"]
            ):
                errors.append(f"kinematics: step pose {pose.get('pose')} exceeds reach utilisation")
    if kin.get("nominal_speed_m_s") != 0.3333:
        errors.append("kinematics: nominal speed must be 0.3333 m/s at 100 mm stride / 0.6 s")
    if (
        float(kin.get("nominal_speed_m_s", 0.0))
        < float(kin_cfg.get("max_configured_speed_m_s", 0.0)) * 0.5 - 1e-9
    ):
        if float(kin.get("nominal_speed_m_s", 0.0)) < 0.3:
            errors.append("kinematics: nominal speed below 0.3 m/s requirement")
    if float(kin.get("nominal_speed_m_s", 0.0)) > float(kin_cfg["max_configured_speed_m_s"]) + 1e-9:
        errors.append("kinematics: nominal speed above configured maximum")


def _validate_payload(params: dict[str, Any], results: dict[str, Any], errors: list[str]) -> None:
    payload_cfg = params["payload"]
    payload = results.get("payload_retention_release")
    if not isinstance(payload, dict):
        errors.append("p3_analysis_results.json: missing payload_retention_release")
        return
    worst_mass = float(payload_cfg["sensor_node_mass_g"]) / 1000.0
    shock_force = worst_mass * float(payload_cfg["retention_shock_g"]) * 9.81
    shear_area = (
        int(payload_cfg["latch_pins_per_cell"])
        * float(payload_cfg["pawl_protrusion_mm"])
        * float(payload_cfg["latch_pin_diameter_mm"])
    )
    capacity = shear_area * float(payload_cfg["latch_pawl_shear_strength_mpa"])
    sf = capacity / shock_force
    if not _approx(float(payload.get("retention_shock_force_n", -1)), shock_force, 0.02):
        errors.append("payload: retention shock force mismatch")
    if not _approx(float(payload.get("latch_capacity_n", -1)), capacity, 0.1):
        errors.append("payload: latch capacity mismatch")
    if not _approx(float(payload.get("retention_safety_factor", -1)), sf, 0.05) or sf < 2.0:
        errors.append("payload: retention safety factor mismatch or below 2.0")
    if payload.get("retention_passes") is not True:
        errors.append("payload: retention must pass")
    vibration_force = worst_mass * float(payload_cfg["retention_vibration_g_rms"]) * 9.81
    vibration_sf = capacity / vibration_force
    if (
        not _approx(float(payload.get("vibration_safety_factor", -1)), vibration_sf, 0.1)
        or vibration_sf < 2.0
    ):
        errors.append("payload: vibration safety factor mismatch or below 2.0")
    net = (
        float(payload_cfg["solenoid_force_at_1p5mm_n"])
        - float(payload_cfg["return_spring_force_n"])
        - float(payload_cfg["latch_friction_n"])
    )
    if not _approx(float(payload.get("net_actuation_force_n", -1)), net, 0.002) or net <= 0.0:
        errors.append("payload: net actuation force mismatch or non-positive")
    if payload.get("actuation_passes") is not True:
        errors.append("payload: actuation margin must pass")
    guide = float(payload_cfg["guide_spring_energy_j"])
    hinge = float(payload_cfg["hinge_spring_energy_j"])
    total_energy = guide + hinge
    if total_energy > float(payload_cfg["max_stored_energy_per_marker_j"]) + 1e-12:
        errors.append("payload: stored spring energy exceeds 0.05 J per marker")
    if payload.get("stored_energy_passes") is not True:
        errors.append("payload: stored energy must pass")
    if not _approx(float(payload.get("total_stored_energy_j", -1)), total_energy, 0.001):
        errors.append("payload: stored energy total mismatch")
    stroke = float(payload_cfg["release_ejection_stroke_mm"]) / 1000.0
    friction = float(payload_cfg["cell_guide_friction_coefficient"])
    gravity_energy = worst_mass * 9.81 * stroke
    friction_work = friction * worst_mass * 9.81 * stroke
    residual = guide - gravity_energy - friction_work
    exit_speed = math.sqrt(2.0 * residual / worst_mass) if residual > 0.0 else 0.0
    exit_time = (
        math.sqrt(2.0 * stroke * worst_mass / (residual / stroke))
        if residual > 0.0
        else float("inf")
    )
    timeout = float(payload_cfg["release_confirmation_timeout_s"])
    if timeout > 2.0 + 1e-9:
        errors.append("payload: release confirmation timeout exceeds 2.0 s")
    if residual <= 0.0:
        errors.append("payload: inverted cell has no exit energy margin")
    if not _approx(float(payload.get("inverted_exit_speed_m_s", -1)), exit_speed, 0.01):
        errors.append("payload: inverted exit speed mismatch")
    if not _approx(float(payload.get("inverted_exit_time_s", -1)), exit_time, 0.01):
        errors.append("payload: inverted exit time mismatch")
    if exit_time > timeout:
        errors.append("payload: inverted exit time exceeds release confirmation timeout")
    if payload.get("orientation_independent_exit_passes") is not True:
        errors.append("payload: orientation-independent exit must pass")
    impulse = math.sqrt(2.0 * worst_mass * guide)
    recoil = impulse / float(payload_cfg["body_mass_for_recoil_kg"])
    if not _approx(float(payload.get("body_recoil_speed_m_s", -1)), recoil, 0.002):
        errors.append("payload: body recoil speed mismatch")
    if recoil > 0.05 or payload.get("zero_launch_recoil_passes") is not True:
        errors.append("payload: recoil exceeds 0.05 m/s zero-launch screen")
    single = str(payload.get("single_cell_release", ""))
    if "one-hot" not in single or "one incoming transition to RELEASED" not in single:
        errors.append(
            "payload: single-cell release statement must preserve one-hot selection and single RELEASED transition"
        )
    if (
        float(payload_cfg["retention_shock_g"]) < 30.0
        or float(payload_cfg["retention_vibration_g_rms"]) < 10.0
    ):
        errors.append("payload: shock/vibration retention factors below requirement")


def _validate_artifacts(project_root: Path, results: dict[str, Any], errors: list[str]) -> None:
    mech = project_root / MECH
    # Traceability
    rows = _read_csv(
        mech / "data" / "p3_traceability.csv", TRACE_COLUMNS, "p3_traceability.csv", errors
    )
    if rows is not None:
        ids = [row["artifact_id"] for row in rows]
        if len(ids) != 11 or len(set(ids)) != 11:
            errors.append(f"p3_traceability.csv: expected 11 unique artifact IDs, got {len(ids)}")
        required = {
            "P3-KIN-001",
            "P3-KIN-002",
            "P3-STR-001",
            "P3-CAD-001",
            "P3-CAD-002",
            "P3-MFG-001",
            "P3-MFG-002",
            "P3-BOM-001",
            "P3-TOL-001",
            "P3-PAY-001",
            "P3-CDR-001",
        }
        if set(ids) != required:
            errors.append(
                f"p3_traceability.csv: artifact IDs mismatch (missing={sorted(required - set(ids))})"
            )
        for row in rows:
            for field in ("path", "evidence_path"):
                candidate = project_root / row[field]
                if not candidate.is_file():
                    errors.append(
                        f"p3_traceability.csv {row['artifact_id']}: missing {field} {row[field]}"
                    )
            if (
                not row["requirements"].strip()
                or not row["verification_method"].strip()
                or not row["status"].strip()
            ):
                errors.append(
                    f"p3_traceability.csv {row['artifact_id']}: empty requirement/method/status"
                )
        if int(results.get("traceability_count", -1)) != len(rows):
            errors.append("p3_analysis_results.json: traceability_count mismatch")
    # Metal parts
    metal = _read_csv(mech / "data" / "metal_parts.csv", METAL_COLUMNS, "metal_parts.csv", errors)
    if metal is not None:
        metal_ids = {row["part_id"] for row in metal}
        if metal_ids != EXPECTED_METAL_IDS or len(metal) != 9:
            errors.append("metal_parts.csv: expected PRT-MET-001..009 exactly once each")
        for row in metal:
            if (
                not row["material"].strip()
                or not row["process"].strip()
                or not row["inspection"].strip()
            ):
                errors.append(
                    f"metal_parts.csv {row['part_id']}: missing material/process/inspection"
                )
    drawings = sorted((mech / "manufacturing" / "drawings").glob("*.svg"))
    expected_drawings = {
        "PRT-MET-001_chassis_plate.svg",
        "PRT-MET-002_coxa_bracket.svg",
        "PRT-MET-003_upper_ring.svg",
        "PRT-MET-004_payload_frame.svg",
        "PRT-MET-005_joint_pin.svg",
        "PRT-MET-006_femur_tube.svg",
        "PRT-MET-007_tibia_tube.svg",
        "PRT-MET-008_leg_end_fitting.svg",
    }
    if {path.name for path in drawings} != expected_drawings:
        errors.append("manufacturing/drawings: expected 8 named SVG reference drawings")
    for path in drawings:
        text = path.read_text(encoding="utf-8")
        if "REFERENCE DRAWING" not in text or "NOT RELEASED FOR PRODUCTION" not in text:
            errors.append(
                f"drawing {path.name}: missing reference/not-released-for-production marking"
            )
        if "<svg" not in text or "</svg>" not in text:
            errors.append(f"drawing {path.name}: not a complete SVG document")
    # DFM/DFA checks
    dfm = _read_csv(mech / "data" / "dfm_dfa_checks.csv", DFM_COLUMNS, "dfm_dfa_checks.csv", errors)
    if dfm is not None:
        if len(dfm) != 16:
            errors.append(f"dfm_dfa_checks.csv: expected 16 checks, got {len(dfm)}")
        results_set = {row["result"].strip().upper() for row in dfm}
        if not results_set <= {"PASS", "OPEN"}:
            errors.append(f"dfm_dfa_checks.csv: unexpected result values {sorted(results_set)}")
        passed = sum(1 for row in dfm if row["result"].strip().upper() == "PASS")
        opened = sum(1 for row in dfm if row["result"].strip().upper() == "OPEN")
        if passed != 12 or opened != 4:
            errors.append(f"dfm_dfa_checks.csv: expected 12 PASS / 4 OPEN, got {passed}/{opened}")
        for row in dfm:
            if not row["evidence_or_action"].strip():
                errors.append(f"dfm_dfa_checks.csv {row['check_id']}: empty evidence/action")


def _validate_docs(project_root: Path, errors: list[str]) -> None:
    for relative in REQUIRED_P3_DOCS:
        path = project_root / relative
        if not path.is_file():
            errors.append(f"Missing required P3 document/data file: {relative}")
        elif path.stat().st_size == 0:
            errors.append(f"Empty required P3 document/data file: {relative}")
    if errors:
        return
    for relative, headings in REQUIRED_HEADINGS.items():
        text = (project_root / relative).read_text(encoding="utf-8")
        for heading in headings:
            if heading not in text:
                errors.append(f"{relative}: missing required section '{heading}'")
    for relative, phrases in REQUIRED_PHRASES.items():
        lower = (project_root / relative).read_text(encoding="utf-8").lower()
        for phrase in phrases:
            if phrase not in lower:
                errors.append(f"{relative}: missing required phrase '{phrase}'")
    for relative in REQUIRED_P3_DOCS:
        if not relative.endswith(".md"):
            continue
        text = (project_root / relative).read_text(encoding="utf-8")
        for token in BACKTICK_RE.findall(text):
            if FORBIDDEN_IDENTIFIER_RE.search(token):
                errors.append(f"{relative}: forbidden backticked identifier '{token}'")


def validate(project_root: Path) -> list[str]:
    errors: list[str] = []
    _validate_docs(project_root, errors)
    if any(
        error.startswith("Missing required P3") or error.startswith("Empty required P3")
        for error in errors
    ):
        return errors

    mech = project_root / MECH
    params = _load_json_object(
        mech / "data" / "design_parameters.json", "design_parameters.json", errors
    )
    manifest = _load_json_object(
        mech / "exports" / "stl_manifest.json", "stl_manifest.json", errors
    )
    results = _load_json_object(
        mech / "data" / "p3_analysis_results.json", "p3_analysis_results.json", errors
    )
    if params is None or manifest is None or results is None:
        return errors

    if params.get("phase") != "P3" or params.get("revision") != "P3-RevA":
        errors.append("design_parameters.json: phase/revision must be P3 / P3-RevA")
    if str(params.get("status", "")).find("ANALYTICAL_ONLY") < 0:
        errors.append("design_parameters.json: status must state ANALYTICAL_ONLY")
    if manifest.get("phase") != "P3" or manifest.get("revision") != "P3-RevA":
        errors.append("stl_manifest.json: phase/revision mismatch")
    if results.get("phase") != "P3" or results.get("revision") != "P3-RevA":
        errors.append("p3_analysis_results.json: phase/revision mismatch")
    if results.get("schema_version") != "1.0":
        errors.append("p3_analysis_results.json: schema_version must be 1.0")

    inputs = results.get("inputs", {})
    if not isinstance(inputs, dict):
        errors.append("p3_analysis_results.json: missing inputs hashes")
    else:
        if inputs.get("parameters_sha256") != _sha256(mech / "data" / "design_parameters.json"):
            errors.append(
                "p3_analysis_results.json: stale inputs.parameters_sha256 (re-run run_p3_analysis.py)"
            )
        if inputs.get("stl_manifest_sha256") != _sha256(mech / "exports" / "stl_manifest.json"):
            errors.append("p3_analysis_results.json: stale inputs.stl_manifest_sha256")
        if inputs.get("analysis_script_sha256") != _sha256(
            mech / "analysis" / "run_p3_analysis.py"
        ):
            errors.append("p3_analysis_results.json: stale inputs.analysis_script_sha256")

    # Forbidden identifiers in machine-readable data.
    _scan_json_strings(params, "design_parameters.json", errors)
    _scan_json_strings(manifest, "stl_manifest.json", errors)
    _scan_json_strings(results, "p3_analysis_results.json", errors)
    for csv_name, columns in (
        ("bom.csv", BOM_COLUMNS),
        ("print_profiles.csv", PROFILE_COLUMNS),
        ("tolerance_stack.csv", TOLERANCE_COLUMNS),
        ("p3_traceability.csv", TRACE_COLUMNS),
        ("metal_parts.csv", METAL_COLUMNS),
        ("dfm_dfa_checks.csv", DFM_COLUMNS),
    ):
        rows = _read_csv(mech / "data" / csv_name, columns, csv_name, errors)
        if rows is None:
            continue
        for row in rows:
            for value in row.values():
                if value and FORBIDDEN_IDENTIFIER_RE.search(value):
                    errors.append(f"{csv_name}: forbidden identifier token in '{value[:80]}'")

    manifest_parts = _validate_stls(project_root, params, manifest, errors)
    _validate_profiles(project_root, manifest_parts, errors)
    _validate_kinematics(params, results, errors)
    _validate_structure(params, results, errors)
    _validate_payload(params, results, errors)
    _validate_tolerances(project_root, params, results, errors)
    _validate_bom(project_root, params, manifest_parts, results, errors)
    _validate_artifacts(project_root, results, errors)

    profiles_summary = results.get("print_profiles_summary", {})
    if not isinstance(profiles_summary, dict):
        errors.append("p3_analysis_results.json: missing print_profiles_summary")
    else:
        if profiles_summary.get("part_definitions") != 18:
            errors.append("print_profiles_summary: part_definitions must be 18")
        if profiles_summary.get("total_printed_quantity") != 67:
            errors.append("print_profiles_summary: total_printed_quantity must be 67")
        if profiles_summary.get("all_have_complete_profile") is not True:
            errors.append("print_profiles_summary: all_have_complete_profile must be true")

    # Save/print statement neutrality is enforced by the forbidden-token scan above.
    return errors


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--project-root",
        type=Path,
        default=PROJECT_ROOT,
        help="Project 02 root directory (defaults to the path derived from this script).",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    errors = validate(args.project_root)
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print("Mechanical validation passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
