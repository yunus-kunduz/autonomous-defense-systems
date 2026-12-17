# Guidance, Navigation and Control / Flight Management (P6)

- **Status:** Complete reference baseline (2026-12-17); native MATLAB/Simulink, ROS 2, and certified ARINC 653/DO-178C toolchains were not executed locally and are recorded as limitations.
- **Distribution:** `hybrid-vtol-p6 0.1.0`, import package `gnc_fms`.
- **Inputs:** P4 `HealthReport`/`DropZoneCueResult`/`PayloadStatus` status and P5 `NavSolution`/navigation status, consumed through read-only adapters.
- **Safety boundary:** P6 has **no cargo-release command output, no weapon/effector path, and no autonomous targeting/engagement interface**. Civil cargo release remains the single FCC-local fail-closed ADR-0002 gate in P3 `hybrid_vtol.release`; `payload_monitor_view` is explicitly `monitor_only=True` and exposes inhibit/status fields only.
- **Plant:** closed-loop scenarios reuse the P3 nonlinear 6-DOF plant and `rk4_step` (`dt = 0.02 s`); guidance, flight management, safety overrides, control allocation, transition, and landing run in the loop.

## Implemented package

| Module | Content |
| :--- | :--- |
| `models.py` | Shared configuration/status models, `NavSolution`, `FmsCommand`, `GuidanceCommand`, `ControlInputs`, envelope/config dataclasses, clamping and angle-wrap helpers. |
| `guidance.py` | `RouteGuidance` leg geometry (`along_track_m`, `cross_track_m`), cross-track correction `atan2(k_cross*cross, V_wp)`, 4D ETA deviation, replanning triggers, waypoint radius `120 m`, latched `MISSION_COMPLETE` state. |
| `envelope.py` | `FlightEnvelope` limits and `EnvelopeProtector` clamping for altitude, speed, heading, climb/descent, bank/pitch/yaw-rate flags, state enforcement, and transition corridor checks. |
| `control.py` | `WingController` (altitude/speed/heading with coordinated-turn feedforward and moment law), `HoverController` (position/velocity hold with body-frame acceleration and VTOL thrust), `ControlAllocator` (surface command split, ±0.35 rad deflection clamp, virtual-moment residual, saturation flags). |
| `safety.py` | `EnergyManager` reserve/wind/density range and RTB/divert policy; `GeofenceMonitor` predictive containment and warnings; `DAAManager` traffic CPA, alert levels, separation-vector resolution, terrain clearance, and invalid-navigation hold; `SituationalPicture`. |
| `transition.py` | `TransitionManager` hover-to-wing and wing-to-hover blend, corridor monitoring, abort-to-hover, and safe wing-borne recovery. |
| `landing.py` | `LandingManager` pad alignment/glide-slope deviations, gear/flap/brake commands, precision-positioning lock, pad/wind/gust/operator/uncertainty checks, go-around/divert, touchdown telemetry. |
| `fms.py` | `FlightManager` composes guidance, landing, transition, envelope, energy, geofence, DAA, and health/navigation hold with safety priorities overriding mission tracking. |
| `adapters.py` | Read-only P4/P5 adapters: `health_gate`, `nav_from_p5`, `landing_site_from_p4`, `payload_monitor_view`; no release command. |
| `simulation.py` | Closed-loop P3-plant runner, deterministic wind/gust and intruder scripts, wind crab compensation, events, and scenario metrics. |
| `scenarios.py` | 13 deterministic scenarios covering nominal/crosswind routes, geofence, energy/RTB, DAA, envelope, navigation-invalid failsafe, transition nominal/abort, and landing nominal/go-around/divert. |

Key equations:

- Guidance: `unit = (end-start)/|end-start|`; `along = dot(pos-start, unit)`; `cross = unit_n*rel_e - unit_e*rel_n`; `heading_error = wrap(course_command - heading)`; `correction = atan2(k_cross*cross, V_wp)`; `course_command = leg_course - correction`.
- Wing control: `a_up = clamp(kp_alt*(alt_cmd-alt) + kd_alt*vz_down, -4, 4)`; `theta_cmd = clamp(-k_theta*(V_cmd-u), -0.18, 0.18)`; `phi_cmd = clamp(k_heading*wrap(psi_cmd-psi), -0.43, 0.43)`; `r_cmd = g*tan(phi_cmd)/max(|V_ground|,3)`; moments `[kp_phi*(phi_cmd-phi)-kd_phi*p, kp_theta*(theta_cmd-theta)-kd_theta*q-M_aero_y, kp_yaw*(r_cmd-r)-M_aero_z]`, clipped to ±600 Nm.
- Allocation: `qbar_s = 0.5*rho*max(V,0.5)^2*S`; `b_roll = eta*qbar_s*b*Cl_da`; `b_pitch = eta*qbar_s*c*(-Cm_de)`; `b_yaw = eta*qbar_s*b*(-Cn_dr)`; `surface = clip(moment/b, -0.35, 0.35)`; residual goes to the virtual moment path.
- Energy: `reserve = 0.15*capacity`; `usable = max(E-reserve, 0)`; `range = usable*12*density_factor*wind_factor`; `margin = range - distance_home`; `RESERVE_LOW` at 1000 m and `RTB_REQUIRED` at 500 m margin.
- DAA: `t_cpa = max(-dot(rel_h, rel_v)/|rel_v|^2, 0)`; `cpa = |rel + rel_v*t_cpa|`; `WARNING` when `cpa_h < 40 && cpa_v < 25`, `CORRECTIVE` `< 80 && < 25`, `ADVISORY` `< 150 || < 25`; resolution uses away vector with horizontal gap `max(40-cpa_h,0)+40*0.25` and vertical gap `max(25-cpa_v,0)`. DAA only generates separation recommendations/commands, never targeting or effector data.
- Landing: `along = dot(pos-pad, course_unit)`; `lateral = dot(pos-pad, right_unit)`; `desired_alt = max(-along, 0)*tan(glide)`; `glide_deviation = alt - desired_alt`; landing requires friendly/RTK/marker/occupancy/obstacle/wind/gust/operator/nav uncertainty/confidence/alignment checks or fails closed to `GO_AROUND`/`DIVERT`.
- Transition: `eta` blends hover (0) to wing (1); `speed_blend = min(1, eta/0.70)`; corridor checks apply once `eta > 0.60` (altitude ≥ 30 m, airspeed 12–30.5 m/s including 0.5 m/s tolerance, `|vz| <= 4 m/s`, altitude loss ≤ 5 m, timeout 25 s). Invalid navigation/health/thrust fails closed to abort-to-hover/safe recovery.

## Scenario results

Evidence report: [12-results-and-evidence/p6/p6_results.md](../../12-results-and-evidence/p6/p6_results.md) (worked calculations, full metrics, figures). All 13 deterministic scenarios pass configured checks (`all_checks_pass=True`, seed `20261217`, 51,367 total simulation steps).

| Scenario | Kind | Steps | Key result |
| :--- | :--- | ---: | :--- |
| `nominal_route` | route | 6001 | Route complete; max cross-track 120.599 m; 0 geofence breach; max bank 0.461 rad; surface saturation 1674 steps. |
| `crosswind_route` | route | 7001 | Route complete with wind (6,2,0) m/s + 2 m/s gust and crab compensation; max cross-track 117.276 m; 0 geofence breach; max speed 22.689 m/s. |
| `geofence_containment` | route | 6001 | WP2 (1400,0) outside 900 m boundary; containment active with 1767 warning samples, 0 breaches; route not completed. |
| `low_energy_rtb` | route | 5001 | 350 Wh initial energy -> 3509 RTB-required steps; minimum energy 186.926 Wh; RTB override active, route not completed. |
| `traffic_daa_avoid` | route | 4001 | Crossing intruder: advisory/corrective/warning 1180/373/52 steps; minimum predicted CPA 22.108 m; route complete; no breach. |
| `envelope_limits` | route | 3001 | 200 m / 45 m/s command clamped to 120 m / 30 m/s; envelope active all 3001 steps; actual reference-plant peak 124.221 m (4.221 m above the command limit, within the 125 m scenario geofence), peak speed 30.009 m/s; command clamp verified, not a flight-level envelope guarantee. |
| `nav_invalid_failsafe` | route | 4001 | Invalid navigation from 10 s -> HOLD for 2501 steps; no route completion; no envelope/geofence breach. |
| `transition_nominal` | transition | 3751 | States HOVER -> TRANSITION_TO_WING at 5 s -> WING at 19.72 s -> TRANSITION_TO_HOVER at 40 s -> HOVER at 54.72 s; 0 aborts; altitude 59.818–60.249 m. |
| `transition_abort` | transition | 2751 | Health fault at 12 s -> abort-to-hover, 336 abort steps, max eta 0.467, final speed 0.000 m/s; HOLD. |
| `landing_nominal` | landing | 2355 | Precision lock 2355 steps; touchdown pass: vertical 0.202 m/s, horizontal 0.003 m/s, position error 0.019 m, confidence 0.990. |
| `landing_go_around_occupied` | landing | 2501 | Occupied/unfriendly pad -> GO_AROUND, 0 precision-lock steps, 0 touchdown, final altitude 50.000 m. |
| `landing_go_around_wind` | landing | 2501 | Wind/gust limit exceeded -> GO_AROUND, 0 precision-lock steps, 0 touchdown, final altitude 49.994 m. |
| `landing_divert_unavailable` | landing | 2501 | Unfriendly site with alternate available -> DIVERT to alternate (200,0) m; final position (200.175, -0.246, -50.003) m NED. |

Figures under `12-results-and-evidence/p6/`:

- `p6_route_tracking.png` — nominal/crosswind ground tracks with waypoints/geofence, altitude tracking, cross-track error.
- `p6_safety_managers.png` — geofence containment, low-energy home distance/status timeline, DAA altitude and intruder range.
- `p6_transition_landing.png` — transition eta/altitude and landing descent/vertical speed and pad distance.
- `p6_control_allocation.png` — nominal surface deflections, forward/VTOL thrust, virtual-moment residual and eta.

## MATLAB-compatible cross-check and tests

- MATLAB-compatible script: [matlab/run_p6_octave.m](matlab/run_p6_octave.m), executed with GNU Octave 8.4.0; outputs [p6_octave_results.md](../../12-results-and-evidence/p6/p6_octave_results.md) and `p6_octave_results.json`. Worked checks cover leg/along/cross-track geometry, guidance correction/course, envelope clamps, energy reserve/usable/range/RTB flags, DAA CPA/resolution/recommended heading/altitude, landing deviations, and transition corridor flags; `tests/test_gnc_matlab_crosscheck.py` compares Octave JSON to Python values.
- Tests: [tests/](tests) — guidance/envelope, control/allocation, safety/transition/landing, read-only adapters/safety boundary, closed-loop scenario checks, and Octave cross-check. Local verification: **33 pytest tests passed** (88.7 s), Ruff check/format clean, strict mypy clean (18 source files).
- Evidence script: [scripts/run_p6_analysis.py](scripts/run_p6_analysis.py) writes `p6_summary.json`, `p6_scenario_matrix.csv`, `p6_events.jsonl`, `p6_results.md`, and four plots.

From `stage-2/01-autonomous-aircraft/`:

```bash
.venv/bin/python -m pytest 06-guidance-navigation-control/tests -q
.venv/bin/ruff check 06-guidance-navigation-control
.venv/bin/mypy --strict 06-guidance-navigation-control/src 06-guidance-navigation-control/tests 06-guidance-navigation-control/scripts
octave --no-gui --quiet 06-guidance-navigation-control/matlab/run_p6_octave.m > 12-results-and-evidence/p6/p6_octave_results.md
.venv/bin/python 06-guidance-navigation-control/scripts/run_p6_analysis.py
```

## Limitations and non-claims

- Native MATLAB/Simulink is not installed/licensed locally; the `.m` script is Octave-tested. Simulink model generation/code generation and certified toolchain alignment remain project-profile evidence.
- ROS 2 runtime and certified ARINC 653/RTOS/DO-178C toolchains are not executed; P6 reuses P5 project-profile status/bridge interfaces and read-only P4/P5 adapters; no certification or conformity is claimed.
- P5 limitations remain: `RISK-020` (PF finite-sample NEES/IMU-bias sensitivity) and `RISK-021` (simulation-only assumptions/toolchain gaps); P6 inherits P5 navigation uncertainty and has not been flight-validated.
- The reference closed loop has simplified actuator dynamics/rate limits, no structural flexibility, deterministic wind/gust/intruder scripts, and no sensor noise/latency in the control loop. Surface saturation is frequent in the nominal reference case (1674 steps); robust/LQR/LMPC trade studies and HIL actuator-rate validation remain open (`RISK-004`, `RISK-022`).
- No hardware-in-the-loop, flight-test, regulatory approval, release-authorization, or certification claim is made. P6 adds no cargo-release command or second release path.
