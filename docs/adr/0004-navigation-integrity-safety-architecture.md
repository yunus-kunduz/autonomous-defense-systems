# ADR 0004 — Navigation Integrity Safety Architecture

- **Status:** Accepted
- **Date:** 2026-12-16
- **Project:** 05 — Navigation Integrity and GNSS Fault-Exclusion Monitor (`nav-integrity`)

## Context

Project 05 adds a passive navigation-trust research prototype. It consumes timestamped
local GNSS position fixes and odometry velocity reports, fuses them with a bounded planar
Kalman filter, checks innovations against a statistical gate, excludes a repeatedly
inconsistent source, and reports whether the estimate may be trusted. It is explicitly
read-only and non-transmitting: there is no GNSS receiver, antenna, RF front end, jamming
or spoofing source, odometry hardware, serial device, network interface, actuator, or
vehicle-control output in the repository.

The project must be testable without navigation hardware while keeping a clear boundary
between pure monitor logic, a deterministic simulated sensor environment, and a finite
scenario. It must also be honest about limits: statistical innovation gating is not a
certified RAIM/integrity guarantee, local north/east geometry is not a global geodesic
navigation solution, and simulation is not receiver, bench, field, or flight validation.

## Decision

1. **Independent package and pure core.** Ship `05-navigation-integrity-monitor/` as a
   separate pure-Python package (`nav_integrity`, version synchronized with the monorepo).
   Core modules (`geometry`, `measurement`, `filter`, `integrity`) have no hardware,
   socket, serial, RF, actuator, or control imports.
2. **Local planar frame and read-only inputs.** Use local tangent north/east metres and
   metres per second with finite validation. Accepted sources are configured GNSS position
   and odometry velocity only. The monitor emits trust snapshots and events; it never
   produces a control, guidance, or actuator command.
3. **Fail-closed measurement front end.** Reject invalid scan clocks, unknown sensors, kind
   mismatches, future timestamps, stale samples, excessive sigma, and low quality in a
   deterministic order with stable reason codes. Track configured source health as online,
   stale, or unknown from accepted samples only.
4. **Bounded four-state filter.** Maintain north/east position and velocity, predict with
   constant velocity and white-acceleration process noise within maximum time-step bounds,
   and update position/velocity with Joseph-form covariance and 2D innovation covariance.
   Reject backwards or excessive time steps, non-finite inputs/sigmas, and singular or
   non-finite innovation covariance.
5. **Hysteretic fault exclusion and recovery.** Reject an innovation outside the configured
   chi-square gate, declare a source fault after consecutive rejections, quarantine its
   samples, and only clear the fault after a configured recovery streak. Only measurements
   actually applied to the filter are reported as accepted; gate, quarantine, filter, and
   health rejections remain visible with reason codes.
6. **Explicit trust modes with fail-closed latch.** Report `INITIALIZING`, `NOMINAL`,
   `DEGRADED`, and `UNTRUSTED`. `DEGRADED` covers source exclusion/quarantine, absolute
   position staleness, rejected measurements, and protection-level exceedance. Compute
   `protection_level_m = factor × position standard deviation`. A covariance or filter/time
   violation latches `UNTRUSTED` until an explicit `reset()`; the scenario stops instead of
   presenting a dead-reckoned estimate as a trusted solution.
7. **Stdlib-only runtime and deterministic scenario.** Reuse the runtime pattern (clock,
   config fingerprint, versioned JSONL events, heartbeat supervisor, `RuntimeSession`)
   under `NAVINT_CODE_REVISION` and `NAVINT_EVENT_LOG`. The scenario checks supervisor
   health around every scan, tracks fault/recovery events and modes, and ends fail-closed
   on supervisor fault or latched `UNTRUSTED`. Simulation evidence is labelled `sim` with a
   non-hardware note; exit `0` requires a final `NOMINAL` mode.
8. **Deterministic simulated environment only.** `adapters.py` provides a read-only
   `NavigationSensorSource` protocol, a scripted source, and a seeded planar GNSS/odometry
   simulator with noise, timestamp offsets, and finite step-fault/outage windows. Default
   simulation injects a GNSS step fault and demonstrates declaration, quarantine, and
   recovery. The CLI exposes deterministic fault injections that must fail closed.
9. **Evidence boundary and safety scope.** No receiver, antenna, real GNSS interference,
   odometry bench calibration, serial integration, global geodesic conversion, or field
   test is included or claimed. README, docs, and checklist prohibit control integration
   and real GNSS interference testing and require separate safety, legal, and RF review
   before any passive receiver/odometry hardware integration.

## Consequences

- **Positive:** monitor logic is deterministic, property-testable, and hardware-free;
  measurement/source faults fail closed with stable reasons; exclusion/recovery is
  explicit and hysteretic; untrusted covariance latches; the read-only boundary is
  mechanically checked; simulation evidence is reproducible and clearly labelled.
- **Trade-offs:** a linear constant-velocity planar filter and innovation gate are local
  approximations; tuning sigma, process noise, and chi-square/alert limits affects missed
  faults versus false exclusions; repeated odometry updates constrain velocity uncertainty
  and can mask slow position drift during long GNSS outages; source faults are isolated per
  sensor but no multi-hypothesis/fault-tolerant state estimator is implemented.
- **Safety:** GNSS spoofing, multipath, antenna effects, clock synchronization, coordinate
  conversion, odometry calibration, and real receiver behavior remain unvalidated. The
  monitor is a research/education prototype, not a certified navigation integrity or
  flight/vehicle safety system.

## Follow-up

- Add documented coordinate conversion and receiver/odometry timing benchmarks before any
  passive bench work.
- Characterize real measurement sigma/quality and multipath/outage behavior under an
  authorized, non-interfering test plan; never generate real GNSS interference.
- Add recorded-navigation replay evidence only from licensed, documented captures.
- Triage mutation survivors and add calibration fixtures without weakening fail-closed
  gates or adding any actuator, network, or RF-transmit capability.
