# Architecture Standards Baseline (P5, extended in P6, P7, P8, P9, P10, P11 and P12)

This directory materialises the standards/styles used by the project baseline, and are the basis for the active architecture artefacts. These are **project profiles and engineering mappings**, not certification/conformity claims.

| Standard / style | Project use | Artefacts |
| :--- | :--- | :--- |
| **ARINC 653 (IMA)** | Time-partitioned FCC schedule with major time frame, partition windows/budgets, sampling/queuing ports, deadline/budget monitoring | [arinc653/partition_schedule.xml](arinc653/partition_schedule.xml), [arinc653/README.md](arinc653/README.md), Python prototype `estimation_fusion.ima`, P8 host C11 port `08-embedded-software/src/fcc_scheduler.c` |
| **DO-178C** | Airworthiness-software lifecycle/evidence mapping: requirements trace, verification evidence (P3–P11 executed reference rows), configuration/seed provenance, coverage gap tracking (P8 host gcov reference coverage; target/qualified MC/DC open; P9 HIL/Iron Bird/flight procedures NOT_EXECUTED; P10 reference FMEA/FTA/safety case, STRIDE assessment and release manifest; P11 traceability audit, reference SBOM/update verifier and `HOST_COMPONENT_SIL_FEASIBILITY_ONLY` bridge; P12 external-validation readiness plans for HIL/Iron Bird/flight, target toolchain/coverage/SIL, security remediation and regulatory/partner actions — planning only, no execution) | [do178c/README.md](do178c/README.md), [do178c/verification_evidence_matrix.csv](do178c/verification_evidence_matrix.csv) |
| **FACE** | Unit of Portability (UoP) component/port register (including P6 `UoP-FLIGHT-MGR`/`UoP-GNC`, P7 `UoP-AUTONOMY`, and P8 `UoP-CONFIG`/`UoP-IMA-SCHED`/`UoP-HSS`/`UoP-IO-ACT`/`UoP-SECURITY` mapping; 16 UoPs) and FACE-aligned profiles (safety-critical/general-purpose placeholders) | [face/face_component_register.json](face/face_component_register.json) |
| **MAVLink** | MAVLink v2 custom dialect with navigation/health/drop-zone/cargo status messages; generated Python dialect codec and real MAVLink v2 framing tests | [mavlink/hybrid_vtol.xml](mavlink/hybrid_vtol.xml) |
| **ROS 2** | ROS 2 `.msg` definitions and `rclpy` bridge skeleton mirroring the MAVLink/ICD status fields; JSON transport tested without a ROS 2 runtime | [ros2/hybrid_vtol_msgs](ros2/hybrid_vtol_msgs), [ros2/hybrid_vtol_bridge](ros2/hybrid_vtol_bridge) |

## Safety boundary of external bridges

- MAVLink and ROS 2 messages are **navigation, health, drop-zone status, and civil cargo monitor status only**.
- They contain **no weapon/effector path** and **no cargo-release command message**.
- Civil cargo release remains the FCC-local fail-closed path in ADR-0002/P3 with HITL two-step approval and physical safe/arm interlock. A ground/ROS 2/MAVLink bridge may carry validated operator request/approval messages only through the security gateway; it cannot actuate the release output directly.

## Tool status in this environment

- **Executed locally:** GNU Octave 8.4.0 (MATLAB-compatible `.m` scripts through P7), Python scientific stack, P6 closed-loop GNC/FMS and P7 mission/authority/failsafe/HMI pytest/evidence, P8 host/reference C11 build/C tests/scenarios/static scan/coverage, P10 reference safety/security assessment/release manifest, P11 reference traceability audit/SBOM/Ed25519 update verifier/P3–P7-to-P8 host component SIL bridge (reference only; not certification, target/qualified coverage, certified crypto/SBOM, full P3–P7-to-C SIL or HIL/Iron Bird/flight execution), and P12 external-validation readiness planning package (local planning only; no HIL/Iron Bird/flight/target/pen-test/certification execution).
- **Not installed:** native MATLAB/Simulink (user has MATLAB; `.m` files are provided and Octave-tested), CMake/Ninja, clang/clang-tidy, cppcheck, valgrind, ROS 2/rclpy/colcon, certified ARINC 653 RTOS/IMA toolchain, target embedded hardware, and DO-178C qualification/coverage tools. No execution/certification is claimed for those.
