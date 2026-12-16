# ADR 0007 — Magnetic-Heading Integrity Safety Architecture

- **Status:** Accepted
- **Date:** 2026-12-16
- **Project:** 08 — Passive Magnetic-Heading and Magnetometer-Channel Integrity Monitor
  (`magnetic-heading`)

## Context

Project 08 adds a passive planar magnetic-heading research prototype. It consumes local
body-frame horizontal magnetic-field vector observations `(bx_ut, by_ut)` in microtesla
with positive isotropic component uncertainty and quality from configured redundant
channels, gates each observation, solves a robust consensus field vector and true heading
with configured east-positive declination, quarantines inconsistent channels with
hysteretic recovery, tracks per-channel health, and latches `UNTRUSTED` when solver,
residual, heading-uncertainty, or heading-jump limits are violated. It is explicitly
read-only and non-actuating: there is no magnetometer driver, I2C/SPI access, raw sensor
acquisition, field generator/coil control, magnetic-anomaly targeting, RF interface,
network client, socket, actuator, or vehicle/effector control output in the repository.

The project must be testable without magnetometer hardware while keeping a clear boundary
between pure field/integrity logic, a deterministic simulated horizontal-field environment,
and a finite scenario. It must also be honest about limits: a body-frame horizontal-field
model is not a calibrated compass or tri-axial sensor model, statistical residual and
uncertainty checks are not a certified navigation-integrity guarantee, simulated field
vectors are not calibrated magnetometer measurements, and simulation is not magnetometer,
magnetic-bench, field, RF, SITL, anomaly-detection, or navigation-certification validation.

## Decision

1. **Independent package and pure core.** Ship `08-passive-magnetic-heading-monitor/` as a
   separate pure-Python package (`magnetic_heading`, version synchronized with the
   monorepo). Core modules (`clock_math`, `heading`, `measurement`, `integrity`) have no
   magnetometer, I2C/SPI, hardware, socket, network, RF, field-generation, subprocess, or
   actuator imports.
2. **Local horizontal-field scalars and read-only inputs.** Use finite local
   body-frame horizontal-field observations `(bx_ut, by_ut)` in microtesla, positive
   one-sigma component uncertainty, and quality in `(0, 1]`. At least three unique channel
   IDs are configured locally so one inconsistent channel can be excluded while retaining
   a consensus. The horizontal-field convention is
   `bx = H cos(psi - delta)`, `by = -H sin(psi - delta)` for true heading `psi` clockwise
   from true north and east-positive declination `delta`; magnetic heading is
   `atan2(-by, bx)`, and true heading adds declination modulo 360. The monitor emits
   heading/trust snapshots and scalar events only; it never drives coils, generates or
   cancels magnetic fields, or accesses sensor hardware.
3. **Fail-closed measurement front end.** Reject invalid scan clocks, unknown channels,
   duplicate channels, future timestamps, stale samples, excessive uncertainty, low
   quality, and implausible field magnitude in a deterministic order with stable reason
   codes. Track configured channel health as online, stale, or unknown from accepted
   observations only.
4. **Robust consensus solver with exhaustive seed selection.** Validate observation count,
   channel uniqueness, finite values, positive uncertainty, and plausible field magnitude.
   Evaluate every two-observation weighted seed pair, choose the candidate maximizing
   inlier count then minimizing capped squared normalized vector residual, hard-exclude
   observations outside `max_vector_residual_ut`, and refine the consensus vector with
   Huber IRLS weighted component means. Fail closed on non-finite accumulator, weight, or
   covariance states, implausible consensus magnitude, or insufficient inliers. Derive
   true heading, linearized heading standard deviation, residual RMS in microtesla, and
   field strength from the refined inlier consensus.
5. **Hysteretic channel exclusion and recovery.** Reject initialization channel
   observations whose vector residual against the solved consensus exceeds
   `fault_residual_ut`; during steady state, reject a channel observation whose residual
   against the prior consensus exceeds the same gate, declare a channel fault after
   consecutive rejections, quarantine that channel, and clear the fault only after
   consecutive recovery observations within `recovery_residual_ut`. Only observations
   actually accepted into the solved heading are reported as accepted; gate, quarantine,
   residual, and solver rejections remain visible with reason codes.
6. **Explicit trust modes with fail-closed latch.** Report `INITIALIZING`, `MONITORING`,
   `DEGRADED`, and `UNTRUSTED`. `DEGRADED` covers channel exclusion/quarantine, heading
   uncertainty above the alert limit, or rejected measurements. Solver/inlier failure,
   initial or steady-state heading std above the max limit, heading jump beyond the gate,
   or invalid clock latches `UNTRUSTED` until an explicit `reset()`. The latched snapshot
   omits heading metrics; the scenario stops instead of presenting a heading as usable.
7. **Stdlib-only runtime and deterministic scenario.** Reuse the runtime pattern (clock,
   config fingerprint, versioned JSONL events, heartbeat supervisor, `RuntimeSession`)
   under `MAGNETIC_CODE_REVISION` and `MAGNETIC_EVENT_LOG`. The scenario checks supervisor
   health around every scan, tracks fault/recovery/mode events and channel health, and
   ends fail-closed on supervisor fault or latched `UNTRUSTED`. Simulation evidence is
   labelled `sim` with a non-hardware note; exit `0` requires final state `COMPLETE` and
   final mode `MONITORING`.
8. **Deterministic simulated environment only.** `adapters.py` provides a read-only
   `MagneticObservationSource` protocol, a scripted source, and a seeded horizontal-field
   vector simulator with four logical aligned channels, true-heading motion, declination,
   field strength, per-component noise, timestamp offsets, channel outage windows, and a
   channel vector-bias window. Default simulation injects a `MAG2` bias at step 25 and
   demonstrates declaration, quarantine, and recovery. The CLI exposes deterministic fault
   injections that must fail closed.
9. **Evidence boundary and safety scope.** No magnetometer hardware, I2C/SPI driver,
   calibration routine, field generation/cancellation, magnetic-anomaly detection,
   surveillance/targeting, RF, network, actuator, or field test is included or claimed.
   README, docs, and checklist prohibit sensor-hardware integration without review,
   magnetic anomaly/surveillance/targeting use, field generation/interference, and
   effector/control integration, and require separate safety, privacy, legal, and hardware
   review before any passive magnetometer-channel bench integration.

## Consequences

- **Positive:** field/heading/integrity logic is deterministic, property-testable, and
  hardware-free; measurement/channel faults fail closed with stable reasons; exhaustive
  two-observation seeding limits single-channel outlier influence; channel exclusion and
  recovery are hysteretic including at initialization; uncertainty/jump violations latch
  untrusted state; the read-only and no-hardware/no-field-generation boundary is
  mechanically checked; simulation evidence is reproducible and clearly labelled.
- **Trade-offs:** the planar horizontal-field model ignores tri-axial tilt, hard/soft-iron
  distortion, calibration errors, magnetic gradients/anomalies, declination uncertainty,
  and temporal field variation; exhaustive pair seeding is cheap for small channel sets
  but grows combinatorially with channel count; tuning residual, uncertainty, alert, and
  jump limits affects missed faults versus false exclusions; channel residual checks depend
  on the prior consensus and assume bounded heading rate between scans.
- **Safety:** real magnetometer calibration, channel alignment, board-level noise,
  magnetic environment, privacy implications of field data, and real heading accuracy
  remain unvalidated. The monitor is a research/education prototype, not a certified
  compass, navigation-integrity, anomaly-detection, surveillance, or targeting system.

## Follow-up

- Add documented axis/sign/unit/declination calibration and magnetometer-channel
  characterization before any passive bench work, under safety and privacy review and
  without field generation or interference.
- Characterize real component noise, bias drift, hard/soft-iron effects, mounting
  misalignment, timestamp skew, and outages under an authorized, non-interfering test
  plan; never use it for anomaly targeting, surveillance, or tracking people.
- Add recorded scalar field-vector replay evidence only from documented, authorized
  captures that minimize location/personal data.
- Triage mutation survivors and add calibration fixtures without weakening fail-closed
  gates or adding magnetometer-driver, field-generation, network, RF, or actuator
  capability.
