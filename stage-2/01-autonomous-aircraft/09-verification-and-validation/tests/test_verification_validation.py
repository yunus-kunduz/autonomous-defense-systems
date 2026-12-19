"""Pytest verification for the P9 MIL/SIL harness, Monte Carlo, and test cards."""

from __future__ import annotations

import json
import math
import re
import shutil
from dataclasses import replace
from pathlib import Path
from typing import Any, cast

import numpy as np
import pytest
from gnc_fms import (
    DAAManager,
    EnergyManager,
    GeofenceMonitor,
    NavSolution,
    RouteGuidance,
    SituationalPicture,
    Waypoint,
)

from verification_validation import (
    MONTE_CARLO_CATEGORIES,
    P9_REQUIREMENTS,
    MonteCarloConfig,
    build_test_cards,
    p6_scenario_names,
    p7_scenario_names,
    requirement_coverage,
    run_monte_carlo,
    run_p6_mil,
    run_p7_mil,
    run_p8_sil,
    scan_python_boundary,
    simulate_trial,
)
from verification_validation.models import TestCard as CardModel
from verification_validation.monte_carlo import GEOFENCE, _resolve_desired_command

PROJECT_ROOT = Path(__file__).resolve().parents[2]
P9_DIR = PROJECT_ROOT / "09-verification-and-validation"
EVIDENCE_DIR = PROJECT_ROOT / "12-results-and-evidence" / "p9"
REQ_REF = re.compile(r"\b(?:SYS-[A-Z]+-\d{3}|SWR-[A-Z]+-\d{3}|SAF-\d{3})\b")


def _requirement_ids() -> set[str]:
    ids: set[str] = set()
    for path in (PROJECT_ROOT / "01-requirements").rglob("*.md"):
        ids.update(REQ_REF.findall(path.read_text(encoding="utf-8")))
    return ids


def test_test_card_catalogue_counts_and_traceability() -> None:
    cards = build_test_cards()
    assert len(cards) == 45
    assert len({card.test_id for card in cards}) == len(cards)
    by_level: dict[str, int] = {}
    for card in cards:
        by_level[card.level] = by_level.get(card.level, 0) + 1
    assert by_level == {"MIL": 28, "SIL": 4, "HIL": 4, "IRON_BIRD": 5, "FLIGHT": 4}
    assert len(p6_scenario_names()) == 13
    assert len(p7_scenario_names()) == 14
    for card in cards:
        if card.level in {"HIL", "IRON_BIRD", "FLIGHT"}:
            assert card.status == "NOT_EXECUTED"
            assert card.requirements
            assert card.steps
            assert card.abort_criteria
    assert len(P9_REQUIREMENTS) == 50
    requirement_ids = _requirement_ids()
    assert set(P9_REQUIREMENTS) <= requirement_ids
    coverage = requirement_coverage(cards)
    assert set(coverage) == set(P9_REQUIREMENTS)
    assert all(ids for ids in coverage.values())
    assert all("MIL" in card.test_id or "SIL" in card.test_id or card.test_id for card in cards)


def test_test_card_model_validation() -> None:
    with pytest.raises(ValueError):
        CardModel(
            test_id="BAD-1",
            title="bad",
            level="BENCH",
            requirements=("SAF-001",),
            purpose="purpose",
            preconditions=("condition",),
            steps=("step",),
            pass_criteria=("pass",),
            abort_criteria=("abort",),
        )
    with pytest.raises(ValueError):
        CardModel(
            test_id="BAD-2",
            title="bad",
            level="MIL",
            requirements=("SAF-001",),
            purpose="purpose",
            preconditions=("condition",),
            steps=("step",),
            pass_criteria=("pass",),
            abort_criteria=("abort",),
            status="EXECUTED",
        )
    with pytest.raises(ValueError):
        CardModel(
            test_id="BAD-3",
            title="bad",
            level="HIL",
            requirements=("SAF-001",),
            purpose="purpose",
            preconditions=("condition",),
            steps=("step",),
            pass_criteria=("pass",),
            abort_criteria=("abort",),
            status="EXECUTED",
            evidence="bench",
        )
    with pytest.raises(ValueError):
        CardModel(
            test_id="BAD-4",
            title="bad",
            level="MIL",
            requirements=("SAF-001", "SAF-001"),
            purpose="purpose",
            preconditions=("condition",),
            steps=("step",),
            pass_criteria=("pass",),
            abort_criteria=("abort",),
        )
    valid = replace(build_test_cards()[0], status="EXECUTED", evidence="evidence.csv")
    assert valid.as_dict()["status"] == "EXECUTED"


def test_boundary_scan_passes_and_detects_forbidden_identifier(tmp_path: Path) -> None:
    result = scan_python_boundary(P9_DIR / "src")
    assert result["passed"] is True
    assert int(cast(int, result["files_scanned"])) >= 7
    assert result["findings"] == []

    bad = tmp_path / "bad_module.py"
    bad.write_text("def weapon_command() -> None:\n    pass\n", encoding="utf-8")
    result_bad = scan_python_boundary(tmp_path)
    assert result_bad["passed"] is False
    findings = cast(list[dict[str, str]], result_bad["findings"])
    assert findings[0]["identifier"] == "weapon_command"


def test_boundary_scan_checks_import_components_asnames_and_keywords(tmp_path: Path) -> None:
    (tmp_path / "fixture.py").write_text(
        "import weapon_system.core\n"
        "from weapon_system import helper\n"
        "import foo as effector\n"
        "from bar import baz as targeting\n"
        "g(targeting=1)\n",
        encoding="utf-8",
    )
    result = scan_python_boundary(tmp_path)
    assert result["passed"] is False
    findings = cast(list[dict[str, str]], result["findings"])
    assert sorted(finding["identifier"] for finding in findings) == sorted(
        ["weapon_system", "weapon_system", "effector", "targeting", "targeting"]
    )


def test_monte_carlo_small_campaign_is_deterministic_and_has_all_categories() -> None:
    config = MonteCarloConfig(seed=12345, trials=36, dt_s=2.0, max_time_s=180.0)
    first = run_monte_carlo(config)
    second = run_monte_carlo(config)
    assert first.trials == 36
    assert first.success_rate == pytest.approx(1.0)
    assert first.failed_trial_ids == ()
    assert [item.category for item in first.categories] == list(MONTE_CARLO_CATEGORIES)
    assert sum(item.trials for item in first.categories) == 36
    assert first.as_dict(include_records=True) == second.as_dict(include_records=True)
    assert all(record.reserve_breach is False for record in first.records)
    assert all(record.geofence_breaches == 0 for record in first.records)
    assert all(record.seed == config.seed + 7919 * record.trial_id for record in first.records)


def test_monte_carlo_category_rules() -> None:
    config = MonteCarloConfig(trials=6)
    records = [simulate_trial(index, config) for index in range(6)]
    by_category = {record.category: record for record in records}
    assert by_category["nominal"].mission_complete is True
    assert by_category["wind"].passed is True
    low_energy = by_category["low_energy"]
    assert low_energy.rtb_triggered or low_energy.mission_complete
    assert low_energy.passed is True
    assert low_energy.min_energy_margin_m >= 0.0
    gnss = by_category["gnss_outage"]
    assert gnss.gnss_detected is True
    assert gnss.mission_complete is True
    geofence = by_category["geofence_intrusion"]
    assert geofence.geofence_triggered is True
    assert geofence.geofence_breaches == 0
    traffic = by_category["traffic_conflict"]
    assert traffic.daa_triggered is True
    assert traffic.min_intruder_separation_m is not None
    assert traffic.min_intruder_separation_m >= 20.0
    assert all(record.passed for record in records)


def test_monte_carlo_containment_outranks_energy_rtb() -> None:
    position = np.array([1500.0, 0.0, -60.0], dtype=np.float64)
    nav = NavSolution(position_ned_m=position, velocity_ned_mps=np.zeros(3), heading_rad=0.0)
    guide = RouteGuidance((Waypoint("WP1", 900.0, 0.0, 40.0, 20.0),)).update(nav, 0.0)
    geo = GeofenceMonitor(GEOFENCE).update(nav)
    energy = EnergyManager().update(250.0, position, np.zeros(3), np.zeros(3), 60.0)
    daa = DAAManager().update(SituationalPicture(ownship=nav))
    assert geo.action == "CONTAINMENT_REQUIRED"
    assert energy.action == "RTB"

    altitude, speed, heading = _resolve_desired_command(
        guide, geo, daa, energy, position, 60.0, 0.0, False
    )
    # Containment owns the heading and speed floor; the energy RTB override is not applied.
    assert heading == pytest.approx(geo.containment_heading_rad)
    assert speed == pytest.approx(max(guide.desired_speed_mps, 16.0))
    assert altitude == pytest.approx(guide.desired_altitude_m)
    assert altitude == pytest.approx(40.0)

    inside = GeofenceMonitor(GEOFENCE).update(
        NavSolution(position_ned_m=np.array([0.0, 0.0, -60.0]), velocity_ned_mps=np.zeros(3))
    )
    assert inside.action == "NONE"
    rtb_altitude, rtb_speed, rtb_heading = _resolve_desired_command(
        guide, inside, daa, energy, position, 60.0, 0.0, False
    )
    # Heading due west toward home; atan2(-0.0, -1500.0) is -pi.
    assert abs(rtb_heading) == pytest.approx(math.pi)
    assert rtb_speed == pytest.approx(22.0)
    assert rtb_altitude == pytest.approx(60.0)


def test_monte_carlo_config_validation() -> None:
    with pytest.raises(ValueError):
        MonteCarloConfig(trials=0)
    with pytest.raises(ValueError):
        MonteCarloConfig(dt_s=0.0)
    with pytest.raises(ValueError):
        MonteCarloConfig(seed=-1)
    with pytest.raises(ValueError):
        MonteCarloConfig(dt_s=5.0, max_time_s=4.0)


def test_mil_selected_p6_and_p7_scenarios() -> None:
    p6 = run_p6_mil("nominal_route")
    assert p6.test_id == "MIL-P6-NOMINAL-ROUTE"
    assert p6.status == "PASS"
    assert p6.passed is True
    assert p6.steps == 6001
    assert p6.metrics["all_checks_pass"] is True
    p7 = run_p7_mil("manual_takeover_termination")
    assert p7.test_id == "MIL-P7-MANUAL-TAKEOVER-TERMINATION"
    assert p7.status == "PASS"
    assert p7.passed is True
    assert p7.metrics["all_checks_pass"] is True
    with pytest.raises(KeyError):
        run_p6_mil("missing_scenario")
    with pytest.raises(KeyError):
        run_p7_mil("missing_scenario")


@pytest.mark.skipif(
    shutil.which("make") is None or shutil.which("gcc") is None,
    reason="Host GCC/Make toolchain is required for P8 SIL component harness",
)
def test_sil_p8_component_integration() -> None:
    result = run_p8_sil()
    assert result.passed is True
    assert result.build_ok is True
    assert result.c_checks >= 900
    assert result.c_failures == 0
    assert result.scenario_count == 12
    assert all(result.scenario_checks.values())
    assert result.metrics["nominal_dispatches"] == 300
    assert result.metrics["overrun_deadline_misses"] == 50
    assert result.metrics["overrun_budget_violations"] == 10
    assert math.isclose(float(cast(float, result.metrics["nominal_dispatches"])), 300.0)


def test_p9_evidence_artifacts_and_provenance() -> None:
    summary_path = EVIDENCE_DIR / "p9_summary.json"
    summary = cast(dict[str, Any], json.loads(summary_path.read_text(encoding="utf-8")))
    checks = cast(dict[str, Any], summary["checks"])
    assert checks["all_passed"] is True
    assert checks["mil_all_pass"] is True
    assert checks["sil_pass"] is True
    assert checks["monte_carlo_all_pass"] is True
    assert checks["requirement_coverage_complete"] is True
    assert checks["boundary_scan_pass"] is True
    assert summary["monte_carlo"]["trials"] == 2000
    assert summary["monte_carlo"]["success_rate"] == pytest.approx(1.0)
    assert summary["mil_scenarios"] == {"p6": 13, "p7": 14, "total": 27}
    for name in (
        "p9_results.md",
        "p9_summary.json",
        "p9_test_cards.csv",
        "p9_mil_results.csv",
        "p9_monte_carlo_summary.csv",
        "p9_monte_carlo_trials.csv",
        "p9_requirement_coverage.csv",
        "p9_boundary_scan.json",
        "p9_provenance.json",
        "p9_hil_iron_bird_procedures.md",
        "p9_monte_carlo_rates.png",
        "p9_energy_margin.png",
        "p9_cross_track.png",
    ):
        path = EVIDENCE_DIR / name
        assert path.exists(), f"Missing P9 evidence artefact: {path}"
        assert path.stat().st_size > 0
    provenance = cast(
        dict[str, Any],
        json.loads((EVIDENCE_DIR / "p9_provenance.json").read_text(encoding="utf-8")),
    )
    assert len(str(provenance["source_digest_sha256"])) == 64
    assert provenance["seed"] == 20261217
    assert provenance["monte_carlo_trials"] == 2000
    assert provenance["p9_package"] == "hybrid-vtol-p9"
