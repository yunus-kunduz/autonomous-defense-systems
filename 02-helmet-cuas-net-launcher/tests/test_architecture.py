from __future__ import annotations

import re
from pathlib import Path

FORBIDDEN_IMPORTS = (
    "adafruit",
    "board",
    "busio",
    "cv2",
    "numpy",
    "pymavlink",
    "RPi",
    "ultralytics",
)


def test_core_and_runtime_have_no_hardware_or_ml_imports() -> None:
    package_dir = Path(__file__).parents[1] / "src" / "helmet_cuas"

    for folder in ("core", "runtime"):
        for path in (package_dir / folder).glob("*.py"):
            text = path.read_text(encoding="utf-8")
            for module in FORBIDDEN_IMPORTS:
                pattern = rf"^\s*(?:from|import)\s+{re.escape(module)}\b"
                assert re.search(pattern, text, flags=re.MULTILINE) is None, (
                    f"{path.name} must not import {module}"
                )
