# Changelog — Stage 2 / Project 02

All notable changes to the biomimetic marker robot baseline are recorded here. The project follows a phase-gated V-model; each phase adds a reviewable artefact set.

## [P4] — 2026-12-18

### Added — P4 power, energy, BMS and thermal baseline (CDR input)

- [P4 package](04-power-and-energy/README.md), [power and energy report](04-power-and-energy/power_energy_report.md), [battery/BMS design](04-power-and-energy/battery_bms/battery_bms_design.md), [BMS state machine](04-power-and-energy/battery_bms/bms_state_machine.md), [mission energy report](04-power-and-energy/mission_energy/mission_energy_report.md), [thermal report](04-power-and-energy/thermal/thermal_analysis_report.md), [charging/connectors/wiring](04-power-and-energy/electrical/charging_connectors_wiring.md), [P4 CDR checklist](04-power-and-energy/cdr_input/p4_cdr_checklist.md), and [P4 verification summary](12-results-and-evidence/p4/p4_verification_summary.md).
- [Power parameters](04-power-and-energy/data/power_parameters.json) (schema 1.0, P4-RevA) and [P4 analysis generator](04-power-and-energy/analysis/run_p4_analysis.py) (stdlib-only, deterministic, records parameter and script SHA-256). Outputs: `p4_analysis_results.json`, `power_budget.csv`, `mission_profiles.csv`, `thermal_nodes.csv`, `bms_protection_matrix.csv`, `bms_transitions.csv`, `wiring_schedule.csv`, `p4_traceability.csv`.
- **Battery/pack:** 6S1P 18650-class Li-ion, 22.2 V, 3.0 Ah, 66.6 Wh, 300 g allocation, 130 mΩ (6 × 20 mΩ cell + 4 mΩ interconnect + 6 mΩ BMS), 1.95 V sag at 15 A / 3.25 V at 25 A (terminal 20.25 V / 18.95 V > 18.0 V cutoff), 85 % usable DoD 56.61 Wh, 20 % nominal reserve 13.32 Wh, **mission-available 43.29 Wh**; 1.5 A / 25.2 V CC/CV charge; cold factor 0.90, ageing 0.95. No cell or BMS selected.
- **Loads and currents:** pack-side loads standby 0.10 W, idle 15 W, eco 24 W, nominal 36 W, high 55 W, placement 45 W; worst-case peak 10.63 A (216 W motor envelope + 20 W avionics at 22.2 V) → BMS continuous margin **41.1 %**, peak (10 s) margin **135.2 %**; main fuse 30 A, BMS 15 A continuous / 25 A peak / 40 A short trip.
- **Missions and standby:** M45 nominal 2 min 15 W + 3 min 45 W + 30 min 36 W + 6 min 45 W + 4 min 36 W = **27.65 Wh, margin 56.6 %**; M90 eco = **35.405 Wh, margin 22.3 %**; 72 h standby at 100 mW = **7.20 Wh** (M45 after standby 30.5 %, M90 after standby 1.9 % → recharge required). Scenario matrix: M45 +55 °C eco derate 48.7 %; M45 −20 °C external preheat **20.8 %**; pack-powered preheat 14.8 % (below 20 %); M90 −20 °C −7.2 % (not supported). CONOPS rules recorded (recharge before 90 min mission after 72 h standby; charger-side cold preheat; no 90 min cold mission; high mode prohibited >50 °C ambient).
- **Sensor node:** ER14505-class 3.6 V / 2.4 Ah = 8.64 Wh; 70 % usable × 0.80 temperature derating = 4.838 Wh; 30-day budget 0.321 Wh (6.6 %), margin 1409 %; allocations for 10 µA sleep, 0.2 mW sensor, 0.1 mW MCU, 24 s/day TX at 30 mA, 60 s/day RX at 8 mA, 85 % regulator efficiency.
- **BMS:** 20-row protection/telemetry matrix (cell OV/UV, OC L1 18 A/10 s, OC L2 25 A/1 s, short 40 A/100 µs, imbalance 50 mV, charge 0–45 °C, discharge −20 to 60 °C, precharge timeout, SoC reserve/return/safe-stop, SoH, fuse, contactor feedback, telemetry loss); 10-state / 24-transition `SM-PWR-001` with reachability checked; independent hardware comparator, 30 A fuse, normally-open main contactor with aux feedback, precharge, charge/discharge FET exclusivity; **no payload release authority** (health/inhibit only). No firmware/hardware/HIL/fault-injection test.
- **Thermal:** lumped model (0.22 m², 14.5 W/m²K, R_surface 0.313 K/W, chassis +0.05, battery-to-chassis 15 K/W, battery-to-ambient 5 K/W, 320 J/K, 0.3 W self-heat, 50 % motor / 20 % sensor heat to enclosure). At +55 °C ambient battery **57.36 °C eco / 58.09 °C nominal / 58.84 °C placement / 59.29 °C high**; high mode prohibited >50 °C ambient; surface up to 61.77 °C nominal at +55 °C → touch guards required (RISK-031). At −20 °C 10 W heater preheats to −5 °C in 570.7 s (9.5 min) using **1.585 Wh**, 3.0 W maintain; external preheat is a CONOPS rule.
- **[ECR-0001](01-requirements/change-requests/ECR-0001-thermal-discharge-limit.md) (PROPOSED):** clarify SYS-PWR-003 discharge to −20…60 °C cell with warning 55 °C, derate from 50 °C, high mode prohibited >50 °C ambient, charge 0–45 °C unchanged. **Not approved; SRS baseline unchanged**; OA-01 remains open and no +55 °C compliance claim is made.
- **Charging/connectors/wiring:** external CC/CV 1.5 A / 25.2 V charger, 0–45 °C charge window, 5 A input fuse, reverse-polarity/TVS/inrush, separate keyed 3-pin 5 A charge connector, keyed 2-pin 30 A battery connector, sealed IP67 connectors; 10-circuit schedule with 10 AWG main, 12 AWG motor bus, 20 AWG latch, 18 AWG avionics/charger, 26–30 AWG signals; all pass — max power drop **0.597 %** ≤2 %, max signal drop **0.803 %** ≤1 %, max density **3.20 A/mm²** ≤4 A/mm²; star ground, shield/ferrite/filter measures (no EMC test).
- Validator `11-configuration-and-toolchain/scripts/validate_power.py` (stdlib-only) and 21 new tests in `tests/test_power.py`; total suite **62 tests** (14 P0/P1 + 12 P2 + 15 P3 + 21 P4). `test_baseline.py` updated intentionally for 33 risks and P0–P4 Complete.
- Risk register expanded 30 → **33 risks** (RISK-031 hot-surface touch, RISK-032 BMS protection coordination/fault injection, RISK-033 cold-weather capacity/heater CONOPS) with P4 review record and updated RISK-003/006/007/025 statuses; open actions OA-01, OA-02, OA-04, OA-05, OA-07, OA-08, OA-09 (BMS fault injection), OA-10 (cold CONOPS/heater tests).
- Makefile and CI workflow extended for P4 (`validate_power.py`, P4 generator determinism `git diff --exit-code -- 04-power-and-energy`, P0–P4 tests on Python 3.10–3.12, boundary-audit ECR/BMS checks); roadmap, acceptance criteria, project README, Stage 2 README and evidence index updated.

### Verification executed (P4)

- `run_p4_analysis.py`: PASS — pack 66.6 Wh, available 43.29 Wh; M45 27.65 Wh margin 56.6 %; M90 35.405 Wh margin 22.3 %; standby 7.20 Wh; hot eco 57.36 °C / nominal 58.09 °C; wiring_pass=True.
- `validate_power.py`: PASS — hashes, pack/load/mission/standby/sensor-node/scenario/thermal/BMS/wiring/traceability recomputation, ECR/safety flags, forbidden identifiers.
- `pytest`: 62 passed (14 P0/P1 + 12 P2 + 15 P3 + 21 P4).
- `ruff check`, `ruff format --check`, `mypy --strict`: PASS.

### Not executed (P4)

No cell, BMS, heater, connector, fuse, charger, wire or sensor-node sample was selected or tested. No bench discharge, voltage-drop/current-density thermal-rise, insulation/ESD/surge, UN 38.3, IEC 62133, thermal chamber, CFD, EMC, HIL, fault-injection, endurance, or field test was executed. P4 results are host analytical/reference calculations. No certification, UN 38.3/IEC 62133/EMC compliance, or production-readiness claim is made. ECR-0001 is proposed only.

## [P3] — 2026-12-18

### Added — P3 mechanical/manufacturing baseline (CDR input)

- [P3 mechanical package](03-mechanical-design-and-manufacturing/README.md) and [mechanical design report](03-mechanical-design-and-manufacturing/mechanical_design_report.md): 6 × 3-DOF hexapod baseline with Rc = 65 mm coxa offset, 200 mm nominal stance radius (supersedes P2 planar 155 mm for detailed design), 110/145 mm CFRP leg tubes, 2.0 mm quasi-isotropic CFRP lower plate, 7075-T6 brackets/ring/payload frame/end fittings, 17-4PH H900 Ø6 joint pins, 6 × 12 × 4 mm sealed bearings, 8-cell payload cassette (150 × 30 × 16 mm cells), visible 235 mm markers and sensor nodes.
- [Design parameters](03-mechanical-design-and-manufacturing/data/design_parameters.json) (schema 1.1): source-of-truth geometry, gait, materials, structural cases, payload release inputs, tolerances; `release_confirmation_timeout_s = 2.0 s` fixed at P3 (matches P2 `SM-PG-001`).
- [Kinematics and gait reference model](03-mechanical-design-and-manufacturing/analysis/run_p3_analysis.py) and [report](03-mechanical-design-and-manufacturing/kinematics_and_gait/kinematics_gait_report.md): planar 3-DOF leg IK/FK with coxa yaw, full-cycle tripod gait (T = 0.6 s, 100 mm stride, 240 samples); flat static margin **36.699 mm** with 20 mm CoM offset (zero-offset 56.699 mm) ≥ 30 mm; max reach utilisation **0.8174**; joint limits OK; min link clearance **65.0 mm**; support area ≥ 51 961.5 mm²; nominal speed **0.3333 m/s** (max configured 0.6 m/s → max stride 180 mm); IK/FK grid 210 tested / 207 feasible, max round-trip error 6.5 × 10⁻¹⁴ mm; step posture screens pass.
- **Gait limitations recorded:** joint peak static Jacobian torque (16.4 N/leg + 20 % traction) yaw 0.4428 N·m, femur **1.8346 N·m**, tibia 1.5641 N·m; peak target 3.0 N·m met, but **exceeds P2 1.2 N·m continuous target** → OA-05/RISK-026. 20° slope (80 mm CG height, 29.12 mm projection shift): standing 54.783 mm, adapted 40 mm stride **37.463 mm** at 0.1333 m/s passes; full 100 mm stride **11.482 mm** < 30 mm target is positive but prohibited in slope mode (OA-06/RISK-029); slope speed below 0.3 m/s nominal noted for requirement clarification.
- [Structural analysis report](03-mechanical-design-and-manufacturing/structural/structural_analysis_report.md): closed-form checks (no FEA): CFRP plate deflection **0.4324 mm** ≤ 0.5 mm, bending 9.265 MPa (SF 64.76); CFRP tubes Ø12/Ø10 mm: femur impact 206.64 MPa / SF 2.90, tibia impact **272.39 MPa / SF 2.20**; Ø6 17-4PH pin double shear 29.18 MPa (SF 20.56), conservative bending 389.05 MPa (yield SF **2.57**); M3 A2-70 fasteners SF 31.7; 7075-T6 bracket bearing SF 87.27; 0.5 m drop energy 9.81 J = pads 5.940 J + leg elastic 3.232 J + residual **0.638 J** (6.51 %) ≥ 0.
- [Load-bearing CAD-as-code and STL exports](03-mechanical-design-and-manufacturing/cad/generate_stls.py): pure-Python 2.5D extrusion + ear-clip triangulation; **18 printed parts / 67 units per robot**; binary STLs in `exports/stl/` with `exports/stl_manifest.json` (source/parameter SHA-256, triangle/vertex counts, bbox, volume, solid-mass upper bound); all 18 **watertight, manifold, single shell, outward normals, fit 220 × 220 × 250 mm**; total solid volume **114 693.538 mm³**.
- [Print profiles](03-mechanical-design-and-manufacturing/manufacturing/print_profiles.md) and `data/print_profiles.csv`: 18/18 parts with material (PA-CF, PETG, ASA, TPU 95A), nozzle 0.4 mm, layer 0.12–0.20 mm, 3–4 walls, infill 25–100 %, orientation, supports none, nozzle/bed temperatures, drying and post-processing; no slicer/G-code (slicer unavailable).
- [Metal/composite/fastener/bearing specification](03-mechanical-design-and-manufacturing/manufacturing/metal_parts_specification.md), `data/metal_parts.csv` (9 rows) and 8 generated [reference SVG drawings](03-mechanical-design-and-manufacturing/manufacturing/drawings/): 7075-T6 CNC/turning, 2.0 mm CFRP plate, Ø12/Ø10 CFRP tubes with bonded 7075-T6 end fittings and 500 N bond proof requirement, 17-4PH H900 pins, A2-70 fasteners, sealed bearings, torque/locking table, inspection plan; all marked **REFERENCE DRAWING — NOT RELEASED FOR PRODUCTION**.
- [DFM/DFA review](03-mechanical-design-and-manufacturing/manufacturing/dfm_dfa_review.md) and `data/dfm_dfa_checks.csv`: 16 checks, **12 PASS / 4 OPEN** (DFA-005 moulding draft/tooling, DFA-006 supplier mass/load, DFA-007 sealing/lubricant, DFA-008 hot-ambient derating) with owners/actions.
- [BOM and mass budget](03-mechanical-design-and-manufacturing/bom/bom_and_mass_budget.md) and `data/bom.csv`: 48 lines, **1981.556 g (1.9816 kg)** ≤ 2000 g (18.444 g headroom); payload **449.400 g = 22.68 %** within 20–30 % (4 markers × 52.002 g + 4 sensor nodes × 60.348 g); categories CHASSIS 176.0, LEG_STRUCTURE 179.826, ACTUATORS 450.0 (allocation), AVIONICS 270.0 (allocation), BATTERY 300.0, PAYLOAD_CASSETTE 66.264, COVERS_SEALS_MISC 90.066, PAYLOAD 449.4; +1 g/actuator consumes 18 g headroom.
- [Tolerance stack report](03-mechanical-design-and-manufacturing/tolerance/tolerance_stack_report.md) and `data/tolerance_stack.csv`: 5/5 worst-case pass — TOL-001 joint axial play 0.01–0.11 mm (0–0.12), TOL-002 foot position ±1.971 mm worst / ±1.073 RSS (≤ ±3.0), TOL-003 cell bore clearance 0.05–0.35 mm (0.05–0.40), TOL-004 marker height 234.1–235.9 mm (≥ 200), TOL-005 latch protrusion 0.8–1.6 mm (≥ 0.6).
- [Payload retention/release report](03-mechanical-design-and-manufacturing/payload/payload_retention_release_report.md): 30 g shock 17.81 N vs 240 N two-pin pawl capacity → **SF 13.48** (8.98 at minimum protrusion); 10 g rms vibration → SF 40.44; solenoid 0.9 N − return spring 0.35 N − friction 0.15 N = **0.40 N net**; stored spring energy **0.05 J/marker** (0.02 guide + 0.03 hinge) ≤ 0.05 J; max latch pulse electrical energy 2.5 J; inverted residual 0.0022 J → exit **0.269 m/s** in **0.186 s** ≤ 2.0 s confirmation timeout; nominal horizontal exit 0.750 m/s in 0.067 s; body recoil **0.0248 m/s** ≤ 0.05 m/s; single placement gate and one-hot single-cell release preserved.
- [P3 traceability](03-mechanical-design-and-manufacturing/data/p3_traceability.csv): 11 P3 artifacts traced to SYS requirements with verification method and evidence level; `data/p3_analysis_results.json` records inputs (parameter, STL manifest, analysis script SHA-256) and all computed results.
- [CDR input checklist](03-mechanical-design-and-manufacturing/cdr_input/cdr_checklist.md): 14 deliverable checks and 8 safety-boundary checks PASS with limitations; open actions OA-01 (hot-ambient thermal, P4), OA-02 (supplier mass/torque/load data, CDR), OA-04 (external verification, P9–P12), OA-05 (actuator continuous torque ≥ 2.0 N·m / peak ≥ 3.0 N·m within 25 g or gait duty restriction, CDR), OA-06 (slope stride ≤ 40 mm / requirement clarification, P6/CDR), OA-07 (production process, coupons, sealing/IP67, CDR/P9), OA-08 (FEA/full 3D CAD/CAM/first-article, CDR/P9).
- [Risk register](00-program-management/risk-register/risk_register.md) expanded from 28 to **30 risks** (RISK-029 slope gait static-margin/speed, RISK-030 printed-polymer durability) with P3 review record and updated statuses; stray blank row before RISK-025 fixed.
- Validator `11-configuration-and-toolchain/scripts/validate_mechanical.py` (stdlib-only) and 15 new tests in `tests/test_mechanical.py`; total suite **41 tests** (14 P0/P1 + 12 P2 + 15 P3). `test_baseline.py` updated intentionally for 30 risks and P0–P3 Complete.
- Makefile `validate`/`lint`/`typecheck` extended to the mechanical directory; CI workflow runs mechanical validator, P3 generator determinism check (`git diff --exit-code`), and P0–P3 test suite on Python 3.10, 3.11, 3.12.
- Roadmap, acceptance criteria, project README, Stage 2 README, P3 README and evidence index updated; [P3 verification summary](12-results-and-evidence/p3/p3_verification_summary.md) added.

### Verification executed (P3)

- `generate_stls.py`: PASS — 18 STL parts (67 units), watertight/manifold/fits build volume.
- `run_p3_analysis.py`: PASS — flat margin 36.699 mm; max reach utilisation 0.81736; max torque 1.8346 N·m; structure_pass=True; payload_pass=True; tolerance_pass=True; mass 1.9816 kg; payload 22.68 %.
- `generate_drawings.py`: PASS — 8 SVG reference drawings, 9 metal parts, 16 DFM/DFA checks.
- `validate_mechanical.py`: PASS.
- `pytest`: 41 passed (14 P0/P1 + 12 P2 + 15 P3).
- `ruff check`, `ruff format --check`, `mypy --strict`: PASS.

### Not executed (P3)

No FEA solver, CAD kernel/3D CAD, slicer/G-code, prototype print, material coupon, bond proof, shock/vibration, inverted-release, drop, endurance, environmental chamber, EMC chamber, HIL, or field test was executed. P3 results are host analytical/reference calculations, CAD-as-code STL geometry, and documentary manufacturing specifications. No certification, MIL-STD-810H/IP67/MIL-STD-461 compliance, or production-release claim is made. Open actions OA-01, OA-02, OA-04…OA-08 carry into P4/CDR and P9–P12.

## [P2] — 2026-12-18

### Added — P2 architecture and PDR baseline

- [ADR-0003](00-program-management/decisions/ADR-0003-architecture-baseline-and-safety-partition.md): architecture baseline and safety partition — hexapod 6×3 DOF (weighted 4.10 vs quadruped 3.35 vs wheel-leg 2.80), normally-closed latch + low-power electromagnetic payload actuator (4.30 vs 4.15 motor/leadscrew), dual processor STM32H7 + Jetson Orin Nano/i.MX8 (4.30), MCU owns actuators/payload gate, SoC advisory only, latch rail hardware AND of physical arm switch and MCU `LATCH_ENABLE`.
- [System architecture](02-architecture/system-architecture/system_architecture.md): system context, hardware/software decomposition (36 components: 26 hardware, 10 software), runtime partition, operating modes, safety layers, failure behaviour matrix, requirement allocation.
- [Mechanical architecture](02-architecture/mechanical-architecture/mechanical_architecture.md): 300 × 250 × 180 mm envelope, 6 legs/18 DOF, L2 110 mm / L3 145 mm, 155 mm stance radius, 100 mm stroke, 0.6 s gait period, tripod groups, materials (7075-T6, CFRP, PA-CF/PETG/ASA/TPU), sealing concept, payload cassette (6–12 cells, nominal 8 × 56.25 g), visible ≥200 mm markers with retro-reflective band, blunt geometry and bounded spring energy ≤0.05 J.
- [Kinematic concept and trade study](02-architecture/trade-studies/kinematic_trade_study.md): geometry and workspace checks (neutral 73.4%, far-stroke 90.3%, near 58.2%, toe lift 47.1% of Lmax), static support triangle inradius 77.5 mm − 20 mm CoM offset = 57.5 mm ≥ 30 mm margin, nominal speed 0.333 m/s at T=0.6 s, actuator/processor trade matrices.
- [Electrical and avionics architecture](02-architecture/electrical-architecture/electrical_avionics_architecture.md): 6S1P 3.0 Ah 66.6 Wh pack, BMS 15 A continuous/30 A peak, power tree, motor contactor/E-stop, latch-rail AND gate, computing partition, EMC/grounding controls, thermal paths and +55 °C issue.
- [Software architecture](02-architecture/software-architecture/software_architecture.md): MCU FreeRTOS task partition (200 Hz control, 50 Hz IPC, 10 Hz heartbeat), SoC advisory pipeline, typed/versioned CRC-32 IPC, safety/security controls, boot/self-test/service reset, state-machine conformance, verification approach.
- [ICD](02-architecture/icd/icd.md) and [33-signal machine-readable table](02-architecture/icd/icd_signals.csv): mechanical, power, data, payload/interlock, and operator interfaces with ranges, rates, latencies, timeouts, and fail-safe defaults; `LATCH_PULSE` single-source rule and `LATCH_ENABLE`/`VLATCH_RAIL` interlocks.
- [State machines](02-architecture/state-machines/state-machines.md) and [JSON](02-architecture/state-machines/state_machines.json): `SM-PG-001` single placement gate (8 states, 13 transitions, 3 globals, 11 release interlocks; linear release chain only; global arm-safe removes rail power; tamper → `FAULT_LOCKED`; max pulse 1.0 s; confirm timeout 2.0 s), `SM-MA-001` mission/authority (15/34/2; HITL two-step + default-deny 30 s countdown, HOTL allowlist requiring all interlocks; no latch authority), `SM-GAIT-001` gait (12/19/2; six legs, tripod A/B partition, ≥3 stance, min 30 mm static margin, 200 Hz, 2 s recovery timeout).
- [EMC applicability matrix](02-architecture/emc/emc_applicability_matrix.md) and [CSV](02-architecture/emc/emc_applicability_matrix.csv): 13 MIL-STD-461-style methods (CE102/106/107, CS101/103/114/115/116, RE101/102, RS101/103/105), tailoring rationale, platform impact, design controls, planned verification; all applicable methods `PLANNED_NOT_EXECUTED`, RS105 tailored out, **no compliance claim**.
- [Preliminary DFM/DFA plan](02-architecture/dfm-dfa/dfm_dfa_plan.md): manufacturing process tree, metal (7075-T6 CNC/turning, CFRP, sheet, finishes), polymer/additive rules (PA-CF/PETG/ASA/TPU, orientation, layers, infill, coupons), electronics/harness, DFA rules, assembly/calibration/acceptance/quality/traceability, and P3 CAD-as-code/STL/print-profile/metal-drawing deliverables.
- [Preliminary budgets](02-architecture/budgets/preliminary_budgets.md) and [JSON](02-architecture/budgets/preliminary_budgets.json): mass 2.00 kg total / 1.55 kg dry / 0.45 kg payload (22.5%); 66.6 Wh pack, 80% usable DoD, 20% reserve, 42.624 Wh mission → eco 27.0 W/94.7 min, nominal 41.9 W/61.0 min, high 55.9 W/45.8 min; 72 h standby 0.12 W/8.64 Wh; sensor-node ER14505-class 30-day budget 0.36 Wh of 6.048 Wh usable; peak motor 216 W → ~10.6 A total < 30 A BMS peak; thermal area 0.22 m², h 14.5 W/m²K, R 0.313 K/W, rise 8.5/13.1/17.5 K; hot-ambient conflict flagged as OA-01/RISK-025.
- [Architecture traceability](02-architecture/traceability/architecture_traceability.md) and [36-component CSV](02-architecture/traceability/component_traceability.csv): all 36 SYS, 33 SWR, and 23 SAF allocated; 0 orphan requirements; SWR/SAF allocations consistent with P1 parent links.
- [PDR checklist](02-architecture/pdr/pdr_checklist.md): 14 deliverable checks PASS with self-assessment caveat; 8 safety-boundary checks; open actions OA-01 (thermal/requirement overlap), OA-02 (mass confirmation), OA-03 (3D kinematics/CAD/FEA/gait), OA-04 (external verification campaign).
- [Risk register](00-program-management/risk-register/risk_register.md) expanded from 24 to 28 risks (RISK-025 hot-ambient thermal, RISK-026 aggressive mass allocation, RISK-027 kinematic workspace/gait not simulated, RISK-028 dual-processor IPC/timing and module selection) with P2 review record and updated statuses.
- Validator: `11-configuration-and-toolchain/scripts/validate_architecture.py` (stdlib-only) checking P2 docs/sections, placement-gate linear release chain and all 11 interlocks, mission handoff guard, gait stance/tripod invariants, component traceability and P1 parent consistency, ICD endpoints/timeouts/`LATCH_PULSE`, EMC methods/statuses/no-compliance statement, budget recomputation (mass, payload fraction, kinematics, endurance/reserve, standby, sensor-node, peak current, thermal), DFM/PDR content, and forbidden backticked identifiers in P2 markdown.
- Tests: 12 new tests (`test_architecture.py`) covering clean validation and negative cases (second release path, missing interlock, pulse limits/arm-switch global, mission handoff guard, gait stance/tripod, alternate latch actuator, EMC compliance claim/missing method, budget violations, uncovered SAF, forbidden identifier); total suite 26 tests. `test_baseline.py` updated intentionally for 28 risks and P0–P2 complete.
- Roadmap, acceptance criteria, Makefile `validate`, CI workflow (`stage-2-02-ci.yml`), `02-architecture/README.md`, project README, and Stage 2 README updated for P2; P2 evidence summary added.

### Verification executed (P2)

- `validate_architecture.py`: PASS.
- `validate_traceability.py`: PASS.
- `validate_baseline.py`: PASS.
- `pytest`: 26 passed (14 P0/P1 + 12 P2).
- `ruff` and `mypy --strict`: PASS.

### Not executed (P2)

No CAD/STL, FEA, 3D gait/knee/actuator simulation, firmware build, target/HIL, bench, environmental chamber, EMC chamber, drop, payload-release, endurance, or field test was executed. P2 is architecture, hand calculations, and inspection only. No certification, MIL-STD compliance, or production-readiness claim is made. Open actions OA-01…OA-04 carry into P3/P4.

## [P0/P1] — 2026-12-18

### Added — P0 programme baseline

- Project skeleton with phase directories `00`–`14` and a `Makefile` entry point.
- `11-configuration-and-toolchain/scripts/check_toolchain.py`: dependency-free capability probe covering runtime, build, analysis, embedded, mechanical CAD, additive manufacturing, electronics, middleware, simulation, model-based, and verification tools plus Python packages. Missing optional tools are recorded honestly.
- Toolchain verification report (Markdown + JSON) generation and toolchain tests.
- `.github/workflows/stage-2-02-ci.yml`: Python 3.10/3.11/3.12 toolchain probe, validators, and test suite.
- [Roadmap](00-program-management/roadmap/roadmap.md) P0–P12 with V-model gates, TRL planning estimates, and exit criteria.
- [Risk register](00-program-management/risk-register/risk_register.md) with 24 open risks (locomotion, mass, payload, energy, EMC, localization, security, manufacturing, verification, regulatory, human factors, supply chain).
- [ADR-0001](00-program-management/decisions/ADR-0001-product-scope-and-safety-boundary.md): civil/industrial marker robot scope and safety boundary; excludes mines, explosives, pyrotechnics, hidden injury-causing debris, weapons, effectors, targeting, engagement, covert placement, and a second release path.

### Added — P1 requirements baseline

- [CONOPS](01-requirements/conops/conops.md): five operational scenarios, operational domain, roles and authority (HITL/HOTL), normal mission flow, placement/failsafe concept, external interfaces, assumptions and limitations.
- [System requirements](01-requirements/system-requirements/system_requirements.md): 36 requirements in 8 categories (MEC, PWR, AVN, AUT, COM, ENV, PAY, OPS) with verification methods.
- [Software requirements](01-requirements/software-requirements/software_requirements.md): 33 requirements with parent SYS links and verification methods.
- [Safety requirements](01-requirements/safety-requirements/safety_requirements.md): 23 requirements with parent SYS links and verification methods.
- [Traceability matrix](00-program-management/traceability/traceability_matrix.csv): 36 SYS rows, 79 SYS→SWR links, 55 SYS→SAF links; every SYS linked to at least one SWR and one SAF.
- [Acceptance criteria](01-requirements/acceptance-criteria/acceptance_criteria.md): verification levels, phase-gate criteria P0–P12, and quantitative baseline thresholds.
- [V-model gates](01-requirements/v-model/v_model_gates.md): SRR/PDR/CDR/TRR/PRR definitions and TRL progression.
- [ADR-0002](00-program-management/decisions/ADR-0002-visible-recoverable-marker-payload.md): visible recoverable marker payload, non-pyrotechnic mechanism, single fail-closed placement gate, physical interlock, one-marker-per-release latch-out, recovery, and no covert operation.
- [Industrial manufacturing and 3D-printing strategy](00-program-management/manufacturing/industrial_manufacturing_strategy.md): process tree, material/process matrix, metal manufacturing (7075-T6 CNC, turning, sheet, DMLS/SLM, CFRP), polymer/additive rules, print-profile plan, CAD-as-code/STL plan for P3, electronics, assembly/calibration/acceptance, quality/traceability, and scale-up limitations.
- Validators: `validate_traceability.py` (ID/parent consistency, orphan detection, verification codes) and `validate_baseline.py` (required documents/directories, boundary phrases, forbidden identifier tokens, requirement counts, phase rows).
- Tests: 14 tests across toolchain, traceability, and baseline/boundary validation.

### Verification executed

- Toolchain probe: required tools PASS; optional gaps recorded.
- Traceability validator: PASS.
- Baseline/boundary validator: PASS.
- `pytest`: 14 tests passed.

### Not executed

No CAD/STL generation, structural or kinematic simulation, C firmware build, robotics simulation, HIL, environmental, EMC, drop, payload-release, endurance, or field test. These are planned for P2–P12 and external partners. No certification, qualification, or production-readiness claim is made.
