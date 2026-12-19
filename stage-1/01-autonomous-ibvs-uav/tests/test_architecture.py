from __future__ import annotations

import ast
import sys
from collections.abc import Iterator
from pathlib import Path

PACKAGE_DIR = Path(__file__).parents[1] / "src" / "ibvs_uav"
FORBIDDEN_IMPORTS = frozenset(
    {
        "adafruit",
        "board",
        "busio",
        "cv2",
        "numpy",
        "pymavlink",
        "RPi",
        "ultralytics",
    }
)


def _imported_top_level_modules(path: Path) -> Iterator[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name.split(".", 1)[0]
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            yield node.module.split(".", 1)[0]


def test_core_and_runtime_have_no_hardware_or_ml_imports() -> None:
    for folder in ("core", "runtime"):
        for path in (PACKAGE_DIR / folder).rglob("*.py"):
            for module in _imported_top_level_modules(path):
                assert module not in FORBIDDEN_IMPORTS, (
                    f"{path.relative_to(PACKAGE_DIR)} must not import {module}"
                )


def test_adapter_and_scenario_modules_have_no_hardware_imports() -> None:
    for name in ("adapters.py", "scenario.py"):
        path = PACKAGE_DIR / name
        for module in _imported_top_level_modules(path):
            assert module not in FORBIDDEN_IMPORTS, (
                f"{path.relative_to(PACKAGE_DIR)} must not import {module}"
            )


def test_runtime_imports_only_stdlib_and_relative_modules() -> None:
    for path in (PACKAGE_DIR / "runtime").rglob("*.py"):
        for module in _imported_top_level_modules(path):
            assert module in sys.stdlib_module_names, (
                f"{path.relative_to(PACKAGE_DIR)} imports non-stdlib module {module}"
            )


def test_entry_points_use_core_guidance() -> None:
    for name in ("hardware_ibvs_strike.py", "sim_ibvs_strike.py"):
        text = (PACKAGE_DIR.parent / name).read_text(encoding="utf-8")
        assert "from ibvs_uav.core.guidance import" in text
        assert "tracking_command(" in text
