"""P11 product-assurance hardening baseline for the hybrid VTOL aircraft project.

The package is a host/reference implementation: requirement traceability audit,
deterministic SBOM generation, host secure-update envelope verification with a
reference Ed25519 model, and a P3-P7-to-P8 C SIL bridge feasibility harness.
It adds no cargo-release command path and no weapon/effector interface.
"""

from .boundary import audit_p11_boundary
from .ed25519 import public_key_from_seed, sign, verify
from .hashing import (
    P11_BASELINE_INPUTS,
    PHASE_DIRS,
    canonical_json_bytes,
    file_sha256,
    p11_source_digest,
    phase_source_digests,
)
from .links import IMPLEMENTATION_LINKS, REGISTERED_VERIFICATION_LINKS
from .sbom import build_sbom, sbom_digest
from .secure_update import (
    REFERENCE_TEST_PUBLIC_KEY_HEX,
    REFERENCE_TEST_SEED_HEX,
    UPDATE_ENVELOPE_SCHEMA,
    build_update_envelope,
    verify_update_envelope,
)
from .sil_bridge import (
    BRIDGE_DECISION,
    BridgeFrame,
    build_bridge_driver,
    expected_frame_output,
    generate_bridge_scenarios,
    parse_fcc_config,
    run_sil_bridge,
)
from .traceability import audit_traceability, evaluate_coverage, parse_requirement_table

__all__ = [
    "BRIDGE_DECISION",
    "BridgeFrame",
    "IMPLEMENTATION_LINKS",
    "P11_BASELINE_INPUTS",
    "PHASE_DIRS",
    "REFERENCE_TEST_PUBLIC_KEY_HEX",
    "REFERENCE_TEST_SEED_HEX",
    "REGISTERED_VERIFICATION_LINKS",
    "UPDATE_ENVELOPE_SCHEMA",
    "audit_p11_boundary",
    "audit_traceability",
    "build_bridge_driver",
    "build_sbom",
    "build_update_envelope",
    "canonical_json_bytes",
    "evaluate_coverage",
    "expected_frame_output",
    "file_sha256",
    "generate_bridge_scenarios",
    "parse_fcc_config",
    "parse_requirement_table",
    "phase_source_digests",
    "p11_source_digest",
    "public_key_from_seed",
    "run_sil_bridge",
    "sbom_digest",
    "sign",
    "verify",
    "verify_update_envelope",
]
