# System Architecture

- **Baseline:** P2 (2026-12-16)
- **Product:** Unarmed civil/industrial hybrid VTOL autonomous aircraft
- **Scope boundary:** no weapon/effector, SMS target-data, LAR/fire-envelope, targeting, or firing/activation interface ([ADR-0001](../../00-program-management/decisions/ADR-0001-product-scope-and-safety-boundary.md)).

## 1. Architecture principles

1. **Separate flight-critical and mission-critical functions.** The Flight Control Computer (FCC) domain owns deterministic control, envelope protection, actuator output, manual takeover, and flight termination. The Mission Management Computer (MMC) domain owns mission planning, situational awareness, autonomy/HMI gateway, payload monitoring, and logging.
2. **Requests, not authority.** Mission/autonomy components send flight-intent requests to the FCC. The FCC safety gate limits or rejects them against configured envelope, geofence, health, authority, and mode constraints.
3. **Explicit authority and failsafe state.** HITL/HOTL/manual takeover and failsafe actions are state-machine driven, observable, and logged; expiry of an approval window executes a pre-declared default action.
4. **Validity is part of every signal.** Every input has timestamp, validity, bounds, and timeout handling; invalid/stale data cannot silently drive control or guidance.
5. **Degrade explicitly.** Loss of GNSS, sensors, datalink, or mission computer results in a declared degraded mode or deterministic failsafe plan, never an undefined state.
6. **No excluded interfaces.** There is no weapon/effector/SMS interface in the context, ICD, software components, or test harness.
7. **Civil unarmed multi-platform coordination.** Multi-platform task sharing is limited to civil, human-supervised mission coordination (for example survey/cargo) and has no targeting or engagement function.

## 2. System context

```mermaid
flowchart LR
    ENV[Environment<br/>wind, weather, terrain, traffic] --> SENS[Sensor Suite<br/>IMU GNSS/RTK baro pitot mag<br/>camera LiDAR radar ADS-B/Remote ID]
    SENS --> FCC[Flight Control Computer<br/>sensor interface, estimation, health<br/>GNC, envelope protection, landing control]
    PILOT[Remote Pilot / Operator<br/>GCS HMI] <-->|Encrypted C2 datalink<br/>commands + telemetry| MMC[Mission Management Computer<br/>flight/mission management, situational awareness<br/>autonomy/authority, payload monitor, logging]
    MMC -->|Flight-intent requests| FCC
    FCC -->|State, health, constraints, status| MMC
    MMC -->|Alert/display data| PILOT
    PILOT -->|Override / RTB / approval<br/>takeover / termination request| FCC
    FCC -->|Actuator commands| ACT[Actuators and Propulsion<br/>surfaces, VTOL propulsion, tilt/rotor, gear, flaps, brakes]
    ACT --> AIRCRAFT[Hybrid Fixed-Wing / VTOL Airframe]
    AIRCRAFT --> SENS
    MT[Manual Takeover / Flight Termination<br/>test-safety chain] --> FCC
    MMC --> PAYLOAD[Civil Payload / Cargo Lock<br/>monitor and release request]
    PAYLOAD --> MMC
    SENS -->|camera/RTK/visual marker data| DZ[Friendly Drop-Zone Verifier<br/>site ID, geofence, fiducial, operator confirmation]
    DZ -->|friendly confidence + clear status| MMC
    MMC -->|HITL-approved release request| FCC
    FCC -->|release gate + safe/arm check| CARGO[Civil Relief Cargo Release<br/>dedicated actuator + lock feedback]
    CARGO -->|mass/CG/lock/release feedback| FCC
    HEALTH[Health and Safety Supervisor<br/>watchdog, deadline monitor, output gate] --- FCC
```

## 3. Logical subsystems and responsibilities

| Subsystem | Domain | Responsibility | Primary interface groups |
| :--- | :--- | :--- | :--- |
| Vehicle / hybrid airframe (`VEH`) | Plant | Fixed-wing + VTOL structure, aerodynamics, propulsion, energy storage, landing gear, flaps, brakes | `IF-ACT-*` commands; `IF-SENS-*` feedback |
| Sensor suite (`SENS`) | Plant/avionics | IMU, GNSS/RTK, barometer, pitot/airspeed, magnetometer, camera, LiDAR, weather/obstacle radar, ADS-B/Remote ID, payload/cargo status | `IF-SENS-*` |
| Flight Control Computer (`FCC`) | Airborne safety-critical | Sensor acquisition, state estimation/fusion, health monitoring, vehicle/mode manager, envelope protection, GNC, hybrid transition, landing control, actuator output, manual takeover/termination handling | `IF-SENS-*`, `IF-NAV-*`, `IF-FMS-*`, `IF-GNC-*`, `IF-ACT-*`, `IF-SAF-*` |
| Health and Safety Supervisor (`HSS`) | Airborne safety-critical | Independent watchdog/deadline monitoring, output gating, health aggregation, safe-state enforcement | `IF-HEALTH-*`, `IF-SAF-*`, `IF-ACT-*` gate |
| Mission Management Computer (`MMC`) | Airborne mission | Flight management, situational awareness, mission/task management, autonomy/authority manager, failsafe policy proposer, HMI gateway, civil multi-platform sharing, payload monitor, logging, security services | `IF-NAV-*`, `IF-FMS-*`, `IF-MISSION-*`, `IF-AUT-*`, `IF-HMI-*`, `IF-DLINK-*`, `IF-PAYLOAD-*` |
| Ground Control Station (`GCS`) | Ground | Mission planning, operator display, command validation/confirmation, telemetry/event review, test-conductor controls | `IF-DLINK-*` |
| Manual takeover / flight termination (`MT`) | Test safety | Independent manual-takeover switch and flight-termination command path for test; deterministic actuator safing and feedback | `IF-MAN-*`, `IF-ACT-*` |
| Civil payload (`PAYLOAD`) | Mission payload | Civil camera/LiDAR data-quality status and cargo-lock state/validity | `IF-PAYLOAD-*` |
| Friendly drop-zone verifier (`DROPZONE`) | Mission/MMC | Verifies pre-briefed site ID/geofence, RTK position, visual fiducial/marker quality, operator confirmation, and drop-zone occupancy/clear status; unknown/low-confidence means not friendly | `IF-CARGO-*`, `IF-SENS-*` |
| Civil relief cargo release (`CARGO`) | Airborne/payload | Under-airframe relief cargo attachment, mass/CG and lock/latch sensors, dedicated release actuator, physical safe/arm interlock, release feedback; no weapon/effector connection | `IF-CARGO-*` |

## 4. Allocation across computing domains

| Function | Primary domain | Safety/authority note |
| :--- | :--- | :--- |
| Sensor acquisition/validity | FCC | Invalid/stale data is marked and isolated |
| State estimation/fusion and uncertainty index | FCC | Publishes `nav.*` with covariance and validity |
| Situational picture and traffic DAA vector | MMC | Uses fused state; advisory/command authority depends on VLOS/BVLOS configuration |
| Flight management (leg, 4D ETA, energy, altitude/speed/trim) | MMC | Sends flight-intent/desired commands to FCC; FCC enforces envelope |
| Geofence/altitude-corridor containment | MMC proposes, FCC enforces | Hard limits and containment priority are enforced in the FCC safety gate |
| Guidance, control, envelope protection, transition | FCC | Deterministic fixed-rate execution; saturation/limit handling |
| Landing manager and go-around/divert decision | FCC (with MMC mission context) | Pad/obstacle/wind/precision lock checks; go-around/divert can override approach |
| Mission phase, sub-task priority, sensor allocation | MMC | Requests only; cannot bypass FCC limits |
| Autonomy level, HITL/HOTL authority, approval countdown | MMC + operator, enforced by FCC | FCC accepts commands only from valid authority state |
| Failsafe trigger arbitration and backup plan | FCC (execution), MMC (policy/display) | FCC has final authority to execute safe state |
| Payload/cargo quality and lock monitoring | MMC | Civil payload/cargo monitoring; reports lock/mass/CG/actuator status; no direct release command port (release only via the UoP-CARGO/HITL gate) |
| Friendly drop-zone verification and operator confirmation | MMC + operator | Pre-briefed site ID/geofence + RTK + visual marker + operator confirmation; unknown is not friendly |
| Civil relief cargo release | FCC safety gate + dedicated actuator | HITL two-step approval, release envelope, occupancy/lock/health interlocks, physical safe/arm; fail-closed; no weapon/effector path |
| Logging/telemetry/evidence | MMC + GCS | UTC time, config hash, event IDs |
| Manual takeover/flight termination | FCC/MT | Highest priority, independent of mission traffic |

## 5. End-to-end data flow

```mermaid
flowchart LR
    S[Sensors] --> SI[SENSOR-IO]
    SI --> EST[EST-NAV / SIT-AWARE]
    SI --> HM[HEALTH]
    EST --> FM[FLIGHT-MGR]
    EST --> GNC[GNC / ENVELOPE PROTECTION]
    EST --> HM
    MISSION[MISSION / AUTONOMY] --> FM
    FM --> GNC
    GNC --> ACT[IO-ACT / SAFETY GATE]
    LAND[LANDING MANAGER] --> ACT
    SANITY[HSS WATCHDOG] --> ACT
    MT[MANUAL TAKEOVER / TERMINATION] --> ACT
    HM --> FAIL[FAILSAFE MANAGER]
    FAIL --> GNC
    FAIL --> LAND
    FAIL --> MISSION
    GNC --> AUDIT[LOG / TELEMETRY]
    MISSION --> AUDIT
    HM --> AUDIT
    AUDIT --> HMI[HMI-GW -> GCS]
    HMI --> MISSION
    SENS --> DZ[DROPZONE verifier]
    DZ --> CARGO[CARGO release manager / HITL gate]
    CARGO --> ACT
    CARGO --> AUDIT
```

## 6. Operating modes and state ownership

Flight phase and authority state machines are specified in [flight_state_machine.md](../state-machines/flight_state_machine.md). Key architectural rules:

- **Flight phase** is owned by the mission/phase manager with FCC concurrence for safety-critical transitions. The FCC may force `GO_AROUND`, `DIVERT`, `RTB`, `EMERGENCY_LAND`, or `TERMINATED` regardless of mission intent.
- **Authority mode** (`HITL`, `HOTL`, `MANUAL_TAKEOVER`) is displayed and logged. Any transition to `MANUAL_TAKEOVER` or `TERMINATED` is latched until explicit reset/release under procedure.
- **Arming interlock** requires valid configuration, mass/CG, sensor/health, geofence/corridor, landing-site data, datalink/GCS status, and an explicit operator approval where HITL is configured.
- **Transition interlock** requires mode preconditions, energy/health, actuator availability, and a state-estimate/uncertainty threshold.

## 7. Failure and degradation behaviour

| Failure / condition | Primary response | Architectural owner |
| :--- | :--- | :--- |
| IMU/GNSS/baro/pitot/mag invalid or stale | Mark invalid, fuse remaining valid sensors, report degraded mode; if state estimate invalid, enter configured failsafe/hover/landing/termination policy | FCC / `UoP-EST-NAV` / `UoP-HEALTH` |
| GNSS loss/RTK loss | Continue with fused inertial/air-data/visual/radar aiding as available; degrade precision landing; go-around/divert if landing lock fails | FCC / `UoP-EST-NAV` / `UoP-LAND` |
| Actuator saturation/jam | Limit commands, detect fault, abort transition or go-around/landing; select lowest-risk action | FCC / `UoP-GNC` / `UoP-HEALTH` |
| Datalink/GCS loss | Start link-loss timer; execute deterministic hold/RTB/landing backup plan; continue logging | FCC / `UoP-FAILSAFE`; MMC not required for execution |
| MMC failure/freeze | FCC continues safe flight/failsafe with last valid requests within timeout; watchdog reports MMC failure; operator/local plan triggers RTB/landing | FCC / HSS |
| FCC deadline miss/watchdog | HSS gates outputs to defined safe state, records fault, alerts operator if link available | HSS |
| Pad unsafe (occupancy/obstacle/wind/precision lock fail) | Go-around or divert; do not continue landing | FCC / `UoP-LAND` |
| Energy reserve breach / weather limit | Early RTB/divert; geofence/corridor containment has priority | `UoP-FAILSAFE` / `UoP-FMS` / FCC gate |
| Friendly drop zone unrecognised/low confidence/mismatched | Release inhibited fail-closed; hold/replan/RTB; operator alerted; never guess friendly | `UoP-DROPZONE` / cargo release gate / operator |
| Cargo lock/mass/CG invalid or drop area occupancy unknown | Release inhibited; hold or return; cargo treated as not releasable | `UoP-CARGO` / FCC gate / `UoP-HEALTH` |
| Release actuator jam or feedback mismatch | Latch release state, inhibit further actuation, log fault, assess post-release flight configuration | FCC gate / `UoP-CARGO` / `UoP-HEALTH` |
| Release executed / mass-CG shift | Update mass/CG/energy and envelope, adjust control/trim, log telemetry, prohibit second release until reset/new approval | FCC / `UoP-GNC` / `UoP-CARGO` |
| Operator manual takeover or test termination | Override/terminate per procedure; deterministic actuator safing; confirmation/status shown | FCC / `MT` path |
| Invalid configuration/mass-CG | Block arming/take-off; display cause and required correction | FCC / `UoP-VEH-MGR` |

## 8. Safety boundary and excluded interfaces

- No weapon/effector/SMS/LAR/targeting component, signal, command, or test harness exists.
- The only release function is the dedicated **civil relief cargo** path governed by ADR-0002: friendly drop-zone verification, authenticated HITL two-step approval, release-envelope/occupancy/lock/health interlocks, and a physical safe/arm interlock. It is not connected to or reusable for a weapon/effector.
- The FCC safety gate is the only path to actuator/release commands; manual takeover and flight termination have priority over mission/autonomy requests, and cargo release is fail-closed on any invalid or unknown condition.
- This architecture is a design baseline, not a certification claim. The eventual hardware/software mapping must be validated through FMEA/FTA, HIL, and Iron Bird tests with an industry partner.

## 9. Deployment view and toolchain note

The domain allocation above is logical. A representative physical deployment is one FCC flight computer, one mission computer, a safety supervisor/watchdog, a sensor suite, actuator controllers, a datalink radio, and a GCS. Actual hardware selection is deferred to the industry-partner phase; no hardware has been procured or tested in this baseline.

Native MATLAB/Simulink is not installed/licensed locally and certified ARINC 653/DO-178C/FACE toolchains are not installed (see [toolchain report](../../11-configuration-and-toolchain/toolchain-verification/toolchain_report.md)); GNU Octave 8.4.0 executes MATLAB-compatible `.m` cross-checks. P2 artefacts are specifications; P5 adds FACE/IMA/DO-178C project profiles, MAVLink/ROS 2 status adapters and evidence, while certified target implementation and verification remain P8/P9.
