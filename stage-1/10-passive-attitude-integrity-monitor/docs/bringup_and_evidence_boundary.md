# Attitude-Integrity Monitor Bring-up and Evidence Boundary

This checklist is for a future passive, read-only inertial-channel bench integration.
The repository has not been connected to IMU, gyroscope, accelerometer, magnetometer, or
inertial-sensor hardware, an I2C/SPI bus, a GNSS receiver, a flight controller, a network
feed, or an actuator. It is not a substitute for a qualified safety, privacy, legal,
avionics, RF, or hardware review.

## Scope rules

- [ ] Keep the monitor strictly read-only. Do **not** connect its output to a weapon,
      targeting system, effector, motor driver, flight controller, autopilot, guidance
      system, attitude/attitude-rate controller, or any actuator/control interface.
- [ ] Do not access IMU, gyroscope, accelerometer, magnetometer, or inertial-sensor
      hardware from this repository. Do not connect an I2C/SPI or inertial-sensor driver,
      autopilot attitude loop, or hardware device without separate safety, privacy, legal,
      and hardware review.
- [ ] Do not inject, spoof, jam, or otherwise interfere with GNSS, magnetometers, RF, or
      airspace/aviation systems, and do not connect any of those systems. Any future
      read-only source adapter requires separate safety, privacy, and hardware review.
- [ ] Treat every simulator result as `SIM` evidence, not as IMU, gyroscope,
      accelerometer, inertial-sensor, magnetometer, GNSS, calibrated-AHRS, hardware,
      bench, SITL, field, or certified attitude/navigation evidence.
- [ ] Avoid persisting high-rate inertial, attitude, or trajectory data that could reveal
      location, movement, or personal patterns; treat attitude observations as potentially
      sensitive.
- [ ] Stop the test if the monitor reports `UNTRUSTED`, if observation timestamps, angle
      units, quaternion/Euler convention, rotation order, signs, or channel alignment are
      inconsistent, or if the local attitude reference frame is not understood.

## Before connecting a source

- [ ] Record the exact package revision and runtime configuration; set
      `ATTITUDE_CODE_REVISION` explicitly outside a git checkout.
- [ ] Verify the source reports **local roll/pitch/yaw attitude in radians** in a
      documented body/vehicle frame, not raw gyroscope counts, raw accelerometer readings,
      magnetometer readings, uncalibrated bias traces, GNSS course, or flight-controller
      attitude-loop output.
- [ ] Confirm the convention and sign order: intrinsic Z-Y-X (`R = Rz(yaw) @ Ry(pitch) @
      Rx(roll)`), unit quaternions in scalar-last `(x, y, z, w)` order, canonical pitch in
      `[-pi/2, pi/2]`, roll in `[-pi, pi]`, and yaw wrapped to `[-pi, pi)`.
- [ ] Verify any raw-sensor fusion, gyroscope integration, accelerometer tilt estimate,
      magnetometer heading, GNSS aiding, bias calibration, alignment, or frame transform is
      performed and documented outside this prototype; do not use the monitor as a
      calibration or AHRS tool.
- [ ] Verify the source reports a positive one-sigma attitude uncertainty in radians and a
      quality value in `(0, 1]`.
- [ ] Confirm timestamps are monotonic seconds from a documented local clock shared across
      channels; the monitor never writes or synchronizes that clock.
- [ ] Confirm every channel ID is configured locally (at least three) and that no remote
      or dynamic channel can be added.
- [ ] Set staleness, future-tolerance, uncertainty, quality, roll/pitch range, residual,
      attitude-uncertainty, and jump limits conservatively from measured channel behavior,
      not optimistic datasheet or simulator values.
- [ ] Verify recovery residual and scan cadence: quarantine recovery compares each
      observation with the previous consensus without motion compensation, so
      `recovery_residual_rad` must exceed expected per-scan attitude change or a healthy
      channel can remain quarantined.
- [ ] Verify stale/future/uncertainty/quality/attitude-range rejection reasons and confirm
      rejected observations are visible in the event log with local attitude fields only.
- [ ] Record the test setup, allowed attitude envelope, channel mounting/alignment, and
      frame/unit conventions in test notes without collecting location or personal data
      unnecessarily.

## Deterministic simulator checks

- [ ] Run `python3 src/sim_attitude_integrity.py --steps 100` and confirm one channel fault
      declaration, one recovery, `highest_mode: "DEGRADED"`, and a final `MONITORING` mode
      with exit code `0`.
- [ ] Run with `--stale-measurements` and `--future-measurements`; each must exit non-zero
      and remain `INITIALIZING` with no attitude solution.
- [ ] Run with a tight attitude-jump gate (for example
      `--steps 10 --attitude-jump-gate-rad 0.0001`) and confirm latched `UNTRUSTED` and
      loop stop.
- [ ] Run with a small maximum attitude std (for example
      `--steps 10 --alert-attitude-std-rad 0.001 --max-attitude-std-rad 0.002`) and
      confirm `UNTRUSTED` latch on initial or steady-state uncertainty exceedance.
- [ ] Run with a persistent channel fault and confirm the scenario ends `DEGRADED` and
      exits non-zero rather than claiming `MONITORING`.
- [ ] Run with a channel outage and confirm the remaining healthy channels can still solve
      or the monitor fails closed; channel ages are reported without persisting raw sensor
      data.
- [ ] Run across yaw wrap boundaries, quaternion sign flips, and near-gimbal pitch values
      in local regression tests; confirm geodesic residuals remain bounded and deterministic.
- [ ] Confirm all generated JSON/JSONL values are finite and event order is deterministic
      for a fixed seed.
- [ ] Keep the summary and event log with the exact code revision used to produce them.

## Passive bench integration (only after approval)

- [ ] Power and read attitude channels without any effector, vehicle command, autopilot
      connection, network, GNSS, magnetometer, or flight-controller connection.
- [ ] Verify that the monitor opens only the explicitly configured read-only local
      attitude feed and never opens an IMU/gyroscope/accelerometer driver, I2C/SPI device,
      autopilot link, or writes calibration/control output.
- [ ] Verify source loss, stale observations, malformed observations, timestamp offsets,
      frame/unit/sign mismatches, Euler/quaternion convention mismatches, and
      attitude-range mismatches fail closed with stable reasons.
- [ ] Verify a deliberately biased attitude in a **simulation or local test feed** is
      declared, quarantined, and recovered only after the configured consecutive streak;
      do not inject GNSS, magnetometer, RF, or other external interference.
- [ ] Verify the process fails closed if its input source disappears, the channel
      configuration becomes insufficient, the attitude uncertainty/jump limit is exceeded,
      or the supervisor heartbeat becomes stale.
- [ ] Record whether the run is `SIM`, `REPLAY`, `BENCH`, or another evidence level; never
      label a simulation or replay as hardware evidence.
- [ ] Stop immediately if the reported attitude, uncertainty, residual, channel health, or
      fault state does not match the recorded inputs.

## Evidence boundary

A successful simulator run is `SIM` evidence only. A static desktop replay of recorded
local attitude observations is `REPLAY` evidence only if the source capture is documented,
authorized, and licensed and contains no unnecessary location or personal data. A powered
inertial-channel bench run becomes `BENCH` evidence only after wiring, channel
alignment/calibration, frame/unit/timestamp conventions, quaternion/Euler convention
review, rejection paths, safe read-only operation, and independent review are verified.
This repository claims no IMU, gyroscope, accelerometer, inertial-sensor, magnetometer,
GNSS, bench, field, SITL, AHRS, or certified attitude/navigation validation, and none of
its results authorize flight-control integration, airspace interference, or
effector/vehicle operation.
