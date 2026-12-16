# Timing Monitor Bring-up and Evidence Boundary

This checklist is for a future passive, read-only bench integration. The repository has
not been connected to a PPS/GNSS timing receiver, oscillator, serial device, NTP/PTP
network feed, system-clock API, or actuator. It is not a substitute for a qualified
timing-safety, RF, or legal review.

## Scope rules

- [ ] Keep the monitor strictly read-only. Do **not** connect its output to a system-clock
      setter, oscillator discipline input, flight controls, motor drivers, mission planning,
      or any actuator/effector.
- [ ] Do not query live NTP/PTP services, capture RF, transmit, spoof, jam, or interfere
      with timing/GNSS signals from this project.
- [ ] Use only a receiver/timing source, antenna, and test setup authorized for the planned
      work.
- [ ] Treat every simulator result as `SIM` evidence, not as PPS, NTP, receiver, bench,
      field, or timing-certification evidence.
- [ ] Stop the test if the monitor reports `UNTRUSTED`, if measurement timestamps are
      inconsistent, or if the source behavior is not understood.

## Before connecting a source

- [ ] Record the exact package revision and runtime configuration; set
      `TIMINGINT_CODE_REVISION` explicitly outside a git checkout.
- [ ] Verify the timing source reports **source-minus-local clock offset in seconds** in the
      documented sign convention, not raw ticks, pulse counts, UTC fields, or a different
      epoch/sign.
- [ ] Verify the source reports a positive one-sigma offset uncertainty in seconds and a
      quality value in `(0, 1]`.
- [ ] Confirm timestamps are monotonic seconds from a documented local clock and are
      comparable between primary and backup sources; never let the monitor write that clock.
- [ ] Confirm every source ID is configured locally with the correct `REFERENCE`/`BACKUP`
      kind; no remote source may be added dynamically.
- [ ] Set uncertainty, quality, holdover, and untrusted limits conservatively from measured
      source behavior, not optimistic datasheet values.
- [ ] Verify stale/future/uncertainty/quality gates and confirm rejected observations are
      visible in the event log.
- [ ] Record the timing source model, antenna/cable setup if any, oscillator specification,
      and sign/frame conventions in the test notes.

## Deterministic simulator checks

- [ ] Run `python3 src/sim_timing_integrity.py --steps 80` and confirm one fault declaration,
      one recovery, one holdover entry, and a final `LOCKED` mode.
- [ ] Run with `--stale-measurements` and `--future-measurements`; each must exit non-zero
      and must not report a locked solution.
- [ ] Run with a primary-reference outage; confirm `HOLDOVER` is reported and the monitor
      latches `UNTRUSTED` after the holdover horizon rather than claiming a locked solution.
- [ ] Run with a combined primary+backup outage; confirm the monitor latches `UNTRUSTED` and
      stops rather than reporting a trusted estimate.
- [ ] Confirm all generated JSON/JSONL values are finite and the event order is
      deterministic for a fixed seed.
- [ ] Keep the summary and event log with the exact code revision used to produce them.

## Passive bench integration (only after approval)

- [ ] Power the timing source without any system-clock write, oscillator discipline, or
      actuator/vehicle command connected.
- [ ] Verify that the monitor opens only the explicitly configured read-only offset feed.
- [ ] Verify source loss, stale observations, malformed samples, and clock jumps are
      rejected with stable reasons.
- [ ] Verify a deliberately biased offset observation in a **simulation or local test feed**
      is excluded; do not generate real RF interference or manipulate live timing services.
- [ ] Verify the process fails closed if its input source disappears, its holdover horizon
      expires, or the supervisor heartbeat becomes stale.
- [ ] Record whether the run is `SIM`, `REPLAY`, `BENCH`, or another evidence level; never
      label a simulation or replay as hardware evidence.
- [ ] Stop immediately if the reported offset, protection level, holdover age, or fault
      state does not match the recorded inputs.

## Evidence boundary

A successful simulator run is `SIM` evidence only. A static desktop replay of recorded
samples is `REPLAY` evidence only if the source capture is documented and licensed. A
powered timing-source bench run becomes `BENCH` evidence only after the wiring, sign and
timestamp conventions, rejection paths, and read-only boundary are independently verified.
This repository claims no PPS, NTP, RF, oscillator-discipline, bench, field, or
timing-certification validation, and none of its results authorize clock steering or
vehicle operation.
