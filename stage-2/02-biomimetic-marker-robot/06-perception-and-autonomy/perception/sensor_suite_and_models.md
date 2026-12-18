# Sensor Suite and Perception Models (P6)

- **Baseline:** P6 (2026-12-18), revision P6-RevA
- **Status:** Host-simulation reference only — parameter-level models and a deterministic budget, not a sensor selection or measurement campaign
- **Related:** [P6 README](../README.md), [SLAM report](../localization/slam_and_localization_report.md), [Obstacle and person safety](../autonomy/obstacle_and_person_safety.md), [`sensor_model_budget.csv`](../data/sensor_model_budget.csv)

## 1. Sensor suite

The reference suite follows the P2/P5 interface baseline and models eight channels. Every channel has a rate, timeout, maximum latency, interface, noise/fault model and fail action. The model is intentionally simple: white Gaussian noise, fixed bias or slip pulses, and timeout validity flags, with no temperature drift, vibration coupling, EMC interference, occlusion geometry or photon/range physics.

| Sensor | Interface ID | Rate | Max latency | Timeout | Host-reference model | Fail action |
| :--- | :--- | ---: | ---: | ---: | :--- | :--- |
| IMU | `IMU_DATA` | 200 Hz | 5 ms | 100 ms | 0.0015 rad/s yaw-rate noise, 0.0006 rad/s bias; ±16 g / ±2000 °/s range | Stop motion if invalid >100 ms; estimator degrades |
| Leg odometry | `LEG_ODOMETRY` | 200 Hz | 5 ms | 20 ms | 0.012 m/s speed noise, 0.8 % scale bias, 0.08 m/s slip pulse | Treat stance contact invalid; safe lower/stop |
| Camera VIO | `CAMERA_FRAME` | 20 Hz | 60 ms | 150 ms | 0.004 m position noise, 0.0008 rad yaw noise, 0.4 % scale bias | Drop VIO factor; confidence decays; stop on loss |
| LiDAR | `LIDAR_TOF_SCAN` | 10 Hz | 80 ms | 250 ms | 0.1–10 m map returns; 0.1–3.0 m obstacle window; 0.02 m range noise, 0.2° bearing noise, 3 % outliers at +1.5 m | Obstacle perception invalid → stop motion in motion states |
| ToF | `PROX_SAFETY` | 25 Hz | 30 ms | 100 ms | 0.1–3.0 m, 25° FoV, 0.01 m range noise | Treat zone occupied; emergency stop within 0.15 m |
| GNSS/RTK | `GNSS_DATA` | 1 Hz | 200 ms | 2000 ms | Disabled in reference scenarios; optional fix 1.5 m position noise, 0.5 m spoof innovation gate | GNSS loss → VIO/SLAM only; invalid or spoofed fix not fused |
| Foot force | `FOOT_FORCE` | 200 Hz | 5 ms | 20 ms | 0–50 N, 0.15 N noise, 60 % force drop on slip | No swing without valid contact; safe lower on loss |
| Joint encoder | `JOINT_STATE` | 200 Hz | 5 ms | 10 ms | 0.05° position noise, 0.2°/s velocity noise | Missing node → gait fault / safe stop |

The authoritative numerical parameters are in [`perception_parameters.json`](../data/perception_parameters.json); the generated budget table is [`sensor_model_budget.csv`](../data/sensor_model_budget.csv). Each row is marked `HOST_REFERENCE_ONLY`.

## 2. Interface and authority boundary

Sensor ownership follows the P5 dual-processor partition. IMU, foot-force, joint-encoder, ToF and optional GNSS data are consumed by the MCU-side estimator path; camera VIO and LiDAR returns are consumed by the application-SoC perception service. The SoC publishes only an advisory frame (velocity limit, site confidence, clearance, site ID, flags, sequence, timestamp) at 50 Hz over the P5 `ADVISORY` IPC contract. The MCU owns the six legs, motors and the single placement gate; no sensor or perception module can write a motor or cell-driver output. The reserved `SITE_STATUS` and `ACK` frames remain unimplemented in P5 and are carried as an integration action (OA-14).

## 3. Timing and load budget

The P6 reference uses the P5 IPC rates: ADVISORY and TELEMETRY at 50 Hz, 100 ms frame timeout and 300 ms heartbeat window. Sensor rates are bounded by the P5 task plan (safety/gait/motor/watchdog at 200 Hz; supervisor/gate at 50 Hz; link at 20 Hz; env/BMS at 10 Hz). The sensor-model table records per-channel latency and timeout but does **not** measure target WCET, SPI/Ethernet/MIPI transfer jitter or CPU/NPU utilization; those remain target/HIL work (OA-12, OA-14).

## 4. Fusion model used in P6

The fused dead-reckoning baseline combines 50 % leg odometry with 50 % VIO position delta and 50 % IMU yaw rate with 50 % VIO yaw delta at 10 Hz. Landmark observations use the LiDAR model with 8 cm-class range noise (0.02 m specified) and 3 % outliers rejected by a Huber-like weight in the pose-graph factor. The model captures scale bias, slip pulses and stale-sensor decay, which are sufficient to compare the P6 thresholds; it does **not** model camera exposure, texture, lighting, rain/dust scattering, multipath, wheel/leg contact mechanics or EMC coupling.

## 5. Validation and limitations

The P6 generator recomputes the budget table, checks rates, timeouts and latencies against the parameter file and scans all identifiers for prohibited scope terms. No sensor part was selected or purchased; no datasheet, bench injection, replay or field measurement exists. In short: these are host-reference noise models, **not a sensor**, **not executed** on hardware, and **no bench** or field data exists. Supplier selection and real-sensor characterization are tracked in OA-15/OA-16.
