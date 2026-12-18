# P12 — External-Validation Readiness Package (Planning Baseline)

Local, auditable planning and evidence-readiness package for the Stage 2 / Project 01
unarmed civil hybrid VTOL aircraft baseline. It packages the external actions that
remain after P9/P10/P11: the 13 `NOT_EXECUTED` HIL/Iron Bird/flight test cards, the
target toolchain/coverage/SIL plan, the security remediation roadmap, and the P10
regulatory plus programme action tracker.

P12 does not execute any external action. It does not change P3–P8 reference baselines,
does not mark any P9 card `EXECUTED`, and adds no second cargo-release path or
weapon/effector/targeting/engagement interface.

## Elements

- `external_validation.campaigns`: one planned campaign dossier per P9 `NOT_EXECUTED`
  card (4 HIL, 5 IRON_BIRD, 4 FLIGHT) with facility, article, instrumentation, personnel,
  approvals, data package, entry/exit/abort criteria, dependencies, and linked risks.
- `external_validation.toolchain`: 7 target toolchain/verification actions (TC-01..TC-07)
  covering target compiler/BSP/tool qualification, certified ARINC 653 RTOS/IMA,
  qualified MC/DC coverage, target timing/memory/hardware watchdog, full P3–P7-to-C SIL,
  native MATLAB/Simulink and ROS 2, and DO-178C DAL/IDAL/independent review.
- `external_validation.security`: 7 security remediation actions (SEC-01..SEC-07) covering
  secure boot/update, key management/HSM/TEE, signed supply chain/SBOM, independent
  penetration test, target replay/RF-link validation, security operations/incident
  response, and supplier/binary/runtime boundary audit. Every P10 residual HIGH/CRITICAL
  threat (TH-03/08/09/10/13) and every `EXTERNAL_VALIDATION_REQUIRED` threat is covered.
- `external_validation.regulatory`: 14 external actions = 8 P10 external regulatory rows
  (REG-06..REG-13) plus 6 programme actions (EXT-01..EXT-06: independent safety
  review/DAL-IDAL, partner data, target toolchain campaign, HIL/IB/flight execution,
  security validation/pen test, certification/authority engagement).
- `external_validation.readiness`: 9 readiness gates (P12-G1..P12-G9) and a fail-closed
  planning evaluation; gates G1–G5 are `PLANNING_COMPLETE_EXECUTION_BLOCKED`, G6–G8 are
  `PASS_REFERENCE`, and G9 is `BLOCKED_EXTERNAL`.
- `external_validation.boundary`: P12 AST identifier boundary scan plus consumed P10 and
  P11 boundary snapshots.
- `external_validation.hashing` / `inputs`: deterministic source digest, baseline input
  hashes, and read-only P9/P10/P11 loaders.

## Commands

From `stage-2/01-autonomous-aircraft/`:

```bash
.venv/bin/pip install --no-deps -e ./14-external-validation-readiness
make PYTHON=.venv/bin/python p12-check
.venv/bin/python -m pytest 14-external-validation-readiness/tests -q
make PYTHON=.venv/bin/python p12-evidence
```

The evidence generator writes 12 deterministic files under `12-results-and-evidence/p12/`
(`p12_results.md`, `p12_summary.json`, `p12_campaign_plan.csv`,
`p12_campaign_readiness.json`, `p12_toolchain_plan.csv`, `p12_security_roadmap.csv`,
`p12_regulatory_actions.csv`, `p12_readiness_gates.csv`,
`p12_readiness_evaluation.json`, `p12_boundary_audit.json`, `p12_artifact_index.csv`,
`p12_provenance.json`).

## Reference results (host, 2026-12-18)

- **Campaign dossier:** 13/13 P9 `NOT_EXECUTED` cards covered once (HIL 4, IRON_BIRD 5,
  FLIGHT 4), 0 executed, 0 execution claims; all `PLANNED_NOT_EXECUTED` /
  `EXECUTION_BLOCKED_EXTERNAL`; P9 remains 32 EXECUTED / 13 NOT_EXECUTED.
- **Toolchain plan:** 7/7 items planned, 0 execution claims; all linked DO-178C objective
  IDs and risk IDs resolve to the consumed P10/risk baselines.
- **Security roadmap:** 7/7 actions planned, 0 execution claims; residual HIGH/CRITICAL
  threats TH-03/08/09/10/13 covered and all 12 P10 `EXTERNAL_VALIDATION_REQUIRED`
  threats covered.
- **External actions:** 14/14 tracked (8 regulatory + 6 programme), 0 completed, 0
  execution claims; linked campaigns and risks resolve; independent review/DAL-IDAL
  EXT-01 present.
- **Readiness gates:** 9 gates — 5 planning-complete/execution-blocked, 3 reference-pass
  (evidence/provenance, boundary, no false claim), 1 external-execution-blocked; the
  planning evaluation passes with `external_validation_executed=false`.
- **Boundary audit:** PASS, 0 P12 findings; consumed P10 and P11 snapshots PASS; no second
  cargo-release path and no weapon/effector/targeting/engagement interface.
- **Tests:** 13 pytest tests (campaign catalogue/drift/ordering, toolchain objective and
  risk references, security threat coverage, regulatory/programme action tracker,
  readiness gates/evaluation, boundary scan PASS + synthetic violation, evidence
  consistency, source digest/artifact index integrity, stdlib-only metadata). Stdlib-only
  package, Python >=3.10.

Disposition: `EXTERNAL_VALIDATION_READINESS_PACKAGE_COMPLETE_EXECUTION_BLOCKED`;
`operational_release_authorized=false`, `certification_claimed=false`,
`airworthiness_claimed=false`, `external_validation_executed=false`.

## Scope and limits

P12 is a local planning and evidence-readiness baseline only. It is not HIL, Iron Bird,
flight-test, target-toolchain, impact-level, penetration-test, certification,
airworthiness, or operational-release evidence. Duration, cost, named personnel and named
partner/authority assignments are intentionally undefined because no partner, facility,
operator or authority is engaged. The P9 HIL/Iron Bird/flight cards, P10 external
regulatory actions, and P11 external assurance gaps remain open external work.
