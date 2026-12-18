"""P12 external-validation readiness baseline for the hybrid VTOL aircraft project.

The package is a local planning and evidence-readiness layer for external HIL, Iron
Bird, flight-test, target-toolchain, security and regulatory actions. It never marks
an external action or test card as executed and adds no cargo-release command path or
weapon/effector interface.
"""

from .boundary import audit_p12_boundary, scan_p12_sources
from .campaigns import (
    CAMPAIGN_STATUS,
    EXECUTION_READINESS,
    Campaign,
    build_campaigns,
    campaign_summary,
)
from .hashing import (
    P12_BASELINE_INPUTS,
    P12_DIR_NAME,
    baseline_input_rows,
    canonical_json_bytes,
    file_sha256,
    p12_source_digest,
    p12_source_files,
)
from .inputs import (
    load_do178c_objectives,
    load_fmea,
    load_p10_summary,
    load_p11_summary,
    load_regulatory_items,
    load_release_checklist,
    load_risk_ids,
    load_test_cards,
    load_threats,
)
from .readiness import (
    READINESS_STATUS,
    ReadinessGate,
    build_readiness_gates,
    evaluate_readiness,
)
from .regulatory import (
    EXTERNAL_ACTION_STATUS,
    ExternalAction,
    build_external_actions,
    external_action_summary,
)
from .security import (
    SECURITY_STATUS,
    SecurityAction,
    build_security_actions,
    security_summary,
)
from .toolchain import (
    TOOLCHAIN_STATUS,
    ToolchainItem,
    build_toolchain_plan,
    toolchain_summary,
)

__all__ = [
    "CAMPAIGN_STATUS",
    "EXECUTION_READINESS",
    "EXTERNAL_ACTION_STATUS",
    "P12_BASELINE_INPUTS",
    "P12_DIR_NAME",
    "READINESS_STATUS",
    "SECURITY_STATUS",
    "TOOLCHAIN_STATUS",
    "Campaign",
    "ExternalAction",
    "ReadinessGate",
    "SecurityAction",
    "ToolchainItem",
    "audit_p12_boundary",
    "baseline_input_rows",
    "build_campaigns",
    "build_external_actions",
    "build_readiness_gates",
    "build_security_actions",
    "build_toolchain_plan",
    "campaign_summary",
    "canonical_json_bytes",
    "evaluate_readiness",
    "external_action_summary",
    "file_sha256",
    "load_do178c_objectives",
    "load_fmea",
    "load_p10_summary",
    "load_p11_summary",
    "load_regulatory_items",
    "load_release_checklist",
    "load_risk_ids",
    "load_test_cards",
    "load_threats",
    "p12_source_digest",
    "p12_source_files",
    "scan_p12_sources",
    "security_summary",
    "toolchain_summary",
]
