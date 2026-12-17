# P3 MATLAB-Compatible Numeric Execution (Octave)

- Executed with: `GNU Octave 8.4.0`
- Generated (UTC): `2026-12-17T06:09:48Z`
- Script: `03-flight-dynamics-and-aerodynamics/matlab/run_p3_octave.m`
- Scope: hover trim, wing-borne trim at 22 m/s / 60 m, hover hold, and hover + 10 kg cargo release at t = 10 s.
- Simulink execution: **not executed here**; requires licensed MATLAB + Simulink. See `matlab/run_hybrid_vtol_simulink.m` and `p3_matlab_simulink_status.md`.

## 1. Trim cross-check

| Quantity | Octave/MATLAB .m result | Python reference |
| :--- | ---: | ---: |
| Hover VTOL thrust [N] | 1029.69825 | 1029.69825 |
| Hover thrust margin [N] | 770.30175 | 770.30175 |
| Wing-borne lift [N] | 1029.69825 | 1029.69825 |
| Wing-borne drag / required thrust [N] | 95.23987 | 95.24 |
| Wing-borne alpha [deg] | 7.9515 | 7.951 |
| Wing-borne L/D | 10.8116 | 10.81 |
| Wing-borne elevator trim [deg] | -2.2608 | -2.261 |

## 2. Hover and cargo-release cross-check

| Quantity | Octave/MATLAB .m result | Python reference |
| :--- | ---: | ---: |
| Hover-hold final altitude [m] | 50.000000 | 50.000000 |
| Release applied at [s] | 10.00 | 10.00 |
| Mass at release start [kg] | 105.00 | 105.00 |
| Mass after release [kg] | 95.00 | 95.00 |
| Post-release peak altitude deviation [m] | 0.108330 | 0.108313 |
| Post-release final altitude offset [m] | 0.000025 | 0.000025 |
| Final altitude [m] | 50.000025 | 50.000025 |

## 3. Interpretation and limits

- The MATLAB-compatible `.m` numeric path executed successfully in GNU Octave 8.4.0 and agrees with the Python vertical hover-release result: peak deviation 0.108330 m vs 0.108313 m (difference 1.71e-05 m) for the same 1-DOF vertical dynamics, gains, mass step, and thrust lag.
- The full 6-DOF transition and wind scenarios, friendly drop-zone verification, and release-gate matrix are executed by the Python reference model in `p3_results.md` / `p3_summary.json`.
- No MATLAB or Simulink installation/licence was available in this environment; the Simulink model builder/runner and the attempt log are provided separately and are not claimed as executed.
