# Failure Mode and Effects Analysis (FMEA)

This is a lightweight design-review FMEA for the ten research prototypes. It complements
the [risk register](risk_register.md) and must be revisited after any hardware, sensor,
firmware, or guidance change. Severity (`S`), occurrence (`O`), and detection (`D`) use a
1–5 scale; `RPN = S × O × D`.

## 1. Project 01 — IBVS UAV / inert payload

| ID | Failure mode | Effects | S | O | D | RPN | Detection / mitigation | Verification |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| U-01 | Stale or missing altitude telemetry | Payload could arm at wrong height | 5 | 3 | 2 | 30 | `PayloadPolicy` requires `altitude_valid`; no arm on missing data; force SAFE on exit | Unit + bench |
| U-02 | Target lost during terminal dive | Dive continues toward stale aim point | 5 | 3 | 2 | 30 | Mission returns to SEARCH; payload SAFE; no terminal transition without target | Unit + SITL |
| U-03 | Guidance command exceeds safe vertical/yaw limit | Airframe upset / loss of control | 5 | 3 | 1 | 15 | Pure guidance clamps plus flight-controller limits | Unit + SITL |
| U-04 | False positive on person/vehicle | Unintended terminal behavior | 5 | 3 | 3 | 45 | COCO allow-list, confidence threshold, target-loss safe state, operator supervision | Replay + field review |
| U-05 | MAVLink link loss | Uncommanded behavior or no RTL | 5 | 2 | 2 | 20 | ArduPilot failsafe, RTL on exit, payload SAFE on shutdown | SITL + bench |
| U-06 | Servo endpoint or linkage error | Payload arms when mechanically unsafe | 5 | 2 | 2 | 20 | 1100/1900 µs limits, initial SAFE command, disconnected payload for bench | Bench required |
| U-07 | Mission state transition error | Guidance/payload enter inconsistent state | 4 | 2 | 2 | 16 | Explicit transition graph; invalid transitions raise; entry point commands RTL | Unit |

## 2. Project 02 — Helmet C-UAS net launcher

| ID | Failure mode | Effects | S | O | D | RPN | Detection / mitigation | Verification |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| H-01 | Single-frame area spike | False trigger on noise | 5 | 3 | 2 | 30 | Four-frame looming window and ratio threshold; reset on target loss | Unit + replay |
| H-02 | Stale ToF reading | False close-range trigger | 5 | 3 | 2 | 30 | 300 ms freshness gate; closing speed zeroed; trigger blocked | Unit + replay |
| H-03 | Slow pedestrian passes ROI | Unintended launch near people | 5 | 2 | 2 | 20 | Minimum closing speed and TTC gates; physical Safe/Arm switch | Replay + bench |
| H-04 | Servo endpoint/linkage failure | Valve stuck open or no fire | 5 | 2 | 3 | 30 | Safe duty at boot, pulse measurement, cartridge removed for bench | Bench required |
| H-05 | ToF I²C loss | No range data; trigger should block | 4 | 3 | 1 | 12 | Missing distance never passes trigger; operator sees no-range status | Unit + bench |
| H-06 | Fire command repeated | Double discharge / mechanism damage | 5 | 2 | 1 | 10 | Launcher state machine fire-once; `fired` gate in evaluator | Unit |
| H-07 | CO₂ cartridge/valve mechanical failure | Injury or uncontrolled discharge | 5 | 2 | 3 | 30 | Mechanical guard, pressure-rated parts, cartridge removed for bench, no live testing near people | Engineering/bench review |
| H-08 | Camera vibration/rolling shutter | Looming distortion or missed target | 4 | 3 | 3 | 36 | Global-shutter camera, replay clips, mounting stiffness review | Replay + bench |

## 3. Project 03 — Autonomous Ground Patrol UGV

| ID | Failure mode | Effects | S | O | D | RPN | Detection / mitigation | Verification |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| G-01 | Missing, stale, or invalid forward-range sample | UGV drives into an obstacle | 5 | 3 | 2 | 30 | Obstacle guard starts blocked; missing/stale/future/invalid samples block; clear requires fresh sample past 1.2 m | Unit + simulation; bench required |
| G-02 | Range sensor noise near stop threshold | Stop/start chatter | 3 | 3 | 2 | 18 | Stop 0.8 m / clear 1.2 m hysteresis | Unit |
| G-03 | Telemetry loss, stale pose, or future timestamp | Guidance uses invalid state | 5 | 2 | 2 | 20 | Ordered safety gate checks missing/future/stale before command; stops and enters `SAFE` | Unit + simulation; bench required |
| G-04 | Low battery or excessive tilt | Loss of control or motor brownout | 4 | 2 | 2 | 16 | Battery/tilt thresholds in safety gate; stop and `SAFE`; bench scaling check | Unit + simulation; bench required |
| G-05 | Geofence breach or runaway patrol | Vehicle leaves the test area | 5 | 2 | 2 | 20 | Circular geofence gate; route return state; step-limit and supervisor safe exits | Unit + simulation; bench required |
| G-06 | Serial link loss or malformed frame | Motors hold last command | 5 | 2 | 3 | 30 | Host clears frame and stops; `finally` sends `S`; firmware watchdog is required but not included | Fake-transport tests; firmware + bench required |
| G-07 | Wheel sign/scale error | Vehicle drives in the wrong direction | 4 | 3 | 2 | 24 | Differential mix/clamp; mm/s protocol; raised-wheel direction check | Unit; bench required |
| G-08 | Kinematic simulation treated as physical validation | Unsafe confidence / field incident | 5 | 2 | 2 | 20 | `sim` evidence label, explicit summary note, checklist, docs distinguish ideal plant from hardware | Tests + review; bench required |

## 4. Project 04 — Passive RF Perimeter Fusion Network

| ID | Failure mode | Effects | S | O | D | RPN | Detection / mitigation | Verification |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| P4-01 | Stale, future, missing, or invalid bearing measurement | Stale track or false alert | 4 | 3 | 2 | 24 | Gate rejects invalid clock/unknown sensor/future/stale/sigma/quality with reasons; health monitor marks nodes stale/unknown; tracks coast/lost; no new alert | Unit + simulation |
| P4-02 | Outlier or biased bearing pulls triangulated position | Track/alert displaced from true emitter | 4 | 3 | 2 | 24 | Pair-hypothesis Huber loss selection, Huber-weighted Gauss-Newton, residual inlier gate, covariance/uncertainty limit | Unit/property; RF bench required |
| P4-03 | Coincident/short baseline or parallel ray geometry produces bad fix | Large or ambiguous position error | 4 | 2 | 1 | 8 | Distinct-sensor/baseline checks; matrix condition/eigenvalue geometry gate; `FusionError` fails closed; no update/creation | Unit |
| P4-04 | Cross-target bearing pairing creates ghost track | False target/alert | 4 | 3 | 2 | 24 | New candidates scored by multi-sensor support; three-sensor default simulation resolves two emitters; two-sensor persistent-emitter ambiguity documented | Unit + simulation; RF bench review required |
| P4-05 | Alert raised on tentative, coasting, or high-uncertainty track | False alarm/response | 3 | 3 | 2 | 18 | `evaluate_perimeter` returns UNKNOWN unless confirmed/fresh/bounded uncertainty; uncertainty margin; confirmation hits; clear hysteresis | Unit + simulation |
| P4-06 | Malformed, spoofed, or replayed UDP datagram | Corrupted fusion or injection | 4 | 3 | 2 | 24 | Bounded strict JSON parser, unknown-key rejection, local sensor registry, datagram budget, decode-error events; authentication/replay protection absent and documented | Fake-socket tests; network threat-model review required |
| P4-07 | UDP bind/receive/close failure or stalled supervisor | Stale processing or unhandled exception | 4 | 2 | 2 | 16 | `HardwareIOError` raised; entry point returns nonzero and closes socket/sink in `finally`; supervisor fault ends `DEGRADED` and suppresses new alerts | Fake-socket + unit tests; bench required |
| P4-08 | Receive-only software accidentally gains transmit or effector path | Legal/spectrum interference or unsafe action | 5 | 1 | 1 | 5 | Passive-only scope; no send/effector API; architecture test rejects send calls and socket imports outside lazy gateway; legal/spectrum review before hardware | Architecture test + code review |
| P4-09 | Simulation/fake-socket output treated as RF hardware/field evidence | Unsafe confidence in unvalidated capability | 4 | 2 | 2 | 16 | `sim`/`bench`/`field` evidence labels, summary note, README and receive-only checklist; no RF front end/antenna/clock/field validation claimed | Tests + documentation review; RF bench required |

## 5. Project 05 — Navigation Integrity and GNSS Fault-Exclusion Monitor

| ID | Failure mode | Effects | S | O | D | RPN | Detection / mitigation | Verification |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| N-01 | Stale, future, unknown, wrong-kind, or badly scaled GNSS/odometry sample enters fusion | Corrupted navigation state or overconfident trust | 4 | 3 | 1 | 12 | Deterministic pre-filter measurement gate with stable reasons; finite validation; genuine registry/kind checks; accepted-sample health only | Unit + property tests |
| N-02 | GNSS step bias or odometry fault is not excluded quickly enough | Estimate pulled off truth before fault declaration | 4 | 3 | 2 | 24 | Innovation/Mahalanobis gate; consecutive-reject declaration; quarantine until recovery streak; step-fault simulation | Unit + simulation; receiver bench calibration required |
| N-03 | Healthy source falsely excluded or oscillates across fault/recovery thresholds | Unnecessary degraded mode or chatter | 3 | 3 | 2 | 18 | Configurable gate, declaration threshold, recovery hits; quarantine hysteresis; clear-mode events; recovery simulation | Unit + simulation; tuning against real noise pending |
| N-04 | Singular/non-finite innovation covariance or excessive filter growth produces overconfident state | Unsafe trust in invalid navigation estimate | 5 | 1 | 1 | 5 | Bounded dt, Joseph-form updates, finite/singularity checks, position-std/protection limits, latched `UNTRUSTED`, explicit reset | Unit + property tests |
| N-05 | Prolonged GNSS outage with odometry updates masks drift and dead reckoning is mistaken for trusted navigation | Unrecognized divergence | 5 | 3 | 2 | 30 | Absolute-staleness and protection-level degradation; dead-reckoning flag; fail-closed `UNTRUSTED` latch and scenario stop; simulation demonstrates combined outage | Unit + simulation; bench/flight review required |
| N-06 | Stale/faulted supervisor is not honored before a scan or final mode misreports it | Monitoring continues with untrusted input | 4 | 2 | 1 | 8 | Scenario checks supervisor each step; supervisor fault produces final `DEGRADED` precedence; `UNTRUSTED` stops loop; no output interface to safe | Unit + scenario tests |
| N-07 | Planar simulation is mistaken for receiver/bench/field or certified navigation integrity evidence | Unsafe confidence / operational use | 5 | 2 | 2 | 20 | `sim` evidence label, explicit summary non-hardware note, README/checklist boundary, no hardware/capture included | Tests + documentation review; bench required |
| N-08 | Read-only monitor is connected to controls or used for real GNSS interference | Unsafe command loop or illegal RF interference | 5 | 1 | 1 | 5 | No actuator/guidance/network/RF interface; architecture tests forbid socket/hardware/actuator imports and send/GPIO calls; checklist forbids interference/control integration | Architecture test + code review |
| N-09 | Coordinate-frame, sign, time-base, or odometry-scale mismatch enters real hardware | Biased/misassociated navigation estimates | 4 | 3 | 2 | 24 | Documented local north/east metres and m/s; timestamp/sigma gates; bring-up checklist requires conversion/calibration review | Unit + simulation; bench calibration required |

## 6. Project 06 — Passive Timing-Integrity and Holdover Monitor

| ID | Failure mode | Effects | S | O | D | RPN | Detection / mitigation | Verification |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| T-01 | Stale, future, unknown, wrong-kind, or badly scaled timing-offset sample enters fusion | Corrupted timing state or overconfident lock | 4 | 3 | 1 | 12 | Deterministic pre-filter measurement gate with stable reasons; finite validation; genuine registry/kind checks; accepted-sample health only | Unit + property tests |
| T-02 | Primary-reference offset step bias or drift anomaly is not excluded quickly enough | Estimate pulled off truth before fault declaration | 4 | 3 | 2 | 24 | Scalar Mahalanobis gate; consecutive-reject declaration; quarantine until recovery streak; step-fault simulation | Unit + simulation; timing-source bench calibration required |
| T-03 | Healthy timing source falsely excluded or oscillates across fault/recovery thresholds | Unnecessary holdover or chatter | 3 | 3 | 2 | 18 | Configurable gate, declaration threshold, recovery hits; quarantine hysteresis; clear-mode events; recovery simulation | Unit + simulation; tuning against real noise pending |
| T-04 | Singular/non-finite innovation covariance or excessive filter growth produces overconfident timing state | Unsafe trust in invalid timing estimate | 5 | 1 | 1 | 5 | Bounded dt, Joseph-form updates, finite/singularity checks, offset-std/protection limits, latched `UNTRUSTED`, explicit reset | Unit + property tests |
| T-05 | Prolonged primary-reference outage with backup updates masks drift and holdover is mistaken for locked timing | Unrecognized divergence / unsafe timing confidence | 5 | 3 | 2 | 30 | Primary-staleness and protection-level reporting; holdover flag; fail-closed `UNTRUSTED` latch and scenario stop; simulation demonstrates primary and combined outages | Unit + simulation; bench review required |
| T-06 | Stale/faulted supervisor is not honored before a scan or final mode misreports it | Monitoring continues with untrusted input | 4 | 2 | 1 | 8 | Scenario checks supervisor each step; supervisor fault produces final `DEGRADED` precedence; `UNTRUSTED` stops loop; no clock/actuator output interface | Unit + scenario tests |
| T-07 | Timing simulation is mistaken for PPS/NTP/receiver/oscillator/bench/field or certified timing evidence | Unsafe confidence / operational use | 5 | 2 | 2 | 20 | `sim` evidence label, explicit summary non-hardware note, README/checklist boundary, no timing hardware/capture included | Tests + documentation review; bench required |
| T-08 | Read-only timing monitor is connected to a system clock/oscillator control loop or used against live timing services | Clock corruption or illegal interference | 5 | 1 | 1 | 5 | No clock-write/network/RF/actuator interface; architecture tests forbid socket/hardware/os/subprocess/clock-setting imports and send/GPIO calls; checklist forbids live-service manipulation and control integration | Architecture test + code review |
| T-09 | Sign, epoch, timestamp, or uncertainty-scale mismatch enters real timing hardware | Biased/misassociated timing estimates | 4 | 3 | 2 | 24 | Documented source-minus-local offset seconds and s/s; timestamp/sigma/quality gates; bring-up checklist requires sign/epoch calibration review | Unit + simulation; bench calibration required |

## 7. Project 07 — Passive Acoustic-Bearing and Microphone-Channel Integrity Monitor

| ID | Failure mode | Effects | S | O | D | RPN | Detection / mitigation | Verification |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| A-01 | Stale, future, unknown, duplicate, reference-mismatched, over-uncertain, or low-quality TDOA sample enters the solver | Corrupted bearing state or overconfident trust | 4 | 3 | 1 | 12 | Deterministic pre-solver measurement gate with stable reasons; finite validation; genuine array membership/reference/uniqueness checks; accepted-sample health only | Unit + property tests |
| A-02 | Large single-channel TDOA bias or outlier pulls the bearing solution | Wrong bearing reported as monitoring | 4 | 3 | 2 | 24 | Exhaustive two-observation seed selection maximizing inliers and minimizing capped normalized residual; hard residual inlier gate; Huber IRLS; uncertainty/jump latch; step-bias simulation | Unit + simulation; acoustic-array calibration required |
| A-03 | Healthy channel falsely quarantined or oscillates across fault/recovery thresholds | Unnecessary degraded mode or chatter | 3 | 3 | 2 | 18 | Configurable residual thresholds, declaration streak, recovery hits; quarantine hysteresis; cleared-fault events; recovery simulation | Unit + simulation; tuning against real TDOA noise pending |
| A-04 | Degenerate geometry, singular information, inconsistent direction norm, or non-finite numerical state produces an invalid bearing | Unsafe trust in invalid geometry | 5 | 1 | 1 | 5 | Non-collinear aperture validation, minimum eigenvalue/determinant check, direction-norm consistency, finite normal-equation/covariance checks, fail-closed `BearingError`/latched `UNTRUSTED` | Unit + property tests |
| A-05 | Bearing uncertainty exceedance, bearing jump, or solver failure is not latched or latched snapshot still exposes bearing metrics | False trusted bearing / unsafe confidence | 5 | 2 | 2 | 20 | `max_bearing_std_deg`/`bearing_jump_gate_deg`/solver errors latch `UNTRUSTED`; latched snapshot omits bearing metrics; scenario stops and exits non-zero | Unit + scenario tests |
| A-06 | Stale/faulted supervisor is not honored before a scan or final mode misreports it | Monitoring continues with untrusted input | 4 | 2 | 1 | 8 | Scenario checks supervisor each step; supervisor fault produces final `DEGRADED` precedence; `UNTRUSTED` stops loop; no audio/actuator/control output interface | Unit + scenario tests |
| A-07 | Acoustic simulation is mistaken for audio-capture, microphone/array, waveform, RF, bench, field, or localization evidence | Unsafe confidence / operational use | 5 | 2 | 2 | 20 | `sim` evidence label, explicit non-audio/non-hardware summary note, README/checklist boundary, no audio or microphone hardware included | Tests + documentation review; bench required |
| A-08 | Read-only monitor is connected to audio capture/raw-audio storage, network, surveillance/targeting, or effector/control loop | Privacy/legal violation, unsafe action, or data leak | 5 | 1 | 1 | 5 | No capture/recording/network/control API; architecture tests forbid audio/network/hardware imports and send/GPIO/capture calls; checklist forbids raw-audio persistence, surveillance/targeting, acoustic interference, and control integration | Architecture test + code review; process control |
| A-09 | Coordinate-frame, sign, reference-microphone, array-geometry, or uncertainty-scale mismatch enters a real array | Biased/misassociated bearing estimates | 4 | 3 | 2 | 24 | Documented `tdoa_i = -(delta_p_i · u)/c`, east/north metres, compass bearing and reference mic; finite/timestamp/sigma/quality gates; bring-up checklist requires calibration review | Unit + simulation; bench calibration required |

## 8. Project 08 — Passive Magnetic-Heading and Magnetometer-Channel Integrity Monitor

| ID | Failure mode | Effects | S | O | D | RPN | Detection / mitigation | Verification |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| M-01 | Stale, future, unknown, duplicate, over-uncertain, low-quality, or implausible-magnitude field sample enters the solver | Corrupted heading state or overconfident trust | 4 | 3 | 1 | 12 | Deterministic pre-solver measurement gate with stable reasons; finite validation; local channel membership/uniqueness checks; field-magnitude gate; accepted-sample health only | Unit + property tests |
| M-02 | Large single-channel field-vector bias or outlier pulls the heading solution | Wrong heading reported as monitoring | 4 | 3 | 2 | 24 | Exhaustive two-observation seed selection maximizing inliers and minimizing capped normalized residual; hard residual inlier gate; Huber IRLS; uncertainty/jump latch; vector step-bias simulation | Unit + simulation; magnetometer calibration required |
| M-03 | Healthy channel falsely quarantined or oscillates across fault/recovery thresholds | Unnecessary degraded mode or chatter | 3 | 3 | 2 | 18 | Configurable residual thresholds, declaration streak, recovery hits; quarantine hysteresis including initialization residual rejection; cleared-fault events; recovery simulation | Unit + simulation; tuning against real magnetometer noise pending |
| M-04 | Implausible field, non-finite numerical state, duplicate channels, or insufficient inliers produces an invalid heading | Unsafe trust in invalid field data | 5 | 1 | 1 | 5 | Minimum three unique channels, finite/uncertainty/magnitude validation, non-finite accumulator/weight/covariance checks, fail-closed `HeadingError`/latched `UNTRUSTED` | Unit + property tests |
| M-05 | Heading uncertainty exceedance, heading jump, or solver failure is not latched or latched snapshot still exposes heading metrics | False trusted heading / unsafe confidence | 5 | 2 | 2 | 20 | `max_heading_std_deg`/`heading_jump_gate_deg`/solver errors latch `UNTRUSTED`; latched snapshot omits heading metrics; scenario stops and exits non-zero | Unit + scenario tests |
| M-06 | Stale/faulted supervisor is not honored before a scan or final mode misreports it | Monitoring continues with untrusted input | 4 | 2 | 1 | 8 | Scenario checks supervisor each step; supervisor fault produces final `DEGRADED` precedence; `UNTRUSTED` stops loop; no magnetometer/actuator/control output interface | Unit + scenario tests |
| M-07 | Magnetic simulation is mistaken for magnetometer, calibrated-compass, magnetic-bench, field, anomaly-detection, RF, or navigation evidence | Unsafe confidence / operational use | 5 | 2 | 2 | 20 | `sim` evidence label, explicit non-magnetometer/non-field-generation summary note, README/checklist boundary, no magnetometer hardware or driver included | Tests + documentation review; bench required |
| M-08 | Read-only monitor is connected to a magnetometer driver/I2C/SPI bus, field generator/coil, network, anomaly targeting, or effector/control loop | Unsafe action, interference, or surveillance/privacy violation | 5 | 1 | 1 | 5 | No driver/field-generation/network/control API; architecture tests forbid magnetometer/I2C/hardware/network imports and send/GPIO/field calls; checklist forbids field generation/cancellation, anomaly targeting, and control integration | Architecture test + code review; process control |
| M-09 | Axis, sign, declination, unit, channel-alignment, or uncertainty-scale mismatch enters a real magnetometer setup | Biased/misassociated heading estimates | 4 | 3 | 2 | 24 | Documented `bx = H cos(psi - delta)`, `by = -H sin(psi - delta)`, µT units, body-forward/right axes, east-positive declination, and isotropic uncertainty; finite/timestamp/sigma/quality/magnitude gates; bring-up checklist requires calibration review | Unit + simulation; bench calibration required |

## 9. Project 09 — Passive Altitude and Barometric-Channel Integrity Monitor

| ID | Failure mode | Effects | S | O | D | RPN | Detection / mitigation | Verification |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| ALT-01 | Stale, future, unknown, duplicate, over-uncertain, low-quality, or out-of-range altitude sample enters the solver | Corrupted altitude state or overconfident trust | 4 | 3 | 1 | 12 | Deterministic pre-solver measurement gate with stable reasons; finite/local-channel validation; staleness/future/uncertainty/quality/altitude-range gates; accepted-sample health only | Unit + property tests |
| ALT-02 | Large single-channel scalar-altitude bias or outlier pulls the consensus altitude | Wrong altitude reported as monitoring | 4 | 3 | 2 | 24 | Exhaustive two-observation seed selection maximizing inliers and minimizing capped normalized residual; hard residual inlier gate; Huber IRLS; uncertainty/jump latch; channel step-bias simulation | Unit + simulation; barometric-channel calibration required |
| ALT-03 | Healthy channel falsely quarantined or oscillates across fault/recovery thresholds | Unnecessary degraded mode or chatter | 3 | 3 | 2 | 18 | Configurable residual thresholds, declaration streak, recovery hits; quarantine hysteresis including initialization residual rejection; cleared-fault events; recovery simulation | Unit + simulation; tuning against real barometric noise pending |
| ALT-04 | Non-finite numerical state, invalid observations, out-of-range consensus, or insufficient inliers produces an invalid altitude | Unsafe trust in invalid altitude data | 5 | 1 | 1 | 5 | Minimum three unique channels, finite/uncertainty validation, non-finite accumulator/weight/covariance checks, plausible consensus range, fail-closed `AltitudeError`/latched `UNTRUSTED` | Unit + property tests |
| ALT-05 | Altitude uncertainty exceedance, altitude jump, invalid clock, or solver failure is not latched or latched snapshot still exposes altitude metrics | False trusted altitude / unsafe confidence | 5 | 2 | 2 | 20 | `max_altitude_std_m`/`altitude_jump_gate_m`/solver/clock errors latch `UNTRUSTED`; latched snapshot omits altitude metrics; scenario stops and exits non-zero | Unit + scenario tests |
| ALT-06 | Stale/faulted supervisor is not honored before a scan or final mode misreports it | Monitoring continues with untrusted input | 4 | 2 | 1 | 8 | Scenario checks supervisor each step; supervisor fault produces final `DEGRADED` precedence; `UNTRUSTED` stops loop; no barometer/flight-controller/actuator output interface | Unit + scenario tests |
| ALT-07 | Altitude simulation is mistaken for barometer, pressure-sensor, calibrated-altimeter, radar/lidar, GNSS, barometric-bench, flight, field, or certified vertical-navigation evidence | Unsafe confidence / operational use | 5 | 2 | 2 | 20 | `sim` evidence label, explicit non-barometer/non-pressure-sensor summary note, README/checklist boundary, no barometer hardware or driver included | Tests + documentation review; bench required |
| ALT-08 | Read-only monitor is connected to barometer/pressure-sensor driver, I2C/SPI bus, radar/lidar/GNSS source, terrain database, flight controller/autopilot, network, or effector/control loop | Unsafe action, airspace interference, or control-loop coupling | 5 | 1 | 1 | 5 | No driver/pressure-conversion/network/control API; architecture tests forbid barometer/I2C/hardware/network imports and send/GPIO/barometer-driver calls; checklist forbids sole-source vertical navigation, airspace interference, and control integration | Architecture test + code review; process control |
| ALT-09 | Vertical reference, sign, unit, channel-alignment, timestamp, or uncertainty-scale mismatch enters a real barometric setup | Biased/misassociated altitude estimates | 4 | 3 | 2 | 24 | Documented local scalar altitude in metres above configured reference, positive one-sigma metre uncertainty, and quality `(0, 1]`; local unique channels; finite/timestamp/sigma/quality/altitude-range gates; bring-up checklist requires reference/unit/conversion calibration review | Unit + simulation; bench calibration required |

## 10. Project 10 — Passive Attitude and Inertial-Channel Integrity Monitor

| ID | Failure mode | Effects | S | O | D | RPN | Detection / mitigation | Verification |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| ATT-01 | Stale, future, unknown, duplicate, over-uncertain, low-quality, or out-of-range roll/pitch attitude sample enters the solver | Corrupted attitude state or overconfident trust | 4 | 3 | 1 | 12 | Deterministic pre-solver measurement gate with stable reasons; finite/local-channel validation; yaw wrap; canonical roll/pitch bounds; staleness/future/uncertainty/quality gates; accepted-sample health only | Unit + property tests |
| ATT-02 | Large single-channel attitude/yaw bias or outlier pulls the quaternion consensus orientation | Wrong attitude reported as monitoring | 4 | 3 | 2 | 24 | Exhaustive two-observation sign-aligned quaternion seed selection maximizing geodesic inliers and minimizing capped normalized residual; hard residual inlier gate; Huber IRLS; uncertainty/jump latch; channel yaw step-bias simulation | Unit + simulation; inertial-channel calibration required |
| ATT-03 | Healthy channel falsely quarantined or oscillates across fault/recovery thresholds, or motion outpaces recovery residual | Unnecessary degraded mode or quarantine persistence | 3 | 3 | 2 | 18 | Configurable geodesic residual thresholds, declaration streak, recovery hits; quarantine hysteresis including initialization residual rejection; cleared-fault events; recovery simulation; no-motion-compensation assumption documented | Unit + simulation; tuning against real inertial noise and motion pending |
| ATT-04 | Quaternion sign ambiguity, yaw wrap, gimbal lock, non-finite numerical state, implausible consensus pitch, invalid observations, or insufficient inliers produces an invalid attitude | Unsafe trust in invalid attitude data | 5 | 1 | 1 | 5 | Intrinsic Z-Y-X scalar-last quaternion convention, geodesic residuals with sign folding, roll-zero gimbal extraction convention, minimum three unique channels, finite/uncertainty validation, non-finite accumulator/weight/covariance/pitch checks, fail-closed `AttitudeError`/latched `UNTRUSTED` | Unit + property tests |
| ATT-05 | Attitude uncertainty exceedance, attitude jump, invalid clock, initialization residual failure, or solver failure is not latched or latched snapshot still exposes attitude metrics | False trusted attitude / unsafe confidence | 5 | 2 | 2 | 20 | `max_attitude_std_rad`/`attitude_jump_gate_rad`/solver/clock errors latch `UNTRUSTED`; latched snapshot omits attitude metrics; scenario stops and exits non-zero | Unit + scenario tests |
| ATT-06 | Stale/faulted supervisor is not honored before a scan or final mode misreports it | Monitoring continues with untrusted input | 4 | 2 | 1 | 8 | Scenario checks supervisor each step; supervisor fault produces final `DEGRADED` precedence; `UNTRUSTED` stops loop; no IMU/flight-controller/actuator output interface | Unit + scenario tests |
| ATT-07 | Attitude simulation is mistaken for IMU, gyroscope, accelerometer, magnetometer, calibrated-AHRS, inertial-bench, flight, field, or certified attitude/navigation evidence | Unsafe confidence / operational use | 5 | 2 | 2 | 20 | `sim` evidence label, explicit non-IMU/non-inertial-sensor summary note, README/checklist boundary, no IMU hardware or driver included | Tests + documentation review; bench required |
| ATT-08 | Read-only monitor is connected to an IMU/gyroscope/accelerometer/magnetometer driver, I2C/SPI bus, raw inertial acquisition, magnetometer/GNSS aiding, flight controller/autopilot, network, or effector/control loop | Unsafe action, airspace interference, or control-loop coupling | 5 | 1 | 1 | 5 | No driver/raw-acquisition/calibration-fusion/network/control API; architecture tests forbid IMU/I2C/hardware/network imports and send/GPIO/IMU-driver calls; checklist forbids sole-source attitude navigation, airspace interference, raw inertial persistence, and control integration | Architecture test + code review; process control |
| ATT-09 | Euler/quaternion convention, rotation order, sign, unit, channel-alignment, timestamp, or uncertainty-scale mismatch enters a real inertial setup | Biased/misassociated attitude estimates | 4 | 3 | 2 | 24 | Documented active `R = Rz(yaw) @ Ry(pitch) @ Rx(roll)`, scalar-last `(x, y, z, w)` quaternion, geodesic residual, radians, canonical bounds, and positive one-sigma uncertainty; local unique channels; finite/time/sigma/quality/attitude-range gates; bring-up checklist requires convention/frame/alignment calibration review | Unit + simulation; bench calibration required |

## 11. Review checklist

- [ ] Every `S ≥ 4` failure mode has at least one independent barrier.
- [ ] Stale/missing data paths are tested.
- [ ] Fire/arm commands are single-shot unless a documented reset occurs.
- [ ] Physical safety barriers (switch, cartridge, propeller removal) are verified.
- [ ] Residual risk is recorded in the risk register.
- [ ] Any new sensor, RF receiver, barometer/pressure sensor, IMU/gyroscope/accelerometer/magnetometer, or actuator adds a failure mode and a test.
- [ ] Passive RF changes preserve receive-only scope and do not claim unperformed bench or
      field validation.
- [ ] Navigation-monitor changes preserve the read-only/no-actuator boundary, fail-closed
      `UNTRUSTED` latch, and simulation-versus-hardware evidence distinction.
- [ ] Timing-monitor changes preserve the read-only/no-clock-write/no-network boundary,
      fail-closed holdover/`UNTRUSTED` latch, and simulation-versus-hardware distinction.
- [ ] Acoustic-monitor changes preserve the read-only/no-audio-capture/no-network boundary,
      fail-closed bearing-integrity/`UNTRUSTED` latch, and simulation-versus-hardware
      distinction.
- [ ] Magnetic-monitor changes preserve the read-only/no-magnetometer-hardware/no-field-
      generation/no-network boundary, fail-closed heading-integrity/`UNTRUSTED` latch, and
      simulation-versus-hardware distinction.
- [ ] Altitude-monitor changes preserve the read-only/no-barometer-hardware/no-pressure-
      conversion/no-flight-controller/no-network boundary, fail-closed altitude-integrity/
      `UNTRUSTED` latch, and simulation-versus-hardware distinction.
- [ ] Attitude-monitor changes preserve the read-only/no-IMU-hardware/no-raw-inertial-
      acquisition/no-flight-controller/no-network boundary, fail-closed attitude-integrity/
      `UNTRUSTED` latch, and simulation-versus-hardware distinction.

## 12. Limitations

This FMEA is not a certified safety analysis. It does not replace a qualified
reliability, aviation, motor-vehicle, medical-device, RF/spectrum, or navigation-safety
review. Hardware tests must be performed with actuators isolated, the CO₂ cartridge removed,
propellers/payloads removed, and UGV drive wheels raised. The UGV microcontroller firmware
and independent watchdog are outside this repository and must be reviewed before any
powered test. The passive RF project has no RF front end, antenna calibration, clock
synchronization, or datagram authentication included; any real receiver/network deployment
requires separate legal/spectrum and security review and must remain receive-only with no
effector interface. The navigation integrity project has no GNSS receiver, antenna, serial
adapter, odometry calibration, global coordinate conversion, real navigation capture, or
certified RAIM/integrity guarantee; any passive bench integration requires separate safety,
legal, and RF review, must not generate GNSS interference, and must never drive an actuator
or vehicle control loop. The timing integrity project has no PPS/GNSS timing receiver,
NTP/PTP network client, oscillator, antenna, system-clock write, RF capture, timing-source
calibration, or certified timing/time-transfer guarantee; any passive timing bench
integration requires separate safety and legal review, must not query or manipulate live
timing services, and must never steer a clock, oscillator, or actuator. The acoustic
bearing project has no audio-capture front end, raw-audio persistence, microphone/array
hardware, waveform/near-field model, privacy/legal collection review, or certified
localization guarantee; any passive acoustic bench integration requires separate safety,
privacy, legal, and hardware review, must not record raw audio or target/surveil people or
generate acoustic interference, and must never drive an effector or control loop. The
magnetic heading project has no magnetometer driver, I2C/SPI access, sensor calibration,
hard/soft-iron or tri-axial tilt model, field generator/coil, magnetic-anomaly detection, or
certified compass/navigation guarantee; any passive magnetic bench integration requires
separate safety, privacy, legal, and hardware review, must not generate/cancel magnetic
fields or target anomalies/surveil people, and must never drive an effector or control loop.
The altitude-integrity project has no barometer or pressure-sensor driver, I2C/SPI access,
pressure-to-altitude conversion, temperature compensation, sensor calibration, radar/lidar
or GNSS interface, terrain database, raw pressure/temperature persistence, pneumatic or
barometric bench characterization, or certified altimeter/vertical-navigation guarantee; any
passive barometric-channel bench integration requires separate safety, privacy, legal, and
hardware review, must not be used as the sole altitude source, interfere with airspace
systems, connect to a flight controller/autopilot, or retain raw pressure/location data, and
must never drive an effector or control loop. The attitude-integrity project has no IMU,
gyroscope, accelerometer, or magnetometer driver, I2C/SPI access, raw inertial acquisition,
gyro integration, bias/calibration or AHRS sensor fusion, magnetometer/GNSS aiding, frame
alignment, vibration/temperature model, raw inertial/trajectory persistence, inertial bench
characterization, or certified AHRS/attitude/navigation guarantee; any passive inertial-channel
bench integration requires separate safety, privacy, legal, and hardware review, must not be
used as the sole attitude source, interfere with airspace systems, connect to a flight
controller/autopilot, or retain raw inertial/location data, and must never drive an effector
or control loop.
