#!/usr/bin/env python3
"""Validate the P2 architecture/PDR baseline and safety boundary for Project 02."""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
import sys
from pathlib import Path
from typing import Any, Sequence

PROJECT_ROOT = Path(__file__).resolve().parents[2]

REQUIRED_P2_DOCS: tuple[str, ...] = (
    "00-program-management/decisions/ADR-0003-architecture-baseline-and-safety-partition.md",
    "02-architecture/README.md",
    "02-architecture/system-architecture/system_architecture.md",
    "02-architecture/mechanical-architecture/mechanical_architecture.md",
    "02-architecture/trade-studies/kinematic_trade_study.md",
    "02-architecture/electrical-architecture/electrical_avionics_architecture.md",
    "02-architecture/software-architecture/software_architecture.md",
    "02-architecture/icd/icd.md",
    "02-architecture/icd/icd_signals.csv",
    "02-architecture/state-machines/state-machines.md",
    "02-architecture/state-machines/state_machines.json",
    "02-architecture/emc/emc_applicability_matrix.md",
    "02-architecture/emc/emc_applicability_matrix.csv",
    "02-architecture/dfm-dfa/dfm_dfa_plan.md",
    "02-architecture/budgets/preliminary_budgets.md",
    "02-architecture/budgets/preliminary_budgets.json",
    "02-architecture/traceability/architecture_traceability.md",
    "02-architecture/traceability/component_traceability.csv",
    "02-architecture/pdr/pdr_checklist.md",
    "12-results-and-evidence/p2/p2_verification_summary.md",
)

REQUIRED_HEADINGS: dict[str, tuple[str, ...]] = {
    "02-architecture/system-architecture/system_architecture.md": (
        "## 3. System context",
        "## 4. Hardware decomposition",
        "## 5. Software and runtime decomposition",
        "## 6. Operating modes, authority, and state machines",
        "## 7. Safety architecture",
        "## 8. Failure behaviour matrix",
    ),
    "02-architecture/mechanical-architecture/mechanical_architecture.md": (
        "## 2. Coordinate system and kinematic geometry",
        "## 3. Leg module and actuation",
        "## 5. Payload cassette and markers",
    ),
    "02-architecture/electrical-architecture/electrical_avionics_architecture.md": (
        "## 2. Power distribution and battery",
        "## 3. Computing and avionics boards",
        "## 5. Safety and interlock circuits",
        "## 6. EMC and grounding design controls",
        "## 7. Thermal design and hot-ambient issue",
    ),
    "02-architecture/software-architecture/software_architecture.md": (
        "## 1. Architecture principles",
        "## 2. Processor and runtime partition",
        "## 5. Key software safety and security controls",
        "## 7. State machine conformance",
    ),
    "02-architecture/icd/icd.md": (
        "## 2. Mechanical interfaces",
        "## 3. Power interfaces",
        "## 4. Data interfaces",
        "## 5. Payload and interlock interfaces",
        "## 6. Operator interfaces",
        "## 7. Timeout and fail-safe rules",
    ),
    "02-architecture/emc/emc_applicability_matrix.md": (
        "## 2. Matrix summary",
        "## 4. Compliance status and evidence boundary",
    ),
    "02-architecture/dfm-dfa/dfm_dfa_plan.md": (
        "## 1. Manufacturing strategy summary",
        "## 2. Part families and preliminary process allocation",
        "## 3. Additive manufacturing rules and P3 print-profile deliverables",
        "## 4. Metal-part manufacturing guidance",
        "## 5. DFA (design for assembly) plan",
        "## 6. Assembly, calibration, and quality plan",
    ),
    "02-architecture/budgets/preliminary_budgets.md": (
        "## 1. Mass budget",
        "## 2. Energy and endurance",
        "## 3. Thermal budget (preliminary)",
    ),
    "02-architecture/pdr/pdr_checklist.md": (
        "## 1. Entry criteria",
        "## 2. P2 deliverables",
        "## 3. P2 safety boundary checks",
        "## 4. Open actions",
        "## 5. Gate recommendation",
    ),
}

BACKTICK_RE = re.compile(r"(?<!`)`([^`\n]+)`(?!`)")
FORBIDDEN_IDENTIFIER_RE = re.compile(
    r"(?:^|[._-])(mine|landmine|pyro|pyrotechnic|explosive|incendiary|weapon|effector|"
    r"targeting|engagement|munition|warhead|camo|camouflage|stealth|covert)(?:[._-]|$)",
    re.IGNORECASE,
)

SYS_DEF_RE = re.compile(r"^\|\s*(SYS-[A-Z]+-\d{3})\s*\|", re.MULTILINE)
SWR_DEF_RE = re.compile(r"^\|\s*(SWR-[A-Z]+-\d{3})\s*\|", re.MULTILINE)
SAF_DEF_RE = re.compile(r"^\|\s*(SAF-\d{3})\s*\|", re.MULTILINE)

COMPONENT_COLUMNS = [
    "component_id",
    "component_name",
    "level",
    "domain",
    "parent_sys",
    "allocated_swr",
    "allocated_saf",
    "description",
]
ICD_COLUMNS = [
    "signal_id",
    "signal_name",
    "interface",
    "source",
    "destination",
    "units_or_format",
    "range_or_states",
    "rate_hz",
    "max_latency_ms",
    "timeout_ms",
    "safety_relevant",
    "default_action_on_timeout_or_invalid",
    "notes",
]
EMC_COLUMNS = [
    "method_id",
    "method_title",
    "range_or_test",
    "applicability",
    "rationale_and_platform_impact",
    "design_controls",
    "planned_verification",
    "status",
]

PG_STATES = {
    "SAFE_LOCKED",
    "ARM_REQUESTED",
    "ARMED",
    "APPROVAL_PENDING",
    "RELEASE_READY",
    "RELEASED",
    "DENIED",
    "FAULT_LOCKED",
}
PG_REQUIRED_INTERLOCKS = {
    "site_verified_within_0p15m",
    "geofence_valid",
    "clearance_zone_clear",
    "payload_cell_present_locked",
    "physical_arm_switch_armed",
    "hitl_approval_valid_unexpired",
    "authority_and_link_valid",
    "health_battery_seal_tamper_ok",
    "localization_valid",
    "stationary_stance",
    "actuator_rail_enabled_continuity_ok",
}
MA_STATES = {
    "BOOT",
    "SELF_TEST",
    "IDLE_SAFE",
    "PREFLIGHT",
    "ARMED_MISSION",
    "NAVIGATING",
    "SITE_STOPPED",
    "PLACING",
    "HOLD",
    "RETURNING",
    "MISSION_COMPLETE",
    "STANDBY",
    "SAFE_STOP",
    "FAULT",
    "SERVICE",
}
GAIT_STATES = {
    "GAIT_DISABLED",
    "GAIT_STAND",
    "GAIT_SWING_A",
    "GAIT_STANCE_B",
    "GAIT_SWING_B",
    "GAIT_STANCE_A",
    "GAIT_ADAPT",
    "GAIT_SLIP_RECOVERY",
    "GAIT_STUCK_RECOVERY",
    "GAIT_INSTABILITY_STOP",
    "GAIT_SAFE_LOWER",
    "GAIT_FAULT",
}
GAIT_LEGS = {"FL", "FR", "ML", "MR", "RL", "RR"}

REQUIRED_ICD_SIGNALS = {
    "VBAT_PACK",
    "BMS_TELEMETRY",
    "VMOT_RAIL",
    "VLATCH_RAIL",
    "VLATCH_ENABLE",
    "ESTOP_LOOP",
    "ARM_SWITCH_STATE",
    "JOINT_CMD",
    "JOINT_STATE",
    "CELL_PRESENT",
    "CELL_LOCKED",
    "LATCH_PULSE",
    "CELL_RELEASE_CONFIRM",
    "SOC_HEARTBEAT",
    "IPC_TLM",
    "IPC_REQ",
    "RADIO_FRAME",
    "COMMAND_APPROVAL",
    "TELEMETRY",
}
CONTINUOUS_POWER_INTERLOCKS = {"ICD-001", "ICD-003", "ICD-004", "ICD-006"}
REQUIRED_EMC_METHODS = {
    "CE102",
    "CE106",
    "CE107",
    "CS101",
    "CS103",
    "CS114",
    "CS115",
    "CS116",
    "RE101",
    "RE102",
    "RS101",
    "RS103",
    "RS105",
}
ALLOWED_EMC_STATUSES = {"PLANNED_NOT_EXECUTED", "NOT_APPLICABLE_TAILORED_OUT"}


def _tokens(value: str) -> set[str]:
    return {item.strip() for item in value.replace("—", "").split(";") if item.strip()}


def _approx(actual: float, expected: float, tol: float = 0.01) -> bool:
    return abs(actual - expected) <= tol


def _read_json_object(path: Path, label: str, errors: list[str]) -> dict[str, Any] | None:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"{label}: cannot parse JSON ({exc})")
        return None
    if not isinstance(raw, dict):
        errors.append(f"{label}: top-level JSON must be an object")
        return None
    return raw


def _read_csv_rows(
    path: Path,
    expected_columns: list[str],
    label: str,
    errors: list[str],
) -> list[dict[str, str]] | None:
    try:
        with path.open(newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            if reader.fieldnames != expected_columns:
                errors.append(f"{label}: unexpected CSV columns {reader.fieldnames}")
                return None
            return list(reader)
    except OSError as exc:
        errors.append(f"{label}: cannot read CSV ({exc})")
        return None


def _transition_from(transition: dict[str, Any]) -> list[str]:
    source = transition["from"]
    if isinstance(source, list):
        return [str(item) for item in source]
    return [str(source)]


def _validate_transition_shape(
    transition: dict[str, Any],
    state_ids: set[str],
    guards: set[str] | None,
    label: str,
    errors: list[str],
) -> None:
    if not isinstance(transition, dict):
        errors.append(f"{label}: transition is not an object")
        return
    tid = str(transition.get("id", "<missing>"))
    for key in ("id", "from", "to", "trigger", "guard_ids", "actions"):
        if key not in transition:
            errors.append(f"{label} {tid}: missing key '{key}'")
            return
    for state in _transition_from(transition) + [str(transition["to"])]:
        if state not in state_ids:
            errors.append(f"{label} {tid}: unknown state '{state}'")
    if not isinstance(transition["actions"], list) or not transition["actions"]:
        errors.append(f"{label} {tid}: actions must be a non-empty list")
    guard_ids = transition["guard_ids"]
    if not isinstance(guard_ids, list):
        errors.append(f"{label} {tid}: guard_ids must be a list")
        guard_ids = []
    if guards is not None:
        unknown = sorted(set(str(item) for item in guard_ids) - guards)
        if unknown:
            errors.append(f"{label} {tid}: guards not in guard_vocabulary: {unknown}")
    trigger = str(transition["trigger"])
    if not trigger or FORBIDDEN_IDENTIFIER_RE.search(trigger):
        errors.append(f"{label} {tid}: invalid or forbidden trigger '{trigger}'")
    for guard_id in guard_ids:
        if FORBIDDEN_IDENTIFIER_RE.search(str(guard_id)):
            errors.append(f"{label} {tid}: forbidden guard identifier '{guard_id}'")


def _check_unique_transition_ids(
    transitions: list[dict[str, Any]],
    global_transitions: list[dict[str, Any]],
    label: str,
    errors: list[str],
) -> None:
    ids = [str(item.get("id", "")) for item in transitions + global_transitions]
    if any(not tid for tid in ids):
        errors.append(f"{label}: transition with empty ID")
    duplicates = sorted({tid for tid in ids if ids.count(tid) > 1})
    if duplicates:
        errors.append(f"{label}: duplicate transition IDs {duplicates}")


def _reachable_states(
    initial: str,
    transitions: list[dict[str, Any]],
    global_transitions: list[dict[str, Any]],
) -> set[str]:
    graph: dict[str, set[str]] = {}
    for transition in transitions:
        target = str(transition["to"])
        for source in _transition_from(transition):
            graph.setdefault(source, set()).add(target)
    for transition in global_transitions:
        target = str(transition["to"])
        for source in _transition_from(transition):
            graph.setdefault(source, set()).add(target)
    seen: set[str] = set()
    stack = [initial]
    while stack:
        node = stack.pop()
        if node in seen:
            continue
        seen.add(node)
        stack.extend(graph.get(node, set()) - seen)
    return seen


def _validate_placement_gate(pg: dict[str, Any], errors: list[str]) -> None:
    label = "SM-PG-001"
    if pg.get("machine_id") != "SM-PG-001":
        errors.append(f"{label}: machine_id must be 'SM-PG-001'")
    states = pg.get("states", [])
    state_ids = [str(item.get("id", "")) for item in states]
    if set(state_ids) != PG_STATES or len(state_ids) != len(PG_STATES):
        errors.append(f"{label}: states mismatch (got {sorted(state_ids)})")
    if pg.get("initial") != "SAFE_LOCKED":
        errors.append(f"{label}: initial state must be SAFE_LOCKED")
    if pg.get("max_pulse_s") != 1.0 or pg.get("release_confirmation_timeout_s") != 2.0:
        errors.append(f"{label}: pulse/confirmation limits must be <= 1.0 s and <= 2.0 s")
    guards_raw = pg.get("guard_vocabulary", {})
    if not isinstance(guards_raw, dict) or len(guards_raw) < 20:
        errors.append(f"{label}: guard_vocabulary missing or too small")
        guards: set[str] = set()
    else:
        guards = {str(key) for key in guards_raw}
        for guard in guards:
            if FORBIDDEN_IDENTIFIER_RE.search(guard):
                errors.append(f"{label}: forbidden guard identifier '{guard}'")

    required = set(str(item) for item in pg.get("required_release_interlocks", []))
    if not PG_REQUIRED_INTERLOCKS <= required:
        errors.append(
            f"{label}: missing required release interlocks "
            f"{sorted(PG_REQUIRED_INTERLOCKS - required)}"
        )

    transitions: list[dict[str, Any]] = list(pg.get("transitions", []))
    globals_: list[dict[str, Any]] = list(pg.get("global_transitions", []))
    all_states = set(state_ids)
    _check_unique_transition_ids(transitions, globals_, label, errors)
    for transition in transitions + globals_:
        _validate_transition_shape(transition, all_states, guards, label, errors)
        if not transition.get("guard_ids"):
            errors.append(f"{label} {transition.get('id')}: transition must have guard_ids")

    # Linear release chain: no shortcut, no global transition into forward states.
    forward = {
        "ARM_REQUESTED": ("SAFE_LOCKED", "operator_arm_request"),
        "ARMED": ("ARM_REQUESTED", "self_test_pass"),
        "APPROVAL_PENDING": ("ARMED", "arrived_at_verified_site"),
        "RELEASE_READY": ("APPROVAL_PENDING", "all_interlocks_valid"),
        "RELEASED": ("RELEASE_READY", "single_cell_pulse_and_confirmation"),
    }
    for target, (source, trigger) in forward.items():
        incoming = [t for t in transitions if str(t.get("to")) == target]
        if len(incoming) != 1:
            errors.append(
                f"{label}: {target} must have exactly one incoming transition, "
                f"found {len(incoming)}"
            )
            continue
        transition = incoming[0]
        if str(transition.get("from")) != source:
            errors.append(f"{label}: {target} must be entered only from {source}")
        if str(transition.get("trigger")) != trigger:
            errors.append(f"{label}: {target} trigger must be '{trigger}'")
        global_targets = [t for t in globals_ if str(t.get("to")) == target]
        if global_targets:
            errors.append(f"{label}: global transition must not target {target}")

    ready_incoming = [t for t in transitions if str(t.get("to")) == "RELEASE_READY"]
    if len(ready_incoming) == 1:
        guard_ids = {str(item) for item in ready_incoming[0].get("guard_ids", [])}
        if not required <= guard_ids:
            errors.append(
                f"{label}: APPROVAL_PENDING -> RELEASE_READY missing interlocks "
                f"{sorted(required - guard_ids)}"
            )

    released_incoming = [t for t in transitions if str(t.get("to")) == "RELEASED"]
    if len(released_incoming) == 1:
        guard_ids = {str(item) for item in released_incoming[0].get("guard_ids", [])}
        needed = {
            "single_cell_target_selected",
            "physical_arm_switch_armed",
            "cell_release_confirmed_one_cell",
        }
        if not needed <= guard_ids:
            errors.append(
                f"{label}: RELEASE_READY -> RELEASED missing guards {sorted(needed - guard_ids)}"
            )

    for transition in transitions:
        source = str(transition.get("from"))
        target = str(transition.get("to"))
        if source == "RELEASE_READY" and target not in {
            "RELEASED",
            "DENIED",
            "FAULT_LOCKED",
        }:
            errors.append(f"{label}: RELEASE_READY must not transition to {target}")
        if source == "RELEASED" and target not in {
            "SAFE_LOCKED",
            "FAULT_LOCKED",
            "DENIED",
        }:
            errors.append(f"{label}: RELEASED must not transition to {target}")

    # Hardware arm switch in SAFE and tamper must act as global safety transitions.
    arm_safe = [t for t in globals_ if str(t.get("trigger")) == "physical_arm_switch_safe"]
    if len(arm_safe) != 1:
        errors.append(f"{label}: missing physical_arm_switch_safe global transition")
    else:
        transition = arm_safe[0]
        sources = set(_transition_from(transition))
        if str(transition.get("to")) != "SAFE_LOCKED":
            errors.append(f"{label}: arm-safe global must target SAFE_LOCKED")
        if not {"RELEASE_READY", "RELEASED", "ARM_REQUESTED", "ARMED"} <= sources:
            errors.append(f"{label}: arm-safe global does not cover armed states")
        if "physical_arm_switch_safe" not in {
            str(item) for item in transition.get("guard_ids", [])
        }:
            errors.append(f"{label}: arm-safe global must be guarded by switch state")

    tamper = [t for t in globals_ if str(t.get("trigger")) == "tamper_detected"]
    if len(tamper) != 1 or str(tamper[0].get("to")) != "FAULT_LOCKED":
        errors.append(f"{label}: tamper global must target FAULT_LOCKED")
    elif not all_states - {"FAULT_LOCKED"} <= set(_transition_from(tamper[0])):
        errors.append(f"{label}: tamper global must cover every non-fault state")

    reachable = _reachable_states("SAFE_LOCKED", transitions, globals_)
    if reachable != all_states:
        errors.append(f"{label}: unreachable states {sorted(all_states - reachable)}")

    invariants = " ".join(str(item) for item in pg.get("invariants", [])).lower()
    required_phrases = (
        "only path",
        "no bypass",
        "second release path",
        "exactly one cell",
        "fresh arm_requested",
        "fail-closed",
    )
    for phrase in required_phrases:
        if phrase not in invariants:
            errors.append(f"{label}: invariants missing phrase '{phrase}'")


def _validate_mission_authority(ma: dict[str, Any], errors: list[str]) -> None:
    label = "SM-MA-001"
    if ma.get("machine_id") != "SM-MA-001":
        errors.append(f"{label}: machine_id must be 'SM-MA-001'")
    states = ma.get("states", [])
    state_ids = [str(item.get("id", "")) for item in states]
    all_states = set(state_ids)
    if all_states != MA_STATES or len(state_ids) != len(MA_STATES):
        errors.append(f"{label}: states mismatch (got {sorted(state_ids)})")
    if ma.get("initial") != "BOOT":
        errors.append(f"{label}: initial state must be BOOT")
    transitions: list[dict[str, Any]] = list(ma.get("transitions", []))
    globals_: list[dict[str, Any]] = list(ma.get("global_transitions", []))
    _check_unique_transition_ids(transitions, globals_, label, errors)
    for transition in transitions + globals_:
        _validate_transition_shape(transition, all_states, None, label, errors)
        if not transition.get("guard_ids"):
            if str(transition.get("trigger")) not in {
                "power_on_reset",
                "operator_cancel",
                "operator_hold_or_obstacle_stop",
            }:
                errors.append(f"{label} {transition.get('id')}: transition must have guard_ids")

    placing_incoming = [t for t in transitions if str(t.get("to")) == "PLACING"]
    if len(placing_incoming) != 1:
        errors.append(f"{label}: PLACING must have exactly one incoming transition")
    else:
        transition = placing_incoming[0]
        if str(transition.get("from")) != "SITE_STOPPED":
            errors.append(f"{label}: PLACING must be entered only from SITE_STOPPED")
        guards = {str(item) for item in transition.get("guard_ids", [])}
        needed = {
            "static_stance_stable",
            "physical_arm_switch_armed",
            "no_critical_fault",
            "placement_gate_armed",
        }
        if not needed <= guards:
            errors.append(f"{label}: PLACING handoff missing guards {sorted(needed - guards)}")
    if any(str(t.get("to")) == "PLACING" for t in globals_):
        errors.append(f"{label}: global transition must not target PLACING")

    reachable = _reachable_states("BOOT", transitions, globals_)
    if reachable != all_states:
        errors.append(f"{label}: unreachable states {sorted(all_states - reachable)}")

    safe_stop = [t for t in globals_ if str(t.get("trigger")) == "estop_or_watchdog_or_soc_loss"]
    if len(safe_stop) != 1 or str(safe_stop[0].get("to")) != "SAFE_STOP":
        errors.append(f"{label}: E-stop/watchdog/SoC-loss global must target SAFE_STOP")
    elif not {
        "NAVIGATING",
        "SITE_STOPPED",
        "PLACING",
        "HOLD",
        "RETURNING",
        "STANDBY",
    } <= set(_transition_from(safe_stop[0])):
        errors.append(f"{label}: SAFE_STOP global does not cover operational states")
    tamper = [t for t in globals_ if str(t.get("trigger")) == "tamper_detected"]
    if len(tamper) != 1 or str(tamper[0].get("to")) != "FAULT":
        errors.append(f"{label}: tamper global must target FAULT")
    elif not all_states - {"FAULT", "BOOT"} <= set(_transition_from(tamper[0])):
        errors.append(f"{label}: tamper global must cover every operational state")

    rules = ma.get("authority_rules", {})
    if set(str(x) for x in rules.get("modes", [])) != {"HITL", "HOTL"}:
        errors.append(f"{label}: authority modes must be HITL and HOTL")
    if rules.get("hitl_approval_steps") != 2:
        errors.append(f"{label}: HITL approval must be two-step")
    countdown = float(rules.get("approval_countdown_default_s", 0))
    if countdown <= 0 or countdown > 60:
        errors.append(f"{label}: approval countdown must be bounded (0, 60] s")
    if rules.get("approval_expiry_action") != "DENY":
        errors.append(f"{label}: approval expiry action must be DENY")
    allowlist = set(str(x) for x in rules.get("batch_allowlist_requires", []))
    if "all_release_interlocks_valid" not in allowlist:
        errors.append(f"{label}: HOTL allowlist must require all_release_interlocks_valid")
    if "placement_gate" not in str(ma.get("placement_authority", "")):
        errors.append(f"{label}: placement_authority must reference placement gate")

    invariants = " ".join(str(item) for item in ma.get("invariants", [])).lower()
    required_phrases = (
        "no state or transition in this machine energises the payload latch rail",
        "link loss > 10 s",
        "low energy reserve",
        "e-stop",
        "hitl approval expires",
        "geofence breach",
    )
    for phrase in required_phrases:
        if phrase not in invariants:
            errors.append(f"{label}: invariants missing phrase '{phrase}'")


def _validate_gait(gait: dict[str, Any], errors: list[str]) -> None:
    label = "SM-GAIT-001"
    if gait.get("machine_id") != "SM-GAIT-001":
        errors.append(f"{label}: machine_id must be 'SM-GAIT-001'")
    if gait.get("legs") != 6 or gait.get("dof_per_leg") != 3:
        errors.append(f"{label}: must define 6 legs x 3 DOF")
    if gait.get("initial") != "GAIT_DISABLED":
        errors.append(f"{label}: initial state must be GAIT_DISABLED")
    states = gait.get("states", [])
    state_ids = [str(item.get("id", "")) for item in states]
    all_states = set(state_ids)
    if all_states != GAIT_STATES or len(state_ids) != len(GAIT_STATES):
        errors.append(f"{label}: states mismatch (got {sorted(state_ids)})")
    for state in states:
        sid = str(state.get("id"))
        active = bool(state.get("active"))
        stance = int(state.get("stance_legs", -1))
        swing = int(state.get("swing_legs", -1))
        if active:
            if stance + swing != 6:
                errors.append(f"{label} {sid}: stance+swing must equal 6 legs")
            if stance < 3:
                errors.append(f"{label} {sid}: fewer than 3 stance legs")
            if swing > 3 and sid != "GAIT_STANCE_B" and sid != "GAIT_STANCE_A":
                errors.append(f"{label} {sid}: more than 3 swing legs")
        elif stance != 0 or swing != 0:
            errors.append(f"{label} {sid}: inactive state must have 0 stance/swing legs")

    groups = gait.get("tripod_groups", {})
    group_a = set(str(x) for x in groups.get("A", []))
    group_b = set(str(x) for x in groups.get("B", []))
    if group_a & group_b or group_a | group_b != GAIT_LEGS:
        errors.append(f"{label}: tripod groups must partition the six legs")
    if int(gait.get("cycle_rate_hz", 0)) < 100:
        errors.append(f"{label}: cycle_rate_hz must be >= 100")
    period = float(gait.get("gait_period_s", 0))
    if period <= 0.2 or period > 1.2:
        errors.append(f"{label}: gait_period_s outside plausible range")
    safety = gait.get("safety_invariants", {})
    if int(safety.get("min_stance_legs_during_swing", 0)) < 3:
        errors.append(f"{label}: min stance legs during swing must be >= 3")
    if float(safety.get("min_static_margin_mm", 0)) < 30:
        errors.append(f"{label}: minimum static margin must be >= 30 mm")
    if float(safety.get("stance_recovery_timeout_s", 99)) > 2.0:
        errors.append(f"{label}: recovery timeout must be <= 2 s")
    if float(safety.get("safe_lower_timeout_s", 99)) > 1.0:
        errors.append(f"{label}: safe lower timeout must be <= 1 s")

    transitions: list[dict[str, Any]] = list(gait.get("transitions", []))
    globals_: list[dict[str, Any]] = list(gait.get("global_transitions", []))
    _check_unique_transition_ids(transitions, globals_, label, errors)
    for transition in transitions + globals_:
        _validate_transition_shape(transition, all_states, None, label, errors)
        if not transition.get("guard_ids"):
            errors.append(f"{label} {transition.get('id')}: transition must have guard_ids")
    reachable = _reachable_states("GAIT_DISABLED", transitions, globals_)
    if reachable != all_states:
        errors.append(f"{label}: unreachable states {sorted(all_states - reachable)}")
    fault_global = [
        t
        for t in globals_
        if str(t.get("trigger")) == "estop_or_watchdog_or_soc_loss_or_critical_fault"
    ]
    if len(fault_global) != 1 or str(fault_global[0].get("to")) != "GAIT_FAULT":
        errors.append(f"{label}: missing E-stop/watchdog/fault global to GAIT_FAULT")
    elif not all_states - {"GAIT_FAULT", "GAIT_DISABLED"} <= set(_transition_from(fault_global[0])):
        errors.append(f"{label}: E-stop/watchdog global must cover every active state")
    tamper = [t for t in globals_ if str(t.get("trigger")) == "tamper_detected"]
    if len(tamper) != 1 or str(tamper[0].get("to")) != "GAIT_FAULT":
        errors.append(f"{label}: tamper global must target GAIT_FAULT")
    invariants = " ".join(str(item) for item in gait.get("invariants", [])).lower()
    for phrase in (
        "at least three legs remain in stance",
        "30 mm",
        "tripod a",
        "2 s",
        "e-stop",
        "tamper",
    ):
        if phrase not in invariants:
            errors.append(f"{label}: invariants missing phrase '{phrase}'")


def _validate_state_machines(project_root: Path, errors: list[str]) -> tuple[set[str], set[str]]:
    path = project_root / "02-architecture/state-machines/state_machines.json"
    doc = _read_json_object(path, "state_machines.json", errors)
    if doc is None:
        return set(), set()
    if doc.get("schema_version") != "1.0" or doc.get("phase") != "P2":
        errors.append("state_machines.json: schema_version/phase mismatch")
    pg = doc.get("placement_gate")
    ma = doc.get("mission_authority")
    gait = doc.get("gait")
    if not isinstance(pg, dict) or not isinstance(ma, dict) or not isinstance(gait, dict):
        errors.append("state_machines.json: missing machine objects")
        return set(), set()
    _validate_placement_gate(pg, errors)
    _validate_mission_authority(ma, errors)
    _validate_gait(gait, errors)

    # Boundary scan for machine identifiers/triggers/guards.
    state_ids: set[str] = set()
    for machine in (pg, ma, gait):
        for state in machine.get("states", []):
            token = str(state.get("id", ""))
            state_ids.add(token)
            if FORBIDDEN_IDENTIFIER_RE.search(token):
                errors.append(f"state_machines.json: forbidden state identifier '{token}'")
    return set(str(x) for x in pg.get("required_release_interlocks", [])), state_ids


def _validate_component_traceability(project_root: Path, errors: list[str]) -> set[str]:
    rows = _read_csv_rows(
        project_root / "02-architecture/traceability/component_traceability.csv",
        COMPONENT_COLUMNS,
        "component_traceability.csv",
        errors,
    )
    if rows is None:
        return set()

    srs = (project_root / "01-requirements/system-requirements/system_requirements.md").read_text(
        encoding="utf-8"
    )
    swr = (
        project_root / "01-requirements/software-requirements/software_requirements.md"
    ).read_text(encoding="utf-8")
    saf = (project_root / "01-requirements/safety-requirements/safety_requirements.md").read_text(
        encoding="utf-8"
    )
    sys_ids = set(SYS_DEF_RE.findall(srs))
    swr_ids = set(SWR_DEF_RE.findall(swr))
    saf_ids = set(SAF_DEF_RE.findall(saf))

    matrix_rows = list(
        csv.DictReader(
            (project_root / "00-program-management/traceability/traceability_matrix.csv").open(
                newline="", encoding="utf-8"
            )
        )
    )
    swr_parents: dict[str, set[str]] = {}
    saf_parents: dict[str, set[str]] = {}
    for row in matrix_rows:
        for token in _tokens(row["software_requirements"]):
            swr_parents.setdefault(token, set()).add(row["sys_id"])
        for token in _tokens(row["safety_requirements"]):
            saf_parents.setdefault(token, set()).add(row["sys_id"])

    if len(rows) != 36:
        errors.append(f"component_traceability.csv: expected 36 components, got {len(rows)}")
    component_ids = [row["component_id"] for row in rows]
    duplicates = sorted({item for item in component_ids if component_ids.count(item) > 1})
    if duplicates:
        errors.append(f"component_traceability.csv: duplicate IDs {duplicates}")

    covered_sys: set[str] = set()
    covered_swr: set[str] = set()
    covered_saf: set[str] = set()
    for row in rows:
        cid = row["component_id"]
        if FORBIDDEN_IDENTIFIER_RE.search(cid):
            errors.append(f"component_traceability.csv: forbidden component ID '{cid}'")
        if row["level"] not in {"hardware", "software"}:
            errors.append(f"{cid}: invalid level '{row['level']}'")
        parent_sys = _tokens(row["parent_sys"])
        allocated_swr = _tokens(row["allocated_swr"])
        allocated_saf = _tokens(row["allocated_saf"])
        if not parent_sys:
            errors.append(f"{cid}: parent_sys is empty")
        unknown_sys = sorted(parent_sys - sys_ids)
        if unknown_sys:
            errors.append(f"{cid}: unknown SYS IDs {unknown_sys}")
        unknown_swr = sorted(allocated_swr - swr_ids)
        if unknown_swr:
            errors.append(f"{cid}: unknown SWR IDs {unknown_swr}")
        unknown_saf = sorted(allocated_saf - saf_ids)
        if unknown_saf:
            errors.append(f"{cid}: unknown SAF IDs {unknown_saf}")
        for token in allocated_swr:
            if token in swr_parents and not (swr_parents[token] & parent_sys):
                errors.append(f"{cid}: SWR {token} is not a child of any parent_sys entry")
        for token in allocated_saf:
            if token in saf_parents and not (saf_parents[token] & parent_sys):
                errors.append(f"{cid}: SAF {token} is not a child of any parent_sys entry")
        covered_sys |= parent_sys
        covered_swr |= allocated_swr
        covered_saf |= allocated_saf

    for label, expected, covered in (
        ("SYS", sys_ids, covered_sys),
        ("SWR", swr_ids, covered_swr),
        ("SAF", saf_ids, covered_saf),
    ):
        missing = sorted(expected - covered)
        if missing:
            errors.append(f"component_traceability.csv: unallocated {label} IDs {missing}")
    return set(component_ids)


def _validate_icd(project_root: Path, component_ids: set[str], errors: list[str]) -> None:
    rows = _read_csv_rows(
        project_root / "02-architecture/icd/icd_signals.csv",
        ICD_COLUMNS,
        "icd_signals.csv",
        errors,
    )
    if rows is None:
        return
    ids = [row["signal_id"] for row in rows]
    expected_ids = [f"ICD-{number:03d}" for number in range(1, len(rows) + 1)]
    if ids != expected_ids:
        errors.append("icd_signals.csv: signal IDs are not contiguous ICD-001..")
    signal_names = {row["signal_name"] for row in rows}
    missing = sorted(REQUIRED_ICD_SIGNALS - signal_names)
    if missing:
        errors.append(f"icd_signals.csv: missing required signals {missing}")
    if len(rows) < 30:
        errors.append(f"icd_signals.csv: expected >= 30 signals, got {len(rows)}")

    latch_rows = [row for row in rows if row["signal_name"] == "LATCH_PULSE"]
    if len(latch_rows) != 1:
        errors.append("icd_signals.csv: LATCH_PULSE must be defined exactly once")
    else:
        latch = latch_rows[0]
        notes = latch["notes"].lower()
        if (
            latch["safety_relevant"] != "yes"
            or "faul" not in latch["default_action_on_timeout_or_invalid"].lower()
            or "no other component" not in notes
            or "test" not in notes
        ):
            errors.append(
                "icd_signals.csv: LATCH_PULSE must be safety-relevant, fail to a "
                "locked fault, and state that no other component/test mode can assert it"
            )

    for row in rows:
        sid = row["signal_id"]
        if row["source"] not in component_ids:
            errors.append(f"{sid}: unknown source component '{row['source']}'")
        if row["destination"] not in component_ids:
            errors.append(f"{sid}: unknown destination component '{row['destination']}'")
        if row["safety_relevant"] not in {"yes", "no"}:
            errors.append(f"{sid}: safety_relevant must be yes or no")
        try:
            rate = float(row["rate_hz"])
            latency = float(row["max_latency_ms"])
            timeout = float(row["timeout_ms"])
        except ValueError:
            errors.append(f"{sid}: rate/latency/timeout must be numeric")
            continue
        if rate < 0 or latency < 0 or timeout < 0:
            errors.append(f"{sid}: negative rate/latency/timeout")
        if row["safety_relevant"] == "yes":
            if not row["default_action_on_timeout_or_invalid"].strip():
                errors.append(f"{sid}: safety-relevant signal needs a default action")
            if timeout == 0 and sid not in CONTINUOUS_POWER_INTERLOCKS:
                errors.append(f"{sid}: safety-relevant signal must define a positive timeout")
            if sid in CONTINUOUS_POWER_INTERLOCKS and timeout != 0:
                errors.append(f"{sid}: continuous hardware power/interlock row expects timeout 0")
        if row["signal_name"] in {
            "JOINT_CMD",
            "JOINT_STATE",
            "IMU_DATA",
            "SOC_HEARTBEAT",
            "IPC_TLM",
            "IPC_REQ",
            "RADIO_FRAME",
            "COMMAND_APPROVAL",
            "TELEMETRY",
        } and (rate <= 0 or timeout <= 0):
            errors.append(f"{sid}: data signal must have positive rate and timeout")
        if FORBIDDEN_IDENTIFIER_RE.search(row["signal_name"]) or FORBIDDEN_IDENTIFIER_RE.search(
            sid
        ):
            errors.append(f"{sid}: forbidden signal identifier")


def _validate_emc(project_root: Path, errors: list[str]) -> None:
    rows = _read_csv_rows(
        project_root / "02-architecture/emc/emc_applicability_matrix.csv",
        EMC_COLUMNS,
        "emc_applicability_matrix.csv",
        errors,
    )
    if rows is None:
        return
    methods = {row["method_id"] for row in rows}
    if methods != REQUIRED_EMC_METHODS:
        errors.append(
            "emc_applicability_matrix.csv: methods mismatch "
            f"(missing={sorted(REQUIRED_EMC_METHODS - methods)}, "
            f"extra={sorted(methods - REQUIRED_EMC_METHODS)})"
        )
    applicable = 0
    for row in rows:
        mid = row["method_id"]
        if row["status"] not in ALLOWED_EMC_STATUSES:
            errors.append(f"{mid}: invalid/unproven EMC status '{row['status']}'")
        if FORBIDDEN_IDENTIFIER_RE.search(mid):
            errors.append(f"{mid}: forbidden method identifier")
        for field in (
            "rationale_and_platform_impact",
            "design_controls",
            "planned_verification",
        ):
            if not row[field].strip():
                errors.append(f"{mid}: empty {field}")
        if row["status"] == "PLANNED_NOT_EXECUTED":
            applicable += 1
        if mid == "RS105" and row["status"] != "NOT_APPLICABLE_TAILORED_OUT":
            errors.append("RS105 must be explicitly tailored out at P2")
    if applicable < 10:
        errors.append("emc_applicability_matrix.csv: too few planned methods")

    emc_md = (
        (project_root / "02-architecture/emc/emc_applicability_matrix.md")
        .read_text(encoding="utf-8")
        .lower()
    )
    if "no compliance claim" not in emc_md:
        errors.append("emc_applicability_matrix.md: missing no-compliance-claim statement")
    if "planned_not_executed" not in emc_md:
        errors.append("emc_applicability_matrix.md: missing PLANNED_NOT_EXECUTED status")


def _validate_budgets(project_root: Path, errors: list[str]) -> None:
    path = project_root / "02-architecture/budgets/preliminary_budgets.json"
    budgets = _read_json_object(path, "preliminary_budgets.json", errors)
    if budgets is None:
        return
    if budgets.get("schema_version") != "1.0" or budgets.get("phase") != "P2":
        errors.append("preliminary_budgets.json: schema_version/phase mismatch")

    # Mass
    mass = budgets["mass_kg"]
    items = {str(k): float(v) for k, v in mass["items"].items()}
    if not items or any(value <= 0 for value in items.values()):
        errors.append("mass budget: all items must be positive")
    total = sum(items.values())
    if not _approx(total, float(mass["design_total_target"]), 0.001):
        errors.append(f"mass budget: item sum {total:.3f} != target")
    if total > float(mass["target_max"]) + 1e-6:
        errors.append("mass budget: total exceeds 2.0 kg maximum")
    payload_key = "payload_markers_or_sensor_nodes"
    if payload_key not in items:
        errors.append("mass budget: missing payload marker/sensor-node line item")
        return
    fraction = items[payload_key] / total
    if not 0.20 <= fraction <= 0.30:
        errors.append(f"mass budget: payload fraction {fraction:.3f} outside 20-30%")
    dry = total - items[payload_key]
    if fraction != fraction or dry >= total:
        errors.append("mass budget: invalid dry mass")

    # Kinematics
    kin = budgets["kinematics"]
    l2 = float(kin["femur_mm"])
    l3 = float(kin["tibia_mm"])
    lmax = l2 + l3
    lmin = abs(l3 - l2)
    hip = float(kin["coxa_axis_height_mm"])
    radius = float(kin["foot_circle_radius_mm"])
    stroke = float(kin["stroke_mm"])
    com_offset = float(kin["com_offset_max_mm"])
    max_util = float(kin["max_reach_utilisation"])
    neutral = math.hypot(radius, hip)
    far = math.hypot(radius + stroke / 2.0, hip)
    near = math.hypot(radius - stroke / 2.0, hip)
    if not lmin < near <= neutral <= far <= lmax:
        errors.append("kinematics: leg reach geometry out of order")
    if far / lmax > max_util:
        errors.append(f"kinematics: far-stroke reach {far / lmax:.3f} exceeds max utilisation")
    margin = radius / 2.0 - com_offset
    if margin < float(kin["min_static_margin_mm"]):
        errors.append(f"kinematics: static margin {margin:.1f} mm below minimum")
    nominal_speed = 2.0 * (stroke / 1000.0) / float(kin["gait_period_s"])
    if nominal_speed < float(kin["required_speed_m_s"]):
        errors.append("kinematics: nominal gait speed below requirement")
    if nominal_speed > float(kin["max_speed_m_s"]):
        errors.append("kinematics: nominal gait speed above configured maximum")

    # Energy
    energy = budgets["energy"]
    series = float(energy["battery_series"])
    pack_v = float(energy["cell_nominal_v"]) * series
    pack_wh = pack_v * float(energy["pack_capacity_ah"])
    usable = pack_wh * float(energy["usable_dod"])
    reserve = usable * float(energy["reserve_fraction"])
    mission = usable - reserve
    modes = energy["modes_w"]
    computed_endurance: dict[str, float] = {}
    computed_power: dict[str, float] = {}
    for mode, loads in modes.items():
        power = sum(float(v) for v in loads.values())
        endurance = mission / power * 60.0
        computed_power[mode] = power
        computed_endurance[mode] = endurance
        if endurance < float(energy["target_min_endurance_min"]):
            errors.append(f"energy: {mode} endurance {endurance:.1f} min below 45 min")
    nominal_endurance = computed_endurance.get("nominal", 0.0)
    if not 45.0 <= nominal_endurance <= 90.0:
        errors.append(f"energy: nominal endurance {nominal_endurance:.1f} min outside 45-90 min")
    reported = {str(k): float(v) for k, v in energy["endurance_min"].items()}
    for mode, endurance in computed_endurance.items():
        if not _approx(endurance, reported.get(mode, -1.0), 0.2):
            errors.append(f"energy: reported {mode} endurance does not match load sum")
    peak_current = (float(energy["motor_peak_w_total"]) + float(energy["avionics_peak_w"])) / pack_v
    if peak_current > float(energy["bms_peak_a"]):
        errors.append("energy: worst-case peak current exceeds BMS peak rating")
    if computed_power["high"] / pack_v > float(energy["bms_continuous_a"]):
        errors.append("energy: high-mode current exceeds BMS continuous rating")

    standby = energy["standby"]
    standby_energy = float(standby["average_power_w"]) * float(standby["required_hours"])
    if not _approx(standby_energy, float(standby["energy_wh"]), 0.01):
        errors.append("energy: standby energy_wh does not match power x hours")
    if float(standby["required_hours"]) < 72.0:
        errors.append("energy: standby requirement must be >= 72 h")
    if standby_energy > reserve:
        errors.append("energy: 72 h standby exceeds the 20% reserve allocation")
    allocation_mw = sum(float(v) for v in standby["allocations_mw"].values())
    if not _approx(allocation_mw / 1000.0, float(standby["average_power_w"]), 0.005):
        errors.append("energy: standby allocations do not sum to average power")

    node = budgets["sensor_node_energy"]
    node_usable = (
        float(node["cell_nominal_v"])
        * float(node["cell_capacity_ah"])
        * float(node["usable_fraction"])
    )
    if not _approx(node_usable, float(node["usable_energy_wh"]), 0.01):
        errors.append("sensor node: usable energy mismatch")
    node_30d = float(node["average_power_budget_w"]) * 24.0 * float(node["required_standby_days"])
    if not _approx(node_30d, float(node["energy_30d_wh"]), 0.01):
        errors.append("sensor node: 30-day energy mismatch")
    if node_30d > node_usable:
        errors.append("sensor node: 30-day energy exceeds usable primary cell energy")
    if float(node["required_standby_days"]) < 30.0:
        errors.append("sensor node: required standby must be >= 30 days")

    # Thermal
    thermal = budgets["thermal"]
    resistance = 1.0 / (
        float(thermal["combined_h_w_m2_k"]) * float(thermal["effective_enclosure_area_m2"])
    )
    if not _approx(resistance, float(thermal["surface_thermal_resistance_k_per_w"]), 0.005):
        errors.append("thermal: surface resistance mismatch")
    hot_ambient_violation = False
    for mode, power in computed_power.items():
        if not _approx(power, float(thermal["internal_dissipation_w"][mode]), 0.05):
            errors.append(f"thermal: {mode} dissipation does not match power budget")
        rise = power * resistance
        if not _approx(rise, float(thermal["surface_rise_k"][mode]), 0.1):
            errors.append(f"thermal: {mode} surface rise mismatch")
        surface_55 = 55.0 + rise
        if not _approx(surface_55, float(thermal["surface_temp_c_at_55_ambient"][mode]), 0.1):
            errors.append(f"thermal: {mode} +55 C surface temperature mismatch")
        if surface_55 > 55.0:
            hot_ambient_violation = True
    if hot_ambient_violation and not bool(thermal["hot_ambient_derating_required"]):
        errors.append("thermal: +55 C surface exceedance not flagged for derating")
    if "OA-01" not in str(thermal["notes"]):
        errors.append("thermal: open action OA-01 missing from thermal notes")

    # DFM/PDR content checks
    dfm = (project_root / "02-architecture/dfm-dfa/dfm_dfa_plan.md").read_text(encoding="utf-8")
    for phrase in (
        "7075-T6",
        "PA-CF",
        "STL",
        "print-profile",
        "first-article",
        "DFM",
        "DFA",
        "traceability",
    ):
        if phrase.lower() not in dfm.lower():
            errors.append(f"dfm_dfa_plan.md: missing '{phrase}'")
    pdr = (project_root / "02-architecture/pdr/pdr_checklist.md").read_text(encoding="utf-8")
    if "PASS" not in pdr or "OA-01" not in pdr or "OA-04" not in pdr:
        errors.append("pdr_checklist.md: missing PASS result or open actions")
    if "- [ ]" in pdr:
        errors.append("pdr_checklist.md: unchecked boundary checklist item")
    if pdr.count("- [x]") < 8:
        errors.append("pdr_checklist.md: fewer than 8 checked boundary items")


def validate(project_root: Path) -> list[str]:
    errors: list[str] = []

    for relative in REQUIRED_P2_DOCS:
        path = project_root / relative
        if not path.is_file():
            errors.append(f"Missing required P2 document/data file: {relative}")
        elif path.stat().st_size == 0:
            errors.append(f"Empty required P2 document/data file: {relative}")

    required_dirs = (
        project_root / "02-architecture/system-architecture",
        project_root / "02-architecture/mechanical-architecture",
        project_root / "02-architecture/trade-studies",
        project_root / "02-architecture/electrical-architecture",
        project_root / "02-architecture/software-architecture",
        project_root / "02-architecture/icd",
        project_root / "02-architecture/state-machines",
        project_root / "02-architecture/emc",
        project_root / "02-architecture/dfm-dfa",
        project_root / "02-architecture/budgets",
        project_root / "02-architecture/traceability",
        project_root / "02-architecture/pdr",
    )
    for directory in required_dirs:
        if not directory.is_dir():
            errors.append(
                f"Missing P2 architecture directory: {directory.relative_to(project_root)}"
            )

    if errors:
        return errors

    for relative, headings in REQUIRED_HEADINGS.items():
        text = (project_root / relative).read_text(encoding="utf-8")
        for heading in headings:
            if heading not in text:
                errors.append(f"{relative}: missing required section '{heading}'")

    # Boundary: forbidden identifier tokens must not appear in backticked
    # identifiers in P2 markdown; exclusion narratives remain permitted.
    for relative in REQUIRED_P2_DOCS:
        if not relative.endswith(".md"):
            continue
        text = (project_root / relative).read_text(encoding="utf-8")
        for token in BACKTICK_RE.findall(text):
            if FORBIDDEN_IDENTIFIER_RE.search(token):
                errors.append(f"{relative}: forbidden backticked identifier '{token}'")

    state_markers = (
        project_root / "12-results-and-evidence/p2/p2_verification_summary.md"
    ).read_text(encoding="utf-8")
    if "P2 verification summary" not in state_markers:
        errors.append("p2_verification_summary.md: missing title marker")

    required_interlocks, state_ids = _validate_state_machines(project_root, errors)
    if state_ids and "RELEASED" not in state_ids:
        errors.append("state_machines.json: RELEASED state missing")
    if len(required_interlocks) < len(PG_REQUIRED_INTERLOCKS):
        errors.append("state_machines.json: too few required release interlocks")

    component_ids = _validate_component_traceability(project_root, errors)
    if component_ids:
        _validate_icd(project_root, component_ids, errors)
    _validate_emc(project_root, errors)
    _validate_budgets(project_root, errors)

    return errors


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--project-root",
        type=Path,
        default=PROJECT_ROOT,
        help="Project 02 root directory (defaults to the path derived from this script).",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    errors = validate(args.project_root)
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print("Architecture validation passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
