"""Cross-check GNU Octave/MATLAB-compatible P7 reference numbers against Python."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from mission_autonomy import (
    FAILSAFE_PRIORITY,
    AuthorityConfig,
    AuthorityManager,
    AutonomyInputs,
    FailsafeInputs,
    FailsafeManager,
    HmiConfig,
    HmiManager,
    MissionManager,
    OperatorCommand,
    P6StatusView,
    SensorResource,
    TaskItem,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
OCTAVE_JSON = PROJECT_ROOT / "12-results-and-evidence" / "p7" / "p7_octave_results.json"


def _cmd(kind: str, time_s: float, **overrides: object) -> OperatorCommand:
    values: dict[str, object] = {
        "command_id": f"OCT-{kind}-{time_s}",
        "kind": kind,
        "operator_id": "OP-OCT",
        "authenticated": True,
        "actions_count": 1,
        "elapsed_s": 0.5,
        "timestamp_s": time_s,
        "nonce": f"N-OCT-{kind}-{time_s}",
        "role": "OPERATOR",
    }
    values.update(overrides)
    return OperatorCommand(**values)  # type: ignore[arg-type]


def test_octave_matlab_reference_matches_python_p7_models() -> None:
    assert OCTAVE_JSON.exists(), "Run 07-mission-autonomy-and-failsafe/matlab/run_p7_octave.m"
    reference = json.loads(OCTAVE_JSON.read_text(encoding="utf-8"))

    failsafe = FailsafeManager()
    sample = failsafe.link_health(
        FailsafeInputs(
            time_s=0.0,
            datalink_age_s=1.5,
            datalink_packet_ok_rate=0.80,
            datalink_auth_ok_rate=0.90,
        )
    )
    lost = failsafe.link_health(
        FailsafeInputs(
            time_s=0.0,
            datalink_age_s=3.6,
            datalink_packet_ok_rate=0.20,
            datalink_auth_ok_rate=0.95,
        )
    )
    invalid = failsafe.link_health(FailsafeInputs(time_s=0.0, datalink_valid=False))
    assert reference["link_age_score_sample"] == pytest.approx(sample.age_score, abs=1e-12)
    assert reference["link_score_sample"] == pytest.approx(sample.score, abs=1e-12)
    assert bool(reference["link_ok_sample"]) is sample.link_ok
    assert reference["link_age_score_lost"] == pytest.approx(lost.age_score, abs=1e-12)
    assert reference["link_score_lost"] == pytest.approx(lost.score, abs=1e-12)
    assert bool(reference["link_ok_lost"]) is lost.link_ok
    assert reference["link_invalid_score"] == pytest.approx(invalid.score, abs=1e-12)
    assert bool(reference["link_invalid_ok"]) is invalid.link_ok
    assert bool(reference["failsafe_energy_outranks_datalink"]) is (
        FAILSAFE_PRIORITY["EMERGENCY_LAND"] < FAILSAFE_PRIORITY["RTB"]
    )

    arbitration = failsafe.update(
        FailsafeInputs(
            time_s=1.0,
            p6=P6StatusView(geofence_status="OUTSIDE", daa_alert="WARNING", daa_action="AVOID"),
            weather_ok=False,
            energy_margin_m=300.0,
        )
    )
    assert arbitration.action == reference["failsafe_selected_action"]
    assert arbitration.priority == reference["failsafe_selected_priority"]
    assert arbitration.trigger_source == reference["failsafe_selected_source"]
    assert len(arbitration.triggers) == reference["failsafe_active_trigger_count"]

    authority = AuthorityManager(
        AuthorityConfig(initial_mode="HITL", countdown_s=4.0, default_action="RTB")
    )
    authority.update(AutonomyInputs(time_s=0.0), link_ok=True)
    authority.update(
        AutonomyInputs(time_s=2.0),
        link_ok=True,
        command=_cmd("REQUEST_ACTION", 2.0, requested_action="RTB"),
    )
    before = authority.update(AutonomyInputs(time_s=5.5), link_ok=True)
    expired = authority.update(AutonomyInputs(time_s=6.0), link_ok=True)
    assert before.countdown_s == pytest.approx(reference["countdown_remaining_before_s"], abs=1e-12)
    assert (expired.state == "HITL_READY") is bool(reference["countdown_expired_at_deadline"])
    assert expired.executed_action == reference["countdown_default_action"]

    fallback_authority = AuthorityManager(
        AuthorityConfig(initial_mode="HITL", countdown_s=4.0, default_action="RTB")
    )
    fallback_authority.update(AutonomyInputs(time_s=0.0), link_ok=True)
    fallback_authority.update(
        AutonomyInputs(time_s=2.0),
        link_ok=True,
        command=_cmd("REQUEST_ACTION", 2.0, requested_action="RTB"),
    )
    fallback = fallback_authority.update(
        AutonomyInputs(time_s=6.0, recovery_site_available=False),
        link_ok=True,
    )
    assert bool(reference["countdown_default_site_invalid"]) is True
    assert "DEFAULT_ACTION_SITE_INVALID_FALLBACK_HOLD" in fallback.flags
    assert fallback.executed_action == reference["countdown_fallback_action"] == "HOLD"

    hmi = HmiManager(HmiConfig())
    latencies = [hmi.compute_latency_ms(count) for count in (0, 3, 8, 12)]
    assert latencies == pytest.approx(reference["hmi_latency_ms"], abs=1e-12)
    assert hmi.compute_latency_ms(2 + 8) == pytest.approx(reference["hmi_latency_with_critical_ms"])

    tasks = (
        TaskItem("TASK-2", 2, "CIVIL_SURVEY", "MISSION", ("CAMERA",)),
        TaskItem("TASK-3", 3, "CIVIL_IMAGERY", "MISSION", ("CAMERA",)),
        TaskItem("TASK-1", 1, "CIVIL_RELAY", "MISSION", ("CAMERA", "LIDAR")),
    )
    resources = (SensorResource("CAM-1", "CAMERA"), SensorResource("LID-1", "LIDAR"))
    mission = MissionManager(tasks, resources).update(
        1.0, requested_phase="MISSION", failsafe_active=False, failsafe_action="NONE"
    )
    sorted_priorities = [
        task.priority for task in sorted(tasks, key=lambda task: (task.priority, task.task_id))
    ]
    assert sorted_priorities == reference["mission_priority_sorted"]
    assert mission.active_task_id == "TASK-1"
    assert sorted_priorities[0] == reference["mission_active_task_rank"]
    assert tasks[2].task_id == "TASK-1"
    assert reference["mission_active_task_token"] == 3
    assert mission.allocation_valid is bool(reference["mission_allocation_valid"])
    assert reference["mission_priority_rank_88"] == FAILSAFE_PRIORITY["CONTAINMENT"] == 4
    assert reference["mission_priority_rank_66"] == FAILSAFE_PRIORITY["RTB"] == 6
    assert reference["mission_priority_rank_22"] == FAILSAFE_PRIORITY["EMERGENCY_LAND"] == 2

    warning = failsafe.update(
        FailsafeInputs(time_s=2.0, energy_remaining_fraction=0.25, energy_margin_m=300.0)
    )
    isinstance(warning, object)
    warning_early = any(t.source == "ENERGY" and t.action == "RTB" for t in warning.triggers)
    warning_critical = any(
        t.source == "ENERGY" and t.action == "EMERGENCY_LAND" for t in warning.triggers
    )
    assert bool(reference["energy_warning_early_return"]) is warning_early
    assert bool(reference["energy_warning_critical"]) is warning_critical

    critical = failsafe.update(
        FailsafeInputs(time_s=3.0, energy_remaining_fraction=0.08, energy_margin_m=-150.0)
    )
    critical_emergency = any(
        t.source == "ENERGY" and t.action == "EMERGENCY_LAND" for t in critical.triggers
    )
    critical_early = any(t.source == "ENERGY" and t.action == "RTB" for t in critical.triggers)
    assert bool(reference["energy_critical_emergency"]) is critical_emergency
    assert bool(reference["energy_critical_early_return"]) is critical_early
