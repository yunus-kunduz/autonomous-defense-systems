"""Mechanical, STL, BOM, tolerance, payload, and boundary checks for P3."""

from __future__ import annotations

import csv
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = PROJECT_ROOT / "11-configuration-and-toolchain" / "scripts" / "validate_mechanical.py"
MECH = Path("03-mechanical-design-and-manufacturing")


def _run_validator(project_root: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--project-root", str(project_root)],
        capture_output=True,
        text=True,
        check=False,
    )


def _copy_project(tmp_path: Path) -> Path:
    project = tmp_path / "project"
    shutil.copytree(
        PROJECT_ROOT,
        project,
        ignore=shutil.ignore_patterns(".mypy_cache", ".pytest_cache", "__pycache__", ".ruff_cache"),
    )
    return project


def _load_json(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


def _save_json(path: Path, data: dict[str, Any]) -> None:
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def _rewrite_csv(path: Path, rows: list[dict[str, str]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _refresh_analysis_hashes(project: Path) -> None:
    """Re-pin the input hashes after an intentional parameter edit for negative tests."""
    mech = project / MECH
    results_path = mech / "data" / "p3_analysis_results.json"
    results = _load_json(results_path)
    inputs = results["inputs"]
    inputs["parameters_sha256"] = hashlib.sha256(
        (mech / "data" / "design_parameters.json").read_bytes()
    ).hexdigest()
    _save_json(results_path, results)


def test_mechanical_validation_passes() -> None:
    completed = _run_validator(PROJECT_ROOT)
    assert completed.returncode == 0, completed.stderr
    assert "Mechanical validation passed." in completed.stdout


def test_stl_manifest_declares_18_parts_67_units_and_current_hashes() -> None:
    manifest = _load_json(PROJECT_ROOT / MECH / "exports" / "stl_manifest.json")
    assert manifest["summary"]["part_definitions"] == 18
    assert manifest["summary"]["total_printed_quantity_per_robot"] == 67
    assert manifest["summary"]["all_watertight"] is True
    assert manifest["summary"]["all_manifold"] is True
    assert manifest["summary"]["all_fit_build_volume"] is True
    ids = {part["part_id"] for part in manifest["parts"]}
    assert ids == {f"PRT-{number:03d}" for number in range(1, 19)}
    for part in manifest["parts"]:
        stl_path = PROJECT_ROOT / MECH / "exports" / part["stl_file"]
        assert stl_path.is_file()
        assert hashlib.sha256(stl_path.read_bytes()).hexdigest() == part["stl_sha256"]
        assert part["watertight"] is True and part["manifold"] is True
        assert part["outward_normals"] is True and part["fits_build_volume"] is True
        assert part["shell_count"] == 1


def test_corrupted_stl_manifest_hash_and_geometry_are_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    manifest_path = project / MECH / "exports" / "stl_manifest.json"
    manifest = _load_json(manifest_path)
    stl_rel = manifest["parts"][0]["stl_file"]
    stl_path = project / MECH / "exports" / stl_rel
    payload = bytearray(stl_path.read_bytes())
    payload[84] = (payload[84] + 1) % 256
    stl_path.write_bytes(bytes(payload))

    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "SHA-256 mismatch" in completed.stderr
    assert "byte size mismatch" not in completed.stderr


def test_tampered_manifest_volume_is_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    manifest_path = project / MECH / "exports" / "stl_manifest.json"
    manifest = _load_json(manifest_path)
    manifest["parts"][0]["volume_mm3"] = float(manifest["parts"][0]["volume_mm3"]) + 50.0
    _save_json(manifest_path, manifest)

    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "recomputed volume" in completed.stderr or "total_solid_volume_mm3" in completed.stderr


def test_invalid_print_profile_is_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    path = project / MECH / "data" / "print_profiles.csv"
    rows = _read_csv(path)
    rows[0]["nozzle_mm"] = "0.8"
    rows[1]["supports"] = "tree"
    rows[2]["infill_percent"] = "10"
    _rewrite_csv(path, rows)

    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "nozzle must be 0.4 mm" in completed.stderr
    assert "supports must be 'none'" in completed.stderr
    assert "outside 25-100 %" in completed.stderr


def test_bom_overweight_and_low_payload_are_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    path = project / MECH / "data" / "bom.csv"
    rows = _read_csv(path)
    actuator_row = next(row for row in rows if row["part_id"] == "PRT-ACT-001")
    actuator_row["unit_mass_g"] = "35.0"
    actuator_row["total_mass_g"] = str(35.0 * int(actuator_row["quantity"]))
    payload_row = next(row for row in rows if row["part_id"] == "PRT-010")
    payload_row["unit_mass_g"] = "1.0"
    payload_row["total_mass_g"] = "4.0"
    _rewrite_csv(path, rows)

    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "exceeds 2000 g ceiling" in completed.stderr
    assert "does not match expected 1981.556 g" in completed.stderr
    assert "printed part unit mass does not match STL solid mass" in completed.stderr


def test_missing_payload_category_is_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    path = project / MECH / "data" / "bom.csv"
    rows = _read_csv(path)
    for row in rows:
        if row["category"] == "PAYLOAD":
            row["category"] = "COVERS_SEALS_MISC"
    _rewrite_csv(path, rows)

    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "missing PAYLOAD category" in completed.stderr


def test_tolerance_stack_failure_and_stale_hash_are_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    params_path = project / MECH / "data" / "design_parameters.json"
    params = _load_json(params_path)
    params["tolerance_inputs"]["cell_bore_diameter_mm"] = 14.62
    _save_json(params_path, params)

    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "stale inputs.parameters_sha256" in completed.stderr

    _refresh_analysis_hashes(project)
    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "TOL-003" in completed.stderr

    tol_path = project / MECH / "data" / "tolerance_stack.csv"
    rows = _read_csv(tol_path)
    rows[3]["passes"] = "False"
    _rewrite_csv(tol_path, rows)
    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "TOL-004: stack must pass worst case" in completed.stderr


def test_flat_and_slope_static_margin_failures_are_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    results_path = project / MECH / "data" / "p3_analysis_results.json"
    results = _load_json(results_path)
    kin = results["kinematics_and_gait"]
    kin["flat_gait"]["min_static_margin_mm"] = 25.0
    kin["gait_modes"]["flat_nominal_100mm_stride"]["min_static_margin_mm"] = 25.0
    kin["gait_modes"]["slope_20deg_full_100mm_stride"]["passes"] = True
    kin["gait_modes"]["slope_20deg_full_100mm_stride"]["controller_disposition"] = "allowed"
    _save_json(results_path, results)

    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "flat static margin 25.00 mm below 30 mm" in completed.stderr
    assert "gait mode flat_nominal_100mm_stride margin below 30 mm" in completed.stderr
    assert "full-stride 20 deg slope mode must remain flagged" in completed.stderr
    assert "controller prohibition" in completed.stderr


def test_hidden_actuator_torque_exceedance_is_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    results_path = project / MECH / "data" / "p3_analysis_results.json"
    results = _load_json(results_path)
    kin = results["kinematics_and_gait"]
    kin["flat_gait"]["max_actuator_torque_nm"]["femur"] = 3.5
    kin["actuator_targets"]["continuous_target_met"] = True
    kin["actuator_targets"]["open_action"] = "closed"
    _save_json(results_path, results)

    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "exceeds 3.0 Nm peak target" in completed.stderr
    assert "continuous target exceedance must be recorded as open" in completed.stderr
    assert "must reference OA-05" in completed.stderr


def test_structural_safety_factor_and_drop_energy_failures_are_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    params_path = project / MECH / "data" / "design_parameters.json"
    params = _load_json(params_path)
    params["structural_cases"]["impact_leg_load_n"] = 300.0
    _save_json(params_path, params)
    _refresh_analysis_hashes(project)

    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "impact stress does not match closed-form recomputation" in completed.stderr
    assert "impact safety factor" in completed.stderr
    assert "drop residual energy mismatch" in completed.stderr


def test_payload_retention_energy_and_timeout_failures_are_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    params_path = project / MECH / "data" / "design_parameters.json"
    params = _load_json(params_path)
    params["payload"]["release_confirmation_timeout_s"] = 2.5
    params["payload"]["guide_spring_energy_j"] = 0.03
    params["payload"]["pawl_protrusion_mm"] = 0.4
    _save_json(params_path, params)
    _refresh_analysis_hashes(project)

    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "release confirmation timeout exceeds 2.0 s" in completed.stderr
    assert "stored spring energy exceeds 0.05 J per marker" in completed.stderr
    assert "latch capacity mismatch" in completed.stderr
    assert "retention safety factor mismatch" in completed.stderr


def test_non_positive_payload_force_and_recoil_are_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    params_path = project / MECH / "data" / "design_parameters.json"
    params = _load_json(params_path)
    params["payload"]["return_spring_force_n"] = 1.2
    _save_json(params_path, params)
    _refresh_analysis_hashes(project)

    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "net actuation force mismatch or non-positive" in completed.stderr

    # Recoil check with a much lighter body.
    project2 = _copy_project(tmp_path / "second")
    params_path = project2 / MECH / "data" / "design_parameters.json"
    params = _load_json(params_path)
    params["payload"]["body_mass_for_recoil_kg"] = 0.05
    _save_json(params_path, params)
    _refresh_analysis_hashes(project2)
    completed = _run_validator(project2)
    assert completed.returncode == 1
    assert "body recoil speed mismatch" in completed.stderr


def test_forbidden_identifier_in_p3_document_is_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    path = project / MECH / "mechanical_design_report.md"
    text = path.read_text(encoding="utf-8")
    assert "single placement gate" in text.lower() or "no mine" in text.lower()
    path.write_text(text + "\nForbidden identifier: `mine.release`.\n", encoding="utf-8")

    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "forbidden backticked identifier 'mine.release'" in completed.stderr


def test_missing_p3_document_is_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    (project / "12-results-and-evidence/p3/p3_verification_summary.md").unlink()

    completed = _run_validator(project)
    assert completed.returncode == 1
    assert (
        "Missing required P3 document/data file: 12-results-and-evidence/p3/p3_verification_summary.md"
        in completed.stderr
    )
