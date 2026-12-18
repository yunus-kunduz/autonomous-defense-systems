# Software Architecture (P2 / PDR)

- **Baseline:** P2 (2026-12-18)
- **Status:** Software architecture baseline; no firmware, host reference implementation, or tests are built in P2 (P5/P8 work)
- **Related:** [System architecture](../system-architecture/system_architecture.md), [ICD](../icd/icd.md), [State machines](../state-machines/state-machines.md), [Software requirements](../../01-requirements/software-requirements/software_requirements.md)

## 1. Architecture principles

1. **Authority is on the real-time MCU.** All actuator commands, safety outputs, the latch enable, and the single placement gate execute on the STM32H7-class MCU. The application SoC has no direct actuator or payload authority and cannot energise the latch rail.
2. **Advisory perception, validated control.** The SoC proposes velocity limits, routes, obstacle clearances, and site-verification confidences. The MCU validates every request against its own safety limits, state machine, and interlocks; stale or out-of-range requests are rejected.
3. **Fail-closed by construction.** Every guard checks freshness, range, validity, and mode. Missing, stale, ambiguous, or invalid interlock data resolves to `DENIED` or `SAFE_STOP`, never to release. The payload gate has a single linear release path.
4. **Fixed-rate deterministic execution.** Safety and leg control run at 200 Hz; supervisor and telemetry at 50 Hz; link-loss, BMS, and environmental supervision at 10 Hz with explicit deadlines and watchdog servicing tied to successful completion.
5. **Single source of truth for modes and state.** The mission, authority, gait, and payload-gate state machines are specified in `state_machines.json`; implementations must conform and be verified against the same transition and invariant set.
6. **Traceable and testable.** Each software component maps to SWR/SYS/SAF requirements; safety functions are host-testable with injected timeouts, stale data, invalid ranges, and fault conditions before target/HIL testing.

## 2. Processor and runtime partition

| Processor | Role | Components | OS / runtime | Authority |
| :--- | :--- | :--- | :--- | :--- |
| Real-time MCU (STM32H7 class) | Hard real-time control, safety, payload gate, trusted link/logging | `CMP-SAFE`, `CMP-MOTOR`, `CMP-GAIT`, `CMP-EST`, `CMP-MODE`, `CMP-PAY`, `CMP-LINK`, `CMP-SEC`, `CMP-PWR`, `CMP-ENV`, `CMP-FAULT`, `CMP-CFG`, `CMP-LOG`, `CMP-HAL`, `CMP-IPC`, `CMP-DIAG` | Static-priority deterministic RTOS (freeRTOS-class) or cyclic executive with watchdog; C11 implementation planned in P5 | Owns motor outputs, latch enable, safety states, gate state |
| Application SoC (Jetson Orin Nano / i.MX8 class) | Perception, SLAM, planning, HMI-facing perception data | `CMP-PER`, `CMP-PLAN`, `CMP-SITE`, `CMP-NAV`, and perception parts of `CMP-EST` | Linux (Yocto/Ubuntu L4T class) + containerised perception stack; advisory only | No actuator/payload authority; SPI/GPIO advisory interface |
| Operator station | Mission planning, map/route/site display, two-step HITL approval, hold/RTH/E-stop, log export | `CMP-HMI` | Rugged tablet/PC application; encrypted link adapter | Requests and approves; cannot bypass the gate or arm switch |
| Verification/tooling | Traceability, architecture, state-machine, boundary audits | `CMP-AUDIT` | Python 3.10–3.12 standard library in host CI | CI-only; no flight/field authority |

### 2.1 MCU task allocation (allocation, not implementation)

| Task / component | Rate | Deadline budget | Watchdog / health | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `CMP-SAFE` safety supervisor | 200 Hz | ≤ 2 ms per cycle; 5 ms cycle period | Independent hardware watchdog; missed deadline alerts `CMP-FAULT` | Aggregates faults, owns safe state, deadline monitoring |
| `CMP-MOTOR` joint control | 200 Hz | ≤ 2 ms per cycle | CAN-FD node heartbeat; per-joint fault flags | Limits position/velocity/current/temperature; disable/brake on fault |
| `CMP-GAIT` gait/IK | 200 Hz | ≤ 2 ms per cycle | Part of safety cycle; gait `GAIT_FAULT` on violation | Conservative tripod/adaptive gait; static margin monitor |
| `CMP-EST` estimator | 50–200 Hz | IMU 200 Hz, fusion 50 Hz | Invalid > 100 ms → degraded/safe-stop | Fuses IMU, leg odometry, VIO/LiDAR/ToF, GNSS aiding |
| `CMP-PAY` placement gate | 50 Hz + event-driven | Interlock evaluation ≤ 20 ms; hardware pulse ≤ 1.0 s | Any missed evaluation → deny/rail off | Sole release authority; cell presence polling up to 100 Hz |
| `CMP-MODE` mission/authority | 50 Hz + events | ≤ 20 ms | Missing authority/heartbeat → failsafe | HITL/HOTL, countdown, hold/RTH, geofence policy |
| `CMP-LINK` / `CMP-SEC` | 20 Hz + per frame | Frame authentication ≤ 100 ms budget (ICD) | Link-loss 10 s; tamper ≤ 1 s | AES-256-GCM, replay protection, key zeroization |
| `CMP-PWR` / `CMP-ENV` / `CMP-FAULT` | 10–50 Hz | ≤ 50 ms | BMS/telemetry timeouts | SoC/SoH, reserve, thermal derating, seal/ingress, fault aggregation |
| `CMP-LOG` | Event + 1 Hz | Non-blocking ring; durability flush within 100 ms | Corruption detection | UTC records, approvals, releases, tamper, failsafe, config hashes |
| `CMP-IPC` | SPI 50 Hz | ≤ 20 ms / 100 ms timeout | Heartbeat GPIO 10 Hz; 300 ms detection | CRC-32 framed, versioned, timestamped messages |

The actual WCET, stack depth, scheduler jitter, and watchdog margins are P5 measurements. The 2 ms per 5 ms cycle allocation leaves 60% headroom on the MCU and is a target, not a measured result.

### 2.2 Application SoC software

- Perception: camera + LiDAR/ToF + IMU fusion for obstacle/person detection (0.1–3.0 m) and terrain context; confidence/validity flags.
- Localization/SLAM: VIO + 3D LiDAR/ToF SLAM + leg odometry, GNSS/RTK aiding when valid and consistent; outputs pose, covariance, drift/validity status at ≥ 20 Hz.
- Planning: waypoint routes, versioned site list, geofence/no-go zones, energy feasibility, route replanning, return-to-home candidate paths; site-verification confidence for each planned site.
- Sentinel: continues operating if the MCU link is lost, but holds last safe advisory state; never asserts actuator or latch outputs.
- Security: signed images, read-only rootfs, container isolation where available, no inbound network services beyond the encrypted link path, camera privacy handling (no covert recording).

## 3. Component responsibilities and requirement allocation

| Component | Domain | Primary responsibilities | Parent SYS (summary) | SWR / SAF (summary) |
| :--- | :--- | :--- | :--- | :--- |
| CMP-SAFE | Real-time MCU | Safety supervisor, deterministic scheduler, watchdog manager, brownout response, safe-state enforcement | SYS-AVN-001, SYS-OPS-001, SYS-PWR-004 | SWR-ARC-002, SWR-PWR-003; SAF-007, SAF-009 |
| CMP-MOTOR | Real-time MCU | Joint closed-loop control, limits, fault isolation, disable/brake | SYS-AVN-001, SYS-MEC-002, SYS-MEC-003, SYS-OPS-001, SYS-AUT-002 | SWR-CTL-002, SWR-CTL-004; SAF-010, SAF-021 |
| CMP-GAIT | Real-time MCU | Tripod/adaptive gait, inverse kinematics, slip/stuck recovery, static margin | SYS-MEC-001..003, SYS-AUT-002 | SWR-CTL-001, SWR-CTL-003; SAF-021 |
| CMP-EST | MCU + SoC | Pose/velocity estimation, VIO/LiDAR/ToF/leg-odometry/GNSS fusion, validity monitoring | SYS-AUT-001, SYS-AUT-004, SYS-AUT-006 | SWR-EST-001, SWR-EST-002; SAF-023 |
| CMP-PER | SoC | Obstacle/person detection, clearance/validity, terrain context | SYS-AUT-003, SYS-ENV-003 | SWR-EST-003; SAF-010 |
| CMP-PLAN | SoC | Waypoint/site/geofence planning, payload plan, energy feasibility, RTH | SYS-AUT-005, SYS-AUT-006 | SWR-AUT-001; SAF-006, SAF-011 |
| CMP-SITE | SoC + MCU validation | Site ID/geofence match, pose tolerance, slope, clearance, visual/operator confirmation; fail-closed | SYS-AUT-004, SYS-PAY-002 | SWR-AUT-002; SAF-002, SAF-023 |
| CMP-NAV | SoC proposal + MCU execution | Route following, stable site stop, geofence containment, RTH priority; never commands release | SYS-AUT-001, SYS-AUT-005, SYS-AUT-006 | SWR-AUT-003; SAF-006, SAF-011, SAF-023 |
| CMP-MODE | Real-time MCU | Mission/mode/authority state machine, HITL/HOTL transfer, approval countdown, hold/RTH/E-stop handling | SYS-AUT-005, SYS-AUT-006, SYS-OPS-002, SYS-PAY-002 | SWR-AUT-004; SAF-006, SAF-016 |
| CMP-PAY | Real-time MCU | Payload cell map, single placement gate, one-hot bounded pulse, release confirmation, latch-out, log | SYS-MEC-005/006, SYS-PAY-001..004, SYS-OPS-006 | SWR-PAY-001..004; SAF-001..004, SAF-008, SAF-013, SAF-015, SAF-016 |
| CMP-LINK | Real-time MCU | AES-256-GCM framing, per-device keys, counters/replay protection, key rotation/revocation, link health, burst/duty limits | SYS-COM-001/002/004 | SWR-COM-001/002; SAF-006, SAF-014, SAF-020 |
| CMP-SEC | Real-time MCU | Tamper handling, key zeroization, service reset auth, key lifecycle | SYS-COM-001, SYS-COM-003 | SWR-COM-001/003; SAF-014, SAF-015 |
| CMP-PWR | Real-time MCU | BMS telemetry/limits, SoC/SoH, energy estimate, reserve/RTH trigger, standby/wake | SYS-PWR-001..004 | SWR-PWR-001..003; SAF-006, SAF-012 |
| CMP-ENV | Real-time MCU | Temperature, seal/ingress, bay closure, impact/overload logging, arming inhibit | SYS-ENV-001/002, SYS-MEC-004, SYS-PWR-003, SYS-OPS-006 | SWR-ENV-001, SWR-STR-001; SAF-018, SAF-019 |
| CMP-HMI | Operator station | Map/pose/health/payload display, two-step HITL approval, hold/RTH/E-stop, alert prioritisation | SYS-OPS-002, SYS-AUT-005, SYS-COM-002/004, SYS-ENV-003, SYS-MEC-006 | SWR-COM-004, SWR-OPS-001; SAF-016, SAF-020 |
| CMP-FAULT | Real-time MCU | Fault aggregation, prioritisation, safe-stop/hold/RTH policy | SYS-OPS-001, SYS-AVN-001, SYS-ENV-001, SYS-AUT-002 | SWR-CTL-004, SWR-OPS-002; SAF-007 |
| CMP-DIAG | Service tooling | Serial/lot, firmware hash, calibration, self-test/service logs; restricted by service auth | SYS-OPS-004, SYS-OPS-005 | SWR-OPS-003 |
| CMP-AUDIT | Host CI | Traceability/architecture/state-machine/boundary audits | SYS-OPS-006, SYS-MEC-005 | SWR-PAY-004, SWR-OPS-004; SAF-001 |
| CMP-CFG | Real-time MCU | Schema validation, range checks, version/checksum, atomic load; invalid blocks arming | SYS-OPS-003, SYS-AVN-003 | SWR-ARC-003; SAF-013 |
| CMP-LOG | Real-time MCU | UTC telemetry/events/approvals/placements/tamper/failsafe logs, ring buffer, corruption detection, export | SYS-OPS-004, SYS-COM-003 | SWR-ARC-004; SAF-017 |
| CMP-HAL | Real-time MCU | Boot image verification, peripheral drivers, PWM slew/edge-rate and switching coordination, safe non-releasing EMC test modes, CRC buses | SYS-AVN-002, SYS-AVN-003 | SWR-AVN-001; SAF-022 |
| CMP-IPC | MCU + SoC | Typed, versioned, CRC-framed IPC with units/ranges/validity/timestamps/timeouts; SoC advisory only; heartbeat supervision | SYS-AVN-001, SYS-OPS-003 | SWR-ARC-001; SAF-008 |

Each component’s exact SYS/SWR/SAF token list is in [component_traceability.csv](../traceability/component_traceability.csv), and the authoritative requirement parent links remain in the P1 traceability matrix.

## 4. Data and control flow

1. **Perception loop (SoC):** sensors → `CMP-EST` (pose/validity) + `CMP-PER` (obstacles/persons) → `CMP-PLAN` (route/velocity advisory) → `CMP-IPC` advisory frames to MCU at 50 Hz.
2. **Validated control loop (MCU):** `CMP-IPC` receives advisory frames and checks sequence, CRC, freshness, and ranges; `CMP-MODE` confirms mode/authority; `CMP-NAV`/`CMP-SITE` (MCU execution sides) reconcile with MCU localization and geofence; `CMP-GAIT` generates joint trajectories; `CMP-MOTOR` sends 200 Hz CAN-FD commands to the six leg controllers; `CMP-SAFE` monitors deadlines and sends the watchdog service only on a healthy cycle.
3. **Placement loop (MCU only):** `CMP-SITE` + `CMP-MODE` hand off to `CMP-PAY` in `PLACING`; `CMP-PAY` evaluates the single placement gate, requests/validates HITL/HOTL approval, selects exactly one cell, asserts `LATCH_ENABLE` only in the approved window, applies the bounded pulse, confirms removal, latches out, logs, and returns to `SAFE_LOCKED`. No other component can assert the latch enable or one-hot select.
4. **Telemetry/log loop:** `CMP-LINK` sends prioritised telemetry at ≥ 2 Hz (ICD-030); `CMP-LOG` writes UTC-stamped events and approval/placement records; `CMP-DIAG` exports logs only after service authentication.
5. **Failsafe loop:** `CMP-FAULT`/`CMP-SAFE` aggregate BMS, seal, tamper, heartbeat, watchdog, link, localization, and obstacle faults; `CMP-MODE` executes hold/RTH/safe-stop per state machine priorities; hardware independently removes motor power via the E-stop loop and latch power via the arm switch.

## 5. Key software safety and security controls

| Control | Implementation requirement | Requirements |
| :--- | :--- | :--- |
| Single placement gate | One state machine (`CMP-PAY`), linear release path, all required interlocks simultaneously valid, default-deny on timeout/stale/invalid, one-hot bounded pulse, confirmation ≤ 2.0 s, latch-out, fresh arm required | SYS-PAY-002/003, SAF-001..005, SAF-008, SAF-013, SAF-016 |
| No second release path | No other component, test mode, debug command, or interface can assert `LATCH_ENABLE` or cell select; test isolation requires external fixture | SYS-PAY-002, SYS-OPS-006, SAF-001, SAF-003 |
| Watchdog/deadline supervision | Independent hardware watchdog; main loop services it only after all safety tasks meet deadlines; missed deadline → safe state | SYS-OPS-001, SYS-AVN-001, SAF-007, SAF-009 |
| SoC containment | Advisory-only IPC; heartbeat GPIO 10 Hz; 300 ms timeout; ownership line; SoC outputs rejected if stale/invalid/out-of-range | SYS-AVN-001, SAF-008 |
| Link-loss failsafe | 10 s timeout → return-to-home if feasible else safe-stop; locks closed; no auto-arm on re-link | SYS-AUT-006, SYS-COM-002, SAF-006 |
| Approval authority | HITL two-step approval with default 30 s countdown and default-deny; HOTL allowlist requires active pre-authorised site list + operator enable + no inhibit + all interlocks; authority transfer time-bounded and confirmed | SYS-AUT-005, SYS-PAY-002, SAF-006, SAF-016 |
| Configuration integrity | Schema, range, version, checksum validation before arming; invalid configuration blocks arming/placement; atomic load | SYS-OPS-003, SYS-AVN-003, SAF-013 |
| Secure boot and update | Signed firmware image verification; rollback protection; update only in service mode with authenticated service session | SYS-AVN-003, SYS-COM-001, SAF-022 |
| Cryptography | AES-256-GCM authenticated encryption, per-device keys, sequence counters/replay protection, key rotation/revocation, zeroization on tamper | SYS-COM-001/003, SAF-014, SAF-015 |
| Non-destructive tamper response | Tamper → zeroize keys, safe-lock actuators/payload, `FAULT`/`FAULT_LOCKED` within ≤ 1 s, log, report on next contact; no destructive response | SYS-COM-003, SAF-015 |
| Logging | UTC timestamps, unique IDs, configuration hashes, release/approval/tamper/failsafe events, critical-preserving ring; corruption detection; ≥ 72 h retention | SYS-OPS-004, SAF-017 |
| Non-covert operation | Visible status/navigation lights, high-visibility markers, no camouflage/stealth/emission-evasion code, eye-safe illumination | SYS-COM-004, SYS-ENV-003, SAF-020 |

## 6. Boot, configuration, and service

- **Boot sequence:** ROM/secure boot → signed MCU firmware verification → hardware self-test (watchdog, rails, E-stop loop, latch rail unpowered check, CAN-FD nodes, sensors, BMS, seal/tamper, payload presence/lock) → configuration checksum/schema/version check → `IDLE_SAFE` if all pass, else `FAULT` with payload locked.
- **Configuration items:** vehicle calibration, joint limits/gains, sensor extrinsics, site list, geofence/no-go zones, payload manifest, approval mode/allowlist, radio channel/duty/EIRP, cryptographic material; each is versioned, checksummed, schema-validated, and range-checked.
- **Service mode:** entered from `FAULT` or `SERVICE` only after physical access and authenticated service session; motion and placement are inhibited; key provisioning/rotation and log export occur here; leaving requires service reset and full self-test.
- **Test isolation:** non-marking fixture or external load required; cell drivers disabled unless fixture detected and authenticated; no test flag or debug interface can bypass the single placement gate.

## 7. State machine conformance

The normative state machine definitions are in [state_machines.json](../state-machines/state_machines.json) and the human-readable description in [state-machines.md](../state-machines/state-machines.md). The implementation in P5/P8 must:

- implement every state and transition ID or a validated refinement with a traceability mapping;
- keep all guards fail-closed, using explicit freshness/validity/range checks;
- preserve the linear release path and invariants validated by `validate_architecture.py`;
- treat any guard evaluation error, timeout, or missing input as false;
- preserve `FAULT_LOCKED`/`SAFE_STOP`/`FAULT` as latch states requiring local/service reset.

## 8. Verification approach and limitations

- P5: host unit tests for scheduler deadlines, watchdog, motor limits, gait/IK, BMS, logging, config validation, and payload gate negative cases; static analysis, strict compilation, coverage; target build only if an ARM toolchain is available (currently missing, recorded in RISK-018).
- P6/P7: Python MIL/SIL reference models for localization, planning, HITL/HOTL, link loss, and failsafe scenarios.
- P8: systematic payload-gate negative tests (every guard false/unknown/stale/out-of-range) and tamper/service tests on host reference; no test mode bypass.
- P9: HIL/bench, timing, fault injection, environmental, EMC, and field cards; not executed in P2.
- P2 does not contain firmware, host reference code, simulation, or test evidence for software behaviour; all software verification results are pending.
