"""P10 executable-identifier boundary audit across the product baseline."""

from __future__ import annotations

import ast
import re
from collections.abc import Iterator
from pathlib import Path

PRODUCT_PHASE_DIRS: tuple[str, ...] = (
    "03-flight-dynamics-and-aerodynamics",
    "04-environment-and-sensors",
    "05-estimation-and-sensor-fusion",
    "06-guidance-navigation-control",
    "07-mission-autonomy-and-failsafe",
    "08-embedded-software",
    "09-verification-and-validation",
    "10-safety-and-security",
)

# Mirrors the P2 architecture validator; civil cargo tokens (cargo, release, dropzone) are allowed.
FORBIDDEN_PRODUCT_IDENTIFIER_RE = re.compile(
    r"(?:^|[._-])(weapon|effector|sms|lar|fire|firing|munition|warhead|targeting|combat)"
    r"(?:[._-]|$)",
    re.IGNORECASE,
)

# P10 itself must not add any release-command or excluded-interface executable identifier.
FORBIDDEN_PACKAGE_IDENTIFIERS: tuple[str, ...] = (
    "cargo_release",
    "release_command",
    "release_actuator",
    "weapon",
    "effector",
    "targeting",
    "engagement",
    "fire_control",
)


def _is_forbidden_package_identifier(identifier: str) -> bool:
    lowered = identifier.lower()
    return any(
        forbidden == lowered or forbidden in lowered for forbidden in FORBIDDEN_PACKAGE_IDENTIFIERS
    )


def _iter_identifiers(tree: ast.AST) -> Iterator[tuple[str, ast.AST, str]]:
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            yield "definition", node, node.name
        elif isinstance(node, ast.Attribute):
            yield "attribute", node, node.attr
        elif isinstance(node, ast.Name):
            yield "name", node, node.id
        elif isinstance(node, ast.arg):
            yield "argument", node, node.arg
        elif isinstance(node, ast.ImportFrom) and node.module:
            for component in node.module.split("."):
                yield "import", node, component
        elif isinstance(node, ast.alias):
            for component in node.name.split("."):
                yield "import", node, component
            if node.asname:
                yield "import", node, node.asname
        elif isinstance(node, ast.keyword) and node.arg is not None:
            yield "keyword", node, node.arg


def scan_python_product(project_root: Path) -> dict[str, object]:
    """Scan Python AST identifiers across P3-P10 for excluded-interface tokens."""

    findings: list[dict[str, str]] = []
    files_scanned = 0
    identifiers_scanned = 0
    per_phase: dict[str, int] = {}
    for phase_dir in PRODUCT_PHASE_DIRS:
        root = project_root / phase_dir
        phase_files = 0
        if not root.exists():
            continue
        product_paths: list[Path] = []
        for pattern in ("src/**/*.py", "scripts/**/*.py"):
            product_paths.extend(sorted(root.glob(pattern)))
        for path in sorted(product_paths):
            if "__pycache__" in path.parts or ".venv" in path.parts:
                continue
            phase_files += 1
            files_scanned += 1
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for kind, node, identifier in _iter_identifiers(tree):
                identifiers_scanned += 1
                if FORBIDDEN_PRODUCT_IDENTIFIER_RE.search(identifier):
                    findings.append(
                        {
                            "phase": phase_dir,
                            "file": str(path.relative_to(project_root)),
                            "line": str(getattr(node, "lineno", 0)),
                            "kind": kind,
                            "identifier": identifier,
                        }
                    )
        per_phase[phase_dir] = phase_files
    return {
        "files_scanned": files_scanned,
        "identifiers_scanned": identifiers_scanned,
        "files_per_phase": per_phase,
        "findings": findings,
        "finding_count": len(findings),
        "passed": not findings and files_scanned > 0,
    }


def scan_package_boundary(source_root: Path) -> dict[str, object]:
    """Strict AST scan for P10 source: no release-command or excluded identifiers."""

    findings: list[dict[str, str]] = []
    files_scanned = 0
    identifiers_scanned = 0
    for path in sorted(source_root.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        files_scanned += 1
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for kind, node, identifier in _iter_identifiers(tree):
            identifiers_scanned += 1
            if _is_forbidden_package_identifier(identifier):
                findings.append(
                    {
                        "file": str(path),
                        "line": str(getattr(node, "lineno", 0)),
                        "kind": kind,
                        "identifier": identifier,
                    }
                )
    return {
        "files_scanned": files_scanned,
        "identifiers_scanned": identifiers_scanned,
        "findings": findings,
        "finding_count": len(findings),
        "passed": not findings and files_scanned > 0,
    }


def audit_product_boundary(
    project_root: Path,
    *,
    p8_summary: dict[str, object],
    p9_boundary: dict[str, object],
    architecture_validator_passed: bool,
) -> dict[str, object]:
    """Combine P2/P8/P9/P10 boundary evidence into a release-gate audit record."""

    product = scan_python_product(project_root)
    package = scan_package_boundary(project_root / "10-safety-and-security" / "src")
    icd_path = project_root / "02-architecture" / "interfaces" / "ICD.md"
    icd_text = icd_path.read_text(encoding="utf-8")
    icd_has_if_cargo = "IF-CARGO" in icd_text
    icd_has_boundary_statement = "no weapon" in icd_text.lower()

    p8_boundary_obj = p8_summary.get("boundary")
    p8_boundary: dict[str, object] = p8_boundary_obj if isinstance(p8_boundary_obj, dict) else {}
    p8_forbidden_hits = p8_boundary.get("forbidden_token_hits")
    p8_no_second_path = p8_boundary.get("second_release_path_added") is False
    p8_excluded_interface_absent = (
        p8_boundary.get("weapon_effector_targeting_interface_added") is False
    )
    p8_no_actuator_release_field = (
        p8_boundary.get("actuator_frame_has_cargo_release_field") is False
    )
    p8_clean = (
        isinstance(p8_forbidden_hits, list)
        and not p8_forbidden_hits
        and p8_no_second_path
        and p8_excluded_interface_absent
        and p8_no_actuator_release_field
    )
    p9_finding_count_raw = p9_boundary.get("finding_count")
    p9_findings_raw = p9_boundary.get("findings")
    p9_finding_count: int | None = (
        p9_finding_count_raw if isinstance(p9_finding_count_raw, int) else None
    )
    if p9_finding_count is None and isinstance(p9_findings_raw, list):
        p9_finding_count = len(p9_findings_raw)
    p9_clean = bool(p9_boundary.get("passed")) and p9_finding_count == 0

    passed = (
        bool(product["passed"])
        and bool(package["passed"])
        and architecture_validator_passed
        and p8_clean
        and p9_clean
        and icd_has_if_cargo
        and icd_has_boundary_statement
    )
    return {
        "passed": passed,
        "architecture_validator_passed": architecture_validator_passed,
        "icd_has_if_cargo": icd_has_if_cargo,
        "icd_has_excluded_interface_statement": icd_has_boundary_statement,
        "product_python_scan": product,
        "p10_package_scan": package,
        "p8_boundary_snapshot": {
            "present": bool(p8_boundary),
            "forbidden_token_hits": p8_forbidden_hits
            if isinstance(p8_forbidden_hits, list)
            else [],
            "second_release_path_added": p8_boundary.get("second_release_path_added"),
            "weapon_effector_targeting_interface_added": p8_boundary.get(
                "weapon_effector_targeting_interface_added"
            ),
            "actuator_frame_has_cargo_release_field": p8_boundary.get(
                "actuator_frame_has_cargo_release_field"
            ),
            "clean": p8_clean,
        },
        "p9_boundary_snapshot": {
            "passed": bool(p9_boundary.get("passed")),
            "files_scanned": p9_boundary.get("files_scanned"),
            "identifiers_scanned": p9_boundary.get("identifiers_scanned"),
            "finding_count": p9_finding_count,
            "clean": p9_clean,
        },
        "second_release_path_added": not (p8_no_second_path and p9_clean),
        "weapon_effector_targeting_interface_added": not (
            bool(product["passed"])
            and bool(package["passed"])
            and architecture_validator_passed
            and p8_excluded_interface_absent
            and p9_clean
        ),
    }
