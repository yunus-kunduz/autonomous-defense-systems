# P7 Scenario Matrix, Provenance and Limitations

- **Baseline:** P7 (2026-12-18), revision P7-RevA
- **Status:** Host-simulation reference only — deterministic stdlib Python scenarios; not a radio, cryptographic validation, human-factors trial, physics engine or field campaign
- **Related:** [P7 README](../README.md), [Route planner](../mission/route_site_geofence_planner.md), [Authority and HMI](../operator/authority_and_hmi.md), [Datalink and link manager](../communications/encrypted_datalink_and_link_manager.md), [Failsafe/RTH](../failsafe/failsafe_rth_beacon.md), [`p7_scenario_matrix.csv`](../data/p7_scenario_matrix.csv)

## 1. Determinism and provenance

The generator [`analysis/run_p7_analysis.py`](../analysis/run_p7_analysis.py) is Python 3.10–3.12 standard-library only (no numpy/scipy/matplotlib/radio stack) and deterministic: every stochastic link model uses a fixed seed from [`mission_parameters.json`](../data/mission_parameters.json). The results JSON records `inputs.parameters_sha256` and `inputs.analysis_script_sha256`; the validator rejects stale hashes, regenerates in a temporary copy and byte-compares every committed `data/` and `plots/` file, and independently recomputes route lengths/energy, A* clearance, approval/expiry logic, HMI timings, link/attack states and failsafe decisions.

Seeds: planner PL1–PL6 = 701–706; authority AU1–AU6 = 711–716; HMI1–HMI3 = 721–723; comms LK1–LK4 = 731–734; failsafe FS1–FS6 = 741–746. All 25 scenarios pass their thresholds.

## 2. Scenario matrix (25 rows)

| Domain | Scenario | Threshold | Result | Status |
| :--- | :--- | :--- | :--- | :--- |
| Planner | `PL1_nominal_route_plan` | 8 sites, spacing 1–10 m, energy ≤43.29 Wh, geofence/no-go clear | 44.491 m; 2.134863 Wh; spacing 2.828–6.083 m | PASS |
| Planner | `PL2_nogo_replan` | Raw crosses no-go → A* replan clear and inside geofence | Direct 16.401 m rejected; replan 23.000 m clear | PASS |
| Planner | `PL3_geofence_reject` | Outside geofence → rejected / `GEOFENCE_VIOLATION` | (20.5,10) outside 1–19 m; rejected | PASS |
| Planner | `PL4_site_spacing_reject` | Spacing <1.0 m → rejected / `SPACING_VIOLATION` | 0.583 m; rejected | PASS |
| Planner | `PL5_low_energy_skip_replan` | Full energy >1.6 Wh → replan ≤budget, returns home | 5 sites S1–S5, 32.148 m, 1.464536 Wh, S6–S8 skipped | PASS |
| Planner | `PL6_energy_infeasible_deny` | No feasible site set → rejected / `ENERGY_INFEASIBLE` | 0.05 Wh; 0 feasible sites; rejected | PASS |
| Authority | `AU1_hitl_two_step_approval` | 2 steps within 30 s → authorized single-gate handoff | 2 steps; step 2 at 12.0 s; 18.0 s remaining | PASS |
| Authority | `AU2_hitl_countdown_expiry` | Step 2 ≥30 s → denied / `APPROVAL_EXPIRED` | Attempt 30.1 s; denied | PASS |
| Authority | `AU3_invalid_approval_sequence` | All invalid sequences denied | 4/4 rejected | PASS |
| Authority | `AU4_hotl_allowlist_gate` | All 4 conditions + allowlisted site only | 1 authorized, 5/5 denied | PASS |
| Authority | `AU5_authority_transfer_reclaim` | Confirmed transfer/reclaim within 5 s; final HITL | 2.0 s transfer, 1.5 s reclaim; final HITL | PASS |
| Authority | `AU6_invalid_authority_transfer` | Invalid transfer → `SAFE_STOP`, never release | 4/4 `SAFE_STOP` | PASS |
| HMI | `HMI1_two_step_approval_benchmark` | ≤2 actions and ≤5 s | 2 actions; 2.55 s | PASS |
| HMI | `HMI2_hold_rth_estop_benchmark` | Each ≤2 actions and ≤3 s | HOLD 1/1.05 s; RTH 2/1.75 s; E-STOP 1/0.85 s | PASS |
| HMI | `HMI3_display_alerts_staleness` | 9 fields; alert order; stale >2000 ms invalid | 9 fields; safety_critical→payload→power→link→info; 2500 ms invalid; approval disabled | PASS |
| Comms | `LK1_aead_frame_integrity` | Roundtrip; all tamper cases rejected; stand-in not AES-GCM | 5/5 tamper rejected; `REFERENCE_AEAD_STANDIN_NOT_AES_GCM` | PASS |
| Comms | `LK2_replay_stale_unauthorized_reject` | 10/10 valid accepted; 8/8 attacks rejected | 10/10 accepted; 8/8 rejected | PASS |
| Comms | `LK3_key_rotation_revocation_zeroization` | 50 epoch-1 frames; old epoch/revoked/zeroized rejected | 50/50; stale epoch, revoked and zeroized rejected | PASS |
| Comms | `LK4_link_health_hopping_duty_latency` | Health ≥0.70; 16 channels; duty ≤5 %; EIRP ≤20 dBm; latency/telemetry ≤500 ms | Health 0.8437; 16/16 channels; duty 2.048 %; EIRP 18 dBm; latency 179.52 ms; telemetry 500 ms | PASS |
| Failsafe | `FS1_link_loss_rth` | Link loss 10 s; feasible RTH | S4, 30 Wh ≥13.691117 Wh → `RETURNING` | PASS |
| Failsafe | `FS2_link_loss_no_rth` | Link loss 10 s; infeasible RTH | S4, 13.5 Wh <13.691117 Wh → `SAFE_STOP_AND_BEACON` | PASS |
| Failsafe | `FS3_low_energy_rth` | Low energy; feasible RTH | S6, 14.0 Wh ≥13.812086 Wh → `RETURNING` | PASS |
| Failsafe | `FS4_low_energy_no_rth` | Low energy; infeasible RTH | S6, 13.6 Wh <13.812086 Wh → `SAFE_STOP_AND_BEACON` | PASS |
| Failsafe | `FS5_localization_loss` | Localization loss → safe stop + beacon | `SAFE_STOP_AND_BEACON` | PASS |
| Failsafe | `FS6_critical_fault` | Critical fault → safe stop + beacon | `SAFE_STOP_AND_BEACON` | PASS |

Machine-readable rows are in [`p7_scenario_matrix.csv`](../data/p7_scenario_matrix.csv). The full JSON includes all scenario details, route waypoints, authority/link event logs, HMI benchmarks, failsafe cases, scenario matrix, traceability and safety flags.

## 3. Generated outputs

| Output | Path | Notes |
| :--- | :--- | :--- |
| Analysis results | `data/p7_analysis_results.json` | Complete deterministic JSON with input hashes and safety flags |
| Planner route | `data/planner_route.csv` | 10 waypoint rows (HOME → S1–S8 → HOME) with cumulative distance and checks |
| Authority events | `data/authority_events.csv` | HITL/HOTL approval and transfer events (21 rows) |
| HMI benchmarks | `data/hmi_benchmarks.csv` | 4 benchmark rows with actions, time, limits and pass flags |
| Link events | `data/link_events.csv` | Frame integrity, attack rejections, key lifecycle and link-health events |
| Failsafe cases | `data/failsafe_cases.csv` | 6 trigger/energy/action/beacon/lock rows |
| Scenario matrix | `data/p7_scenario_matrix.csv` | 25 rows with seed, metric, threshold, result and evidence path |
| Traceability | `data/p7_traceability.csv` | 14 rows mapped to P1 requirements |
| Route plot | `plots/route_geofence.svg` | Geofence, no-go zones, nominal route and A* replan |
| HMI plot | `plots/hmi_action_times.svg` | Approval/hold/RTH/E-stop times versus limits |
| Link/failsafe plot | `plots/link_health_failsafe.svg` | Link health over 200 frames and failsafe decisions |

## 4. Limitations

- **No real crypto:** the reference AEAD stand-in is not AES-256-GCM and has no formal cryptographic proof or side-channel assessment; real AES-256-GCM, key storage and zeroization must be implemented and verified on target (OA-13).
- **No radio/RF:** hopping, RSSI, loss and latency are seeded synthetic models; 500 m range, 2.048 % duty and 18 dBm EIRP are configured design targets, not measurements or regulatory approvals.
- **No human-factors trial:** HMI timings are fixed action-latency sums plus 0.2 s render and 0.15 s ack, not measured operator performance or usability.
- **Planner is 2-D and simple:** 0.25 m grid, 4-connected A* with 0.3 m inflation, straight-leg route length, no terrain/dynamic obstacle/actuator model; energy replan drops sites from the end.
- **Failsafe is decision-level:** RTH is an energy/distance threshold, not a closed-loop path; beacon is a logical flag; motor stop/lock/relink timing not measured.
- **Single-seed scenarios:** each scenario uses one pinned seed; no Monte Carlo distribution, sensitivity study or target execution.
- **No external evidence:** no bench, RF, HIL, environmental chamber, EMC, human-factors or field test was executed; target execution is not executed and **no bench or field evidence exists**. ECR-0001 remains proposed and the SRS baseline is unchanged; the P5 single placement gate remains the only release path.

## 5. Reproduce

```bash
cd stage-2/02-biomimetic-marker-robot
python3 07-mission-comms-and-hmi/analysis/run_p7_analysis.py
python3 11-configuration-and-toolchain/scripts/validate_mission.py
python3 -m pytest 11-configuration-and-toolchain/tests -q
```

Regenerating after any parameter or generator edit must leave the committed `data/` and `plots/` unchanged (`git diff --exit-code`); the validator checks the input hashes and deterministic regeneration. All numbers in this baseline are reproducible host-simulation values only.
