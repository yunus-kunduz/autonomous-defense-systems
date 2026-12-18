# Thermal Analysis Report (P4)

- **Baseline:** P4 (2026-12-18)
- **Status:** Host lumped-parameter analytical model; no CFD, detailed 3-D thermal network, thermal chamber, solar-load or hardware measurement executed
- **Machine-readable:** [`../data/thermal_nodes.csv`](../data/thermal_nodes.csv), [`../data/p4_analysis_results.json`](../data/p4_analysis_results.json)
- **Related:** [Power and energy report](../power_energy_report.md), [Battery and BMS design](../battery_bms/battery_bms_design.md), [ECR-0001](../../../01-requirements/change-requests/ECR-0001-thermal-discharge-limit.md)

## 1. Model and assumptions

The model is a steady-state lumped network with a first-order battery cold transient. It uses the P2 effective enclosure area and heat-transfer coefficient, refined with separate chassis, board, SoC, MCU and battery nodes.

| Parameter | Value | Basis |
| :--- | ---: | :--- |
| Effective external enclosure area | 0.22 m² | 300 × 250 × 180 mm envelope, covers/base, minus feet/mounts |
| Combined convection + radiation coefficient | 14.5 W/m²K | ~8 W/m²K convection + ~6.5 W/m²K radiation at ~330 K |
| Surface-to-ambient resistance | 0.313 K/W | 1 / (14.5 × 0.22) |
| Chassis-to-surface resistance | 0.05 K/W | 7075-T6 chassis/ring to covers, allocation |
| SoC-to-chassis resistance | 0.08 K/W | Thermal pad/spreader, allocation |
| MCU-to-chassis resistance | 0.20 K/W | Thermal pad/standoffs, allocation |
| Battery-to-chassis resistance | 15 K/W | Insulated battery bay, allocation |
| Battery-to-ambient resistance | 5 K/W | Insulated bay wall to ambient, allocation |
| Motor heat to chassis fraction | 0.50 | Remaining motor heat rejected through legs |
| Sensor heat to enclosure fraction | 0.20 | Most sensor/radio heat exits through covers/antennas |
| Battery thermal capacity | 320 J/K | 6 × 45 g cells + case, allocation |
| Battery heater | 10 W | Polyimide heater, thermostat, charge-port preheat |
| Battery self-heat | 0.3 W | I²R allocation at nominal current |
| Cell discharge limit | 60 °C (ECR-0001 proposed) | Warning 55 °C, derate from 50 °C |
| High-mode ambient limit | 50 °C | Policy limit for high mode |
| Ambient operating range | −20 to +55 °C | SYS-ENV-001 |

Enclosure heat is computed as SoC + MCU + converter + 0.5 × motors + 0.2 × sensors/radio. The battery node is solved from:

```text
(T_chassis - T_battery) / R_bc + P_battery = (T_battery - T_ambient) / R_ba
```

where `R_bc` = 15 K/W and `R_ba` = 5 K/W. Surface temperature is `T_ambient + P_enclosure × 0.313`; chassis adds `P_enclosure × 0.05`.

## 2. Steady-state results

| Ambient | Mode | Enclosure heat (W) | Surface (°C) | Chassis (°C) | SoC (°C) | Battery (°C) | Cell margin to 60 °C | Status |
| ---: | :--- | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| +25 °C | eco | 13.6 | 29.26 | 29.94 | 30.22 | 27.36 | 32.64 K | PASS |
| +25 °C | nominal | 21.6 | 31.77 | 32.85 | 33.45 | 28.09 | 31.91 K | PASS |
| +25 °C | high | 34.8 | 35.91 | 37.65 | 38.85 | 29.29 | 30.71 K | PASS |
| +50 °C | eco | 13.6 | 54.26 | 54.94 | 55.22 | 52.36 | 7.64 K | PASS |
| +50 °C | nominal | 21.6 | 56.77 | 57.85 | 58.45 | 53.09 | 6.91 K | PASS |
| +50 °C | high | 34.8 | 60.91 | 62.65 | 63.85 | 54.29 | 5.71 K | PASS |
| +55 °C | eco | 13.6 | 59.26 | 59.94 | 60.22 | 57.36 | 2.64 K | PASS with ECR-0001 |
| +55 °C | nominal | 21.6 | 61.77 | 62.85 | 63.45 | 58.09 | 1.91 K | PASS with ECR-0001; touch guard |
| +55 °C | placement | 25.8 | 63.09 | 64.38 | 65.02 | 58.84 | 1.16 K | PASS with ECR-0001; touch guard |
| +55 °C | high | 34.8 | 65.91 | 67.65 | 68.85 | 59.29 | 0.71 K | RESTRICTED (high mode prohibited >50 °C ambient) |
| −20 °C | standby | 0.05 | −19.98 | −19.98 | −19.98 | −18.99 | 78.99 K | PASS (heater off) |
| −20 °C | nominal | 21.6 | −13.23 | −12.15 | −11.55 | −16.38 | 76.38 K | PASS (heater maintains ≥ −5 °C) |

At +55 °C ambient, eco and nominal modes keep the battery at 57.36 °C and 58.09 °C, below the proposed 60 °C cell limit but above the baseline +55 °C cell limit. High mode is analytically 59.29 °C at +55 °C but is prohibited above 50 °C ambient to preserve margin and limit surface temperature. Surface temperature reaches 61.77 °C in nominal at +55 °C ambient, so external touch guards and hot-surface labels are required (RISK-031).

## 3. Hot-ambient resolution and ECR-0001

The P2 open action OA-01 identified the conflict between SYS-ENV-001 (+55 °C ambient operation) and SYS-PWR-003 (discharge inhibited outside −20 to +55 °C if interpreted as cell temperature). P4 confirms that a sealed 2 kg enclosure with no active cooling cannot hold the battery below +55 °C at +55 °C ambient: even eco mode gives 57.36 °C.

The proposed resolution, recorded in [ECR-0001](../../../01-requirements/change-requests/ECR-0001-thermal-discharge-limit.md), is:

- BMS discharge permitted from −20 to **+60 °C cell temperature**;
- warning at **+55 °C**; continuous current derating from **+50 °C**;
- high-power mode prohibited above **+50 °C ambient**;
- charge window unchanged: **0–45 °C**;
- at +55 °C ambient, only eco/nominal modes are allowed; the 45 min nominal mission remains supported with 48.7 % energy margin;
- external thermal chamber test at −20, +25, +50 and +55 °C, plus hot-surface touch guard verification, required before closure.

**Status:** ECR-0001 is **proposed**, not approved. P4 does not modify SYS-PWR-003. If the ECR is rejected, OA-01 remains open and the baseline cannot claim +55 °C operation.

## 4. Cold-start and heater analysis

At −20 °C the battery heater (10 W) warms the insulated pack (320 J/K, 5 K/W to ambient) from −20 °C to −5 °C. The first-order solution is:

```text
tau = C × R = 320 × 5 = 1600 s
steady rise = P × R = 10 × 5 = 50 K
t = tau × ln(50 / (50 - 15)) = 570.7 s = 9.5 min
preheat energy = 10 W × 570.7 s / 3600 = 1.585 Wh
maintain power at -5 °C = 15 K / 5 K/W = 3.0 W
```

Preheat from the charger uses 1.585 Wh from the charger, not the pack. Maintaining −5 °C for 60 min uses 3.0 Wh from the pack. Charging is inhibited below 0 °C; discharge is permitted to −20 °C cell temperature with the heater maintaining the pack at ≥ −5 °C where possible. If the pack must perform its own preheat, the cold 45 min mission margin falls from 20.8 % to 14.8 %; external preheat is therefore a CONOPS rule (OA-10/RISK-033). No heater, thermostat, cell cold-capacity or chamber test was executed.

## 5. Transient and touch considerations

- Battery time constant is 1600 s (26.7 min); the steady-state hot results are approached within ~30–60 min, so a mission starting at +25 °C and entering +55 °C ambient has transient margin, while a hot-soaked robot starts at the steady values.
- Electronics time constant is ~150 J/K × 0.36 K/W ≈ 54 s; chassis time constant is ~800 J/K × 0.36 K/W ≈ 288 s (5 min). The steady-state model is conservative for short missions.
- Surface temperature exceeds 55 °C at ≥ +50 °C ambient for nominal/high modes (60.9–65.9 °C) and at +55 °C for all modes. Guards, standoffs, warning labels and a BMS/MCU hot-surface warning are required; no touch-temperature standard was tested.
- No solar load, altitude, humidity/condensation, contact resistance, airflow or dust-insulation effects are modelled. The 0.22 m² area and 14.5 W/m²K coefficient are P2 allocations, not measured.

## 6. Limitations and open actions

- No CFD, detailed 3-D thermal network, thermal chamber, solar-load or hardware measurement was executed; the model is lumped analytical only.
- ECR-0001 is proposed; no +55 °C compliance claim is made until approved and chamber-tested (OA-01/RISK-025).
- Hot-surface touch guards and labels require design and test (RISK-031/OA-01).
- Cold heater, thermostat, charge inhibit and −20 °C capacity require bench and chamber test (OA-10/RISK-033).
- Battery mass/resistance/thermal parameters are allocations pending supplier data (OA-02).
