# Interface Control Document (ICD)

- **Document ID:** ICD-01-AHVA-001
- **Baseline:** P2 (2026-12-16)
- **Scope:** Logical interfaces between sensors, FCC, HSS, MMC, actuator/vehicle, GCS/datalink, operator, manual takeover/termination, and civil payload monitoring.

## 1. Scope and boundary statement

This ICD defines the unarmed civil/industrial hybrid VTOL aircraft interfaces. **No weapon, effector, SMS target-data, LAR/fire-envelope, targeting, or firing/activation interface is defined or permitted.** The only release path is the dedicated civil relief cargo-release interface (`IF-CARGO`), governed by ADR-0002: it requires a verified friendly drop zone, authenticated HITL two-step approval, release-envelope/occupancy/lock/health interlocks, and a physical safe/arm interlock. It is fail-closed and is not connected to or reusable for a weapon/effector.

## 2. Conventions

| Topic | Convention |
| :--- | :--- |
| Units | SI internally (m, s, rad, m/s, m/s², N, N·m, Pa, K, V, A); geodetic latitude/longitude in degrees; display UI may show degrees/feet/knots with explicit labels |
| Time | `*_timestamp_us` is a monotonic microsecond counter; logs use UTC ISO-8601 plus monotonic timestamp |
| Validity | Every periodic group has a `*.valid` flag, timestamp, and age/timeout check; invalid/stale data is rejected or isolated |
| Enums | Unknown/undefined values are rejected or mapped to an explicit `INVALID`/`UNKNOWN` state, never silently treated as nominal |
| Quality | Confidence/quality values are normalised `[0.0, 1.0]` unless stated otherwise |
| Rates/timeouts | Initial design values; final values are fixed in P8 timing analysis and verified in P9 HIL/SIL |
| Transport | FACE-aligned typed ports and ARINC 653 project-profile partition channels on the aircraft; MAVLink v2/ROS 2 status telemetry to GCS/monitor; encrypted datalink to GCS; no excluded interface exists |

## 3. Interface summary

| Interface group | Producer | Consumer | Initial rate / latency | Timeout / failure rule | Safety class |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `IF-SENS` | Sensor suite | `UoP-SENSOR-IO` | Sensor-specific (IMU 100–200 Hz; GNSS 5–20 Hz; perception 5–20 Hz) | Per-sensor timeout; mark invalid, isolate source, notify health | C1 |
| `IF-NAV` | `UoP-EST-NAV` | GNC, VEH, FMS, SIT, HMI, LOG | 50–100 Hz, latency ≤ 20 ms target | Invalid/stale estimate -> degraded/failsafe | C1 |
| `IF-FMS` | `UoP-FLIGHT-MGR` | GNC requests, LAND context, HMI, LOG | 5–20 Hz | Stale desired values rejected; FCC holds safe flight policy | C2 |
| `IF-GNC` | `UoP-GNC` | `UoP-IO-ACT`, LAND, HMI, LOG | 100–200 Hz | Invalid/low-quality outputs gated by HSS/safety gate | C1 |
| `IF-LAND` | `UoP-LAND` | `UoP-IO-ACT` (gear/flap/brake), GNC, HMI, LOG | 20–50 Hz | Invalid landing data -> go-around/divert or inhibit landing | C1 |
| `IF-ACT` | `UoP-IO-ACT` | Actuator controllers / vehicle | 100–200 Hz | Loss of valid command -> actuator controller safe state + HSS gate | C1 |
| `IF-MISSION` | `UoP-MISSION` | FMS, AUTONOMY, HMI, LOG | 5–10 Hz + event | Stale mission requests do not block safe flight/failsafe | C2 |
| `IF-AUT` | `UoP-AUTONOMY` | GNC/GATE, FAILSAFE, HMI, LOG | 10–20 Hz + event | Ambiguous authority -> safe state; countdown expiry executes default action | C2 |
| `IF-FAILSAFE` | `UoP-FAILSAFE` | GNC, LAND, MISSION, HMI, LOG | 10–20 Hz + event | Highest-priority action executed by FCC; logged | C1 |
| `IF-DLINK` | `UoP-DLINK` / GCS | MMC, FCC, HMI, LOG | 5–20 Hz | Age/health threshold triggers deterministic datalink-loss backup | C2 |
| `IF-HEALTH` | `UoP-HEALTH` / HSS | All UoPs, HMI, LOG | 20–50 Hz + event | Invalid/critical health gates outputs and triggers failsafe | C1 |
| `IF-HMI` | `UoP-HMI-GW` / operator | Operator / AUTONOMY / FCC | 5–10 Hz + event | Unvalidated/stale operator command rejected; confirmation shown | C2 |
| `IF-MAN` | Manual takeover/termination path | FCC/HSS output gate | Event / discrete | Highest priority; latched termination; deterministic safing | C1 |
| `IF-PAYLOAD` | Civil payload/cargo monitor | MMC/`UoP-PAYLOAD`, HMI | 1–5 Hz | Invalid/unknown lock or quality -> warning; no weapon/effector path | C3 |
| `IF-CARGO` | Drop-zone verifier, cargo release manager, dedicated actuator | FCC gate, MMC/HMI, LOG, cargo actuator | 5–10 Hz + event | Unknown/unverified/low-confidence zone, missing HITL, invalid envelope/lock/occupancy/health -> fail-closed inhibit | C1 |
| `IF-LOG` | `UoP-LOG` | Evidence storage / GCS | Event + 5–20 Hz telemetry | Timestamp/config hash/run metadata required; overrun counted | C3 |

## 4. `IF-SENS` — Sensor inputs to FCC

| Signal | Description | Unit / type | Range / enum | Initial rate | Producer -> consumer | Invalid/timeout behaviour |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `sens.timestamp_us` | Monotonic sensor frame timestamp | uint64 µs | ≥0 | Per frame | Sensors -> SENSOR-IO | Frame rejected if timestamp missing/stale |
| `sens.imu.valid` | IMU data validity | bool | 0/1 | 100–200 Hz | IMU -> SENSOR-IO | Timeout 20 ms -> invalid, estimator degrades |
| `sens.imu.specific_force_mps2` | Specific force, body axes | float32[3] m/s² | ±200 | 100–200 Hz | IMU -> SENSOR-IO | Saturation/range fault flagged |
| `sens.imu.angular_rate_rps` | Angular rate, body axes | float32[3] rad/s | ±20 | 100–200 Hz | IMU -> SENSOR-IO | Saturation/range fault flagged |
| `sens.gnss.valid` | GNSS/RTK solution validity | bool | 0/1 | 5–20 Hz | GNSS -> SENSOR-IO | Timeout 200 ms -> GNSS invalid; estimator degrades |
| `sens.gnss.lat_deg`, `sens.gnss.lon_deg` | Geodetic position | float64 deg | [-90,90], [-180,180] | 5–20 Hz | GNSS -> SENSOR-IO | Out-of-range rejected |
| `sens.gnss.alt_m` | Ellipsoid/mean-sea-level altitude (config-tagged) | float32 m | −500..15000 | 5–20 Hz | GNSS -> SENSOR-IO | Stale/invalid -> reject |
| `sens.gnss.vel_ned_mps` | Velocity, local NED | float32[3] m/s | ±100 | 5–20 Hz | GNSS -> SENSOR-IO | Stale -> reject |
| `sens.gnss.rtk_status` | RTK/fix quality | enum | NONE, SINGLE, FLOAT, FIXED, INVALID | 5–20 Hz | GNSS -> SENSOR-IO | Invalid -> GNSS-degraded mode |
| `sens.baro.alt_m` | Barometric altitude | float32 m | −500..15000 | 20–50 Hz | Barometer -> SENSOR-IO | Timeout 100 ms -> invalid |
| `sens.pitot.airspeed_mps` | Pitot/airspeed | float32 m/s | 0..80 | 20–50 Hz | Air-data -> SENSOR-IO | Timeout 100 ms -> invalid; air-data degraded |
| `sens.mag.field_uT` | Magnetic field, body axes | float32[3] µT | ±1000 | 20–50 Hz | Magnetometer -> SENSOR-IO | Timeout 100 ms -> invalid; heading degradation |
| `sens.camera.valid` | Civil camera frame/obstacle/visual-marker status | bool | 0/1 | 5–30 Hz | Camera -> SENSOR-IO | Timeout configured -> visual function degraded |
| `sens.lidar.obstacle_list` | Obstacle points/objects (range/bearing/elevation/quality) | structured array | Range 0..200 m (config) | 5–20 Hz | LiDAR -> SENSOR-IO | Stale -> exclude from avoidance picture |
| `sens.radar.obstacle_weather` | Weather/obstacle radar tracks | structured array | Config limits | 1–10 Hz | Radar -> SENSOR-IO | Stale -> exclude; display degraded |
| `sens.adsb.traffic_list` | ADS-B/Remote ID traffic tracks (ID, lat, lon, alt, velocity, quality) | structured array | Config limits | 1–5 Hz | Receiver -> SENSOR-IO | Stale track -> remove/flag in DAA picture |

## 5. `IF-NAV` — Fused navigation state

| Signal | Description | Unit / type | Range / enum | Initial rate | Producer -> consumer | Invalid/timeout behaviour |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `nav.valid` | Fused state validity | bool | 0/1 | 50–100 Hz | EST-NAV -> all | Invalid -> degraded/failsafe policy |
| `nav.mode` | Estimator mode | enum | NOMINAL, DEGRADED_GNSS, DEAD_RECKONING, INVALID | 50–100 Hz | EST-NAV -> HMI/FMS/AUT | INVALID -> failsafe consideration |
| `nav.timestamp_us` | State timestamp | uint64 µs | ≥0 | 50–100 Hz | EST-NAV -> all | Age checked by consumers |
| `nav.lat_deg`, `nav.lon_deg`, `nav.alt_m` | Position | deg, deg, m | Valid geodetic/altitude bounds | 50–100 Hz | EST-NAV -> FMS/SIT/LAND | Out-of-bounds/invalid rejected |
| `nav.vel_ned_mps` | Velocity, local NED | float32[3] m/s | ±120 | 50–100 Hz | EST-NAV -> FMS/GNC | Stale/invalid -> degraded |
| `nav.att_quat` | Body-to-NED attitude quaternion (w,x,y,z) | float32[4] | Unit norm | 50–100 Hz | EST-NAV -> GNC | Norm/range check; invalid -> degraded |
| `nav.covariance` | Position/velocity/attitude covariance block or compressed representation | float32 array | Positive semi-definite check | 50–100 Hz | EST-NAV -> AUT/HMI | Invalid covariance -> confidence index 0/INVALID |
| `nav.position_uncertainty_m` | Bounded position uncertainty indicator | float32 m | 0..1000 | 50–100 Hz | EST-NAV -> AUT/HMI/LAND | Invalid -> max uncertainty |
| `nav.confidence_index` | Normalised confidence/uncertainty index | float32 | 0.0..1.0 (1 = high confidence) | 50–100 Hz | EST-NAV -> AUT/HMI | Invalid -> 0.0 / degraded |
| `nav.heading_rad` | Heading (NED yaw) | float32 rad | [-π, π] | 50–100 Hz | EST-NAV -> GNC/FMS | Invalid -> mode restriction |

## 6. `IF-FMS` — Flight-management outputs

| Signal | Description | Unit / type | Range / enum | Initial rate | Producer -> consumer | Invalid/timeout behaviour |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `fms.valid` | Flight-management output validity | bool | 0/1 | 5–20 Hz | FLIGHT-MGR -> GNC/HMI | Timeout 500 ms -> FCC holds safe flight policy |
| `fms.leg_id` | Active leg identifier | uint32/string ID | Valid route leg | 5–20 Hz | FLIGHT-MGR -> HMI/MISSION | Invalid -> no leg tracking; hold/replan |
| `fms.cross_track_m` | Cross-track error (signed) | float32 m | ±10000 | 5–20 Hz | FLIGHT-MGR -> HMI/GNC | Invalid -> guidance degradation |
| `fms.heading_error_rad` | Desired-minus-current heading error | float32 rad | [-π, π] | 5–20 Hz | FLIGHT-MGR -> HMI/GNC | Invalid -> no heading guidance |
| `fms.eta_deviation_s` | 4D ETA deviation (signed) | float32 s | ±3600 | 5–20 Hz | FLIGHT-MGR -> HMI/MISSION | Invalid -> ETA monitoring degraded; replan request |
| `fms.desired_alt_m` | Desired altitude | float32 m | Config envelope | 5–20 Hz | FLIGHT-MGR -> GNC | Out-of-envelope limited/rejected by FCC |
| `fms.desired_airspeed_mps` | Desired airspeed | float32 m/s | Config envelope | 5–20 Hz | FLIGHT-MGR -> GNC | Out-of-envelope limited/rejected by FCC |
| `fms.trim_state` | Trim/configuration state | enum/struct | Config-defined | 5–20 Hz | FLIGHT-MGR -> GNC/HMI | Invalid -> default trim/attitude protection |
| `fms.envelope_flags` | Envelope/protection flags bitmask | bitfield | Defined in §15 | 5–20 Hz | FLIGHT-MGR -> GNC/HMI | Unknown/invalid -> protection active |
| `fms.energy_range_m` | Estimated remaining range | float32 m | ≥0 | 1–10 Hz | FLIGHT-MGR -> AUTONOMY/FAILSAFE/HMI | Invalid -> conservative reserve/failsafe |
| `fms.reserve_margin` | Energy/fuel reserve margin | float32 (fraction or Wh) | Config units | 1–10 Hz | FLIGHT-MGR -> AUTONOMY/FAILSAFE/HMI | Invalid -> assume reserve breached |
| `fms.wind_comp_status` | Wind/density compensation status | enum | NOMINAL, CORRECTING, SATURATED, INVALID | 1–10 Hz | FLIGHT-MGR -> HMI | INVALID -> conservative energy/wind handling |
| `fms.geofence_status` | Geofence/altitude-corridor compliance | enum | INSIDE, PREDICTED_BREACH, BREACH, INVALID | 5–20 Hz | FLIGHT-MGR/AVOID -> FCC gate/HMI | INVALID -> conservative containment/hold |

## 7. `IF-GNC` and `IF-LAND` — Guidance, control, and landing outputs

| Signal | Description | Unit / type | Range / enum | Initial rate | Producer -> consumer | Invalid/timeout behaviour |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `gnc.valid` | Guidance/control output validity | bool | 0/1 | 100–200 Hz | GNC -> IO-ACT | Timeout 50 ms -> HSS gates outputs to safe state |
| `gnc.mode` | Active guidance/control mode | enum | STANDBY, HOVER, TRANSITION_TO_WING, WING, TRANSITION_TO_HOVER, APPROACH, GO_AROUND, EMERGENCY, MANUAL, INVALID | 100–200 Hz | GNC -> IO-ACT/LAND/HMI | INVALID -> safe mode per FCC policy |
| `gnc.cmd_roll_rad`, `gnc.cmd_pitch_rad` | Attitude commands | float32 rad | Config limits | 100–200 Hz | GNC -> IO-ACT | Out-of-limit -> envelope-limited; invalid -> safe state |
| `gnc.cmd_yaw_rate_rps` | Yaw-rate command | float32 rad/s | Config limits | 100–200 Hz | GNC -> IO-ACT | Out-of-limit -> limited |
| `gnc.cmd_airspeed_mps` | Airspeed command | float32 m/s | Config envelope | 100–200 Hz | GNC -> IO-ACT/HMI | Out-of-envelope -> limited/rejected |
| `gnc.cmd_thrust_norm`, `gnc.cmd_vtol_thrust_norm`, `gnc.cmd_tilt_rad` | Propulsion/VTOL/tilt commands | float32 normalised/rad | 0..1, config tilt limits | 100–200 Hz | GNC -> IO-ACT | Out-of-limit -> limited; invalid -> safe state |
| `gnc.envelope_limited` | Envelope protection active flag | bool + bitmask | 0/1, reason bits | 100–200 Hz | GNC -> HMI/LOG | Set conservative if unknown |
| `gnc.transition_state` | Hybrid transition state | enum | NONE, TRANSITION_TO_WING, WING, TRANSITION_TO_HOVER, ABORT_TO_HOVER, INVALID | 100–200 Hz | GNC -> VEH/HMI | Abort/hold safe state |
| `land.valid` | Landing-manager output validity | bool | 0/1 | 20–50 Hz | LAND -> IO-ACT/HMI | Invalid -> inhibit landing, go-around/divert consideration |
| `land.site_id` | Selected landing/vertiport site | string/ID | Valid configured site | 20–50 Hz | LAND -> HMI/LOG | Invalid -> no landing clearance |
| `land.align_error_m`, `land.glide_slope_dev_rad` | Pad alignment and glide-slope deviation | float32 m, rad | Config limits | 20–50 Hz | LAND -> GNC/HMI | Out-of-limit -> go-around/divert |
| `land.precision_lock` | RTK/visual-marker precision lock | enum | NONE, RTK, VISUAL, COMBINED, INVALID | 20–50 Hz | LAND -> HMI/FAILSAFE | Not locked -> landing prohibited/abort |
| `land.pad_occupancy` | Pad occupancy/obstacle scan status | enum | CLEAR, OCCUPIED, UNKNOWN | 20–50 Hz | LAND -> HMI/FAILSAFE | UNKNOWN/OCCUPIED -> go-around/divert |
| `land.obstacle_clear` | Landing-area obstacle clearance | bool | 0/1 | 20–50 Hz | LAND -> HMI/FAILSAFE | False/unknown -> go-around/divert |
| `land.wind_limit_ok` | Wind/gust limit status | bool | 0/1 | 20–50 Hz | LAND -> HMI/FAILSAFE | False -> hold/go-around/divert |
| `land.landing_score` | Landing confidence/score | float32 | 0.0..1.0 | 20–50 Hz | LAND -> HMI/FAILSAFE | Invalid -> below threshold (no landing) |
| `land.gear_cmd`, `land.flap_cmd`, `land.brake_cmd` | Gear/flap/brake commands | enum/normalised | Config-defined | 20–50 Hz | LAND -> IO-ACT | Invalid -> configured landing-configuration default |
| `land.go_around` | Go-around command/flag | bool + reason code | 0/1, enum | 20–50 Hz | LAND -> GNC/HMI | Timeout -> go-around per FCC policy |
| `land.divert_site_id` | Divert site selection | string/ID | Valid configured alternate | Event | LAND -> HMI/FMS | Invalid -> no divert; hold/RTB/failsafe |
| `land.touchdown_telemetry` | Touchdown summary (time, position, vertical speed, attitude, score) | struct | Physical bounds | Event | LAND -> LOG/HMI | Invalid -> flag incomplete evidence |

## 8. `IF-ACT` — Actuator/vehicle commands

| Signal | Description | Unit / type | Range / enum | Initial rate | Producer -> consumer | Invalid/timeout behaviour |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `act.valid` | Actuator command frame valid | bool | 0/1 | 100–200 Hz | IO-ACT -> actuator controllers | Loss -> safe actuator state, HSS gate/flag |
| `act.surface_aileron_rad`, `act.surface_elevator_rad`, `act.surface_rudder_rad` | Control-surface commands | float32 rad | Mechanical limits | 100–200 Hz | IO-ACT -> actuators | Out-of-limit -> clamped; invalid -> safe position |
| `act.prop_thrust_norm`, `act.vtol_thrust_norm` | Propulsion/VTOL thrust commands | float32 | 0..1 per configured actuator | 100–200 Hz | IO-ACT -> propulsion controllers | Loss -> idle/safe state per configuration |
| `act.tilt_rad` | Tilt/transition actuator commands | float32 rad | Mechanical limits | 100–200 Hz | IO-ACT -> tilt actuators | Out-of-limit -> clamped; invalid -> safe/hold state |
| `act.gear_cmd`, `act.flap_cmd`, `act.brake_cmd` | Landing configuration commands | enum/normalised | Config-defined | 20–50 Hz | IO-ACT -> actuator controllers | Invalid -> configured default; feedback checked |
| `act.feedback` | Actuator position/status feedback | struct | Physical bounds | 50–100 Hz | Actuators -> HEALTH/GNC | Missing -> actuator fault, degrade |

## 9. `IF-CARGO` — Civil relief cargo release and friendly drop zone

| Signal | Description | Unit / type | Range / enum | Initial rate | Producer -> consumer | Invalid/timeout behaviour |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `cargo.site_id` | Pre-briefed friendly relief drop-zone/site ID | string/ID | Configured friendly site | Event / on zone change | DROPZONE/CARGO -> HMI/LOG | Unknown/mismatch -> not friendly; release inhibited |
| `dropzone.valid` | Drop-zone verification data validity | bool | 0/1 | 1–10 Hz | DROPZONE -> CARGO/HMI | False -> fail-closed inhibit; hold/replan/RTB |
| `dropzone.friendly_confidence` | Combined friendly-zone confidence from RTK, marker, and operator confirmation | float32 | 0.0..1.0 | 1–10 Hz | DROPZONE -> CARGO/HMI | Below threshold or invalid -> not friendly; inhibit |
| `dropzone.rtk_within_zone` | RTK position inside configured drop-zone boundary | bool | 0/1 | 5–10 Hz | DROPZONE -> CARGO/HMI | False/unknown -> inhibit |
| `dropzone.marker_id`, `dropzone.marker_quality` | Friendly visual fiducial/marker identity and detection quality | string, float32 | Configured marker ID; 0.0..1.0 | 1–10 Hz | Camera/DROPZONE -> CARGO/HMI | Missing/mismatch/low quality -> not friendly; inhibit |
| `dropzone.occupancy_clear` | Drop-area occupancy/obstacle/safety scan result | enum | CLEAR, OCCUPIED, UNKNOWN | 1–10 Hz | DROPZONE -> CARGO/HMI | UNKNOWN/OCCUPIED -> inhibit; hold/abort release |
| `dropzone.operator_confirmed` | Operator has visually/telemetrically confirmed friendly zone identity and clear area | bool + operator/approval ID | 0/1 | Event | HMI-GW/operator -> DROPZONE/CARGO | False/expired -> inhibit; release not armed |
| `dropzone.release_envelope_ok` | Current phase/altitude/speed/wind inside configured relief-release envelope | bool + reason bits | Config limits | 5–10 Hz | FMS/CARGO -> HMI | False/unknown -> inhibit; hold or go-around |
| `cargo.mass_kg`, `cargo.cg_offset_m` | Relief cargo mass and CG offset relative to reference | float32 kg, float32 m (3-axis or longitudinal) | Config limits | 1–5 Hz | PAYLOAD/CARGO -> FMS/GNC/LOG | Invalid/out-of-limit -> arming/release inhibited |
| `cargo.lock_state`, `cargo.lock_valid` | Cargo latch/lock state and validity | enum + bool | LOCKED, UNLOCKED, UNKNOWN, FAULT | 1–5 Hz | PAYLOAD/CARGO -> CARGO/HMI | UNKNOWN/FAULT -> release inhibited; safe flight policy |
| `cargo.safe_arm_state` | Physical/ground safe-arm interlock state | enum | SAFE_LOCKED, ARMED, INHIBITED, FAULT | Per cycle/event | CARGO/MT -> FCC gate/HMI | Not ARMED or unknown -> release inhibited |
| `cargo.release_approval_valid`, `cargo.release_approval_id` | Authenticated HITL two-step release approval state and ID | bool + ID | Single-use approval | Event | AUTONOMY/GCS -> CARGO/FCC gate | Missing/expired/replayed -> inhibit; release not issued |
| `cargo.release_inhibit_reason` | Bitfield/list of active release inhibits | bitfield/list | Defined in P3/P7 fault catalogue | Event/5–10 Hz | CARGO -> HMI/LOG | Unknown inhibit -> treat as inhibited |
| `cargo.release_command` | Dedicated civil cargo-release actuator command | enum/bool | RELEASE or INHIBIT (edge/event) | Event | FCC gate/CARGO -> cargo actuator | Any missing interlock/auth -> INHIBIT; actuator defaults safe/locked |
| `cargo.release_feedback` | Release-actuator position/latch/release confirmation | enum/struct | LOCKED, RELEASED, MOVING, FAULT, UNKNOWN | 5–10 Hz | Cargo actuator -> CARGO/FCC/LOG | No confirmation/path mismatch -> fault; latch state; no second attempt |
| `cargo.release_status` | Cargo release state-machine state | enum | SAFE_LOCKED, ARMED_WAIT_ZONE, ZONE_VERIFIED, APPROVAL_PENDING, RELEASE_READY, RELEASED, INHIBITED, FAULT_LATCHED | 5–10 Hz + event | CARGO -> HMI/LOG | Unknown/FAULT_LATCHED -> inhibit and log |
| `cargo.post_release_mass_kg`, `cargo.post_release_cg_m` | Updated mass/CG after confirmed release | float32 kg, m | Config limits | Event / 5–10 Hz | CARGO -> FMS/GNC/LOG | Missing after RELEASED -> conservative flight envelope, hold/land |
| `cargo.release_telemetry` | Release event summary (time, site ID, confidence, approval ID, envelope, feedback, mass/CG) | struct | Evidence record | Event | CARGO -> LOG/GCS | Missing fields -> release evidence incomplete; safety review required |

## 10. `IF-MISSION`, `IF-AUT`, `IF-FAILSAFE`

| Signal | Description | Unit / type | Range / enum | Initial rate | Producer -> consumer | Invalid/timeout behaviour |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `mission.phase` | Active flight/mission phase | enum | GROUND, PREFLIGHT, TAKEOFF_VTOL, TRANSITION_TO_WING, CRUISE, MISSION, LOITER, HOVER, CARGO_RELEASE, TRANSITION_TO_HOVER, APPROACH, LANDING, GO_AROUND, DIVERT, RTB, EMERGENCY_LAND, TERMINATED | 5–10 Hz + event | MISSION -> all/HMI | Invalid -> hold/safe policy; phase change requires FCC concurrence |
| `mission.active_task_id`, `mission.task_priority_list` | Active sub-task and priority list | ID/list | Configured tasks | 5–10 Hz | MISSION -> HMI/FMS | Invalid -> no new task; keep safe flight |
| `mission.sensor_allocation` | Allocated sensor resources | struct | Configured resources | Event | MISSION -> HMI/LOG | Invalid -> default allocation, notify |
| `mission.fleet_sharing_status` | Civil unarmed multi-platform task-sharing status | enum/struct | NOMINAL, DEGRADED, UNAVAILABLE | Event/1 Hz | MISSION -> HMI/LOG | UNAVAILABLE -> operate standalone; no safety impact |
| `aut.level` | Autonomy level | enum | MANUAL, ASSISTED, SUPERVISED, AUTONOMOUS, INVALID | 10–20 Hz | AUTONOMY -> HMI/FCC gate | INVALID -> no autonomous command; hold/safe state |
| `aut.authority_mode` | Human authority mode | enum | HITL, HOTL, MANUAL_TAKEOVER, INVALID | 10–20 Hz | AUTONOMY/FCC -> HMI/all | INVALID/ambiguous -> safe state; manual takeover priority |
| `aut.authority_holder` | Current authority holder/role | enum/ID | OPERATOR, FCC_MANUAL, TEST_CONDUCTOR | 10–20 Hz | AUTONOMY -> HMI/LOG | Invalid -> no approval acceptance |
| `aut.transfer_state` | Authority transfer/reclaim progress | enum | NONE, REQUESTED, GRANTED, REJECTED, TIMED_OUT | Event | AUTONOMY -> HMI/LOG | TIMED_OUT -> retain prior safe authority; log |
| `aut.approval_pending`, `aut.approval_id`, `aut.approval_action` | Pending HITL approval gate details | bool/ID/enum | Config action list | Event | AUTONOMY -> HMI/FCC | Missing/invalid -> default action at timeout |
| `aut.countdown_s` | Remaining operator intervention/approval time | float32 s | 0..configured max | 10 Hz | AUTONOMY -> HMI | Timeout -> execute `aut.default_action` |
| `aut.default_action` | Action on countdown expiry | enum | HOLD, RTB, LAND_PREAPPROVED, GO_AROUND, ABORT | Event | AUTONOMY/FAILSAFE -> HMI/FCC | Invalid -> HOLD/RTB conservative policy |
| `aut.rule_warning` | Safety/operational-rule violation warning | enum/bitfield + text code | NOMINAL, WARNING, VIOLATION | Event/10 Hz | AUTONOMY -> HMI/LOG | Invalid -> warning displayed |
| `failsafe.active` | Failsafe action active | bool | 0/1 | 10–20 Hz + event | FAILSAFE -> all | Missing -> FCC default safe state |
| `failsafe.trigger_source` | Highest-priority active trigger | enum/bitfield | DATALINK, ENERGY, WEATHER, GEOFENCE, HEALTH, OPERATOR, LANDING, TEST_TERMINATION | Event | FAILSAFE -> HMI/LOG | Unknown -> treat as critical |
| `failsafe.action` | Executing safe action | enum | NONE, HOLD, RTB, DIVERT, LAND_PREAPPROVED, GO_AROUND, EMERGENCY_LAND, TERMINATE | 10–20 Hz | FAILSAFE -> GNC/LAND/HMI | Invalid -> lowest-risk safe action; log |
| `failsafe.backup_site_id` | Selected backup/landing site | ID | Configured site | Event | FAILSAFE -> HMI/LOG | Invalid -> hold/RTB; no invalid landing target |

## 11. `IF-DLINK`, `IF-HEALTH`, `IF-MAN`

| Signal | Description | Unit / type | Range / enum | Initial rate | Producer -> consumer | Invalid/timeout behaviour |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `datalink.valid` | GCS datalink availability | bool | 0/1 | 5–20 Hz | DLINK -> HMI/FAILSAFE | Invalid for configured timeout -> datalink-loss backup plan |
| `datalink.health_score` | GCS link-health score | float32 | 0.0..1.0 | 5–20 Hz | DLINK -> HMI/FAILSAFE | Invalid -> treat as 0; link-loss timer runs |
| `datalink.age_s` | Time since last valid authenticated GCS frame | float32 s | ≥0 | 5–20 Hz | DLINK -> FAILSAFE/HMI | Exceeds threshold -> failsafe trigger |
| `datalink.auth_status` | Last command/config authentication result | enum | AUTHENTICATED, REJECTED, STALE, UNAVAILABLE | Per frame | SECURITY/DLINK -> FCC/HMI/LOG | REJECTED/STALE -> command rejected and logged |
| `health.overall` | Overall aircraft health | enum | NOMINAL, DEGRADED, CRITICAL, INVALID | 20–50 Hz | HEALTH -> all | Invalid/CRITICAL -> HSS gate/failsafe |
| `health.sensor_faults`, `health.actuator_faults` | Active sensor/actuator fault sets | bitfield/list | Defined fault IDs | 20–50 Hz + event | HEALTH -> all | Unknown fault -> conservative handling |
| `health.power_state` | Power/energy health state | enum/struct | NOMINAL, LOW, CRITICAL, INVALID | 1–10 Hz | HEALTH -> FAILSAFE/HMI | CRITICAL/INVALID -> reserve/landing policy |
| `health.config_valid` | Configuration/mass-CG validation result | bool + reason | 0/1 | Startup/on change | CONFIG -> FCC/HMI | False -> arming/take-off inhibited |
| `health.heartbeat` | Component heartbeat for deadline monitoring | counter | Monotonic | Per task | UoPs -> HSS | Missing -> deadline miss/fault, gate outputs |
| `hss.watchdog_ok`, `hss.gate_ok` | HSS watchdog and output-gate status | bool | 0/1 | Per control cycle | HSS -> IO-ACT | False -> actuator safe state; latched until reset |
| `man.takeover_switch` | Physical manual-takeover discrete (test/emergency) | discrete | ENGAGED / RELEASED | Event / discrete | MT -> FCC/HSS | Loss/unknown -> treated as not safe for flight/test |
| `man.terminate_request` | Test flight-termination command | discrete + auth | REQUESTED / CLEARED | Event | MT/test conductor -> FCC/HSS | Missing feedback -> verify on bench; never assume armed |
| `man.feedback` | Takeover/termination state and actuator safing feedback | struct | Latched/cleared state | Event/10 Hz | FCC/HSS -> HMI/LOG | Invalid -> block test until resolved |

## 12. `IF-HMI`, `IF-PAYLOAD`, `IF-LOG`

| Signal | Description | Unit / type | Range / enum | Initial rate | Producer -> consumer | Invalid/timeout behaviour |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `hmi.alert.id`, `hmi.alert.code`, `hmi.alert.severity`, `hmi.alert.timestamp_us` | Prioritised operator alert | ID/string/enum/time | INFO, CAUTION, WARNING, CRITICAL | Event/target ≤ 200 ms display | HMI-GW -> GCS | Critical alert loss -> link-health warning and local backup indication |
| `hmi.alert.ack_required` | Whether operator acknowledgement is required | bool | 0/1 | Event | HMI-GW -> GCS | Unacknowledged critical alert repeated/prioritised |
| `cmd.override_request`, `cmd.rtb_request`, `cmd.termination_request` | Operator command requests from GCS | enum + cmd ID + nonce | Authenticated via `sec.*` | Event | GCS -> AUTONOMY/FCC | Rejected if unauthenticated/stale/out-of-authority; logged |
| `cmd.confirmation` | Operator confirmation for critical commands | ID + action + timestamp | Two-action rule | Event | GCS -> HMI-GW/FCC | Missing confirmation -> command not executed |
| `payload.data_quality` | Civil camera/LiDAR payload data quality indicator | float32 | 0.0..1.0 per payload (config) | 1–5 Hz | PAYLOAD -> HMI/MISSION | Invalid -> quality 0/warning; mission impact assessed |
| `payload.cargo_lock_state` | Cargo-lock state | enum | LOCKED, UNLOCKED, UNKNOWN, FAULT | 1–5 Hz | PAYLOAD -> HMI/MISSION | UNKNOWN/FAULT -> warning; take-off/landing policy check |
| `payload.cargo_lock_valid` | Cargo-lock status validity | bool | 0/1 | 1–5 Hz | PAYLOAD -> HMI/MISSION | False -> treat as unknown; release inhibited; no weapon/effector path |
| `log.event_id`, `log.timestamp_utc`, `log.source`, `log.code`, `log.severity` | Structured event record | ID/ISO-8601/time/string/enum | Defined event catalogue | Event | All UoPs -> LOG/GCS | Buffer overrun counted/reported; critical events prioritised |
| `log.config_hash`, `log.run_id`, `log.seed` | Configuration/run provenance | hash/string/uint64 | Versioned | Run/event | CONFIG/LOG -> GCS evidence | Missing provenance -> test report marked incomplete |

## 13. `fms.envelope_flags` bitmask (initial definition)

| Bit | Flag | Meaning |
| :--- | :--- | :--- |
| 0 | `OVERSPEED` | Airspeed envelope protection active |
| 1 | `STALL_MARGIN` | Low-speed/stall-margin protection active |
| 2 | `ALTITUDE_LIMIT` | Altitude limit protection active |
| 3 | `ATTITUDE_LIMIT` | Attitude limit protection active |
| 4 | `LOAD_FACTOR_LIMIT` | Load-factor protection active |
| 5 | `TRANSITION_CORRIDOR` | Transition-corridor protection active |
| 6 | `ACTUATOR_SATURATION` | Actuator saturation/limit active |
| 7 | `GEOFENCE_CONTAINMENT` | Geofence/altitude-corridor containment request/active |

Unknown bits are treated as an active protection condition until validated.

## 14. Safety and excluded-interface checks

- The ICD contains no weapon, effector, SMS, LAR, targeting, or firing/activation signals.
- The only release command is `cargo.release_command` for the dedicated civil relief cargo actuator; it is fail-closed and requires `dropzone.friendly_confidence` above threshold, `dropzone.operator_confirmed`, `cargo.release_approval_valid`, valid release envelope/occupancy/lock/mass-CG/health, and `cargo.safe_arm_state == ARMED`.
- Unknown, stale, mismatched, or low-confidence friendly-zone data never counts as friendly; release is inhibited.
- Operator commands require authentication and confirmation per `IF-HMI`/`IF-MAN` and are rejected if stale/invalid.
- Manual takeover and flight termination override mission/autonomy requests through the FCC/HSS output gate.
- ICD changes require impact review against traceability, safety requirements, ADR-0001, and ADR-0002.
