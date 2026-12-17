# System Requirements

- **Baseline:** P1 (2026-12-16)
- **Scope:** Unarmed civil/industrial hybrid VTOL autonomous aircraft (see [ADR-0001](../../00-program-management/decisions/ADR-0001-product-scope-and-safety-boundary.md)).
- **Verification methods:** A = analysis, I = inspection/review, S = simulation (MIL/SIL/Monte Carlo), T = test (bench/HIL/Iron Bird/flight), D = demonstration.

All requirements are traceable to software/safety requirements in the [traceability matrix](../../00-program-management/traceability/traceability_matrix.csv). Numerical limits marked "configured" are parameters validated before flight and finalized in P3/P6.

## Platform and payload

| ID | Requirement | Verification |
| :--- | :--- | :--- |
| SYS-PLT-001 | The aircraft shall use a hybrid fixed-wing/VTOL configuration supporting hover, transition, and wing-borne flight modes with versioned configuration data. | I, S |
| SYS-PLT-002 | The aircraft shall perform vertical take-off and landing from a prepared vertiport/pad and transition to/from wing-borne flight only within the approved transition envelope. | S, T |
| SYS-PLT-003 | The system shall maintain a parametric mass, centre-of-gravity, payload, fuel/battery model and shall prevent arming or take-off when weight-and-balance limits are exceeded or invalid. | A, S, T |
| SYS-PLT-004 | The system shall report civil payload data quality and cargo-lock state and shall provide a HITL-approved civil relief cargo-release path only when a friendly drop zone is verified; it shall not implement any weapon or effector release/activation path. | I, S |
| SYS-PLT-005 | The system shall enforce configured wind, gust, turbulence, temperature, density, and visibility limits, issuing a warning and triggering an abort, hold, RTB, or divert action when a limit is exceeded. | S, T |
| SYS-PLT-006 | The relief cargo system shall measure/estimate cargo mass and CG offset, report lock/latch and release-actuator status, and provide a physical safe/arm interlock for ground and test operations. | A, S, T |
| SYS-PLT-007 | The system shall verify a friendly drop zone using a pre-briefed site ID/geofence, RTK position, and a visual fiducial/marker or equivalent zone marker; unknown, mismatched, ambiguous, or low-confidence zones shall be classified as not friendly. | S, D |
| SYS-PLT-008 | Cargo release shall require authenticated HITL approval with two-step confirmation, valid release envelope (phase, altitude, speed, wind), known/clear drop-zone occupancy, valid cargo lock/mass/CG, valid authority/datalink, and no critical health fault; any invalid or unknown condition shall inhibit release. | S, T |
| SYS-PLT-009 | After release the system shall update mass/CG/energy state and flight-envelope limits, record release telemetry, and prohibit another release until the cargo state is reset and a new approval is granted. | S, T |

## Navigation, fusion, and situational awareness

| ID | Requirement | Verification |
| :--- | :--- | :--- |
| SYS-NAV-001 | The system shall ingest timestamped measurements and validity flags from IMU, GNSS/RTK, barometer, pitot/airspeed, magnetometer, camera, LiDAR, weather/obstacle radar, ADS-B/Remote ID, and payload/cargo-lock monitoring. | I, S |
| SYS-NAV-002 | The system shall produce a fused navigation/state estimate with covariance and a confidence/uncertainty index available to guidance, autonomy, and the operator interface. | S, T |
| SYS-NAV-003 | The system shall detect, isolate, and recover from sensor faults and shall degrade explicitly (including GNSS-denied operation) while reporting the degraded mode. | S, T |
| SYS-NAV-004 | The system shall build a 360-degree situational-awareness picture combining ownship state, traffic (ADS-B/Remote ID), terrain/obstacles, weather, geofence, and landing-site status. | S, I |
| SYS-NAV-005 | The system shall compute and display a traffic separation/DAA vector from valid traffic tracks; from a valid track update to HMI/DAA output the latency shall be at most 500 ms with at least 5 Hz output. | S, T |

## Flight and mission management

| ID | Requirement | Verification |
| :--- | :--- | :--- |
| SYS-FMS-001 | The flight manager shall compute and report active leg ID, cross-track error, and heading error, with validity and bounds indications. | S, T |
| SYS-FMS-002 | The flight manager shall track 4D ETA deviation and trigger waypoint sequencing or replanning when configured time, route, or corridor thresholds are violated. | S |
| SYS-FMS-003 | The flight manager shall generate desired altitude and speed commands, trim state, and flight-envelope protection flags; protection flags shall be visible to autonomy and the operator. | S, T |
| SYS-FMS-004 | The system shall estimate remaining energy/fuel range with reserve margin, apply wind/density compensation, and trigger early return before the reserve floor is reached. | A, S, T |
| SYS-FMS-005 | The system shall support a configurable turbulence/noise optimisation mode and report wind-compensation status without overriding safety/envelope limits. | S, I |
| SYS-FMS-006 | The system shall generate a terrain/obstacle avoidance vector and minimum-clearance alert from fused terrain, obstacle, and traffic data. | S |
| SYS-FMS-007 | The system shall monitor geofence and altitude-corridor compliance, warn on predicted breach, and command containment or RTB with priority over mission completion. | S, T |
| SYS-FMS-008 | The system shall maintain the active mission phase, sub-task priority list, sensor/resource allocation, and civil multi-platform task-sharing state under human supervision. | S, I |

## Guidance, control, and landing

| ID | Requirement | Verification |
| :--- | :--- | :--- |
| SYS-GNC-001 | The guidance/control subsystem shall provide configured guidance and control modes with envelope protection, actuator limit/saturation management, and rejection or limiting of out-of-envelope commands. | S, T |
| SYS-GNC-002 | The system shall control hover-to-wing and wing-to-hover transitions within the approved corridor and abort to hover or safe wing-borne flight when transition criteria are not met. | S, T |
| SYS-GNC-003 | The landing manager shall compute pad alignment and glide-slope deviation, command landing gear, flaps, and brakes per configuration, and record touchdown telemetry. | S, T |
| SYS-GNC-004 | The landing manager shall command or recommend go-around or divert when approach, pad, wind/gust, or confidence criteria are not satisfied. | S, T |
| SYS-GNC-005 | The system shall provide precision-positioning lock using RTK-GNSS and/or visual markers, a pad occupancy/obstacle scan result, wind/gust-limit status, and a landing confidence/score. | S, T |
| SYS-GNC-006 | The system shall support operator manual takeover/override and a test flight-termination command, with deterministic actuator safing and status feedback. | S, T |

## Autonomy, authority, and failsafe

| ID | Requirement | Verification |
| :--- | :--- | :--- |
| SYS-AUT-001 | The system shall manage mission phases and report the active autonomy mode/level and active mission phase to the operator. | S, T |
| SYS-AUT-002 | The system shall support HITL/HOTL authority with an explicit approval list, authority transfer/reclaim status, and an operator intervention countdown with a defined default action. | S, T |
| SYS-AUT-003 | On datalink loss the system shall execute a deterministic backup plan (hold, RTB, or land at a pre-approved site) based on phase, energy, health, geofence, and configured risk policy, without requiring continuous connectivity. | S, T |
| SYS-AUT-004 | The system shall trigger emergency RTB or landing on operator command, energy reserve, weather limit, geofence/corridor breach, health fault, or datalink loss, with priority ordering defined and logged. | S, T |
| SYS-AUT-005 | The system shall compute a confidence/uncertainty index and safety/operational-rule violation warnings, and shall enter an explicit degraded/safe mode when configured thresholds are exceeded. | S, T |
| SYS-AUT-006 | The system shall support VLOS and BVLOS operational modes, report DAA autonomous-manoeuvre authority, and display the operator intervention countdown. | S, I |
| SYS-AUT-007 | The system shall compute GCS link-health score and civil unarmed multi-platform mission-sharing status, and invoke link-loss failsafe when configured thresholds are crossed. | S |

## Operator interface and evidence

| ID | Requirement | Verification |
| :--- | :--- | :--- |
| SYS-HMI-001 | The operator interface shall present the fused 360-degree picture, active phase/leg, authority/autonomy state, prioritised alerts, energy/range, geofence/corridor status, DAA vector, payload/cargo quality, and landing status. | S, D |
| SYS-HMI-002 | In the HMI benchmark the operator shall be able to command override, RTB, or flight termination within at most two actions and three seconds, with confirmation feedback shown. | D, S |
| SYS-HMI-003 | The system shall log telemetry and events with UTC timestamps, IDs, configuration hash, and exportable evidence suitable for V&V traceability. | S, T |

## Operations, verification, and security

| ID | Requirement | Verification |
| :--- | :--- | :--- |
| SYS-OPS-001 | The system shall provide safe arm/take-off/landing/emergency procedures and a verified manual-takeover/flight-termination chain for SIL, HIL, and Iron Bird tests. | S, T, I |
| SYS-OPS-002 | Verification shall be requirement-traceable and reproducible, recording tool/model version, configuration hash, random seed, coverage, and pass/fail evidence. | I, S |
| SYS-OPS-003 | The project shall deliver an ICD and step-by-step flight-test cards; real flight testing shall be explicitly marked as not executed unless performed by an authorised operator with approvals. | I |
| SYS-OPS-004 | Command, configuration, and telemetry interfaces shall support authenticated and integrity-protected communication, secure update hooks, and threat-model evidence. | A, T, I |
| SYS-OPS-005 | The system shall define and verify power budget, harness/actuator faults, EMC, and failsafe behaviour in an Iron Bird test specification before any field test. | A, T, I |
