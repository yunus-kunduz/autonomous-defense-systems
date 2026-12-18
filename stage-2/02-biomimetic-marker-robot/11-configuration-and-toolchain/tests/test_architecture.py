"""Architecture, state-machine, ICD, EMC, budget, and boundary checks for P2."""

from __future__ import annotations

import csv
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = PROJECT_ROOT / "11-configuration-and-toolchain" / "scripts" / "validate_architecture.py"
STATE_MACHINES = PROJECT_ROOT / "02-architecture" / "state-machines" / "state_machines.json"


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


def test_architecture_validation_passes() -> None:
    completed = _run_validator(PROJECT_ROOT)
    assert completed.returncode == 0, completed.stderr
    assert "Architecture validation passed." in completed.stdout


def test_machine_readable_state_machine_counts_and_release_chain() -> None:
    doc = _load_json(STATE_MACHINES)
    expected = {
        "placement_gate": (8, 13, 3),
        "mission_authority": (15, 34, 2),
        "gait": (12, 19, 2),
    }
    for key, (states, transitions, globals_) in expected.items():
        machine = doc[key]
        assert len(machine["states"]) == states
        assert len(machine["transitions"]) == transitions
        assert len(machine["global_transitions"]) == globals_

    pg = doc["placement_gate"]
    assert len(pg["required_release_interlocks"]) == 11
    incoming_ready = [t for t in pg["transitions"] if t["to"] == "RELEASE_READY"]
    incoming_released = [t for t in pg["transitions"] if t["to"] == "RELEASED"]
    assert len(incoming_ready) == 1 and incoming_ready[0]["from"] == "APPROVAL_PENDING"
    assert len(incoming_released) == 1 and incoming_released[0]["from"] == "RELEASE_READY"
    assert not [
        t
        for t in pg["global_transitions"]
        if t["to"] in {"RELEASE_READY", "RELEASED", "APPROVAL_PENDING", "ARMED"}
    ]
    assert set(pg["required_release_interlocks"]) <= set(incoming_ready[0]["guard_ids"])


def test_second_release_path_and_shortcut_are_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    path = project / "02-architecture/state-machines/state_machines.json"
    doc = _load_json(path)
    pg = doc["placement_gate"]
    pg["transitions"].append(
        {
            "id": "PG-T99",
            "from": "ARMED",
            "to": "RELEASED",
            "trigger": "test_only_release",
            "guard_ids": ["single_cell_target_selected", "physical_arm_switch_armed"],
            "actions": ["Energise latch"],
        }
    )
    _save_json(path, doc)

    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "must have exactly one incoming transition" in completed.stderr


def test_missing_release_interlock_is_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    path = project / "02-architecture/state-machines/state_machines.json"
    doc = _load_json(path)
    pg = doc["placement_gate"]
    transition = next(t for t in pg["transitions"] if t["id"] == "PG-T06")
    transition["guard_ids"].remove("geofence_valid")
    _save_json(path, doc)

    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "missing interlocks" in completed.stderr
    assert "geofence_valid" in completed.stderr


def test_release_limits_and_arm_switch_global_are_enforced(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    path = project / "02-architecture/state-machines/state_machines.json"
    doc = _load_json(path)
    pg = doc["placement_gate"]
    pg["max_pulse_s"] = 2.5
    pg["global_transitions"] = [
        t for t in pg["global_transitions"] if t["trigger"] != "physical_arm_switch_safe"
    ]
    _save_json(path, doc)

    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "pulse/confirmation limits" in completed.stderr
    assert "physical_arm_switch_safe" in completed.stderr


def test_mission_machine_handoff_requires_armed_gate(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    path = project / "02-architecture/state-machines/state_machines.json"
    doc = _load_json(path)
    ma = doc["mission_authority"]
    transition = next(t for t in ma["transitions"] if t["id"] == "MT-15")
    transition["guard_ids"].remove("placement_gate_armed")
    _save_json(path, doc)

    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "PLACING handoff missing guards" in completed.stderr


def test_gait_requires_three_stance_legs_and_tripod_partition(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    path = project / "02-architecture/state-machines/state_machines.json"
    doc = _load_json(path)
    gait = doc["gait"]
    swing = next(s for s in gait["states"] if s["id"] == "GAIT_SWING_A")
    swing["stance_legs"] = 2
    swing["swing_legs"] = 4
    gait["tripod_groups"]["B"] = ["FR", "RR"]
    _save_json(path, doc)

    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "fewer than 3 stance legs" in completed.stderr
    assert "tripod groups must partition" in completed.stderr


def test_icd_latch_signal_cannot_have_alternate_actuator(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    path = project / "02-architecture/icd/icd_signals.csv"
    text = path.read_text(encoding="utf-8")
    assert "No other component, test mode, or interface can assert these lines." in text
    path.write_text(
        text.replace(
            "No other component, test mode, or interface can assert these lines.",
            "Test tools and service commands may also assert these lines.",
        ),
        encoding="utf-8",
    )

    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "LATCH_PULSE" in completed.stderr


def test_emc_compliance_claim_and_missing_method_are_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    path = project / "02-architecture/emc/emc_applicability_matrix.csv"
    rows = list(csv.DictReader(path.open(encoding="utf-8", newline="")))
    rows = [row for row in rows if row["method_id"] != "RS103"]
    rows[0]["status"] = "COMPLIANT"
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "methods mismatch" in completed.stderr
    assert "invalid/unproven EMC status" in completed.stderr


def test_budget_payload_energy_and_standby_limits_are_enforced(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    path = project / "02-architecture/budgets/preliminary_budgets.json"
    doc = _load_json(path)
    items = doc["mass_kg"]["items"]
    items["payload_markers_or_sensor_nodes"] = 0.20
    items["chassis_primary_7075_t6_and_fasteners"] = 0.43
    doc["energy"]["modes_w"]["high"]["motors_18_joints"] = 60.0
    doc["energy"]["standby"]["average_power_w"] = 0.20
    doc["energy"]["standby"]["energy_wh"] = 14.4
    doc["energy"]["standby"]["allocations_mw"]["radio_wake_and_listen_average"] = 140.0
    _save_json(path, doc)

    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "outside 20-30%" in completed.stderr
    assert "below 45 min" in completed.stderr
    assert "exceeds the 20% reserve" in completed.stderr


def test_component_traceability_requires_full_requirement_coverage(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    path = project / "02-architecture/traceability/component_traceability.csv"
    rows = list(csv.DictReader(path.open(encoding="utf-8", newline="")))
    for row in rows:
        if row["component_id"] == "CMP-LOG":
            row["allocated_saf"] = "—"
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "unallocated SAF IDs ['SAF-017']" in completed.stderr


def test_forbidden_identifier_in_p2_document_is_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    path = project / "02-architecture/software-architecture/software_architecture.md"
    text = path.read_text(encoding="utf-8")
    assert "single placement gate" in text.lower()
    path.write_text(
        text + "\nExample forbidden interface: `mine.release`.\n",
        encoding="utf-8",
    )

    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "forbidden backticked identifier 'mine.release'" in completed.stderr
