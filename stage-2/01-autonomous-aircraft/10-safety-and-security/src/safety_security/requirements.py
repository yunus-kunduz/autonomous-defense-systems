"""P10 safety-requirement validation records and GSN-style safety-case goals."""

from __future__ import annotations

import csv
from pathlib import Path

from .models import SafetyGoal, SafetyRequirementRecord

EXPECTED_SAFETY_IDS: tuple[str, ...] = tuple(f"SAF-{index:03d}" for index in range(1, 23))

P9_TEST_CARDS = "12-results-and-evidence/p9/p9_test_cards.csv"
P3_MATRIX = "12-results-and-evidence/p3/p3_release_gate_matrix.csv"
P3_RESULTS = "12-results-and-evidence/p3/p3_results.md"
P4_RESULTS = "12-results-and-evidence/p4/p4_results.md"
P5_RESULTS = "12-results-and-evidence/p5/p5_results.md"
P6_RESULTS = "12-results-and-evidence/p6/p6_results.md"
P7_RESULTS = "12-results-and-evidence/p7/p7_results.md"
P8_RESULTS = "12-results-and-evidence/p8/p8_results.md"
P9_RESULTS = "12-results-and-evidence/p9/p9_results.md"
P9_MIL = "12-results-and-evidence/p9/p9_mil_results.csv"
P9_MC = "12-results-and-evidence/p9/p9_monte_carlo_summary.csv"
P9_BOUNDARY = "12-results-and-evidence/p9/p9_boundary_scan.json"
P9_PROCEDURES = "12-results-and-evidence/p9/p9_hil_iron_bird_procedures.md"
ICD = "02-architecture/interfaces/ICD.md"

SAFETY_REQUIREMENTS: tuple[SafetyRequirementRecord, ...] = (
    SafetyRequirementRecord(
        id="SAF-001",
        summary=(
            "No weapon, effector, SMS target-data, LAR/fire-envelope, targeting, or "
            "firing/activation interface; architecture/ICD review confirms boundary each gate."
        ),
        parent_sys=("SYS-PLT-004",),
        software_requirements=("SWR-PLT-002", "SWR-PLT-003", "SWR-PLT-004"),
        evidence=(ICD, P8_RESULTS, P9_BOUNDARY),
        evidence_status="REFERENCE_EVIDENCE",
        external_validation_note=(
            "P2/P8/P9/P10 boundary checks cover repository artefacts; supplier, binary, "
            "runtime, and procurement audits remain external."
        ),
    ),
    SafetyRequirementRecord(
        id="SAF-002",
        summary=(
            "Invalid, stale, missing, or out-of-range sensor data is not used as valid; "
            "affected function is isolated/degraded and the operator is notified."
        ),
        parent_sys=("SYS-PLT-005", "SYS-NAV-001", "SYS-NAV-002", "SYS-NAV-003"),
        software_requirements=("SWR-SEN-002", "SWR-SEN-001", "SWR-EST-001", "SWR-EST-002"),
        evidence=(P4_RESULTS, P5_RESULTS, P9_MC),
        evidence_status="REFERENCE_EVIDENCE",
        external_validation_note=(
            "Reference sensor/fault models and reduced-order Monte Carlo only; thermal, "
            "vibration, and slow-bias hardware validation pending."
        ),
    ),
    SafetyRequirementRecord(
        id="SAF-003",
        summary=(
            "Flight-envelope protection limits or rejects unsafe commands independently "
            "of mission objectives and makes protection activation visible."
        ),
        parent_sys=("SYS-FMS-003", "SYS-FMS-005", "SYS-GNC-001"),
        software_requirements=("SWR-FMS-002", "SWR-GNC-001", "SWR-FMS-003"),
        evidence=(P6_RESULTS, P9_MIL),
        evidence_status="REFERENCE_EVIDENCE",
        external_validation_note=(
            "Reference closed-loop evidence with simplified actuator dynamics/rate limits; "
            "HIL and partner aerodynamic validation pending."
        ),
    ),
    SafetyRequirementRecord(
        id="SAF-004",
        summary=(
            "Predicted geofence or altitude-corridor breach warns and triggers containment/RTB; "
            "containment takes priority over mission completion."
        ),
        parent_sys=("SYS-FMS-007", "SYS-AUT-004"),
        software_requirements=("SWR-FMS-004", "SWR-AUT-002", "SWR-SEN-002", "SWR-FMS-003"),
        evidence=(P6_RESULTS, P7_RESULTS, P9_MC),
        evidence_status="REFERENCE_EVIDENCE",
        external_validation_note=(
            "Simulation/Monte Carlo evidence only; live airspace boundary data and "
            "hardware geofence behaviour require field validation."
        ),
    ),
    SafetyRequirementRecord(
        id="SAF-005",
        summary=(
            "Detect-and-avoid alerts produce a separation manoeuvre recommendation/command "
            "per authority mode with an operator intervention countdown."
        ),
        parent_sys=("SYS-NAV-004", "SYS-NAV-005", "SYS-FMS-006", "SYS-AUT-006"),
        software_requirements=("SWR-SIT-001", "SWR-FMS-004", "SWR-AUT-001"),
        evidence=(P6_RESULTS, P7_RESULTS, P9_MIL),
        evidence_status="REFERENCE_EVIDENCE",
        external_validation_note=(
            "Deterministic traffic scripts and scripted HMI; real ADS-B/Remote ID latency, "
            "airspace integration, and human factors remain external."
        ),
    ),
    SafetyRequirementRecord(
        id="SAF-006",
        summary=(
            "Datalink loss invokes a deterministic backup plan (hold, RTB, or pre-approved "
            "landing) within a bounded time and never leaves an undefined state."
        ),
        parent_sys=("SYS-AUT-003", "SYS-AUT-007"),
        software_requirements=("SWR-AUT-002", "SWR-FMS-005"),
        evidence=(P7_RESULTS, P9_MIL),
        evidence_status="REFERENCE_EVIDENCE",
        external_validation_note=(
            "Deterministic link-health model only; RF link budget, jamming, and external "
            "GCS/datalink integration tests pending."
        ),
    ),
    SafetyRequirementRecord(
        id="SAF-007",
        summary=(
            "Energy manager enforces a reserve floor and triggers early RTB using worst-case "
            "wind/density assumptions for the return leg."
        ),
        parent_sys=("SYS-FMS-004", "SYS-AUT-004"),
        software_requirements=("SWR-FMS-003", "SWR-AUT-002", "SWR-SEN-002"),
        evidence=(P3_RESULTS, P6_RESULTS, P7_RESULTS, P9_MC),
        evidence_status="REFERENCE_EVIDENCE",
        external_validation_note=(
            "Propulsion efficiency, turbulence, and real wind/density data validation pending."
        ),
    ),
    SafetyRequirementRecord(
        id="SAF-008",
        summary=(
            "Hover-to-wing and wing-to-hover transitions only occur inside the validated "
            "corridor; criteria failure triggers abort-to-hover or safe wing-borne recovery."
        ),
        parent_sys=("SYS-PLT-001", "SYS-PLT-002", "SYS-GNC-002"),
        software_requirements=("SWR-PLT-001", "SWR-GNC-002"),
        evidence=(P3_RESULTS, P6_RESULTS, P9_MIL),
        evidence_status="REFERENCE_EVIDENCE",
        external_validation_note=(
            "Reference 6-DOF/aero model and simulation only; partner aero/propulsion and "
            "HIL transition testing pending."
        ),
    ),
    SafetyRequirementRecord(
        id="SAF-009",
        summary=(
            "Landing aborts/go-arounds or diverts when pad alignment, occupancy/obstacle scan, "
            "precision lock, wind/gust, or confidence criteria are not satisfied."
        ),
        parent_sys=("SYS-GNC-003", "SYS-GNC-004", "SYS-GNC-005"),
        software_requirements=("SWR-GNC-003",),
        evidence=(P4_RESULTS, P6_RESULTS, P9_MIL),
        evidence_status="REFERENCE_EVIDENCE",
        external_validation_note=(
            "Pad sensor/lighting/obstacle field validation and HIL landing tests pending."
        ),
    ),
    SafetyRequirementRecord(
        id="SAF-010",
        summary=(
            "Authority transfer/reclaim is explicit; operator override/manual takeover takes "
            "precedence when valid, and expired approval countdown executes the default action."
        ),
        parent_sys=("SYS-GNC-006", "SYS-AUT-001", "SYS-AUT-002", "SYS-AUT-006", "SYS-HMI-002"),
        software_requirements=("SWR-MAN-001", "SWR-HMI-002", "SWR-FMS-005", "SWR-AUT-001"),
        evidence=(P7_RESULTS, P8_RESULTS, P9_MIL),
        evidence_status="REFERENCE_EVIDENCE",
        external_validation_note=(
            "Deterministic state-machine and host tests; human-in-the-loop and avionics "
            "control-panel validation pending."
        ),
    ),
    SafetyRequirementRecord(
        id="SAF-011",
        summary=(
            "Independent watchdog/supervisor detects missed deadlines, frozen components, or "
            "invalid health and places affected outputs in a defined safe state."
        ),
        parent_sys=("SYS-GNC-001", "SYS-OPS-001"),
        software_requirements=("SWR-GNC-001", "SWR-FMS-002", "SWR-ARC-002", "SWR-MAN-001"),
        evidence=(P8_RESULTS, P9_RESULTS),
        evidence_status="REFERENCE_EVIDENCE",
        external_validation_note=(
            "Host/reference C11 with simulated HAL; target RTOS/IMA timing, hardware watchdog, "
            "and HIL fault injection pending."
        ),
    ),
    SafetyRequirementRecord(
        id="SAF-012",
        summary=(
            "Manual takeover and flight termination are integrated into the test-safety chain "
            "with deterministic actuator safing and feedback; test cards verify before flight."
        ),
        parent_sys=("SYS-GNC-006", "SYS-OPS-001"),
        software_requirements=("SWR-MAN-001", "SWR-HMI-002", "SWR-ARC-002"),
        evidence=(P7_RESULTS, P8_RESULTS, P9_PROCEDURES),
        evidence_status="REFERENCE_EVIDENCE",
        external_validation_note=(
            "Host termination latch/reset tests complete; physical chain, bench/HIL/Iron Bird, "
            "and test-card rehearsal are NOT_EXECUTED."
        ),
    ),
    SafetyRequirementRecord(
        id="SAF-013",
        summary=(
            "Configuration, calibration, and mass/CG parameters are validated before arming; "
            "invalid or incompatible configuration prevents take-off."
        ),
        parent_sys=("SYS-PLT-003", "SYS-OPS-002"),
        software_requirements=(
            "SWR-ARC-003",
            "SWR-PLT-001",
            "SWR-ARC-001",
            "SWR-OPS-001",
            "SWR-OPS-002",
            "SWR-EMB-001",
        ),
        evidence=(P8_RESULTS, P9_RESULTS),
        evidence_status="REFERENCE_EVIDENCE",
        external_validation_note=(
            "20-key host schema/range/hash validation complete; formal configuration management "
            "and target calibration verification pending."
        ),
    ),
    SafetyRequirementRecord(
        id="SAF-014",
        summary=(
            "Telemetry/event evidence is UTC time-synchronised and protected against silent loss "
            "or overwrite; configuration hash and run metadata are recorded."
        ),
        parent_sys=("SYS-HMI-003", "SYS-OPS-002"),
        software_requirements=(
            "SWR-OPS-001",
            "SWR-ARC-001",
            "SWR-ARC-003",
            "SWR-OPS-002",
            "SWR-EMB-001",
        ),
        evidence=(P8_RESULTS, P9_RESULTS),
        evidence_status="REFERENCE_EVIDENCE",
        external_validation_note=(
            "Host log-priority/overflow tests and provenance manifests complete; tamper-evident "
            "nonvolatile storage and UTC source hardware validation pending."
        ),
    ),
    SafetyRequirementRecord(
        id="SAF-015",
        summary=(
            "Power, harness, actuator, EMC, and failsafe behaviour are specified and verified in "
            "an Iron Bird test programme before any field test; bench evidence only."
        ),
        parent_sys=("SYS-OPS-005",),
        software_requirements=("SWR-OPS-002",),
        evidence=(P9_PROCEDURES,),
        evidence_status="PROCEDURE_ONLY",
        external_validation_note=(
            "Iron Bird procedures IB-01..IB-05 are drafted and NOT_EXECUTED; no bench/EMC "
            "evidence exists. Escalated as release-blocking external action."
        ),
    ),
    SafetyRequirementRecord(
        id="SAF-016",
        summary=(
            "Unrecoverable faults select the lowest-risk available action within geofence/"
            "airspace constraints and log the decision and rationale."
        ),
        parent_sys=(
            "SYS-PLT-005",
            "SYS-NAV-002",
            "SYS-GNC-004",
            "SYS-AUT-004",
            "SYS-AUT-005",
        ),
        software_requirements=(
            "SWR-SEN-002",
            "SWR-EST-001",
            "SWR-GNC-003",
            "SWR-AUT-002",
            "SWR-FMS-003",
            "SWR-GNC-001",
        ),
        evidence=(P6_RESULTS, P7_RESULTS, P9_MIL),
        evidence_status="REFERENCE_EVIDENCE",
        external_validation_note=(
            "Deterministic single/dual-trigger scenarios and read-only P6 adapter; complex "
            "multi-fault hardware behaviour still requires HIL/Iron Bird validation."
        ),
    ),
    SafetyRequirementRecord(
        id="SAF-017",
        summary=(
            "Operator-facing alerts are prioritised and distinguishable by severity; critical "
            "alerts are not suppressed by normal mission messages."
        ),
        parent_sys=("SYS-AUT-005", "SYS-HMI-001"),
        software_requirements=("SWR-GNC-001", "SWR-SEN-002", "SWR-HMI-001"),
        evidence=(P7_RESULTS, P9_MIL),
        evidence_status="REFERENCE_EVIDENCE",
        external_validation_note=(
            "Scripted HMI benchmark only; representative operator workload, display latency, "
            "and human-factors trial pending."
        ),
    ),
    SafetyRequirementRecord(
        id="SAF-018",
        summary=(
            "Command, configuration, and update interfaces reject unauthenticated or stale "
            "inputs, and security events are visible to the supervisor/logging subsystem."
        ),
        parent_sys=("SYS-OPS-004",),
        software_requirements=("SWR-SEC-001",),
        evidence=(P8_RESULTS, P9_RESULTS),
        evidence_status="REFERENCE_EVIDENCE",
        external_validation_note=(
            "Host SHA-256/HMAC/role/nonce/replay/auth tests only; target crypto/TEE, key "
            "management, secure boot/update, and independent penetration test pending."
        ),
    ),
    SafetyRequirementRecord(
        id="SAF-019",
        summary=(
            "Civil cargo release occurs only over a verified friendly drop zone with "
            "authenticated HITL two-step approval, valid envelope, clear occupancy, valid "
            "lock/mass/CG, no critical health fault, and physical safe/arm; else inhibited."
        ),
        parent_sys=("SYS-PLT-004", "SYS-PLT-007", "SYS-PLT-008"),
        software_requirements=(
            "SWR-PLT-002",
            "SWR-PLT-003",
            "SWR-PLT-004",
            "SWR-PLT-005",
            "SWR-AUT-001",
        ),
        evidence=(P3_RESULTS, P3_MATRIX, P4_RESULTS, P7_RESULTS, P9_PROCEDURES),
        evidence_status="REFERENCE_EVIDENCE",
        external_validation_note=(
            "Reference gate matrix/sensor/authority tests complete; IB-04 and FT-03 HIL/flight "
            "release-gate execution is NOT_EXECUTED."
        ),
    ),
    SafetyRequirementRecord(
        id="SAF-020",
        summary=(
            "Missing, stale, ambiguous, mismatched, or low-confidence friendly-zone evidence, "
            "invalid authority/datalink, or unknown cargo/occupancy state is fail-closed."
        ),
        parent_sys=("SYS-PLT-004", "SYS-PLT-007", "SYS-PLT-008"),
        software_requirements=(
            "SWR-PLT-002",
            "SWR-PLT-003",
            "SWR-PLT-004",
            "SWR-PLT-005",
            "SWR-AUT-001",
        ),
        evidence=(P3_MATRIX, P4_RESULTS, P7_RESULTS, P9_PROCEDURES),
        evidence_status="REFERENCE_EVIDENCE",
        external_validation_note=(
            "P3 30-case matrix and P4 mandatory-cue tests show fail-closed reference behaviour; "
            "HIL/flight execution and spoof-field validation pending."
        ),
    ),
    SafetyRequirementRecord(
        id="SAF-021",
        summary=(
            "Cargo-release actuator has a physical safe/arm interlock and dedicated test "
            "isolation mode; no ground/test release without deliberate arm and authenticated "
            "approval."
        ),
        parent_sys=("SYS-PLT-006", "SYS-PLT-008"),
        software_requirements=("SWR-PLT-002", "SWR-PLT-005", "SWR-PLT-004", "SWR-AUT-001"),
        evidence=(P3_MATRIX, P9_PROCEDURES),
        evidence_status="REFERENCE_EVIDENCE",
        external_validation_note=(
            "Reference release-gate states and planned IB-04/FT-03 procedures only; physical "
            "safe/arm hardware inspection/test is NOT_EXECUTED."
        ),
    ),
    SafetyRequirementRecord(
        id="SAF-022",
        summary=(
            "After release, mass/CG/energy and flight-envelope limits update before manoeuvring; "
            "a second release is latched out until reset/new approval; release state is logged."
        ),
        parent_sys=("SYS-PLT-009",),
        software_requirements=("SWR-PLT-006",),
        evidence=(P3_RESULTS, P3_MATRIX, P9_PROCEDURES),
        evidence_status="REFERENCE_EVIDENCE",
        external_validation_note=(
            "P3 mass-step and second-release inhibit reference cases exist and P9 cards IB-04/FT-03 "
            "tag SAF-022 (both NOT_EXECUTED); hardware latch/logging validation remains external."
        ),
    ),
)

SAFETY_GOALS: tuple[SafetyGoal, ...] = (
    SafetyGoal(
        id="G1",
        title="Product scope and excluded-interface boundary are preserved",
        claim=(
            "The product baseline defines and implements only unarmed civil/industrial "
            "interfaces; no weapon/effector/SMS/LAR/targeting/firing interface exists."
        ),
        strategy=(
            "Argue by architecture/ICD inspection, executable-identifier scans, and "
            "phase-gate boundary audits."
        ),
        safety_requirements=("SAF-001",),
        evidence=(ICD, P8_RESULTS, P9_BOUNDARY),
        residual_note=(
            "Repository checks only; supplier/binary/runtime procurement audits remain external."
        ),
    ),
    SafetyGoal(
        id="G2",
        title="Flight safety controls contain navigation, envelope, energy, and transition hazards",
        claim=(
            "Sensor validity, envelope protection, geofence containment, energy reserve, "
            "transition corridor, and landing criteria provide fail-closed reference controls."
        ),
        strategy=(
            "Argue by deterministic MIL/closed-loop scenarios, fault injection, Monte Carlo "
            "screening, and inspection of the fault-gate logic."
        ),
        safety_requirements=("SAF-002", "SAF-003", "SAF-004", "SAF-007", "SAF-008", "SAF-009"),
        evidence=(
            P3_RESULTS,
            P4_RESULTS,
            P5_RESULTS,
            P6_RESULTS,
            P7_RESULTS,
            P9_MIL,
            P9_MC,
        ),
        residual_note=(
            "Reference models only; partner aero data, actuator dynamics/rate limits, "
            "HIL/Iron Bird, and field weather/pad validation remain open."
        ),
    ),
    SafetyGoal(
        id="G3",
        title="Traffic and failsafe arbitration hazards are controlled",
        claim=(
            "DAA alerts/avoidance and lowest-risk failsafe actions operate within authority, "
            "energy, and geofence constraints without an effector interface."
        ),
        strategy=(
            "Argue by P6/P7 scenario evidence, priority arbitration tests, and P9 MIL/Monte "
            "Carlo checks."
        ),
        safety_requirements=("SAF-005", "SAF-016"),
        evidence=(P6_RESULTS, P7_RESULTS, P9_MIL, P9_MC),
        residual_note=(
            "Traffic, multi-fault, and airspace integration behaviour needs real sensors, "
            "HIL/Iron Bird, and airspace approval."
        ),
    ),
    SafetyGoal(
        id="G4",
        title="Datalink, authority, takeover, and termination hazards are controlled",
        claim=(
            "Datalink loss, authority transfer, manual takeover, and termination follow "
            "deterministic, explicit, fail-closed rules with testable host reference evidence."
        ),
        strategy=(
            "Argue by deterministic authority/failsafe scenarios, host termination-latch "
            "tests, and planned HIL/Iron Bird/flight card baseline."
        ),
        safety_requirements=("SAF-006", "SAF-010", "SAF-012"),
        evidence=(P7_RESULTS, P8_RESULTS, P9_MIL, P9_PROCEDURES),
        residual_note=(
            "External GCS/datalink, physical termination chain, and bench/HIL/Iron Bird "
            "cards remain NOT_EXECUTED."
        ),
    ),
    SafetyGoal(
        id="G5",
        title="Embedded timing, configuration, logging, and power/EMC hazards are controlled",
        claim=(
            "Deterministic scheduling/watchdog gating, configuration validation, critical-"
            "preserving logs, and planning for power/EMC verification provide defined safe states."
        ),
        strategy=(
            "Argue by host/reference C11 strict build, static analysis, C tests/scenarios, "
            "host coverage, provenance manifest, and Iron Bird procedure baseline."
        ),
        safety_requirements=("SAF-011", "SAF-013", "SAF-014", "SAF-015"),
        evidence=(P8_RESULTS, P9_RESULTS, P9_PROCEDURES),
        residual_note=(
            "Target RTOS/IMA timing/hardware watchdog, formal CM/nonvolatile media, and "
            "Iron Bird power/EMC evidence are absent; SAF-015 is procedure-only."
        ),
    ),
    SafetyGoal(
        id="G6",
        title="Command, configuration, and update security boundary is fail-closed",
        claim=(
            "Host/reference authentication rejects missing, stale, replayed, wrong-role, or "
            "tampered commands and records security events; external bridges are status-only."
        ),
        strategy=(
            "Argue by NIST/RFC crypto vectors, command-auth scenarios, P9 host SIL and AST "
            "boundary audit, plus P10 threat-model assessment."
        ),
        safety_requirements=("SAF-018",),
        evidence=(P8_RESULTS, P9_RESULTS, P9_BOUNDARY),
        residual_note=(
            "Target crypto/TEE, key management, secure boot/update, signed supply chain, and "
            "independent penetration testing remain open external actions."
        ),
    ),
    SafetyGoal(
        id="G7",
        title="Operator alerts and civil relief cargo release remain fail-closed",
        claim=(
            "Critical alerts are preserved, and civil relief cargo release is possible only "
            "through the single FCC-local ADR-0002 gate over a verified friendly drop zone "
            "with authenticated HITL approval, interlocks, physical safe/arm, and release latch."
        ),
        strategy=(
            "Argue by P3 release-gate matrix, P4 mandatory-cue/payload tests, P7 HMI/authority "
            "tests, P9 procedure baseline, and P10 product boundary audit."
        ),
        safety_requirements=("SAF-017", "SAF-019", "SAF-020", "SAF-021", "SAF-022"),
        evidence=(P3_MATRIX, P3_RESULTS, P4_RESULTS, P7_RESULTS, P9_PROCEDURES),
        residual_note=(
            "HITL/HIL/Iron Bird/field release and latch verification, human-factors trials, "
            "and physical cargo-release hardware validation remain external/open (SAF-022 is "
            "tagged by NOT_EXECUTED IB-04/FT-03)."
        ),
    ),
)


def read_traceability_safety_ids(project_root: Path) -> set[str]:
    """Read all safety requirement ids referenced by the P1 traceability CSV."""

    path = project_root / "00-program-management" / "traceability" / "traceability_matrix.csv"
    ids: set[str] = set()
    with path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            for token in row["safety_requirements"].split(";"):
                token = token.strip()
                if token.startswith("SAF-"):
                    ids.add(token)
    return ids


def read_p9_card_requirements(project_root: Path) -> dict[str, tuple[str, ...]]:
    """Map safety requirement id -> P9 test card ids that explicitly reference it."""

    path = project_root / P9_TEST_CARDS
    mapping: dict[str, list[str]] = {}
    with path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            for token in row["requirements"].split(";"):
                token = token.strip()
                if token.startswith("SAF-"):
                    mapping.setdefault(token, []).append(row["test_id"])
    return {key: tuple(sorted(value)) for key, value in mapping.items()}


def validate_safety_catalogue(
    project_root: Path,
    records: tuple[SafetyRequirementRecord, ...] = SAFETY_REQUIREMENTS,
    goals: tuple[SafetyGoal, ...] = SAFETY_GOALS,
) -> list[str]:
    """Return consistency/evidence errors for the P10 safety-requirement/goal catalogue."""

    errors: list[str] = []
    ids = [record.id for record in records]
    if len(set(ids)) != len(ids):
        errors.append("Safety requirement ids must be unique")
    if set(ids) != set(EXPECTED_SAFETY_IDS):
        missing = sorted(set(EXPECTED_SAFETY_IDS) - set(ids))
        extra = sorted(set(ids) - set(EXPECTED_SAFETY_IDS))
        errors.append(f"Safety requirement id mismatch: missing={missing}, extra={extra}")

    traceability_ids = read_traceability_safety_ids(project_root)
    if traceability_ids != set(EXPECTED_SAFETY_IDS):
        errors.append(
            "Traceability safety ids differ from SAF-001..SAF-022: "
            f"missing={sorted(set(EXPECTED_SAFETY_IDS) - traceability_ids)}, "
            f"extra={sorted(traceability_ids - set(EXPECTED_SAFETY_IDS))}"
        )

    for record in records:
        for relative in record.evidence:
            if not (project_root / relative).exists():
                errors.append(f"{record.id}: missing evidence path {relative}")

    goal_ids = [goal.id for goal in goals]
    if len(set(goal_ids)) != len(goal_ids):
        errors.append("Safety goal ids must be unique")
    covered = {req for goal in goals for req in goal.safety_requirements}
    if covered != set(EXPECTED_SAFETY_IDS):
        errors.append(
            "Safety goals do not cover all safety requirements: "
            f"missing={sorted(set(EXPECTED_SAFETY_IDS) - covered)}"
        )
    for goal in goals:
        for relative in goal.evidence:
            if not (project_root / relative).exists():
                errors.append(f"{goal.id}: missing evidence path {relative}")
    return errors


def safety_validation_summary(
    project_root: Path,
    records: tuple[SafetyRequirementRecord, ...] = SAFETY_REQUIREMENTS,
    goals: tuple[SafetyGoal, ...] = SAFETY_GOALS,
) -> dict[str, object]:
    """Compute coverage, evidence, P9 card, and safety-goal summary metrics."""

    p9_cards = read_p9_card_requirements(project_root)
    reference_count = sum(1 for record in records if record.evidence_status == "REFERENCE_EVIDENCE")
    procedure_count = sum(1 for record in records if record.evidence_status == "PROCEDURE_ONLY")
    card_covered = [record.id for record in records if p9_cards.get(record.id)]
    missing_card_ids = sorted(set(EXPECTED_SAFETY_IDS) - set(card_covered))
    all_evidence_paths = sorted({path for record in records for path in record.evidence})
    external_count = len(records)
    return {
        "requirement_count": len(records),
        "traceability_coverage_rate": 1.0
        if read_traceability_safety_ids(project_root) == set(EXPECTED_SAFETY_IDS)
        else 0.0,
        "evidence_paths_checked": len(all_evidence_paths),
        "reference_evidenced_count": reference_count,
        "procedure_only_count": procedure_count,
        "reference_coverage_rate": reference_count / len(records),
        "reference_coverage_pct": round(100.0 * reference_count / len(records), 2),
        "external_validation_tracked_count": external_count,
        "p9_explicit_card_covered_count": len(card_covered),
        "p9_explicit_card_coverage_pct": round(100.0 * len(card_covered) / len(records), 2),
        "p9_card_gap_ids": missing_card_ids,
        "safety_goal_count": len(goals),
        "safety_goals_supported": len(goals),
        "goal_requirement_union_count": len(
            {req for goal in goals for req in goal.safety_requirements}
        ),
        "p9_cards_by_safety_requirement": {
            record.id: p9_cards.get(record.id, ()) for record in records
        },
    }
