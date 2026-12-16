# Altitude-Integrity Monitor Bring-up and Evidence Boundary

This checklist is for a future passive, read-only barometric-channel bench integration.
The repository has not been connected to barometer or pressure-sensor hardware, an I2C/SPI
bus, a radar/lidar altimeter, a GNSS receiver, a terrain database, a flight controller, a
network feed, or an actuator. It is not a substitute for a qualified safety, privacy,
legal, avionics, RF, or hardware review.

## Scope rules

- [ ] Keep the monitor strictly read-only. Do **not** connect its output to a weapon,
      targeting system, effector, motor driver, flight controller, autopilot, guidance
      system, vertical-speed controller, or any actuator/control interface.
- [ ] Do not access barometer or pressure-sensor hardware from this repository. Do not
      connect an I2C/SPI or pressure-sensor driver, autopilot altitude loop, or hardware
      device without separate safety, privacy, legal, and hardware review.
- [ ] Do not inject, spoof, jam, or otherwise interfere with radar, lidar, GNSS, RF, or
      airspace/aviation systems, and do not connect any of those systems. Any future
      read-only source adapter requires separate safety, privacy, and hardware review.
- [ ] Treat every simulator result as `SIM` evidence, not as barometer, pressure-sensor,
      calibrated-altimeter, radar/lidar, GNSS, hardware, bench, SITL, field, or certified
      vertical-navigation evidence.
- [ ] Avoid persisting high-rate pressure, temperature, altitude, or trajectory data that
      could reveal location, movement, or personal patterns; treat scalar observations as
      potentially sensitive.
- [ ] Stop the test if the monitor reports `UNTRUSTED`, if observation timestamps, reference
      height, signs, units, or channel alignment are inconsistent, or if the local
      pressure/altitude reference is not understood.

## Before connecting a source

- [ ] Record the exact package revision and runtime configuration; set
      `ALTITUDE_CODE_REVISION` explicitly outside a git checkout.
- [ ] Verify the source reports **local scalar altitude in metres above the documented
      vertical reference** for calibrated/aligned channels, not raw pressure counts,
      uncalibrated pressure/temperature traces, attitude estimates, radar/lidar tracking
      data, GNSS altitude, or terrain-database queries.
- [ ] Confirm the vertical reference and sign convention: `altitude_m` is local altitude
      above the configured reference, and any pressure-to-altitude conversion,
      QNH/setting, geoid/ellipsoid offset, or offset calibration is performed and
      documented outside this prototype.
- [ ] Verify the source reports a positive one-sigma altitude uncertainty in metres and a
      quality value in `(0, 1]`.
- [ ] Confirm timestamps are monotonic seconds from a documented local clock shared across
      channels; the monitor never writes or synchronizes that clock.
- [ ] Confirm every channel ID is configured locally (at least three) and that no remote
      or dynamic channel can be added.
- [ ] Verify sensor calibration, pressure-to-altitude conversion, temperature compensation,
      reference-height assumptions, mounting, and local channel plausibility outside this
      prototype; do not use the monitor as a calibration tool.
- [ ] Set staleness, future-tolerance, uncertainty, quality, altitude-range, residual,
      altitude-uncertainty, and jump limits conservatively from measured channel behavior,
      not optimistic datasheet or simulator values.
- [ ] Verify stale/future/uncertainty/quality/altitude-range rejection reasons and confirm
      rejected observations are visible in the event log with scalar fields only.
- [ ] Record the test setup, allowed altitude/reference environment, channel mounting, and
      reference/unit conventions in test notes without collecting location or personal data
      unnecessarily.

## Deterministic simulator checks

- [ ] Run `python3 src/sim_altitude_integrity.py --steps 100` and confirm one channel fault
      declaration, one recovery, `highest_mode: "DEGRADED"`, and a final `MONITORING` mode
      with exit code `0`.
- [ ] Run with `--stale-measurements` and `--future-measurements`; each must exit non-zero
      and remain `INITIALIZING` with no altitude solution.
- [ ] Run with a tight altitude-jump gate (for example
      `--steps 10 --altitude-jump-gate-m 0.0001`) and confirm latched `UNTRUSTED` and loop
      stop.
- [ ] Run with a small maximum altitude std (for example
      `--steps 10 --alert-altitude-std-m 0.05 --max-altitude-std-m 0.1`) and confirm
      `UNTRUSTED` latch on initial or steady-state uncertainty exceedance.
- [ ] Run with a persistent channel fault and confirm the scenario ends `DEGRADED` and
      exits non-zero rather than claiming `MONITORING`.
- [ ] Run with a channel outage and confirm the remaining healthy channels can still solve
      or the monitor fails closed; channel ages are reported without persisting raw sensor
      data.
- [ ] Confirm all generated JSON/JSONL values are finite and event order is deterministic
      for a fixed seed.
- [ ] Keep the summary and event log with the exact code revision used to produce them.

## Passive bench integration (only after approval)

- [ ] Power and read altitude channels without any effector, vehicle command, autopilot
      connection, network, radar/lidar/GNSS source, or flight-controller connection.
- [ ] Verify that the monitor opens only the explicitly configured read-only scalar
      altitude feed and never opens a barometer/pressure-sensor driver, I2C/SPI device,
      autopilot link, or writes calibration/control output.
- [ ] Verify source loss, stale observations, malformed observations, timestamp offsets,
      reference/unit/sign mismatches, and altitude-range mismatches fail closed with stable
      reasons.
- [ ] Verify a deliberately biased altitude in a **simulation or local test feed** is
      declared, quarantined, and recovered only after the configured consecutive streak;
      do not inject pressure, radar/lidar, GNSS, RF, or other external interference.
- [ ] Verify the process fails closed if its input source disappears, the channel
      configuration becomes insufficient, the altitude uncertainty/jump limit is exceeded,
      or the supervisor heartbeat becomes stale.
- [ ] Record whether the run is `SIM`, `REPLAY`, `BENCH`, or another evidence level; never
      label a simulation or replay as hardware evidence.
- [ ] Stop immediately if the reported altitude, uncertainty, residual, channel health, or
      fault state does not match the recorded inputs.

## Evidence boundary

A successful simulator run is `SIM` evidence only. A static desktop replay of recorded
scalar altitude observations is `REPLAY` evidence only if the source capture is documented,
authorized, and licensed and contains no unnecessary location or personal data. A powered
barometric-channel bench run becomes `BENCH` evidence only after wiring, channel
alignment/calibration, reference/unit/timestamp conventions, pressure-to-altitude
conversion review, rejection paths, safe read-only operation, and independent review are
verified. This repository claims no barometer hardware, calibrated-altimeter, radar/lidar,
GNSS, bench, field, SITL, or certified vertical-navigation validation, and none of its
results authorize flight-control integration, airspace interference, or effector/vehicle
operation.
