# Terrain-Adaptive Gait Reference Report (P6)

- **Baseline:** P6 (2026-12-18), revision P6-RevA
- **Status:** Host-simulation and kinematic reference only — static-margin and event-model scenarios, not dynamic hardware locomotion evidence
- **Related:** [P6 README](../README.md), [P3 kinematics/gait report](../../03-mechanical-design-and-manufacturing/kinematics_and_gait/kinematics_gait_report.md), [Scenario matrix](../simulation/scenario_matrix_and_limitations.md), [`gait_adaptation_events.csv`](../data/gait_adaptation_events.csv)

## 1. Model basis

The P6 gait reference reuses the P3 hexapod geometry and tripod model so the numbers remain comparable: nominal stance radius 200 mm, 65 mm coxa-axis offset (geometry from P3), 20 mm CoM offset, 80 mm CG height, 0.6 s gait period, 240 samples per cycle and 36 CoM offset directions. Tripod A is FL/RL/MR and tripod B is FR/RR/ML; stance-foot x moves from +S/2 to −S/2 during stance; the static margin is the minimum signed distance from the CoM projection to the stance triangle over the 36 offset directions. A 20 mm CoM offset is included as the design-basis perturbation. Static margin target is ≥30 mm.

## 2. Slope adaptation strategy

Slope mode reduces stride linearly from the 100 mm flat stride by 3 mm per degree, floored at 40 mm, and raises swing lift to 40 mm at ≥10°. The CoM projection is shifted upslope by `80 mm × tan(slope)` in the static-margin check (no slope shift at 0°; 14.11 mm at 10°; 29.12 mm at 20°). At 20° the controller explicitly prohibits the full 100 mm stride.

| Scenario | Seed | Slope | Stride | Static margin | Speed | Swing lift | Stance legs | Status |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| `G1_flat_nominal` | 621 | 0° | 100 mm | **36.699 mm** | 0.3333 m/s | 30 mm | 3 | PASS |
| `G2_slope_10deg` | 622 | 10° | 70 mm | **37.473 mm** | 0.2333 m/s | 40 mm | 3 | PASS |
| `G3_slope_20deg_adapted` | 623 | 20° | 40 mm | **37.463 mm** | 0.1333 m/s | 40 mm | 3 | PASS |
| `G3` full-stride control | 623 | 20° | 100 mm | 11.482 mm | — | — | 3 | Prohibited (<30 mm) |
| `G4_mixed_slope` | 624 | 0/10/20/10/0° | 100/70/40/70/100 mm | min **36.699 mm** | per segment | 40 mm on slope | 3 | PASS |

`G4_mixed_slope` adapts within one 0.6 s cycle per segment: margins are 36.699, 37.473, 37.463, 37.473 and 36.699 mm. The 20° adapted speed of 0.1333 m/s is below the 0.3 m/s nominal requirement; this is the open OA-06/RISK-029 speed gap, not a pass claim for nominal-speed slope operation.

## 3. Foot-slip and stuck-leg recovery

- **`G5_foot_slip_recovery` (seed 625):** A slip pulse is injected at 2.0 s; detection occurs at 2.1 s (0.10 s detection delay) and foothold reset/stride reduction completes at 3.0 s (0.90 s recovery). The recovery stride is 80 mm with a 45.359 mm static margin and 0.2667 m/s. Total slip-to-recovery time is 1.00 s, within the 2.0 s requirement.
- **`G6_stuck_leg_safe_stop` (seed 626):** A stuck leg is injected at 2.0 s; detection occurs at 2.2 s (0.20 s), safe lowering/stop completes at 2.8 s (0.60 s), for **0.80 s** total. The robot ends on 5 stance legs with an 80.000 mm standing static margin; payload locks remain closed and **no release command is issued**.

## 4. Step posture screen

`G7_step_posture_kinematic` (seed 627) checks only static kinematic posture feasibility for a 100 mm step: 150 mm body raise, 10 mm swing-clearance margin, and P3 reach utilisation 0.79139 (0.791 rounded; ≤0.95 screening ceiling). It explicitly records `dynamic_step_traversal = NOT_EXECUTED`; no dynamic step-up/down trajectory, actuator torque transient or foot-slip interaction was simulated.

## 5. Stability monitor and P5 boundary

The gait controller commands stride, phase, lift and posture; the MCU executes IK/motor commands and keeps payload locks closed on instability, joint overload or lost support (SAF-021). P5 `gait.c` enforces joint limits, tripod plan and static-margin monitoring; P6 supplies terrain/slip/stuck advice within the same authority partition. No new release path is added.

## 6. Limitations and open actions

The model is kinematic/static, not a rigid-body or contact simulation: it does not model actuator torque transients, leg compliance, foot compliance, soil/gravel deformation, 3-D body attitude dynamics, self-collision or sensor noise in the gait loop. Dynamic slope, slip, stuck-leg and step traversal are **not executed** on a prototype or in a physics engine. OA-06/RISK-029 remains open for the 20° slope speed gap and requirement clarification; OA-05/RISK-026 for actuator continuous torque; OA-15 for P9 physics/HIL/field gait tests. No bench or field evidence exists.
