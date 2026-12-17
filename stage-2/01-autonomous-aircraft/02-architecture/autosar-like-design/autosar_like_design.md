# AUTOSAR-like Component Design

- **Baseline:** P2 (2026-12-16)
- **Important:** This is an **AUTOSAR-like** logical design for component boundaries, typed ports, RTE-style communication, and BSW services. It is not an AUTOSAR conformity claim and no AUTOSAR toolchain is assumed or has been executed in this environment.
- **Safety boundary:** No weapon, effector, SMS, LAR, targeting, or firing/activation interface or command path exists in this component design. The only release output is the dedicated civil relief cargo path with friendly drop-zone verification, HITL approval, and fail-closed interlocks (see [ADR-0001](../../00-program-management/decisions/ADR-0001-product-scope-and-safety-boundary.md) and [ADR-0002](../../00-program-management/decisions/ADR-0002-civil-relief-cargo-release.md)).

## 1. Mapping of concepts

| AUTOSAR-like concept | Project 01 use |
| :--- | :--- |
| Software Component (SWC) | Independently owned functional component with typed ports (see table below) |
| Runnable | Scheduled entry point of an SWC at a configured rate or event trigger |
| Port / interface | Typed signal contract from the [ICD](../interfaces/ICD.md), including validity, range, unit, timeout |
| RTE-like broker | Validates types/units/staleness, routes signals, enforces authority/arming gates, records communication faults |
| BSW services | OS/scheduler, watchdog, I/O drivers, communication/datalink, crypto/security, NVM/config, logging/diagnostics |
| NVM/config | Versioned, schema-validated configuration and calibration storage |
| Watchdog manager | Deadline/heartbeat supervision with output-gate action by the HSS |

## 2. Preliminary criticality classes

| Class | Meaning | Examples |
| :--- | :--- | :--- |
| C1 (flight-critical) | Loss of function can directly affect continued safe flight/landing; deterministic execution and independent monitoring required | `SWC-GNC`, `SWC-IO-ACT`, `SWC-EST-NAV`, `SWC-HEALTH`, `SWC-FAILSAFE` execution, HSS |
| C2 (mission-critical) | Affects mission safety/decisions but constrained by C1 safety gate; explicit degradation required | `SWC-FMS`/`SWC-FLIGHT-MGR`, `SWC-LAND` decision support, `SWC-AUTONOMY`, `SWC-AVOID`, `SWC-SIT-AWARE`, `SWC-DLINK` |
| C3 (support) | Operator convenience, planning, payload monitoring, evidence; failure must not compromise C1 | `SWC-PAYLOAD`, `SWC-LOG`, GCS planning views, tooling |

Final assurance levels (for example DAL/ASIL-like assignments) will be set by the P10 safety case and agreed with the industry partner; they are not claimed here.

## 3. SWC port map

| SWC | Class | Domain | Inputs (ports -> signals) | Outputs (ports -> signals) | Trigger / rate | Implementation intent |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `SWC-CONFIG` | C2 | Both | config storage -> raw config | `cfg.*` (valid, hash, limits) | Startup, on change | C/C++ + schema validator; Python model config mirror |
| `SWC-SENSOR-IO` | C1 | FCC | HAL sensor frames -> raw measurements | `sens.*` (measurement, timestamp, valid, fault flags) | Periodic / sensor interrupt | C/C++ HAL drivers; Python sensor models |
| `SWC-EST-NAV` | C1 | FCC | `sens.*` | `nav.*` (state, covariance, confidence, mode, valid) | 50–100 Hz | C/C++ production; Python EKF/UKF reference |
| `SWC-HEALTH` | C1 | FCC | `sens.*`, `gnc.*` feedback, actuator feedback, `cfg.*` | `health.*` (overall, faults, isolation, heartbeat) | 20–50 Hz + event | C/C++ monitor; Python fault-injection harness |
| `SWC-VEH-MGR` | C1 | FCC | `cfg.*`, `health.*`, `nav.*`, `mission.phase` | `veh.*` (mode availability, arm/takeoff/transition interlocks) | 10–50 Hz | C/C++ state logic |
| `SWC-GNC` | C1 | FCC | `nav.*`, `fms.*` requests, `aut.*`, `veh.*`, `failsafe.*` | `gnc.*` (commands, mode, envelope_limited, transition state) | 100–200 Hz | C/C++ control; Python/MATLAB controllers in simulation |
| `SWC-LAND` | C1 | FCC | `nav.*`, `landing_site.*` (pad/scan/wind), `mission.*` | `land.*` (alignment, glide slope, gear/flap/brake, precision lock, go-around/divert, touchdown) | 20–50 Hz | C/C++ landing logic; Python/MATLAB simulation |
| `SWC-IO-ACT` | C1 | FCC | `gnc.*`, `land.*`, `man.*`, `hss.gate_ok` | `act.*` (surface, propulsion, VTOL, tilt, gear, flap, brake) | 100–200 Hz | C/C++ output stage; HAL actuator drivers |
| `SWC-FAILSAFE` | C1 execution / C2 policy | FCC + MMC | `health.*`, `datalink.*`, `nav.*`, energy, operator/test inputs | `failsafe.*` (active, trigger, action, backup site), `aut.policy_request` | 10–20 Hz + event | C/C++ execution; Python scenario reference |
| `SWC-SIT-AWARE` | C2 | MMC | `nav.*`, traffic tracks, terrain/obstacle/weather maps | `sit.*` (360 picture, DAA vector, separation) | 5–10 Hz | Python reference -> C/C++/desktop |
| `SWC-FLIGHT-MGR` | C2 | MMC | `nav.*`, `sit.*`, route/4D plan, weather/wind, energy | `fms.*` (leg, cross-track, heading error, ETA dev, desired alt/speed, trim, envelope flags, energy/reserve, geofence request) | 5–20 Hz | Python reference -> C/C++ or approved companion app |
| `SWC-AVOID` | C2 | MMC/FCC request | `nav.*`, `sit.*`, geofence/corridor, terrain/obstacle | `avoid.*` (avoidance vector, min-clearance, containment request) | 5–20 Hz | Python reference -> C/C++ |
| `SWC-MISSION` | C2 | MMC | Mission plan, operator approvals, `fms.*`, `sit.*`, civil fleet status | `mission.*` (phase, active task, priority list, sensor allocation, fleet sharing status) | 5–10 Hz + event | Python reference -> C/C++ companion |
| `SWC-AUTONOMY` | C2 | MMC | `nav.confidence`, `health.*`, operator commands, `mission.*`, `hmi.*` | `aut.*` (level, authority mode, transfer state, approval list, countdown, default action, rule warnings) | 10–20 Hz | Python reference -> C/C++ companion |
| `SWC-HMI-GW` | C2 | MMC/GCS bridge | All display signals, operator commands | `hmi.*` (alerts, prioritised display), validated command requests | 5–10 Hz + event | Python/desktop prototype; C/C++ gateway |
| `SWC-PAYLOAD` | C3 | MMC | Payload/cargo-lock/mass-CG/actuator status frames | `payload.*` (data_quality), `cargo.status.*` (lock, mass_kg, cg_offset_m, actuator feedback) | 1–5 Hz | Python monitor; no direct release command port; no weapon/effector sensor or path (release routed only through SWC-CARGO gate) |
| `SWC-DROPZONE` | C2 | MMC | `sens.camera.*` fiducial/marker, `nav.*` RTK position, pre-briefed site/geofence, operator zone confirmation, occupancy/clear status | `dropzone.*` (site_id, valid, friendly_confidence, marker_id/quality, occupancy_clear, operator_confirmed) | 1–10 Hz + event | Python reference verifier; C/C++ companion |
| `SWC-CARGO` | C1 | FCC gate / MMC | `dropzone.*`, `aut.*`, operator HITL approval, `cargo.status.*`, envelope/wind/occupancy/health, physical safe/arm | `cargo.release_command` (dedicated actuator only), `cargo.release_feedback`, `cargo.release_status`, mass/CG update | 5–10 Hz + event | C/C++ release gate; Python reference state machine; fail-closed; no weapon/effector reuse |
| `SWC-DLINK` | C2 | MMC/FCC link | Radio frames, health metrics | `datalink.*` (health_score, valid_age, auth_status), telemetry/command transport | 5–20 Hz | C/C++ transport; test fake in Python |
| `SWC-SECURITY` | C2 | Both | Command/config/update frames, keys/certs state | `sec.*` (auth_result, key_state, security_event) | Per command/event | C/C++ crypto/secure update hooks |
| `SWC-LOG` | C3 | MMC/GCS | All events/telemetry | Log records, evidence manifest | Event + 5–20 Hz | Python/C++ logger; JSONL evidence |

## 4. BSW / platform services

| Service | Responsibilities | Verification note |
| :--- | :--- | :--- |
| Static scheduler/OS | Fixed-rate tasks, event tasks, deadline monitoring | Timing analysis, HIL/WCET-style evidence when target OS known |
| Watchdog/HSS interface | Heartbeat/deadline checks, output gate control | Fault-injection tests in SIL/HIL; independent gate proof |
| Sensor/actuator I/O drivers | HAL abstraction, range/CRC/timestamp checks, safe defaults; dedicated cargo release output with physical safe/arm feedback | Driver unit tests with fakes and loopback/HIL |
| Cargo release safety gate | HITL approval/two-step check, release envelope/occupancy/lock/health interlocks, fail-closed output, latch/reset | P3 release-gate scenario tests; HIL/Iron Bird test isolation in P9 |
| Datalink/COM | Framing, sequence/replay checks, link-health metrics, routing | Protocol tests, loss/corruption/replay scenarios |
| Crypto/security | Authentication, integrity, key state, secure update hooks | Threat-model tests, tamper/replay tests |
| NVM/config | Versioned config, checksum, schema validation, readback | Corrupt/incompatible config tests |
| Logging/diagnostics | Structured events, counters, evidence export | Log completeness, timestamp/ownership tests |

## 5. Interface and configuration artefacts (to be materialised in P8)

- Machine-readable SWC/port manifest (YAML/JSON) derived from the ICD.
- Schema-validated configuration files for rates, limits, geofence/corridor, landing-site policy, weather limits.
- Generated RTE-like signal pack/unpack code from the ICD manifest, with validity/timeout checks.
- Requirement-to-SWC traceability export linked to `traceability_matrix.csv`.

No generated code, ARXML, or AUTOSAR tool output is claimed in P2; those artefacts will only be listed as evidence after actual tool execution.
