# P10 — Safety, Security, Compliance and Release Baseline

- **Status:** Planned (not started)
- **Purpose:** FMEA/FTA; STRIDE threat model; safety case; compliance roadmap (MIL-STD-810H methods, MIL-STD-461-style EMC, IEC 60529 IP67, battery UN 38.3/IEC 62133, radio/EMC, machinery safety, privacy); release checklist and manifest.
- **Exit criterion:** Reference safety/security case complete with residual risks and external gaps explicit; no certification or compliance claim without external test.

## Scope boundary

This phase preserves the civil/industrial scope fixed in [ADR-0001](../00-program-management/decisions/ADR-0001-product-scope-and-safety-boundary.md) and the visible, recoverable marker payload with a single fail-closed placement gate in [ADR-0002](../00-program-management/decisions/ADR-0002-visible-recoverable-marker-payload.md). No mine, explosive, incendiary, pyrotechnic actuator, hidden or injury-causing debris, weapon, effector, targeting/engagement function, covert placement, destructive anti-tamper, or second release path may be added in this phase.

## Status rule

Simulation and host-reference results are labelled as such. No bench, environmental, EMC, drop, or field evidence is claimed until it is executed and recorded with article serial, facility, procedure, date, operator, and result.
