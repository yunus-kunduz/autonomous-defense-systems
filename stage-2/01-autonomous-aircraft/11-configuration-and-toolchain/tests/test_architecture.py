"""Architecture completeness and safety-boundary checks for P2."""

from __future__ import annotations

import importlib.util
import re
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = PROJECT_ROOT / "11-configuration-and-toolchain" / "scripts" / "validate_architecture.py"


def _forbidden_identifier_regex() -> re.Pattern[str]:
    spec = importlib.util.spec_from_file_location("validate_architecture", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    pattern: re.Pattern[str] = module.FORBIDDEN_IDENTIFIER_RE
    return pattern


def test_forbidden_identifier_regex_blocks_weapon_tokens_and_allows_civil_cargo() -> None:
    pattern = _forbidden_identifier_regex()
    forbidden = (
        "weapon.release",
        "effector.activate",
        "sms.target",
        "lar.compute",
        "fire.command",
        "firing.enable",
        "munition.drop",
        "warhead.arm",
        "targeting.lock",
        "combat.mumt",
    )
    allowed = (
        "cargo.release",
        "cargo.release_gate",
        "cargo.release_status",
        "cargo.lock_state",
        "dropzone.verify",
        "mission.phase",
    )
    for token in forbidden:
        assert pattern.search(token), f"expected forbidden token to be rejected: {token}"
    for token in allowed:
        assert not pattern.search(token), f"expected civil cargo token to be allowed: {token}"


def test_architecture_boundary_is_valid() -> None:
    completed = subprocess.run(
        [sys.executable, str(SCRIPT), "--project-root", str(PROJECT_ROOT)],
        capture_output=True,
        text=True,
        check=False,
    )

    assert completed.returncode == 0, completed.stderr
    assert "Architecture boundary validation passed." in completed.stdout
