# Software Requirements

- **Baseline:** P1 (2026-12-16)
- **Scope:** Airborne flight software, mission/autonomy software, ground/operator software, and verification/tooling software for the unarmed hybrid VTOL aircraft.
- **Implementation target:** deterministic embedded C/C++ for flight-critical paths; Python reference models and tooling for analysis/verification; FACE UoP ports, ARINC 653 project-profile partitions, and DO-178C-aligned lifecycle mapping (project profiles, not conformity/certification claims).

## Architecture, configuration, and platform

| ID | Requirement | Parent SYS | Verification |
| :--- | :--- | :--- | :--- |
| SWR-ARC-001 | Software components shall communicate through typed, versioned interfaces with explicit units, ranges, validity, and timeout behaviour. | SYS-OPS-002 | I, T |
| SWR-ARC-002 | Flight-critical software shall execute under a fixed-rate deterministic scheduler with deadline monitoring and watchdog supervision; missed deadlines shall be detected and reported. | SYS-GNC-001, SYS-OPS-001 | T, A |
| SWR-ARC-003 | Configuration and parameters shall be schema-validated, range-checked, and version-compatible before arming; invalid configuration shall block arming. | SYS-PLT-003, SYS-OPS-002 | T, S |
| SWR-PLT-001 | The vehicle manager shall enforce hybrid mode availability, mass/CG envelope, and transition preconditions before allowing take-off or transition. | SYS-GNC-002, SYS-PLT-001, SYS-PLT-002, SYS-PLT-003 | S, T |
| SWR-PLT-002 | The payload monitor shall process civil payload data quality, cargo mass/CG, lock/latch and release-actuator status; the software shall contain no weapon/effector release or activation command path. | SYS-PLT-004, SYS-PLT-006 | I, T |
| SWR-PLT-003 | The friendly-drop-zone verifier shall combine pre-briefed site ID/geofence, RTK position, visual fiducial/marker quality, and operator confirmation into a friendly-zone confidence and reject unknown/mismatched/low-confidence zones. | SYS-PLT-004, SYS-PLT-007 | S, T |
| SWR-PLT-004 | The cargo-release manager shall implement the release state machine, HITL approval/two-step confirmation, release-envelope and occupancy/lock/health interlocks, and a fail-closed inhibit on any invalid/unknown condition. | SYS-AUT-002, SYS-PLT-004, SYS-PLT-008 | S, T |
| SWR-PLT-005 | The release output stage shall drive a dedicated civil cargo-release actuator only when the safety gate, physical safe/arm interlock, and authenticated approval are valid; it shall provide release feedback and inhibit output otherwise. | SYS-PLT-006, SYS-PLT-008, SYS-OPS-001 | S, T |
| SWR-PLT-006 | After release the software shall update mass/CG/energy and envelope state, log release telemetry, latch the released state, and require an explicit reset/new approval before any further release. | SYS-PLT-009 | S, T |

## Sensors, estimation, and situational awareness

| ID | Requirement | Parent SYS | Verification |
| :--- | :--- | :--- | :--- |
| SWR-SEN-001 | Sensor acquisition shall timestamp measurements, check update freshness, validate ranges/rates, and publish validity/fault flags to consumers. | SYS-NAV-001 | T, S |
| SWR-SEN-002 | The health monitor shall classify sensor/actuator/power faults, isolate invalid sources, support recovery, and publish health status to autonomy and HMI. | SYS-AUT-004, SYS-AUT-005, SYS-NAV-003, SYS-PLT-005 | S, T |
| SWR-EST-001 | The estimator shall fuse valid measurements into a state estimate with covariance and confidence/uncertainty index, handling asynchronous arrival and out-of-sequence data. | SYS-NAV-002 | S |
| SWR-EST-002 | The estimator shall apply innovation/outlier gating, exclude failed sensors, and provide GNSS-denied degradation with uncertainty growth and explicit status. | SYS-NAV-003 | S |
| SWR-SIT-001 | The situational-awareness component shall combine traffic, terrain/obstacle, weather, geofence, and ownship data into a 360-degree picture and traffic separation/DAA vector within the SYS-NAV-005 latency budget. | SYS-NAV-004, SYS-NAV-005 | S, T |

## Flight management, guidance, and control

| ID | Requirement | Parent SYS | Verification |
| :--- | :--- | :--- | :--- |
| SWR-FMS-001 | The flight manager shall compute active leg ID, cross-track error, heading error, 4D ETA deviation, waypoint sequencing, and replanning triggers with validity/bounds flags. | SYS-FMS-001, SYS-FMS-002 | S, T |
| SWR-FMS-002 | The flight manager shall generate desired altitude/speed/trim commands and envelope-protection flags, limiting commands to the configured envelope. | SYS-FMS-003, SYS-GNC-001 | S, T |
| SWR-FMS-003 | The energy manager shall estimate remaining range with reserve, apply wind/density compensation, drive early-RTH/RTB triggers, and report optimisation status. | SYS-FMS-004, SYS-FMS-005, SYS-AUT-004 | A, S |
| SWR-FMS-004 | The avoidance/containment component shall compute terrain/obstacle avoidance vectors, minimum-clearance alerts, geofence containment, and altitude-corridor compliance with priority over mission completion. | SYS-FMS-006, SYS-FMS-007 | S, T |
| SWR-FMS-005 | The mission manager shall track mission phase, sub-task priority, sensor/resource allocation, and unarmed civil multi-platform task-sharing state under operator supervision. | SYS-FMS-008, SYS-AUT-001, SYS-AUT-007 | S, I |
| SWR-GNC-001 | The guidance/control components shall implement configured modes with envelope protection, saturation management, limit handling, and transition criteria monitoring. | SYS-AUT-005, SYS-FMS-003, SYS-GNC-001, SYS-GNC-002 | S, T |
| SWR-GNC-002 | The hybrid transition controller shall enforce transition preconditions and execute abort-to-hover or safe wing-borne recovery when criteria fail. | SYS-GNC-002, SYS-PLT-002 | S, T |
| SWR-GNC-003 | The landing manager shall compute alignment/glide-slope deviations, gear/flap/brake commands, precision-positioning lock, pad scan, wind/gust checks, go-around/divert decisions, and touchdown telemetry. | SYS-GNC-003, SYS-GNC-004, SYS-GNC-005 | S, T |

## Autonomy, authority, failsafe, and HMI

| ID | Requirement | Parent SYS | Verification |
| :--- | :--- | :--- | :--- |
| SWR-AUT-001 | The autonomy manager shall implement autonomy levels, HITL/HOTL approval lists, authority transfer/reclaim, mode reporting, and intervention countdown with default action. | SYS-AUT-001, SYS-AUT-002, SYS-AUT-006, SYS-PLT-008 | S, T |
| SWR-AUT-002 | The failsafe manager shall arbitrate RTB/land/divert/hold/terminate triggers by priority and execute the deterministic datalink-loss backup plan. | SYS-AUT-003, SYS-AUT-004, SYS-AUT-007 | S, T |
| SWR-MAN-001 | The manual takeover and flight-termination logic shall validate operator/test-conductor commands, safing actuators deterministically, and publish confirmation/status. | SYS-GNC-006, SYS-OPS-001 | S, T |
| SWR-HMI-001 | The operator interface shall display prioritised alerts, 360-degree situation, active phase/leg, authority/autonomy state, energy, geofence, DAA, payload quality, and landing status within configured latency. | SYS-HMI-001 | S, D |
| SWR-HMI-002 | Operator commands for override, RTB, and termination shall be validated, require at most two actions, show confirmation, and be logged with operator identity/authority state. | SYS-AUT-002, SYS-GNC-006, SYS-HMI-002 | D, S |
| SWR-OPS-001 | Telemetry/event logging shall use UTC time, stable event IDs, configuration hash, seed/run ID, and provide export for evidence traceability. | SYS-HMI-003, SYS-OPS-002 | T, I |
| SWR-OPS-002 | Test tooling shall support deterministic fault injection, Monte Carlo seeds, scenario replay, and generation of traceable test reports. | SYS-OPS-002, SYS-OPS-005 | T, I |
| SWR-SEC-001 | Command/config/update paths shall authenticate origin and integrity, reject unauthorised or stale commands, and expose security events to the health/logging subsystem. | SYS-OPS-004 | A, T |
| SWR-EMB-001 | Embedded flight-critical software shall avoid unbounded dynamic allocation and recursion, use bounded loops/buffers, check array bounds, and report numeric/overflow anomalies. | SYS-OPS-001, SYS-OPS-002 | A, T, I |
