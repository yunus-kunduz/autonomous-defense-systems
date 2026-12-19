"""P10 baseline artifact hashing, source digests, and release-manifest construction."""

from __future__ import annotations

import hashlib
from pathlib import Path

from .models import RegulatoryItem, ReleaseCheckItem

PHASE_DIRS: tuple[str, ...] = (
    "03-flight-dynamics-and-aerodynamics",
    "04-environment-and-sensors",
    "05-estimation-and-sensor-fusion",
    "06-guidance-navigation-control",
    "07-mission-autonomy-and-failsafe",
    "08-embedded-software",
    "09-verification-and-validation",
    "10-safety-and-security",
)

BASELINE_DOC_PATHS: tuple[str, ...] = (
    "README.md",
    "CHANGELOG.md",
    "00-program-management/roadmap/roadmap.md",
    "00-program-management/risk-register/risk_register.md",
    "00-program-management/traceability/traceability_matrix.csv",
    "00-program-management/decisions/ADR-0001-product-scope-and-safety-boundary.md",
    "00-program-management/decisions/ADR-0002-civil-relief-cargo-release.md",
    "01-requirements/conops/conops.md",
    "01-requirements/system-requirements/system_requirements.md",
    "01-requirements/software-requirements/software_requirements.md",
    "01-requirements/safety-requirements/safety_requirements.md",
    "01-requirements/acceptance-criteria/acceptance_criteria.md",
    "02-architecture/system-architecture/system_architecture.md",
    "02-architecture/software-architecture/software_architecture.md",
    "02-architecture/face-ima-design/face_ima_design.md",
    "02-architecture/interfaces/ICD.md",
    "02-architecture/state-machines/flight_state_machine.md",
    "02-architecture/standards/README.md",
    "02-architecture/standards/do178c/README.md",
    "02-architecture/standards/do178c/verification_evidence_matrix.csv",
    "02-architecture/standards/arinc653/partition_schedule.xml",
    "02-architecture/standards/mavlink/hybrid_vtol.xml",
    "02-architecture/standards/face/face_component_register.json",
)

CONFIG_PATHS: tuple[str, ...] = (
    "08-embedded-software/config/fcc_config.ini",
    "03-flight-dynamics-and-aerodynamics/pyproject.toml",
    "04-environment-and-sensors/pyproject.toml",
    "05-estimation-and-sensor-fusion/pyproject.toml",
    "06-guidance-navigation-control/pyproject.toml",
    "07-mission-autonomy-and-failsafe/pyproject.toml",
    "09-verification-and-validation/pyproject.toml",
    "10-safety-and-security/pyproject.toml",
)

P10_INPUT_PATHS: tuple[str, ...] = (
    "00-program-management/traceability/traceability_matrix.csv",
    "00-program-management/risk-register/risk_register.md",
    "01-requirements/system-requirements/system_requirements.md",
    "01-requirements/software-requirements/software_requirements.md",
    "01-requirements/safety-requirements/safety_requirements.md",
    "02-architecture/interfaces/ICD.md",
    "02-architecture/standards/do178c/verification_evidence_matrix.csv",
    "08-embedded-software/config/fcc_config.ini",
    "12-results-and-evidence/p3/p3_release_gate_matrix.csv",
    "12-results-and-evidence/p8/p8_summary.json",
    "12-results-and-evidence/p9/p9_summary.json",
    "12-results-and-evidence/p9/p9_boundary_scan.json",
    "12-results-and-evidence/p9/p9_test_cards.csv",
    "12-results-and-evidence/p9/p9_provenance.json",
)

EXCLUDED_SOURCE_DIR_NAMES: frozenset[str] = frozenset(
    {
        "__pycache__",
        "build",
        "dist",
        ".pytest_cache",
        ".ruff_cache",
        ".mypy_cache",
        ".egg-info",
        "coverage",
    }
)

# Transient files created by local test/coverage runs must never enter a source
# digest, otherwise committed evidence depends on the developer's working tree.
TRANSIENT_FILE_NAMES: frozenset[str] = frozenset({".coverage", ".DS_Store", "Thumbs.db"})
TRANSIENT_FILE_SUFFIXES: tuple[str, ...] = (".pyc", ".pyo")


def _is_transient_file(path: Path) -> bool:
    return (
        path.name in TRANSIENT_FILE_NAMES
        or path.name.startswith(".coverage.")
        or path.suffix in TRANSIENT_FILE_SUFFIXES
    )


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def digest_relative_files(project_root: Path, relative_paths: list[Path]) -> str:
    """Hash sorted relative paths and bytes for reproducible source input digests."""

    digest = hashlib.sha256()
    for path in sorted(relative_paths, key=lambda item: str(item.relative_to(project_root))):
        relative = path.relative_to(project_root).as_posix()
        digest.update(relative.encode("utf-8"))
        digest.update(path.read_bytes())
    return digest.hexdigest()


def _phase_files(phase_root: Path) -> list[Path]:
    files: list[Path] = []
    for path in sorted(phase_root.rglob("*")):
        if not path.is_file():
            continue
        relative_parts = path.relative_to(phase_root).parts
        if any(part in EXCLUDED_SOURCE_DIR_NAMES for part in relative_parts):
            continue
        if any(part.endswith(".egg-info") for part in relative_parts):
            continue
        if _is_transient_file(path):
            continue
        files.append(path)
    return files


def phase_source_digests(
    project_root: Path, phase_dirs: tuple[str, ...] = PHASE_DIRS
) -> dict[str, str]:
    """Return a SHA-256 source/config/tests digest for each P3-P10 package directory."""

    digests: dict[str, str] = {}
    for phase_dir in phase_dirs:
        root = project_root / phase_dir
        if not root.exists():
            continue
        files = _phase_files(root)
        digests[phase_dir] = digest_relative_files(project_root, files)
    return digests


def p10_analysis_source_digest(project_root: Path) -> str:
    """Digest P10 package files plus baseline inputs consumed by the P10 analysis."""

    p10_root = project_root / "10-safety-and-security"
    files: list[Path] = [p10_root / "pyproject.toml"]
    for pattern in ("src/**/*.py", "tests/**/*.py", "scripts/**/*.py", "README.md"):
        files.extend(sorted(p10_root.glob(pattern)))
    files.extend(project_root / relative for relative in P10_INPUT_PATHS)
    unique = sorted({path for path in files if path.exists()})
    return digest_relative_files(project_root, unique)


def build_artifact_index(project_root: Path) -> list[dict[str, object]]:
    """Build deterministic SHA-256 artifact rows for P0-P9 evidence/docs/config."""

    rows: list[dict[str, object]] = []
    entries: list[tuple[str, Path]] = []

    evidence_root = project_root / "12-results-and-evidence"
    baseline_evidence = evidence_root / "p0-p2-baseline-evidence.md"
    if baseline_evidence.exists():
        entries.append(("evidence_p0_p2", baseline_evidence))
    for phase in ("p3", "p4", "p5", "p6", "p7", "p8", "p9"):
        phase_root = evidence_root / phase
        if not phase_root.exists():
            continue
        for path in sorted(phase_root.rglob("*")):
            if path.is_file():
                entries.append(("evidence_" + phase, path))

    for relative in BASELINE_DOC_PATHS:
        path = project_root / relative
        if path.exists():
            entries.append(("baseline_document", path))
    for relative in CONFIG_PATHS:
        path = project_root / relative
        if path.exists():
            entries.append(("configuration", path))

    entries.sort(key=lambda item: (item[0], item[1].relative_to(project_root).as_posix()))
    for index, (category, path) in enumerate(entries, start=1):
        rows.append(
            {
                "artifact_id": f"ART-{index:04d}",
                "category": category,
                "path": path.relative_to(project_root).as_posix(),
                "bytes": path.stat().st_size,
                "sha256": file_sha256(path),
            }
        )
    return rows


def build_release_manifest(
    *,
    generated_utc: str,
    artifact_rows: list[dict[str, object]],
    artifact_index_sha256: str,
    source_digests: dict[str, str],
    p10_source_digest: str,
    checklist: tuple[ReleaseCheckItem, ...],
    regulatory_items: tuple[RegulatoryItem, ...],
    checklist_summary: dict[str, object],
    safety_summary: dict[str, object],
    fmea_summary: dict[str, object],
    fta_summaries: list[dict[str, object]],
    security_summary: dict[str, object],
    regulatory_summary: dict[str, object],
    boundary_audit: dict[str, object],
    test_card_baseline: dict[str, object],
    evidence_files: tuple[str, ...],
) -> dict[str, object]:
    """Construct the machine-readable P10 reference release manifest."""

    external_check_ids = sorted(
        item.id for item in checklist if item.status == "EXTERNAL_ACTION_REQUIRED"
    )
    limited_check_ids = sorted(
        item.id for item in checklist if item.status == "PASS_WITH_LIMITATION"
    )
    external_regulatory_ids = sorted(
        item.id for item in regulatory_items if item.status == "EXTERNAL_ACTION_REQUIRED"
    )
    fta_brief = [
        {
            "tree_id": item["tree_id"],
            "top_event_probability_per_hour": item["top_event_probability_per_hour"],
            "minimal_cut_set_count": item["minimal_cut_set_count"],
            "minimum_cut_set_order": item["minimum_cut_set_order"],
        }
        for item in fta_summaries
    ]
    return {
        "phase": "P10",
        "generated_utc": generated_utc,
        "release_id": "P10-REF-0.1.0",
        "release_status": "REFERENCE_BASELINE_COMPLETE_WITH_EXTERNAL_GAPS",
        "operational_release_authorized": False,
        "certification_claimed": False,
        "airworthiness_claimed": False,
        "package": {"name": "hybrid-vtol-p10", "version": "0.1.0"},
        "source_digest_sha256": p10_source_digest,
        "phase_source_digests": source_digests,
        "artifact_index": {
            "path": "p10_artifact_index.csv",
            "entry_count": len(artifact_rows),
            "sha256": artifact_index_sha256,
        },
        "release_checklist": {
            "summary": checklist_summary,
            "limitation_item_ids": limited_check_ids,
            "external_action_item_ids": external_check_ids,
        },
        "safety_requirements": safety_summary,
        "fmea": fmea_summary,
        "fta": fta_brief,
        "security": security_summary,
        "regulatory": {
            "summary": regulatory_summary,
            "external_action_ids": external_regulatory_ids,
        },
        "test_card_baseline": test_card_baseline,
        "boundary_audit": {
            "passed": boundary_audit["passed"],
            "second_release_path_added": boundary_audit["second_release_path_added"],
            "weapon_effector_targeting_interface_added": boundary_audit[
                "weapon_effector_targeting_interface_added"
            ],
            "product_python_files_scanned": boundary_audit["product_python_scan"]["files_scanned"]
            if isinstance(boundary_audit["product_python_scan"], dict)
            else None,
            "product_python_identifiers_scanned": boundary_audit["product_python_scan"][
                "identifiers_scanned"
            ]
            if isinstance(boundary_audit["product_python_scan"], dict)
            else None,
        },
        "p10_evidence_files": list(evidence_files),
        "not_claimed": [
            "DO-178C certification, DAL/IDAL assignment, or authority acceptance",
            "airworthiness, type certification, permit-to-fly, SORA/airspace/spectrum approval",
            "operational release, flight readiness, or insurance cover",
            "executed HIL, Iron Bird, or flight tests",
            "hardware completion or target RTOS/IMA execution",
            "quantitative field reliability or probability of failure from illustrative FMEA/FTA inputs",
        ],
        "open_external_actions": {
            "release_checklist_ids": external_check_ids,
            "regulatory_item_ids": external_regulatory_ids,
            "notes": [
                "Execute and document HIL/Iron Bird/flight cards (13 NOT_EXECUTED).",
                "Close target/qualified coverage, target timing/hardware watchdog, and full P3-P7-to-C SIL gaps.",
                "Implement target crypto/TEE, key management, secure boot/update, signed SBOM, and independent penetration test.",
                "Obtain regulatory/airspace/spectrum/permit/insurance/drop-zone approvals and an authorised industry partner.",
                "Validate aerodynamics/propulsion, actuator dynamics/rate limits, sensors/thermal, human factors, and physical release/latch hardware.",
            ],
        },
    }
