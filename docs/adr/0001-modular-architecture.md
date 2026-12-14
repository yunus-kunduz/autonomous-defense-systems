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
- Some legacy script structure remains around the core until adapters are extracted.
- The package boundary must be maintained deliberately; adding a hardware import to core is
  a review-blocking violation.

## Follow-up

- Extract MAVLink, camera, ToF, and servo adapters when replay/hardware-in-the-loop support
  is added.
- Add coverage reporting and mutation tests for safety gates.
- Keep entry points thin; they should configure, acquire, call core, and actuate.
