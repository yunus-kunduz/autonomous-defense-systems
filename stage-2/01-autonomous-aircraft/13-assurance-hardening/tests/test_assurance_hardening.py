"""Pytest verification for the P11 assurance-hardening reference baseline."""

from __future__ import annotations

import ast
import copy
import csv
import json
import sys
from pathlib import Path
from typing import Any, cast

import pytest

from assurance_hardening import (
    IMPLEMENTATION_LINKS,
    REFERENCE_TEST_PUBLIC_KEY_HEX,
    REFERENCE_TEST_SEED_HEX,
    REGISTERED_VERIFICATION_LINKS,
    audit_p11_boundary,
    audit_traceability,
    build_sbom,
    build_update_envelope,
    evaluate_coverage,
    file_sha256,
    generate_bridge_scenarios,
    p11_source_digest,
    phase_source_digests,
    public_key_from_seed,
    run_sil_bridge,
    sbom_digest,
    sign,
    verify,
    verify_update_envelope,
)
from assurance_hardening.boundary import scan_p11_sources
from assurance_hardening.sil_bridge import (
    BRIDGE_DECISION,
    WATCHDOG_FAULT_HEARTBEAT,
    BridgeFrame,
    ReferenceFccModel,
    build_bridge_driver,
    parse_fcc_config,
)
from assurance_hardening.traceability import RequirementDef, parse_requirement_table

PROJECT_ROOT = Path(__file__).resolve().parents[2]
P11_DIR = PROJECT_ROOT / "13-assurance-hardening"
EVIDENCE_DIR = PROJECT_ROOT / "12-results-and-evidence" / "p11"
P8_CONFIG = PROJECT_ROOT / "08-embedded-software" / "config" / "fcc_config.ini"

EVIDENCE_FILES = (
    "p11_results.md",
    "p11_summary.json",
    "p11_requirement_traceability.csv",
    "p11_traceability_summary.json",
    "p11_sbom.json",
    "p11_update_envelope.json",
    "p11_update_verification.json",
    "p11_sil_bridge_results.csv",
    "p11_sil_bridge_summary.json",
    "p11_boundary_audit.json",
    "p11_artifact_index.csv",
    "p11_provenance.json",
)

RFC8032_VECTORS = (
    (
        "9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60",
        "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a",
        "",
        "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e06522490155"
        "5fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b",
    ),
    (
        "4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed4fb8a6fb",
        "3d4017c3e843895a92b70aa74d1b7ebc9c982ccf2ec4968cc0cd55f12af4660c",
        "72",
        "92a009a9f0d4cab8720e820b5f642540a2b27b5416503f8fb3762223ebdb69da"
        "085ac1e43e15996e458f3613d0f11d8c387b2eaeb4302aeeb00d291612bb0c00",
    ),
    (
        "c5aa8df43f9f837bedb7442f31dcb7b166d38535076f094b85ce3a2e0b4458f7",
        "fc51cd8e6218a1a38da47ed00230f0580816ed13ba3303ac5deb911548908025",
        "af82",
        "6291d657deec24024827e69c3abe01a30ce548a284743a445e3680d7db5ac3ac"
        "18ff9b538d16f290ae67f760984dc6594a7c15e9716ed28dc027beceea1ec40a",
    ),
)


def _load_json(path: Path) -> dict[str, Any]:
    loaded = json.loads(path.read_text(encoding="utf-8"))
    assert isinstance(loaded, dict)
    return cast(dict[str, Any], loaded)


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return [dict(row) for row in csv.DictReader(handle)]


def _synthetic_requirements() -> tuple[
    dict[str, RequirementDef],
    dict[str, RequirementDef],
    dict[str, RequirementDef],
    list[dict[str, str]],
    list[dict[str, str]],
    list[dict[str, str]],
]:
    sys_defs = {
        "SYS-AAA-001": RequirementDef(
            "SYS-AAA-001", "SYS", "Synthetic system requirement", (), ("T",)
        )
    }
    swr_defs = {
        "SWR-AAA-001": RequirementDef(
            "SWR-AAA-001", "SWR", "Synthetic software requirement", ("SYS-AAA-001",), ("T",)
        )
    }
    saf_defs = {
        "SAF-001": RequirementDef(
            "SAF-001", "SAF", "Synthetic safety requirement", ("SYS-AAA-001",), ("I",)
        )
    }
    matrix = [
        {
            "sys_id": "SYS-AAA-001",
            "domain": "Synthetic",
            "requirement_summary": "Synthetic system requirement",
            "software_requirements": "SWR-AAA-001",
            "safety_requirements": "SAF-001",
            "planned_verification": "T",
            "status": "APPROVED_BASELINE",
        }
    ]
    cards = [
        {
            "test_id": "MIL-AAA-001",
            "status": "EXECUTED",
            "requirements": "SWR-AAA-001; SAF-001",
        }
    ]
    p10_rows = [
        {
            "id": "SAF-001",
            "p9_cards": "MIL-AAA-001",
            "evidence": "synthetic/evidence.md",
            "evidence_status": "REFERENCE_EVIDENCE",
        }
    ]
    return sys_defs, swr_defs, saf_defs, matrix, cards, p10_rows


# ---------------------------------------------------------------------------
# Ed25519 reference vectors and fail-closed signature behavior
# ---------------------------------------------------------------------------


def test_ed25519_matches_rfc8032_vectors() -> None:
    for seed_hex, public_hex, message_hex, signature_hex in RFC8032_VECTORS:
        seed = bytes.fromhex(seed_hex)
        message = bytes.fromhex(message_hex)
        expected_public = bytes.fromhex(public_hex)
        expected_signature = bytes.fromhex(signature_hex)

        public = public_key_from_seed(seed)
        signature = sign(seed, message)
        assert public == expected_public
        assert signature == expected_signature
        assert verify(expected_public, message, expected_signature) is True


def test_ed25519_rejects_modified_and_malformed_inputs() -> None:
    seed = bytes.fromhex(RFC8032_VECTORS[1][0])
    public = public_key_from_seed(seed)
    message = bytes.fromhex(RFC8032_VECTORS[1][2])
    signature = sign(seed, message)

    assert verify(public, message + b"\x00", signature) is False
    tampered_signature = bytearray(signature)
    tampered_signature[0] ^= 0x01
    assert verify(public, message, bytes(tampered_signature)) is False
    assert verify(public, message, signature[:-1]) is False
    assert verify(public[:-1], message, signature) is False

    with pytest.raises(ValueError):
        public_key_from_seed(b"short")
    with pytest.raises(ValueError):
        sign(b"short", message)


# ---------------------------------------------------------------------------
# Secure-update envelope build and fail-closed verification
# ---------------------------------------------------------------------------


def _write_artifacts(root: Path) -> None:
    (root / "artifacts").mkdir(parents=True)
    (root / "artifacts" / "a.bin").write_bytes(b"alpha-update-payload")
    (root / "artifacts" / "b.cfg").write_text("key=value\n", encoding="utf-8")


def _build_test_envelope(root: Path) -> dict[str, object]:
    seed = bytes.fromhex(REFERENCE_TEST_SEED_HEX)
    return build_update_envelope(
        root,
        ["artifacts/a.bin", "artifacts/b.cfg"],
        release_id="TEST-REL",
        release_version=2,
        key_id="test-key",
        seed=seed,
        generated_utc="2026-12-18T00:00:00Z",
    )


def test_update_envelope_valid_and_artifact_bound(tmp_path: Path) -> None:
    _write_artifacts(tmp_path)
    envelope = _build_test_envelope(tmp_path)
    trusted = {"test-key": REFERENCE_TEST_PUBLIC_KEY_HEX}

    result = verify_update_envelope(
        envelope, tmp_path, trusted_public_keys=trusted, current_version=1
    )
    assert result["valid"] is True
    assert all(bool(value) for value in cast(dict[str, bool], result["checks"]).values())
    assert result["artifact_count"] == 2

    # Same signed metadata is rejected when the on-disk artifact changes.
    (tmp_path / "artifacts" / "a.bin").write_bytes(b"tampered-on-disk")
    tampered_file = verify_update_envelope(
        envelope, tmp_path, trusted_public_keys=trusted, current_version=1
    )
    assert tampered_file["valid"] is False
    assert cast(dict[str, bool], tampered_file["checks"])["artifacts"] is False


def test_update_envelope_rejects_tamper_rollback_revocation_and_malformed(
    tmp_path: Path,
) -> None:
    _write_artifacts(tmp_path)
    envelope = _build_test_envelope(tmp_path)
    trusted = {"test-key": REFERENCE_TEST_PUBLIC_KEY_HEX}

    tampered = copy.deepcopy(envelope)
    payload = cast(dict[str, object], tampered["payload"])
    payload["release_id"] = "TAMPERED"
    tampered["payload"] = payload
    tampered_result = verify_update_envelope(
        tampered, tmp_path, trusted_public_keys=trusted, current_version=1
    )
    assert tampered_result["valid"] is False
    assert cast(dict[str, bool], tampered_result["checks"])["payload_digest"] is False
    assert cast(dict[str, bool], tampered_result["checks"])["signature"] is False

    rollback = verify_update_envelope(
        envelope, tmp_path, trusted_public_keys=trusted, current_version=2
    )
    assert rollback["valid"] is False
    assert cast(dict[str, bool], rollback["checks"])["anti_rollback"] is False

    revoked = verify_update_envelope(
        envelope,
        tmp_path,
        trusted_public_keys=trusted,
        current_version=1,
        revoked_key_ids=("test-key",),
    )
    assert revoked["valid"] is False
    assert cast(dict[str, bool], revoked["checks"])["trusted_key"] is False

    unknown = verify_update_envelope(
        envelope,
        tmp_path,
        trusted_public_keys={"other-key": REFERENCE_TEST_PUBLIC_KEY_HEX},
        current_version=1,
    )
    assert unknown["valid"] is False
    assert "unknown signing key_id" in " ".join(cast(list[str], unknown["errors"]))

    malformed = verify_update_envelope({}, tmp_path, trusted_public_keys=trusted, current_version=1)
    assert malformed["valid"] is False
    assert cast(dict[str, bool], malformed["checks"])["format"] is False


def test_update_envelope_build_guards_unsafe_and_duplicate_paths(tmp_path: Path) -> None:
    _write_artifacts(tmp_path)
    seed = bytes.fromhex(REFERENCE_TEST_SEED_HEX)

    def build(paths: list[str]) -> dict[str, object]:
        return build_update_envelope(
            tmp_path,
            paths,
            release_id="TEST-GUARD",
            release_version=2,
            key_id="test-key",
            seed=seed,
            generated_utc="2026-12-18T00:00:00Z",
        )

    for unsafe_path in ("../outside.bin", "/etc/passwd", "artifacts\\a.bin", "artifacts/../a.bin"):
        with pytest.raises(ValueError, match="unsafe artifact path"):
            build([unsafe_path])

    with pytest.raises(ValueError, match="duplicate artifact path"):
        build(["artifacts/a.bin", "artifacts/a.bin"])

    outside = tmp_path.parent / "p11-outside-secret.bin"
    outside.write_bytes(b"outside")
    link = tmp_path / "artifacts" / "escape.bin"
    link.symlink_to(outside)
    with pytest.raises(ValueError, match="unsafe artifact path"):
        build(["artifacts/escape.bin"])


# ---------------------------------------------------------------------------
# SBOM determinism and structure
# ---------------------------------------------------------------------------


def test_sbom_is_deterministic_cyclonedx_subset() -> None:
    first = build_sbom(PROJECT_ROOT)
    second = build_sbom(PROJECT_ROOT)
    assert sbom_digest(first) == sbom_digest(second)
    assert first == second
    assert first["bomFormat"] == "CycloneDX"
    assert first["specVersion"] == "1.5"
    assert first["serialNumber"] == second["serialNumber"]
    assert "vulnerabilities" not in first

    components = cast(list[dict[str, object]], first["components"])
    assert len(components) == 13
    names = {str(component["name"]) for component in components}
    assert {
        "hybrid-vtol-p3",
        "hybrid-vtol-p4",
        "hybrid-vtol-p5",
        "hybrid-vtol-p6",
        "hybrid-vtol-p7",
        "fcc-embedded",
        "hybrid-vtol-p9",
        "hybrid-vtol-p10",
        "hybrid-vtol-p11",
    }.issubset(names)
    assert {"numpy", "scipy", "matplotlib", "pymavlink"}.issubset(names)
    assert any(
        "not produced by a certified/compliant SBOM tool" in str(first["metadata"]) for _ in [0]
    )
    dependencies = cast(list[dict[str, object]], first["dependencies"])
    assert len(dependencies) == 10  # root + 9 first-party packages
    for component in components:
        hashes = component.get("hashes")
        if "hybrid-vtol:phase" in str(component.get("properties")):
            assert isinstance(hashes, list)
            assert str(cast(list[dict[str, object]], hashes)[0]["content"]).__len__() == 64


# ---------------------------------------------------------------------------
# Traceability audit and synthetic gap detection
# ---------------------------------------------------------------------------


def test_traceability_audit_counts_and_zero_gaps() -> None:
    result = audit_traceability(PROJECT_ROOT)
    summary = cast(dict[str, object], result["summary"])
    assert summary["sys_count"] == 43
    assert summary["swr_count"] == 31
    assert summary["saf_count"] == 22
    assert summary["requirement_count"] == 96
    assert summary["requirements_covered"] == 96
    assert summary["coverage_pct"] == 100.0
    assert summary["p9_card_count"] == 45
    assert summary["p9_executed_card_count"] == 32
    assert summary["p9_not_executed_card_count"] == 13
    assert summary["sys_direct_p9_count"] == 31
    assert summary["swr_direct_p9_count"] == 18
    assert summary["saf_direct_p9_count"] == 22
    assert summary["sys_via_swr_count"] == 12
    assert summary["swr_registered_only_count"] == 13
    assert summary["gap_count"] == 0
    assert summary["issue_count"] == 0
    assert summary["doc_matrix_mismatch_count"] == 0
    assert result["gaps"] == []
    assert result["issues"] == []
    assert set(IMPLEMENTATION_LINKS) == {
        str(row["requirement_id"])
        for row in cast(list[dict[str, str]], result["rows"])
        if row["kind"] == "SWR"
    }
    assert len(REGISTERED_VERIFICATION_LINKS) == 13

    sys_doc = (
        PROJECT_ROOT / "01-requirements" / "system-requirements" / "system_requirements.md"
    ).read_text(encoding="utf-8")
    swr_doc = (
        PROJECT_ROOT / "01-requirements" / "software-requirements" / "software_requirements.md"
    ).read_text(encoding="utf-8")
    saf_doc = (
        PROJECT_ROOT / "01-requirements" / "safety-requirements" / "safety_requirements.md"
    ).read_text(encoding="utf-8")
    assert len(parse_requirement_table(sys_doc, "SYS")) == 43
    assert len(parse_requirement_table(swr_doc, "SWR")) == 31
    assert len(parse_requirement_table(saf_doc, "SAF")) == 22


def test_traceability_synthetic_tamper_detects_gaps_and_mismatches() -> None:
    sys_defs, swr_defs, saf_defs, matrix, cards, p10_rows = _synthetic_requirements()
    clean = evaluate_coverage(
        sys_defs,
        swr_defs,
        saf_defs,
        matrix,
        cards,
        p10_rows,
        implementation_links={"SWR-AAA-001": ("impl.py",)},
        registered_links={},
        link_exists=lambda _path: True,
    )
    summary = cast(dict[str, object], clean["summary"])
    assert clean["gaps"] == []
    assert clean["issues"] == []
    assert summary["requirements_covered"] == 3
    assert summary["sys_via_swr_count"] == 1

    # Remove the implementation link and P10 record: gaps must appear.
    missing = evaluate_coverage(
        sys_defs,
        swr_defs,
        saf_defs,
        matrix,
        cards,
        [],
        implementation_links={},
        registered_links={},
        link_exists=lambda _path: True,
    )
    gap_types = {str(item["gap_type"]) for item in cast(list[dict[str, str]], missing["gaps"])}
    assert "MISSING_IMPLEMENTATION_LINK" in gap_types
    assert "MISSING_P10_RECORD" in gap_types
    missing_summary = cast(dict[str, object], missing["summary"])
    assert cast(int, missing_summary["gap_count"]) >= 2

    # Parent-column / matrix disagreement is reported, not hidden.
    bad_matrix = [dict(matrix[0], software_requirements="—")]
    mismatch = evaluate_coverage(
        sys_defs,
        swr_defs,
        saf_defs,
        bad_matrix,
        cards,
        p10_rows,
        implementation_links={"SWR-AAA-001": ("impl.py",)},
        registered_links={},
        link_exists=lambda _path: True,
    )
    issue_kinds = {str(item["kind"]) for item in cast(list[dict[str, str]], mismatch["issues"])}
    assert "DOC_MATRIX_MISMATCH" in issue_kinds

    # Missing card tag on P10 row is reported against current P9 cards.
    bad_p10 = [dict(p10_rows[0], p9_cards="OTHER-CARD")]
    card_mismatch = evaluate_coverage(
        sys_defs,
        swr_defs,
        saf_defs,
        matrix,
        cards,
        bad_p10,
        implementation_links={"SWR-AAA-001": ("impl.py",)},
        registered_links={},
        link_exists=lambda _path: True,
    )
    assert "P10_CARD_MISMATCH" in {
        str(item["kind"]) for item in cast(list[dict[str, str]], card_mismatch["issues"])
    }

    # Unexpected matrix columns are reported explicitly.
    bad_columns = [{"sys_id": "SYS-AAA-001", "unexpected": "value"}]
    column_issue = evaluate_coverage(
        sys_defs,
        swr_defs,
        saf_defs,
        bad_columns,
        cards,
        p10_rows,
        implementation_links={"SWR-AAA-001": ("impl.py",)},
        registered_links={},
        link_exists=lambda _path: True,
    )
    assert "MATRIX_COLUMNS" in {
        str(item["kind"]) for item in cast(list[dict[str, str]], column_issue["issues"])
    }


# ---------------------------------------------------------------------------
# Host component SIL bridge
# ---------------------------------------------------------------------------


def test_sil_bridge_reference_and_c_driver_zero_mismatch() -> None:
    limits = parse_fcc_config(P8_CONFIG)
    assert limits.aileron_limit_rad == pytest.approx(0.5, abs=1e-7)
    assert limits.elevator_limit_rad == pytest.approx(0.45, abs=1e-7)
    assert limits.rudder_limit_rad == pytest.approx(0.5, abs=1e-7)
    assert limits.tilt_min_rad == 0.0
    assert limits.tilt_max_rad == pytest.approx(1.570796, abs=1e-7)
    assert limits.watchdog_timeout_ms == 150
    assert limits.watchdog_max_missed_frames == 2

    binary = build_bridge_driver(PROJECT_ROOT)
    assert binary.is_file()
    scenarios = generate_bridge_scenarios(PROJECT_ROOT, p6_scenario_names=())
    assert [scenario.name for scenario in scenarios] == [
        "p3_hover_trim",
        "p3_wing_trim",
        "saturation_sweep",
        "health_degraded_gate",
    ]
    result = run_sil_bridge(PROJECT_ROOT, scenarios=scenarios, build=False)
    assert result["decision"] == BRIDGE_DECISION
    assert result["scenario_count"] == 4
    assert result["frame_count"] == 14
    assert result["matched_frame_count"] == 14
    assert result["mismatch_count"] == 0
    assert result["max_abs_output_error"] == 0.0
    checks = cast(dict[str, bool], result["checks"])
    assert checks["build_ok"] is True
    assert checks["all_frames_match"] is True
    assert checks["clamp_path_exercised"] is True
    assert checks["health_gate_exercised"] is True
    assert checks["both_trim_modes_present"] is True

    frames = cast(list[dict[str, object]], result["frames"])
    saturation = [row for row in frames if row["scenario"] == "saturation_sweep"]
    assert [row["clamp_flags"] for row in saturation] == [0, 63, 63, 0]
    health = [row for row in frames if row["scenario"] == "health_degraded_gate"]
    assert [row["status"] for row in health] == [0, 0, -8, -8]
    assert [row["health"] for row in health] == [0, 1, 2, 0]
    assert [row["gate_ok"] for row in health] == ["true", "true", "false", "false"]


def test_sil_bridge_reference_handles_nonfinite_command() -> None:
    limits = parse_fcc_config(P8_CONFIG)
    from assurance_hardening.sil_bridge import ReferenceFccModel

    model = ReferenceFccModel(limits)
    output = model.step(BridgeFrame(sequence=0, aileron_rad=0.1, elevator_rad=float("nan")))
    assert output.status == -2
    assert output.valid is False
    assert output.aileron_rad == 0.0
    assert output.clamp_flags == 0


# ---------------------------------------------------------------------------
# Boundary scan
# ---------------------------------------------------------------------------


def test_boundary_scan_passes_and_detects_synthetic_violation(tmp_path: Path) -> None:
    real = audit_p11_boundary(PROJECT_ROOT)
    assert real["passed"] is True
    assert real["second_release_path_added"] is False
    assert real["weapon_effector_targeting_interface_added"] is False
    scan = cast(dict[str, object], real["p11_package_scan"])
    assert scan["passed"] is True
    assert scan["finding_count"] == 0
    assert int(cast(int, scan["files_scanned"])) >= 8

    bad_root = tmp_path / "project"
    bad_source = bad_root / "13-assurance-hardening" / "src" / "bad.py"
    bad_source.parent.mkdir(parents=True)
    bad_source.write_text("def cargo_release():\n    return None\n", encoding="utf-8")
    bad_scan = scan_p11_sources(bad_root)
    assert bad_scan["passed"] is False
    assert bad_scan["finding_count"] == 1
    findings = cast(list[dict[str, str]], bad_scan["findings"])
    assert findings[0]["identifier"] == "cargo_release"


# ---------------------------------------------------------------------------
# Evidence consistency
# ---------------------------------------------------------------------------


def test_p11_evidence_files_consistent_with_sources() -> None:
    for name in EVIDENCE_FILES:
        path = EVIDENCE_DIR / name
        assert path.is_file(), f"missing P11 evidence file: {name}"
        assert path.stat().st_size > 0

    summary = _load_json(EVIDENCE_DIR / "p11_summary.json")
    assert summary["phase"] == "P11"
    assert summary["status"] == "ASSURANCE_HARDENING_REFERENCE_COMPLETE_WITH_EXTERNAL_GAPS"
    assert summary["operational_release_authorized"] is False
    assert summary["certification_claimed"] is False
    assert summary["airworthiness_claimed"] is False
    checks = cast(dict[str, object], summary["checks"])
    assert checks["all_passed"] is True
    assert all(bool(value) for value in checks.values())

    provenance = _load_json(EVIDENCE_DIR / "p11_provenance.json")
    assert provenance["source_digest_sha256"] == p11_source_digest(PROJECT_ROOT)
    assert summary["source_digest_sha256"] == provenance["source_digest_sha256"]
    baseline_inputs = cast(list[dict[str, object]], provenance["baseline_inputs"])
    assert len(baseline_inputs) >= 11
    for item in baseline_inputs:
        path = PROJECT_ROOT / str(item["path"])
        assert path.is_file()
        assert path.stat().st_size == int(cast(int, item["bytes"]))
        assert file_sha256(path) == item["sha256"]

    artifact_index = cast(dict[str, object], summary["artifact_index"])
    index_path = EVIDENCE_DIR / "p11_artifact_index.csv"
    assert artifact_index["sha256"] == file_sha256(index_path)
    rows = _read_csv(index_path)
    assert len(rows) == artifact_index["entry_count"]
    for row in rows:
        path = PROJECT_ROOT / row["path"]
        assert path.is_file()
        assert path.stat().st_size == int(row["bytes"])
        assert file_sha256(path) == row["sha256"]

    sbom_doc = _load_json(EVIDENCE_DIR / "p11_sbom.json")
    assert sbom_doc == build_sbom(PROJECT_ROOT)
    assert sbom_digest(sbom_doc) == cast(dict[str, object], summary["sbom"])["sha256_canonical"]
    assert cast(dict[str, object], summary["sbom"])["deterministic"] is True

    envelope = _load_json(EVIDENCE_DIR / "p11_update_envelope.json")
    verification = verify_update_envelope(
        envelope,
        PROJECT_ROOT,
        trusted_public_keys={"p11-reference-test-key": REFERENCE_TEST_PUBLIC_KEY_HEX},
        current_version=1,
    )
    assert verification["valid"] is True
    update_summary = cast(dict[str, object], summary["secure_update"])
    update_evidence = _load_json(EVIDENCE_DIR / "p11_update_verification.json")
    assert update_evidence["valid"] is True
    assert update_summary["valid"] is True
    negative_cases = cast(list[dict[str, object]], update_evidence["negative_cases"])
    assert len(negative_cases) >= 6
    assert all(bool(case["rejected"]) for case in negative_cases)
    for case in negative_cases:
        assert case["errors"]

    bridge_summary = _load_json(EVIDENCE_DIR / "p11_sil_bridge_summary.json")
    bridge_overall = cast(dict[str, object], summary["sil_bridge"])
    assert bridge_summary["decision"] == "HOST_COMPONENT_SIL_FEASIBILITY_ONLY"
    assert bridge_overall["decision"] == "HOST_COMPONENT_SIL_FEASIBILITY_ONLY"
    assert bridge_summary["mismatch_count"] == 0
    assert bridge_overall["mismatch_count"] == 0
    assert bridge_summary["frame_count"] == bridge_overall["frame_count"]
    bridge_rows = _read_csv(EVIDENCE_DIR / "p11_sil_bridge_results.csv")
    assert len(bridge_rows) == bridge_summary["frame_count"]
    assert all(row["matched"] == "true" for row in bridge_rows)
    assert any(row["group"] == "P6_scenario" for row in bridge_rows)
    bridge_checks = cast(dict[str, object], bridge_summary["checks"])
    assert bridge_checks["all_passed"] is True

    boundary = _load_json(EVIDENCE_DIR / "p11_boundary_audit.json")
    assert boundary["passed"] is True
    assert boundary["p11_package_scan"]["finding_count"] == 0
    assert boundary["p10_boundary_snapshot"]["passed"] is True

    trace_summary = _load_json(EVIDENCE_DIR / "p11_traceability_summary.json")
    trace_rows = _read_csv(EVIDENCE_DIR / "p11_requirement_traceability.csv")
    assert len(trace_rows) == 96
    assert trace_summary["summary"]["gap_count"] == 0
    assert trace_summary["summary"]["issue_count"] == 0
    assert sum(1 for row in trace_rows if row["kind"] == "SYS") == 43
    assert sum(1 for row in trace_rows if row["kind"] == "SWR") == 31
    assert sum(1 for row in trace_rows if row["kind"] == "SAF") == 22

    results_md = (EVIDENCE_DIR / "p11_results.md").read_text(encoding="utf-8")
    assert "ASSURANCE_HARDENING_REFERENCE_COMPLETE_WITH_EXTERNAL_GAPS" in results_md
    assert "operational_release_authorized=false" in results_md
    assert "HOST_COMPONENT_SIL_FEASIBILITY_ONLY" in results_md
    assert "no cargo-release command path" in results_md


def test_p11_package_metadata_is_stdlib_only() -> None:
    text = (P11_DIR / "pyproject.toml").read_text(encoding="utf-8")
    assert 'name = "hybrid-vtol-p11"' in text
    assert 'version = "0.1.0"' in text
    assert "dependencies = []" in text
    assert 'requires-python = ">=3.10"' in text

    allowed = set(sys.stdlib_module_names) | {
        "assurance_hardening",
        "hybrid_vtol",
        "gnc_fms",
    }
    imported: set[str] = set()
    for path in sorted((P11_DIR / "src").rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                imported.add(node.module.split(".")[0])
    assert imported <= allowed, f"unexpected non-stdlib imports: {sorted(imported - allowed)}"
    assert canonical_json_bytes_for_test() == b'{"a":2,"b":1}'
    assert len(sign(bytes(range(32)), b"p11")) == 64


def canonical_json_bytes_for_test() -> bytes:
    from assurance_hardening import canonical_json_bytes

    return canonical_json_bytes({"b": 1, "a": 2})


def test_sil_bridge_reference_zero_required_mask_requires_all_heartbeats() -> None:
    limits = parse_fcc_config(P8_CONFIG)
    model = ReferenceFccModel(limits)
    frame = BridgeFrame(sequence=0, heartbeat_mask=0, required_mask=0, frame_elapsed_ms=0)
    assert model.step(frame).gate_ok is True
    assert model.step(frame).gate_ok is True
    faulted = model.step(frame)
    assert faulted.gate_ok is False
    assert faulted.watchdog_fault_flags & WATCHDOG_FAULT_HEARTBEAT


def test_boundary_scan_checks_import_components_asnames_and_keywords(tmp_path: Path) -> None:
    project = tmp_path / "project"
    source = project / "13-assurance-hardening" / "src"
    source.mkdir(parents=True)
    (source / "fixture.py").write_text(
        "import weapon_system.core\n"
        "from weapon_system import helper\n"
        "import foo as effector\n"
        "from bar import baz as targeting\n"
        "g(targeting=1)\n",
        encoding="utf-8",
    )
    result = scan_p11_sources(project)
    assert result["passed"] is False
    findings = cast(list[dict[str, str]], result["findings"])
    assert sorted(finding["identifier"] for finding in findings) == sorted(
        ["weapon_system", "weapon_system", "effector", "targeting", "targeting"]
    )


def test_boundary_snapshot_requires_real_bool(tmp_path: Path) -> None:
    project = tmp_path / "project"
    source = project / "13-assurance-hardening" / "src"
    source.mkdir(parents=True)
    (source / "module.py").write_text("VALUE = 1\n", encoding="utf-8")
    snapshot = project / "12-results-and-evidence" / "p10" / "p10_boundary_audit.json"
    snapshot.parent.mkdir(parents=True)
    payload = {
        "passed": "false",
        "second_release_path_added": False,
        "weapon_effector_targeting_interface_added": False,
    }
    snapshot.write_text(json.dumps(payload), encoding="utf-8")
    result = audit_p11_boundary(project)
    p10_snapshot = cast(dict[str, Any], result["p10_boundary_snapshot"])
    assert p10_snapshot["passed"] is False
    assert result["passed"] is False

    snapshot.write_text(json.dumps({**payload, "passed": True}), encoding="utf-8")
    assert audit_p11_boundary(project)["passed"] is True


def test_source_digest_ignores_build_only_below_project_root(tmp_path: Path) -> None:
    def populate(root: Path) -> Path:
        source = root / "13-assurance-hardening" / "src"
        source.mkdir(parents=True)
        (source / "module.py").write_text("VALUE = 1\n", encoding="utf-8")
        return root

    plain = populate(tmp_path / "plain")
    under_build = populate(tmp_path / "build" / "project")
    assert phase_source_digests(under_build) == phase_source_digests(plain)
    assert phase_source_digests(plain)["P11"]["file_count"] == 1
