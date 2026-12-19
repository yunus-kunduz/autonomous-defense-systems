from __future__ import annotations

import ast
import sys
from collections.abc import Iterator
from pathlib import Path

PACKAGE_DIR = Path(__file__).parents[1] / "src" / "rf_perimeter"
SOURCE_DIR = PACKAGE_DIR.parent
FORBIDDEN_IMPORTS = frozenset(
    {
        "board",
        "busio",
        "cv2",
        "gpiozero",
        "numpy",
        "pymavlink",
        "pyserial",
        "RPi",
        "serial",
        "smbus",
        "socket",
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


def test_core_adapters_and_scenario_have_no_hardware_or_socket_imports() -> None:
    for folder in ("core",):
        for path in (PACKAGE_DIR / folder).rglob("*.py"):
            for module in _imported_top_level_modules(path):
                assert module not in FORBIDDEN_IMPORTS, (
                    f"{path.relative_to(PACKAGE_DIR)} must not import {module}"
                )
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
            assert module != "socket", f"{path.relative_to(PACKAGE_DIR)} must not import socket"


def test_network_adapter_imports_socket_only_lazily() -> None:
    path = PACKAGE_DIR / "network_io.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    for node in tree.body:
        if isinstance(node, ast.Import):
            assert all(alias.name != "socket" for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.module != "socket"


def test_project_contains_no_active_transmit_calls() -> None:
    for path in list(PACKAGE_DIR.rglob("*.py")) + [
        SOURCE_DIR / "sim_perimeter.py",
        SOURCE_DIR / "gateway_perimeter.py",
    ]:
        text = path.read_text(encoding="utf-8")
        assert ".sendto(" not in text
        assert ".sendall(" not in text
        assert ".send(" not in text
        if path.name == "network_io.py":
            assert ".write(" not in text


def test_entry_points_wire_passive_fusion_and_alerting_only() -> None:
    sim_text = (SOURCE_DIR / "sim_perimeter.py").read_text(encoding="utf-8")
    gateway_text = (SOURCE_DIR / "gateway_perimeter.py").read_text(encoding="utf-8")

    assert "run_perimeter(" in sim_text
    assert "SimulatedRfEnvironment(" in sim_text
    assert "EvidenceLevel.SIM" in sim_text
    assert "run_perimeter(" in gateway_text
    assert "UdpSensorGateway.open" in gateway_text
    assert "HardwareIOError" in gateway_text
    assert "receive-only" in gateway_text.lower()
