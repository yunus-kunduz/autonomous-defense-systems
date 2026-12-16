# ADR 0009 — Passive Attitude-Integrity Safety Architecture

- **Status:** Accepted
- **Date:** 2026-12-16
- **Project:** 10 — Passive Attitude and Inertial-Channel Integrity Monitor
  (`attitude-integrity`)

## Context

Project 10 adds a passive local attitude research prototype. It consumes local roll/pitch/yaw
attitude observations in radians with positive one-sigma uncertainty and quality from
configured redundant inertial channels, gates each observation, solves a robust consensus
orientation, quarantines inconsistent channels with hysteretic recovery, tracks per-channel
health, and latches `UNTRUSTED` when solver, residual, attitude-uncertainty, attitude-jump,
or clock limits are violated. It is explicitly read-only and non-actuating: there is no IMU,
gyroscope, accelerometer, or magnetometer driver, I2C/SPI bus access, raw inertial-sample
acquisition, GNSS interface, calibration/bias-estimation routine, flight-controller link, RF
interface, network client, socket, actuator, or vehicle/effector control output in the
repository.

Attitude differs from a scalar channel: rotations are non-linear and have yaw wrap-around,
quaternion double-cover sign ambiguity, and Euler gimbal-lock singularities. A residual that
subtracts Euler angles directly or averages angles component-wise can report false large
errors near yaw wrap or gimbal lock and can be dragged by a single biased channel. The
project therefore uses intrinsic Z-Y-X Euler angles for local observation exchange and unit
quaternions in scalar-last `(x, y, z, w)` order for consensus, coverage, sign folding, and
geodesic residual computation.

The project must be testable without inertial hardware while keeping a clear boundary
between pure attitude/integrity logic, a deterministic simulated attitude environment, and
a finite scenario. It must also be honest about limits: a local attitude consensus is not a
gyroscope/accelerometer model, sensor-fusion AHRS, magnetometer/GNSS aided navigator,
calibration procedure, or certified attitude/navigation system; statistical residual and
uncertainty checks are not a certified attitude-integrity guarantee; and simulated attitude
is not IMU, inertial-sensor, magnetometer, hardware, bench, SITL, field, or certified
attitude/navigation validation.

## Decision

1. **Independent package and pure core.** Ship `10-passive-attitude-integrity-monitor/` as
   a separate pure-Python package (`attitude_integrity`, version synchronized with the
   monorepo). Core modules (`clock_math`, `attitude`, `measurement`, `integrity`) have no
   IMU/gyroscope/accelerometer/magnetometer driver, I2C/SPI, hardware, socket, network, RF,
   GNSS, subprocess, or actuator imports.
2. **Local attitude inputs and read-only outputs.** Use finite local intrinsic yaw-pitch-roll
   Euler angles (`roll_rad`, `pitch_rad`, `yaw_rad`) with canonical roll in `[-pi, pi]`,
   canonical pitch in `[-pi/2, pi/2]`, yaw wrapped to `[-pi, pi)`, positive one-sigma
   `uncertainty_rad`, and quality in `(0, 1]`. At least three unique channel IDs are
   configured locally so one inconsistent channel can be excluded while retaining a
   consensus. The monitor emits attitude/trust snapshots and scalar events only; it never
   reads raw gyroscope/accelerometer registers, integrates angular rates, accesses sensor
   hardware, or commands a flight-control loop.
3. **Rotation convention and geodesic residuals.** Define active rotation
   `R = Rz(yaw) @ Ry(pitch) @ Rx(roll)` (intrinsic Z-Y-X) and unit quaternions in scalar-last
   `(x, y, z, w)` order. Resolve `q`/`-q` double cover by sign alignment to the reference and
   measure all attitude residuals with the geodesic rotation angle in `[0, pi]`. Exact
   gimbal-lock Euler extraction uses a documented roll-zero convention while consensus and
   residuals remain quaternion-based.
4. **Fail-closed measurement front end.** Reject invalid scan clocks, unknown channels,
   duplicate channels, future timestamps, stale samples, excessive uncertainty, low quality,
   and out-of-range roll/pitch in a deterministic order with stable reason codes. Yaw is
   wrapped on observation construction. Track configured channel health as online, stale, or
   unknown from accepted observations only.
5. **Robust quaternion consensus solver with exhaustive seed selection.** Validate observation
   count, channel uniqueness, finite values, positive uncertainty, and canonical roll/pitch
   range; convert each observation to a unit quaternion. Evaluate every two-observation
   weighted seed pair as a sign-aligned normalized quaternion mean, choose the candidate that
   maximizes geodesic inlier count then minimizes capped squared normalized residual,
   hard-exclude observations outside `max_residual_rad`, and refine the consensus orientation
   with Huber IRLS weighted quaternion means. Fail closed on non-finite accumulator, weight,
   or covariance states, implausible consensus pitch, or insufficient inliers. Derive
   consensus quaternion/Euler attitude, weighted attitude standard deviation, geodesic
   residual RMS, and inlier/total counts from the refined inlier consensus.
6. **Hysteretic channel exclusion and recovery.** Reject initialization channel observations
   whose geodesic attitude residual against the solved consensus exceeds
   `fault_residual_rad`; during steady state, reject a channel observation whose geodesic
   residual against the prior consensus exceeds the same gate, declare a channel fault after
   consecutive rejections, quarantine that channel, and clear the fault only after
   consecutive recovery observations within `recovery_residual_rad` of the previous consensus.
   Only observations actually accepted into the solved attitude are reported as accepted;
   gate, quarantine, residual, and solver rejections remain visible with reason codes.
   Recovery performs no motion compensation and assumes bounded per-scan attitude change.
7. **Explicit trust modes with fail-closed latch.** Report `INITIALIZING`, `MONITORING`,
   `DEGRADED`, and `UNTRUSTED`. `DEGRADED` covers channel exclusion/quarantine, attitude
   uncertainty above the alert limit, or rejected measurements. Solver/inlier failure,
   initial or steady-state attitude std above the max limit, attitude jump beyond the gate,
   or invalid clock latches `UNTRUSTED` until an explicit `reset()`. The latched snapshot omits
   attitude metrics; the scenario stops instead of presenting an attitude as usable.
8. **Stdlib-only runtime and deterministic scenario.** Reuse the runtime pattern (clock,
   config fingerprint, versioned JSONL events, heartbeat supervisor, `RuntimeSession`) under
   `ATTITUDE_CODE_REVISION` and `ATTITUDE_EVENT_LOG`. The scenario checks supervisor health
   around every scan, tracks fault/recovery/mode events and channel health, and ends
   fail-closed on supervisor fault or latched `UNTRUSTED`. Simulation evidence is labelled
   `sim` with a non-hardware note; exit `0` requires final state `COMPLETE` and final mode
   `MONITORING`.
9. **Deterministic simulated environment only.** `adapters.py` provides a read-only
   `AttitudeObservationSource` protocol, a scripted source, and a seeded attitude simulator
   with four logical channels, linear true Euler motion, per-axis Gaussian attitude noise,
   timestamp offsets, channel outage windows, and a yaw step-bias window. Default simulation
   injects an `IMU2` `+0.45 rad` yaw bias at step 25 and demonstrates declaration, quarantine,
   and recovery. The CLI exposes deterministic fault injections that must fail closed.
10. **Evidence boundary and safety scope.** No IMU/gyroscope/accelerometer/magnetometer
    hardware, I2C/SPI driver, raw inertial acquisition, calibration/bias estimation,
    magnetometer/GNSS aiding, flight-controller link, RF, network, actuator, or field test is
    included or claimed. README, docs, and checklist prohibit sensor-hardware integration
    without review, sole-source attitude/navigation use, airspace interference, raw
    inertial/trajectory persistence, and effector/control integration, and require separate
    safety, privacy, legal, and hardware review before any passive inertial-channel bench
    integration.

## Consequences

- **Positive:** attitude/integrity logic is deterministic, property-testable, and
  hardware-free; rotation math avoids yaw-wrap and quaternion-sign artifacts; measurement and
  channel faults fail closed with stable reasons; exhaustive two-observation seeding limits
  single-channel outlier influence; channel exclusion and recovery are hysteretic including
  at initialization; attitude uncertainty/jump violations latch untrusted state; the
  read-only and no-hardware/no-IMU-driver boundary is mechanically checked; simulation
  evidence is reproducible and clearly labelled.
- **Trade-offs:** the local attitude model ignores gyroscope/accelerometer physics, bias
  random walks, scale factor, misalignment, vibration, magnetic disturbances, temperature,
  sensor latency, frame/alignment transforms, gyro integration, and GNSS/magnetometer aiding;
  exhaustive pair seeding is cheap for small channel sets but grows combinatorially with
  channel count; tuning residual, recovery, uncertainty, alert, and jump limits affects
  missed faults versus false exclusions; weighted chordal quaternion means are a local
  robust consensus rather than a full SO(3) covariance filter; gimbal-lock Euler extraction
  is convention-limited even though residuals remain geodesic; channel residual checks depend
  on the prior consensus and assume bounded per-scan attitude change because recovery has no
  motion compensation.
- **Safety:** real inertial-sensor characterization, channel alignment, calibration, frame
  conventions, sample timing, vibration, temperature, and real attitude accuracy remain
  unvalidated. The monitor is a research/education prototype, not a certified AHRS,
  attitude-integrity, navigation, or flight-control system.

## Follow-up

- Add documented frame, axis-sign, mounting-alignment, quaternion/Euler convention, and
  inertial-channel characterization before any passive bench work, under safety and privacy
  review and without connecting to a flight-control loop.
- Characterize real channel noise, bias drift, vibration, temperature effects, timestamp skew,
  latency, and outages under an authorized, non-interfering test plan; never use it as the
  sole attitude source or for airspace interference.
- Evaluate motion-compensated or dynamics-aware recovery and scan-interval constraints before
  applying the monitor to fast-rotating platforms; add recorded attitude replay evidence only
  from documented, authorized captures that minimize location/personal data.
- Triage mutation survivors and add calibration fixtures without weakening fail-closed gates
  or adding IMU-driver, flight-controller, network, RF, GNSS, or actuator capability.
