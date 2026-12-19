from __future__ import annotations

import ast
import sys
from collections.abc import Iterator
from pathlib import Path

PACKAGE_DIR = Path(__file__).parents[1] / "src" / "patrol_ugv"
FORBIDDEN_IMPORTS = frozenset(
    {
        "board",
        "busio",
        "gpiozero",
        "numpy",
        "pyserial",
        "RPi",
        "serial",
        "smbus",
        "spidev",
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


def test_core_and_runtime_have_no_hardware_imports() -> None:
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


def test_hardware_adapter_imports_pyserial_only_lazily() -> None:
    path = PACKAGE_DIR / "hardware_io.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    for node in tree.body:
        if isinstance(node, ast.Import):
            assert all(alias.name != "serial" for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.module != "serial"


def test_entry_points_wire_core_scenario_and_safety_gate() -> None:
    src = PACKAGE_DIR.parent
    sim_text = (src / "sim_patrol.py").read_text(encoding="utf-8")
    hw_text = (src / "hardware_patrol.py").read_text(encoding="utf-8")

    assert "run_patrol(" in sim_text
    assert "SimulatedPlant(" in sim_text
    assert "EvidenceLevel.SIM" in sim_text
    assert "run_patrol(" in hw_text
    assert "SerialRover.open" in hw_text
    assert "rover.stop()" in hw_text
    assert "HardwareIOError" in hw_text
