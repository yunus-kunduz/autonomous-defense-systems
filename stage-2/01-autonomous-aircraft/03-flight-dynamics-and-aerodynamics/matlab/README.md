# P3 MATLAB / Simulink Scripts

## Files

| File | Purpose | Executed here |
| :--- | :--- | :--- |
| `vtol_params.m` | Reference P3 parameter struct matching Python | Yes (via Octave) |
| `vtol_trim.m` | Hover and wing-borne trim calculation | Yes (via Octave) |
| `vtol_hover_release.m` | 1-DOF vertical hover + 10 kg cargo mass-step cross-check | Yes (via Octave) |
| `run_p3_octave.m` | Runs numeric checks and writes `12-results-and-evidence/p3/p3_octave_results.md` | Yes, GNU Octave 8.4.0 |
| `check_matlab_environment.m` | Reports MATLAB/Octave and Simulink availability | Yes, in Octave (Simulink unavailable) |
| `build_hybrid_vtol_simulink.m` | Builds vertical hover/cargo-release Simulink smoke model using standard blocks | **No — requires licensed MATLAB + Simulink** |
| `run_hybrid_vtol_simulink.m` | Saves generated `.slx`, runs `sim`, extracts logs, writes `p3_simulink_results.md` only on actual success | **No — requires licensed MATLAB + Simulink** |

## Run numeric MATLAB-compatible scripts with Octave

From this directory:

```sh
octave --no-gui --quiet run_p3_octave.m
```

## Run Simulink model builder/runner (licensed MATLAB + Simulink only)

From this directory in MATLAB:

```matlab
check_matlab_environment()
run_hybrid_vtol_simulink
```

The runner builds and saves `hybrid_vtol_cargo_release.slx`, runs `sim`, and writes `p3_simulink_results.md` only if the execution actually succeeds. This environment has no MATLAB/Simulink installation or licence; see [p3_matlab_simulink_status.md](../../12-results-and-evidence/p3/p3_matlab_simulink_status.md) and [p3_octave_results.md](../../12-results-and-evidence/p3/p3_octave_results.md).
