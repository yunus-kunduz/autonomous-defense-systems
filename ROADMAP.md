# Roadmap

The goal is a professional, testable research baseline before adding features. Each phase
ends with a green CI run and updated documentation. Phases 0–2 describe Projects 01 and 02;
Projects 03, 04, 05, 06, 07, 08, 09, and 10 have their own sections below.

## Phase 0 — Baseline and hygiene (complete)

- MIT license, citation metadata, GitHub Pages, v0.1.0 pre-release.
- Documentation and credential cleanup.
- Repository-wide README, security policy, contribution guide.

## Phase 1 — Architecture and quality gates (complete)

- [x] Pure core packages for both projects.
- [x] Unit tests for geometry, guidance, payload policy, mission/launcher state, looming,
      distance freshness, and trigger evaluation.
- [x] CI matrix, lint/format checks, package build, pre-commit hooks.
- [x] Requirements, architecture, validation, risk, ADR, and evaluation protocol docs.
- [x] README links and documented limitations.

## Phase 1.5 — Runtime, coverage, and fault injection (v0.4.0)

- [x] Strict `mypy` checks for both core packages.
- [x] 90% coverage floor with branch coverage.
- [x] Hypothesis property tests for bounds and fail-safe invariants.
- [x] Versioned JSONL runtime events and stable config fingerprints.
- [x] Deterministic fake clock and heartbeat/stale-data supervisor.
- [x] Fault-injection and architecture tests (no hardware imports in core).
- [x] CI type-check and coverage gates.

## Phase 2 — Replay, adapters, and SITL integration

Phase 2 is nearly complete: synthetic replay fixtures, pure adapter protocols, concrete
hardware adapters, deterministic scenario harnesses, live entry-point runtime wiring, fixed
SITL launch helpers, and mutation-testing targets are in place. A licensed replay capture
and a real SITL/bench run remain pending.

- [x] Pure replay harnesses for both projects.
- [x] Replay tests for positive, negative, stale, and missing-target sequences.
- [x] CLI entry points and CSV formats documented.
- [x] Add synthetic positive/negative replay fixtures, clearly labeled as non-field data.
- [x] Define pure adapter protocols and deterministic telemetry/frame/range/actuator fakes.
- [x] Add a deterministic scenario harness with supervisor checks and JSONL metrics.
- [x] Implement real MAVLink/camera/ToF/servo adapters with fake-friendly seams.
- [x] Wire the supervisor and event log into the live entry points behind a code-revision
      and evidence gate.
- [ ] Record a small licensed replay set from a genuine SITL or bench capture.
- [x] Add SITL launch scripts with deterministic seeds and recorded metrics.
  - Scripts, manifest generation, and metrics reduction are tested with dry runs. A full
    Gazebo/ArduPilot run and its recorded output remain pending.
- [x] Add safety-critical branch coverage and mutation-testing targets.
  - Mutation targets are configured for all ten projects and run manually with
    `make mutation`; their local baselines are documented in the validation plan. Survival
    triage is ongoing. Projects 04, 05, 06, 07, 08, 09, and 10 add their own mutation targets
    in v0.9.0, v0.10.0, v0.11.0, v0.12.0, v0.13.0, v0.14.0, and v0.15.0.

## Project 03 — Autonomous Ground Patrol UGV (v0.8.0)

Software/simulation baseline is complete; physical integration is pending.

- [x] Independent `patrol-ugv` Python package with pure differential-drive core.
- [x] Bounded waypoint guidance, monotonic route/dwell, circular geofence, and fail-safe
      obstacle guard with hysteresis.
- [x] Ordered safety gate for telemetry freshness, battery, tilt, geofence, and obstacles.
- [x] Explicit mission state machine with `SAFE`/`FAULT` latches and guarded reset.
- [x] Stdlib-only runtime, versioned JSONL events, supervisor, and session bootstrap.
- [x] Deterministic closed-loop kinematic simulation with summary and JSONL output.
- [x] Fake-tested optional pyserial rover adapter and serial hardware entry point.
- [x] Unit, property, scenario, simulation, hardware-seam, and architecture tests.
- [x] Project documentation and bench bring-up/safety checklist.
- [x] Durable JSONL sink now writes one complete JSON object per line across all projects.
- [ ] Microcontroller firmware with command clamp, serial watchdog, and emergency stop.
- [ ] Bench validation of motor direction, speed scaling, range sensor, battery/tilt
      scaling, geofence, and safe-stop paths with wheels raised.
- [ ] Recorded bench capture and supervised low-speed trial; no field claim until reviewed.

## Project 04 — Passive RF Perimeter Fusion Network (v0.9.0)

Receive-only software/simulation baseline is complete; RF hardware and field integration are
pending.

- [x] Independent `rf-perimeter` Python package with pure north/east bearing geometry and
      never-transmit/never-effector scope.
- [x] Measurement gate with freshness, sigma, quality, unknown-sensor, and invalid-clock
      rejection reasons plus per-node online/stale/unknown health monitoring.
- [x] Robust bearing-only triangulation with pair-hypothesis selection, Huber-weighted
      Gauss-Newton refinement, outlier rejection, covariance semi-axes, and fail-closed
      geometry/uncertainty errors.
- [x] Multi-target tracker with angular/position association gates, bounded alpha-beta
      filtering, confirmation/coasting/reacquisition/loss lifecycle, and multi-sensor
      support scoring to suppress cross-target ghost intersections.
- [x] Uncertainty-aware perimeter warning/alert assessment with confirmation/freshness
      gating, clear-side hysteresis, and no alert on UNKNOWN tracks.
- [x] Stdlib-only runtime, versioned JSONL events, supervisor, degraded-stop handling, and
      session bootstrap under `RFPERIM_*` environment variables.
- [x] Deterministic bearing simulation (`rf-perimeter-sim` / `src/sim_perimeter.py`) with
      seeded noise, moving emitters, sensor outages, stale/future fault injection, summary
      JSON, and JSONL event output.
- [x] Receive-only stdlib UDP `UdpSensorGateway` and `gateway_perimeter.py` entry point with
      bounded strict JSON parsing, malformed-datagram events, and fail-closed bind/receive
      error handling; fake-socket tests only.
- [x] Unit, property, tracker, perimeter, scenario, UDP-seam, simulation, and
      architecture/no-transmit tests.
- [x] Project README, receive-only bring-up/safety checklist, requirements `RF-01`–`RF-11`,
      FMEA/risk updates, and ADR 0003.
- [ ] Physical passive RF front end, antenna/bearing calibration, sensor-node firmware, and
      timestamp/clock synchronization.
- [ ] Authorized receive-only bench test and isolated-network trial; no RF field claim or
      transmit/jamming/effector capability.
- [ ] Datagram authentication/replay-protection threat model before any non-isolated
      network deployment.

## Project 05 — Navigation Integrity and GNSS Fault-Exclusion Monitor (v0.10.0)

Read-only software/simulation baseline is complete; GNSS receiver/odometry hardware and
bench integration are pending.

- [x] Independent `nav-integrity` Python package with pure local north/east geometry,
      read-only GNSS/odometry measurement gate, sensor health, and no actuator/network/RF
      interface.
- [x] Bounded four-state planar Kalman filter with constant-velocity prediction, process
      noise, Joseph-form position/velocity updates, 2D innovation covariance, Mahalanobis
      distance, and fail-closed time/covariance errors.
- [x] Per-source innovation gating, consecutive-reject fault declaration, quarantine,
      consecutive-hit recovery, and stable accepted/rejected/fault reason events.
- [x] Explicit `INITIALIZING`/`NOMINAL`/`DEGRADED`/`UNTRUSTED` modes, absolute-staleness and
      protection-level degradation, dead-reckoning flag, and latched `UNTRUSTED` requiring
      explicit reset.
- [x] Stdlib-only runtime, versioned JSONL events, heartbeat supervisor, finite scenario
      loop, fail-closed supervisor/untrusted exits, and `NAVINT_*` session bootstrap.
- [x] Deterministic planar GNSS/odometry simulation (`nav-integrity-sim` /
      `src/sim_nav_integrity.py`) with seeded noise, outages, timestamp offsets, default
      GNSS step fault, summary/JSONL output, and fail-closed exit behavior.
- [x] Unit, property, scenario, simulation, runtime/session, and read-only architecture
      tests.
- [x] Project README, passive bring-up/evidence-boundary checklist, requirements
      `NAV-01`–`NAV-10`, risk/FMEA updates, and ADR 0004.
- [ ] Passive GNSS receiver/odometry bench integration with coordinate/timestamp/scale
      calibration, authorized non-interfering inputs, and independent safety review.
- [ ] Licensed recorded-navigation replay fixtures and characterization of real sigma,
      multipath, outage, and timing behavior.
- [ ] Certified integrity/RAIM-style analysis and tuning; no sole-source or flight/vehicle
      navigation claim.

## Project 06 — Passive Timing-Integrity and Holdover Monitor (v0.11.0)

Read-only software/simulation baseline is complete; timing receiver, oscillator, network,
and system-clock hardware integration are pending.

- [x] Independent `timing-integrity` Python package with pure finite clock-offset/drift
      validation, read-only PPS/TOD measurement gate, source health, and no hardware/network/
      system-clock-write/actuator interface.
- [x] Bounded two-state clock-offset filter with constant-drift prediction, drift-process
      noise, Joseph-form offset updates, scalar innovation variance, Mahalanobis distance,
      and fail-closed time/covariance errors.
- [x] Per-source innovation gating, consecutive-reject fault declaration, quarantine,
      consecutive-hit recovery, and stable accepted/rejected/fault reason events.
- [x] Explicit `INITIALIZING`/`LOCKED`/`HOLDOVER`/`UNTRUSTED` modes, primary-staleness
      holdover, protection-level degradation, covariance/holdover-horizon latching, and
      explicit reset.
- [x] Stdlib-only runtime, versioned JSONL events, heartbeat supervisor, finite scenario
      loop, fail-closed supervisor/untrusted exits, and `TIMINGINT_*` session bootstrap.
- [x] Deterministic PPS/TOD timing-offset simulation (`timing-integrity-sim` /
      `src/sim_timing_integrity.py`) with seeded noise, outages, timestamp offsets, default
      primary-reference step fault, summary/JSONL output, and fail-closed exit behavior.
- [x] Unit, property, scenario, simulation, runtime/session, and read-only architecture
      tests.
- [x] Project README, passive timing bring-up/evidence-boundary checklist, requirements
      `TIM-01`–`TIM-10`, risk/FMEA updates, and ADR 0005.
- [ ] Passive PPS/timing-receiver/oscillator bench integration with sign/epoch/uncertainty
      calibration, authorized non-interfering inputs, no system-clock writes, and
      independent safety/legal review.
- [ ] Licensed recorded timing-offset replay fixtures and characterization of real
      uncertainty, quantization, drift, temperature, and outage behavior.
- [ ] Certified timing-integrity/time-transfer analysis and tuning; no system-clock
      discipline, oscillator steering, or safety-critical timing claim.

## Project 07 — Passive Acoustic-Bearing and Microphone-Channel Integrity Monitor (v0.12.0)

Read-only software/simulation baseline is complete; audio/microphone/acoustic-array hardware
integration and privacy/legal review are pending.

- [x] Independent `acoustic-bearing` Python package with pure finite clock math, planar
      microphone-array geometry and robust far-field bearing solver, read-only TDOA
      measurement gate, channel health, and no audio-capture/raw-audio/network/RF/actuator
      interface.
- [x] Validated non-collinear planar array and TDOA convention `tdoa_i = -(delta_p_i · u)/c`
      with compass bearing clockwise from north; fail-closed solver on degenerate
      geometry/eigenvalue, inconsistent direction norm, non-finite normal equations/
      covariance, or insufficient inliers.
- [x] Exhaustive two-observation seed selection maximizing residual inliers and minimizing
      capped squared normalized residual, hard residual inlier gating, Huber IRLS
      refinement, covariance-derived bearing std, and inlier residual RMS.
- [x] Per-channel residual gating, consecutive-reject fault declaration, quarantine,
      consecutive-hit recovery hysteresis, and stable accepted/rejected/fault events.
- [x] Explicit `INITIALIZING`/`MONITORING`/`DEGRADED`/`UNTRUSTED` modes, bearing-uncertainty
      and bearing-jump fail-closed latches, latched snapshot metrics omission, and explicit
      reset.
- [x] Stdlib-only runtime, versioned JSONL events, heartbeat supervisor, finite scenario
      loop, fail-closed supervisor/untrusted exits, and `ACOUSTIC_*` session bootstrap.
- [x] Deterministic planar-wavefront TDOA simulation (`acoustic-bearing-sim` /
      `src/sim_acoustic_bearing.py`) with seeded noise, bearing motion, channel outages,
      timestamp offsets, default `MIC2` step bias, summary/JSONL output, and fail-closed
      exit behavior.
- [x] Unit, property, scenario, simulation, runtime/session, and read-only/no-audio
      architecture tests.
- [x] Project README, passive acoustic bring-up/evidence-boundary checklist, requirements
      `ACO-01`–`ACO-10`, risk/FMEA updates, and ADR 0006.
- [ ] Passive microphone/acoustic-array bench integration with coordinate/sign/TDOA
      calibration, no raw-audio persistence, authorized non-interfering inputs, and
      independent safety/privacy/legal review.
- [ ] Documented scalar-TDOA replay fixtures and characterization of real microphone
      timing, uncertainty, acoustic multipath/reflections, near-field effects, and outages
      without recording raw audio or personal data.
- [ ] Certified acoustic-localization/integrity analysis and tuning; no waveform/near-field,
      surveillance/targeting, or effector/vehicle control claim.

## Project 08 — Passive Magnetic-Heading and Magnetometer-Channel Integrity Monitor (v0.13.0)

Read-only software/simulation baseline is complete; magnetometer/magnetic-bench hardware
integration and independent review are pending.

- [x] Independent `magnetic-heading` Python package with pure finite clock math, body-frame
      horizontal-field geometry and robust multi-channel heading solver, read-only field
      measurement gate, channel health, and no magnetometer-driver/I2C/SPI/field-generation/
      network/RF/actuator interface.
- [x] Validated body-forward/body-right horizontal-field convention (`bx = H cos(psi - delta)`,
      `by = -H sin(psi - delta)`), east-positive declination, magnetic/true heading wrap, and
      fail-closed solver on invalid observations, implausible field magnitude, non-finite
      accumulators/weights/covariance, or insufficient inliers.
- [x] Exhaustive two-observation seed selection maximizing residual inliers and minimizing
      capped squared normalized residual, hard residual inlier gating, Huber IRLS refinement,
      linearized heading std, inlier residual RMS, and consensus field vector/strength.
- [x] Per-channel residual gating including initialization residual rejection, consecutive-
      reject fault declaration, quarantine, consecutive-hit recovery hysteresis, and stable
      accepted/rejected/fault events.
- [x] Explicit `INITIALIZING`/`MONITORING`/`DEGRADED`/`UNTRUSTED` modes, heading-uncertainty
      and heading-jump fail-closed latches, latched snapshot metrics omission, and explicit
      reset.
- [x] Stdlib-only runtime, versioned JSONL events, heartbeat supervisor, finite scenario
      loop, fail-closed supervisor/untrusted exits, and `MAGNETIC_*` session bootstrap.
- [x] Deterministic horizontal-field vector simulation (`magnetic-heading-sim` /
      `src/sim_magnetic_heading.py`) with seeded component noise, true-heading motion,
      declination, channel outages, timestamp offsets, default `MAG2` vector step bias,
      summary/JSONL output, and fail-closed exit behavior.
- [x] Unit, property, scenario, simulation, runtime/session, and read-only/no-magnetometer
      architecture tests.
- [x] Project README, passive magnetic bring-up/evidence-boundary checklist, requirements
      `MAG-01`–`MAG-10`, risk/FMEA updates, and ADR 0007.
- [ ] Passive magnetometer-channel bench integration with axis/sign/unit/declination
      calibration, no field generation/cancellation or interference, authorized
      non-interfering inputs, no raw location/personal data retention, and independent
      safety/privacy/legal/hardware review.
- [ ] Documented scalar field-vector replay fixtures and characterization of real component
      noise, bias drift, hard/soft-iron effects, mounting misalignment, timestamp skew, and
      outages without field generation or anomaly targeting.
- [ ] Certified compass/heading or navigation-integrity analysis and tuning; no magnetic-
      anomaly detection, surveillance/targeting, field-generation, or effector/vehicle control
      claim.

## Project 09 — Passive Altitude and Barometric-Channel Integrity Monitor (v0.14.0)

Read-only software/simulation baseline is complete; barometer/pressure-sensor, barometric
bench, flight-controller, and independent review are pending.

- [x] Independent `altitude-integrity` Python package with pure finite clock math, local
      scalar-altitude vertical helpers and robust multi-channel altitude solver, read-only
      altitude measurement gate, channel health, and no barometer/pressure-sensor driver/
      I2C/SPI/radar/lidar/GNSS/terrain/flight-controller/network/actuator interface.
- [x] Validated local scalar `altitude_m` convention in metres above the configured vertical
      reference, positive one-sigma `uncertainty_m`, quality `(0, 1]`, altitude range, and
      fail-closed solver on invalid observations, non-finite accumulators/weights/covariance,
      out-of-range consensus altitude, or insufficient inliers.
- [x] Exhaustive two-observation seed selection maximizing residual inliers and minimizing
      capped squared normalized residual, hard residual inlier gating, Huber IRLS refinement,
      weighted altitude standard deviation, and inlier residual RMS.
- [x] Per-channel residual gating including initialization residual rejection, consecutive-
      reject fault declaration, quarantine, consecutive-hit recovery hysteresis, and stable
      accepted/rejected/fault events.
- [x] Explicit `INITIALIZING`/`MONITORING`/`DEGRADED`/`UNTRUSTED` modes, altitude-uncertainty
      and altitude-jump fail-closed latches, invalid-clock/residual-gate latches, latched
      snapshot altitude-metrics omission, and explicit reset.
- [x] Stdlib-only runtime, versioned JSONL events, heartbeat supervisor, finite scenario loop,
      fail-closed supervisor/untrusted exits, and `ALTITUDE_*` session bootstrap.
- [x] Deterministic scalar-altitude simulation (`altitude-integrity-sim` /
      `src/sim_altitude_integrity.py`) with seeded altitude noise, linear vertical motion,
      channel outages, timestamp offsets, default `BAR2` +18 m scalar step bias,
      summary/JSONL output, and fail-closed exit behavior.
- [x] Unit, property, scenario, simulation, runtime/session, and read-only/no-barometer
      architecture tests.
- [x] Project README, passive altitude bring-up/evidence-boundary checklist, requirements
      `ALT-01`–`ALT-10`, risk/FMEA updates, and ADR 0008.
- [ ] Passive barometric-channel bench integration with pressure-to-altitude conversion,
      reference-height/unit/temperature-compensation review, no barometer-driver/I2C/SPI
      integration, no radar/lidar/GNSS interference, authorized non-interfering inputs, no raw
      pressure/location retention, and independent safety/privacy/legal/hardware review.
- [ ] Documented scalar-altitude replay fixtures and characterization of real channel noise,
      bias drift, temperature effects, pressure-port lag, timestamp skew, reference changes,
      and outages without connecting to a flight controller or interfered airspace system.
- [ ] Certified altimeter/vertical-navigation-integrity analysis and tuning; no sole-source
      vertical navigation, flight-controller/autopilot connection, terrain awareness,
      airspace interference, or effector/vehicle control claim.

## Project 10 — Passive Attitude and Inertial-Channel Integrity Monitor (v0.15.0)

Read-only software/simulation baseline is complete; IMU/inertial-sensor, inertial bench,
flight-controller, and independent review are pending.

- [x] Independent `attitude-integrity` Python package with pure finite clock math, intrinsic
      Z-Y-X Euler/quaternion attitude conversions, geodesic residual math, robust
      multi-channel quaternion attitude solver, read-only attitude measurement gate, channel
      health, and no IMU/gyroscope/accelerometer/magnetometer driver/I2C/SPI/raw-inertial-
      acquisition/calibration-AHRS-fusion/magnetometer-GNSS-aiding/flight-controller/network/
      actuator interface.
- [x] Validated local intrinsic `roll_rad`/`pitch_rad`/`yaw_rad` convention with canonical
      roll/pitch bounds, yaw wrap, unit quaternions in scalar-last `(x, y, z, w)` order,
      active `R = Rz(yaw) @ Ry(pitch) @ Rx(roll)`, positive one-sigma `uncertainty_rad`,
      quality `(0, 1]`, and fail-closed `AttitudeError` on invalid observations, non-finite
      accumulators/weights/covariance, implausible consensus pitch, or insufficient inliers.
- [x] Exhaustive two-observation quaternion seed selection maximizing geodesic residual
      inliers and minimizing capped squared normalized residual, hard residual inlier gating,
      Huber IRLS refinement, weighted attitude standard deviation, inlier residual RMS, and
      exact gimbal-lock Euler extraction convention.
- [x] Per-channel geodesic residual gating including initialization residual rejection,
      consecutive-reject fault declaration, quarantine, consecutive-hit recovery hysteresis,
      and stable accepted/rejected/fault events.
- [x] Explicit `INITIALIZING`/`MONITORING`/`DEGRADED`/`UNTRUSTED` modes, attitude-uncertainty
      and attitude-jump fail-closed latches, invalid-clock/residual-gate latches, latched
      snapshot attitude-metrics omission, and explicit reset.
- [x] Stdlib-only runtime, versioned JSONL events, heartbeat supervisor, finite scenario loop,
      fail-closed supervisor/untrusted exits, and `ATTITUDE_*` session bootstrap.
- [x] Deterministic quaternion-attitude simulation (`attitude-integrity-sim` /
      `src/sim_attitude_integrity.py`) with seeded per-axis attitude noise, linear Euler
      motion, channel outages, timestamp offsets, default `IMU2` +0.45 rad yaw step bias,
      summary/JSONL output, and fail-closed exit behavior.
- [x] Unit, property, scenario, simulation, runtime/session, and read-only/no-IMU architecture
      tests.
- [x] Project README, passive attitude bring-up/evidence-boundary checklist, requirements
      `ATT-01`–`ATT-10`, risk/FMEA updates, and ADR 0009.
- [ ] Passive inertial-channel bench integration with frame/axis/sign/unit/convention
      review, channel alignment/calibration review, no IMU-driver/I2C/SPI integration, no
      raw inertial acquisition or gyro integration, authorized non-interfering inputs, no raw
      inertial/location retention, and independent safety/privacy/legal/hardware review.
- [ ] Documented attitude replay fixtures and characterization of real channel noise, bias
      drift, misalignment, vibration, temperature effects, timestamp skew, latency, outages,
      and motion-compensated recovery cadence without connecting to a flight controller or
      interfered airspace system.
- [ ] Certified AHRS/attitude/navigation-integrity analysis and tuning; no sole-source
      attitude navigation, flight-controller/autopilot connection, raw inertial acquisition,
      airspace interference, or effector/vehicle control claim.

## Phase 3 — Hardware-in-the-loop and safety review

- [ ] Bench fixture for servo pulse measurement and ToF calibration.
- [ ] HIL test for payload SAFE/ARMED output and launcher fire-once behavior.
- [ ] FMEA review with hardware, mechanical, and power failure modes.
- [ ] Independent review of the CO₂ launcher and inert payload enclosure.

## Phase 4 — Data, model, and field readiness

- [ ] Dataset card, model card, and reproducible evaluation report.
- [ ] Field-test protocol with legal/airspace review and abort criteria.
- [ ] Versioned release notes with evidence level for every claim.

## Non-goals

- Live pyrotechnics or explosive payloads.
- Autonomous operation against people.
- Bypassing the physical Safe/Arm switch.
- RF transmission, jamming, communications interception, or any effector interface for the
  passive RF perimeter project.
- GNSS transmission, jamming, spoofing, interception, receiver/odometry hardware claims, or
  any guidance/actuator/control interface for the navigation integrity monitor.
- Timing transmission, live timing-service manipulation, PPS/NTP/oscillator/system-clock
  write hardware claims, or any clock-discipline/actuator/control interface for the timing
  integrity monitor.
- Audio capture, raw-audio persistence, waveform synthesis, microphone/array hardware
  claims, surveillance/targeting, acoustic interference, or any effector/control interface
  for the acoustic-bearing monitor.
- Magnetometer hardware access, I2C/SPI drivers, magnetic-field generation/cancellation,
  coil or demagnetizer control, magnetic-anomaly detection, surveillance/targeting, or any
  effector/control interface for the magnetic-heading monitor.
- Barometer or pressure-sensor hardware access, I2C/SPI or pressure-sensor drivers,
  pressure-to-altitude conversion or temperature compensation in this prototype, radar/
  lidar or GNSS altitude integration, terrain database, raw pressure/temperature
  persistence, flight-controller/autopilot or actuator/control integration, sole-source
  vertical navigation, airspace interference, or any effector/control interface for the
  altitude-integrity monitor.
- IMU, gyroscope, accelerometer, or magnetometer hardware access, I2C/SPI drivers, raw
  inertial-sample acquisition, gyro integration, bias/scale/misalignment calibration, AHRS
  fusion, magnetometer/GNSS aiding, frame alignment, raw inertial/trajectory persistence,
  flight-controller/autopilot or actuator/control integration, sole-source attitude
  navigation, airspace interference, or any effector/control interface for the
  attitude-integrity monitor.
- Claims of certified or operational capability.
