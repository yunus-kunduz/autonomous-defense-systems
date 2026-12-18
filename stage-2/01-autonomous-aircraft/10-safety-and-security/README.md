# Safety and Security (P10)

P10 is the safety, security, regulatory-readiness, and release baseline for Stage 2 / Project 01. It consumes the P0–P9 baselines **read-only** and adds no cargo-release command, no second release path, and no weapon/effector/targeting/engagement interface. The single FCC-local ADR-0002 civil relief cargo-release gate remains in P3.

> **Status:** `REFERENCE_BASELINE_COMPLETE_WITH_EXTERNAL_GAPS`. This is an engineering assessment and reference release package, **not certification, airworthiness, operational release, flight readiness, hardware completion, or executed HIL/Iron Bird/flight evidence**.

## Implemented baseline

- Python package `hybrid-vtol-p10` (`safety_security`), version `0.1.0`, dependency `matplotlib>=3.9,<4`.
- **Safety requirements validation** (`requirements.py`): **22/22** P1 safety requirements traced to the traceability matrix, **13** referenced evidence paths checked, **7/7** safety goals supported with a **22/22** requirement union. **21/22 (95.45%)** are reference-evidenced; **1** (`SAF-015`) is procedure-only because Iron Bird procedures IB-01..IB-05 are NOT_EXECUTED. P9 test cards explicitly tag **22/22 (100.00%)** safety requirements; the former **SAF-022** gap was closed by the P9 follow-up card revision (tagged on IB-04/FT-03, both NOT_EXECUTED).
- **FMEA** (`hazards.py`): **22** failure modes (`FM-01`..`FM-22`) covering `SAF-001`..`SAF-022`. Initial total RPN **3546** (mean **161.18**) reduced to residual total RPN **1580** (mean **71.82**, **55.44%** reduction); residual bands LOW 8, MEDIUM 12, HIGH 2, CRITICAL 0. Residual HIGH items **FM-12** (manual takeover/termination) and **FM-17** (power/harness/EMC) are escalated for external validation.
- **FTA** (`hazards.py`): exact Boolean truth-table solver with minimal cut sets and Birnbaum importance for two trees:
  - `TOP-LOC`: 14 basic events, 8 gates, **11** minimal cut sets (8 single-order + 3 double-order), exact top probability **9.799631e-05/h** (**97.9963 per million flight hours**).
  - `TOP-UNINTENDED-RELEASE`: 8 basic events, 5 gates, **4** minimal cut sets, **minimum cut-set order 2**, exact top probability **6.800420e-11/h**.
  - Probabilities are illustrative per-hour engineering allocations, not field reliability data.
- **STRIDE threat model** (`security.py`): **15** threats across all six STRIDE categories. Initial total score **231** (mean **15.40**) reduced to residual **137** (mean **9.13**, **40.69%** reduction). **5** residual HIGH/CRITICAL threats (**TH-03, TH-08, TH-09, TH-10, TH-13**) and **12/15** threats require external validation; **TH-08** (secure boot/update) and **TH-09** (key management/HSM/TEE) remain CRITICAL.
- **Regulatory readiness** (`regulatory.py`): **13** items — **5** project-ready inputs and **8** external actions (airspace/SORA, spectrum/EMC, registration/airworthiness, drop-zone operations, insurance, privacy, cargo operations, operator competence). No regulatory approval is claimed.
- **Release checklist and manifest** (`regulatory.py`, `release.py`): **16** checklist items — PASS **4**, PASS_WITH_LIMITATION **8**, EXTERNAL_ACTION_REQUIRED **4**. Baseline artifact index hashes **109** P0–P9 evidence/document/configuration artefacts with SHA-256; phase source digests and P10 input/source digest are recorded.
- **ICD/test-card baseline** (`requirements.py`, `release.py`): 16 ICD interface groups (including the single `IF-CARGO`), 45 P9 cards (32 executed MIL/SIL, 13 HIL/Iron Bird/flight NOT_EXECUTED), 50/50 P9-tracked requirement coverage.
- **Product-boundary audit** (`boundary.py`): AST scan across P3–P10 Python production source (**71 files / 48,537 identifiers**) and strict P10 package scan (**8 files / 3,110 identifiers**) with **zero** forbidden findings; combines P2 architecture validator, P8 boundary snapshot, and P9 boundary scan. **PASS** (no second cargo-release path, no excluded interface).
- **Tests** (`tests/test_safety_security.py`): **16 tests** covering safety/FMEA/FTA calculations and validation, fault-tree edge cases, threat model, regulatory/release checklist fail-closed guards, ICD/test-card baseline, product/package boundary scans, artifact index/source digests, and evidence/claim consistency.

## Evidence

Generated evidence is under [12-results-and-evidence/p10](../12-results-and-evidence/p10/):

- [p10_results.md](../12-results-and-evidence/p10/p10_results.md) — report with numerical results, worked calculations, tables, and limitations
- [p10_summary.json](../12-results-and-evidence/p10/p10_summary.json) — machine-readable checks/counts (`all_passed=true`)
- [p10_safety_case.md](../12-results-and-evidence/p10/p10_safety_case.md) — GSN-style safety case argument with 7 safety goals and explicit external gaps
- [p10_release_checklist.md](../12-results-and-evidence/p10/p10_release_checklist.md), [p10_release_checklist.csv](../12-results-and-evidence/p10/p10_release_checklist.csv), and [p10_release_notes.md](../12-results-and-evidence/p10/p10_release_notes.md)
- [p10_safety_requirements.csv](../12-results-and-evidence/p10/p10_safety_requirements.csv), [p10_fmea.csv](../12-results-and-evidence/p10/p10_fmea.csv), [p10_fta_cut_sets.csv](../12-results-and-evidence/p10/p10_fta_cut_sets.csv), [p10_fta_importance.csv](../12-results-and-evidence/p10/p10_fta_importance.csv), [p10_threat_model.csv](../12-results-and-evidence/p10/p10_threat_model.csv), [p10_regulatory_readiness.csv](../12-results-and-evidence/p10/p10_regulatory_readiness.csv)
- [p10_artifact_index.csv](../12-results-and-evidence/p10/p10_artifact_index.csv), [p10_boundary_audit.json](../12-results-and-evidence/p10/p10_boundary_audit.json), [p10_release_manifest.json](../12-results-and-evidence/p10/p10_release_manifest.json), [p10_provenance.json](../12-results-and-evidence/p10/p10_provenance.json)
- Four plots: [p10_fmea_rpn.png](../12-results-and-evidence/p10/p10_fmea_rpn.png), [p10_fta_cut_sets.png](../12-results-and-evidence/p10/p10_fta_cut_sets.png), [p10_security_risk_heatmap.png](../12-results-and-evidence/p10/p10_security_risk_heatmap.png), [p10_readiness_summary.png](../12-results-and-evidence/p10/p10_readiness_summary.png)

## Reproduction

```bash
# From stage-2/01-autonomous-aircraft/
.venv/bin/pip install --no-deps -e ./10-safety-and-security
make PYTHON=.venv/bin/python p10-check
.venv/bin/python -m pytest 10-safety-and-security/tests -q
make PYTHON=.venv/bin/python p10-evidence
```

## Explicit boundary and limitations

- P10 is a **host/reference engineering assessment**; FMEA RPNs and FTA probabilities are illustrative allocations, not field failure rates or certification evidence. FTA assumes independent basic events.
- `SAF-015` is **procedure-only** (Iron Bird/EMC NOT_EXECUTED); `SAF-022` is tagged by NOT_EXECUTED P9 cards IB-04/FT-03 (P3 reference gate/mass-step evidence only), and all 22 safety requirements carry external bench/target/field validation notes.
- Residual HIGH FMEA modes **FM-12/FM-17** and residual HIGH/CRITICAL threats **TH-03/TH-08/TH-09/TH-10/TH-13** are escalated as external actions. Target crypto/TEE, key management/HSM, secure boot/update, signed supply chain, and independent penetration testing are not implemented.
- 13 HIL/Iron Bird/flight-test cards remain **NOT_EXECUTED**; target/qualified structural coverage (`DO178C-COV-02`), target RTOS/IMA timing, hardware watchdog, full P3–P7-to-C SIL, and regulatory/airspace/spectrum approvals remain open external actions (`RISK-024`, `RISK-025`, `RISK-026`, `RISK-027`).
- Release disposition is `REFERENCE_BASELINE_COMPLETE_WITH_EXTERNAL_GAPS`: operational release authorized `false`; certification claimed `false`; airworthiness claimed `false`.
- P10 consumes P3–P9 baselines read-only and adds no second cargo-release path and no weapon/effector/targeting/engagement interface; the single FCC-local ADR-0002 fail-closed cargo-release gate remains in P3.
