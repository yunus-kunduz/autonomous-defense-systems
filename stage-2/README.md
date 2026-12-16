# Stage 2 — Industrial Autonomous Systems

Stage 2 holds new, standalone industrial product baselines. Numbering restarts at `01` and does not alter the Stage 1 `01`–`10` projects at the repository root.

## Projects

| Project | Status | Scope |
| :--- | :--- | :--- |
| [01 — Autonomous Hybrid VTOL Aircraft](01-autonomous-aircraft/) | P0–P2 baseline | Unarmed civil/industrial hybrid fixed-wing/VTOL autonomous aircraft, flight management, sensor fusion, human-machine teaming, SIL/HIL/Iron Bird readiness |

## Engineering rules

- **V-model and traceability:** requirements, architecture, implementation, verification, and evidence are linked by stable IDs.
- **Small increments:** work is split into phases P0–P10; each phase ends with a reviewable artifact set and a status report.
- **Evidence over claims:** simulation results are labelled as simulation; no flight, hardware, certification, or regulatory approval is claimed unless executed and recorded.
- **Safety boundary:** Stage 2 / Project 01 is an **unarmed civil/industrial platform**. Weapon/effector integration, SMS target data, LAR/fire envelopes, autonomous targeting or engagement, combat MUM-T coordination, and firing/activation outputs are out of scope and shall not be added without a new safety and scope decision.
- **Reproducibility:** toolchain availability and limitations are recorded; missing commercial tools (for example MATLAB/Simulink or AUTOSAR tooling) are reported honestly and not simulated as if they were executed.
