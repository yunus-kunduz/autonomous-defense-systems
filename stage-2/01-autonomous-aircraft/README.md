# Project 01 — Autonomous Hybrid VTOL Aircraft

Industrial baseline for an **unarmed, civil/industrial hybrid fixed-wing/VTOL autonomous aircraft** with flight management, probabilistic sensor fusion, human-machine teaming, failsafe autonomy, and a verification path through SIL, HIL, Iron Bird, and field-test readiness.

> **Safety and scope boundary**
>
> This project is an unarmed civil/industrial product baseline. It does **not** include weapon or effector integration, SMS target data, LAR/fire-envelope computation, autonomous targeting or engagement, combat MUM-T coordination, or firing/activation outputs. See [ADR-0001](00-program-management/decisions/ADR-0001-product-scope-and-safety-boundary.md).
>
> This repository does not claim a certified aircraft, completed hardware, or executed flight tests. Real flight testing requires an authorised operator, regulatory/airspace approvals, a safety case, and an industry partner.

## Current status

| Phase | Scope | Status |
| :--- | :--- | :--- |
| P0 | Skeleton, toolchain verification, configuration control | Complete |
| P1 | CONOPS, system/software/safety requirements, acceptance criteria, traceability | Complete |
| P2 | System/software architecture, AUTOSAR-like component design, ICD, state machines | Complete |
| P3 | Hybrid VTOL flight dynamics, aerodynamics, environment and actuator models | Planned |
| P4 | Sensor models, health monitoring, fault injection | Planned |
| P5 | Probabilistic estimation and sensor fusion | Planned |
| P6 | Guidance, navigation, control, flight management, envelope protection | Planned |
| P7 | Mission autonomy, human-machine teaming, operator interface, civil multi-platform coordination | Planned |
| P8 | Embedded C/C++ software, HAL, AUTOSAR-like realisation, static analysis | Planned |
| P9 | MIL/SIL/HIL verification, Monte Carlo campaigns, Iron Bird procedures | Planned |
| P10 | V&V, safety/security evidence, ICD and flight-test cards, product baseline | Planned |

## Product definition

- **Platform:** hybrid fixed-wing + VTOL uncrewed aircraft with hover, transition, and wing-borne cruise phases.
- **Missions:** civil/industrial BVLOS cargo/logistics, inspection, mapping, environmental monitoring, and search-and-rescue support.
- **Operational concept:** remotely supervised autonomy with explicit HITL/HOTL authority, operator override, geofence/altitude-corridor compliance, detect-and-avoid, and deterministic failsafe behaviour.
- **Payload scope:** civil cameras, LiDAR, and cargo-lock monitoring; payload data quality and lock state are reported, with no weapon or effector release path.

## Repository layout

```text
01-autonomous-aircraft/
├── 00-program-management/          # Roadmap, risks, ADRs, traceability
├── 01-requirements/                # CONOPS, SYS/SWR/SAF requirements, acceptance criteria
├── 02-architecture/                # System/software architecture, AUTOSAR-like design, ICD, state machines
├── 03-flight-dynamics-and-aerodynamics/   # P3: 6-DOF hybrid VTOL, aero, propulsion, environment
├── 04-environment-and-sensors/            # P4: sensor models, health monitoring, fault injection
├── 05-estimation-and-sensor-fusion/       # P5: EKF/UKF/particle filter, consistency, Monte Carlo
├── 06-guidance-navigation-control/        # P6: GNC, flight management, envelope protection, landing
├── 07-mission-autonomy-and-failsafe/      # P7: mission autonomy, HMI, authority, failsafe
├── 08-embedded-software/                  # P8: C/C++, HAL, AUTOSAR-like artefacts
├── 09-verification-and-validation/        # P9: MIL/SIL/HIL, Monte Carlo, Iron Bird procedures
├── 10-safety-and-security/                # P10: FMEA/FTA, threat model, safety/security case
├── 11-configuration-and-toolchain/        # Toolchain checks, configs, scripts, tests
└── 12-results-and-evidence/               # Generated reports, plots, V&V evidence index
```

## Quick checks

From this directory:

```bash
python3 11-configuration-and-toolchain/scripts/check_toolchain.py \
  --output 11-configuration-and-toolchain/toolchain-verification/toolchain_report.md \
  --json-output 11-configuration-and-toolchain/toolchain-verification/toolchain_report.json

python3 -m pytest 11-configuration-and-toolchain/tests -q
```

The toolchain report is a point-in-time capability probe. In the current environment MATLAB/Simulink, Octave, CMake, and NumPy/SciPy/Matplotlib are not installed; this is recorded as a verification limitation and does not block the P0–P2 document baseline. Python reference models will use the available scientific stack once installed, with a standard-library fallback only where practical.

## Key entry points

- [CONOPS](01-requirements/conops/conops.md)
- [System requirements](01-requirements/system-requirements/system_requirements.md)
- [Software requirements](01-requirements/software-requirements/software_requirements.md)
- [Safety requirements](01-requirements/safety-requirements/safety_requirements.md)
- [Traceability matrix](00-program-management/traceability/traceability_matrix.csv)
- [System architecture](02-architecture/system-architecture/system_architecture.md)
- [Software architecture](02-architecture/software-architecture/software_architecture.md)
- [AUTOSAR-like component design](02-architecture/autosar-like-design/autosar_like_design.md)
- [Interface Control Document](02-architecture/interfaces/ICD.md)
- [Flight state machine](02-architecture/state-machines/flight_state_machine.md)
- [Toolchain verification report](11-configuration-and-toolchain/toolchain-verification/toolchain_report.md)
