# ADR 0005 — Timing Integrity Safety Architecture

- **Status:** Accepted
- **Date:** 2026-12-16
- **Project:** 06 — Passive Timing-Integrity and Holdover Monitor (`timing-integrity`)

## Context

Project 06 adds a passive local timing-trust research prototype. It consumes timestamped
source-minus-local clock offset observations with uncertainty and quality from simulated
primary (`PPS`) and backup (`TOD`) references, gates each observation, fuses accepted
offsets with a bounded two-state clock filter, excludes a repeatedly inconsistent source,
reports bounded holdover when the primary reference is unavailable, and latches
`UNTRUSTED` when covariance or the holdover horizon is exceeded. It is explicitly
read-only and non-transmitting: there is no PPS/GNSS timing receiver, NTP/PTP client,
socket, RF front end, oscillator control, system-clock write, actuator, or vehicle-control
output in the repository.

The project must be testable without timing hardware while keeping a clear boundary
between pure monitor logic, a deterministic simulated offset environment, and a finite
scenario. It must also be honest about limits: statistical offset gating is not a certified
timing-integrity guarantee, local simulated offset seconds are not a traceable time scale,
drift model coefficients are not calibrated oscillator physics, and simulation is not PPS,
NTP, RF, receiver, bench, or field validation.

## Decision

1. **Independent package and pure core.** Ship `06-passive-timing-integrity-monitor/` as a
   separate pure-Python package (`timing_integrity`, version synchronized with the monorepo).
   Core modules (`clock_math`, `measurement`, `filter`, `integrity`) have no hardware,
   socket, network, RF, system-clock write, actuator, or control imports.
2. **Local offset seconds and read-only inputs.** Use finite source-minus-local clock offset
   observations in seconds, positive one-sigma uncertainty, and quality in `(0, 1]`.
   Accepted source kinds are locally configured `REFERENCE` and `BACKUP` only. The monitor
   emits trust snapshots and events; it never writes a clock or produces a control signal.
3. **Fail-closed measurement front end.** Reject invalid scan clocks, unknown sources, kind
   mismatches, future timestamps, stale samples, excessive uncertainty, and low quality in
   a deterministic order with stable reason codes. Track configured source health as
   online, stale, or unknown from accepted samples only.
4. **Bounded two-state clock filter.** Maintain offset and drift (`s` and `s_per_s`), predict
   with constant-drift transition and white-noise drift process covariance within maximum
   time-step bounds, and update offset with Joseph-form covariance and a scalar Mahalanobis
   innovation. Reject backwards or excessive time steps, non-finite inputs/sigmas, and
   singular or non-finite innovation variance.
5. **Hysteretic fault exclusion and recovery.** Reject an innovation outside the configured
   scalar chi-square gate, declare a source fault after consecutive rejections, quarantine
   its samples, and only clear the fault after a configured recovery streak. Only
   observations actually applied to the filter are reported as accepted; gate, quarantine,
   and filter rejections remain visible with reason codes.
6. **Explicit trust modes with bounded holdover and fail-closed latch.** Report
   `INITIALIZING`, `LOCKED`, `HOLDOVER`, and `UNTRUSTED`. `HOLDOVER` covers source
   exclusion/quarantine, primary-reference staleness, rejected measurements, and
   protection-level exceedance. Compute `protection_level_s = factor × offset standard
   deviation`. A covariance, holdover-horizon, invalid-clock, or filter/time violation
   latches `UNTRUSTED` until an explicit `reset()`; the scenario stops instead of presenting
   a holdover estimate as a locked solution.
7. **Stdlib-only runtime and deterministic scenario.** Reuse the runtime pattern (clock,
   config fingerprint, versioned JSONL events, heartbeat supervisor, `RuntimeSession`)
   under `TIMINGINT_CODE_REVISION` and `TIMINGINT_EVENT_LOG`. The scenario checks supervisor
   health around every scan, tracks fault/recovery/holdover events and modes, and ends
   fail-closed on supervisor fault or latched `UNTRUSTED`. Simulation evidence is labelled
   `sim` with a non-hardware note; exit `0` requires a final `LOCKED` mode.
8. **Deterministic simulated environment only.** `adapters.py` provides a read-only
   `TimingSensorSource` protocol, a scripted source, and a seeded PPS/TOD offset simulator
   with noise, timestamp offsets, and finite step-fault/outage windows. Default simulation
   injects a primary-reference step fault and demonstrates declaration, quarantine,
   bounded holdover, and recovery. The CLI exposes deterministic fault injections that must
   fail closed.
9. **Evidence boundary and safety scope.** No PPS/GNSS timing receiver, NTP/PTP capture,
   oscillator bench calibration, serial integration, system-clock write, or field test is
   included or claimed. README, docs, and checklist prohibit clock-discipline/control
   integration and live timing-service manipulation and require separate safety, legal, and
   hardware review before any passive timing-source integration.

## Consequences

- **Positive:** monitor logic is deterministic, property-testable, and hardware-free;
  measurement/source faults fail closed with stable reasons; exclusion/recovery is explicit
  and hysteretic; holdover is bounded and latched untrusted state is fail-closed; the
  read-only boundary is mechanically checked; simulation evidence is reproducible and
  clearly labelled.
- **Trade-offs:** a linear two-state clock model and scalar innovation gate are local
  approximations; tuning uncertainty, drift process noise, and chi-square/alert/holdover
  limits affects missed faults versus false exclusions; tracked drift from offset
  observations alone is observability-limited; backup source updates can keep covariance
  small while the primary reference is unavailable, so primary staleness and holdover
  limits are reported separately.
- **Safety:** PPS/GNSS timing reception, NTP/PTP network behavior, oscillator temperature
  and aging, holdover hardware, system-clock APIs, and real traceable time calibration
  remain unvalidated. The monitor is a research/education prototype, not a certified
  timing receiver, time-transfer system, or clock-discipline safety system.

## Follow-up

- Add documented sign/epoch/uncertainty calibration and timing-source benchmarks before
  any passive bench work.
- Characterize real source uncertainty, quantization, asymmetry, temperature drift, and
  outage behavior under an authorized, non-interfering test plan; never manipulate live
  timing services or generate RF interference.
- Add recorded timing-offset replay evidence only from licensed, documented captures.
- Triage mutation survivors and add calibration fixtures without weakening fail-closed
  gates or adding any clock-write, network, RF, or actuator capability.
