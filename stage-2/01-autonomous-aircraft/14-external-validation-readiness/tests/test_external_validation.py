"""Pytest verification for the P12 external-validation readiness baseline."""

from __future__ import annotations

import ast
import copy
import csv
import json
import re
import sys
from pathlib import Path
from typing import Any, cast

import pytest

from external_validation import (
    CAMPAIGN_STATUS,
    EXECUTION_READINESS,
    EXTERNAL_ACTION_STATUS,
    P12_BASELINE_INPUTS,
    SECURITY_STATUS,
    TOOLCHAIN_STATUS,
    audit_p12_boundary,
    baseline_input_rows,
    build_campaigns,
    build_external_actions,
    build_readiness_gates,
    build_security_actions,
    build_toolchain_plan,
    campaign_summary,
    evaluate_readiness,
    external_action_summary,
    file_sha256,
    load_do178c_objectives,
    load_fmea,
    load_p10_summary,
    load_p11_summary,
    load_regulatory_items,
    load_risk_ids,
    load_test_cards,
    load_threats,
    p12_source_digest,
    p12_source_files,
    security_summary,
    toolchain_summary,
)
from external_validation.boundary import scan_p12_sources

PROJECT_ROOT = Path(__file__).resolve().parents[2]
P12_DIR = PROJECT_ROOT / "14-external-validation-readiness"
EVIDENCE_DIR = PROJECT_ROOT / "12-results-and-evidence" / "p12"

EVIDENCE_FILES = (
    "p12_results.md",
    "p12_summary.json",
    "p12_campaign_plan.csv",
    "p12_campaign_readiness.json",
    "p12_toolchain_plan.csv",
    "p12_security_roadmap.csv",
    "p12_regulatory_actions.csv",
    "p12_readiness_gates.csv",
    "p12_readiness_evaluation.json",
    "p12_boundary_audit.json",
    "p12_artifact_index.csv",
    "p12_provenance.json",
)


def _load_json(path: Path) -> dict[str, Any]:
    loaded = json.loads(path.read_text(encoding="utf-8"))
    assert isinstance(loaded, dict)
    return cast(dict[str, Any], loaded)


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return [dict(row) for row in csv.DictReader(handle)]


def _cards() -> list[dict[str, str]]:
    return load_test_cards(PROJECT_ROOT)


def test_campaign_catalogue_counts_levels_ordering_and_status() -> None:
    campaigns = build_campaigns(_cards())
    summary = campaign_summary(campaigns)
    assert len(campaigns) == 13
    assert summary["total"] == 13
    assert summary["by_level"] == {"FLIGHT": 4, "HIL": 4, "IRON_BIRD": 5}
    assert summary["by_status"] == {CAMPAIGN_STATUS: 13}
    assert summary["by_readiness"] == {EXECUTION_READINESS: 13}
    assert summary["execution_claim_count"] == 0
    assert summary["planned_not_executed_count"] == 13

    not_executed_ids = sorted(
        card["test_id"] for card in _cards() if card["status"] == "NOT_EXECUTED"
    )
    assert sorted(cast(list[str], summary["test_ids"])) == not_executed_ids
    assert summary["test_ids"] == [campaign.test_id for campaign in campaigns]
    level_order = {"HIL": 0, "IRON_BIRD": 1, "FLIGHT": 2}
    keys = [(level_order[campaign.level], campaign.test_id) for campaign in campaigns]
    assert keys == sorted(keys)
    assert all(campaign.execution_claim is False for campaign in campaigns)


def test_campaign_rows_have_complete_planning_fields() -> None:
    for campaign in build_campaigns(_cards()):
        row = campaign.to_row()
        for key, value in row.items():
            if key == "execution_claim":
                assert value is False
                continue
            assert str(value).strip(), f"{campaign.test_id} has empty field {key}"
        assert campaign.status == CAMPAIGN_STATUS
        assert campaign.readiness == EXECUTION_READINESS


def test_campaign_builder_fails_closed_on_card_drift() -> None:
    cards = _cards()
    short = [card for card in cards if card["test_id"] != "HIL-01"]
    with pytest.raises(ValueError, match="expected 13 NOT_EXECUTED cards"):
        build_campaigns(short)

    unknown = copy.deepcopy(cards)
    for card in unknown:
        if card["test_id"] == "HIL-01":
            card["test_id"] = "HIL-99"
    with pytest.raises(ValueError, match="missing P12 campaign metadata for HIL-99"):
        build_campaigns(unknown)


def test_toolchain_plan_references_resolve_to_baselines() -> None:
    items = build_toolchain_plan()
    summary = toolchain_summary(items)
    assert len(items) == 7
    assert summary["total"] == 7
    assert summary["by_status"] == {TOOLCHAIN_STATUS: 7}
    assert summary["execution_claim_count"] == 0
    assert summary["item_ids"] == [f"TC-0{index}" for index in range(1, 8)]

    objective_ids = {row["objective_id"] for row in load_do178c_objectives(PROJECT_ROOT)}
    risk_ids = set(load_risk_ids(PROJECT_ROOT))
    for item in items:
        linked_objectives = [part.strip() for part in item.linked_objectives.split(";")]
        linked_risks = [part.strip() for part in item.linked_risks.split(";")]
        assert linked_objectives
        assert set(linked_objectives).issubset(objective_ids)
        assert set(linked_risks).issubset(risk_ids)
        assert not item.execution_claim
        for field in (
            "area",
            "current_state",
            "target_requirement",
            "acceptance_evidence",
            "dependencies",
        ):
            assert getattr(item, field).strip()


def test_security_roadmap_covers_residual_and_external_threats() -> None:
    actions = build_security_actions()
    summary = security_summary(actions)
    assert len(actions) == 7
    assert summary["total"] == 7
    assert summary["by_status"] == {SECURITY_STATUS: 7}
    assert summary["execution_claim_count"] == 0
    assert summary["action_ids"] == [f"SEC-0{index}" for index in range(1, 8)]

    threats = load_threats(PROJECT_ROOT)
    threat_ids = {row["id"] for row in threats}
    residual_high_critical = {
        row["id"] for row in threats if row["residual_band"] in ("HIGH", "CRITICAL")
    }
    external_required = {
        row["id"] for row in threats if row["status"] == "EXTERNAL_VALIDATION_REQUIRED"
    }
    covered = set(cast(list[str], summary["covered_threat_ids"]))
    assert residual_high_critical == {"TH-03", "TH-08", "TH-09", "TH-10", "TH-13"}
    assert residual_high_critical.issubset(covered)
    assert len(external_required) == 12
    assert external_required.issubset(covered)
    assert covered.issubset(threat_ids)

    risk_ids = set(load_risk_ids(PROJECT_ROOT))
    for action in actions:
        assert not action.execution_claim
        assert set(part.strip() for part in action.threat_ids.split(";")).issubset(threat_ids)
        assert set(part.strip() for part in action.linked_risks.split(";")).issubset(risk_ids)


def test_external_action_tracker_merges_regulatory_and_programme_actions() -> None:
    regulatory_items = load_regulatory_items(PROJECT_ROOT)
    actions = build_external_actions(regulatory_items)
    summary = external_action_summary(actions)
    assert len(actions) == 14
    assert summary["total"] == 14
    assert summary["regulatory_count"] == 8
    assert summary["programme_count"] == 6
    assert summary["by_status"] == {EXTERNAL_ACTION_STATUS: 14}
    assert summary["execution_claim_count"] == 0
    assert summary["action_ids"] == [f"REG-{index:02d}" for index in range(6, 14)] + [
        f"EXT-{index:02d}" for index in range(1, 7)
    ]

    regulatory_ids = {
        row["id"] for row in regulatory_items if row["status"] == "EXTERNAL_ACTION_REQUIRED"
    }
    assert regulatory_ids == {
        action.action_id for action in actions if action.action_id.startswith("REG-")
    }
    campaign_ids = {campaign.test_id for campaign in build_campaigns(_cards())}
    risk_ids = set(load_risk_ids(PROJECT_ROOT))
    assert all(not action.execution_claim for action in actions)
    assert all(action.prerequisites.strip() for action in actions)
    assert all(action.acceptance_evidence.strip() for action in actions)
    assert all(
        set(part.strip() for part in action.linked_campaigns.split(";")).issubset(campaign_ids)
        for action in actions
    )
    assert all(
        set(part.strip() for part in action.linked_risks.split(";")).issubset(risk_ids)
        for action in actions
    )


def test_external_action_builder_fails_closed_on_regulatory_drift() -> None:
    items = load_regulatory_items(PROJECT_ROOT)
    short = [row for row in items if row["id"] != "REG-13"]
    with pytest.raises(ValueError, match="expected 8 external regulatory rows"):
        build_external_actions(short)

    unknown = [dict(row) for row in items]
    for row in unknown:
        if row["id"] == "REG-06":
            row["id"] = "REG-99"
    with pytest.raises(ValueError, match="missing P12 regulatory metadata for REG-99"):
        build_external_actions(unknown)


def test_readiness_gates_and_evaluation() -> None:
    cards = _cards()
    campaigns = build_campaigns(cards)
    toolchain = build_toolchain_plan()
    security = build_security_actions()
    external_actions = build_external_actions(load_regulatory_items(PROJECT_ROOT))
    boundary = audit_p12_boundary(PROJECT_ROOT)
    threats = load_threats(PROJECT_ROOT)
    external_threat_ids = sorted(
        row["id"] for row in threats if row["status"] == "EXTERNAL_VALIDATION_REQUIRED"
    )
    gates = build_readiness_gates(
        campaigns,
        toolchain,
        security,
        external_actions,
        boundary,
        evidence_ready=True,
        external_threat_ids=external_threat_ids,
    )
    assert len(gates) == 9
    assert [gate.gate_id for gate in gates] == [f"P12-G{index}" for index in range(1, 10)]
    status_counts: dict[str, int] = {}
    for gate in gates:
        status_counts[gate.status] = status_counts.get(gate.status, 0) + 1
    assert status_counts == {
        "PLANNING_COMPLETE_EXECUTION_BLOCKED": 5,
        "BLOCKED_EXTERNAL": 1,
        "PASS_REFERENCE": 3,
    }
    assert gates[-1].status == "BLOCKED_EXTERNAL"

    flags: dict[str, object] = {
        "operational_release_authorized": False,
        "certification_claimed": False,
        "airworthiness_claimed": False,
        "external_validation_executed": False,
    }
    evaluation = evaluate_readiness(
        campaigns,
        toolchain,
        security,
        external_actions,
        gates,
        boundary,
        flags,
        external_threat_ids=external_threat_ids,
    )
    assert evaluation["all_passed"] is True
    assert all(bool(value) for key, value in evaluation.items() if key != "all_passed")

    bad_flags = dict(flags)
    bad_flags["external_validation_executed"] = True
    failed = evaluate_readiness(
        campaigns,
        toolchain,
        security,
        external_actions,
        gates,
        boundary,
        bad_flags,
        external_threat_ids=external_threat_ids,
    )
    assert failed["all_passed"] is False
    assert failed["external_validation_not_executed"] is False


def test_boundary_scan_passes_and_detects_synthetic_violation(tmp_path: Path) -> None:
    boundary = audit_p12_boundary(PROJECT_ROOT)
    assert boundary["passed"] is True
    assert boundary["second_release_path_added"] is False
    assert boundary["weapon_effector_targeting_interface_added"] is False
    p12_scan = cast(dict[str, Any], boundary["p12_package_scan"])
    assert p12_scan["files_scanned"] > 0
    assert p12_scan["finding_count"] == 0
    assert cast(dict[str, Any], boundary["p10_boundary_snapshot"])["passed"] is True
    assert cast(dict[str, Any], boundary["p11_boundary_snapshot"])["passed"] is True

    bad_root = tmp_path / "bad"
    bad_src = bad_root / "14-external-validation-readiness" / "src"
    bad_src.mkdir(parents=True)
    (bad_src / "bad.py").write_text("def cargo_release() -> None:\n    pass\n", encoding="utf-8")
    bad_scan = scan_p12_sources(bad_root)
    assert bad_scan["passed"] is False
    findings = cast(list[dict[str, str]], bad_scan["findings"])
    assert len(findings) == 1
    assert findings[0]["identifier"] == "cargo_release"

    clean_root = tmp_path / "clean"
    clean_src = clean_root / "14-external-validation-readiness" / "src"
    clean_src.mkdir(parents=True)
    (clean_src / "ok.py").write_text("VALUE = 1\n", encoding="utf-8")
    clean_scan = scan_p12_sources(clean_root)
    assert clean_scan["passed"] is True
    assert clean_scan["finding_count"] == 0


def test_consumed_baselines_remain_unchanged_and_unexecuted() -> None:
    cards = _cards()
    assert len(cards) == 45
    assert sum(1 for card in cards if card["status"] == "EXECUTED") == 32
    assert sum(1 for card in cards if card["status"] == "NOT_EXECUTED") == 13

    p10 = load_p10_summary(PROJECT_ROOT)
    p11 = load_p11_summary(PROJECT_ROOT)
    for summary in (p10, p11):
        assert summary["operational_release_authorized"] is False
        assert summary["certification_claimed"] is False
        assert summary["airworthiness_claimed"] is False

    assert len(load_threats(PROJECT_ROOT)) == 15
    assert len(load_fmea(PROJECT_ROOT)) == 22
    assert len(load_risk_ids(PROJECT_ROOT)) == 27


def test_evidence_outputs_exist_and_summary_passes() -> None:
    for name in EVIDENCE_FILES:
        path = EVIDENCE_DIR / name
        assert path.is_file(), f"missing P12 evidence file {name}"
        assert path.stat().st_size > 0

    summary = _load_json(EVIDENCE_DIR / "p12_summary.json")
    assert summary["phase"] == "P12"
    assert summary["status"] == "EXTERNAL_VALIDATION_READINESS_PACKAGE_COMPLETE_EXECUTION_BLOCKED"
    assert summary["operational_release_authorized"] is False
    assert summary["certification_claimed"] is False
    assert summary["airworthiness_claimed"] is False
    assert summary["external_validation_executed"] is False
    checks = cast(dict[str, Any], summary["checks"])
    assert checks["all_passed"] is True
    assert all(bool(value) for value in checks.values())
    assert cast(dict[str, Any], summary["campaigns"])["plan_csv"] == "p12_campaign_plan.csv"
    assert cast(dict[str, Any], summary["readiness"])["gate_count"] == 9

    evaluation = _load_json(EVIDENCE_DIR / "p12_readiness_evaluation.json")
    assert evaluation["all_passed"] is True

    assert len(_read_csv(EVIDENCE_DIR / "p12_campaign_plan.csv")) == 13
    assert len(_read_csv(EVIDENCE_DIR / "p12_toolchain_plan.csv")) == 7
    assert len(_read_csv(EVIDENCE_DIR / "p12_security_roadmap.csv")) == 7
    assert len(_read_csv(EVIDENCE_DIR / "p12_regulatory_actions.csv")) == 14
    assert len(_read_csv(EVIDENCE_DIR / "p12_readiness_gates.csv")) == 9


def test_evidence_artifact_index_provenance_and_source_digest() -> None:
    summary = _load_json(EVIDENCE_DIR / "p12_summary.json")
    provenance = _load_json(EVIDENCE_DIR / "p12_provenance.json")
    artifact_rows = _read_csv(EVIDENCE_DIR / "p12_artifact_index.csv")
    assert len(artifact_rows) > 0

    for row in artifact_rows:
        path = PROJECT_ROOT / row["path"]
        assert path.is_file(), f"artifact missing: {row['path']}"
        assert int(row["bytes"]) == path.stat().st_size
        assert row["sha256"] == file_sha256(path)
    artifact_index = cast(dict[str, Any], summary["artifact_index"])
    assert artifact_index["entry_count"] == len(artifact_rows)
    assert artifact_index["sha256"] == file_sha256(EVIDENCE_DIR / "p12_artifact_index.csv")

    assert provenance["baseline_inputs"] == baseline_input_rows(PROJECT_ROOT)
    assert len(provenance["baseline_inputs"]) == len(P12_BASELINE_INPUTS)
    assert provenance["source_digest_sha256"] == summary["source_digest_sha256"]
    assert p12_source_digest(PROJECT_ROOT) == summary["source_digest_sha256"]
    assert provenance["artifact_index_sha256"] == artifact_index["sha256"]
    assert provenance["evidence_files"] == list(EVIDENCE_FILES)

    boundary = _load_json(EVIDENCE_DIR / "p12_boundary_audit.json")
    assert boundary["passed"] is True


def test_package_is_stdlib_only_and_metadata_matches() -> None:
    text = (P12_DIR / "pyproject.toml").read_text(encoding="utf-8")
    assert 'name = "hybrid-vtol-p12"' in text
    assert 'version = "0.1.0"' in text
    assert "dependencies = []" in text
    assert 'requires-python = ">=3.10"' in text
    assert re.search(r"^\[tool\.ruff\]", text, re.MULTILINE) is not None

    stdlib = set(sys.stdlib_module_names)
    allowed_roots = stdlib | {"external_validation"}
    for pattern in ("src/**/*.py", "scripts/**/*.py"):
        for path in sorted(P12_DIR.glob(pattern)):
            if "__pycache__" in path.parts:
                continue
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        assert alias.name.split(".")[0] in allowed_roots, (
                            f"{path.name}: non-stdlib import {alias.name}"
                        )
                elif isinstance(node, ast.ImportFrom) and node.level == 0:
                    module = (node.module or "").split(".")[0]
                    assert module in allowed_roots, f"{path.name}: non-stdlib import {module}"


def test_boundary_scan_checks_import_components_asnames_and_keywords(tmp_path: Path) -> None:
    project = tmp_path / "project"
    source = project / "14-external-validation-readiness" / "src"
    source.mkdir(parents=True)
    (source / "fixture.py").write_text(
        "import weapon_system.core\n"
        "from weapon_system import helper\n"
        "import foo as effector\n"
        "from bar import baz as targeting\n"
        "g(targeting=1)\n",
        encoding="utf-8",
    )
    result = scan_p12_sources(project)
    assert result["passed"] is False
    findings = cast(list[dict[str, str]], result["findings"])
    assert sorted(finding["identifier"] for finding in findings) == sorted(
        ["weapon_system", "weapon_system", "effector", "targeting", "targeting"]
    )


def test_boundary_snapshot_requires_real_bool(tmp_path: Path) -> None:
    project = tmp_path / "project"
    source = project / "14-external-validation-readiness" / "src"
    source.mkdir(parents=True)
    (source / "module.py").write_text("VALUE = 1\n", encoding="utf-8")
    evidence = project / "12-results-and-evidence"
    (evidence / "p10").mkdir(parents=True)
    (evidence / "p11").mkdir(parents=True)
    clean = {
        "passed": True,
        "second_release_path_added": False,
        "weapon_effector_targeting_interface_added": False,
    }
    (evidence / "p10" / "p10_boundary_audit.json").write_text(
        json.dumps({**clean, "passed": "false"}), encoding="utf-8"
    )
    (evidence / "p11" / "p11_boundary_audit.json").write_text(json.dumps(clean), encoding="utf-8")
    result = audit_p12_boundary(project)
    p10_snapshot = cast(dict[str, Any], result["p10_boundary_snapshot"])
    assert p10_snapshot["passed"] is False
    assert result["passed"] is False

    (evidence / "p10" / "p10_boundary_audit.json").write_text(json.dumps(clean), encoding="utf-8")
    assert audit_p12_boundary(project)["passed"] is True


def test_source_files_ignore_build_only_below_project_root(tmp_path: Path) -> None:
    def populate(root: Path) -> Path:
        phase = root / "14-external-validation-readiness"
        (phase / "src").mkdir(parents=True)
        (phase / "pyproject.toml").write_text("[project]\n", encoding="utf-8")
        (phase / "README.md").write_text("readme\n", encoding="utf-8")
        (phase / "src" / "module.py").write_text("VALUE = 1\n", encoding="utf-8")
        return root

    plain = populate(tmp_path / "plain")
    under_build = populate(tmp_path / "build" / "project")
    expected = [
        "14-external-validation-readiness/README.md",
        "14-external-validation-readiness/pyproject.toml",
        "14-external-validation-readiness/src/module.py",
    ]
    assert [
        path.relative_to(under_build).as_posix() for path in p12_source_files(under_build)
    ] == expected
    assert [path.relative_to(plain).as_posix() for path in p12_source_files(plain)] == expected
