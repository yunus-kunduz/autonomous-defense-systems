# Software Architecture

- **Baseline:** P2 (2026-12-16)
- **Scope:** Logical software architecture for the FCC (flight-critical), MMC (mission), HSS (watchdog/safety supervisor), GCS/operator software, and tooling.
- **Target:** deterministic embedded C/C++ for flight-critical components, Python reference models/tools, FACE UoP boundaries, ARINC 653 project-profile partitions, and DO-178C-aligned lifecycle mapping (project profiles, not conformity/certification claims).

## 1. Layered view

```mermaid
flowchart TB
    subgraph APP[Application layer — UoPs]
        FMS[FLIGHT-MGR]
        MISSION[MISSION / AUTONOMY / FAILSAFE-POLICY]
        SIT[SIT-AWARE / DAA]
        GNC[GNC / ENVELOPE / TRANSITION]
        LAND[LANDING-MGR]
        VEH[VEH-MGR / CONFIG]
        HEALTH[HEALTH-MON]
        HMI[HMI-GW]
        PAY[PAYLOAD-MON]
        DZ[DROPZONE-VERIFY]
        CARGO[CARGO-RELEASE]
        LOG[LOG / EVIDENCE]
    end
    subgraph MID[Core services — FACE-aligned typed-port transport]
        PORT[FACE-aligned typed ports, validity/timeout checks,<br/>mode/authority enforcement, event pub/sub]
        HSS[Health & Safety Supervisor<br/>watchdog, deadline monitor, output gate]
    end
    subgraph PLAT[Platform services / HAL]
        OS[Static scheduler / OS]
        WDG[Watchdog / deadline monitor]
        IO[Actuator + sensor drivers]
        COM[Datalink / security services]
        NVM[Config + calibration storage]
        LOGS[Structured logging]
    end
    APP --> PORT --> PLAT
    HSS --- PORT
    HSS --> IO
```

The **FACE-aligned typed-port transport** is the only inter-component communication path. It enforces typed signal contracts, unit/range validation, stale-data handling, and authority/arming gates described in the ICD. The **HSS** is independent of application scheduling and can gate actuator outputs when deadlines/heartbeats fail.

## 2. Units of Portability (UoPs)

| UoP | Domain | Responsibility | Key inputs / outputs | Requirements | Initial rate (configurable) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `UoP-CONFIG` | Both | Load/schema-validate parameters, version compatibility, mass/CG/geofence/limits | Config files -> validated config, `config_valid` | SWR-ARC-003, SAF-013 | Startup + on change |
| `UoP-SENSOR-IO` | FCC | Sensor acquisition, timestamping, range/rate checks, validity flags | Raw sensor data -> `sens.*` | SWR-SEN-001, SAF-002 | 100–200 Hz (IMU), sensor-specific |
| `UoP-EST-NAV` | FCC | Multi-sensor navigation/state estimation, covariance, confidence index, GNSS-denied degradation | `sens.*` -> `nav.*` | SWR-EST-001, SWR-EST-002 | 50–100 Hz |
| `UoP-HEALTH` | FCC | Fault classification, isolation/recovery, health status aggregation | Sensor/actuator/config status -> `health.*` | SWR-SEN-002, SAF-002, SAF-011 | 20–50 Hz + event |
| `UoP-VEH-MGR` | FCC | Hybrid mode availability, weight/CG gate, transition preconditions | Config, health, nav -> `veh.*` | SWR-PLT-001, SWR-ARC-003 | 10–50 Hz |
| `UoP-GNC` | FCC | Guidance/control modes, envelope protection, actuator limit/saturation management, hybrid transition control | `nav.*`, `fms.*`, `aut.*`, `failsafe.*` -> `gnc.*` | SWR-GNC-001, SWR-GNC-002, SWR-FMS-002 | 100–200 Hz |
| `UoP-LAND` | FCC | Approach/landing alignment, glide-slope deviation, gear/flap/brake commands, precision lock, pad scan, wind/gust checks, go-around/divert decision, touchdown telemetry | `nav.*`, pad/scan status, `mission.*` -> `land.*` | SWR-GNC-003 | 20–50 Hz |
| `UoP-IO-ACT` | FCC | Command mixing/limiting, actuator output, manual takeover/termination override mux, output validity gating | `gnc.*`, `land.*`, `man.*`, HSS gate -> `act.*` | SWR-GNC-001, SWR-MAN-001, SWR-EMB-001 | 100–200 Hz |
| `UoP-FAILSAFE` | FCC/MMC | Trigger arbitration by priority, deterministic datalink-loss backup, RTB/emergency-landing/divert/termination policy | `health.*`, `datalink.*`, `nav.*`, energy, operator/test inputs -> `failsafe.*` | SWR-AUT-002, SAF-004, SAF-006, SAF-007, SAF-016 | 10–20 Hz + event |
| `UoP-SIT-AWARE` | MMC | 360-degree situational picture, traffic separation/DAA vector, terrain/obstacle/weather integration | `nav.*`, traffic, terrain/obstacle, weather -> `sit.*` | SWR-SIT-001, SAF-005 | 5–10 Hz (DAA latency budget ≤ 500 ms) |
| `UoP-FLIGHT-MGR` | MMC | Leg/cross-track/heading error, 4D ETA, waypoint sequencing/replanning, altitude/speed/trim commands, energy/range/reserve, wind/density compensation, optimisation mode | `nav.*`, `sit.*`, route, weather, energy -> `fms.*` | SWR-FMS-001..003, SAF-003, SAF-007 | 5–20 Hz |
| `UoP-AVOID` | MMC/FCC request | Terrain/obstacle avoidance vector, minimum-clearance alert, geofence/corridor compliance request; FCC hard gate enforces containment | `nav.*`, `sit.*`, geofence/corridor -> `avoid.*`, `fms.*` | SWR-FMS-004, SAF-004 | 5–20 Hz |
| `UoP-MISSION` | MMC | Mission phase, sub-task priority, sensor/resource allocation, civil multi-platform task-sharing status | Mission plan, operator approval, `fms.*`, `sit.*` -> `mission.*` | SWR-FMS-005, SAF-010 | 5–10 Hz + event |
| `UoP-AUTONOMY` | MMC | Autonomy level, HITL/HOTL approval list, authority transfer/reclaim, intervention countdown, confidence/rule warnings | `nav.*`, `health.*`, operator commands, `mission.*` -> `aut.*` | SWR-AUT-001, SAF-010, SAF-017 | 10–20 Hz |
| `UoP-HMI-GW` | MMC | Alert prioritisation, operator display data, command validation/confirmation, telemetry gateway | `navigation/sit/fms/health/aut/failsafe/land/payload` -> `hmi.*`; operator commands -> FACE transport | SWR-HMI-001, SWR-HMI-002 | 5–10 Hz + event |
| `UoP-PAYLOAD` | MMC | Civil payload data-quality, cargo mass/CG, lock/latch and release-actuator status monitoring; no direct release command port and no weapon/effector path | Payload/cargo status -> `payload.*`, `cargo.status.*` | SWR-PLT-002, SAF-001 | 1–5 Hz |
| `UoP-DROPZONE` | MMC | Friendly drop-zone verification: pre-briefed site ID/geofence, RTK position, visual fiducial/marker quality, occupancy/clear status, and operator confirmation; confidence/not-friendly output | Camera/RTK/site data, operator confirmation -> `dropzone.*` | SWR-PLT-003, SAF-019, SAF-020 | 1–10 Hz + event |
| `UoP-CARGO` | FCC/MMC gate | Relief cargo-release state machine, HITL approval/two-step confirmation, release-envelope/occupancy/lock/health interlocks, dedicated release-actuator command/feedback, physical safe/arm, post-release mass/CG update and latch | `dropzone.*`, `aut.*`, `cargo.*`, operator approval -> `cargo.release_command`, `cargo.release_feedback`, mass/CG update | SWR-PLT-004, SWR-PLT-005, SWR-PLT-006, SAF-019..022 | 5–10 Hz + event |
| `UoP-DLINK` | Both/MMC | Encrypted datalink health, GCS link-health score, telemetry/command transport, stale/unauthorised command rejection | Radio frames <-> FACE port signals | SWR-AUT-002, SWR-SEC-001, SAF-006, SAF-018 | 5–20 Hz |
| `UoP-SECURITY` | Both | Authentication/integrity checks for commands/config/updates, key state, security event reporting | Command/config/update frames -> auth result/events | SWR-SEC-001, SAF-018 | Event + per-command |
| `UoP-LOG` | MMC/GCS | UTC-stamped event/telemetry logging, config hash, seed/run ID, evidence export | All UoP events/telemetry -> logs | SWR-OPS-001, SAF-014 | Event + 5–20 Hz telemetry |

## 3. Runtime scheduling and timing concept

| Task class | Example functions | Initial target period | Timing/watchdog expectation |
| :--- | :--- | :--- | :--- |
| Fast control/actuator | `UoP-IO-ACT`, `UoP-GNC`, fast IMU path | 5–10 ms | Hard deadline; missed deadline flagged and gated by HSS |
| Navigation/estimation | `UoP-EST-NAV`, `UoP-HEALTH` | 10–20 ms | Deadline monitored; estimator publishes validity/age |
| Flight management/landing | `UoP-FLIGHT-MGR`, `UoP-LAND`, `UoP-AVOID` | 50–100 ms | Deadline monitored; stale outputs invalidated |
| Mission/autonomy/HMI/situational | `UoP-MISSION`, `UoP-AUTONOMY`, `UoP-HMI-GW`, `UoP-SIT-AWARE` | 100–200 ms | Overrun reported; FCC continues safe flight/failsafe on stale requests |
| Cargo release gate | `UoP-DROPZONE`, `UoP-CARGO` | 100–200 ms + event | Fail-closed; release command only after HITL assertion and all interlocks; feedback/latch within one control cycle |
| Logging/telemetry/datalink | `UoP-LOG`, `UoP-DLINK` | 50–200 ms/event | Bounded buffers; drop/overrun events counted and reported |

Exact rates are configuration parameters finalized during P8 timing analysis and HIL testing. The architectural requirement is that mission/HMI timing never blocks the FCC control path and that all cross-domain inputs have explicit timeout/validity handling.

## 4. Mode, authority, and fault-containment rules

- **Single writer per signal:** each FACE port signal has one producer and one or more consumers; conflict resolution is explicit.
- **Requests vs authority:** MMC -> FCC messages are requests/desired values; the FCC enforces envelope/geofence/authority/health limits in `UoP-IO-ACT`/`UoP-GNC`.
- **Authority gate:** commands from `UoP-HMI-GW`/`UoP-DLINK` are accepted only if `aut.authority_state` and `sec.auth_state` are valid; operator override/manual takeover is validated and prioritised.
- **Default action on expiry:** an unanswered approval countdown executes the configured default action (hold/RTB/land) and logs the expiry event.
- **Fault containment:** component faults are detected by FACE transport/HSS and translated into explicit status; no component can write actuator commands except `UoP-IO-ACT`/`UoP-GNC` within the safety gate.
- **Deterministic constraints (C/C++ target):** fixed-size buffers, no unbounded dynamic allocation or recursion in flight-critical paths, range/overflow checks, bounded loops, conservative floating-point usage with documented exceptions.
- **Civil cargo release boundary:** `UoP-CARGO` is the only component allowed to produce `cargo.release_command`; it is fail-closed, requires `dropzone.friendly_verified`, HITL approval, release-envelope and physical safe/arm assertions, and has no connection to `UoP-PAYLOAD` camera/LiDAR quality or any weapon/effector path. `UoP-DROPZONE` treats unknown/low-confidence zones as not friendly.
- **No weapon/effector path:** code/ICD/architecture reviews block any weapon/effector/SMS/LAR/targeting interface or command.

## 5. Reference and embedded implementation strategy

| Layer | Reference/verification implementation | Target implementation |
| :--- | :--- | :--- |
| Plant/environment | Python scientific stack (numpy/scipy/matplotlib) and MATLAB/Simulink MIL when available | Not deployed |
| Estimation/fusion and algorithms | Python reference with seeded tests, NEES/NIS/Monte Carlo tooling | C/C++ embedded components with shared test vectors |
| Flight-critical runtime | Python SIL behavioural model / test harness | Deterministic C/C++ with HAL, static scheduler, watchdog |
| Mission/autonomy/HMI | Python reference/desktop HMI prototype and SIL harness | C/C++ or approved companion runtime with typed interfaces |
| Cargo release/drop-zone logic | Python `hybrid_vtol.release` reference with scenario matrix and P3 evidence | C/C++ release manager with dedicated safe/arm output; HIL/Iron Bird verification in P8/P9 |
| Ground tools/evidence | Python scripts producing reports/plots and evidence index | Same tooling |

Python reference outputs are cross-checked against C/C++ implementations using golden vectors and tolerance criteria before P8/P9 sign-off. Native MATLAB/Simulink is not installed/licensed locally; GNU Octave 8.4.0 executes MATLAB-compatible `.m` cross-checks, and the gap is tracked in RISK-009. No model-based result is claimed without a real tool run.

## 6. Configuration, logging, and security

- Configuration is versioned, schema-validated, and hash-recorded; arming requires `config_valid`.
- Logs/events include UTC timestamp, monotonic time, event ID, severity, source UoP, config hash, and run/seed metadata.
- Datalink commands/config/updates pass through `UoP-SECURITY`; stale or unauthenticated inputs are rejected and logged.
- Security and health events are visible to HSS, `UoP-FAILSAFE`, and HMI (if available).

## 7. Traceability summary

The component allocation covers every `SYS-*`/`SWR-*` requirement in the P1 traceability matrix. Detailed port-level mapping is in [FACE/IMA design](../face-ima-design/face_ima_design.md), signal contracts are in the [ICD](../interfaces/ICD.md), and modes/transitions are in the [flight state machine](../state-machines/flight_state_machine.md).
