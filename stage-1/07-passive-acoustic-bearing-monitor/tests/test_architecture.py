from __future__ import annotations

import ast
import sys
from collections.abc import Iterator
from pathlib import Path

PACKAGE_DIR = Path(__file__).parents[1] / "src" / "acoustic_bearing"
SOURCE_DIR = PACKAGE_DIR.parent
FORBIDDEN_IMPORTS = frozenset(
    {
        "audioop",
        "board",
        "busio",
        "cv2",
        "ftplib",
        "gpiozero",
        "http",
        "librosa",
        "numpy",
        "ossaudiodev",
        "paramiko",
        "pymavlink",
        "pyserial",
        "pyaudio",
        "requests",
        "RPi",
        "scipy",
        "serial",
        "smbus",
        "smtplib",
        "socket",
        "socketio",
        "sounddevice",
        "soundfile",
        "spidev",
        "ssl",
        "telnetlib",
        "urllib",
        "wave",
        "webrtcvad",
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


def test_core_adapters_and_scenario_have_no_hardware_network_or_audio_imports() -> None:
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


def test_project_contains_no_transmit_audio_capture_or_actuator_calls() -> None:
    paths = list(PACKAGE_DIR.rglob("*.py")) + [SOURCE_DIR / "sim_acoustic_bearing.py"]
    for path in paths:
        text = path.read_text(encoding="utf-8")
        lowered = text.lower()
        assert ".sendto(" not in text
        assert ".sendall(" not in text
        assert ".send(" not in text
        assert "GPIO" not in text
        assert "PWM" not in text
        assert ".connect(" not in text
        assert "pyaudio" not in lowered
        assert "sounddevice" not in lowered
        assert "wave.open" not in lowered
        assert "microphone.open" not in lowered
        assert "settimeofday" not in lowered
        assert "adjtimex" not in lowered
        assert "clock_settime" not in lowered
        assert "os.system" not in lowered
        assert "subprocess" not in lowered or path.name == "session.py"


def test_entrypoint_wires_only_simulation_and_passive_monitoring() -> None:
    sim_text = (SOURCE_DIR / "sim_acoustic_bearing.py").read_text(encoding="utf-8")
    assert "run_acoustic(" in sim_text
    assert "SimulatedAcousticEnvironment(" in sim_text
    assert "EvidenceLevel.SIM" in sim_text
    assert "ACOUSTIC" in sim_text
    assert "read-only" in sim_text.lower()
    assert "not acoustic, hardware, bench, or field validation" in sim_text.lower()


def test_core_modules_document_read_only_scope() -> None:
    for path in (PACKAGE_DIR / "core").rglob("*.py"):
        text = path.read_text(encoding="utf-8").lower()
        assert "actuator" in text or "control" in text
