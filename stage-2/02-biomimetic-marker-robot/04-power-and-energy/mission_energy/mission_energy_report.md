# Mission Energy and Standby Report

- **Baseline:** P4 (2026-12-18)
- **Status:** Host analytical reference; load values are allocations, not measurements
- **Machine-readable:** [`../data/power_budget.csv`](../data/power_budget.csv), [`../data/mission_profiles.csv`](../data/mission_profiles.csv), [`../data/p4_analysis_results.json`](../data/p4_analysis_results.json)
- **Related:** [Power and energy report](../power_energy_report.md), [Battery and BMS design](../battery_bms/battery_bms_design.md)

## 1. Energy accounting basis

| Item | Value |
| :--- | ---: |
| Pack nominal energy | 66.60 Wh (22.2 V × 3.0 Ah) |
| Usable depth of discharge | 85 % → 56.61 Wh |
| Reserve of nominal energy | 20 % → 13.32 Wh (23.5 % of usable) |
| **Mission-available energy** | **43.29 Wh** |
| Reserve check | Remaining energy after any compliant mission is ≥ 13.32 Wh, i.e. ≥ 20 % of nominal and ≥ 23.5 % of usable |

The P4 model uses 85 % usable depth of discharge rather than the P2 80 % assumption. This is an allocation that must be confirmed by cell cycle-life testing; if only 80 % is allowed, mission-available falls to 39.96 Wh and the 90 min eco margin falls to 12.9 %. The 85 % value is therefore an open supplier/cell verification item under OA-02.

## 2. Mode budget

| Mode | Total (W) | Current at 22.2 V (A) | Endurance at 43.29 Wh (min) | Energy in 45 min (Wh) | Energy in 90 min (Wh) |
| :--- | ---: | ---: | ---: | ---: | ---: |
| standby | 0.10 | 0.005 | 25 974 (432 h) | 0.075 | 0.15 |
| idle | 15.0 | 0.676 | 173.2 | 11.25 | 22.5 |
| eco | 24.0 | 1.081 | 108.2 | 18.0 | 36.0 |
| nominal | 36.0 | 1.622 | 72.2 | 27.0 | 54.0 |
| high | 55.0 | 2.477 | 47.2 | 41.25 | 82.5 |
| placement | 45.0 | 2.027 | 57.7 | 33.75 | 67.5 |

Eco endurance analytically reaches 108.2 min; the energy manager caps it at 90 min. High mode endurance is 47.2 min, but it is time-limited and prohibited above 50 °C ambient. Nominal mode is the 45–90 min workhorse: 72.2 min on a full charge.

## 3. Mission profiles

### 3.1 M45 nominal — 45 min

| Segment | Duration (min) | Power (W) | Energy (Wh) | Basis |
| :--- | ---: | ---: | ---: | :--- |
| Preflight self-test | 2.0 | 15.0 | 0.50 | Idle mode with actuator self-test |
| Approach site | 3.0 | 45.0 | 2.25 | Placement mode approach |
| Survey and walk | 30.0 | 36.0 | 18.00 | Nominal mode at 0.333 m/s |
| Place eight cells | 6.0 | 45.0 | 4.50 | Placement mode, eight verified releases |
| Return to home | 4.0 | 36.0 | 2.40 | Nominal mode return |
| **Total** | **45.0** | — | **27.65** | Margin **+56.6 %** (15.64 Wh) |

### 3.2 M90 eco — 90 min

| Segment | Duration (min) | Power (W) | Energy (Wh) | Basis |
| :--- | ---: | ---: | ---: | :--- |
| Preflight self-test | 2.0 | 12.0 | 0.40 | Reduced self-test |
| Approach site | 3.0 | 28.0 | 1.40 | Eco approach |
| Survey and walk | 74.0 | 24.0 | 29.60 | Eco mode at 0.20 m/s |
| Place eight cells | 4.0 | 36.0 | 2.40 | Reduced placement duty |
| Return to home | 4.0 | 24.0 | 1.60 | Eco return |
| Reserve margin | 3.0 | 0.10 | 0.003 | Standby reserve segment |
| **Total** | **90.0** | — | **35.405** | Margin **+22.3 %** (7.885 Wh) |

Both profiles include the full 8-cell payload and eight placements. The 90 min profile reduces walking speed to 0.20 m/s and compute/sensor load; P6 must verify that 0.20 m/s is achievable on the target terrain and that the 74 min walking segment covers the required site area.

## 4. Scenario matrix

| Scenario | Available (Wh) | Mission (Wh) | Margin | Disposition |
| :--- | ---: | ---: | ---: | :--- |
| M45 nominal at 25 °C | 43.29 | 27.65 | +56.6 % | Pass |
| M90 eco at 25 °C | 43.29 | 35.405 | +22.3 % | Pass |
| M45 at +55 °C, eco derate (ageing 0.95) | 41.13 | 27.65 | +48.7 % | Pass with ECR-0001 |
| M45 at −20 °C, external preheat (cold×ageing 0.855) | 37.01 | 30.65 | +20.8 % | Pass with CONOPS preheat |
| M45 at −20 °C, pack-powered preheat | 37.01 | 32.24 | +14.8 % | Below 20 %; external preheat required |
| M90 eco at −20 °C | 37.01 | 39.905 | −7.2 % | Not supported |
| M45 after 72 h standby | 36.09 | 27.65 | +30.5 % | Pass |
| M90 after 72 h standby | 36.09 | 35.405 | +1.9 % | Recharge before mission |

Cold scenario uses 0.90 cold capacity factor with the heater maintaining the pack at ≥ −5 °C and 0.95 ageing factor. External preheat removes the 1.585 Wh preheat energy from the pack budget; if the pack must preheat itself, the margin is 14.8 % and the mission remains feasible but below the 20 % internal margin target.

## 5. Standby

| Allocation | Average power (mW) |
| :--- | ---: |
| MCU, PMIC, RTC | 20 |
| Tamper always-on domain | 5 |
| Radio wake and listen (duty-cycled) | 50 |
| Sensors average | 10 |
| Converter quiescent and leakage | 15 |
| **Total** | **100 mW** |

72 h × 0.100 W = **7.20 Wh** (16.6 % of mission-available energy). After 72 h standby, 36.09 Wh remain mission-available: the 45 min nominal mission has 30.5 % margin, but the 90 min eco mission has only 1.9 % margin and requires recharge first. Standby endurance is 432 h (18 days) at 100 mW, well above the 72 h requirement.

## 6. CONOPS rules and limitations

1. A 90 min mission starts from full charge or after ≤ 24 h standby; after 72 h standby the supported mission is 45 min nominal.
2. Cold missions use charger-side preheat (1.585 Wh, 9.5 min to −5 °C); pack-powered preheat is allowed but drops the margin to 14.8 %.
3. 90 min cold missions are not supported; the energy manager limits cold missions to 45 min nominal after preheat.
4. High mode is limited to short bursts and prohibited above 50 °C ambient; eco is capped at 90 min.
5. The 85 % usable depth of discharge is an allocation; if cell cycle-life testing supports only 80 %, the 90 min margin falls to 12.9 % and the profile must be re-planned.
6. Loads are allocations; P5/P6 must replace SoC, motor, sensor and converter values with measured data. No bench, discharge, chamber or field test was executed.
