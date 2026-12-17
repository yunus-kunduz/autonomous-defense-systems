# ADR-0001 — Product Scope and Safety Boundary

- **Status:** Accepted; amended by [ADR-0002](ADR-0002-civil-relief-cargo-release.md)
- **Date:** 2026-12-16
- **Phase:** P1
- **Owners:** Systems Engineering / Safety

> **Amendment (2026-12-17):** ADR-0002 adds a **civil relief cargo-release** function with mandatory HITL approval and friendly drop-zone verification. The weapon/effector/SMS/LAR/targeting/combat-MUM-T exclusions in this ADR remain fully in force.

## Context

Stage 2 / Project 01 is an industrial autonomous-aircraft baseline. The product concept is a hybrid fixed-wing/VTOL uncrewed aircraft with mission management, probabilistic sensor fusion, human-machine teaming, civil autonomy, and a verification path through SIL, HIL, Iron Bird, and field-test readiness.

A broader requirement set can include weapon/effector integration, mission management of weapon data, firing envelopes, combat targeting, and combat MUM-T. Those capabilities create a weaponised system whose design, code, and interfaces are outside this project baseline and outside the safety case for an unarmed civil/industrial aircraft.

## Decision

Project 01 is defined as an **unarmed, civil/industrial hybrid VTOL autonomous aircraft**.

In scope:

- Hybrid VTOL flight dynamics, guidance, navigation, control, and envelope protection.
- Probabilistic sensor fusion and operator situational awareness.
- Flight and mission management for civil cargo/logistics, inspection, mapping, environmental monitoring, and search-and-rescue support.
- Human-machine teaming, HITL/HOTL authority, workload reduction, and operator override.
- Aircraft health monitoring and fault/damage detection (civil health management, not combat damage assessment).
- Civil unarmed multi-platform task sharing under human supervision.
- Civil relief payload delivery: HITL-approved cargo release over a verified friendly drop zone (ADR-0002).
- Detection, geofence/altitude-corridor compliance, precision landing, go-around/divert, and failsafe behaviour.
- SIL/HIL/Iron Bird readiness artefacts, ICDs, and flight-test cards.

Out of scope and **not to be implemented in this project**:

- Weapon or effector integration, interfaces, adapters, or emulation.
- SMS target data, inventory management, LAR/fire-envelope or weapon-release computation.
- Autonomous targeting, engagement, firing, or activation outputs.
- Combat MUM-T coordination and combat mission management.
- Combat damage assessment; replace with aircraft health/fault/damage monitoring.
- Any release/activation path for weapons or effectors.

## Consequences

1. The architecture and ICD contain no weapon/effector/SMS interface; this is a review gate for every phase.
2. Payload scope includes civil sensors, cargo-lock monitoring, and HITL-approved civil relief cargo release with friendly drop-zone verification. The system shall not implement a weapon or effector release/activation path.
3. Any request to add an excluded capability requires a new ADR, safety review, legal/regulatory review, and explicit approval before design work starts.
4. Verification evidence will be labelled by level (analysis, simulation, bench, HIL, Iron Bird, or flight test). No certification, hardware completion, or flight-test execution is claimed by this baseline.
