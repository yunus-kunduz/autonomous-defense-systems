"""External regulatory, partner and programme action tracker."""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass

EXTERNAL_ACTION_STATUS = "PLANNED_EXTERNAL_ACTION"
EXPECTED_REGULATORY_EXTERNAL_COUNT = 8

REGULATORY_METADATA: dict[str, dict[str, str]] = {
    "REG-06": {
        "linked_campaigns": "FT-01; FT-02; FT-03; FT-04",
        "linked_risks": "RISK-012; RISK-025",
        "prerequisites": "Authorised operator, target site/route, SORA/airspace case and authority engagement.",
    },
    "REG-07": {
        "linked_campaigns": "IB-01; IB-05",
        "linked_risks": "RISK-011; RISK-012",
        "prerequisites": "Selected datalink, Iron Bird EMC programme, spectrum application and EMC facility.",
    },
    "REG-08": {
        "linked_campaigns": "FT-01; FT-02; FT-03; FT-04",
        "linked_risks": "RISK-012; RISK-025",
        "prerequisites": "Jurisdiction, aircraft registration/Remote ID route, permit-to-fly and authority process.",
    },
    "REG-09": {
        "linked_campaigns": "IB-04; FT-03",
        "linked_risks": "RISK-015; RISK-016; RISK-012",
        "prerequisites": "Drop-zone owner permission, ground-crew plan, NOTAM/overflight and emergency plan.",
    },
    "REG-10": {
        "linked_campaigns": "HIL-01; HIL-02; HIL-03; HIL-04; IB-01; IB-02; IB-03; IB-04; IB-05; FT-01; FT-02; FT-03; FT-04",
        "linked_risks": "RISK-012; RISK-014",
        "prerequisites": "Insurance broker, test-range/site approval, accountable test conductor and legal review.",
    },
    "REG-11": {
        "linked_campaigns": "FT-02; FT-03",
        "linked_risks": "RISK-016; RISK-018",
        "prerequisites": "Mission data classification, retention/deletion policy, privacy-impact review and site notice.",
    },
    "REG-12": {
        "linked_campaigns": "IB-04; FT-03",
        "linked_risks": "RISK-015; RISK-016; RISK-017",
        "prerequisites": "Cargo/drop permission, payload restraint rules, ground handling and noise/environmental limits.",
    },
    "REG-13": {
        "linked_campaigns": "HIL-01; HIL-02; HIL-03; HIL-04; IB-01; IB-02; IB-03; IB-04; IB-05; FT-01; FT-02; FT-03; FT-04",
        "linked_risks": "RISK-008; RISK-014; RISK-023",
        "prerequisites": "Training syllabus, simulator/bench rehearsal, competence records and emergency drills.",
    },
}


@dataclass(frozen=True)
class ExternalAction:
    """One external regulatory, partner or programme action."""

    action_id: str
    source_id: str
    area: str
    action: str
    owner: str
    prerequisites: str
    acceptance_evidence: str
    linked_campaigns: str
    linked_risks: str
    status: str
    execution_claim: bool

    def to_row(self) -> dict[str, object]:
        """Return a deterministic CSV/JSON-friendly row."""

        return asdict(self)


_PROGRAM_ACTION_ROWS: tuple[ExternalAction, ...] = (
    ExternalAction(
        action_id="EXT-01",
        source_id="RISK-026; DO178C-PLAN-01",
        area="Independent safety review and DAL/IDAL",
        action=(
            "Commission an independent safety review of the P10 safety case/FMEA/FTA and agree "
            "the DAL/IDAL and certification-liaison route with the authority/partner."
        ),
        owner="Safety / Program",
        prerequisites="Safety case baseline, independent reviewer, authority/partner engagement and DAL/IDAL proposal.",
        acceptance_evidence=(
            "Independent review report, finding dispositions, approved DAL/IDAL record and "
            "authority/partner review minutes."
        ),
        linked_campaigns="IB-01; IB-02; IB-03; IB-04; IB-05; FT-01; FT-02; FT-03; FT-04",
        linked_risks="RISK-026",
        status=EXTERNAL_ACTION_STATUS,
        execution_claim=False,
    ),
    ExternalAction(
        action_id="EXT-02",
        source_id="RISK-001; RISK-003; RISK-004; RISK-008; RISK-022; RISK-023",
        area="Partner aerodynamic, actuator, sensor and human-factors data",
        action=(
            "Obtain partner aero/propulsion, actuator, sensor/thermal and human-factors data and "
            "re-run the affected P3/P4/P6/P7 models and acceptance criteria."
        ),
        owner="Engineering / Partner",
        prerequisites="Partner data agreement, test article definition, data-quality plan and model configuration control.",
        acceptance_evidence=(
            "Partner data package, model correlation report, updated uncertainty/limitations and "
            "re-run P3/P4/P6/P7 evidence."
        ),
        linked_campaigns="HIL-02; IB-02; FT-02",
        linked_risks="RISK-001; RISK-003; RISK-004; RISK-008; RISK-022; RISK-023",
        status=EXTERNAL_ACTION_STATUS,
        execution_claim=False,
    ),
    ExternalAction(
        action_id="EXT-03",
        source_id="REL-12; TC-01..TC-07",
        area="Target toolchain and qualified coverage campaign",
        action=(
            "Execute the TC-01..TC-07 target toolchain, RTOS/IMA, MC/DC, timing/memory, full-SIL, "
            "native MATLAB/ROS 2 and DO-178C lifecycle plan with qualified tools."
        ),
        owner="Embedded / V&V / Tooling",
        prerequisites="Target hardware/toolchain licences, qualified coverage tool, RTOS/IMA, DAL/IDAL and lab access.",
        acceptance_evidence=(
            "Target toolchain/coverage/timing reports, full-SIL regression, native-tool execution "
            "records and DO-178C lifecycle/independence evidence."
        ),
        linked_campaigns="HIL-01; HIL-02; HIL-03; HIL-04",
        linked_risks="RISK-021; RISK-024; RISK-025",
        status=EXTERNAL_ACTION_STATUS,
        execution_claim=False,
    ),
    ExternalAction(
        action_id="EXT-04",
        source_id="REL-13; P9 13 NOT_EXECUTED cards",
        area="HIL, Iron Bird and flight campaign execution",
        action=(
            "Execute the 13 planned HIL/Iron Bird/flight cards after hardware, bench, range, "
            "personnel, insurance and regulatory prerequisites are satisfied."
        ),
        owner="V&V / Operations",
        prerequisites="Campaign plans, facilities, flight article, trained crew, approvals, insurance and safety review.",
        acceptance_evidence=(
            "Executed test records, signed reports, deviations/aborts, evidence package and "
            "updated requirement/SAF coverage."
        ),
        linked_campaigns=(
            "HIL-01; HIL-02; HIL-03; HIL-04; IB-01; IB-02; IB-03; IB-04; IB-05; "
            "FT-01; FT-02; FT-03; FT-04"
        ),
        linked_risks="RISK-025",
        status=EXTERNAL_ACTION_STATUS,
        execution_claim=False,
    ),
    ExternalAction(
        action_id="EXT-05",
        source_id="REL-14; SEC-01..SEC-07",
        area="Target security validation and independent penetration test",
        action=(
            "Implement and validate target secure boot/update, key management/HSM/TEE, signed "
            "supply chain and independent penetration testing."
        ),
        owner="Security / V&V",
        prerequisites="Target hardware/secure element, key ceremony, build service, penetration-test scope and lab/range access.",
        acceptance_evidence=(
            "Target security test reports, key-management/provisioning evidence, signed SBOM/"
            "build verification and independent penetration-test/retest report."
        ),
        linked_campaigns="HIL-04; FT-01; FT-02; FT-03; FT-04",
        linked_risks="RISK-027",
        status=EXTERNAL_ACTION_STATUS,
        execution_claim=False,
    ),
    ExternalAction(
        action_id="EXT-06",
        source_id="REG-05; RISK-026",
        area="Certification, conformity and authority engagement",
        action=(
            "Engage the certification authority/partner for the intended civil operation, "
            "baselining conformity, continuing airworthiness and approval evidence."
        ),
        owner="Program / Regulatory Affairs",
        prerequisites="DAL/IDAL, safety case, target evidence, registration/permit route and authority engagement plan.",
        acceptance_evidence=(
            "Authority engagement record, conformity/approval plan, certification basis and "
            "continuing-airworthiness arrangement."
        ),
        linked_campaigns="FT-01; FT-02; FT-03; FT-04",
        linked_risks="RISK-026",
        status=EXTERNAL_ACTION_STATUS,
        execution_claim=False,
    ),
)


def build_external_actions(
    regulatory_items: Sequence[Mapping[str, str]],
) -> list[ExternalAction]:
    """Build the P10 regulatory external rows plus programme-level external actions."""

    external_rows = [
        row for row in regulatory_items if row.get("status") == "EXTERNAL_ACTION_REQUIRED"
    ]
    if len(external_rows) != EXPECTED_REGULATORY_EXTERNAL_COUNT:
        raise ValueError(
            f"expected {EXPECTED_REGULATORY_EXTERNAL_COUNT} external regulatory rows, "
            f"got {len(external_rows)}"
        )
    actions: list[ExternalAction] = []
    for row in external_rows:
        action_id = row.get("id", "")
        metadata = REGULATORY_METADATA.get(action_id)
        if metadata is None:
            raise ValueError(f"missing P12 regulatory metadata for {action_id}")
        actions.append(
            ExternalAction(
                action_id=action_id,
                source_id=action_id,
                area=row.get("area", ""),
                action=row.get("evidence_or_action", ""),
                owner=row.get("owner", ""),
                prerequisites=metadata["prerequisites"],
                acceptance_evidence=row.get("evidence_or_action", ""),
                linked_campaigns=metadata["linked_campaigns"],
                linked_risks=metadata["linked_risks"],
                status=EXTERNAL_ACTION_STATUS,
                execution_claim=False,
            )
        )
    actions.extend(_PROGRAM_ACTION_ROWS)
    return actions


def external_action_summary(actions: Sequence[ExternalAction]) -> dict[str, object]:
    """Summarise external action coverage without asserting completion."""

    by_status = Counter(action.status for action in actions)
    regulatory = [action for action in actions if action.action_id.startswith("REG-")]
    programme = [action for action in actions if action.action_id.startswith("EXT-")]
    return {
        "total": len(actions),
        "regulatory_count": len(regulatory),
        "programme_count": len(programme),
        "by_status": dict(sorted(by_status.items())),
        "execution_claim_count": sum(1 for action in actions if action.execution_claim),
        "action_ids": [action.action_id for action in actions],
    }
