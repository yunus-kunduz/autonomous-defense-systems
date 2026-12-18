"""Target security, supply-chain and penetration-test remediation roadmap."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import asdict, dataclass

SECURITY_STATUS = "PLANNED_EXTERNAL_NOT_IMPLEMENTED"


@dataclass(frozen=True)
class SecurityAction:
    """One external security remediation/validation action."""

    action_id: str
    threat_ids: str
    area: str
    current_control: str
    required_action: str
    acceptance_evidence: str
    priority: str
    dependencies: str
    linked_risks: str
    status: str
    execution_claim: bool

    def to_row(self) -> dict[str, object]:
        """Return a deterministic CSV/JSON-friendly row."""

        return asdict(self)


SECURITY_ACTIONS: tuple[SecurityAction, ...] = (
    SecurityAction(
        action_id="SEC-01",
        threat_ids="TH-08",
        area="Secure boot and secure update",
        current_control=(
            "P11 host/reference Ed25519 update-envelope verifier (7 checks true, 6/6 negative "
            "cases rejected) and P8 host command authentication; no target secure boot/update."
        ),
        required_action=(
            "Implement target secure boot, signed update images, anti-rollback, recovery/"
            "fallback and boot/update audit logging on the FCC hardware."
        ),
        acceptance_evidence=(
            "Target boot/update test report, signature/rollback/recovery evidence, key and "
            "image provenance, boot-log capture and independent review record."
        ),
        priority="P0",
        dependencies="Target hardware/secure element, key ceremony, TC-01/TC-02.",
        linked_risks="RISK-027",
        status=SECURITY_STATUS,
        execution_claim=False,
    ),
    SecurityAction(
        action_id="SEC-02",
        threat_ids="TH-09",
        area="Key management, HSM/TEE and provisioning",
        current_control=(
            "Public RFC 8032 test-vector key and test-only key id in the P11 reference verifier; "
            "no production key management, HSM/TEE or provisioning process."
        ),
        required_action=(
            "Define and implement production key hierarchy, provisioning, rotation, revocation, "
            "recovery and HSM/TEE-backed key storage with separation of duties."
        ),
        acceptance_evidence=(
            "Key-management plan, HSM/TEE configuration evidence, provisioning/rotation/"
            "revocation test records and key-ceremony audit record."
        ),
        priority="P0",
        dependencies="HSM/TEE selection, secure element, security operations, SEC-01.",
        linked_risks="RISK-027",
        status=SECURITY_STATUS,
        execution_claim=False,
    ),
    SecurityAction(
        action_id="SEC-03",
        threat_ids="TH-13",
        area="Signed supply chain and SBOM provenance",
        current_control=(
            "P11 deterministic CycloneDX 1.5-compatible subset SBOM (13 components) and "
            "SHA-256 artifact index; no signed build, signed SBOM or dependency provenance."
        ),
        required_action=(
            "Sign builds and SBOMs, pin and verify dependency/toolchain provenance, generate "
            "an auditable release manifest and define vulnerability-response handling."
        ),
        acceptance_evidence=(
            "Signed build/SBOM verification report, dependency/toolchain provenance record, "
            "release manifest and vulnerability-response procedure."
        ),
        priority="P1",
        dependencies="Build service, signing keys, SBOM tooling, SEC-02.",
        linked_risks="RISK-027",
        status=SECURITY_STATUS,
        execution_claim=False,
    ),
    SecurityAction(
        action_id="SEC-04",
        threat_ids="TH-03; TH-10; TH-11; TH-12; TH-13; TH-15",
        area="Independent penetration test",
        current_control=(
            "P10 STRIDE assessment records residual HIGH/CRITICAL TH-03/TH-08/TH-09/TH-10/TH-13; "
            "no independent penetration test or target attack-surface assessment."
        ),
        required_action=(
            "Commission an independent penetration test covering GCS/FCC command paths, "
            "update/secure boot, datalink/RF, GNSS/drop-zone spoofing, telemetry/logging, "
            "bridge parsing and supply-chain attack surface."
        ),
        acceptance_evidence=(
            "Independent test plan/scope, findings register with severity, remediation evidence, "
            "retest report and residual-risk acceptance record."
        ),
        priority="P1",
        dependencies="Target hardware, test range/lab, SEC-01/SEC-02/SEC-03.",
        linked_risks="RISK-027",
        status=SECURITY_STATUS,
        execution_claim=False,
    ),
    SecurityAction(
        action_id="SEC-05",
        threat_ids="TH-01; TH-02; TH-03; TH-04; TH-06",
        area="Target replay/RF-link security validation",
        current_control=(
            "P8 host SHA-256/HMAC-SHA256 command authentication, replay/nonce/timestamp/role "
            "checks and P3 friendly drop-zone cue checks; target crypto timing, RF replay window, "
            "approval/drop-zone spoofing and key rotation untested."
        ),
        required_action=(
            "Validate target authentication timing, replay windows, nonce handling, RF-link "
            "replay/jamming behaviour and key rotation under representative conditions."
        ),
        acceptance_evidence=(
            "Target auth-timing/replay test report, RF-link security test record, key-rotation "
            "test and residual-risk note."
        ),
        priority="P1",
        dependencies="Target FCC, RF/link simulator or range, HIL-04, SEC-02.",
        linked_risks="RISK-007; RISK-018; RISK-027",
        status=SECURITY_STATUS,
        execution_claim=False,
    ),
    SecurityAction(
        action_id="SEC-06",
        threat_ids="TH-08; TH-09; TH-15",
        area="Security operations and incident response",
        current_control=(
            "Reference release checklist and threat model only; no production security "
            "operations, key-incident response or update-revocation drill."
        ),
        required_action=(
            "Define security operations, monitoring, incident response, key-compromise and "
            "update-revocation procedures, and exercise them before field operations."
        ),
        acceptance_evidence=(
            "Security-operations plan, incident-response runbook, key-compromise/revocation "
            "tabletop exercise record and operator training record."
        ),
        priority="P2",
        dependencies="Security operations owner, SEC-01/SEC-02, operator training.",
        linked_risks="RISK-027; RISK-026",
        status=SECURITY_STATUS,
        execution_claim=False,
    ),
    SecurityAction(
        action_id="SEC-07",
        threat_ids="TH-05; TH-14",
        area="Binary, supplier and runtime boundary audit",
        current_control=(
            "P2/P8/P9/P10/P11 repository/source boundary scans pass with zero excluded "
            "interfaces; supplier binaries, runtime images and procurement records are not audited."
        ),
        required_action=(
            "Audit supplier binaries, target runtime images and procurement records for "
            "excluded weapon/effector/targeting interfaces and second cargo-release paths."
        ),
        acceptance_evidence=(
            "Supplier/binary bill of materials, runtime image audit, procurement attestation "
            "and boundary-audit report."
        ),
        priority="P2",
        dependencies="Supplier data, target images, procurement records, SEC-03.",
        linked_risks="RISK-027; RISK-026",
        status=SECURITY_STATUS,
        execution_claim=False,
    ),
)


def build_security_actions() -> list[SecurityAction]:
    """Return the frozen P12 security remediation roadmap."""

    return list(SECURITY_ACTIONS)


def security_summary(actions: Sequence[SecurityAction]) -> dict[str, object]:
    """Summarise security roadmap coverage without asserting implementation."""

    by_priority = Counter(action.priority for action in actions)
    by_status = Counter(action.status for action in actions)
    threat_ids: set[str] = set()
    for action in actions:
        for threat_id in action.threat_ids.split(";"):
            cleaned = threat_id.strip()
            if cleaned.startswith("TH-"):
                threat_ids.add(cleaned)
    return {
        "total": len(actions),
        "by_priority": dict(sorted(by_priority.items())),
        "by_status": dict(sorted(by_status.items())),
        "covered_threat_ids": sorted(threat_ids),
        "execution_claim_count": sum(1 for action in actions if action.execution_claim),
        "action_ids": [action.action_id for action in actions],
    }
