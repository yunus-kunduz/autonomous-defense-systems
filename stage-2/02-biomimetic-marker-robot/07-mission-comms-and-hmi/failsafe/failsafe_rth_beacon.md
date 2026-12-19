# Failsafe, Return-to-Home and Beacon Logic

- **Baseline:** P7 (2026-12-18), revision P7-RevA
- **Status:** Host-simulation reference only; not executed on target hardware or in the field
- **Related:** [P7 README](../README.md), [Authority and operator HMI](../operator/authority_and_hmi.md), [Encrypted datalink and link manager](../communications/encrypted_datalink_and_link_manager.md), [`mission_parameters.json`](../data/mission_parameters.json), [`failsafe_cases.csv`](../data/failsafe_cases.csv)

## 1. Triggers and decision rules

Failsafe logic runs in the mission/authority state machine and is deterministic under the P7 parameters. Triggers are: link loss (no valid operator telemetry/command for the **10 s** timeout), low energy (remaining energy at or below the **15.0 Wh** reserve trigger), localization loss (P6 localization valid flag false), and critical fault (MCU/BMS/watchdog/payload-gate fault signal). The **13.32 Wh reserve floor** (20 % of 66.6 Wh usable pack) is never spent on mission return if it would breach the floor.

Return-to-home is permitted only when all of the following hold: the trigger is link loss or low energy (not localization loss or critical fault), localization is valid, no critical fault is active, and remaining energy is at least `RTH energy + reserve floor`. RTH energy is calculated at 36 W and 0.3333 m/s as `home_distance / 0.3333 × 36 / 3600` Wh. When RTH is infeasible or the trigger forbids motion, the robot performs `SAFE_STOP_AND_BEACON`: motors stop safely, the payload locks remain closed, the visible beacon/status indicator activates to aid recovery, and placement is inhibited. In every failsafe case the single placement gate receives no release command, no automatic arming occurs on relink, and the operator must initiate a fresh approval sequence after recovery. No failsafe branch can energize the payload or bypass the P5 single placement gate.

## 2. Scenario results

| Scenario | Seed | Trigger / site | Remaining vs required energy | Action | Status |
| :--- | ---: | :--- | :--- | :--- | :--- |
| `FS1_link_loss_rth` | 741 | Link loss at S4 (12.369 m home) | RTH 0.371117 Wh + floor 13.32 = required 13.691117 Wh; remaining **30.0 Wh** | Timeout 10.0 s → `RETURNING` | PASS |
| `FS2_link_loss_no_rth` | 742 | Link loss at S4 | Required 13.691117 Wh; remaining **13.5 Wh** | Timeout 10.0 s → `SAFE_STOP_AND_BEACON` | PASS |
| `FS3_low_energy_rth` | 743 | Low energy at S6 (16.401 m home) | RTH 0.492086 Wh + floor 13.32 = required 13.812086 Wh; remaining **14.0 Wh** | Immediate → `RETURNING` | PASS |
| `FS4_low_energy_no_rth` | 744 | Low energy at S6 | Required 13.812086 Wh; remaining **13.6 Wh** | Immediate → `SAFE_STOP_AND_BEACON` | PASS |
| `FS5_localization_loss` | 745 | Localization loss at S5 | Remaining 25.0 Wh; localization_valid false | Immediate → `SAFE_STOP_AND_BEACON` | PASS |
| `FS6_critical_fault` | 746 | Critical fault at S6 | Remaining 25.0 Wh; critical_fault true | Immediate → `SAFE_STOP_AND_BEACON` | PASS |

All six cases set `placement_inhibited` true, `locks_closed` true, `no_auto_arm_on_relink` true and `release_command_issued` false. Two cases return to home, four settle into safe-stop with beacon, and the summary records **0 release commands**. S4 and S6 distances and energies are recomputed independently from the site coordinates and home position in the validator.

## 3. Integration with P5, P6 and the operator station

The failsafe state is displayed to the operator and is sent to the MCU as a mode/inhibit request; the MCU owns motor stop and payload lock behaviour. On link restoration, the operator HMI shows the failsafe state and requires a new session and approval; stale telemetry (>2000 ms) cannot be used to approve. The link-loss timeout is 10 s from the acceptance criteria, while command freshness in the link layer is 1000 ms; the longer timeout prevents transient packet loss from causing premature RTH while the mission heartbeat monitors link health. Localization loss uses the P6 confidence/dropout logic as its input and does not attempt dead-reckoned return. Critical-fault handling is latched until service reset and fresh arm. The beacon is a visible status indication, not a payload release mechanism.

## 4. Limitations and not-executed scope

This is a **host-simulation reference model only**. Return-to-home is represented as a distance/energy threshold decision, not a closed-loop traversal: the reference does not model terrain, slopes, obstacles, gait adaptation, localization drift during return, RF reacquisition, battery sag or thermal derating, and it does not execute a physical return path. It assumes localization remains valid after the decision unless the trigger itself is localization loss; P6 gait/obstacle/site limits still apply. The beacon is a logical flag, not a light output or acoustic device with measured visibility. No motor stop timing, lock actuation, beacon activation, relink behaviour or field recovery was measured; **no bench, HIL or field evidence exists**. Real localization-loss and critical-fault integration with the MCU, RTH closed-loop navigation, beacon hardware, and field recovery tests remain open for P8/P9 (OA-17, RISK-012, RISK-019).
