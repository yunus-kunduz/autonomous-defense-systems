# Estimation and Sensor Fusion (P5)

- **Status:** Complete reference baseline (2026-12-17); native MATLAB/Simulink, ROS 2, and certified ARINC 653/DO-178C toolchains were not executed locally and are recorded as limitations.
- **Distribution:** `hybrid-vtol-p5 0.1.0`, import package `estimation_fusion`.
- **Safety boundary:** P5 consumes P4 `HealthReport`/`DropZoneCueResult`/`PayloadStatus` status read-only. It publishes navigation/health/drop-zone/cargo-monitor status only; it has **no cargo-release command output and no weapon/effector/targeting path**. Civil cargo release remains the single FCC-local fail-closed ADR-0002 gate in P3 `hybrid_vtol.release`.

## Implemented package

| Module | Content |
| :--- | :--- |
| `models.py` | 8-state NED model `x = [pn, pe, pd, vn, ve, vd, psi, r]^T`; `F(dt)`, `G(dt)`, `Q(dt)`, Joseph-form helpers, GNSS/baro/airspeed-with-wind/magnetometer measurement models and Jacobians, Chi-square 99.9% innovation gates (`df=1`: 10.827566, `df=6`: 22.457745), angle wrapping, covariance PD/uncertainty helpers. |
| `filters.py` | `NavigationEKF` (Joseph covariance update), `NavigationUKF` (`alpha=0.5, beta=2, kappa=0`), `ParticleFilter` (600 default particles, optimal Gaussian proposal for linear GNSS/baro updates including initial update, bootstrap weighting for nonlinear airspeed/mag, systematic resampling at ESS < N/2, roughening 0.2, deferred process noise, 4x gate scaling for finite-sample robustness). |
| `scenario.py` | Deterministic seeded truth/noise/fault generation; 10-scenario catalogue (`nominal`, `gnss_denied`, `gnss_spoof`, `gnss_velocity_outlier`, `gnss_short_dropout`, `baro_bias`, `airspeed_bias`, `mag_interference`, `high_noise`, `imu_accel_bias`); P4 health/drop-zone validity consumption; `run_scenario` and seeded `run_monte_carlo`. |
| `ima.py` | ARINC 653 project-profile XML loader/validator and Python timing simulator (6 partitions, 100 ms major frame, 30 windows, deadline/budget monitoring). |
| `transport.py` | Real MAVLink v2 framing via generated `hybrid_vtol` dialect (STX `0xFD`, CRC-16/MCRF4XX + CRC_EXTRA) for four status messages, P4 adapters, inhibit bitmask, and ROS 2 JSON message builders aligned to `.msg` field order. |
| `mavlink_dialect.py` | Generated from [hybrid_vtol.xml](../../02-architecture/standards/mavlink/hybrid_vtol.xml) by `scripts/generate_mavlink_dialect.py` (reproducible with `pymavlink` 2.4.50). |
| `__init__.py` | Public exports; no cargo-release command function/message. |

Mode logic: GNSS accepted age `<= 1.0 s` -> `NOMINAL`; otherwise position uncertainty `sqrt(trace(P_pos)) <= 20 m` -> `DEGRADED_GNSS`; else `DEAD_RECKONING`; non-finite/non-PD state/covariance -> `INVALID`. Confidence index `clip(exp(-sqrt(trace(P_pos))/30), 0, 1)`.

## Scenario and Monte Carlo results

Evidence report: [12-results-and-evidence/p5/p5_results.md](../../12-results-and-evidence/p5/p5_results.md) (config SHA-256, tool versions, equations, full tables). Selected 20 s deterministic results:

| Scenario | EKF RMSE pos (m) / NEES | UKF RMSE / NEES | PF RMSE / NEES | Key integrity observation |
| :--- | :--- | :--- | :--- | :--- |
| `nominal` | 0.419 / 0.695 | 0.419 / 0.695 | 0.682 / 1.194 | All modes `NOMINAL`; EKF/UKF consistent (`NEES ~ 0.70`) |
| `gnss_denied` (5–15 s invalid) | 1.455 / 0.906 | 1.454 / 0.905 | 1.963 / 1.443 | 50 invalid GNSS updates; modes `NOMINAL -> DEGRADED_GNSS -> NOMINAL`; final error 0.20 m (EKF) |
| `gnss_spoof` | 0.527 / 0.748 | 0.527 / 0.748 | 0.690 / 1.069 | 22 EKF/UKF and 20 PF GNSS updates gated; final error ~0.18 m (EKF) |
| `gnss_velocity_outlier` | 0.429 / 0.686 | 0.429 / 0.686 | 0.653 / 1.242 | 7 EKF/UKF and 5 PF GNSS updates gated |
| `baro_bias` | see evidence | see evidence | see evidence | Baro bias rejected by innovation gate |
| `airspeed_bias` | see evidence | see evidence | see evidence | Airspeed bias rejected by innovation gate |
| `mag_interference` | see evidence | see evidence | see evidence | Magnetometer interference rejected by innovation gate |
| `imu_accel_bias` | 0.514 / 2.368 | see evidence | 2.47 / ~1701 | Unmodelled accelerometer bias increases NEES; PF sensitivity documented as RISK-020 |

Seeded Monte Carlo (8 seeds `20261217 + i*7919`, scenarios `nominal`, `gnss_denied`, `gnss_spoof` x EKF/UKF/PF) results are in `p5_monte_carlo.csv/json` and plotted in `p5_monte_carlo_consistency.png`. EKF/UKF mean NEES is ~0.7–0.9 with bounded RMSE; PF shows finite-sample NEES inflation (mean ~3.6–5.2 under nominal/denied/spoof) and is explicitly retained as a limitation rather than hidden.

## Standards and tool artefacts

- FACE UoP register: [face_component_register.json](../../02-architecture/standards/face/face_component_register.json); architecture mapping: [face_ima_design.md](../../02-architecture/face-ima-design/face_ima_design.md).
- ARINC 653 project profile: [partition_schedule.xml](../../02-architecture/standards/arinc653/partition_schedule.xml); P5 timing simulation nominal 10 frames/300 dispatches/0 misses/0 budget violations, and `P_NAV` 5 ms overrun yields 50 deadline misses/10 budget violations/max overrun 1.0 ms.
- DO-178C evidence mapping: [verification_evidence_matrix.csv](../../02-architecture/standards/do178c/verification_evidence_matrix.csv).
- MAVLink v2 dialect: [hybrid_vtol.xml](../../02-architecture/standards/mavlink/hybrid_vtol.xml); frames `HYBRID_VTOL_NAV_STATE` (42100), `HYBRID_VTOL_HEALTH` (42101), `HYBRID_VTOL_DROPZONE` (42102), `HYBRID_VTOL_CARGO_STATUS` (42103); corrupt CRC rejected in tests.
- ROS 2 definitions/bridge skeleton: [hybrid_vtol_msgs](../../02-architecture/standards/ros2/hybrid_vtol_msgs), [hybrid_vtol_bridge](../../02-architecture/standards/ros2/hybrid_vtol_bridge); `ros2`/`rclpy` are not installed locally, so only schema/JSON tests ran.
- MATLAB-compatible numeric cross-check: [run_p5_octave.m](matlab/run_p5_octave.m), executed with GNU Octave 8.4.0; results in [p5_octave_results.md](../../12-results-and-evidence/p5/p5_octave_results.md) and `p5_octave_results.json`, compared against Python in `tests/test_matlab_crosscheck.py`.

## Verification and reproduction

From `stage-2/01-autonomous-aircraft/`:

```bash
.venv/bin/python -m pytest 05-estimation-and-sensor-fusion/tests -q
.venv/bin/ruff check 05-estimation-and-sensor-fusion
.venv/bin/mypy --strict 05-estimation-and-sensor-fusion/src 05-estimation-and-sensor-fusion/tests 05-estimation-and-sensor-fusion/scripts
.venv/bin/python 05-estimation-and-sensor-fusion/scripts/run_p5_analysis.py
octave --no-gui --quiet 05-estimation-and-sensor-fusion/matlab/run_p5_octave.m > 12-results-and-evidence/p5/p5_octave_results.md
.venv/bin/python 05-estimation-and-sensor-fusion/scripts/generate_mavlink_dialect.py
```

P5 local verification: **36 pytest tests passed** (22.6 s), Ruff check/format clean, strict mypy clean. Evidence files are listed in [p5_results.md](../../12-results-and-evidence/p5/p5_results.md) and [12-results-and-evidence/README.md](../../12-results-and-evidence/README.md).

## Limitations and non-claims

- Native MATLAB/Simulink is not installed/licensed in this environment; GNU Octave 8.4.0 executes the MATLAB-compatible `.m` script. The user can rerun it in MATLAB; no native MATLAB/Simulink execution is claimed.
- ROS 2/colcon/rclpy are not installed; message definitions and the read-only bridge skeleton are schema/JSON-tested only.
- FACE/ARINC 653/DO-178C artefacts are project profiles/engineering mappings, not conformity, RTOS, or certification claims; structural coverage (MC/DC), target embedded execution, HIL, and Iron Bird verification remain P8/P9.
- 8-state model omits wind/attitude/IMU bias states; P5 uses configured wind for airspeed. Unmodelled IMU accelerometer bias affects PF notably (RISK-020).
- Particle filter uses finite samples and 4x scaled gate; its NEES is not fully consistent in this baseline. EKF/UKF are the primary consistency baseline.
- P5 consumes P4 health/drop-zone status only; no cargo-release command path or weapon/effector path exists.
- No hardware, HIL, Iron Bird, flight-test, release authorization, or certification claim is made.
