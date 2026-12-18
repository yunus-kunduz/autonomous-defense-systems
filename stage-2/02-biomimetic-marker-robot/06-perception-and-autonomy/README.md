# P6 — Perception, SLAM and Terrain-Adaptive Autonomy

- **Status:** Planned (not started)
- **Purpose:** VIO/LiDAR/ToF sensor models; GNSS-denied localization and SLAM; leg odometry; obstacle/person detection; terrain-adaptive gait; placement-site verification; simulation scenarios.
- **Exit criterion:** Relative drift ≤ 2 % and loop-closure error ≤ 0.10 m in reference scenarios; obstacle stop/avoid and site-rejection cases pass; limitations recorded.

## Scope boundary

This phase preserves the civil/industrial scope fixed in [ADR-0001](../00-program-management/decisions/ADR-0001-product-scope-and-safety-boundary.md) and the visible, recoverable marker payload with a single fail-closed placement gate in [ADR-0002](../00-program-management/decisions/ADR-0002-visible-recoverable-marker-payload.md). No mine, explosive, incendiary, pyrotechnic actuator, hidden or injury-causing debris, weapon, effector, targeting/engagement function, covert placement, destructive anti-tamper, or second release path may be added in this phase.

## Status rule

Simulation and host-reference results are labelled as such. No bench, environmental, EMC, drop, or field evidence is claimed until it is executed and recorded with article serial, facility, procedure, date, operator, and result.
