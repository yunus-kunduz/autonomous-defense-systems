"""P11 executable-identifier boundary scan for assurance-hardening sources."""

from __future__ import annotations

import ast
import json
import re
from collections.abc import Iterator
from pathlib import Path

P11_DIR_NAME = "13-assurance-hardening"
PRODUCT_FORBIDDEN_RE = re.compile(
    r"(?:^|[._-])(weapon|effector|sms|lar|fire|firing|munition|warhead|targeting|combat)"
    r"(?:[._-]|$)",
    re.IGNORECASE,
)
FORBIDDEN_P11_IDENTIFIERS: tuple[str, ...] = (
    "cargo_release",
    "release_command",
    "release_actuator",
    "weapon",
    "effector",
    "targeting",
    "engagement",
    "fire_control",
)


def _is_forbidden_p11(identifier: str) -> bool:
    lowered = identifier.lower()
    return any(forbidden in lowered for forbidden in FORBIDDEN_P11_IDENTIFIERS)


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


def scan_p11_sources(project_root: Path) -> dict[str, object]:
    """Scan P11 src/scripts/tests AST identifiers for excluded interface tokens."""

    p11_root = project_root / P11_DIR_NAME
    findings: list[dict[str, str]] = []
    files_scanned = 0
    identifiers_scanned = 0
    paths: list[Path] = []
    for pattern in ("src/**/*.py", "scripts/**/*.py", "tests/**/*.py"):
        paths.extend(sorted(p11_root.glob(pattern)))
    for path in sorted(set(paths)):
        if "__pycache__" in path.parts:
            continue
        files_scanned += 1
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for kind, node, identifier in _iter_identifiers(tree):
            identifiers_scanned += 1
            if _is_forbidden_p11(identifier):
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


def audit_p11_boundary(project_root: Path) -> dict[str, object]:
    """Return P11 scan plus the consumed P10 boundary snapshot if present."""

    p11_scan = scan_p11_sources(project_root)
    p10_path = project_root / "12-results-and-evidence" / "p10" / "p10_boundary_audit.json"
    p10_snapshot: dict[str, object] = {
        "present": False,
        "passed": False,
        "second_release_path_added": None,
        "weapon_effector_targeting_interface_added": None,
    }
    if p10_path.is_file():
        loaded = json.loads(p10_path.read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            product_scan = loaded.get("product_python_scan")
            product_dict = product_scan if isinstance(product_scan, dict) else {}
            passed_raw = loaded.get("passed")
            p10_snapshot = {
                "present": True,
                "passed": isinstance(passed_raw, bool) and passed_raw,
                "second_release_path_added": loaded.get("second_release_path_added"),
                "weapon_effector_targeting_interface_added": loaded.get(
                    "weapon_effector_targeting_interface_added"
                ),
                "product_files_scanned": product_dict.get("files_scanned"),
                "product_finding_count": product_dict.get("finding_count"),
            }
    p10_clean = (
        p10_snapshot["present"]
        and p10_snapshot["passed"] is True
        and p10_snapshot["second_release_path_added"] is False
        and p10_snapshot["weapon_effector_targeting_interface_added"] is False
    )
    return {
        "passed": bool(p11_scan["passed"]) and bool(p10_clean),
        "p11_package_scan": p11_scan,
        "p10_boundary_snapshot": p10_snapshot,
        "second_release_path_added": not bool(p10_clean),
        "weapon_effector_targeting_interface_added": not bool(p10_clean),
    }
