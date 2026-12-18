# P10 Release Notes - Reference Engineering Baseline 0.1.0

- **Generated (UTC):** 2026-12-18T05:31:52Z
- **Release ID:** `P10-REF-0.1.0`
- **Release status:** `REFERENCE_BASELINE_COMPLETE_WITH_EXTERNAL_GAPS`
- **Not claimed:** certification, airworthiness, operational release, flight readiness, hardware completion, executed HIL/Iron Bird/flight tests, or field reliability.

## What is included

- P10 package `hybrid-vtol-p10` / `safety_security`: FMEA/FTA, safety-requirement validation, GSN-style safety case, STRIDE threat model, regulatory-readiness notes, release checklist, product-boundary audit, artifact SHA-256 index, and provenance.
- Baseline artifact index: **109** P0-P9 evidence/document/configuration entries hashed with SHA-256.
- Safety requirements: **22/22** traced; **21/22** reference-evidenced; **1** procedure-only; P9 explicit card gap **0** ().
- FMEA: **22** modes, residual high/critical **2** (FM-12, FM-17), total RPN 3546 -> 1580 (55.44% reduction).
- `TOP-LOC`: 9.800e-05/h, 11 minimal cut sets, min order 1
- `TOP-UNINTENDED-RELEASE`: 6.800e-11/h, 4 minimal cut sets, min order 2
- Threat model: **15** STRIDE threats; residual high/critical **5** (TH-03, TH-08, TH-09, TH-10, TH-13); external-validation-required **12**.
- Regulatory readiness: **5/13** project-ready (38.46%); **8** external actions; no approval.
- ICD/test-card baseline: **16** interface groups; **45** P9 cards (32 executed / 13 NOT_EXECUTED); P9 requirement coverage 100.00%.
- Release checklist: PASS 4, PASS_WITH_LIMITATION 8, EXTERNAL_ACTION_REQUIRED 4.
- Product boundary audit: **PASS**; no second cargo-release path and no weapon/effector/targeting/engagement interface.

## Release-blocking external actions before any flight claim

1. Execute the 13 HIL, Iron Bird, and flight-test procedures with real bench/hardware, an authorised operator, and an industry partner; mark results only after execution.
2. Close target/qualified coverage, target compiler/RTOS-IMA timing and hardware-watchdog gaps, and the full P3-P7-to-C loop gap (`DO178C-COV-02` remains not executed).
3. Implement and independently assess target crypto/TEE, key management, secure boot/update, signed SBOM/artifacts, and penetration testing (TH-08/TH-09/TH-13).
4. Obtain all regulatory/airspace/BVLOS/spectrum/EMC/registration/permit/insurance/drop-zone/privacy approvals and complete operator training/competence requirements.
5. Validate aerodynamic/propulsion coupling, actuator dynamics/rate limits, sensor thermal/bias behaviour, human factors, and physical cargo safe/arm/release/latch hardware; SAF-022 is tagged by NOT_EXECUTED IB-04/FT-03 and requires execution.

## Boundary statement

The product baseline remains unarmed civil/industrial. The only release path is the single FCC-local fail-closed ADR-0002 civil relief cargo-release gate in P3. External MAVLink/ROS 2/telemetry bridges carry status/health/navigation/drop-zone/civil-cargo-monitor information only and no cargo-release command. No weapon, effector, SMS target-data, LAR/fire-envelope, targeting, or firing/activation interface exists.

## Evidence

See `p10_results.md`, `p10_safety_case.md`, `p10_release_checklist.md`, equipment CSV/JSON files, four plots, and `p10_release_manifest.json` in `12-results-and-evidence/p10/`.
