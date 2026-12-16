# ADR 0008 — Passive Altitude-Integrity Safety Architecture

- **Status:** Accepted
- **Date:** 2026-12-16
- **Project:** 09 — Passive Altitude and Barometric-Channel Integrity Monitor
  (`altitude-integrity`)

## Context

Project 09 adds a passive local scalar-altitude research prototype. It consumes local
altitude observations in metres with positive one-sigma uncertainty and quality from
configured redundant barometric channels, gates each observation, solves a robust consensus
altitude, quarantines inconsistent channels with hysteretic recovery, tracks per-channel
health, and latches `UNTRUSTED` when solver, residual, altitude-uncertainty, altitude-jump,
or clock limits are violated. It is explicitly read-only and non-actuating: there is no
barometer or pressure-sensor driver, I2C/SPI access, radar/lidar altimeter or GNSS
interface, raw pressure/temperature acquisition, terrain database, flight-controller link,
RF interface, network client, socket, actuator, or vehicle/effector control output in the
repository.

The project must be testable without barometer hardware while keeping a clear boundary
between pure altitude/integrity logic, a deterministic simulated altitude environment, and
a finite scenario. It must also be honest about limits: a local scalar-altitude model is
not a barometer, pressure-to-altitude converter, temperature-compensation model, calibrated
altimeter, radar/lidar/GNSS fusion system, or terrain-awareness system; statistical residual
and uncertainty checks are not a certified vertical-navigation integrity guarantee; and
simulated altitude is not hardware, bench, SITL, field, or certified vertical-navigation
validation.

## Decision

1. **Independent package and pure core.** Ship `09-passive-altitude-integrity-monitor/` as
   a separate pure-Python package (`altitude_integrity`, version synchronized with the
   monorepo). Core modules (`clock_math`, `altitude`, `measurement`, `integrity`) have no
   barometer/pressure-sensor, I2C/SPI, hardware, socket, network, RF, GNSS, subprocess, or
   actuator imports.
2. **Local scalar altitude inputs and read-only outputs.** Use finite local scalar
   `altitude_m` in metres above the configured vertical reference, positive one-sigma
   `uncertainty_m`, and quality in `(0, 1]`. At least three unique channel IDs are
   configured locally so one inconsistent channel can be excluded while retaining a
   consensus. The monitor emits altitude/trust snapshots and scalar events only; it never
   reads raw pressure registers, converts pressure to altitude, accesses sensor hardware, or
   commands a flight-control loop.
3. **Fail-closed measurement front end.** Reject invalid scan clocks, unknown channels,
   duplicate channels, future timestamps, stale samples, excessive uncertainty, low quality,
   and out-of-range altitudes in a deterministic order with stable reason codes. Track
   configured channel health as online, stale, or unknown from accepted observations only.
4. **Robust consensus solver with exhaustive seed selection.** Validate observation count,
   channel uniqueness, finite values, positive uncertainty, and plausible altitude range.
   Evaluate every two-observation weighted seed pair, choose the candidate maximizing inlier
   count then minimizing capped squared normalized residual, hard-exclude observations
   outside `max_residual_m`, and refine the consensus altitude with Huber IRLS weighted
   means. Fail closed on non-finite accumulator, weight, or covariance states, out-of-range
   consensus altitude, or insufficient inliers. Derive consensus altitude, weighted altitude
   standard deviation, residual RMS in metres, and inlier/total counts from the refined
   inlier consensus.
5. **Hysteretic channel exclusion and recovery.** Reject initialization channel
   observations whose altitude residual against the solved consensus exceeds
   `fault_residual_m`; during steady state, reject a channel observation whose residual
   against the prior consensus exceeds the same gate, declare a channel fault after
   consecutive rejections, quarantine that channel, and clear the fault only after
   consecutive recovery observations within `recovery_residual_m`. Only observations
   actually accepted into the solved altitude are reported as accepted; gate, quarantine,
   residual, and solver rejections remain visible with reason codes.
6. **Explicit trust modes with fail-closed latch.** Report `INITIALIZING`, `MONITORING`,
   `DEGRADED`, and `UNTRUSTED`. `DEGRADED` covers channel exclusion/quarantine, altitude
   uncertainty above the alert limit, or rejected measurements. Solver/inlier failure,
   initial or steady-state altitude std above the max limit, altitude jump beyond the gate,
   or invalid clock latches `UNTRUSTED` until an explicit `reset()`. The latched snapshot
   omits altitude metrics; the scenario stops instead of presenting an altitude as usable.
7. **Stdlib-only runtime and deterministic scenario.** Reuse the runtime pattern (clock,
   config fingerprint, versioned JSONL events, heartbeat supervisor, `RuntimeSession`)
   under `ALTITUDE_CODE_REVISION` and `ALTITUDE_EVENT_LOG`. The scenario checks supervisor
   health around every scan, tracks fault/recovery/mode events and channel health, and ends
   fail-closed on supervisor fault or latched `UNTRUSTED`. Simulation evidence is labelled
   `sim` with a non-hardware note; exit `0` requires final state `COMPLETE` and final mode
   `MONITORING`.
8. **Deterministic simulated environment only.** `adapters.py` provides a read-only
   `AltitudeObservationSource` protocol, a scripted source, and a seeded scalar-altitude
   simulator with four logical channels, linear true-altitude motion, altitude noise,
   timestamp offsets, channel outage windows, and a channel step-bias window. Default
   simulation injects a `BAR2` +18 m bias at step 25 and demonstrates declaration,
   quarantine, and recovery. The CLI exposes deterministic fault injections that must fail
   closed.
9. **Evidence boundary and safety scope.** No barometer/pressure-sensor hardware, I2C/SPI
   driver, pressure conversion, calibration routine, radar/lidar/GNSS input, terrain
   database, flight-controller link, RF, network, actuator, or field test is included or
   claimed. README, docs, and checklist prohibit sensor-hardware integration without review,
   sole-source vertical navigation, airspace interference, raw pressure/trajectory
   persistence, and effector/control integration, and require separate safety, privacy,
   legal, and hardware review before any passive barometric-channel bench integration.

## Consequences

- **Positive:** altitude/integrity logic is deterministic, property-testable, and
  hardware-free; measurement/channel faults fail closed with stable reasons; exhaustive
  two-observation seeding limits single-channel outlier influence; channel exclusion and
  recovery are hysteretic including at initialization; uncertainty/jump violations latch
  untrusted state; the read-only and no-hardware/no-barometer-driver boundary is
  mechanically checked; simulation evidence is reproducible and clearly labelled.
- **Trade-offs:** the scalar local-altitude model ignores pressure/temperature physics,
  humidity, sensor lag, pressure-port effects, altitude reference changes, geoid/ellipsoid
  conversion, terrain, and temporal atmospheric variation; exhaustive pair seeding is cheap
  for small channel sets but grows combinatorially with channel count; tuning residual,
  uncertainty, alert, and jump limits affects missed faults versus false exclusions; channel
  residual checks depend on the prior consensus and assume bounded vertical rate between
  scans.
- **Safety:** real barometer calibration, pressure-to-altitude conversion, channel
  alignment, board-level noise, pneumatic installation, and real altitude accuracy remain
  unvalidated. The monitor is a research/education prototype, not a certified altimeter,
  vertical-navigation-integrity, terrain-awareness, or flight-control system.

## Follow-up

- Add documented reference-height, unit, pressure-to-altitude conversion, and
  barometric-channel characterization before any passive bench work, under safety and
  privacy review and without connecting to a flight-control loop.
- Characterize real channel noise, bias drift, temperature effects, timestamp skew,
  pressure-port lag, and outages under an authorized, non-interfering test plan; never use
  it as the sole altitude source or for airspace interference.
- Add recorded scalar-altitude replay evidence only from documented, authorized captures
  that minimize location/personal data.
- Triage mutation survivors and add calibration fixtures without weakening fail-closed gates
  or adding barometer-driver, flight-controller, network, RF, or actuator capability.
