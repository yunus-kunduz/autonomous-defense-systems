# Navigation Monitor Bring-up and Evidence Boundary

This checklist is for a future passive, read-only bench integration. The repository has
not been connected to a GNSS receiver, odometry hardware, serial device, network feed, or
vehicle. It is not a substitute for a qualified navigation-safety, RF, or legal review.

## Scope rules

- [ ] Keep the monitor strictly read-only. Do **not** connect its output to flight controls,
      motor drivers, mission planning, or any actuator/effector.
- [ ] Do not transmit, spoof, jam, or interfere with GNSS/RF signals. Do not use a real
      GNSS interference source in this project.
- [ ] Use only a receiver, antenna, and test area that are authorized for the planned work.
- [ ] Treat every simulator result as `SIM` evidence, not as receiver, bench, field, or
      flight evidence.
- [ ] Stop the test if the monitor reports `UNTRUSTED`, if measurement timestamps are
      inconsistent, or if the source behavior is not understood.

## Before connecting a sensor

- [ ] Record the exact package revision and runtime configuration; set
      `NAVINT_CODE_REVISION` explicitly outside a git checkout.
- [ ] Verify the GNSS source reports local north/east metres in the same convention as the
      filter, or document and test the conversion separately.
- [ ] Verify the odometry source reports north/east velocity in m/s, not wheel counts,
      heading, body-frame velocity, or a different sign convention.
- [ ] Confirm timestamps are monotonic seconds from a documented clock and are comparable
      between sources.
- [ ] Confirm every source ID is configured locally and matches the intended measurement
      kind; no remote source may be added dynamically.
- [ ] Set sigma and quality conservatively from measured source behavior, not optimistic
      datasheet values.
- [ ] Verify stale/future/sigma/quality gates and confirm rejected measurements are visible
      in the event log.
- [ ] Record the GNSS antenna location, odometry calibration, and coordinate frame in the
      test notes.

## Deterministic simulator checks

- [ ] Run `python3 src/sim_nav_integrity.py --steps 80` and confirm one fault declaration,
      one recovery, and a final `NOMINAL` mode.
- [ ] Run with `--stale-measurements`, `--future-measurements`, and a full GNSS outage; each
      must exit non-zero and must not report a trusted solution.
- [ ] Run with a long GNSS+odometry outage; confirm the monitor latches `UNTRUSTED` and the
      scenario stops rather than claiming dead-reckoning navigation is valid.
- [ ] Confirm all generated JSON/JSONL values are finite and the event order is
      deterministic for a fixed seed.
- [ ] Keep the summary and event log with the exact code revision used to produce them.

## Passive bench integration (only after approval)

- [ ] Power the GNSS receiver and odometry source without any actuator or vehicle motion
      command connected.
- [ ] Verify that the monitor opens only the explicitly configured read-only source.
- [ ] Verify source loss, stale reports, malformed samples, and clock jumps are rejected
      with stable reasons.
- [ ] Verify a deliberately biased simulated GNSS report in a **simulation or local test
      feed** is excluded; do not generate real GNSS interference.
- [ ] Verify the process fails closed if its input source disappears or the supervisor
      heartbeat becomes stale.
- [ ] Record whether the run is `SIM`, `BENCH`, or another evidence level; never label a
      simulation as hardware evidence.
- [ ] Stop immediately if the reported position, protection level, or fault state does not
      match the recorded inputs.

## Evidence boundary

A successful simulator run is `SIM` evidence only. A static desktop replay of recorded
samples is `REPLAY` evidence only if the source capture is documented and licensed. A
powered receiver/odometry bench run becomes `BENCH` evidence only after the wiring, timing,
coordinate conventions, rejection paths, and read-only boundary are independently verified.
This repository claims no bench, field, flight, or RF validation, and none of its results
authorize flight or vehicle operation.
