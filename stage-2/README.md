# Stage 2 — Industrial Autonomous Systems

Stage 2 holds new, standalone industrial product baselines. Numbering restarts at `01` and does not alter the Stage 1 `01`–`10` projects at the repository root.

## Projects

| Project | Status | Scope |
| :--- | :--- | :--- |
| [01 — Autonomous Hybrid VTOL Aircraft](01-autonomous-aircraft/) | P0–P12 reference baseline complete with external gaps | Unarmed civil/industrial hybrid fixed-wing/VTOL autonomous aircraft, sensor fusion, GNC/FMS, envelope protection, hybrid transition, precision landing, human-machine teaming, host embedded C11 baseline, MIL/SIL/reduced-order Monte Carlo verification, reference FMEA/FTA/safety case, STRIDE threat model, regulatory-readiness checklist, release manifest, P11 assurance hardening (SYS/SWR/SAF traceability audit, deterministic reference SBOM, host Ed25519 update verifier, and P3–P7-to-P8 host component SIL bridge feasibility), and P12 external-validation readiness (13 HIL/Iron Bird/flight campaign dossiers, target toolchain/coverage/SIL plan, security remediation roadmap, regulatory/partner action tracker, 9 readiness gates — planning only, 0 executed); certification, target/hardware, HIL/Iron Bird/flight execution, target secure boot/update/HSM, penetration testing and regulatory approvals remain external actions |

## Engineering rules

- **V-model and traceability:** requirements, architecture, implementation, verification, and evidence are linked by stable IDs.
- **Small increments:** work is split into phases P0–P12; each phase ends with a reviewable artifact set and a status report.
- **Evidence over claims:** simulation results are labelled as simulation; no flight, hardware, certification, or regulatory approval is claimed unless executed and recorded.
- **Safety boundary:** Stage 2 / Project 01 is an **unarmed civil/industrial platform**. Weapon/effector integration, SMS target data, LAR/fire envelopes, autonomous targeting or engagement, combat MUM-T coordination, and firing/activation outputs are out of scope and shall not be added without a new safety and scope decision.
- **Reproducibility:** toolchain availability and limitations are recorded; missing commercial tools (for example native MATLAB/Simulink, certified ARINC 653/DO-178C tooling, or ROS 2 runtime) are reported honestly and not simulated as if they were executed.
