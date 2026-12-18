# State Machines (P2) — Placement Gate, Mission/Authority, and Gait

- **Baseline:** P2 (2026-12-18)
- **Status:** Normative architecture definition; no firmware implementation or state-machine test executed in P2 (P5/P8 work)
- **Machine-readable companion:** [`state_machines.json`](state_machines.json)
- **Related:** [ADR-0002](../../00-program-management/decisions/ADR-0002-visible-recoverable-marker-payload.md), [ADR-0003](../../00-program-management/decisions/ADR-0003-architecture-baseline-and-safety-partition.md), [Software architecture](../software-architecture/software_architecture.md)

## 1. Safety invariants common to all machines

1. Only the single placement gate (SM-PG-001) can energise a payload cell actuator, and only along `SAFE_LOCKED -> ARM_REQUESTED -> ARMED -> APPROVAL_PENDING -> RELEASE_READY -> RELEASED`. There is no bypass, test-only release command, or second release path.
2. The latch rail is enabled in hardware only when the physical key/guard arm switch is ARMED AND the MCU asserts `LATCH_ENABLE`; placing the arm switch in SAFE removes rail power from every state.
3. Exactly one cell is selected one-hot per release for a bounded pulse ≤ 1.0 s at ≤ 0.5 A, and presence sensors must confirm exactly that cell was removed within ≤ 2.0 s.
4. Any missing, stale, ambiguous, or invalid input evaluates as false (fail-closed): the result is `DENIED`, `SAFE_LOCKED`, `SAFE_STOP`, or `FAULT`/`FAULT_LOCKED`, never release.
5. E-stop, independent watchdog, SoC heartbeat loss, or tamper always reaches a safe state through software and/or independent hardware; `SAFE_STOP`, `FAULT`, and `FAULT_LOCKED` cannot be cleared by remote command alone.

## 2. SM-PG-001 — Single Placement Gate

- **Owner:** CMP-PAY on the STM32H7 real-time MCU; physical arm switch and latch-rail AND gate in HW-PAYLOAD/HW-POWER
- **Authority partition:** The application SoC, operator station, and mission state machine can request and verify but cannot energise the latch rail or issue a release pulse; only CMP-PAY in RELEASE_READY can do so.
- **Initial state:** `SAFE_LOCKED`
- **Pulse limit:** ≤ 1.0 s; release confirmation timeout ≤ 2.0 s
- **Required release interlocks (all simultaneously valid in `APPROVAL_PENDING -> RELEASE_READY`):** `site_verified_within_0p15m`, `geofence_valid`, `clearance_zone_clear`, `payload_cell_present_locked`, `physical_arm_switch_armed`, `hitl_approval_valid_unexpired`, `authority_and_link_valid`, `health_battery_seal_tamper_ok`, `localization_valid`, `stationary_stance`, `actuator_rail_enabled_continuity_ok`

### 2.1 States

| State | Kind | Description |
| :--- | :--- | :--- |
| `SAFE_LOCKED` | safe | Latch actuator rail de-energised; all cell latches closed; initial state and required state after every release, deny, or non-tamper abort. |
| `ARM_REQUESTED` | armed | Operator requested arming; physical arm switch must be ARMED; no actuator energy applied; pre-arm self-test pending. |
| `ARMED` | armed | Self-test and cell map validated; gate waits for arrival at a verified site; no cell selected. |
| `APPROVAL_PENDING` | pending | Robot stationary at a verified site; two-step HITL approval requested (or pre-authorised allowlist evaluated under HOTL); all interlocks continuously evaluated. |
| `RELEASE_READY` | ready | Approval valid and all requisites satisfied; exactly one target cell selected and one-hot driver armed; bounded pulse about to be issued. |
| `RELEASED` | released | Exactly one cell actuator pulsed within limits; presence sensor confirmed exactly one target cell removed; cell latched out and logged; fresh arming required for any further release. |
| `DENIED` | denied | Fail-closed refusal of the current arm or placement attempt; no actuator energy applied; automatically returns to SAFE_LOCKED after logging. |
| `FAULT_LOCKED` | fault | Latched safe fault (unconfirmed release, count mismatch, tamper, continuity/hardware fault); actuator rail disabled; exits only through authorised service reset. |

### 2.2 Transitions

| ID | From | To | Trigger | Guard IDs | Actions |
| :--- | :--- | :--- | :--- | :--- | :--- |
| PG-T01 | `SAFE_LOCKED` | `ARM_REQUESTED` | `operator_arm_request` | `operator_arm_request`, `physical_arm_switch_armed`, `config_valid`, `no_critical_fault`, `tamper_clear`, `bay_closed_seal_ok`, `bms_env_in_limits`, `payload_cell_present_locked`, `payload_count_available`, `localization_valid`, `stationary_stance` | Create gate attempt ID; Log ARM_REQUESTED with operator identity and configuration hash |
| PG-T02 | `ARM_REQUESTED` | `ARMED` | `self_test_pass` | `self_test_pass`, `physical_arm_switch_armed`, `config_valid`, `no_critical_fault`, `tamper_clear` | Run non-releasing latch continuity and cell-presence check; Snapshot cell map, site list, and geofence hash; Enable latch rail through the hardware arm-switch AND gate; Log ARMED |
| PG-T03 | `ARM_REQUESTED` | `DENIED` | `guard_failed_or_stale` | `guard_failed_or_stale` | Log deny reason; Apply no actuator energy |
| PG-T04 | `ARMED` | `APPROVAL_PENDING` | `arrived_at_verified_site` | `site_verified_within_0p15m`, `geofence_valid`, `clearance_zone_clear`, `stationary_stance`, `physical_arm_switch_armed`, `no_critical_fault`, `localization_valid`, `payload_cell_present_locked`, `authority_and_link_valid` | Select exactly one target cell from the loaded site/cell map; Request two-step HITL approval, or evaluate the pre-authorised allowlist under HOTL with operator enable and inhibit clear; Start approval countdown (default 30 s, default-deny on expiry) |
| PG-T05 | `ARMED` | `DENIED` | `guard_failed_or_operator_cancel` | `guard_failed_or_stale` | Log deny reason; Apply no actuator energy |
| PG-T06 | `APPROVAL_PENDING` | `RELEASE_READY` | `all_interlocks_valid` | `site_verified_within_0p15m`, `geofence_valid`, `clearance_zone_clear`, `payload_cell_present_locked`, `physical_arm_switch_armed`, `hitl_approval_valid_unexpired`, `authority_and_link_valid`, `health_battery_seal_tamper_ok`, `localization_valid`, `stationary_stance`, `actuator_rail_enabled_continuity_ok` | Latch approval token and countdown state; Select one-hot target cell; disable all other cell drivers; Arm driver for a single bounded pulse (<= 1.0 s) |
| PG-T07 | `APPROVAL_PENDING` | `DENIED` | `approval_expired_denied_or_interlock_lost` | `deny_condition_true` | Clear target selection; Apply no actuator energy; Log deny reason |
| PG-T08 | `RELEASE_READY` | `RELEASED` | `single_cell_pulse_and_confirmation` | `single_cell_target_selected`, `physical_arm_switch_armed`, `cell_release_confirmed_one_cell` | Energise only the selected cell actuator for <= 1.0 s at <= 0.5 A; Poll presence sensors and confirm exactly the target cell is removed within T_confirm <= 2.0 s; Update payload count and mass estimate; latch out the released cell; Write UTC release log with site ID, pose, marker ID, operator ID, approval token, and configuration hash; Disable actuator rail and require a fresh arm request for the next placement |
| PG-T09 | `RELEASE_READY` | `DENIED` | `interlock_lost_before_actuation` | `deny_condition_true` | Clear one-hot driver before any pulse; Apply no actuator energy; Log deny reason |
| PG-T10 | `RELEASE_READY` | `FAULT_LOCKED` | `release_unconfirmed_or_count_mismatch_or_hardware_fault` | `fault_condition_true` | Terminate pulse immediately; Remove latch rail power and latch FAULT_LOCKED; Log fault; authorised service reset required |
| PG-T11 | `RELEASED` | `SAFE_LOCKED` | `release_logged_and_latched_out` | `release_logged_and_latched_out` | Keep latch rail disabled until a fresh ARM_REQUESTED; Latch out released cell; Clear one-hot driver; Log SAFE_LOCKED |
| PG-T12 | `DENIED` | `SAFE_LOCKED` | `deny_logged` | `deny_logged` | Ensure no actuator energy; Log SAFE_LOCKED |
| PG-T13 | `FAULT_LOCKED` | `SAFE_LOCKED` | `service_reset` | `service_reset_confirmed`, `physical_arm_switch_safe` | Clear fault latch only after authorised physical service reset; Re-verify cell map and latch hardware; Require a fresh ARM_REQUESTED before any future release |

### 2.3 Global transitions

| ID | From | To | Trigger | Guard IDs | Actions |
| :--- | :--- | :--- | :--- | :--- | :--- |
| PG-G01 | `ARM_REQUESTED`, `ARMED`, `APPROVAL_PENDING`, `RELEASE_READY`, `RELEASED`, `DENIED` | `SAFE_LOCKED` | `physical_arm_switch_safe` | `physical_arm_switch_safe` | Remove latch actuator rail immediately in hardware; Clear one-hot driver; Keep all latches closed; Log event |
| PG-G02 | `ARM_REQUESTED`, `ARMED`, `APPROVAL_PENDING`, `RELEASE_READY` | `SAFE_LOCKED` | `critical_fault_or_estop` | `critical_fault_or_estop` | Remove latch actuator rail; Clear one-hot driver; Keep all latches closed; Log event and abort attempt |
| PG-G03 | `SAFE_LOCKED`, `ARM_REQUESTED`, `ARMED`, `APPROVAL_PENDING`, `RELEASE_READY`, `RELEASED`, `DENIED` | `FAULT_LOCKED` | `tamper_detected` | `tamper_detected` | Zeroize cryptographic keys; Remove actuator power and keep payload latched; Latch FAULT_LOCKED; authorised service reset required; Log event |

### 2.4 Guard vocabulary

| Guard ID | Meaning |
| :--- | :--- |
| `operator_arm_request` | Operator has issued an authenticated arm request for the current gate attempt. |
| `physical_arm_switch_armed` | Physical key/guard arm switch is in ARMED and its hardware enable to the latch actuator rail is present. |
| `physical_arm_switch_safe` | Physical key/guard arm switch is in SAFE; hardware enable removes power from the latch actuator rail. |
| `config_valid` | Configuration, calibration, site list, geofence, firmware, and key material are schema-valid, version-compatible, and checksum-valid. |
| `no_critical_fault` | No critical health, watchdog, actuator, sensor, or power fault is active. |
| `tamper_clear` | Tamper/intrusion input is clear and the tamper latch is not set. |
| `tamper_detected` | Tamper or enclosure intrusion input is asserted. |
| `bay_closed_seal_ok` | Payload bay is closed and sealed; no water-ingress indication. |
| `bms_env_in_limits` | Battery, temperature, seal, and environmental state are inside configured limits. |
| `payload_cell_present_locked` | Target cell is present, uniquely identified, and mechanically locked. |
| `payload_count_available` | At least one unreleased cell remains and the payload count/mass estimate is valid. |
| `localization_valid` | Pose-estimate confidence and sensor validity are inside configured limits. |
| `stationary_stance` | Robot is stationary in a stable stance inside placement stance limits. |
| `self_test_pass` | Pre-arm self-test, cell map, and non-releasing latch continuity check passed. |
| `guard_failed_or_stale` | Any arm guard failed, or a required input is missing, stale, ambiguous, or invalid (fail-closed). |
| `site_verified_within_0p15m` | Selected site ID matches the loaded site list and geofence; position error is <= 0.15 m. |
| `geofence_valid` | Site and robot position are inside the valid geofence and outside all no-go zones. |
| `clearance_zone_clear` | Site clearance zone is free of obstacles, people, and animals with valid sensor confidence. |
| `authority_and_link_valid` | Command/approval authority is valid and the authenticated datalink is healthy (or an active pre-authorised allowlist under HOTL with operator enable and no inhibit). |
| `hitl_approval_valid_unexpired` | Two-step HITL approval is valid and unexpired, or the pre-authorised site allowlist is active under HOTL with operator enable and inhibit clear. |
| `health_battery_seal_tamper_ok` | No critical health, battery, seal, tamper, or payload fault is active. |
| `actuator_rail_enabled_continuity_ok` | Latch actuator rail is enabled through the hardware arm-switch AND gate and cell-driver continuity self-check passes. |
| `deny_condition_true` | Fail-closed deny condition is true (approval expired/denied, any interlock false, operator inhibit/hold/E-stop, link lost, or stale input). |
| `fault_condition_true` | Release confirmation failed, payload count mismatch detected, or continuity/hardware fault is present. |
| `single_cell_target_selected` | Exactly one target cell is selected in a one-hot driver map; all other cell drivers are disabled. |
| `cell_release_confirmed_one_cell` | Presence sensor confirms exactly the target cell was removed within T_confirm <= 2.0 s and no extra cell was released. |
| `release_logged_and_latched_out` | Release event, approval, site, pose, marker ID, operator ID, and timestamp are durably logged; target cell is latched out. |
| `deny_logged` | Deny reason is logged and no actuator energy was applied. |
| `service_reset_confirmed` | Authorised physical service reset confirms the fault cause is cleared and the cell map is re-verified. |
| `critical_fault_or_estop` | Critical health fault, E-stop, or watchdog/SoC-loss safe-stop is active. |

### 2.5 Placement gate invariants

- The only path to energising a cell actuator is APPROVAL_PENDING -> RELEASE_READY -> RELEASED.
- RELEASE_READY requires all required_release_interlocks simultaneously valid.
- There is no bypass, test-only release command, or second release path.
- Exactly one cell is selected one-hot and at most one cell actuator is energised, for <= 1.0 s at <= 0.5 A.
- Physical arm switch in SAFE removes latch rail power in hardware from every state.
- After RELEASED, DENIED, or non-tamper abort, a fresh ARM_REQUESTED from SAFE_LOCKED is required before any further release.
- FAULT_LOCKED exits only through authorised service reset with the physical arm switch SAFE.
- Any missing, stale, ambiguous, or invalid interlock resolves to DENIED or SAFE_LOCKED (fail-closed).

## 3. SM-MA-001 — Mission, Mode, and Human Authority

- **Owner:** CMP-MODE and CMP-NAV on the STM32H7 real-time MCU; CMP-HMI on the operator station mirrors and requests transitions
- **Placement authority:** PLACING delegates to the single placement gate (placement_gate); this state machine cannot energise the latch rail or command release.
- **Initial state:** `BOOT`
- **Authority rules:** modes = HOTL, HITL; HITL approval steps = 2; default countdown = 30 s; expiry action = DENY; HOTL allowlist requires `pre_authorised_site_allowlist_active`, `operator_hotl_enabled`, `operator_inhibit_clear`, `all_release_interlocks_valid`.
- **Authority transfer:** Explicit, time-bounded, and confirmed; ambiguous or invalid authority resolves to SAFE_STOP, never to release.
- **Emergency actions:** `HOLD`, `RTH`, `EMERGENCY_STOP`

### 3.1 States

| State | Description |
| :--- | :--- |
| `BOOT` | Power-on reset; hardware safe state; payload rail unpowered. |
| `SELF_TEST` | POST/self-test of boards, sensors, actuators, seal, tamper, payload interlock, and configuration. |
| `IDLE_SAFE` | Standby on the ground with mission disarmed and payload gate SAFE_LOCKED. |
| `PREFLIGHT` | Operator loads/validates configuration, site list, geofence, keys, payload cell map, and launches mission. |
| `ARMED_MISSION` | Mission accepted and armed; awaiting valid route and walk command; payload gate remains SAFE_LOCKED until separately armed. |
| `NAVIGATING` | Autonomous waypoint following under HOTL/HITL supervision with terrain-adaptive gait and obstacle avoidance. |
| `SITE_STOPPED` | Stopped in a stable stance at a verified or rejected site; awaits placement handoff, skip, or next waypoint. |
| `PLACING` | Placement gate owns the release sequence; mission state machine waits and cannot command release. |
| `HOLD` | Operator hold or obstacle stop; motors may remain enabled in stable stance; placement inhibited. |
| `RETURNING` | Autonomous return to launch point or pre-approved safe point; placement inhibited. |
| `MISSION_COMPLETE` | At launch/return point, stationary; payload gate SAFE_LOCKED; awaits disarm. |
| `STANDBY` | Low-power standby with scheduled/radio wake; payload rail unpowered. |
| `SAFE_STOP` | E-stop, watchdog, SoC loss, link loss or low-energy unable to return: motor power removed, actuators safe, payload locks closed, beacon if available; local reset required. |
| `FAULT` | Latched critical fault or tamper: keys zeroized if tamper, actuators safe, payload locked; service mode required. |
| `SERVICE` | Authorised maintenance/service mode; release inhibited; requires service reset to leave. |

### 3.2 Transitions

| ID | From | To | Trigger | Guard IDs |
| :--- | :--- | :--- | :--- | :--- |
| MT-01 | `BOOT` | `SELF_TEST` | `power_on_reset` | — |
| MT-02 | `SELF_TEST` | `IDLE_SAFE` | `self_test_pass` | `self_test_pass` |
| MT-03 | `SELF_TEST` | `FAULT` | `self_test_fail` | `self_test_fail` |
| MT-04 | `IDLE_SAFE` | `PREFLIGHT` | `operator_start_preflight` | `authority_valid` |
| MT-05 | `PREFLIGHT` | `ARMED_MISSION` | `mission_start_authorized` | `config_valid`, `geofence_valid`, `bms_env_in_limits`, `payload_count_available`, `health_ok`, `authority_valid`, `placement_gate_safe_locked` |
| MT-06 | `PREFLIGHT` | `IDLE_SAFE` | `operator_cancel` | — |
| MT-07 | `ARMED_MISSION` | `NAVIGATING` | `route_valid_and_walk_command` | `route_valid`, `geofence_valid`, `stationary_stance` |
| MT-08 | `ARMED_MISSION` | `IDLE_SAFE` | `operator_abort_before_walk` | `placement_gate_safe_locked` |
| MT-09 | `NAVIGATING` | `SITE_STOPPED` | `arrived_at_site_stable_stance` | `localization_valid`, `stationary_stance` |
| MT-10 | `NAVIGATING` | `RETURNING` | `mission_complete_or_low_energy_or_operator_rth` | `rth_feasible`, `placement_gate_safe_locked` |
| MT-11 | `NAVIGATING` | `HOLD` | `operator_hold_or_obstacle_stop` | — |
| MT-12 | `NAVIGATING` | `RETURNING` | `link_loss_timeout_rth_feasible` | `link_loss_timeout_10s`, `localization_valid`, `energy_reserve_ok`, `placement_gate_safe_locked` |
| MT-13 | `NAVIGATING` | `SAFE_STOP` | `link_loss_timeout_rth_not_feasible` | `link_loss_timeout_10s`, `placement_gate_safe_locked` |
| MT-14 | `NAVIGATING` | `SAFE_STOP` | `perception_invalid_or_rth_not_feasible` | `perception_invalid_or_low_energy_not_feasible` |
| MT-15 | `SITE_STOPPED` | `PLACING` | `placement_armed_and_site_handoff` | `static_stance_stable`, `physical_arm_switch_armed`, `no_critical_fault`, `placement_gate_armed` |
| MT-16 | `SITE_STOPPED` | `NAVIGATING` | `placement_complete_or_skipped_and_more_sites` | `placement_gate_safe_locked`, `static_stance_stable` |
| MT-17 | `SITE_STOPPED` | `RETURNING` | `mission_complete_or_low_energy_or_operator_rth` | `rth_feasible`, `placement_gate_safe_locked` |
| MT-18 | `SITE_STOPPED` | `HOLD` | `operator_hold_or_obstacle_stop` | — |
| MT-19 | `SITE_STOPPED` | `RETURNING` | `link_loss_timeout_rth_feasible` | `link_loss_timeout_10s`, `localization_valid`, `energy_reserve_ok`, `placement_gate_safe_locked` |
| MT-20 | `SITE_STOPPED` | `SAFE_STOP` | `link_loss_timeout_rth_not_feasible` | `link_loss_timeout_10s`, `placement_gate_safe_locked` |
| MT-21 | `PLACING` | `SITE_STOPPED` | `gate_returned_safe_or_fault` | `placement_gate_safe_locked_or_fault_locked` |
| MT-22 | `HOLD` | `NAVIGATING` | `operator_resume` | `authority_valid`, `localization_valid`, `obstacle_clear`, `placement_gate_safe_locked` |
| MT-23 | `HOLD` | `RETURNING` | `operator_rth_or_low_energy_or_hold_timeout` | `rth_feasible`, `placement_gate_safe_locked` |
| MT-24 | `HOLD` | `RETURNING` | `link_loss_timeout_rth_feasible` | `link_loss_timeout_10s`, `localization_valid`, `energy_reserve_ok`, `placement_gate_safe_locked` |
| MT-25 | `HOLD` | `SAFE_STOP` | `link_loss_timeout_or_hold_timeout_rth_not_feasible` | `rth_not_feasible`, `placement_gate_safe_locked` |
| MT-26 | `RETURNING` | `MISSION_COMPLETE` | `at_home_or_safe_point_stationary` | `home_or_safe_point_reached`, `stationary_stance`, `placement_gate_safe_locked` |
| MT-27 | `RETURNING` | `HOLD` | `operator_hold_or_obstacle_stop` | — |
| MT-28 | `RETURNING` | `SAFE_STOP` | `localization_lost_or_path_blocked` | `localization_invalid_or_path_blocked`, `placement_gate_safe_locked` |
| MT-29 | `MISSION_COMPLETE` | `IDLE_SAFE` | `operator_disarm` | `placement_gate_safe_locked` |
| MT-30 | `IDLE_SAFE` | `STANDBY` | `operator_standby_or_idle_timeout` | `placement_gate_safe_locked` |
| MT-31 | `STANDBY` | `IDLE_SAFE` | `wake_source_valid` | `wake_source_valid` |
| MT-32 | `SAFE_STOP` | `SELF_TEST` | `local_reset` | `estop_released`, `local_reset_confirmed`, `fault_cause_cleared` |
| MT-33 | `FAULT` | `SERVICE` | `service_entry` | `service_auth_valid`, `estop_released` |
| MT-34 | `SERVICE` | `SELF_TEST` | `service_complete_and_reset` | `service_reset_confirmed`, `fault_cause_cleared` |

### 3.3 Global transitions

| ID | From | To | Trigger | Guard IDs | Actions |
| :--- | :--- | :--- | :--- | :--- | :--- |
| MG-01 | `SELF_TEST`, `IDLE_SAFE`, `PREFLIGHT`, `ARMED_MISSION`, `NAVIGATING`, `SITE_STOPPED`, `PLACING`, `HOLD`, `RETURNING`, `MISSION_COMPLETE`, `STANDBY`, `SERVICE` | `SAFE_STOP` | `estop_or_watchdog_or_soc_loss` | `estop_or_watchdog_or_soc_loss` | Remove motor power through hardware path; Stop placement and clear latch driver; Keep payload locks closed; Log event; local reset required |
| MG-02 | `SELF_TEST`, `IDLE_SAFE`, `PREFLIGHT`, `ARMED_MISSION`, `NAVIGATING`, `SITE_STOPPED`, `PLACING`, `HOLD`, `RETURNING`, `MISSION_COMPLETE`, `STANDBY`, `SAFE_STOP`, `SERVICE` | `FAULT` | `tamper_detected` | `tamper_detected` | Zeroize keys; Safe-lock actuators and payload; Log event; service mode required |

### 3.4 Mission/authority invariants

- No state or transition in this machine energises the payload latch rail; release is owned exclusively by the single placement gate.
- E-stop, watchdog timeout, or SoC loss always reaches SAFE_STOP from any operational state through the independent hardware path.
- Link loss > 10 s never causes placement and triggers RETURNING when feasible, otherwise SAFE_STOP.
- Low energy reserve triggers RETURNING when feasible, otherwise SAFE_STOP, with priority over mission completion.
- Geofence breach or predicted breach triggers containment/RETURNING with priority over mission completion.
- SAFE_STOP and FAULT cannot be left by remote command alone.
- HITL approval expires after the countdown and resolves to deny; an expired or invalid approval is never permission.

## 4. SM-GAIT-001 — Terrain-Adaptive Tripod Gait

- **Owner:** CMP-GAIT and CMP-MOTOR on the STM32H7 real-time MCU
- **Initial state:** `GAIT_DISABLED`
- **Legs / DOF:** 6 / 3 (18 total); tripod groups: A = {FL, RL, MR}, B = {FR, RR, ML}
- **Cycle rate:** 200 Hz; **gait period:** 0.6 s; **nominal stance radius:** 155 mm
- **Safety invariants:** min_stance_legs_during_swing = 3; min_static_margin_mm = 30; stance_recovery_timeout_s = 2.0; safe_lower_timeout_s = 1.0

### 4.1 States

| State | Active | Stance legs | Swing legs | Controlled | Description |
| :--- | :---: | :---: | :---: | :---: | :--- |
| `GAIT_DISABLED` | False | 0 | 0 | False | Motors disabled/braked; payload locked; initial state. |
| `GAIT_STAND` | True | 6 | 0 | True | Six-leg stable stance; body height and attitude regulated. |
| `GAIT_SWING_A` | True | 3 | 3 | True | Tripod A (FL, RL, MR) swings while tripod B (FR, RR, ML) supports. |
| `GAIT_STANCE_B` | True | 6 | 0 | True | Tripod A landed; all six feet support while body advances and tripod B unloads. |
| `GAIT_SWING_B` | True | 3 | 3 | True | Tripod B (FR, RR, ML) swings while tripod A (FL, RL, MR) supports. |
| `GAIT_STANCE_A` | True | 6 | 0 | True | Tripod B landed; all six feet support; next cycle or stop. |
| `GAIT_ADAPT` | True | 6 | 0 | True | All feet planted; step height, stride, and body posture adjusted to terrain/slope within joint limits. |
| `GAIT_SLIP_RECOVERY` | True | 6 | 0 | True | Swing frozen and all feet held/braked after detected foot slip; odometry reset and posture re-stabilised. |
| `GAIT_STUCK_RECOVERY` | True | 5 | 1 | True | Single stuck swing leg retracted and replanted while the other five legs support. |
| `GAIT_INSTABILITY_STOP` | True | 6 | 0 | False | Walking stopped on instability/overload; no new swing command; transition to safe lowering. |
| `GAIT_SAFE_LOWER` | True | 6 | 0 | True | Body lowered into a stable posture with payload locks closed. |
| `GAIT_FAULT` | False | 0 | 0 | False | Motors disabled/dynamically braked after E-stop, watchdog, SoC loss, or critical fault; reset required. |

### 4.2 Transitions

| ID | From | To | Trigger | Guard IDs | Actions |
| :--- | :--- | :--- | :--- | :--- | :--- |
| GT-01 | `GAIT_DISABLED` | `GAIT_STAND` | `enable_stance` | `motors_enabled`, `no_critical_fault`, `estop_released`, `stance_target_valid` | Move all feet to neutral stance; Regulate body height |
| GT-02 | `GAIT_STAND` | `GAIT_SWING_A` | `walk_command` | `walk_command_active`, `static_margin_ge_30mm`, `terrain_within_limits` | Lift and advance tripod A; Transfer weight to tripod B |
| GT-03 | `GAIT_SWING_A` | `GAIT_STANCE_B` | `group_a_touchdown` | `group_a_contact_confirmed`, `force_sensors_valid`, `pose_within_limits` | Confirm tripod A contact; Begin stance-phase body advance |
| GT-04 | `GAIT_STANCE_B` | `GAIT_SWING_B` | `body_advance_complete` | `stance_phase_complete`, `static_margin_ge_30mm` | Unload and lift tripod B |
| GT-05 | `GAIT_SWING_B` | `GAIT_STANCE_A` | `group_b_touchdown` | `group_b_contact_confirmed`, `force_sensors_valid`, `pose_within_limits` | Confirm tripod B contact; Begin stance-phase body advance |
| GT-06 | `GAIT_STANCE_A` | `GAIT_SWING_A` | `next_cycle_walk_command` | `walk_command_active`, `static_margin_ge_30mm` | Start next tripod cycle |
| GT-07 | `GAIT_STANCE_A` | `GAIT_STAND` | `stop_command` | `stop_command`, `robot_stationary` | Square feet to neutral stance; Hold |
| GT-08 | `GAIT_STAND, GAIT_STANCE_A, GAIT_STANCE_B` | `GAIT_ADAPT` | `terrain_or_posture_adaptation_needed` | `all_feet_contact_valid`, `static_margin_ge_30mm` | Adjust step height, stride, and body posture within workspace and joint limits |
| GT-09 | `GAIT_ADAPT` | `GAIT_STAND` | `adaptation_complete` | `all_feet_contact_valid`, `static_margin_ge_30mm` | Hold adapted stance; await walk or stop command |
| GT-10 | `GAIT_SWING_A, GAIT_STANCE_B, GAIT_SWING_B, GAIT_STANCE_A, GAIT_ADAPT` | `GAIT_SLIP_RECOVERY` | `foot_slip_detected` | `slip_detected`, `static_margin_ge_30mm` | Freeze swing command; Set down swinging feet only if within stable workspace; Reset leg odometry and re-level body |
| GT-11 | `GAIT_SLIP_RECOVERY` | `GAIT_STAND` | `slip_recovered` | `all_feet_contact_valid`, `force_sensors_valid`, `static_margin_ge_30mm` | Resume only on a fresh walk command |
| GT-12 | `GAIT_SLIP_RECOVERY` | `GAIT_SAFE_LOWER` | `slip_persists_or_margin_lost` | `static_margin_lt_30mm` | Stop walking; Lower body safely |
| GT-13 | `GAIT_SWING_A, GAIT_SWING_B` | `GAIT_STUCK_RECOVERY` | `stuck_leg_detected` | `stuck_leg_detected`, `five_legs_stable`, `static_margin_ge_30mm` | Retract stuck leg within limits; Replant nearby; log event |
| GT-14 | `GAIT_STUCK_RECOVERY` | `GAIT_STAND` | `stuck_leg_recovered` | `all_feet_contact_valid`, `pose_within_limits` | Resume only on a fresh walk command |
| GT-15 | `GAIT_STUCK_RECOVERY` | `GAIT_SAFE_LOWER` | `recovery_failed_or_2s_timeout` | `recovery_timeout_2s` | Stop walking; Lower body safely |
| GT-16 | `GAIT_STAND, GAIT_SWING_A, GAIT_STANCE_B, GAIT_SWING_B, GAIT_STANCE_A, GAIT_ADAPT, GAIT_SLIP_RECOVERY, GAIT_STUCK_RECOVERY` | `GAIT_INSTABILITY_STOP` | `instability_or_overload` | `instability_or_joint_overload` | Stop walking and cancel swing; Keep payload locks closed; Log event |
| GT-17 | `GAIT_INSTABILITY_STOP` | `GAIT_SAFE_LOWER` | `stop_confirmed` | `robot_braked_safely` | Lower body into a stable posture |
| GT-18 | `GAIT_SAFE_LOWER` | `GAIT_STAND` | `stable_posture_recovered` | `body_stable`, `static_margin_ge_30mm` | Hold stance; await fresh walk command |
| GT-19 | `GAIT_SAFE_LOWER` | `GAIT_FAULT` | `lower_complete_or_timeout` | `safe_lower_timeout_or_complete` | Disable/brake motors; remain latched until reset |

### 4.3 Global transitions

| ID | From | To | Trigger | Guard IDs | Actions |
| :--- | :--- | :--- | :--- | :--- | :--- |
| GG-01 | `GAIT_STAND`, `GAIT_SWING_A`, `GAIT_STANCE_B`, `GAIT_SWING_B`, `GAIT_STANCE_A`, `GAIT_ADAPT`, `GAIT_SLIP_RECOVERY`, `GAIT_STUCK_RECOVERY`, `GAIT_INSTABILITY_STOP`, `GAIT_SAFE_LOWER` | `GAIT_FAULT` | `estop_or_watchdog_or_soc_loss_or_critical_fault` | `estop_or_watchdog_or_soc_loss_or_critical_fault` | Remove motor power/brake safely per hardware state; Keep payload locks closed; Log event |
| GG-02 | `GAIT_DISABLED`, `GAIT_STAND`, `GAIT_SWING_A`, `GAIT_STANCE_B`, `GAIT_SWING_B`, `GAIT_STANCE_A`, `GAIT_ADAPT`, `GAIT_SLIP_RECOVERY`, `GAIT_STUCK_RECOVERY`, `GAIT_INSTABILITY_STOP`, `GAIT_SAFE_LOWER` | `GAIT_FAULT` | `tamper_detected` | `tamper_detected` | Disable motors; Safe-lock payload; keys zeroized by CMP-SEC; Log event |

### 4.4 Gait invariants

- At least three legs remain in stance during any swing; baseline tripod gait uses exactly three.
- Static stability margin (CoM projection to support-polygon edge) is >= 30 mm during controlled motion; nominal symmetric margin is 77.5 mm, 57.5 mm with 20 mm CoM offset.
- Tripod A = {FL, RL, MR} and Tripod B = {FR, RR, ML} alternate; no swing starts until the previous swing group reports contact and valid force.
- Foot slip or a single stuck leg is detected and recovered (or safely lowered) within 2 s.
- On instability or joint overload the robot stops walking, lowers the body where possible, and keeps payload locks closed.
- E-stop, watchdog, SoC loss, or tamper immediately disables motor output and requires reset/self-test.

## 5. Cross-machine interactions and failure priority

1. **Placement handoff:** `SITE_STOPPED -> PLACING` only when the robot is in a stable static stance, the physical arm switch is ARMED, no critical fault is active, and the gate is armed. The mission state machine then waits. It returns to `SITE_STOPPED` when the gate returns `SAFE_LOCKED` or `FAULT_LOCKED`; it never commands release.
2. **Failsafe priority:** hardware E-stop/watchdog > tamper > critical battery/thermal/seal fault > obstacle/person stop > link loss > low energy > localization loss > operator hold > mission completion. Any active higher-priority condition suppresses placement.
3. **Emergency transitions:** E-stop, watchdog timeout, SoC heartbeat loss, or tamper moves the gait machine to `GAIT_FAULT` and disables motor output; the mission machine enters `SAFE_STOP` or `FAULT`; the placement gate clears the one-hot driver, removes latch rail power, and keeps latches closed (except tamper/confirmed-fault latch handling which enters `FAULT_LOCKED` as specified).
4. **Recovery:** `SAFE_STOP`/`FAULT`/`SAFE_LOCKED`/`FAULT_LOCKED` recovery requires the specified local or authorised service reset, a fresh self-test, and a fresh arm request. Re-linking the radio or rebooting the SoC never grants arm or release authority.
5. **Implementation requirement:** P5/P8 firmware must implement these states/transitions (or validated refinements with explicit mapping) and pass negative tests for every guard, including false/unknown/stale/out-of-range inputs and every attempted bypass of the single placement gate.

