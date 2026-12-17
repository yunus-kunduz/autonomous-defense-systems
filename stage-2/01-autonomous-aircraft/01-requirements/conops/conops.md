# Concept of Operations (CONOPS)

- **Project:** Stage 2 / 01 — Autonomous Hybrid VTOL Aircraft
- **Baseline:** P1 (2026-12-16)
- **Status:** Initial civil/industrial baseline; numerical platform parameters are finalized in P3.

## 1. Purpose

This CONOPS defines how the unarmed hybrid VTOL aircraft is operated, supervised, constrained, and verified. The aircraft combines vertical take-off and landing with wing-borne cruise so that it can operate from prepared vertiports or compact pads while retaining fixed-wing range and efficiency.

The product is intended for civil and industrial missions such as BVLOS cargo/logistics, inspection, mapping, environmental monitoring, and search-and-rescue support. It is not a weapon system and has no weapon, effector, SMS, targeting, or firing interface.

## 2. Platform concept

- **Configuration:** fixed-wing lift plus VTOL propulsion with a controlled transition corridor between hover and wing-borne flight.
- **Flight phases:** ground/preflight, VTOL take-off, transition to wing-borne flight, cruise/loiter, payload mission, transition to hover, approach/landing, go-around/divert, RTB, emergency landing, and terminated.
- **Energy:** battery and/or fuel state is tracked with an energy/range estimate, reserve floor, and early-return logic. The exact architecture is configuration-controlled and finalized in P3.
- **Recovery:** prepared vertiport/pad with RTK-GNSS and/or visual-marker precision positioning; landing is aborted or diverted when pad occupancy, obstacle, wind/gust, or confidence criteria fail.

## 3. Operational scenarios

| ID | Scenario | Summary | Primary human role |
| :--- | :--- | :--- | :--- |
| OPS-SCN-01 | BVLOS cargo/logistics | Programmed route from pad A to pad B; 4D ETA monitoring; energy reserve and wind compensation; precision landing; return/divert on degraded conditions | Remote pilot/operator supervises, approves HITL actions, can override or terminate |
| OPS-SCN-02 | Corridor inspection | Route along an energy/transport corridor; camera/LiDAR payload quality monitoring; geofence/altitude-corridor compliance; obstacle/terrain alerting | Operator monitors payload quality and approves replanning |
| OPS-SCN-03 | Mapping/survey | Survey legs with overlap/quality signal and wind/turbulence/noise-aware profile where configured | Operator monitors mission progress and sensor allocation |
| OPS-SCN-04 | Search-and-rescue support | Fused situational picture, traffic/terrain/weather awareness, datalink-loss backup, safe RTB/landing | Operator coordinates; system provides situational awareness only |
| OPS-SCN-05 | Disaster-relief cargo drop | Relief cargo under the airframe; aircraft verifies a pre-briefed friendly drop zone (RTK + visual fiducial/marker + operator confirmation) and releases only with HITL two-step approval in the release envelope; post-release mass/CG is updated | Operator confirms zone identity, clear area, and release approval; can inhibit/abort at any time |

All scenarios assume the aircraft remains within its configured operational envelope, geofence, and approved airspace/altitude corridor.

## 4. Operational domain

- **Airspace/operations:** VLOS and BVLOS modes as configured and approved; altitude-corridor and geofence limits are data-driven and validated before flight.
- **Launch/recovery:** prepared pads/vertiports with surveyed approach/departure surfaces; pad occupancy and wind/gust limits are checked before landing.
- **Relief drop zones:** pre-briefed friendly site ID/geofence with known RTK coordinates and a visual fiducial/marker or equivalent zone marker; release is permitted only in the configured relief-delivery phase/envelope and when the drop area is verified clear. Unknown or unverified zones are never treated as friendly.
- **Weather/environment:** wind, gust, turbulence, temperature, density, precipitation, and visibility limits are configuration parameters; exceeding limits causes a warning, envelope/route adjustment, or abort/RTB/divert decision.
- **Navigation environment:** GNSS/RTK with degraded operation under GNSS loss, multipath, or sensor faults; camera/LiDAR/radar obstacle and terrain sensing; ADS-B/Remote ID traffic awareness.
- **Communications:** encrypted command-and-control datalink and GCS link-health scoring; loss of link invokes an autonomous backup plan that does not depend on continuous connectivity.
- **Night/lighting and beyond-line-of-sight:** permitted only when the configuration, payload, and regulatory approval for the specific operation allow it.

## 5. Roles and human authority

| Role | Responsibilities |
| :--- | :--- |
| Remote pilot / operator | Supervises mission, monitors fused situational picture, approves HITL actions including civil cargo release, confirms friendly drop-zone identity and clear area, can inhibit release, request RTB/divert, override, or trigger flight termination when required |
| Mission planner | Builds route/4D plan, geofence, altitude corridor, payload plan, energy reserve, and landing alternates |
| Safety/test conductor (ground/field tests) | Holds test-card authority, governs manual takeover and flight termination, stops test on safety boundary breach |
| Maintainer | Verifies configuration, payload/cargo lock, sensor calibration status, and system health before release to flight |
| Observer(s) | Maintain visual/airspace watch and report traffic/obstacle/weather changes when required by the operation |

Authority model:

- **Human-in-the-loop (HITL):** the system pauses at an approval gate and waits for operator approval for listed actions.
- **Human-on-the-loop (HOTL):** the system executes within its autonomy envelope and the operator may intervene, override, or terminate.
- **Authority transfer/reclaim:** always explicit, visible, and time-bounded; an ambiguous or invalid authority state is resolved to a safe state rather than continuing silently.
- **Intervention countdown:** during an approval/override window, the operator sees the remaining time and the system's default action if the window expires.

## 6. Normal mission flow

1. **Preflight:** load configuration, verify weight/balance and cargo/payload lock, sensor/health checks, geofence/route validation, weather/wind limits, landing-site status, datalink/GCS health.
2. **Arm and take-off:** confirm authority mode and approval list; execute VTOL take-off within envelope; monitor energy and health.
3. **Transition to wing-borne flight:** enter the validated transition corridor; abort to hover if envelope, actuator, or state-estimate criteria fail.
4. **Cruise and mission:** track active leg, cross-track error, heading error, 4D ETA; update 360-degree situational picture; replan on weather/traffic/obstacle/geofence/energy triggers.
5. **Relief cargo drop (when planned):** arrive at the pre-briefed friendly drop zone; verify site ID/geofence, RTK position, visual fiducial/marker quality, and drop-area occupancy; the operator confirms zone identity and clear area; request HITL two-step release approval; if all interlocks are valid, release cargo, update mass/CG/energy and envelope, and log release telemetry. If any cue is unknown/invalid, release is inhibited and the aircraft holds, replans, or returns.
6. **Transition and approach:** transition to hover at the recovery area; align to pad, check occupancy/obstacles/wind/gust, track glide slope; go around or divert if confidence or limits fail.
7. **Touchdown and shutdown:** record touchdown telemetry; confirm landing and safe state; log evidence and configuration hash.

## 7. Safety and failsafe concept

- **Envelope protection:** commands outside approved airspeed/altitude/attitude/load/transition limits are limited or rejected; protection flags are shown to the operator.
- **Geofence and altitude corridor:** predicted breaches trigger warning and containment/RTB logic; containment has priority over mission completion.
- **Detect and Avoid (DAA):** traffic/obstacle alerts produce guidance and separation vectors; autonomous manoeuvre authority is explicitly configured and reported in VLOS/BVLOS mode.
- **Datalink loss:** the system enters a deterministic backup plan (hold, RTB, or land at a pre-approved site) based on phase, energy, health, geofence, and risk; the operator is notified on link restoration.
- **Energy reserve:** an early-return trigger occurs before the reserve floor; landing/divert sites are selected with reserve margin.
- **Health and faults:** sensors, actuators, power, and structure are monitored; invalid/stale data is isolated and the affected function degrades explicitly.
- **Manual takeover and flight termination:** integrated for test and emergency use; for field tests, an independent manual-takeover switch and flight-termination unit are part of the test-safety chain.
- **Cargo release safety:** release is fail-closed and requires a verified friendly drop zone, clear/known drop area, valid release envelope, valid cargo lock/mass/CG, authenticated HITL two-step approval, valid authority/datalink, and no critical health fault. A physical safe/arm interlock and dedicated test isolation prevent unintended release; a released state latches until reset and new approval.
- **Safe landing policy:** on unrecoverable faults the system selects the safest available option (go-around, divert, controlled landing, or termination) within geofence/airspace constraints.

## 8. External interfaces

Physical/logical interfaces are detailed in the [ICD](../../02-architecture/interfaces/ICD.md):

- Sensors: IMU, GNSS/RTK, barometer, pitot/airspeed, magnetometer, camera, LiDAR, weather/obstacle radar, ADS-B/Remote ID.
- Actuators/vehicle: propulsion, tilt/rotor or VTOL propulsion, control surfaces, landing gear, flaps, brakes.
- Payload: civil camera/LiDAR data-quality status, relief cargo lock/latch and release-actuator feedback, mass/CG and drop-zone verification. Civil cargo release is permitted only through the HITL/interlock path; there is no weapon/effector release or activation path.
- Communications: encrypted datalink with GCS, telemetry/command, link-health score; remote ID.
- Ground: operator station, test equipment, manual takeover, flight-termination unit.

## 9. Assumptions, limitations, and open decisions

- Numerical performance targets (mass, payload, endurance, cruise speed, ceiling, wind limits) are not fixed in this CONOPS; they are configuration parameters to be set with the product owner and validated in P3.
- This baseline is not certified and does not claim hardware or flight-test completion.
- Real BVLOS flight requires regulatory/airspace/spectrum approvals, an approved safety case, trained operators, and insurance; project artefacts prepare the evidence package but do not replace approvals.
- Open decisions for P3/P6: exact hybrid propulsion architecture, energy source, actuator set, sensor suite selection, vertiport/landing-site assumptions, and operational weather limits.
- Explicitly out of scope: weapon/effector integration, SMS/target data, LAR/fire envelopes, autonomous targeting/engagement, combat MUM-T, and firing/activation outputs.
