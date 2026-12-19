# Magnetic-Heading Monitor Bring-up and Evidence Boundary

This checklist is for a future passive, read-only magnetometer-channel bench integration.
The repository has not been connected to magnetometer hardware, an I2C/SPI bus, a field
generator or coil, an RF interface, a network feed, or an actuator. It is not a substitute
for a qualified safety, privacy, legal, electromagnetic-compatibility, or hardware review.

## Scope rules

- [ ] Keep the monitor strictly read-only. Do **not** connect its output to a weapon,
      targeting system, effector, motor driver, flight/mission control loop, guidance
      system, or any actuator/control interface.
- [ ] Do not access magnetometer hardware from this repository. Do not connect an I2C/SPI
      driver, sensor-fusion stack, autopilot heading loop, or hardware device without
      separate safety, privacy, legal, and hardware review.
- [ ] Do not generate, cancel, modulate, or jam magnetic fields; do not drive coils,
      magnets, or demagnetization equipment. Do not use the monitor for magnetic-anomaly
      detection, surveillance, target classification, or tracking people or vehicles.
- [ ] Do not connect a network service or RF front end. Any future read-only source adapter
      requires separate safety, privacy, and hardware review.
- [ ] Treat every simulator result as `SIM` evidence, not as magnetometer, calibrated-
      compass, magnetic-bench, field, navigation-certification, or anomaly-detection
      evidence.
- [ ] Avoid persisting high-rate local field data that could reveal location, movement, or
      personal patterns; treat scalar field observations as potentially sensitive.
- [ ] Stop the test if the monitor reports `UNTRUSTED`, if observation timestamps, axes,
      signs, units, or declination are inconsistent, or if the local magnetic environment
      is not understood.

## Before connecting a source

- [ ] Record the exact package revision and runtime configuration; set
      `MAGNETIC_CODE_REVISION` explicitly outside a git checkout.
- [ ] Verify the source reports **body-forward and body-right horizontal magnetic-field
      components in microtesla** for calibrated/aligned channels, not raw sensor counts,
      uncalibrated tri-axial dumps, attitude estimates, or magnetic-anomaly scores.
- [ ] Confirm the body axes: `bx` is forward, `by` is right, and the channel frame is
      aligned with the declared body frame. Record any mounting or sign inversion before
      testing.
- [ ] Record the local east-positive magnetic declination convention and the configured
      field-strength/plausibility limits. Confirm whether output heading is magnetic or
      declination-corrected true heading.
- [ ] Verify the source reports a positive one-sigma isotropic component uncertainty in
      microtesla and a quality value in `(0, 1]`.
- [ ] Confirm timestamps are monotonic seconds from a documented local clock shared across
      channels; the monitor never writes or synchronizes that clock.
- [ ] Confirm every channel ID is configured locally (at least three) and that no remote
      or dynamic channel can be added.
- [ ] Verify channel calibration, hard/soft-iron compensation, sensor orientation, and
      local disturbance assumptions outside this prototype; do not use the monitor as a
      calibration tool.
- [ ] Set staleness, future-tolerance, uncertainty, quality, residual, heading-uncertainty,
      and jump limits conservatively from measured channel behavior, not optimistic
      datasheet or simulator values.
- [ ] Verify stale/future/uncertainty/quality/magnitude rejection reasons and confirm
      rejected observations are visible in the event log with scalar fields only.
- [ ] Record the test setup, allowed ambient magnetic environment, channel mounting, and
      axis/sign/declination conventions in test notes without collecting location or
      personal data unnecessarily.

## Deterministic simulator checks

- [ ] Run `python3 src/sim_magnetic_heading.py --steps 100` and confirm one channel fault
      declaration, one recovery, `highest_mode: "DEGRADED"`, and a final `MONITORING` mode
      with exit code `0`.
- [ ] Run with `--stale-measurements` and `--future-measurements`; each must exit non-zero
      and remain `INITIALIZING` with no heading solution.
- [ ] Run with a tight heading-jump gate (for example
      `--steps 10 --heading-jump-gate-deg 0.0001`) and confirm latched `UNTRUSTED` and loop
      stop.
- [ ] Run with a small maximum heading std and confirm `UNTRUSTED` latch on initial or
      steady-state uncertainty exceedance.
- [ ] Run with a persistent channel fault and confirm the scenario ends `DEGRADED` and
      exits non-zero rather than claiming `MONITORING`.
- [ ] Run with a channel outage and confirm the remaining healthy channels can still solve
      or the monitor fails closed; channel ages are reported without persisting raw sensor
      data.
- [ ] Confirm all generated JSON/JSONL values are finite and event order is deterministic
      for a fixed seed.
- [ ] Keep the summary and event log with the exact code revision used to produce them.

## Passive bench integration (only after approval)

- [ ] Power and read magnetometer channels without any effector, vehicle command, network,
      field generator, or autopilot control connection.
- [ ] Verify that the monitor opens only the explicitly configured read-only scalar
      field-vector feed and never opens an I2C/SPI device, drives a coil, or writes
      calibration/control output.
- [ ] Verify source loss, stale observations, malformed observations, timestamp offsets,
      axis/sign/unit mismatches, and magnitude-range mismatches fail closed with stable
      reasons.
- [ ] Verify a deliberately biased vector in a **simulation or local test feed** is
      declared, quarantined, and recovered only after the configured consecutive streak;
      do not generate external magnetic interference or operate near protected equipment.
- [ ] Verify the process fails closed if its input source disappears, the channel
      configuration becomes insufficient, the heading uncertainty/jump limit is exceeded,
      or the supervisor heartbeat becomes stale.
- [ ] Record whether the run is `SIM`, `REPLAY`, `BENCH`, or another evidence level; never
      label a simulation or replay as hardware evidence.
- [ ] Stop immediately if the reported heading, uncertainty, residual, field strength,
      channel health, or fault state does not match the recorded inputs.

## Evidence boundary

A successful simulator run is `SIM` evidence only. A static desktop replay of recorded
scalar field vectors is `REPLAY` evidence only if the source capture is documented,
authorized, and licensed and contains no unnecessary location or personal data. A powered
magnetometer-channel bench run becomes `BENCH` evidence only after wiring, channel
alignment/calibration, axis/sign/unit/timestamp/declination conventions, rejection paths,
safe read-only operation, and independent review are verified. This repository claims no
magnetometer hardware, calibrated-compass, magnetic-anomaly, RF, bench, field, SITL, or
certified navigation validation, and none of its results authorize surveillance,
targeting, field generation, or effector/vehicle operation.
