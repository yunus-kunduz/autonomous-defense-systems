# P8 — Payload Handling and Cyber-Security

- **Status:** Planned (not started)
- **Purpose:** Non-pyrotechnic cassette control; single placement gate; physical interlock model; anti-tamper zeroization/safe-lock reference; secure boot/update reference; key-management plan; SBOM; payload recovery procedure.
- **Exit criterion:** Release gate is fail-closed in every negative case; one marker per release and latch-out verified; inverted-release/retention analysis; tamper/safe-lock tests; boundary scan clean.

## Scope boundary

This phase preserves the civil/industrial scope fixed in [ADR-0001](../00-program-management/decisions/ADR-0001-product-scope-and-safety-boundary.md) and the visible, recoverable marker payload with a single fail-closed placement gate in [ADR-0002](../00-program-management/decisions/ADR-0002-visible-recoverable-marker-payload.md). No mine, explosive, incendiary, pyrotechnic actuator, hidden or injury-causing debris, weapon, effector, targeting/engagement function, covert placement, destructive anti-tamper, or second release path may be added in this phase.

## Status rule

Simulation and host-reference results are labelled as such. No bench, environmental, EMC, drop, or field evidence is claimed until it is executed and recorded with article serial, facility, procedure, date, operator, and result.
