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
| P2 | System/mechanical/electrical/software architecture, ICD, state machines, EMC matrix, DFM/DFA plan (PDR) | **Complete** (2026-12-18) |
| P3 | Hexapod kinematics/gait, structural analysis, BOM, CAD-as-code + STL for 3D-printed parts, print profiles, metal drawings/specs, tolerance, payload, DFM/DFA (CDR input) | **Complete** (2026-12-18; host analytical/CAD-as-code only; no FEA/slicer/prototype) |
| P4 | Power/energy/BMS/thermal design, sensor-node sizing, charging/connectors/wiring, proposed ECR-0001 (CDR input) | **Complete** (2026-12-18; host analytical only; no bench/chamber/certification test) |
| P5 | C11 real-time firmware, dual-processor partition, electronics design intent (CDR) | **Complete** (2026-12-18; host-reference only; target build `BLOCKED_NOT_EXECUTED`; no target/bench/HIL/EMC/chamber/field test) |
| P6 | VIO/LiDAR/ToF SLAM, terrain-adaptive gait, placement-site verification | **Complete** (2026-12-18; host-simulation reference only; no physics engine/ROS 2/Gazebo/real-sensor/bench/HIL/field evidence) |
| P7 | Mission autonomy, operator station, encrypted comms, failsafe/RTH | **Complete** (2026-12-18; host-simulation reference only; reference AEAD stand-in not AES-GCM validation; no RF/human-factors/target/bench/HIL/chamber/EMC/field evidence) |
| P8 | Payload cassette, single placement gate, anti-tamper/secure boot reference | Planned |
| P9 | MIL/SIL/digital-twin, Monte Carlo, HIL/environmental/EMC/field test cards (TRR) | Planned |
| P10 | FMEA/FTA, STRIDE, safety/security case, compliance roadmap, release baseline | Planned |
| P11 | Assurance hardening, SBOM, secure-update verifier, SIL bridge | Planned |
| P12 | External-validation readiness package (planning only; execution blocked) | Planned |

**P7 baseline numbers:** deterministic stdlib-only host-simulation reference (status `HOST_SIMULATION_REFERENCE_NOT_BENCH_VERIFIED`): **25/25** seeded scenarios PASS (PL1–PL6, AU1–AU6, HMI1–HMI3, LK1–LK4, FS1–FS6; seeds 701–746), overall `PASS_HOST_REFERENCE`; nominal 8-site route **44.491 m** / **2.134863 Wh** of 43.29 Wh, spacing 2.828–6.083 m, PL2 A* replan 23.000 m, PL3 `GEOFENCE_VIOLATION`, PL4 0.583 m `SPACING_VIOLATION`, PL5 5 sites 32.148 m / 1.464536 Wh skipping S6–S8, PL6 `ENERGY_INFEASIBLE`; default HITL two-step approval with 30 s countdown (AU1 authorised at 12.0 s with 18.0 s remaining, AU2 30.1 s `APPROVAL_EXPIRED`, AU3 4/4 denied), HOTL allowlist S2–S5 + 4 conditions 1 authorised / 5 denied, AU5 transfer 2.0 s / reclaim 1.5 s final HITL, AU6 4/4 `SAFE_STOP`; HMI approval **2 actions / 2.55 s** (≤2 / ≤5 s), HOLD 1 / 1.05 s, RTH 2 / 1.75 s, E-STOP 1 / 0.85 s (≤2 / ≤3 s), 9 display fields, stale 2500 ms invalidates approval; reference AEAD stand-in `REFERENCE_AEAD_STANDIN_NOT_AES_GCM` (`aes_gcm_validation=false`, **not AES-256-GCM**): 5/5 tamper rejected, 10/10 valid commands accepted, 8/8 attacks rejected, 50/50 epoch-1 frames verified with stale-epoch/revoked/zeroized rejected, health 0.8437 ≥0.70, 16/16 channels, duty 2.048 % ≤5 %, EIRP 18 ≤20 dBm, mean latency 179.52 ms ≤500 ms, telemetry 500 ms; failsafe 10 s link-loss timeout, reserve floor 13.32 Wh, FS1/FS3 `RETURNING`, FS2/FS4/FS5/FS6 `SAFE_STOP_AND_BEACON`, placement inhibited / locks closed / no auto-arm / 0 release commands; release authority `NONE_ADVISORY_ONLY_TO_P5_PLACEMENT_GATE`, single P5 placement gate unchanged; 7 CSVs, 3 SVG plots, 25-row matrix, 14 traceability rows; 18 new tests, **111 tests** total; 33 risks; OA-17 added; no radio/crypto-validation/human-factors/target/bench/HIL/chamber/EMC/field evidence; ECR-0001 still proposed, SRS baseline unchanged.

**P6 baseline numbers:** deterministic stdlib-only host-simulation reference (status `HOST_SIMULATION_REFERENCE_NOT_BENCH_VERIFIED`): 8 sensor models (IMU 200 Hz, leg odometry 200 Hz, VIO 20 Hz, LiDAR 10 Hz, ToF 25 Hz, GNSS 1 Hz disabled, foot force 200 Hz, joint encoder 200 Hz), all `HOST_REFERENCE_ONLY`; mapped 20 m × 20 m loop **60.566 m** with 12 landmarks, 62 keyframes, 306 landmark observations and 8 outliers → GNSS-denied 2-D pose-graph SLAM **0.022 % relative drift** (≤2 %) and **0.0133 m loop-closure error** (≤0.10 m; loop gate 0.192 m / 3.666°, residual 0.192 → 0.0137 m, ATE RMSE 0.0135 m), versus open-loop leg+IMU 1.308 %; spoofed GNSS (+5.0 m / −2.0 m) rejected on **132/132** post-spoof fixes (max innovation 5.5466 m vs 0.5 m gate), pose unaffected; 60 s sensor dropout detected at **63.5 s** → `SAFE_STOP` and placement inhibited; obstacle/person O1–O4: static avoidance min clearance **0.35 m**, crossing-person stop **0.567 m**, sudden 0.14 m person e-stop **40 ms** final clearance 0.132 m, perception-loss safe stop 1.707 s with placement inhibited; gait G1–G7: flat 100 mm stride **36.699 mm** @0.3333 m/s, 10° 70 mm stride 37.473 mm @0.2333 m/s, 20° 40 mm stride **37.463 mm** @0.1333 m/s with full 100 mm stride 11.482 mm prohibited (OA-06 speed gap open), mixed-slope min 36.699 mm within one cycle, slip detection 0.1 s + recovery 0.9 s = **1.0 s**, stuck-leg safe stop **0.80 s** / 5 stance legs / 80.000 mm standing margin / payload locked and no release command, 100 mm step static posture screen (150 mm raise, 10 mm clearance, P3 reach 0.79139) with **dynamic step traversal NOT_EXECUTED**; site verification **15 cases: 3/3 positive accepted, 12/12 negative rejected fail-closed** (0.15 m, 15°, 0.20 m, 500 ms, loc 0.70, visual 0.80 / operator floor 0.90, site confidence 0.75), **advisory only** with **no direct release authority** and the P5 **single placement gate** unchanged; 15-scenario matrix, 14 traceability rows, 6 CSVs, 3 SVG plots, parameter + generator SHA-256; 18 new tests, **93 tests** total; 33 risks; OA-15/OA-16 added; no physics engine, ROS 2/Gazebo, 3-D rigid-body/contact simulation, real-sensor replay, prototype, bench, HIL, chamber, EMC or field evidence; ECR-0001 still proposed, SRS baseline unchanged.

**P5 baseline numbers:** host-reference C11 firmware (12 production sources, 14 headers, 10 test sources, 2 test headers; 30 tests, **4,449 checks / 0 failures**; strict C11 build clean; GCC `-fanalyzer` **0 warnings**; UBSan PASS, ASan unavailable; gcov **94.74 % lines / 80.99 % branch-taken**; host stack max 448 B; rule scan 40 files, 0 forbidden identifiers, 0 unauthorized protected-HAL calls — sole release path `payload_gate.c`). 8-task cyclic executive (200/200/200/50/50/10/20/200 Hz; 100 ms hyperperiod; **41.9 % budget, 58.1 % headroom**); 20 ms watchdog with **15 ms margin**; IPC ADVISORY 36 B / TELEMETRY 44 B at 50 Hz = **32.0 kbit/s (0.4 % of 8 Mbit/s SPI)**, 100 ms frame timeout, 300 ms heartbeat (2 edges, 100 ms margin), 300 ms BMS timeout, header 16 B + CRC 4 B, max payload 42 B / frame 64 B, `SITE_STATUS`/`ACK` reserved; host ABI state **4,624 B + 32,768 B stack = 37,392 B (3.57 % of 1 MiB SRAM, 0 heap)**; placement gate 8 states / 13 linear / 3 global transitions / 11 interlocks, 8 cells one-hot, pulse ≤ 1.0 s / 0.5 A / 5.0 V = **≤ 2.5 J**, `RELEASE_READY` entry does not energise a cell driver; BMS interface 10 states / 24 transitions, precharge 2.0 s / 18.0 V, discharge −20/50/55/60 °C, charge 0–45 °C, reserve 20 % / safe-stop 5 %, **no payload authority**; STM32H743/H747 target pin/HAL mapping host syntax-checked only; PCB/electronics design intent documented (no schematic/layout/EDA/BOM release; all boards NOT RELEASED FOR PRODUCTION); 16 traceability rows; **target build `BLOCKED_NOT_EXECUTED`** (ARM toolchain and STM32CubeH7 absent); **no target, bench, HIL, environmental, EMC or field evidence**; AES-256-GCM/secure boot/tamper backup not implemented; OA-11…OA-14 added, OA-01/OA-02/OA-04/OA-05/OA-07/OA-08/OA-09/OA-10 open; **75 tests** (14 P0/P1 + 12 P2 + 15 P3 + 21 P4 + 13 P5); 33 risks.

**P4 baseline numbers:** 6S1P 18650-class Li-ion pack 22.2 V / 3.0 Ah / 66.6 Wh / 300 g allocation, 130 mΩ (1.95 V sag at 15 A, 3.25 V at 25 A); 85 % usable DoD 56.61 Wh, 20 % reserve 13.32 Wh, mission-available **43.29 Wh**; mode loads standby 0.10 W, idle 15 W, eco 24 W, nominal 36 W, high 55 W, placement 45 W; worst-case peak 10.63 A → 41.1 % continuous / 135.2 % peak BMS margin; **M45 nominal 27.65 Wh (+56.6 %)**, **M90 eco 35.405 Wh (+22.3 %)**, 72 h standby 7.20 Wh (M45 +30.5 % after standby, M90 +1.9 % requires recharge); scenario matrix cold external preheat 20.8 % / pack preheat 14.8 % / M90 cold −7.2 % / hot M45 48.7 %; sensor node ER14505-class 8.64 Wh cell, 4.838 Wh derated, 0.321 Wh/30 days (6.6 %); 20-row BMS protection matrix, 10-state/24-transition `SM-PWR-001`, independent hardware comparator, 30 A fuse, main contactor, precharge, no payload authority; +55 °C ambient lumped model battery **57.36 °C eco / 58.09 °C nominal / 59.29 °C high** (high mode prohibited >50 °C ambient), surface up to 61.77 °C (touch guards); −20 °C 10 W preheat to −5 °C in 9.5 min / 1.59 Wh, 3.0 W maintain; 10-circuit wiring max power drop 0.597 % ≤2 %, signal 0.803 % ≤1 %, current density 3.20 A/mm² ≤4; proposed **ECR-0001** (60 °C discharge cutoff, warning 55 °C, derate 50 °C, charge 0–45 °C) not approved, SRS baseline unchanged; 33 risks; 62 tests (14 P0/P1 + 12 P2 + 15 P3 + 21 P4). No bench, chamber, UN 38.3/IEC 62133, EMC, HIL, fault-injection, endurance or field evidence exists at P4.

**P1 baseline numbers:** 36 system requirements in 8 categories, 33 software requirements, 23 safety requirements, 79 SYS→SWR and 55 SYS→SAF links, 24 risks. Every SYS requirement is linked to at least one SWR and one SAF.

**P3 baseline numbers:** 18 printed STL parts / 67 units per robot (all watertight, manifold, single shell, outward normals, fit 220 × 220 × 250 mm; total solid volume 114 693.538 mm³); 6 × 3-DOF hexapod with Rc = 65 mm, nominal stance radius 200 mm, T = 0.6 s, 100 mm stride; flat static margin 36.699 mm (20 mm CoM offset) ≥ 30 mm, reach utilisation 0.8174, joint limits OK, link clearance 65.0 mm, nominal speed 0.3333 m/s; peak gait torque 1.8346 N·m (exceeds 1.2 N·m continuous target → OA-05); 20° slope standing 54.783 mm, adapted 40 mm stride 37.463 mm at 0.133 m/s, full 100 mm stride 11.482 mm < 30 mm prohibited (OA-06); closed-form structure all pass (plate 0.4324 mm ≤ 0.5 mm, tibia impact SF 2.20, pin bending SF 2.57, drop residual 0.638 J; no FEA); 9 metal/CFRP/purchased part rows, 8 reference SVG drawings NOT RELEASED FOR PRODUCTION; 16 DFM/DFA checks (12 PASS / 4 OPEN); 5/5 tolerance stacks pass worst case; payload retention SF 13.48 at 30 g, 0.05 J stored energy, 0.40 N net latch force, inverted exit 0.269 m/s in 0.186 s ≤ 2.0 s timeout, recoil 0.0248 m/s; 48-line BOM 1.9816 kg (18.4 g headroom), payload 449.4 g = 22.68 %; 30 risks; 41 tests (14 P0/P1 + 12 P2 + 15 P3). No FEA solver, slicer, prototype print, bench, environmental, EMC, drop, release, or field evidence exists at P3.

**P2 baseline numbers:** 36 architecture components (hardware + software) covering all 36 SYS / 33 SWR / 23 SAF; 1 ICD with 33 controlled signals; 3 validated state machines (`SM-PG-001` 8 states/13 transitions/3 globals; `SM-MA-001` 15/34/2; `SM-GAIT-001` 12/19/2; 11 release interlocks); 13-method MIL-STD-461-style EMC applicability matrix (all applicable tests `PLANNED_NOT_EXECUTED`; RS105 tailored out; no compliance claim); mass budget 2.0 kg total / 1.55 kg dry / 0.45 kg payload (22.5%); 6S1P 66.6 Wh pack; endurance 94.7/61.0/45.8 min eco/nominal/high; 72 h standby 8.64 Wh; preliminary thermal rise 8.5/13.1/17.5 K with hot-ambient conflict OA-01; 28 risks; 26 tests (14 P0/P1 + 12 P2).

## Repository layout

```text
02-biomimetic-marker-robot/
├── 00-program-management/          # roadmap, risk register, ADRs, traceability, manufacturing strategy
├── 01-requirements/                # CONOPS, SYS/SWR/SAF, acceptance criteria, V-model gates
├── 02-architecture/                # P2: architecture, ICD, state machines
├── 03-mechanical-design-and-manufacturing/  # P3: kinematics, CAD-as-code, STL, metal specs, BOM
├── 04-power-and-energy/            # P4: battery/BMS, mission energy, thermal, wiring, ECR-0001
├── 05-embedded-control-and-avionics/  # P5: C11 firmware, target mapping, partition/IPC, electronics design intent
├── 06-perception-and-autonomy/     # P6: sensor models, GNSS-denied SLAM, obstacle safety, adaptive gait, site verification
├── 07-mission-comms-and-hmi/       # P7: route/geofence planner, authority/HMI, encrypted link reference, failsafe/RTH/beacon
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

# Traceability, baseline/boundary, architecture, P3 mechanical, P4 power/thermal, P5 embedded, P6 perception/autonomy and P7 mission/comms/HMI validators
make validate

# Test suite (toolchain, traceability, baseline/boundary, architecture, mechanical, power, embedded, perception/autonomy, mission/comms/HMI)

# P5 host firmware checks (strict C11 build, tests, analyzer, UBSan, coverage, rule scan)
python3 05-embedded-control-and-avionics/firmware/scripts/run_host_checks.py

# P5 reference analysis regeneration
python3 05-embedded-control-and-avionics/analysis/run_p5_analysis.py

# P6 perception/autonomy reference simulation and determinism check
python3 06-perception-and-autonomy/analysis/run_p6_analysis.py
python3 11-configuration-and-toolchain/scripts/validate_perception.py

# P7 mission/comms/HMI reference simulation and determinism check
python3 07-mission-comms-and-hmi/analysis/run_p7_analysis.py
python3 11-configuration-and-toolchain/scripts/validate_mission.py
make test

# Everything above
make check
```

The validators are dependency-free Python 3.10–3.12 standard-library tools. `make check` does not require numpy/scipy/matplotlib, CAD tools, or embedded toolchains.

## Toolchain and evidence honesty

The P0 probe records what is actually installed. At the P0–P2 baseline, Python 3.12.3, Git, GCC/G++ 13.3.0, GNU Make 4.3, gcov, Octave, pytest, hypothesis, mypy, and ruff are available. CAD (OpenSCAD/FreeCAD), slicers (PrusaSlicer/OrcaSlicer), KiCad, ROS 2, Gazebo/Webots, MATLAB/Simulink, ARM cross-compiler, OpenOCD, and QEMU ARM are **not** installed and are recorded as missing. The scientific Python stack (numpy/scipy/matplotlib) is not installed in the system interpreter.

Consequences recorded in the evidence:

- P0–P3 requirements, traceability, architecture/budget/boundary checks, P3 stdlib CAD-as-code STL generation, closed-form mechanical analysis, and tests are fully executable in this environment.
- P3 used Python stdlib 2.5D extrusion/closed-form analysis instead of a CAD kernel/FEA solver/slicer; P4 used Python stdlib lumped-parameter thermal and energy accounting instead of CFD/FEA/chamber instrumentation; P5 used host GCC 13.3.0 with a deterministic simulated HAL for the C11 firmware baseline, while the ARM cross-compiler/STM32CubeH7 target build, PCB/EDA tools, full 3D CAD, FEA/CFD, slicing/G-code, physics-engine/ROS 2/Gazebo robotics simulation, and P9/P12 external campaigns require additional tools and/or external facilities. P6 executed a deterministic stdlib Python host-simulation reference (2-D pose graph, closed-form geometry/static margins, synthetic sensor noise/dropout, scalar site policy) — **not** a physics engine or real-sensor dataset; P7 executed a deterministic stdlib Python host-simulation reference (2-D route/A* planner, fixed-latency HMI model, reference AEAD stand-in that is **not AES-256-GCM**, seeded channel/latency model, distance/energy failsafe rules) — **not** radio measurement, cryptographic validation or human-factors evidence; P5 target build remains `BLOCKED_NOT_EXECUTED`.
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
- [ADR-0003 architecture baseline and safety partition](00-program-management/decisions/ADR-0003-architecture-baseline-and-safety-partition.md)
- P7 mission/comms/HMI package: [07-mission-comms-and-hmi/README.md](07-mission-comms-and-hmi/README.md) — [route/site/geofence planner](07-mission-comms-and-hmi/mission/route_site_geofence_planner.md), [authority and HMI](07-mission-comms-and-hmi/operator/authority_and_hmi.md), [encrypted link and link manager](07-mission-comms-and-hmi/communications/encrypted_datalink_and_link_manager.md), [failsafe/RTH/beacon](07-mission-comms-and-hmi/failsafe/failsafe_rth_beacon.md), [scenario matrix and limitations](07-mission-comms-and-hmi/simulation/scenario_matrix_and_limitations.md), [P7 exit checklist](07-mission-comms-and-hmi/verification/p7_exit_checklist.md), and [P7 verification summary](12-results-and-evidence/p7/p7_verification_summary.md)
- P6 perception/autonomy package: [06-perception-and-autonomy/README.md](06-perception-and-autonomy/README.md) — [sensor models](06-perception-and-autonomy/perception/sensor_suite_and_models.md), [SLAM/localization](06-perception-and-autonomy/localization/slam_and_localization_report.md), [obstacle/person safety](06-perception-and-autonomy/autonomy/obstacle_and_person_safety.md), [terrain-adaptive gait](06-perception-and-autonomy/autonomy/terrain_adaptive_gait.md), [site verification](06-perception-and-autonomy/autonomy/placement_site_verification.md), [scenario matrix and limitations](06-perception-and-autonomy/simulation/scenario_matrix_and_limitations.md), [P6 exit checklist](06-perception-and-autonomy/verification/p6_exit_checklist.md), and [P6 verification summary](12-results-and-evidence/p6/p6_verification_summary.md)
- P5 embedded control/avionics package: [05-embedded-control-and-avionics/README.md](05-embedded-control-and-avionics/README.md) — C11 firmware baseline, [firmware architecture](05-embedded-control-and-avionics/architecture/firmware_architecture.md), [dual-processor partition and IPC](05-embedded-control-and-avionics/architecture/dual_processor_partition_and_ipc.md), [electronics/PCB design intent](05-embedded-control-and-avionics/electronics/pcb_design_intent.md), [host verification report](05-embedded-control-and-avionics/firmware/reports/host_verification.md), [P5 CDR checklist](05-embedded-control-and-avionics/cdr_input/p5_cdr_checklist.md), and [P5 verification summary](12-results-and-evidence/p5/p5_verification_summary.md)
- P4 power/energy/BMS/thermal package: [04-power-and-energy/README.md](04-power-and-energy/README.md) — power and energy report, battery/BMS design, BMS state machine (10 states/24 transitions), mission energy, thermal analysis, charging/connectors/wiring, [proposed ECR-0001](01-requirements/change-requests/ECR-0001-thermal-discharge-limit.md), [P4 CDR checklist](04-power-and-energy/cdr_input/p4_cdr_checklist.md), and [P4 verification summary](12-results-and-evidence/p4/p4_verification_summary.md)
- P3 mechanical/manufacturing package: [03-mechanical-design-and-manufacturing/README.md](03-mechanical-design-and-manufacturing/README.md) — design report, kinematics/gait, structural, tolerance, BOM, payload retention/release, print profiles, metal specification + 8 reference SVG drawings, DFM/DFA, CDR checklist, 18 STL exports, and [P3 verification summary](12-results-and-evidence/p3/p3_verification_summary.md)
- P2 architecture package: [02-architecture/README.md](02-architecture/README.md) — system, mechanical, electrical, software architecture; [kinematic trade study](02-architecture/trade-studies/kinematic_trade_study.md); [ICD](02-architecture/icd/icd.md); [state machines](02-architecture/state-machines/state-machines.md); [EMC applicability matrix](02-architecture/emc/emc_applicability_matrix.md); [DFM/DFA plan](02-architecture/dfm-dfa/dfm_dfa_plan.md); [preliminary budgets](02-architecture/budgets/preliminary_budgets.md); [architecture traceability](02-architecture/traceability/architecture_traceability.md); [PDR checklist](02-architecture/pdr/pdr_checklist.md); [P2 verification summary](12-results-and-evidence/p2/p2_verification_summary.md)
