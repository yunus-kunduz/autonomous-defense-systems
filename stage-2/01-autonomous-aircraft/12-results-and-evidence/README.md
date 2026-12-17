# Results and Evidence (P3 onward)

This directory holds generated reports, plots, simulation summaries, and the evidence index. Evidence entries include:

- Requirement and test IDs where applicable.
- Tool and model/software versions, configuration hash where available, and deterministic seed/configuration.
- Whether the result is analysis, simulation, bench, HIL, Iron Bird, or flight test.
- Pass/fail status and known limitations.

## P3 evidence (executed 2026-12-17)

| Artefact | Content | Status |
| :--- | :--- | :--- |
| [p3_results.md](p3/p3_results.md) | P3 reference report: trim, scenarios, plots, 30-case release-gate matrix, state-machine sequence, equations/limitations | Executed (Python 3.12.3, NumPy 2.5.5, Matplotlib 3.11.2, `dt = 0.01 s`) |
| [p3_summary.json](p3/p3_summary.json) | Machine-readable parameters, trim, scenario metrics, release matrix, state sequence | Executed |
| [p3_release_gate_matrix.csv](p3/p3_release_gate_matrix.csv) | Friendly drop-zone / cargo-release interlock matrix (30 cases) | Executed; 1 nominal allowed, 29 non-nominal inhibited |
| [p3_hover_release.png](p3/p3_hover_release.png) | Hover trim and 10 kg cargo-release mass-step response | Executed simulation plot |
| [p3_transition.png](p3/p3_transition.png) | Hover-to-wing transition (altitude, speed, blend, thrust split) | Executed simulation plot |
| [p3_aero_trim_sweep.png](p3/p3_aero_trim_sweep.png) | Wing trim thrust/alpha/L/D sweep at 60 m | Executed analysis plot |
| [p3_release_gate.png](p3/p3_release_gate.png) | Friendly-zone confidence/release decision matrix | Executed analysis plot |
| [p3_octave_results.md](p3/p3_octave_results.md) | GNU Octave 8.4.0 execution of MATLAB-compatible `.m` numeric scripts (trim + hover release cross-check) | Executed in Octave 8.4.0 |
| [p3_matlab_simulink_status.md](p3/p3_matlab_simulink_status.md) | MATLAB/Simulink availability probe and exact attempt logs | No MATLAB/Simulink execution claimed; gap recorded (RISK-009) |

Reproduction commands from `stage-2/01-autonomous-aircraft/`:

```bash
.venv/bin/python -m pytest 03-flight-dynamics-and-aerodynamics/tests -q
.venv/bin/python 03-flight-dynamics-and-aerodynamics/scripts/run_p3_analysis.py
(cd 03-flight-dynamics-and-aerodynamics/matlab && octave --no-gui --quiet run_p3_octave.m)
```

P3 limitations: first-order aero/propulsion baseline, virtual body moments (allocation deferred to P6), uncontrolled horizontal hover position under wind, and no MATLAB/Simulink run. No hardware, HIL, Iron Bird, or flight-test result is claimed. P4–P10 have no numerical results yet.

For the historical P0–P2 document baseline see [p0-p2-baseline-evidence.md](p0-p2-baseline-evidence.md).
