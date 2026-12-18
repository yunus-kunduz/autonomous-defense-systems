# ADR-0002 — Visible, Recoverable Marker Payload and Single Placement Gate

- **Status:** Accepted
- **Date:** 2026-12-18
- **Phase:** P1
- **Owners:** Systems Engineering / Safety / Mechanical
- **Parent:** [ADR-0001](ADR-0001-product-scope-and-safety-boundary.md)

## Context

ADR-0001 defines Project 02 as a civil/industrial biomimetic marker and sensor-node robot. The robot is intended to place visible, recoverable, non-hazardous markers or sensor nodes at surveyed and approved locations. The programme brief named a payload mass fraction of 20–30 % of body mass, positive locking under vibration, zero-recoil release at the placement point, release in any body orientation, and a non-pyrotechnic alternative to energetic actuators.

A payload release is the highest-consequence function of the product. It needs a single, explicit, auditable gate with independent layers so that no software defect, link fault, sensor fault, or misuse can place a marker outside the approved plan.

## Decision

1. **Payload definition.** The payload consists of 6–12 individually identified **visible marker stakes and/or sensor nodes**. Each marker is high-visibility (orange and/or retro-reflective), stands at least 200 mm above ground when placed, has a blunt non-injuring geometry, contains no explosive, incendiary, pyrotechnic, or energetic material, and can be removed by hand with a simple tool. Sensor nodes use an industrial primary lithium cell (Li-SOCl2 or equivalent) and a sealed polymer housing. Total payload mass is 20–30 % of robot mass.
2. **Non-pyrotechnic mechanism.** Release uses a normally-closed, spring-biased mechanical latch held by a low-power electromagnetic actuator, with an optional low-energy shape-memory-alloy (SMA) trigger as a second design option. No pyrotechnic charge, cartridge, squib, explosive bolt, or stored chemical energy is permitted. The stored mechanical energy is bounded so that release cannot launch a marker or produce a hazardous projectile. The cassette is reversible and serviceable; a released cell is reloaded only by a deliberate maintenance procedure.
3. **Single placement gate.** Software implements one release state machine: `SAFE_LOCKED -> ARM_REQUESTED -> ARMED -> APPROVAL_PENDING -> RELEASE_READY -> RELEASED`, with explicit `DENIED` and `FAULT_LOCKED` states. There is no bypass, test-only release command, or second release path. Each release shall satisfy **all** of the following interlocks simultaneously:
   - placement site matches the planned, geofenced site ID within the configured tolerance (≤ 0.15 m);
   - site position/terrain verification passed and clearance zone is free of obstacles and people;
   - the target payload cell is present, identified, and locked;
   - the physical safe/arm interlock is deliberately armed;
   - authenticated human-in-the-loop (HITL) two-step approval has been received and is unexpired (or a pre-authorised site allowlist is active and the operator holds HOTL authority with the ability to inhibit);
   - command/approval authority and datalink are valid;
   - no critical health, battery, seal, tamper, or localization fault is active;
   - geofence/no-go-zone status is valid and the robot is stationary within the placement stance limits.
   Any missing, stale, ambiguous, or unverifiable input is **fail-closed** (`DENIED`).
4. **One marker per release and latch-out.** A placement releases exactly one cell, confirms the release by a cell-presence sensor within a bounded time, updates payload count/mass estimate, and latches that cell out. A mismatch or unconfirmed release enters `FAULT_LOCKED` and requires authorised service reset. Re-arming is required before the next release.
5. **Physical interlock.** A physical key switch or guarded arm switch, independent of the main software, enables the release actuator power rail. In the safe state the actuator rail is unpowered and the latch remains closed. Ground/test configuration has a dedicated test isolation mode that blocks release without an external test fixture.
6. **Recovery.** Markers/sensor nodes are retrievable: the robot can navigate to a logged placement location, the operator can locate the marker by its ID/high-visibility band, and a hand tool releases the marker from the ground. No part of the marker is designed to remain hidden or to injure.
7. **No covert operation.** Markers are not camouflaged or concealed; placement coordinates, timestamps, operator approvals, and payload IDs are logged and exportable.

## Consequences

1. The payload mechanism is fail-safe in the de-energised state and cannot release without deliberate physical arming and authenticated software approval.
2. Mechanical verification (vibration retention, shock, inverted release, zero-recoil) is planned for P3/P9/P12 and is not claimed by simulation alone.
3. The payload cassette, its serial/lot traceability, and service inspection are part of the manufacturing baseline.
4. Any proposal for a different payload, energetic actuator, concealed marking, or mission outside ADR-0001 requires a new ADR and safety/legal review before design work starts.
