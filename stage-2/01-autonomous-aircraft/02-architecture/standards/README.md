# Architecture Standards Baseline (P5, extended in P6 and P7)

This directory materialises the standards/styles used by the project baseline, and are the basis for the active architecture artefacts. These are **project profiles and engineering mappings**, not certification/conformity claims.

| Standard / style | Project use | Artefacts |
| :--- | :--- | :--- |
| **ARINC 653 (IMA)** | Time-partitioned FCC schedule with major time frame, partition windows/budgets, sampling/queuing ports, deadline/budget monitoring | [arinc653/partition_schedule.xml](arinc653/partition_schedule.xml), [arinc653/README.md](arinc653/README.md), Python prototype `estimation_fusion.ima` |
| **DO-178C** | Airworthiness-software lifecycle/evidence mapping: requirements trace, verification evidence (P3–P7 executed reference rows), configuration/seed provenance, coverage gap tracking | [do178c/README.md](do178c/README.md), [do178c/verification_evidence_matrix.csv](do178c/verification_evidence_matrix.csv) |
| **FACE** | Unit of Portability (UoP) component/port register (including P6 `UoP-FLIGHT-MGR`/`UoP-GNC` and P7 `UoP-AUTONOMY` mapping) and FACE-aligned profiles (safety-critical/general-purpose placeholders) | [face/face_component_register.json](face/face_component_register.json) |
| **MAVLink** | MAVLink v2 custom dialect with navigation/health/drop-zone/cargo status messages; generated Python dialect codec and real MAVLink v2 framing tests | [mavlink/hybrid_vtol.xml](mavlink/hybrid_vtol.xml) |
| **ROS 2** | ROS 2 `.msg` definitions and `rclpy` bridge skeleton mirroring the MAVLink/ICD status fields; JSON transport tested without a ROS 2 runtime | [ros2/hybrid_vtol_msgs](ros2/hybrid_vtol_msgs), [ros2/hybrid_vtol_bridge](ros2/hybrid_vtol_bridge) |

## Safety boundary of external bridges

- MAVLink and ROS 2 messages are **navigation, health, drop-zone status, and civil cargo monitor status only**.
- They contain **no weapon/effector path** and **no cargo-release command message**.
- Civil cargo release remains the FCC-local fail-closed path in ADR-0002/P3 with HITL two-step approval and physical safe/arm interlock. A ground/ROS 2/MAVLink bridge may carry validated operator request/approval messages only through the security gateway; it cannot actuate the release output directly.

## Tool status in this environment

- **Executed locally:** GNU Octave 8.4.0 (MATLAB-compatible `.m` scripts through P7), Python scientific stack, P6 closed-loop GNC/FMS and P7 mission/authority/failsafe/HMI pytest/evidence, `pymavlink` 2.4.50 (dialect generation/MAVLink v2 encode/decode).
- **Not installed:** native MATLAB/Simulink (user has MATLAB; `.m` files are provided and Octave-tested), ROS 2/rclpy/colcon, certified ARINC 653 RTOS/IMA toolchain, DO-178C qualification/coverage tools. No execution/certification is claimed for those.
