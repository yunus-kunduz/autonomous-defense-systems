# Flight Dynamics and Aerodynamics (P3)

P3 provides a reproducible engineering baseline for the unarmed hybrid VTOL aircraft:

- nonlinear 6-DOF rigid-body plant (`src/hybrid_vtol/model.py`) with body-axis forces/moments, Euler-angle kinematics, and mass-scaled inertia;
- simplified blended wing/body aerodynamics (`aero.py`) with hover (`eta = 0`) to wing-borne (`eta = 1`) blending, elevator/aileron/rudder derivatives, and atmospheric density;
- deterministic base-wind + gust environment (`environment.py`);
- closed-loop P3 controller with first-order thrust lag (`simulation.py`); virtual body moments are used and control-surface allocation is deferred to P6;
- mass/CG properties and hover/wing trim calculations (`params.py`, `analysis.py`);
- friendly drop-zone verification and fail-closed civil cargo-release gate/state machine (`release.py`);
- 66 unit/integration tests under `tests/`.

## Equations and assumptions

The reference model integrates nonlinear 6-DOF equations in body axes with RK4 (`dt = 0.01 s`):

- `m (v̇_b + ω × v_b) = F_aero + F_prop + R_bnᵀ [0, 0, m g]ᵀ`
- `I ω̇ + ω × (I ω) = M_aero + M_virtual`, with `I(m) = I_ref (m / m_ref)`
- Euler-angle kinematics for `φ, θ, ψ`; NED position kinematics `ṗ_ned = R_bn v_b`
- `q̄ = ½ ρ V_a²`, `ρ = ρ0 exp(-h / 8500)`
- wing blend `eta ∈ [0, 1]`: `C_L = eta (C_L0 + C_Lα α + C_Lδe δe)`, `C_D = eta (C_D0 + k C_L²) + (1-eta)·10⁻⁴` plus body drag
- propulsion: forward thrust along body `+x`, VTOL thrust along body `-z`; first-order thrust lag `τ = 0.25 s`

Reference parameters (illustrative baseline, not certified aircraft data): MTOW 105 kg (95 kg empty + 10 kg relief cargo), wing area 4.0 m², span 7.0 m, chord 0.57 m, max VTOL thrust 1800 N, max forward thrust 600 N. Full values are in `src/hybrid_vtol/params.py` and `12-results-and-evidence/p3/p3_summary.json`.

## Results executed in this environment

From the project root (`stage-2/01-autonomous-aircraft/`):

```bash
.venv/bin/python -m pytest 03-flight-dynamics-and-aerodynamics/tests -q
.venv/bin/python 03-flight-dynamics-and-aerodynamics/scripts/run_p3_analysis.py
```

Actual Python results (`12-results-and-evidence/p3/p3_results.md`):

| Item | Result |
| :--- | :--- |
| Hover trim | 1029.70 N VTOL thrust (57.21% of max); margin 770.30 N |
| Wing-borne trim at 22 m/s, 60 m | Lift 1029.70 N, drag/required thrust 95.24 N, L/D 10.81, alpha 7.951°, elevator trim -2.261° |
| Hover hold (30 s) | final altitude 50.000 m; deviation 0.0000 m |
| Hover + 10 kg cargo release at 10 s | peak post-release altitude deviation **0.1083 m**, final offset **0.000025 m**, mass 105 → 95 kg |
| Hover + release with 4 m/s wind + gust | max altitude deviation from 50 m 0.1061 m; horizontal drift 4.241 m (horizontal position uncontrolled in P3) |
| Transition to wing (45 s, 22 m/s, 60 m) | final speed 22.000 m/s, final altitude 60.000 m, max altitude deviation 0.1119 m, max abs pitch 3.375° |
| Friendly-zone/release-gate matrix | 30 cases; nominal allowed; **0 non-nominal cases allowed** |
| State-machine sequence | `ARMED_WAIT_ZONE → ZONE_VERIFIED → APPROVAL_PENDING → RELEASE_READY (RELEASE) → RELEASED → second attempt INHIBIT` |

### MATLAB-compatible `.m` numeric execution (GNU Octave 8.4.0)

Octave was installed and the MATLAB-compatible scripts were executed:

```bash
(cd 03-flight-dynamics-and-aerodynamics/matlab && octave --no-gui --quiet run_p3_octave.m)
```

Result (`12-results-and-evidence/p3/p3_octave_results.md`):

- Hover VTOL thrust `1029.69825 N`; wing drag `95.23987 N`, alpha `7.9515°`, L/D `10.8116`, elevator trim `-2.2608°`.
- Hover release peak altitude deviation `0.108330 m` vs Python `0.108313 m` (difference `1.7e-5 m`); final offset `0.000025 m`.

### MATLAB / Simulink status

- `matlab -batch "ver"` → `matlab: command not found`; no MATLAB/Simulink installation or licence exists here.
- `build_hybrid_vtol_simulink.m` and `run_hybrid_vtol_simulink.m` are provided for licensed MATLAB + Simulink environments, but **have not been executed or validated against live Simulink**. No Simulink result file is claimed.
- Octave probe confirms `new_system` and `sim` are undefined; Octave is not a Simulink substitute.
- Full attempt log: [p3_matlab_simulink_status.md](../../12-results-and-evidence/p3/p3_matlab_simulink_status.md).

## Friendly drop-zone and cargo-release logic

`release.py` is limited to civil relief cargo and contains no weapon/effector/targeting path. Friendly-zone verification requires all of:

1. pre-briefed site ID match and RTK inside the configured drop-zone boundary;
2. matching visual fiducial/marker ID with quality above threshold;
3. drop-area occupancy `CLEAR`;
4. operator confirmation;
5. weighted friendly confidence ≥ threshold.

Release additionally requires: ARMED physical safe/arm state, valid locked cargo latch, mass/CG limits, operator release confirmation, HITL request + authenticated two-step approval with single-use approval ID and validity window, `CARGO_RELEASE` phase, altitude/speed/wind inside release envelope, non-critical health, valid authority/datalink, fault-free actuator feedback, and no prior release latch. Any invalid or unknown condition is fail-closed inhibited and logged.

## Limitations

- First-order aero/propulsion build-up; no wind-tunnel validation, rotor dynamics, tilt actuation, propulsion maps, or structural flexibility.
- Virtual body moments in P3; control-surface allocation and detailed actuator models are P6.
- Horizontal hover position is uncontrolled under wind in P3; navigation/guidance is P5/P6.
- MATLAB/Simulink execution remains open (RISK-009); the Simulink builder/runner is unexecuted tooling.
- No real flight, HIL, Iron Bird, hardware release, or certification claim is made.

## Files

- `src/hybrid_vtol/` — Python reference package (`params`, `aero`, `model`, `environment`, `release`, `simulation`, `analysis`).
- `tests/` — 66 pytest tests (plant/trim/scenarios + drop-zone/release-gate/state machine).
- `scripts/run_p3_analysis.py` — reproduces all Python evidence and plots.
- `matlab/` — MATLAB/Octave-compatible numeric scripts and MATLAB/Simulink builder/runner; see `matlab/README.md`.
- Evidence: [p3_results.md](../../12-results-and-evidence/p3/p3_results.md), [p3_summary.json](../../12-results-and-evidence/p3/p3_summary.json), [p3_octave_results.md](../../12-results-and-evidence/p3/p3_octave_results.md), [p3_matlab_simulink_status.md](../../12-results-and-evidence/p3/p3_matlab_simulink_status.md).
