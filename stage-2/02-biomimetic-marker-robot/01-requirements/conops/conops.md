# Concept of Operations (CONOPS)

- **Project:** Stage 2 / 02 — Autonomous Biomimetic Marker Robot
- **Baseline:** P1 (2026-12-18)
- **Status:** Initial civil/industrial baseline; numerical platform parameters are confirmed in P3.
- **Scope decision:** [ADR-0001](../../00-program-management/decisions/ADR-0001-product-scope-and-safety-boundary.md) and [ADR-0002](../../00-program-management/decisions/ADR-0002-visible-recoverable-marker-payload.md)

## 1. Purpose

This CONOPS defines how the autonomous biomimetic marker robot is deployed, supervised, constrained, and verified. The robot is a single industrial product — a six-legged (hexapod) walking machine in the 20–30 cm, 1–2 kg class — that carries and places **visible, recoverable, non-hazardous marker stakes and/or sensor nodes** at surveyed, geofenced, operator-approved sites.

The product is intended for civil and industrial missions such as visible perimeter/boundary marking, critical-infrastructure and industrial-site monitoring, mapping, environmental monitoring, and disaster-response support. It is **not** a mine, a mine-laying system, a booby trap, or a weapon system. It carries **no mine, no explosive, no pyrotechnic, no incendiary, and no hidden or injury-causing metal debris**, and it has no weapon, effector, targeting, or engagement interface. Markers are deliberately high-visibility and recoverable; placement is logged and human-approved.

The programme is sized as a single product baseline, not a mandatory 100-unit swarm. Multiple units may be operated together only as independent products, each with its own identity, keys, and mission log.

## 2. Platform concept

- **Configuration:** six legs, three actuated joints per leg (18 degrees of freedom), with a rigid lightweight chassis that houses the battery, dual-processor avionics, sensors, and a removable payload cassette. A wheel-leg hybrid is not in the baseline; it may only be considered through a P2 trade study that preserves every mobility, safety, and payload requirement.
- **Envelope and mass:** body ≤ 300 mm × 250 mm × 180 mm (stowed), ground clearance ≥ 40 mm, total mass 1.0–2.0 kg including a full payload; payload mass 20–30 % of total mass.
- **Locomotion:** statically stable walking with a tripod or adaptive gait; step/obstacle ≥ 100 mm, slope ≥ 20°, gap ≥ 120 mm, narrow passage ≥ 250 mm; nominal speed 0.3 m/s.
- **Payload:** 6–12 visible marker stakes or sensor nodes in individually addressed cassette cells. The release mechanism is non-pyrotechnic (normally closed, spring-biased latch held by a low-power electromagnetic actuator, optional low-energy SMA trigger). One marker is released per placement; no second release path exists.
- **Onboard energy:** rechargeable Li-ion/Li-Po pack with battery management system (BMS), 45–90 min active mission and ≥ 72 h low-power standby; sensor nodes use an industrial primary lithium cell with ≥ 30 days standby.
- **Avionics:** deterministic real-time MCU (STM32H7 class) for motor control, gait, sensor fusion, energy monitoring, and the payload safety interlock; an application SoC/NPU (Jetson Orin Nano or i.MX8 class) for perception, SLAM, and planning. The SoC has no direct actuator or payload authority.
- **Navigation:** GNSS/RTK when available; VIO plus 3D LiDAR or ToF SLAM for GNSS-denied operation; leg odometry; IMU and joint sensors; obstacle sensing within 0.1–3.0 m.
- **Recovery:** the robot returns to its launch point or a pre-approved safe point on mission completion, low energy, link loss, localization loss, or critical fault; if return is not feasible it safe-stops and beacons with payload locks closed.
- **Markers/sensor nodes:** high-visibility orange and/or retro-reflective, ≥ 200 mm above ground when placed, blunt, sealed, recoverable by hand tool, with a unique ID. Sensor nodes optionally form a low-power mesh/beacon network for civil monitoring; they carry no energetic material other than a sealed primary cell.

## 3. Operational scenarios

| ID | Scenario | Summary | Primary human role |
| :--- | :--- | :--- | :--- |
| OPS-SCN-01 | Visible boundary/perimeter marking | Follow a surveyed route and place high-visibility marker stakes at 1–10 m spacing (configured) along a property, reserve, construction, or critical-site boundary; log every site | Operator loads the site list/geofence, verifies the route, approves each placement (or enables a pre-authorised allowlist), can hold/RTH/E-stop at any time |
| OPS-SCN-02 | Industrial/infrastructure monitoring | Place recoverable sensor nodes at pre-surveyed measurement points around a plant or utility corridor; retrieve nodes at mission end | Operator selects site list, confirms sensor-node IDs and placement approvals, monitors telemetry/health |
| OPS-SCN-03 | Disaster-response area marking | In a partially mapped or damaged area, mark a safe corridor or hazard boundary with visible markers for human responders; later recover markers if safe | Operator supervises, approves sites within the geofence, stops the mission on changing conditions |
| OPS-SCN-04 | GNSS-denied inspection/mapping | Operate inside a building, tunnel, pipe gallery, or rubble area using VIO/LiDAR/ToF SLAM; map, avoid obstacles, and mark route nodes if planned | Operator monitors map/pose confidence, approves placements, holds/RTH/E-stops on drift or obstacle uncertainty |
| OPS-SCN-05 | Payload recovery | Navigate back to previously logged marker/sensor-node locations, confirm identity, and recover nodes with a hand tool | Operator authorises return-to-site navigation; a trained technician performs recovery |

All scenarios assume the robot remains inside its configured operational envelope, geofence, and approved site list. No scenario permits covert placement, harmful debris, or use outside civil/industrial marking and monitoring.

## 4. Operational domain

- **Deployment:** manual placement and activation by a trained operator at a surveyed launch point. Air drop, throw deployment, or vehicle-mounted dispensing are not part of the baseline; any such deployment requires a separate safety case and change control.
- **Terrain:** compacted soil, gravel, rubble, grass, slopes up to 20°, steps up to 100 mm, narrow passages ≥ 250 mm. Deep mud, deep water, loose sand dunes, and fire/smoke environments are outside the baseline unless a later phase demonstrates otherwise.
- **Environment:** IP67 when closed; operating temperature −20 °C to +55 °C; storage −30 °C to +70 °C; humidity up to 95 % non-condensing. Rain, dust, and low light are supported within these limits; external MIL-STD-810H-method tests are planned, not claimed.
- **Lighting:** day and night/low-light operation using visible navigation/status lights, camera illumination within eye-safe limits, and high-visibility markers. There is no camouflage, stealth, or emission-evasion mode.
- **Navigation environment:** GNSS/RTK with degraded operation under GNSS loss, multipath, or sensor faults; indoor GNSS-denied VIO/LiDAR/ToF SLAM; obstacle/person detection within the configured sensing range.
- **Communications:** encrypted command/telemetry link; radio band, output power, and duty cycle comply with the spectrum approval of the deployment country. Link loss invokes a deterministic failsafe without requiring continuous connectivity.
- **Site validity:** sites are surveyed points or operator-confirmed coordinates inside the geofence and outside no-go zones. Sites are pre-loaded as a versioned site list with unique IDs and expected marker/sensor-node types.
- **People and animals:** the robot shall not contact people or animals. Obstacle/person detection triggers avoidance or stop; a person entering the safety clearance causes an immediate stop.

## 5. Roles and human authority

| Role | Responsibilities |
| :--- | :--- |
| Operator / remote supervisor | Supervises the mission from the operator station, loads and confirms the site list/geofence, approves each placement with two-step HITL confirmation (or enables a pre-approved allowlist under HOTL), monitors health/battery/link/tamper, can hold, RTH, or trigger emergency stop at any time |
| Mission planner | Builds the route, site list and spacing, geofence/no-go zones, payload plan (marker vs sensor-node cells), energy reserve, launch/return point, and radio/key configuration |
| Field safety lead | Approves the operating area, risk assessment, weather/terrain limits, exclusion zone, and stop-work criteria; holds authority to halt field activity |
| Maintainer / recovery technician | Performs pre-mission inspection (structure, fasteners, seals, battery, payload cassette, marker IDs), reloads cassette, recovers markers/nodes, and verifies return-to-service |
| Authority / partner (external) | Owns airspace/land/spectrum/EMC/machinery-safety approvals, insurance, and site access; not replaced by this baseline |

Authority model:

- **Human-in-the-loop (HITL):** the robot stops at each placement site and waits for an authenticated two-step operator approval before releasing one marker. Approval expires after a configured countdown (default 30 s); expiry is default-deny.
- **Human-on-the-loop (HOTL):** the robot navigates automatically within the approved route/geofence while the operator monitors and may inhibit, hold, RTH, or emergency-stop. For batch missions, a pre-authorised site allowlist may permit placement after every interlock passes, but the operator can inhibit at any time.
- **Authority transfer/reclaim:** explicit, visible, and time-bounded; ambiguous or invalid authority is resolved to safe stop, never to release.
- **Emergency stop:** a physical button on the robot and an operator-station command independently cut motor power, keep payload locks closed, and require a deliberate local reset.

## 6. Normal mission flow

1. **Pre-mission:** charge/insert battery, inspect structure/fasteners/seals, load marker or sensor-node cassette, verify marker IDs and payload count, load configuration/site list/geofence/keys, check tamper state, calibrate sensors, confirm operating area and weather limits.
2. **Arm:** physically arm the payload interlock with the key/guard switch after the robot is in the approved launch area; software validates configuration, payload cell map, geofence, localization, BMS, and health; invalid state blocks arming.
3. **Transit:** navigate along the waypoint route to the first site, adapting gait to terrain and avoiding obstacles/persons while staying inside the geofence.
4. **Site arrival and verification:** stop in a stable stance at the site; verify site ID/geofence, position error ≤ 0.15 m, terrain slope/clearance, absence of obstacles/people within the clearance zone, and payload cell presence/lock. Unknown or mismatched sites are skipped and reported, never treated as valid.
5. **Approval and placement:** request HITL two-step approval (or check the pre-authorised allowlist and operator enable state in batch mode); on valid approval and all interlocks, release exactly one marker; confirm release by cell sensor; log site ID, timestamp, pose, marker ID, operator ID, and approval; update payload count/mass.
6. **Continue or return:** proceed to the next site; on mission completion, low energy reserve, link loss, localization loss, geofence breach, or critical fault, stop placement and return to home or the nearest approved safe point.
7. **Recovery and shutdown:** at the launch/return point, disarm the physical interlock, verify payload count, export logs/evidence, inspect for damage, and place the robot in safe storage. Placed markers remain visible and are later recovered by a field team if required.

## 7. Placement and failsafe concept

- **Single placement gate:** the state machine defined in ADR-0002 is the only path to release. It is fail-closed on any missing, stale, ambiguous, or unverifiable condition: site ID/geofence, position tolerance, terrain/clearance, cell presence, physical interlock, HITL approval, authority/link, health, and stationary stance.
- **One marker per release:** each release consumes one cell, is confirmed by a presence sensor, and latches out that cell. Re-arming is required before the next placement; a mismatch enters `FAULT_LOCKED` and requires service reset.
- **Physical safe/arm:** the release actuator power rail is unpowered unless the physical key/guard switch is armed; software cannot bypass it. A test-isolation mode blocks release during ground tests.
- **Safe stop:** on critical fault, watchdog timeout, E-stop, or loss of the application SoC, motor power is removed, actuators are de-energised or braked safely, payload locks remain closed, and the state is indicated and logged.
- **Watchdog and independence:** the real-time MCU supervises the application SoC and its own deadlines with an independent watchdog; the SoC cannot directly drive motors or the release actuator.
- **Link loss:** after a configured timeout (default 10 s) the robot stops placement, then returns to home/safe point if localization and energy permit; otherwise it safe-stops and beacons. Payload locks remain closed.
- **Localization loss:** divergence or low confidence stops motion, aborts placement, and triggers re-localisation/RTH or safe stop.
- **Geofence/no-go:** predicted breach causes stop and containment with priority over mission completion.
- **Energy:** reserve floor and worst-case return-energy check trigger RTH before the floor is reached; BMS limits block arming/mission outside safe charge/discharge/temperature windows.
- **Anti-tamper:** enclosure intrusion detection zeroizes keys and safe-locks actuators/payload within 1 s, logs and reports the event; there is no energetic or destructive response.
- **Environment/seal:** open payload bay, water ingress detection, or out-of-range temperature blocks mission and placement.
- **People/animals:** obstacle/person detection triggers avoidance or stop; emergency stop is automatic within 0.15 m clearance.

## 8. External interfaces

Physical and logical interfaces are finalized in P2 (architecture and ICD). The baseline concept includes:

- **Mechanical:** six legs with joint actuators/encoders, foot contact/force sensing, payload cassette with cell-presence/lock sensors, physical key/guard arm switch, E-stop button, recovery/lift handle, sealed enclosure.
- **Power:** rechargeable smart battery pack with BMS, charge connector, power distribution and protection, payload actuator rail switch.
- **Sensing:** IMU, joint encoders/current sensors, foot contact/force sensors, camera(s), 3D LiDAR or ToF depth sensor, optional GNSS/RTK, optional ultrasonic/ToF proximity sensors, temperature/seal/tamper sensors.
- **Actuation:** 18 leg joint actuators (brushless DC or coreless DC with gearbox and encoder), optional payload latch actuator (electromagnetic, low-energy SMA option), status/navigation LEDs and audible beeper.
- **Payload:** individually ID'd visible marker stakes or sensor nodes; cell-presence and lock feedback; no energetic components.
- **Communications:** encrypted command/telemetry radio link to the operator station; optional low-power sensor-node beacon/mesh (separate from the robot safety link); no covert/stealth modes.
- **Ground:** operator station (map, telemetry, approvals, hold/RTH/E-stop), battery charger, maintenance/test fixture, recovery hand tool.

## 9. Assumptions, limitations, and open decisions

- Numerical performance targets (mass, payload, endurance, obstacle class, temperature limits, radio range, EMC limits) are baseline targets to be confirmed with analysis and prototypes in P3–P9. They are requirements, not demonstrated results.
- The baseline is an engineering reference and design baseline. No physical prototype, HIL bench, environmental chamber test, EMC test, spectrum approval, or field trial has been executed; these are planned for later phases and external partners.
- "Industrial-grade" in this repository means an auditable V-model, material/manufacturing process definition, DFM/DFA rules, traceability, and external-validation plan. It does not claim a certified or mass-production-ready product.
- The radio band and output power depend on national spectrum rules and are finalized in P2; the 500 m nominal range is a design target, not a measured result.
- Air deployment, wheel-leg hybrid locomotion, sensor-node mesh networking, and advanced self-recovery are open design options; none is in the baseline until accepted through change control.
- The original "defense line / minefield replacement" use case is explicitly outside the scope of this project. Any use of visible markers for safety, perimeter, or civil monitoring must be lawful, visible, logged, recoverable, and non-injurious.
- Explicitly out of scope: mines, explosives, pyrotechnics, concealed or injury-causing metal pieces, covert placement, weapon/effector/targeting/engagement functions, autonomous placement without human approval, and destructive anti-tamper.
