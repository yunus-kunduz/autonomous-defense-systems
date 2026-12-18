# Architecture Traceability (P2)

- **Baseline:** P2 (2026-12-18)
- **Machine-readable companion:** [`component_traceability.csv`](component_traceability.csv) (36 components)
- **Parent matrix:** [P1 traceability matrix](../../00-program-management/traceability/traceability_matrix.csv) (authoritative SYS→SWR/SAF links)

## 1. Method

Each architecture component is allocated to one or more P1 system requirements (`parent_sys`) and, where applicable, to software and safety requirements (`allocated_swr`, `allocated_saf`). The P2 architecture validator checks that:

- every component ID is unique and every token in `parent_sys`, `allocated_swr`, and `allocated_saf` is a defined P1 requirement ID (or `—`);
- all 36 SYS requirements are allocated to at least one component;
- all 33 SWR requirements are allocated to at least one component;
- all 23 SAF requirements are allocated to at least one component;
- component-level allocations do not contradict the authoritative P1 parent links.

## 2. Allocation summary

- Components: 36
- Hardware components: 14
- Software components: 22
- SYS coverage: 36/36; SWR coverage: 33/33; SAF coverage: 23/23 (validated automatically)

## 3. Component allocation table

| Component | Name | Level | Domain | Parent SYS | Allocated SWR | Allocated SAF |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `HW-CHASSIS` | 7075-T6 chassis, covers, seals, fasteners | hardware | mechanical | SYS-MEC-002; SYS-MEC-004; SYS-ENV-001; SYS-ENV-002 | — | SAF-019 |
| `HW-LEG` | Six leg modules (coxa/femur/tibia links, bearings, feet) | hardware | mechanical | SYS-MEC-001; SYS-MEC-003; SYS-MEC-004; SYS-AUT-002 | — | SAF-019; SAF-021 |
| `HW-ACTUATORS` | 18 joint actuators, gearboxes, encoders, leg controllers | hardware | electromechanical | SYS-MEC-001; SYS-MEC-003; SYS-AUT-002; SYS-OPS-001 | — | SAF-009; SAF-021 |
| `HW-PAYLOAD` | Non-pyrotechnic payload cassette, latch array, presence/lock sensors, arm switch | hardware | payload | SYS-MEC-005; SYS-MEC-006; SYS-PAY-001; SYS-PAY-002; SYS-PAY-003; SYS-PAY-004; SYS-COM-003 | — | SAF-001; SAF-003; SAF-004; SAF-005; SAF-015; SAF-019 |
| `HW-MARKER` | Visible recoverable marker stake / sensor node | hardware | payload | SYS-MEC-006; SYS-PAY-004; SYS-COM-004 | — | SAF-001; SAF-005; SAF-020 |
| `HW-BATT` | 6S Li-ion pack with BMS, fuse, thermal pad, sealed connector | hardware | power | SYS-PWR-001; SYS-PWR-002; SYS-PWR-003; SYS-PWR-004 | — | SAF-012; SAF-018 |
| `HW-POWER` | Power distribution board, safety relay/contactors, latch rail AND gate, regulators | hardware | electrical | SYS-PWR-004; SYS-AVN-002; SYS-AVN-003; SYS-PAY-002 | — | SAF-003; SAF-022 |
| `HW-ESTOP` | E-stop button, dual-channel safety loop, independent watchdog, contactor driver | hardware | safety-electrical | SYS-OPS-001; SYS-AVN-001 | — | SAF-007; SAF-009 |
| `HW-MCU` | STM32H7-class real-time MCU board with secure element, CAN-FD/SPI/I2C/UART | hardware | avionics | SYS-AVN-001; SYS-AVN-003; SYS-OPS-001; SYS-OPS-003 | — | SAF-007; SAF-008; SAF-022 |
| `HW-SOC` | Application SoC/NPU module (Jetson Orin Nano or i.MX8 class) + carrier + heat spreader | hardware | avionics | SYS-AVN-001; SYS-AUT-001; SYS-AUT-003; SYS-AUT-005 | — | SAF-008 |
| `HW-RADIO` | License-compliant sub-GHz or 2.4 GHz hopping radio module + antenna | hardware | comms | SYS-COM-001; SYS-COM-002; SYS-COM-004 | — | SAF-014; SAF-020 |
| `HW-SENSORS` | IMU, joint encoders, foot force, camera, LiDAR/ToF, GNSS/RTK, independent proximity ring, env sensors | hardware | sensors | SYS-AUT-001; SYS-AUT-002; SYS-AUT-003; SYS-AUT-004; SYS-ENV-001; SYS-ENV-003; SYS-COM-003 | — | SAF-010; SAF-018; SAF-023 |
| `HW-TAMPER` | Enclosure intrusion switches + tamper accelerometer + backup cell | hardware | security | SYS-COM-003 | — | SAF-015 |
| `HW-OPSTATION` | Operator station (rugged tablet/PC), encrypted link adapter, charger, service/test fixture | hardware | ground-segment | SYS-OPS-002; SYS-COM-002; SYS-OPS-004 | — | SAF-016 |
| `CMP-SAFE` | Safety supervisor, deterministic scheduler, watchdog manager | software | real-time-firmware | SYS-AVN-001; SYS-OPS-001; SYS-PWR-004 | SWR-ARC-002; SWR-PWR-003 | SAF-007; SAF-009 |
| `CMP-MOTOR` | Motor control and joint protection | software | real-time-firmware | SYS-AVN-001; SYS-MEC-002; SYS-MEC-003; SYS-OPS-001; SYS-AUT-002; SYS-AUT-003 | SWR-CTL-002; SWR-CTL-004 | SAF-010; SAF-021 |
| `CMP-GAIT` | Gait and inverse kinematics | software | real-time-firmware | SYS-MEC-001; SYS-MEC-002; SYS-MEC-003; SYS-AUT-002 | SWR-CTL-001; SWR-CTL-003 | SAF-021 |
| `CMP-EST` | Localization and state estimator (VIO/LiDAR/ToF/leg odometry/GNSS fusion) | software | perception-autonomy | SYS-AUT-001; SYS-AUT-004; SYS-AUT-006 | SWR-EST-001; SWR-EST-002 | SAF-023 |
| `CMP-PER` | Obstacle and person perception | software | perception-autonomy | SYS-AUT-003; SYS-ENV-003 | SWR-EST-003 | SAF-010 |
| `CMP-PLAN` | Mission planner and energy/route feasibility | software | autonomy | SYS-AUT-005; SYS-AUT-006 | SWR-AUT-001 | SAF-006; SAF-011 |
| `CMP-SITE` | Placement-site verifier | software | autonomy | SYS-AUT-004; SYS-PAY-002 | SWR-AUT-002 | SAF-002; SAF-023 |
| `CMP-NAV` | Navigation executive | software | autonomy | SYS-AUT-001; SYS-AUT-005; SYS-AUT-006 | SWR-AUT-003 | SAF-006; SAF-011; SAF-023 |
| `CMP-MODE` | Mode, authority and approval manager | software | autonomy | SYS-AUT-005; SYS-AUT-006; SYS-OPS-002; SYS-PAY-002 | SWR-AUT-004 | SAF-006; SAF-016 |
| `CMP-PAY` | Payload manager and single placement gate | software | payload-safety | SYS-MEC-005; SYS-MEC-006; SYS-PAY-001; SYS-PAY-002; SYS-PAY-003; SYS-PAY-004; SYS-OPS-006; SYS-OPS-003; SYS-COM-003 | SWR-PAY-001; SWR-PAY-002; SWR-PAY-003; SWR-PAY-004 | SAF-001; SAF-002; SAF-003; SAF-004; SAF-008; SAF-013; SAF-015; SAF-016 |
| `CMP-LINK` | Datalink security and link manager | software | comms | SYS-COM-001; SYS-COM-002; SYS-COM-004 | SWR-COM-001; SWR-COM-002 | SAF-006; SAF-014; SAF-020 |
| `CMP-SEC` | Anti-tamper and key manager | software | security | SYS-COM-001; SYS-COM-003 | SWR-COM-001; SWR-COM-003 | SAF-014; SAF-015 |
| `CMP-PWR` | Battery, energy and power manager | software | real-time-firmware | SYS-PWR-001; SYS-PWR-002; SYS-PWR-003; SYS-PWR-004 | SWR-PWR-001; SWR-PWR-002; SWR-PWR-003 | SAF-006; SAF-012 |
| `CMP-ENV` | Environmental and structure-health manager | software | real-time-firmware | SYS-ENV-001; SYS-ENV-002; SYS-MEC-004; SYS-PWR-003; SYS-OPS-006 | SWR-ENV-001; SWR-STR-001 | SAF-018; SAF-019 |
| `CMP-HMI` | Operator station application and telemetry presentation | software | ground-segment | SYS-OPS-002; SYS-AUT-005; SYS-COM-002; SYS-COM-004; SYS-ENV-003; SYS-MEC-006 | SWR-COM-004; SWR-OPS-001 | SAF-016; SAF-020 |
| `CMP-FAULT` | Health and fault manager | software | real-time-firmware | SYS-OPS-001; SYS-AVN-001; SYS-ENV-001; SYS-AUT-002 | SWR-CTL-004; SWR-OPS-002 | SAF-007 |
| `CMP-DIAG` | Diagnostics and production/service interface | software | tooling | SYS-OPS-004; SYS-OPS-005 | SWR-OPS-003 | — |
| `CMP-AUDIT` | Boundary, traceability and evidence audit tooling | software | verification | SYS-OPS-006; SYS-MEC-005 | SWR-PAY-004; SWR-OPS-004 | SAF-001 |
| `CMP-CFG` | Configuration, calibration and site-list manager | software | real-time-firmware | SYS-OPS-003; SYS-AVN-003 | SWR-ARC-003 | SAF-013 |
| `CMP-LOG` | Critical-preserving logging and evidence store | software | real-time-firmware | SYS-OPS-004; SYS-COM-003 | SWR-ARC-004 | SAF-017 |
| `CMP-HAL` | Avionics HAL, boot verification and EMC-safe I/O | software | real-time-firmware | SYS-AVN-002; SYS-AVN-003 | SWR-AVN-001 | SAF-022 |
| `CMP-IPC` | MCU-SoC IPC bridge and ownership lines | software | real-time-firmware | SYS-AVN-001; SYS-OPS-003 | SWR-ARC-001 | SAF-008 |

## 4. State-machine and interface traceability

| Architecture element | P1 source | Verification in P2 |
| :--- | :--- | :--- |
| `SM-PG-001` single placement gate | SYS-PAY-002, SYS-PAY-003, SAF-001..005, SAF-008, SAF-013, SAF-016, ADR-0002 | `validate_architecture.py` checks linear release path, required interlocks in `APPROVAL_PENDING -> RELEASE_READY`, fail-closed invariants, one marker per release, no bypass |
| `SM-MA-001` mission/authority | SYS-AUT-005, SYS-AUT-006, SYS-OPS-002, SAF-006, SAF-011, SAF-016, SAF-023 | Validator checks required states, reachability, global safe-stop/tamper transitions, placement handoff guard, no release authority |
| `SM-GAIT-001` gait | SYS-MEC-001..003, SYS-AUT-002, SAF-010, SAF-021 | Validator checks six legs, tripod partition, stance/swing leg counts, ≥ 3 stance legs, static margin, 2 s recovery timeout, fault reachability |
| ICD (33 signals, `icd_signals.csv`) | SYS-PWR, SYS-AVN, SYS-AUT, SYS-COM, SYS-PAY, SYS-OPS, safety requirements | Validator checks known component endpoints, unique IDs, safety-relevant rows have fail-safe default actions, required interface signals present |
| EMC applicability matrix (13 methods) | SYS-AVN-002, SYS-ENV-002 | Validator checks required methods, allowed statuses, no executed/compliance claim |
| Budgets (`preliminary_budgets.json`) | SYS-MEC-002, SYS-PWR-002, SYS-PWR-003, SYS-PWR-004, SYS-ENV-001 | Validator recomputes mass total, payload fraction, endurance/reserve, standby energy, sensor-node energy, peak current, and thermal rise |

## 5. P1 to P2 coverage findings

- Every P1 requirement is allocated to at least one hardware, software, or system component; there are no orphan SYS, SWR, or SAF requirements in the P2 architecture.
- The single placement gate and release interlocks are traced from ADR-0002/SAF/SYS into state-machine guards and ICD signals; the boundary validator rejects forbidden identifiers in P2 documents.
- Verification methods in P1 remain authoritative; P2 provides architecture-level analysis/inspection evidence only. Simulation, bench, environmental, EMC, HIL, and field verification are planned for later phases.
- Open items affecting traceability closure: OA-01 thermal/requirements overlap, OA-02 mass confirmation, OA-03 kinematic/CAD/FEA analysis, OA-04 external verification campaign.

