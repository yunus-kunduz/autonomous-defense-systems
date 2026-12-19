# P12 External-Validation Readiness Evidence (Planning Baseline)

- **Generated (UTC):** 2026-12-19T00:38:28Z
- **Status:** `EXTERNAL_VALIDATION_READINESS_PACKAGE_COMPLETE_EXECUTION_BLOCKED`
- **Flags:** `operational_release_authorized=false`, `certification_claimed=false`, `airworthiness_claimed=false`, `external_validation_executed=false`
- **Scope:** HIL/Iron Bird/flight campaign dossier, target toolchain/coverage/SIL plan, security remediation roadmap and regulatory/partner action tracker for the 13 P9 NOT_EXECUTED cards and the P10/P11 external gaps.

## Checks

| Check | Result |
| :--- | :--- |
| campaign_dossier_complete | True |
| toolchain_plan_complete | True |
| security_roadmap_complete | True |
| external_action_tracker_complete | True |
| readiness_gates_complete | True |
| readiness_evaluation_passed | True |
| consumed_baselines_consistent | True |
| boundary_audit_passed | True |
| no_operational_or_certification_claim | True |
| all_passed | True |

## Campaign Dossier (13 NOT_EXECUTED Cards)

- Campaigns planned: **13** (HIL **4**, IRON_BIRD **5**, FLIGHT **4**); executed: **0**; execution claim count: **0**.
- Every campaign is `PLANNED_NOT_EXECUTED` / `EXECUTION_BLOCKED_EXTERNAL`; P9 cards remain 32 EXECUTED / 13 NOT_EXECUTED.

| Campaign | Test ID | Level | Facility / article | Approvals |
| :--- | :--- | :--- | :--- | :--- |
| P12-HIL-01 | HIL-01 | HIL | Authorised flight-computer HIL bench with harness profile and current-limited supply. | Bench safety review, facility access and authorised test-conductor sign-off. |
| P12-HIL-02 | HIL-02 | HIL | HIL bench with actuator load simulator, emergency stop and guarded test area. | Bench safety review, actuator load-rig inspection and test-readiness review. |
| P12-HIL-03 | HIL-03 | HIL | HIL bench with injectable heartbeat/watchdog signals and UTC event-log capture. | Bench safety review and reset-authority procedure approval. |
| P12-HIL-04 | HIL-04 | HIL | HIL bench with operator interface, test-only key service and safe actuator load. | Bench safety review, test-key handling procedure and operator-role authorisation. |
| P12-IB-01 | IB-01 | IRON_BIRD | Iron Bird article, current-limited supply, harness rig and EMC pre-compliance setup. | Iron Bird test-readiness review, facility access and EMC lab safety approval. |
| P12-IB-02 | IB-02 | IRON_BIRD | Iron Bird actuator load rig with mechanical limits and independent emergency stop. | Iron Bird test-readiness review, rig inspection and safety-observer sign-off. |
| P12-IB-03 | IB-03 | IRON_BIRD | Iron Bird integration rig with injectable link loss and termination chain. | Iron Bird test-readiness review, termination-chain dry run and RF test approval. |
| P12-IB-04 | IB-04 | IRON_BIRD | Iron Bird cargo-release test rig with physical safe/arm interlock and exclusion zone. | Iron Bird test-readiness review, drop-zone/site permission and ground-crew safety plan. |
| P12-IB-05 | IB-05 | IRON_BIRD | Iron Bird article and EMC immunity facility with approved test plan. | EMC facility approval, Iron Bird test-readiness review and spectrum test plan. |
| P12-FT-01 | FT-01 | FLIGHT | Authorised flight-test range with segregated airspace and emergency-response plan. | Airspace/SORA approval, registration/permit, insurance, range approval and operator qualification. |
| P12-FT-02 | FT-02 | FLIGHT | Authorised BVLOS test range with representative route, geofence and intruder assets. | Airspace/SORA approval, BVLOS authorisation, insurance, range approval and operator qualification. |
| P12-FT-03 | FT-03 | FLIGHT | Authorised drop zone with ground-crew exclusion area, NOTAM/overflight and emergency plan. | Airspace/SORA, drop-zone permission, cargo/drop permission, insurance, privacy review and operator qualification. |
| P12-FT-04 | FT-04 | FLIGHT | Authorised test range with injectable link loss and reserve-landing area. | Airspace/SORA approval, insurance, range approval, recovery-area permission and operator qualification. |

## Target Toolchain and Verification Plan

- Items: **7**, all planned/not executed; linked DO-178C objectives exist in the matrix: **True**.

| Item | Area | Current state | Target requirement | Status |
| :--- | :--- | :--- | :--- | :--- |
| TC-01 | Target compiler/BSP and tool qualification | Host GCC 13.3.0 reference build only; no target cross-compiler, BSP, linker script, target ABI or compiler-qualification package. | Select and qualify the target cross-compiler/BSP/linker for the FCC hardware; record compiler/linker versions, options, target ABI and tool-qualification evidence (or a documented waiver) under DO-178C-aligned planning. | PLANNED_EXTERNAL_NOT_EXECUTED |
| TC-02 | Target RTOS/IMA and ARINC 653 partition schedule | ARINC 653 project-profile XML and host C scheduler mirror the 100 ms major frame, 6 partitions and 30 windows; no certified RTOS/IMA target execution. | Map the project-profile schedule to the selected certified ARINC 653 RTOS/IMA, verify partition windows/budgets, sampling/queuing ports, deadline and budget monitoring on target, and record configuration/version/hash. | PLANNED_EXTERNAL_NOT_EXECUTED |
| TC-03 | Target structural coverage and MC/DC | Host gcov reference coverage is 97.60% lines / 91.16% branches taken; it is not DO-178C-qualified coverage, not MC/DC and not target coverage. | Execute target statement/branch coverage and the DAL-appropriate MC/DC objective with a qualified coverage tool, document exclusions/deactivated code and retain source-to-object-to-test traceability. | PLANNED_EXTERNAL_NOT_EXECUTED |
| TC-04 | Target timing, memory, stack, ABI and hardware watchdog | Host scheduler/watchdog tests and a simulated HAL exist; no target WCET, memory, stack, ABI or hardware-watchdog evidence. | Measure worst-case execution time, stack high-water marks, memory footprint, interrupt latency, target ABI compliance and hardware-watchdog timeout/recovery under representative load. | PLANNED_EXTERNAL_NOT_EXECUTED |
| TC-05 | Full P3-P7-to-C closed-loop SIL | P11 provides host component SIL feasibility only (P3 trim and sampled P6 commands into P8 fcc_system_step; 7 scenarios/137 frames, zero mismatch). | Integrate the P3 plant, P4 sensors/health, P5 estimation, P6 GNC/FMS, P7 autonomy/failsafe and P8 FCC C code in a deterministic host/target SIL loop with fault, wind, GNSS-loss, DAA, transition, landing and release-gate scenarios. | PLANNED_EXTERNAL_NOT_EXECUTED |
| TC-06 | Native MATLAB/Simulink and ROS 2 runtime | MATLAB-compatible .m scripts run in GNU Octave 8.4.0; ROS 2 .msg/bridge skeletons are tested without a ROS 2 runtime; native MATLAB/Simulink and ROS 2/colcon are absent. | Execute the model-based and ROS 2 artefacts in their native toolchains, record tool/licence versions, model/build hashes and results, and resolve or waive model-based verification gaps. | PLANNED_EXTERNAL_NOT_EXECUTED |
| TC-07 | DO-178C lifecycle, DAL/IDAL and independent review | The project maintains a DO-178C-aligned evidence mapping and internal safety case; DAL/IDAL assignment, certification liaison and independent review are external. | Agree the DAL/IDAL with the certification authority/partner, baselining the lifecycle data, independence, review and configuration-management objectives for the intended operation. | PLANNED_EXTERNAL_NOT_EXECUTED |

## Security Remediation Roadmap

- Actions: **7**; covered threats: `TH-01`, `TH-02`, `TH-03`, `TH-04`, `TH-05`, `TH-06`, `TH-08`, `TH-09`, `TH-10`, `TH-11`, `TH-12`, `TH-13`, `TH-14`, `TH-15`.
- Residual HIGH/CRITICAL threats covered: **True**; all P10 external-validation threats covered: **True**.

| Action | Threats | Area | Priority | Required action |
| :--- | :--- | :--- | :--- | :--- |
| SEC-01 | TH-08 | Secure boot and secure update | P0 | Implement target secure boot, signed update images, anti-rollback, recovery/fallback and boot/update audit logging on the FCC hardware. |
| SEC-02 | TH-09 | Key management, HSM/TEE and provisioning | P0 | Define and implement production key hierarchy, provisioning, rotation, revocation, recovery and HSM/TEE-backed key storage with separation of duties. |
| SEC-03 | TH-13 | Signed supply chain and SBOM provenance | P1 | Sign builds and SBOMs, pin and verify dependency/toolchain provenance, generate an auditable release manifest and define vulnerability-response handling. |
| SEC-04 | TH-03; TH-10; TH-11; TH-12; TH-13; TH-15 | Independent penetration test | P1 | Commission an independent penetration test covering GCS/FCC command paths, update/secure boot, datalink/RF, GNSS/drop-zone spoofing, telemetry/logging, bridge parsing and supply-chain attack surface. |
| SEC-05 | TH-01; TH-02; TH-03; TH-04; TH-06 | Target replay/RF-link security validation | P1 | Validate target authentication timing, replay windows, nonce handling, RF-link replay/jamming behaviour and key rotation under representative conditions. |
| SEC-06 | TH-08; TH-09; TH-15 | Security operations and incident response | P2 | Define security operations, monitoring, incident response, key-compromise and update-revocation procedures, and exercise them before field operations. |
| SEC-07 | TH-05; TH-14 | Binary, supplier and runtime boundary audit | P2 | Audit supplier binaries, target runtime images and procurement records for excluded weapon/effector/targeting interfaces and second cargo-release paths. |

## Regulatory, Partner and Programme Actions

- Total **14**: **8** P10 external regulatory actions (REG-06..REG-13) and **6** programme actions (EXT-01..EXT-06); completed: **0**.

| Action | Area | Owner | Linked campaigns | Linked risks |
| :--- | :--- | :--- | :--- | :--- |
| REG-06 | Airspace/SORA | Program / Regulatory Affairs | FT-01; FT-02; FT-03; FT-04 | RISK-012; RISK-025 |
| REG-07 | Spectrum/EMC | Hardware / Regulatory Affairs | IB-01; IB-05 | RISK-011; RISK-012 |
| REG-08 | Registration/airworthiness | Program / Regulatory Affairs | FT-01; FT-02; FT-03; FT-04 | RISK-012; RISK-025 |
| REG-09 | Drop-zone operations | Operations / Site Lead | IB-04; FT-03 | RISK-015; RISK-016; RISK-012 |
| REG-10 | Insurance/liability | Program / Legal | HIL-01; HIL-02; HIL-03; HIL-04; IB-01; IB-02; IB-03; IB-04; IB-05; FT-01; FT-02; FT-03; FT-04 | RISK-012; RISK-014 |
| REG-11 | Privacy/data | Operations / Legal | FT-02; FT-03 | RISK-016; RISK-018 |
| REG-12 | Cargo operations | Operations / Regulatory Affairs | IB-04; FT-03 | RISK-015; RISK-016; RISK-017 |
| REG-13 | Operator competence | Operations / Training | HIL-01; HIL-02; HIL-03; HIL-04; IB-01; IB-02; IB-03; IB-04; IB-05; FT-01; FT-02; FT-03; FT-04 | RISK-008; RISK-014; RISK-023 |
| EXT-01 | Independent safety review and DAL/IDAL | Safety / Program | IB-01; IB-02; IB-03; IB-04; IB-05; FT-01; FT-02; FT-03; FT-04 | RISK-026 |
| EXT-02 | Partner aerodynamic, actuator, sensor and human-factors data | Engineering / Partner | HIL-02; IB-02; FT-02 | RISK-001; RISK-003; RISK-004; RISK-008; RISK-022; RISK-023 |
| EXT-03 | Target toolchain and qualified coverage campaign | Embedded / V&V / Tooling | HIL-01; HIL-02; HIL-03; HIL-04 | RISK-021; RISK-024; RISK-025 |
| EXT-04 | HIL, Iron Bird and flight campaign execution | V&V / Operations | HIL-01; HIL-02; HIL-03; HIL-04; IB-01; IB-02; IB-03; IB-04; IB-05; FT-01; FT-02; FT-03; FT-04 | RISK-025 |
| EXT-05 | Target security validation and independent penetration test | Security / V&V | HIL-04; FT-01; FT-02; FT-03; FT-04 | RISK-027 |
| EXT-06 | Certification, conformity and authority engagement | Program / Regulatory Affairs | FT-01; FT-02; FT-03; FT-04 | RISK-026 |

## Readiness Gates

- Gates: **9**; status counts: `BLOCKED_EXTERNAL=1`, `PASS_REFERENCE=3`, `PLANNING_COMPLETE_EXECUTION_BLOCKED=5`.

| Gate | Gate | Status | Current | Blocking reason |
| :--- | :--- | :--- | :--- | :--- |
| P12-G1 | HIL/Iron Bird/flight campaign dossier | PLANNING_COMPLETE_EXECUTION_BLOCKED | 13/13 campaigns planned; 0 executed; approvals complete=True. | Hardware, bench, flight article, range, trained crew, insurance and regulatory approvals are external. |
| P12-G2 | Target toolchain, qualified coverage and full SIL | PLANNING_COMPLETE_EXECUTION_BLOCKED | 7/7 items planned; 0 executed. | Target hardware, qualified tools, certified RTOS/IMA and DAL/IDAL are not available locally. |
| P12-G3 | Security remediation and independent penetration test | PLANNING_COMPLETE_EXECUTION_BLOCKED | 7 security actions; residual HIGH/CRITICAL covered=True; external-validation threats covered=True; 0 implemented. | Target secure boot/update, HSM/TEE, key management, signed supply chain and independent test are external. |
| P12-G4 | Regulatory, partner and programme actions | PLANNING_COMPLETE_EXECUTION_BLOCKED | 14 actions (8 regulatory, 6 programme); 0 completed. | Authority, operator, partner, insurance, range and facility actions are external. |
| P12-G5 | Independent safety review and DAL/IDAL | PLANNING_COMPLETE_EXECUTION_BLOCKED | EXT-01 present=True; DAL/IDAL not assigned. | Independent reviewer, authority engagement and DAL/IDAL decision are external. |
| P12-G6 | Evidence, provenance and artifact index | PASS_REFERENCE | Evidence ready=True. |  |
| P12-G7 | Product and interface boundary | PASS_REFERENCE | Boundary passed=True. |  |
| P12-G8 | No false execution or certification claim | PASS_REFERENCE | Execution claim count=0. |  |
| P12-G9 | External execution readiness | BLOCKED_EXTERNAL | Blocked: no HIL/Iron Bird/flight/target/security/regulatory execution is available in this environment. | Requires hardware, facilities, trained personnel, approvals, insurance and industry/authority partners. |

## Boundary Audit

- Passed: **True**; P12 AST scan **11** files, **4019** identifiers, findings **0**.
- P10 snapshot passed: **True**; P11 snapshot passed: **True**; no second cargo-release path and no weapon/effector/targeting/engagement interface.

## Provenance and Limitations

- Source digest SHA-256: `62bab0278cf4f0e1619501f7337d1ae300c06451e50b8d099cbad4de61ea25ab`.
- Artifact index: **38** entries, SHA-256 `8bf7cb7371969213fab3ffea264ee993bc510d47c85e0a52363d579394481fd8`.
- Tools: Python 3.12.3.

- P12 is a local planning/evidence-readiness package only; no HIL, Iron Bird, flight, target-toolchain, impact-level, penetration-test, certification, airworthiness or operational release execution is claimed.
- All 13 P9 NOT_EXECUTED cards remain NOT_EXECUTED; P12 only adds campaign dossiers (facility, article, instrumentation, personnel, approvals, data, entry/exit/abort criteria) and execution stays blocked on external prerequisites.
- Toolchain/coverage, security and regulatory actions are planned external actions; P11 SBOM/update/SIL outputs remain host/reference only and are consumed read-only.
- Duration, cost, named personnel and named partner/authority assignments are not defined because no partner, facility, operator or certification authority is engaged.
- P12 adds no second cargo-release path and no weapon/effector/targeting/engagement interface; the single ADR-0002 civil cargo-release gate remains in P3.
