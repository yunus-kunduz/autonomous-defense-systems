# P7 — Mission Autonomy, Operator Station, Communications and Failsafe

- **Status:** Planned (not started)
- **Purpose:** Route/site/geofence planner; HITL/HOTL authority; operator HMI; encrypted datalink and link manager; failsafe/RTH/beacon logic; scenario tests.
- **Exit criterion:** Route/geofence/authority/approval/link-loss scenarios pass; HMI two-step approval and hold/RTH/E-stop benchmarks met.

## Scope boundary

This phase preserves the civil/industrial scope fixed in [ADR-0001](../00-program-management/decisions/ADR-0001-product-scope-and-safety-boundary.md) and the visible, recoverable marker payload with a single fail-closed placement gate in [ADR-0002](../00-program-management/decisions/ADR-0002-visible-recoverable-marker-payload.md). No mine, explosive, incendiary, pyrotechnic actuator, hidden or injury-causing debris, weapon, effector, targeting/engagement function, covert placement, destructive anti-tamper, or second release path may be added in this phase.

## Status rule

Simulation and host-reference results are labelled as such. No bench, environmental, EMC, drop, or field evidence is claimed until it is executed and recorded with article serial, facility, procedure, date, operator, and result.
