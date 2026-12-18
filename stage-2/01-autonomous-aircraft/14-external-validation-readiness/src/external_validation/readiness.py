"""P12 readiness-gate matrix and fail-closed planning checks."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass

from .campaigns import Campaign, campaign_summary
from .regulatory import ExternalAction, external_action_summary
from .security import SecurityAction, security_summary
from .toolchain import ToolchainItem, toolchain_summary

READINESS_STATUS = "PLANNING_COMPLETE_EXECUTION_BLOCKED"
RESIDUAL_HIGH_CRITICAL_THREATS: tuple[str, ...] = (
    "TH-03",
    "TH-08",
    "TH-09",
    "TH-10",
    "TH-13",
)


def _as_int(value: object) -> int:
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    raise TypeError(f"expected int, got {type(value).__name__}")


def _as_str_list(value: object) -> list[str]:
    if isinstance(value, list) and all(isinstance(item, str) for item in value):
        return [str(item) for item in value]
    raise TypeError(f"expected list[str], got {type(value).__name__}")


@dataclass(frozen=True)
class ReadinessGate:
    """One P12 readiness gate row."""

    gate_id: str
    gate: str
    required: str
    current: str
    status: str
    evidence: str
    blocking_reason: str

    def to_row(self) -> dict[str, object]:
        """Return a deterministic CSV/JSON-friendly row."""

        return asdict(self)


def build_readiness_gates(
    campaigns: Sequence[Campaign],
    toolchain: Sequence[ToolchainItem],
    security: Sequence[SecurityAction],
    regulatory: Sequence[ExternalAction],
    boundary: Mapping[str, object],
    evidence_ready: bool,
    external_threat_ids: Sequence[str] = (),
) -> list[ReadinessGate]:
    """Build the P12 readiness matrix from the four external-action workstreams."""

    campaign_counts = campaign_summary(campaigns)
    toolchain_counts = toolchain_summary(toolchain)
    security_counts = security_summary(security)
    action_counts = external_action_summary(regulatory)
    covered_threats = set(_as_str_list(security_counts["covered_threat_ids"]))
    high_critical_covered = set(RESIDUAL_HIGH_CRITICAL_THREATS).issubset(covered_threats)
    external_covered = set(external_threat_ids).issubset(covered_threats)
    execution_claims = (
        _as_int(campaign_counts["execution_claim_count"])
        + _as_int(toolchain_counts["execution_claim_count"])
        + _as_int(security_counts["execution_claim_count"])
        + _as_int(action_counts["execution_claim_count"])
    )
    approvals_complete = all(campaign.approvals.strip() for campaign in campaigns)
    external_ids = {action.action_id for action in regulatory}
    return [
        ReadinessGate(
            gate_id="P12-G1",
            gate="HIL/Iron Bird/flight campaign dossier",
            required="All 13 P9 NOT_EXECUTED cards covered once with facility, article, instrumentation, personnel, approvals, data and pass/abort criteria.",
            current=f"{len(campaigns)}/13 campaigns planned; 0 executed; approvals complete={approvals_complete}.",
            status=READINESS_STATUS,
            evidence="p12_campaign_plan.csv; p12_campaign_readiness.json",
            blocking_reason="Hardware, bench, flight article, range, trained crew, insurance and regulatory approvals are external.",
        ),
        ReadinessGate(
            gate_id="P12-G2",
            gate="Target toolchain, qualified coverage and full SIL",
            required="TC-01..TC-07 cover target compiler/BSP, RTOS/IMA, MC/DC, timing/memory/watchdog, full P3-P7-to-C SIL, native MATLAB/ROS 2 and DO-178C lifecycle.",
            current=f"{len(toolchain)}/7 items planned; 0 executed.",
            status=READINESS_STATUS,
            evidence="p12_toolchain_plan.csv",
            blocking_reason="Target hardware, qualified tools, certified RTOS/IMA and DAL/IDAL are not available locally.",
        ),
        ReadinessGate(
            gate_id="P12-G3",
            gate="Security remediation and independent penetration test",
            required="All residual HIGH/CRITICAL threats TH-03/TH-08/TH-09/TH-10/TH-13 and all P10 external-validation threats covered by target security actions.",
            current=f"{len(security)} security actions; residual HIGH/CRITICAL covered={high_critical_covered}; external-validation threats covered={external_covered}; 0 implemented.",
            status=READINESS_STATUS,
            evidence="p12_security_roadmap.csv",
            blocking_reason="Target secure boot/update, HSM/TEE, key management, signed supply chain and independent test are external.",
        ),
        ReadinessGate(
            gate_id="P12-G4",
            gate="Regulatory, partner and programme actions",
            required="8 P10 external regulatory actions plus 6 programme actions tracked with owners, prerequisites and evidence.",
            current=f"{len(regulatory)} actions ({_as_int(action_counts['regulatory_count'])} regulatory, {_as_int(action_counts['programme_count'])} programme); 0 completed.",
            status=READINESS_STATUS,
            evidence="p12_regulatory_actions.csv",
            blocking_reason="Authority, operator, partner, insurance, range and facility actions are external.",
        ),
        ReadinessGate(
            gate_id="P12-G5",
            gate="Independent safety review and DAL/IDAL",
            required="EXT-01 independent review/DAL-IDAL action is present and linked to the safety case.",
            current=f"EXT-01 present={('EXT-01' in external_ids)}; DAL/IDAL not assigned.",
            status=READINESS_STATUS,
            evidence="p12_regulatory_actions.csv; 12-results-and-evidence/p10/p10_safety_case.md",
            blocking_reason="Independent reviewer, authority engagement and DAL/IDAL decision are external.",
        ),
        ReadinessGate(
            gate_id="P12-G6",
            gate="Evidence, provenance and artifact index",
            required="P12 source digest, baseline input hashes, core evidence hashes and deterministic summary are generated.",
            current=f"Evidence ready={evidence_ready}.",
            status="PASS_REFERENCE" if evidence_ready else "BLOCKED_LOCAL",
            evidence="p12_provenance.json; p12_artifact_index.csv",
            blocking_reason="" if evidence_ready else "P12 evidence generation is incomplete.",
        ),
        ReadinessGate(
            gate_id="P12-G7",
            gate="Product and interface boundary",
            required="P12 AST scan, P10 snapshot and P11 snapshot pass with no second cargo-release path or weapon/effector/targeting/engagement interface.",
            current=f"Boundary passed={bool(boundary.get('passed'))}.",
            status="PASS_REFERENCE" if boundary.get("passed") is True else "BLOCKED_LOCAL",
            evidence="p12_boundary_audit.json",
            blocking_reason=""
            if boundary.get("passed") is True
            else "Boundary audit did not pass.",
        ),
        ReadinessGate(
            gate_id="P12-G8",
            gate="No false execution or certification claim",
            required="All campaigns/actions remain planned/not executed; operational release, certification and airworthiness flags are false.",
            current=f"Execution claim count={execution_claims}.",
            status="PASS_REFERENCE" if execution_claims == 0 else "BLOCKED_LOCAL",
            evidence="p12_summary.json",
            blocking_reason=""
            if execution_claims == 0
            else "One or more P12 items incorrectly claim execution.",
        ),
        ReadinessGate(
            gate_id="P12-G9",
            gate="External execution readiness",
            required="All external prerequisites satisfied and authorised campaign execution completed.",
            current="Blocked: no HIL/Iron Bird/flight/target/security/regulatory execution is available in this environment.",
            status="BLOCKED_EXTERNAL",
            evidence="p12_campaign_plan.csv; p12_toolchain_plan.csv; p12_security_roadmap.csv; p12_regulatory_actions.csv",
            blocking_reason="Requires hardware, facilities, trained personnel, approvals, insurance and industry/authority partners.",
        ),
    ]


def evaluate_readiness(
    campaigns: Sequence[Campaign],
    toolchain: Sequence[ToolchainItem],
    security: Sequence[SecurityAction],
    regulatory: Sequence[ExternalAction],
    gates: Sequence[ReadinessGate],
    boundary: Mapping[str, object],
    summary_flags: Mapping[str, object],
    external_threat_ids: Sequence[str] = (),
) -> dict[str, bool]:
    """Evaluate P12 planning completeness without claiming external execution."""

    campaign_counts = campaign_summary(campaigns)
    toolchain_counts = toolchain_summary(toolchain)
    security_counts = security_summary(security)
    action_counts = external_action_summary(regulatory)
    covered_threats = set(_as_str_list(security_counts["covered_threat_ids"]))
    checks: dict[str, bool] = {
        "campaign_count_13": len(campaigns) == 13,
        "campaign_levels_4_5_4": campaign_counts["by_level"]
        == {"FLIGHT": 4, "HIL": 4, "IRON_BIRD": 5},
        "campaign_no_execution_claim": _as_int(campaign_counts["execution_claim_count"]) == 0,
        "campaign_approvals_present": all(campaign.approvals.strip() for campaign in campaigns),
        "toolchain_count_7": len(toolchain) == 7,
        "toolchain_no_execution_claim": _as_int(toolchain_counts["execution_claim_count"]) == 0,
        "security_count_7": len(security) == 7,
        "security_high_critical_covered": set(RESIDUAL_HIGH_CRITICAL_THREATS).issubset(
            covered_threats
        ),
        "security_external_validation_threats_covered": set(external_threat_ids).issubset(
            covered_threats
        ),
        "security_no_execution_claim": _as_int(security_counts["execution_claim_count"]) == 0,
        "regulatory_external_count_8": _as_int(action_counts["regulatory_count"]) == 8,
        "programme_action_count_6": _as_int(action_counts["programme_count"]) == 6,
        "regulatory_no_execution_claim": _as_int(action_counts["execution_claim_count"]) == 0,
        "independent_review_present": any(action.action_id == "EXT-01" for action in regulatory),
        "readiness_gate_count_9": len(gates) == 9,
        "boundary_passed": boundary.get("passed") is True,
        "operational_release_false": summary_flags.get("operational_release_authorized") is False,
        "certification_false": summary_flags.get("certification_claimed") is False,
        "airworthiness_false": summary_flags.get("airworthiness_claimed") is False,
        "external_validation_not_executed": summary_flags.get("external_validation_executed")
        is False,
    }
    checks["all_passed"] = all(value for key, value in checks.items() if key != "all_passed")
    return checks
