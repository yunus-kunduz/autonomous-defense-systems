# P5 Estimation and Sensor Fusion Evidence

Generated UTC: 2026-12-19T00:12:35.041022+00:00  
Config SHA-256: `6adb760b9bcb215e26c82eaa080c2d34fdcaac3443c11e98a1b266ba7a247d85`  
Tool versions: `{"matlab": "not-installed", "matplotlib": "3.11.2", "numpy": "2.5.5", "octave": "/usr/bin/octave", "pymavlink": "not-installed", "python": "3.12.3", "ros2": "not-installed"}`  
Reference-only baseline; no certification/HIL/flight claim. Civil cargo release remains the single FCC-local ADR-0002 gate; P5 publishes navigation/health/drop-zone status only and has no release command path.

## 1. Model, filtering and consistency equations

Reference-only civil/industrial hybrid-VTOL baseline. No certification, HIL,
hardware, or flight-test claim is made.

State vector (NED position, velocity, heading, yaw rate):
`x = [pn, pe, pd, vn, ve, vd, psi, r]^T` (8 states).

Prediction (`dt = 0.02 s`):
`x_(k+1) = F(dt) x_k + G(dt) a_k`, `P_(k+1) = F P_k F^T + Q(dt)`.

`F = I_8` with `F[i, 3+i] = dt` for i=0..2 and `F[6,7] = dt`;
`G` maps NED acceleration to `[0.5 dt^2 I_3; dt I_3]`.

Per-axis acceleration process-noise block for sigma_a = 0.8 m/s^2:
`Q_axis = sigma_a^2 * [[dt^4/4, dt^3/2], [dt^3/2, dt^2]]`.
For `dt = 0.02 s` numerically:
`q_pp = 2.560e-08`, `q_pv = 2.560e-06`, `q_vv = 2.560e-04` per axis;
heading/yaw block `q_psi = 1.000e-10`, `q_r = 4.000e-06`.

Measurements:
- GNSS `z = [pn, pe, pd, vn, ve, vd]^T + v`, `R_gnss = diag(2.250, 2.250, 6.250, 0.040, 0.040, 0.040)`.
- Baro `z = -pd + v`, `R_baro = 0.250 m^2`.
- Airspeed `z = sqrt((vn - wind_n)^2 + (ve - wind_e)^2) + v`, wind = (3.0, -1.5) m/s, `R_air = 0.490 (m/s)^2`.
- Magnetometer `z = wrap(psi + declination) + v`, declination = 0.04 rad, `R_mag = 0.00090 rad^2`.

Innovation and consistency metrics:
`y = z - h(x)`, `S = H P H^T + R`, `NIS = y^T S^-1 y`,
`NEES = e^T P^-1 e / n`, `e = x_truth - x_est` (heading error wrapped to [-pi, pi)).
Innovation gate: chi-square(df, 99.9%): df=1 -> 10.8276;
df=6 -> 22.4577. PF uses a 4x wider gate to absorb
finite-sample spread; the injected spoof/bias magnitudes still exceed it by
orders of magnitude. Position uncertainty indicator:
`uncertainty_m = sqrt(trace(P_pos))`. Confidence index:
`confidence = clip(exp(-uncertainty_m / 30), 0, 1)`.
Mode thresholds: GNSS accepted age <= 1.0 s -> NOMINAL; otherwise
uncertainty <= 20 m -> DEGRADED_GNSS, else DEAD_RECKONING; invalid
non-finite/non-PD covariance -> INVALID.

## 2. Scenario matrix results (20 s, seeded)

| scenario | filter | RMSE pos (m) | RMSE vel (m/s) | RMSE hdg (deg) | NEES mean/median | NIS mean | rejected/gated | invalid | GNSS rej | final err (m) | max unc (m) | final mode | modes seen |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| nominal | EKF | 0.419 | 0.158 | 0.61 | 0.69/0.62 | 1.76 | 2/2 | 0 | 0 | 0.13 | 2.09 | NOMINAL | NOMINAL |
| nominal | UKF | 0.419 | 0.158 | 0.61 | 0.69/0.62 | 1.76 | 2/2 | 0 | 0 | 0.13 | 2.09 | NOMINAL | NOMINAL |
| nominal | PF | 0.682 | 0.164 | 0.69 | 1.19/1.12 | 1.79 | 0/0 | 0 | 0 | 0.44 | 2.20 | NOMINAL | NOMINAL |
| gnss_denied | EKF | 1.455 | 0.268 | 0.61 | 0.91/0.93 | 1.45 | 1/1 | 50 | 0 | 0.20 | 2.46 | NOMINAL | NOMINAL, DEGRADED_GNSS |
| gnss_denied | UKF | 1.454 | 0.267 | 0.61 | 0.90/0.93 | 1.45 | 1/1 | 50 | 0 | 0.20 | 2.46 | NOMINAL | NOMINAL, DEGRADED_GNSS |
| gnss_denied | PF | 1.963 | 0.282 | 0.73 | 1.44/1.35 | 1.48 | 0/0 | 50 | 0 | 0.34 | 2.67 | NOMINAL | NOMINAL, DEGRADED_GNSS |
| gnss_spoof | EKF | 0.527 | 0.168 | 0.61 | 0.75/0.70 | 1.65 | 22/22 | 0 | 20 | 0.18 | 2.09 | NOMINAL | NOMINAL, DEGRADED_GNSS |
| gnss_spoof | UKF | 0.527 | 0.167 | 0.61 | 0.75/0.70 | 1.65 | 22/22 | 0 | 20 | 0.18 | 2.09 | NOMINAL | NOMINAL, DEGRADED_GNSS |
| gnss_spoof | PF | 0.690 | 0.171 | 0.65 | 1.07/0.97 | 1.67 | 20/20 | 0 | 20 | 0.09 | 2.20 | NOMINAL | NOMINAL, DEGRADED_GNSS |
| gnss_velocity_outlier | EKF | 0.429 | 0.155 | 0.61 | 0.69/0.62 | 1.73 | 7/7 | 0 | 5 | 0.17 | 2.09 | NOMINAL | NOMINAL, DEGRADED_GNSS |
| gnss_velocity_outlier | UKF | 0.429 | 0.155 | 0.61 | 0.69/0.62 | 1.73 | 7/7 | 0 | 5 | 0.17 | 2.09 | NOMINAL | NOMINAL, DEGRADED_GNSS |
| gnss_velocity_outlier | PF | 0.653 | 0.162 | 0.76 | 1.24/1.14 | 1.77 | 5/5 | 0 | 5 | 0.13 | 2.20 | NOMINAL | NOMINAL, DEGRADED_GNSS |
| gnss_short_dropout | EKF | 0.438 | 0.159 | 0.61 | 0.69/0.63 | 1.71 | 2/2 | 10 | 0 | 0.14 | 2.09 | NOMINAL | NOMINAL, DEGRADED_GNSS |
| gnss_short_dropout | UKF | 0.438 | 0.159 | 0.61 | 0.69/0.63 | 1.71 | 2/2 | 10 | 0 | 0.14 | 2.09 | NOMINAL | NOMINAL, DEGRADED_GNSS |
| gnss_short_dropout | PF | 0.667 | 0.160 | 0.64 | 1.08/0.99 | 1.75 | 0/0 | 10 | 0 | 0.39 | 2.20 | NOMINAL | NOMINAL, DEGRADED_GNSS |
| baro_bias | EKF | 0.448 | 0.159 | 0.61 | 0.75/0.71 | 1.84 | 71/71 | 0 | 0 | 0.13 | 2.09 | NOMINAL | NOMINAL |
| baro_bias | UKF | 0.448 | 0.159 | 0.61 | 0.75/0.71 | 1.84 | 71/71 | 0 | 0 | 0.13 | 2.09 | NOMINAL | NOMINAL |
| baro_bias | PF | 0.639 | 0.160 | 0.70 | 1.22/1.12 | 1.86 | 70/70 | 0 | 0 | 0.18 | 2.20 | NOMINAL | NOMINAL |
| airspeed_bias | EKF | 0.416 | 0.157 | 0.61 | 0.68/0.61 | 1.83 | 52/52 | 0 | 0 | 0.14 | 2.09 | NOMINAL | NOMINAL |
| airspeed_bias | UKF | 0.416 | 0.157 | 0.61 | 0.68/0.61 | 1.83 | 52/52 | 0 | 0 | 0.14 | 2.09 | NOMINAL | NOMINAL |
| airspeed_bias | PF | 0.614 | 0.160 | 0.65 | 0.98/0.84 | 1.87 | 50/50 | 0 | 0 | 0.29 | 2.20 | NOMINAL | NOMINAL |
| mag_interference | EKF | 0.419 | 0.158 | 0.87 | 0.70/0.65 | 1.82 | 42/42 | 0 | 0 | 0.13 | 2.09 | NOMINAL | NOMINAL |
| mag_interference | UKF | 0.419 | 0.158 | 0.87 | 0.70/0.65 | 1.82 | 42/42 | 0 | 0 | 0.13 | 2.09 | NOMINAL | NOMINAL |
| mag_interference | PF | 0.660 | 0.161 | 1.17 | 1.34/1.16 | 1.87 | 40/40 | 0 | 0 | 0.25 | 2.20 | NOMINAL | NOMINAL |
| high_noise | EKF | 1.411 | 0.314 | 1.25 | 0.61/0.52 | 1.77 | 2/2 | 0 | 0 | 0.48 | 5.61 | NOMINAL | NOMINAL |
| high_noise | UKF | 1.410 | 0.314 | 1.25 | 0.61/0.52 | 1.77 | 2/2 | 0 | 0 | 0.49 | 5.61 | NOMINAL | NOMINAL |
| high_noise | PF | 2.953 | 0.334 | 1.29 | 3.83/3.01 | 1.83 | 0/0 | 0 | 0 | 1.00 | 5.62 | NOMINAL | NOMINAL |
| imu_accel_bias | EKF | 0.514 | 0.390 | 0.61 | 2.37/1.31 | 2.12 | 5/5 | 0 | 3 | 0.18 | 2.09 | NOMINAL | NOMINAL |
| imu_accel_bias | UKF | 0.514 | 0.390 | 0.61 | 2.37/1.31 | 2.12 | 5/5 | 0 | 3 | 0.18 | 2.09 | NOMINAL | NOMINAL |
| imu_accel_bias | PF | 2.465 | 0.543 | 1.34 | 1701.03/194.37 | 3.32 | 0/0 | 0 | 0 | 3.82 | 2.20 | NOMINAL | NOMINAL |

## 3. Seeded Monte Carlo results

| scenario | filter | seeds | pos RMSE mean +/- std (m) | vel RMSE mean +/- std (m/s) | NEES mean +/- std | NIS mean +/- std | final error mean +/- std (m) | rejection rate | modes |
|---|---|---|---|---|---|---|---|---|---|
| nominal | EKF | 8 | 0.486 +/- 0.088 | 0.171 +/- 0.013 | 0.82 +/- 0.06 | 1.70 +/- 0.08 | 0.34 +/- 0.18 | 0.001 | NOMINAL |
| nominal | UKF | 8 | 0.486 +/- 0.089 | 0.171 +/- 0.013 | 0.82 +/- 0.06 | 1.70 +/- 0.08 | 0.34 +/- 0.18 | 0.001 | NOMINAL |
| nominal | PF | 8 | 0.847 +/- 0.355 | 0.182 +/- 0.016 | 5.21 +/- 6.30 | 1.77 +/- 0.12 | 0.50 +/- 0.29 | 0.000 | NOMINAL |
| gnss_denied | EKF | 8 | 1.046 +/- 0.361 | 0.243 +/- 0.046 | 0.83 +/- 0.12 | 1.36 +/- 0.08 | 0.44 +/- 0.21 | 0.001 | NOMINAL, DEGRADED_GNSS |
| gnss_denied | UKF | 8 | 1.047 +/- 0.362 | 0.243 +/- 0.046 | 0.83 +/- 0.12 | 1.36 +/- 0.08 | 0.44 +/- 0.21 | 0.001 | NOMINAL, DEGRADED_GNSS |
| gnss_denied | PF | 8 | 1.311 +/- 0.557 | 0.254 +/- 0.043 | 3.59 +/- 2.65 | 1.41 +/- 0.08 | 0.62 +/- 0.33 | 0.000 | NOMINAL, DEGRADED_GNSS |
| gnss_spoof | EKF | 8 | 0.569 +/- 0.136 | 0.198 +/- 0.027 | 0.83 +/- 0.16 | 1.58 +/- 0.07 | 0.36 +/- 0.16 | 0.029 | NOMINAL, DEGRADED_GNSS |
| gnss_spoof | UKF | 8 | 0.569 +/- 0.136 | 0.198 +/- 0.027 | 0.83 +/- 0.16 | 1.58 +/- 0.07 | 0.36 +/- 0.16 | 0.029 | NOMINAL, DEGRADED_GNSS |
| gnss_spoof | PF | 8 | 0.866 +/- 0.280 | 0.203 +/- 0.025 | 4.51 +/- 4.92 | 1.64 +/- 0.07 | 0.48 +/- 0.19 | 0.029 | NOMINAL, DEGRADED_GNSS |

## 2.1 Fault integrity counters

| scenario | filter | invalid | gated NIS | out-of-sequence | GNSS rejected |
|---|---|---|---|---|---|
| gnss_denied | EKF | 50 | 1 | 0 | 0 |
| gnss_denied | UKF | 50 | 1 | 0 | 0 |
| gnss_denied | PF | 50 | 0 | 0 | 0 |
| gnss_spoof | EKF | 0 | 22 | 0 | 20 |
| gnss_spoof | UKF | 0 | 22 | 0 | 20 |
| gnss_spoof | PF | 0 | 20 | 0 | 20 |
| gnss_velocity_outlier | EKF | 0 | 7 | 0 | 5 |
| gnss_velocity_outlier | UKF | 0 | 7 | 0 | 5 |
| gnss_velocity_outlier | PF | 0 | 5 | 0 | 5 |
| gnss_short_dropout | EKF | 10 | 2 | 0 | 0 |
| gnss_short_dropout | UKF | 10 | 2 | 0 | 0 |
| gnss_short_dropout | PF | 10 | 0 | 0 | 0 |
| baro_bias | EKF | 0 | 71 | 0 | 0 |
| baro_bias | UKF | 0 | 71 | 0 | 0 |
| baro_bias | PF | 0 | 70 | 0 | 0 |
| airspeed_bias | EKF | 0 | 52 | 0 | 0 |
| airspeed_bias | UKF | 0 | 52 | 0 | 0 |
| airspeed_bias | PF | 0 | 50 | 0 | 0 |
| mag_interference | EKF | 0 | 42 | 0 | 0 |
| mag_interference | UKF | 0 | 42 | 0 | 0 |
| mag_interference | PF | 0 | 40 | 0 | 0 |
| high_noise | EKF | 0 | 2 | 0 | 0 |
| high_noise | UKF | 0 | 2 | 0 | 0 |
| high_noise | PF | 0 | 0 | 0 | 0 |
| imu_accel_bias | EKF | 0 | 5 | 0 | 3 |
| imu_accel_bias | UKF | 0 | 5 | 0 | 3 |
| imu_accel_bias | PF | 0 | 0 | 0 | 0 |

JSONL gate events recorded: 777 (see `p5_fault_gate_events.jsonl`).

## 4. ARINC 653 IMA project-profile schedule and timing simulation

The XML profile under `02-architecture/standards/arinc653/partition_schedule.xml`
defines a 100 ms major time frame repeating 5 times per 100 ms period for six
partitions. Window durations per major frame sum to 100 ms; per-partition
window totals are 20 ms (P_SENSOR), 20 ms (P_NAV), 15 ms (P_HEALTH), 10 ms
(P_GNC), 10 ms (P_PAYLOAD), 25 ms (P_LOG), matching their budgets. This is a
project profile and timing prototype, not an ARINC 653 RTOS configuration or
conformity claim.

| partition | criticality | budget ms | period ms | windows/MFT |
|---|---|---|---|---|
| P_SENSOR | C1 | 20.0 | 20.0 | 5 |
| P_NAV | C1 | 20.0 | 20.0 | 5 |
| P_HEALTH | C1 | 15.0 | 20.0 | 5 |
| P_GNC | C1 | 10.0 | 20.0 | 5 |
| P_PAYLOAD | C2 | 10.0 | 20.0 | 5 |
| P_LOG | C3 | 25.0 | 20.0 | 5 |

Nominal execution is assumed to be 75% of each window duration; total
execution per 100 ms frame = 0.75 x 100 = 75 ms, leaving 25% slack. Overrun
case forces P_NAV execution to 5 ms per 4 ms window: 5 windows/frame x 10
frames = 50 deadline misses; per frame P_NAV used = 5 x 5 = 25 ms > 20 ms
budget -> 10 budget violations; max overrun = 5 - 4 = 1.0 ms.

| case | major frames | dispatches | deadline misses | budget violations | max overrun ms |
|---|---|---|---|---|---|
| nominal 1000 ms | 10 | 300 | 0 | 0 | 0.0 |
| P_NAV execution 5 ms | 10 | 300 | 50 | 10 | 1.0 |

## 5. MAVLink v2 / ROS 2 status transport evidence

Generated dialect messages: `HYBRID_VTOL_NAV_STATE` (ID 42100),
`HYBRID_VTOL_HEALTH` (42101), `HYBRID_VTOL_DROPZONE` (42102),
`HYBRID_VTOL_CARGO_STATUS` (42103). All are telemetry/status only; there is no
cargo-release command message and no weapon/effector path. Corrupted CRC frame
was rejected: `True` (invalid MAVLink CRC in msgID 42100 0x3a9d should be 0xc59d).
Cargo status `monitor_only` = 1.

| MAVLink message | STX | frame bytes | decoded | roundtrip |
|---|---|---|---|---|
| HYBRID_VTOL_NAV_STATE | 0xfd | 66 | HYBRID_VTOL_NAV_STATE | True |
| HYBRID_VTOL_HEALTH | 0xfd | 35 | HYBRID_VTOL_HEALTH | True |
| HYBRID_VTOL_DROPZONE | 0xfd | 39 | HYBRID_VTOL_DROPZONE | True |
| HYBRID_VTOL_CARGO_STATUS | 0xfd | 40 | HYBRID_VTOL_CARGO_STATUS | True |

| ROS 2 msg | fields | example JSON line |
|---|---|---|
| NavState.msg | 15 | {"accepted_updates":698,"confidence_index":0.9879190722363423,"flags":7,"mode":0,"pd_m":-43.590299237288214,"pe_m":43.71529211819102,"pn_m":286.2680651850186,"position_uncertainty_m":0.3646348584328307,"psi_rad":0.16035341675647174,"rejected_updates":2,"timestamp_us":123456,"vd_mps":0.4020219025963151,"ve_mps":-0.03645863183903586,"vn_mps":12.611512016166486,"yaw_rate_rps":-0.003265280783808276} |
| HealthStatus.msg | 9 | {"degraded_mode_count":0,"dropzone_confidence":0.95,"dropzone_friendly":1,"dropzone_reason_count":0,"health_ok_for_release":1,"overall":0,"payload_inhibit_bitmask":128,"sensor_fault_bitmask":3,"timestamp_us":123456} |
| DropZoneStatus.msg | 8 | {"confidence":0.95,"friendly":1,"marker_quality":0.93,"occupancy_quality":0.9,"operator_confirmed":1,"reason_bits":0,"rtk_status":2,"timestamp_us":123456} |
| CargoStatus.msg | 9 | {"cargo_cg_offset_m":0.05,"cargo_mass_kg":12.5,"health":0,"inhibit_bitmask":128,"lock_state":0,"monitor_only":1,"payload_quality":0.92,"safe_arm_state":0,"timestamp_us":123456} |

ROS 2 topics: `nav_state=/hybrid_vtol/nav_state, health=/hybrid_vtol/health, dropzone_status=/hybrid_vtol/dropzone_status, cargo_status=/hybrid_vtol/cargo_status`.
P4 friendly-zone status forwarded read-only: `{"confidence": 0.95, "friendly": true, "marker_quality": 0.93, "occupancy_quality": 0.9, "reasons": []}`.
The ROS 2 bridge skeleton is not built or executed locally because `ros2`/`rclpy`
is not installed; schema/JSON tests validate message field alignment only.

## 6. Limitations, risks and non-claims

- Native MATLAB/Simulink is not installed/licensed locally; GNU Octave 8.4.0
  executes the MATLAB-compatible `.m` cross-check scripts. Results are captured
  in `p5_octave_results.md`; the user can rerun `.m` scripts in MATLAB.
- ROS 2 and colcon are not installed; `.msg`/bridge files are schema-tested only.
- The ARINC 653 profile is a Python timing model, not a certified RTOS/IMA build.
- DO-178C mapping is engineering evidence alignment, not a certification claim;
  structural coverage/MC/DC and target embedded execution remain planned (P8/P9).
- EKF and UKF agree closely on this near-linear model (nominal RMSE ~0.42 m,
  mean NEES ~0.70). PF uses an optimal Gaussian proposal for linear GNSS/baro
  updates and 600 particles; its finite-sample NEES is higher and it is
  sensitive to unmodelled IMU acceleration bias (documented as risk RISK-020).
- Fault gating rejects injected spoof/velocity outlier/baro/airspeed/mag faults
  while maintaining nominal tracking in EKF/UKF; injected IMU accelerometer bias
  is unobservable without additional input monitoring and increases NEES.
- No HIL, hardware, flight-test, release, or certification claim is made. Civil
  cargo release remains exclusively the P3/ADR-0002 fail-closed gate with P4
  inhibit/health status inputs; P5 has no release command output.

## 7. Evidence files

- `p5_summary.json` (config hash, seeds, matrix, MC, IMA, transport)
- `p5_scenario_matrix.csv`
- `p5_fault_gate_events.jsonl`
- `p5_monte_carlo.csv` / `p5_monte_carlo.json`
- `p5_nominal_error_uncertainty.png`
- `p5_gnss_denied_degradation.png`
- `p5_fault_gating.png`
- `p5_nees_nis_consistency.png`
- `p5_monte_carlo_consistency.png`
- `p5_ima_schedule.png`
- `p5_octave_results.md` (MATLAB-compatible `.m` cross-check via Octave)
- `p5_octave_results.json`
