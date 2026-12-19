# Perception, SLAM and Terrain-Adaptive Autonomy (P6)

- **Baseline:** P6 (2026-12-18), revision P6-RevA
- **Status:** Complete at host-simulation reference level — deterministic stdlib Python reference scenarios model the sensor suite, GNSS-denied pose-graph SLAM with loop closure, obstacle/person safety stops, terrain-adaptive gait and fail-closed placement-site verification. All 15 scenarios pass their thresholds; no bench, HIL, physics-engine, environmental, EMC or field evidence exists.
- **Related:** [Sensor suite and models](perception/sensor_suite_and_models.md), [SLAM and localization report](localization/slam_and_localization_report.md), [Obstacle and person safety](autonomy/obstacle_and_person_safety.md), [Terrain-adaptive gait](autonomy/terrain_adaptive_gait.md), [Placement-site verification](autonomy/placement_site_verification.md), [Scenario matrix and limitations](simulation/scenario_matrix_and_limitations.md), [P6 exit checklist](verification/p6_exit_checklist.md), [P6 verification summary](../../12-results-and-evidence/p6/p6_verification_summary.md), [P6 traceability](data/p6_traceability.csv)

## 1. Summary

P6 defines and runs the host-simulation reference baseline for the application-SoC perception and autonomy chain of Project 02. The chain consumes IMU, leg odometry, camera VIO, 360-degree LiDAR returns, close-range ToF, foot-force, joint-encoder and optional GNSS/RTK data; produces a fused pose estimate, pose graph, obstacle clearance advisory, adaptive gait command and site confidence; and forwards only advisory data to the P5 MCU through the existing `ADVISORY` IPC frame. The MCU remains the sole owner of actuators and the single placement gate (`payload_gate.c`). P6 adds **no second release path, no direct payload command from the SoC/planner, and no new release authority**.

The P6 package contains a source-of-truth [perception parameter file](data/perception_parameters.json) (schema 1.0, P6-RevA), a deterministic stdlib-only [analysis generator](analysis/run_p6_analysis.py), machine-readable results and CSVs under `data/`, three generated SVG plots under `plots/`, five engineering reports, an exit checklist, a validator and 18 new tests.

Key computed results: in the mapped 20 m × 20 m GNSS-denied loop (rounded-rectangle path length **60.566 m**, 62 keyframes, 306 landmark observations with 8 outliers), the pose-graph SLAM estimates the full loop with **0.022 % relative drift** and **0.0133 m loop-closure error**, below the 2 % and 0.10 m thresholds; the open-loop leg+IMU dead-reckoning comparison drifts 1.308 %. A 5.0 m / 0.5 m spoofed GNSS offset is rejected on all 132 post-spoof fixes (maximum innovation 5.5466 m against a 0.5 m gate), and a 60 s sensor dropout is detected as a localization loss 3.5 s later (0.5 s hold + 0.15/s confidence decay to 0.5), forcing `SAFE_STOP` and inhibiting placement. Static-obstacle avoidance holds **0.35 m** minimum clearance, a crossing person stops the robot with **0.567 m** minimum clearance, a sudden 0.14 m person commands an emergency stop in 40 ms with 0.132 m optimistic / **0.092 m braking-aware** clearance, and perception loss forces a safe stop with placement inhibited. On the gait side, the flat tripod margin is **36.699 mm** at 100 mm stride and 0.3333 m/s; the 10° slope adapts to 70 mm stride (37.473 mm, 0.2333 m/s); the 20° slope prohibits the full 100 mm stride (11.482 mm) and adapts to 40 mm stride (**37.463 mm**, 0.1333 m/s); slip recovery completes in 1.0 s including detection and a 0.9 s recovery step; a stuck leg reaches a 5-leg safe stop with payload locked in 0.8 s. Site verification accepts **3/3** positive cases and rejects **12/12** negative cases fail-closed, producing a site confidence for the P5 advisory frame but **no direct release authority**.

## 2. Scope boundary

This phase preserves the civil/industrial scope fixed in [ADR-0001](../../00-program-management/decisions/ADR-0001-product-scope-and-safety-boundary.md) and the visible, recoverable marker payload with a single fail-closed placement gate in [ADR-0002](../../00-program-management/decisions/ADR-0002-visible-recoverable-marker-payload.md). No mine, explosive, incendiary, pyrotechnic actuator, hidden or injury-causing debris, weapon, effector, targeting/engagement function, covert placement, destructive anti-tamper, test bypass or second release path is introduced. The SoC perception/autonomy service has **no electrical or software path** to the latch rail or cell drivers: it publishes advisory pose, velocity limit, site confidence, clearance and flags; the MCU may only accept or clamp that advice and remains responsible for all motion, interlock and release decisions.

## 3. Deliverables

| Deliverable | Path | Result |
| :--- | :--- | :--- |
| Sensor suite and model budget | [`perception/sensor_suite_and_models.md`](perception/sensor_suite_and_models.md), [`data/sensor_model_budget.csv`](data/sensor_model_budget.csv) | 8 sensor channels with rate, latency, timeout, noise/fault model and fail action |
| Localization and SLAM report | [`localization/slam_and_localization_report.md`](localization/slam_and_localization_report.md) | GNSS-denied fused localization, landmark pose-graph SLAM, loop closure, spoof rejection and dropout failsafe |
| Obstacle and person safety | [`autonomy/obstacle_and_person_safety.md`](autonomy/obstacle_and_person_safety.md), [`data/obstacle_events.csv`](data/obstacle_events.csv) | 4 scenarios covering static avoidance, person crossing stop, sudden-person emergency stop and perception-loss safe stop |
| Terrain-adaptive gait | [`autonomy/terrain_adaptive_gait.md`](autonomy/terrain_adaptive_gait.md), [`data/gait_adaptation_events.csv`](data/gait_adaptation_events.csv) | 7 slope/mixed/slip/stuck/step scenarios with P3-consistent static-margin model |
| Placement-site verification | [`autonomy/placement_site_verification.md`](autonomy/placement_site_verification.md), [`data/site_verification_cases.csv`](data/site_verification_cases.csv) | 15 positive/negative cases; all negative cases rejected fail-closed; advisory only to P5 |
| Scenario matrix and limitations | [`simulation/scenario_matrix_and_limitations.md`](simulation/scenario_matrix_and_limitations.md), [`data/p6_scenario_matrix.csv`](data/p6_scenario_matrix.csv) | 15 seeded scenarios with thresholds, results and evidence paths |
| P6 analysis reference model | [`analysis/run_p6_analysis.py`](analysis/run_p6_analysis.py) | Stdlib-only deterministic generator with parameter/script SHA-256 provenance |
| P6 analysis results and data | [`data/p6_analysis_results.json`](data/p6_analysis_results.json), `data/*.csv` | Machine-readable results, sensor budget, event logs, site cases, scenario matrix and traceability |
| P6 plots | [`plots/localization_loop.svg`](plots/localization_loop.svg), [`plots/drift_and_closure.svg`](plots/drift_and_closure.svg), [`plots/gait_static_margin.svg`](plots/gait_static_margin.svg) | Deterministic SVG plots marked host simulation/reference |
| P6 traceability | [`data/p6_traceability.csv`](data/p6_traceability.csv) | 14 artefact-to-requirement links mapped to P1 SYS/SWR/SAF IDs |
| P6 exit checklist | [`verification/p6_exit_checklist.md`](verification/p6_exit_checklist.md) | Exit-criteria, deliverable, safety-boundary and open-action checks |
| P6 evidence summary | [`../../12-results-and-evidence/p6/p6_verification_summary.md`](../../12-results-and-evidence/p6/p6_verification_summary.md) | Commands, numeric results, 18-test inventory, limitations and not-executed list |

## 4. Key results

| Check | Result | Evidence |
| :--- | :--- | :--- |
| Sensor model coverage | 8 channels: IMU 200 Hz, leg odometry 200 Hz, VIO 20 Hz, LiDAR 10 Hz, ToF 25 Hz, GNSS 1 Hz (disabled), foot force 200 Hz, joint encoder 200 Hz; all models labelled `HOST_REFERENCE_ONLY` | `sensor_model_budget.csv` |
| GNSS-denied SLAM | 60.566 m mapped loop; 62 keyframes; 306 landmark observations (8 outliers); **0.022 % drift** (≤2 %), **0.0133 m loop closure error** (≤0.10 m); open-loop leg+IMU drift 1.308 % | `p6_analysis_results.json` |
| GNSS spoof rejection | 132/132 post-spoof fixes rejected; 0 accepted; maximum innovation 5.5466 m vs 0.5 m gate; pose unaffected; SLAM drift 0.005 % | `p6_analysis_results.json` |
| Localization loss failsafe | 60 s dropout; 0.5 s hold; 0.15/s confidence decay; loss detected at 63.5 s (3.5 s delay); `SAFE_STOP`; placement inhibited | `p6_analysis_results.json` |
| Obstacle/person safety | Static avoid min clearance **0.35 m**; crossing person stop min clearance **0.567 m**; sudden 0.14 m person emergency stop in 40 ms (clearance 0.132 m optimistic / 0.092 m braking-aware); perception loss safe stop at 1.707 s with placement inhibited | `obstacle_events.csv` |
| Terrain-adaptive gait | Flat 100 mm stride → **36.699 mm** margin at 0.3333 m/s; 10° → 70 mm / 37.473 mm; 20° → 40 mm / **37.463 mm** at 0.1333 m/s, full stride 11.482 mm prohibited; mixed-slope min 36.699 mm; slip recovery 1.0 s total; stuck-leg safe stop 0.8 s with 5 stance legs and payload locked | `gait_adaptation_events.csv` |
| Step posture screen | 100 mm step, 150 mm body raise, 10 mm swing clearance margin, P3 reach utilisation 0.79139; **dynamic step traversal NOT_EXECUTED** | `gait_adaptation_events.csv` |
| Placement-site verification | 15 cases (3 positive, 12 negative); **3/3 accepted, 12/12 rejected fail-closed**; 0.15 m position, 15° slope, 0.20 m clearance, 500 ms pose age, 0.70 localization, 0.80 visual, 0.75 site confidence; advisory only | `site_verification_cases.csv` |
| Traceability and scenario matrix | 15 scenario rows; 14 traceability rows; all seeded scenarios pass; 3 SVG plots generated | `p6_scenario_matrix.csv`, `p6_traceability.csv`, `plots/` |

## 5. Open actions carried forward

| ID | Action | Owner | Due | Risk |
| :--- | :--- | :--- | :--- | :--- |
| OA-01 | Approve or reject ECR-0001 (60 °C cell discharge cutoff, warning 55 °C, derate 50 °C, high mode prohibited >50 °C ambient); thermal chamber test at −20/+55 °C; touch guards | Systems + Safety + Power | CDR / P9 | RISK-025, RISK-031 |
| OA-02 | Confirm supplier cell/BMS mass, actuator mass/power, avionics power/capacity and sensor mass/power; no supplier data selected | Power + Systems | CDR | RISK-003, RISK-007, RISK-026 |
| OA-04 | Execute external bench, UN 38.3/IEC 62133, thermal chamber, EMC, HIL, endurance and field verification; none executed | V&V + Systems | P9–P12 | RISK-007, RISK-008, RISK-019 |
| OA-05 | Select actuator ≥ 2.0 N·m continuous / ≥ 3.0 N·m peak within 25 g or restrict gait duty | Mechanical + Power | CDR | RISK-026 |
| OA-07 | Production sealing, gasket, breather, IP67 plan and material coupons remain open | Manufacturing + Materials | CDR / P9 | RISK-015, RISK-030 |
| OA-08 | Detailed FEA/CFD, full 3D CAD/CAM and first-article inspection remain open | Mechanical + V&V | CDR / P9 | RISK-019 |
| OA-09 | BMS protection coordination and fault-injection test; no BMS hardware or HIL test executed | Power + Safety + V&V | P5 / P9 | RISK-007, RISK-032 |
| OA-10 | Cold-weather CONOPS and heater control verification; −20 °C capacity/sag, heater thermostat, charge inhibit | Power + Systems + V&V | P9 | RISK-006, RISK-033 |
| OA-11 | Schematic capture, PCB layout, DRC/LVS, SI/PI, component selection, ESD/transient and EMC pre-compliance; no EDA output or board exists | Electronics + V&V | P9 | RISK-008, RISK-018 |
| OA-12 | Obtain ARM toolchain + STM32CubeH7 package; build target image, bring up peripherals and measure target WCET, stack high-water, interrupt latency and watchdog margins; second static analyzer absent | Firmware + V&V | P9 | RISK-018 |
| OA-13 | Implement and verify AES-256-GCM link framing, secure boot/update, key lifecycle/zeroization and tamper backup domain; not in the P5 host baseline | Firmware + Security | P6–P9 | RISK-010, RISK-028 |
| OA-14 | SoC-side perception/planning service, SPI slave driver, ownership line and reserved `SITE_STATUS`/`ACK` frames; HIL integration with MCU | Autonomy + Firmware | P7–P9 | RISK-008, RISK-022 |
| OA-15 | Execute robotics/3-D physics simulation, real-sensor replay, HIL/SIL integration and outdoor terrain/obstacle/loc-detection trials; none executed | Autonomy + V&V | P9–P12 | RISK-011, RISK-012, RISK-019, RISK-027 |
| OA-16 | Select SoC/camera/LiDAR/ToF/IMU parts within the 5/10/15 W and mass allocations and confirm power/thermal/EMC compatibility | Avionics + Perception | CDR / P9 | RISK-008, RISK-009, RISK-022, RISK-028 |

## 6. Honesty rule

All P6 results are deterministic host-simulation reference results produced by stdlib Python models; they are not sensor measurements, hardware-in-the-loop data, physics-engine output, bench data, environmental data or field evidence. No camera, LiDAR, ToF, IMU, GNSS receiver, SoC or prototype exists or was tested. **In short: no bench, no field and no hardware evidence exists.** The SLAM reference uses a known 12-landmark map in a bounded 20 m × 20 m environment; unknown-environment map building, 3-D LiDAR mapping, visual place recognition, real sensor degradation, dust/rain/darkness effects and dynamic gait/step traversal are **not executed**. ECR-0001 remains **proposed**, not approved; the SRS baseline is unchanged. The site verifier produces advisory confidence only and has no direct release authority; the single placement gate in P5 remains the only release path.
