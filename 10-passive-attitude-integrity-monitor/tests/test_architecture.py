from __future__ import annotations

import ast
import sys
from collections.abc import Iterator
from pathlib import Path

PACKAGE_DIR = Path(__file__).parents[1] / "src" / "attitude_integrity"
SOURCE_DIR = PACKAGE_DIR.parent
FORBIDDEN_IMPORTS = frozenset(
    {
        "adafruit",
        "ahrs",
        "bno055",
        "board",
        "busio",
        "cv2",
        "dronekit",
        "ftplib",
        "gpiozero",
        "http",
        "icm20948",
        "imu",
        "mpu6050",
        "mpu9250",
        "numpy",
        "paramiko",
        "pymavlink",
        "pyserial",
        "requests",
        "RPi",
        "scipy",
        "serial",
        "smbus",
        "smbus2",
        "smtplib",
        "socket",
        "socketio",
        "spidev",
        "ssl",
        "telnetlib",
        "urllib",
        "websockets",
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


def test_core_adapters_and_scenario_have_no_hardware_network_or_sensor_imports() -> None:
    for path in (PACKAGE_DIR / "core").rglob("*.py"):
        for module in _imported_top_level_modules(path):
            assert module not in FORBIDDEN_IMPORTS, (
                f"{path.relative_to(PACKAGE_DIR)} must not import {module}"
            )
            assert module not in {"ctypes", "os", "subprocess"}, (
                f"{path.relative_to(PACKAGE_DIR)} must not import {module}"
            )
    for name in ("adapters.py", "scenario.py"):
        path = PACKAGE_DIR / name
        for module in _imported_top_level_modules(path):
            assert module not in FORBIDDEN_IMPORTS, (
                f"{path.relative_to(PACKAGE_DIR)} must not import {module}"
            )
            assert module not in {"ctypes", "os", "subprocess"}, (
                f"{path.relative_to(PACKAGE_DIR)} must not import {module}"
            )


def test_runtime_imports_only_stdlib_and_never_sockets() -> None:
    for path in (PACKAGE_DIR / "runtime").rglob("*.py"):
        for module in _imported_top_level_modules(path):
            assert module in sys.stdlib_module_names, (
                f"{path.relative_to(PACKAGE_DIR)} imports non-stdlib module {module}"
            )
            assert module != "socket", f"{path.relative_to(PACKAGE_DIR)} must not import socket"


def test_project_contains_no_transmit_field_generation_or_actuator_calls() -> None:
    paths = list(PACKAGE_DIR.rglob("*.py")) + [SOURCE_DIR / "sim_attitude_integrity.py"]
    for path in paths:
        text = path.read_text(encoding="utf-8")
        lowered = text.lower()
        assert ".sendto(" not in text
        assert ".sendall(" not in text
        assert ".send(" not in text
        assert "GPIO" not in text
        assert "PWM" not in text
        assert ".connect(" not in text
        assert "imu.open" not in lowered
        assert "gyroscope.open" not in lowered
        assert "accelerometer.open" not in lowered
        assert "smbus" not in lowered
        assert "i2c" not in lowered
        assert "spi" not in lowered
        assert "mpu6050" not in lowered
        assert "mpu9250" not in lowered
        assert "icm20948" not in lowered
        assert "bno055" not in lowered
        assert "pixhawk" not in lowered
        assert "mavlink" not in lowered
        assert "settimeofday" not in lowered
        assert "adjtimex" not in lowered
        assert "clock_settime" not in lowered
        assert "os.system" not in lowered
        assert "subprocess" not in lowered or path.name == "session.py"


def test_entrypoint_wires_only_simulation_and_passive_monitoring() -> None:
    sim_text = (SOURCE_DIR / "sim_attitude_integrity.py").read_text(encoding="utf-8")
    assert "run_attitude(" in sim_text
    assert "SimulatedAttitudeEnvironment(" in sim_text
    assert "EvidenceLevel.SIM" in sim_text
    assert "ATTITUDE" in sim_text
    assert "read-only" in sim_text.lower()
    assert "software simulation evidence only" in sim_text.lower()


def test_core_modules_document_read_only_scope() -> None:
    for path in (PACKAGE_DIR / "core").rglob("*.py"):
        text = path.read_text(encoding="utf-8").lower()
        assert "actuator" in text or "control" in text
