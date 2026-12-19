# Obstacle and Person Safety Reference Report (P6)

- **Baseline:** P6 (2026-12-18), revision P6-RevA
- **Status:** Host-simulation reference only — geometric detection/avoidance/stop scenarios, not a physics-engine or field safety demonstration
- **Related:** [P6 README](../README.md), [Sensor models](../perception/sensor_suite_and_models.md), [Scenario matrix](../simulation/scenario_matrix_and_limitations.md), [`obstacle_events.csv`](../data/obstacle_events.csv)

## 1. Safety boundary

The obstacle/person layer must detect static and dynamic obstacles in the 0.1–3.0 m window, publish occupied/clear status and clearance with timestamp/validity, and support avoidance or stopping with at least **0.20 m** clearance while moving; an obstacle or person within **0.15 m** must command an **emergency stop**; loss or invalidity of obstacle perception must force a safe stop and inhibit placement (SYS-AUT-003, SWR-EST-003, SAF-010). The layer is advisory to the P5 navigation/gait stack and has no release authority.

## 2. Model and detection logic

The reference model uses a 0.05 s control tick, a 0.18 m robot radius, 0.30 m static-obstacle radius and 0.25 m person radius (0.20 m in the sudden-person case). A surface clearance is the centre distance minus both radii (clamped at zero). LiDAR-like range noise of 0.02 m is applied to the reported range. The detector triggers when the measured range is ≤3.0 m; the avoidance target is 0.35 m clearance; emergency stop triggers at ≤0.15 m with a 40 ms cycle latency; longitudinal stopping uses 0.5 m/s² deceleration.

## 3. Scenario results

| Scenario | Seed | Key result | Threshold / requirement | Status |
| :--- | ---: | :--- | :--- | :--- |
| `O1_static_obstacle_avoid` | 611 | Obstacle detected at 2.958 m; lateral offset 0.83 m; minimum clearance **0.35 m** | Detect ≤3.0 m; clearance ≥0.20 m | PASS |
| `O2_person_crossing_stop` | 612 | Person detected at 2.994 m; stop starts 15.30 s, completes 15.95 s; minimum clearance **0.567 m** | Detect ≤3.0 m; clearance ≥0.20 m; stop | PASS |
| `O3_sudden_person_estop` | 613 | 0.14 m range → emergency stop triggered; 40 ms latency; clearance 0.132 m optimistic / **0.092 m braking-aware** | Trigger ≤0.15 m; latency ≤80 ms; no contact; braking-aware clearance 0.05–0.15 m | PASS |
| `O4_perception_loss_safe_stop` | 614 | Loss at 1.0 s; 40 ms detection latency; 0.1111 m stopping distance; safe stop at 1.707 s; placement inhibited | Safe stop; placement inhibited | PASS |

The summary minimum clearance across avoidance/stop scenarios is 0.35 m (requirement 0.20 m), and the emergency-stop threshold is 0.15 m. O3 reports two clearances: the optimistic value removes only the latency travel (v·t), while the braking-aware value also removes the stopping distance v²/(2a) at the 0.5 m/s² deceleration; the validator enforces a 0.05–0.15 m braking-aware envelope (no contact and still within e-stop range). Event rows in [`obstacle_events.csv`](../data/obstacle_events.csv) record scenario, event, time, target type, range, clearance, speed, action and pass flag.

## 4. Failsafe and P5 integration

On perception loss the autonomy layer sets the safe-stop flag, sets the advisory velocity limit to zero and reports clearance/validity false so the MCU brings the gait to a stable stop and the placement gate cannot be armed. The P5 MCU remains the authority for motor disable and the single placement gate; obstacle detection cannot energise a cell driver or bypass any release interlock. The 40 ms emergency-stop cycle is a model assumption consistent with the 25 Hz ToF worst-case latency; actual sensor/actuator latency remains unmeasured.

## 5. Limitations and not-executed scope

The scenarios use circular obstacles/persons in a 1-D corridor and 2-D plane, a fixed deceleration value and synthetic range noise. They do not simulate 3-D terrain, leg dynamics, body inertia, sensor occlusion, rain/dust/darkness, motion blur, multi-target tracking, crowd behaviour, or real actuator stopping performance. No LiDAR/ToF/camera was used and no bench, HIL or field test exists; all results are **host simulation** only and physical safety validation is **not executed** (OA-15). The 0.20 m and 0.15 m thresholds are verified only against this reference model.
