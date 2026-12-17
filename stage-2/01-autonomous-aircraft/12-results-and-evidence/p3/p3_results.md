# P3 — Flight Dynamics, Trim, and Civil Cargo-Release Evidence

- Generated (UTC): `2026-12-17T06:10:39.067098+00:00`
- Python: `3.12.3`, NumPy: `2.5.5`, platform: `Linux-6.12.30-android16-5-g6e872b4863d6-ab13847919-4k-aarch64-with-glibc2.39`
- Reference model: `03-flight-dynamics-and-aerodynamics/src/hybrid_vtol`
- Parameters: 105 kg MTOW (95 kg empty + 10 kg relief cargo), wing area 4.0 m², span 7.0 m; see JSON for full set.

## 1. Trim results

| Trim | Mass [kg] | Speed [m/s] | Lift/Thrust | Drag [N] | L/D | alpha [deg] | Elevator trim [deg] |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Hover VTOL | 105.00 | 0.0 | VTOL thrust 1029.70 N | 0.00 | n/a | 0.00 | 0.00 |
| Wing-borne | 105.00 | 22.0 | Lift 1029.70 N | 95.24 | 10.81 | 7.951 | -2.261 |

Hover thrust margin: **770.30 N**; hover thrust fraction: **0.5721** of max VTOL thrust.

## 2. Simulation scenarios

| Scenario | Duration [s] | Final altitude [m] | Max altitude deviation [m] | Final forward speed [m/s] | Max abs pitch [deg] | Post-release max altitude deviation [m] | Final mass [kg] |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Hover hold (50 m) | 30.0 | 50.000 | 0.0000 | 0.000 | 0.000 | n/a | 105.00 |
| Hover + 10 kg cargo release @ 10 s | 30.0 | 50.000 | 0.1083 | 0.000 | 0.000 | 0.1083 | 95.00 |
| Hover + release with 4 m/s wind + gust | 30.0 | 49.999 | 0.1061 | 0.140 | 0.320 | 0.1069 | 95.00 |
| Transition hover -> wing (22 m/s, 60 m) | 45.0 | 60.000 | 0.1119 | 22.000 | 3.375 | n/a | 105.00 |

Cargo-release transient (no wind): peak altitude deviation after release **0.1083 m**, final offset **0.000025 m**; mass steps from 105.0 kg to 95.0 kg at t = 10.0 s.

Wind/gust release: peak altitude deviation from target **0.1061 m**, horizontal drift **4.241 m** (uncontrolled horizontal position; the P3 controller holds altitude/attitude).

![Hover and cargo release](p3_hover_release.png)

![Hover-to-wing transition](p3_transition.png)

![Wing trim sweep](p3_aero_trim_sweep.png)

## 3. Friendly drop-zone and release-gate scenario matrix

Cases: **30**; nominal allowed: **True**; non-nominal cases allowed: **0** (must be 0).

| Case | Release allowed | Friendly confidence | Zone friendly | Inhibit/failure reasons | Description |
| :--- | :---: | ---: | :---: | :--- | :--- |
| `nominal` | YES | 0.988 | True | — | All friendly-zone, HITL, envelope, lock and health conditions valid |
| `site_unknown` | NO | 0.738 | False | site_id_unknown_or_mismatch, friendly_confidence_below_threshold | Site ID not in pre-briefed friendly list |
| `rtk_outside_flag` | NO | 0.738 | False | rtk_outside_drop_zone, friendly_confidence_below_threshold | RTK reports outside drop-zone boundary |
| `rtk_distance_far` | NO | 0.738 | False | rtk_outside_drop_zone, friendly_confidence_below_threshold | RTK distance exceeds configured zone radius |
| `marker_mismatch` | NO | 0.700 | False | marker_missing_or_mismatch, friendly_confidence_below_threshold | Visual marker ID does not match pre-briefed fiducial |
| `marker_quality_low` | NO | 0.850 | False | marker_quality_below_threshold | Marker quality below threshold |
| `zone_occupied` | NO | 0.888 | False | drop_zone_occupancy_not_clear | Drop area observed occupied |
| `zone_unknown` | NO | 0.888 | False | drop_zone_occupancy_not_clear | Drop area occupancy unknown |
| `zone_operator_no` | NO | 0.888 | False | operator_zone_not_confirmed | Operator has not confirmed zone identity |
| `operator_confirm_no` | NO | 0.988 | True | operator_zone_not_confirmed | Release operator confirmation absent |
| `safe_arm_safe` | NO | 0.988 | True | safe_arm_not_armed | Physical safe/arm interlock remains SAFE_LOCKED |
| `lock_unlocked` | NO | 0.988 | True | cargo_lock_invalid | Cargo latch reports UNLOCKED |
| `lock_invalid` | NO | 0.988 | True | cargo_lock_invalid | Cargo lock validity false |
| `mass_over` | NO | 0.988 | True | cargo_mass_out_of_limits | Cargo mass above configured limit |
| `cg_over` | NO | 0.988 | True | cargo_cg_out_of_limits | Cargo CG offset above configured limit |
| `hitl_not_requested` | NO | 0.988 | True | hitl_release_not_requested | HITL release request not asserted |
| `hitl_approval_invalid` | NO | 0.988 | True | hitl_approval_invalid | HITL approval authentication invalid |
| `hitl_approval_expired` | NO | 0.988 | True | hitl_approval_expired | HITL approval older than validity window |
| `hitl_two_step_missing` | NO | 0.988 | True | hitl_two_step_missing | HITL two-step confirmation incomplete |
| `hitl_id_missing` | NO | 0.988 | True | hitl_approval_id_missing | HITL approval ID missing |
| `phase_cruise` | NO | 0.988 | True | flight_phase_not_release | Aircraft not in CARGO_RELEASE phase |
| `altitude_low` | NO | 0.988 | True | altitude_outside_release_envelope | Altitude below release envelope |
| `altitude_high` | NO | 0.988 | True | altitude_outside_release_envelope | Altitude above release envelope |
| `speed_high` | NO | 0.988 | True | speed_outside_release_envelope | Speed above release envelope |
| `wind_high` | NO | 0.988 | True | wind_outside_release_envelope | Wind above release envelope |
| `health_critical` | NO | 0.988 | True | critical_health_fault | Critical health fault active |
| `authority_invalid` | NO | 0.988 | True | authority_invalid | Authority invalid |
| `datalink_invalid` | NO | 0.988 | True | datalink_invalid | Datalink invalid |
| `actuator_fault` | NO | 0.988 | True | cargo_actuator_fault | Release actuator reports FAULT |
| `already_released` | NO | 0.988 | True | already_released_latched | Release already latched for this flight |

Note: `operator_zone_confirmed` and `hitl_approval_*` are independent mandatory guards. A high weighted confidence never overrides a failed mandatory cue.

![Release gate matrix](p3_release_gate.png)

## 4. Cargo-release state-machine sequence

| Step | Event | State | Allow release | Command | Release count | Reasons |
| ---: | :--- | :--- | :---: | :--- | ---: | :--- |
| 1 | request_arm_zone | `ARMED_WAIT_ZONE` | False | `INHIBIT` | 0 | awaiting_friendly_drop_zone |
| 2 | zone_ready | `ZONE_VERIFIED` | False | `INHIBIT` | 0 | awaiting_operator_confirmation_and_hitl_request |
| 3 | operator_and_hitl_request | `APPROVAL_PENDING` | False | `INHIBIT` | 0 | awaiting_authenticated_release_approval |
| 4 | authenticated_approval | `RELEASE_READY` | True | `RELEASE` | 0 | awaiting_actuator_feedback |
| 5 | actuator_feedback_released | `RELEASED` | True | `RELEASE_CONFIRMED` | 1 | — |
| 6 | second_release_attempt | `RELEASED` | False | `INHIBIT` | 1 | already_released_latched |

## 5. Model equations and limitations

The Python reference model integrates nonlinear 6-DOF rigid-body equations in body axes with RK4 (`dt = 0.01 s`):

- `m (v̇_b + ω × v_b) = F_aero + F_prop + R_bnᵀ [0, 0, m g]ᵀ`
- `I ω̇ + ω × (I ω) = M_aero + M_virtual` with inertia scaled by current mass
- Euler-angle kinematics for `φ, θ, ψ` and NED position kinematics `ṗ_ned = R_bn v_b`
- Exponential density model, deterministic base wind + gust, blended wing `eta ∈ [0, 1]`
- First-order thrust lag (`τ = 0.25 s`) and virtual body moments with PID-style altitude/speed/attitude control

Limitations / deferred work:

- Aerodynamic build-up is a first-order baseline, not a validated wind-tunnel model; no rotor dynamics, tilt actuation, structural flexibility, or detailed propulsion maps yet.
- Control-surface allocation is deferred to P6; P3 uses virtual body moments while surface deflections remain zero.
- Horizontal position is uncontrolled in hover wind; this is a P3 baseline limitation, not an operational navigation claim.
- No real flight, HIL, Iron Bird, or certification claim is made.

