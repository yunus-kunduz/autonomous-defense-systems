#!/usr/bin/env python3
"""CAD-as-code generator for Project 02 P3 3D-printed parts.

The generator is dependency-free (Python 3.10-3.12 standard library) and builds
prismatic parts by extruding 2D outlines with holes using an ear-clipping
triangulator. Each part is written as a binary STL plus a manifest entry with
geometry, mass, mesh-integrity, and print-profile metadata.

This is a pure-Python CAD kernel substitute, not OpenSCAD/FreeCAD. It is the
authoritative CAD source for the P3 printed-part baseline; generated STLs are
reproducible artifacts.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Sequence

GENERATOR_VERSION = "1.0.0"
PROJECT_ROOT = Path(__file__).resolve().parents[2]
MECH_DIR = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT_DIR = MECH_DIR / "exports"
PARAMETERS_PATH = MECH_DIR / "data" / "design_parameters.json"

Point = tuple[float, float]
Point3 = tuple[float, float, float]
Triangle = tuple[Point3, Point3, Point3]


def _polygon_area(poly: Sequence[Point]) -> float:
    total = 0.0
    count = len(poly)
    for index in range(count):
        x1, y1 = poly[index]
        x2, y2 = poly[(index + 1) % count]
        total += x1 * y2 - x2 * y1
    return total / 2.0


def _cross(a: Point, b: Point, c: Point) -> float:
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _point_in_polygon(point: Point, poly: Sequence[Point]) -> bool:
    x, y = point
    inside = False
    count = len(poly)
    for index in range(count):
        x1, y1 = poly[index]
        x2, y2 = poly[(index + 1) % count]
        if (
            abs(_cross((x1, y1), (x2, y2), point)) < 1e-9
            and min(x1, x2) - 1e-9 <= x <= max(x1, x2) + 1e-9
            and min(y1, y2) - 1e-9 <= y <= max(y1, y2) + 1e-9
        ):
            return True
        if (y1 > y) != (y2 > y):
            x_intersection = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if x_intersection > x:
                inside = not inside
    return inside


def _segments_intersect(a: Point, b: Point, c: Point, d: Point) -> bool:
    def orient(p: Point, q: Point, r: Point) -> int:
        value = _cross(p, q, r)
        if value > 1e-9:
            return 1
        if value < -1e-9:
            return -1
        return 0

    def on_segment(p: Point, q: Point, r: Point) -> bool:
        return (
            min(p[0], q[0]) - 1e-9 <= r[0] <= max(p[0], q[0]) + 1e-9
            and min(p[1], q[1]) - 1e-9 <= r[1] <= max(p[1], q[1]) + 1e-9
            and abs(_cross(p, q, r)) < 1e-9
        )

    o1 = orient(a, b, c)
    o2 = orient(a, b, d)
    o3 = orient(c, d, a)
    o4 = orient(c, d, b)
    if o1 != o2 and o3 != o4 and o1 * o2 < 0 and o3 * o4 < 0:
        return True
    if o1 == 0 and on_segment(a, b, c):
        return True
    if o2 == 0 and on_segment(a, b, d):
        return True
    if o3 == 0 and on_segment(c, d, a):
        return True
    if o4 == 0 and on_segment(c, d, b):
        return True
    return False


def _bridge_holes(outer: list[Point], holes: list[list[Point]]) -> list[Point]:
    poly = list(outer)
    remaining = [list(hole) for hole in holes]
    remaining.sort(key=lambda hole: -max(point[0] for point in hole))
    for hole in remaining:
        best: tuple[float, int, int] | None = None
        outer_edges = [(poly[index], poly[(index + 1) % len(poly)]) for index in range(len(poly))]
        other_holes = [item for item in remaining if item is not hole]
        for i, a in enumerate(poly):
            for j, b in enumerate(hole):
                ok = True
                for c, d in outer_edges:
                    if c == a or d == a:
                        continue
                    if _segments_intersect(a, b, c, d):
                        ok = False
                        break
                if not ok:
                    continue
                for other in other_holes:
                    for k in range(len(other)):
                        if _segments_intersect(a, b, other[k], other[(k + 1) % len(other)]):
                            ok = False
                            break
                    if not ok:
                        break
                if not ok:
                    continue
                for t in (0.25, 0.5, 0.75):
                    point = (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))
                    if not _point_in_polygon(point, outer):
                        ok = False
                        break
                    for candidate in [hole] + other_holes:
                        if _point_in_polygon(point, candidate) and not any(
                            abs(point[0] - vertex[0]) < 1e-9 and abs(point[1] - vertex[1]) < 1e-9
                            for vertex in candidate
                        ):
                            ok = False
                            break
                    if not ok:
                        break
                if not ok:
                    continue
                distance = (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2
                if best is None or distance < best[0]:
                    best = (distance, i, j)
        if best is None:
            raise ValueError("Unable to find a non-crossing bridge for hole")
        _, i, j = best
        rotated = hole[j:] + hole[:j]
        poly = poly[: i + 1] + rotated + [rotated[0]] + poly[i:]
        remaining = [item for item in remaining if item is not hole]
    return poly


def _ear_clip(poly: Sequence[Point]) -> list[tuple[Point, Point, Point]]:
    cleaned: list[Point] = []
    for point in poly:
        if not cleaned or (
            abs(point[0] - cleaned[-1][0]) > 1e-9 or abs(point[1] - cleaned[-1][1]) > 1e-9
        ):
            cleaned.append(point)
    if (
        len(cleaned) > 1
        and abs(cleaned[0][0] - cleaned[-1][0]) < 1e-9
        and abs(cleaned[0][1] - cleaned[-1][1]) < 1e-9
    ):
        cleaned.pop()
    points = cleaned
    if _polygon_area(points) < 0:
        points = list(reversed(points))
    triangles: list[tuple[Point, Point, Point]] = []
    guard = 0
    while len(points) > 3 and guard < 10000:
        guard += 1
        found = False
        count = len(points)
        for i in range(count):
            a = points[(i - 1) % count]
            b = points[i]
            c = points[(i + 1) % count]
            if _cross(a, b, c) <= 1e-9:
                continue
            blocked = False
            for p in points:
                if p in (a, b, c):
                    continue
                if (
                    abs(p[0] - a[0]) < 1e-9
                    and abs(p[1] - a[1]) < 1e-9
                    or abs(p[0] - b[0]) < 1e-9
                    and abs(p[1] - b[1]) < 1e-9
                    or abs(p[0] - c[0]) < 1e-9
                    and abs(p[1] - c[1]) < 1e-9
                ):
                    continue
                c1 = _cross(a, b, p)
                c2 = _cross(b, c, p)
                c3 = _cross(c, a, p)
                if c1 >= -1e-9 and c2 >= -1e-9 and c3 >= -1e-9:
                    blocked = True
                    break
            if blocked:
                continue
            triangles.append((a, b, c))
            points.pop(i)
            found = True
            break
        if not found:
            removed = False
            for i in range(len(points)):
                a = points[(i - 1) % len(points)]
                b = points[i]
                c = points[(i + 1) % len(points)]
                if (
                    abs(_cross(a, b, c)) < 1e-9
                    and min(a[0], c[0]) - 1e-9 <= b[0] <= max(a[0], c[0]) + 1e-9
                    and min(a[1], c[1]) - 1e-9 <= b[1] <= max(a[1], c[1]) + 1e-9
                ):
                    points.pop(i)
                    removed = True
                    break
            if not removed:
                raise ValueError(f"Ear clipping stuck with {len(points)} vertices")
    if len(points) == 3:
        triangles.append((points[0], points[1], points[2]))
    if len(points) > 3:
        raise ValueError("Ear clipping produced no final triangle")
    return triangles


def circle(
    cx: float, cy: float, radius: float, segments: int = 24, ccw: bool = False
) -> list[Point]:
    points = [
        (
            cx + radius * math.cos(2.0 * math.pi * k / segments),
            cy + radius * math.sin(2.0 * math.pi * k / segments),
        )
        for k in range(segments)
    ]
    return points if ccw else list(reversed(points))


def rounded_rect(
    width: float,
    height: float,
    radius: float,
    cx: float = 0.0,
    cy: float = 0.0,
    segments_per_corner: int = 5,
) -> list[Point]:
    if radius <= 0 or radius * 2 > min(width, height):
        raise ValueError("Invalid rounded rectangle radius")
    hw = width / 2.0
    hh = height / 2.0
    centers = [
        (cx + hw - radius, cy - hh + radius, -90.0, 0.0),
        (cx + hw - radius, cy + hh - radius, 0.0, 90.0),
        (cx - hw + radius, cy + hh - radius, 90.0, 180.0),
        (cx - hw + radius, cy - hh + radius, 180.0, 270.0),
    ]
    points: list[Point] = []
    for ox, oy, start, end in centers:
        for step in range(segments_per_corner + 1):
            angle = math.radians(start + (end - start) * step / segments_per_corner)
            points.append((ox + radius * math.cos(angle), oy + radius * math.sin(angle)))
    # Remove duplicate corner points where arcs meet straight edges.
    cleaned: list[Point] = []
    for point in points:
        if not cleaned or (
            abs(point[0] - cleaned[-1][0]) > 1e-9 or abs(point[1] - cleaned[-1][1]) > 1e-9
        ):
            cleaned.append(point)
    if abs(cleaned[0][0] - cleaned[-1][0]) < 1e-9 and abs(cleaned[0][1] - cleaned[-1][1]) < 1e-9:
        cleaned.pop()
    return cleaned


def slot(
    cx: float,
    cy: float,
    total_length: float,
    width: float,
    segments: int = 8,
    ccw: bool = False,
) -> list[Point]:
    if total_length <= width:
        return circle(cx, cy, width / 2.0, max(segments * 2, 12), ccw=ccw)
    radius = width / 2.0
    half_straight = (total_length - width) / 2.0
    points: list[Point] = []
    right_cx = cx + half_straight
    for step in range(segments + 1):
        angle = math.radians(-90.0 + 180.0 * step / segments)
        points.append((right_cx + radius * math.cos(angle), cy + radius * math.sin(angle)))
    left_cx = cx - half_straight
    for step in range(segments + 1):
        angle = math.radians(90.0 + 180.0 * step / segments)
        points.append((left_cx + radius * math.cos(angle), cy + radius * math.sin(angle)))
    cleaned: list[Point] = []
    for point in points:
        if not cleaned or (
            abs(point[0] - cleaned[-1][0]) > 1e-9 or abs(point[1] - cleaned[-1][1]) > 1e-9
        ):
            cleaned.append(point)
    if abs(cleaned[0][0] - cleaned[-1][0]) < 1e-9 and abs(cleaned[0][1] - cleaned[-1][1]) < 1e-9:
        cleaned.pop()
    return cleaned if ccw else list(reversed(cleaned))


def extrude(
    outer: Sequence[Point],
    holes: Sequence[Sequence[Point]],
    thickness: float,
    z0: float = 0.0,
) -> list[Triangle]:
    outer_poly = list(outer)
    if _polygon_area(outer_poly) < 0:
        outer_poly = list(reversed(outer_poly))
    hole_polys = [list(hole) if _polygon_area(hole) < 0 else list(reversed(hole)) for hole in holes]
    if not holes:
        cap = _ear_clip(outer_poly)
    else:
        cap = _ear_clip(_bridge_holes(outer_poly, hole_polys))
    z1 = z0 + thickness
    triangles: list[Triangle] = []
    for a, b, c in cap:
        triangles.append(((a[0], a[1], z1), (b[0], b[1], z1), (c[0], c[1], z1)))
        triangles.append(((a[0], a[1], z0), (c[0], c[1], z0), (b[0], b[1], z0)))
    for loop in [outer_poly] + hole_polys:
        count = len(loop)
        for index in range(count):
            p = loop[index]
            q = loop[(index + 1) % count]
            b0 = (p[0], p[1], z0)
            b1 = (q[0], q[1], z0)
            t1 = (q[0], q[1], z1)
            t0 = (p[0], p[1], z1)
            triangles.append((b0, b1, t1))
            triangles.append((b0, t1, t0))
    return triangles


@dataclass(frozen=True)
class MeshStats:
    triangle_count: int
    vertex_count: int
    bbox_min: tuple[float, float, float]
    bbox_max: tuple[float, float, float]
    volume_mm3: float
    surface_area_mm2: float
    watertight: bool
    manifold: bool
    outward_normals: bool
    shell_count: int


def _weld(triangles: Iterable[Triangle]) -> tuple[list[Point3], list[tuple[int, int, int]]]:
    mapping: dict[tuple[float, float, float], int] = {}
    vertices: list[Point3] = []
    faces: list[tuple[int, int, int]] = []

    def index(point: Point3) -> int:
        key = (round(point[0], 6), round(point[1], 6), round(point[2], 6))
        if key not in mapping:
            mapping[key] = len(vertices)
            vertices.append(key)
        return mapping[key]

    for a, b, c in triangles:
        faces.append((index(a), index(b), index(c)))
    return vertices, faces


def _mesh_stats(triangles: Sequence[Triangle]) -> MeshStats:
    vertices, faces = _weld(triangles)
    edge_counts: dict[tuple[int, int], list[tuple[int, int]]] = {}
    for a, b, c in faces:
        if a == b or b == c or c == a:
            continue
        for u, v in ((a, b), (b, c), (c, a)):
            key = (min(u, v), max(u, v))
            edge_counts.setdefault(key, []).append((u, v))
    manifold = all(len(items) == 2 for items in edge_counts.values())
    watertight = manifold and all(item[0] != item[1] for item in edge_counts.values())
    outward = all(len(items) == 2 and items[0] != items[1] for items in edge_counts.values())
    # Connected components over shared edges.
    adjacency: dict[int, set[int]] = {}
    for items in edge_counts.values():
        if len(items) == 2:
            (u1, v1), (u2, v2) = items
            for u, v in ((u1, v1), (u2, v2)):
                adjacency.setdefault(u, set()).add(v)
                adjacency.setdefault(v, set()).add(u)
    seen: set[int] = set()
    shells = 0
    for vertex in range(len(vertices)):
        if vertex in seen:
            continue
        shells += 1
        stack = [vertex]
        while stack:
            node = stack.pop()
            if node in seen:
                continue
            seen.add(node)
            stack.extend(adjacency.get(node, set()) - seen)

    xs = [point[0] for point in vertices]
    ys = [point[1] for point in vertices]
    zs = [point[2] for point in vertices]
    volume = 0.0
    area = 0.0
    for va, vb, vc in triangles:
        x1, y1, z1 = va
        x2, y2, z2 = vb
        x3, y3, z3 = vc
        volume += (
            x1 * (y2 * z3 - y3 * z2) - y1 * (x2 * z3 - x3 * z2) + z1 * (x2 * y3 - x3 * y2)
        ) / 6.0
        ux, uy, uz = x2 - x1, y2 - y1, z2 - z1
        vx, vy, vz = x3 - x1, y3 - y1, z3 - z1
        cx = uy * vz - uz * vy
        cy = uz * vx - ux * vz
        cz = ux * vy - uy * vx
        area += 0.5 * math.sqrt(cx * cx + cy * cy + cz * cz)
    if volume < 0:
        outward = False
    return MeshStats(
        triangle_count=len(faces),
        vertex_count=len(vertices),
        bbox_min=(min(xs), min(ys), min(zs)),
        bbox_max=(max(xs), max(ys), max(zs)),
        volume_mm3=abs(volume),
        surface_area_mm2=area,
        watertight=watertight and volume > 0,
        manifold=manifold,
        outward_normals=outward and volume > 0,
        shell_count=shells,
    )


def _write_binary_stl(path: Path, triangles: Sequence[Triangle]) -> None:
    header = b"Project02 P3 binary STL - generated by cad/generate_stls.py"
    header = header[:80].ljust(80, b" ")
    chunks = [header, struct.pack("<I", len(triangles))]
    for a, b, c in triangles:
        ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
        vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
        nx = uy * vz - uz * vy
        ny = uz * vx - ux * vz
        nz = ux * vy - uy * vx
        norm = math.sqrt(nx * nx + ny * ny + nz * nz)
        if norm > 0:
            nx, ny, nz = nx / norm, ny / norm, nz / norm
        chunks.append(
            struct.pack(
                "<12fH",
                nx,
                ny,
                nz,
                a[0],
                a[1],
                a[2],
                b[0],
                b[1],
                b[2],
                c[0],
                c[1],
                c[2],
                0,
            )
        )
    path.write_bytes(b"".join(chunks))


@dataclass(frozen=True)
class PrintProfile:
    material_key: str
    printer_class: str
    nozzle_mm: float
    layer_height_mm: float
    walls: int
    infill_pattern: str
    infill_percent: float
    orientation: str
    supports: str
    nozzle_temp_c: int
    bed_temp_c: int
    drying: str
    post_processing: str
    min_wall_mm: float
    min_feature_mm: float
    notes: str


@dataclass(frozen=True)
class PartSpec:
    part_id: str
    part_name: str
    file_stem: str
    quantity_per_robot: int
    material_key: str
    process: str
    thickness_mm: float
    outer: tuple[Point, ...]
    holes: tuple[tuple[Point, ...], ...]
    print_profile: PrintProfile


def build_parts() -> list[PartSpec]:
    return [
        PartSpec(
            "PRT-001",
            "Foot pad",
            "foot_pad_tpu",
            6,
            "TPU_95A",
            "FDM TPU prototype / compression-moulded TPU or silicone production",
            18.0,
            tuple(circle(0.0, 0.0, 12.0, 32, ccw=True)),
            (
                tuple(circle(0.0, 0.0, 3.0, 20)),
                tuple(circle(7.5, 0.0, 2.25, 16)),
                tuple(circle(-3.75, 6.495, 2.25, 16)),
                tuple(circle(-3.75, -6.495, 2.25, 16)),
            ),
            PrintProfile(
                "TPU_95A",
                "FDM 0.4 mm nozzle, 220x220x250 mm build volume",
                0.4,
                0.2,
                3,
                "gyroid",
                35.0,
                "flat on pad face, Z = foot height 18 mm",
                "none",
                225,
                50,
                "TPU 50 C for 4 h",
                "Trim stringing; inspect ribs and socket; 24 h compression set check",
                1.8,
                0.8,
                "Prototype pad; production pad compression-moulded Silicone/TPU for IP67 service life",
            ),
        ),
        PartSpec(
            "PRT-002",
            "Leg controller cover",
            "leg_controller_cover_pacf",
            6,
            "PA_CF",
            "FDM PA-CF prototype / SLS-MJF PA12 pilot",
            2.0,
            tuple(rounded_rect(30.0, 22.0, 4.0)),
            (
                tuple(circle(10.0, 0.0, 1.35, 14)),
                tuple(circle(-10.0, 0.0, 1.35, 14)),
                tuple(slot(0.0, 7.5, 10.0, 3.0)),
            ),
            PrintProfile(
                "PA_CF",
                "FDM 0.4 mm hardened nozzle, 220x220x250 mm build volume",
                0.4,
                0.2,
                4,
                "gyroid",
                100.0,
                "flat on outer face, Z = 2 mm",
                "none",
                290,
                100,
                "PA-CF 80 C for 8 h",
                "Ream screw holes to M2.5 clearance; inspect layer bonding",
                1.2,
                0.8,
                "Service cover; locked M2.5 screws with threadlocker",
            ),
        ),
        PartSpec(
            "PRT-003",
            "Service panel cover",
            "service_panel_cover_asa",
            1,
            "ASA",
            "FDM ASA prototype / injection moulding after design freeze",
            2.5,
            tuple(rounded_rect(95.0, 65.0, 5.0)),
            (
                tuple(circle(40.0, 25.0, 1.7, 16)),
                tuple(circle(-40.0, 25.0, 1.7, 16)),
                tuple(circle(40.0, -25.0, 1.7, 16)),
                tuple(circle(-40.0, -25.0, 1.7, 16)),
                tuple(slot(0.0, 15.0, 26.0, 7.0)),
                tuple(circle(0.0, -12.0, 5.0, 20)),
            ),
            PrintProfile(
                "ASA",
                "FDM 0.4 mm nozzle, 220x220x250 mm build volume",
                0.4,
                0.2,
                4,
                "gyroid",
                100.0,
                "flat on outer face, Z = 2.5 mm",
                "none",
                255,
                100,
                "ASA dry 70 C for 6 h",
                "Ream holes; inspect sealing lip; UV-stable exterior",
                1.2,
                0.8,
                "Exterior cover; silicone gasket/sealant at mating face is the sealing element",
            ),
        ),
        PartSpec(
            "PRT-004",
            "E-stop guard ring",
            "estop_guard_pacf",
            1,
            "PA_CF",
            "FDM PA-CF prototype / SLS-MJF PA12 pilot",
            10.0,
            tuple(circle(0.0, 0.0, 17.0, 36, ccw=True)),
            (tuple(circle(0.0, 0.0, 12.0, 28)),),
            PrintProfile(
                "PA_CF",
                "FDM 0.4 mm hardened nozzle, 220x220x250 mm build volume",
                0.4,
                0.2,
                4,
                "gyroid",
                60.0,
                "ring axis vertical, Z = 10 mm",
                "none",
                290,
                100,
                "PA-CF 80 C for 8 h",
                "Deburr inner guard edge; verify 2 mm finger clearance",
                1.6,
                0.8,
                "Guarded E-stop access without tools; production PA12/PC-ABS",
            ),
        ),
        PartSpec(
            "PRT-005",
            "Arm switch guard",
            "arm_switch_guard_pacf",
            1,
            "PA_CF",
            "FDM PA-CF prototype / SLS-MJF PA12 pilot",
            5.0,
            tuple(rounded_rect(42.0, 28.0, 3.0)),
            (
                tuple(slot(0.0, 0.0, 18.0, 8.0)),
                tuple(circle(17.0, 0.0, 1.35, 14)),
                tuple(circle(-17.0, 0.0, 1.35, 14)),
            ),
            PrintProfile(
                "PA_CF",
                "FDM 0.4 mm hardened nozzle, 220x220x250 mm build volume",
                0.4,
                0.2,
                4,
                "gyroid",
                100.0,
                "flat on outer face, Z = 5 mm",
                "none",
                290,
                100,
                "PA-CF 80 C for 8 h",
                "Ream holes; clean switch slot; verify keyed arm switch fit",
                1.6,
                0.8,
                "Guard around keyed arm switch; no alternate release path",
            ),
        ),
        PartSpec(
            "PRT-006",
            "Status light diffuser",
            "status_light_diffuser_petg",
            1,
            "PETG",
            "FDM PETG translucent",
            2.0,
            tuple(rounded_rect(52.0, 12.0, 4.0)),
            (
                tuple(circle(22.0, 0.0, 1.35, 14)),
                tuple(circle(-22.0, 0.0, 1.35, 14)),
            ),
            PrintProfile(
                "PETG",
                "FDM 0.4 mm nozzle, 220x220x250 mm build volume",
                0.4,
                0.2,
                4,
                "rectilinear",
                100.0,
                "flat on face, Z = 2 mm",
                "none",
                240,
                80,
                "PETG 65 C for 4 h",
                "Clean lens faces; verify visible light output (no IR-only marking)",
                1.2,
                0.8,
                "Visible status indicator only; high-visibility operation",
            ),
        ),
        PartSpec(
            "PRT-007",
            "Payload bay gasket",
            "payload_bay_gasket_tpu",
            1,
            "TPU_95A",
            "FDM TPU prototype / compression-moulded silicone production",
            1.5,
            tuple(rounded_rect(156.0, 126.0, 6.0)),
            (tuple(reversed(rounded_rect(136.0, 106.0, 4.0))),),
            PrintProfile(
                "TPU_95A",
                "FDM 0.4 mm nozzle, 220x220x250 mm build volume",
                0.4,
                0.2,
                4,
                "rectilinear",
                100.0,
                "flat on face, Z = 1.5 mm",
                "none",
                225,
                50,
                "TPU 50 C for 4 h",
                "Inspect surface; prototype fit check only; production silicone gasket",
                1.5,
                0.8,
                "Prototype gasket; printed surfaces are not qualified sealing surfaces",
            ),
        ),
        PartSpec(
            "PRT-008",
            "Payload cell guide",
            "payload_cell_guide_pacf",
            8,
            "PA_CF",
            "FDM PA-CF prototype / SLS-MJF PA12 pilot / POM moulding production",
            3.0,
            tuple(rounded_rect(46.0, 8.0, 2.0)),
            (tuple(slot(0.0, 0.0, 34.0, 3.0)),),
            PrintProfile(
                "PA_CF",
                "FDM 0.4 mm hardened nozzle, 220x220x250 mm build volume",
                0.4,
                0.2,
                4,
                "rectilinear",
                100.0,
                "flat on side, Z = 3 mm",
                "none",
                290,
                100,
                "PA-CF 80 C for 8 h",
                "Deburr sliding edges; low-friction guides; inspect straightness",
                1.6,
                0.8,
                "Cell guide; keyed orientation; no obstruction of cell presence sensors",
            ),
        ),
        PartSpec(
            "PRT-009",
            "Payload latch lever",
            "latch_lever_pacf",
            8,
            "PA_CF",
            "FDM PA-CF prototype / POM injection moulding production",
            4.0,
            tuple(rounded_rect(26.0, 10.0, 2.5)),
            (
                tuple(circle(8.5, 0.0, 1.1, 14)),
                tuple(circle(-8.0, 0.0, 1.5, 14)),
                tuple(slot(0.0, 0.0, 8.0, 3.0)),
            ),
            PrintProfile(
                "PA_CF",
                "FDM 0.4 mm hardened nozzle, 220x220x250 mm build volume",
                0.4,
                0.12,
                4,
                "rectilinear",
                100.0,
                "flat on side, Z = 4 mm",
                "none",
                290,
                100,
                "PA-CF 80 C for 8 h",
                "Ream pivot bore to H8 fit; inspect latch nose; cycle/wear coupon required",
                1.6,
                0.8,
                "Normally-closed spring latch; production part moulded POM; no alternate release path",
            ),
        ),
        PartSpec(
            "PRT-010",
            "Marker base plate",
            "marker_base_plate_asa",
            4,
            "ASA",
            "FDM ASA prototype / injection moulding production",
            4.0,
            tuple(rounded_rect(80.0, 50.0, 6.0)),
            (
                tuple(circle(24.0, 10.0, 6.0, 22)),
                tuple(circle(-24.0, 10.0, 6.0, 22)),
                tuple(circle(0.0, -14.0, 4.0, 18)),
                tuple(circle(30.0, -14.0, 1.55, 14)),
                tuple(circle(-30.0, -14.0, 1.55, 14)),
            ),
            PrintProfile(
                "ASA",
                "FDM 0.4 mm nozzle, 220x220x250 mm build volume",
                0.4,
                0.2,
                4,
                "gyroid",
                35.0,
                "flat on base face, Z = 4 mm",
                "none",
                255,
                100,
                "ASA dry 70 C for 6 h",
                "Ream hinge holes; inspect blunt edges; orange UV-stable material",
                1.6,
                0.8,
                "Visible marker base; blunt edges; retro-reflective band ID label applied",
            ),
        ),
        PartSpec(
            "PRT-011",
            "Marker lower body",
            "marker_lower_body_asa",
            4,
            "ASA",
            "FDM ASA prototype / injection moulding production",
            8.0,
            tuple(rounded_rect(100.0, 26.0, 5.0)),
            (
                tuple(slot(0.0, 4.0, 70.0, 8.0)),
                tuple(circle(42.0, -7.0, 1.6, 14)),
                tuple(circle(-42.0, -7.0, 1.6, 14)),
            ),
            PrintProfile(
                "ASA",
                "FDM 0.4 mm nozzle, 220x220x250 mm build volume",
                0.4,
                0.2,
                4,
                "gyroid",
                35.0,
                "flat on 100x26 face, Z = 8 mm",
                "none",
                255,
                100,
                "ASA dry 70 C for 6 h",
                "Ream hinge bores; inspect blunt edges; UV-stable orange ASA",
                1.6,
                0.8,
                "Lower marker body; visible orange; no sharp points",
            ),
        ),
        PartSpec(
            "PRT-012",
            "Marker upper mast",
            "marker_upper_mast_asa",
            4,
            "ASA",
            "FDM ASA prototype / injection moulding production",
            5.0,
            tuple(rounded_rect(130.0, 20.0, 4.0)),
            (
                tuple(slot(0.0, 0.0, 90.0, 6.0)),
                tuple(circle(-55.0, 0.0, 1.6, 14)),
            ),
            PrintProfile(
                "ASA",
                "FDM 0.4 mm nozzle, 220x220x250 mm build volume",
                0.4,
                0.2,
                4,
                "gyroid",
                35.0,
                "flat on 130x20 face, Z = 5 mm",
                "none",
                255,
                100,
                "ASA dry 70 C for 6 h",
                "Ream hinge bore; apply retro-reflective band; verify blunt tip radius >= 2 mm",
                1.6,
                0.8,
                "Upper folding mast; standing height 235 mm with lower body/base; bounded hinge spring <= 0.03 J",
            ),
        ),
        PartSpec(
            "PRT-013",
            "Sensor node body",
            "sensor_node_body_asa",
            4,
            "ASA",
            "FDM ASA prototype / SLS-MJF PA12 pilot / injection moulding production",
            62.0,
            tuple(rounded_rect(22.0, 18.0, 4.0)),
            (tuple(circle(0.0, 0.0, 7.35, 28)),),
            PrintProfile(
                "ASA",
                "FDM 0.4 mm nozzle, 220x220x250 mm build volume",
                0.4,
                0.2,
                4,
                "gyroid",
                50.0,
                "axis vertical (Z = 62 mm cell axis)",
                "none",
                255,
                100,
                "ASA dry 70 C for 6 h",
                "Ream cell bore to 14.70 +/-0.05 mm; inspect cell fit; production sealed by O-rings/potting",
                1.6,
                0.8,
                "Holds ER14505-class Li-SOCl2 cell; visible orange housing; no energetic material",
            ),
        ),
        PartSpec(
            "PRT-014",
            "Sensor node cap",
            "sensor_node_cap_asa",
            4,
            "ASA",
            "FDM ASA prototype / SLS-MJF PA12 pilot / injection moulding production",
            5.0,
            tuple(rounded_rect(22.0, 18.0, 4.0)),
            (
                tuple(circle(6.0, 0.0, 1.3, 14)),
                tuple(circle(-6.0, 0.0, 1.3, 14)),
                tuple(slot(0.0, 5.0, 8.0, 3.0)),
            ),
            PrintProfile(
                "ASA",
                "FDM 0.4 mm nozzle, 220x220x250 mm build volume",
                0.4,
                0.2,
                4,
                "gyroid",
                100.0,
                "flat on outer face, Z = 5 mm",
                "none",
                255,
                100,
                "ASA dry 70 C for 6 h",
                "Ream screw holes; inspect seal land; lid fastened with stainless screws + gasket",
                1.6,
                0.8,
                "Sensor-node cap; sealed with PRT-018 gasket; antenna mast hinge mount",
            ),
        ),
        PartSpec(
            "PRT-015",
            "Sensor node mast lower",
            "sensor_node_mast_lower_asa",
            4,
            "ASA",
            "FDM ASA prototype / injection moulding production",
            4.0,
            tuple(rounded_rect(90.0, 16.0, 3.0)),
            (
                tuple(slot(0.0, 0.0, 55.0, 5.0)),
                tuple(circle(-38.0, 0.0, 1.4, 14)),
            ),
            PrintProfile(
                "ASA",
                "FDM 0.4 mm nozzle, 220x220x250 mm build volume",
                0.4,
                0.2,
                4,
                "gyroid",
                35.0,
                "flat on 90x16 face, Z = 4 mm",
                "none",
                255,
                100,
                "ASA dry 70 C for 6 h",
                "Ream hinge bore; inspect blunt edges",
                1.6,
                0.8,
                "Folding lower mast; antenna/ID visible orange",
            ),
        ),
        PartSpec(
            "PRT-016",
            "Sensor node mast upper",
            "sensor_node_mast_upper_asa",
            4,
            "ASA",
            "FDM ASA prototype / injection moulding production",
            4.0,
            tuple(rounded_rect(120.0, 16.0, 3.0)),
            (
                tuple(slot(0.0, 0.0, 80.0, 5.0)),
                tuple(circle(-50.0, 0.0, 1.4, 14)),
            ),
            PrintProfile(
                "ASA",
                "FDM 0.4 mm nozzle, 220x220x250 mm build volume",
                0.4,
                0.2,
                4,
                "gyroid",
                35.0,
                "flat on 120x16 face, Z = 4 mm",
                "none",
                255,
                100,
                "ASA dry 70 C for 6 h",
                "Ream hinge bore; inspect blunt tip; apply retro-reflective band",
                1.6,
                0.8,
                "Folding upper mast; standing height 235 mm with lower mast; blunt tip",
            ),
        ),
        PartSpec(
            "PRT-017",
            "Chassis bumper",
            "chassis_bumper_tpu",
            2,
            "TPU_95A",
            "FDM TPU prototype / compression-moulded TPU production",
            10.0,
            tuple(rounded_rect(44.0, 14.0, 5.0)),
            (tuple(slot(0.0, 0.0, 26.0, 5.0)),),
            PrintProfile(
                "TPU_95A",
                "FDM 0.4 mm nozzle, 220x220x250 mm build volume",
                0.4,
                0.2,
                3,
                "gyroid",
                35.0,
                "flat on 44x14 face, Z = 10 mm",
                "none",
                225,
                50,
                "TPU 50 C for 4 h",
                "Inspect flex; replaceable impact bumper",
                1.8,
                0.8,
                "Impact-damping bumper; replaceable; no sharp edges",
            ),
        ),
        PartSpec(
            "PRT-018",
            "Sensor node cap gasket",
            "sensor_node_cap_gasket_tpu",
            4,
            "TPU_95A",
            "FDM TPU prototype / compression-moulded silicone production",
            1.5,
            tuple(rounded_rect(22.0, 18.0, 4.0)),
            (tuple(reversed(rounded_rect(17.0, 13.0, 2.0))),),
            PrintProfile(
                "TPU_95A",
                "FDM 0.4 mm nozzle, 220x220x250 mm build volume",
                0.4,
                0.2,
                4,
                "rectilinear",
                100.0,
                "flat on face, Z = 1.5 mm",
                "none",
                225,
                50,
                "TPU 50 C for 4 h",
                "Inspect surface; prototype fit check only; production silicone gasket",
                1.5,
                0.8,
                "Prototype gasket; production silicone cord/moulded gasket; printed parts are not sealing surfaces",
            ),
        ),
    ]


def generate(output_dir: Path = DEFAULT_OUTPUT_DIR) -> dict[str, Any]:
    parameters = json.loads(PARAMETERS_PATH.read_text(encoding="utf-8"))
    materials: dict[str, Any] = parameters["materials"]
    printer: dict[str, Any] = parameters["printer"]
    build = printer["build_volume_mm"]

    stl_dir = output_dir / "stl"
    stl_dir.mkdir(parents=True, exist_ok=True)

    generator_sha = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    parameters_sha = hashlib.sha256(PARAMETERS_PATH.read_bytes()).hexdigest()

    parts_manifest: list[dict[str, Any]] = []
    for part in build_parts():
        triangles = extrude(part.outer, part.holes, part.thickness_mm)
        stats = _mesh_stats(triangles)
        if not stats.watertight or not stats.manifold or stats.shell_count != 1:
            raise ValueError(
                f"{part.part_id} {part.file_stem}: invalid mesh "
                f"watertight={stats.watertight} manifold={stats.manifold} shells={stats.shell_count}"
            )
        bbox_size = [stats.bbox_max[i] - stats.bbox_min[i] for i in range(3)]
        fits = all(bbox_size[i] <= build[i] for i in range(3))
        if not fits:
            raise ValueError(f"{part.part_id}: exceeds printer build volume {bbox_size}")
        density = float(materials[part.material_key]["density_g_cm3"])
        stl_path = stl_dir / f"{part.file_stem}.stl"
        _write_binary_stl(stl_path, triangles)
        stl_bytes = stl_path.read_bytes()
        stl_sha = hashlib.sha256(stl_bytes).hexdigest()
        profile = part.print_profile
        parts_manifest.append(
            {
                "part_id": part.part_id,
                "part_name": part.part_name,
                "file_stem": part.file_stem,
                "stl_file": f"stl/{part.file_stem}.stl",
                "quantity_per_robot": part.quantity_per_robot,
                "material_key": part.material_key,
                "material": profile.material_key,
                "process": part.process,
                "revision": parameters["revision"],
                "thickness_mm": part.thickness_mm,
                "triangle_count": stats.triangle_count,
                "vertex_count": stats.vertex_count,
                "bbox_min_mm": [round(value, 3) for value in stats.bbox_min],
                "bbox_max_mm": [round(value, 3) for value in stats.bbox_max],
                "bbox_size_mm": [round(value, 3) for value in bbox_size],
                "volume_mm3": round(stats.volume_mm3, 3),
                "surface_area_mm2": round(stats.surface_area_mm2, 3),
                "solid_mass_g": round(stats.volume_mm3 / 1000.0 * density, 3),
                "watertight": stats.watertight,
                "manifold": stats.manifold,
                "outward_normals": stats.outward_normals,
                "shell_count": stats.shell_count,
                "fits_build_volume": fits,
                "stl_sha256": stl_sha,
                "stl_bytes": len(stl_bytes),
                "print_profile": {
                    "printer_class": profile.printer_class,
                    "nozzle_mm": profile.nozzle_mm,
                    "layer_height_mm": profile.layer_height_mm,
                    "walls": profile.walls,
                    "infill_pattern": profile.infill_pattern,
                    "infill_percent": profile.infill_percent,
                    "orientation": profile.orientation,
                    "supports": profile.supports,
                    "nozzle_temp_c": profile.nozzle_temp_c,
                    "bed_temp_c": profile.bed_temp_c,
                    "drying": profile.drying,
                    "post_processing": profile.post_processing,
                    "min_wall_mm": profile.min_wall_mm,
                    "min_feature_mm": profile.min_feature_mm,
                    "notes": profile.notes,
                },
            }
        )

    manifest: dict[str, Any] = {
        "schema_version": "1.0",
        "phase": parameters["phase"],
        "revision": parameters["revision"],
        "baseline_date": parameters["baseline_date"],
        "stl_format": "binary STL",
        "cad_kernel": "pure-Python 2.5D extrusion + ear-clip triangulation (stdlib only; OpenSCAD/FreeCAD not installed)",
        "generator": {
            "name": "cad/generate_stls.py",
            "version": GENERATOR_VERSION,
            "source_sha256": generator_sha,
            "parameters_file": "data/design_parameters.json",
            "parameters_sha256": parameters_sha,
        },
        "printer_envelope_mm": build,
        "parts": parts_manifest,
        "summary": {
            "part_definitions": len(parts_manifest),
            "total_printed_quantity_per_robot": sum(
                int(item["quantity_per_robot"]) for item in parts_manifest
            ),
            "all_watertight": all(item["watertight"] for item in parts_manifest),
            "all_manifold": all(item["manifold"] for item in parts_manifest),
            "all_fit_build_volume": all(item["fits_build_volume"] for item in parts_manifest),
            "total_solid_volume_mm3": round(
                sum(float(item["volume_mm3"]) for item in parts_manifest), 3
            ),
        },
    }
    manifest_path = output_dir / "stl_manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=False) + "\n", encoding="utf-8"
    )
    return manifest


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Output directory for stl/ and stl_manifest.json.",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    manifest = generate(args.output_dir)
    summary = manifest["summary"]
    print(
        f"Generated {summary['part_definitions']} STL parts "
        f"({summary['total_printed_quantity_per_robot']} printed units per robot); "
        f"watertight={summary['all_watertight']} manifold={summary['all_manifold']} "
        f"fits_build_volume={summary['all_fit_build_volume']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
