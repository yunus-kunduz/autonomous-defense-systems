"""External HIL, Iron Bird and flight-test campaign readiness catalogue."""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass

CAMPAIGN_STATUS = "PLANNED_NOT_EXECUTED"
EXECUTION_READINESS = "EXECUTION_BLOCKED_EXTERNAL"
EXPECTED_NOT_EXECUTED_COUNT = 13
EXPECTED_LEVEL_COUNTS: dict[str, int] = {"HIL": 4, "IRON_BIRD": 5, "FLIGHT": 4}
LEVEL_ORDER: dict[str, int] = {"HIL": 0, "IRON_BIRD": 1, "FLIGHT": 2}

COMMON_HIL_EVIDENCE = (
    "12-results-and-evidence/p9/p9_hil_iron_bird_procedures.md; "
    "12-results-and-evidence/p8/p8_results.md; "
    "12-results-and-evidence/p11/p11_sil_bridge_summary.json"
)
COMMON_IB_EVIDENCE = (
    "12-results-and-evidence/p9/p9_hil_iron_bird_procedures.md; "
    "12-results-and-evidence/p10/p10_fmea.csv; "
    "12-results-and-evidence/p10/p10_safety_requirements.csv"
)
COMMON_FT_EVIDENCE = (
    "12-results-and-evidence/p9/p9_hil_iron_bird_procedures.md; "
    "12-results-and-evidence/p10/p10_regulatory_readiness.csv; "
    "12-results-and-evidence/p3/p3_results.md; "
    "12-results-and-evidence/p4/p4_results.md; "
    "12-results-and-evidence/p6/p6_results.md; "
    "12-results-and-evidence/p7/p7_results.md"
)


@dataclass(frozen=True)
class Campaign:
    """A planned external campaign derived from one P9 NOT_EXECUTED card."""

    campaign_id: str
    test_id: str
    title: str
    level: str
    requirements: str
    status: str
    readiness: str
    objective: str
    local_evidence: str
    facility: str
    article: str
    instrumentation: str
    personnel: str
    approvals: str
    data_package: str
    entry_criteria: str
    exit_criteria: str
    abort_criteria: str
    dependencies: str
    risk_ids: str
    execution_claim: bool

    def to_row(self) -> dict[str, object]:
        """Return a deterministic CSV/JSON-friendly row."""

        return asdict(self)


CAMPAIGN_METADATA: dict[str, dict[str, str]] = {
    "HIL-01": {
        "objective": "Prove target FCC power-on, BIT, scheduler heartbeat and invalid-config inhibit on a bench.",
        "local_evidence": COMMON_HIL_EVIDENCE,
        "facility": "Authorised flight-computer HIL bench with harness profile and current-limited supply.",
        "article": "Target FCC board, ARINC 653 project-profile schedule, test harness and simulated I/O.",
        "instrumentation": "Power analyser, bus capture, heartbeat/watchdog probes and UTC-synchronised event log.",
        "personnel": "Test conductor, embedded software engineer and independent safety observer.",
        "approvals": "Bench safety review, facility access and authorised test-conductor sign-off.",
        "data_package": "Boot/BIT logs, schedule traces, configuration hash, fault/reset records and signed test report.",
        "dependencies": "Target FCC/BSP, HIL bench, P8 configuration baseline and P9 procedure review.",
        "risk_ids": "RISK-010; RISK-024",
    },
    "HIL-02": {
        "objective": "Verify sensor/actuator loopback, envelope clamping and deterministic safing on a loaded bench.",
        "local_evidence": COMMON_HIL_EVIDENCE,
        "facility": "HIL bench with actuator load simulator, emergency stop and guarded test area.",
        "article": "Target FCC, actuator load rig, ICD-compliant harness and safe/arm test chain.",
        "instrumentation": "Load cells, command/feedback capture, clamp flags, emergency-stop timing and UTC log.",
        "personnel": "Test conductor, actuator/embedded engineer and safety observer.",
        "approvals": "Bench safety review, actuator load-rig inspection and test-readiness review.",
        "data_package": "Commanded/clamped outputs, load response, safing timing, channel inventory and signed report.",
        "dependencies": "Actuator load rig, target FCC, HIL-01 completion and P8 envelope baseline.",
        "risk_ids": "RISK-004; RISK-012; RISK-014; RISK-024",
    },
    "HIL-03": {
        "objective": "Validate hardware-timed watchdog, heartbeat loss, latched gate and ground-only reset.",
        "local_evidence": COMMON_HIL_EVIDENCE,
        "facility": "HIL bench with injectable heartbeat/watchdog signals and UTC event-log capture.",
        "article": "Target FCC with hardware watchdog and reset-authority test harness.",
        "instrumentation": "Watchdog/heartbeat injection, gate-state capture, reset-authority switch and UTC log.",
        "personnel": "Test conductor, embedded engineer and safety observer.",
        "approvals": "Bench safety review and reset-authority procedure approval.",
        "data_package": "Timeout latency, gate state, reset attempts, fault mask, config hash and signed report.",
        "dependencies": "Target watchdog/HAL, HIL bench, HIL-01 completion and P8 fault-injection baseline.",
        "risk_ids": "RISK-010; RISK-014; RISK-024",
    },
    "HIL-04": {
        "objective": "Validate target command authentication, replay rejection and manual termination on the bench.",
        "local_evidence": COMMON_HIL_EVIDENCE,
        "facility": "HIL bench with operator interface, test-only key service and safe actuator load.",
        "article": "Target FCC, operator terminal, security service and termination chain.",
        "instrumentation": "Command/nonce/timestamp capture, auth decision log, termination timing and UTC log.",
        "personnel": "Test conductor, security engineer, operator and safety observer.",
        "approvals": "Bench safety review, test-key handling procedure and operator-role authorisation.",
        "data_package": "Accepted/rejected command records, replay/tamper evidence, termination timing and signed report.",
        "dependencies": "Target security service, HIL bench, HIL-02/HIL-03 and P8 command-auth baseline.",
        "risk_ids": "RISK-007; RISK-014; RISK-018; RISK-027",
    },
    "IB-01": {
        "objective": "Establish Iron Bird power, grounding, harness and EMC pre-compliance baseline.",
        "local_evidence": COMMON_IB_EVIDENCE,
        "facility": "Iron Bird article, current-limited supply, harness rig and EMC pre-compliance setup.",
        "article": "Iron Bird airframe/harness article with propulsion energy isolated or restrained.",
        "instrumentation": "Current/voltage probes, bonding meter, oscilloscope, EMC probes and thermal sensors.",
        "personnel": "Hardware lead, EMC engineer, test conductor and safety observer.",
        "approvals": "Iron Bird test-readiness review, facility access and EMC lab safety approval.",
        "data_package": "Power budget, harness continuity/bonding, EMC scan, transients/thermal data and signed report.",
        "dependencies": "Iron Bird article, harness drawings, EMC facility and IB-01 procedure review.",
        "risk_ids": "RISK-011; RISK-026",
    },
    "IB-02": {
        "objective": "Verify actuator authority, saturation, rate/position limits and deterministic safing under load.",
        "local_evidence": COMMON_IB_EVIDENCE,
        "facility": "Iron Bird actuator load rig with mechanical limits and independent emergency stop.",
        "article": "Iron Bird control-surface/VTOL actuator installation and flight-control configuration.",
        "instrumentation": "Load/position/rate sensors, command capture, clamp flags and safing timing.",
        "personnel": "Test conductor, GNC engineer, actuator engineer and safety observer.",
        "approvals": "Iron Bird test-readiness review, rig inspection and safety-observer sign-off.",
        "data_package": "Rate/position/load response, saturation/clamp records, safing timing and signed report.",
        "dependencies": "Iron Bird article, actuator rig, IB-01 completion and P6 envelope/allocation baseline.",
        "risk_ids": "RISK-004; RISK-011; RISK-022",
    },
    "IB-03": {
        "objective": "Integrate and verify the failsafe chain, lost-link behaviour and flight-termination path.",
        "local_evidence": COMMON_IB_EVIDENCE,
        "facility": "Iron Bird integration rig with injectable link loss and termination chain.",
        "article": "Iron Bird avionics, datalink, authority/failsafe chain and termination actuator path.",
        "instrumentation": "Link-quality injection, authority-state capture, termination timing and UTC log.",
        "personnel": "Test conductor, autonomy/failsafe engineer, RF engineer and safety observer.",
        "approvals": "Iron Bird test-readiness review, termination-chain dry run and RF test approval.",
        "data_package": "Lost-link timeline, authority/failsafe transitions, termination timing and signed report.",
        "dependencies": "Iron Bird article, datalink simulator, IB-01/IB-02 and P7 failsafe baseline.",
        "risk_ids": "RISK-006; RISK-014; RISK-023",
    },
    "IB-04": {
        "objective": "Verify the single ADR-0002 civil cargo-release gate boundary and physical safe/arm interlock.",
        "local_evidence": COMMON_IB_EVIDENCE,
        "facility": "Iron Bird cargo-release test rig with physical safe/arm interlock and exclusion zone.",
        "article": "Iron Bird cargo-lock/release mechanism, FCC release gate and physical safe/arm chain.",
        "instrumentation": "Release-command capture, interlock state, lock/mass/CG sensors and video record.",
        "personnel": "Test conductor, safety engineer, cargo-system engineer and independent observer.",
        "approvals": "Iron Bird test-readiness review, drop-zone/site permission and ground-crew safety plan.",
        "data_package": "Gate-state matrix, interlock evidence, inhibited/allowed cases and signed report; no second release path.",
        "dependencies": "Iron Bird cargo rig, P3 release gate, P10 SAF-019..022 and IB-01/IB-02.",
        "risk_ids": "RISK-015; RISK-016; RISK-017",
    },
    "IB-05": {
        "objective": "Verify EMC immunity and lost-link degradation on the integrated Iron Bird article.",
        "local_evidence": COMMON_IB_EVIDENCE,
        "facility": "Iron Bird article and EMC immunity facility with approved test plan.",
        "article": "Iron Bird avionics/datalink installation and representative harness routing.",
        "instrumentation": "EMC immunity probes, bus-error/reset monitors, link-quality capture and UTC log.",
        "personnel": "EMC engineer, RF engineer, test conductor and safety observer.",
        "approvals": "EMC facility approval, Iron Bird test-readiness review and spectrum test plan.",
        "data_package": "Immunity scan, reset/bus-error records, link degradation timeline and signed report.",
        "dependencies": "IB-01 EMC baseline, IB-03 datalink integration and EMC facility availability.",
        "risk_ids": "RISK-007; RISK-011",
    },
    "FT-01": {
        "objective": "Demonstrate manual takeover and flight-termination chain on an authorised test range.",
        "local_evidence": COMMON_FT_EVIDENCE,
        "facility": "Authorised flight-test range with segregated airspace and emergency-response plan.",
        "article": "Flight-test article with termination chain, restrained payload and approved configuration.",
        "instrumentation": "Flight telemetry, independent termination link, video, UTC log and ground safety chain.",
        "personnel": "Test conductor, remote pilot, safety pilot, range safety officer and ground crew.",
        "approvals": "Airspace/SORA approval, registration/permit, insurance, range approval and operator qualification.",
        "data_package": "Takeover/termination timeline, telemetry, video, range-safety record and signed report.",
        "dependencies": "Flight article, HIL-04/IB-03 completion, airspace/insurance approvals and trained crew.",
        "risk_ids": "RISK-014; RISK-025",
    },
    "FT-02": {
        "objective": "Demonstrate nominal route, geofence, DAA and go-around behaviour in flight.",
        "local_evidence": COMMON_FT_EVIDENCE,
        "facility": "Authorised BVLOS test range with representative route, geofence and intruder assets.",
        "article": "Flight-test article with approved payload, datalink and navigation configuration.",
        "instrumentation": "Navigation/geofence/DAA telemetry, intruder tracking, video and UTC log.",
        "personnel": "Test conductor, remote pilot, safety pilot, range safety officer and observers.",
        "approvals": "Airspace/SORA approval, BVLOS authorisation, insurance, range approval and operator qualification.",
        "data_package": "Route/geofence/DAA timelines, separation metrics, go-around evidence and signed report.",
        "dependencies": "FT-01 completion, approved range, traffic/intruder assets and P6/P7 baseline.",
        "risk_ids": "RISK-002; RISK-005; RISK-006; RISK-008; RISK-025",
    },
    "FT-03": {
        "objective": "Demonstrate the existing ADR-0002 civil cargo-release gate end-to-end over a verified friendly drop zone.",
        "local_evidence": COMMON_FT_EVIDENCE,
        "facility": "Authorised drop zone with ground-crew exclusion area, NOTAM/overflight and emergency plan.",
        "article": "Flight-test article with civil relief cargo, physical safe/arm interlock and approved release gate.",
        "instrumentation": "Release-gate telemetry, drop-zone verification, ground video, mass/CG data and UTC log.",
        "personnel": "Test conductor, remote pilot, safety pilot, ground crew, drop-zone safety lead and observer.",
        "approvals": "Airspace/SORA, drop-zone permission, cargo/drop permission, insurance, privacy review and operator qualification.",
        "data_package": "Drop-zone verification, approval chain, gate-state matrix, release/inhibit evidence and signed report; existing gate only.",
        "dependencies": "FT-01/FT-02, IB-04 completion, drop-zone permission and cargo/ground-handling procedures.",
        "risk_ids": "RISK-015; RISK-016; RISK-017; RISK-025",
    },
    "FT-04": {
        "objective": "Demonstrate lost-link and energy-reserve recovery in an authorised flight campaign.",
        "local_evidence": COMMON_FT_EVIDENCE,
        "facility": "Authorised test range with injectable link loss and reserve-landing area.",
        "article": "Flight-test article with approved datalink, energy configuration and recovery plan.",
        "instrumentation": "Link-quality injection, energy/reserve telemetry, recovery timeline and UTC log.",
        "personnel": "Test conductor, remote pilot, safety pilot, range safety officer and ground crew.",
        "approvals": "Airspace/SORA approval, insurance, range approval, recovery-area permission and operator qualification.",
        "data_package": "Lost-link/reserve timeline, recovery action, landing outcome and signed report.",
        "dependencies": "FT-01 completion, approved range, link-loss injection and P6/P7 recovery baseline.",
        "risk_ids": "RISK-005; RISK-007; RISK-025",
    },
}


def build_campaigns(cards: Sequence[Mapping[str, str]]) -> list[Campaign]:
    """Build one planned campaign per P9 NOT_EXECUTED card, fail-closed on drift."""

    not_executed = [card for card in cards if card.get("status") == "NOT_EXECUTED"]
    if len(not_executed) != EXPECTED_NOT_EXECUTED_COUNT:
        raise ValueError(
            f"expected {EXPECTED_NOT_EXECUTED_COUNT} NOT_EXECUTED cards, got {len(not_executed)}"
        )
    level_counts = Counter(card.get("level", "") for card in not_executed)
    if dict(level_counts) != EXPECTED_LEVEL_COUNTS:
        raise ValueError(f"unexpected NOT_EXECUTED level counts: {dict(level_counts)}")

    campaigns: list[Campaign] = []
    for card in not_executed:
        test_id = card.get("test_id", "")
        metadata = CAMPAIGN_METADATA.get(test_id)
        if metadata is None:
            raise ValueError(f"missing P12 campaign metadata for {test_id}")
        level = card.get("level", "")
        if level not in LEVEL_ORDER:
            raise ValueError(f"unexpected external card level for {test_id}: {level}")
        campaigns.append(
            Campaign(
                campaign_id=f"P12-{test_id}",
                test_id=test_id,
                title=card.get("title", ""),
                level=level,
                requirements=card.get("requirements", ""),
                status=CAMPAIGN_STATUS,
                readiness=EXECUTION_READINESS,
                objective=metadata["objective"],
                local_evidence=metadata["local_evidence"],
                facility=metadata["facility"],
                article=metadata["article"],
                instrumentation=metadata["instrumentation"],
                personnel=metadata["personnel"],
                approvals=metadata["approvals"],
                data_package=metadata["data_package"],
                entry_criteria=card.get("preconditions", ""),
                exit_criteria=card.get("pass_criteria", ""),
                abort_criteria=card.get("abort_criteria", ""),
                dependencies=metadata["dependencies"],
                risk_ids=metadata["risk_ids"],
                execution_claim=False,
            )
        )
    return sorted(campaigns, key=lambda item: (LEVEL_ORDER[item.level], item.test_id))


def campaign_summary(campaigns: Sequence[Campaign]) -> dict[str, object]:
    """Summarise campaign coverage without asserting execution."""

    by_level = Counter(campaign.level for campaign in campaigns)
    by_status = Counter(campaign.status for campaign in campaigns)
    by_readiness = Counter(campaign.readiness for campaign in campaigns)
    return {
        "total": len(campaigns),
        "by_level": dict(sorted(by_level.items())),
        "by_status": dict(sorted(by_status.items())),
        "by_readiness": dict(sorted(by_readiness.items())),
        "execution_claim_count": sum(1 for campaign in campaigns if campaign.execution_claim),
        "planned_not_executed_count": sum(
            1 for campaign in campaigns if campaign.status == CAMPAIGN_STATUS
        ),
        "test_ids": [campaign.test_id for campaign in campaigns],
    }
