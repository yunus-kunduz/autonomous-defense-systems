# P3 Payload Retention and Release Report

- **Baseline:** P3-RevA (2026-12-18)
- **Implementation:** [`../analysis/run_p3_analysis.py`](../analysis/run_p3_analysis.py) → `analyze_payload`; results in [`../data/p3_analysis_results.json`](../data/p3_analysis_results.json) → `payload_retention_release`; design data in [`../data/design_parameters.json`](../data/design_parameters.json) → `payload`
- **Scope:** Normally-closed latch, single-cell release gate, bounded spring ejection, orientation-independent exit, recoil, stored-energy limit, marker/sensor-node cell interface. Closed-form/energy analysis only; no dynamic simulation, shock rig, vibration table, or release test was executed.

## 1. Architecture and safety boundary

- **Payload:** 8 cells nominal (4 markers + 4 sensor nodes; range 6–12). Each cell is keyed and individually identified; the robot does not carry any energetic material, pyrotechnic actuator, or hidden metal debris. The payload remains visible, recoverable, blunt, non-hazardous, and removable by hand with a simple tool.
- **Normally-closed latch:** each cell has two Ø2 mm pawl pins on a spring-return lever engaging a slot in the cell wall; the 0.35 N return spring holds the latch closed when unpowered. A cell cannot leave the cassette unless the lever is pulled clear by its dedicated micro-solenoid against return spring + friction.
- **Single placement gate:** release is possible only through `SM-PG-001` (`SAFE_LOCKED → ARM_REQUESTED → ARMED → APPROVAL_PENDING → RELEASE_READY → RELEASED`). `RELEASE_READY` requires all 11 release interlocks; `RELEASED` requires one-hot single-cell selection, physical arm switch armed, and single-cell release confirmation. Latch-out requires re-arming; no global transition enters release states; no second release path, test mode, or debug command can assert the latch rail. The latch rail is hardware-ANDed from the physical arm switch and MCU `LATCH_ENABLE`.
- **Bounded pulse:** one cell per command, ≤ 0.5 A, ≤ 1.0 s, 5 V nominal rail; the max electrical pulse energy is 5 × 0.5 × 1.0 = **2.5 J** (rail-limited), while the mechanical stored energy in the marker and cassette springs is ≤ **0.05 J**.
- **Release confirmation:** the cell presence sensor must confirm removal of exactly the selected cell within **2.0 s** (fixed at P3, equal to the P2 maximum target ≤ 2.0 s); otherwise the gate goes to `DENIED`/`FAULT_LOCKED`, latch-out is set, and re-arm is required.

## 2. Retention under shock and vibration

Worst-case cell mass is the sensor-node allocation **60.5 g** (BOM 60.35 g; nominal cell 56.25 g). Two pawl pins, each Ø2.0 mm with nominal 1.2 mm protrusion into the cell slot, give shear area:

A_s = 2 × 1.2 mm × 2.0 mm = **4.8 mm²** (minimum protrusion 0.8 mm → 3.2 mm²).

POM-equivalent pawl shear strength = **50 MPa** (conservative; PA-CF prototype uses the same allowable).

| Load case | Force on cell | Latch capacity | Safety factor | Criterion | Result |
| :--- | ---: | ---: | ---: | :---: | :--- |
| 30 g shock | 0.0605 × 30 × 9.81 = **17.81 N** | 4.8 × 50 = **240 N** | **13.48** | ≥ 2.0 | PASS |
| 30 g shock at minimum protrusion | 17.81 N | 3.2 × 50 = 160 N | 8.98 | ≥ 2.0 | PASS |
| 10 g rms vibration | 0.0605 × 10 × 9.81 = **5.94 N** | 240 N | **40.44** | ≥ 2.0 | PASS |
| Inverted static (1 g) | 0.0605 × 9.81 = 0.59 N | 240 N | 405 | ≥ 2.0 | PASS |

The latch capacity is not the limiting factor; the weak links are the lever pivot and micro-solenoid/return-spring release force. Shock load is assumed quasi-static along the worst axis (cell axis); rotational amplification, repeated shock, cell-slot wear, and pawl pin bending are not modelled. Vibration rattle/ratcheting of the lever is prevented only by the return spring preload (0.35 N) and positive spring-closed geometry; a vibration test is required (OA-04).

## 3. Actuation and release force margin

| Item | Value |
| :--- | ---: |
| Solenoid force at 1.5 mm stroke | 0.90 N |
| Return spring force (closing) | 0.35 N |
| Latch friction (pivot + slot + guide) | 0.15 N |
| Net actuation force available to pull latch clear | **0.40 N** |
| Opposing load (return + friction) | 0.50 N |
| Margin ratio (net / opposing) | **0.80 (80 %)** |
| Electrical pulse energy max | 2.5 J (5 V × 0.5 A × 1.0 s) |
| Single release confirmation timeout | 2.0 s |

The 0.40 N net margin is 80 % of the closing load — adequate analytically but small in absolute terms; any increase in return spring, cell-slot friction (dust, ice, tolerance stack), or solenoid thermal derating can prevent release. Release force must be measured over temperature and contamination at P9, and return spring/friction budgets confirmed with supplier solenoid curves at CDR (OA-04, RISK-004). The solenoid is low-power and non-pyrotechnic; no stored chemical/electrical energy beyond the bounded rail pulse is present.

## 4. Stored energy and zero-launch release

| Energy store | Energy | Location / role |
| :--- | ---: | :--- |
| Cell guide ejection spring | 0.020 J | Cassette guide; pushes cell out over 25 mm stroke (average force 0.80 N) |
| Marker hinge spring | 0.030 J | Internal to marker; deploys mast after cell clears cassette; does not react against robot body |
| **Total stored per marker** | **0.050 J** | Equals the 0.05 J per-marker limit in ADR-0002 (PASS) |

**Worst-case inverted orientation:** cell must be pushed upward 25 mm against gravity plus guide friction (μ = 0.2):

- Gravity potential = 0.0605 × 9.81 × 0.025 = **0.01484 J**.
- Friction work = 0.2 × 0.0605 × 9.81 × 0.025 = **0.00297 J**.
- Residual kinetic energy after 25 mm = 0.020 − 0.01484 − 0.00297 = **0.00219 J** → exit speed √(2 × 0.00219 / 0.0605) = **0.269 m/s** (0.186 s over 25 mm at the linearised net force of 0.088 N).
- Nominal horizontal case: net force 0.80 − 0.1185 = 0.68 N → exit speed **0.750 m/s** in **0.067 s**.

Both cases exit within the 2.0 s confirmation timeout, so release does not depend on body orientation. The 0.269 m/s exit speed (inverted) is the design maximum and is a gentle push, not a launch; the cell retains the marker's blunt geometry and low mass. If friction rises above 0.2 or the guide spring relaxes below 0.02 J, the inverted residual approaches zero (at μ ≈ 0.6 the cell would stall upside-down), so spring preload tolerance and guide cleanliness are retention/release critical items. The hinge spring deploys the mast after exit and is accounted in the marker energy limit but not in the ejection energy balance.

**Recoil:** guide spring impulse on the cell is √(2 m E) = √(2 × 0.0605 × 0.02) = **0.0492 kg·m/s**; equal and opposite impulse on the 1.982 kg robot gives **Δv = 0.0248 m/s** (within the ≤ 0.05 m/s zero-launch-recoil screen). There is no active launch, no reaction against the ground, and the robot remains in its tripod stance during placing; the small recoil is absorbed by the stability margin (36.7 mm flat) and joint compliance. "Zero-recoil" is therefore satisfied as no energetic launch and negligible body recoil, not literally zero momentum exchange. The marker's internal hinge spring releases after the cell is free and produces no impulse on the robot.

## 5. Single-cell release, latch-out, and recovery

- Only the selected cell's solenoid is energised (`one-hot` decoder in hardware/software); the other seven latch levers remain spring-closed.
- Release confirmation compares the selected cell's presence sensor transition while all other cells remain present; any mismatch (two cells lost, wrong cell lost, no transition within 2.0 s) denies the release, sets latch-out/fault, and requires re-arm.
- After `RELEASED`, the gate must return to `SAFE_LOCKED` and a fresh `ARM_REQUESTED` is required before another placement. A failed cell remains physically retained by the closed latch and is indicated on HMI for service/recovery.
- **Recovery:** the placed marker stands 235 mm nominal (234.1 mm minimum) with a high-visibility base/mast and retro-reflective band, an ID label, and blunt edges; it can be pulled by hand or with a simple hand tool. The sensor node is similarly keyed and hand-removable. Recovery does not require tools that touch the robot's latch or safety interlocks.

## 6. Cell interface and tolerances

- Sensor-node cell bore: Ø14.70 ± 0.05 mm reamed, cell Ø14.50 ± 0.10 mm → diametral clearance **0.05–0.35 mm** worst case (nominal 0.20 mm; see `TOL-003`). Minimum clearance has zero margin; a 0.02 J guide spring provides 0.80 N nominal average force, so adequate at 0.05 mm but sensitive to contamination and cell diameter variation.
- Latch pawl protrusion: 1.2 mm nominal, worst case 0.8–1.6 mm (`TOL-005`), against a 0.6 mm minimum and 1.8 mm slot limit.
- Cell envelope 150 × 30 × 16 mm, keyed to prevent rotation; the cassette frame is 156 × 126 mm with 4 × 2 stacked bays (2 layers × 4 bays).
- Cell guide and latch lever are PA-CF printed prototypes with POM injection-moulded production intent; the POM shear strength, UV/creep, and friction coefficient are material assumptions to be validated (OA-07).

## 7. Limitations and planned verification

- All retention, force, energy, and recoil values are closed-form analytical results, not measured. No shock, vibration, inverted-release, functional release, or endurance test has been executed.
- The 30 g shock and 10 g rms vibration levels come from the requirement; no measured mission vibration spectrum exists.
- Friction coefficient 0.2 and return spring 0.35 N are design assumptions; release force margin (0.40 N) and inverted exit residual (0.0022 J) are the most sensitive items.
- P9/P12 test cards shall cover: retention (30 g shock, 10 g rms, 6 axes), release force/timing across −20…+55 °C (OA-01 boundary), inverted/horizontal/vertical orientation release, single-cell one-hot confirmation, latch-out/re-arm, spring energy verification (≤ 0.05 J), and 100-cycle latch life. All physical retention/release tests remain **NOT_EXECUTED** (not executed) at P3.
