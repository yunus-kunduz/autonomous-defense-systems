"""P10 FMEA catalogue, fault-tree calculations, and safety trace helpers."""

from __future__ import annotations

import itertools
import math
from collections import Counter

from .models import FMEA_BANDS, BasicEvent, FailureMode, FaultTree, FaultTreeGate

FMEA_CATALOGUE: tuple[FailureMode, ...] = (
    FailureMode(
        id="FM-01",
        subsystem="Navigation",
        failure_mode="GNSS/RTK spoof, multipath, or jump accepted as valid state",
        effect="Wrong navigation/geofence/drop-zone position and unsafe guidance",
        severity=9,
        occurrence=6,
        detection=4,
        residual_occurrence=3,
        residual_detection=3,
        mitigation=(
            "Multi-sensor plausibility/innovation gating, RTK integrity checks, "
            "GNSS-denied degradation and operator health alert"
        ),
        safety_requirements=("SAF-002", "SAF-004"),
        evidence=(
            "12-results-and-evidence/p4/p4_results.md",
            "12-results-and-evidence/p5/p5_results.md",
            "12-results-and-evidence/p9/p9_monte_carlo_summary.csv",
        ),
        verification_status="EXTERNAL_VALIDATION_REQUIRED",
        residual_note="Host/reference gating evidence only; RF/GNSS hardware validation pending.",
    ),
    FailureMode(
        id="FM-02",
        subsystem="Sensors",
        failure_mode="Stale, missing, biased, or frozen sensor data marked valid",
        effect="False healthy state, degraded estimation, or unsafe mode selection",
        severity=8,
        occurrence=5,
        detection=5,
        residual_occurrence=3,
        residual_detection=3,
        mitigation=(
            "Per-sensor validity/age checks, health aggregation, fault injection, "
            "residual/consistency tests and conservative invalid handling"
        ),
        safety_requirements=("SAF-002", "SAF-003"),
        evidence=(
            "12-results-and-evidence/p4/p4_results.md",
            "12-results-and-evidence/p5/p5_results.md",
        ),
        verification_status="EXTERNAL_VALIDATION_REQUIRED",
        residual_note="Slow IMU bias/thermal behaviour (RISK-019/RISK-020) needs bench validation.",
    ),
    FailureMode(
        id="FM-03",
        subsystem="GNC",
        failure_mode="Flight-envelope protection fails to limit an unsafe command",
        effect="Airspeed, altitude, attitude, or load limit exceedance",
        severity=9,
        occurrence=4,
        detection=4,
        residual_occurrence=3,
        residual_detection=3,
        mitigation=(
            "Independent envelope limiter, protection flags visible to autonomy/HMI, "
            "closed-loop envelope and out-of-envelope scenarios"
        ),
        safety_requirements=("SAF-003", "SAF-008", "SAF-016"),
        evidence=(
            "12-results-and-evidence/p6/p6_results.md",
            "12-results-and-evidence/p9/p9_mil_results.csv",
        ),
        verification_status="EXTERNAL_VALIDATION_REQUIRED",
        residual_note="Simplified actuator dynamics and rate limits (RISK-022) remain.",
    ),
    FailureMode(
        id="FM-04",
        subsystem="GNC",
        failure_mode="Transition corridor criteria or abort-to-hover recovery fails",
        effect="Hybrid transition upset or loss of control",
        severity=9,
        occurrence=4,
        detection=4,
        residual_occurrence=3,
        residual_detection=3,
        mitigation=(
            "Corridor validation, nominal/abort transition state machine, "
            "P6 transition scenarios and P3 6-DOF reference plant"
        ),
        safety_requirements=("SAF-008",),
        evidence=(
            "12-results-and-evidence/p3/p3_results.md",
            "12-results-and-evidence/p6/p6_results.md",
            "12-results-and-evidence/p9/p9_mil_results.csv",
        ),
        verification_status="EXTERNAL_VALIDATION_REQUIRED",
        residual_note="Partner aerodynamic/propulsion validation and HIL transition test pending.",
    ),
    FailureMode(
        id="FM-05",
        subsystem="FMS",
        failure_mode="Energy reserve or wind/density model is optimistic",
        effect="Late return-to-base or reserve-floor breach",
        severity=8,
        occurrence=5,
        detection=4,
        residual_occurrence=3,
        residual_detection=3,
        mitigation=(
            "Reserve floor, worst-case return-leg wind/density assumptions, "
            "early RTB trigger, low-energy scenarios and Monte Carlo screening"
        ),
        safety_requirements=("SAF-007", "SAF-016"),
        evidence=(
            "12-results-and-evidence/p6/p6_results.md",
            "12-results-and-evidence/p7/p7_results.md",
            "12-results-and-evidence/p9/p9_monte_carlo_summary.csv",
        ),
        verification_status="EXTERNAL_VALIDATION_REQUIRED",
        residual_note="Turbulence/weather and propulsion efficiency validation pending.",
    ),
    FailureMode(
        id="FM-06",
        subsystem="FMS",
        failure_mode="Geofence/altitude-corridor monitor fails to predict or contain breach",
        effect="Airspace/geofence incursion",
        severity=8,
        occurrence=4,
        detection=4,
        residual_occurrence=2,
        residual_detection=2,
        mitigation=(
            "Predictive geofence monitor, containment priority over mission completion, "
            "failsafe integration and geofence-intrusion Monte Carlo trials"
        ),
        safety_requirements=("SAF-004", "SAF-016"),
        evidence=(
            "12-results-and-evidence/p6/p6_results.md",
            "12-results-and-evidence/p7/p7_results.md",
            "12-results-and-evidence/p9/p9_monte_carlo_summary.csv",
        ),
        verification_status="EXTERNAL_VALIDATION_REQUIRED",
        residual_note="Airspace data integrity and real-time geofence validation pending.",
    ),
    FailureMode(
        id="FM-07",
        subsystem="DAA",
        failure_mode="Traffic conflict not detected or avoidance manoeuvre too late",
        effect="Loss of separation or collision",
        severity=10,
        occurrence=4,
        detection=5,
        residual_occurrence=3,
        residual_detection=4,
        mitigation=(
            "CPA/alert/resolution logic, VLOS/BVLOS authority, operator countdown, "
            "traffic-conflict Monte Carlo and P7 DAA scenario"
        ),
        safety_requirements=("SAF-005",),
        evidence=(
            "12-results-and-evidence/p6/p6_results.md",
            "12-results-and-evidence/p7/p7_results.md",
            "12-results-and-evidence/p9/p9_monte_carlo_summary.csv",
        ),
        verification_status="EXTERNAL_VALIDATION_REQUIRED",
        residual_note="Real traffic/ADS-B/Remote ID latency and airspace integration pending.",
    ),
    FailureMode(
        id="FM-08",
        subsystem="Landing",
        failure_mode="Pad misidentification, occupancy, obstacle, or wind criteria missed",
        effect="Hard landing, collision, or landing over occupied area",
        severity=9,
        occurrence=4,
        detection=4,
        residual_occurrence=3,
        residual_detection=3,
        mitigation=(
            "RTK + visual-marker fusion, occupancy/obstacle scan, go-around/divert criteria, "
            "P6 landing scenarios and P9 MIL checks"
        ),
        safety_requirements=("SAF-009",),
        evidence=(
            "12-results-and-evidence/p4/p4_results.md",
            "12-results-and-evidence/p6/p6_results.md",
            "12-results-and-evidence/p9/p9_mil_results.csv",
        ),
        verification_status="EXTERNAL_VALIDATION_REQUIRED",
        residual_note="Pad sensor/lighting/obstacle field validation pending.",
    ),
    FailureMode(
        id="FM-09",
        subsystem="Actuation",
        failure_mode="Actuator saturation or jam during hover/transition",
        effect="Loss of control authority or unstable transition",
        severity=10,
        occurrence=5,
        detection=4,
        residual_occurrence=4,
        residual_detection=3,
        mitigation=(
            "Envelope protection, saturation management, explicit allocation and flags, "
            "actuator fault detection, HIL/Iron Bird procedures (planned)"
        ),
        safety_requirements=("SAF-003", "SAF-008", "SAF-009"),
        evidence=(
            "12-results-and-evidence/p4/p4_results.md",
            "12-results-and-evidence/p6/p6_results.md",
            "12-results-and-evidence/p9/p9_hil_iron_bird_procedures.md",
        ),
        verification_status="EXTERNAL_VALIDATION_REQUIRED",
        residual_note="HIL/Iron Bird actuator load, rate and jam tests are NOT_EXECUTED.",
    ),
    FailureMode(
        id="FM-10",
        subsystem="Datalink",
        failure_mode="Datalink loss, spoofing, or stale link-health state",
        effect="Undefined authority or delayed failsafe action",
        severity=8,
        occurrence=5,
        detection=5,
        residual_occurrence=3,
        residual_detection=3,
        mitigation=(
            "Deterministic link-health formula, loss timer, phase/energy-aware backup plan, "
            "authenticated command checks and failsafe tests"
        ),
        safety_requirements=("SAF-006", "SAF-018"),
        evidence=(
            "12-results-and-evidence/p7/p7_results.md",
            "12-results-and-evidence/p8/p8_results.md",
            "12-results-and-evidence/p9/p9_mil_results.csv",
        ),
        verification_status="EXTERNAL_VALIDATION_REQUIRED",
        residual_note="External datalink/GCS integration and jamming/penetration test pending.",
    ),
    FailureMode(
        id="FM-11",
        subsystem="Autonomy",
        failure_mode="Authority ambiguity or approval countdown executes wrong action",
        effect="Operator override lost or unintended default action",
        severity=8,
        occurrence=4,
        detection=4,
        residual_occurrence=2,
        residual_detection=2,
        mitigation=(
            "Explicit authority state machine, HITL/HOTL approval/countdown/default action, "
            "takeover/reclaim scenarios and fail-closed invalid handling"
        ),
        safety_requirements=("SAF-010", "SAF-016"),
        evidence=(
            "12-results-and-evidence/p7/p7_results.md",
            "12-results-and-evidence/p9/p9_mil_results.csv",
        ),
        verification_status="EXTERNAL_VALIDATION_REQUIRED",
        residual_note="Human-in-the-loop trial and avionics display latency measurement pending.",
    ),
    FailureMode(
        id="FM-12",
        subsystem="Test safety",
        failure_mode="Manual takeover or flight-termination chain unavailable or untested",
        effect="Inability to recover or terminate an unsafe test flight",
        severity=10,
        occurrence=4,
        detection=5,
        residual_occurrence=4,
        residual_detection=4,
        mitigation=(
            "Independent takeover/termination design, termination latch, authorised "
            "on-ground reset, P7/P8 host tests and planned HIL/Iron Bird/flight cards"
        ),
        safety_requirements=("SAF-012", "SAF-010"),
        evidence=(
            "12-results-and-evidence/p7/p7_results.md",
            "12-results-and-evidence/p8/p8_results.md",
            "12-results-and-evidence/p9/p9_hil_iron_bird_procedures.md",
        ),
        verification_status="EXTERNAL_VALIDATION_REQUIRED",
        residual_note="Physical termination chain and test-card rehearsal are NOT_EXECUTED.",
    ),
    FailureMode(
        id="FM-13",
        subsystem="Embedded software",
        failure_mode="Scheduler deadline miss, watchdog timeout, or output gate fails",
        effect="Stale/frozen actuator commands or uncontrolled output",
        severity=9,
        occurrence=4,
        detection=5,
        residual_occurrence=3,
        residual_detection=3,
        mitigation=(
            "Deterministic 100 ms scheduler, deadline/budget monitors, latched watchdog/output "
            "gate, static analysis and host SIL component replay"
        ),
        safety_requirements=("SAF-011",),
        evidence=(
            "12-results-and-evidence/p8/p8_results.md",
            "12-results-and-evidence/p9/p9_results.md",
        ),
        verification_status="EXTERNAL_VALIDATION_REQUIRED",
        residual_note="Target RTOS/IMA timing, hardware watchdog and HIL validation pending.",
    ),
    FailureMode(
        id="FM-14",
        subsystem="Failsafe",
        failure_mode="Unrecoverable fault selects an unsafe or airspace-violating action",
        effect="Controlled-flight loss or airspace incursion",
        severity=9,
        occurrence=4,
        detection=4,
        residual_occurrence=3,
        residual_detection=3,
        mitigation=(
            "Priority-based failsafe arbitration, geofence/energy constraints, "
            "rationale logging and deterministic worst-case scenarios"
        ),
        safety_requirements=("SAF-016", "SAF-004", "SAF-007"),
        evidence=(
            "12-results-and-evidence/p6/p6_results.md",
            "12-results-and-evidence/p7/p7_results.md",
            "12-results-and-evidence/p9/p9_mil_results.csv",
        ),
        verification_status="EXTERNAL_VALIDATION_REQUIRED",
        residual_note="Complex multi-fault hardware behaviour needs HIL/Iron Bird validation.",
    ),
    FailureMode(
        id="FM-15",
        subsystem="Configuration",
        failure_mode="Invalid configuration, calibration, or mass/CG accepted before arming",
        effect="Unsafe take-off or out-of-envelope flight",
        severity=8,
        occurrence=4,
        detection=3,
        residual_occurrence=2,
        residual_detection=2,
        mitigation=(
            "20-key schema validation, range/finite/version checks, config hash, "
            "arming interlock and invalid-config scenarios"
        ),
        safety_requirements=("SAF-013",),
        evidence=(
            "12-results-and-evidence/p8/p8_results.md",
            "12-results-and-evidence/p9/p9_results.md",
        ),
        verification_status="EXTERNAL_VALIDATION_REQUIRED",
        residual_note="Formal configuration management and calibration verification pending.",
    ),
    FailureMode(
        id="FM-16",
        subsystem="Logging",
        failure_mode="Event log loss, overwrite, or UTC/monotonic timestamp desync",
        effect="Incomplete evidence or unverifiable safety event sequence",
        severity=6,
        occurrence=4,
        detection=4,
        residual_occurrence=2,
        residual_detection=2,
        mitigation=(
            "Fixed 128-record log, critical-preserving replacement, UTC/monotonic fields, "
            "config hash/run ID and overflow counters"
        ),
        safety_requirements=("SAF-014",),
        evidence=(
            "12-results-and-evidence/p8/p8_results.md",
            "12-results-and-evidence/p9/p9_results.md",
        ),
        verification_status="EXTERNAL_VALIDATION_REQUIRED",
        residual_note="Tamper-evident storage and target nonvolatile media validation pending.",
    ),
    FailureMode(
        id="FM-17",
        subsystem="Power/EMC",
        failure_mode="Power, harness, EMC, or HAL upset causes actuator/sensor disturbance",
        effect="Simultaneous sensor/actuator corruption or unexpected reset",
        severity=9,
        occurrence=5,
        detection=5,
        residual_occurrence=4,
        residual_detection=4,
        mitigation=(
            "Power fault tests, HAL write/envelope checks, safe output on fault and "
            "planned Iron Bird EMC/power test procedures"
        ),
        safety_requirements=("SAF-015", "SAF-011"),
        evidence=(
            "12-results-and-evidence/p9/p9_hil_iron_bird_procedures.md",
            "12-results-and-evidence/p8/p8_results.md",
        ),
        verification_status="EXTERNAL_VALIDATION_REQUIRED",
        residual_note="Iron Bird/EMC bench evidence is NOT_EXECUTED; residual risk escalated.",
    ),
    FailureMode(
        id="FM-18",
        subsystem="Security",
        failure_mode="Command replay, tampering, wrong role, or stale command accepted",
        effect="Unauthorised mode change, override, or safety-action request",
        severity=9,
        occurrence=5,
        detection=5,
        residual_occurrence=2,
        residual_detection=2,
        mitigation=(
            "SHA-256/HMAC-SHA256, role/timestamp/nonce/replay checks, constant-time tag "
            "comparison, single-use approval IDs and termination latch"
        ),
        safety_requirements=("SAF-018", "SAF-010"),
        evidence=(
            "12-results-and-evidence/p8/p8_results.md",
            "12-results-and-evidence/p9/p9_results.md",
        ),
        verification_status="EXTERNAL_VALIDATION_REQUIRED",
        residual_note="Target crypto/TEE, key management, secure update and pen test pending.",
    ),
    FailureMode(
        id="FM-19",
        subsystem="HMI",
        failure_mode="Alert overload or suppression hides a critical safety alert",
        effect="Delayed or missed operator response",
        severity=8,
        occurrence=4,
        detection=4,
        residual_occurrence=3,
        residual_detection=3,
        mitigation=(
            "Severity priority, critical-preserving policy, noncritical cap, display latency "
            "cap and scripted operator benchmark"
        ),
        safety_requirements=("SAF-017", "SAF-005"),
        evidence=(
            "12-results-and-evidence/p7/p7_results.md",
            "12-results-and-evidence/p9/p9_mil_results.csv",
        ),
        verification_status="EXTERNAL_VALIDATION_REQUIRED",
        residual_note="Human-factors trial with representative operators/displays pending.",
    ),
    FailureMode(
        id="FM-20",
        subsystem="Civil cargo release",
        failure_mode="Friendly drop-zone false positive or occupied area not detected",
        effect="Civil cargo released over non-friendly or occupied area causing injury/damage",
        severity=10,
        occurrence=4,
        detection=5,
        residual_occurrence=2,
        residual_detection=3,
        mitigation=(
            "Pre-briefed site ID, RTK+marker mandatory multi-cue, occupancy/obstacle check, "
            "fail-closed interlocks, HITL two-step approval and P3/P4/P7 reference evidence"
        ),
        safety_requirements=("SAF-019", "SAF-020"),
        evidence=(
            "12-results-and-evidence/p3/p3_release_gate_matrix.csv",
            "12-results-and-evidence/p4/p4_results.md",
            "12-results-and-evidence/p7/p7_results.md",
            "12-results-and-evidence/p9/p9_hil_iron_bird_procedures.md",
        ),
        verification_status="EXTERNAL_VALIDATION_REQUIRED",
        residual_note="IB-04/FT-03 field/HIL release evidence is NOT_EXECUTED.",
    ),
    FailureMode(
        id="FM-21",
        subsystem="Civil cargo release",
        failure_mode="Second release or unlatched post-release mass/CG excursion",
        effect="Unexpected mass/CG shift, trim/control upset, or repeat release",
        severity=9,
        occurrence=3,
        detection=4,
        residual_occurrence=2,
        residual_detection=2,
        mitigation=(
            "Latched RELEASED state, single-use approval ID, P3 second-release inhibit case, "
            "mass-step simulation and post-release update requirements"
        ),
        safety_requirements=("SAF-021", "SAF-022"),
        evidence=(
            "12-results-and-evidence/p3/p3_release_gate_matrix.csv",
            "12-results-and-evidence/p3/p3_results.md",
            "12-results-and-evidence/p9/p9_hil_iron_bird_procedures.md",
        ),
        verification_status="EXTERNAL_VALIDATION_REQUIRED",
        residual_note="P9 cards IB-04/FT-03 tag SAF-022 but are NOT_EXECUTED; hardware release/latch test pending.",
    ),
    FailureMode(
        id="FM-22",
        subsystem="Scope boundary",
        failure_mode="Excluded weapon/effector/targeting interface introduced by scope drift",
        effect="Prohibited capability violation and loss of civil-product boundary",
        severity=10,
        occurrence=2,
        detection=4,
        residual_occurrence=1,
        residual_detection=1,
        mitigation=(
            "ADR-0001 scope, ICD/architecture review, P8 static scan, P9 AST boundary audit, "
            "P10 product-wide AST scan and release-checklist gate"
        ),
        safety_requirements=("SAF-001",),
        evidence=(
            "02-architecture/interfaces/ICD.md",
            "12-results-and-evidence/p8/p8_results.md",
            "12-results-and-evidence/p9/p9_boundary_scan.json",
        ),
        verification_status="REFERENCE_EVIDENCE",
        residual_note="Boundary checks are part of every phase gate; runtime/binary audit remains future.",
    ),
)


def validate_fmea_catalogue(modes: tuple[FailureMode, ...], safety_ids: set[str]) -> list[str]:
    """Validate unique FMEA ids and full safety-requirement coverage."""

    ids = [mode.id for mode in modes]
    if len(set(ids)) != len(ids):
        raise ValueError("FMEA ids must be unique")
    referenced = {req for mode in modes for req in mode.safety_requirements}
    missing = sorted(safety_ids - referenced)
    if missing:
        raise ValueError(f"FMEA does not reference safety requirements: {missing}")
    unknown = sorted(referenced - safety_ids)
    if unknown:
        raise ValueError(f"FMEA references unknown safety requirements: {unknown}")
    return sorted(referenced)


def fmea_summary(modes: tuple[FailureMode, ...] = FMEA_CATALOGUE) -> dict[str, object]:
    """Compute FMEA counts, means, worst cases, and band distributions."""

    initial_counts: Counter[str] = Counter({band: 0 for band in FMEA_BANDS})
    residual_counts: Counter[str] = Counter({band: 0 for band in FMEA_BANDS})
    for mode in modes:
        initial_counts[mode.initial_band] += 1
        residual_counts[mode.residual_band] += 1
    total_initial = sum(mode.initial_rpn for mode in modes)
    total_residual = sum(mode.residual_rpn for mode in modes)
    worst_initial = max(modes, key=lambda item: item.initial_rpn)
    worst_residual = max(modes, key=lambda item: item.residual_rpn)
    return {
        "failure_mode_count": len(modes),
        "initial_band_counts": {band: initial_counts[band] for band in FMEA_BANDS},
        "residual_band_counts": {band: residual_counts[band] for band in FMEA_BANDS},
        "total_initial_rpn": total_initial,
        "total_residual_rpn": total_residual,
        "mean_initial_rpn": round(total_initial / len(modes), 2),
        "mean_residual_rpn": round(total_residual / len(modes), 2),
        "overall_rpn_reduction_pct": round(
            100.0 * (total_initial - total_residual) / total_initial, 2
        ),
        "worst_initial": {
            "id": worst_initial.id,
            "initial_rpn": worst_initial.initial_rpn,
        },
        "worst_residual": {
            "id": worst_residual.id,
            "residual_rpn": worst_residual.residual_rpn,
        },
        "residual_high_or_critical": sorted(
            mode.id for mode in modes if mode.residual_band in {"HIGH", "CRITICAL"}
        ),
        "residual_high_external_tracked": all(
            mode.verification_status == "EXTERNAL_VALIDATION_REQUIRED"
            for mode in modes
            if mode.residual_band in {"HIGH", "CRITICAL"}
        ),
    }


def _evaluate_node(node_id: str, assignment: dict[str, bool], tree: FaultTree) -> bool:
    if node_id in assignment:
        return assignment[node_id]
    gate = tree.gate_map[node_id]
    values = [_evaluate_node(item, assignment, tree) for item in gate.inputs]
    if gate.gate_type == "AND":
        return all(values)
    return any(values)


def _validate_tree_graph(tree: FaultTree) -> None:
    """Reject cycles and unreachable basic events before Boolean analysis."""

    gate_map = tree.gate_map
    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(node_id: str) -> None:
        if node_id in visited:
            return
        if node_id in visiting:
            raise ValueError(f"Fault tree {tree.top_event_id}: cycle detected at {node_id}")
        visiting.add(node_id)
        if node_id in gate_map:
            for child in gate_map[node_id].inputs:
                visit(child)
        visiting.remove(node_id)
        visited.add(node_id)

    visit(tree.top_event_id)
    unreachable = sorted(set(tree.basic_event_ids) - visited)
    if unreachable:
        raise ValueError(f"Fault tree {tree.top_event_id}: unreachable basic events {unreachable}")


def _assignment_probability(assignment: dict[str, bool], basic_map: dict[str, BasicEvent]) -> float:
    probability = 1.0
    for event_id, value in assignment.items():
        p = basic_map[event_id].probability_per_hour
        probability *= p if value else (1.0 - p)
    return probability


def analyse_fault_tree(tree: FaultTree) -> dict[str, object]:
    """Exact Boolean enumeration: top probability, minimal cut sets and importance.

    Basic-event probabilities are treated as independent per-flight-hour allocations.
    The result is an engineering sensitivity model, not a field-reliability estimate.
    """

    _validate_tree_graph(tree)
    basic_ids = tree.basic_event_ids
    basic_map = tree.basic_event_map
    n_events = len(basic_ids)
    if n_events > 16:
        raise ValueError("Exact Boolean enumeration supports at most 16 basic events")

    top_probability = 0.0
    joint_true = [0.0 for _ in basic_ids]
    top_true_sets: set[frozenset[str]] = set()
    for bits in itertools.product((False, True), repeat=n_events):
        assignment = dict(zip(basic_ids, bits, strict=True))
        if _evaluate_node(tree.top_event_id, assignment, tree):
            probability = _assignment_probability(assignment, basic_map)
            top_probability += probability
            top_true_sets.add(
                frozenset(event_id for event_id, value in assignment.items() if value)
            )
            for index, event_id in enumerate(basic_ids):
                if assignment[event_id]:
                    joint_true[index] += probability

    if top_probability <= 0.0:
        raise ValueError(f"Fault tree {tree.top_event_id}: top event probability is zero")

    minimal_sets: list[frozenset[str]] = []
    for candidate in sorted(top_true_sets, key=lambda item: (len(item), sorted(item))):
        if not any(existing <= candidate for existing in minimal_sets):
            minimal_sets.append(candidate)
    cut_sets = sorted(
        (tuple(sorted(item)) for item in minimal_sets), key=lambda item: (len(item), item)
    )
    cut_set_rows: list[dict[str, object]] = []
    cut_probability_sum = 0.0
    for cut_set in cut_sets:
        probability = math.prod(basic_map[event_id].probability_per_hour for event_id in cut_set)
        cut_probability_sum += probability
        cut_set_rows.append(
            {
                "tree_id": tree.top_event_id,
                "top_event_id": tree.top_event_id,
                "cut_set": " + ".join(cut_set),
                "order": len(cut_set),
                "probability_per_hour": probability,
                "share_of_top_pct": round(100.0 * probability / top_probability, 4),
            }
        )

    importance_rows: list[dict[str, object]] = []
    for index, event in enumerate(tree.basic_events):
        p = event.probability_per_hour
        joint = joint_true[index]
        given_true = joint / p
        given_false = (top_probability - joint) / (1.0 - p)
        importance_rows.append(
            {
                "tree_id": tree.top_event_id,
                "basic_event_id": event.id,
                "description": event.description,
                "probability_per_hour": p,
                "conditional_probability_given_top": joint / top_probability,
                "top_probability_given_event": given_true,
                "top_probability_without_event": given_false,
                "birnbaum_importance": given_true - given_false,
            }
        )
    importance_rows.sort(key=lambda row: float(str(row["birnbaum_importance"])), reverse=True)
    return {
        "tree_id": tree.top_event_id,
        "title": tree.title,
        "basic_event_count": n_events,
        "gate_count": len(tree.gates),
        "minimal_cut_set_count": len(cut_set_rows),
        "minimum_cut_set_order": min(len(item) for item in cut_sets),
        "top_event_probability_per_hour": top_probability,
        "top_event_probability_per_million_hours": top_probability * 1_000_000.0,
        "cut_set_probability_sum_per_hour": cut_probability_sum,
        "cut_set_sum_ratio": cut_probability_sum / top_probability,
        "cut_sets": cut_set_rows,
        "importance": importance_rows,
    }


def _event(
    event_id: str,
    description: str,
    probability: float,
    controls: tuple[str, ...],
    safety_requirements: tuple[str, ...],
    evidence: tuple[str, ...],
) -> BasicEvent:
    return BasicEvent(
        id=event_id,
        description=description,
        probability_per_hour=probability,
        controls=controls,
        safety_requirements=safety_requirements,
        evidence=evidence,
    )


def build_loss_of_control_tree() -> FaultTree:
    """Fault tree for loss of control / unsafe trajectory (illustrative allocations)."""

    events = (
        _event(
            "BE-NAV-GNSS",
            "GNSS/RTK spoof or multipath accepted as valid navigation",
            2.0e-5,
            ("innovation gating", "RTK integrity/plausibility", "GNSS-denied degradation"),
            ("SAF-002", "SAF-004"),
            (
                "12-results-and-evidence/p4/p4_results.md",
                "12-results-and-evidence/p5/p5_results.md",
            ),
        ),
        _event(
            "BE-NAV-SENSOR",
            "Stale or biased sensor data slips past health monitoring",
            1.5e-5,
            ("validity/age checks", "health aggregation", "conservative invalid handling"),
            ("SAF-002", "SAF-003"),
            ("12-results-and-evidence/p4/p4_results.md",),
        ),
        _event(
            "BE-ENV-ENVELOPE",
            "Flight-envelope protection fails to limit unsafe command",
            8.0e-6,
            ("independent envelope limiter", "protection flags", "GNC scenarios"),
            ("SAF-003",),
            ("12-results-and-evidence/p6/p6_results.md",),
        ),
        _event(
            "BE-GNC-TRANSITION",
            "Transition corridor or abort-to-hover recovery fails",
            1.0e-5,
            ("corridor validation", "abort-to-hover state machine", "transition scenarios"),
            ("SAF-008",),
            ("12-results-and-evidence/p6/p6_results.md",),
        ),
        _event(
            "BE-ENERGY-MODEL",
            "Energy reserve or wind/density estimate is optimistic",
            1.2e-5,
            ("reserve floor", "worst-case wind/density assumptions", "early RTB"),
            ("SAF-007",),
            ("12-results-and-evidence/p6/p6_results.md",),
        ),
        _event(
            "BE-FAILSAFE-RTB",
            "Early-RTB trigger fails after optimistic energy estimate",
            2.0e-5,
            ("failsafe arbitration", "energy threshold checks", "low-energy scenarios"),
            ("SAF-007", "SAF-016"),
            ("12-results-and-evidence/p7/p7_results.md",),
        ),
        _event(
            "BE-ACT-JAM",
            "Actuator saturation/jam exceeds control allocation authority",
            1.2e-5,
            ("saturation management", "allocation limits", "HIL/Iron Bird procedures"),
            ("SAF-003", "SAF-008", "SAF-009"),
            ("12-results-and-evidence/p9/p9_hil_iron_bird_procedures.md",),
        ),
        _event(
            "BE-IMA-TIMING",
            "Scheduler deadline/budget fault not contained",
            6.0e-6,
            ("deterministic scheduler", "deadline/budget monitors", "timing-fault latch"),
            ("SAF-011",),
            ("12-results-and-evidence/p8/p8_results.md",),
        ),
        _event(
            "BE-HSS-WATCHDOG",
            "Watchdog/output gate fails after timing fault",
            8.0e-6,
            ("latched watchdog", "output gate", "reset/re-arm interlock"),
            ("SAF-011", "SAF-012"),
            ("12-results-and-evidence/p8/p8_results.md",),
        ),
        _event(
            "BE-POWER-EMC",
            "Power/harness/EMC upset disturbs sensors or actuators",
            1.8e-5,
            ("power fault handling", "HAL write/envelope checks", "Iron Bird EMC plan"),
            ("SAF-015",),
            ("12-results-and-evidence/p9/p9_hil_iron_bird_procedures.md",),
        ),
        _event(
            "BE-MAN-TAKEOVER",
            "Manual takeover or flight-termination chain unavailable",
            8.0e-6,
            ("independent takeover/termination", "latched termination", "on-ground reset"),
            ("SAF-012",),
            ("12-results-and-evidence/p8/p8_results.md",),
        ),
        _event(
            "BE-FAILSAFE-RECOVERY",
            "Unrecoverable fault selects unsafe recovery action",
            7.0e-6,
            ("priority arbitration", "geofence/energy constraints", "rationale logging"),
            ("SAF-016",),
            ("12-results-and-evidence/p7/p7_results.md",),
        ),
        _event(
            "BE-HMI-OVERLOAD",
            "Alert overload or suppression hides a critical alert",
            9.0e-6,
            ("critical-preserving policy", "severity priority", "latency cap"),
            ("SAF-017",),
            ("12-results-and-evidence/p7/p7_results.md",),
        ),
        _event(
            "BE-CREW-ACTION",
            "Operator fails to act on a correctly displayed critical alert",
            1.5e-5,
            ("HITL countdown", "default action", "scripted benchmark"),
            ("SAF-017", "SAF-010"),
            ("12-results-and-evidence/p7/p7_results.md",),
        ),
    )
    gates = (
        FaultTreeGate("G-NAV", "OR", ("BE-NAV-GNSS", "BE-NAV-SENSOR")),
        FaultTreeGate(
            "G-GUIDANCE",
            "OR",
            (
                "BE-ENV-ENVELOPE",
                "BE-GNC-TRANSITION",
                "G-ENERGY",
            ),
        ),
        FaultTreeGate("G-ENERGY", "AND", ("BE-ENERGY-MODEL", "BE-FAILSAFE-RTB")),
        FaultTreeGate("G-ACTUATION", "OR", ("BE-ACT-JAM", "G-IMA")),
        FaultTreeGate("G-IMA", "AND", ("BE-IMA-TIMING", "BE-HSS-WATCHDOG")),
        FaultTreeGate(
            "G-EXTERNAL",
            "OR",
            (
                "BE-POWER-EMC",
                "BE-MAN-TAKEOVER",
                "BE-FAILSAFE-RECOVERY",
                "G-HUMAN",
            ),
        ),
        FaultTreeGate("G-HUMAN", "AND", ("BE-HMI-OVERLOAD", "BE-CREW-ACTION")),
        FaultTreeGate("TOP-LOC", "OR", ("G-NAV", "G-GUIDANCE", "G-ACTUATION", "G-EXTERNAL")),
    )
    return FaultTree(
        top_event_id="TOP-LOC",
        title="Loss of control or unsafe trajectory in flight (illustrative per-hour allocation)",
        basic_events=events,
        gates=gates,
    )


def build_unintended_release_tree() -> FaultTree:
    """Fault tree for unintended civil cargo release (defense-in-depth barriers)."""

    events = (
        _event(
            "BE-ZONE-FALSE",
            "Friendly drop-zone false positive from stale/mismatched evidence",
            2.0e-5,
            ("site ID + RTK + marker multi-cue", "fail-closed cue handling"),
            ("SAF-019", "SAF-020"),
            ("12-results-and-evidence/p4/p4_results.md",),
        ),
        _event(
            "BE-APPROVAL-BYPASS",
            "HITL approval validation bypassed or replayed",
            1.5e-5,
            ("authenticated single-use approval ID", "nonce/replay checks", "two-step approval"),
            ("SAF-019", "SAF-020", "SAF-018"),
            (
                "12-results-and-evidence/p7/p7_results.md",
                "12-results-and-evidence/p8/p8_results.md",
            ),
        ),
        _event(
            "BE-INTERLOCK-FAIL",
            "Release envelope/occupancy/lock/health interlock fails open",
            1.0e-5,
            ("fail-closed release gate", "mandatory occupancy/lock/health checks"),
            ("SAF-019", "SAF-020"),
            ("12-results-and-evidence/p3/p3_release_gate_matrix.csv",),
        ),
        _event(
            "BE-SAFE-ARM-FAIL",
            "Physical safe/arm interlock permits release while SAFE/INHIBITED",
            8.0e-6,
            ("physical safe/arm interlock", "test isolation mode"),
            ("SAF-021",),
            ("12-results-and-evidence/p9/p9_hil_iron_bird_procedures.md",),
        ),
        _event(
            "BE-DRIVER-STUCK",
            "Dedicated cargo-release driver outputs spuriously",
            6.0e-6,
            ("fail-closed actuator driver", "release feedback/position check"),
            ("SAF-019", "SAF-021"),
            ("12-results-and-evidence/p9/p9_hil_iron_bird_procedures.md",),
        ),
        _event(
            "BE-LATCH-FAIL",
            "Post-release RELEASED latch allows a second release",
            8.0e-6,
            ("latched RELEASED state", "single-use approval", "second-release inhibit"),
            ("SAF-022",),
            ("12-results-and-evidence/p3/p3_release_gate_matrix.csv",),
        ),
        _event(
            "BE-BRIDGE-INJECT",
            "External bridge/telemetry path injects a release request",
            4.0e-6,
            ("status-only external bridges", "P9/P10 boundary audit", "no bridge command frame"),
            ("SAF-001", "SAF-018"),
            ("12-results-and-evidence/p9/p9_boundary_scan.json",),
        ),
        _event(
            "BE-FCC-GATE-BYPASS",
            "FCC-local release gate bypassed by an alternate path",
            5.0e-6,
            ("single FCC-local ADR-0002 gate", "architecture/ICD review", "AST/static scan"),
            ("SAF-001",),
            ("02-architecture/interfaces/ICD.md", "12-results-and-evidence/p8/p8_results.md"),
        ),
    )
    gates = (
        FaultTreeGate(
            "G-RELEASE-LOGIC",
            "AND",
            ("BE-ZONE-FALSE", "BE-APPROVAL-BYPASS", "BE-INTERLOCK-FAIL"),
        ),
        FaultTreeGate("G-PHYSICAL", "AND", ("BE-SAFE-ARM-FAIL", "BE-DRIVER-STUCK")),
        FaultTreeGate(
            "G-SECOND",
            "AND",
            ("BE-LATCH-FAIL", "BE-APPROVAL-BYPASS", "BE-INTERLOCK-FAIL"),
        ),
        FaultTreeGate("G-EXTERNAL", "AND", ("BE-BRIDGE-INJECT", "BE-FCC-GATE-BYPASS")),
        FaultTreeGate(
            "TOP-UNINTENDED-RELEASE",
            "OR",
            ("G-RELEASE-LOGIC", "G-PHYSICAL", "G-SECOND", "G-EXTERNAL"),
        ),
    )
    return FaultTree(
        top_event_id="TOP-UNINTENDED-RELEASE",
        title="Unintended civil cargo release outside verified friendly-zone safeguards",
        basic_events=events,
        gates=gates,
    )


def analyse_all_fault_trees() -> list[dict[str, object]]:
    """Analyse both P10 fault trees and return worked probability results."""

    return [
        analyse_fault_tree(build_loss_of_control_tree()),
        analyse_fault_tree(build_unintended_release_tree()),
    ]
