# GNSS-Denied Localization and Pose-Graph SLAM Report (P6)

- **Baseline:** P6 (2026-12-18), revision P6-RevA
- **Status:** Host-simulation reference only — 2-D pose-graph SLAM in a mapped 20 m × 20 m loop, not a hardware or field demonstration
- **Related:** [P6 README](../README.md), [Sensor models](../perception/sensor_suite_and_models.md), [Scenario matrix](../simulation/scenario_matrix_and_limitations.md), [`p6_analysis_results.json`](../data/p6_analysis_results.json)

## 1. Scope and boundary

This report covers the GNSS-denied localization chain: IMU, leg odometry, camera VIO and LiDAR landmark observations fused into a pose/graph estimate with loop closure. GNSS/RTK is disabled in the reference run and modelled separately for spoof rejection. The output is a pose and confidence advisory for navigation and site verification; it does not command motors or the placement gate.

## 2. World and trajectory

The reference world is a 20 m × 20 m mapped area centred at (10, 10) m with a 12-landmark surveyed map and a rounded-rectangle loop (half-extent 8 m, corner radius 2 m). The loop length is **60.566 m**; at the nominal 0.3333 m/s hexapod speed the traversal takes 181.7 s. Keyframes are placed every 1.0 m (62 keyframes); each keyframe observes all surveyed landmarks within 0.1–10 m.

## 3. Fusion and pose-graph model

At 10 Hz, the fused estimate integrates a 50/50 leg-odometry/VIO linear delta and a 50/50 IMU/VIO yaw delta. The open-loop comparison integrates leg odometry and IMU alone, including an 0.8 % scale bias and injected slip pulses at 70–72 s and 121–122 s. Landmark observations are generated from ground truth with 0.02 m range noise, 0.2° bearing noise and 3 % outliers offset by 1.5 m; a Huber-style robust weight reduces outlier influence. The pose graph contains odometry edges (0.03 m position sigma, 0.01 rad yaw sigma) and landmark observations, solved by damped Gauss–Newton (12 iterations, damping 0.001). The loop-closure factor uses 0.025 m / 0.008 rad sigma after a gate of 0.8 m and 20°.

## 4. Loop closure and drift results

| Metric | Result | Threshold | Status |
| :--- | ---: | ---: | :--- |
| Path length | 60.566 m | — | Reference |
| Keyframes / landmark observations / outliers | 62 / 306 / 8 | — | Reference |
| Open-loop leg+IMU drift | 1.308 % | — | Comparison only |
| Fused open-loop drift | 0.317 % | — | Comparison only |
| Loop gate before closure | 0.192 m, 3.666° | ≤0.8 m, ≤20° | Detected |
| Loop residual before → after | 0.192 m → 0.0137 m | — | Corrected |
| Loop-closure endpoint error | **0.0133 m** | ≤0.10 m | PASS |
| SLAM relative drift | **0.022 %** | ≤2.0 % | PASS |
| SLAM ATE RMSE / max error | 0.0135 m / 0.0307 m | — | Reference |

The open-loop leg+IMU comparison stays below the 2 % threshold only because the injected scale bias and slip pulses are modest; it is not a substitute for SLAM. The SLAM result satisfies both exit thresholds by a wide margin in this mapped, low-noise, 2-D reference scenario.

## 5. GNSS spoof rejection

Scenario S2 enables a fused estimator identical to S1 but publishes a spoofed GNSS fix from 50 s onward with a +5.0 m / −2.0 m offset. Each fix is compared with the propagated fused prediction using a 0.5 m innovation gate. After the spoof start, **132 fixes were rejected and 0 accepted**; the maximum innovation was **5.5466 m**. The pose-graph SLAM drift in this seed is 0.005 % and the final error is 0.0032 m; the spoofed offset does **not affect the pose**. This verifies the innovation-gate logic in the reference model, not a real receiver's multipath/spoofing behaviour.

## 6. Localization-loss failsafe

Scenario S3 drops localization input at 60.0 s. Confidence starts at 0.95, holds for 0.5 s, then decays at 0.15/s to the 0.50 threshold. Loss is detected at **63.5 s** (3.5 s after the dropout). The autonomy layer commands `SAFE_STOP` and inhibits site placement; payload locks remain closed and no release command is issued. The timeout/decay values match the P5 IPC/authority baseline; the MCU-side 100 ms frame timeout and 300 ms heartbeat window are unchanged.

## 7. Limitations

The reference uses a known 12-landmark map in a bounded 20 m × 20 m area, a planar 2-D pose graph, white-noise landmark/odometry models and a synthetic slip profile. It does **not** implement unknown-environment SLAM, 3-D LiDAR mapping, visual place recognition, relocalization after kidnapping, dynamic obstacles in the map, map maintenance, or real sensor degradation. No camera, LiDAR, IMU, GNSS receiver, SoC or prototype was used; **no bench**, HIL or field test exists and the simulation is **not executed** on hardware. Unknown-environment and degraded-condition SLAM remain open for P9/OA-15.
