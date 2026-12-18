"""Requirement-traceable P9 test cards and planned HIL/Iron Bird/flight procedures."""

from __future__ import annotations

from typing import Protocol

from gnc_fms.scenarios import build_scenario_catalogue as build_p6_catalogue
from mission_autonomy.scenarios import build_scenario_catalogue as build_p7_catalogue

from .models import TestCard


class _ScenarioDefinition(Protocol):
    @property
    def name(self) -> str: ...

    @property
    def description(self) -> str: ...


P9_REQUIREMENTS: tuple[str, ...] = (
    "SYS-PLT-004",
    "SYS-PLT-006",
    "SYS-PLT-008",
    "SYS-PLT-009",
    "SYS-NAV-002",
    "SYS-NAV-003",
    "SYS-NAV-005",
    "SYS-FMS-001",
    "SYS-FMS-004",
    "SYS-FMS-007",
    "SYS-FMS-008",
    "SYS-GNC-001",
    "SYS-GNC-002",
    "SYS-GNC-003",
    "SYS-GNC-004",
    "SYS-GNC-006",
    "SYS-AUT-001",
    "SYS-AUT-002",
    "SYS-AUT-003",
    "SYS-AUT-004",
    "SYS-AUT-005",
    "SYS-HMI-001",
    "SYS-HMI-002",
    "SYS-OPS-001",
    "SYS-OPS-002",
    "SYS-OPS-003",
    "SYS-OPS-005",
    "SWR-ARC-002",
    "SWR-EMB-001",
    "SWR-FMS-003",
    "SWR-FMS-004",
    "SWR-GNC-002",
    "SWR-AUT-001",
    "SWR-AUT-002",
    "SWR-MAN-001",
    "SWR-SEC-001",
    "SWR-OPS-002",
    "SAF-001",
    "SAF-004",
    "SAF-005",
    "SAF-006",
    "SAF-007",
    "SAF-009",
    "SAF-011",
    "SAF-012",
    "SAF-015",
    "SAF-018",
    "SAF-019",
    "SAF-021",
    "SAF-022",
)

P6_META: dict[str, tuple[tuple[str, ...], str]] = {
    "nominal_route": (
        ("SYS-FMS-001", "SYS-GNC-001", "SWR-FMS-001", "SWR-FMS-002", "SAF-003"),
        "Nominal hover-to-wing transition, 4D route guidance, and envelope-protected arrival checks.",
    ),
    "crosswind_route": (
        ("SYS-FMS-005", "SYS-NAV-002", "SWR-FMS-003", "SAF-003"),
        "Crosswind/gust route tracking and wind-compensated energy/guidance margin checks.",
    ),
    "geofence_containment": (
        ("SYS-FMS-007", "SWR-FMS-004", "SAF-004"),
        "Predicted geofence breach warning and containment priority over mission completion.",
    ),
    "low_energy_rtb": (
        ("SYS-FMS-004", "SWR-FMS-003", "SAF-007"),
        "Reserve floor and early-RTB trigger before mission completion under low initial energy.",
    ),
    "traffic_daa_avoid": (
        ("SYS-NAV-005", "SWR-SIT-001", "SAF-005"),
        "Traffic CPA alert and separation-vector override without any effector interface.",
    ),
    "envelope_limits": (
        ("SYS-GNC-001", "SWR-FMS-002", "SAF-003"),
        "Out-of-envelope altitude/speed command is limited with visible protection flags.",
    ),
    "nav_invalid_failsafe": (
        ("SYS-NAV-003", "SAF-002"),
        "Invalid navigation solution produces deterministic hold/failsafe rather than unsafe guidance.",
    ),
    "transition_nominal": (
        ("SYS-GNC-002", "SWR-GNC-002", "SAF-008"),
        "Hover-to-wing transition remains inside the approved corridor with monotonic blend.",
    ),
    "transition_abort": (
        ("SYS-GNC-002", "SWR-GNC-002", "SAF-008"),
        "Failed transition criteria trigger abort-to-hover and safe recovery.",
    ),
    "landing_nominal": (
        ("SYS-GNC-003", "SWR-GNC-003", "SAF-009"),
        "Precision pad alignment, glide-slope tracking, touchdown, and telemetry checks.",
    ),
    "landing_go_around_occupied": (
        ("SYS-GNC-004", "SWR-GNC-003", "SAF-009"),
        "Occupied pad triggers go-around with recovery site and HMI landing status.",
    ),
    "landing_go_around_wind": (
        ("SYS-GNC-004", "SWR-GNC-003", "SYS-PLT-005", "SAF-009"),
        "Wind/gust limit exceedance triggers go-around instead of continued approach.",
    ),
    "landing_divert_unavailable": (
        ("SYS-GNC-004", "SWR-GNC-003", "SAF-009"),
        "Unavailable landing site triggers divert/recovery decision and status reporting.",
    ),
}

P7_META: dict[str, tuple[tuple[str, ...], str]] = {
    "mission_nominal": (
        ("SYS-AUT-001", "SYS-FMS-008", "SWR-FMS-005", "SWR-AUT-001"),
        "Nominal phase progression, task/resource allocation, and civil mission status checks.",
    ),
    "hitl_approval_approved": (
        ("SYS-AUT-002", "SWR-AUT-001", "SAF-010"),
        "HITL approval list and authenticated two-step approval path transition to approved state.",
    ),
    "hitl_countdown_expired": (
        ("SYS-AUT-002", "SWR-AUT-001", "SAF-010"),
        "Approval countdown expiry executes the pre-declared default action deterministically.",
    ),
    "authority_transfer_reclaim": (
        ("SYS-AUT-002", "SWR-AUT-001", "SAF-010"),
        "Explicit authority transfer and reclaim preserves operator precedence and state consistency.",
    ),
    "authority_invalid_failsafe": (
        ("SYS-AUT-002", "SYS-AUT-005", "SAF-016"),
        "Invalid authority input selects a fail-safe state and logs the rationale.",
    ),
    "datalink_loss_rtb": (
        ("SYS-AUT-003", "SWR-AUT-002", "SAF-006"),
        "Datalink loss selects deterministic RTB backup plan without requiring connectivity.",
    ),
    "datalink_loss_energy_low": (
        ("SYS-AUT-003", "SWR-AUT-002", "SAF-006", "SAF-007"),
        "Datalink loss with low energy selects the lowest-risk pre-approved landing action.",
    ),
    "energy_emergency_land": (
        ("SYS-AUT-004", "SWR-AUT-002", "SAF-016"),
        "Critical energy reserve outranks early return and selects emergency landing.",
    ),
    "weather_geofence_priority": (
        ("SYS-AUT-004", "SWR-AUT-002", "SAF-004"),
        "Geofence containment priority outranks weather RTB while both triggers are logged.",
    ),
    "daa_avoid_bvlos": (
        ("SYS-AUT-006", "SYS-NAV-005", "SAF-005"),
        "BVLOS traffic conflict executes DAA avoid with autonomous authority and recommendation only.",
    ),
    "landing_go_around": (
        ("SYS-GNC-004", "SWR-AUT-002", "SAF-009"),
        "Landing go-around criterion triggers recovery backup site and HMI status.",
    ),
    "manual_takeover_termination": (
        ("SYS-GNC-006", "SWR-MAN-001", "SAF-010", "SAF-012"),
        "Manual takeover, validated termination, actuator safing, rejected bad reset, and ground reset.",
    ),
    "fleet_sharing_civil_standalone": (
        ("SYS-AUT-007", "SYS-FMS-008", "SWR-FMS-005"),
        "Civil fleet sharing degrades safely to standalone without safety impact.",
    ),
    "hmi_benchmark_alerts": (
        ("SYS-HMI-001", "SYS-HMI-002", "SWR-HMI-001", "SWR-HMI-002", "SAF-017"),
        "Scripted alert benchmark verifies priority preservation, latency, and two-action commands.",
    ),
}


def mil_test_id(suite: str, scenario_name: str) -> str:
    """Return the stable P9 MIL test identifier for a P6/P7 scenario."""

    return f"MIL-{suite}-{scenario_name.upper().replace('_', '-')}"


def _mil_card(definition: _ScenarioDefinition, suite: str) -> TestCard:
    metadata = P6_META if suite == "P6" else P7_META
    requirements, purpose = metadata[definition.name]
    test_id = mil_test_id(suite, definition.name)
    return TestCard(
        test_id=test_id,
        title=f"{suite} deterministic scenario: {definition.name}",
        level="MIL",
        requirements=requirements,
        purpose=purpose,
        preconditions=(
            f"{suite} reference package installed in the verification environment",
            "Deterministic seed and scenario definition loaded from the package catalogue",
            "No hardware, HAL bench, or flight asset is claimed",
        ),
        steps=(
            "Load the package scenario catalogue and select the named scenario by exact name",
            "Execute the deterministic closed-loop or discrete-event scenario runner",
            "Capture step count, event count, metrics, checks, and source digest provenance",
            "Compare all scenario checks with the expected pass criteria and archive the result",
        ),
        pass_criteria=(
            "Runner completes without exception and returns the expected scenario name",
            "Scenario metrics report all_checks_pass=true and every named check is true",
            "Evidence includes tool versions, seed, scenario count, and source digest",
        ),
        abort_criteria=(
            "Runner raises an exception or times out",
            "Any scenario check is false or missing",
            "Evidence provenance is incomplete or the result is mislabelled as HIL/flight",
        ),
        notes=f"Scenario description: {definition.description}",
    )


def _sil_cards() -> tuple[TestCard, ...]:
    common_pre = (
        "Host GCC toolchain and GNU Make available",
        "P8 C11 library and harness build reproducibly from source",
        "Simulated HAL only; no target hardware, HIL, or flight test is claimed",
    )
    return (
        TestCard(
            test_id="SIL-P8-UNIT",
            title="P8 C11 unit tests for config, scheduler, watchdog, health, security, log, and HAL",
            level="SIL",
            requirements=(
                "SWR-ARC-002",
                "SWR-ARC-003",
                "SWR-EMB-001",
                "SWR-SEC-001",
                "SWR-MAN-001",
                "SAF-011",
                "SAF-013",
                "SAF-014",
                "SAF-018",
            ),
            purpose="Host software-component verification of the P8 C11 flight-software library.",
            preconditions=common_pre,
            steps=(
                "Build all P8 library objects and test binaries with strict warnings enabled",
                "Run the deterministic C unit-test binary",
                "Parse the check/failure summary and capture the exit code",
            ),
            pass_criteria=(
                "Build and test process exit with code 0",
                "C unit-test summary reports zero failures and at least 900 checks",
            ),
            abort_criteria=(
                "Build fails or compiler diagnostics are suppressed",
                "Any C check fails or the test binary does not terminate deterministically",
            ),
            notes="Host/reference SIL component test; not DO-178C qualification, target execution, or MC/DC.",
        ),
        TestCard(
            test_id="SIL-P8-SCENARIOS",
            title="P8 deterministic system scenarios and schedule/watchdog/HAL/log cross-check",
            level="SIL",
            requirements=(
                "SYS-OPS-001",
                "SWR-ARC-002",
                "SWR-EMB-001",
                "SAF-011",
                "SAF-014",
            ),
            purpose="Host integration of scheduler, watchdog, health, HAL, and event log through scenarios.",
            preconditions=common_pre,
            steps=(
                "Run the P8 scenario binary with the validated configuration file",
                "Parse the JSON payload and enumerate all 12 scenarios",
                "Cross-check nominal dispatch count, overrun, heartbeat, timeout, and boundary metrics",
            ),
            pass_criteria=(
                "Exactly 12 scenarios are present and all expected checks pass",
                "Nominal frame reaches 300 dispatches with zero deadline misses and zero budget violations",
                "Fault scenarios latch the output gate and never report a valid actuator output",
            ),
            abort_criteria=(
                "Scenario binary exits non-zero or emits malformed JSON",
                "Any safety-critical scenario check fails or a gated output is reported valid",
            ),
            notes="Host/reference SIL component test with simulated HAL; no target hardware or HIL execution.",
        ),
        TestCard(
            test_id="SIL-P8-AUTH-RESET",
            title="P8 command authentication and termination/reset scenario checks",
            level="SIL",
            requirements=("SWR-SEC-001", "SWR-MAN-001", "SAF-012", "SAF-018"),
            purpose="Verify replay/stale/role/tamper rejection and authorised on-ground reset/re-arm.",
            preconditions=common_pre,
            steps=(
                "Run P8 command_auth scenario and inspect all rejection status codes",
                "Run P8 termination_reset scenario and inspect latch and reset transitions",
                "Confirm the actuator output frame contains only flight-control/propulsion channels",
            ),
            pass_criteria=(
                "Valid command returns 0; replay, role, stale, future, and tampered commands are rejected",
                "Termination latches the gate; unauthorised/airborne resets fail; authorised reset re-arms",
                "No cargo-release command field or weapon/effector path is exposed by P9",
            ),
            abort_criteria=(
                "Any invalid command is accepted or a replay is not rejected",
                "Gate remains open after termination or resets succeed when airborne/unauthorised",
            ),
            notes="Scenario names are owned by P8; P9 only consumes the read-only evidence output.",
        ),
    )


def _planned_cards() -> tuple[TestCard, ...]:
    return (
        TestCard(
            test_id="MIL-P9-MONTE-CARLO",
            title="P9 reduced-order weather/fault Monte Carlo screening campaign",
            level="MIL",
            requirements=(
                "SYS-NAV-002",
                "SYS-NAV-005",
                "SYS-FMS-004",
                "SYS-FMS-007",
                "SYS-OPS-002",
                "SWR-FMS-003",
                "SWR-FMS-004",
                "SWR-OPS-002",
                "SAF-002",
                "SAF-004",
                "SAF-005",
                "SAF-007",
            ),
            purpose="Deterministic many-trial screening of guidance, energy, geofence, DAA, and GNSS faults.",
            preconditions=(
                "P6 reference managers installed read-only",
                "Deterministic seed and stratified category schedule fixed before execution",
                "Reduced-order kinematic plant clearly labelled as screening, not P3 6-DOF",
            ),
            steps=(
                "Generate deterministic weather, energy, outage, geofence, and traffic trial inputs",
                "Run each trial through P6 guidance/envelope/energy/geofence/DAA managers",
                "Apply category pass/fail rules and aggregate per-category success and margins",
                "Archive failed trial IDs and failure reasons for triage",
            ),
            pass_criteria=(
                "All configured trials complete deterministically for the recorded seed",
                "No geofence breach or reserve-floor breach occurs in any category",
                "Per-category pass criteria and provenance are recorded with failed-trial triage",
            ),
            abort_criteria=(
                "Any geofence breach, reserve-floor breach, or unclassified failure occurs",
                "Trial outputs are non-reproducible for the same seed and configuration",
            ),
            notes="Reduced-order MIL screening harness; not a substitute for P3 6-DOF Monte Carlo or flight test.",
        ),
        TestCard(
            test_id="SIL-P9-BOUNDARY",
            title="P9 verification package boundary and provenance audit",
            level="SIL",
            requirements=("SYS-PLT-004", "SYS-OPS-002", "SAF-001"),
            purpose="Confirm P9 adds no weapon/effector/targeting or second cargo-release path.",
            preconditions=(
                "P9 package source tree available for static inspection",
                "Read-only reference to the single P3 ADR-0002 civil cargo-release gate",
            ),
            steps=(
                "Parse P9 Python AST and inspect callable/class/attribute identifiers",
                "Reject forbidden weapon, effector, targeting, engagement, and release-command identifiers",
                "Verify provenance manifest includes tool versions, seed, source digest, and evidence paths",
            ),
            pass_criteria=(
                "Boundary scan reports zero forbidden executable identifiers",
                "No P9 function emits a cargo-release command or any weapon/effector interface",
            ),
            abort_criteria=(
                "Any forbidden executable interface appears in P9 source",
                "Provenance manifest is missing required fields or evidence links",
            ),
            notes="Documentation may describe the boundary in prose; only executable identifiers are scanned.",
        ),
        TestCard(
            test_id="HIL-01",
            title="HIL power-on, BIT, scheduler heartbeat, and configuration gate",
            level="HIL",
            requirements=("SYS-OPS-001", "SWR-ARC-002", "SYS-OPS-002", "SAF-011", "SAF-013"),
            purpose="Validate flight-computer HIL startup, BIT, schedule timing, and invalid-config inhibit.",
            preconditions=(
                "Authorised flight computer HIL bench and harness profile",
                "ARINC 653 project-profile schedule loaded and verified against XML",
                "Simulated/bench power supply current-limited; propellers removed",
            ),
            steps=(
                "Power the HIL bench and capture boot/BIT telemetry with UTC timestamps",
                "Load valid configuration and verify 100 ms major frame and heartbeat lock",
                "Inject invalid configuration version and confirm arming is blocked",
                "Record scheduler deadline misses, watchdog state, and output gate status",
            ),
            pass_criteria=(
                "BIT completes without critical faults and heartbeat lock is observed",
                "Invalid configuration blocks arming with a latched fault and no valid actuator output",
                "Nominal schedule has zero deadline misses over the configured endurance window",
            ),
            abort_criteria=(
                "Smoke, over-current, unexpected actuator motion, or loss of test-safety chain",
                "Invalid configuration is accepted or gate opens without valid heartbeat",
            ),
            status="NOT_EXECUTED",
            notes="HIL bench, target RTOS/IMA, and flight-computer hardware are not available in this environment.",
        ),
        TestCard(
            test_id="HIL-02",
            title="HIL sensor/actuator loopback and envelope-clamped output frame",
            level="HIL",
            requirements=("SYS-OPS-001", "SWR-EMB-001", "SAF-003", "SAF-012"),
            purpose="Verify sensor inputs, loopback channels, envelope clamp, and deterministic actuator safing.",
            preconditions=(
                "HIL I/O breakout and safe actuator load simulator connected",
                "Bench wiring checked against the ICD; test-conductor present",
                "Manual-takeover and termination chain armed before actuator power is applied",
            ),
            steps=(
                "Inject nominal sensor streams and verify timestamp/validity handling",
                "Inject out-of-envelope commands and compare commanded versus clamped actuator outputs",
                "Trigger manual takeover and termination; measure time to safe actuator state",
                "Verify actuator frame contains no cargo-release or weapon/effector channel",
            ),
            pass_criteria=(
                "Outputs follow commanded channels within tolerance and clamp at configured limits",
                "Termination reaches the defined safe state within the specified time bound",
                "No unintended actuator motion and no excluded output channel is present",
            ),
            abort_criteria=(
                "Uncommanded actuator motion, missed safing time bound, or loss of emergency stop",
                "Any excluded channel appears in the actuator frame",
            ),
            status="NOT_EXECUTED",
            notes="Requires actuator load bench, safety interlocks, and authorised test personnel; not executed.",
        ),
        TestCard(
            test_id="HIL-03",
            title="HIL watchdog timeout, heartbeat loss, and latched gate recovery",
            level="HIL",
            requirements=("SWR-ARC-002", "SAF-011", "SAF-014", "SAF-018"),
            purpose="Confirm hardware-timed fault detection, gate latch, UTC logging, and ground-only reset.",
            preconditions=(
                "HIL bench with injectable heartbeat and watchdog signals",
                "Event log capture synchronised to UTC reference",
                "Reset authority controlled by test conductor",
            ),
            steps=(
                "Freeze heartbeat and measure gate latch latency against the watchdog budget",
                "Inject scheduler overrun and verify deadline/budget faults are logged",
                "Attempt reset while airborne/unauthorised and confirm rejection",
                "Authorise on-ground reset and verify gate reopens only after a healthy step",
            ),
            pass_criteria=(
                "Gate latches within the configured watchdog timeout and output becomes invalid",
                "Fault and reset attempts are logged with UTC and configuration hash",
                "Reset succeeds only under authorised on-ground conditions",
            ),
            abort_criteria=(
                "Gate remains valid after timeout, reset succeeds when prohibited, or log loses critical events",
            ),
            status="NOT_EXECUTED",
            notes="Requires target watchdog/HAL timing and bench log capture; P8 host gcov evidence is not a substitute.",
        ),
        TestCard(
            test_id="HIL-04",
            title="HIL authenticated command, replay rejection, and manual termination chain",
            level="HIL",
            requirements=("SWR-SEC-001", "SWR-MAN-001", "SAF-012", "SAF-018"),
            purpose="Validate command authentication, freshness, role checks, and manual termination on the bench.",
            preconditions=(
                "HIL security service keys provisioned in test configuration only",
                "Operator/test-conductor roles and nonce source configured",
                "Termination chain tested in dry run with actuator power inhibited",
            ),
            steps=(
                "Send valid signed command and verify acceptance and telemetry echo",
                "Replay a used nonce, alter payload, stale timestamp, and wrong role; verify rejection",
                "Execute manual termination through the approved operator interface",
                "Confirm actuator safing, confirmation feedback, and latched reset requirement",
            ),
            pass_criteria=(
                "Only fresh, correctly signed, authorised-role commands are accepted",
                "Termination produces deterministic safing and confirmation within the defined bound",
                "Every rejection and termination event is logged as a security/safety event",
            ),
            abort_criteria=(
                "Replay/tamper/role bypass succeeds or termination fails to safe the actuators",
            ),
            status="NOT_EXECUTED",
            notes="Requires HIL security service, operator interface, and safe actuator load; not executed.",
        ),
        TestCard(
            test_id="IB-01",
            title="Iron Bird power budget, harness continuity, and EMC baseline",
            level="IRON_BIRD",
            requirements=("SYS-OPS-005", "SAF-015"),
            purpose="Establish power, grounding, harness, and EMC baseline on the Iron Bird article.",
            preconditions=(
                "Iron Bird airframe/harness article inspected and bonded per drawing",
                "Current-limited bench supply, oscilloscope, EMC pre-compliance setup available",
                "Propulsion energy isolated or restrained and test area secured",
            ),
            steps=(
                "Measure quiescent, avionics, actuator-peak, and charging currents against the power budget",
                "Verify harness continuity, pin mapping, shielding, and bonding resistance",
                "Inject conducted/radiated susceptibility probes and monitor avionics resets or bus errors",
                "Record voltage droop, transients, thermal rise, and any anomalous behaviour",
            ),
            pass_criteria=(
                "Measured currents and transients remain within the documented power budget",
                "Harness continuity/bonding meet the ICD limit and no uncommanded reset occurs",
                "EMC pre-compliance scan remains within the project limit with all anomalies logged",
            ),
            abort_criteria=(
                "Over-current, smoke, thermal runaway, loss of bonding, or uncommanded actuator motion",
            ),
            status="NOT_EXECUTED",
            notes="Iron Bird article, EMC chamber/facility, and approved test plan execution are not available here.",
        ),
        TestCard(
            test_id="IB-02",
            title="Iron Bird actuator load, saturation, and deterministic safing",
            level="IRON_BIRD",
            requirements=("SYS-OPS-005", "SYS-GNC-001", "SAF-003", "SAF-012", "SAF-015"),
            purpose="Verify actuator authority, rate/position limits, saturation handling, and safing under load.",
            preconditions=(
                "Iron Bird actuator load rig with emergency stop and mechanical limits verified",
                "Flight-control envelope configuration locked and hash recorded",
                "Test conductor and safety observer present",
            ),
            steps=(
                "Sweep control surfaces/VTOL actuators through limit and rate profiles under load",
                "Inject saturated commands and confirm envelope clamp and anti-windup behaviour",
                "Trigger manual takeover and termination and measure actuator safing",
                "Verify no excluded cargo-release or effector channel is routed through the Iron Bird harness",
            ),
            pass_criteria=(
                "Actuator response meets rate/position limits and saturates without instability",
                "Safing reaches the defined state deterministically within the time bound",
                "Harness contains only flight-control/propulsion/VTOL channels",
            ),
            abort_criteria=(
                "Mechanical limit exceeded, uncommanded motion, oscillation, or safing failure",
            ),
            status="NOT_EXECUTED",
            notes="Requires structural/actuator rig and approved iron-bird procedures; not executed.",
        ),
        TestCard(
            test_id="IB-03",
            title="Iron Bird failsafe chain, lost-link, and flight-termination integration",
            level="IRON_BIRD",
            requirements=("SYS-OPS-001", "SYS-OPS-005", "SAF-006", "SAF-011", "SAF-012", "SAF-015"),
            purpose="Integrate lost-link, watchdog, energy/geofence, and termination responses on the Iron Bird.",
            preconditions=(
                "HIL/flight computer connected to Iron Bird power and actuator harness",
                "RF/datalink attenuator or link simulator configured for safe conducted test",
                "Test-safety chain and independent termination path verified",
            ),
            steps=(
                "Establish nominal link and mission heartbeat; record health and energy telemetry",
                "Attenuate/break link and verify deterministic hold/RTB/landing based on phase and energy",
                "Inject geofence/energy faults and verify priority arbitration and logging",
                "Execute termination chain and verify independent actuator safing and latched reset",
            ),
            pass_criteria=(
                "Lost-link backup plan is selected within the bound and logged with UTC timestamps",
                "Fault priorities match the safety policy and containment/envelope limits hold",
                "Termination safes actuators independently of mission software",
            ),
            abort_criteria=(
                "Link loss leaves state undefined, priority mismatch, or termination fails to safe",
            ),
            status="NOT_EXECUTED",
            notes="Requires Iron Bird integration bench, datalink simulator, and approved safety case; not executed.",
        ),
        TestCard(
            test_id="IB-04",
            title="Iron Bird civil cargo-release gate boundary and physical safe/arm interlock",
            level="IRON_BIRD",
            requirements=(
                "SYS-PLT-006",
                "SYS-PLT-008",
                "SYS-PLT-009",
                "SAF-019",
                "SAF-021",
                "SAF-022",
            ),
            purpose="Verify the single existing ADR-0002 gate and physical interlock; no P9 release path is added.",
            preconditions=(
                "Release actuator isolated and mechanically restrained in test-isolation mode",
                "Only the P3 ADR-0002 gate design is under test; no P9 release implementation exists",
                "Test conductor, safety observer, and physical disconnect available",
            ),
            steps=(
                "Verify safe/arm interlock prevents release output in safe and ground-test states",
                "Inject invalid drop-zone, approval, envelope, occupancy, lock, or health conditions individually",
                "Confirm each invalid/unknown condition inhibits output and latches a fault",
                "Verify an authorised test sequence through the existing gate only, then confirm latch/reset",
            ),
            pass_criteria=(
                "All invalid/unknown conditions fail closed at the physical and software gate",
                "Release output is impossible without deliberate arm and authenticated approval",
                "Second release remains latched until explicit reset/new approval",
            ),
            abort_criteria=(
                "Any unintended release output, interlock bypass, or second release path is discovered",
            ),
            status="NOT_EXECUTED",
            notes="No release hardware or Iron Bird article is present; P9 deliberately adds no cargo-release interface.",
        ),
        TestCard(
            test_id="IB-05",
            title="Iron Bird EMC immunity and lost-link degradation",
            level="IRON_BIRD",
            requirements=("SYS-OPS-005", "SAF-006", "SAF-015"),
            purpose="Characterise EMC susceptibility and ensure degradation stays within the lost-link safety policy.",
            preconditions=(
                "Iron Bird powered under restrained/no-propeller configuration",
                "EMC susceptibility probes calibrated and test limits approved",
                "Datalink monitor and event log capturing UTC telemetry",
            ),
            steps=(
                "Establish nominal link and baseline telemetry error rate",
                "Apply stepped EMC immunity probes while monitoring flight computer and datalink health",
                "Verify alerts, degraded modes, and lost-link policy remain deterministic under disturbance",
                "Record any reset, silent log loss, or unexpected actuator output",
            ),
            pass_criteria=(
                "No critical reset, silent log loss, or uncommanded actuator output occurs",
                "Datalink degradation follows the declared health/lost-link thresholds and policy",
                "All test limits and anomalies are recorded",
            ),
            abort_criteria=(
                "Critical reset, uncommanded actuator output, or corruption not captured by health/logging",
            ),
            status="NOT_EXECUTED",
            notes="Requires EMC facility and Iron Bird article; not executed.",
        ),
        TestCard(
            test_id="FT-01",
            title="Flight-test card: manual takeover and flight-termination chain",
            level="FLIGHT",
            requirements=(
                "SYS-OPS-001",
                "SYS-OPS-003",
                "SYS-GNC-006",
                "SWR-MAN-001",
                "SAF-012",
            ),
            purpose="Verify the approved manual-takeover and termination chain before any mission flight test.",
            preconditions=(
                "Authorised airspace/regulatory approval, flight permit, and safety case in force",
                "Aircraft, range, weather, and crew go/no-go checklist signed",
                "Independent termination system and safe test area verified; no payload release armed",
            ),
            steps=(
                "Conduct pre-flight brief, frequency/range check, and ground termination dry run",
                "Perform hover and transition checks under remote-pilot supervision",
                "Command manual takeover and verify pilot authority and telemetry feedback",
                "Execute flight termination in a controlled safe area and verify actuator safing",
            ),
            pass_criteria=(
                "Takeover and termination chain works within the defined latency and crew procedure",
                "Actuator safing is deterministic and telemetry is logged with UTC timestamps",
                "No payload release is armed or commanded during this card",
            ),
            abort_criteria=(
                "Loss of command authority, unexpected aircraft state, airspace/weather violation, or injury risk",
            ),
            status="NOT_EXECUTED",
            notes="Real flight testing requires approvals, safety case, and industry partner; not executed.",
        ),
        TestCard(
            test_id="FT-02",
            title="Flight-test card: nominal route, geofence, DAA, and go-around",
            level="FLIGHT",
            requirements=(
                "SYS-OPS-003",
                "SYS-GNC-002",
                "SYS-GNC-003",
                "SYS-GNC-004",
                "SAF-004",
                "SAF-005",
                "SAF-009",
            ),
            purpose="Verify route, transition, geofence, DAA advisory/avoid, landing, and go-around behaviour.",
            preconditions=(
                "All HIL and Iron Bird entry criteria closed with approved evidence",
                "Airspace, traffic deconfliction, weather, and flight-crew go/no-go complete",
                "No cargo release configured or armed for this card",
            ),
            steps=(
                "Fly nominal hover-transition-route landing profile with telemetry recording",
                "Simulate geofence boundary warning/containment via pre-briefed test waypoint or corridor",
                "Insert a cooperative traffic target or scripted DAA advisory within approved test rules",
                "Execute a go-around from the committed approach and recover to the approved site",
            ),
            pass_criteria=(
                "Route, transition, landing, and telemetry remain within approved tolerances",
                "Geofence containment and go-around decisions follow the safety policy",
                "DAA outputs are advisory/manoeuvre recommendations only and no excluded interface appears",
            ),
            abort_criteria=(
                "Envelope/geofence violation, loss of separation, unsafe landing state, or loss of link",
            ),
            status="NOT_EXECUTED",
            notes="Requires approvals, safety case, and flight hardware; not executed.",
        ),
        TestCard(
            test_id="FT-03",
            title="Flight-test card: civil cargo-release gate end-to-end (existing ADR-0002 gate only)",
            level="FLIGHT",
            requirements=(
                "SYS-OPS-003",
                "SYS-PLT-004",
                "SYS-PLT-006",
                "SYS-PLT-008",
                "SYS-PLT-009",
                "SAF-019",
                "SAF-020",
                "SAF-021",
                "SAF-022",
            ),
            purpose="Verify friendly drop-zone recognition and non-weapon civil relief cargo release via the P3 gate.",
            preconditions=(
                "All HIL and Iron Bird release-gate cards passed and independently reviewed",
                "Authorised overflight/drop-zone permission, NOTAM, and range safety approval in force",
                "Physical safe/arm interlock, test isolation, and two-step HITL approval configured",
                "P9 contains no release implementation; the single ADR-0002 P3 gate is the only path",
            ),
            steps=(
                "Conduct ground/dry-run checks of lock, mass/CG, drop-zone classification, and approvals",
                "Fly to the pre-briefed friendly drop zone and verify positive friendly-zone recognition",
                "Inject negative cases (unknown/mismatched/low-confidence zone, invalid approval/occupancy/health)",
                "Execute the approved civil relief release sequence once and verify latch, telemetry, and mass/CG update",
            ),
            pass_criteria=(
                "Release is inhibited for every invalid/unknown condition and fails closed",
                "Single authorised release occurs only over a verified friendly drop zone with valid envelope",
                "Telemetry records release, mass/CG update, latch state, and prohibition of a second release",
            ),
            abort_criteria=(
                "Any unintended release, interlock bypass, invalid-zone release, or second release path",
            ),
            status="NOT_EXECUTED",
            notes="No release hardware or flight approval exists here; card documents the required boundary and is not executed.",
        ),
        TestCard(
            test_id="FT-04",
            title="Flight-test card: lost-link and energy-reserve recovery",
            level="FLIGHT",
            requirements=(
                "SYS-OPS-003",
                "SYS-AUT-003",
                "SAF-006",
                "SAF-007",
            ),
            purpose="Verify lost-link backup plan and low-energy RTB/landing recovery under approved test rules.",
            preconditions=(
                "All HIL and Iron Bird entry criteria closed; independent termination available",
                "Link attenuation/loss test procedure approved and aircraft over approved recovery area",
                "Battery reserve and weather margins verified before take-off",
            ),
            steps=(
                "Fly nominal profile and record baseline energy and link health",
                "Command loss/attenuation of datalink within approved area and observe selected backup plan",
                "Simulate low-energy trigger at a safe point and verify RTB/divert/emergency landing selection",
                "Recover, disarm, and verify latch/log state and post-test inspection",
            ),
            pass_criteria=(
                "Lost-link plan and low-energy action match the policy and complete safely",
                "Reserve floor is not breached and all events are logged",
                "No payload release is armed or commanded during this card",
            ),
            abort_criteria=(
                "Loss of safe recovery, reserve breach, airspace incursion, or loss of termination assurance",
            ),
            status="NOT_EXECUTED",
            notes="Requires regulatory/airspace approval, safety case, and flight hardware; not executed.",
        ),
    )


def build_test_cards() -> tuple[TestCard, ...]:
    """Return all P9 MIL, SIL, HIL, Iron Bird, and flight test cards in stable order."""

    cards: list[TestCard] = []
    for p6_definition in build_p6_catalogue():
        cards.append(_mil_card(p6_definition, "P6"))
    for p7_definition in build_p7_catalogue():
        cards.append(_mil_card(p7_definition, "P7"))
    cards.extend(_sil_cards())
    cards.extend(_planned_cards())
    return tuple(cards)


def requirement_coverage(cards: tuple[TestCard, ...]) -> dict[str, tuple[str, ...]]:
    """Map each P9-tracked requirement to the test IDs that cover it."""

    coverage: dict[str, list[str]] = {req: [] for req in P9_REQUIREMENTS}
    for card in cards:
        for requirement in card.requirements:
            if requirement in coverage:
                coverage[requirement].append(card.test_id)
    return {req: tuple(ids) for req, ids in coverage.items()}
