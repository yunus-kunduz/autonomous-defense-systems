# FACE / IMA Component and Partition Design

- **Baseline:** P2 logical baseline, extended in P5 with machine-readable FACE UoP register, ARINC 653 project-profile schedule, MAVLink dialect, ROS 2 message/bridge skeleton, and DO-178C evidence matrix; extended in P6 with `UoP-FLIGHT-MGR` guidance/FMS/safety-override mapping and P6 verification evidence rows; extended in P7 with `UoP-AUTONOMY` mission/authority/failsafe/manual-safety/HMI supervision mapping and P7 verification evidence rows; extended in P8 with `UoP-CONFIG`, `UoP-IMA-SCHED`, `UoP-HSS`, `UoP-IO-ACT`, and `UoP-SECURITY` host/reference C11 implementation mappings and P8 verification evidence rows (register total 16 UoPs); P9 adds verification evidence/procedure rows without adding a new UoP or executable external interface.
- **Important:** This is a **FACE-aligned / ARINC 653-inspired project profile** for component boundaries, typed ports, partition scheduling, and platform services. It is not a FACE conformity claim, an ARINC 653 RTOS configuration, or a DO-178C certification claim; no certified toolchain is assumed or executed in this environment. The supplied executable prototypes are Python reference models, the generated MAVLink dialect, P8 host/reference C11 library `fcc_embedded`, the P9 host/reference verification harness, and Octave/MATLAB-compatible cross-check scripts.
- **Safety boundary:** No weapon, effector, SMS, LAR, targeting, or firing/activation interface or command path exists in this component design. The only release output is the dedicated civil relief cargo path with friendly drop-zone verification, HITL approval, and fail-closed interlocks (see [ADR-0001](../../00-program-management/decisions/ADR-0001-product-scope-and-safety-boundary.md) and [ADR-0002](../../00-program-management/decisions/ADR-0002-civil-relief-cargo-release.md)).

## 1. Mapping of concepts

| FACE / IMA / DO-178C concept | Project 01 use |
| :--- | :--- |
| FACE Unit of Portability (UoP) | Independently owned functional component with typed FACE-style ports (see table below) |
| FACE port / typed interface | Typed signal contract from the [ICD](../interfaces/ICD.md), including validity, range, unit, timeout, and direction |
| FACE transport-services layer (logical) | Validates types/units/staleness, routes signals, enforces authority/arming gates, records communication faults |
| ARINC 653 partition | Spatial/temporal isolation domain with a configured window, budget, period, and criticality class; project profile in [partition_schedule.xml](../standards/arinc653/partition_schedule.xml) |
| ARINC 653 major frame | 100 ms project profile repeating interval containing five 20 ms windows per partition and six partitions; Python timing simulator in P5 |
| APEX-style partition services (logical) | Periodic/event processing, health monitoring, sampling/queuing ports, and partition restart/error handling intent |
| DO-178C-aligned lifecycle | Requirements, design, implementation, verification, traceability, and evidence mapping; matrix in [verification_evidence_matrix.csv](../standards/do178c/verification_evidence_matrix.csv) |
| Platform services | OS/scheduler, watchdog/health monitor, I/O drivers, datalink/telemetry, crypto/security, NVM/config, logging/diagnostics |

## 2. Preliminary criticality classes

| Class | Meaning | Examples |
| :--- | :--- | :--- |
| C1 (flight-critical) | Loss of function can directly affect continued safe flight/landing; deterministic execution and independent monitoring required | `UoP-GNC`, `UoP-IO-ACT`, `UoP-EST-NAV`, `UoP-HEALTH`, `UoP-FAILSAFE` execution, HSS |
| C2 (mission-critical) | Affects mission safety/decisions but constrained by C1 safety gate; explicit degradation required | `UoP-FMS`/`UoP-FLIGHT-MGR`, `UoP-LAND` decision support, `UoP-AUTONOMY`, `UoP-AVOID`, `UoP-SIT-AWARE`, `UoP-DLINK` |
| C3 (support) | Operator convenience, planning, payload monitoring, evidence; failure must not compromise C1 | `UoP-PAYLOAD`, `UoP-LOG`, GCS planning views, tooling |

Final assurance levels (for example DAL/IDAL assignments) are not set by the P10 reference safety case; they remain external actions to be agreed with an industry partner and authority. They are not claimed here.

## 3. UoP port and partition map

`UoP-` identifiers from the P2 baseline have been replaced by `UoP-` identifiers; the
machine-readable FACE register is [face_component_register.json](../standards/face/face_component_register.json).
The P5 ARINC 653 project profile groups timing as: `P_SENSOR` (20 ms/100 ms budget, C1),
`P_NAV` (20 ms, C1), `P_HEALTH` (15 ms, C1), `P_GNC` (10 ms, C1), `P_PAYLOAD`
(10 ms, C2), and `P_LOG` (25 ms, C3). The mapping is a project partition plan,
not a partitioning proof or WCET claim.

| UoP | Class | Domain | Inputs (ports -> signals) | Outputs (ports -> signals) | Trigger / rate | Implementation intent |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `UoP-CONFIG` | C2 | Both | config storage -> raw config | `cfg.*` (valid, hash, limits) | Startup, on change | P8 `fcc_config.c` host strict 20-key parser/validator + Python model config mirror; invalid config blocks arming |
| `UoP-SENSOR-IO` | C1 | FCC | HAL sensor frames -> raw measurements | `sens.*` (measurement, timestamp, valid, fault flags) | Periodic / sensor interrupt | C/C++ HAL drivers; Python sensor models |
| `UoP-EST-NAV` | C1 | FCC | `sens.*` | `nav.*` (state, covariance, confidence, mode, valid) | 50–100 Hz | C/C++ production target; Python EKF/UKF/PF reference; MATLAB-compatible cross-check |
| `UoP-HEALTH` | C1 | FCC | `sens.*`, `gnc.*` feedback, actuator feedback, `cfg.*` | `health.*` (overall, faults, isolation, heartbeat) | 20–50 Hz + event | C/C++ monitor target; Python fault-injection harness |
| `UoP-VEH-MGR` | C1 | FCC | `cfg.*`, `health.*`, `nav.*`, `mission.phase` | `veh.*` (mode availability, arm/takeoff/transition interlocks) | 10–50 Hz | C/C++ state logic |
| `UoP-GNC` | C1 | FCC | `nav.*`, `fms.*` requests, `guidance.*`, `aut.*`, `veh.*`, `failsafe.*` | `gnc.*` (control commands, mode, envelope_limited, transition state) | 100–200 Hz | C/C++ control; P6 `gnc_fms.WingController`/`HoverController`/`ControlAllocator` and MATLAB-compatible checks in simulation |
| `UoP-LAND` | C1 | FCC | `nav.*`, `landing_site.*` (pad/scan/wind), `mission.*` | `land.*` (alignment, glide slope, gear/flap/brake, precision lock, go-around/divert, touchdown) | 20–50 Hz | C/C++ landing logic; P6 `gnc_fms.LandingManager` reference simulation |
| `UoP-IO-ACT` | C1 | FCC | `gnc.*`, `land.*`, `man.*`, `hss.gate_ok` | `act.*` (surface, propulsion, VTOL, tilt, gear, flap, brake; **no cargo-release field**) | 100–200 Hz | P8 `fcc_hal.c` abstract/simulated HAL envelope clamping and safe output; target HAL drivers pending |
| `UoP-IMA-SCHED` | C1 | FCC | partition window table, execution_us, major frame | `ima.*` (dispatches, window trace, deadline misses, budget violations, timing_fault) | 100 Hz MFT (30 windows) | P8 `fcc_scheduler.c` host/reference deterministic port of the project-profile XML; target RTOS/IMA mapping pending |
| `UoP-HSS` | C1 | FCC | `health.*`, `ima.timing_fault`, partition heartbeats, watchdog faults, operator reset command | `health.state`, `watchdog.fault_flags`, `watchdog.gate_ok`, `actuator.safe_command`, reset status | 20–100 Hz + event | P8 `fcc_health.c`/`fcc_watchdog.c`/`fcc_system.c` host/reference latched gate, termination latch and authorised on-ground reset; independent gate proof/HIL pending |
| `UoP-FAILSAFE` | C1 execution / C2 policy | FCC + MMC | `health.*`, `datalink.*`, `nav.*`, energy, operator/test inputs | `failsafe.*` (active, trigger, action, backup site), `aut.policy_request` | 10–20 Hz + event | C/C++ execution; Python scenario reference |
| `UoP-SIT-AWARE` | C2 | MMC | `nav.*`, traffic tracks, terrain/obstacle/weather maps | `sit.*` (360 picture, DAA vector, separation) | 5–10 Hz | Python reference -> C/C++/desktop |
| `UoP-FLIGHT-MGR` | C2 | MMC | `nav.*`, `health.*`, `dropzone.*`/`payload.*` read-only status, `sit.*`, route/4D plan, weather/wind, energy | `fms.*` (leg, cross-track, heading error, ETA dev, desired alt/speed, trim, envelope/energy/geofence/DAA/transition/landing flags and safety overrides) | 5–20 Hz | C/C++ or approved companion app; P6 `gnc_fms.FlightManager`/`RouteGuidance` reference simulation; no cargo-release command |
| `UoP-AVOID` | C2 | MMC/FCC request | `nav.*`, `sit.*`, geofence/corridor, terrain/obstacle | `avoid.*` (avoidance vector, min-clearance, containment request) | 5–20 Hz | Python reference -> C/C++ |
| `UoP-MISSION` | C2 | MMC | Mission plan, operator approvals, `fms.*`, `sit.*`, civil fleet status | `mission.*` (phase, active task, priority list, sensor allocation, fleet sharing status) | 5–10 Hz + event | Python reference -> C/C++ companion |
| `UoP-AUTONOMY` | C2 (C1 execution request) | MMC/FCC request | `fms.*`/`land.*`/`failsafe.p6_status` read-only, `nav.*`, `health.*`, `datalink.*`, mission plan, operator commands, civil fleet status | `mission.*` (phase, civil tasks/priority/allocation, fleet sharing), `aut.*` (level, authority mode, transfer state, approvals, countdown, default action), `failsafe.*` requests/backup site, `manual_safety.*` (validated commands, termination latch), `hmi.frame` | 10–20 Hz + event | Python reference -> C/C++ companion; P7 `mission_autonomy` baseline; partitions with no cargo-release command or weapon/effector/targeting path |
| `UoP-HMI-GW` | C2 | MMC/GCS bridge | All display signals, operator commands | `hmi.*` (alerts, prioritised display), validated command requests | 5–10 Hz + event | Python/desktop prototype; C/C++ gateway |
| `UoP-PAYLOAD` | C3 | MMC | Payload/cargo-lock/mass-CG/actuator status frames | `payload.*` (data_quality), `cargo.status.*` (lock, mass_kg, cg_offset_m, actuator feedback) | 1–5 Hz | Python monitor; no direct release command port; no weapon/effector sensor or path (release routed only through UoP-CARGO gate) |
| `UoP-DROPZONE` | C2 | MMC | `sens.camera.*` fiducial/marker, `nav.*` RTK position, pre-briefed site/geofence, operator zone confirmation, occupancy/clear status | `dropzone.*` (site_id, valid, friendly_confidence, marker_id/quality, occupancy_clear, operator_confirmed) | 1–10 Hz + event | Python reference verifier; C/C++ companion |
| `UoP-CARGO` | C1 | FCC gate / MMC | `dropzone.*`, `aut.*`, operator HITL approval, `cargo.status.*`, envelope/wind/occupancy/health, physical safe/arm | `cargo.release_command` (dedicated actuator only), `cargo.release_feedback`, `cargo.release_status`, mass/CG update | 5–10 Hz + event | C/C++ release gate target; Python reference state machine; fail-closed; no weapon/effector reuse |
| `UoP-DLINK` | C2 | MMC/FCC link | Radio frames, health metrics | `datalink.*` (health_score, valid_age, auth_status), telemetry/command transport | 5–20 Hz | C/C++ transport; test fake in Python |
| `UoP-SECURITY` | C2 | Both | Command/config/update frames, keys/certs state | `sec.*` (auth_result, key_state, security_event) | Per command/event | P8 `fcc_security.c` host SHA-256/HMAC-SHA256 command authentication, role/timestamp/nonce/replay/tamper rejection; target crypto/secure-boot/update hooks pending |
| `UoP-LOG` | C3 | MMC/GCS | All events/telemetry | Log records, evidence manifest | Event + 5–20 Hz | Python/C++ logger; JSONL evidence |

## 4. Platform services

| Service | Responsibilities | Verification note |
| :--- | :--- | :--- |
| ARINC 653-style static scheduler profile | Fixed 100 ms major frame, partition windows, per-partition budget/deadline monitoring | P5 Python timing simulator and P8 host C11 port (nominal 300 dispatches, 0 misses; injected `P_NAV` overrun yields 50 misses/10 budget violations/1.0 ms max overrun); P9 host SIL replay passes those checks; P10 records target RTOS/IMA/timing as an external action (REL-12/RISK-024) |
| Watchdog/HSS interface | Heartbeat/deadline checks, output gate control, termination latch, authorised on-ground reset | P8 host fault-injection scenarios/tests (scheduler/timeout/heartbeat/health/config/HAL latches); P9 host SIL replay passes reset/auth checks; HIL and independent gate proof pending |
| Sensor/actuator I/O drivers | HAL abstraction, range/CRC/timestamp checks, safe defaults; dedicated cargo release output with physical safe/arm feedback | P8 simulated HAL clamp/non-finite rejection/HAL-fault tests with **no cargo-release field**; driver loopback/HIL pending; cargo release remains the separate P3/P2 ADR-0002 gate |
| Cargo release safety gate | HITL approval/two-step check, release envelope/occupancy/lock/health interlocks, fail-closed output, latch/reset | P3 release-gate scenario tests; P9 Iron Bird (`IB-04`) and flight (`FT-03`) procedures drafted and **NOT_EXECUTED**; no P9 release interface added |
| Datalink/COM and telemetry | Framing, sequence/replay checks, link-health metrics, routing, MAVLink v2 telemetry dialect, ROS 2 status bridge | P5 MAVLink frame encode/decode/CRC tests; ROS 2 JSON schema tests (runtime not installed); bridges remain status/telemetry only |
| Crypto/security | Authentication, integrity, key state, secure update hooks | P8 host SHA-256/HMAC-SHA256 command tag, role/timestamp/nonce/replay/tamper tests; target crypto/TEE/secure-boot/update and penetration tests pending |
| NVM/config | Versioned config, checksum, schema validation, readback | P8 20-key schema/version/finite/range/hash tests (`fcc_config.c`), invalid config blocks arming |
| Logging/diagnostics | Structured events, counters, evidence export | P8 fixed 128-record critical-preserving event log tests (`fcc_log.c`) |

## 5. Interface and configuration artefacts

- P5 materialised: FACE UoP register (`standards/face/face_component_register.json`), ARINC 653 project-profile schedule (`standards/arinc653/partition_schedule.xml`), MAVLink v2 dialect (`standards/mavlink/hybrid_vtol.xml`, generated Python module), ROS 2 `hybrid_vtol_msgs` definitions and read-only `hybrid_vtol_bridge` skeleton, and DO-178C verification evidence matrix. P6 extends the FACE register with `UoP-FLIGHT-MGR` and the DO-178C matrix with P6 closed-loop/test/Octave/provenance rows; P7 adds `UoP-AUTONOMY` (read-only P6 status, authority/failsafe/manual-safety/HMI supervision) and P7 unit/scenario/Octave/provenance rows; external bridges remain status/telemetry only and P6/P7 have no cargo-release output.
- P8 materialised: host/reference C11 library `fcc_embedded` (strict 20-key config parser/validator, deterministic 100 ms scheduler matching `partition_schedule.xml` across 6 partitions/30 windows, health/watchdog/output gate, SHA-256/HMAC-SHA256 command authentication, fixed 128-record critical-preserving event log, simulated HAL with clamping and no cargo-release field, integrated system orchestration), P8 C tests/scenarios/static scan/host gcov evidence, five register UoPs (`UoP-CONFIG`, `UoP-IMA-SCHED`, `UoP-HSS`, `UoP-IO-ACT`, `UoP-SECURITY`; 16 total), and P8 DO-178C host-reference rows with `DO178C-COV-02` target/qualified coverage still open. P6/P7/P8 add no cargo-release command or second release path and no weapon/effector/targeting path; external bridges remain status/telemetry only.
- Remaining for P10: target cross-compiler/BSP and ARINC-profile RTOS/IMA mapping, generated FACE-aligned signal pack/unpack code, complete requirement-to-UoP traceability export, full P3–P7-to-C MIL/SIL integration, target MC/DC/qualified coverage, HIL/Iron Bird/flight execution, crypto/secure-boot/update design, and safety/security case.
- No generated ARXML, certified FACE conformance package, ARINC 653 RTOS build, or DO-178C qualification output is claimed; artefacts are listed as evidence only for tools actually executed, with GNU Octave used for MATLAB-compatible `.m` cross-checks and GCC/Make/gcov used for the P8 host/reference baseline.
