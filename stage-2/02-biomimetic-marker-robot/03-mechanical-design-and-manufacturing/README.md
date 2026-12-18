# P3 — Mechanical Design, Kinematics, Materials and Manufacturing (CDR input)

- **Status:** Planned (not started)
- **Purpose:** Hexapod kinematics and gait reference model; static-stability and structural analysis; tolerance stack; BOM; CAD-as-code (OpenSCAD/Python) and generated STL files for 3D-printed parts; print profiles; metal manufacturing drawings/specifications (7075-T6 CNC, carbon tube, fasteners, bearings); marker/dispenser design; DFM/DFA review.
- **Exit criterion:** Kinematics/gait simulation pass; structural margins reported; CAD/STL outputs reproducible and mesh-valid; metal/plastic process tree complete; payload retention/release analysis reported.

## Scope boundary

This phase preserves the civil/industrial scope fixed in [ADR-0001](../00-program-management/decisions/ADR-0001-product-scope-and-safety-boundary.md) and the visible, recoverable marker payload with a single fail-closed placement gate in [ADR-0002](../00-program-management/decisions/ADR-0002-visible-recoverable-marker-payload.md). No mine, explosive, incendiary, pyrotechnic actuator, hidden or injury-causing debris, weapon, effector, targeting/engagement function, covert placement, destructive anti-tamper, or second release path may be added in this phase.

## Status rule

Simulation and host-reference results are labelled as such. No bench, environmental, EMC, drop, or field evidence is claimed until it is executed and recorded with article serial, facility, procedure, date, operator, and result.
