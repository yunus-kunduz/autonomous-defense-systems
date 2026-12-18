# P10 Reference Safety and Security Case

- **Generated (UTC):** 2026-12-18T07:29:31Z
- **Document status:** Engineering reference safety/security case; **not** a certification, airworthiness, or operational-release claim.
- **Product scope:** Unarmed civil/industrial hybrid fixed-wing/VTOL aircraft; single FCC-local ADR-0002 civil relief cargo-release gate; no weapon/effector/SMS/LAR/targeting/firing interface.
- **Release disposition:** Reference baseline complete with external gaps; 22 safety requirements, 7 safety goals, 22 FMEA modes, 2 fault trees, 15 threats.

## Top-level claim

Within the defined civil/industrial operating scope and the limits of host/reference evidence, the P0-P9 baseline implements fail-closed controls for the 22 P1 safety requirements, contains no excluded interface or second release path, and has completed a reference FMEA/FTA and STRIDE threat assessment. Residual hardware, target, security, regulatory, and operational gaps are explicitly escalated to external validation and are not accepted as flight-ready.

## Argument structure (GSN-style)

```text
TopClaim: Reference civil UAS baseline safety/security case (not certified)
  G1 Product scope / excluded-interface boundary preserved
  G2 Navigation, envelope, energy, transition, landing controls fail closed
  G3 Traffic and failsafe arbitration hazards controlled
  G4 Datalink, authority, takeover, and termination hazards controlled
  G5 Embedded timing, configuration, logging, power/EMC hazards controlled
  G6 Command/configuration/update security boundary fail-closed at host reference
  G7 Operator alerts and civil cargo release remain fail-closed
  -> Each goal is supported by requirement-linked P3-P9 reference evidence and
     explicit residual external validation obligations.
```

## Safety goals and evidence

### G1 - Product scope and excluded-interface boundary are preserved

- **Claim:** The product baseline defines and implements only unarmed civil/industrial interfaces; no weapon/effector/SMS/LAR/targeting/firing interface exists.
- **Strategy:** Argue by architecture/ICD inspection, executable-identifier scans, and phase-gate boundary audits.
- **Safety requirements:** SAF-001
- **Linked FMEA modes:** FM-22
- **Evidence:** 02-architecture/interfaces/ICD.md, 12-results-and-evidence/p8/p8_results.md, 12-results-and-evidence/p9/p9_boundary_scan.json
- **Residual gap / external action:** Repository checks only; supplier/binary/runtime procurement audits remain external.
- **Status:** Supported by reference evidence; external validation open.

### G2 - Flight safety controls contain navigation, envelope, energy, and transition hazards

- **Claim:** Sensor validity, envelope protection, geofence containment, energy reserve, transition corridor, and landing criteria provide fail-closed reference controls.
- **Strategy:** Argue by deterministic MIL/closed-loop scenarios, fault injection, Monte Carlo screening, and inspection of the fault-gate logic.
- **Safety requirements:** SAF-002, SAF-003, SAF-004, SAF-007, SAF-008, SAF-009
- **Linked FMEA modes:** FM-01, FM-02, FM-03, FM-04, FM-05, FM-06, FM-08, FM-09, FM-14
- **Evidence:** 12-results-and-evidence/p3/p3_results.md, 12-results-and-evidence/p4/p4_results.md, 12-results-and-evidence/p5/p5_results.md, 12-results-and-evidence/p6/p6_results.md, 12-results-and-evidence/p7/p7_results.md, 12-results-and-evidence/p9/p9_mil_results.csv, 12-results-and-evidence/p9/p9_monte_carlo_summary.csv
- **Residual gap / external action:** Reference models only; partner aero data, actuator dynamics/rate limits, HIL/Iron Bird, and field weather/pad validation remain open.
- **Status:** Supported by reference evidence; external validation open.

### G3 - Traffic and failsafe arbitration hazards are controlled

- **Claim:** DAA alerts/avoidance and lowest-risk failsafe actions operate within authority, energy, and geofence constraints without an effector interface.
- **Strategy:** Argue by P6/P7 scenario evidence, priority arbitration tests, and P9 MIL/Monte Carlo checks.
- **Safety requirements:** SAF-005, SAF-016
- **Linked FMEA modes:** FM-03, FM-05, FM-06, FM-07, FM-11, FM-14, FM-19
- **Evidence:** 12-results-and-evidence/p6/p6_results.md, 12-results-and-evidence/p7/p7_results.md, 12-results-and-evidence/p9/p9_mil_results.csv, 12-results-and-evidence/p9/p9_monte_carlo_summary.csv
- **Residual gap / external action:** Traffic, multi-fault, and airspace integration behaviour needs real sensors, HIL/Iron Bird, and airspace approval.
- **Status:** Supported by reference evidence; external validation open.

### G4 - Datalink, authority, takeover, and termination hazards are controlled

- **Claim:** Datalink loss, authority transfer, manual takeover, and termination follow deterministic, explicit, fail-closed rules with testable host reference evidence.
- **Strategy:** Argue by deterministic authority/failsafe scenarios, host termination-latch tests, and planned HIL/Iron Bird/flight card baseline.
- **Safety requirements:** SAF-006, SAF-010, SAF-012
- **Linked FMEA modes:** FM-10, FM-11, FM-12, FM-18
- **Evidence:** 12-results-and-evidence/p7/p7_results.md, 12-results-and-evidence/p8/p8_results.md, 12-results-and-evidence/p9/p9_mil_results.csv, 12-results-and-evidence/p9/p9_hil_iron_bird_procedures.md
- **Residual gap / external action:** External GCS/datalink, physical termination chain, and bench/HIL/Iron Bird cards remain NOT_EXECUTED.
- **Status:** Supported by reference evidence; external validation open.

### G5 - Embedded timing, configuration, logging, and power/EMC hazards are controlled

- **Claim:** Deterministic scheduling/watchdog gating, configuration validation, critical-preserving logs, and planning for power/EMC verification provide defined safe states.
- **Strategy:** Argue by host/reference C11 strict build, static analysis, C tests/scenarios, host coverage, provenance manifest, and Iron Bird procedure baseline.
- **Safety requirements:** SAF-011, SAF-013, SAF-014, SAF-015
- **Linked FMEA modes:** FM-13, FM-15, FM-16, FM-17
- **Evidence:** 12-results-and-evidence/p8/p8_results.md, 12-results-and-evidence/p9/p9_results.md, 12-results-and-evidence/p9/p9_hil_iron_bird_procedures.md
- **Residual gap / external action:** Target RTOS/IMA timing/hardware watchdog, formal CM/nonvolatile media, and Iron Bird power/EMC evidence are absent; SAF-015 is procedure-only.
- **Status:** Supported by reference evidence; external validation open.

### G6 - Command, configuration, and update security boundary is fail-closed

- **Claim:** Host/reference authentication rejects missing, stale, replayed, wrong-role, or tampered commands and records security events; external bridges are status-only.
- **Strategy:** Argue by NIST/RFC crypto vectors, command-auth scenarios, P9 host SIL and AST boundary audit, plus P10 threat-model assessment.
- **Safety requirements:** SAF-018
- **Linked FMEA modes:** FM-10, FM-18
- **Evidence:** 12-results-and-evidence/p8/p8_results.md, 12-results-and-evidence/p9/p9_results.md, 12-results-and-evidence/p9/p9_boundary_scan.json
- **Residual gap / external action:** Target crypto/TEE, key management, secure boot/update, signed supply chain, and independent penetration testing remain open external actions.
- **Status:** Supported by reference evidence; external validation open.

### G7 - Operator alerts and civil relief cargo release remain fail-closed

- **Claim:** Critical alerts are preserved, and civil relief cargo release is possible only through the single FCC-local ADR-0002 gate over a verified friendly drop zone with authenticated HITL approval, interlocks, physical safe/arm, and release latch.
- **Strategy:** Argue by P3 release-gate matrix, P4 mandatory-cue/payload tests, P7 HMI/authority tests, P9 procedure baseline, and P10 product boundary audit.
- **Safety requirements:** SAF-017, SAF-019, SAF-020, SAF-021, SAF-022
- **Linked FMEA modes:** FM-19, FM-20, FM-21
- **Evidence:** 12-results-and-evidence/p3/p3_release_gate_matrix.csv, 12-results-and-evidence/p3/p3_results.md, 12-results-and-evidence/p4/p4_results.md, 12-results-and-evidence/p7/p7_results.md, 12-results-and-evidence/p9/p9_hil_iron_bird_procedures.md
- **Residual gap / external action:** HITL/HIL/Iron Bird/field release and latch verification, human-factors trials, and physical cargo-release hardware validation remain external/open (SAF-022 is tagged by NOT_EXECUTED IB-04/FT-03).
- **Status:** Supported by reference evidence; external validation open.

## Validation summary

- Safety requirement coverage: **22/22** traced to SYS/SWR/evidence; reference-evidenced **21/22 (95.45%)**; procedure-only **1** (SAF-015 Iron Bird).
- P9 explicit test-card coverage of SAF ids: **22/22 (100.00%)**; gap: none (SAF-022 is tagged by IB-04/FT-03, both NOT_EXECUTED; physical release/latch/logging validation remains external).
- FMEA: initial total RPN **3546**, residual total RPN **1580** (**55.44%** reduction); residual high/critical modes: FM-12, FM-17 (both external-validation-required).
- FTA `TOP-LOC`: exact illustrative top-event probability **9.800e-05/h** (97.996 per million hours), 11 minimal cut sets, minimum order 1.
- FTA `TOP-UNINTENDED-RELEASE`: exact illustrative top-event probability **6.800e-11/h** (0.000 per million hours), 4 minimal cut sets, minimum order 2.
- Threat model: initial mean score **15.40**, residual mean **9.13** (**40.69%** reduction); residual high/critical: TH-03, TH-08, TH-09, TH-10, TH-13; all tracked for external validation.
- Product boundary audit: **PASS**; no second cargo-release path or excluded interface detected.

## Residual-risk disposition

- **Accepted for reference baseline only:** host/reference simulation, test, static, and boundary evidence may be used for engineering review and future test planning.
- **Escalated / not accepted for flight:** HIL/Iron Bird/flight execution (13 cards NOT_EXECUTED), target RTOS/IMA and qualified coverage, target crypto/TEE/secure boot/update/key management/penetration test, signed supply chain, partner aero/actuator/sensor/EMC validation, human-factors trials, and all regulatory/airspace/spectrum/insurance/drop-zone approvals.
- **No certification or operational release:** The P10 release package is a reference baseline. An authorised operator, industry partner, hardware, approvals, and accepted safety case are required before flight.
