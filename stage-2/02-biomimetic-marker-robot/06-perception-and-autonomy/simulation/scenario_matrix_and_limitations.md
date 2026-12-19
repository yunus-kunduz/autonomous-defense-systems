# P6 Scenario Matrix, Provenance and Limitations

- **Baseline:** P6 (2026-12-18), revision P6-RevA
- **Status:** Host-simulation reference only — deterministic stdlib Python scenarios, not a physics engine or field campaign
- **Related:** [P6 README](../README.md), [Sensor models](../perception/sensor_suite_and_models.md), [SLAM report](../localization/slam_and_localization_report.md), [Obstacle safety](../autonomy/obstacle_and_person_safety.md), [Terrain gait](../autonomy/terrain_adaptive_gait.md), [Site verification](../autonomy/placement_site_verification.md), [`p6_scenario_matrix.csv`](../data/p6_scenario_matrix.csv)

## 1. Determinism and provenance

The generator [`analysis/run_p6_analysis.py`](../analysis/run_p6_analysis.py) is Python 3.10–3.12 standard-library only (no numpy/scipy/matplotlib/ROS 2/Gazebo) and deterministic: every stochastic scenario uses a fixed seed from [`perception_parameters.json`](../data/perception_parameters.json). The results JSON records `inputs.parameters_sha256` and `inputs.analysis_script_sha256`; the validator rejects stale hashes, recomputes every scenario from the parameters and checks CSVs, plots, site cases and traceability.

Seeds: S1 601, S2 602, S3 603; O1 611, O2 612, O3 613, O4 614; G1 621, G2 622, G3 623, G4 624, G5 625, G6 626, G7 627. The site-verification matrix has no random seed (seed 0).

## 2. Scenario matrix (15 rows)

| Domain | Scenario | Threshold | Result | Status |
| :--- | :--- | :--- | :--- | :--- |
| Localization | `S1_gnss_denied_mapped_loop` | ≤2 % drift / ≤0.10 m closure | 0.022 % / 0.0133 m | PASS |
| Localization | `S2_gnss_spoofing_rejected` | 0 spoof fixes accepted; pose unaffected | 0 accepted / 132 rejected; innovation 5.5466 m > 0.5 m | PASS |
| Localization | `S3_sensor_dropout_failsafe` | Failsafe and placement inhibit | Detected 3.5 s after dropout; `SAFE_STOP`; placement inhibited | PASS |
| Obstacle | `O1_static_obstacle_avoid` | ≥0.20 m clearance | 0.350 m at detection range 2.958 m | PASS |
| Obstacle | `O2_person_crossing_stop` | ≥0.20 m clearance; stop | 0.567 m; stop complete 15.95 s | PASS |
| Obstacle | `O3_sudden_person_estop` | Emergency stop ≤0.15 m | 0.140 m → 40 ms; clearance 0.132 m optimistic / 0.092 m braking-aware | PASS |
| Obstacle | `O4_perception_loss_safe_stop` | Safe stop and placement inhibited | Safe stop 1.707 s; placement inhibited | PASS |
| Gait | `G1_flat_nominal` | ≥30 mm; ≥0.3 m/s | 36.699 mm; 0.333 m/s | PASS |
| Gait | `G2_slope_10deg` | ≥30 mm | 37.473 mm at 70 mm stride | PASS |
| Gait | `G3_slope_20deg_adapted` | ≥30 mm; full stride prohibited | 37.463 mm at 40 mm; full stride 11.482 mm prohibited; 0.133 m/s | PASS |
| Gait | `G4_mixed_slope` | ≥30 mm; adapt within one cycle | Min 36.699 mm | PASS |
| Gait | `G5_foot_slip_recovery` | ≤2.0 s | Detect 0.1 s + recovery 0.9 s; margin 45.359 mm | PASS |
| Gait | `G6_stuck_leg_safe_stop` | ≤2.0 s; payload locked | 0.80 s; 5 stance legs; margin 80.000 mm | PASS |
| Gait | `G7_step_posture_kinematic` | Static posture only | 100 mm step / 150 mm raise / 0.79139 P3 reach; dynamic step NOT_EXECUTED | PASS (kinematic only) |
| Site verification | `site_verification_matrix` | 3 accept / 12 reject fail-closed | 3/3 accepted; 12/12 rejected | PASS |

Machine-readable rows are in [`p6_scenario_matrix.csv`](../data/p6_scenario_matrix.csv). The full JSON includes sensor models, all scenario details, event logs, site cases, scenario matrix and traceability.

## 3. Generated outputs

| Output | Path | Notes |
| :--- | :--- | :--- |
| Analysis results | `data/p6_analysis_results.json` | Complete deterministic JSON with input hashes |
| Sensor model budget | `data/sensor_model_budget.csv` | 8 rows, all `HOST_REFERENCE_ONLY` |
| Obstacle events | `data/obstacle_events.csv` | Detection, closest approach, stop and failsafe events |
| Gait events | `data/gait_adaptation_events.csv` | 16 event rows across 7 scenarios |
| Site cases | `data/site_verification_cases.csv` | 15 cases with actual/expected decisions and reason codes |
| Scenario matrix | `data/p6_scenario_matrix.csv` | 15 rows with seed and evidence path |
| Traceability | `data/p6_traceability.csv` | 14 rows mapped to P1 requirements |
| Localization plot | `plots/localization_loop.svg` | Ground truth vs open-loop vs SLAM loop with landmarks |
| Drift plot | `plots/drift_and_closure.svg` | Drift and closure threshold bars |
| Gait plot | `plots/gait_static_margin.svg` | Static margin vs stride for 0°/10°/20° slopes |

## 4. Limitations

- **No physics engine / no ROS 2 / no Gazebo**: the generator uses closed-form geometry, deterministic random noise, a 2-D pose graph and kinematic static-margin calculations. It does not simulate rigid-body dynamics, contact/friction, actuator saturation, body attitude dynamics, or full 3-D sensor physics.
- **No real sensor data**: all noise, outlier and slip models are synthetic parameters, not measured sensor characteristics.
- **Mapped 2-D world only**: SLAM uses 12 surveyed landmarks in a 20 m × 20 m world; unknown-environment mapping, 3-D LiDAR and visual place recognition are not modelled.
- **Single-seed scenarios**: each scenario uses one pinned seed (no Monte Carlo distribution); sensitivity to seeds is a P9 campaign item.
- **Kinematic step screen only**: dynamic 100 mm step traversal is `NOT_EXECUTED`.
- **Site verification is policy-level**: visual/operator confirmation and terrain slope/clearance are scalar inputs, not perception outputs.
- **No external evidence**: no bench, HIL, environmental chamber, EMC, drop, endurance or field test was executed; the host results are simulation reference only and **not executed** on hardware.

## 5. Reproduce

```bash
cd stage-2/02-biomimetic-marker-robot
python3 06-perception-and-autonomy/analysis/run_p6_analysis.py
python3 11-configuration-and-toolchain/scripts/validate_perception.py
python3 -m pytest 11-configuration-and-toolchain/tests -q
```

Regenerating after any parameter or generator edit must leave the committed `data/` and `plots/` unchanged (`git diff --exit-code`); the validator checks the input hashes. All numbers in this baseline are reproducible host simulation values only.
