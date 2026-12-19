# P7 Verification Summary — Mission Autonomy, Operator Station, Communications and Failsafe

- **Baseline:** P7 (2026-12-18), revision P7-RevA
- **Status:** Host-simulation reference only; no bench, HIL, RF, cryptographic-validation, human-factors, environmental, EMC or field evidence

## 1. Executed commands and results

All commands were run from `stage-2/02-biomimetic-marker-robot/` with Python 3.12.3; the P7 generator and validator use the Python standard library only.

| Command | Result |
| :--- | :--- |
| `python3 07-mission-comms-and-hmi/analysis/run_p7_analysis.py` | PASS — route 44.491 m, sites 8, approval 2 actions / 2.55 s, health 0.8437, duty 2.048 %, failsafe returning 2 / safe-stop+beacon 4, scenarios 25/25, overall `PASS_HOST_REFERENCE` |
| `python3 11-configuration-and-toolchain/scripts/validate_mission.py` | PASS — required P7 files/headings/phrases, parameter schema/flags, input hashes, deterministic regeneration, independent planner/authority/HMI/link/failsafe recomputation, CSV/matrix/traceability/plot checks, boundary scans |
| `python3 -m pytest 11-configuration-and-toolchain/tests -q` | PASS — 111 tests across P0–P7 (14 P0/P1 + 12 P2 + 15 P3 + 21 P4 + 13 P5 + 18 P6 + 18 P7) |
| `git diff --exit-code -- 07-mission-comms-and-hmi/data 07-mission-comms-and-hmi/plots` | PASS — regeneration is deterministic and produces no diff |

`p7_analysis_results.json` records `inputs.parameters_sha256` and `inputs.analysis_script_sha256`. Any edit to `mission_parameters.json` or `run_p7_analysis.py` requires re-running the generator and validator; stale hashes are rejected.

## 2. Key computed results

- **Route/site/geofence planner (PL1–PL6, seeds 701–706):** 20 m × 20 m world, home (2,2), geofence x/y 1–19 m, no-go Z1 x 7–9 / y 6–8 and Z2 x 12.5–14.5 / y 9.5–11.5, 8 sites S1–S8, spacing limits 1–10 m, 0.25 m A* grid, 0.3 m obstacle inflation. PL1 nominal loop HOME→S1…S8→HOME = **44.491 m**, **2.134863 Wh** (walk 1.334863 Wh + placement 0.8 Wh) of 43.29 Wh, spacing 2.828–6.083 m, geofence/no-go clear; PL2 direct home→S6 16.401 m crosses no-go and is replanned via (2,12) to **23.000 m** clear and inside geofence; PL3 point (20.5,10) outside geofence → `REJECTED` / `GEOFENCE_VIOLATION`; PL4 spacing 0.583 m < 1.0 m → `REJECTED` / `SPACING_VIOLATION`; PL5 1.6 Wh budget skips S6/S7/S8 → 5 sites S1–S5, **32.148 m**, **1.464536 Wh**, returns home; PL6 0.05 Wh budget → 0 feasible sites, `ENERGY_INFEASIBLE`.
- **Authority (AU1–AU6, seeds 711–716):** default HITL, 2-step approval, 30 s countdown, deny on expiry. AU1 step 1 at 0.0 s + step 2 at 12.0 s → `AUTHORIZED`, 18.0 s remaining, scope `SINGLE_SITE_GATE_HANDOFF_ONLY`; AU2 step 2 at 30.1 s → `DENIED` / `APPROVAL_EXPIRED`; AU3 4/4 invalid sequences denied (`STEP1_MISSING`, `APPROVAL_NOT_REQUESTED`, `APPROVAL_EXPIRED`, `STEP1_MISSING`); AU4 HOTL allowlist S2–S5 with four required conditions → 1 authorised (S3, all true) and **5/5 denied** (each condition false + S8 unlisted); AU5 confirmed transfer at 100→102 s (2.0 s) and reclaim at 200→201.5 s (1.5 s), final HITL; AU6 unconfirmed/expired (5.1 s > 5.0 s)/session-mismatch/ambiguous-target → **4/4 `SAFE_STOP`**. Release authority summary: `NONE_ADVISORY_ONLY_TO_P5_PLACEMENT_GATE`.
- **Operator HMI (HMI1–HMI3, seeds 721–723):** HMI1 two-step approval **2 actions / 2.55 s** (limits ≤2 / ≤5 s); HMI2 HOLD **1 / 1.05 s**, RTH **2 / 1.75 s**, E-STOP **1 / 0.85 s** (limits ≤2 / ≤3 s each); HMI3 all 9 display fields present (map, route, sites, pose, payload_count_lock, battery, link_health, camera_view, alerts), alerts reordered from `[info, link, safety_critical, payload, power]` to `[safety_critical, payload, power, link, info]`, stale telemetry 2500 ms > 2000 ms marked invalid with approval disabled, fresh 500 ms valid with approval enabled.
- **Encrypted datalink and link manager (LK1–LK4, seeds 731–734):** reference AEAD stand-in `REFERENCE_AEAD_STANDIN_NOT_AES_GCM` (32 B key, 12 B nonce, 16 B tag, CRC-32, `aes_gcm_validation=false`). LK1 roundtrip OK, ciphertext differs, **5/5 tamper cases rejected** (`tampered_tag`, `tampered_ciphertext`, `wrong_device_key`, `tampered_header_aad` → `AUTH_FAILED`; `corrupt_crc` → `CRC_MISMATCH`). LK2 **10/10** valid commands accepted, **8/8 attack cases rejected** (`replayed_sequence` → `REPLAY_DETECTED`, `duplicate_frame`, `stale_timestamp`, `future_timestamp`, `unauthorized_command`, `session_mismatch`, `bad_tag`, `corrupt_crc`); replay window 64, command timeout 1000 ms, skew limit 100 ms. LK3 **50/50** epoch-1 frames verified, epoch-2 frame accepted, old epoch → `KEY_EPOCH_STALE`, revoked device → `KEY_REVOKED`, zeroized key → `KEY_ZEROIZED_OR_INVALID`. LK4 200 frames at 10 Hz: 200 delivered / 0 lost, mean RSSI −77.99 dBm, mean latency **179.52 ms** ≤500 ms, telemetry period **500 ms**, latency score 0.641, signal score 0.7337, health **0.8437** ≥0.70; **16/16** channels used with consecutive hops distinct and in range; duty **2.048 %** ≤5 % (10 Hz × 64 B × 8 / 250 kbit/s), EIRP **18.0 dBm** ≤20 dBm, nominal range 500 m (design target, not measured).
- **Failsafe/RTH/beacon (FS1–FS6, seeds 741–746):** 10 s link-loss timeout, reserve floor 13.32 Wh, RTH energy at 36 W / 0.3333 m/s. FS1 link loss at S4 (12.369 m, RTH 0.371117 Wh, required 13.691117 Wh) with 30 Wh → `RETURNING`; FS2 with 13.5 Wh → `SAFE_STOP_AND_BEACON`; FS3 low energy at S6 (16.401 m, RTH 0.492086 Wh, required 13.812086 Wh) with 14.0 Wh → `RETURNING`; FS4 with 13.6 Wh → `SAFE_STOP_AND_BEACON`; FS5 localization loss at S5 → `SAFE_STOP_AND_BEACON`; FS6 critical fault at S6 → `SAFE_STOP_AND_BEACON`. All six: placement inhibited, locks closed, no auto-arm on relink, `release_command_issued=false`; returning 2, safe-stop+beacon 4, release commands 0.
- **Outputs and traceability:** 25 scenario matrix rows all PASS; 14 traceability rows mapped to P1 SYS/SWR/SAF IDs; 7 CSVs (`planner_route.csv` 10 rows, `authority_events.csv` 21 rows, `hmi_benchmarks.csv` 4 rows, `link_events.csv` 33 rows, `failsafe_cases.csv` 6 rows, `p7_scenario_matrix.csv` 25 rows, `p7_traceability.csv` 14 rows); 3 SVG plots (`route_geofence.svg`, `hmi_action_times.svg`, `link_health_failsafe.svg`); all 11 safety flags true; `bench_or_field_evidence=NONE`.

## 3. Not executed

No radio transceiver, antenna, spectrum analyzer, interference/jamming source, RF range test, channel-hopping timing measurement or regulatory spectrum approval was executed. The reference AEAD stand-in is **not AES-256-GCM** and has no cryptographic proof, side-channel assessment or hardware key-storage/zeroization test. No operator terminal, touchscreen, controller or human operator was used; HMI times are a fixed-latency model with synthetic action delays, not human-factors data. No mission planner, authority manager or link manager was run on target hardware; no HIL, bench, environmental chamber, EMC chamber, endurance or field trial was executed and **no bench** or field evidence exists. Route planning is 2-D straight-leg with simple A* and no terrain/dynamics; beacon is a logical flag; RTH is a distance/energy threshold decision, not a closed-loop return path. All results are host-simulation reference only and **not executed** on hardware.

## 4. P7 test inventory (18 tests)

| # | Test | Focus |
| ---: | :--- | :--- |
| 1 | `test_mission_validation_passes` | Full P7 validator exit code and success message |
| 2 | `test_route_planner_nominal_and_rejections` | PL1 44.491 m / 2.134863 Wh / 8 sites; PL2 A* replan 23.000 m; PL3 geofence and PL4 spacing rejects |
| 3 | `test_energy_replan_and_infeasible_deny` | PL5 skips S6–S8 → 5 sites 1.464536 Wh returns home; PL6 `ENERGY_INFEASIBLE`; route CSV rows |
| 4 | `test_hitl_approval_and_countdown` | AU1 two steps authorised with 18 s remaining; AU2 30.1 s denied `APPROVAL_EXPIRED`; AU3 4/4 invalid sequences |
| 5 | `test_hotl_allowlist_and_transfer_fail_closed` | AU4 allowlist 4 conditions 1/5; AU5 transfer/reclaim final HITL; AU6 4/4 `SAFE_STOP`; advisory-only release authority |
| 6 | `test_hmi_benchmarks_and_display` | Approval 2 / 2.55 s, HOLD 1 / 1.05 s, RTH 2 / 1.75 s, E-STOP 1 / 0.85 s; 9 fields, alert order, stale invalidation |
| 7 | `test_reference_aead_tamper_rejection` | Stand-in label, sizes, `aes_gcm_validation=false`, 5/5 tamper rejected with expected reason codes |
| 8 | `test_replay_stale_unauthorized_rejection` | 10/10 valid accepted, 8/8 attacks rejected, replay window/timeouts, CSV event rows |
| 9 | `test_key_lifecycle_and_link_budget` | LK3 50/50 epoch-1 frames and stale/revoked/zeroized rejection; LK4 health 0.8437, 16 channels, duty 2.048 %, EIRP 18 dBm, latency 179.52 ms, telemetry 500 ms |
| 10 | `test_failsafe_rth_and_beacon` | FS1/FS3 `RETURNING`, FS2/FS4/FS5/FS6 `SAFE_STOP_AND_BEACON`, energy thresholds, lock/placement/no-release flags, CSV rows |
| 11 | `test_scenario_matrix_traceability_and_plots` | 25 matrix rows PASS, evidence paths, 14 traceability rows, 3 SVG plots with host labels |
| 12 | `test_analysis_is_deterministic` | Regenerating in a temp copy reproduces committed JSON/CSV/SVG bytes |
| 13 | `test_forged_failsafe_decision_is_rejected` | Tampered FS2 action to `RETURNING` rejected by independent recomputation and regeneration |
| 14 | `test_tampered_authority_csv_is_rejected` | Tampered approval expiry row rejected against results JSON/recomputation |
| 15 | `test_parameter_tamper_is_rejected` | Changed countdown/reserve with refreshed hash rejected by parameter checks and determinism |
| 16 | `test_forbidden_identifier_in_doc_is_rejected` | Forbidden identifier in required doc rejected |
| 17 | `test_missing_required_phrase_is_rejected` | Removing honesty/limitation phrase rejected |
| 18 | `test_safety_flag_and_traceability_tamper_are_rejected` | Disabled safety flag, forged release authority and unknown requirement ID rejected |

## 5. Limitations and open items

- **Crypto:** reference AEAD stand-in only, **not AES-256-GCM**; real validated AES-256-GCM implementation, key lifecycle/secure storage, hardware zeroization and tamper backup domain remain open (OA-13, OA-17, RISK-014).
- **RF/regulatory:** channel hopping, RSSI, loss and latency are seeded synthetic models; 500 m range, 2.048 % duty cycle and 18 dBm EIRP are configured targets, not measured emissions or spectrum approvals (OA-17, RISK-020).
- **Human factors:** HMI action times are fixed-latency sums plus 0.2 s render and 0.15 s acknowledgment, not measured operator performance; usability, glove/sunlight/rain readability, alert fatigue and multi-operator handover remain untested (OA-17, RISK-013, RISK-021).
- **Planner/failsafe:** 2-D straight-leg planner with 4-connected A* and simple end-dropping energy replan; RTH is a distance/energy threshold, not closed-loop navigation; beacon is a logical flag; no terrain, actuator dynamics, localization drift during return or relink timing is modelled.
- **External evidence:** no bench, RF, HIL, environmental chamber, EMC, human-factors or field test was executed; **no bench or field evidence exists**. All 25 seeded single-run scenarios lack Monte Carlo distributions or hardware validation (OA-04, OA-15, OA-17, RISK-019).
- **Carried actions:** OA-01, OA-02, OA-04, OA-05, OA-06, OA-07, OA-08, OA-09, OA-10, OA-11, OA-12, OA-13, OA-14, OA-15, OA-16 remain open; OA-17 added. ECR-0001 remains proposed, not approved; SRS baseline unchanged; P5 single placement gate remains the only release path; no certification, compliance or production claim is made.
