# Acoustic-Bearing Monitor Bring-up and Evidence Boundary

This checklist is for a future passive, read-only acoustic-array bench integration. The
repository has not been connected to a microphone array, audio-capture device, acoustic
source, network feed, RF interface, or actuator. It is not a substitute for a qualified
acoustic-safety, privacy, legal, or hardware review.

## Scope rules

- [ ] Keep the monitor strictly read-only. Do **not** connect its output to a weapon,
      targeting system, effector, motor driver, flight/mission control loop, guidance
      system, or any actuator/control interface.
- [ ] Do not record, persist, synthesize, transmit, or stream raw audio; the monitor
      consumes scalar local TDOA observations only. Do not capture voices or personal data.
- [ ] Do not use acoustic output to jam, interfere with, or locate people or protected
      operations. Use only an acoustic source/setup authorized for the planned work.
- [ ] Do not connect a network service, RF front end, microphone-capture API, or hardware
      device from this repository. Any future read-only source adapter requires separate
      safety, privacy, legal, and hardware review.
- [ ] Treat every simulator result as `SIM` evidence, not as audio, microphone,
      acoustic-array, bench, field, or localization-certification evidence.
- [ ] Stop the test if the monitor reports `UNTRUSTED`, if observation timestamps or signs
      are inconsistent, or if the acoustic environment or source behavior is not understood.

## Before connecting a source

- [ ] Record the exact package revision and runtime configuration; set
      `ACOUSTIC_CODE_REVISION` explicitly outside a git checkout.
- [ ] Verify the source reports **node-minus-reference arrival-time difference in
      seconds** in the documented sign convention (`tdoa_i = -(delta_p_i · u)/c`), not raw
      audio, sample indices, waveform bytes, or a different sign/epoch.
- [ ] Record microphone coordinates in local east/north metres, the configured reference
      microphone, and non-collinear planar aperture. Confirm the coordinate frame and array
      layout match the physical setup.
- [ ] Verify the source reports a positive one-sigma TDOA uncertainty in seconds and a
      quality value in `(0, 1]`.
- [ ] Confirm timestamps are monotonic seconds from a documented local clock shared across
      channels; the monitor never writes or synchronizes that clock.
- [ ] Confirm every channel ID is configured locally with a non-reference identity; no
      remote or dynamic microphone may be added.
- [ ] Set staleness, future-tolerance, uncertainty, quality, residual, bearing-uncertainty,
      and jump limits conservatively from measured array/source behavior, not optimistic
      datasheet or simulator values.
- [ ] Verify stale/future/uncertainty/quality rejection reasons and confirm rejected
      observations are visible in the event log without raw audio.
- [ ] Record the array geometry, acoustic source/allowed setup, environment, and
      sign/frame conventions in test notes without recording raw audio or personal data.

## Deterministic simulator checks

- [ ] Run `python3 src/sim_acoustic_bearing.py --steps 100` and confirm one channel fault
      declaration, one recovery, `highest_mode: "DEGRADED"`, and a final `MONITORING` mode
      with exit code `0`.
- [ ] Run with `--stale-measurements` and `--future-measurements`; each must exit non-zero
      and remain `INITIALIZING` with no bearing solution.
- [ ] Run with a tight bearing-jump gate (for example
      `--steps 10 --bearing-jump-gate-deg 0.0001`) and confirm latched `UNTRUSTED` and loop
      stop.
- [ ] Run with a small maximum bearing std and confirm `UNTRUSTED` latch on initial or
      steady-state uncertainty exceedance.
- [ ] Run with a persistent channel fault and confirm the scenario ends `DEGRADED` and
      exits non-zero rather than claiming `MONITORING`.
- [ ] Run with a channel outage and confirm the remaining healthy channels can still solve
      or the monitor fails closed; channel ages are reported without raw audio.
- [ ] Confirm all generated JSON/JSONL values are finite and event order is deterministic
      for a fixed seed.
- [ ] Keep the summary and event log with the exact code revision used to produce them.

## Passive bench integration (only after approval)

- [ ] Power the acoustic array/source without any effector, vehicle command, network, or
      raw-audio recording connected.
- [ ] Verify that the monitor opens only the explicitly configured read-only scalar TDOA
      feed and never opens a microphone device or writes audio files.
- [ ] Verify source loss, stale observations, malformed observations, timestamp offsets,
      and sign/geometry mismatches fail closed with stable reasons.
- [ ] Verify a deliberately biased TDOA channel in a **simulation or local test feed** is
      declared, quarantined, and recovered only after the configured consecutive streak;
      do not generate acoustic interference or disrupt protected environments.
- [ ] Verify the process fails closed if its input source disappears, the channel
      configuration becomes insufficient, the bearing uncertainty/jump limit is exceeded,
      or the supervisor heartbeat becomes stale.
- [ ] Record whether the run is `SIM`, `REPLAY`, `BENCH`, or another evidence level; never
      label a simulation or replay as hardware evidence.
- [ ] Stop immediately if the reported bearing, uncertainty, residual, channel health, or
      fault state does not match the recorded inputs.

## Evidence boundary

A successful simulator run is `SIM` evidence only. A static desktop replay of recorded
scalar TDOA samples is `REPLAY` evidence only if the source capture is documented,
authorized, and licensed (with no raw audio retained). A powered acoustic-array bench run
becomes `BENCH` evidence only after wiring, coordinate/sign/timestamp conventions, rejection
paths, safe read-only operation, privacy/legal constraints, and independent review are
verified. This repository claims no audio capture, waveform, microphone, acoustic-array,
RF, bench, field, SITL, or certified localization validation, and none of its results
authorize targeting, surveillance, or effector/vehicle operation.
