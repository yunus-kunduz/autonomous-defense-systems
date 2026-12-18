# ADR-0001 — Product Scope and Safety Boundary

- **Status:** Accepted
- **Date:** 2026-12-18
- **Phase:** P1 (scope fixed at P0/P1)
- **Owners:** Systems Engineering / Safety
- **Amended by:** [ADR-0002](ADR-0002-visible-recoverable-marker-payload.md)

## Context

Stage 2 / Project 02 is a new industrial product baseline for an autonomous biomimetic ground robot. The original programme idea was an autonomous insect-like robot that carries small metal objects and leaves them in a strip of terrain to form a hidden obstacle barrier along a border. A hidden, injury-causing barrier made of metal pieces is functionally a minefield or booby-trap substitute, whether or not each piece contains an explosive. The programme cannot design, optimise, or produce a system whose purpose is to injure, maim, or covertly deter people through hidden terrain hazards, and cannot produce dedicated payload-release hardware for such a purpose.

At the same time, the underlying engineering capabilities — legged locomotion on rough terrain, GNSS-denied mapping, reusable placement mechanisms, secure telemetry, and industrial manufacturing discipline — have legitimate civil and industrial uses.

## Decision

Project 02 is defined as an **unarmed, civil/industrial biomimetic marker and sensor-node robot**: a single industrial product (a 20–30 cm, 1–2 kg class hexapod) that places **visible, recoverable, non-hazardous marker stakes and/or sensor nodes** at surveyed, geofenced, operator-approved locations for boundary/perimeter marking, critical-infrastructure and industrial-site monitoring, mapping, environmental monitoring, and disaster-response support.

In scope:

- Six-legged (hexapod) biomimetic locomotion on uneven, rubble-strewn, and narrow terrain.
- A reusable, non-pyrotechnic payload cassette that carries and places 6–12 visible marker stakes or sensor nodes, one at a time, with positive locking and release confirmation.
- GNSS-denied navigation and mapping using visual-inertial odometry (VIO), 3D LiDAR or ToF SLAM, and obstacle avoidance.
- Terrain-adaptive gait, placement-site verification, geofence/no-go zones, and deterministic failsafe return or safe stop.
- Half-duplex encrypted command/telemetry link, per-device keys, replay protection, tamper detection, key zeroization, and safe-lock (no destructive or energetic response).
- Human-on-the-loop supervision with per-placement human-in-the-loop approval, hold, return-to-home, and emergency stop; a pre-authorised site allowlist may be used for batch missions only when every placement still passes all interlocks.
- Industrial design and manufacturing baseline: 7075-T6 aluminium and carbon-fibre composite structure, engineering-polymer and 3D-printed parts, DFM/DFA rules, process tree, lot/serial traceability, and test/qualification planning.
- A V-model phase structure P0–P12 aligned with SRR/PDR/CDR/TRR and TRL progression, ending in external-validation readiness only. External laboratory, field, environmental, EMC, spectrum, and regulatory evidence remains external until executed with a partner.

Out of scope and **not to be implemented, simulated, or planned in this project**:

- Any mine, explosive, incendiary, pyrotechnic, or energetic component, including pyrotechnic release actuators.
- Any metal piece, caltrop, spike, hidden obstacle, or debris intended to injure, puncture, maim, or covertly deter people or vehicles.
- Concealment, camouflage, covert placement, stealth, or emission-evasion features; markers shall be high-visibility and logged.
- Weapon, effector, targeting, engagement, fire-control, or combat mission interfaces.
- Autonomous placement without site verification, geofence validity, physical interlock, and authenticated human approval.
- A second, hidden, or alternate release path; one and only one placement gate is permitted (ADR-0002).
- Self-destruct, energetic anti-tamper, or destructive zeroization; anti-tamper may erase keys and safe-lock actuators only.
- Claims of certification, airworthiness, military qualification, MIL-STD compliance, or production readiness without executed external evidence.

## Consequences

1. Every document, architecture, interface, and code artefact shall carry and preserve the boundary. Forbidden identifier tokens ("mine", "pyrotechnic", "weapon", "effector", "targeting", "engagement", "camo", "stealth", and similar) are rejected in code/interface identifiers by the P0/P1 boundary validator; later phases extend the same audit to package source and interfaces.
2. The payload is restricted to visible, recoverable, non-hazardous markers and sensor nodes. A second ADR, safety review, legal/end-use review, and explicit approval are required before any payload or mission change.
3. The project uses only non-pyrotechnic, low-energy, reversible release mechanics (electromagnetic latch plus spring and/or low-energy shape-memory-alloy actuator). ADR-0002 defines the single placement gate.
4. The dual-use risk is recorded in the risk register (RISK-005, RISK-023). The design deliberately limits misuse by making the payload visible, recoverable, and non-injurious, and by keeping placement geofenced, logged, and human-approved.
5. Verification evidence is labelled by level (analysis, inspection, simulation, test, demonstration). Simulation and host-reference results are never described as bench, field, environmental, or certification evidence. No hardware prototype, environmental test, EMC test, or field trial has been executed by this baseline.
