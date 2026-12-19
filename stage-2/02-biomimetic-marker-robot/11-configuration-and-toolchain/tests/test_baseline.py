"""Baseline completeness and safety-boundary checks for Project 02."""

from __future__ import annotations

import importlib.util
import re
import shutil
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = PROJECT_ROOT / "11-configuration-and-toolchain" / "scripts" / "validate_baseline.py"

SYS_ROW_RE = re.compile(r"^\|\s*(SYS-[A-Z]+-\d{3})\s*\|", re.MULTILINE)
SWR_ROW_RE = re.compile(r"^\|\s*(SWR-[A-Z]+-\d{3})\s*\|", re.MULTILINE)
SAF_ROW_RE = re.compile(r"^\|\s*(SAF-\d{3})\s*\|", re.MULTILINE)


def _run_validator(project_root: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--project-root", str(project_root)],
        capture_output=True,
        text=True,
        check=False,
    )


def _load_validator() -> object:
    spec = importlib.util.spec_from_file_location("validate_baseline", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_baseline_and_boundary_validation_passes() -> None:
    completed = _run_validator(PROJECT_ROOT)
    assert completed.returncode == 0, completed.stderr
    assert "Baseline and boundary validation passed." in completed.stdout


def test_requirement_counts_and_matrix_links() -> None:
    sys_doc = (
        PROJECT_ROOT / "01-requirements/system-requirements/system_requirements.md"
    ).read_text(encoding="utf-8")
    swr_doc = (
        PROJECT_ROOT / "01-requirements/software-requirements/software_requirements.md"
    ).read_text(encoding="utf-8")
    saf_doc = (
        PROJECT_ROOT / "01-requirements/safety-requirements/safety_requirements.md"
    ).read_text(encoding="utf-8")
    sys_ids = SYS_ROW_RE.findall(sys_doc)
    swr_ids = SWR_ROW_RE.findall(swr_doc)
    saf_ids = SAF_ROW_RE.findall(saf_doc)

    assert len(sys_ids) == 36
    assert len(swr_ids) == 33
    assert len(saf_ids) == 23
    assert {item.split("-")[1] for item in sys_ids} == {
        "MEC",
        "PWR",
        "AVN",
        "AUT",
        "COM",
        "ENV",
        "PAY",
        "OPS",
    }

    import csv
    import io

    rows = list(
        csv.DictReader(
            io.StringIO(
                (
                    PROJECT_ROOT / "00-program-management/traceability/traceability_matrix.csv"
                ).read_text(encoding="utf-8")
            )
        )
    )
    assert len(rows) == 36
    matrix_swr: set[str] = set()
    matrix_saf: set[str] = set()
    for row in rows:
        assert row["software_requirements"] not in {"", "—"}, f"{row['sys_id']} has no SWR link"
        assert row["safety_requirements"] not in {"", "—"}, f"{row['sys_id']} has no SAF link"
        matrix_swr.update(
            token.strip() for token in row["software_requirements"].split(";") if token.strip()
        )
        matrix_saf.update(
            token.strip() for token in row["safety_requirements"].split(";") if token.strip()
        )
    assert matrix_swr == set(swr_ids)
    assert matrix_saf == set(saf_ids)


def test_forbidden_identifier_regex_blocks_prohibited_tokens() -> None:
    module = _load_validator()
    pattern = getattr(module, "FORBIDDEN_IDENTIFIER_RE")
    assert isinstance(pattern, re.Pattern)
    forbidden = (
        "mine.release",
        "landmine.place",
        "pyro.trigger",
        "pyrotechnic.release",
        "explosive.arm",
        "incendiary.cartridge",
        "weapon.fire",
        "effector.activate",
        "targeting.lock",
        "engagement.start",
        "munition.drop",
        "warhead.arm",
        "camo.mode",
        "camouflage.shell",
        "stealth.emission",
        "covert.placement",
    )
    allowed = (
        "marker.place",
        "payload.release",
        "site.verify",
        "interlock.arm",
        "camera.capture",
        "marker_recovery",
        "sensor_node.deploy",
        "safe_locked",
        "release_ready",
    )
    for token in forbidden:
        assert pattern.search(token), f"expected forbidden token to be rejected: {token}"
    for token in allowed:
        assert not pattern.search(token), f"expected allowed token to pass: {token}"


def test_removing_boundary_phrase_is_rejected(tmp_path: Path) -> None:
    project = tmp_path / "project"
    shutil.copytree(
        PROJECT_ROOT,
        project,
        ignore=shutil.ignore_patterns(".mypy_cache", ".pytest_cache", "__pycache__", ".ruff_cache"),
    )
    conops = project / "01-requirements/conops/conops.md"
    text = conops.read_text(encoding="utf-8")
    assert "no camouflage" in text.lower()
    conops.write_text(
        text.replace(
            "There is no camouflage, stealth, or emission-evasion mode.",
            "There are no special emission modes.",
        ),
        encoding="utf-8",
    )

    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "missing boundary phrase" in completed.stderr


def test_missing_phase_directory_is_rejected(tmp_path: Path) -> None:
    project = tmp_path / "project"
    shutil.copytree(
        PROJECT_ROOT,
        project,
        ignore=shutil.ignore_patterns(".mypy_cache", ".pytest_cache", "__pycache__", ".ruff_cache"),
    )
    shutil.rmtree(project / "06-perception-and-autonomy")

    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "Missing phase directory: 06-perception-and-autonomy" in completed.stderr


def test_risk_register_is_contiguous_and_reviewable() -> None:
    risk_doc = (PROJECT_ROOT / "00-program-management/risk-register/risk_register.md").read_text(
        encoding="utf-8"
    )
    rows = [line for line in risk_doc.splitlines() if line.startswith("| RISK-")]
    ids = [line.split("|")[1].strip() for line in rows]
    assert len(ids) == 33
    assert ids == [f"RISK-{number:03d}" for number in range(1, 34)]
    for line in rows:
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        assert len(cells) == 8, f"unexpected risk row shape: {line[:80]}"
        assert cells[3] in {"H", "M", "L"}
        assert cells[4] in {"H", "M", "L"}
        assert cells[6], f"{cells[0]} has no verification/owner"
        assert cells[7].startswith(("Open", "Planned")), f"{cells[0]} has no status"


def test_roadmap_and_acceptance_criteria_mark_only_p0_p7_complete() -> None:
    roadmap = (PROJECT_ROOT / "00-program-management/roadmap/roadmap.md").read_text(
        encoding="utf-8"
    )
    acc = (PROJECT_ROOT / "01-requirements/acceptance-criteria/acceptance_criteria.md").read_text(
        encoding="utf-8"
    )
    for phase in ("P0", "P1", "P2", "P3", "P4", "P5", "P6", "P7"):
        roadmap_row = next(line for line in roadmap.splitlines() if line.startswith(f"| {phase} |"))
        acc_row = next(line for line in acc.splitlines() if line.startswith(f"| {phase} |"))
        assert "Complete" in roadmap_row
        assert "Complete" in acc_row
    for phase in ("P8", "P12"):
        roadmap_row = next(line for line in roadmap.splitlines() if line.startswith(f"| {phase} |"))
        acc_row = next(line for line in acc.splitlines() if line.startswith(f"| {phase} |"))
        assert "Planned" in roadmap_row
        assert "Planned" in acc_row
