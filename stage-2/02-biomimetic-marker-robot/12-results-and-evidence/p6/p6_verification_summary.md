# P6 Verification Summary — Perception, SLAM and Terrain-Adaptive Autonomy

- **Baseline:** P6 (2026-12-18), revision P6-RevA
- **Status:** Host-simulation reference only; no bench, HIL, physics-engine, environmental, EMC or field evidence

## 1. Executed commands and results

All commands were run from `stage-2/02-biomimetic-marker-robot/` with Python 3.12.3; the P6 generator and validator use the Python standard library only.

| Command | Result |
| :--- | :--- |
| `python3 06-perception-and-autonomy/analysis/run_p6_analysis.py` | PASS — SLAM drift 0.022 %, loop-closure error 0.0133 m, min obstacle clearance 0.35 m, min gait static margin 36.699 mm, site cases 15 (12/12 negatives rejected), 15 scenarios, overall `PASS_HOST_REFERENCE` |
| `python3 11-configuration-and-toolchain/scripts/validate_perception.py` | PASS — required P6 files/headings/phrases, input hashes, deterministic scenario recomputation, independent gait/site/obstacle checks, CSV/plot/traceability checks, boundary scans |
| `python3 -m pytest 11-configuration-and-toolchain/tests -q` | PASS — 93 tests across P0–P6 (14 P0/P1 + 12 P2 + 15 P3 + 21 P4 + 13 P5 + 18 P6) |
| `git diff --exit-code -- 06-perception-and-autonomy/data 06-perception-and-autonomy/plots` | PASS — regeneration is deterministic and produces no diff |

`p6_analysis_results.json` records `inputs.parameters_sha256` and `inputs.analysis_script_sha256`. Any edit to `perception_parameters.json` or `run_p6_analysis.py` requires re-running the generator and validator; stale hashes are rejected.

## 2. Key computed results

- **Sensor model budget:** 8 channels, all `HOST_REFERENCE_ONLY` — IMU 200 Hz, leg odometry 200 Hz, VIO 20 Hz, LiDAR 10 Hz (0.1–10 m map, 0.1–3.0 m obstacle window, 3 % outliers), ToF 25 Hz (0.1–3.0 m), GNSS 1 Hz (disabled in reference), foot force 200 Hz, joint encoder 200 Hz; timeouts 10–2000 ms and latencies 5–200 ms.
- **GNSS-denied SLAM (S1, seed 601):** mapped 20 m × 20 m world, 12 landmarks, 60.566 m rounded-rectangle loop, 62 keyframes, 306 landmark observations, 8 outliers, 181.7 s at 0.3333 m/s. Open-loop leg+IMU drift 1.308 %; fused open-loop 0.317 %; loop detected at 0.192 m / 3.666°; loop residual 0.192 m → 0.0137 m; **SLAM drift 0.022 %** (≤2 %), **loop-closure error 0.0133 m** (≤0.10 m), ATE RMSE 0.0135 m, max error 0.0307 m; solver 12 iterations, last step 4e-9.
- **GNSS spoof rejection (S2, seed 602):** 132/132 post-spoof fixes rejected, 0 accepted; spoof offset +5.0 m / −2.0 m; maximum innovation 5.5466 m against 0.5 m gate; pose unaffected; SLAM drift 0.005 %, final error 0.0032 m.
- **Localization loss failsafe (S3, seed 603):** dropout at 60.0 s; 0.5 s hold; 0.15/s decay from 0.95 to 0.50; detection at 63.5 s (3.5 s delay); `SAFE_STOP`; placement inhibited.
- **Obstacle/person safety:** O1 (seed 611) detected 2.958 m, lateral offset 0.83 m, min clearance **0.35 m**; O2 (seed 612) detected 2.994 m, stop start 15.30 s, stop complete 15.95 s, min clearance **0.567 m**; O3 (seed 613) initial range 0.140 m ≤0.15 m, latency 40 ms, clearance 0.132 m optimistic / **0.092 m braking-aware** (0.04 m stopping distance at 0.5 m/s²; validator envelope 0.05–0.15 m); O4 (seed 614) loss 1.0 s, latency 40 ms, stopping distance 0.1111 m, safe stop 1.707 s, placement inhibited.
- **Terrain-adaptive gait:** G1 flat 100 mm stride → **36.699 mm** margin at 0.3333 m/s; G2 10° → 70 mm stride, 37.473 mm, 0.2333 m/s; G3 20° → 40 mm stride, **37.463 mm**, 0.1333 m/s, full 100 mm stride 11.482 mm prohibited; G4 mixed 0/10/20/10/0° min 36.699 mm, adapt within one 0.6 s cycle; G5 slip detection 0.1 s + recovery 0.9 s = 1.0 s total, 80 mm recovery stride, 45.359 mm margin; G6 stuck-leg detection 0.2 s + safe stop 0.6 s = **0.80 s**, 5 stance legs, 80.000 mm standing margin, payload locked, no release command; G7 100 mm step / 150 mm body raise / 10 mm clearance / P3 reach 0.79139, **dynamic step traversal NOT_EXECUTED**.
- **Placement-site verification:** 15 cases (3 positive, 12 negative); **3/3 accepted, 12/12 rejected fail-closed**; site confidences 0.950 (SV-01), 0.825 (SV-02), 0.900 (SV-03); gates 0.15 m position, 15° slope, 0.20 m clearance, 500 ms pose age, 0.70 localization confidence, 0.80 visual confidence (0.90 operator floor), 0.75 site confidence.
- **Outputs:** 15 scenario matrix rows; 14 traceability rows; 6 CSVs; 3 SVG plots (`localization_loop.svg`, `drift_and_closure.svg`, `gait_static_margin.svg`).

## 3. Not executed

No camera, LiDAR, ToF, IMU, GNSS receiver, SoC, actuator or prototype was used. No physics engine, ROS 2/Gazebo, 3-D rigid-body/contact simulation, real-sensor replay, hardware-in-the-loop, bench, environmental chamber, EMC chamber, drop/impact, endurance or field test was executed; **no bench** or field evidence exists. Unknown-environment SLAM, 3-D LiDAR mapping, visual place recognition, degraded visibility (dust/rain/darkness/smoke), dynamic obstacle tracking and dynamic 100 mm step traversal were not simulated. Site verification is policy-level scalar evaluation, not visual recognition or operator-station workflow. All results are host simulation reference only and **not executed** on hardware.

## 4. P6 test inventory (18 tests)

| # | Test | Focus |
| ---: | :--- | :--- |
| 1 | `test_perception_validation_passes` | Full P6 validator exit code and success message |
| 2 | `test_sensor_model_budget` | 8 sensors, rates/timeouts/latencies, `HOST_REFERENCE_ONLY`, CSV rows |
| 3 | `test_localization_reference_thresholds` | S1 drift 0.022 %, closure 0.0133 m, thresholds, GNSS disabled, path 60.566 m |
| 4 | `test_gnss_spoof_and_localization_loss` | S2 0 accepted / 132 rejected and innovation gate; S3 3.5 s detection, safe stop, placement inhibited |
| 5 | `test_obstacle_and_person_scenarios` | O1–O4 thresholds, clearance, stop/estop latency, perception-loss safe stop and CSV events |
| 6 | `test_gait_slope_adaptation` | G1–G4 margins, 20° 40 mm stride and full-stride prohibition, mixed profile |
| 7 | `test_slip_and_stuck_recovery` | G5 1.0 s recovery, G6 0.8 s safe stop / 5 stance legs / payload locked, G7 NOT_EXECUTED |
| 8 | `test_site_verification_fail_closed` | 3/3 positive, 12/12 negative reject, reason codes, advisory-only flags |
| 9 | `test_scenario_matrix_and_plots` | 15 matrix rows all pass, evidence paths, 3 SVG plots and host labels |
| 10 | `test_analysis_is_deterministic` | Regenerating in a temp copy reproduces committed JSON/CSV/SVG bytes |
| 11 | `test_forged_slam_result_is_rejected` | Tampered drift value rejected by recomputation |
| 12 | `test_tampered_obstacle_csv_is_rejected` | Tampered clearance CSV rejected against results/recomputation |
| 13 | `test_forged_site_acceptance_is_rejected` | Negative case forged to accept is rejected |
| 14 | `test_parameter_tamper_is_rejected` | Parameter edit with refreshed hash rejected by recomputation |
| 15 | `test_forbidden_identifier_in_doc_is_rejected` | Forbidden identifier in required doc rejected |
| 16 | `test_missing_required_phrase_is_rejected` | Removing honesty/limitation phrase rejected |
| 17 | `test_unknown_traceability_requirement_is_rejected` | Unknown P1 requirement ID rejected |
| 18 | `test_safety_flag_tamper_is_rejected` | Disabled safety flag / changed release-authority summary rejected |

## 5. Limitations and open items

- OA-01: ECR-0001 remains proposed, not approved; thermal chamber and touch-guard tests open.
- OA-02/OA-16: supplier cell/BMS/actuator/avionics/sensor/SoC data not selected; mass and power allocations remain analytical.
- OA-04/OA-15: external bench, UN 38.3/IEC 62133, chamber, EMC, HIL, physics-engine simulation, real-sensor replay, outdoor terrain/obstacle/field verification not executed.
- OA-05/OA-06: actuator continuous torque and 20° slope speed/requirement gap remain open; P6 confirms the 40 mm stride prohibition logic only in the kinematic/static model.
- OA-07/OA-08: sealing/IP67, detailed FEA/CFD, full CAD/CAM and first-article inspection remain open.
- OA-09/OA-10: BMS fault injection and cold-weather CONOPS/heater verification remain open.
- OA-11/OA-12/OA-13/OA-14: schematic/PCB/EDA, ARM target build/bring-up/timing, link crypto/secure boot/tamper backup, SoC service/SPI/HIL and reserved `SITE_STATUS`/`ACK` frames remain open.
- Single-seed reference scenarios are not a Monte Carlo or field distribution; P6 has no certification, compliance or production claim. The SRS baseline is unchanged.
