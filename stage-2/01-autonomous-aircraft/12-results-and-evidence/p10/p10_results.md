# P10 Safety, Security, and Release Baseline Results

- **Generated (UTC):** 2026-12-19T10:32:37Z
- **Scope:** Unarmed civil/industrial hybrid VTOL reference baseline; engineering safety/security assessment and release package. **Not certification, airworthiness, HIL/Iron Bird/flight execution, or operational release.**
- **Release disposition:** `REFERENCE_BASELINE_COMPLETE_WITH_EXTERNAL_GAPS`
- **Checks:** `all_passed=true`; failing checks: none
- **Tool versions:** Python 3.12.3, Matplotlib 3.11.2
- **P10 source/input digest (SHA-256):** `8b55d441a0bdf4ec98d753a762e492886ea1a90dde867809b9da7a36ace79531`
- **Artifact index:** 109 entries, SHA-256 `b5daec2bc716404b8c0b473f4e9542bf5625729b7f4abf67a9e5981f9f7a1e1b`

## 1. Safety requirements validation

All 22 P1 safety requirements were validated against the P1 traceability matrix, P2-P9 evidence files, and P9 test cards. `REFERENCE_EVIDENCE` means host/reference simulation, test, inspection, or procedural baseline evidence exists; `PROCEDURE_ONLY` means only a planned bench/test procedure exists. Every requirement carries an external validation note.

| SAF | Parent SYS | Evidence status | P9 cards | External validation note |
| :--- | :--- | :--- | :--- | :--- |
| SAF-001 | SYS-PLT-004 | REFERENCE_EVIDENCE | 1 | P2/P8/P9/P10 boundary checks cover repository artefacts; supplier, binary, runtime, and procurement audits remain external. |
| SAF-002 | SYS-PLT-005 (+3) | REFERENCE_EVIDENCE | 2 | Reference sensor/fault models and reduced-order Monte Carlo only; thermal, vibration, and slow-bias hardware validation pending. |
| SAF-003 | SYS-FMS-003 (+2) | REFERENCE_EVIDENCE | 5 | Reference closed-loop evidence with simplified actuator dynamics/rate limits; HIL and partner aerodynamic validation pending. |
| SAF-004 | SYS-FMS-007 (+1) | REFERENCE_EVIDENCE | 4 | Simulation/Monte Carlo evidence only; live airspace boundary data and hardware geofence behaviour require field validation. |
| SAF-005 | SYS-NAV-004 (+3) | REFERENCE_EVIDENCE | 4 | Deterministic traffic scripts and scripted HMI; real ADS-B/Remote ID latency, airspace integration, and human factors remain external. |
| SAF-006 | SYS-AUT-003 (+1) | REFERENCE_EVIDENCE | 5 | Deterministic link-health model only; RF link budget, jamming, and external GCS/datalink integration tests pending. |
| SAF-007 | SYS-FMS-004 (+1) | REFERENCE_EVIDENCE | 4 | Propulsion efficiency, turbulence, and real wind/density data validation pending. |
| SAF-008 | SYS-PLT-001 (+2) | REFERENCE_EVIDENCE | 2 | Reference 6-DOF/aero model and simulation only; partner aero/propulsion and HIL transition testing pending. |
| SAF-009 | SYS-GNC-003 (+2) | REFERENCE_EVIDENCE | 6 | Pad sensor/lighting/obstacle field validation and HIL landing tests pending. |
| SAF-010 | SYS-GNC-006 (+4) | REFERENCE_EVIDENCE | 4 | Deterministic state-machine and host tests; human-in-the-loop and avionics control-panel validation pending. |
| SAF-011 | SYS-GNC-001 (+1) | REFERENCE_EVIDENCE | 5 | Host/reference C11 with simulated HAL; target RTOS/IMA timing, hardware watchdog, and HIL fault injection pending. |
| SAF-012 | SYS-GNC-006 (+1) | REFERENCE_EVIDENCE | 7 | Host termination latch/reset tests complete; physical chain, bench/HIL/Iron Bird, and test-card rehearsal are NOT_EXECUTED. |
| SAF-013 | SYS-PLT-003 (+1) | REFERENCE_EVIDENCE | 2 | 20-key host schema/range/hash validation complete; formal configuration management and target calibration verification pending. |
| SAF-014 | SYS-HMI-003 (+1) | REFERENCE_EVIDENCE | 3 | Host log-priority/overflow tests and provenance manifests complete; tamper-evident nonvolatile storage and UTC source hardware validation pending. |
| SAF-015 | SYS-OPS-005 | PROCEDURE_ONLY | 4 | Iron Bird procedures IB-01..IB-05 are drafted and NOT_EXECUTED; no bench/EMC evidence exists. Escalated as release-blocking external action. |
| SAF-016 | SYS-PLT-005 (+4) | REFERENCE_EVIDENCE | 2 | Deterministic single/dual-trigger scenarios and read-only P6 adapter; complex multi-fault hardware behaviour still requires HIL/Iron Bird validation. |
| SAF-017 | SYS-AUT-005 (+1) | REFERENCE_EVIDENCE | 1 | Scripted HMI benchmark only; representative operator workload, display latency, and human-factors trial pending. |
| SAF-018 | SYS-OPS-004 | REFERENCE_EVIDENCE | 4 | Host SHA-256/HMAC/role/nonce/replay/auth tests only; target crypto/TEE, key management, secure boot/update, and independent penetration test pending. |
| SAF-019 | SYS-PLT-004 (+2) | REFERENCE_EVIDENCE | 2 | Reference gate matrix/sensor/authority tests complete; IB-04 and FT-03 HIL/flight release-gate execution is NOT_EXECUTED. |
| SAF-020 | SYS-PLT-004 (+2) | REFERENCE_EVIDENCE | 1 | P3 30-case matrix and P4 mandatory-cue tests show fail-closed reference behaviour; HIL/flight execution and spoof-field validation pending. |
| SAF-021 | SYS-PLT-006 (+1) | REFERENCE_EVIDENCE | 2 | Reference release-gate states and planned IB-04/FT-03 procedures only; physical safe/arm hardware inspection/test is NOT_EXECUTED. |
| SAF-022 | SYS-PLT-009 | REFERENCE_EVIDENCE | 2 | P3 mass-step and second-release inhibit reference cases exist and P9 cards IB-04/FT-03 tag SAF-022 (both NOT_EXECUTED); hardware latch/logging validation remains external. |

- Traceability coverage: **22/22 = 100.00%**; evidence paths checked: **13** (all exist); safety goals: **7/7** supported; goal requirement union: **22/22**.
- Reference-evidenced: **21/22 (95.45%)**; procedure-only: **1** (SAF-015).
- P9 explicit card coverage: **22/22 (100.00%)**; gap **none**.

### Worked check: coverage arithmetic

`reference coverage = 21 / 22 = 0.954545... = 95.45%`; `P9 explicit card coverage = 22 / 22 = 100.00%`; `procedure-only share = 1 / 22 = 4.55%`.

## 2. FMEA (22 failure modes)

RPN formula: `RPN = Severity x Occurrence x Detection` (each 1-10). Bands: LOW <= 60, MEDIUM <= 120, HIGH <= 200, CRITICAL > 200. Residual ratings assume the named host/reference controls are implemented; they are engineering allocations, not field failure-rate estimates.

| ID | Subsystem | Initial RPN | Residual RPN | Residual band | SAF | Residual note |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| FM-01 | Navigation | 9x6x4 = 216 | 9x3x3 = 81 | MEDIUM | SAF-002, SAF-004 | Host/reference gating evidence only; RF/GNSS hardware validation pending. |
| FM-02 | Sensors | 8x5x5 = 200 | 8x3x3 = 72 | MEDIUM | SAF-002, SAF-003 | Slow IMU bias/thermal behaviour (RISK-019/RISK-020) needs bench validation. |
| FM-03 | GNC | 9x4x4 = 144 | 9x3x3 = 81 | MEDIUM | SAF-003, SAF-008, SAF-016 | Simplified actuator dynamics and rate limits (RISK-022) remain. |
| FM-04 | GNC | 9x4x4 = 144 | 9x3x3 = 81 | MEDIUM | SAF-008 | Partner aerodynamic/propulsion validation and HIL transition test pending. |
| FM-05 | FMS | 8x5x4 = 160 | 8x3x3 = 72 | MEDIUM | SAF-007, SAF-016 | Turbulence/weather and propulsion efficiency validation pending. |
| FM-06 | FMS | 8x4x4 = 128 | 8x2x2 = 32 | LOW | SAF-004, SAF-016 | Airspace data integrity and real-time geofence validation pending. |
| FM-07 | DAA | 10x4x5 = 200 | 10x3x4 = 120 | MEDIUM | SAF-005 | Real traffic/ADS-B/Remote ID latency and airspace integration pending. |
| FM-08 | Landing | 9x4x4 = 144 | 9x3x3 = 81 | MEDIUM | SAF-009 | Pad sensor/lighting/obstacle field validation pending. |
| FM-09 | Actuation | 10x5x4 = 200 | 10x4x3 = 120 | MEDIUM | SAF-003, SAF-008, SAF-009 | HIL/Iron Bird actuator load, rate and jam tests are NOT_EXECUTED. |
| FM-10 | Datalink | 8x5x5 = 200 | 8x3x3 = 72 | MEDIUM | SAF-006, SAF-018 | External datalink/GCS integration and jamming/penetration test pending. |
| FM-11 | Autonomy | 8x4x4 = 128 | 8x2x2 = 32 | LOW | SAF-010, SAF-016 | Human-in-the-loop trial and avionics display latency measurement pending. |
| FM-12 | Test safety | 10x4x5 = 200 | 10x4x4 = 160 | HIGH | SAF-012, SAF-010 | Physical termination chain and test-card rehearsal are NOT_EXECUTED. |
| FM-13 | Embedded software | 9x4x5 = 180 | 9x3x3 = 81 | MEDIUM | SAF-011 | Target RTOS/IMA timing, hardware watchdog and HIL validation pending. |
| FM-14 | Failsafe | 9x4x4 = 144 | 9x3x3 = 81 | MEDIUM | SAF-016, SAF-004, SAF-007 | Complex multi-fault hardware behaviour needs HIL/Iron Bird validation. |
| FM-15 | Configuration | 8x4x3 = 96 | 8x2x2 = 32 | LOW | SAF-013 | Formal configuration management and calibration verification pending. |
| FM-16 | Logging | 6x4x4 = 96 | 6x2x2 = 24 | LOW | SAF-014 | Tamper-evident storage and target nonvolatile media validation pending. |
| FM-17 | Power/EMC | 9x5x5 = 225 | 9x4x4 = 144 | HIGH | SAF-015, SAF-011 | Iron Bird/EMC bench evidence is NOT_EXECUTED; residual risk escalated. |
| FM-18 | Security | 9x5x5 = 225 | 9x2x2 = 36 | LOW | SAF-018, SAF-010 | Target crypto/TEE, key management, secure update and pen test pending. |
| FM-19 | HMI | 8x4x4 = 128 | 8x3x3 = 72 | MEDIUM | SAF-017, SAF-005 | Human-factors trial with representative operators/displays pending. |
| FM-20 | Civil cargo release | 10x4x5 = 200 | 10x2x3 = 60 | LOW | SAF-019, SAF-020 | IB-04/FT-03 field/HIL release evidence is NOT_EXECUTED. |
| FM-21 | Civil cargo release | 9x3x4 = 108 | 9x2x2 = 36 | LOW | SAF-021, SAF-022 | P9 cards IB-04/FT-03 tag SAF-022 but are NOT_EXECUTED; hardware release/latch test pending. |
| FM-22 | Scope boundary | 10x2x4 = 80 | 10x1x1 = 10 | LOW | SAF-001 | Boundary checks are part of every phase gate; runtime/binary audit remains future. |

- Initial total RPN **3546**, mean **161.18**; residual total RPN **1580**, mean **71.82**; overall reduction **55.44%**.
- Initial bands: LOW 0, MEDIUM 4, HIGH 15, CRITICAL 3; residual bands: LOW 8, MEDIUM 12, HIGH 2, CRITICAL 0.
- Worst initial mode: FM-17 (RPN 225); worst residual mode: FM-12 (RPN 160).
- Residual high/critical modes: **FM-12, FM-17**; all externally tracked: **True**.

**Worked examples:** `FM-17 = 9 x 5 x 5 = 225` initial and `9 x 4 x 4 = 144` residual (`44.44%` reduction, Power/EMC Iron Bird evidence absent); `FM-12 = 10 x 4 x 5 = 200` initial and `10 x 4 x 4 = 160` residual (`20.00%` reduction); `FM-20 = 10 x 4 x 5 = 200` initial and `10 x 2 x 3 = 60` residual (`70.00%` reduction).

![P10 FMEA RPN](p10_fmea_rpn.png)

## 3. Fault-tree analysis

Two fault trees were solved by exact Boolean enumeration over all basic-event assignments (`2^n` states), with minimal cut sets obtained from the truth table and Birnbaum importance computed as `P(top | event) - P(top | not event)`. Basic-event probabilities are illustrative per-flight-hour allocations, not field data.

### 3.1 Tree definitions

- `TOP-LOC` (loss of control / unsafe trajectory): OR of navigation (`G-NAV`), guidance (`G-GUIDANCE`), actuation (`G-ACTUATION`), and external/human (`G-EXTERNAL`) branches; AND pairs represent optimistic-energy + failed-RTB, IMA-timing + failed-HSS, and HMI-overload + crew-action sequences.
- `TOP-UNINTENDED-RELEASE` (unintended civil cargo release): defense-in-depth OR of three-barrier logical release failure, physical safe/arm + driver stuck, second-release latch + approval + interlock, and external-bridge injection + FCC-gate bypass.

### 3.2 `TOP-LOC` results

- Basic events **14**, gates **8**, minimal cut sets **11**, minimum order **1**.
- Exact top-event probability **9.799631e-05/h** (**97.9963 per million flight hours**).
- Sum of minimal cut-set products: 9.800042e-05/h; ratio to exact top probability: 1.00004201.

| Minimal cut set | Order | P (per hour) | Approx. share of top |
| :--- | :--- | :--- | :--- |
| BE-ACT-JAM | 1 | 1.200e-05 | 12.2454% |
| BE-ENV-ENVELOPE | 1 | 8.000e-06 | 8.1636% |
| BE-FAILSAFE-RECOVERY | 1 | 7.000e-06 | 7.1431% |
| BE-GNC-TRANSITION | 1 | 1.000e-05 | 10.2045% |
| BE-MAN-TAKEOVER | 1 | 8.000e-06 | 8.1636% |
| BE-NAV-GNSS | 1 | 2.000e-05 | 20.4089% |
| BE-NAV-SENSOR | 1 | 1.500e-05 | 15.3067% |
| BE-POWER-EMC | 1 | 1.800e-05 | 18.3680% |
| BE-CREW-ACTION + BE-HMI-OVERLOAD | 2 | 1.350e-10 | 0.0001% |
| BE-ENERGY-MODEL + BE-FAILSAFE-RTB | 2 | 2.400e-10 | 0.0002% |
| BE-HSS-WATCHDOG + BE-IMA-TIMING | 2 | 4.800e-11 | 0.0000% |

Top Birnbaum-importance basic events:

| Basic event | P/h | Birnbaum | P(event active \| top) |
| :--- | :--- | :--- | :--- |
| BE-NAV-GNSS | 2.00e-05 | 0.9999 | 0.2041 |
| BE-POWER-EMC | 1.80e-05 | 0.9999 | 0.1837 |
| BE-NAV-SENSOR | 1.50e-05 | 0.9999 | 0.1531 |
| BE-ACT-JAM | 1.20e-05 | 0.9999 | 0.1225 |
| BE-GNC-TRANSITION | 1.00e-05 | 0.9999 | 0.1020 |

### 3.2 `TOP-UNINTENDED-RELEASE` results

- Basic events **8**, gates **5**, minimal cut sets **4**, minimum order **2**.
- Exact top-event probability **6.800420e-11/h** (**0.0001 per million flight hours**).
- Sum of minimal cut-set products: 6.800420e-11/h; ratio to exact top probability: 1.00000000.

| Minimal cut set | Order | P (per hour) | Approx. share of top |
| :--- | :--- | :--- | :--- |
| BE-BRIDGE-INJECT + BE-FCC-GATE-BYPASS | 2 | 2.000e-11 | 29.4099% |
| BE-DRIVER-STUCK + BE-SAFE-ARM-FAIL | 2 | 4.800e-11 | 70.5839% |
| BE-APPROVAL-BYPASS + BE-INTERLOCK-FAIL + BE-LATCH-FAIL | 3 | 1.200e-15 | 0.0018% |
| BE-APPROVAL-BYPASS + BE-INTERLOCK-FAIL + BE-ZONE-FALSE | 3 | 3.000e-15 | 0.0044% |

Top Birnbaum-importance basic events:

| Basic event | P/h | Birnbaum | P(event active \| top) |
| :--- | :--- | :--- | :--- |
| BE-DRIVER-STUCK | 6.00e-06 | 0.0000 | 0.7058 |
| BE-SAFE-ARM-FAIL | 8.00e-06 | 0.0000 | 0.7058 |
| BE-BRIDGE-INJECT | 4.00e-06 | 0.0000 | 0.2941 |
| BE-FCC-GATE-BYPASS | 5.00e-06 | 0.0000 | 0.2941 |
| BE-INTERLOCK-FAIL | 1.00e-05 | 0.0000 | 0.0001 |

**Worked calculation (release tree):** independent 2-event physical path `(safe/arm fail 8.0e-6) x (driver stuck 6.0e-6) = 4.8e-11/h`; external path `(bridge inject 4.0e-6) x (FCC gate bypass 5.0e-6) = 2.0e-11/h`; the two 3-event paths contribute `3.0e-15/h` and `1.2e-15/h`, giving exact union probability `6.8004e-11/h` (essentially additive because overlaps are ~1e-20). Every minimal cut set has order >= 2, i.e. no single barrier failure causes unintended release in this model.

![P10 fault-tree cut sets](p10_fta_cut_sets.png)

## 4. STRIDE threat model (15 threats)

Risk score: `score = Likelihood (1-5) x Impact (1-5)`; bands LOW <= 4, MEDIUM <= 9, HIGH <= 14, CRITICAL >= 15. Controls marked as host/reference are backed by P7/P8/P9 evidence; residual HIGH/CRITICAL threats are explicitly marked for external validation.

| ID | STRIDE | Threat | Initial LxI | Residual LxI | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| TH-01 | Spoofing | Replay a captured authenticated operator command to repeat a critical action. | 20 (CRITICAL) | 8 (MEDIUM) | EXTERNAL_VALIDATION_REQUIRED |
| TH-02 | Tampering | Modify command action, role, or parameters in transit. | 20 (CRITICAL) | 4 (LOW) | HOST_REFERENCE_CONTROL |
| TH-03 | Spoofing | Spoof GNSS/RTK or visual-marker evidence to induce false navigation or friendly-zone classification. | 20 (CRITICAL) | 12 (HIGH) | EXTERNAL_VALIDATION_REQUIRED |
| TH-04 | Spoofing | Present a stale map or wrong friendly marker identity as an approved site. | 15 (CRITICAL) | 8 (MEDIUM) | EXTERNAL_VALIDATION_REQUIRED |
| TH-05 | Elevation of Privilege | Inject an unauthorised civil cargo-release action through an external bridge or actuator frame field. | 15 (CRITICAL) | 5 (MEDIUM) | HOST_REFERENCE_CONTROL |
| TH-06 | Spoofing | Reuse a captured approval ID or force approval outside its countdown window. | 20 (CRITICAL) | 5 (MEDIUM) | EXTERNAL_VALIDATION_REQUIRED |
| TH-07 | Tampering | Alter configuration/calibration/version to bypass arming or envelope limits. | 12 (HIGH) | 4 (LOW) | HOST_REFERENCE_CONTROL |
| TH-08 | Tampering | Install unsigned or malicious firmware/update on the FCC. | 20 (CRITICAL) | 20 (CRITICAL) | EXTERNAL_VALIDATION_REQUIRED |
| TH-09 | Information Disclosure | Compromise keys or exploit weak key handling to forge authenticated commands. | 15 (CRITICAL) | 15 (CRITICAL) | EXTERNAL_VALIDATION_REQUIRED |
| TH-10 | Denial of Service | Jam, flood, or drop the datalink to force loss of supervision or unsafe state. | 16 (CRITICAL) | 12 (HIGH) | EXTERNAL_VALIDATION_REQUIRED |
| TH-11 | Spoofing | Spoof or tamper telemetry to mislead the operator during a critical decision. | 12 (HIGH) | 8 (MEDIUM) | EXTERNAL_VALIDATION_REQUIRED |
| TH-12 | Tampering | Malformed or unexpected bridge messages manipulate mission/status handling. | 12 (HIGH) | 8 (MEDIUM) | EXTERNAL_VALIDATION_REQUIRED |
| TH-13 | Tampering | Compromised dependency/toolchain produces a manipulated binary or evidence set. | 12 (HIGH) | 12 (HIGH) | EXTERNAL_VALIDATION_REQUIRED |
| TH-14 | Elevation of Privilege | Insider or physical-access misuse activates release/test mode without authority. | 10 (HIGH) | 8 (MEDIUM) | EXTERNAL_VALIDATION_REQUIRED |
| TH-15 | Repudiation | Tamper with or silently lose safety/security event evidence after an incident. | 12 (HIGH) | 8 (MEDIUM) | EXTERNAL_VALIDATION_REQUIRED |

- Initial bands: LOW 0, MEDIUM 0, HIGH 6, CRITICAL 9; residual: LOW 2, MEDIUM 8, HIGH 3, CRITICAL 2.
- Mean score **15.40 -> 9.13**; total score 231 -> 137 (**40.69%** reduction).
- Residual high/critical threats escalated: **TH-03, TH-08, TH-09, TH-10, TH-13**; all externally tracked: **True**; external-validation count: **12/15**.

**Worked examples:** `TH-08 = 4 x 5 = 20` initial and `4 x 5 = 20` residual (CRITICAL; no secure boot/update implemented); `TH-09 = 3 x 5 = 15` residual CRITICAL (key management/HSM/TEE absent); `TH-01 = 4 x 5 = 20` initial -> `2 x 4 = 8` residual MEDIUM (host replay/HMAC controls, target key/link validation pending).

![P10 security risk heatmap](p10_security_risk_heatmap.png)

## 5. Regulatory and operational readiness (not an approval)

| ID | Area | Item | Status | Owner | Limitation / action |
| :--- | :--- | :--- | :--- | :--- | :--- |
| REG-01 | Operational scope | CONOPS, civil-only mission scope, and excluded-interface boundary documented. | PROJECT_READY | Program / Systems | Engineering scope only; operator/authority acceptance is external. |
| REG-02 | Requirements/architecture | Requirements, traceability, architecture, ICD, and safety boundary baselined. | PROJECT_READY | Systems / Safety | Traceability baseline is not certification or authority approval. |
| REG-03 | Operations/authority | HITL/HOTL authority, approval countdown, takeover, and operator roles defined. | PROJECT_READY | Operations / Autonomy | Scripted HMI/authority benchmark only; operator training/qualification external. |
| REG-04 | Configuration/maintenance | Versioned configuration, calibration, mass/CG and evidence provenance baseline exists. | PROJECT_READY | Configuration / Embedded | Host reference configuration baseline; continuing airworthiness external. |
| REG-05 | Safety/security case | P10 reference safety/security case, FMEA/FTA, threat model, and release checklist exist. | PROJECT_READY | Safety / Security | Reference engineering assessment only; independent safety review, DAL/IDAL assignment, certification liaison, and authority acceptance are external. |
| REG-06 | Airspace/SORA | SORA/airspace risk assessment and BVLOS operating approval for target site/route. | EXTERNAL_ACTION_REQUIRED | Program / Regulatory Affairs | No SORA submission, airspace authorisation, or operating approval exists. |
| REG-07 | Spectrum/EMC | Datalink/command spectrum authorisation and environmental/EMC compliance. | EXTERNAL_ACTION_REQUIRED | Hardware / Regulatory Affairs | No spectrum licence, EMC test report, or Iron Bird execution exists. |
| REG-08 | Registration/airworthiness | Civil registration, Remote ID/equipage, and permit-to-fly or airworthiness route. | EXTERNAL_ACTION_REQUIRED | Program / Regulatory Affairs | No registration, permit, or airworthiness approval is claimed. |
| REG-09 | Drop-zone operations | Drop-zone site permission, ground-crew safety, NOTAM/overflight, and public notice. | EXTERNAL_ACTION_REQUIRED | Operations / Site Lead | No site permission, NOTAM, or field drop-zone trial exists. |
| REG-10 | Insurance/liability | Third-party liability insurance and authorised flight-test approval. | EXTERNAL_ACTION_REQUIRED | Program / Legal | No insurance cover, flight approval, or test authorisation exists. |
| REG-11 | Privacy/data | Camera/LiDAR privacy, data-retention, and civil mission data-governance rules. | EXTERNAL_ACTION_REQUIRED | Operations / Legal | Jurisdiction-specific privacy assessment and operator procedures not yet run. |
| REG-12 | Cargo operations | Civil relief cargo carriage/drop rules and environmental/noise constraints. | EXTERNAL_ACTION_REQUIRED | Operations / Regulatory Affairs | No cargo-drop permit, ground-handling procedure, or field operation exists. |
| REG-13 | Operator competence | Operator/maintainer training, competence, and emergency-response qualification. | EXTERNAL_ACTION_REQUIRED | Operations / Training | No qualified operator, training record, or emergency drill exists. |

- Project-ready inputs: **5/13** (**38.46%**); external actions: **8**; approval claimed: **False**.

## 6. ICD and test-card baseline

- ICD interface groups: **16** (`IF-SENS` ... `IF-LOG`, including the single `IF-CARGO` group); no new ICD interface was added by P10.
- P9 test cards: **45** total = **32** executed + **13** NOT_EXECUTED; by level: {'MIL': 28, 'SIL': 4, 'HIL': 4, 'IRON_BIRD': 5, 'FLIGHT': 4}.
- P9 requirement coverage: **50/50 = 100.00%**; SAF ids explicitly in P9 cards: **22/22 = 100.00%**; gap: **none**.
- Baseline bindings: `45` card records and `02-architecture/interfaces/ICD.md` are hashed in `p10_artifact_index.csv`; the P9 card revision adds SAF-022/SYS-PLT-009 tags to existing IB-04/FT-03 cards (both NOT_EXECUTED) and P10 adds no test-card or ICD modification, so the baseline remains reproducible through the release manifest.

## 7. Product boundary audit

- Result: **PASS**; no second cargo-release path and no weapon/effector/targeting/engagement interface introduced.
- Product Python AST scan: **71** files / **54098** identifiers across P3-P10 src/scripts, **0** forbidden findings.
- P10 package strict AST scan: **8** files / **4144** identifiers, **0** release-command/excluded-interface findings.
- P2 architecture validator passed: **True**; ICD has `IF-CARGO`: **True**; ICD has explicit no-weapon boundary statement: **True**.
- P8 boundary snapshot clean: **True**; P9 AST boundary scan clean: **True**.

## 8. Release checklist and package

- Overall status: **`REFERENCE_BASELINE_COMPLETE_WITH_EXTERNAL_GAPS`**; operational release authorized: `false`; certification/airworthiness claimed: `false`.
- Checklist dispositions: PASS **4**, PASS_WITH_LIMITATION **8**, EXTERNAL_ACTION_REQUIRED **4**.
- Artifact index: **109** rows (P0-P9 evidence, baseline documents, configuration), SHA-256 `b5daec2bc716404b8c0b473f4e9542bf5625729b7f4abf67a9e5981f9f7a1e1b`.
- Phase source digests: 03-flight-dynamics-and-aerodynamics=28d64117c818..., 04-environment-and-sensors=c387da153dca..., 05-estimation-and-sensor-fusion=0c9be65ce54b..., 06-guidance-navigation-control=a3bd78b4de41..., 07-mission-autonomy-and-failsafe=dab18befaa7b..., 08-embedded-software=1c781d8a39cf..., 09-verification-and-validation=16388377d93a..., 10-safety-and-security=04cb94a29e75....

| ID | Area | Status | Evidence | Limitation / open action |
| :--- | :--- | :--- | :--- | :--- |
| REL-01 | Requirements | PASS | 00-program-management/traceability/traceability_matrix.csv; 11-configuration-and-toolchain/scripts/validate_traceability.py | Traceability completeness is engineering evidence, not certification. |
| REL-02 | Reference evidence | PASS_WITH_LIMITATION | 12-results-and-evidence/p3..p8; 12-results-and-evidence/p9/p9_results.md | Python/Octave/host C11 reference evidence only; no hardware/HIL/flight. |
| REL-03 | Embedded software | PASS_WITH_LIMITATION | 12-results-and-evidence/p8/p8_results.md; 12-results-and-evidence/p8/p8_coverage.md | Host GCC 13.3.0/gcov reference only; target compiler/RTOS/timing/hardware watchdog, MC/DC/qualified coverage, and HIL absent. |
| REL-04 | Verification | PASS_WITH_LIMITATION | 12-results-and-evidence/p9/p9_results.md; 12-results-and-evidence/p9/p9_summary.json | Host/reference only; 13 HIL/Iron Bird/flight cards NOT_EXECUTED; Monte Carlo is reduced-order kinematic screening, not 6-DOF reliability demonstration. |
| REL-05 | Safety requirements | PASS_WITH_LIMITATION | 12-results-and-evidence/p10/p10_results.md; p10_safety_case.md | SAF-015 is procedure-only (Iron Bird NOT_EXECUTED); all 22 require external bench/field/target validation notes. |
| REL-06 | FMEA/FTA | PASS_WITH_LIMITATION | 12-results-and-evidence/p10/p10_fmea.csv; p10_fta_cut_sets.csv | Illustrative probabilities/RPNs are engineering allocations, not field reliability data; FTA independence and hardware failure rates need partner data. |
| REL-07 | Security | PASS_WITH_LIMITATION | 12-results-and-evidence/p10/p10_threat_model.csv | Host/reference controls only; target crypto/TEE, secure boot/update, key management, signed supply chain, and penetration test remain open. |
| REL-08 | Product boundary | PASS | 12-results-and-evidence/p10/p10_boundary_audit.json | Repository/doc/code audit only; runtime binary/supplier audit remains future. |
| REL-09 | ICD/test-card baseline | PASS_WITH_LIMITATION | 02-architecture/interfaces/ICD.md; 12-results-and-evidence/p9/p9_test_cards.csv; 12-results-and-evidence/p10/p10_artifact_index.csv | P9 card revision tags SAF-022 via IB-04/FT-03 (both NOT_EXECUTED; P3 reference evidence; hardware release/latch/logging test remains open); 13 planned cards are NOT_EXECUTED. |
| REL-10 | Risk management | PASS_WITH_LIMITATION | 00-program-management/risk-register/risk_register.md | Risks remain open/controlled pending partner bench, HIL, Iron Bird, flight, target tooling, secure update/crypto, and regulatory approvals. |
| REL-11 | Regulatory readiness | EXTERNAL_ACTION_REQUIRED | 12-results-and-evidence/p10/p10_regulatory_readiness.csv | No SORA/airspace/BVLOS, spectrum/EMC, registration/permit, insurance, drop-zone, privacy, cargo-drop, or operator-qualification approval is claimed. |
| REL-12 | Target/qualified tools | EXTERNAL_ACTION_REQUIRED | 02-architecture/standards/do178c/verification_evidence_matrix.csv | DO178C-COV-02 remains not executed; requires target embedded compiler/hardware, qualified coverage tooling, target timing/memory/ABI and HIL evidence. |
| REL-13 | HIL/Iron Bird/flight | EXTERNAL_ACTION_REQUIRED | 12-results-and-evidence/p9/p9_hil_iron_bird_procedures.md | All HIL, Iron Bird, and flight cards are NOT_EXECUTED. |
| REL-14 | Security validation | EXTERNAL_ACTION_REQUIRED | 12-results-and-evidence/p10/p10_threat_model.csv; 00-program-management/risk-register/risk_register.md | TH-08/TH-09 residual CRITICAL and TH-13 HIGH require external design, implementation, and independent assessment before field use. |
| REL-15 | Release package | PASS | 12-results-and-evidence/p10/p10_release_manifest.json; 12-results-and-evidence/p10/p10_artifact_index.csv; 12-results-and-evidence/p10/p10_provenance.json | Hashes bind the committed reference baseline; they do not assert certification. |
| REL-16 | Release claim boundary | PASS | 12-results-and-evidence/p10/p10_release_manifest.json; p10_release_notes.md | Operational flight requires authorised operator, approvals, hardware, safety case acceptance, insurance, and industry partner. |

### Detailed report links

- [p10_results.md](p10_results.md) - this report
- [p10_safety_case.md](p10_safety_case.md) - GSN-style argument and residual-risk disposition
- [p10_release_checklist.md](p10_release_checklist.md) - release-gate checklist table
- [p10_release_notes.md](p10_release_notes.md) - concise release notes and external actions
- [p10_safety_requirements.csv](p10_safety_requirements.csv), [p10_fmea.csv](p10_fmea.csv), [p10_fta_cut_sets.csv](p10_fta_cut_sets.csv), [p10_fta_importance.csv](p10_fta_importance.csv), [p10_threat_model.csv](p10_threat_model.csv), [p10_regulatory_readiness.csv](p10_regulatory_readiness.csv), [p10_release_checklist.csv](p10_release_checklist.csv), [p10_artifact_index.csv](p10_artifact_index.csv)
- [p10_boundary_audit.json](p10_boundary_audit.json), [p10_release_manifest.json](p10_release_manifest.json), [p10_provenance.json](p10_provenance.json)

## 9. Limitations and explicit non-claims

- FMEA RPNs, FTA basic-event probabilities, and risk reductions are engineering allocations for sensitivity/defense-in-depth reasoning, **not** measured field failure rates or quantitative reliability demonstrations.
- Safety/security evidence is host/reference only. No HIL, Iron Bird, flight, target RTOS/IMA, hardware watchdog, EMC, penetration test, or qualified DO-178C coverage evidence exists; 13 P9 cards remain NOT_EXECUTED.
- SAF-015 is procedure-only (Iron Bird NOT_EXECUTED). SAF-022 is explicitly tagged by P9 cards IB-04/FT-03 (both NOT_EXECUTED); P3 reference gate/mass-step evidence is recorded, while physical release/latch/logging hardware validation remains external.
- 12 of 15 threats require external validation; TH-08 (secure boot/update) and TH-09 (key management/HSM/TEE) have CRITICAL residual score, and TH-13 (supply chain) HIGH, escalated as RISK-026. No target control is claimed.
- 8 of 13 regulatory-readiness items require external action; no SORA, airspace, spectrum/EMC, registration, permit, insurance, drop-zone, privacy, cargo-drop, or operator-qualification approval is claimed.
- The release package is a **reference engineering baseline**; it does not authorize flight, certification, or operational use.

## 10. Reproduction

```bash
cd stage-2/01-autonomous-aircraft
.venv/bin/pip install --no-deps -e ./10-safety-and-security
make PYTHON=.venv/bin/python p10-check
.venv/bin/python -m pytest 10-safety-and-security/tests -q
make PYTHON=.venv/bin/python p10-evidence
```

![P10 readiness summary](p10_readiness_summary.png)
