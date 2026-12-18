# Software Requirements

- **Baseline:** P1 (2026-12-18)
- **Scope:** Real-time embedded safety/control firmware, perception/SLAM/planning software, operator station, diagnostics, and verification tooling for the biomimetic marker robot.
- **Implementation target:** deterministic C11 (or MISRA-aligned C subset) on the real-time MCU for safety/control/payload interlocks; Python and C++ reference models/tooling where appropriate; the application SoC runs perception/planning but has no direct actuator or payload authority.
- **Boundary:** software shall not implement mine, explosive, pyrotechnic, weapon, effector, targeting, engagement, covert-placement, or second release-path functions (SWR-PAY-004, SWR-OPS-004).

Every software requirement is linked to one or more parent SYS requirements in the [traceability matrix](../../00-program-management/traceability/traceability_matrix.csv).

## Architecture, configuration, and logging

| ID | Requirement | Parent SYS | Verification |
| :--- | :--- | :--- | :--- |
| SWR-ARC-001 | Software components shall communicate through typed, versioned interfaces with explicit units, ranges, validity, timestamps, and timeout behaviour. | SYS-AVN-001, SYS-OPS-003 | I, T |
| SWR-ARC-002 | Real-time control firmware shall run under a fixed-rate deterministic scheduler (for example 200 Hz leg control and 50 Hz supervisor) with deadline monitoring and an independent watchdog; missed deadlines or a frozen component shall place outputs in the defined safe state. | SYS-AVN-001, SYS-OPS-001 | T, A |
| SWR-ARC-003 | Configuration, calibration, site-list, and cryptographic material loading shall be schema-validated, range-checked, version-checked, and checksummed before arming; invalid, corrupted, or incompatible data shall block arming and placement. | SYS-OPS-003, SYS-AVN-003 | T, S |
| SWR-ARC-004 | The logging component shall record UTC-timestamped telemetry, events, approvals, placements, tamper events, and configuration hashes with unique IDs in a fixed-capacity critical-preserving buffer, detect loss or corruption, and export evidence. | SYS-OPS-004, SYS-COM-003 | S, T |

## Avionics and embedded platform

| ID | Requirement | Parent SYS | Verification |
| :--- | :--- | :--- | :--- |
| SWR-AVN-001 | Motor-drive and power-control firmware shall monitor current, voltage, and temperature, apply safe PWM slew/edge-rate and switching coordination for EMI control, provide safe non-releasing EMC test modes, and reject invalid firmware or configuration images at boot. | SYS-AVN-002, SYS-AVN-003 | I, T |

## Locomotion and motor control

| ID | Requirement | Parent SYS | Verification |
| :--- | :--- | :--- | :--- |
| SWR-CTL-001 | The gait and kinematics component shall generate a statically stable tripod or adaptive gait, solve inverse kinematics for all 18 joints within position/velocity/torque limits, and stabilize body pose on uneven terrain. | SYS-MEC-001, SYS-MEC-003, SYS-AUT-002 | S, T |
| SWR-CTL-002 | Motor control shall enforce joint position, velocity, current, and temperature limits, implement closed-loop joint control, and disable or safely brake actuators on fault, watchdog timeout, E-stop, or application-SoC loss. | SYS-AVN-001, SYS-MEC-002, SYS-OPS-001 | S, T |
| SWR-CTL-003 | Terrain adaptation shall use IMU, joint, and foot-force feedback to adjust step height, phase, and body posture and shall detect and recover from foot slip or a single stuck leg within 2 s or enter safe stop. | SYS-AUT-002, SYS-MEC-003 | S, T |
| SWR-CTL-004 | Fault detection shall isolate motor, encoder, IMU, current, or leg faults, degrade gait or safe-stop as configured, and publish health status to the supervisor, logging, and operator station. | SYS-AUT-002, SYS-OPS-001, SYS-AVN-001 | S, T |

## Perception and localization

| ID | Requirement | Parent SYS | Verification |
| :--- | :--- | :--- | :--- |
| SWR-EST-001 | The localization component shall fuse IMU, leg odometry, camera VIO, and LiDAR/ToF data (and GNSS/RTK when valid) into a pose and velocity estimate with covariance and a confidence index, and shall detect localization divergence. | SYS-AUT-001, SYS-AUT-004 | S, T |
| SWR-EST-002 | The SLAM component shall build and maintain a map with loop closure and bounded drift, report map/pose quality, and trigger re-localisation or failsafe on localization loss. | SYS-AUT-001, SYS-AUT-006 | S, T |
| SWR-EST-003 | Obstacle detection shall detect static and dynamic obstacles, people, and animals within 0.1-3.0 m, publish occupied/clear status and clearance distance with timestamps and validity, and support emergency stop within 0.15 m. | SYS-AUT-003, SYS-ENV-003 | S, T |

## Mission planning and autonomy

| ID | Requirement | Parent SYS | Verification |
| :--- | :--- | :--- | :--- |
| SWR-AUT-001 | The mission planner shall validate the waypoint route, site list and spacing, geofence/no-go zones, payload plan, and energy feasibility before mission start, and shall replan, skip, or return to home when the plan becomes infeasible. | SYS-AUT-005, SYS-AUT-006 | S, T |
| SWR-AUT-002 | The site verifier shall combine planned site ID and geofence, localization pose, terrain slope/clearance, and visual or operator confirmation into a site confidence and shall reject unknown, mismatched, stale, or low-confidence sites fail-closed. | SYS-AUT-004, SYS-PAY-002 | S, T |
| SWR-AUT-003 | The navigation executive shall follow the approved route under HOTL supervision, stop in a stable stance at each site for approval, enforce geofence containment and return-to-home with priority over mission completion, and shall not command release directly. | SYS-AUT-005, SYS-AUT-006 | S, T |
| SWR-AUT-004 | The autonomy mode manager shall report active mode and authority, handle HITL/HOTL transfer and reclaim, enforce approval countdown with default-deny on expiry, honour hold, return-to-home, and E-stop, and reject invalid authority states. | SYS-OPS-002, SYS-AUT-005, SYS-PAY-002 | S, T |

## Payload software and placement gate

| ID | Requirement | Parent SYS | Verification |
| :--- | :--- | :--- | :--- |
| SWR-PAY-001 | The payload manager shall track every marker/sensor-node cell ID, presence, lock state, arming interlock, and release feedback, publish payload count and health, and reject unknown, duplicate, or inconsistent cell state; high-visibility and recovery IDs shall match the loaded cell map. | SYS-PAY-001, SYS-PAY-004, SYS-MEC-006 | S, T |
| SWR-PAY-002 | The single placement gate shall implement SAFE_LOCKED -> ARM_REQUESTED -> ARMED -> APPROVAL_PENDING -> RELEASE_READY -> RELEASED with DENIED and FAULT_LOCKED states and all ADR-0002 interlocks; any missing, stale, ambiguous, or invalid input shall deny release. | SYS-PAY-002, SYS-AUT-004 | S, T |
| SWR-PAY-003 | The release output stage shall energize at most one cell actuator only in RELEASE_READY, confirm release by the cell-presence sensor within the configured timeout, update count and mass estimate, latch the cell out, and enter FAULT_LOCKED on mismatch or timeout. | SYS-PAY-003, SYS-OPS-001 | S, T |
| SWR-PAY-004 | Payload software shall contain no pyrotechnic or energetic actuator driver, no hidden or test-only release mode, and no second release path; the physical release actuator rail shall be energizable only through the guarded arm switch and the single gate. | SYS-OPS-006, SYS-MEC-005, SYS-PAY-004 | I, S, T |

## Communication and cyber-security

| ID | Requirement | Parent SYS | Verification |
| :--- | :--- | :--- | :--- |
| SWR-COM-001 | The datalink shall provide authenticated encryption (AES-256-GCM or an approved equivalent), per-device keys, nonces/counters, replay protection, key rotation and revocation, and CRC protection; unauthorised, stale, or replayed commands shall be rejected and logged. | SYS-COM-001, SYS-COM-002 | S, T |
| SWR-COM-002 | The link manager shall compute a link-health score, select hopping channels, apply burst and low-duty telemetry limits, detect link loss, and invoke the deterministic failsafe after the configured timeout. | SYS-COM-002, SYS-AUT-006 | S, T |
| SWR-COM-003 | The anti-tamper component shall detect enclosure intrusion, zeroize keys and safe-lock payload and actuators within 1 s, log and report the event, and require an authorised service reset; it shall not trigger any destructive action. | SYS-COM-003, SYS-AUT-006 | S, T |
| SWR-COM-004 | The telemetry and operator interface shall expose pose, health, SoC, payload/lock state, placement status, link health, and tamper/fault events, enforce configured EIRP and duty-cycle limits, and provide no covert, camouflage, or emission-evasion mode. | SYS-COM-004, SYS-ENV-003, SYS-COM-002, SYS-MEC-006 | I, S, T |

## Power and energy management

| ID | Requirement | Parent SYS | Verification |
| :--- | :--- | :--- | :--- |
| SWR-PWR-001 | The battery manager shall read BMS voltage, current, cell temperature, SoC, and SoH, enforce charge/discharge limits, inhibit arming or mission outside limits, and publish battery health to the supervisor and operator. | SYS-PWR-001, SYS-PWR-003, SYS-PWR-004 | S, T |
| SWR-PWR-002 | The power/energy manager shall estimate remaining mission time using the battery and load model, trigger a reserve warning and return-to-home before the floor, and manage low-power standby and scheduled wake. | SYS-PWR-002, SYS-PWR-004, SYS-AUT-006 | A, S |
| SWR-PWR-003 | The brownout/power-loss supervisor shall hold payload locks closed, stop actuators, save critical log records, and enter a safe state before battery cut-off. | SYS-PWR-004, SYS-OPS-001 | S, T |

## Environmental and structural monitoring

| ID | Requirement | Parent SYS | Verification |
| :--- | :--- | :--- | :--- |
| SWR-ENV-001 | The environmental/envelope manager shall monitor temperature, seal/ingress, payload-bay closure, and battery limits, inhibit arming and placement outside limits, and log every exceedance. | SYS-ENV-001, SYS-ENV-002, SYS-PWR-003 | S, T |
| SWR-STR-001 | Structure-health software shall record impact/drop events and joint overload, run pre-mission self-tests of leg, seal, interlock, and sensor status, and block arming when damage or missing critical hardware is detected. | SYS-MEC-004, SYS-OPS-006, SYS-ENV-001 | S, T |

## Operator interface and diagnostics

| ID | Requirement | Parent SYS | Verification |
| :--- | :--- | :--- | :--- |
| SWR-OPS-001 | The operator station shall display map, route, sites, robot pose, payload count/lock, battery, link, health, camera, and prioritised alerts; request two-step HITL placement approval with countdown; and execute hold, return-to-home, and emergency stop within two actions and three seconds. | SYS-OPS-002, SYS-AUT-005 | S, D |
| SWR-OPS-002 | The health/fault manager shall aggregate motor, encoder, IMU, power, communication, tamper, seal, and application-SoC faults, prioritise safety-critical alerts, and command safe-stop, hold, or return-to-home according to the fault policy. | SYS-OPS-001, SYS-AVN-001, SYS-ENV-001 | S, T |
| SWR-OPS-003 | The diagnostics and production interface shall export serial/lot, firmware version and hash, calibration status, self-test results, and service logs for traceability, incoming/acceptance test, and field service. | SYS-OPS-005, SYS-OPS-004 | I, T |
| SWR-OPS-004 | The software baseline shall not expose excluded operations; a boundary scan of identifiers, interfaces, and build artefacts shall confirm the absence of mine, explosive, pyrotechnic, weapon, effector, targeting, engagement, and covert-placement functions and of any second release path. | SYS-OPS-006, SYS-MEC-005 | I, A |
