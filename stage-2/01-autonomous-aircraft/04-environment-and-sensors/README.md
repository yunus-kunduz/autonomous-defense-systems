# Environment and Sensors (P4)

P4 provides a reproducible reference baseline for sensor models, deterministic fault injection, acquisition validation, health monitoring, friendly drop-zone sensor cues, civil payload/cargo monitoring, and actuator/structural fault models.

**Safety boundary:** P4 covers an unarmed civil/industrial aircraft only. It emits health/inhibit flags and `DropZoneCueResult` evidence; **it has no cargo-release command API, no weapon/effector path, no target data, and no firing/activation output**. The single civil cargo-release gate remains `03-flight-dynamics-and-aerodynamics/src/hybrid_vtol/release.py` under ADR-0002.

## Implemented modules (`src/sensor_health/`)

- `models.py`: deterministic seeded Gaussian sensor suite for IMU, GNSS/RTK, barometer, pitot/airspeed, magnetometer, camera/fiducial, LiDAR, weather/obstacle radar, ADS-B/Remote ID, and civil payload/cargo sensor. Defines `FaultKind`, `FaultEvent`, `FaultSchedule`, `SensorSpec`/`DEFAULT_SENSOR_SPECS`, seeded PCG64 per-sensor noise, and geodetic helpers.
- `validation.py`: sample-and-hold freshness/timeout, stale/future timestamp rejection, sensor-name match, numeric range/rate checks, matrix/vector freeze detection, GNSS position-jump plausibility, magnetometer norm/interference check, ADS-B duplicate-track check, and camera `frame_counter` validation.
- `health.py`: immediate `NOMINAL`/`DEGRADED`/`CRITICAL` classification, fault latching, recovery debounce (3 healthy samples), degraded-mode reporting, and new/cleared fault-event tracking.
- `actuation.py`: first-order actuator model, fault injection (`JAM`, `SATURATION`, `SLOW`, `BIAS`, `FEEDBACK_MISMATCH`), actuator health (`ACTUATOR_OVERCURRENT_JAM`, `ACTUATOR_SATURATION`, `ACTUATOR_TRACKING_FAULT`), and structural vibration monitor (`STRUCTURAL_VIBRATION_WARNING`, `STRUCTURAL_VIBRATION_HIGH`, `STRUCTURAL_SENSOR_INVALID`).
- `dropzone.py`: fail-closed friendly drop-zone verifier combining site ID, RTK status/radius, visual fiducial quality, LiDAR occupancy quality, and operator confirmation.
- `payload.py`: payload data quality, cargo lock/actuator/safe-arm/mass/CG monitoring; outputs warnings, critical/degraded faults, and `release_inhibit_flags` only.
- `scenario.py`: deterministic 50 Hz scenario harness and 21-scenario catalogue with event logs and time-series metrics.

## Equations and rules

- Sensor noise: `y(t_k) = x(t_k) + n_k`, `n_k ~ N(0, sigma^2)` with seeded per-sensor PCG64 streams (seed `20261217`, offsets of 101). Faults are time-windowed deterministic transformations `F(y)` applied before validation.
- Freshness: `age = t_now - t_last_valid` where `t_last_valid` is the last accepted **sample** time; a held sample keeps its value while `age <= timeout` but is never `fresh`, otherwise the sensor is invalid with `STALE_TIMEOUT`.
- Freeze: a repeated value dictionary for `>= 0.25 s` is `STUCK`; GNSS horizontal jump `> 20 m` is `GNSS_POSITION_JUMP` (a single jump never moves the reference; a sustained new position re-anchors only when it is consistent with reported horizontal velocity or the reference is older than the bounded reacquire window); magnetometer norm outside `20..100 µT` is `MAG_INTERFERENCE`; duplicate ADS-B track IDs are `DUPLICATE_TRACK`; duplicate camera frames without a `frame_counter` increment are `STUCK`.
- Health: immediate fault classification (IMU/pitot loss and critical mechanical/payload faults are `CRITICAL`; other faults are `DEGRADED`), latched until `N_recovery = 3` consecutive **fresh** healthy samples (held/stale data never counts). At `dt = 0.02 s`, `t_clear = t_end + (N_recovery - 1)·dt = t_end + 0.04 s`.
- Friendly-zone confidence and mandatory cues:

```text
C = clip(0.25·site_ok + 0.25·rtk_ok + 0.30·marker_score
         + 0.10·occupancy_score + 0.10·operator_confirmed, 0, 1)
friendly = site_ok ∧ rtk_ok ∧ marker_ok ∧ occupancy_clear ∧ operator_confirmed ∧ (C >= 0.85)
```

  Required: pre-briefed `site_id = RELIEF-ALPHA`; RTK `FIXED` and horizontal distance `<= 30 m` from `(39.9250°, 32.8369°)`; marker `FIDUCIAL-7` present with quality `>= 0.80`; LiDAR `CLEAR` with quality `>= 0.75`; operator confirmation `True`. Any invalid/unknown/low-quality cue forces `friendly = False`; weighted confidence alone never overrides a mandatory cue.
- Payload monitor: lock valid/`LOCKED`, cargo actuator feedback not `FAULT`/`UNKNOWN`, safe/arm not `FAULT`, mass `(0, 25] kg`, `abs(CG offset) <= 0.25 m`, quality `>= 0.60`. It outputs `warnings`, `release_inhibit_flags`, `critical_faults`, and `degraded_faults`; no release command.
- Actuator: `θ_{k+1} = clip(θ_k + (1 - exp(-dt/τ_eff))·(u_k - θ_k), -0.35, +0.35)`, `τ_eff = 0.08·(1 + m_slow)` s; current `I = 1.2 + 5.0·abs(θ)` A, jam adds `5.5 A`. Overcurrent `> 6.0 A` or saturation persisting 2 samples raises a fault; tracking `abs(feedback - command) > 0.05 rad` persisting 8 samples raises `ACTUATOR_TRACKING_FAULT` (the 8-sample persistence prevents false faults from the normal first-order step lag).
- Structural: vibration RMS warning `>= 3.0 m/s²`, critical `>= 6.0 m/s²`; non-finite/negative input is `STRUCTURAL_SENSOR_INVALID`.

## Results executed in this environment

From the project root (`stage-2/01-autonomous-aircraft/`):

```bash
.venv/bin/python -m pytest 04-environment-and-sensors/tests -q
.venv/bin/python 04-environment-and-sensors/scripts/run_p4_analysis.py
(cd 04-environment-and-sensors/matlab && octave --no-gui --quiet run_p4_octave.m)
```

Actual results (`12-results-and-evidence/p4/p4_results.md`):

| Item | Result |
| :--- | :--- |
| P4 pytest suite | **96 passed** |
| Scenario matrix | **21 scenarios**, 10,521 steps at 50 Hz, 235 logged fault/health events; all 21 end `NOMINAL` |
| Nominal mission | health `NOMINAL`; friendly 501/501 steps; min confidence 0.9727, final 0.9831; zero payload flags |
| IMU dropout | first invalid 3.04 s, 73 invalid steps, `CRITICAL`, recovered 4.54 s |
| GNSS spoof jump (80 m) | first invalid 3.04 s, 100 invalid steps, `DEGRADED`, recovered 5.04 s; friendly 401/501, min conf 0.7268 |
| GNSS RTK degraded to FLOAT | sensor valid, health `NOMINAL`, friendly 401/501, min conf 0.7268 |
| Barometer + pitot stuck | both invalid from 2.24 s for 113 steps, `CRITICAL` (pitot), recovered 4.54 s |
| Magnetometer interference | 100 invalid steps, `DEGRADED`, recovered 4.04 s |
| Camera low light | sensor valid, health `NOMINAL`, friendly 301/501, min conf 0.6918 |
| Camera wrong marker + dropout | friendly 358/501, 68 invalid steps, `DEGRADED`, recovered 5.54 s |
| LiDAR occupied + dropout | friendly 333/501, 68 invalid steps, `DEGRADED`, recovered 6.04 s; min conf 0.8821 but occupancy cue mandatory |
| Operator absent / wrong site ID | friendly 0/501 both; weighted confidence 0.8727 / 0.7227 respectively |
| Cargo lock / actuator fault | `CRITICAL`; flags `cargo_lock_invalid` / `cargo_actuator_fault`; recovered 5.00 s |
| Cargo mass 30 kg + CG 0.40 m | `DEGRADED`; flags `cargo_mass_out_of_limits`, `cargo_cg_out_of_limits`; recovered 6.00 s |
| Payload quality 0.30 | `DEGRADED`; flag `payload_quality_low`; recovered 5.00 s |
| Actuator jam | peak 7.20 A (`> 6.0 A`), `ACTUATOR_OVERCURRENT_JAM`, `CRITICAL`, recovered 5.00 s |
| Actuator saturation / feedback mismatch / slow response | detected as `ACTUATOR_SATURATION`/`ACTUATOR_TRACKING_FAULT`, recovered 5.12 / 5.00 / 3.10 s |
| Structural vibration 7.5 m/s² RMS | `STRUCTURAL_VIBRATION_HIGH`, `CRITICAL`, recovered 5.00 s |

### MATLAB-compatible `.m` numeric execution (GNU Octave 8.4.0)

`matlab/run_p4_octave.m` was executed with GNU Octave 8.4.0 (MATLAB-compatible numeric script):

```bash
(cd 04-environment-and-sensors/matlab && octave --no-gui --quiet run_p4_octave.m)
```

Result (`12-results-and-evidence/p4/p4_octave_results.md`): freshness/freeze times match Python; GNSS spoof distance `84.023806 m > 20 m`; magnetometer nominal/interference norms `44.0908/225.2643 µT`; recovery `4.54 s`; actuator jam `7.2000 A`; normal first-order step error falls below 0.05 rad by sample 6 while slow response stays above; friendly nominal `0.983051`; operator-not-confirmed confidence `0.883051 > 0.85` and LiDAR-occupied `0.889881 > 0.85` both yield `friendly = 0` because mandatory cues fail.

### MATLAB / Simulink status

- Native MATLAB/Simulink is not installed or licensed. P4 has no Simulink model; the P3 Simulink builder/runner remains unexecuted and no MATLAB/Simulink execution is claimed (RISK-009).
- GNU Octave 8.4.0 executes only the MATLAB-compatible numeric `.m` cross-check; Octave is not a Simulink substitute.

## Limitations

- Reference simulation only; deterministic seeded Gaussian noise and first-order fault transformations — no hardware, HIL, Iron Bird, wind-tunnel, or flight test is claimed, and no certification is claimed.
- Slow IMU bias/drift that stays within range/rate/freshness limits is not isolated by P4; estimator/redundancy voting is deferred to P5/P9 (RISK-019).
- Spoof/interference/actuator/vibration models are first-order reference models; real sensor error distributions, thermal/EMI effects, and structural modes require bench/HIL validation.
- No release command exists in `sensor_health`; future integration must route health/inhibit flags fail-closed into the ADR-0002 cargo-release gate.

## Files

- `src/sensor_health/` — P4 Python package (`hybrid-vtol-p4`): models, validation, health, actuation, dropzone, payload, scenario.
- `tests/` — 96 pytest tests across models/validation, health/actuation, drop-zone/payload, and scenario catalogue.
- `scripts/run_p4_analysis.py` — reproduces all Python P4 evidence and plots.
- `matlab/run_p4_octave.m` — MATLAB/Octave-compatible numeric cross-check; see `matlab/README.md`.
- Evidence: [p4_results.md](../../12-results-and-evidence/p4/p4_results.md), [p4_summary.json](../../12-results-and-evidence/p4/p4_summary.json), [p4_scenario_matrix.csv](../../12-results-and-evidence/p4/p4_scenario_matrix.csv), [p4_fault_events.jsonl](../../12-results-and-evidence/p4/p4_fault_events.jsonl), [p4_octave_results.md](../../12-results-and-evidence/p4/p4_octave_results.md).
- Plots: [health recovery](../../12-results-and-evidence/p4/p4_health_recovery.png), [GNSS spoof/drop-zone](../../12-results-and-evidence/p4/p4_gnss_spoof_dropzone.png), [drop-zone cues](../../12-results-and-evidence/p4/p4_dropzone_cues.png), [actuator/structural](../../12-results-and-evidence/p4/p4_actuator_structural.png), [payload monitor](../../12-results-and-evidence/p4/p4_payload_monitor.png).
