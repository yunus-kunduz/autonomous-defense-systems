# ADR 0003 — Passive RF Perimeter Safety Architecture

- **Status:** Accepted
- **Date:** 2026-12-15
- **Project:** 04 — Passive RF Perimeter Fusion Network (`rf-perimeter`)

## Context

Project 04 adds a bearing-only perimeter-awareness research prototype. It receives angular
measurements from configured passive sensor nodes, estimates emitter positions by robust
triangulation, tracks multiple emitters across scans, and raises uncertainty-aware perimeter
alerts. It is explicitly non-kinetic and non-transmitting: there is no RF front end, no
transmitter, no jammer, no interception path, and no effector interface in the repository.

The project must be testable on a laptop without RF hardware while keeping clear boundaries
between pure decision logic, a simulated bearing source, and a receive-only UDP I/O seam. It
must also be honest about limits: a bearing-only sensor network can produce cross-target
ghost intersections, fake-socket tests are not RF bench evidence, and physical RF/antenna/
clock/network behavior is not validated.

## Decision

1. **Independent package and pure core.** Ship `04-passive-rf-perimeter/` as a separate
   pure-Python package (`rf_perimeter`, version synchronized with the monorepo). Core
   modules (`geometry`, `measurement`, `triangulation`, `tracker`, `perimeter`) are frozen
   dataclasses/functions with no socket, serial, hardware, ML, RF, or actuator imports.
2. **Local frame and bearing convention.** Use local tangent-plane `Point2D(north_m,
   east_m)` metres with compass bearings clockwise from north, wrapped half-open to
   `[-pi, pi)`. All non-finite inputs are rejected.
3. **Fail-closed measurement front end.** The measurement gate rejects invalid clocks,
   unknown sensors, future timestamps, stale samples, excessive sigma, and low quality in a
   deterministic order with stable reason codes. Sensor health tracks configured nodes as
   online, stale, or unknown. Sensor positions come only from local configuration.
4. **Robust bearing-only fusion.** Require at least two distinct configured sensors and a
   valid baseline. Initialize with closed-form ray intersection, use pair-hypothesis Huber
   robust loss selection for three or more bearings, refine with damped Gauss-Newton on
   angular residuals, drop high-residual outliers, compute covariance/semi-axes, and fail
   closed on poor geometry, excessive uncertainty, or inconsistent residuals via
   `FusionError` reason codes.
5. **Deterministic multi-target tracking with ghost suppression.** Associate at most one
   bearing per sensor per track using angular and position gates and bounded alpha-beta
   filtering. Make lifecycle explicit (`TENTATIVE → CONFIRMED → COASTING → LOST`) with
   confirmation hits, miss budgets, reacquisition, and reset. Score new pair candidates by
   additional unused-sensor support so a three-sensor real intersection is preferred over a
   two-bearing cross-target ghost. Document the two-sensor persistent-emitter ambiguity.
6. **Uncertainty-aware perimeter assessment.** Return `UNKNOWN` for tentative, unconfirmed,
   coasting, or over-uncertain tracks. Alert/warning decisions expand estimated distance by
   an uncertainty margin; clear-side hysteresis prevents boundary chatter; escalation is
   immediate. The output is events only, never a command or effector action.
7. **Stdlib-only runtime and passive scenario.** Reuse the monorepo runtime pattern (clock,
   config fingerprint, versioned JSONL events, heartbeat supervisor, `RuntimeSession`) under
   `RFPERIM_CODE_REVISION` and `RFPERIM_EVENT_LOG`. The scenario gates measurements, updates
   health/tracker/zone state, emits scan/track/perimeter events, and on supervisor
   stale/fault ends as `DEGRADED` and suppresses new alerts. Simulation evidence is labelled
   `sim` and carries an explicit non-RF-hardware note.
8. **Receive-only I/O seam.** Isolate the standard-library `socket` import inside
   `network_io.py::UdpSensorGateway.open()`. The gateway only calls `recvfrom`, enforces a
   bounded receive buffer and per-scan datagram budget, strictly validates UTF-8 JSON and
   rejects unknown keys/non-finite or wrong-type values, records decode errors, and raises
   `HardwareIOError` on bind/receive/close failures. Entry points close the socket and event
   sink in `finally`. Architecture tests reject transmit calls and premature socket imports.
9. **Evidence boundary and legal scope.** No RF front end, antenna calibration, sensor-node
   firmware, clock synchronization, datagram authentication/replay protection, or physical
   deployment is included. README/docs/checklist require legal/spectrum and security review
   before connecting real receivers or networks and forbid transmit-capable or effector
   hardware.

## Consequences

- **Positive:** core alert/fusion logic is deterministic, property-testable, and hardware-
  free; receive-only scope is mechanically checked; simulation is reproducible; malformed
  input and network/supervisor failures fail closed; ghost tracks are suppressed when three
  sensors observe the scene; evidence labels prevent simulation/fake-socket output from
  being presented as RF field validation.
- **Trade-offs:** bearing-only geometry still has irreducible ambiguity with only two
  sensors observing multiple persistent emitters; covariance is a local linearized
  approximation; robust pair selection is more expensive than a single least-squares solve;
  the UDP schema has no authentication/replay protection; timestamps rely on host receive
  time unless trusted nodes supply synchronized time; the tracker uses a bounded alpha-beta
  filter rather than a full multi-hypothesis probabilistic tracker.
- **Safety:** passive-only scope reduces RF/effector risk, but false alerts or missed
  detections remain possible under noise, geometry, clock skew, spoofing, or unvalidated RF
  hardware. This is a research/education prototype, not a certified surveillance or C-UAS
  system.

## Follow-up

- Build/validate passive RF sensor nodes, antenna/bearing calibration, per-node uncertainty
  characterization, and clock synchronization.
- Add network threat modeling and authenticated/replay-resistant datagram transport before
  any non-isolated deployment.
- Record authorized receive-only bench and isolated-network evidence; keep simulation,
  fake-socket, bench, and field claims separate.
- Triage mutation survivors and add field/bench calibration fixtures without weakening any
  gate or adding transmit/effector capability.
