# Changelog

All notable changes to Stage 2 / Project 01 are recorded here. The project follows a phase-based baseline (P0–P12).

## [Unreleased] — P12 external-validation readiness: HIL/Iron Bird/flight, toolchain, security and regulatory plans — 2026-12-18

### Added

- P12 stdlib-only Python package `external_validation` (`14-external-validation-readiness`, distribution `hybrid-vtol-p12 0.1.0`, `requires-python >=3.10`, no runtime dependencies): campaign dossier, target toolchain/coverage/SIL plan, security remediation roadmap, regulatory/partner action tracker, readiness-gate matrix/evaluation, and AST boundary audit.
- **Campaign dossier** (`campaigns.py`): **13/13** P9 `NOT_EXECUTED` cards covered once (HIL **4**, IRON_BIRD **5**, FLIGHT **4**) with objective, local evidence, facility, article, instrumentation, personnel, approvals, data package, entry/exit/abort criteria, dependencies and linked risks; all `PLANNED_NOT_EXECUTED` / `EXECUTION_BLOCKED_EXTERNAL`, **0** executed and **0** execution claims; P9 remains 45 cards = **32 EXECUTED / 13 NOT_EXECUTED**. Fail-closed builder rejects card-count, level-count or metadata drift.
- **Target toolchain and verification plan** (`toolchain.py`): **7** items `TC-01`..`TC-07` covering target compiler/BSP/tool qualification, certified ARINC 653 RTOS/IMA, qualified MC/DC coverage, target WCET/memory/stack/ABI and hardware watchdog, full P3–P7-to-C SIL, native MATLAB/Simulink and ROS 2, and DO-178C DAL/IDAL/independent review; **0** execution claims; linked DO-178C objectives and risk IDs resolve.
- **Security remediation roadmap** (`security.py`): **7** actions `SEC-01`..`SEC-07` covering secure boot/update, key management/HSM/TEE, signed supply chain/SBOM, independent penetration test, target replay/RF-link validation, security operations/incident response, and supplier/binary/runtime boundary audit; **0** execution claims; covers residual HIGH/CRITICAL **TH-03/TH-08/TH-09/TH-10/TH-13** and all **12** P10 `EXTERNAL_VALIDATION_REQUIRED` threats (14/15 threats referenced, TH-07 remains host-reference control).
- **External action tracker** (`regulatory.py`): **14** actions = **8** P10 external regulatory rows (**REG-06..REG-13**) + **6** programme actions (**EXT-01..EXT-06**: independent safety review/DAL-IDAL, partner aero/actuator/sensor/human-factors data, target toolchain/coverage campaign, HIL/Iron Bird/flight campaign execution, target security validation/penetration test, certification/authority engagement); **0** completed / **0** execution claims; linked campaigns and risks resolve; fail-closed builder rejects regulatory-row count or metadata drift.
- **Readiness gates** (`readiness.py`): **9** gates — `P12-G1`..`P12-G5` `PLANNING_COMPLETE_EXECUTION_BLOCKED`, `P12-G6`..`P12-G8` `PASS_REFERENCE` (evidence/provenance, boundary, no false execution claim), `P12-G9` `BLOCKED_EXTERNAL`; fail-closed evaluation passes with `external_validation_executed=false`.
- **Boundary audit** (`boundary.py`): P12 AST identifier scan **PASS** (11 files/3,429 identifiers/0 findings) plus consumed P10 and P11 boundary snapshots PASS; no second cargo-release path and no weapon/effector/targeting/engagement interface.
- P12 evidence generator `scripts/run_p12_analysis.py` and 12 artefacts under `12-results-and-evidence/p12/`: `p12_results.md`, `p12_summary.json`, `p12_campaign_plan.csv`, `p12_campaign_readiness.json`, `p12_toolchain_plan.csv`, `p12_security_roadmap.csv`, `p12_regulatory_actions.csv`, `p12_readiness_gates.csv`, `p12_readiness_evaluation.json`, `p12_boundary_audit.json`, `p12_artifact_index.csv` (38 entries: 17 baseline inputs, 13 P12 sources, 8 core evidence files), `p12_provenance.json`. Disposition `EXTERNAL_VALIDATION_READINESS_PACKAGE_COMPLETE_EXECUTION_BLOCKED`; `operational_release_authorized=false`, `certification_claimed=false`, `airworthiness_claimed=false`, `external_validation_executed=false`.
- P12 pytest suite (`tests/test_external_validation.py`, **13 tests**): campaign counts/levels/ordering/fields/drift, toolchain baseline references, security residual/external threat coverage, regulatory/programme actions and drift, readiness gates/evaluation, boundary scan PASS + synthetic violation, consumed-baseline invariants, evidence consistency, artifact index/provenance/source digest, stdlib-only imports/metadata.
- Root Makefile targets `p12-check` and `p12-evidence`; `lint`, `typecheck`, `test`, and `check` include P12; Stage 2 CI baseline installs/checks P0–P12 and a new `p12-evidence` job (Python 3.12) regenerates and verifies the 12 P12 evidence files.
- Roadmap, acceptance criteria, risk register (27 risks unchanged), project/Stage 2/root READMEs, standards README and evidence index updated for P12.

### Changed

- P11/P10 baselines are consumed read-only by P12; P10 and P11 evidence were re-ordered/regenerated only because documentation/risk-register inputs changed (P10 → P11 → P12) so hashed provenance stays consistent.

### Verification

- Executed locally with Python 3.12.3: P12 analysis `all_passed=true`; 13 campaigns (4/5/4, 0 executed), 7 toolchain items, 7 security actions (all residual HIGH/CRITICAL + 12 external-validation threats covered), 14 external actions (8 regulatory + 6 programme), 9 gates (5 planning-complete/execution-blocked, 3 reference-pass, 1 external-blocked), 38-entry artifact index, boundary audit PASS; **13 P12 pytest tests pass**; Ruff format/check and strict mypy pass; full P0–P12 pytest suite and `make check` pass; P10/P11 tests and evidence remain consistent after regeneration.
- Limitations remain external/unexecuted: all 13 HIL/Iron Bird/flight cards, target toolchain/RTOS/coverage/full-SIL/native-tool actions, target secure boot/update/key management/HSM/TEE/signed supply chain/penetration test, partner data, regulatory/airspace/spectrum/drop-zone/insurance approvals, and independent safety review/DAL-IDAL (`RISK-021`, `RISK-024`, `RISK-025`, `RISK-026`, `RISK-027`). Duration, cost, named personnel and named partner/authority assignments are undefined. No HIL, Iron Bird, flight, target-toolchain, penetration-test, certification, airworthiness or operational-release claim is made.

### Safety

- P12 is planning-only: it consumes P9/P10/P11 baselines read-only, marks no card executed, and adds no second cargo-release path and no weapon/effector/targeting/engagement interface; the single FCC-local ADR-0002 fail-closed cargo-release gate remains in P3.

## [Unreleased] — P11 assurance hardening: traceability audit, reference SBOM/secure-update, and host SIL bridge feasibility — 2026-12-18

### Added

- P11 stdlib-only Python package `assurance_hardening` (`13-assurance-hardening`, distribution `hybrid-vtol-p11 0.1.0`, `requires-python >=3.10`, no runtime dependencies): end-to-end SYS/SWR/SAF traceability audit, deterministic CycloneDX 1.5-compatible reference SBOM, pure-Python RFC 8032 Ed25519 reference and fail-closed host update-envelope verifier, P3–P7-to-P8 C host component SIL bridge feasibility harness, and AST boundary audit.
- **Traceability audit** (`traceability.py`, `links.py`): parses P1 SYS/SWR/SAF tables, P1 traceability matrix, P9 test cards and P10 safety-requirement rows; bidirectional parent-column/matrix consistency enforcement; **96/96** requirements covered (**43/43** SYS, **31/31** SWR, **22/22** SAF, 100%); direct P9 card coverage SYS **31/43**, SWR **18/31**, SAF **22/22**; 12 SYS closed via SWR and 13 SWR via registered package-test/evidence links; **31/31** SWR implementation links; 0 gaps, 0 issues, 0 doc/matrix mismatches. P1 SWR/SAF `Parent SYS` columns and `traceability_matrix.csv` were reconciled bidirectionally (`00-program-management/traceability/traceability_matrix.csv`, `01-requirements/software-requirements/software_requirements.md`, `01-requirements/safety-requirements/safety_requirements.md`) and `11-configuration-and-toolchain/scripts/validate_traceability.py` now enforces doc/matrix parent consistency with tests.
- **Reference SBOM** (`sbom.py`): deterministic CycloneDX 1.5-compatible subset JSON, **13** components (**9** first-party P3–P11 packages/sources including P8 `fcc-embedded`, **4** declared third-party: `matplotlib`, `numpy`, `pymavlink`, `scipy`), SHA-256 source digests and deterministic rebuild; reference tooling only, no vulnerability assessment or certified-tool claim.
- **Host secure-update reference** (`ed25519.py`, `secure_update.py`): RFC 8032 Ed25519 sign/verify with published test vectors; update envelope release v2 over installed v1 accepted with all **7** checks true (format, trusted key, signature, payload digest, anti-rollback, artifact list, artifact SHA-256); **6/6** negative cases rejected (payload tamper, re-signed artifact hash tamper, rollback, revoked key, path traversal build guard, duplicate path guard); public test-vector key only, not production crypto/HSM/TEE/secure boot/key management.
- **Host component SIL bridge feasibility** (`sil_bridge.py`, `csrc/p11_sil_driver.c`): fixed-frame little-endian protocol (48-byte input `<II6fIIII`, magic `0x50313153`; 56-byte output `<IIii6fIIII`, magic `0x5031314F`) linking P8 `libfcc_embedded.a` with strict GCC flags; **7** scenarios / **137** frames (P3 hover/wing trim, 3 sampled P6 scenarios, saturation sweep, health/watchdog gate), **137/137** matched, **0** mismatches, max absolute error **0.0**; `HOST_COMPONENT_SIL_FEASIBILITY_ONLY`.
- **Boundary audit** (`boundary.py`): P11 AST identifier boundary scan **PASS** (0 findings) plus consumed P10 boundary snapshot PASS; no second cargo-release path and no weapon/effector/targeting/engagement interface.
- P11 evidence generator `scripts/run_p11_analysis.py` and 12 artefacts under `12-results-and-evidence/p11/`: `p11_results.md`, `p11_summary.json`, `p11_requirement_traceability.csv`, `p11_traceability_summary.json`, `p11_sbom.json`, `p11_update_envelope.json`, `p11_update_verification.json`, `p11_sil_bridge_results.csv`, `p11_sil_bridge_summary.json`, `p11_boundary_audit.json`, `p11_artifact_index.csv` (57 entries), `p11_provenance.json`. Disposition `ASSURANCE_HARDENING_REFERENCE_COMPLETE_WITH_EXTERNAL_GAPS`; `operational_release_authorized=false`, `certification_claimed=false`, `airworthiness_claimed=false`.
- P11 pytest suite (`tests/test_assurance_hardening.py`, **13 tests**): RFC 8032 vectors, Ed25519 tamper/misuse, envelope tamper/rollback/revocation/malformed, build guards, SBOM determinism/structure, traceability counts/synthetic gap/doc-matrix/card/column mismatches, SIL bridge zero mismatch/clamp/health/non-finite, boundary scan PASS + synthetic violation, evidence consistency, stdlib-only imports/metadata.
- Root Makefile targets `p11-check` and `p11-evidence`; `lint`, `typecheck`, `test`, and `check` include P11; Stage 2 CI baseline installs/checks P0–P11 and a new `p11-evidence` job (Python 3.12 + GCC, P3–P6/P11 packages) regenerates and verifies the 12 P11 evidence files.
- DO-178C matrix adds `DO178C-SAS-03`, `DO178C-VER-18`, `DO178C-CFG-07`; roadmap, acceptance criteria, risk register (27 risks unchanged), READMEs, standards docs and evidence index updated.

### Changed

- `13-assurance-hardening/README.md` documented with implemented modules, reference results, commands and explicit limitations.
- `11-configuration-and-toolchain` traceability validator and tests tightened to check SWR/SAF parent columns against the traceability matrix.
- P10 evidence was regenerated last after P1/doc/traceability/P11 doc changes so hashed baseline inputs/provenance match.

### Verification

- Executed locally with Python 3.12.3, GCC 13.3.0, GNU Make 4.3: P11 validation/analysis `all_passed=true`; traceability 96/96 (0 gaps/issues/mismatches), SBOM 13 components, update envelope 7/7 checks and 6/6 negative cases rejected, host component SIL bridge 137/137 frames matched/0 mismatches, boundary audit PASS, 57-entry artifact index; **13 P11 pytest tests pass**; Ruff format/check and strict mypy pass; full P0–P11 pytest suite and `make check` pass; P10 16 tests and evidence remain consistent.
- Limitations remain external/unexecuted: certified crypto/HSM/TEE/secure boot/production key management, certified SBOM/vulnerability tooling, full P3–P7-to-C closed-loop SIL, target RTOS/IMA execution/timing/memory/watchdog, 13 HIL/Iron Bird/flight cards, independent penetration test, hardware/partner data, regulatory approvals, and independent safety review/DAL-IDAL assignment (`RISK-024`, `RISK-025`, `RISK-026`, `RISK-027`, `RISK-021`). No certification, airworthiness, operational release, hardware, HIL/Iron Bird, or flight-test claim is made.

### Safety

- P11 consumes P3–P10 baselines read-only and adds no second cargo-release path and no weapon/effector/targeting/engagement interface; the single FCC-local ADR-0002 fail-closed cargo-release gate remains in P3. Traceability closure explicitly distinguishes direct P9 card coverage from 13 registered test/evidence links and 12 via-SWR SYS links; 13 HIL/Iron Bird/flight cards remain NOT_EXECUTED.

## [Unreleased] — P10 safety, security, regulatory-readiness, and release baseline — 2026-12-18

### Added

- P10 Python package `safety_security` (`10-safety-and-security`, distribution `hybrid-vtol-p10 0.1.0`, dependency `matplotlib>=3.9,<4`): FMEA/FTA, safety-requirement/goal validation, STRIDE threat model, regulatory-readiness checklist, ICD/test-card baseline, release checklist/manifest, artifact SHA-256 index/provenance, product-boundary audit, and evidence generator.
- **Safety requirements validation** (`requirements.py`): **22/22** P1 safety requirements traced (traceability coverage 100%), **7/7** safety goals supported (union covers all 22), 13 evidence paths checked, **21/22 (95.45%)** reference-evidenced, **1** procedure-only (`SAF-015` Iron Bird/EMC NOT_EXECUTED), P9 explicit card coverage **22/22** after the follow-up card tagging revision (`SAF-022` tagged by NOT_EXECUTED `IB-04`/`FT-03`); all 22 carry external validation notes.
- **FMEA** (`hazards.py`): **22** failure modes traced to `SAF-001`..`SAF-022`; initial total RPN **3546** (mean 161.18) -> residual **1580** (mean 71.82, **55.44%** reduction); initial bands LOW 0/MEDIUM 4/HIGH 15/CRITICAL 3, residual LOW 8/MEDIUM 12/HIGH 2/CRITICAL 0; residual HIGH `FM-12` (RPN 160) and `FM-17` (RPN 144) escalated as external validation.
- **Fault-tree analysis** (`hazards.py`): exact Boolean truth-table solver with minimal cut sets and Birnbaum importance; `TOP-LOC` (14 basic events, 8 gates, **11** minimal cut sets: 8 order-1 + 3 order-2, exact probability **9.799631e-05/h**, 97.9963 per million hours) and `TOP-UNINTENDED-RELEASE` (8 basic events, 5 gates, **4** minimal cut sets, **minimum order 2**, exact probability **6.800420e-11/h**). Probabilities are illustrative per-hour engineering allocations, not field reliability data.
- **STRIDE threat model** (`security.py`): **15** threats covering all six STRIDE categories; initial total score **231** (mean 15.40) -> residual **137** (mean 9.13, **40.69%** reduction); residual HIGH/CRITICAL **TH-03, TH-08, TH-09, TH-10, TH-13** escalated, **12/15** require external validation; TH-08 (secure boot/update) and TH-09 (key management/HSM/TEE) remain CRITICAL (score 20/15).
- **Regulatory readiness and release checklist** (`regulatory.py`, `release.py`): **13** regulatory items (**5** project-ready inputs = 38.46%, **8** external actions: REG-06..REG-13); **16-item** release checklist (PASS **4**, PASS_WITH_LIMITATION **8**, EXTERNAL_ACTION_REQUIRED **4**); release disposition `REFERENCE_BASELINE_COMPLETE_WITH_EXTERNAL_GAPS` with operational release authorized `false`, certification claimed `false`, airworthiness claimed `false`.
- **Release package** (`release.py`, `scripts/run_p10_analysis.py`): SHA-256 artifact index for **109** P0–P9 evidence/document/configuration artefacts, phase source digests for P3–P10, P10 source/input digest, release manifest, provenance, release checklist/CSV/JSON/Markdown reports, and four plots (`p10_fmea_rpn.png`, `p10_fta_cut_sets.png`, `p10_security_risk_heatmap.png`, `p10_readiness_summary.png`).
- **Product-boundary audit** (`boundary.py`): P3–P10 Python production AST scan (**71 files / 48,537 identifiers**), strict P10 package AST scan (**8 files / 3,110 identifiers**), combined P2 architecture validator/P8 boundary snapshot/P9 boundary scan/ICD checks; **PASS** with zero forbidden findings, no second cargo-release path and no excluded interface.
- P10 pytest suite (`tests/test_safety_security.py`, **16 tests**): safety/FMEA/FTA calculations and validation, fault-tree validation/edge cases, threat model, regulatory/release checklist fail-closed guards, ICD/test-card baseline, boundary scans, artifact index/source digests, and evidence/claim consistency.
- Root Makefile targets `p10-check` and `p10-evidence`; `lint`, `typecheck`, `test`, and `check` include P10; Stage 2 CI baseline installs/checks P0–P10 and a new `p10-evidence` job regenerates the P10 evidence package.
- DO-178C matrix updated: `DO178C-SAS-01` executed reference safety assessment, `DO178C-SEC-01` extended with P10 STRIDE assessment, new `DO178C-SAS-02` threat model and `DO178C-CFG-06` release manifest/provenance; `DO178C-COV-02` remains NOT EXECUTED as external action. New `RISK-026` (safety assessment/release assurance) and `RISK-027` (security assurance/supply chain) plus risk/roadmap/acceptance/README/standards/evidence index updates.

### Changed

- `10-safety-and-security/README.md` replaced placeholder with implemented P10 baseline, evidence links, reproduction commands, and explicit limitations.
- `12-results-and-evidence/README.md` now indexes the P10 evidence package; Stage 2 and Project 01 README status updated to P0–P10 reference baseline complete with external gaps.
- **P9 follow-up card revision:** added `SYS-PLT-009` and `SAF-022` to `P9_REQUIREMENTS` and existing `IB-04`/`FT-03` cards (still `NOT_EXECUTED`), closing the P10-recorded SAF card-tag gap. P9 tracked requirement coverage is now **50/50** and SAF card coverage **22/22**; P9 evidence was regenerated and P10 expectations/docs updated.

### Verification

- Executed locally with Python 3.12.3 / Matplotlib 3.11.2: `checks.all_passed=true` (9/9 checks), safety 22/22 traceability, FMEA 22 modes, FTA 2 trees, threats 15, regulatory 13, release checklist 16 (4/8/4), boundary audit PASS, artifact index 109 entries; **16 P10 pytest tests pass**; Ruff format/check and strict mypy pass.
- Full P0–P10 pytest suite and local `make PYTHON=.venv/bin/python RUFF=.venv/bin/ruff MYPY=.venv/bin/mypy check` executed before commit (results recorded in final phase report).
- Evidence outputs are under `12-results-and-evidence/p10/` (`p10_results.md`, `p10_summary.json`, `p10_safety_case.md`, `p10_release_checklist.md/csv`, `p10_release_notes.md`, CSV tables, `p10_artifact_index.csv`, `p10_boundary_audit.json`, `p10_release_manifest.json`, `p10_provenance.json`, four plots).
- External limitations remain unexecuted: HIL/Iron Bird/flight cards (13 NOT_EXECUTED), target/qualified coverage/timing/watchdog, full P3–P7-to-C SIL, target crypto/TEE/secure boot/update/key management/supply-chain signing/penetration test, regulatory/airspace/spectrum approvals, partner aerodynamic/actuator/sensor/human-factors validation, and independent safety review/DAL-IDAL assignment (`RISK-026`, `RISK-027`, `RISK-024`, `RISK-025`, `RISK-021`). No certification, airworthiness, operational release, hardware, HIL/Iron Bird, or flight-test claim is made.

### Safety

- P10 consumes P3–P9 baselines read-only and adds no second cargo-release path and no weapon/effector/targeting/engagement interface; the single FCC-local ADR-0002 fail-closed cargo-release gate remains in P3.
- All P10 findings requiring hardware, target, personnel, security implementation, or authority action are labelled EXTERNAL_ACTION_REQUIRED or escalated residual risk rather than accepted for flight.

## [Unreleased] — P9 integration, MIL/SIL verification, and reduced-order Monte Carlo baseline — 2026-12-17

### Added

- P9 Python package `verification_validation` (`09-verification-and-validation`, distribution `hybrid-vtol-p9 0.1.0`): requirement-traceable test-card catalogue, P6/P7 MIL wrappers, P8 host SIL component harness, reduced-order Monte Carlo screening, AST boundary audit, and evidence generator.
- **45 test cards** covering 50/50 P9-tracked requirement IDs (after the P10 follow-up SAF-022 card tagging revision): 28 MIL (13 P6 scenarios + 14 P7 scenarios + 1 Monte Carlo campaign), 4 SIL, 4 HIL, 5 Iron Bird, and 4 flight-test cards. HIL/Iron Bird/flight cards are explicitly `NOT_EXECUTED` with preconditions, steps, pass criteria, and abort criteria; executed MIL/SIL cards require evidence references and host/bench/flight validation prevents non-executed cards from claiming `EXECUTED`.
- P6/P7 MIL integration wrappers (`mil.py`) consuming P6 `gnc_fms` and P7 `mission_autonomy` catalogues through exact scenario names; **27/27 deterministic MIL scenarios pass** (13/13 P6 + 14/14 P7, all `all_checks_pass`).
- P8 host SIL component harness (`sil.py`): builds and runs P8 C11 tests/scenarios with simulated HAL; validates P8 build, 909 C checks/0 failures, 12 scenario payload keys, nominal 300 dispatches/0 deadline misses/0 budget violations, injected overrun 50 misses/10 budget violations, watchdog/health/config/auth/reset/log/clamp/schedule checks; **PASS**.
- Deterministic reduced-order Monte Carlo screening (`monte_carlo.py`): seed `20261217`, **2000 trials**, `dt_s=2.0`, `max_time_s=180.0`, stratified into six categories by `trial_id % 6` (`nominal`, `wind`, `low_energy`, `gnss_outage`, `geofence_intrusion`, `traffic_conflict`) with per-trial seed `20261217 + 7919*trial_id`; kinematic point-mass plant reusing P6 `RouteGuidance`, `EnvelopeProtector`, `EnergyManager`, `GeofenceMonitor`, and `DAAManager`; **2000/2000** screening pass, zero geofence/reserve breaches, GNSS faults detected 333/333, DAA triggered 333/333 traffic trials with minimum separation >= 20 m, geofence containment triggered 333/333, low-energy RTB/divert in 269/333 with remainder safe completion.
- Executable-identifier boundary scan (`boundary.py`): AST scan of P9 source finds **zero forbidden** weapon/effector/targeting/engagement/release-command identifiers across 7 files; prose/comments may describe the safety boundary.
- P9 evidence generator `scripts/run_p9_analysis.py` and artefacts under `12-results-and-evidence/p9/`: `p9_results.md`, `p9_summary.json`, `p9_mil_results.json`, `p9_test_cards.csv`, `p9_mil_results.csv`, `p9_monte_carlo_summary.csv`, `p9_monte_carlo_trials.csv`, `p9_requirement_coverage.csv`, `p9_boundary_scan.json`, `p9_provenance.json` (source digest SHA-256, seed/config/tool versions), `p9_hil_iron_bird_procedures.md`, and three plots (`p9_monte_carlo_rates.png`, `p9_energy_margin.png`, `p9_cross_track.png`).
- P9 pytest suite (`tests/test_verification_validation.py`, **9 tests**): catalogue/traceability, card model validation, boundary scan positive/negative detection, Monte Carlo determinism/categories/rules/config validation, selected P6/P7 MIL scenarios, P8 host SIL integration, and evidence/provenance checks.
- Root Makefile targets `p9-check` and `p9-evidence`; `check` now includes `p9-check`; Stage 2 CI baseline installs/checks P0–P9 and a new `p9-evidence` job regenerates MIL/SIL/Monte Carlo evidence.
- FACE design references P9 verification rows without adding a UoP (16 UoPs unchanged) or executable external interface; DO-178C matrix adds `DO178C-VER-14` (MIL), `DO178C-VER-15` (host SIL + boundary audit), `DO178C-VER-16` (reduced-order Monte Carlo), `DO178C-CFG-05` (P9 provenance), and `DO178C-VER-17` (HIL/Iron Bird/flight procedures **NOT_EXECUTED**); `DO178C-COV-02` remains planned P10.
- New `RISK-025` for P9 verification-scope limitations plus updates to P9-related risk statuses; roadmap, acceptance criteria, README, evidence index, standards docs, and changelog updated.

### Changed

- `09-verification-and-validation/README.md` replaced placeholder with implemented P9 baseline, reproduction commands, evidence links, and explicit limitations.
- P9 SIL nominal scheduler metric records `nominal_budget_violations`; P9 report reads nominal/overrun budget violations from SIL metrics; Monte Carlo `geofence_triggered` is set only when containment action is triggered rather than on any WARNING status.

### Verification

- Executed locally with Python 3.12.3 / NumPy 2.5.5 / Matplotlib 3.11.2, GCC/G++ 13.3.0, GNU Make 4.3: **27/27 MIL**, **P8 host SIL PASS**, **2000/2000 reduced-order Monte Carlo screening pass**, **50/50 P9-tracked requirements**, **boundary scan 0 findings**. Deterministic category counts: 334 nominal, 334 wind, 333 low_energy, 333 gnss_outage, 333 geofence_intrusion, 333 traffic_conflict.
- P9 Ruff format/check and strict mypy pass; full P0–P9 pytest suite **281 passed** (272 P0–P8 + 9 P9) and `make PYTHON=.venv/bin/python RUFF=.venv/bin/ruff MYPY=.venv/bin/mypy check` passed locally, including P8 strict C build/static/C tests/host coverage and P9 checks.
- HIL (4), Iron Bird (5), and flight-test (4) cards are procedures only and **NOT_EXECUTED**; no hardware, target RTOS/IMA, HIL, Iron Bird, flight-test, certification, or release-authorization claim. Monte Carlo is reduced-order kinematic screening with P6 managers, **not P3 6-DOF Monte Carlo**, and 100% screening pass rate is not an operational reliability or airworthiness claim.

### Safety

- P9 consumes P3–P8 baselines read-only and adds no second cargo-release path and no weapon/effector/targeting/engagement interface; the single FCC-local ADR-0002 fail-closed cargo-release gate remains in P3. P9 adds no cargo-release command or executable release interface.
- Named limitations recorded as `RISK-025` (verification scope: host/reference MIL, host component SIL, reduced-order Monte Carlo, 13 NOT_EXECUTED cards, P9 coverage not full DO-178C objective coverage) alongside `RISK-024` and `RISK-021`; target/qualified coverage, full P3–P7-to-C SIL, bench/HIL/Iron Bird/flight execution, and safety/security case remain P10/future work.

## [Unreleased] — P8 embedded software, HAL, deterministic scheduler, and static-analysis baseline — 2026-12-17

### Added

- P8 C11 embedded/reference library `fcc_embedded` (`08-embedded-software`, 9 headers + 9 sources): `fcc_types`, `fcc_config`, `fcc_scheduler`, `fcc_health`, `fcc_watchdog`, `fcc_security`, `fcc_log`, `fcc_hal`, and `fcc_system`; statically linked with GCC 13.3.0 and GNU Make 4.3, no dynamic allocation, no stdio/string use in flight code, no `goto`/setjmp/longjmp, and no direct recursion.
- Strict 20-key `config/fcc_config.ini` parser/validator with schema/version compatibility, unknown/duplicate/missing-key rejection, finite/range checks, and FNV-1a config hash (`4289100197`); invalid config blocks arming.
- Deterministic microsecond scheduler mirroring the P5 ARINC 653 project-profile XML: 100 ms major frame, 6 partitions, 30 windows, 75% default execution per window, per-window deadline misses, per-frame partition budget violations, overrun totals, and timing-fault status; exported C schedule matches XML exactly.
- Health/watchdog/output gate with latched scheduler timing (bit 0), frame timeout (bit 1), heartbeat misses per partition mask (bit 2), health (bit 3), config (bit 4), and HAL (bit 5) faults; reset requires on-ground + authorised operator and gate reopens only after a subsequent healthy step.
- SHA-256 and HMAC-SHA256 implementation tested against NIST SHA-256 vectors and RFC 4231 HMAC cases 1/2/6 (including 131-byte key pre-hash); canonical authenticated command tag over action/role/timestamp/nonce with role/timestamp/future/age/nonce replay checks and constant-time tag comparison; actuator output frame has no cargo-release field and there are no weapon/effector/targeting/engagement identifiers.
- Fixed 128-record event log (no dynamic allocation) with UTC/monotonic timestamps, config hash/run ID/sequence, source/severity/event metadata; critical events replace non-critical entries when full and increment `critical_dropped` if all entries are critical.
- Simulated HAL with six-channel envelope clamping and flags, non-finite rejection to safe invalid output, gate-closed safe state, and write-failure injection; integrated `fcc_system` nominal arm/step, termination latch, reset/re-arm, authenticated override/RTB, and latched-fault step orchestration.
- P8 C unit tests `tests/test_fcc_embedded.c`: **909 checks, 0 failures**; deterministic scenario runner `tests/fcc_p8_scenarios.c`: **12 scenarios all pass** (config, nominal frame, scheduler overrun, heartbeat miss, watchdog timeout, health supervisor, invalid config, command auth, termination/reset, log priority, envelope clamp, schedule export); Python wrapper `tests/test_p8_embedded.py`: **9 pytest tests pass**; host MISRA-oriented static rule scan `scripts/check_c_rules.py`: **PASS on 18 files / 55 functions**.
- P8 evidence generator `scripts/run_p8_analysis.py` and artefacts under `12-results-and-evidence/p8/`: `p8_results.md`, `p8_summary.json` (source SHA-256, tool/config provenance, worked calculations, checks), `p8_scenario_matrix.csv`, `p8_static_rules.txt`, `p8_c_tests.txt`, `p8_coverage.md/json`, and three plots (`p8_schedule_watchdog.png`, `p8_coverage.png`, `p8_scenario_summary.png`).
- FACE register extended with five platform UoPs: `UoP-CONFIG`, `UoP-IMA-SCHED`, `UoP-HSS`, `UoP-IO-ACT`, `UoP-SECURITY` (total **16 UoPs**); DO-178C evidence matrix extended with `DO178C-VER-12`, `DO178C-VER-13`, `DO178C-CFG-04`; `DO178C-COV-01` records P8 host gcov reference coverage while new `DO178C-COV-02` keeps target/qualified MC/DC coverage planned for P9/P10; `DO178C-SEC-01` records P8 host command-auth/static-boundary evidence.
- Root Makefile targets `p8-build`, `p8-static`, `p8-test-c`, `p8-coverage`, `p8-check`, `p8-evidence`; `check` now includes `p8-check`; Stage 2 CI baseline runs P0–P8 tests and two new P8 jobs execute GCC build/static/tests/coverage and evidence regeneration. Toolchain probe records `gcov` plus optional missing clang/clang-tidy/cppcheck/valgrind/ROS 2 tools.
- New `RISK-024` for host-only/simulated-HAL/target-toolchain limitations; updates to `RISK-010`, `RISK-014`, `RISK-018`, `RISK-021`; roadmap/acceptance/README/evidence index/standards docs updated.

### Changed

- FACE register test expectations updated from 11 to 16 UoPs; DO-178C matrix test updated for P8 host gcov `DO178C-COV-01`, planned target coverage `DO178C-COV-02`, P8 host security evidence, and P8 provenance rows.
- P8 `fcc_system` propagates scheduler/timing errors unless a HAL error occurred, matching fail-closed gate semantics.

### Verification

- Executed locally with GCC/G++ 13.3.0, GNU Make 4.3, gcov 13.3.0, Python 3.12.3: strict build with `-std=c11 -Wall -Wextra -Werror -Wpedantic -Wconversion -Wshadow -Wstrict-prototypes -Wmissing-prototypes -Wcast-qual -Wcast-align -Wundef -Wformat=2 -Werror=implicit-function-declaration -O2 -g -fanalyzer` clean.
- Host gcov reference coverage: **lines 97.60% (893/915), branches taken 91.16% (567/622)**, calls 100.00% (138/138); thresholds lines >= 90%, branches taken >= 80% met. Not DO-178C-qualified coverage, not MC/DC, and not target coverage.
- Scenario highlights: nominal 10 frames -> 300 dispatches, 0 deadline misses, 0 budget violations, 1000 ms elapsed, gate open, output valid, 10 HAL writes; `P_NAV=5000 us` override over 10 frames -> 50 deadline misses, 10 budget violations, 1.0 ms max overrun, 50.0 ms total NAV overrun, scheduler fault flag 1, gate closed; heartbeat mask `0x37` missing `P_GNC` mask 8 -> third consecutive miss latches heartbeat flag 4; elapsed 151 ms > timeout 150 ms -> timeout flag 2; actuator-invalid health CRITICAL -> flag 8 while sensor-invalid remains DEGRADED/valid; invalid config version -> parse `VERSION`, arm/step `STATE`, fault mask 24; command auth null/valid/replay/wrong-role/stale/future/tampered = `ARGUMENT/OK/REPLAY/AUTH/STALE/STALE/AUTH` with last nonce 1; termination latch rejects bad resets and clears only on authorised on-ground reset with re-arm/post-reset valid output; mixed log overflow 2 with first critical seq 130, all-critical overflow increments `critical_dropped=1` first seq 129; all six envelope clamp flags 63 and NaN rejected `RANGE` with invalid safe output.
- Native MATLAB/Simulink, CMake/Ninja, clang/clang-tidy, cppcheck, valgrind, ROS 2 runtime, certified ARINC 653 RTOS/IMA, target embedded hardware, HIL/Iron Bird, and qualified DO-178C coverage tools remain unexecuted. No certification, hardware, HIL/Iron Bird, flight-test, or release-authorization claim.

### Safety

- P8 adds no cargo-release command/path, no second release path, and no weapon/effector/targeting/engagement interface. The actuator output frame contains only flight-control/propulsion/VTOL/tilt channels and has no cargo-release field. Civil cargo release remains the single FCC-local fail-closed ADR-0002 gate in P3.
- Named limitations recorded as `RISK-024` and `RISK-021`: host/reference C11 baseline with simulated HAL, synthetic health/command inputs, no full P3–P7-to-C MIL/SIL integration, host-only gcov (not MC/DC/qualified/target coverage), and unexecuted target/certified toolchains.

## [Unreleased] — P7 mission autonomy, authority, failsafe, and operator HMI baseline — 2026-12-17

### Added

- P7 Python package `mission_autonomy` (`07-mission-autonomy-and-failsafe`, distribution `hybrid-vtol-p7 0.1.0`): `MissionManager`, `AuthorityManager`, `FailsafeManager`, `ManualSafetyManager`, `HmiManager`, `MissionAutonomySystem`, and shared models/events.
- P7 fail-closed read-only `p6_status_view` adapter consuming P6 `FmsCommand`/landing/transition/energy/geofence/DAA/failsafe status; missing/malformed/non-finite status becomes `valid=False` and never produces a command. P7 exports no cargo-release command and contains no weapon/effector/targeting path.
- P7 deterministic policies: link-health score (`0.6*age_score + 0.25*packet_ok + 0.15*auth_ok`), all-trigger failsafe arbitration (`TERMINATE 1` ... `HOLD 7`, unknown trigger conservatively `EMERGENCY_LAND`), phase-dependent datalink-loss backup plan with safe target fallback, HITL/HOTL approval/countdown/default action, takeover/reclaim, invalid-safe latch, command authentication/freshness/role/nonce/timestamp and two-action/three-second limits, deterministic termination actuator safing with authorised on-ground reset, critical-preserving alert prioritisation, noncritical cap (8) and display-latency model (`120 + 8 ms/alert`, max `200 ms`), and civil-only mission task rotation/allocation plus civil fleet sharing.
- P7 14-scenario deterministic catalogue and simulator: `mission_nominal`, `hitl_approval_approved`, `hitl_countdown_expired`, `authority_transfer_reclaim`, `authority_invalid_failsafe`, `datalink_loss_rtb`, `datalink_loss_energy_low`, `energy_emergency_land`, `weather_geofence_priority`, `daa_avoid_bvlos`, `landing_go_around`, `manual_takeover_termination`, `fleet_sharing_civil_standalone`, `hmi_benchmark_alerts`; **14/14 pass**, **176 steps**, **216 events**.
- P7 evidence under `12-results-and-evidence/p7/`: `p7_results.md`, `p7_summary.json` (source SHA-256, tool versions, worked calculations, checks), `p7_scenario_matrix.csv`, `p7_events.jsonl`, four plots (`p7_authority_timeline.png`, `p7_failsafe_arbitration.png`, `p7_mission_fleet.png`, `p7_hmi_benchmark.png`), and GNU Octave 8.4.0 execution of MATLAB-compatible `matlab/run_p7_octave.m` (`p7_octave_results.md/json`).
- P7 tests (`07-mission-autonomy-and-failsafe/tests`): mission/authority/adapters/core, failsafe/manual safety, HMI/command boundary, deterministic scenarios, and Octave/Python cross-check; **28 pytest tests pass**, Ruff check clean, strict mypy clean (17 source files).
- FACE register extended with `UoP-AUTONOMY` (read-only P6 status, authority/failsafe/manual-safety/HMI supervision, no cargo-release command); DO-178C evidence matrix extended with P7 simulation/test/Octave/provenance rows; Makefile `p7-evidence`/`p7-octave`, Stage 2 CI P7 evidence job, README/roadmap/acceptance/risk/evidence indices updates; new RISK-023 for scripted HMI/external-bridge/non-integrated-adapter limitations.

### Changed

- P7 mission task priority selection and approved rotation/re-ranking filter to `CIVIL_TASK_KINDS`, so non-civil task kinds cannot enter active civil task priority lists.
- FACE register test updated to 11 UoPs to cover the P7 `UoP-AUTONOMY` extension.

### Verification

- Deterministic scenario highlights: datalink loss at 3.5 s selects RTB to `HOME-PAD`; geofence `CONTAINMENT` priority 4 outranks weather RTB priority 6; `EMERGENCY_LAND` priority 2 outranks RTB; expired 4 s countdown executes RTB; BVLOS DAA executes `DAA_AVOID` priority 3; invalid authority enters `INVALID_SAFE`/HOLD and recovers only by explicit takeover; termination latch rejects bad reset and clears only on authorised on-ground reset; HMI benchmark max 2 actions / 2.9 s and latency 120–200 ms with critical alerts preserved.
- GNU Octave numeric cross-check: link sample score `0.695` (`age_score 0.6`), lost score `0.1925`; arbitration selects `DAA_AVOID` priority `3` among 4 triggers; countdown remaining `0.5 s`, expiry action RTB, invalid-site fallback HOLD; latency `120, 144, 184, 200 ms`; energy critical `EMERGENCY_LAND`; matches Python reference in automated test.
- Native MATLAB/Simulink, ROS 2 runtime, and certified ARINC 653/DO-178C toolchains remain unexecuted; HMI benchmark is scripted (not a human-factors trial); external bridges are not integrated into P7 evidence. No certification, hardware, HIL/Iron Bird, flight-test, or release-authorization claim.

### Safety

- P7 consumes P6 status read-only through a fail-closed adapter; it adds no cargo-release command, second release path, weapon/effector path, or autonomous targeting/engagement interface; the single FCC-local ADR-0002 cargo-release gate remains in P3.
- Named limitations recorded as RISK-023 and RISK-021: deterministic supervision reference only, scripted HMI workload/latency, non-integrated MAVLink/ROS 2 bridges, no human-factors or avionics-display measurement, and unexecuted native/certified toolchains.

## [Unreleased] — P6 GNC/FMS closed-loop, safety, transition, and landing baseline — 2026-12-17

### Added

- P6 Python package `gnc_fms` (`06-guidance-navigation-control`, distribution `hybrid-vtol-p6 0.1.0`): `RouteGuidance` with leg/cross-track/heading/ETA calculations and latched mission completion; `FlightEnvelope`/`EnvelopeProtector` clamps and corridor flags; `WingController`/`HoverController`/`ControlAllocator` with surface/virtual-moment split and saturation flags; `EnergyManager` reserve/wind/density/RTB/divert policy; `GeofenceMonitor` predictive containment; `DAAManager` CPA/alert/resolution/terrain-clearance logic; `TransitionManager` nominal/abort/safe-recovery; `LandingManager` alignment/glide-slope/precision-lock/go-around/divert/touchdown telemetry; and `FlightManager` safety-priority composition.
- P6 read-only P4/P5 adapters (`health_gate`, `nav_from_p5`, `landing_site_from_p4`, `payload_monitor_view`) with explicit `monitor_only=True`; P6 exports no cargo-release command and contains no weapon/effector/targeting path.
- P6 closed-loop simulation reusing the P3 nonlinear 6-DOF plant/`rk4_step`, deterministic wind/gust/intruder scripts, 13-scenario catalogue and metrics/events; 51,367 total steps, all configured checks pass, 0 geofence breaches, nominal/crosswind/traffic routes complete.
- P6 evidence under `12-results-and-evidence/p6/`: `p6_results.md`, `p6_summary.json` (source SHA-256, tool versions, worked calculations), `p6_scenario_matrix.csv`, `p6_events.jsonl`, four plots (`p6_route_tracking.png`, `p6_safety_managers.png`, `p6_transition_landing.png`, `p6_control_allocation.png`), and GNU Octave 8.4.0 execution of MATLAB-compatible `matlab/run_p6_octave.m` (`p6_octave_results.md/json`).
- P6 tests (`06-guidance-navigation-control/tests`): guidance/envelope, control/allocation, safety/transition/landing, adapters/safety-boundary, closed-loop scenario checks, and Octave/Python cross-check; 33 pytest tests pass, Ruff/strict mypy clean.
- FACE register extended with `UoP-FLIGHT-MGR` and updated `UoP-GNC` guidance/control responsibilities; DO-178C evidence matrix extended with P6 closed-loop/test/Octave/provenance rows; Makefile `p6-evidence`/`p6-octave`, Stage 2 CI P6 evidence job, README/roadmap/acceptance/risk/evidence index updates; new RISK-022 for reference-model actuator/rate-limit/saturation limitations.

### Changed

- P6 resumes mission completion latch, wind crab compensation, 0.5 m/s transition airspeed-high tolerance, 120 m waypoint radius, `eta > 0.60` transition corridor checks, and 25 m DAA vertical separation baseline; safety/health/navigation overrides take priority over mission tracking.
- P5 FACE register test updated to 10 UoPs to cover the P6 `UoP-FLIGHT-MGR` extension.

### Safety

- P6 consumes P4/P5 health, drop-zone, payload-monitor, and navigation status read-only; it adds no second cargo-release path and preserves the single FCC-local ADR-0002 fail-closed cargo-release gate.
- Named limitations recorded: native MATLAB/Simulink not executed locally (Octave `.m` cross-check only), ROS 2 runtime and certified ARINC 653/DO-178C toolchains not executed, simplified actuator dynamics/rate limits and frequent reference surface saturation (RISK-022), P5 PF/IMU-bias and simulation-only assumptions (RISK-020/RISK-021); no hardware/HIL/flight-test/certification claim.

## [Unreleased] — P5 estimation, standards profiles, and toolchain evidence — 2026-12-17

### Added

- P5 Python package `estimation_fusion` (`05-estimation-and-sensor-fusion`, distribution `hybrid-vtol-p5 0.1.0`): 8-state NED dynamics `[pn, pe, pd, vn, ve, vd, psi, r]`, `F/G/Q`, GNSS/baro/airspeed-with-configured-wind/magnetometer measurement models, Joseph-form EKF, UKF (`alpha=0.5, beta=2, kappa=0`), particle filter (600 default particles, optimal Gaussian proposal for linear GNSS/baro updates, bootstrap nonlinear updates, systematic resampling at ESS < N/2, roughening 0.2, 4x gate scaling), innovation gating, covariance/NEES/NIS/confidence metrics and mode logic.
- P5 10-scenario deterministic catalogue and seeded 8-seed Monte Carlo across EKF/UKF/PF; P4 `HealthReport`/`DropZoneCueResult`/`PayloadStatus` consumed read-only for validity and status adapters, with no cargo-release command path.
- P5 ARINC 653 project-profile XML schedule loader/validator and Python timing simulator: 6 partitions, 100 ms major frame, 30 windows, nominal 10 frames/300 dispatches/0 deadline misses/0 budget violations; `P_NAV` 5 ms overrun yields 50 deadline misses/10 budget violations/max overrun 1.0 ms.
- P5 transport: real MAVLink v2 frames from generated `hybrid_vtol` dialect (`HYBRID_VTOL_NAV_STATE` 42100, `HYBRID_VTOL_HEALTH` 42101, `HYBRID_VTOL_DROPZONE` 42102, `HYBRID_VTOL_CARGO_STATUS` 42103) with CRC rejection test; ROS 2 `hybrid_vtol_msgs` (4 `.msg`) and read-only `hybrid_vtol_bridge` skeleton (`CargoStatus.monitor_only = 1`, no release command message).
- Standards project profiles under `02-architecture/standards/`: FACE UoP register, ARINC 653 profile, DO-178C verification evidence matrix, MAVLink XML, ROS 2 message/bridge skeleton; active architecture wording moved from AUTOSAR-like to FACE/IMA (`02-architecture/face-ima-design/face_ima_design.md`) with `UoP-*` identifiers.
- P5 evidence under `12-results-and-evidence/p5/`: `p5_results.md`, `p5_summary.json`, `p5_scenario_matrix.csv`, `p5_fault_gate_events.jsonl`, `p5_monte_carlo.csv/json`, six plots, and GNU Octave cross-check `p5_octave_results.md/json`.
- MATLAB-compatible `.m` cross-check `05-estimation-and-sensor-fusion/matlab/run_p5_octave.m`; Python comparison test `tests/test_matlab_crosscheck.py`.
- Risk register RISK-020 (PF finite-sample NEES/IMU-bias sensitivity) and RISK-021 (unexecuted certified/ROS 2/native MATLAB toolchains); P5 status updates on RISK-002/003/009/015/018/019; acceptance criteria P5 gate marked complete.

### Verification

- P5 tests: **36 passed**; Ruff check/format and strict mypy clean for P5 source, tests, scripts.
- Scenario matrix (20 s, seeded): EKF/UKF nominal RMSE 0.419 m / mean NEES 0.695; GNSS-denied RMSE 1.455/1.454 m / NEES 0.906/0.905 / 50 invalid GNSS / mode sequence NOMINAL -> DEGRADED_GNSS -> NOMINAL; spoof rejects 22 EKF/UKF and 20 PF GNSS updates; velocity outlier rejects 7 EKF/UKF and 5 PF; baro/airspeed/mag biases gated; EKF `imu_accel_bias` RMSE 0.514 m / NEES 2.368.
- Monte Carlo (8 seeds): EKF/UKF nominal RMSE 0.42 m, NEES ~0.83; GNSS-denied RMSE ~1.05 m, NEES ~0.83; spoof RMSE ~0.57 m, NEES ~0.83. PF finite-sample NEES inflation (nominal mean ~5.21, GNSS-denied ~3.59, spoof ~4.51) documented as limitation (RISK-020).
- GNU Octave 8.4.0 numeric `.m` execution: `q_pp = 2.56e-8`, `q_pv = 2.56e-6`, `q_vv = 2.56e-4`; EKF update NIS `2.015092`, `trace(P_post) = 9.307252`, uncertainty `3.021331 m`; matches Python reference in automated test.
- MAVLink frame smoke/corruption tests pass; ROS 2 definitions are schema/JSON-tested only because `ros2`/`rclpy` is not installed.
- Native MATLAB/Simulink, ROS 2/colcon, certified ARINC 653 RTOS/IMA and DO-178C coverage tools remain unexecuted; no certification, hardware, HIL, or flight-test claim.
- P5 boundary: navigation/health/drop-zone/cargo-monitor status only; no cargo-release command and no weapon/effector/targeting path; civil cargo release remains the single FCC-local ADR-0002 gate.

## [Unreleased] — P4 sensors, fault injection, and health monitoring — 2026-12-17

### Added

- P4 Python package `sensor_health` (`04-environment-and-sensors`, distribution `hybrid-vtol-p4 0.1.0`): deterministic seeded sensor models (IMU, GNSS/RTK, barometer, pitot, magnetometer, camera/fiducial, LiDAR, weather/obstacle radar, ADS-B/Remote ID, civil payload), 19 `FaultKind` transformations, and geodetic helpers.
- Acquisition validation: sample-and-hold freshness/timeout, stale/future timestamp checks, name/range/rate checks, freeze detection, GNSS position-jump plausibility, magnetometer norm/interference, ADS-B duplicate track, and camera `frame_counter` validation.
- Health monitoring: immediate critical/degraded classification, fault latching, 3-sample recovery debounce, degraded-mode reporting, and event logging.
- Friendly drop-zone sensor verifier (`dropzone.py`): mandatory site ID, RTK `FIXED`/radius, marker quality, LiDAR occupancy clear, operator confirmation, and weighted confidence; fail-closed with no release command.
- Civil payload monitor (`payload.py`): lock/actuator/safe-arm/mass/CG/quality monitoring; emits `warnings` and `release_inhibit_flags` only.
- Actuator and structural monitoring (`actuation.py`): first-order actuator model with jam/saturation/slow/bias/feedback-mismatch faults; overcurrent, saturation, tracking fault, and vibration warning/critical detection.
- 21-scenario deterministic test catalogue (`scenario.py`) and 96 pytest tests under `04-environment-and-sensors/tests/`.
- Evidence script `04-environment-and-sensors/scripts/run_p4_analysis.py` and artefacts under `12-results-and-evidence/p4/`: results report, summary JSON, scenario CSV, fault-event JSONL, five plots, and GNU Octave cross-check report.
- MATLAB-compatible `.m` numeric cross-check `04-environment-and-sensors/matlab/run_p4_octave.m` executed with GNU Octave 8.4.0.
- Risk register RISK-019 (slow IMU bias/drift deferred to P5/P9 estimation/redundancy) and P4 status updates on related risks; acceptance criteria P4 gate marked complete.

### Verification

- P4 tests: **96 passed**; Ruff format/check and strict mypy clean for P4 source, tests, and evidence script.
- Scenario matrix: **21 scenarios**, **10,521 steps** at `dt = 0.02 s` (50 Hz), **235** logged events; all 21 scenarios end `NOMINAL`; nominal friendly 501/501 steps, min confidence 0.9727, zero payload flags.
- Representative results: IMU dropout 73 invalid steps / recovered 4.54 s; GNSS spoof 100 invalid steps / friendly 401/501 / min conf 0.7268; GNSS RTK degraded friendly 401/501 with health `NOMINAL`; baro/pitot stuck 113 invalid steps / `CRITICAL`; camera low light health `NOMINAL` but friendly 301/501; LiDAR occupied/dropout friendly 333/501 with min conf 0.8821 (mandatory occupancy cue); operator absent/wrong site friendly 0/501; cargo lock/actuator/overcurrent/structural `CRITICAL` and mass/CG/quality `DEGRADED` with correct inhibit/fault flags and recovery.
- GNU Octave 8.4.0 numeric `.m` execution: freshness/freeze and recovery 4.54 s match Python; spoof distance `84.023806 m > 20 m`; actuator jam `7.2000 A`; nominal friendly confidence `0.983051`; operator-absent `0.883051` and LiDAR-occupied `0.889881` both `friendly = 0` (mandatory cues override confidence).
- MATLAB/Simulink: not installed/licensed; P4 has no Simulink model and **no MATLAB/Simulink execution is claimed** (P3 Simulink gap remains RISK-009).
- P4 boundary: health/inhibit flags only; no cargo-release command API and no weapon/effector/targeting path.

## [Unreleased] — P3 + civil relief cargo release — 2026-12-17

### Added

- Civil relief cargo-release capability under ADR-0002: verified friendly drop zone, authenticated HITL two-step approval, fail-closed release interlocks, physical safe/arm, post-release mass/CG handling, and no weapon/effector path.
- Requirements: revised `SYS-PLT-004` and `SWR-PLT-002`; added `SYS-PLT-006`–`009`, `SWR-PLT-003`–`006`, `SAF-019`–`022`; traceability now 43 SYS / 31 SWR / 22 SAF.
- CONOPS relief cargo-drop scenario (`OPS-SCN-05`) and friendly drop-zone operational domain.
- Architecture updates: `DROPZONE`/`CARGO` components, `IF-CARGO` ICD, `CARGO_RELEASE` flight phase, cargo-release state machine, risk register RISK-015–018.
- P3 Python reference package `03-flight-dynamics-and-aerodynamics/src/hybrid_vtol/`: 6-DOF plant, blended aero, atmosphere/wind, trim, simulation, friendly drop-zone verifier and cargo-release state machine.
- P3 tests (`03-flight-dynamics-and-aerodynamics/tests`) and evidence script `scripts/run_p3_analysis.py`.
- MATLAB-compatible `.m` scripts under `03-flight-dynamics-and-aerodynamics/matlab/` executed in GNU Octave 8.4.0.
- Unexecuted MATLAB/Simulink model builder/runner (`build_hybrid_vtol_simulink.m`, `run_hybrid_vtol_simulink.m`) with explicit [toolchain status](12-results-and-evidence/p3/p3_matlab_simulink_status.md).
- P3 evidence: [results](12-results-and-evidence/p3/p3_results.md), JSON summary, CSV matrix, four plots, Octave cross-check.

### Verification

- Python P3 tests: **66 passed**.
- P3 reference results: hover release 10 kg at t = 10 s -> peak altitude deviation 0.1083 m, final offset 0.000025 m; transition final speed 22.000 m/s at 60.000 m; 30-case release-gate matrix with 0 non-nominal allowed.
- GNU Octave 8.4.0 numeric `.m` execution: trim values agree to displayed precision; release peak deviation 0.108330 m vs Python 0.108313 m.
- MATLAB/Simulink: not installed/licensed; `matlab` command not found; **no Simulink execution claimed**.
- Traceability and architecture-boundary validators pass; Ruff/strict mypy clean for P3 package/tests/scripts.

## [Unreleased] — P0–P2 baseline — 2026-12-16

### Added

- Stage 2 / Project 01 skeleton under `stage-2/01-autonomous-aircraft/` with area READMEs for P0–P10.
- Dependency-free toolchain capability probe (`check_toolchain.py`) with Markdown/JSON report and tests.
- Stage 2 CI workflow (`.github/workflows/stage-2-ci.yml`) and project `Makefile`.
- Product scope and safety boundary ADR (ADR-0001), roadmap, risk register, and traceability CSV/README.
- CONOPS, 39 system requirements (`SYS-*`), 27 software requirements (`SWR-*`), 18 safety requirements (`SAF-*`), and acceptance criteria.
- System architecture, software architecture, FACE/IMA component and partition design, Interface Control Document (ICD), and flight/authority/failsafe state machines.
- Traceability and architecture-boundary validators with tests, plus P0–P2 evidence summary.

### Verification

- `make check` in `stage-2/01-autonomous-aircraft/`: lint, strict mypy, traceability/architecture validators, and 3 pytest tests pass.
- Toolchain probe: required tools PASS; MATLAB/Simulink, scientific Python stack, CMake, Ninja, and Octave are recorded as missing/optional limitations.

### Scope note

- Unarmed civil/industrial hybrid VTOL baseline only. No weapon/effector, SMS target-data, LAR/fire-envelope, targeting, combat MUM-T, or firing/activation interface exists.
- No simulation, hardware, HIL, Iron Bird, or flight-test execution is claimed in this baseline.
