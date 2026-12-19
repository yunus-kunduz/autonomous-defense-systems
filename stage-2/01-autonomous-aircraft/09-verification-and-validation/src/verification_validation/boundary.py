"""Static executable-identifier boundary scan for the P9 verification package."""

from __future__ import annotations

import ast
from pathlib import Path

FORBIDDEN_EXECUTABLE_IDENTIFIERS: tuple[str, ...] = (
    "cargo_release",
    "release_command",
    "release_actuator",
    "weapon",
    "effector",
    "targeting",
    "engagement",
    "fire_control",
)


def _is_forbidden(identifier: str) -> bool:
    lowered = identifier.lower()
    return any(
        forbidden == lowered or forbidden in lowered
        for forbidden in FORBIDDEN_EXECUTABLE_IDENTIFIERS
    )


def scan_python_boundary(source_root: Path) -> dict[str, object]:
    """Inspect Python AST identifiers while allowing prose in comments/docstrings."""

    findings: list[dict[str, str]] = []
    files_scanned = 0
    identifiers_scanned = 0
    for path in sorted(source_root.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        files_scanned += 1
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            names: list[tuple[str, str]] = []
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                names.append(("definition", node.name))
            elif isinstance(node, ast.Attribute):
                names.append(("attribute", node.attr))
            elif isinstance(node, ast.Name):
                names.append(("name", node.id))
            elif isinstance(node, ast.arg):
                names.append(("argument", node.arg))
            elif isinstance(node, ast.ImportFrom) and node.module:
                names.extend(("import", part) for part in node.module.split("."))
            elif isinstance(node, ast.alias):
                names.extend(("import", part) for part in node.name.split("."))
                if node.asname:
                    names.append(("import", node.asname))
            elif isinstance(node, ast.keyword) and node.arg is not None:
                names.append(("keyword", node.arg))
            for kind, identifier in names:
                identifiers_scanned += 1
                if _is_forbidden(identifier):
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
        "passed": not findings and files_scanned > 0,
    }
