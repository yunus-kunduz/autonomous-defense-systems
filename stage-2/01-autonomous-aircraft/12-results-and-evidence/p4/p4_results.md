# P4 — Environment, Sensor Models, Fault Injection, and Health Monitoring Evidence

- Generated (UTC): `2026-12-19T00:14:22.377102+00:00`
- Runtime: Python `3.12.3`, NumPy `2.5.5`, Matplotlib `3.11.2`, platform `Linux-6.12.30-android16-5-g6e872b4863d6-ab13847919-4k-aarch64-with-glibc2.39`
- Package: `04-environment-and-sensors/src/sensor_health` (`hybrid-vtol-p4 0.1.0`)
- Scenario matrix: **21 scenarios**, **10521 steps** at `dt = 0.02 s` (50 Hz), **235 fault/health events** logged; seed `20261217` (per-sensor PCG64 streams).
- Scope: unarmed civil/industrial hybrid VTOL sensor/health reference models and friendly-zone cues. P4 outputs are health/inhibit flags only; **there is no release command path** and no weapon/effector/targeting path.

## 1. Models, calculations, and validation rules

### 1.1 Deterministic sensor suite

Each sensor sample is `y(t_k) = x(t_k) + n_k` with seeded Gaussian noise `n_k ~ N(0, sigma^2)` (NumPy PCG64; per-sensor seed offsets of 101). Faults are time-windowed deterministic transformations `F(y)` applied before the validation layer.

| Sensor | Timeout [s] | Criticality | Signals | Nominal noise sigma | Validation bounds / plausibility |
| :--- | ---: | :--- | :--- | :--- | :--- |
| `imu` | 0.05 | CRITICAL | `specific_force_mps2`, `angular_rate_rps` | force 0.12 m/s², rate 0.002 rad/s | abs(f) ≤ 200 m/s², abs(ω) ≤ 20 rad/s |
| `gnss` | 0.20 | DEGRADED | `lat_deg`, `lon_deg`, `alt_m`, `vel_ned_mps`, `rtk_status`, `horizontal_accuracy_m` | position 0.015 m H / 0.03 m V, velocity 0.02 m/s | lat ±90°, lon ±180°, alt −500…15000 m, abs(v) ≤ 100 m/s; jump > 20 m → `GNSS_POSITION_JUMP` |
| `baro` | 0.10 | DEGRADED | `altitude_m` | 0.08 m | alt −500…15000 m |
| `pitot` | 0.10 | CRITICAL | `airspeed_mps` | 0.03 m/s | 0…80 m/s |
| `mag` | 0.10 | DEGRADED | `field_uT` | 0.15 µT per component | abs(component) ≤ 1000 µT; norm 20…100 µT else `MAG_INTERFERENCE` |
| `camera` | 0.15 | DEGRADED | `marker_present`, `marker_id`, `marker_quality`, `frame_valid`, `frame_counter` | quality 0.01 | quality 0…1; `frame_counter` detects freeze; fiducial cue threshold 0.80 in drop-zone verifier |
| `lidar` | 0.15 | DEGRADED | `occupancy`, `min_range_m`, `quality`, `obstacle_count` | range 0.2 m, quality 0.01 | occupancy ∈ {CLEAR, OCCUPIED, UNKNOWN}, range 0…200 m, quality 0…1, obstacles 0…1000 |
| `radar` | 0.30 | DEGRADED | `wind_mps`, `precipitation_mm_h`, `obstacle_range_m`, `quality` | wind 0.10 m/s, precip 0.05 mm/h, quality 0.01 | wind 0…50 m/s, precip 0…200 mm/h, obstacle range 0…5000 m, quality 0…1 |
| `adsb` | 0.50 | DEGRADED | `traffic_count`, `track_ids`, `nearest_range_m`, `quality` | range 5 m, quality 0.01 | count 0…100, ids length = count and unique else `DUPLICATE_TRACK`; range 0…100000 m |
| `payload` | 0.30 | DEGRADED | `payload_quality`, `cargo_mass_kg`, `cargo_cg_offset_m`, `lock_state`, `lock_valid`, `actuator_feedback`, `safe_arm_state` | quality 0.005, mass 0.01 kg, CG 0.001 m | quality 0…1, mass 0…50 kg, CG ±1 m, enum checks; payload monitor limits mass ≤ 25 kg, abs(CG) ≤ 0.25 m, quality ≥ 0.60 |

### 1.2 Fault injection transformations

| `FaultKind` | Transformation | P4 use |
| :--- | :--- | :--- |
| `DROPOUT` | returns `None`; validator sample-and-holds until timeout (held data is never fresh), then `STALE_TIMEOUT` | IMU, GNSS, camera, LiDAR losses |
| `STALE_TIMESTAMP` | timestamp shifted back by `max(magnitude, 3 × timeout)` → `STALE_TIMESTAMP` | timing/transport freshness |
| `STUCK` | repeats previous values with fresh timestamp; `STUCK` after unchanged ≥ 0.25 s | baro/pitot freeze |
| `OUT_OF_RANGE` / `SATURATION` | forces primary signal (or named signal) outside range; saturation keeps source tag | range/rate and ADC saturation |
| `BIAS_STEP` / `DRIFT` | adds constant offset or `magnitude × (t − t_start)` to primary signal | sensor bias/drift model |
| `SPOOF` | GNSS north offset `magnitude` (80 m in scenario) → plausibility jump rejection | GNSS/RTK spoof jump |
| `RTK_DEGRADED` | sets `rtk_status` to `FLOAT` (sensor remains data-valid) | friendly-zone RTK cue failure |
| `LOW_QUALITY` | sets `marker_quality` / `quality` / `payload_quality` to given value | camera low light; payload quality |
| `WRONG_MARKER` | sets `marker_id` to `FIDUCIAL-99` | wrong fiducial/confused cue |
| `OCCUPIED` | sets LiDAR `occupancy = OCCUPIED`, obstacle count ≥ 1, range 8 m | drop area not clear |
| `INTERFERENCE` | adds magnetic interference to first field component (200 µT) | magnetometer spoof/interference |
| `DUPLICATE_TRACK` | duplicates ADS-B track ID and count | traffic-list plausibility |
| `LOCK_FAULT` / `ACTUATOR_FAULT` / `SAFE_ARM_FAULT` | sets cargo status enum to `FAULT`; lock also invalid | payload lock/actuator/safe-arm faults |
| `MASS_OUT_OF_LIMITS` / `CG_OUT_OF_LIMITS` | sets cargo mass to 30 kg or CG offset to 0.40 m | weight-and-balance monitoring |

### 1.3 Acquisition validation and health aggregation

- Freshness: for a new reading, `age = t_now − t_sample`; reject if `age > timeout`. The hold reference is the last accepted sample time, so late validation cannot make old data look young. For a dropout, the last valid sample is held while `t_now − t_last_valid ≤ timeout` but is never marked fresh; afterwards the status is invalid with `STALE_TIMEOUT`.
- Timestamp/identity: non-finite timestamp → `INVALID_TIMESTAMP`; timestamp > now → `FUTURE_TIMESTAMP`; sensor name mismatch → `SENSOR_NAME_MISMATCH`.
- Plausibility/freeze: GNSS horizontal jump > 20 m → `GNSS_POSITION_JUMP`; a single jump never moves the reference, but a sustained new position (consecutive consistent samples) re-anchors once it is consistent with reported horizontal velocity or the reference is older than the bounded reacquire window. Identical value dictionaries for `Δk ≥ 0.25 s` → `STUCK`; magnetometer norm outside 20…100 µT → `MAG_INTERFERENCE`; duplicate ADS-B IDs → `DUPLICATE_TRACK`.
- Rejected samples are fail-closed: `valid = False`, `value = None`, explicit `faults` tuple; last valid time is not advanced.
- Health aggregation: immediate fault classification (`CRITICAL` for IMU/pitot loss or critical actuator/structural/payload faults; `DEGRADED` otherwise); faults latch and clear after `N_recovery = 3` consecutive fresh healthy samples (held/stale data never counts). At 50 Hz this gives `t_clear = t_end + (N_recovery − 1)·dt = t_end + 0.04 s`.
- Degraded modes: `IMU_DEGRADED`, `GNSS_DENIED`, `AIRDATA_DEGRADED`, `HEADING_DEGRADED`, `VISUAL_DEGRADED`, `OCCUPANCY_DEGRADED`, `WEATHER_RADAR_DEGRADED`, `TRAFFIC_DEGRADED`, `PAYLOAD_DEGRADED`, `ACTUATOR_DEGRADED`, `STRUCTURAL_DEGRADED`.
- `HealthReport.health_ok_for_release` is a status flag only (no critical/invalid health fault); release authorization remains exclusively in the P3/ADR-0002 gate.

### 1.4 Friendly drop-zone sensor verification (fail-closed)

```text
C = clip(0.25·site_ok + 0.25·rtk_ok + 0.30·marker_quality_ok
         + 0.10·occupancy_quality_ok + 0.10·operator_confirmed, 0, 1)
friendly = site_ok ∧ rtk_ok ∧ marker_ok ∧ occupancy_clear ∧ operator_confirmed
           ∧ (C ≥ 0.85)
```
- Mandatory cues: pre-briefed `site_id = RELIEF-ALPHA`; RTK status `FIXED` and horizontal distance ≤ 30 m from (39.9250°, 32.8369°); marker `FIDUCIAL-7` present with quality ≥ 0.80; LiDAR `CLEAR` with quality ≥ 0.75; operator confirmation True.
- Worked nominal example from final step: `site=1`, `rtk=1`, `marker_quality=0.966270`, `occupancy_quality=0.931695`, `operator=1`:
```text
C = 0.25 + 0.25 + 0.30×0.966270 + 0.10×0.931695 + 0.10 = 0.983050
```
- Invalid, stale, occupied, unknown, mismatched, or low-quality cues force `friendly = False` with explicit reasons. Ambiguous/unknown zones are never treated as friendly.

### 1.5 Payload monitor and actuator/structural monitoring

- Payload monitor checks: lock valid and `LOCKED`; cargo actuator feedback not `FAULT`/`UNKNOWN`; safe/arm not `FAULT`; mass in (0, 25] kg; `|CG offset| ≤ 0.25 m`; quality ≥ 0.60. It emits `warnings`, `release_inhibit_flags`, `critical_faults`, and `degraded_faults` only. `SAFE_LOCKED` adds `safe_arm_not_armed` as an inhibit flag but is not a health fault.
- Actuator model: `θ_{k+1} = clip(θ_k + (1 − exp(−dt/τ_eff))·(u_k − θ_k), −0.35, +0.35)`, `τ_eff = 0.08·(1 + m_slow)` s; normal current `I = 1.2 + 5.0·|θ|` A; jam adds 5.5 A. Jam/overcurrent is flagged after 2 samples above 6.0 A; internal saturation after 2 samples; tracking fault when `|feedback − command| > 0.05 rad` for 8 consecutive samples.
- Structural monitor: civil vibration RMS warning ≥ 3.0 m/s², critical ≥ 6.0 m/s²; non-finite/negative input is `STRUCTURAL_SENSOR_INVALID`.

## 2. Scenario matrix results

| Scenario | Worst health | Final health | Recovered [s] | Friendly steps | Min friendly conf. | Payload inhibit flags seen | Actuator / structural faults seen |
| :--- | :--- | :--- | ---: | ---: | ---: | :--- | :--- |
| `nominal_mission` | NOMINAL | NOMINAL | — | 501/501 | 0.9727 | — | — |
| `imu_dropout` | CRITICAL | NOMINAL | 4.54 | 501/501 | 0.9727 | — | — |
| `gnss_spoof_jump` | DEGRADED | NOMINAL | 5.04 | 401/501 | 0.7268 | — | — |
| `gnss_dropout` | DEGRADED | NOMINAL | 5.04 | 410/501 | 0.7268 | — | — |
| `gnss_rtk_degraded` | NOMINAL | NOMINAL | — | 401/501 | 0.7268 | — | — |
| `baro_stuck_pitot_blocked` | CRITICAL | NOMINAL | 4.54 | 501/501 | 0.9727 | — | — |
| `mag_interference` | DEGRADED | NOMINAL | 4.04 | 501/501 | 0.9727 | — | — |
| `camera_low_light` | NOMINAL | NOMINAL | — | 301/501 | 0.6917 | — | — |
| `camera_wrong_marker_dropout` | DEGRADED | NOMINAL | 5.54 | 358/501 | 0.6917 | — | — |
| `lidar_occupied_dropout` | DEGRADED | NOMINAL | 6.04 | 333/501 | 0.8821 | — | — |
| `operator_not_confirmed` | NOMINAL | NOMINAL | — | 0/501 | 0.8727 | — | — |
| `wrong_site_id` | NOMINAL | NOMINAL | — | 0/501 | 0.7227 | — | — |
| `cargo_lock_fault` | CRITICAL | NOMINAL | 5.00 | 501/501 | 0.9727 | cargo_lock_invalid | — |
| `cargo_actuator_fault` | CRITICAL | NOMINAL | 5.00 | 501/501 | 0.9727 | cargo_actuator_fault | — |
| `cargo_mass_cg_limits` | DEGRADED | NOMINAL | 6.00 | 501/501 | 0.9727 | cargo_cg_out_of_limits, cargo_mass_out_of_limits | — |
| `payload_quality_low` | DEGRADED | NOMINAL | 5.00 | 501/501 | 0.9727 | payload_quality_low | — |
| `actuator_jam` | CRITICAL | NOMINAL | 5.00 | 501/501 | 0.9727 | — | ACTUATOR_OVERCURRENT_JAM |
| `actuator_saturation` | CRITICAL | NOMINAL | 5.12 | 501/501 | 0.9727 | — | ACTUATOR_SATURATION, ACTUATOR_TRACKING_FAULT |
| `actuator_feedback_mismatch` | CRITICAL | NOMINAL | 5.00 | 501/501 | 0.9727 | — | ACTUATOR_TRACKING_FAULT |
| `actuator_slow_response` | CRITICAL | NOMINAL | 3.10 | 501/501 | 0.9727 | — | ACTUATOR_TRACKING_FAULT |
| `structural_vibration_high` | CRITICAL | NOMINAL | 5.00 | 501/501 | 0.9727 | — | STRUCTURAL_VIBRATION_HIGH |

## 3. Numerical findings and checks

- **Nominal scenario:** health `NOMINAL` → `NOMINAL` at every step; friendly-zone confidence minimum `0.9727`, final `0.9831 ≥ 0.85`; friendly steps `501/501`; payload flags `—`; actuator/structural faults `—`.
- **IMU dropout (3.0–4.5 s, timeout 0.05 s):** first invalid at `3.04 s` (`age = t − t_last_valid > 0.05`), invalid steps `73`, worst health `CRITICAL`, debounced recovery at `4.54 s` (`4.50 + 2×0.02 = 4.54 s`).
- **GNSS spoof jump (80 m, 3.0–5.0 s):** max raw distance from site `84.054 m` (nominal offset `4.47 m`; `sqrt(84² + 2²) ≈ 84.02 m`), position jump rejected at `3.00 s`, invalid steps `100`; worst `DEGRADED`, recovered `5.04 s`; friendly steps `401/501` with minimum confidence `0.7268`.
- **GNSS RTK degraded to FLOAT (3.0–5.0 s):** sensor data remains valid (invalid steps `0`), health `NOMINAL`, but RTK cue fails: friendly steps `401/501`, min confidence `0.7268`.
- **Stuck barometer + pitot (2.0–4.5 s):** freeze threshold 0.25 s after last value change; first invalid `2.24 s` for both sensors; invalid steps baro `113`, pitot `113`; worst `CRITICAL` (pitot critical), recovered `4.54 s`.
- **Magnetometer interference (200 µT, 2.0–4.0 s):** norm exceeds plausible 20…100 µT immediately; invalid steps `100`, worst `DEGRADED` (`HEADING_DEGRADED`), recovered `4.04 s`.
- **Camera low light (quality 0.35, 2.0–6.0 s):** camera samples remain acquisition-valid (invalid steps `0`; `frame_counter` prevents false freeze), health `NOMINAL`, but drop-zone cue fails: friendly steps `301/501`, min confidence `0.6917`.
- **Camera wrong marker (2.0–3.5 s) then dropout (4.0–5.5 s):** friendly steps `358/501`; dropout causes `68` invalid steps and `DEGRADED` health; recovered `5.54 s`.
- **LiDAR occupied (2.0–4.0 s) then dropout (4.5–6.0 s):** friendly steps `333/501`; min weighted confidence `0.8821` stays above 0.85, proving the occupancy cue is mandatory (it fails closed on `OCCUPIED`, `UNKNOWN`, or invalid LiDAR); sensor invalid steps `68`, recovered `6.04 s`.
- **Operator confirmation absent:** friendly steps `0` despite minimum weighted confidence `0.8727 > 0.85`; final reasons `['operator_zone_not_confirmed']`. **Wrong site ID:** friendly steps `0`, min confidence `0.7227`.
- **Civil payload monitoring:** cargo lock fault → `CRITICAL`, flags `['cargo_lock_invalid']`, recovered `5.00 s`; cargo actuator fault → `CRITICAL`, flags `['cargo_actuator_fault']`; mass 30 kg + CG 0.40 m → `DEGRADED`, flags `['cargo_cg_out_of_limits', 'cargo_mass_out_of_limits']`, recovered `6.00 s`; payload quality 0.30 → `DEGRADED`, flags `['payload_quality_low']`. No payload monitor output is a release command.
- **Actuator jam (3.0–5.0 s):** peak current `7.200 A` (`1.2 + 5.0×0.10 + 5.5 = 7.20 A > 6.0 A`), fault `['ACTUATOR_OVERCURRENT_JAM']`, worst `CRITICAL`, recovered `5.00 s`.
- **Actuator saturation (3.0–5.0 s):** faults `['ACTUATOR_SATURATION', 'ACTUATOR_TRACKING_FAULT']`, peak tracking error `0.250 rad` (feedback 0.35 rad vs command 0.10 rad), worst `CRITICAL`, recovered `5.12 s`.
- **Actuator feedback mismatch (+0.08 rad, 3.0–5.0 s):** faults `['ACTUATOR_TRACKING_FAULT']`, tracking error during fault window `0.080 rad` (overall scenario peak `0.156 rad` includes the normal 0.10-rad command-step transient), worst `CRITICAL`, recovered `5.00 s`.
- **Actuator slow response (10× tau, 2.0–4.5 s):** fault `['ACTUATOR_TRACKING_FAULT']`, peak tracking error `0.195 rad`, detected then settled at `3.10 s` even before injection window end; final health `NOMINAL`.
- **Structural vibration (7.5 m/s² RMS, 3.0–5.0 s):** peak RMS `8.027 m/s²`, faults `['STRUCTURAL_VIBRATION_HIGH']`, worst `CRITICAL`, recovered `5.00 s`.
- **Aggregate checks:** all 21 scenarios end `NOMINAL` (`health_ok_for_release = True` at final step); the 20 non-nominal scenarios each produce an observable health, friendly-zone, payload, actuator, or structural effect; nominal scenario has zero invalid sensor steps and zero inhibit flags.
- **Fault-event log:** every sensor/actuator/vibration injection start/end and every health raise/clear is recorded in `p4_fault_events.jsonl` (235 events across 21 scenarios).

## 4. Evidence files and plots

| Artefact | Content |
| :--- | :--- |
| `p4_summary.json` | Machine-readable environment, configurations, 21 scenario records, aggregate checks |
| `p4_scenario_matrix.csv` | Scenario matrix table (health, recovery, friendly steps/confidence, payload/actuator/structural flags) |
| `p4_fault_events.jsonl` | Time-stamped fault-injection and health-transition event log |
| `p4_health_recovery.png` | Health state traces for IMU dropout, GNSS spoof, stuck air-data, and actuator jam |
| `p4_gnss_spoof_dropzone.png` | GNSS spoof distance jump and friendly-zone confidence/friendly false interval |
| `p4_dropzone_cues.png` | Minimum friendly confidence across confused-cue/fault scenarios (mandatory cue failures in red) |
| `p4_actuator_structural.png` | Actuator jam current/position, structural vibration thresholds, feedback mismatch |
| `p4_payload_monitor.png` | Civil payload health/inhibit response to lock, actuator, mass/CG, and quality faults |
| `p4_octave_results.md` | GNU Octave 8.4.0 execution of MATLAB-compatible sensor/health/friendly-zone arithmetic cross-check |

## 5. Boundary, assumptions, and limitations

- **Reference simulation only:** deterministic seeded noise and idealized fault transformations; no hardware, HIL, Iron Bird, wind-tunnel, or flight test is claimed, and no certification is claimed.
- **No release command path in P4:** `sensor_health` only emits `SensorStatus`/`HealthReport` and `PayloadStatus` inhibit flags plus `DropZoneCueResult`; the single civil cargo-release gate remains the P3/ADR-0002 state machine and future integration must route flags fail-closed.
- **Detection limits:** a slow IMU bias/drift that stays within range is not isolated by range/freshness/plausibility checks; estimator/redundancy voting is deferred to P5/P9 and tracked as RISK-019.
- **Fault realism:** spoof/interference/actuator/vibration models are first-order reference models; real sensor error distributions, thermal effects, EMI/EMC, and structural modes require bench/HIL validation.
- **Traceability:** SWR-SEN-001, SWR-SEN-002, SWR-PLT-002, SWR-PLT-003; SYS-NAV-001, SYS-NAV-003, SYS-PLT-004, SYS-PLT-006, SYS-PLT-007, SYS-PLT-008; SAF-002, SAF-019, SAF-020. No new requirement IDs were added by P4 (baseline remains 43 SYS / 31 SWR / 22 SAF).
- **Toolchain:** Python reference execution is recorded above. A MATLAB-compatible `.m` numeric cross-check was executed with GNU Octave 8.4.0 and recorded in `p4_octave_results.md`; native MATLAB/Simulink remains absent/unlicensed (P3 Simulink gap remains explicit, RISK-009).

