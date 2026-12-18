# ECR-0001 — Battery Discharge Temperature Limit Clarification for +55 °C Ambient Operation

- **Status:** PROPOSED — pending Systems/Safety approval; SRS baseline unchanged
- **Date:** 2026-12-18
- **Raised by:** P4 Power/Energy/Thermal analysis
- **Related requirements:** SYS-PWR-003, SYS-ENV-001, SAF-012, SAF-018
- **Related risks/actions:** RISK-025, OA-01
- **Evidence:** [`04-power-and-energy/thermal/thermal_analysis_report.md`](../../04-power-and-energy/thermal/thermal_analysis_report.md), [`04-power-and-energy/data/p4_analysis_results.json`](../../04-power-and-energy/data/p4_analysis_results.json)

## 1. Problem

SYS-ENV-001 requires operation at −20 to +55 °C ambient. SYS-PWR-003 states that charging shall be inhibited outside 0–45 °C and discharge outside −20 to +55 °C. The P2 preliminary analysis and the P4 lumped thermal model show that a sealed 2 kg enclosure with no active cooling cannot hold the battery below +55 °C when the ambient is +55 °C:

| Mode at +55 °C ambient | Enclosure heat (W) | Battery temperature (°C) | Baseline +55 °C cell limit |
| :--- | ---: | ---: | :--- |
| eco | 13.6 | 57.36 | exceeded by 2.36 K |
| nominal | 21.6 | 58.09 | exceeded by 3.09 K |
| placement | 25.8 | 58.84 | exceeded by 3.84 K |
| high | 34.8 | 59.29 | exceeded by 4.29 K; high mode prohibited above 50 °C ambient |

Adding active cooling (fan or Peltier) conflicts with IP67 sealing, mass (≤ 2.0 kg with 18.4 g headroom at P3) and energy budget; a phase-change material or larger heat spreader cannot remove steady-state heat at 55 °C ambient. The conflict is therefore a requirement-definition issue at the boundary, not a design margin that can be closed within the current baseline text.

## 2. Proposed change

Clarify SYS-PWR-003 as follows (exact wording to be approved by Systems/Safety):

- **Charge:** inhibited outside **0–45 °C cell temperature** (unchanged).
- **Discharge:** inhibited outside **−20 to +60 °C cell temperature**; warning at **+55 °C**; continuous current derating from **+50 °C**; cutoff at **+60 °C**.
- **High-power mode:** prohibited above **+50 °C ambient**; at +55 °C ambient only eco/nominal modes are permitted.
- **Thermal protection:** BMS plus independent hardware comparator implements the cutoff; MCU health logic inhibits arming/placement outside limits.
- **Verification:** external thermal chamber test at −20, +25, +50 and +55 °C ambient with the final enclosure, battery pack, heater and BMS; hot-surface touch guard verification.

No change is proposed to SYS-ENV-001 temperature range, SYS-PWR-001/002/004, charging window, low-temperature discharge limit or any safety requirement. The change does not relax the charge limit and does not permit operation above +60 °C cell temperature.

## 3. Rationale

- Li-ion 18650-class cells commonly permit discharge to 60–75 °C cell temperature; 60 °C is a conservative cell limit with margin to typical datasheet maxima, subject to supplier confirmation (OA-02).
- The P4 thermal model predicts 57.36 °C (eco), 58.09 °C (nominal) and 58.84 °C (placement) at +55 °C ambient, all below 60 °C with 1.16–2.64 K analytical margin.
- The 45 min nominal mission at +55 °C ambient retains 48.7 % energy margin (ageing 0.95); high mode is prohibited above 50 °C ambient, so peak thermal load is excluded.
- The warning at 55 °C and derating from 50 °C give the MCU/BMS time to reduce load and command return before cutoff.
- If the ECR is rejected, the alternative is to reduce the SYS-ENV-001 upper ambient limit for mission operation to +50 °C (with storage to +70 °C) or add active cooling, both of which change the product baseline and mass/IP67 design.

## 4. Impact assessment

| Area | Impact |
| :--- | :--- |
| Requirements | SYS-PWR-003 discharge window text clarified; SYS-ENV-001 unchanged; SAF-012/SAF-018 thresholds updated in BMS specification |
| Architecture | No hardware change: BMS thresholds, NTC sensing, hardware comparator, MCU inhibit and 10 W heater already in the P4 baseline; thermal guards/labels added |
| Mechanical/mass | Hot-surface guards and labels only; battery bay insulation and 10 W heater within the 300 g battery allocation; mass change estimated < 10 g, to be confirmed in P3/P4 BOM update |
| Energy | No change to the 45 min/90 min profiles; high mode excluded above 50 °C ambient; eco/nominal at +55 °C retained |
| Safety | Cell limit remains bounded and independently protected; charge window unchanged; no payload authority added; no release path affected |
| Verification | Thermal chamber and hot-surface tests added to P9/P12 external campaign; no test executed in P4 |
| Schedule | Approval required before CDR thermal closure; chamber test before P9 thermal sign-off |

## 5. Disposition

**PROPOSED — not approved.** Until approval, the SYS-PWR-003 baseline wording remains unchanged, OA-01 remains open and the project makes no +55 °C compliance claim. P4 analysis reports the +55 °C results as "pass with ECR-0001 (proposed)" only. Approval, rejection or modification shall be recorded in this ECR and reflected in the requirements baseline through the normal change process.
