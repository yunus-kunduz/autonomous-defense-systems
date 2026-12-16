# ADR 0006 — Acoustic-Bearing Integrity Safety Architecture

- **Status:** Accepted
- **Date:** 2026-12-16
- **Project:** 07 — Passive Acoustic-Bearing and Microphone-Channel Integrity Monitor
  (`acoustic-bearing`)

## Context

Project 07 adds a passive planar acoustic-bearing research prototype. It consumes local
time-difference-of-arrival (TDOA) scalar observations with positive uncertainty and quality
relative to a configured reference microphone, gates each observation, solves a robust
far-field bearing from a validated non-collinear planar microphone array, quarantines
inconsistent channels with hysteretic recovery, tracks per-channel health, and latches
`UNTRUSTED` when solver/geometry, residual, bearing-uncertainty, or bearing-jump limits
are violated. It is explicitly read-only and non-capturing: there is no audio-capture API,
raw waveform or audio-file storage, microphone hardware driver, RF interface, network
client, socket, actuator, or vehicle/effector control output in the repository.

The project must be testable without acoustic hardware while keeping a clear boundary
between pure geometry/integrity logic, a deterministic simulated TDOA environment, and a
finite scenario. It must also be honest about limits: planar far-field TDOA geometry is
not waveform-level acoustic localization, statistical residual/uncertainty checks are not
a certified acoustic-integrity guarantee, simulated TDOA scalars are not calibrated
microphone-array measurements, and simulation is not audio, microphone, acoustic-array,
RF, bench, SITL, or field validation.

## Decision

1. **Independent package and pure core.** Ship `07-passive-acoustic-bearing-monitor/` as a
   separate pure-Python package (`acoustic_bearing`, version synchronized with the
   monorepo). Core modules (`clock_math`, `geometry`, `measurement`, `integrity`) have no
   audio, hardware, socket, network, RF, subprocess, or actuator imports.
2. **Local TDOA scalars and read-only inputs.** Use finite local
   `node-minus-reference` TDOA observations in seconds, positive one-sigma uncertainty,
   and quality in `(0, 1]`. Microphones are configured locally in planar local east/north
   metres with a configured reference and non-collinear aperture. The model is
   `tdoa_i = -(delta_p_i · u)/c`; compass bearing is clockwise from north. The monitor emits
   bearing/trust snapshots and events only; it never captures, stores, or transmits audio.
3. **Fail-closed measurement front end.** Reject invalid scan clocks, reference mismatch,
   unknown nodes, duplicate nodes, future timestamps, stale samples, excessive uncertainty,
   and low quality in a deterministic order with stable reason codes. Track configured
   non-reference channel health as online, stale, or unknown from accepted observations
   only.
4. **Robust far-field solver with exhaustive seed selection.** Validate array aperture,
   membership, uniqueness, reference identity, finite values, and positive uncertainty.
   Evaluate every two-observation seed pair, choose the candidate maximizing inlier count
   then minimizing capped squared normalized residual, hard-exclude observations outside
   `max_tdoa_residual_s`, and refine with Huber IRLS. Fail closed on degenerate
   geometry/eigenvalue, inconsistent direction norm, non-finite normal equations or
   covariance, or insufficient inliers. Derive bearing standard deviation and residual RMS
   from the refined inlier solution.
5. **Hysteretic channel exclusion and recovery.** During steady state, reject a channel
   observation whose residual against the prior solution exceeds `fault_residual_s`,
   declare a channel fault after consecutive rejections, quarantine that channel, and clear
   the fault only after consecutive recovery observations within `recovery_residual_s`.
   Only observations actually accepted into the solved bearing are reported as accepted;
   gate, quarantine, residual, and solver rejections remain visible with reason codes.
6. **Explicit trust modes with fail-closed latch.** Report `INITIALIZING`, `MONITORING`,
   `DEGRADED`, and `UNTRUSTED`. `DEGRADED` covers channel exclusion/quarantine, high
   bearing uncertainty above the alert limit, or rejected measurements. Solver/inlier
   failure, initial or steady-state bearing std above the max limit, bearing jump beyond the
   gate, or invalid clock latches `UNTRUSTED` until an explicit `reset()`. The latched
   snapshot omits bearing metrics; the scenario stops instead of presenting a bearing as
   usable.
7. **Stdlib-only runtime and deterministic scenario.** Reuse the runtime pattern (clock,
   config fingerprint, versioned JSONL events, heartbeat supervisor, `RuntimeSession`)
   under `ACOUSTIC_CODE_REVISION` and `ACOUSTIC_EVENT_LOG`. The scenario checks supervisor
   health around every scan, tracks fault/recovery/mode events and channel health, and
   ends fail-closed on supervisor fault or latched `UNTRUSTED`. Simulation evidence is
   labelled `sim` with a non-hardware note; exit `0` requires final state `COMPLETE` and
   final mode `MONITORING`.
8. **Deterministic simulated environment only.** `adapters.py` provides a read-only
   `AcousticObservationSource` protocol, a scripted source, and a seeded planar-wavefront
   TDOA simulator with a four-microphone square array, bearing motion, noise, timestamp
   offsets, channel outage windows, and a channel step-bias window. Default simulation
   injects a `MIC2` step bias at step 25 and demonstrates declaration, quarantine, and
   recovery. The CLI exposes deterministic fault injections that must fail closed.
9. **Evidence boundary and safety scope.** No audio capture, raw-audio persistence,
   waveform synthesis, microphone/array hardware, acoustic calibration, RF, network,
   actuator, or field test is included or claimed. README, docs, and checklist prohibit
   raw-audio persistence, surveillance/targeting/effector/control integration, and acoustic
   interference, and require separate safety, privacy, legal, and hardware review before
   any passive acoustic-array bench integration.

## Consequences

- **Positive:** bearing/integrity logic is deterministic, property-testable, and hardware-
  free; measurement/channel faults fail closed with stable reasons; exhaustive two-
  observation seeding limits single-channel outlier influence; channel exclusion/recovery
  is hysteretic; uncertainty/jump violations latch untrusted state; the read-only and
  no-audio-capture boundary is mechanically checked; simulation evidence is reproducible
  and clearly labelled.
- **Trade-offs:** the linear far-field model ignores near-field curvature, reflections,
  multipath, microphone response, and speed-of-sound variation; exhaustive pair seeding is
  cheap for small arrays but grows combinatorially with channel count; tuning residual,
  uncertainty, alert, and jump limits affects missed faults versus false exclusions;
  channel residual checks depend on the previous solution and a motion model that is absent
  in this prototype.
- **Safety:** microphone/array calibration, audio front-end behavior, real acoustic
  propagation, privacy/legal constraints, and real bearing accuracy remain unvalidated.
  The monitor is a research/education prototype, not a certified acoustic localization,
  surveillance, or targeting system.

## Follow-up

- Add documented coordinate/sign/uncertainty calibration and acoustic-array characterization
  before any passive bench work, under privacy/legal review and without retaining raw
  audio.
- Characterize real TDOA uncertainty, quantization, channel skew, speed-of-sound effects,
  reflections, and outage behavior under an authorized, non-interfering test plan; never
  record or target people or generate acoustic interference.
- Add recorded scalar-TDOA replay evidence only from documented, authorized captures that
  contain no raw audio or personal data.
- Triage mutation survivors and add calibration fixtures without weakening fail-closed
  gates or adding audio-capture, network, RF, or actuator capability.
