# P3 MATLAB / Simulink / Octave Toolchain Status

Date: 2026-12-17 (UTC)

## 1. What was actually executed

### 1.1 GNU Octave 8.4.0 — MATLAB-compatible `.m` numeric scripts

Octave was installed from the Ubuntu package repository (`octave 8.4.0-1build5`) and the P3 numeric scripts were executed from:

`03-flight-dynamics-and-aerodynamics/matlab/`

Command:

```sh
octave --no-gui --quiet run_p3_octave.m
```

Captured output:

```text
P3 MATLAB-compatible numeric execution complete (GNU Octave 8.4.0).
Hover VTOL thrust = 1029.69825 N
Wing drag/required thrust = 95.23987 N, alpha = 7.9515 deg, L/D = 10.8116, elevator = -2.2608 deg
Release: mass 105.0 -> 95.0 kg, peak altitude deviation = 0.108330 m, final offset = 0.000025 m
```

The generated evidence is in [p3_octave_results.md](p3_octave_results.md). The `.m` hover-release peak deviation differs from the Python 6-DOF reference by `1.7e-5 m` (`0.108330 m` vs `0.108313 m`) because the Octave cross-check isolates the 1-DOF vertical altitude channel; trim values agree to displayed precision.

### 1.2 Octave environment probe

```text
Tool: GNU Octave 8.4.0
Simulink available: 0
Note: GNU Octave has no Simulink; run only the MATLAB-compatible numeric .m scripts here.
```

Additional probe:

```text
new_system('probe') -> 'new_system' undefined near line 1, column 6
sim('probe')        -> 'sim' undefined near line 1, column 6
```

## 2. What was created but NOT executed

### MATLAB + Simulink scripts

- `03-flight-dynamics-and-aerodynamics/matlab/build_hybrid_vtol_simulink.m` — builds a vertical hover/cargo-release altitude-hold smoke model using standard Simulink blocks (mass Step 105 kg -> 95 kg at t = 10 s, altitude controller, thrust/mass calculation, integrators, To Workspace/Scope).
- `03-flight-dynamics-and-aerodynamics/matlab/run_hybrid_vtol_simulink.m` — saves the generated `.slx`, runs `sim`, extracts `h_out`/`v_out`/`T_out`, and (only when actually run) writes `p3_simulink_results.md`.
- `03-flight-dynamics-and-aerodynamics/matlab/check_matlab_environment.m` — checks MATLAB/Simulink product availability.

### Actual MATLAB probe in this environment

```sh
matlab -batch "ver"
```

Result:

```text
/usr/bin/bash: line 1: matlab: command not found
```

No MATLAB/Simulink installation or licence is present in this environment. Therefore:

- **No Simulink model was executed.**
- **No `p3_simulink_results.md` file is claimed or present.**
- The Simulink builder/runner have not been validated against a live Simulink installation and must be treated as unexecuted tooling until run in a licensed MATLAB + Simulink environment.

## 3. How to run in a licensed MATLAB + Simulink environment

From `stage-2/01-autonomous-aircraft/03-flight-dynamics-and-aerodynamics/matlab/` in MATLAB:

```matlab
check_matlab_environment()
run_p3_octave          % runs the MATLAB-compatible numeric cross-check and writes p3_octave_results.md
run_hybrid_vtol_simulink
```

If `run_hybrid_vtol_simulink` executes, it writes `12-results-and-evidence/p3/p3_simulink_results.md` and saves the generated model as `hybrid_vtol_cargo_release.slx` in the `matlab/` directory. Review the generated block diagram and simulation output before accepting it as evidence.
