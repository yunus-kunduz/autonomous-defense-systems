"""P10 STRIDE threat model, control mapping, and risk-reduction calculations."""

from __future__ import annotations

from pathlib import Path

from .models import THREAT_BANDS, Threat
from .requirements import (
    EXPECTED_SAFETY_IDS,
    P3_MATRIX,
    P3_RESULTS,
    P4_RESULTS,
    P5_RESULTS,
    P7_RESULTS,
    P8_RESULTS,
    P9_BOUNDARY,
    P9_MIL,
    P9_PROCEDURES,
    P9_RESULTS,
)

STANDARDS_README = "02-architecture/standards/README.md"
P9_PROVENANCE = "12-results-and-evidence/p9/p9_provenance.json"

THREATS: tuple[Threat, ...] = (
    Threat(
        id="TH-01",
        stride="Spoofing",
        asset_interface="GCS -> FCC authenticated command channel",
        description="Replay a captured authenticated operator command to repeat a critical action.",
        likelihood_initial=4,
        impact_initial=5,
        controls=(
            "HMAC-SHA256 tag, timestamp/future/age checks, nonce replay cache, role checks, "
            "single-use HITL approval ID and command rejection logging"
        ),
        safety_requirements=("SAF-018", "SAF-010"),
        evidence=(P7_RESULTS, P8_RESULTS, P9_RESULTS),
        residual_likelihood=2,
        residual_impact=4,
        external_validation_required=True,
        residual_note=(
            "Host crypto/replay tests pass; target replay window, key rotation, and RF link "
            "replay testing remain external."
        ),
    ),
    Threat(
        id="TH-02",
        stride="Tampering",
        asset_interface="Command and control frame payload",
        description="Modify command action, role, or parameters in transit.",
        likelihood_initial=4,
        impact_initial=5,
        controls=(
            "Canonical tag over action/role/timestamp/nonce, constant-time tag comparison, "
            "tamper rejection and wrong-role rejection"
        ),
        safety_requirements=("SAF-018", "SAF-010"),
        evidence=(P8_RESULTS, P9_RESULTS),
        residual_likelihood=1,
        residual_impact=4,
        external_validation_required=False,
        residual_note=(
            "Host reference rejects tampered/wrong-role frames; target crypto implementation "
            "is a separate external action (TH-08/TH-09)."
        ),
    ),
    Threat(
        id="TH-03",
        stride="Spoofing",
        asset_interface="GNSS/RTK and drop-zone sensor cues",
        description=(
            "Spoof GNSS/RTK or visual-marker evidence to induce false navigation or "
            "friendly-zone classification."
        ),
        likelihood_initial=4,
        impact_initial=5,
        controls=(
            "Innovation/plausibility gating, GNSS-denied degradation, mandatory RTK+marker "
            "multi-cue, occupancy clearing, site-ID matching and operator confirmation"
        ),
        safety_requirements=("SAF-002", "SAF-019", "SAF-020"),
        evidence=(P4_RESULTS, P5_RESULTS, P7_RESULTS, P9_MIL),
        residual_likelihood=3,
        residual_impact=4,
        external_validation_required=True,
        residual_note=(
            "Reference gating/cue logic only; RF spoofing and field marker/obstacle trials pending."
        ),
    ),
    Threat(
        id="TH-04",
        stride="Spoofing",
        asset_interface="Drop-zone visual marker and offline site map/config",
        description="Present a stale map or wrong friendly marker identity as an approved site.",
        likelihood_initial=3,
        impact_initial=5,
        controls=(
            "Pre-briefed site/marker ID match, low-confidence/mismatch fail-closed inhibit, "
            "occupancy check and operator visual/telemetry confirmation"
        ),
        safety_requirements=("SAF-019", "SAF-020"),
        evidence=(P3_MATRIX, P4_RESULTS, P7_RESULTS),
        residual_likelihood=2,
        residual_impact=4,
        external_validation_required=True,
        residual_note=(
            "P3/P4 reference cases pass; real camera/marker spoof and field site validation pending."
        ),
    ),
    Threat(
        id="TH-05",
        stride="Elevation of Privilege",
        asset_interface="External MAVLink/ROS 2 bridge and telemetry path",
        description=(
            "Inject an unauthorised civil cargo-release action through an external bridge or "
            "actuator frame field."
        ),
        likelihood_initial=3,
        impact_initial=5,
        controls=(
            "Single FCC-local ADR-0002 release gate, status-only external bridges, actuator "
            "frame has no release field, P8/P9/P10 boundary scans"
        ),
        safety_requirements=("SAF-001", "SAF-018", "SAF-019"),
        evidence=(P3_RESULTS, P8_RESULTS, P9_BOUNDARY),
        residual_likelihood=1,
        residual_impact=5,
        external_validation_required=False,
        residual_note=(
            "Repository boundary audited; bridge runtime integration and target binary audit "
            "remain future external checks."
        ),
    ),
    Threat(
        id="TH-06",
        stride="Spoofing",
        asset_interface="HITL two-step approval interface",
        description="Reuse a captured approval ID or force approval outside its countdown window.",
        likelihood_initial=4,
        impact_initial=5,
        controls=(
            "Single-use approval ID, nonce/role/freshness checks, countdown default action and "
            "latched RELEASED state"
        ),
        safety_requirements=("SAF-019", "SAF-020", "SAF-021"),
        evidence=(P3_MATRIX, P7_RESULTS, P8_RESULTS),
        residual_likelihood=1,
        residual_impact=5,
        external_validation_required=True,
        residual_note=(
            "Reference approval/replay tests pass; physical single-use latch and operator "
            "interface validation pending."
        ),
    ),
    Threat(
        id="TH-07",
        stride="Tampering",
        asset_interface="Configuration, calibration, and mass/CG data",
        description="Alter configuration/calibration/version to bypass arming or envelope limits.",
        likelihood_initial=3,
        impact_initial=4,
        controls=(
            "20-key schema, finite/range/version checks, config hash, missing/duplicate/unknown "
            "rejection and invalid-config arming inhibit"
        ),
        safety_requirements=("SAF-013", "SAF-018"),
        evidence=(P8_RESULTS, P9_RESULTS),
        residual_likelihood=1,
        residual_impact=4,
        external_validation_required=False,
        residual_note=(
            "Host schema/hash rejection verified; formal configuration management and signed "
            "configuration distribution remain external."
        ),
    ),
    Threat(
        id="TH-08",
        stride="Tampering",
        asset_interface="Firmware/software update channel and boot image",
        description="Install unsigned or malicious firmware/update on the FCC.",
        likelihood_initial=4,
        impact_initial=5,
        controls=(
            "Security requirements and host command-authentication baseline exist, but "
            "secure boot, signed update verification, rollback protection and update "
            "provenance are not implemented in P8"
        ),
        safety_requirements=("SAF-018", "SAF-001"),
        evidence=(P8_RESULTS, STANDARDS_README),
        residual_likelihood=4,
        residual_impact=5,
        external_validation_required=True,
        residual_note=(
            "CRITICAL residual (20) escalated as RISK-026: secure boot/update, signing, "
            "rollback protection and target verification are release-blocking external work."
        ),
    ),
    Threat(
        id="TH-09",
        stride="Information Disclosure",
        asset_interface="Symmetric keys, credentials, and key storage",
        description="Compromise keys or exploit weak key handling to forge authenticated commands.",
        likelihood_initial=3,
        impact_initial=5,
        controls=(
            "Test-vector HMAC implementation and constant-time comparison exist; production "
            "key provisioning, HSM/TEE storage, rotation, revocation and zeroisation are absent"
        ),
        safety_requirements=("SAF-018",),
        evidence=(P8_RESULTS,),
        residual_likelihood=3,
        residual_impact=5,
        external_validation_required=True,
        residual_note=(
            "CRITICAL residual (15) escalated as RISK-026: target key management/HSM/TEE "
            "design and independent assessment required before field use."
        ),
    ),
    Threat(
        id="TH-10",
        stride="Denial of Service",
        asset_interface="Datalink and GCS link-health path",
        description="Jam, flood, or drop the datalink to force loss of supervision or unsafe state.",
        likelihood_initial=4,
        impact_initial=4,
        controls=(
            "Deterministic link-health score, loss timer, phase/energy-aware fallback plan "
            "and bounded operator authority/countdown behaviour"
        ),
        safety_requirements=("SAF-006", "SAF-018"),
        evidence=(P7_RESULTS, P9_MIL),
        residual_likelihood=3,
        residual_impact=4,
        external_validation_required=True,
        residual_note=(
            "Deterministic host/reference fallback only; RF jamming/link-budget and external "
            "GCS integration testing pending."
        ),
    ),
    Threat(
        id="TH-11",
        stride="Spoofing",
        asset_interface="Telemetry and operator display",
        description="Spoof or tamper telemetry to mislead the operator during a critical decision.",
        likelihood_initial=3,
        impact_initial=4,
        controls=(
            "Provenance/logging requirements, status-only bridge, prioritised critical alerts "
            "and read-only/fail-closed adapters"
        ),
        safety_requirements=("SAF-014", "SAF-017", "SAF-018"),
        evidence=(P7_RESULTS, P8_RESULTS),
        residual_likelihood=2,
        residual_impact=4,
        external_validation_required=True,
        residual_note=(
            "Target telemetry authentication, anti-replay and display-path validation pending."
        ),
    ),
    Threat(
        id="TH-12",
        stride="Tampering",
        asset_interface="MAVLink/ROS 2 message bridge and adapters",
        description="Malformed or unexpected bridge messages manipulate mission/status handling.",
        likelihood_initial=3,
        impact_initial=4,
        controls=(
            "Schema/type validation, read-only fail-closed adapters, status-only external "
            "bridge boundary and P9 AST boundary audit"
        ),
        safety_requirements=("SAF-001", "SAF-018"),
        evidence=(P7_RESULTS, P9_BOUNDARY),
        residual_likelihood=2,
        residual_impact=4,
        external_validation_required=True,
        residual_note=(
            "Bridges are not runtime-integrated; runtime fuzzing/integration and target "
            "message-broker hardening remain external."
        ),
    ),
    Threat(
        id="TH-13",
        stride="Tampering",
        asset_interface="Build toolchain, dependencies, and evidence pipeline",
        description="Compromised dependency/toolchain produces a manipulated binary or evidence set.",
        likelihood_initial=3,
        impact_initial=4,
        controls=(
            "Pinned versions, SHA-256 provenance manifests, static checks, least-privilege CI "
            "and checked-in evidence; no signed SBOM, artifact signing or reproducible build yet"
        ),
        safety_requirements=("SAF-014", "SAF-018"),
        evidence=(P8_RESULTS, P9_PROVENANCE),
        residual_likelihood=3,
        residual_impact=4,
        external_validation_required=True,
        residual_note=(
            "HIGH residual (12) escalated as RISK-026: signed SBOM/artifacts, reproducible "
            "build and controlled build environment required."
        ),
    ),
    Threat(
        id="TH-14",
        stride="Elevation of Privilege",
        asset_interface="Ground test mode, physical access, and actuator test isolation",
        description="Insider or physical-access misuse activates release/test mode without authority.",
        likelihood_initial=2,
        impact_initial=5,
        controls=(
            "Dedicated test isolation mode, physical safe/arm interlock, role separation, "
            "operator confirmation and planned Iron Bird/flight test cards"
        ),
        safety_requirements=("SAF-012", "SAF-021"),
        evidence=(P3_MATRIX, P7_RESULTS, P9_PROCEDURES),
        residual_likelihood=2,
        residual_impact=4,
        external_validation_required=True,
        residual_note=("Physical access controls and safe/arm hardware testing are NOT_EXECUTED."),
    ),
    Threat(
        id="TH-15",
        stride="Repudiation",
        asset_interface="Event log and evidence storage",
        description="Tamper with or silently lose safety/security event evidence after an incident.",
        likelihood_initial=3,
        impact_initial=4,
        controls=(
            "Fixed 128-record critical-preserving log, UTC/monotonic timestamps, config hash, "
            "run ID/sequence and overflow counters"
        ),
        safety_requirements=("SAF-014", "SAF-018"),
        evidence=(P8_RESULTS, P9_RESULTS),
        residual_likelihood=2,
        residual_impact=4,
        external_validation_required=True,
        residual_note=(
            "Host fixed-memory log tests pass; tamper-evident remote storage, signed logs and "
            "nonvolatile target media validation pending."
        ),
    ),
)


def _band_counts(threats: tuple[Threat, ...], attr: str) -> dict[str, int]:
    counts = {band: 0 for band in THREAT_BANDS}
    for threat in threats:
        counts[str(getattr(threat, attr))] += 1
    return counts


def validate_threat_catalogue(
    project_root: Path, threats: tuple[Threat, ...] = THREATS
) -> list[str]:
    """Return errors for duplicate ids, invalid requirement links, or missing evidence."""

    errors: list[str] = []
    ids = [threat.id for threat in threats]
    if len(set(ids)) != len(ids):
        errors.append("Threat ids must be unique")
    for threat in threats:
        unknown = sorted(set(threat.safety_requirements) - set(EXPECTED_SAFETY_IDS))
        if unknown:
            errors.append(f"{threat.id}: unknown safety requirements {unknown}")
        for relative in threat.evidence:
            if not (project_root / relative).exists():
                errors.append(f"{threat.id}: missing evidence path {relative}")
    if len({threat.stride for threat in threats}) != 6:
        errors.append("Threat model must cover all six STRIDE categories")
    return errors


def security_summary(threats: tuple[Threat, ...] = THREATS) -> dict[str, object]:
    """Compute initial/residual threat counts, bands, means, and escalation totals."""

    total_initial = sum(threat.initial_score for threat in threats)
    total_residual = sum(threat.residual_score for threat in threats)
    high_critical_residual = [
        threat.id for threat in threats if threat.residual_band in {"HIGH", "CRITICAL"}
    ]
    return {
        "threat_count": len(threats),
        "stride_categories": sorted({threat.stride for threat in threats}),
        "initial_band_counts": _band_counts(threats, "initial_band"),
        "residual_band_counts": _band_counts(threats, "residual_band"),
        "mean_initial_score": round(total_initial / len(threats), 2),
        "mean_residual_score": round(total_residual / len(threats), 2),
        "total_initial_score": total_initial,
        "total_residual_score": total_residual,
        "overall_risk_reduction_pct": round(
            100.0 * (total_initial - total_residual) / total_initial, 2
        ),
        "external_validation_required_count": sum(
            1 for threat in threats if threat.external_validation_required
        ),
        "high_critical_residual_count": len(high_critical_residual),
        "high_critical_residual_ids": sorted(high_critical_residual),
        "all_high_critical_residual_external_tracked": all(
            threat.external_validation_required
            for threat in threats
            if threat.residual_band in {"HIGH", "CRITICAL"}
        ),
    }
