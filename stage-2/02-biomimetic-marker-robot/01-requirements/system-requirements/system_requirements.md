# System Requirements Specification (SRS)

- **Baseline:** P1 (2026-12-18)
- **Scope:** Autonomous, unarmed, civil/industrial biomimetic marker and sensor-node robot (see [ADR-0001](../../00-program-management/decisions/ADR-0001-product-scope-and-safety-boundary.md) and [ADR-0002](../../00-program-management/decisions/ADR-0002-visible-recoverable-marker-payload.md)).
- **Verification methods:** A = analysis, I = inspection/review, S = simulation (MIL/SIL/Monte Carlo or reference model), T = test (bench/HIL/environmental/field), D = demonstration.
- **Status:** Baseline targets for P2-P12. Numerical limits are design requirements to be confirmed with analysis, prototype, and external tests; they are not demonstrated results.

All system requirements are traceable to software requirements (SWR) and safety requirements (SAF) in the [traceability matrix](../../00-program-management/traceability/traceability_matrix.csv). The boundary is non-negotiable: no mine, explosive, pyrotechnic, hidden/injury-causing metal piece, weapon, effector, targeting, engagement, or covert-placement function is permitted (SYS-OPS-006, SAF-001).

## Mechanical/Kinematics

| ID | Requirement | Verification |
| :--- | :--- | :--- |
| SYS-MEC-001 | The robot shall use a six-legged (hexapod) biomimetic chassis with three actuated joints per leg (18 degrees of freedom) capable of statically stable walking on uneven, gravel/rubble, and narrow terrain; a wheel-leg or quadruped variant may replace this baseline only through a P2 trade study and change control that preserves every mobility, safety, and payload requirement. | I, S, T |
| SYS-MEC-002 | The robot body envelope shall be at most 300 mm x 250 mm x 180 mm in stowed configuration with ground clearance of at least 40 mm; total mass including a full marker payload shall be 1.0-2.0 kg, with payload mass equal to 20-30% of total mass. | A, I, T |
| SYS-MEC-003 | The robot shall traverse a step or obstacle of at least 100 mm within 3 s, a slope of at least 20 degrees, a gap of at least 120 mm, and a narrow passage of at least 250 mm; nominal walking speed shall be at least 0.3 m/s with a configured maximum of 0.6 m/s. | S, T |
| SYS-MEC-004 | Load-bearing structure shall use 7075-T6 aluminium and/or carbon-fibre composite with positive-locked fasteners and impact-damping features; the robot shall survive a 0.5 m drop onto a rigid surface across six orientations and ten consecutive drop cycles without loss of function, loose fasteners, or injury-causing debris. | A, T |
| SYS-MEC-005 | The payload mechanism shall be non-pyrotechnic (normally-closed spring-biased latch held by a low-power electromagnetic actuator, optional low-energy SMA trigger), carry 6-12 visible markers or sensor nodes, retain the payload under 10 g rms vibration and 30 g shock, and release one unit at a time with zero launch recoil in any body orientation. | A, S, T |
| SYS-MEC-006 | Each marker or sensor node shall be high-visibility (orange and/or retro-reflective), stand at least 200 mm above ground when placed, have a blunt non-injuring geometry, contain no explosive, incendiary, pyrotechnic, or energetic material, and be removable by hand with a simple tool. | I, T, D |

## Power/Energy

| ID | Requirement | Verification |
| :--- | :--- | :--- |
| SYS-PWR-001 | The robot shall use a replaceable rechargeable Li-ion or Li-Po battery pack with a battery management system (BMS); sensor nodes shall use a sealed industrial primary lithium cell (Li-SOCl2 or equivalent) sized for at least 30 days standby. | A, I, T |
| SYS-PWR-002 | The robot shall complete at least 45 min and up to 90 min of active mission with a full payload and at least 20% energy reserve, and shall support at least 72 h low-power standby with scheduled or radio wake; each sensor node shall support at least 30 days standby. | A, S, T |
| SYS-PWR-003 | The BMS shall provide overcharge, over-discharge, overcurrent, short-circuit, and cell-temperature protection with SoC/SoH telemetry; charging shall be inhibited outside 0-45 degrees C and discharge outside -20 to +55 degrees C. | S, T |
| SYS-PWR-004 | The power distribution shall provide at least 20% margin for worst-case continuous mission load and peak actuator current, and shall place payload locks closed and actuators in a safe state on brownout or power loss. | A, S, T |

## Avionics/Embedded

| ID | Requirement | Verification |
| :--- | :--- | :--- |
| SYS-AVN-001 | The avionics shall use a dual-processor architecture: a deterministic real-time MCU (STM32H7 class) with an independent watchdog for motor control, gait, sensor fusion, payload interlock, and safety, plus an application SoC/NPU (Jetson Orin Nano or NXP i.MX8 class) for perception, SLAM, and planning; the application SoC shall have no direct actuator or payload authority and its loss shall trigger safe stop. | I, S, T |
| SYS-AVN-002 | Motor drivers, power converters, digital lines, and RF lines shall be isolated, filtered, shielded, and grounded to meet MIL-STD-461-style design targets (CE102, RE102, CS114, CS116, RS103 applicability matrix) defined in P2; compliance shall not be claimed until an external EMC test is executed. | A, I, T |
| SYS-AVN-003 | Electronics shall use conformal-coated PCB assemblies, locked connectors, IP67 enclosure sealing when closed, ESD and reverse-polarity protection, and boot-time verification of firmware and configuration checksums and versions. | I, T |

## Perception/Autonomy

| ID | Requirement | Verification |
| :--- | :--- | :--- |
| SYS-AUT-001 | The robot shall localize without GNSS using visual-inertial odometry (VIO) and 3D LiDAR or ToF SLAM with relative drift of at most 2% of path length and loop-closure error of at most 0.10 m in a mapped 20 m x 20 m test environment, fusing GNSS/RTK when valid. | S, T |
| SYS-AUT-002 | The gait controller shall adapt step height, phase, and body posture to terrain slope, slip, and obstacle contact using IMU, joint, and foot-force feedback; it shall maintain at least three stance legs on slopes up to 20 degrees and detect/recover from foot slip or a single stuck leg within 2 s. | S, T |
| SYS-AUT-003 | The robot shall detect static and dynamic obstacles within 0.1-3.0 m, avoid or stop with at least 0.20 m clearance while moving, and command an emergency stop when an obstacle or person is within 0.15 m. | S, T |
| SYS-AUT-004 | Before each placement, the site verifier shall confirm the planned site ID and geofence match, a position error of at most 0.15 m relative to the surveyed site, terrain slope of at most 15 degrees with a free clearance zone, and visual or operator confirmation; unknown, mismatched, or low-confidence sites shall be rejected fail-closed. | S, T, D |
| SYS-AUT-005 | The mission planner and executive shall support waypoint routes, a versioned site list with 1-10 m configurable spacing, no-go zones/geofence, payload plan and energy-feasibility check; the robot shall navigate autonomously under HOTL supervision and require HITL approval (or an enabled pre-authorised allowlist) for every placement. | S, T |
| SYS-AUT-006 | On link loss for more than 10 s, low energy reserve, localization loss, or critical fault, the robot shall stop placement and execute a deterministic hold, return-to-home, or safe-stop-and-beacon action based on localization, energy, and health; payload locks shall remain closed throughout the failsafe. | S, T |

## Communication/Security

| ID | Requirement | Verification |
| :--- | :--- | :--- |
| SYS-COM-001 | The command and telemetry link shall use authenticated encryption (AES-256-GCM or an approved equivalent), per-device keys, sequence counters, replay protection, key rotation/revocation, and CRC-protected frames over a license-compliant sub-GHz or 2.4 GHz frequency-hopping radio whose band and power are finalized in P2 subject to spectrum approval. | S, T |
| SYS-COM-002 | Telemetry shall report pose, health, battery SoC, payload count and lock state, release status, and link health at least every 0.5 s, with command acknowledgement latency of at most 500 ms at a nominal open-field range of at least 500 m, while keeping burst duty cycle within approved limits. | S, T |
| SYS-COM-003 | The robot shall detect enclosure tamper or intrusion, zeroize cryptographic keys, safe-lock payload and actuators within 1 s, log and report the event on next contact, and require an authorised service reset; no self-destruct, energetic, or destructive response is permitted. | S, T |
| SYS-COM-004 | The product shall be visibly identifiable and non-covert: markers are high-visibility, status/navigation lights are visible, no camouflage, stealth, or emission-evasion feature is implemented, radio EIRP and duty cycle remain within approved limits, and every placement is logged with geolocation, marker ID, operator ID, and approval. | I, T, D |

## Environmental

| ID | Requirement | Verification |
| :--- | :--- | :--- |
| SYS-ENV-001 | With the payload bay closed, the robot shall meet IP67 (dust-tight and water immersion at 1 m for 30 min), operate at -20 to +55 degrees C, store at -30 to +70 degrees C, and operate at up to 95% non-condensing humidity. | T |
| SYS-ENV-002 | The robot shall be designed and qualified against applicable MIL-STD-810H methods including Method 516.8 shock, 514.8 vibration, 506.6 rain, and 509.7 salt fog; compliance shall be claimed only after external laboratory testing. | A, T |
| SYS-ENV-003 | Night and low-light operation shall be supported with visible status/navigation lights, high-visibility markers, and eye-safe camera/ToF illumination (IEC 62471 risk group 1 or lower for accessible light); night operation shall not rely on covert or infrared-only marking. | I, T, D |

## Payload/Placement

| ID | Requirement | Verification |
| :--- | :--- | :--- |
| SYS-PAY-001 | The payload cassette shall carry 6-12 individually identified markers or sensor nodes (20-30% of total mass) and report per-cell ID, presence, lock state, and release confirmation. | I, S, T |
| SYS-PAY-002 | Placement shall use the single fail-closed gate in ADR-0002 and require simultaneously: verified site/geofence within 0.15 m, clear clearance zone, present locked target cell, deliberately armed physical interlock, authenticated HITL two-step approval (or active pre-authorised allowlist under HOTL), valid authority/link, no critical fault, and stationary stance within the placement limits; any invalid or unknown condition shall inhibit release. | I, S, T |
| SYS-PAY-003 | Each release shall dispense exactly one cell, confirm release by a cell-presence sensor within a configured timeout, update payload count and mass estimate, latch out the released cell, and require re-arming before another release; an unconfirmed or mismatched release shall enter a latched safe fault requiring service reset. | S, T |
| SYS-PAY-004 | Markers and sensor nodes shall carry a unique visible ID, be recoverable with a hand tool, include no explosive, incendiary, pyrotechnic, or energetic component, and have a documented return-to-service inspection after recovery. | I, T, D |

## Operations/HMI

| ID | Requirement | Verification |
| :--- | :--- | :--- |
| SYS-OPS-001 | A physical emergency-stop button on the robot and an operator-station stop command shall cut motor power within 200 ms, keep payload locks closed, and indicate safe-stop; recovery shall require a deliberate local reset, and an independent watchdog shall place outputs in a safe state on deadline or component failure. | S, T |
| SYS-OPS-002 | The operator station shall display map/route/sites, robot pose, payload count/lock, battery, link health, camera view, and prioritised alerts, and shall provide two-step HITL placement approval in at most two actions and five seconds, plus hold, return-to-home, and emergency stop in at most two actions and three seconds. | S, D |
| SYS-OPS-003 | Configuration, calibration, site list, geofence, cryptographic material, and firmware shall be schema-validated, range-checked, versioned, and checksummed before arming; an invalid or incompatible configuration shall block arming and placement. | I, T |
| SYS-OPS-004 | The robot shall log UTC-timestamped telemetry, health, approvals, placements, tamper events, failsafe actions, and configuration hashes with unique IDs into a critical-preserving buffer, and export them for V&V traceability with at least 72 h of mission log retention. | S, T |
| SYS-OPS-005 | The design baseline shall define an industrial manufacturing and quality tree (metal machining, sheet/composite, polymer 3D printing, PCB/PCBA, assembly, calibration, inspection) with DFM/DFA rules and lot/serial traceability for safety-critical parts and payload cells. | A, I |
| SYS-OPS-006 | The baseline shall contain no mine, explosive, incendiary, pyrotechnic actuator, concealed injury-causing debris, weapon, effector, targeting, engagement, or covert-placement interface, and no second release path; a boundary audit at every phase gate shall confirm this exclusion. | I, A |
