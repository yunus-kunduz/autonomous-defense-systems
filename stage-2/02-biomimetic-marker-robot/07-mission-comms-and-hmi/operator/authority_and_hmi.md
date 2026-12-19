# Authority Model and Operator HMI

- **Baseline:** P7 (2026-12-18), revision P7-RevA
- **Status:** Host-simulation reference only; operator timings are fixed-latency models, not human-factors measurements
- **Related:** [P7 README](../README.md), [Route planner](../mission/route_site_geofence_planner.md), [Failsafe and RTH](../failsafe/failsafe_rth_beacon.md), [`mission_parameters.json`](../data/mission_parameters.json), [`authority_events.csv`](../data/authority_events.csv), [`hmi_benchmarks.csv`](../data/hmi_benchmarks.csv)

## 1. Authority modes and default-deny

P7 implements the P2 `SM-MA-001` authority handoff semantics at host-reference level. **HITL is the default mode**; **HOTL** is permitted only when the site is on the pre-authorised allowlist and four conditions are simultaneously true: the allowlist is active, HOTL is enabled by the operator, the operator inhibit is clear, and all release interlocks are valid. HOTL is a batch-handoff convenience, not a release path: every marker placement still passes through the P5 `payload_gate.c` single placement gate and its 11 interlocks. The operator cannot bypass the gate, cannot energize a payload cell directly and cannot arm the system remotely.

| Rule | Value |
| :--- | :--- |
| Default mode | HITL |
| Modes | HITL, HOTL |
| HITL approval steps | 2 (step 1 request, step 2 confirm) |
| Approval countdown | 30 s from step 1 |
| Expiry action | DENY (`APPROVAL_EXPIRED`) |
| HOTL allowlist | S2, S3, S4, S5 |
| HOTL required conditions | allowlist active, operator HOTL enabled, operator inhibit clear, all release interlocks valid |
| Transfer timeout | 5.0 s, explicit confirmation required |
| Invalid transfer result | `SAFE_STOP`, never a release |

## 2. HITL, HOTL and transfer scenarios

| Scenario | Seed | Subcase | Result | Status |
| :--- | ---: | :--- | :--- | :--- |
| `AU1_hitl_two_step_approval` | 711 | Step 1 at 0.0 s, step 2 at 12.0 s, countdown 30 s | `AUTHORIZED`, 12.0 s elapsed, 18.0 s remaining, scope `SINGLE_SITE_GATE_HANDOFF_ONLY` | PASS |
| `AU2_hitl_countdown_expiry` | 712 | Step 2 attempted at 30.1 s | `DENIED` / `APPROVAL_EXPIRED`; no authorization | PASS |
| `AU3_invalid_approval_sequence` | 713 | Step 2 without step 1; approval not requested; duplicate after expiry; reused step 1 | 4/4 denied (`STEP1_MISSING`, `APPROVAL_NOT_REQUESTED`, `APPROVAL_EXPIRED`, `STEP1_MISSING`) | PASS |
| `AU4_hotl_allowlist_gate` | 714 | S3 with all four conditions true; each condition false; S8 unlisted | 1 authorised (all true, S3), **5/5 denied** (four condition subcases + `SITE_NOT_ALLOWLISTED`) | PASS |
| `AU5_authority_transfer_reclaim` | 715 | HITL→HOTL at 100→102 s; HOTL→HITL reclaim at 200→201.5 s | Both `TRANSFER_CONFIRMED`, delays 2.0 s / 1.5 s, final mode HITL | PASS |
| `AU6_invalid_authority_transfer` | 716 | Unconfirmed; expired (5.1 s > 5.0 s); session mismatch; ambiguous target mode | **4/4 `SAFE_STOP`**, accepted false, no release | PASS |

Any approval timeout, missing step, replayed approval, HOTL condition failure, unlisted site or invalid transfer fails closed: no authorization is issued to the P5 gate, placement is inhibited and the vehicle remains safe. A relink after authority loss never auto-arms; the operator must start a fresh HITL approval.

## 3. Operator HMI requirements and benchmarks

The HMI shows nine required display fields: map, route, sites, pose, payload count/lock state, battery, link health, camera view and alerts. Alerts are prioritised in order: `safety_critical`, `security`, `failsafe`, `payload`, `power`, `link`, `navigation`, `info`. The displayed telemetry age is checked every update; **stale telemetry older than 2000 ms marks the display invalid and disables approval**. The approval countdown (30 s) is visible, and expiry immediately reverts the pending action to denied.

| Benchmark | Actions | Limit | Time | Limit | Result |
| :--- | ---: | ---: | ---: | ---: | :--- |
| Two-step approval | 2 | ≤2 | **2.55 s** | ≤5 s | PASS |
| HOLD | 1 | ≤2 | **1.05 s** | ≤3 s | PASS |
| RTH | 2 | ≤2 | **1.75 s** | ≤3 s | PASS |
| E-STOP | 1 | ≤2 | **0.85 s** | ≤3 s | PASS |

The model sums fixed action latencies (approval 1.0 s + 1.2 s, HOLD 0.7 s, RTH 0.8 s + 0.6 s, E-STOP 0.5 s) with 0.2 s UI render and 0.15 s command acknowledgement. Scenario `HMI3_display_alerts_staleness` (seed 723) confirms all 9 fields are present, raw alerts `[info, link, safety_critical, payload, power]` are ordered as `[safety_critical, payload, power, link, info]`, stale telemetry at 2500 ms is marked invalid with approval disabled, and fresh telemetry at 500 ms remains valid with approval enabled.

## 4. Integration, boundary and limitations

Approval events are recorded in [`authority_events.csv`](../data/authority_events.csv) and benchmark rows in [`hmi_benchmarks.csv`](../data/hmi_benchmarks.csv). The HMI is an operator-decision station: it displays P6 pose/site/clearance advisories, P4 battery state and P7 link/failsafe state, and sends operator decisions to the authority state machine. It has **no direct release authority**; the P5 single placement gate remains the only release path and the operator cannot bypass it. The P7 HMI benchmark is a host-simulation reference model with synthetic action latencies; it is not a human-factors trial, usability study, bench demonstration or field demonstration. No screen, controller, touch input, latency measurement or operator was used; no bench or field evidence exists. Alert fatigue, screen readability in sunlight/rain, glove operation, false-alarm rates and multi-operator handover remain open for P8/P9 human-factors evaluation (OA-17, RISK-013/RISK-021).
