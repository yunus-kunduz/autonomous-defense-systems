# Preliminary Mass, Power, Energy, and Thermal Budgets (P2)

- **Baseline:** P2 (2026-12-18)
- **Status:** Preliminary analytical allocation (verification level A). Values are allocations for P3/P4 verification, not measured results.
- **Machine-readable companion:** [`preliminary_budgets.json`](preliminary_budgets.json)
- **Related:** [Mechanical architecture](../mechanical-architecture/mechanical_architecture.md), [Electrical architecture](../electrical-architecture/electrical_avionics_architecture.md), [System architecture](../system-architecture/system_architecture.md)

## 1. Mass budget

| Item | Allocation (kg) | Notes |
| :--- | ---: | :--- |
| Chassis, primary 7075-T6 structure and fasteners | 0.18 | Aggressive; requires pocketing/topology optimisation and FEA in P3 |
| Leg actuators, 18 units | 0.45 | 25 g per actuator including gearbox and encoder; aggressive |
| Leg structure, bearings, feet | 0.18 | Carbon tube/plate links, aluminium brackets, 18 sealed joints, 6 feet |
| Avionics, boards, SoC module, sensors, harness | 0.27 | MCU, SoC, power board, payload board, radio, sensors, wiring |
| Battery pack, BMS, case | 0.30 | 6S1P 18650-class 3.0 Ah, 66.6 Wh nominal |
| Payload cassette mechanism | 0.08 | Frame, 8 nominal latches, sensors, arm switch, guides |
| Seals, covers, E-stop, misc | 0.09 | Gaskets, breather, connectors, status lights, fasteners |
| **Dry mass (sum without payload)** | **1.55** | |
| Payload, 8 nominal visible markers/sensor nodes | 0.45 | 56.25 g average per cell at 8 cells; 6 cells → 75 g/cell, 12 cells → 37.5 g/cell |
| **Design total** | **2.00** | Requirement: 1.0–2.0 kg total, payload 20–30% |
| **Payload fraction** | **22.5%** | Within 20–30% target with 2.5 percentage-point margin above the lower bound |

**Finding:** the 2.0 kg total is at the upper requirement limit, and chassis 0.18 kg plus actuators 25 g/unit are the most aggressive allocations. There is no positive mass margin at the requirement ceiling (headroom would only exist if total mass is reduced to 2.0 kg or below; mass must be held ≤ 2.0 kg). P3 CAD/FEA and supplier data must confirm or rebalance the allocation. Tracked as RISK-003 and RISK-026 (open action OA-02).

## 2. Energy and endurance

### 2.1 Pack and usable energy

| Parameter | Value | Basis |
| :--- | ---: | :--- |
| Series cells / nominal voltage | 6S / 22.2 V (18.0–25.2 V) | 6S Li-ion |
| Pack capacity | 3.0 Ah | 18650-class cells |
| Pack energy | 66.6 Wh | 22.2 V × 3.0 Ah |
| Usable depth of discharge | 80% | 53.28 Wh usable |
| Reserve retained at end of mission | 20% of usable = 10.656 Wh | Requirement ≥ 20% reserve |
| Mission energy available (full charge) | 42.624 Wh | 53.28 − 10.656 Wh |
| BMS continuous / peak current | 15 A / 30 A | 30 A peak headroom for actuator transients |
| Peak actuator allocation | 216 W (~9.7 A at 22.2 V) + avionics; ~10.6 A total allocation | Below 15 A continuous BMS |

### 2.2 Load modes and endurance

| Mode | SoC/NPU (W) | Motors 18 joints (W) | Sensors/radio (W) | MCU/misc (W) | Total (W) | Endurance at 42.624 Wh (min) | Energy used at 45 min (Wh) | Remaining usable after 45 min |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Eco | 5.0 | 18.0 | 3.0 | 1.0 | 27.0 | 94.7 | 20.25 | 33.03 Wh (62.0%) |
| Nominal | 10.0 | 27.0 | 3.8 | 1.1 | 41.9 | 61.0 | 31.42 | 21.86 Wh (41.0%) |
| High | 15.0 | 36.0 | 3.8 | 1.1 | 55.9 | 45.8 | 41.92 | 11.36 Wh (21.3%) |

- All three modes complete at least 45 min while retaining ≥ 20% of usable energy (high mode at 45 min retains 21.3%, i.e. 11.36 Wh vs 10.656 Wh reserve).
- Nominal mode (61.0 min) sits inside the 45–90 min target. Eco mode (94.7 min) exceeds 90 min; a 28.4 W eco ceiling yields 90 min, so the planner can throttle eco for mission time or reserve. High mode (45.8 min) is only for short bursts and sits close to the lower endurance bound — any load growth or battery ageing will violate 45 min, so high mode must be time-limited by the energy manager.
- The 45.8 min high-mode result relies on 20% usable reserve only; 90 min in high mode is not possible within the 2.0 kg pack allocation.

### 2.3 Standby budget (72 h)

| Standby item | Average power (mW) |
| :--- | ---: |
| MCU, PMIC, RTC | 25 |
| Always-on tamper domain | 5 |
| Radio wake and listen (duty-cycled) | 60 |
| Sensors average | 10 |
| Converter quiescent and leakage | 20 |
| **Total** | **120 mW** |

72 h × 0.12 W = **8.64 Wh**, which is 16.2% of usable energy and below the 20% reserve (10.656 Wh). If a full 72 h standby precedes a mission without recharge, mission energy available while retaining the 20% reserve falls to 53.28 − 10.656 − 8.64 = **33.98 Wh**: eco 75.5 min, nominal 48.7 min, high 36.5 min. Therefore, after a full 72 h standby, high mode cannot meet 45 min and the energy manager must use eco/nominal or recharge first. Requirement SYS-PWR-002 is met for standby and separately for active mission on a full charge; combined standby-plus-mission duty is constrained by energy accounting and must be stated in the CONOPS/planning rules (P4 refinement).

### 2.4 Sensor-node primary cell

| Parameter | Value |
| :--- | ---: |
| Cell class | Li-SOCl2 ER14505-class, 3.6 V, 2.4 Ah |
| Cell energy | 8.64 Wh |
| Usable fraction (70%) | 6.048 Wh |
| Required standby | 30 days = 720 h |
| Average power budget | 0.5 mW |
| Energy for 30 days | 0.36 Wh (6.0% of usable) |

The sensor-node budget leaves >90% margin for reporting duty, temperature, and ageing, subject to P4/P8 detail design and low-power validation.

## 3. Thermal budget (preliminary)

| Parameter | Value | Basis |
| :--- | ---: | :--- |
| Effective external enclosure area | 0.22 m² | 300 × 250 × 180 mm envelope, covers/base, minus feet/mounts |
| Combined natural convection + radiation coefficient | 14.5 W/m²K | ~8 W/m²K convection + ~6.5 W/m²K radiation at ~330 K |
| Surface thermal resistance | 0.313 K/W | 1 / (14.5 × 0.22) |
| Internal dissipation eco / nominal / high | 27.0 / 41.9 / 55.9 W | Same load allocation as the power budget |
| Surface rise eco / nominal / high | 8.5 / 13.1 / 17.5 K | P × R |
| Surface temperature at 25 °C ambient | 33.5 / 38.1 / 42.5 °C | 25 + rise |
| Surface temperature at 55 °C ambient | 63.5 / 68.1 / 72.5 °C | 55 + rise |

**Finding (open action OA-01):** the sealed enclosure rejects heat only through its external surfaces. At +55 °C ambient, even eco mode predicts an enclosure surface above +55 °C, and internal battery/SoC temperatures would be higher. This conflicts with SYS-PWR-003 (“discharge outside −20 to +55 °C” inhibited) if the limit is interpreted as cell temperature, while SYS-ENV-001 requires operation at −20 to +55 °C ambient. The P2 baseline mitigates with hot-ambient derating, thermal isolation of the battery bay, conduction to the chassis, and temperature-based RTH; but full compliance cannot be claimed. P4 must build a detailed thermal model, define BMS thresholds, and raise a requirement clarification/ECR (e.g., ambient vs cell-temperature interpretation and derated endurance limits at +55 °C). Tracked as RISK-025.

**Thermal design controls:** no active fan (IP67 sealing); SoC heat spreader/thermal pad to chassis top plate; MCU/power board thermal pads to chassis; motor heat into leg brackets/links; battery in a monitored bay with NTC and thermal pad/isolation; temperature sensors on battery, power board, MCU, SoC, and motors; `CMP-ENV`/`CMP-PWR` derating and arming inhibit outside limits. Internal conduction gradients, transient heat capacity, solar load, and enclosure contact resistance are not modelled in P2 and must be added in P4.

## 4. Budget assumptions and limitations

- All values are allocations derived from requirements, hand calculations, and engineering judgement; no component datasheets, measured loads, CAD mass properties, FEA, CFD, or thermal chamber data have been used in P2.
- SoC power (5/10/15 W) and motor power (18/27/36 W average at system level) are placeholders to be replaced by measured P4/P5/P6 data. Motor peak allocation (216 W) is an envelope, not a simultaneous measured peak.
- Battery ageing (SoH < 100%), cold-temperature capacity loss, and voltage sag are not included; P4 must add margins and cold-weather derating.
- Hot-ambient operation, standby-plus-mission energy, and mass closure are open items carried into P3/P4 and tracked in the risk register (RISK-003, RISK-006, RISK-025, RISK-026).
