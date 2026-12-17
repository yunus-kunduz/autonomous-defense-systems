# P4 MATLAB/Octave support scripts

`run_p4_octave.m` is a MATLAB-compatible numeric cross-check of the P4 validation,
health-recovery, actuator/structural, and friendly-zone confidence arithmetic.
It was executed with GNU Octave 8.4.0; the exact command and output are captured in
`12-results-and-evidence/p4/p4_octave_results.md`.

```bash
cd 04-environment-and-sensors/matlab
octave --no-gui --quiet run_p4_octave.m
```

Native MATLAB/Simulink is not installed or licensed in this environment. P4 has no
Simulink model; the P3 Simulink builder/runner remains unexecuted and the toolchain
gap is recorded in `p3_matlab_simulink_status.md` and RISK-009. No MATLAB or
Simulink execution is claimed.
