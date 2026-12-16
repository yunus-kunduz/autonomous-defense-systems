# System Requirements and Acceptance Criteria

This document converts the ten prototypes into explicit, testable requirements. It is
the baseline for the architecture, test plan, and release checklist. Requirements marked
`SIM` are verifiable in simulation; requirements marked `BENCH`/`FIELD` require hardware.

## 1. Scope

| Project | Intended use | Explicitly out of scope |
| :--- | :--- | :--- |
| 01 — Autonomous IBVS UAV | Research prototype for vision-based terminal guidance with an inert payload simulator | Live explosives, operational targeting, autonomous employment against people, certified flight clearance |
| 02 — Helmet C-UAS Net Launcher | Research prototype for short-range detection and a manually supervised CO₂ net launch | Injury-capable use near people, unattended operation, defeating aircraft in protected airspace, certified PPE |
| 03 — Autonomous Ground Patrol UGV | Research prototype for supervised differential-drive waypoint patrol with obstacle, geofence, and telemetry safety gates | Unsupervised operation near people, weaponized payloads, operation without an independent motor cut-off/watchdog, certified autonomous navigation |
| 04 — Passive RF Perimeter Fusion Network | Research prototype for receive-only bearing-only sensor fusion, multi-target tracking, and uncertainty-aware perimeter alerting | RF transmission, jamming, communications interception, kinetic/non-kinetic effectors, operation near people, certified surveillance or operational C-UAS use |
| 05 — Navigation Integrity Monitor | Research prototype for passive, read-only planar GNSS/odometry fusion, innovation gating, fault exclusion/recovery, and navigation-trust reporting | GNSS/RF transmission, jamming, spoofing, interception, receiver/antenna/odometry hardware integration, guidance or actuator commands, certified or sole-source navigation |
| 06 — Passive Timing-Integrity and Holdover Monitor | Research prototype for passive, read-only local timing-offset monitoring, bounded two-state clock filtering, source exclusion/recovery, holdover reporting, and timing-trust error reporting | PPS/GNSS timing receiver or oscillator integration, NTP/PTP network queries, RF transmission/capture, jamming, spoofing, interception, system-clock writes, clock discipline, actuator/control commands, certified timing or time-transfer guarantees |
| 07 — Passive Acoustic-Bearing and Microphone-Channel Integrity Monitor | Research prototype for passive, read-only planar TDOA bearing solving, measurement gating, channel fault quarantine/recovery, channel health, and acoustic-bearing trust reporting | Audio capture or raw-waveform persistence, microphone/array hardware integration, waveform/near-field acoustic localization, RF/network transmit or interception, jamming or acoustic interference, actuator/control/effector commands, surveillance/targeting, certified acoustic or localization guarantees |
| 08 — Passive Magnetic-Heading and Magnetometer-Channel Integrity Monitor | Research prototype for passive, read-only planar horizontal magnetic-field heading solving, measurement gating, channel fault quarantine/recovery, channel health, and magnetic-heading trust reporting | Magnetometer hardware access or I2C/SPI drivers, magnetic-field generation/cancellation, coil/demagnetizer control, magnetic-anomaly detection, surveillance/targeting, RF/network transmit or interception, jamming, actuator/control/effector commands, certified compass/navigation guarantees |
| 09 — Passive Altitude and Barometric-Channel Integrity Monitor | Research prototype for passive, read-only local scalar-altitude solving, measurement gating, channel fault quarantine/recovery, channel health, altitude uncertainty/jump limits, and altitude-integrity trust reporting | Barometer or pressure-sensor hardware access or I2C/SPI drivers, pressure-to-altitude conversion, temperature compensation, radar/lidar or GNSS altitude integration, terrain database, raw pressure/temperature persistence, flight-controller/autopilot commands, airspace/RF interference, actuator/control/effector commands, certified altimeter/vertical-navigation guarantees |
| 10 — Passive Attitude and Inertial-Channel Integrity Monitor | Research prototype for passive, read-only local quaternion attitude consensus, measurement gating, channel fault quarantine/recovery, channel health, attitude uncertainty/jump limits, and attitude-integrity trust reporting | IMU, gyroscope, accelerometer, or magnetometer hardware access or I2C/SPI drivers, raw inertial-sample acquisition or gyro integration, bias/calibration or AHRS fusion, magnetometer/GNSS aiding, raw inertial/trajectory persistence, flight-controller/autopilot commands, airspace/RF interference, actuator/control/effector commands, certified attitude/navigation guarantees |

All ten projects are **research/education artifacts**. A successful unit test,
simulation/SITL run, or fake-socket test is not a flight, driving, RF bench, timing
receiver/oscillator bench, acoustic-array/microphone bench, magnetometer/magnetic-bench,
barometer/barometric-bench, IMU/inertial-sensor bench, field, or safety certification.

## 2. Functional requirements

### 2.1 Common

| ID | Requirement | Verification |
| :--- | :--- | :--- |
| C-01 | The software shall start in a safe state: payload disarmed and launcher not triggered. | Unit + bench |
| C-02 | Missing, invalid, or stale telemetry shall not arm a payload or trigger a launcher. | Unit + bench |
| C-03 | All actuator-affecting state changes shall be explicit and logged. | Code review + test |
| C-04 | Safety limits shall be defined in one obvious place and documented. | Code review |
| C-05 | The repository shall pass lint and unit tests in CI on supported Python versions. | CI |
| C-06 | The software shall not require committed credentials to run its test suite. | CI |
| C-07 | The repository shall provide a hardware-free replay harness for the safety logic. | CLI test + replay tests |
| C-08 | The runtime layer shall provide versioned JSONL events with run, scenario, code revision, config, and evidence metadata, and live entry points shall emit derived-metric events through it. | Unit + code review + SITL/bench |
| C-09 | The runtime layer shall provide a supervisor that starts stale, becomes OK only after a heartbeat, and latches faults until reset; live entry points shall check it before actuator commands. | Unit + fault injection + bench |
| C-10 | Core decision logic shall be covered by property-based tests for bounds and fail-safe invariants. | Hypothesis tests |
| C-11 | Pure adapter protocols and deterministic fakes shall allow scenario tests without camera, flight-controller, ToF, GPIO, or launcher hardware. | Unit + architecture tests |
| C-12 | The scenario harness shall log derived metrics through the runtime event log and fail safe on stale supervisors, invalid telemetry, exhausted sources, and step-limit exhaustion. | Unit + scenario tests |
| C-13 | Concrete hardware adapters shall fail closed when their optional dependency or command is unavailable, and their command framing shall be testable with fake underlying objects. | Unit + bench |
| C-14 | Durable event logs shall contain one complete JSON object per line so consecutive events can be parsed deterministically. | Unit |

### 2.2 Project 01 — Autonomous IBVS UAV

| ID | Requirement | Verification |
| :--- | :--- | :--- |
| UAV-01 | The UAV shall take off in `GUIDED` mode and climb to the configured survey altitude before terminal guidance. | SIM |
| UAV-02 | The guidance law shall command forward motion, vertical correction, and yaw rate from image-plane target offsets. | Unit + SIM |
| UAV-03 | Commands shall be clamped to configured vertical-speed and yaw-rate bounds. | Unit |
| UAV-04 | The payload shall remain `SAFE` when the target is absent, altitude is invalid, or the target is outside the center tolerance. | Unit + bench |
| UAV-05 | The payload may be armed only below the configured altitude and inside the configured image-center tolerance. | Unit + bench |
| UAV-06 | Terminal guidance shall stop when the configured altitude or range threshold is reached, followed by RTL or an explicit safe end state. | SIM |
| UAV-07 | Target loss shall return the controller to search and force the payload `SAFE`. | Unit + SIM |
| UAV-08 | The mission state machine shall reject invalid transitions. | Unit |

### 2.3 Project 02 — Helmet C-UAS Net Launcher

| ID | Requirement | Verification |
| :--- | :--- | :--- |
| CUAS-01 | A launch decision shall require a target-shaped contour inside the center ROI. | Replay + code review |
| CUAS-02 | Looming shall require a sustained area-growth ratio over a fixed window, not a single-frame spike. | Unit |
| CUAS-03 | A missing target shall clear area history so an old track cannot cause a false trigger. | Unit |
| CUAS-04 | The range gate shall reject readings outside the configured minimum and maximum. | Unit |
| CUAS-05 | A reading older than the configured freshness limit shall block triggering. | Unit |
| CUAS-06 | Triggering shall require a minimum closing speed and a bounded time-to-collision estimate. | Unit |
| CUAS-07 | The launcher shall fire at most once per process until an explicit reset. | Unit |
| CUAS-08 | Servo output shall start at the safe duty cycle and return to safe after firing. | Bench |

### 2.4 Project 03 — Autonomous Ground Patrol UGV

| ID | Requirement | Verification |
| :--- | :--- | :--- |
| UGV-01 | Differential-drive mixing shall clamp left/right wheel surface speeds to the configured limit and reject non-finite inputs. | Unit |
| UGV-02 | Waypoint guidance shall bound linear/angular commands, slow down near the target, and command zero linear speed when heading error is at least 90 degrees. | Unit |
| UGV-03 | A route waypoint shall advance only when inside its tolerance and after its dwell time; route progress shall not move backwards except through an explicit reset. | Unit |
| UGV-04 | The obstacle guard shall start blocked, stop at or inside the stop threshold, clear only at or beyond the clear threshold, and fail safe on missing, stale, future-dated, or invalid range samples. | Unit + SIM |
| UGV-05 | The safety gate shall stop on missing, stale, or future-dated telemetry, low battery, excessive tilt, geofence breach, and obstacle state in a deterministic documented order. | Unit + SIM |
| UGV-06 | Mission transitions shall follow an explicit graph; `SAFE`/`FAULT` shall latch and require a guarded reset; invalid transitions shall raise. | Unit |
| UGV-07 | On route completion the UGV shall enter `RETURN`, drive to the home point, and stop in `IDLE`; the scenario shall stop and enter `SAFE` on any safety fault or step-limit exhaustion. | Unit + SIM |
| UGV-08 | The scenario shall not send a wheel command while the supervisor is stale/faulted or before a heartbeat, and shall stop the plant on every exit path after motion. | Unit + SIM |
| UGV-09 | The serial rover adapter shall fail closed on a missing `pyserial`, closed port, serial read/write error, or malformed/incomplete telemetry frame; it shall send an explicit stop command for stop and context exit. | Unit + fake transport; bench required |
| UGV-10 | The kinematic simulation shall write a summary and optional JSONL events labelled `sim` evidence, and shall never claim hardware, bench, or field validation. | Unit + CLI run |

### 2.5 Project 04 — Passive RF Perimeter Fusion Network

| ID | Requirement | Verification |
| :--- | :--- | :--- |
| RF-01 | The project shall be receive-only: core, adapters, gateway, and entry points shall contain no transmit/jamming/interception call or effector interface. | Unit + architecture test + code review |
| RF-02 | Bearings shall use local tangent-plane north/east metres and compass radians clockwise from north wrapped to `[-pi, pi)`; non-finite inputs shall be rejected. | Unit + property tests |
| RF-03 | The measurement gate shall reject invalid clock, unknown sensor, future timestamp, stale timestamp, excessive sigma, and low quality in a deterministic documented order with reason codes; sensor health shall classify nodes as online, stale, or unknown. | Unit |
| RF-04 | Robust bearing-only fusion shall require at least two distinct configured sensors, reject duplicate/unknown sensors, coincident or too-short baselines, poor geometry, excessive uncertainty, and inconsistent residuals, and expose position covariance semi-axes. | Unit + property tests |
| RF-05 | Multi-target tracking shall associate at most one bearing per sensor per track using angular and position gates, bound velocity, expose `TENTATIVE`/`CONFIRMED`/`COASTING`/`LOST` lifecycle with confirmation hits and miss budgets, and support reacquisition and reset. | Unit |
| RF-06 | New track candidates shall prefer intersections supported by additional unused sensors to suppress cross-target ghost tracks when at least three sensors observe the scene; the two-sensor persistent-emitter ambiguity shall be documented. | Unit + simulation + code review |
| RF-07 | Perimeter assessment shall return `UNKNOWN` for tentative, unconfirmed, coasting, or over-uncertain tracks; alerts/warnings shall require confirmed fresh tracks, apply an uncertainty margin, preserve boundary hysteresis, and escalate without hysteresis delay. | Unit + simulation |
| RF-08 | The passive scenario shall gate measurements, monitor node health, process tracker/zone events, stop processing and emit `perimeter.degraded` without new alerts on supervisor stale/fault, and label simulation evidence as `sim`. | Unit + simulation |
| RF-09 | The deterministic bearing simulation shall write a summary and optional JSONL events, demonstrate seeded noise/fault injection, and never claim RF hardware, bench, or field validation. | Unit + CLI run |
| RF-10 | The UDP gateway shall be receive-only, parse bounded strict-schema JSON datagrams, reject unknown keys/malformed/non-finite values with recorded decode errors, keep sensor positions local, and fail closed on bind/receive/close errors; it is fake-tested only and provides no authentication/replay protection. | Unit + fake socket; bench/network review required |
| RF-11 | The project shall document a receive-only bring-up/safety checklist, legal/spectrum boundary, missing RF/antenna/clock/network validation, and absence of transmit or effector capability. | Documentation review |

### 2.6 Project 05 — Navigation Integrity Monitor

| ID | Requirement | Verification |
| :--- | :--- | :--- |
| NAV-01 | The project shall be passive and read-only: core, adapters, scenario, and entry point shall have no receiver, RF, network, serial, hardware, actuator, guidance, or control-command interface, and shall not accept or generate GNSS interference. | Unit + architecture test + code review |
| NAV-02 | Positions and velocities shall use validated finite local north/east metres and metres per second. Samples shall be source-configured and valid in ID, kind, timestamp, sigma, and quality; the measurement gate shall reject invalid clock, unknown sensor, kind mismatch, future timestamp, staleness, excessive sigma, and low quality in a deterministic documented order with reason codes. | Unit + property tests |
| NAV-03 | The four-state planar filter shall predict within bounded finite time steps, update with Joseph-form position/velocity covariance, compute 2D innovation covariance and Mahalanobis distance, and fail closed on singular/non-finite covariance or invalid time steps. | Unit + property tests |
| NAV-04 | Out-of-gate innovations shall be rejected; consecutive rejections shall declare a per-source fault and quarantine its samples; only consistent samples accepted in the fused estimate shall be reported as accepted; recovery shall require the configured consecutive-hit hysteresis and emit a cleared fault event. | Unit + scenario simulation |
| NAV-05 | Trust modes shall distinguish `INITIALIZING`, `NOMINAL`, `DEGRADED`, and latched `UNTRUSTED`. Source exclusion/quarantine, stale absolute position, rejected measurements, and protection-level exceedance shall degrade; covariance or filter/time limit violation shall latch `UNTRUSTED` until an explicit reset. | Unit + scenario simulation |
| NAV-06 | Protection level shall equal the configured factor times position standard deviation; dead-reckoning state shall be true when initialized without a recent accepted absolute fix, and shall not be presented as a trusted navigation solution in `UNTRUSTED`. | Unit |
| NAV-07 | The navigation scenario shall validate supervisor health around processing, publish health/trust/fault/recovery events through versioned runtime events, expose sensor online/stale/unknown health, end `DEGRADED` on supervisor fault even if not initialized, and stop fail-closed on supervisor fault or latched `UNTRUSTED`. | Unit + scenario tests |
| NAV-08 | The deterministic seeded GNSS/odometry simulation shall exercise noise, outages, timestamp offsets, and a GNSS step fault by default, record summary and optional JSONL events labelled `sim` with a non-hardware note, exit `0` only for a final `NOMINAL` mode, and fail closed on stale/future/outage/error configurations. | Unit + CLI tests |
| NAV-09 | Runtime bootstrap shall use the `NAVINT` revision/event-log environment prefix and strict JSON/JSONL output so evidence is reproducible for the recorded code revision. | Unit + CLI tests |
| NAV-10 | The project shall document a passive bring-up/evidence-boundary checklist and explicitly distinguish simulation from unvalidated receiver, antenna, odometry, RF, bench, field, and flight use. | Documentation review |
### 2.7 Project 06 — Passive Timing-Integrity and Holdover Monitor

| ID | Requirement | Verification |
| :--- | :--- | :--- |
| TIM-01 | The project shall be passive and read-only: core, adapters, scenario, and entry point shall have no PPS/NTP network, RF, serial, hardware, oscillator, system-clock write, actuator, or control-command interface, and shall not query live timing services or generate interference. | Unit + architecture test + code review |
| TIM-02 | Timing offsets, uncertainties, and drift rates shall use validated finite local clock-offset seconds and seconds-per-second units. Samples shall be source-configured and valid in ID, kind, timestamp, uncertainty, and quality; the measurement gate shall reject invalid clock, unknown source, kind mismatch, future timestamp, staleness, excessive uncertainty, and low quality in a deterministic documented order with reason codes. | Unit + property tests |
| TIM-03 | The two-state clock-offset filter shall predict within bounded finite time steps using a drift-process covariance, update offset observations with Joseph-form covariance, compute scalar innovation variance and Mahalanobis distance, and fail closed on singular/non-finite covariance or invalid time steps. | Unit + property tests |
| TIM-04 | Out-of-gate innovations shall be rejected; consecutive rejections shall declare a per-source fault and quarantine its samples; only consistent samples actually fused shall be reported as accepted; recovery shall require the configured consecutive-hit hysteresis and emit a cleared fault event. | Unit + scenario simulation |
| TIM-05 | Trust modes shall distinguish `INITIALIZING`, `LOCKED`, `HOLDOVER`, and latched `UNTRUSTED`. Source exclusion/quarantine, primary-reference staleness, rejected measurements, and protection-level exceedance shall report bounded holdover/degradation; covariance, holdover-horizon, clock, or filter/time limit violations shall latch `UNTRUSTED` until an explicit reset. | Unit + scenario simulation |
| TIM-06 | Protection level shall equal the configured factor times offset standard deviation; holdover state shall be true when initialized and no primary reference has been accepted within the configured holdover threshold, and shall not be presented as a trusted timing solution in `UNTRUSTED`. | Unit |
| TIM-07 | The timing scenario shall validate supervisor health around processing, publish trust/fault/recovery/health events through versioned runtime events, expose source online/stale/unknown health, end `DEGRADED` on supervisor fault even if not initialized, and stop fail-closed on supervisor fault or latched `UNTRUSTED`. | Unit + scenario tests |
| TIM-08 | The deterministic seeded timing-offset simulation shall exercise offset noise, outages, timestamp offsets, and a primary-reference step fault by default, record summary and optional JSONL events labelled `sim` with a non-hardware note, exit `0` only for a final `LOCKED` mode, and fail closed on stale/future/outage/error configurations. | Unit + CLI tests |
| TIM-09 | Runtime bootstrap shall use the `TIMINGINT` revision/event-log environment prefix and strict JSON/JSONL output so evidence is reproducible for the recorded code revision. | Unit + CLI tests |
| TIM-10 | The project shall document a passive timing bring-up/evidence-boundary checklist and explicitly distinguish simulation from unvalidated PPS/NTP/receiver/oscillator/system-clock/RF/bench/field use. | Documentation review |

### 2.8 Project 07 — Passive Acoustic-Bearing and Microphone-Channel Integrity Monitor

| ID | Requirement | Verification |
| :--- | :--- | :--- |
| ACO-01 | The project shall be passive and read-only: core, adapters, scenario, and entry point shall have no audio-capture, raw-audio persistence, microphone hardware, network, socket, RF, serial, actuator, or control-command interface, and shall not synthesize waveforms, jam/interfere, or target/surveil people. | Unit + architecture test + code review |
| ACO-02 | Microphone positions and receipts shall use validated finite local east/north metres with a configured reference microphone and non-collinear planar aperture. TDOA scalars shall be node-minus-reference seconds with positive one-sigma uncertainty and quality in `(0, 1]`; the measurement gate shall reject invalid clock, reference mismatch, unknown node, duplicate node, future timestamp, staleness, excessive uncertainty, and low quality in a deterministic documented order with reason codes. | Unit + property tests |
| ACO-03 | The robust far-field solver shall use `tdoa_i = -(delta_p_i · u)/c`, compass bearings clockwise from north, exhaustive two-observation seeding maximizing inlier count then minimizing capped squared normalized residual, hard residual inlier exclusion, and Huber IRLS refinement. It shall fail closed on degenerate geometry/eigenvalue, inconsistent direction norm, non-finite covariance/normal equations, or insufficient inliers, and report bearing, bearing std, residual RMS, and inlier/total counts. | Unit + property tests |
| ACO-04 | Steady-state channel residuals beyond the fault threshold shall reject the observation; consecutive rejects shall declare a per-channel fault and quarantine that channel; only observations actually accepted into the bearing shall be reported as accepted; recovery shall require configured consecutive hits within the recovery residual threshold and emit a cleared-fault event. | Unit + scenario simulation |
| ACO-05 | Trust modes shall distinguish `INITIALIZING`, `MONITORING`, `DEGRADED`, and latched `UNTRUSTED`. Channel exclusion/quarantine, bearing std above the alert limit, or rejected measurements shall report `DEGRADED`; initial or steady-state bearing std above the max, bearing jump beyond the gate, solver/inlier failure, or invalid clock shall latch `UNTRUSTED` until explicit reset. | Unit + scenario simulation |
| ACO-06 | An `UNTRUSTED` snapshot shall omit bearing metrics while preserving available channel ages and fault context; the scenario shall stop on `UNTRUSTED` and report `UNTRUSTED` final-state precedence, `DEGRADED` on supervisor fault, `INITIALIZING` when uninitialized, and `COMPLETE` only when ending `MONITORING`. | Unit + scenario tests |
| ACO-07 | The acoustic scenario shall validate supervisor health around every scan, publish trust/fault/recovery/health events through versioned runtime events, expose non-reference channel online/stale/unknown health, end `DEGRADED` on supervisor fault even if not initialized, and stop fail-closed on supervisor fault or latched `UNTRUSTED`. | Unit + scenario tests |
| ACO-08 | The deterministic seeded acoustic simulation shall exercise planar TDOA noise, bearing motion, timestamp offsets, channel outages, and a channel step bias by default, record summary and optional JSONL events labelled `sim` with a non-hardware/non-audio note, exit `0` only for `COMPLETE` plus `MONITORING`, and fail closed on stale/future/outage/fault/error configurations. | Unit + CLI tests |
| ACO-09 | Runtime bootstrap shall use the `ACOUSTIC` revision/event-log environment prefix and strict JSON/JSONL output so evidence is reproducible for the recorded code revision. | Unit + CLI tests |
| ACO-10 | The project shall document a passive acoustic bring-up/evidence-boundary checklist and explicitly distinguish simulation from unvalidated audio, microphone/array, waveform, RF, bench, field, SITL, and localization use. | Documentation review |

### 2.9 Project 08 — Passive Magnetic-Heading and Magnetometer-Channel Integrity Monitor

| ID | Requirement | Verification |
| :--- | :--- | :--- |
| MAG-01 | The project shall be passive and read-only: core, adapters, scenario, and entry point shall have no magnetometer-driver, I2C/SPI, field-generation/cancellation, coil, network, socket, RF, serial, actuator, or control-command interface, and shall not detect/target anomalies or surveil people. | Unit + architecture test + code review |
| MAG-02 | Field observations shall use validated finite local body-frame horizontal components `(bx_ut, by_ut)` in microtesla, positive isotropic component uncertainty, and quality in `(0, 1]` for locally configured unique channels (minimum three). The convention `bx = H cos(psi - delta)`, `by = -H sin(psi - delta)`, magnetic heading `atan2(-by, bx)`, and east-positive true-heading addition shall be documented; the gate shall reject invalid clock, unknown channel, duplicate channel, future timestamp, staleness, excessive uncertainty, low quality, and implausible field magnitude in a deterministic order with reason codes. | Unit + property tests |
| MAG-03 | The robust multi-channel solver shall exhaustively seed from every two-observation pair, maximize residual inliers then minimize capped squared normalized vector residual, hard-exclude residuals beyond the gate, and refine with Huber IRLS weighted component means. It shall fail closed on invalid observations, implausible field magnitude, non-finite accumulator/weight/covariance, or insufficient inliers, and report true heading, heading std, inlier residual RMS, consensus field vector/strength, and inlier/total counts. | Unit + property tests |
| MAG-04 | Channel residuals beyond the fault threshold shall reject the observation including during initialization; consecutive steady-state rejects shall declare a per-channel fault and quarantine that channel; only observations actually accepted into the solved heading shall be reported as accepted; recovery shall require configured consecutive hits within the recovery residual threshold and emit a cleared-fault event. | Unit + scenario simulation |
| MAG-05 | Trust modes shall distinguish `INITIALIZING`, `MONITORING`, `DEGRADED`, and latched `UNTRUSTED`. Channel exclusion/quarantine, heading std above the alert limit, or rejected measurements shall report `DEGRADED`; initial or steady-state heading std above the max, heading jump beyond the gate, residual-gate initialization failure, solver/inlier failure, or invalid clock shall latch `UNTRUSTED` until explicit reset. | Unit + scenario simulation |
| MAG-06 | An `UNTRUSTED` snapshot shall omit heading metrics while preserving available channel ages and fault context; the scenario shall stop on `UNTRUSTED` and report `UNTRUSTED` final-state precedence, `DEGRADED` on supervisor fault or persistent degraded final mode, `INITIALIZING` when uninitialized, and `COMPLETE` only when ending `MONITORING`. | Unit + scenario tests |
| MAG-07 | The magnetic-heading scenario shall validate supervisor health around every scan, publish trust/fault/recovery/health events through versioned runtime events, expose channel online/stale/unknown health, end `DEGRADED` on supervisor fault even if not initialized, and stop fail-closed on supervisor fault or latched `UNTRUSTED`. | Unit + scenario tests |
| MAG-08 | The deterministic seeded magnetic simulation shall exercise horizontal-field vector noise, true-heading motion, declination, timestamp offsets, channel outages, and a channel vector step bias by default, record summary and optional JSONL events labelled `sim` with a non-magnetometer/non-field-generation note, exit `0` only for `COMPLETE` plus `MONITORING`, and fail closed on stale/future/outage/fault/error configurations. | Unit + CLI tests |
| MAG-09 | Runtime bootstrap shall use the `MAGNETIC` revision/event-log environment prefix and strict JSON/JSONL output so evidence is reproducible for the recorded code revision. | Unit + CLI tests |
| MAG-10 | The project shall document a passive magnetic bring-up/evidence-boundary checklist and explicitly distinguish simulation from unvalidated magnetometer hardware, calibration, magnetic-bench/field, anomaly-detection, RF, and navigation use. | Documentation review |

### 2.10 Project 09 — Passive Altitude and Barometric-Channel Integrity Monitor

| ID | Requirement | Verification |
| :--- | :--- | :--- |
| ALT-01 | The project shall be passive and read-only: core, adapters, scenario, and entry point shall have no barometer-driver, pressure-sensor, I2C/SPI, radar/lidar, GNSS, terrain-database, flight-controller, network, socket, RF, serial, actuator, or control-command interface, and shall not persist raw pressure/temperature samples or interfere with airspace systems. | Unit + architecture test + code review |
| ALT-02 | Altitude observations shall use validated finite local scalar `altitude_m` in metres above the configured vertical reference, positive one-sigma `uncertainty_m`, and quality in `(0, 1]` for locally configured unique channels (minimum three). The gate shall reject invalid clock, unknown channel, duplicate channel, future timestamp, staleness, excessive uncertainty, low quality, and out-of-range altitude in a deterministic order with reason codes. | Unit + property tests |
| ALT-03 | The robust multi-channel solver shall exhaustively seed from every two-observation pair, maximize residual inliers then minimize capped squared normalized residual, hard-exclude residuals beyond the gate, and refine with Huber IRLS weighted means. It shall fail closed on invalid observations, non-finite accumulator/weight/covariance, out-of-range consensus altitude, or insufficient inliers, and report consensus altitude, weighted altitude std, inlier residual RMS, and inlier/total counts. | Unit + property tests |
| ALT-04 | Channel residuals beyond the fault threshold shall reject the observation including during initialization; consecutive steady-state rejects shall declare a per-channel fault and quarantine that channel; only observations actually accepted into the solved altitude shall be reported as accepted; recovery shall require configured consecutive hits within the recovery residual threshold and emit a cleared-fault event. | Unit + scenario simulation |
| ALT-05 | Trust modes shall distinguish `INITIALIZING`, `MONITORING`, `DEGRADED`, and latched `UNTRUSTED`. Channel exclusion/quarantine, altitude std above the alert limit, or rejected measurements shall report `DEGRADED`; initial or steady-state altitude std above the max, altitude jump beyond the gate, initialization residual-gate failure, solver/inlier failure, or invalid clock shall latch `UNTRUSTED` until explicit reset. | Unit + scenario simulation |
| ALT-06 | An `UNTRUSTED` snapshot shall omit altitude metrics while preserving available channel ages and fault context; the scenario shall stop on `UNTRUSTED` and report `UNTRUSTED` final-state precedence, `DEGRADED` on supervisor fault or persistent degraded final mode, `INITIALIZING` when uninitialized, and `COMPLETE` only when ending `MONITORING`. | Unit + scenario tests |
| ALT-07 | The altitude-integrity scenario shall validate supervisor health around every scan, publish trust/fault/recovery/health events through versioned runtime events, expose channel online/stale/unknown health, end `DEGRADED` on supervisor fault even if not initialized, and stop fail-closed on supervisor fault or latched `UNTRUSTED`. | Unit + scenario tests |
| ALT-08 | The deterministic seeded altitude simulation shall exercise scalar altitude noise, linear altitude motion, timestamp offsets, channel outages, and a channel scalar step bias by default, record summary and optional JSONL events labelled `sim` with a non-barometer/non-pressure-sensor note, exit `0` only for `COMPLETE` plus `MONITORING`, and fail closed on stale/future/outage/fault/error configurations. | Unit + CLI tests |
| ALT-09 | Runtime bootstrap shall use the `ALTITUDE` revision/event-log environment prefix and strict JSON/JSONL output so evidence is reproducible for the recorded code revision. | Unit + CLI tests |
| ALT-10 | The project shall document a passive altitude bring-up/evidence-boundary checklist and explicitly distinguish simulation from unvalidated barometer/pressure-sensor hardware, pressure conversion, calibration, radar/lidar/GNSS, barometric-bench/field, and vertical-navigation use. | Documentation review |

### 2.11 Project 10 — Passive Attitude and Inertial-Channel Integrity Monitor

| ID | Requirement | Verification |
| :--- | :--- | :--- |
| ATT-01 | The project shall be passive and read-only: core, adapters, scenario, and entry point shall have no IMU, gyroscope, accelerometer, or magnetometer driver, I2C/SPI, raw inertial acquisition, calibration/bias-estimation routine, GNSS/magnetometer aiding, flight-controller, network, socket, RF, serial, actuator, or control-command interface, and shall not persist raw inertial samples or interfere with airspace systems. | Unit + architecture test + code review |
| ATT-02 | Attitude observations shall use validated finite local intrinsic yaw-pitch-roll Euler angles in radians, unit quaternions in scalar-last `(x, y, z, w)` order with active `R = Rz(yaw) @ Ry(pitch) @ Rx(roll)`, positive one-sigma `uncertainty_rad`, and quality in `(0, 1]` for locally configured unique channels (minimum three). Canonical roll/pitch bounds and yaw wrap shall be enforced. The gate shall reject invalid clock, unknown channel, duplicate channel, future timestamp, staleness, excessive uncertainty, low quality, and out-of-range roll/pitch in a deterministic order with reason codes. | Unit + property tests |
| ATT-03 | The robust multi-channel solver shall measure geodesic quaternion residuals in `[0, pi]` with sign folding, exhaustively seed from every two-observation pair, maximize residual inliers then minimize capped squared normalized residual, hard-exclude residuals beyond the gate, and refine with Huber IRLS weighted quaternion means. It shall fail closed on invalid observations, non-finite accumulator/weight/covariance, implausible consensus pitch, or insufficient inliers, and report consensus quaternion/canonical Euler attitude, weighted attitude std, inlier residual RMS, and inlier/total counts. | Unit + property tests |
| ATT-04 | Geodesic residuals beyond the fault threshold shall reject the observation including during initialization; consecutive steady-state rejects shall declare a per-channel fault and quarantine that channel; only observations actually accepted into the solved attitude shall be reported as accepted; recovery shall require configured consecutive hits within the recovery residual threshold against the prior consensus without motion compensation and emit a cleared-fault event. | Unit + scenario simulation |
| ATT-05 | Trust modes shall distinguish `INITIALIZING`, `MONITORING`, `DEGRADED`, and latched `UNTRUSTED`. Channel exclusion/quarantine, attitude std above the alert limit, or rejected measurements shall report `DEGRADED`; initial or steady-state attitude std above the max, attitude jump beyond the gate, initialization residual-gate failure, solver/inlier failure, or invalid clock shall latch `UNTRUSTED` until explicit reset. | Unit + scenario simulation |
| ATT-06 | An `UNTRUSTED` snapshot shall omit attitude metrics while preserving available channel ages and fault context; the scenario shall stop on `UNTRUSTED` and report `UNTRUSTED` final-state precedence, `DEGRADED` on supervisor fault or persistent degraded final mode, `INITIALIZING` when uninitialized, and `COMPLETE` only when ending `MONITORING`. | Unit + scenario tests |
| ATT-07 | The attitude-integrity scenario shall validate supervisor health around every scan, publish trust/fault/recovery/health events through versioned runtime events, expose channel online/stale/unknown health, end `DEGRADED` on supervisor fault even if not initialized, and stop fail-closed on supervisor fault or latched `UNTRUSTED`. | Unit + scenario tests |
| ATT-08 | The deterministic seeded attitude simulation shall exercise per-axis attitude noise, linear synthetic Euler motion, timestamp offsets, channel outages, and a channel yaw step bias by default, record summary and optional JSONL events labelled `sim` with a non-IMU/non-inertial-sensor note, exit `0` only for `COMPLETE` plus `MONITORING`, and fail closed on stale/future/outage/fault/error configurations. | Unit + CLI tests |
| ATT-09 | Runtime bootstrap shall use the `ATTITUDE` revision/event-log environment prefix and strict JSON/JSONL output so evidence is reproducible for the recorded code revision. | Unit + CLI tests |
| ATT-10 | The project shall document a passive attitude/inertial-channel bring-up/evidence-boundary checklist and explicitly distinguish simulation from unvalidated IMU/gyroscope/accelerometer/magnetometer hardware, raw inertial acquisition, calibration/AHRS fusion, GNSS/magnetometer aiding, inertial-bench/field, and certified attitude/navigation use. | Documentation review |

## 3. Non-functional requirements

| ID | Requirement |
| :--- | :--- |
| N-01 | Core decision logic shall be importable without camera, GPIO, MAVLink, serial, motor-driver, ML, RF, timing receiver, audio/microphone, magnetometer/field-generation, barometer/pressure-sensor/radar/lidar/GNSS/terrain, IMU/gyroscope/accelerometer/inertial-sensor hardware, socket, network, system-clock write, flight-controller, or actuator dependencies. |
| N-02 | Public functions and dataclasses shall have type hints and deterministic behavior where practical. |
| N-03 | Pure logic shall be covered by unit tests that run on a laptop without special hardware. |
| N-04 | Runtime code shall fail safe on exceptions and lost links. |
| N-05 | Documentation shall distinguish simulation, bench, and field evidence. |
| N-06 | The repository shall remain buildable as ten independent Python packages. |

## 4. Constraints and assumptions

- Python 3.10+ for the test/tooling layer.
- The UAV flight controller is ArduPilot/Cube Orange+; the simulator is ArduPilot SITL with
  Gazebo Harmonic.
- The helmet device is a Raspberry Pi Zero 2 W with ArduCam global-shutter camera,
  VL53L1X ToF sensor, and MG90S servo.
- The ground patrol UGV assumes a differential-drive chassis with a microcontroller that
  provides fused local-frame pose and forward range over a serial link and enforces an
  independent motor watchdog. That firmware is not included or validated in this repository.
- The passive RF perimeter project assumes locally configured sensor positions, receive-only
  bearing sensor nodes, and an isolated/authorized UDP sensor network. No RF front end,
  antenna calibration, cross-node clock synchronization, or datagram authentication is
  included or validated.
- The navigation integrity project assumes only configured GNSS position and odometry
  velocity reports already expressed in local north/east metres and metres per second with
  comparable monotonic timestamps and defensible sigma/quality values. No GNSS receiver,
  antenna, serial adapter, coordinate conversion, time synchronization, odometry
  calibration, or real navigation capture is included or validated.
- The timing-integrity project assumes only configured primary/backup source-minus-local
  clock offset reports in local offset seconds with comparable monotonic timestamps and
  defensible uncertainty/quality values. No PPS/GNSS timing receiver, oscillator, serial
  adapter, NTP/PTP network client, system-clock write, RF capture, traceable time
  calibration, or real timing capture is included or validated.
- The acoustic-bearing project assumes only configured planar microphone coordinates in
  local east/north metres and local node-minus-reference TDOA scalar reports in seconds
  with comparable monotonic timestamps, positive uncertainty, and quality values. No
  microphone array, audio-capture front end, raw audio/waveform processing, acoustic
  calibration, privacy/legal review for acoustic collection, near-field/multipath model,
  serial/network adapter, or real acoustic capture is included or validated.
- The magnetic-heading project assumes only configured, aligned, calibrated body-frame
  horizontal-field components `(bx_ut, by_ut)` in microtesla from local read-only channels
  with comparable monotonic timestamps, positive isotropic component uncertainty, and
  quality values, plus a documented east-positive declination. No magnetometer driver,
  I2C/SPI bus, sensor calibration, hard/soft-iron compensation, tri-axial tilt model,
  magnetic-anomaly model, field generator/coil, bench/field characterization, or real
  magnetometer capture is included or validated.
- The altitude-integrity project assumes only configured, calibrated local scalar altitude
  observations in metres above a documented vertical reference from read-only channels
  with comparable monotonic timestamps, positive one-sigma altitude uncertainty, and quality
  values. No barometer/pressure-sensor driver, I2C/SPI bus, pressure-to-altitude
  conversion, temperature compensation, sensor calibration, radar/lidar/GNSS input,
  terrain database, flight-controller link, atmospheric model, bench/field
  characterization, or real barometric capture is included or validated.
- The attitude-integrity project assumes only configured local intrinsic yaw-pitch-roll
  attitude observations in radians with documented body/vehicle frame and sign conventions
  from read-only channels with comparable monotonic timestamps, positive one-sigma attitude
  uncertainty, and quality values. No IMU, gyroscope, accelerometer, or magnetometer
  driver, I2C/SPI bus, raw-sample acquisition, gyro integration, bias/scale/misalignment
  calibration, AHRS fusion, magnetometer/GNSS aiding, frame alignment, vibration/
  temperature model, flight-controller link, bench/field characterization, or real
  inertial capture is included or validated.
- Field use, radio reception, acoustic testing, magnetic work, barometric/altitude work,
  and inertial/attitude work (including any future GNSS, timing-receiver, microphone-array,
  audio, magnetometer, magnetic-bench, barometer, pressure-sensor, IMU, gyroscope,
  accelerometer, or inertial-sensor integration) are subject to local law,
  airspace/spectrum/privacy rules, and the operator's safety and legal review. Do not
  generate real GNSS/RF/acoustic/magnetic interference, drive coils or field generators,
  manipulate live timing services, record raw audio, raw inertial samples, or
  personal/location data, detect magnetic anomalies, interfere with airspace systems,
  connect an altitude or attitude monitor to a flight-control loop, or use any prototype
  for surveillance/targeting/effector control.
- No trained model weights are guaranteed to be present in the repository.

## 5. Release acceptance gate

A software release may be tagged only when:

1. CI is green for all ten packages on Python 3.10, 3.11, and 3.12.
2. Core unit tests pass, cover the safety gates listed above, and meet the 90% coverage
   floor; strict `mypy` passes for all packages.
3. README and safety docs match the code's actual limits.
4. No known secrets are present in the working tree or current history.
5. Hardware-dependent claims are marked as `BENCH REQUIRED` or `FIELD REQUIRED`.
6. A changelog entry and a known-limitations section exist.

## 6. Traceability

Requirement IDs are referenced by tests in `tests/` and by the validation matrix in
[`validation_plan.md`](validation_plan.md). New safety-relevant behavior must add or update
a requirement, a test, and the risk register.
