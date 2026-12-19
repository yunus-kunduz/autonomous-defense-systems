"""Mission autonomy, operator station, communications and failsafe checks for P7."""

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
SCRIPT = PROJECT_ROOT / "11-configuration-and-toolchain" / "scripts" / "validate_mission.py"
P7 = Path("07-mission-comms-and-hmi")
DATA = P7 / "data"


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
        ignore=shutil.ignore_patterns(
            ".mypy_cache", ".pytest_cache", "__pycache__", ".ruff_cache", "build"
        ),
    )
    return project


def _load_json(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


def _save_json(path: Path, data: dict[str, Any]) -> None:
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _rewrite_csv(path: Path, rows: list[dict[str, str]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _refresh_param_hash(project: Path) -> None:
    params_path = project / DATA / "mission_parameters.json"
    results_path = project / DATA / "p7_analysis_results.json"
    results = _load_json(results_path)
    inputs = results["inputs"]
    assert isinstance(inputs, dict)
    inputs["parameters_sha256"] = hashlib.sha256(params_path.read_bytes()).hexdigest()
    _save_json(results_path, results)


def _results() -> dict[str, Any]:
    return _load_json(PROJECT_ROOT / DATA / "p7_analysis_results.json")


def test_mission_validation_passes() -> None:
    completed = _run_validator(PROJECT_ROOT)
    assert completed.returncode == 0, completed.stderr
    assert "Mission and communications validation passed." in completed.stdout


def test_route_planner_nominal_and_rejections() -> None:
    planner = _results()["planner"]
    nominal = planner["nominal_route"]
    assert nominal["route_length_m"] == 44.491
    assert nominal["energy_wh"] == 2.134863
    assert nominal["energy_budget_wh"] == 43.29
    assert len(nominal["site_ids"]) == 8
    assert nominal["site_ids"] == [f"S{i}" for i in range(1, 9)]
    assert nominal["geofence_ok"] is True and nominal["no_go_clear"] is True
    assert nominal["energy_feasible"] is True
    scenarios = planner["scenarios"]
    pl1 = scenarios["PL1_nominal_route_plan"]
    assert pl1["seed"] == 701
    assert pl1["result"] == "PLAN_VALID" and pl1["passes"] is True
    assert pl1["spacing"]["min_spacing_m"] == 2.828
    assert pl1["spacing"]["max_spacing_m"] == 6.083
    assert pl1["spacing"]["valid"] is True
    pl2 = scenarios["PL2_nogo_replan"]
    assert pl2["seed"] == 702
    assert pl2["raw_route_clear"] is False and pl2["raw_route_rejected"] is True
    assert pl2["replanned_found"] is True
    assert pl2["replanned_length_m"] == 23.0
    assert pl2["direct_distance_m"] == 16.401
    assert pl2["replanned_waypoints"] == [[2.0, 2.0], [2.0, 12.0], [15.0, 12.0]]
    assert pl2["replanned_no_go_clear"] is True
    assert pl2["replanned_inside_geofence"] is True
    assert pl2["result"] == "REPLANNED_AROUND_NO_GO" and pl2["passes"] is True
    pl3 = scenarios["PL3_geofence_reject"]
    assert pl3["seed"] == 703
    assert pl3["point_inside_geofence"] is False
    assert pl3["mission_started"] is False
    assert pl3["result"] == "REJECTED"
    assert pl3["reason_code"] == "GEOFENCE_VIOLATION"
    assert pl3["passes"] is True
    pl4 = scenarios["PL4_site_spacing_reject"]
    assert pl4["seed"] == 704
    assert pl4["min_spacing_m"] == 0.583
    assert pl4["spacing_valid"] is False
    assert pl4["mission_started"] is False
    assert pl4["result"] == "REJECTED"
    assert pl4["reason_code"] == "SPACING_VIOLATION"
    assert pl4["passes"] is True


def test_energy_replan_and_infeasible_deny() -> None:
    planner = _results()["planner"]
    scenarios = planner["scenarios"]
    pl5 = scenarios["PL5_low_energy_skip_replan"]
    assert pl5["seed"] == 705
    assert pl5["energy_budget_wh"] == 1.6
    assert pl5["planned_sites"] == ["S1", "S2", "S3", "S4", "S5"]
    assert pl5["planned_site_count"] == 5
    assert pl5["skipped_sites"] == ["S6", "S7", "S8"]
    assert pl5["skipped_count"] == 3
    assert pl5["route_length_m"] == 32.148
    assert pl5["energy_wh"] == 1.464536
    assert pl5["energy_feasible"] is True and pl5["returns_home"] is True
    assert pl5["result"] == "REPLANNED_SKIP_INFEASIBLE_SITES"
    assert pl5["passes"] is True
    pl6 = scenarios["PL6_energy_infeasible_deny"]
    assert pl6["seed"] == 706
    assert pl6["energy_budget_wh"] == 0.05
    assert pl6["feasible_site_count"] == 0
    assert pl6["mission_started"] is False
    assert pl6["result"] == "REJECTED"
    assert pl6["reason_code"] == "ENERGY_INFEASIBLE"
    assert pl6["passes"] is True
    summary = planner["summary"]
    assert summary["all_pass"] is True
    assert summary["nominal_route_length_m"] == 44.491
    assert summary["nominal_energy_wh"] == 2.134863
    assert summary["replan_skipped_count"] == 3
    rows = _read_csv(PROJECT_ROOT / DATA / "planner_route.csv")
    assert len(rows) == 10
    assert all(row["inside_geofence"] == "True" for row in rows)
    assert all(row["no_go_clear"] == "True" for row in rows)
    assert rows[-1]["waypoint_id"] == "HOME"
    assert rows[-1]["cumulative_m"] == "44.491"


def test_hitl_approval_and_countdown() -> None:
    authority = _results()["authority"]
    scenarios = authority["scenarios"]
    au1 = scenarios["AU1_hitl_two_step_approval"]
    assert au1["seed"] == 711
    assert au1["steps"] == 2
    assert au1["elapsed_s"] == 12.0
    assert au1["authorized"] is True
    assert au1["result"] == "AUTHORIZED"
    assert au1["reason_code"] == "APPROVAL_VALID"
    assert au1["countdown_remaining_s"] == 18.0
    assert au1["authority_scope"] == "SINGLE_SITE_GATE_HANDOFF_ONLY"
    assert au1["passes"] is True
    au2 = scenarios["AU2_hitl_countdown_expiry"]
    assert au2["seed"] == 712
    assert au2["elapsed_s"] == 30.1
    assert au2["countdown_s"] == 30.0
    assert au2["authorized"] is False
    assert au2["result"] == "DENIED"
    assert au2["reason_code"] == "APPROVAL_EXPIRED"
    assert au2["passes"] is True
    au3 = scenarios["AU3_invalid_approval_sequence"]
    assert au3["seed"] == 713
    assert au3["rejected_subcases"] == 4 and au3["total_subcases"] == 4
    assert len(au3["subcases"]) == 4
    assert all(sub["authorized"] is False for sub in au3["subcases"])
    assert all(sub["result"] == "DENIED" for sub in au3["subcases"])
    assert au3["passes"] is True
    assert authority["summary"]["hitl_approval_steps"] == 2
    assert authority["summary"]["approval_countdown_s"] == 30.0
    assert authority["summary"]["expiry_action"] == "DENY"


def test_hotl_allowlist_and_transfer_fail_closed() -> None:
    authority = _results()["authority"]
    scenarios = authority["scenarios"]
    au4 = scenarios["AU4_hotl_allowlist_gate"]
    assert au4["seed"] == 714
    assert au4["allowlist"] == ["S2", "S3", "S4", "S5"]
    assert len(au4["required_conditions"]) == 4
    assert au4["authorized_count"] == 1 and au4["denied_count"] == 5
    assert len(au4["subcases"]) == 6
    assert au4["all_conditions_authorized"] is True
    assert au4["all_negatives_denied"] is True
    assert au4["passes"] is True
    au5 = scenarios["AU5_authority_transfer_reclaim"]
    assert au5["seed"] == 715
    assert au5["transfer_hitl_to_hotl"]["accepted"] is True
    assert au5["transfer_hitl_to_hotl"]["delay_s"] == 2.0
    assert au5["transfer_hitl_to_hotl"]["result"] == "TRANSFER_CONFIRMED"
    assert au5["reclaim_hotl_to_hitl"]["accepted"] is True
    assert au5["reclaim_hotl_to_hitl"]["delay_s"] == 1.5
    assert au5["reclaim_hotl_to_hitl"]["result"] == "TRANSFER_CONFIRMED"
    assert au5["final_mode"] == "HITL"
    assert au5["passes"] is True
    au6 = scenarios["AU6_invalid_authority_transfer"]
    assert au6["seed"] == 716
    assert au6["safe_stop_count"] == 4 and au6["total_subcases"] == 4
    assert au6["fail_closed_to_safe_stop"] is True
    assert len(au6["subcases"]) == 4
    assert all(sub["accepted"] is False for sub in au6["subcases"])
    assert all(sub["result"] == "SAFE_STOP" for sub in au6["subcases"])
    assert au6["passes"] is True
    assert authority["summary"]["release_authority"] == "NONE_ADVISORY_ONLY_TO_P5_PLACEMENT_GATE"
    assert _results()["summary"]["release_authority"] == ("NONE_ADVISORY_ONLY_TO_P5_PLACEMENT_GATE")
    assert _results()["summary"]["invalid_transfer_safe_stop_count"] == 4


def test_hmi_benchmarks_and_display() -> None:
    hmi = _results()["hmi"]
    scenarios = hmi["scenarios"]
    hmi1 = scenarios["HMI1_two_step_approval_benchmark"]
    assert hmi1["seed"] == 721
    assert hmi1["actions"] == 2 <= hmi1["action_limit"]
    assert hmi1["time_s"] == 2.55 <= hmi1["time_limit_s"] == 5.0
    assert hmi1["result"] == "PASS" and hmi1["passes"] is True
    hmi2 = scenarios["HMI2_hold_rth_estop_benchmark"]
    assert hmi2["seed"] == 722
    actions = {row["action"]: row for row in hmi2["actions"]}
    assert actions["HOLD"]["actions"] == 1
    assert actions["HOLD"]["time_s"] == 1.05
    assert actions["RTH"]["actions"] == 2
    assert actions["RTH"]["time_s"] == 1.75
    assert actions["ESTOP"]["actions"] == 1
    assert actions["ESTOP"]["time_s"] == 0.85
    assert all(row["within_limits"] is True for row in hmi2["actions"])
    assert hmi2["passes"] is True
    hmi3 = scenarios["HMI3_display_alerts_staleness"]
    assert hmi3["seed"] == 723
    assert len(hmi3["required_fields"]) == 9
    assert hmi3["displayed_fields"] == hmi3["required_fields"]
    assert hmi3["fields_complete"] is True
    assert hmi3["prioritised_alerts"] == hmi3["expected_order"]
    assert hmi3["prioritised_alerts"] == [
        "safety_critical",
        "payload",
        "power",
        "link",
        "info",
    ]
    assert hmi3["stale_display"] == {
        "age_ms": 2500.0,
        "stale": True,
        "data_valid": False,
        "approval_enabled": False,
    }
    assert hmi3["fresh_display"] == {
        "age_ms": 500.0,
        "stale": False,
        "data_valid": True,
        "approval_enabled": True,
    }
    assert hmi3["passes"] is True
    rows = _read_csv(PROJECT_ROOT / DATA / "hmi_benchmarks.csv")
    assert len(rows) == 4
    assert all(row["passes"] == "True" for row in rows)
    by_name = {row["benchmark"]: row for row in rows}
    assert by_name["two_step_approval"]["actions"] == "2"
    assert by_name["two_step_approval"]["time_s"] == "2.55"
    assert by_name["hold"]["time_s"] == "1.05"
    assert by_name["rth"]["actions"] == "2"
    assert by_name["rth"]["time_s"] == "1.75"
    assert by_name["estop"]["actions"] == "1"
    assert by_name["estop"]["time_s"] == "0.85"
    summary = hmi["summary"]
    assert summary["all_pass"] is True
    assert summary["approval_actions"] == 2
    assert summary["approval_time_s"] == 2.55
    assert summary["hold_time_s"] == 1.05
    assert summary["rth_time_s"] == 1.75
    assert summary["estop_time_s"] == 0.85
    assert summary["display_field_count"] == 9


def test_reference_aead_tamper_rejection() -> None:
    results = _results()
    comms = results["comms"]
    lk1 = comms["scenarios"]["LK1_aead_frame_integrity"]
    assert lk1["seed"] == 731
    assert lk1["reference_aead"] == "REFERENCE_AEAD_STANDIN_NOT_AES_GCM"
    assert lk1["aes_gcm_validation"] is False
    assert lk1["key_bytes"] == 32
    assert lk1["nonce_bytes"] == 12
    assert lk1["tag_bytes"] == 16
    assert lk1["roundtrip_ok"] is True
    assert lk1["ciphertext_differs_from_plaintext"] is True
    assert lk1["tampered_rejected"] == 5
    assert lk1["tamper_case_count"] == 5
    expected = {
        "tampered_tag": "AUTH_FAILED",
        "tampered_ciphertext": "AUTH_FAILED",
        "wrong_device_key": "AUTH_FAILED",
        "corrupt_crc": "CRC_MISMATCH",
        "tampered_header_aad": "AUTH_FAILED",
    }
    cases = {case["case"]: case for case in lk1["tamper_cases"]}
    assert set(cases) == set(expected)
    for name, reason in expected.items():
        assert cases[name]["verified"] is False
        assert cases[name]["reason_code"] == reason
        assert cases[name]["expected_reason"] == reason
        assert cases[name]["passes"] is True
    assert lk1["passes"] is True
    assert results["summary"]["reference_aead"] == "REFERENCE_AEAD_STANDIN_NOT_AES_GCM"
    assert results["summary"]["aes_gcm_validation"] is False


def test_replay_stale_unauthorized_rejection() -> None:
    comms = _results()["comms"]
    lk2 = comms["scenarios"]["LK2_replay_stale_unauthorized_reject"]
    assert lk2["seed"] == 732
    assert lk2["valid_commands_sent"] == 10
    assert lk2["valid_commands_accepted"] == 10
    assert lk2["attack_cases"] == 8 and lk2["rejected_count"] == 8
    assert lk2["replay_window"] == 64
    assert lk2["command_timeout_ms"] == 1000.0
    assert lk2["max_clock_skew_ms"] == 100.0
    expected = {
        "replayed_sequence": "REPLAY_DETECTED",
        "duplicate_frame": "DUPLICATE_FRAME",
        "stale_timestamp": "STALE_COMMAND",
        "future_timestamp": "FUTURE_TIMESTAMP",
        "unauthorized_command": "UNAUTHORIZED_COMMAND",
        "session_mismatch": "SESSION_MISMATCH",
        "bad_tag": "AUTH_FAILED",
        "corrupt_crc": "CRC_MISMATCH",
    }
    cases = {case["case"]: case for case in lk2["rejection_cases"]}
    assert set(cases) == set(expected)
    for name, reason in expected.items():
        assert cases[name]["expected_reason"] == reason
        assert cases[name]["rejected"] is True
    assert lk2["passes"] is True
    rows = _read_csv(PROJECT_ROOT / DATA / "link_events.csv")
    lk2_rows = [row for row in rows if row["scenario"] == "LK2_replay_stale_unauthorized_reject"]
    assert len(lk2_rows) == 18
    accepted = [row for row in lk2_rows if row["event"] == "valid_command"]
    rejected = [row for row in lk2_rows if row["result"] == "REJECTED"]
    assert len(accepted) == 10
    assert all(row["result"] == "ACCEPTED" and row["reason_code"] == "ACCEPTED" for row in accepted)
    assert len(rejected) == 8
    assert {row["event"]: row["reason_code"] for row in rejected} == expected
    assert all(row["passes"] == "True" for row in lk2_rows)


def test_key_lifecycle_and_link_budget() -> None:
    comms = _results()["comms"]
    lk3 = comms["scenarios"]["LK3_key_rotation_revocation_zeroization"]
    assert lk3["seed"] == 733
    assert lk3["key_rotation_frames"] == 50
    assert lk3["epoch1_frames_verified"] == 50
    assert lk3["epoch2_frames_verified"] == 1
    assert lk3["old_epoch_rejected"] is True
    assert lk3["old_epoch_reason"] == "KEY_EPOCH_STALE"
    assert lk3["revoked_device_rejected"] is True
    assert lk3["revoked_reason"] == "KEY_REVOKED"
    assert lk3["zeroized_key_rejected"] is True
    assert lk3["zeroized_reason"] == "KEY_ZEROIZED_OR_INVALID"
    assert lk3["passes"] is True
    lk4 = comms["scenarios"]["LK4_link_health_hopping_duty_latency"]
    assert lk4["seed"] == 734
    assert lk4["frames"] == 200
    assert lk4["delivered_frames"] == 200 and lk4["lost_frames"] == 0
    assert lk4["mean_latency_ms"] == 179.52 <= lk4["max_command_latency_ms"] == 500.0
    assert lk4["telemetry_period_ms"] == 500.0 <= lk4["max_telemetry_period_ms"] == 500.0
    assert lk4["mean_rssi_dbm"] == -77.99
    assert lk4["health_score"] == 0.8437 >= lk4["min_health_score"] == 0.7
    assert lk4["channel_count"] == 16
    assert lk4["distinct_channels_used"] == 16
    assert lk4["consecutive_hop_distinct"] is True
    assert lk4["channels_in_range"] is True
    assert lk4["duty_cycle_percent"] == 2.048 <= lk4["max_duty_cycle_percent"] == 5.0
    assert lk4["nominal_eirp_dbm"] == 18.0 <= lk4["max_eirp_dbm"] == 20.0
    assert lk4["passes"] is True
    summary = comms["summary"]
    assert summary["all_pass"] is True
    assert summary["scenario_count"] == 4
    assert summary["valid_commands_accepted"] == 10
    assert summary["attack_cases_rejected"] == 8
    assert summary["link_health_score"] == 0.8437
    assert summary["duty_cycle_percent"] == 2.048
    assert summary["eirp_dbm"] == 18.0
    assert summary["mean_latency_ms"] == 179.52
    assert summary["telemetry_period_ms"] == 500.0
    rows = _read_csv(PROJECT_ROOT / DATA / "link_events.csv")
    assert len(rows) == 33
    lk3_rows = {
        row["event"]: row
        for row in rows
        if row["scenario"] == "LK3_key_rotation_revocation_zeroization"
    }
    assert lk3_rows["epoch1_frames_verified"]["result"] == "ACCEPTED"
    assert lk3_rows["old_epoch_frame_after_rotation"]["reason_code"] == "KEY_EPOCH_STALE"
    assert lk3_rows["revoked_device_frame_rejected"]["reason_code"] == "KEY_REVOKED"
    assert lk3_rows["zeroized_key_use_rejected"]["reason_code"] == "KEY_ZEROIZED_OR_INVALID"


def test_failsafe_rth_and_beacon() -> None:
    failsafe = _results()["failsafe"]
    scenarios = failsafe["scenarios"]
    fs1 = scenarios["FS1_link_loss_rth"]
    assert fs1["seed"] == 741
    assert fs1["trigger"] == "LINK_LOSS" and fs1["site"] == "S4"
    assert fs1["distance_home_m"] == 12.369
    assert fs1["rth_energy_wh"] == 0.371117
    assert fs1["reserve_floor_wh"] == 13.32
    assert fs1["required_energy_wh"] == 13.691117
    assert fs1["rth_feasible"] is True
    assert fs1["action"] == "RETURNING" and fs1["result"] == "RETURNING"
    assert fs1["timeout_s"] == 10.0
    assert fs1["beacon"] is False
    fs2 = scenarios["FS2_link_loss_no_rth"]
    assert fs2["seed"] == 742
    assert fs2["remaining_energy_wh"] == 13.5
    assert fs2["required_energy_wh"] == 13.691117
    assert fs2["rth_feasible"] is False
    assert fs2["action"] == "SAFE_STOP_AND_BEACON"
    assert fs2["timeout_s"] == 10.0 and fs2["beacon"] is True
    fs3 = scenarios["FS3_low_energy_rth"]
    assert fs3["seed"] == 743
    assert fs3["trigger"] == "LOW_ENERGY" and fs3["site"] == "S6"
    assert fs3["required_energy_wh"] == 13.812086
    assert fs3["rth_feasible"] is True
    assert fs3["action"] == "RETURNING" and fs3["timeout_s"] == 0.0
    assert fs3["beacon"] is False
    fs4 = scenarios["FS4_low_energy_no_rth"]
    assert fs4["seed"] == 744
    assert fs4["required_energy_wh"] == 13.812086
    assert fs4["rth_feasible"] is False
    assert fs4["action"] == "SAFE_STOP_AND_BEACON" and fs4["beacon"] is True
    fs5 = scenarios["FS5_localization_loss"]
    assert fs5["seed"] == 745
    assert fs5["localization_valid"] is False
    assert fs5["rth_feasible"] is False
    assert fs5["action"] == "SAFE_STOP_AND_BEACON" and fs5["beacon"] is True
    fs6 = scenarios["FS6_critical_fault"]
    assert fs6["seed"] == 746
    assert fs6["critical_fault"] is True and fs6["rth_feasible"] is False
    assert fs6["action"] == "SAFE_STOP_AND_BEACON" and fs6["beacon"] is True
    for case in scenarios.values():
        assert case["placement_inhibited"] is True
        assert case["locks_closed"] is True
        assert case["no_auto_arm_on_relink"] is True
        assert case["release_command_issued"] is False
        assert case["passes"] is True
    summary = failsafe["summary"]
    assert summary["all_pass"] is True
    assert summary["scenario_count"] == 6
    assert summary["returning_count"] == 2
    assert summary["safe_stop_beacon_count"] == 4
    assert summary["placement_inhibited_all"] is True
    assert summary["locks_closed_all"] is True
    assert summary["release_commands_issued"] == 0
    assert summary["link_loss_timeout_s"] == 10.0
    rows = _read_csv(PROJECT_ROOT / DATA / "failsafe_cases.csv")
    assert len(rows) == 6
    by_id = {row["scenario"]: row for row in rows}
    assert by_id["FS1_link_loss_rth"]["action"] == "RETURNING"
    assert by_id["FS3_low_energy_rth"]["action"] == "RETURNING"
    for case_id in (
        "FS2_link_loss_no_rth",
        "FS4_low_energy_no_rth",
        "FS5_localization_loss",
        "FS6_critical_fault",
    ):
        assert by_id[case_id]["action"] == "SAFE_STOP_AND_BEACON"
        assert by_id[case_id]["beacon"] == "True"
    assert all(row["placement_inhibited"] == "True" for row in rows)
    assert all(row["locks_closed"] == "True" for row in rows)
    assert all(row["passes"] == "True" for row in rows)


def test_scenario_matrix_traceability_and_plots() -> None:
    results = _results()
    matrix = _read_csv(PROJECT_ROOT / DATA / "p7_scenario_matrix.csv")
    assert len(matrix) == 25
    assert len(results["scenario_matrix"]) == 25
    assert all(row["passes"] == "True" for row in matrix)
    assert all(row["phase"] == "P7" for row in matrix)
    assert all((PROJECT_ROOT / P7 / row["evidence"]).is_file() for row in matrix)
    assert results["summary"]["overall"] == "PASS_HOST_REFERENCE"
    assert results["summary"]["scenario_count"] == 25
    assert results["summary"]["scenarios_passed"] == 25
    assert results["summary"]["scenarios_failed"] == 0
    assert results["summary"]["bench_or_field_evidence"] == "NONE"
    assert results["summary"]["single_placement_gate_remains_only_release_path"] is True
    assert all(flag is True for flag in results["safety_flags"].values())
    assert len(results["safety_flags"]) == 11
    trace = _read_csv(PROJECT_ROOT / DATA / "p7_traceability.csv")
    assert len(trace) == 14
    assert len(results["traceability"]) == 14
    assert all(row["status"] == "HOST_REFERENCE_ONLY" for row in trace)
    assert all((PROJECT_ROOT / P7 / row["path"]).is_file() for row in trace)
    for name in ("route_geofence.svg", "hmi_action_times.svg", "link_health_failsafe.svg"):
        text = (PROJECT_ROOT / P7 / "plots" / name).read_text(encoding="utf-8")
        assert "<svg" in text
        assert "host simulation" in text.lower() or "host reference" in text.lower()


def test_analysis_is_deterministic(tmp_path: Path) -> None:
    project = tmp_path / "project"
    shutil.copytree(
        PROJECT_ROOT / P7,
        project / P7,
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    completed = subprocess.run(
        [sys.executable, str(project / P7 / "analysis" / "run_p7_analysis.py")],
        cwd=project / P7,
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr
    for folder in (DATA, P7 / "plots"):
        for committed in sorted((PROJECT_ROOT / folder).iterdir()):
            if not committed.is_file():
                continue
            regenerated = project / folder / committed.name
            assert regenerated.is_file(), committed.name
            assert regenerated.read_bytes() == committed.read_bytes(), committed.name


def test_forged_failsafe_decision_is_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    results_path = project / DATA / "p7_analysis_results.json"
    results = _load_json(results_path)
    results["failsafe"]["scenarios"]["FS2_link_loss_no_rth"]["action"] = "RETURNING"
    _save_json(results_path, results)
    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "failsafe FS2_link_loss_no_rth: action mismatch" in completed.stderr
    assert "deterministic regeneration mismatch" in completed.stderr


def test_tampered_authority_csv_is_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    path = project / DATA / "authority_events.csv"
    rows = _read_csv(path)
    for row in rows:
        if row["scenario"] == "AU2_hitl_countdown_expiry" and row["result"] == "DENIED":
            row["reason_code"] = "APPROVAL_VALID"
    _rewrite_csv(path, rows)
    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "authority_events.csv: AU2 expiry denial row invalid" in completed.stderr
    assert "deterministic regeneration mismatch" in completed.stderr


def test_parameter_tamper_is_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    params_path = project / DATA / "mission_parameters.json"
    params = _load_json(params_path)
    params["authority"]["approval_countdown_s"] = 20.0
    _save_json(params_path, params)
    _refresh_param_hash(project)
    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "approval_countdown_s must be 30.0" in completed.stderr
    assert "deterministic regeneration mismatch" in completed.stderr


def test_forbidden_identifier_in_doc_is_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    readme = project / P7 / "README.md"
    readme.write_text(
        readme.read_text(encoding="utf-8") + "\nBacktick probe: `covert_placement`.\n",
        encoding="utf-8",
    )
    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "forbidden identifier token" in completed.stderr


def test_missing_required_phrase_is_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    readme = project / P7 / "README.md"
    text = readme.read_text(encoding="utf-8")
    assert "no bench" in text.lower()
    readme.write_text(text.replace("no bench", "no physical"), encoding="utf-8")
    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "missing required phrase 'no bench'" in completed.stderr


def test_safety_flag_and_traceability_tamper_are_rejected(tmp_path: Path) -> None:
    project = _copy_project(tmp_path)
    params_path = project / DATA / "mission_parameters.json"
    params = _load_json(params_path)
    params["safety"]["no_direct_release_authority"] = False
    _save_json(params_path, params)
    _refresh_param_hash(project)
    completed = _run_validator(project)
    assert completed.returncode == 1
    assert "safety flag no_direct_release_authority must be true" in completed.stderr

    project2 = _copy_project(tmp_path / "second")
    results_path = project2 / DATA / "p7_analysis_results.json"
    results = _load_json(results_path)
    results["summary"]["release_authority"] = "DIRECT_RELEASE"
    _save_json(results_path, results)
    completed2 = _run_validator(project2)
    assert completed2.returncode == 1
    assert "summary.release_authority mismatch" in completed2.stderr

    project3 = _copy_project(tmp_path / "third")
    trace_path = project3 / DATA / "p7_traceability.csv"
    rows = _read_csv(trace_path)
    rows[0]["safety_requirements"] = "SAF-999"
    _rewrite_csv(trace_path, rows)
    completed3 = _run_validator(project3)
    assert completed3.returncode == 1
    assert "unknown requirement ID SAF-999" in completed3.stderr
