# P3 Kinematics and Gait Reference Model

- **Baseline:** P3-RevA (2026-12-18)
- **Implementation:** [`../analysis/run_p3_analysis.py`](../analysis/run_p3_analysis.py) (Python stdlib), inputs in [`../data/design_parameters.json`](../data/design_parameters.json), results in [`../data/p3_analysis_results.json`](../data/p3_analysis_results.json) → `kinematics_and_gait`
- **Evidence level:** Host analytical/reference simulation (executed). Not a physics-engine simulation, not bench data, not field data. No dynamics, friction, slip, compliance, or contact model is included.

## 1. Geometry and conventions

- Body frame: origin at chassis geometric centre at ground level; +X forward, +Y left, +Z up.
- Coxa yaw axes: radius Rc = 65 mm, height H = 105 mm. Leg azimuths α: FL 30°, FR −30°, ML 90°, MR −90°, RL 150°, RR −150°.
- Two-link sagittal chain: femur L2 = 110 mm, tibia L3 = 145 mm; Lmax = 255 mm, Lmin = 35 mm.
- Joint limits: coxa yaw ±45°, femur pitch −20…100°, tibia pitch −160…−30° (knee-up posture, tibia pitch negative).
- Nominal stance radius R = 200 mm (P3 supersedes the P2 planar 155 mm estimate after adding the 65 mm coxa offset and evaluating the full stride).
- Tripod gait: A = {FL, RL, MR}, B = {FR, RR, ML}; period T = 0.6 s; nominal stride S = 100 mm; swing lift 30 mm (max 40 mm); 240 samples/cycle; nominal speed v = 2S/T = 0.333 m/s (requirement ≥ 0.3 m/s; configured max 0.6 m/s → max stride 180 mm at T = 0.6 s).

### 1.1 Forward kinematics

For leg azimuth α and joint angles (ψ yaw, φ femur pitch, θ tibia pitch):

- Hip: (Rc cos α, Rc sin α, H); horizontal heading direction δ = α + ψ.
- Knee: hip + (L2 cos φ cos δ, L2 cos φ sin δ, L2 sin φ).
- Foot: hip + ((L2 cos φ + L3 cos θ) cos δ, (L2 cos φ + L3 cos θ) sin δ, L2 sin φ + L3 sin θ).

Note that yaw rotates the sagittal plane about the coxa axis while the knee and foot remain in the plane offset by Rc.

### 1.2 Inverse kinematics

Given target foot (x, y, z), relative horizontal offset (dx, dy) = (x − Rc cos α, y − Rc sin α), horizontal distance ρ = √(dx² + dy²), Δz = z − H and distance d = √(ρ² + Δz²). Then:

- Yaw ψ = wrap(atan2(dy, dx) − α).
- Hip-to-foot angle γ = atan2(Δz, ρ); cos β = (L2² + d² − L3²) / (2 L2 d); femur φ = γ + arccos(cos β) (knee-up branch).
- Knee position in-plane: (ρ_k, z_k) = (L2 cos φ, H + L2 sin φ); tibia θ = atan2(z − z_k, ρ − ρ_k).

Targets outside [Lmin, Lmax] are rejected. Joint-limit violations are recorded, not clipped.

## 2. Gait trajectory

Each tripod alternates stance and swing over half a cycle (T/2 = 0.3 s). For stance phase u ∈ [0, 1], the foot moves linearly in body coordinates from +S/2 to −S/2 in X at z = 0: x = x_nom + S/2 − S·u. For swing phase u ∈ [0, 1], x = x_nom − (S/2) cos(πu) and z = h_swing sin²(πu); y is held at y_nom. This reference trajectory has a velocity discontinuity at touchdown/lift-off; acceleration maxima are evaluated excluding the two boundary samples and are not used as actuator sizing values.

Static stability margin is the minimum signed distance from the CoM projection to the three edges of the stance-foot triangle, minimised over the full cycle and over 36 directions of a 20 mm CoM offset. A positive margin means the CoM projection lies inside the support triangle; the design target is **≥ 30 mm**.

## 3. Executed results — flat nominal gait

| Metric | Result | Target / limit | Status |
| :--- | :--- | :--- | :--- |
| Min static margin, 20 mm CoM offset, full cycle | **36.70 mm** | ≥ 30 mm | PASS |
| Min static margin, zero CoM offset | 56.70 mm | — | Reference |
| Min support triangle area | 51 961.5 mm² | > 0 | PASS |
| Max reach utilisation | **0.8174** (81.7 % of 255 mm) | ≤ 0.95 | PASS |
| Joint limits | All samples within limits | Limits in Section 1 | PASS |
| Joint ranges (deg) | Yaw −20.3…+20.3; femur +10.9…+35.6; tibia −93.0…−60.2 | ±45 / −20…100 / −160…−30 | PASS |
| Min leg-link clearance (sampled capsule-free segment distance) | **65.0 mm** | > 0 (no collision) | PASS |
| Max joint speed | Yaw 3.88 rad/s (37.0 rpm); femur 3.97 rad/s (37.9 rpm); tibia 3.46 rad/s (33.0 rpm) | Actuator target TBD | Reference |
| Max joint acceleration (boundary samples excluded) | Yaw 40.6; femur 78.1; tibia 45.3 rad/s² | Not a sizing value | Reference |
| Peak stance joint torque (16.4 N vertical + 20 % traction per stance leg, numerical Jacobian) | Yaw 0.443 N·m; femur **1.835 N·m**; tibia 1.564 N·m | P2 continuous target 1.2 N·m; peak target 3.0 N·m | **Peak 1.83 > 1.2 continuous target → OA-05** |
| Nominal speed | 0.3333 m/s | ≥ 0.3 m/s; max 0.6 m/s | PASS |

The torque estimate uses a static Jacobian |JᵀF| at each stance sample with a 20 % traction allowance; it excludes inertial acceleration, impact, friction, and actuator/gearbox losses. The peak 1.83 N·m exceeds the P2 1.2 N·m continuous target but is below the 3.0 N·m peak target. The actuator selection at CDR must provide ≥ 2.0 N·m continuous and ≥ 3.0 N·m peak within the 25 g allocation, or the gait duty/acceleration must be restricted (OA-05, RISK-026, RISK-027).

## 4. IK/FK grid, workspace and step posture

- IK/FK round-trip grid: 210 tested poses (radius 170–260 mm in 10 mm steps, height 0–120 mm in 20 mm steps, FL/ML/RR), **207 feasible** under joint limits, max round-trip error **6.5 × 10⁻¹⁴ mm**, max reach utilisation 0.8685.
- Step posture check for 100 mm step + 10 mm swing clearance:

| Pose | Coxa height | Max reach utilisation | Joint limits |
| :--- | :---: | :---: | :--- |
| Front pair on step, body nominal | 105 mm | 0.671 | OK |
| Front pair on step, body raised | 150 mm | 0.791 | OK |
| Front pair clear swing (+10 mm) | 150 mm | 0.791 | OK |

These are static posture feasibility checks for a 100 mm step; they do not constitute a dynamic step-climb simulation, foot-slip model, or 3 s timing demonstration (SYS-MEC-003, SYS-AUT-002 remain verification targets for P6/P9).

## 5. Slope gait and static stability

Slope model: body pitched parallel to a 20° slope, CoM 80 mm normal above the ground plane; the gravity projection shifts uphill/downhill by 80·tan(20°) = **29.12 mm** relative to the body origin. The same 20 mm CoM uncertainty is applied around the shifted projection. Negative/downhill shift is the worst case relative to the support triangle edge.

| Mode | Stride | Nominal speed | Min static margin | Target | Result |
| :--- | :---: | :---: | :---: | :---: | :--- |
| Standing on 20° slope | 0 (standing) | 0 | **54.78 mm** | ≥ 30 mm | PASS |
| Slope adapted stride | 40 mm | 0.133 m/s | **37.46 mm** | ≥ 30 mm | PASS |
| Slope full nominal stride | 100 mm | 0.333 m/s | **11.48 mm** | ≥ 30 mm | **FAIL — positive but below internal 30 mm margin** |

The full-stride slope margin is positive (the robot does not statically tip at nominal posture), but 11.5 mm is below the 30 mm internal design margin used for the flat gait and required by the P2 `SM-GAIT-001` static-margin threshold. Therefore **full-stride 100 mm walking at 20° slope is prohibited in the current baseline**. The gait controller (`GAIT_ADAPT`) must restrict stride to ≤ 40 mm on 20° slopes (measured margin 37.46 mm) or reduce the CoM shift via posture adaptation before P6 verification. Slope speed is then 0.133 m/s, below the 0.3 m/s flat nominal speed; whether slope speed or SYS-MEC-003/SYS-AUT-002 wording needs an ECR is tracked as **OA-06** (RISK-001, RISK-027). No 30 mm slope margin is claimed for the full-stride gait.

## 6. Interpretation and limitations

- The model is planar per leg with coxa yaw; body roll/pitch adaptation, terrain compliance, foot slip, friction cones, leg mass, actuator dynamics, and impact are not simulated.
- The static margin is geometric and assumes rigid feet on a flat support plane; a slope reduces the effective support polygon and shifts the gravity projection as modelled. It is not a dynamic stability (ZMP/CoP) analysis.
- Joint speed/acceleration values come from finite differences of the reference trajectory; accelerations at touchdown/lift-off are discontinuous and excluded. Peak torque is a static Jacobian estimate, not an electromagnetic design.
- Self-collision was sampled between leg femur/tibia segments (minimum 65.0 mm), not against the chassis, payload, or ground; body/ground clearance is 60 mm.
- No physical gait, slope, step, slip, or actuator test has been executed; all verification is host analytical reference only (OA-04).
