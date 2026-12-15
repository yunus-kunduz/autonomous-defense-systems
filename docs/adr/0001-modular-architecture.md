# ADR 0001 — Modular Core with Hardware Adapters

- **Status:** Accepted
- **Date:** 2026-12-14
- **Decision owners:** Repository maintainer

## Context

Both prototypes began as single-file scripts that mixed camera I/O, MAVLink/GPIO access,
visualization, and safety decisions. That structure makes the most important logic hard to
test without hardware and encourages duplicated thresholds.

## Decision

Create a pure-Python `core` package in each project and keep hardware-specific code in the
entry points or adapters:

- `ibvs_uav.core`: body-frame geometry, IBVS guidance, mission state, payload policy.
- `helmet_cuas.core`: looming tracker, distance/closing-speed tracker, trigger evaluator,
  launcher state.

Core modules must not import OpenCV, NumPy, pymavlink, Ultralytics, Adafruit, or RPi.GPIO.
Entry points may import those dependencies and call core functions.

## Consequences

### Positive

- Safety logic runs in CI on any machine.
- Thresholds and state transitions have one obvious home.
- Replay/SITL can reuse the same decision code.
- Hardware imports cannot silently alter decision behavior during tests.

### Negative / trade-offs

- Entry-point scripts need a small amount of glue code.
- Hardware adapters still require bench validation; fake-object tests only prove command
  framing and safe transitions.
- The package boundary must be maintained deliberately; adding a hardware import to core is
  a review-blocking violation.

## Follow-up

- Real MAVLink, camera, ToF, and servo adapters and live supervisor/event-log wiring are in
  place; revalidate them in deterministic SITL and on the bench.
- Project 01 has checked-in SITL launch helpers, a run manifest, and a strict event-metrics
  reducer. A full Gazebo/ArduPilot run still needs to be recorded and reviewed.
- Safety-critical branch tests and mutation targets are in place for both packages. Use
  `make mutation` as a manual review aid, not as a release gate yet.
- Keep entry points thin; they should configure, acquire, call core, and actuate.
- Project 03 extends this decision with its own package and safety architecture in
  [ADR 0002](0002-ugv-safety-architecture.md).
