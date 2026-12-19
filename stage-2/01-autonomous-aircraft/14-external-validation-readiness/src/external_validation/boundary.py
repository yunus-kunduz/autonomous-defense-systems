"""P12 executable-identifier boundary scan and consumed snapshot checks."""

from __future__ import annotations

import ast
import json
from collections.abc import Iterator
from pathlib import Path

P12_DIR_NAME = "14-external-validation-readiness"
FORBIDDEN_P12_IDENTIFIERS: tuple[str, ...] = (
    "cargo_release",
    "release_command",
    "release_actuator",
    "weapon",
    "effector",
    "targeting",
    "engagement",
    "fire_control",
)


def _is_forbidden_p12(identifier: str) -> bool:
    lowered = identifier.lower()
    return any(forbidden in lowered for forbidden in FORBIDDEN_P12_IDENTIFIERS)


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


def scan_p12_sources(project_root: Path) -> dict[str, object]:
    """Scan P12 src/scripts/tests AST identifiers for excluded interface tokens."""

    p12_root = project_root / P12_DIR_NAME
    findings: list[dict[str, str]] = []
    files_scanned = 0
    identifiers_scanned = 0
    paths: list[Path] = []
    for pattern in ("src/**/*.py", "scripts/**/*.py", "tests/**/*.py"):
        paths.extend(sorted(p12_root.glob(pattern)))
    for path in sorted(set(paths)):
        if "__pycache__" in path.parts:
            continue
        files_scanned += 1
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for kind, node, identifier in _iter_identifiers(tree):
            identifiers_scanned += 1
            if _is_forbidden_p12(identifier):
                findings.append(
                    {
                        "file": path.relative_to(project_root).as_posix(),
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


def _load_snapshot(path: Path) -> dict[str, object]:
    if not path.is_file():
        return {"present": False, "passed": False}
    loaded: object = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        return {"present": True, "passed": False}
    passed_raw = loaded.get("passed")
    return {
        "present": True,
        "passed": isinstance(passed_raw, bool) and passed_raw,
        "second_release_path_added": loaded.get("second_release_path_added"),
        "weapon_effector_targeting_interface_added": loaded.get(
            "weapon_effector_targeting_interface_added"
        ),
    }


def audit_p12_boundary(project_root: Path) -> dict[str, object]:
    """Return P12 scan plus consumed P10 and P11 boundary snapshots."""

    p12_scan = scan_p12_sources(project_root)
    p10_snapshot = _load_snapshot(
        project_root / "12-results-and-evidence" / "p10" / "p10_boundary_audit.json"
    )
    p11_snapshot = _load_snapshot(
        project_root / "12-results-and-evidence" / "p11" / "p11_boundary_audit.json"
    )
    p10_clean = (
        p10_snapshot.get("present") is True
        and p10_snapshot.get("passed") is True
        and p10_snapshot.get("second_release_path_added") is False
        and p10_snapshot.get("weapon_effector_targeting_interface_added") is False
    )
    p11_clean = (
        p11_snapshot.get("present") is True
        and p11_snapshot.get("passed") is True
        and p11_snapshot.get("second_release_path_added") is False
        and p11_snapshot.get("weapon_effector_targeting_interface_added") is False
    )
    passed = bool(p12_scan["passed"]) and p10_clean and p11_clean
    return {
        "passed": passed,
        "p12_package_scan": p12_scan,
        "p10_boundary_snapshot": p10_snapshot,
        "p11_boundary_snapshot": p11_snapshot,
        "second_release_path_added": not passed,
        "weapon_effector_targeting_interface_added": not passed,
    }
