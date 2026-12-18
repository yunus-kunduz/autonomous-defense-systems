# System Architecture (P2 / PDR)

- **Baseline:** P2 (2026-12-18)
- **Status:** Architecture baseline for PDR; preliminary design, not qualified hardware
- **Scope:** Complete system context, decomposition, runtime and safety architecture for the unarmed civil/industrial biomimetic marker robot
- **Related:** [ADR-0001](../../00-program-management/decisions/ADR-0001-product-scope-and-safety-boundary.md), [ADR-0002](../../00-program-management/decisions/ADR-0002-visible-recoverable-marker-payload.md), [ADR-0003](../../00-program-management/decisions/ADR-0003-architecture-baseline-and-safety-partition.md)

## 1. Purpose and boundary

This document defines the P2 system architecture that allocates the 36 system requirements, 33 software requirements, and 23 safety requirements from P1 to hardware and software components. The design is a single industrial-grade product: an unarmed, six-legged, 18-DOF biomimetic robot that places visible, recoverable, non-hazardous marker stakes and/or sensor nodes at surveyed, geofenced, operator-approved sites.

The safety boundary from ADR-0001 and ADR-0002 is fixed: no mine, explosive, incendiary, pyrotechnic actuator, hidden or injury-causing debris, weapon, effector, targeting/engagement function, covert placement, destructive anti-tamper, or second release path exists in this architecture. Payload release is possible only through the single fail-closed placement gate owned by the real-time MCU and gated in hardware by a physical arm switch.

All budgets, kinematics, thermal values, and interface limits in P2 are analytical allocations. They are inputs to P3/P4/P5/P8 verification and are not test evidence. No compliance or qualification claim is made.

## 2. Architecture drivers and constraints

| Driver | Source | Architectural consequence |
| :--- | :--- | :--- |
| Hexapod 6 × 3 DOF, statically stable on uneven terrain, 100 mm step, 20° slope, 120 mm gap, 250 mm passage | SYS-MEC-001, SYS-MEC-003 | Six leg modules with three actuators, decoupled coxa/femur/tibia kinematics, alternating tripod gait, force/contact sensing per foot |
| ≤ 300 × 250 × 180 mm stowed body, ≥ 40 mm ground clearance, 1–2 kg, payload 20–30% | SYS-MEC-002 | Compact 7075-T6 chassis with carbon-fibre leg links; 8-cell nominal cassette; 2.0 kg allocation with 0.45 kg payload (22.5%) |
| Sealed IP67, −20…+55 °C, rain/salt-fog, shock/vibration | SYS-ENV-001, SYS-ENV-002 | Gasketed enclosures, breather membrane, conformal-coated PCBA, conduction-based thermal paths, no active fan |
| Non-pyrotechnic latch, retained under 10 g rms / 30 g shock, zero-recoil, one cell per release | SYS-MEC-005, SYS-PAY-001, SYS-PAY-003 | Normally-closed spring latch held by low-power electromagnetic actuator, one-hot driver per cell, presence/lock sensors, bounded pulse ≤ 1.0 s and ≤ 0.5 A |
| Single fail-closed placement gate with physical arm switch and HITL/HOTL approval | SYS-PAY-002, SYS-PAY-003, SYS-OPS-001 | Hardware arm-switch AND gate on latch rail, MCU-only gate state machine, independent E-stop contactor, no software path around the gate |
| Dual processor: real-time MCU + application SoC; SoC has no actuator/payload authority | SYS-AVN-001, SYS-OPS-003 | Split MCU/SoC boards, typed CRC-framed IPC, 10 Hz heartbeat GPIO, MCU owns all safety outputs |
| 45–90 min active, ≥ 72 h standby, sensor nodes ≥ 30 days | SYS-PWR-001, SYS-PWR-002 | 6S1P 3.0 Ah pack, eco/nominal/high modes, low-power standby; primary Li-SOCl2 cell for sensor nodes |
| GNSS-denied localization and obstacle/person detection | SYS-AUT-001, SYS-AUT-003, SYS-AUT-004 | Camera + 3D LiDAR/ToF + IMU + leg odometry + GNSS/RTK on SoC; independent proximity ring on MCU |
| Encrypted link, replay protection, tamper zeroization and safe-lock | SYS-COM-001, SYS-COM-003 | AES-256-GCM link manager on MCU, per-device keys, always-powered tamper domain with backup cell |
| MIL-STD-461-style EMC targets, manufacturing and DFM/DFA | SYS-AVN-002, SYS-OPS-005 | Shielding/filtering/grounding rules, process tree and preliminary DFM/DFA plan |

## 3. System context

```text
                         +---------------------------+
                         |   Operator station (HMI)  |
                         |  HW-OPSTATION, CMP-HMI    |
                         +-------------+-------------+
                                       | encrypted RF link (ICD-028..030)
                                       v
+------------------+        +------------------------+        +----------------------+
| Satellite GNSS/  | <----> |   ROBOT (2.0 kg)       | <----> | Terrain, obstacles,  |
| RTK (aiding)     |  UART  |  MCU + SoC + 6 legs    | sensing| people, site markers |
+------------------+        +-----------+------------+        +----------------------+
                                        | visible placement (single gate)
                                        v
                         +-------------------------------+
                         | Visible marker stake /        |
                         | sensor node (recoverable)     |
                         +-------------------------------+
        Charger / service PC --- USB-C/service UART ---> robot (no release without fixture/auth)
```

External entities: operator (mission planning, HITL approval, HOTL supervision, hold/RTH/E-stop), operator station, GNSS/RTK constellation, terrain and dynamic obstacles, placed markers/sensor nodes, charger/service tooling, and the radio regulatory environment. The robot never receives target designation or engagement data; its only mission inputs are waypoint routes, a versioned site list, geofences/no-go zones, and payload cell manifests.

## 4. Hardware decomposition

| Component | Name | Primary responsibility | Key requirements |
| :--- | :--- | :--- | :--- |
| HW-CHASSIS | 7075-T6 chassis, covers, seals | Primary structure, sealed enclosure, heat spreader, mounting datums | SYS-MEC-002, SYS-MEC-004, SYS-ENV-001, SYS-ENV-002 |
| HW-LEG | Six leg modules | Coxa/femur/tibia links, bearings, compliant feet with contact/force sensing | SYS-MEC-001, SYS-MEC-003, SYS-MEC-004, SYS-AUT-002 |
| HW-ACTUATORS | 18 joint actuators + 6 leg controllers | Coreless BLDC, planetary gearbox, magnetic encoder, current/temperature sensing, CAN-FD node | SYS-MEC-001, SYS-MEC-003, SYS-AUT-002, SYS-OPS-001 |
| HW-PAYLOAD | Payload cassette and latch array | 8 nominal (6–12 supported) cells, normally-closed latches, one-hot drivers, presence/lock/ID sensors, arm switch | SYS-MEC-005, SYS-MEC-006, SYS-PAY-001..004 |
| HW-MARKER | Visible marker stake / sensor node | High-visibility, blunt, ≥ 200 mm above ground, hand-tool recoverable, unique ID; sealed sensor-node variant | SYS-MEC-006, SYS-PAY-004, SYS-COM-004 |
| HW-BATT | 6S1P Li-ion pack + BMS | 66.6 Wh nominal, 15 A continuous / 30 A peak BMS, temperature sensing, fuse, sealed connector | SYS-PWR-001..004 |
| HW-POWER | Power distribution board | Input protection, motor contactor, latch rail AND gate, isolated 5 V/3.3 V/12 V rails, EMI filtering, rail telemetry | SYS-PWR-004, SYS-AVN-002, SYS-AVN-003, SYS-PAY-002 |
| HW-ESTOP | E-stop and safety loop | Dual-channel hardware loop, independent watchdog, contactor driver; removes motor power ≤ 200 ms | SYS-OPS-001, SYS-AVN-001 |
| HW-MCU | Real-time MCU board | STM32H7-class MCU, secure element, independent watchdog, CAN-FD ×6, SPI/I2C/UART, non-volatile log | SYS-AVN-001, SYS-AVN-003, SYS-OPS-001, SYS-OPS-003 |
| HW-SOC | Application SoC module | Jetson Orin Nano / i.MX8-class perception, SLAM, planning; thermally coupled to chassis | SYS-AVN-001, SYS-AUT-001, SYS-AUT-003, SYS-AUT-005 |
| HW-RADIO | License-compliant radio module | Encrypted command/telemetry link, antenna, duty-cycle/EIRP limited by configuration | SYS-COM-001, SYS-COM-002, SYS-COM-004 |
| HW-SENSORS | Sensor suite | IMU, encoders, foot force, camera, LiDAR/ToF, GNSS/RTK, independent proximity ring, environment/seal sensors | SYS-AUT-001..004, SYS-ENV-001, SYS-ENV-003, SYS-COM-003 |
| HW-TAMPER | Tamper domain | Enclosure intrusion switches, tamper accelerometer, always-on backup cell | SYS-COM-003 |
| HW-OPSTATION | Operator station | Rugged tablet/PC, encrypted link adapter, charger, service/test fixture, HMI | SYS-OPS-002, SYS-COM-002, SYS-OPS-004 |

The detailed allocation of every component to SYS, SWR, and SAF IDs is in [component_traceability.csv](../traceability/component_traceability.csv).

## 5. Software and runtime decomposition

Software components and their processor/domain ownership are listed in the [software architecture](../software-architecture/software_architecture.md). The runtime split is:

- **Real-time MCU (safety and actuation domain):** `CMP-SAFE`, `CMP-MOTOR`, `CMP-GAIT`, `CMP-EST`, `CMP-MODE`, `CMP-PAY`, `CMP-LINK`, `CMP-SEC`, `CMP-PWR`, `CMP-ENV`, `CMP-FAULT`, `CMP-CFG`, `CMP-LOG`, `CMP-HAL`, `CMP-IPC`, `CMP-DIAG`.
- **Application SoC (advisory perception and planning domain):** `CMP-PER`, `CMP-PLAN`, `CMP-SITE`, `CMP-NAV` (proposal functions), and perception/SLAM parts of `CMP-EST`. Results are advisory inputs over the CRC-framed IPC bridge; the MCU is SPI master and validates every request against its own limits and interlocks.
- **Operator station:** `CMP-HMI` mirrors state, requests missions, presents two-step HITL approval, and sends hold/RTH/E-stop; it has no direct path to the latch rail.
- **Verification/tooling:** `CMP-AUDIT` runs in host CI and validates traceability, architecture, state machines, and boundary exclusions.

## 6. Operating modes, authority, and state machines

State machines are defined normatively in [state_machines.json](../state-machines/state_machines.json) and described in [state-machines.md](../state-machines/state-machines.md):

1. **Single placement gate (SM-PG-001):** `SAFE_LOCKED -> ARM_REQUESTED -> ARMED -> APPROVAL_PENDING -> RELEASE_READY -> RELEASED`, with `DENIED` and `FAULT_LOCKED`. The gate requires all release interlocks simultaneously, selects exactly one cell one-hot, applies a bounded pulse, confirms removal within 2.0 s, logs the event, latches the cell out, and requires a fresh arm request for any next release. There is no bypass, test-only release command, or second release path.
2. **Mission, mode and authority (SM-MA-001):** `BOOT`, `SELF_TEST`, `IDLE_SAFE`, `PREFLIGHT`, `ARMED_MISSION`, `NAVIGATING`, `SITE_STOPPED`, `PLACING`, `HOLD`, `RETURNING`, `MISSION_COMPLETE`, `STANDBY`, `SAFE_STOP`, `FAULT`, `SERVICE`. HITL uses two-step approval with a default 30 s countdown and default-deny on expiry; HOTL pre-authorised allowlists require an active allowlist, operator enable, no inhibit, and all release interlocks. The mission state machine cannot energise the latch rail.
3. **Terrain-adaptive tripod gait (SM-GAIT-001):** `GAIT_DISABLED`, `GAIT_STAND`, `GAIT_SWING_A`, `GAIT_STANCE_B`, `GAIT_SWING_B`, `GAIT_STANCE_A`, `GAIT_ADAPT`, `GAIT_SLIP_RECOVERY`, `GAIT_STUCK_RECOVERY`, `GAIT_INSTABILITY_STOP`, `GAIT_SAFE_LOWER`, `GAIT_FAULT`. Tripod A = {FL, RL, MR}, tripod B = {FR, RR, ML}; at least three legs stay in stance during any swing, static margin ≥ 30 mm, slip/stuck recovery within 2 s, and E-stop/watchdog/SoC loss/tamper reach `GAIT_FAULT`.

## 7. Safety architecture

Safety is implemented as independent layers so that no single software, sensor, link, or SoC failure can cause unsafe motion or release:

| Layer | Mechanism | Fail-safe action | Requirements |
| :--- | :--- | :--- | :--- |
| L1 — Mechanical | Normally-closed spring-biased payload latches; bounded stored energy; blunt markers | Latches close and hold payload when de-energised; no launch recoil | SYS-MEC-005, SAF-001, SAF-003, SAF-004 |
| L2 — Hardware power | Fuse, BMS protection FETs, main motor contactor in dual-channel E-stop loop, independent watchdog | Removes motor power ≤ 200 ms; latch rail stays unpowered on fault | SYS-OPS-001, SYS-PWR-004, SAF-007, SAF-009 |
| L3 — Hardware payload gate | Physical key/guard arm switch in series (AND gate) with MCU latch-enable line; one-hot pulse limiter ≤ 1.0 s, ≤ 0.5 A | Latch rail cannot energise in SAFE or on MCU/software failure; only one cell can be selected | SYS-PAY-002, SAF-002, SAF-003, SAF-008 |
| L4 — Real-time safety supervisor | Fixed-rate supervisor, deadline/watchdog monitoring, `CMP-SAFE`/`CMP-FAULT`, E-stop/limit handling | Enters `SAFE_STOP`/`FAULT`/`GAIT_FAULT`, clears drivers, keeps latches closed | SYS-AVN-001, SAF-007, SAF-009, SAF-010, SAF-021 |
| L5 — Single placement gate | `CMP-PAY` state machine with continuous interlock evaluation, two-step HITL/default-deny, fail-closed guards, release confirmation and latch-out | Denies on any missing/stale/invalid input; `FAULT_LOCKED` on unconfirmed release or mismatch; service reset only | SYS-PAY-002, SYS-PAY-003, SAF-001..005, SAF-013, SAF-016 |
| L6 — Mission autonomy and link | Mission/authority state machine, geofence containment, link-loss timeout 10 s, site verifier, obstacle stop | Hold, return-to-home, or safe-stop with locks closed; no placement during failsafe | SYS-AUT-004..006, SYS-COM-002, SAF-006, SAF-011, SAF-023 |
| L7 — Cyber/tamper | Authenticated encryption, secure boot, tamper domain, key zeroization, service auth | Tamper zeroizes keys, safe-locks actuators/payload, enters `FAULT`/`FAULT_LOCKED` within 1 s; non-destructive | SYS-COM-001, SYS-COM-003, SAF-014, SAF-015, SAF-022 |
| L8 — Energy and environment | BMS protection, reserve thresholds, thermal derating, seal/ingress monitoring | Return-to-home or safe-stop before reserve exhaustion; arming inhibited outside limits | SYS-PWR-003, SYS-ENV-001, SAF-006, SAF-012, SAF-018 |

### 7.1 Single release path invariant

Only the transition `APPROVAL_PENDING -> RELEASE_READY -> RELEASED` in `CMP-PAY` can energise a cell actuator. The transitions into `RELEASE_READY` and `RELEASED` are reachable only along the linear chain from `SAFE_LOCKED`. No global transition enters `RELEASE_READY` or `RELEASED`. The application SoC, operator station, mission state machine, and service tooling have no latch-driver interface. The hardware AND gate requires the physical arm switch to be in ARMED; placing it in SAFE removes latch rail power in hardware from every state.

### 7.2 Test isolation

Production and service test modes replace the payload cell with a non-marking test fixture or external load. In test-isolation mode the cell drivers are disabled unless the test fixture is detected and authenticated; no test command can bypass the single placement gate. This is an architectural requirement for P5/P8 implementation; no test command exists in the ICD.

## 8. Failure behaviour matrix

| Failure / condition | Detection | Immediate response | Resulting state | Recovery |
| :--- | :--- | :--- | :--- | :--- |
| E-stop pressed (local or remote command) | Dual-channel hardware loop; MCU event | Motor contactor opens ≤ 200 ms, latch rail disabled, locks closed | SM-MA `SAFE_STOP`, gait `GAIT_FAULT`, gate closed | Local reset, E-stop released, self-test |
| Independent watchdog timeout / MCU hang | Hardware watchdog | Motor power removed, latch rail de-energised, latches stay closed | Hardware safe state; after reset `SELF_TEST` | Local reset and self-test |
| Application SoC loss or heartbeat missing | 10 Hz heartbeat GPIO + IPC watchdog; 300 ms window | Stop motion, locks closed, safe-stop | SM-MA `SAFE_STOP`; placement denied | Local reset/self-test; SoC reboot does not arm |
| Link loss > 10 s | Link manager loss counter | Stop placement; if feasible return-to-home with valid localization/energy and locks closed; else safe-stop with beacon when link permits | `RETURNING` or `SAFE_STOP` | Re-link does not auto-arm; operator resumes or resets |
| Localization invalid or divergent | Estimator covariance/validity, sensor consistency | Stop walking in stable stance; no placement; RTH if feasible, else safe-stop | `HOLD`/`RETURNING`/`SAFE_STOP` | Re-localize or operator recovery; site must re-verify |
| Low energy reserve | BMS SoC/voltage/current + energy model | Stop placement; return-to-home if feasible, else safe-stop | `RETURNING`/`SAFE_STOP` | Charge at launch/safe point |
| Battery overcurrent/over-voltage/under-voltage/over-temperature | BMS protection + independent hardware limits | BMS opens discharge FET, robot stops motion, locks closed | `SAFE_STOP`/`FAULT` | Cool/charge; service check |
| Obstacle/person within 0.15 m | Independent proximity safety ring on MCU | Emergency stop motion; no release | `HOLD`/`SAFE_STOP` | Clear zone and resume/reset |
| Foot slip or stuck leg | Foot force/IMU/joint error within 2 s | Freeze swing, recover or safely lower body; gates closed | `GAIT_SLIP_RECOVERY` / `GAIT_STUCK_RECOVERY` / `GAIT_SAFE_LOWER` | Fresh walk command after stable stance |
| Actuator joint limit/over-temperature/stall | Encoder, current, temperature, deadline | Disable/brake affected joint; stop gait | `GAIT_FAULT`/`SAFE_STOP` | Fault cause cleared, local reset, self-test |
| Seal breach / water ingress / bay open | Ingress, humidity, seal, bay-closure sensors | Inhibit arming and placement; if moving, stop safely and RTH/SAFE_STOP | `DENIED`/`SAFE_STOP` | Service inspection and seal service |
| Tamper or enclosure intrusion | Always-powered intrusion switches and accelerometer | Zeroize keys, safe-lock actuators and payload, log, report on next contact | SM-MA `FAULT`, gate `FAULT_LOCKED` | Authorised service reset only |
| Unconfirmed release / extra cell removed / latch fault | Per-cell presence and lock sensors within 2.0 s | Terminate pulse, disable latch rail, latch fault | Gate `FAULT_LOCKED` | Authorised service reset and cell-map re-verification |
| Radio jamming or corrupt frames | Link-health score, CRC/auth failures, timeout | Reject frames; link-loss failsafe after 10 s; no release on degraded link | `RETURNING`/`SAFE_STOP` | Re-establish authenticated link |
| Operator hold or inhibit | Authenticated command | Stop walking in stable stance / deny placement | `HOLD` / gate `DENIED` | Operator resume or RTH |
| Geofence breach or predicted breach | Planner + MCU containment check | Contain/return with priority over mission completion; placement denied | `RETURNING`/`SAFE_STOP` | Operator review |

## 9. Key architectural interfaces and budgets

- **ICD:** 33 signals and interfaces are controlled in [icd_signals.csv](../icd/icd_signals.csv) and summarized in [icd.md](../icd/icd.md), covering power, interlock, CAN-FD joint control, SPI/I2C sensors, IPC, radio, operator commands, telemetry, logging, and status indicators.
- **Mass budget:** 2.0 kg total, 1.55 kg dry, 0.45 kg payload (22.5%); chassis 0.18 kg, actuators 0.45 kg, leg structure 0.18 kg, avionics 0.27 kg, battery 0.30 kg, cassette 0.08 kg, seals/misc 0.09 kg. Allocations are aggressive and tracked in RISK-003/RISK-026.
- **Energy budget:** 66.6 Wh pack, 53.28 Wh usable (80% depth of discharge), 20% reserve = 42.62 Wh mission energy. Eco 27.0 W → 94.7 min, nominal 41.9 W → 61.0 min, high 55.9 W → 45.8 min; 72 h standby at 0.12 W → 8.64 Wh (within 20% reserve). See [preliminary_budgets.md](../budgets/preliminary_budgets.md).
- **Thermal budget:** 0.22 m² effective enclosure area, ~14.5 W/m²K combined natural convection and radiation, ~0.313 K/W surface resistance; 27/41.9/55.9 W gives ~8.5/13.1/17.5 K rise. At +55 °C ambient, sustained dissipation conflicts with the +55 °C battery discharge limit; hot-ambient derating and OA-01 apply.
- **EMC:** applicability matrix covers 13 MIL-STD-461-style methods; all applicable tests are `PLANNED_NOT_EXECUTED`; no compliance claim.

## 10. Requirement traceability and open items

Every component in [component_traceability.csv](../traceability/component_traceability.csv) is linked to at least one SYS requirement; the set of components covers all 36 SYS, 33 SWR, and 23 SAF IDs. State-machine guards cite the release interlocks required by ADR-0002 and SAF-002/SAF-003/SAF-004/SAF-005/SAF-013/SAF-016. Interface coverage is validated against the ICD CSV and the component inventory.

Open actions carried into P3/P4:

- **OA-01 (thermal/requirements):** resolve the boundary overlap between SYS-ENV-001 (+55 °C operation) and SYS-PWR-003 (discharge inhibited outside −20…+55 °C) via P4 thermal analysis, BMS threshold definition or requirement clarification/ECR; no hot-ambient compliance claim until closed.
- **OA-02 (mass):** confirm 2.0 kg total, 25 g/actuator, 0.18 kg chassis, and 0.45 kg payload allocations in P3 CAD/BOM and supplier data; apply mass-reduction options if over.
- **OA-03 (kinematics/CAD):** build the P3 kinematics/gait model, FEA, tolerance stack, CAD-as-code, STLs, print profiles, and metal drawings; P2 leg workspace results are planar per-leg analysis only.
- **OA-04 (verification):** P3–P12 simulation, HIL, bench, environmental, EMC, drop, payload-release, endurance, and field evidence are not executed in P2.
