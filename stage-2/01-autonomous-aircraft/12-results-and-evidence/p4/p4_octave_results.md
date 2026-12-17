# P4 MATLAB-compatible numeric cross-check (GNU Octave 8.4.0)

- **Date:** 2026-12-17
- **Tool:** GNU Octave 8.4.0 (`/usr/bin/octave`), `--no-gui --quiet`
- **Script:** `04-environment-and-sensors/matlab/run_p4_octave.m` (MATLAB-compatible `.m` numeric script)
- **Command:** `cd 04-environment-and-sensors/matlab && octave --no-gui --quiet run_p4_octave.m`
- **Claim:** this is an Octave-executed independent arithmetic cross-check of P4 validity, health-recovery, actuator, structural, and friendly-zone equations. **Native MATLAB/Simulink execution is not claimed.**

## Captured output

```text
P4 numeric cross-check running on Octave/MATLAB-compatible 8.4.0
freshness: t_now=3.02 s, age=0.04 s, timeout=0.05 s -> valid=1
freshness: t_now=3.04 s, age=0.06 s, timeout=0.05 s -> valid=0
freeze: t=2.22 s, unchanged=0.24 s, threshold=0.25 s -> STUCK=0
freeze: t=2.24 s, unchanged=0.26 s, threshold=0.25 s -> STUCK=1
gnss_spoof: distance=84.023806 m, limit=20.0 m -> reject=1
mag: nominal norm=44.0908 uT (20..100 valid=1), interference norm=225.2643 uT (valid=0)
health_recovery: t_end=4.50 s, N=3, dt=0.02 s -> t_clear=4.54 s
actuator_jam: current=7.2000 A, threshold=6.0 A -> fault=1
actuator_step: alpha_normal=0.221199, alpha_slow=0.024690
  n= 1 samples (0.02 s): err_normal=0.15576 rad (over=0.10576), err_slow=0.19506 rad (over=0.14506)
  n= 2 samples (0.04 s): err_normal=0.12131 rad (over=0.07131), err_slow=0.19025 rad (over=0.14025)
  n= 4 samples (0.08 s): err_normal=0.07358 rad (over=0.02358), err_slow=0.18097 rad (over=0.13097)
  n= 6 samples (0.12 s): err_normal=0.04463 rad (over=0.00000), err_slow=0.17214 rad (over=0.12214)
  n= 8 samples (0.16 s): err_normal=0.02707 rad (over=0.00000), err_slow=0.16375 rad (over=0.11375)
  n=10 samples (0.20 s): err_normal=0.01642 rad (over=0.00000), err_slow=0.15576 rad (over=0.10576)
structural: rms=7.50 m/s2 -> warning=1, critical=1
friendly_case: nominal                confidence=0.983051 friendly=1
friendly_case: operator_not_confirmed confidence=0.883051 friendly=0
friendly_case: rtk_float              confidence=0.733051 friendly=0
friendly_case: camera_low_quality     confidence=0.693169 friendly=0
friendly_case: lidar_occupied         confidence=0.889881 friendly=0
friendly_case: wrong_site_id          confidence=0.733051 friendly=0
friendly_case: gnss_invalid           confidence=0.733051 friendly=0
P4_OCTAVE_CROSSCHECK_OK
```

## Cross-check observations

- Freshness and freeze arithmetic reproduce the Python scenario detection times: first invalid IMU sample at 3.04 s (age 0.06 s > 0.05 s), and first stuck air-data sample at 2.24 s (unchanged 0.26 s ≥ 0.25 s).
- GNSS spoof deterministic distance `sqrt(84² + 2²) = 84.023806 m` exceeds the 20 m plausibility limit; the Python scenario peak `84.054 m` includes seeded sensor noise.
- Health recovery `t_clear = 4.50 + (3 − 1)×0.02 = 4.54 s` matches the Python scenario event time.
- Actuator jam current `1.2 + 5.0×0.10 + 5.5 = 7.2000 A > 6.0 A` matches the Python peak current; normal first-order step error falls below the 0.05 rad tracking threshold by sample 6, so the 8-sample persistence rule avoids a nominal false fault while the 10× slower response remains over threshold.
- Friendly-zone confidence nominal `0.983051` (Python final `0.983050`, rounded quality inputs), operator-not-confirmed `0.883051 > 0.85` but `friendly = 0` (mandatory cue), and LiDAR-occupied `0.889881 > 0.85` but `friendly = 0` (mandatory occupancy cue). This confirms that weighted confidence alone never enables a friendly-zone status.

## Toolchain gap

Native MATLAB/Simulink is absent/unlicensed. P4 does not include a Simulink model; the P3 Simulink builder/runner remains unexecuted and is recorded in `p3_matlab_simulink_status.md` and RISK-009. No MATLAB or Simulink run is claimed.
