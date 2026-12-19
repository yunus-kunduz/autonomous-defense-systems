# Changelog

All notable changes are documented here. The project follows a lightweight semantic
versioning approach: `MAJOR` for incompatible safety/API changes, `MINOR` for new tested
capabilities, `PATCH` for fixes and documentation.

## [Unreleased]

### Added

- `stage-1/README.md` as the index for the ten subsystem projects.
- Braking-aware O3 person e-stop clearance, a signed motor-PWM contract, per-joint motor limits, and regression tests across the Python and C suites.

### Changed

- Reorganized the repository: the ten subsystem projects moved from the repository root to `stage-1/`; `stage-2/` keeps the integrated vehicle programs. Updated the Makefile, CI workflows, issue templates, README, CONTRIBUTING and docs links.
- Retitled the repository to "Embedded Autonomy and Passive Sensor Integrity" and updated the GitHub description and topics.

### Fixed

- Geofence point-in-polygon parity for both polygon windings (a breach could be missed).
- GNSS plausibility reference now re-acquires after a sustained consistent displacement instead of locking GNSS out permanently.
- Sample-and-hold data is never reported fresh; latched critical faults no longer clear on held data.
- Out-of-sequence measurement watermark no longer advances on rejected measurements.
- DAA vertical escape now moves away from the intruder instead of always climbing.
- Landing `LAND` decision now requires being over the pad; transition requests during a transition no longer strand the state machine.
- Ed25519 verification rejects small-order public keys; update-boundary snapshots require real booleans.
- AST boundary scans cover dotted imports, aliases and keyword arguments; source digests filter excluded directories relative to the project root.
- SIL reference model mirrors the C watchdog `required_mask == 0` default.
- Geofence containment outranks energy RTB/DIVERT in the Monte Carlo screening.
- Firmware: signed PWM reaches the HAL, payload-gate confirmation requires fresh inputs, BMS discharge requires a closed contactor, bay-seal status is evaluated live, and the IWDG unlock sequence and cell-driver/timer configuration are corrected.
- UGV differential-drive yaw convention made physically consistent (compass heading, CCW-positive rate).
- Acoustic initialization now residual-gates observations; faulted channels are excluded from `active_channels`; bearing standard deviation applies the delta-method normalization.
- RF triangulation seed selection uses a redescending loss, so a gross bearing outlier no longer biases the fused position.
- Distance tracker validates `min_dt_s`; detector initialization cleans up GPIO/PWM on failure; patrol state machine raises a proper error for invalid transitions.
- P6 analysis summary status is derived from the sub-suite flags, the gait minimum margin is computed across active scenarios, and `mission_profiles.csv` is validated field by field.

## [0.15.0] — 2026-12-16

### Added

- Project 10, `10-passive-attitude-integrity-monitor` (`attitude-integrity` package):
  - pure standard-library core with finite scalar clock math, intrinsic Z-Y-X Euler/quaternion
    attitude conversions, geodesic residual math, and robust multi-channel quaternion attitude
    solving;
  - exhaustive two-observation sign-aligned quaternion seed selection maximizing geodesic
    residual inlier count then minimizing capped squared normalized attitude residual, hard
    residual inlier gating, Huber IRLS refinement, weighted attitude standard deviation,
    inlier residual RMS, roll-zero gimbal-lock Euler extraction convention, and fail-closed
    `AttitudeError` on invalid observations, non-finite accumulators/weights/covariance,
    implausible consensus pitch, or insufficient inliers;
  - read-only attitude observation/config validation, deterministic clock/channel/duplicate/
    future/staleness/uncertainty/quality/roll-pitch-range measurement gate with stable
    reasons, yaw wrap, intrinsic yaw-pitch-roll radians, scalar-last `(x, y, z, w)`
    quaternions with active `R = Rz(yaw) @ Ry(pitch) @ Rx(roll)`, and per-channel
    online/stale/unknown health monitoring;
  - attitude-integrity monitor with initialization geodesic residual rejection, steady-state
    residual rejection, consecutive-reject channel fault declaration, quarantine,
    consecutive-recovery-hit hysteresis, attitude-uncertainty, attitude-jump, invalid-clock,
    and residual-gate fail-closed latches, explicit `INITIALIZING`/`MONITORING`/`DEGRADED`/
    `UNTRUSTED` modes, latched snapshot attitude-metrics omission, non-faulted
    `active_channels`/`faulted_channels` snapshot semantics, and explicit `reset()`;
  - stdlib-only runtime support (clock, config fingerprint, JSONL events, heartbeat
    supervisor, runtime session) under `ATTITUDE_CODE_REVISION` and `ATTITUDE_EVENT_LOG`;
  - read-only `AttitudeObservationSource` protocol, `ScriptedAttitudeSource`, and seeded
    `SimulatedAttitudeEnvironment` with four logical inertial channels, linear synthetic
    Euler motion, per-axis Gaussian attitude noise, timestamp offsets, channel outages, and
    deterministic yaw step-bias windows;
  - finite attitude-integrity scenario reporting accepted/rejected measurements, channel
    faults, quarantine/recovery, mode transitions, channel ages, supervisor-fault `DEGRADED`
    precedence, and fail-closed stop on latched `UNTRUSTED`;
  - dependency-free deterministic simulation (`sim_attitude_integrity.py` /
    `attitude-integrity-sim`) with default `IMU2` +0.45 rad yaw step-bias injection at steps
    25–36, summary JSON, optional JSONL events, non-IMU/non-inertial-sensor `sim` note, and
    non-zero fail-closed exit codes;
  - unit, Hypothesis property, scenario, simulation, runtime/session, and read-only
    no-IMU/no-raw-inertial-acquisition/no-flight-controller architecture tests;
  - project README and passive attitude bring-up/evidence-boundary checklist.
- `docs/adr/0009-attitude-integrity-safety-architecture.md` and requirements
  `ATT-01`–`ATT-10`.
- Root Makefile and CI matrix entries for the tenth package, including lint/strict mypy/
  coverage, wheel/sdist build, wheel smoke import, and simulation entry-point smoke check.
- Project 10 mutation-testing target for the safety-critical core, session, and supervisor.

### Changed

- Package versions are now `0.15.0` across all ten packages.
- README, requirements, architecture, validation plan, risk register (`R-73`–`R-80`), FMEA
  (`ATT-01`–`ATT-09`), roadmap, citation metadata, contributing/security guides, and project
  page now cover Project 10 and its passive, no-IMU/no-raw-inertial-acquisition/
  no-flight-controller simulation evidence boundary.
- Automated suite expanded to 2091 tests (Project 10: 320), with 99.95% statement/branch
  coverage for Project 10. CI lints, type-checks, tests, builds, and smoke-tests all ten
  distributions.
- Project 10 mutation baseline: 2368/2798 killed (84.6%), 425 survivors, 5 timeouts, and 0
  suspicious or skipped mutants. Survivors are concentrated in `attitude.py` (185),
  `integrity.py` (161), and `measurement.py` (67), with 6 in clock math and 6 in
  session/supervisor, and remain to be triaged in detail as missing tests versus equivalent
  mutants. The 5 timeouts are in `AttitudeSolution.__post_init__` validation-label mutants.

### Safety

- Project 10 is passive and read-only: it contains no IMU, gyroscope, accelerometer, or
  magnetometer driver, I2C/SPI bus, raw inertial-sample acquisition, gyro integration,
  bias/scale/misalignment calibration, AHRS sensor fusion, magnetometer/GNSS aiding, frame
  alignment, flight controller/autopilot, network client, socket, RF, serial, actuator, or
  control-command interface. Simulation is deterministic local quaternion-attitude evidence
  only, not IMU, gyroscope, accelerometer, magnetometer, calibrated-AHRS, inertial-bench/
  field, SITL, or certified attitude/navigation validation.
- The attitude monitor assumes local intrinsic yaw-pitch-roll observations in radians with
  documented frame/sign conventions, active `R = Rz(yaw) @ Ry(pitch) @ Rx(roll)`,
  scalar-last quaternions, positive one-sigma uncertainty, and quality in `(0, 1]`.
  Gyroscope/accelerometer physics, bias drift, scale/misalignment, vibration, temperature,
  latency, frame/alignment transforms, gyro integration, calibration, and real channel
  characterization remain outside this prototype. Quarantine recovery compares observations
  with the previous consensus without motion compensation, so `recovery_residual_rad` must
  exceed expected per-scan attitude change. It must not be used as the sole attitude source,
  connected to an IMU driver or flight-control loop, or used for airspace interference. Any
  future passive inertial-channel bench integration requires separate safety, privacy,
  legal, and hardware review. Existing Project 01–09 hardware/bench/field limitations and
  credential-rotation requirements remain.

## [0.14.0] — 2026-12-16

### Added

- Project 09, `09-passive-altitude-integrity-monitor` (`altitude-integrity` package):
  - pure standard-library core with finite scalar clock math, local scalar altitude
    difference/vertical-rate helpers, and robust multi-channel altitude solving;
  - exhaustive two-observation seed selection maximizing residual inlier count then
    minimizing capped squared normalized altitude residual, hard residual inlier gating,
    Huber IRLS refinement, weighted altitude standard deviation, inlier residual RMS, and
    fail-closed `AltitudeError` on invalid observations, non-finite accumulators/weights/
    covariance, out-of-range consensus altitude, or insufficient inliers;
  - read-only altitude observation/config validation, deterministic clock/channel/duplicate/
    future/staleness/uncertainty/quality/altitude-range measurement gate with stable
    reasons, and per-channel online/stale/unknown health monitoring;
  - altitude-integrity monitor with initialization residual rejection, steady-state
    residual rejection, consecutive-reject channel fault declaration, quarantine,
    consecutive-recovery-hit hysteresis, altitude-uncertainty, altitude-jump, invalid-clock,
    and residual-gate fail-closed latches, explicit `INITIALIZING`/`MONITORING`/`DEGRADED`/
    `UNTRUSTED` modes, latched snapshot altitude-metrics omission, non-faulted
    `active_channels`/`faulted_channels` snapshot semantics, and explicit `reset()`;
  - stdlib-only runtime support (clock, config fingerprint, JSONL events, heartbeat
    supervisor, runtime session) under `ALTITUDE_CODE_REVISION` and `ALTITUDE_EVENT_LOG`;
  - read-only `AltitudeObservationSource` protocol, `ScriptedAltitudeSource`, and seeded
    `SimulatedAltitudeEnvironment` with four logical barometric channels, linear true-altitude
    motion, scalar altitude noise, timestamp offsets, channel outages, and deterministic
    channel scalar step-bias windows;
  - finite altitude-integrity scenario reporting accepted/rejected measurements, channel
    faults, quarantine/recovery, mode transitions, channel ages, supervisor-fault `DEGRADED`
    precedence, and fail-closed stop on latched `UNTRUSTED`;
  - dependency-free deterministic simulation (`sim_altitude_integrity.py` /
    `altitude-integrity-sim`) with default `BAR2` +18 m step-bias injection at steps 25–36,
    summary JSON, optional JSONL events, non-barometer/non-pressure-sensor `sim` note, and
    non-zero fail-closed exit codes;
  - unit, Hypothesis property, scenario, simulation, runtime/session, and read-only
    no-barometer/no-pressure-sensor/no-flight-controller architecture tests;
  - project README and passive altitude bring-up/evidence-boundary checklist.
- `docs/adr/0008-altitude-integrity-safety-architecture.md` and requirements
  `ALT-01`–`ALT-10`.
- Root Makefile and CI matrix entries for the ninth package, including lint/strict mypy/
  coverage, wheel/sdist build, wheel smoke import, and simulation entry-point smoke check.
- Project 09 mutation-testing target for the safety-critical core, session, and supervisor.

### Changed

- Repository display title is now **Autonomous Systems, Passive Sensor Integrity and Defense
  Research** in README, Pages, and citation metadata; repository name/URL is unchanged and
  the GitHub description now covers passive sensor integrity and altitude-channel monitoring.
- Package versions are now `0.14.0` across all nine packages.
- README, requirements, architecture, validation plan, risk register (`R-65`–`R-72`), FMEA
  (`ALT-01`–`ALT-09`), roadmap, citation metadata, contributing/security guides, and project
  page now cover Project 09 and its passive, no-barometer/no-pressure-sensor/no-flight-
  controller simulation evidence boundary.
- Automated suite expanded to 1771 tests (Project 09: 298), with 99.33% statement/branch
  coverage for Project 09. CI lints, type-checks, tests, builds, and smoke-tests all nine
  distributions.
- Project 09 mutation baseline: 1824/2178 killed (83.7%), 353 survivors, 0 timeouts, and 1
  tool-classified suspicious mutant, no skipped mutants. Survivors are concentrated in
  `altitude.py` (145), `integrity.py` (149), and `measurement.py` (52), with 8 in clock
  math/session/supervisor, and remain to be triaged in detail as missing tests versus
  equivalent mutants. The suspicious mutant changes the `AltitudeSnapshot.__post_init__`
  `residual_rms_m` field assignment to `RESIDUAL_RMS_M`.

### Safety

- Project 09 is passive and read-only: it contains no barometer or pressure-sensor driver,
  I2C/SPI bus, radar/lidar altimeter or GNSS interface, raw pressure/temperature acquisition,
  terrain database, flight controller/autopilot, network client, socket, RF, serial, actuator,
  or control-command interface. Simulation is deterministic local scalar-altitude evidence
  only, not barometer, pressure-sensor, calibrated-altimeter, radar/lidar, GNSS,
  barometric-bench/field, SITL, or certified vertical-navigation validation.
- The altitude monitor assumes local scalar altitude in metres above a documented vertical
  reference with positive one-sigma uncertainty and quality in `(0, 1]`; pressure-to-altitude
  conversion, temperature compensation, sensor calibration, reference-height handling, and
  real channel characterization remain outside this prototype. It must not be used as the
  sole altitude source, connected to a flight-control loop or barometer hardware, or used for
  airspace interference. Any future passive barometric-channel bench integration requires
  separate safety, privacy, legal, and hardware review. Existing Project 01–08 hardware/
  bench/field limitations and credential-rotation requirements remain.

## [0.13.0] — 2026-12-16

### Added

- Project 08, `08-passive-magnetic-heading-monitor` (`magnetic-heading` package):
  - pure standard-library core with finite scalar clock math, body-forward/body-right
    horizontal magnetic-field geometry (`bx = H cos(psi - delta)`, `by = -H sin(psi - delta)`),
    magnetic/true heading conversion, east-positive declination, and angular wrap helpers;
  - robust multi-channel heading solver with exhaustive two-observation seeding (maximum
    residual inlier count, then minimum capped squared normalized vector residual), hard
    residual inlier gating, Huber IRLS refinement, linearized heading standard deviation,
    inlier residual RMS, consensus field vector/strength, and fail-closed `HeadingError` on
    invalid observations, implausible field magnitude, non-finite accumulators/weights/
    covariance, or insufficient inliers;
  - read-only field observation/spec validation, deterministic clock/channel/duplicate/
    future/staleness/uncertainty/quality/field-magnitude measurement gate with stable
    reasons, and per-channel online/stale/unknown health monitoring;
  - magnetic-heading integrity monitor with initialization residual rejection, steady-state
    residual rejection, consecutive-reject channel fault declaration, quarantine,
    consecutive-recovery-hit hysteresis, heading-uncertainty and heading-jump fail-closed
    latches, explicit `INITIALIZING`/`MONITORING`/`DEGRADED`/`UNTRUSTED` modes, latched
    snapshot heading-metrics omission, non-faulted `active_channels`/`faulted_channels`
    snapshot semantics, and explicit `reset()`;
  - stdlib-only runtime support (clock, config fingerprint, JSONL events, heartbeat
    supervisor, runtime session) under `MAGNETIC_CODE_REVISION` and `MAGNETIC_EVENT_LOG`;
  - read-only `MagneticObservationSource` protocol, `ScriptedMagneticSource`, and seeded
    `SimulatedMagneticEnvironment` with four aligned logical channels, heading motion,
    declination, field-vector noise, timestamp offsets, channel outages, and deterministic
    channel vector step-bias windows;
  - finite magnetic-heading scenario reporting accepted/rejected measurements, channel
    faults, quarantine/recovery, mode transitions, channel ages, supervisor-fault
    `DEGRADED` precedence, and fail-closed stop on latched `UNTRUSTED`;
  - dependency-free deterministic simulation (`sim_magnetic_heading.py` /
    `magnetic-heading-sim`) with default `MAG2` vector step-bias injection at step 25,
    summary JSON, optional JSONL events, non-magnetometer/non-field-generation `sim` note,
    and non-zero fail-closed exit codes;
  - unit, Hypothesis property, scenario, simulation, runtime/session, and read-only
    no-magnetometer/no-field-generation architecture tests;
  - project README and passive magnetic bring-up/evidence-boundary checklist.
- `docs/adr/0007-magnetic-heading-safety-architecture.md` and requirements
  `MAG-01`–`MAG-10`.
- Root Makefile and CI matrix entries for the eighth package, including lint/strict mypy/
  coverage, wheel/sdist build, wheel smoke import, and simulation entry-point smoke check.
- Project 08 mutation-testing target for the safety-critical core, session, and supervisor.

### Changed

- Package versions are now `0.13.0` across all eight packages.
- README, requirements, architecture, validation plan, risk register (`R-57`–`R-64`), FMEA
  (`M-01`–`M-09`), roadmap, citation metadata, contributing/security guides, and project
  page now cover Project 08 and its passive, no-magnetometer/no-field-generation simulation
  evidence boundary.
- Automated suite expanded to 1473 tests (Project 08: 328), with 99.15% statement/branch
  coverage for Project 08. CI lints, type-checks, tests, builds, and smoke-tests all eight
  distributions.
- Project 08 mutation baseline: 2027/2491 killed (81.4%), 422 survivors, 41 timeouts, and 1
  tool-classified suspicious mutant, no skipped mutants. First-pass survivor triage
  categorized survivors predominantly as validation/diagnostic text and `require_finite`
  labels, error-detail/`None` arguments, equivalent optional/default or `strict=None`
  variants, and dataclass-validation messages, with smaller reset/process/solver
  internal-state variants not distinguished by current tests. The timeouts are in dataclass
  validation-label mutants (`HeadingSolverConfig.__post_init__` and
  `MagneticObservation.__post_init__`); the suspicious mutant removes the `bx_ut` error
  detail in `solve_heading`.

### Safety

- Project 08 is passive and read-only: it contains no magnetometer driver, I2C/SPI bus,
  field generation/cancellation, coil/demagnetizer control, raw sensor acquisition,
  anomaly-targeting or surveillance logic, network client, socket, RF, serial, actuator, or
  control-command interface. Simulation is deterministic horizontal-field vector evidence
  only, not magnetometer, calibrated-compass, magnetic-bench/field, anomaly-detection, RF,
  SITL, or navigation-certification validation.
- Magnetic-field generation/cancellation, anomaly targeting, surveillance, or
  effector/control integration is not supported. Any future magnetometer-channel bench
  integration requires separate safety, privacy, legal, and hardware review and must not
  generate fields or connect to a control loop.
- Local body-forward/body-right horizontal-field geometry, east-positive declination, and
  tuning against simulated noise are research baselines, not a calibrated tri-axial compass
  or certified heading/navigation integrity implementation. Existing Project 01–07
  hardware/bench/field limitations and credential-rotation requirements remain.

## [0.12.0] — 2026-12-16

### Added

- Project 07, `07-passive-acoustic-bearing-monitor` (`acoustic-bearing` package):
  - pure standard-library core with finite scalar clock math, validated planar microphone
    positions/reference/non-collinear aperture, compass angular wrap, and far-field TDOA
    prediction `tdoa_i = -(delta_p_i · u)/c`;
  - robust far-field bearing solver with exhaustive two-observation seeding (maximum inlier
    count, then minimum capped squared normalized residual), hard residual inlier gating,
    Huber IRLS refinement, covariance-derived bearing standard deviation, inlier residual
    RMS, and fail-closed `BearingError` on degenerate geometry/eigenvalue, inconsistent
    direction norm, non-finite arrays/covariance, or insufficient inliers;
  - read-only TDOA observation/spec validation, deterministic clock/reference/node/
    duplicate/staleness/uncertainty/quality measurement gate with stable reasons, and
    per-channel online/stale/unknown health monitoring;
  - acoustic-bearing integrity monitor with steady-state residual rejection, consecutive-
    reject channel fault declaration, quarantine, consecutive-recovery-hit hysteresis,
    bearing-uncertainty and bearing-jump fail-closed latches, explicit `INITIALIZING`/
    `MONITORING`/`DEGRADED`/`UNTRUSTED` modes, latched snapshot bearing-metrics omission,
    and explicit `reset()`;
  - stdlib-only runtime support (clock, config fingerprint, JSONL events, heartbeat
    supervisor, runtime session) under `ACOUSTIC_CODE_REVISION` and `ACOUSTIC_EVENT_LOG`;
  - read-only `AcousticObservationSource` protocol, `ScriptedAcousticSource`, and seeded
    `SimulatedAcousticEnvironment` with four-microphone square planar array, bearing
    motion, TDOA noise, timestamp offsets, channel outages, and deterministic channel
    step-bias windows;
  - finite acoustic scenario reporting accepted/rejected measurements, channel faults,
    quarantine/recovery, mode transitions, channel ages, supervisor-fault `DEGRADED`
    precedence, and fail-closed stop on latched `UNTRUSTED`;
  - dependency-free deterministic simulation (`sim_acoustic_bearing.py` /
    `acoustic-bearing-sim`) with default `MIC2` step-bias injection at step 25, summary
    JSON, optional JSONL events, non-audio/non-hardware `sim` note, and non-zero
    fail-closed exit codes;
  - unit, Hypothesis property, scenario, simulation, runtime/session, and read-only
    no-audio/no-hardware architecture tests;
  - project README and passive acoustic bring-up/evidence-boundary checklist.
- `docs/adr/0006-acoustic-bearing-safety-architecture.md` and requirements
  `ACO-01`–`ACO-10`.
- Root Makefile and CI matrix entries for the seventh package, including lint/strict mypy/
  coverage, wheel/sdist build, wheel smoke import, and simulation entry-point smoke check.
- Project 07 mutation-testing target for the safety-critical core, session, and supervisor.

### Changed

- Package versions are now `0.12.0` across all seven packages.
- README, requirements, architecture, validation plan, risk register (`R-49`–`R-56`), FMEA
  (`A-01`–`A-09`), roadmap, citation metadata, contributing/security guides, and project
  page now cover Project 07 and its passive, no-audio-capture simulation evidence boundary.
- Automated suite expanded to 1145 tests (Project 07: 302), with 98.84% statement/branch
  coverage for Project 07. CI lints, type-checks, tests, builds, and smoke-tests all seven
  distributions.
- Project 07 mutation baseline: 2022/2442 killed (82.8%), 413 survivors, 6 timeouts, and 1
  tool-classified suspicious mutant. First-pass survivor triage categorized survivors
  predominantly as validation/diagnostic text and casing, `require_finite` labels,
  equivalent optional/default argument variants, and dataclass-validation messages, with
  smaller reset/process/solver internal-state variants not distinguished by current tests.

### Safety

- Project 07 is passive and read-only: it contains no audio capture, raw-audio persistence,
  waveform synthesis, microphone/array hardware driver, network client, socket, RF, serial,
  actuator, or control-command interface. Simulation is deterministic TDOA scalar evidence
  only, not audio, microphone, acoustic-array, waveform, RF, bench, field, SITL, or
  certified acoustic-localization validation.
- Acoustic interference, surveillance/targeting, raw-audio recording, or effector/control
  integration is not supported. Any future acoustic-array bench integration requires
  separate privacy, legal, safety, and hardware review and must not retain raw audio or
  connect to a control loop.
- Local planar TDOA geometry, linear far-field propagation, and tuning against simulated
  noise are research baselines, not certified acoustic integrity or localization. Existing
  Project 01–06 hardware/bench/field limitations and credential-rotation requirements
  remain.

## [0.11.0] — 2026-12-16

### Added

- Project 06, `06-passive-timing-integrity-monitor` (`timing-integrity` package):
  - pure standard-library core with finite local clock-offset/drift validation,
    source-configured primary `REFERENCE` (`PPS`) and optional `BACKUP` (`TOD`) offset
    validation, deterministic measurement gating with stable rejection reasons, and
    per-source online/stale/unknown health monitoring;
  - bounded two-state clock-offset filter with maximum time-step checking, constant-drift
    prediction, drift-process covariance, Joseph-form offset updates, scalar innovation
    variance, Mahalanobis distance, and fail-closed singular/non-finite filter errors;
  - timing-integrity monitor with scalar chi-square innovation gating, consecutive-reject
    source fault declaration, quarantine, consecutive-hit recovery hysteresis,
    protection-level and primary-staleness holdover reporting, explicit
    `INITIALIZING`/`LOCKED`/`HOLDOVER`/`UNTRUSTED` modes, and latched `UNTRUSTED` for
    covariance/holdover-horizon/clock/filter failures requiring explicit reset;
  - stdlib-only runtime support (clock, config fingerprint, JSONL events, heartbeat
    supervisor, runtime session) under `TIMINGINT_CODE_REVISION` and `TIMINGINT_EVENT_LOG`;
  - read-only `TimingSensorSource` protocol, `ScriptedTimingSource`, and seeded
    `SimulatedTimingEnvironment` with PPS/TOD offset noise, timestamp offsets, step-fault
    windows, and primary/backup outages;
  - finite timing scenario reporting accepted/rejected measurements, source faults,
    quarantine/recovery, holdover/mode transitions, supervisor-fault `DEGRADED` precedence,
    and fail-closed stop on latched `UNTRUSTED`;
  - dependency-free deterministic simulation (`sim_timing_integrity.py` /
    `timing-integrity-sim`) with default primary-reference offset step fault at step 25,
    summary JSON, optional JSONL events, non-hardware `sim` note, and non-zero fail-closed
    exit codes;
  - unit, Hypothesis property, scenario, simulation, runtime/session, and read-only
    architecture tests;
  - project README and passive timing bring-up/evidence-boundary checklist.
- `docs/adr/0005-timing-integrity-safety-architecture.md` and requirements
  `TIM-01`–`TIM-10`.
- Root Makefile and CI matrix entries for the sixth package, including wheel/sdist build,
  wheel smoke import, and simulation entry-point smoke check.
- Project 06 mutation-testing target for the safety-critical core, session, and supervisor.

### Changed

- Package versions are now `0.11.0` across all six packages.
- README, requirements, architecture, validation plan, risk register (`R-41`–`R-48`), FMEA
  (`T-01`–`T-09`), roadmap, citation metadata, contributing/security guides, and project
  page now cover Project 06 and its read-only simulation evidence boundary.
- Automated suite expanded to 843 tests (Project 06: 265), with 99.87% statement/branch
  coverage for Project 06. CI builds and smoke-tests all six distributions.
- Project 06 mutation baseline: 1732/1872 killed (92.5%), 139 survivors, 1
  tool-classified suspicious mutant, and no timeouts. Survivor triage added threshold,
  configuration, event, ordering, normalization, and reset/recovery tests; remaining
  survivors are predominantly diagnostic text, `require_finite` labels, equivalent
  internal-state variants, and unreachable partial-initialization guards.

### Safety

- Project 06 is passive and read-only: it contains no PPS/NTP network client, RF front end,
  timing receiver, oscillator, antenna, serial adapter, system-clock write, actuator, or
  control-command interface. Simulation is not PPS, NTP, receiver, oscillator, bench, field,
  or certified timing-integrity/time-transfer validation.
- Live timing-service manipulation and RF interference are not generated or supported. Real
  hardware integration requires separate safety and legal review; the monitor must never
  steer an oscillator/system clock or be connected to a control loop.
- Local offset seconds, approximate two-state filtering, and tuning against simulated noise
  are research baselines, not certified RAIM/timing-integrity or traceable time. Existing
  Project 01–05 hardware/bench/field limitations and credential-rotation requirements
  remain.

## [0.10.0] — 2026-12-16

### Added

- Project 05, `05-navigation-integrity-monitor` (`nav-integrity` package):
  - pure standard-library core with finite local north/east geometry, source-configured
    GNSS position and odometry velocity validation, deterministic measurement gating with
    stable rejection reasons, and per-source online/stale/unknown health monitoring;
  - bounded four-state constant-velocity Kalman filter with maximum time-step checking,
    white-acceleration prediction, Joseph-form position/velocity updates, 2D innovation
    covariance, Mahalanobis distance, and fail-closed singular/non-finite filter errors;
  - integrity monitor with chi-square innovation gating, consecutive-reject source fault
    declaration, quarantine, consecutive-hit recovery hysteresis, protection-level and
    absolute-staleness tracking, explicit `INITIALIZING`/`NOMINAL`/`DEGRADED` modes, and
    latched `UNTRUSTED` requiring explicit reset;
  - stdlib-only runtime support (clock, config fingerprint, JSONL events, heartbeat
    supervisor, runtime session) under `NAVINT_CODE_REVISION` and `NAVINT_EVENT_LOG`;
  - read-only `NavigationSensorSource` protocol, `ScriptedNavigationSource`, and seeded
    planar `SimulatedNavigationEnvironment` with GNSS/odometry noise, timestamp offsets,
    step-fault windows, and sensor outages;
  - finite navigation scenario reporting accepted/rejected measurements, source faults,
    quarantine/recovery, mode transitions, supervisor-fault `DEGRADED` precedence, and
    fail-closed stop on latched `UNTRUSTED`;
  - dependency-free deterministic simulation (`sim_nav_integrity.py` /
    `nav-integrity-sim`) with default GNSS step fault at step 25, summary JSON, optional
    JSONL events, non-hardware `sim` note, and non-zero fail-closed exit codes;
  - unit, Hypothesis property, scenario, simulation, runtime/session, and read-only
    architecture tests;
  - project README and passive bring-up/evidence-boundary checklist.
- `docs/adr/0004-navigation-integrity-safety-architecture.md` and requirements
  `NAV-01`–`NAV-10`.
- Root Makefile and CI matrix entries for the fifth package, including wheel/sdist build,
  wheel smoke import, and simulation entry-point smoke check.
- Project 05 mutation-testing target for the safety-critical core, session, and supervisor.

### Changed

- Package versions are now `0.10.0` across all five packages.
- README, requirements, architecture, validation plan, risk register (`R-33`–`R-40`), FMEA
  (`N-01`–`N-09`), roadmap, citation metadata, and project page now cover Project 05 and
  its read-only simulation evidence boundary.
- Automated suite expanded to 578 tests (Project 05: 188), with 99.11% statement/branch
  coverage for Project 05. CI builds and smoke-tests all five distributions.
- Project 05 mutation baseline: 1777/2061 killed (86.2%), 284 surviving mutants with no
  timeouts. First-pass survivor review found mostly validation/error-detail and
  internal-state variants not distinguished by current tests; remaining survivors are not
  fully triaged.

### Safety

- Project 05 is passive and read-only: it contains no GNSS receiver, antenna, RF front end,
  transmitter, jammer, spoofing source, odometry hardware, serial/network adapter, actuator,
  guidance, or control-command interface. Simulation is not receiver, bench, field, flight,
  or certified navigation-integrity validation.
- GNSS interference is not generated or supported. Real hardware integration requires
  separate safety, legal, and RF review; the monitor must never be the sole navigation source
  or be connected to a vehicle control loop.
- Planar local north/east geometry, approximate linear filtering/statistical gating, and
  tuning against simulated noise are research baselines, not certified RAIM/integrity or
  global geodesic navigation. Existing Project 01–04 hardware/bench/field limitations and
  credential-rotation requirements remain.

## [0.9.0] — 2026-12-15

### Added

- Project 04, `04-passive-rf-perimeter` (`rf-perimeter` package):
  - pure standard-library core with local north/east geometry and compass bearings;
  - validated sensor registry, measurement freshness/sigma/quality gating with reason
    codes, and per-node online/stale/unknown health monitoring;
  - robust bearing-only fusion with closed-form ray-intersection initialization,
    pair-hypothesis Huber loss selection, damped Gauss-Newton refinement, residual outlier
    rejection, covariance/semi-axis calculation, and fail-closed geometry/uncertainty
    errors;
  - deterministic multi-target tracker with angular/position association gates, bounded
    alpha-beta filtering, explicit `TENTATIVE`/`CONFIRMED`/`COASTING`/`LOST` lifecycle,
    reacquisition/reset, and multi-sensor support scoring to suppress cross-target ghosts
    with three or more sensors;
  - uncertainty-aware circular perimeter assessment with confirmation/freshness gating,
    uncertainty margin, clear-side hysteresis, immediate escalation, and no alert on
    `UNKNOWN` tracks;
  - stdlib-only runtime support (clock, config fingerprint, JSONL events, supervisor,
    runtime session) under `RFPERIM_CODE_REVISION` and `RFPERIM_EVENT_LOG`;
  - deterministic passive bearing simulation (`sim_perimeter.py` / `rf-perimeter-sim`)
    with seeded noise, moving emitters, sensor-outage/stale/future fault injection, summary
    JSON, and JSONL event output;
  - receive-only stdlib UDP `UdpSensorGateway` and `gateway_perimeter.py` entry point with
    bounded strict JSON parsing, unknown-key rejection, malformed-datagram events, local
    sensor positions, and fail-closed bind/receive/close handling; fake-socket tests only;
  - unit, property, tracker, perimeter, scenario, UDP-seam, simulation, and
    architecture/no-transmit tests;
  - project README and receive-only bring-up/safety checklist.
- `docs/adr/0003-passive-rf-safety-architecture.md` and passive RF requirements
  `RF-01`–`RF-11`.
- Root Makefile and CI matrix entries for the fourth package, including wheel build, wheel
  smoke import, and entry-point module smoke check.
- Project 04 mutation-testing target for the safety-critical core and runtime modules.

### Changed

- Package versions are now `0.9.0` across all four packages.
- README, requirements, architecture, validation plan, risk register (`R-26`–`R-32`),
  FMEA (`P4-01`–`P4-09`), roadmap, citation metadata, contributing/security guides, and
  project page now cover Project 04 and its receive-only evidence boundary.
- Automated suite expanded to 390 tests (Project 01: 98, Project 02: 90, Project 03: 92,
  Project 04: 110), with 100.00%, 99.90%, 99.76%, and 97.92% statement/branch coverage
  respectively.
- Project 04 mutation baseline recorded locally: 1632/2200 mutants killed
  (74.2%); survivor triage remains pending.

### Safety

- Project 04 is passive and receive-only: it contains no RF front end, transmitter, jammer,
  communications interception, or kinetic/non-kinetic effector interface. Simulation and
  fake-socket tests are not RF hardware, bench, or field validation.
- No antenna/bearing calibration, sensor-node firmware, cross-node clock synchronization,
  datagram authentication/replay protection, or physical sensor deployment is included.
  Legal/spectrum review is required before connecting real receivers or network interfaces.
- Bearing-only tracking with only two sensors and multiple persistent emitters retains
  geometric ghost ambiguity; the three-sensor demo uses multi-sensor support scoring and
  the limitation is documented.
- Existing Project 01/02/03 limitations remain: no live SITL rerun, no bench/field UGV or
  hardware validation, synthetic-only replay fixtures, unrotated previously exposed
  credentials, and pending mutation-survivor triage.

## [0.8.0] — 2026-12-15

### Added

- Project 03, `03-autonomous-ground-patrol-ugv` (`patrol-ugv` package):
  - pure differential-drive kinematics, bounded waypoint guidance, monotonic route/dwell,
    circular geofence, fail-safe obstacle guard with hysteresis, ordered safety gate, and
    explicit mission state machine;
  - stdlib-only runtime support (clock, config fingerprint, JSONL events, supervisor,
    runtime session) with `SIM` evidence level;
  - `RoverPlant` protocol, deterministic `ScriptedPlant`, and closed-loop `SimulatedPlant`;
  - deterministic patrol scenario with return-home behavior, safe stops, and events;
  - dependency-free kinematic simulation entry point (`sim_patrol.py` /
    `patrol-ugv-sim`) with summary JSON, optional JSONL event output, and fault-injection
    flags for low battery, tilt, obstacle, and missing range;
  - optional pyserial `SerialRover` adapter and `hardware_patrol.py` entry point with
    line-oriented JSON telemetry, millimetre/second wheel commands, explicit stop `S`,
    lazy pyserial import, and fake-transport tests;
  - project README and bench bring-up/safety checklist.
- `docs/adr/0002-ugv-safety-architecture.md` and UGV requirements `UGV-01`–`UGV-10`.
- Root Makefile and CI matrix entries for the third package, including wheel build and
  smoke import.
- Project 03 mutation-testing target for the safety-critical core and runtime modules.

### Fixed

- Durable runtime event sinks in all three packages now append a newline after each JSON
  event. Previously consecutive events were written as one concatenated line, which broke
  deterministic JSONL parsing for multi-event runs. Added a regression test per package
  (`C-14`).

### Changed

- Package versions are now `0.8.0`.
- README, requirements, architecture, validation plan, risk register, FMEA, roadmap,
  citation metadata, and the project page now cover Project 03 and its evidence boundary.
- Automated suite expanded to 280 tests (Project 01: 98, Project 02: 90, Project 03: 92),
  with 100.00%, 99.90%, and 99.76% statement coverage respectively.
- Project 03 mutation baseline recorded locally: 645/854 mutants killed (75.5%); survivor
  triage remains pending.

### Safety

- Project 03's kinematic simulation is software-only evidence. No microcontroller firmware,
  motor controller, motor driver, range sensor, battery/tilt monitor, independent watchdog,
  or physical UGV has been integrated or bench-tested.
- The serial rover adapter is tested only against fake transports and assumes firmware-side
  command clamping, communication watchdog, and emergency stop. No bench, driving, or field
  validation is claimed.
- Project 03 does not add a weapon, live payload, autonomous operation against people, or
  any bypass of an independent stop.
- Existing Project 01/02 limitations remain: no live SITL rerun, no bench/field validation,
  synthetic-only replay fixtures, unrotated previously exposed credentials, and pending
  mutation-survivor triage.

## [0.7.0] — 2026-12-15

### Added

- Deterministic Project 01 SITL launch helpers:
  - `scripts/start_ardupilot_sitl.sh` pins ArduCopter SITL to
    `127.0.0.1:14555`, a fixed sysid/speedup, `-w`, and
    `config/sitl_deterministic.param`;
  - `scripts/start_headless_sim.sh` is hardened with a dry-run mode and configurable
    ArduPilot Gazebo paths;
  - `scripts/run_ibvs_sitl.sh` requires a code revision, exports a fixed seed and
    run identifier, writes a run manifest, records the JSONL event log, and reduces it
    to a metrics summary.
- `ibvs_uav.metrics`, a stdlib-only JSONL summarizer with a CLI. It rejects empty,
  mixed-run, malformed, non-finite, and backwards-timestamp event streams.
- `config/sitl_deterministic.param` records fixed wind and simulation-speed settings for
  repeatable desktop runs.
- Safety-branch tests for mission/scenario transitions, distance/looming validation, replay
  CSV failures, runtime clocks, event validation, supervisor heartbeat state, session
  failure cleanup, and hardware-adapter failure paths.
- Optional `mutation` extras and `[tool.mutmut]` targets for the safety-critical core and
  runtime modules in both projects, plus a manual `make mutation` target.

### Changed

- Package versions are now `0.7.0`.
- Project 01 missing OpenCV now raises a fail-closed `HardwareIOError` instead of leaking
  an import error from the camera adapter.
- SITL documentation now uses the checked-in launch helpers and documents manifest,
  event-log, and summary paths.
- Automated suite expanded to 186 tests (97 for Project 01, 89 for Project 02), with
  100.00% and 99.90% statement coverage respectively.
- A local mutation baseline was recorded for the configured targets: Project 01 killed
  207 of 273 mutants; Project 02 killed 341 of 443. Mutation scoring is a manual review
  aid, not a CI gate in this release.

### Safety

- The SITL helpers have been syntax-checked and dry-run tested only. No Gazebo/ArduPilot
  process was started for this revision, and no SITL, bench, flight, launcher, or field
  validation is claimed.
- The metrics helper describes an event log; it does not establish the evidence level or
  correctness of the run that produced it.
- No licensed or recorded replay data was added. Existing CSV fixtures remain synthetic
  regression inputs.
- No live pyrotechnics, autonomous operation against people, or Safe/Arm bypass is added.

## [0.6.0] — 2026-12-15

### Added

- `RuntimeSession` bootstrap in both `runtime/session.py` modules:
  - resolves an explicit `code_revision`, `<PREFIX>_CODE_REVISION`, or the current git
    `HEAD`;
  - creates the validated `RuntimeConfig`, supervisor, and event log;
  - optionally opens `<PREFIX>_EVENT_LOG` as a line-buffered JSONL sink before hardware
    initialization;
  - exposes idempotent `close()` and context-manager cleanup.
- Concrete hardware adapters with fake-friendly seams:
  - Project 01: `MavlinkVehicle` for heartbeat, mode/arm/takeoff, body-frame velocity,
    servo, local telemetry, and relative altitude; `OpenCVCamera` for capture/release.
  - Project 02: `OpenCVCamera`, `VL53L1XRangeSource`, and `RPiServoLauncher` for pulse and
    safe-duty sequencing.
- Live entry-point runtime wiring:
  - `sim_ibvs_strike.py`, `hardware_ibvs_strike.py`, and `helmet_cuas_detector.py` create a
    runtime session before opening hardware;
  - heartbeat/check the supervisor around actuator commands;
  - emit start, command/tick, target, terminal, safe, and shutdown events;
  - retain `try/finally` safe shutdown and force payload/servo safe on exit.
- Unit tests for runtime sessions, MAVLink command framing/telemetry parsing, ToF polling,
  servo pulse ordering/failure safeing, and OpenCV seams.
- `C-13` and R-18 document the adapter fail-closed/bench-validation boundary.

### Changed

- Package versions are now `0.6.0`.
- README, architecture, requirements, validation plan, risk register, ADR, roadmap,
  changelog, citation metadata, and the project page describe the adapter/runtime wiring.
- Live runs require a code revision when not executed from a git checkout; set
  `IBVS_CODE_REVISION` or `HELMET_CODE_REVISION`.
- Automated suite expanded to 146 tests (69 for Project 01, 77 for Project 02), with
  95.67% and 94.27% coverage respectively.

### Safety

- The supervisor is now checked before actuator commands in live loops, including after
  YOLO/OpenCV processing and immediately before a launcher pulse.
- Event-sink failures propagate instead of being reported as persisted; the entry-point
  `finally` path then forces the payload/servo safe.
- Concrete adapters are tested only with fake MAVLink/camera/GPIO objects. No SITL rerun,
  bench, flight, launcher, or field validation is claimed by this release.
- Desktop detector mode remains a synthetic software run, not camera or field evidence.
- No live pyrotechnics, autonomous operation against people, or Safe/Arm bypass is added.

## [0.5.0] — 2026-12-15

### Added

- Pure adapter seams in both packages:
  - Project 01: `TelemetrySource`, `PayloadActuator`, `ScriptedTelemetrySource`, and
    `RecordingPayloadActuator`.
  - Project 02: `FrameSample`, `FrameSource`, `RangeSource`, `LauncherActuator`, scripted
    frame/range sources, and a recording launcher.
- Deterministic scenario harnesses that drive the existing core through the supervisor and
  JSONL event log:
  - `ibvs_uav.scenario.run_scenario()` reports steps, armed steps, terminal state, final
    mission state, safe reason, and commands.
  - `helmet_cuas.scenario.run_intercept()` reports steps, fire step, gate reasons, and safe
    reason, while enforcing launcher fire-once behavior.
- Bounded scenario loops with safe `max-steps` exits and fail-safe handling for invalid
  telemetry, invalid frame timestamps, stale supervisors, and rejected launcher commands.
- Synthetic positive/negative replay fixtures under each project's `scenarios/` directory:
  approach/terminal, offset target, telemetry loss, person walk, and stale ToF. Each fixture
  README explicitly labels the data as synthetic and non-field.
- Architecture tests that keep `adapters.py` and `scenario.py` free of hardware/ML imports.
- Scenario tests for terminal behavior, fire-once behavior, stale-supervisor blocking,
  invalid input, exhausted sources, and strict JSONL event output.

### Changed

- Package versions are now `0.5.0`.
- README, architecture, validation, roadmap, changelog, citation metadata, and the project
  page describe the adapter/scenario boundary and the remaining live-entry-point work.
- The roadmap splits pure adapter protocols (complete) from real MAVLink/camera/ToF/servo
  adapters and supervisor wiring (remaining).
- Automated suite expanded to 124 tests (58 for Project 01, 66 for Project 02), with
  97.85% and 96.97% coverage respectively.

### Safety

- The scenario harnesses are software integration tests only; they are not SITL, bench,
  launcher, flight, or field evidence.
- Scenario loops force the payload/launcher state safe on stale supervisor status, invalid
  telemetry or timestamps, exhausted sources, rejected launch commands, and step-limit
  exhaustion.
- Event data from scenarios is limited to derived metrics and reason strings and must pass
  the existing strict finite-JSON validation.
- Live SITL, hardware, and detector entry points are intentionally unchanged; their
  `try/finally` safe paths remain authoritative until real adapters and supervisor wiring
  land.

## [0.4.0] — 2026-12-15

### Added

- Stdlib-only runtime layer in both packages:
  - deterministic `FakeClock` and production `SystemClock`;
  - validated `RuntimeConfig` with stable SHA-256 config fingerprints;
  - versioned JSONL event log with run/scenario/code-revision/evidence metadata;
  - heartbeat supervisor that starts `STALE`, becomes `OK` only after a heartbeat, and
    latches `FAULT` until an explicit reset.
- Hypothesis property tests for clamps, rotation distance, projection bounds, payload
  fail-safe behavior, trigger gates, and finite closing-speed estimates.
- Architecture tests that reject hardware/ML imports inside core.
- Fault-injection tests for stale heartbeats, clock rollback, invalid clocks, sticky
  faults, and reset behavior.
- `py.typed` markers and strict `mypy` checks for both packages.
- CI type-check and 90% coverage gates; package builds still run after quality checks.
- CI smoke-installs each built wheel, imports its runtime package, and runs `twine check`.
- Automated suite expanded to 98 tests (47 for Project 01, 51 for Project 02).

### Changed

- Development extras now include `pytest-cov`, `hypothesis`, and `mypy`.
- `make check` now runs Ruff, strict `mypy`, and coverage-gated tests.
- README, architecture, requirements, validation plan, risk register, and roadmap document
  the runtime layer and its Phase 2 integration boundary.

### Safety

- The hardware UAV loop now calls the shared `tracking_command` guidance law instead of
  duplicating unclamped yaw/descent math.
- Non-finite projection values now fall back to the slow scan command instead of producing
  an aggressive guidance command.
- Distance freshness rejects non-finite or backwards timestamps, so a clock rollback cannot
  make stale ToF data look fresh.
- The supervisor rejects a heartbeat timestamp that moves backwards instead of accepting it
  as fresh evidence. An empty fault reason latches `unspecified-fault` instead of raising
  and leaving the supervisor in `OK`.
- Event logs reject non-finite timestamps and data, emit strict JSON (`allow_nan=False`),
  and do not record an event in memory when the sink write fails.
- `RuntimeConfig.from_mapping` rejects unknown keys, wrong types, empty identifiers, and
  `bool` freshness limits; non-unit evidence requires an explicit code revision.
- The supervisor is not yet wired into the live entry points. Existing `try/finally` safe
  paths remain authoritative until Phase 2 adapter integration.
- Event data is explicitly limited to derived metrics and reason strings; no credentials,
  raw video, or personal data.

## [0.3.0] — 2026-12-14

### Added

- Pure replay harnesses for both projects:
  - `ibvs-replay` replays NED/yaw telemetry through geometry, guidance, and payload policy.
  - `helmet-cuas-replay` replays timestamped area/distance sequences through looming,
    freshness, and trigger gates.
- Replay tests for approaching, slow, stale, missing-target, and CSV-loading paths.
- FMEA with UAV and launcher failure modes, RPN scoring, barriers, and verification.
- CLI entry points for both replay harnesses.

### Changed

- The detector replay path now mirrors the live missing-target behavior: no new distance
  sample is accepted while the target is absent.
- Documentation links include the replay harnesses and FMEA.

## [0.2.0] — 2026-12-14

### Added

- Pure `ibvs_uav.core` package with geometry, guidance, mission state, and payload policy.
- Pure `helmet_cuas.core` package with looming, distance/freshness, trigger, and launcher
  state logic.
- Unit-test suites for safety gates, projections, clamps, and state transitions.
- CI matrix for Python 3.10–3.12, lint/format checks, and package builds.
- Pre-commit hooks, Makefile, issue/PR templates, contributing/security/conduct docs.
- Requirements, architecture, validation plan, risk register, ADR, hardware calibration,
  and ML evaluation protocol.
- `ROADMAP.md` and explicit evidence levels for simulation/bench/field claims.

### Changed

- SITL and hardware entry points now use the shared geometry/guidance/payload core.
- Helmet detector now uses the shared looming, distance, trigger, and launcher-state core.
- Root README documents the package layout, quality gates, and limitations.

### Fixed

- Payload policy treats invalid altitude as `SAFE`.
- Missing target clears looming history and resets the distance tracker.
- Stale ToF readings block triggering and zero the closing-speed estimate.
- Launcher fire-once behavior is explicit in a state machine.

## [0.1.0] — 2026-12-14

- Initial public research baseline: IBVS UAV SITL/hardware scripts and helmet C-UAS
  detector, documentation, MIT license, citation metadata, GitHub Pages, and pre-release.
