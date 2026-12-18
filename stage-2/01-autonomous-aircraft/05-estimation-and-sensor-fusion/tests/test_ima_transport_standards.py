"""P5 ARINC 653 profile, FACE/DO-178C register, MAVLink and ROS 2 adapter tests."""

from __future__ import annotations

import csv
import json
import re
import xml.etree.ElementTree as ET
from dataclasses import replace
from pathlib import Path

import pytest
from sensor_health import DropZoneCueResult, HealthReport, PayloadStatus

from estimation_fusion import (
    ROS2_TOPICS,
    decode_frame,
    encode_cargo_status_frame,
    encode_dropzone_frame,
    encode_health_frame,
    encode_nav_state_frame,
    inhibit_bitmask,
    load_schedule,
    mavlink_dialect,
    nav_flags,
    ros2_cargo_status_message,
    ros2_dropzone_status_message,
    ros2_health_status_message,
    ros2_nav_state_message,
    run_scenario,
    scenario_by_name,
    schedule_as_dict,
    simulate_schedule,
    to_json_line,
    validate_schedule,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
STANDARDS = PROJECT_ROOT / "02-architecture" / "standards"
P5_OUT = PROJECT_ROOT / "12-results-and-evidence" / "p5"


def _report(
    overall: str = "NOMINAL",
    invalid_sensors: tuple[str, ...] = (),
    sensor_faults: dict[str, tuple[str, ...]] | None = None,
    degraded_modes: tuple[str, ...] = (),
) -> HealthReport:
    faults = {} if sensor_faults is None else sensor_faults
    return HealthReport(
        overall=overall,
        sensor_faults=faults,
        actuator_faults=(),
        structural_faults=(),
        payload_faults=(),
        active_faults=tuple(f"{key}:{value}" for key, values in faults.items() for value in values),
        new_faults=(),
        cleared_faults=(),
        invalid_sensors=invalid_sensors,
        degraded_modes=degraded_modes,
    )


def _dropzone(
    friendly: bool = True,
    reasons: tuple[str, ...] = (),
    operator_confirmed: bool = True,
) -> DropZoneCueResult:
    return DropZoneCueResult(
        site_ok=True,
        rtk_ok=True,
        marker_ok=True,
        occupancy_clear=True,
        operator_confirmed=operator_confirmed,
        site_id="DZ-01",
        rtk_distance_m=0.4,
        rtk_status="RTK_FIXED",
        marker_id="FID-1",
        marker_quality=0.93,
        occupancy="CLEAR",
        occupancy_quality=0.9,
        friendly_confidence=0.95 if friendly else 0.2,
        friendly=friendly,
        reasons=reasons,
    )


def _payload() -> PayloadStatus:
    return PayloadStatus(
        valid=True,
        payload_quality=0.92,
        cargo_mass_kg=12.5,
        cargo_cg_offset_m=0.05,
        lock_state="LOCKED",
        lock_valid=True,
        actuator_feedback="LOCKED",
        safe_arm_state="SAFE_LOCKED",
        warnings=(),
        release_inhibit_flags=("safe_arm_not_armed",),
        critical_faults=(),
        degraded_faults=(),
    )


def test_ima_schedule_load_and_profile_invariants() -> None:
    schedule = load_schedule()
    assert schedule.profile_name == "hybrid-vtol-ima-p5"
    assert schedule.module_name == "FCC_IMA"
    assert schedule.major_frame_ms == 100.0
    assert len(schedule.partitions) == 6
    assert len(schedule.windows) == 30
    assert len(schedule.sampling_ports) == 5
    assert len(schedule.queuing_ports) == 2
    assert sum(window.duration_ms for window in schedule.windows) == pytest.approx(100.0)
    assert sum(spec.budget_ms for spec in schedule.partitions) == pytest.approx(100.0)
    for spec in schedule.partitions:
        owned = [window for window in schedule.windows if window.partition == spec.name]
        assert len(owned) == 5
        assert sum(window.duration_ms for window in owned) <= spec.budget_ms
    names = {spec.name for spec in schedule.partitions}
    for port in schedule.sampling_ports:
        assert port.source in names
        assert set(port.destinations) <= names
        assert port.max_age_ms >= port.refresh_period_ms
    for qport in schedule.queuing_ports:
        assert qport.source in names and qport.destination in names
    info = schedule_as_dict(schedule)
    assert info["window_count"] == 30
    assert isinstance(info["partitions"], list)
    validate_schedule(schedule)


def test_ima_validation_rejects_gap_overlap_budget_and_bad_ports() -> None:
    schedule = load_schedule()
    first = schedule.windows[0]
    gap = replace(
        schedule,
        windows=(replace(first, offset_ms=first.offset_ms + 1.0),) + schedule.windows[1:],
    )
    with pytest.raises(ValueError):
        validate_schedule(gap)
    overlap = replace(
        schedule,
        windows=(replace(first, duration_ms=first.duration_ms + 1.0),) + schedule.windows[1:],
    )
    with pytest.raises(ValueError):
        validate_schedule(overlap)
    short_windows = replace(schedule, windows=schedule.windows[:-1])
    with pytest.raises(ValueError):
        validate_schedule(short_windows)
    bad_budget = replace(
        schedule,
        partitions=(replace(schedule.partitions[0], budget_ms=1.0),) + schedule.partitions[1:],
    )
    with pytest.raises(ValueError):
        validate_schedule(bad_budget)
    bad_window = replace(
        schedule,
        windows=(replace(first, partition="P_UNKNOWN"),) + schedule.windows[1:],
    )
    with pytest.raises(ValueError):
        validate_schedule(bad_window)
    bad_period = replace(
        schedule,
        partitions=(replace(schedule.partitions[0], period_ms=30.0),) + schedule.partitions[1:],
    )
    with pytest.raises(ValueError):
        validate_schedule(bad_period)
    bad_port = replace(
        schedule,
        sampling_ports=(replace(schedule.sampling_ports[0], destinations=("P_UNKNOWN",)),)
        + schedule.sampling_ports[1:],
    )
    with pytest.raises(ValueError):
        validate_schedule(bad_port)
    bad_qport = replace(
        schedule,
        queuing_ports=(replace(schedule.queuing_ports[0], max_messages=0),)
        + schedule.queuing_ports[1:],
    )
    with pytest.raises(ValueError):
        validate_schedule(bad_qport)


def test_ima_schedule_simulation_nominal_and_overrun_monitoring() -> None:
    schedule = load_schedule()
    nominal = simulate_schedule(schedule, duration_ms=1000.0)
    assert nominal.major_frames == 10
    assert nominal.window_dispatches == 300
    assert nominal.deadline_misses == 0
    assert nominal.budget_violations == 0
    assert nominal.max_overrun_ms == 0.0
    assert nominal.events == ()
    assert nominal.dispatches[0].partition == "P_SENSOR"
    assert nominal.dispatches[0].start_ms == 0.0
    overrun = simulate_schedule(
        schedule, duration_ms=1000.0, execution_ms_by_partition={"P_NAV": 5.0}
    )
    assert overrun.deadline_misses == 50
    assert overrun.budget_violations == 10
    assert overrun.max_overrun_ms == pytest.approx(1.0)
    assert any(event.startswith("DEADLINE_MISS") for event in overrun.events)
    assert any(event.startswith("BUDGET_VIOLATION") for event in overrun.events)
    with pytest.raises(ValueError):
        simulate_schedule(schedule, duration_ms=0.0)
    with pytest.raises(ValueError):
        simulate_schedule(schedule, execution_ms_by_partition={"P_UNKNOWN": 1.0})
    with pytest.raises(ValueError):
        simulate_schedule(schedule, execution_ms_by_partition={"P_NAV": -1.0})


def test_face_component_register_is_traceable_and_boundary_safe() -> None:
    register = json.loads((STANDARDS / "face" / "face_component_register.json").read_text())
    assert register["conformity_claim"] is False
    schedule = load_schedule()
    partition_names = {spec.name for spec in schedule.partitions}
    uops = register["uops"]
    ids = [item["id"] for item in uops]
    assert len(ids) == len(set(ids)) == 16
    assert "UoP-EST-NAV" in ids
    assert "UoP-FLIGHT-MGR" in ids
    assert "UoP-AUTONOMY" in ids
    assert "UoP-CONFIG" in ids
    assert "UoP-IMA-SCHED" in ids
    assert "UoP-HSS" in ids
    assert "UoP-IO-ACT" in ids
    assert "UoP-SECURITY" in ids
    assert "UoP-HEALTH" in ids
    assert "UoP-CARGO" in ids
    all_requirements = ""
    for relative in (
        "01-requirements/system-requirements/system_requirements.md",
        "01-requirements/software-requirements/software_requirements.md",
        "01-requirements/safety-requirements/safety_requirements.md",
    ):
        all_requirements += (PROJECT_ROOT / relative).read_text()
    known_requirements = set(re.findall(r"\b(?:SWR|SYS|SAF)(?:-[A-Z]+)?-\d+\b", all_requirements))
    for uop in uops:
        assert uop["partition"] in partition_names
        assert uop["profile"] in register["profiles"]
        for requirement in uop["requirements"]:
            assert requirement in known_requirements, (
                f"Unknown requirement {requirement} in {uop['id']}"
            )
    assert register["external_transports"]["mavlink"]["contains_release_command"] is False
    assert register["external_transports"]["ros2"]["contains_release_command"] is False
    assert register["notes"]
    assert all(
        "no weapon" in note.lower() for note in register["notes"] if "weapon" in note.lower()
    )


def test_do178c_evidence_matrix_has_expected_rows_and_honest_status() -> None:
    matrix_path = STANDARDS / "do178c" / "verification_evidence_matrix.csv"
    with matrix_path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) >= 10
    ids = [row["objective_id"] for row in rows]
    assert len(ids) == len(set(ids))
    assert "DO178C-VER-03" in ids
    assert "DO178C-COV-01" in ids
    assert "DO178C-COV-02" in ids
    for row in rows:
        assert row["do178c_activity"]
        assert row["requirement_ids"]
        assert row["verification_method"]
        assert row["status"]
        assert row["limitations"]
    by_id = {row["objective_id"]: row for row in rows}
    assert by_id["DO178C-VER-03"]["status"] == "Executed (P5 reference)"
    assert "p5_results.md" in by_id["DO178C-VER-03"]["evidence_path"]
    assert by_id["DO178C-COV-01"]["status"] == "Executed (P8 host gcov reference)"
    assert "p8_coverage.md" in by_id["DO178C-COV-01"]["evidence_path"]
    assert by_id["DO178C-COV-02"]["status"].startswith(("Planned", "Not executed"))
    assert "Not executed" in by_id["DO178C-COV-02"]["evidence_path"]
    assert by_id["DO178C-SEC-01"]["status"].startswith("Executed (P8 host reference")
    assert "p8_results.md" in by_id["DO178C-SEC-01"]["evidence_path"]
    assert by_id["DO178C-VER-12"]["status"] == "Executed (P8 host reference)"
    assert by_id["DO178C-CFG-04"]["status"].startswith("Executed")
    assert "certification" not in by_id["DO178C-PLAN-01"]["status"].lower()
    for row in rows:
        if "Executed" in row["status"]:
            path = PROJECT_ROOT / row["evidence_path"]
            assert path.exists(), f"Missing evidence path for {row['objective_id']}: {path}"


def test_mavlink_dialect_matches_xml_and_contains_no_command_fields() -> None:
    xml_path = STANDARDS / "mavlink" / "hybrid_vtol.xml"
    root = ET.parse(xml_path).getroot()
    xml_messages = {}
    for message in root.findall("./messages/message"):
        xml_messages[int(message.attrib["id"])] = (
            message.attrib["name"],
            [field.attrib["name"] for field in message.findall("field")],
        )
    assert set(xml_messages) == {42100, 42101, 42102, 42103}
    assert {name for name, _ in xml_messages.values()} == {
        "HYBRID_VTOL_NAV_STATE",
        "HYBRID_VTOL_HEALTH",
        "HYBRID_VTOL_DROPZONE",
        "HYBRID_VTOL_CARGO_STATUS",
    }
    for message_id, (name, fields) in xml_messages.items():
        generated = mavlink_dialect.mavlink_map[message_id]
        assert generated.msgname == name
        assert list(generated.fieldnames) == fields
        for field_name in fields:
            lowered = field_name.lower()
            assert "command" not in lowered
            assert "weapon" not in lowered
            assert "effector" not in lowered
            assert "target" not in lowered
    assert all("COMMAND" not in name and "WEAPON" not in name for name in mavlink_dialect.enums)


def test_mavlink_frames_roundtrip_and_crc_rejection() -> None:
    result = run_scenario(scenario_by_name("nominal"), "EKF")
    report = _report(overall="DEGRADED", degraded_modes=("GNSS_DEGRADED",))
    cue = _dropzone(friendly=True, reasons=("ok",))
    payload = _payload()
    nav_frame = encode_nav_state_frame(result, 123_456)
    health_frame = encode_health_frame(123_456, report, cue, 3, 1 << 7)
    drop_frame = encode_dropzone_frame(123_456, cue, rtk_status=2, reason_bits=5)
    cargo_frame = encode_cargo_status_frame(123_456, payload)
    for frame in (nav_frame, health_frame, drop_frame, cargo_frame):
        assert frame[0] == 0xFD
        assert len(frame) > 12
    nav = decode_frame(nav_frame)
    assert len(nav) == 1 and nav[0].msgname == "HYBRID_VTOL_NAV_STATE"
    assert nav[0].timestamp_us == 123_456
    assert nav[0].pn_m == pytest.approx(float(result.estimates[-1, 0]), abs=1e-3)
    assert nav[0].pe_m == pytest.approx(float(result.estimates[-1, 1]), abs=1e-3)
    assert nav[0].mode == 0
    assert nav[0].flags == nav_flags(result)
    assert nav[0].flags & 1
    assert nav[0].accepted_updates == result.metrics.accepted_updates
    assert nav[0].rejected_updates == result.metrics.rejected_updates
    health = decode_frame(health_frame)[0]
    assert health.msgname == "HYBRID_VTOL_HEALTH"
    assert health.sensor_fault_bitmask == 3
    assert health.payload_inhibit_bitmask == 1 << 7
    assert health.overall == 1
    assert health.health_ok_for_release == 1
    assert health.dropzone_friendly == 1
    assert health.dropzone_reason_count == 1
    assert health.degraded_mode_count == 1
    drop = decode_frame(drop_frame)[0]
    assert drop.msgname == "HYBRID_VTOL_DROPZONE"
    assert drop.friendly == 1
    assert drop.rtk_status == 2
    assert drop.operator_confirmed == 1
    assert drop.reason_bits == 5
    assert drop.confidence == pytest.approx(0.95, abs=1e-4)
    cargo = decode_frame(cargo_frame)[0]
    assert cargo.msgname == "HYBRID_VTOL_CARGO_STATUS"
    assert cargo.monitor_only == 1
    assert cargo.inhibit_bitmask == 1 << 7
    assert cargo.payload_quality == pytest.approx(0.92, abs=1e-4)
    assert cargo.cargo_mass_kg == pytest.approx(12.5, abs=1e-3)
    assert cargo.safe_arm_state == 0
    assert cargo.lock_state == 0
    corrupt = nav_frame[:-1] + bytes([nav_frame[-1] ^ 0xFF])
    with pytest.raises(mavlink_dialect.MAVError):
        decode_frame(corrupt)


def test_inhibit_bitmask_is_stable_and_monitor_only_cargo_status() -> None:
    assert inhibit_bitmask(()) == 0
    assert inhibit_bitmask(("payload_data_invalid",)) == 1
    assert inhibit_bitmask(("safe_arm_not_armed",)) == 1 << 7
    assert inhibit_bitmask(("safe_arm_not_armed", "payload_data_invalid")) == (1 << 7) | 1
    assert inhibit_bitmask(("unknown_flag",)) == 1 << 31
    payload = _payload()
    frame = encode_cargo_status_frame(1_000, payload)
    decoded = decode_frame(frame)[0]
    assert decoded.monitor_only == 1
    assert decoded.inhibit_bitmask == 1 << 7


def _msg_field_names(path: Path) -> list[str]:
    fields: list[str] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or "=" in line:
            continue
        parts = line.split()
        assert len(parts) == 2, f"Unexpected .msg field line: {raw}"
        fields.append(parts[1])
    return fields


def test_ros2_json_messages_mirror_msg_schemas() -> None:
    msg_dir = STANDARDS / "ros2" / "hybrid_vtol_msgs" / "msg"
    result = run_scenario(scenario_by_name("nominal"), "EKF")
    cue = _dropzone(friendly=True, reasons=("site_ok",))
    payload = _payload()
    report = _report(overall="NOMINAL")
    messages = {
        "NavState.msg": ros2_nav_state_message(result, 123),
        "HealthStatus.msg": ros2_health_status_message(123, report, cue, 1, 2),
        "DropZoneStatus.msg": ros2_dropzone_status_message(123, cue, rtk_status=2),
        "CargoStatus.msg": ros2_cargo_status_message(123, payload),
    }
    for filename, payload_dict in messages.items():
        fields = _msg_field_names(msg_dir / filename)
        assert list(payload_dict.keys()) == fields, filename
        line = to_json_line(payload_dict)
        parsed = json.loads(line)
        assert parsed == payload_dict
        assert line == to_json_line(payload_dict)
    assert set(ROS2_TOPICS) == {"nav_state", "health", "dropzone_status", "cargo_status"}
    assert messages["CargoStatus.msg"]["monitor_only"] == 1
    assert messages["NavState.msg"]["mode"] == 0
    assert messages["HealthStatus.msg"]["dropzone_reason_count"] == 1
    assert "release_command" not in json.dumps(messages)


def test_ros2_bridge_and_msgs_have_no_command_interface() -> None:
    ros_root = STANDARDS / "ros2"
    assert list(ros_root.rglob("*.srv")) == []
    assert list(ros_root.rglob("*.action")) == []
    bridge_source = (
        ros_root / "hybrid_vtol_bridge" / "hybrid_vtol_bridge" / "sensor_health_bridge.py"
    ).read_text(encoding="utf-8")
    publishers = re.findall(r"create_publisher\((.*?)\)", bridge_source, flags=re.DOTALL)
    assert len(publishers) == 4
    assert "msg.monitor_only = 1" in bridge_source
    assert "create_service" not in bridge_source
    assert "create_client" not in bridge_source
    for publisher in publishers:
        lowered = publisher.lower()
        assert "release" not in lowered
        assert "weapon" not in lowered
        assert "command" not in lowered
    for msg_file in (ros_root / "hybrid_vtol_msgs" / "msg").glob("*.msg"):
        for field_name in _msg_field_names(msg_file):
            assert "command" not in field_name.lower()
            assert "weapon" not in field_name.lower()
            assert "effector" not in field_name.lower()
    setup_source = (ros_root / "hybrid_vtol_bridge" / "setup.py").read_text(encoding="utf-8")
    assert "resource/hybrid_vtol_bridge" in setup_source
    assert (ros_root / "hybrid_vtol_bridge" / "resource" / "hybrid_vtol_bridge").exists()


def test_p5_public_api_has_no_weapon_or_release_command_symbol() -> None:
    import estimation_fusion

    public = [name.lower() for name in estimation_fusion.__all__]
    for token in ("weapon", "effector", "firing", "release_command", "fire_command", "targeting"):
        assert all(token not in name for name in public), token
    assert "encode_cargo_status_frame" in estimation_fusion.__all__
    assert "dropzone_status_from_p4" in estimation_fusion.__all__
    # Evidence path is fixed and should exist after the P5 evidence run.
    assert (P5_OUT / "p5_results.md").exists()
