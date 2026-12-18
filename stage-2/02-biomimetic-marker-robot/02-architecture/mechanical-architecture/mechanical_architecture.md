# Mechanical Architecture (P2 / PDR)

- **Baseline:** P2 (2026-12-18)
- **Status:** Preliminary mechanical concept and allocation; CAD, FEA, tolerance stack, and prototype tests are P3/P9 work
- **Related:** [System architecture](../system-architecture/system_architecture.md), [Kinematic trade study](../trade-studies/kinematic_trade_study.md), [Preliminary budgets](../budgets/preliminary_budgets.md), [DFM/DFA plan](../dfm-dfa/dfm_dfa_plan.md)

## 1. Concept summary

The mechanical baseline is a **sealed 6 × 3-DOF hexapod** with a rigid central chassis, six identical leg modules, a bottom-accessible payload cassette for 8 nominal cells (6–12 supported), and a high-visibility recoverable marker/sensor-node payload. The stowed body envelope is allocated 300 × 250 × 180 mm (SYS-MEC-002), with 60 mm nominal ground clearance (requirement ≥ 40 mm). Load-bearing parts are 7075-T6 aluminium (CNC-machined chassis, coxa brackets, payload frame) and carbon-fibre tube/plate (leg links, covers where appropriate); sealing, feet, markers, and some covers use engineering polymers and 3D-printed parts.

The machine is unarmed and civil/industrial. It carries no explosive, incendiary, pyrotechnic, or energetic material, and no hidden or injury-causing metal debris. The payload is visible, blunt, and hand-tool recoverable.

## 2. Coordinate system and kinematic geometry

Body frame origin at the chassis geometric centre at ground level; +X forward, +Y left, +Z up. Coxa axes lie on a 105 mm-high plane; each leg is mounted at 60° spacing around the chassis with a radial offset from the body centre to the coxa axis. The planar leg chain uses a coxa yaw joint, a femur pitch joint, and a tibia pitch joint.

| Parameter | Symbol | Value | Basis |
| :--- | :--- | :--- | :--- |
| Legs / DOF per leg | — | 6 / 3 (18 total) | SYS-MEC-001 |
| Coxa axis height above ground | H | 105 mm | Nominal body posture |
| Femur link length (hip-to-knee) | L2 | 110 mm | Kinematic iteration |
| Tibia link length (knee-to-foot) | L3 | 145 mm | Kinematic iteration |
| Maximum planar reach | Lmax | 255 mm | L2 + L3 |
| Minimum planar reach | Lmin | 35 mm | |L3 − L2| |
| Nominal foot stance radius from body centre | R | 155 mm | Tripod support geometry |
| Stroke per stance phase | S | 100 mm | 0.333 m/s at 0.6 s cycle |
| Gait period (baseline) | T | 0.6 s | 100 mm stride per half-cycle |
| Nominal ground clearance | — | 60 mm | Requirement ≥ 40 mm |
| Foot circle (walking footprint) | — | 310 mm diameter | Legs extend beyond stowed body |
| Maximum CoM offset assumption | — | 20 mm | Payload/camera/asymmetry allowance |
| Minimum static stability margin | — | 30 mm | Requirement allocation |

Planar leg reach for a foot at radius `r` and height `z` above ground is `d = sqrt(r^2 + (H − z)^2)` for the hip at height H. Joint angles follow the standard two-link inverse kinematics; the knee interior angle is `acos((L2^2 + L3^2 − d^2) / (2·L2·L3))`.

### 2.1 Preliminary workspace check (analysis only)

| Foot posture | r (mm) | z (mm) | d (mm) | Reach utilisation d/Lmax | Knee interior angle |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Neutral stance | 155 | 0 | 187.2 | 73.4% | 93.5° |
| Far stroke limit | 205 | 0 | 230.3 | 90.3% | 128.7° |
| Near stroke limit | 105 | 0 | 148.5 | 58.2% | 69.7° |
| Step lift (body at nominal height) | 155 | 110 | 155.1 | 60.8% | 73.5° |
| Toe lift near body | 120 | 100 | 120.1 | 47.1% | 54.1° |

All checked postures stay below the 95% maximum reach-utilisation allocation. The far-stroke case (90.3%) has limited margin, so P3 must verify 3D workspace, singularities, joint limits, self-collision, and the full gait cycle. The analysis here is planar per-leg geometry only; it is not a gait simulation.

### 2.2 Static stability

With feet on a 155 mm radius circle, the support triangle of the alternating tripod has an inradius of R/2 = 77.5 mm. A 20 mm worst-case CoM offset reduces the static margin to 57.5 mm, which remains above the 30 mm allocation by 27.5 mm. During a swing the support polygon is one tripod triangle; the gait state machine forbids starting a swing unless at least three legs are in valid stance and the static-margin monitor is satisfied.

### 2.3 Speed and stride

With a 100 mm foot stroke per half-cycle and a 0.6 s gait period, nominal speed is 2 × 0.100 m / 0.6 s = 0.333 m/s, meeting the ≥ 0.3 m/s requirement. A 0.333 s period gives 0.60 m/s, the configured maximum. Higher speeds require larger stride or faster joint rates and are limited by static stability and actuator torque; no speed above 0.6 m/s is permitted by configuration.

## 3. Leg module and actuation

Each leg module contains three actuator-gearbox-encoder units, a coxa bracket, a femur link, a tibia link, sealed bearings, a compliant foot with contact/force sensing, and a leg controller board. The baseline actuator is a coreless BLDC motor with a planetary gearbox and magnetic encoder, controlled over CAN-FD at 200 Hz by the MCU.

Preliminary sizing targets (to be confirmed in P3):

- Static load per leg in a 3-leg stance: 2.0 kg × 9.81 / 3 ≈ 6.5 N vertical; dynamic and CoM-offset load cases increase this several-fold.
- Knee torque target: ≥ 3.0 N·m peak and ≥ 1.2 N·m continuous per joint, assuming a worst-case ~20–30 N foot load with a ~0.10–0.15 m effective moment arm.
- Joint position/velocity/current/temperature limits enforced by `CMP-MOTOR`; joint range allocation with mechanical hard stops; back-drivability or dynamic braking strategy defined in P5 firmware.
- Sealing: IP67 rotary shaft seals or sealed bearing cavities, gasketed covers, breather membrane, drain-free geometry, and mud/sand exclusion at the foot and knee.

Mass allocation is 25 g per actuator × 18 = 0.45 kg, which is aggressive for 3 N·m-class actuators with gearboxes and encoders. P3 supplier selection and torque/mass measurement are required; if the allocation cannot be met, P3 must trade actuator torque, gear ratio, leg length, and body mass under change control (RISK-003, RISK-026).

## 4. Structure, materials, and sealing

| Subassembly | Material / process | Notes |
| :--- | :--- | :--- |
| Primary chassis / electronics tray / payload frame | 7075-T6 aluminium, CNC-machined, hard-anodised | High stiffness, heat spreader, tapped inserts; wall thickness and pocketing confirmed in P3 FEA |
| Leg links and coxa brackets | 7075-T6 machined brackets + carbon-fibre tube/plate links | Carbon tubes in compression/bending, aluminium end fittings, galvanic isolation |
| Covers / electronics lid | 7075-T6 or glass-filled polymer with gasket | Shielded/sealed enclosure; bonded seams where service access is not needed |
| Feet | Compliant PU/TPU overmould or replaceable pad | High friction, blunt geometry, no sharp edges; contact sensor integration |
| Seals, gaskets, breather | Silicone/EPDM O-rings, ePTFE breather membrane | IP67 with pressure equalisation; seal service procedure in P3 |
| Fasteners | Stainless or plated steel, positive-locking (Nord-Lock/washers, threadlocker, safety wire where practical) | Vibration/shock retention, torque spec, witness marks |
| Payload cell latch parts | Engineering polymer (POM/PA) + stainless spring and latch pin | Low friction, non-sparking, corrosion-resistant; no energetic materials |
| Markers / sensor-node housings | High-visibility orange polymer, retro-reflective tape, moulded/printed body | Blunt, UV-stable, recyclable/recoverable, unique visible ID |

Impact and drop: SYS-MEC-004 requires survival of a 0.5 m drop onto a rigid surface in six orientations and ten consecutive cycles without loss of function, loose fasteners, or injury-causing debris. The architecture uses a rigid chassis with compliant feet and bumper geometry, positive-locked fasteners, strain-relieved harnesses, and impact-tolerant payload latches. The 30 g shock retention load on a 56 g marker cell is 16.5 N per cell; latches and cassette guides are sized with margin above this load (target ≥ 2× retention factor, verified in P3/P9).

## 5. Payload cassette and markers

### 5.1 Cassette

The cassette holds **8 cells nominal (6–12 supported)** arranged around the bottom/forward payload bay, with a total payload allocation of 0.45 kg (22.5% of 2.0 kg; 56 g average per cell at 8 cells). Each cell has:

- a unique 64-bit ID (1-Wire/NFC) and type flag (marker or sensor node);
- optical/Hall presence sensing and a lock microswitch or magnetic lock sensor;
- a normally-closed spring-biased latch: the spring holds the latch closed; energising the low-power electromagnetic actuator retracts it for a bounded pulse (≤ 1.0 s, ≤ 0.5 A at the selected cell) to release the cell; de-energising returns the latch to closed;
- a one-hot driver line from the payload board; no two cells can be commanded at once;
- mechanical guides and a low-energy guide spring (stored energy per cell ≤ 0.02 J) so the cell can clear the cassette in any body orientation without launching. At a 56 g cell mass, 0.02 J limits marker exit speed to about 0.85 m/s and body recoil impulse to about 0.048 kg·m/s (~0.024 m/s on a 2 kg robot), reacted through the stance legs. No pyrotechnic, explosive, or high-energy spring is used.

Bay closure is sensed, and the latch rail is hardware-gated by the physical key/guard arm switch. Opening the bay or removing a cell outside the single placement gate enters a locked fault and requires service reset.

### 5.2 Marker and sensor-node concept

Each marker is stored flat in its cell and deploys to a visible upright form when released. The baseline concept is a **folded two-section marker**:

- folded envelope allocated ≤ 150 × 30 × 16 mm, fitting the 300 × 250 × 180 mm chassis and the cassette cell;
- a blunt 45–55 mm base plate and lower section ≈ 100 mm plus an upper section ≈ 120–140 mm joined by a bounded hinge spring, giving a standing height of **≥ 220–240 mm** above ground (requirement ≥ 200 mm);
- high-visibility orange body and/or retro-reflective band, a unique visible ID label/QR/engraved serial, no sharp points, no explosive/incendiary/pyrotechnic content;
- total hinge/guide stored energy per marker ≤ 0.05 J, so deployment cannot launch the marker or produce hazardous fragments;
- recoverable by hand: the operator or robot locates the ID and removes the marker with a simple hand tool; return-to-service inspection is documented.

The sensor-node variant uses the same cassette envelope and standing mast, with a sealed polymer housing, an industrial primary Li-SOCl2 cell (ER14505-class, 3.6 V, 2.4 Ah class) sized for ≥ 30 days standby, a low-power sensor/radio payload, and a visible ID/antenna mast. Exact hinge, base, and mast structures are P3 CAD work; the P2 architecture fixes the envelope, height, stored-energy bound, visibility, recoverability, and non-hazardous material constraints.

## 6. Mechanical interfaces

| Interface | Mating components | Control |
| :--- | :--- | :--- |
| Leg-to-chassis mount | HW-LEG ↔ HW-CHASSIS | 6 identical mounts at 60°, keyed dowel + positive-locked fasteners, sealed harness pass-through |
| Actuator-to-leg | HW-ACTUATORS ↔ HW-LEG | Output shaft, bearing preload, encoder zero mark, torque limit |
| Payload cassette-to-chassis | HW-PAYLOAD ↔ HW-CHASSIS | Guided drawer/bay, gasket, connector keying, bay-closed switch, service lock |
| Marker-cell seat | HW-MARKER ↔ HW-PAYLOAD | Cell envelope, ID tag location, presence/lock sensor flags, latch engagement |
| Electronics tray | HW-MCU, HW-SOC, HW-POWER, HW-RADIO, HW-SENSORS ↔ HW-CHASSIS | Thermal pads to chassis, standoffs, connector panel, antenna/ground plane clearance |
| E-stop and arm switch | HW-ESTOP, arm switch ↔ HW-CHASSIS/HW-PAYLOAD | Guarded, visible, reachable without tools; arm switch keyed and guarded |
| Battery bay | HW-BATT ↔ HW-CHASSIS | Replaceable pack, retention latch, sealed connector, NTC placement, thermal separation |
| Connector/service panel | all ↔ external | IP67 sealed data/power connectors, service USB-C/UART behind sealed cover, status LEDs and beeper |

Mechanical dimensions and tolerances are allocated, not final; P3 produces CAD-as-code, STL exports for printed parts, metal drawings, tolerance stack, and BOM.

## 7. Manufacturing and serviceability posture

The mechanical design follows the P1 industrial manufacturing strategy: 7075-T6 CNC machining for structural metal parts, carbon tube/plate cutting and bonding for leg links, engineering-polymer additive manufacturing (PA-CF/PETG/ASA-class) for prototypes and low-volume covers/guides, and production injection moulding or CNC for high-volume polymer parts after design freeze. Additive parts are oriented for strength, with test coupons, moisture/UV/creep considerations, and print profiles generated in P3. Fasteners and service items are standard and replaceable; the six leg modules are identical to reduce spare-part count; the payload cassette is a field-replaceable, serialised assembly.

Preliminary DFM/DFA rules and the process tree mapping are in [dfm_dfa_plan.md](../dfm-dfa/dfm_dfa_plan.md) and the P1 [industrial manufacturing strategy](../../00-program-management/manufacturing/industrial_manufacturing_strategy.md).

## 8. Open mechanical risks and P3 work

- **Mass:** 2.0 kg total with 18 actuators is the top mechanical risk (RISK-003/RISK-026). P3 CAD, FEA, and supplier data must confirm or rebalance the allocation.
- **Workspace:** far-stroke reach utilisation is 90.3%; P3 must verify the full 3D workspace, joint limits, and self-collision across terrain postures and the 100 mm step.
- **Payload release:** latch retention under 10 g rms / 30 g shock, zero-recoil release in any orientation, and marker deployment from the folded state require P3 analysis and P8/P9 tests (RISK-004).
- **Sealing and thermal:** IP67 shaft seals add friction and heat; the sealed chassis shares structural and thermal paths. P3/P4 must model seal drag, thermal resistance, and service seal replacement (RISK-015, RISK-025).
- **Not executed:** no CAD, STL, FEA, tolerance stack, drop test, vibration test, or payload-release test has been executed in P2.
