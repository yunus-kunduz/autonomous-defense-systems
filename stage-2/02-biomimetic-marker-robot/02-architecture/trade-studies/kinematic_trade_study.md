# Kinematic Concept and Trade Studies (P2)

- **Baseline:** P2 (2026-12-18)
- **Status:** Analytical trade study (verification level A); no simulation, CAD, or hardware test executed
- **Related:** [Mechanical architecture](../mechanical-architecture/mechanical_architecture.md), [ADR-0003](../../00-program-management/decisions/ADR-0003-architecture-baseline-and-safety-partition.md)

## 1. Kinematic configuration trade study

### 1.1 Criteria and weights

| Criterion | Weight | Rationale |
| :--- | :--- | :--- |
| Static stability on uneven/rubble terrain | 0.20 | Primary civil terrain requirement; statically stable stance is mandatory |
| Obstacle/step capability (100 mm) | 0.15 | SYS-MEC-003 |
| Narrow-passage manoeuvrability (250 mm) | 0.10 | SYS-MEC-003 |
| Payload capacity and stability (20–30%) | 0.15 | 0.45 kg payload target, stable placement stance |
| Actuator/control simplicity (fewer DOF = higher) | 0.10 | Cost, mass, software effort |
| Power/endurance efficiency | 0.10 | 45–90 min endurance target |
| Manufacturing cost/parts count | 0.10 | Industrial manufacturability |
| Stationary placement stance stability | 0.10 | Placement tolerance ≤ 0.15 m, stable 6-foot or 4-foot stance |

Scores are 1 (poor) to 5 (excellent). Weights sum to 1.00.

### 1.2 Alternatives and weighted scores

| Alternative | Stability | Step | Narrow | Payload | Simplicity | Efficiency | Cost | Placement stance | Weighted total |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Hexapod 6 × 3 DOF (baseline)** | 5 | 5 | 4 | 5 | 2 | 3 | 2 | 5 | **4.10** |
| Quadruped 4 × 3 DOF | 3 | 4 | 4 | 3 | 4 | 3 | 4 | 2 | **3.35** |
| Wheel-leg hybrid (4 × 3 DOF + wheels) | 2 | 3 | 3 | 3 | 3 | 4 | 3 | 2 | **2.80** |

**Decision:** retain the hexapod baseline. It dominates on static stability, step capability, payload stability, and stationary placement stance, which are the highest-weight drivers. Quadruped and wheel-leg alternatives score better on actuator count/simplicity and cost, but cannot meet static stability and placement-stance requirements with the same confidence at this scale. The result is sensitive to the stability and step weights; P3 gait simulation must validate the gait and foot placement assumptions before CDR.

### 1.3 Baseline kinematics

- 6 legs × 3 DOF = 18 actuated joints; alternating tripod gait: tripod A = {FL, RL, MR}, tripod B = {FR, RR, ML}.
- Coxa axis height H = 105 mm, femur L2 = 110 mm, tibia L3 = 145 mm, nominal stance radius R = 155 mm, stroke S = 100 mm, gait period T = 0.6 s.
- Planar reach: `d = sqrt(r^2 + (H − z)^2)`; knee interior angle `acos((L2^2 + L3^2 − d^2)/(2·L2·L3))`.
- Reach check: neutral 187.2 mm (73.4% of 255 mm max), far stroke 230.3 mm (90.3%), near stroke 148.5 mm (58.2%), 110 mm step lift 155.1 mm (60.8%), toe lift 100 mm at r = 120 mm → 120.1 mm (47.1%). All below the 95% reach-utilisation limit; far stroke is the tightest case.
- Static margin: tripod support triangle inradius = R/2 = 77.5 mm; minus 20 mm worst-case CoM offset = 57.5 mm, above the 30 mm minimum by 27.5 mm.
- Nominal speed: 2 × 0.100 m / 0.6 s = 0.333 m/s (≥ 0.3 m/s); 0.6 m/s at T = 0.333 s (configured maximum).

### 1.4 Verification and limitations

This is an analytical 2D per-leg workspace and static-geometry check. It does not model full 3D body pose, foot slip, dynamic loads, actuator dynamics, singularities, self-collision, or terrain contact. P3 must build a kinematic/gait reference model and static-stability analysis; P6 must run terrain-adaptive gait simulations; P9 must verify on hardware. No gait simulation has been executed in P2.

## 2. Payload latch actuator trade study

### 2.1 Criteria and weights

| Criterion | Weight |
| :--- | :--- |
| Fail-safe locked when de-energised | 0.20 |
| Retention under 10 g rms / 30 g shock | 0.20 |
| Release energy/power | 0.10 |
| Mass and volume | 0.10 |
| Release repeatability / orientation independence | 0.15 |
| Simplicity and manufacturability | 0.10 |
| Safety auditability (low stored energy, non-pyrotechnic) | 0.10 |
| Serviceability and reversibility | 0.05 |

### 2.2 Options and weighted scores

| Option | Fail-safe | Retention | Energy | Mass | Repeatability | Simplicity | Auditability | Service | Weighted total |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **A: Normally-closed spring latch + low-power electromagnetic actuator (baseline)** | 5 | 4 | 4 | 4 | 4 | 4 | 5 | 4 | **4.30** |
| B: Low-energy shape-memory-alloy trigger + spring return | 4 | 4 | 3 | 5 | 3 | 3 | 4 | 3 | **3.70** |
| C: DC motor + self-locking leadscrew/cam latch | 4 | 5 | 4 | 3 | 5 | 3 | 4 | 4 | **4.15** |
| D: Bistable latching solenoid | 3 | 4 | 5 | 4 | 4 | 4 | 3 | 3 | **3.80** |

**Decision:** option A. It is fail-safe closed when de-energised, uses a bounded low-power pulse (≤ 1.0 s, ≤ 0.5 A per selected cell), is straightforward to audit for low stored energy and non-pyrotechnic safety, and avoids the continuous holding current or complex mechanics of the alternatives. Option C is a credible runner-up; if P3 retention or repeatability testing shows option A is insufficient, option C may be adopted through change control and a new trade study. Option B remains an alternative only; no shape-memory-alloy actuator is selected in the P2 baseline. No option uses pyrotechnic, explosive, or incendiary energy.

## 3. Processor architecture trade study

### 3.1 Criteria and weights

| Criterion | Weight |
| :--- | :--- |
| Safety isolation / actuator authority containment | 0.25 |
| Perception/SLAM compute capability | 0.20 |
| Real-time determinism | 0.15 |
| Power/thermal fit in sealed 2 kg envelope | 0.15 |
| Development and verification effort | 0.10 |
| Cost and supply resilience | 0.10 |
| Security attack-surface containment | 0.05 |

### 3.2 Options and weighted scores

| Option | Safety isolation | Perception | Determinism | Power/thermal | Effort | Cost/supply | Security | Weighted total |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **A: Dual STM32H7 + Jetson Orin Nano / i.MX8 (baseline)** | 5 | 5 | 5 | 3 | 3 | 3 | 5 | **4.30** |
| B: Single application SoC with RT Linux | 2 | 5 | 2 | 4 | 4 | 5 | 2 | **3.40** |
| C: Single high-end MCU only | 5 | 2 | 5 | 5 | 4 | 5 | 4 | **4.25** |

**Decision:** option A. Safety isolation, perception capability, determinism, and attack-surface containment dominate; the model correctly penalises the SoC-only option B for weak safety isolation and determinism. Option C (single MCU) is close on score but cannot meet the perception/SLAM compute requirement; it remains a fallback only if the SoC thermal/power envelope proves infeasible in P3/P4, which would require a requirement reassessment. The dual-processor split is fixed in ADR-0003: the MCU owns all actuator and payload authority, and the SoC is advisory only.

## 4. Decision summary

| Decision | Selected | Main alternative | Key evidence | Follow-up |
| :--- | :--- | :--- | :--- | :--- |
| Kinematic baseline | Hexapod 6 × 3 DOF | Quadruped 4 × 3 DOF (3.35) | Weighted score 4.10; 120 mm stroke and tripod stability | P3 gait/kinematics model and FEA |
| Payload latch actuator | Normally-closed spring latch + electromagnetic actuator | DC motor + self-locking leadscrew/cam (4.15) | Weighted score 4.30; fail-safe closed; low stored energy | P3 retention/release analysis; P8/P9 tests |
| Processor partition | Dual MCU + application SoC | Single high-end MCU (4.25) | Weighted score 4.30; safety isolation and compute | P4 thermal/power validation; P5 partition build |

All scores and weights are engineering-judgement inputs recorded for review; a sensitivity check changing stability/step weights or safety-isolation weight could alter the ranking, so the PDR records these as accepted baseline decisions with P3 validation actions.
