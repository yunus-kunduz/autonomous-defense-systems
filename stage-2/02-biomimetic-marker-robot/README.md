# Project 02 — Autonomous Biomimetic Marker Robot

Stage 2 / Project 02 is a single industrial product baseline for an **unarmed, civil/industrial biomimetic hexapod robot** that carries and places **visible, recoverable, non-hazardous marker stakes and/or sensor nodes** at surveyed, geofenced, operator-approved sites.

The product targets boundary/perimeter marking, critical-infrastructure and industrial-site monitoring, mapping, environmental monitoring, and disaster-response support. It is **not** a mine, mine-laying system, booby trap, or weapon system, and it carries **no explosive, incendiary, pyrotechnic, or hidden injury-causing metal debris**.

- **Platform class:** six legs, 18 actuated joints, 20–30 cm class, 1.0–2.0 kg including payload (payload 20–30 % of total mass).
- **Payload:** 6–12 individually identified visible markers or sensor nodes, released one at a time through a single fail-closed placement gate (non-pyrotechnic, normally-closed spring-biased latch).
- **Avionics:** STM32H7-class real-time MCU with an independent watchdog for motion, safety, and payload interlocks; Jetson Orin Nano / i.MX8-class application SoC for perception, SLAM, and planning with no direct actuator or payload authority.
- **Navigation:** GNSS/RTK when valid, VIO + 3D LiDAR/ToF SLAM when GNSS-denied, leg odometry, terrain-adaptive gait, obstacle/person detection.
- **Energy:** rechargeable Li-ion/Li-Po pack with BMS; 45–90 min active mission and ≥ 72 h low-power standby.
- **Security:** authenticated encrypted link, per-device keys, replay protection, tamper detection with key zeroization and actuator safe-lock (no destructive response).
- **Manufacturing:** 7075-T6 aluminium and carbon-fibre composite structure, engineering-polymer and 3D-printed parts, documented DFM/DFA and process tree, lot/serial traceability.

## Safety and scope boundary

[ADR-0001](00-program-management/decisions/ADR-0001-product-scope-and-safety-boundary.md) fixes the product scope and [ADR-0002](00-program-management/decisions/ADR-0002-visible-recoverable-marker-payload.md) fixes the payload and single placement gate.

**In scope:** visible, recoverable, non-hazardous marker stakes and sensor nodes; civil/industrial marking, mapping, monitoring, and disaster-response support; human-on-the-loop supervision with human-in-the-loop placement approval.

**Out of scope and not implemented, simulated, or planned:** mines, explosives, incendiaries, pyrotechnic actuators, hidden or injury-causing metal pieces/debris, camouflage/stealth/covert placement, weapons, effectors, targeting/engagement functions, autonomous placement without approval, destructive anti-tamper, and any second or hidden release path.

Every phase gate runs a boundary audit. The baseline validator rejects forbidden identifier tokens and requires the exclusion statements to remain present.

## Status

| Phase | Scope | Status |
| :--- | :--- | :--- |
| P0 | Programme setup, toolchain probe, CI, roadmap, risk register, ADR-0001 | **Complete** (2026-12-18) |
| P1 | CONOPS, SRS/SWR/SAF, acceptance criteria, V-model gates, ADR-0002, manufacturing strategy, traceability, validators | **Complete** (2026-12-18) |
| P2 | System/mechanical/electrical/software architecture, ICD, state machines, EMC matrix, DFM/DFA plan (PDR) | Planned |
| P3 | Hexapod kinematics/gait, structural analysis, BOM, CAD-as-code + STL/G-code for 3D-printed parts, metal drawings (CDR input) | Planned |
| P4 | Power/energy/BMS/thermal design | Planned |
| P5 | C11 real-time firmware, dual-processor partition, electronics design intent (CDR) | Planned |
| P6 | VIO/LiDAR/ToF SLAM, terrain-adaptive gait, placement-site verification | Planned |
| P7 | Mission autonomy, operator station, encrypted comms, failsafe/RTH | Planned |
| P8 | Payload cassette, single placement gate, anti-tamper/secure boot reference | Planned |
| P9 | MIL/SIL/digital-twin, Monte Carlo, HIL/environmental/EMC/field test cards (TRR) | Planned |
| P10 | FMEA/FTA, STRIDE, safety/security case, compliance roadmap, release baseline | Planned |
| P11 | Assurance hardening, SBOM, secure-update verifier, SIL bridge | Planned |
| P12 | External-validation readiness package (planning only; execution blocked) | Planned |

**P1 baseline numbers:** 36 system requirements in 8 categories, 33 software requirements, 23 safety requirements, 79 SYS→SWR and 55 SYS→SAF links, 24 risks. Every SYS requirement is linked to at least one SWR and one SAF.

## Repository layout

```text
02-biomimetic-marker-robot/
├── 00-program-management/          # roadmap, risk register, ADRs, traceability, manufacturing strategy
├── 01-requirements/                # CONOPS, SYS/SWR/SAF, acceptance criteria, V-model gates
├── 02-architecture/                # P2: architecture, ICD, state machines
├── 03-mechanical-design-and-manufacturing/  # P3: kinematics, CAD-as-code, STL, metal specs, BOM
├── 04-power-and-energy/            # P4
├── 05-embedded-control-and-avionics/  # P5
├── 06-perception-and-autonomy/     # P6
├── 07-mission-comms-and-hmi/       # P7
├── 08-payload-and-cyber-security/  # P8
├── 09-verification-and-validation/ # P9
├── 10-safety-security-and-compliance/  # P10
├── 11-configuration-and-toolchain/ # toolchain probe, validators, tests
├── 12-results-and-evidence/        # generated evidence (per phase)
├── 13-assurance-hardening/         # P11
└── 14-external-validation-readiness/  # P12
```

## Quick checks

```bash
cd stage-2/02-biomimetic-marker-robot

# Toolchain probe (writes Markdown + JSON reports)
make check-toolchain

# Traceability and baseline/boundary validators
make validate

# Test suite (toolchain, traceability, baseline/boundary)
make test

# Everything above
make check
```

The validators are dependency-free Python 3.10–3.12 standard-library tools. `make check` does not require numpy/scipy/matplotlib, CAD tools, or embedded toolchains.

## Toolchain and evidence honesty

The P0 probe records what is actually installed. At the P0/P1 baseline, Python 3.12.3, Git, GCC/G++ 13.3.0, GNU Make 4.3, gcov, Octave, pytest, hypothesis, mypy, and ruff are available. CAD (OpenSCAD/FreeCAD), slicers (PrusaSlicer/OrcaSlicer), KiCad, ROS 2, Gazebo/Webots, MATLAB/Simulink, ARM cross-compiler, OpenOCD, and QEMU ARM are **not** installed and are recorded as missing. The scientific Python stack (numpy/scipy/matplotlib) is not installed in the system interpreter.

Consequences recorded in the evidence:

- P0/P1 requirements, traceability, boundary checks, and tests are fully executable in this environment.
- P3 CAD/STL generation, P5 target firmware, P6/P9 robotics simulation, P4/P6 numerical analysis, and P9/P12 external campaigns require additional tools and/or external facilities. They are planned, not executed.
- No physical prototype, HIL bench, environmental chamber, EMC chamber, drop rig, or field trial exists in this baseline. No certification, MIL-STD compliance, or production readiness is claimed.

## Documentation index

- [CONOPS](01-requirements/conops/conops.md)
- [System requirements](01-requirements/system-requirements/system_requirements.md)
- [Software requirements](01-requirements/software-requirements/software_requirements.md)
- [Safety requirements](01-requirements/safety-requirements/safety_requirements.md)
- [Acceptance criteria](01-requirements/acceptance-criteria/acceptance_criteria.md)
- [V-model gates and TRL mapping](01-requirements/v-model/v_model_gates.md)
- [Roadmap P0–P12](00-program-management/roadmap/roadmap.md)
- [Risk register](00-program-management/risk-register/risk_register.md)
- [Traceability matrix](00-program-management/traceability/traceability_matrix.csv)
- [Industrial manufacturing and 3D-printing strategy](00-program-management/manufacturing/industrial_manufacturing_strategy.md)
- [ADR-0001 scope and safety boundary](00-program-management/decisions/ADR-0001-product-scope-and-safety-boundary.md)
- [ADR-0002 visible recoverable marker payload](00-program-management/decisions/ADR-0002-visible-recoverable-marker-payload.md)
