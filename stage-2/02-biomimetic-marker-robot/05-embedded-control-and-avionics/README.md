# P5 — Embedded Platform, Real-Time Firmware and Electronics (CDR)

- **Status:** Planned (not started)
- **Purpose:** C11 real-time firmware baseline (deterministic scheduler, gait/IK, motor control, BMS interface, payload interlock, watchdog, HAL, logging); dual-processor partition and IPC; PCB/electronics design intent; host tests, static analysis, and coverage.
- **Exit criterion:** Strict C11 build clean; host tests pass; coverage and static analysis reported; safety/control partition verified; CDR gate passed.

## Scope boundary

This phase preserves the civil/industrial scope fixed in [ADR-0001](../00-program-management/decisions/ADR-0001-product-scope-and-safety-boundary.md) and the visible, recoverable marker payload with a single fail-closed placement gate in [ADR-0002](../00-program-management/decisions/ADR-0002-visible-recoverable-marker-payload.md). No mine, explosive, incendiary, pyrotechnic actuator, hidden or injury-causing debris, weapon, effector, targeting/engagement function, covert placement, destructive anti-tamper, or second release path may be added in this phase.

## Status rule

Simulation and host-reference results are labelled as such. No bench, environmental, EMC, drop, or field evidence is claimed until it is executed and recorded with article serial, facility, procedure, date, operator, and result.
