# Embedded Control, Real-Time Firmware and Electronics (P5)

- **Baseline:** P5 (2026-12-18), revision P5-RevA
- **Status:** Complete at host-reference level — strict C11 firmware baseline builds clean, 30 host tests pass, GCC `-fanalyzer` reports 0 warnings, UBSan passes, coverage exceeds gates, and the single-release-path rule scan passes. Target build is **BLOCKED_NOT_EXECUTED** (ARM toolchain and STM32CubeH7 vendor package absent). CDR input with open actions OA-01/OA-02/OA-04/OA-07/OA-08/OA-09/OA-10 carried forward plus OA-11/OA-12/OA-13/OA-14.
- **Related:** [Firmware architecture](architecture/firmware_architecture.md), [Dual-processor partition and IPC](architecture/dual_processor_partition_and_ipc.md), [Electronics and PCB design intent](electronics/pcb_design_intent.md), [Firmware README](firmware/README.md), [P5 CDR checklist](cdr_input/p5_cdr_checklist.md), [P5 verification summary](../../12-results-and-evidence/p5/p5_verification_summary.md), [P5 traceability](data/p5_traceability.csv)

## 1. Summary

P5 establishes the deterministic C11 real-time firmware baseline for the STM32H7-class MCU, the dual-processor authority partition and IPC contract, and the electronics/PCB design intent. The MCU owns every actuator and payload output; the application SoC computes perception/SLAM/planning advisories only and has no electrical or software path to the latch rail or cell drivers. The single placement gate (`payload_gate.c`) is the sole caller of the protected latch-enable and cell-driver HAL functions, and a source rule scan enforces that rule.

The baseline contains 12 production sources (14 headers), 10 test sources (2 headers), a documented STM32H743/H747 target HAL mapping and 30 host tests. Strict C11 host build passes with **4,449 checks / 0 failures**. GCC `-fanalyzer` reports **0 warnings** on 12 production sources; UBSan passes; gcov reports **94.74 % line coverage** (1,982/2,092) and **80.99 % branch-taken** (1,214/1,499), above the 90 % / 70 % gates. The host build provides deterministic simulated HAL evidence only; target, bench, HIL, EMC and field evidence are not claimed.

The eight-task cyclic executive has a 200 Hz base tick, a 100 ms hyperperiod and **41.9 % worst-case budget utilization** (**58.1 % headroom**). The 20 ms watchdog has **15 ms margin** over the 5 ms base tick. IPC frames are 36 B advisory and 44 B telemetry, 4,000 B/s = **32.0 kbit/s** aggregate at 50 Hz each, **0.4 %** of the planned 8 Mbit/s SPI clock. The BMS interface exposes 10 states/24 transitions and the placement gate implements 8 states, 13 linear transitions, 3 global transitions and 11 release interlocks with a bounded one-hot pulse (≤ 1.0 s, ≤ 0.5 A, ≤ 2.5 J at 5.0 V). Host ABI state footprint is 4,624 bytes plus a 32,768-byte stack reservation (3.57 % of 1 MiB SRAM, no heap); target measurement is not executed.

## 2. Scope boundary

This phase preserves the civil/industrial scope fixed in [ADR-0001](../../00-program-management/decisions/ADR-0001-product-scope-and-safety-boundary.md) and the visible, recoverable marker payload with a single fail-closed placement gate in [ADR-0002](../../00-program-management/decisions/ADR-0002-visible-recoverable-marker-payload.md). No mine, explosive, incendiary, pyrotechnic actuator, hidden or injury-causing debris, weapon, effector, targeting/engagement function, covert placement, destructive anti-tamper, test bypass or second release path is introduced. The BMS interface has no payload authority: it can only inhibit arming, motion and placement through health flags. The SoC has no actuator or payload authority. Tamper response is limited to key zeroization, safe-lock and `FAULT_LOCKED`; no destructive response exists.

## 3. Deliverables

| Deliverable | Path | Result |
| :--- | :--- | :--- |
| Firmware architecture | [`architecture/firmware_architecture.md`](architecture/firmware_architecture.md) | Module map, 8-task cyclic executive, safe-state integration, gate sequencing, BMS/gait/motor/config/log rules, host results and target limitations |
| Dual-processor partition and IPC | [`architecture/dual_processor_partition_and_ipc.md`](architecture/dual_processor_partition_and_ipc.md), [`data/p5_ipc_contract.csv`](data/p5_ipc_contract.csv) | Authority matrix, frame layout, ranges, sequence/timestamp/CRC rules, timeout margins, bandwidth and failure handling |
| Electronics and PCB design intent | [`electronics/pcb_design_intent.md`](electronics/pcb_design_intent.md) | Board partition, STM32H7 pin/peripheral map, latch/E-stop/watchdog safety chains, stackup/layout/EMC rules, verification checklist |
| Real-time firmware baseline | [`firmware/`](firmware/README.md) | 12 C11 production sources, 14 headers, 10 test sources, 2 test headers; strict host build clean |
| Target HAL mapping | [`firmware/target/target_pinmap.h`](firmware/target/target_pinmap.h), [`firmware/target/hal_target_stm32h7.c`](firmware/target/hal_target_stm32h7.c) | Documented STM32H743/H747 GPIO/timer/IWDG/DWT mapping; host strict-C11 syntax check only; target build blocked |
| Host verification runner | [`firmware/scripts/run_host_checks.py`](firmware/scripts/run_host_checks.py) | Stdlib-only strict build, 30 tests, analyzer, UBSan, coverage, stack-usage and rule scan |
| Host verification report | [`firmware/reports/host_verification.md`](firmware/reports/host_verification.md), [`firmware/reports/host_verification.json`](firmware/reports/host_verification.json) | 30/30 tests, 4,449 checks, 0 analyzer warnings, coverage 94.74 % / 80.99 %, rule scan PASS, target build BLOCKED_NOT_EXECUTED |
| P5 analysis reference model | [`analysis/run_p5_analysis.py`](analysis/run_p5_analysis.py) | Python stdlib; regenerates results JSON, timing/memory/IPC CSVs and P5 traceability; inputs hashed |
| P5 analysis results | [`data/p5_analysis_results.json`](data/p5_analysis_results.json) | Machine-readable task budget, watchdog, IPC, memory, gate, BMS and firmware inventory results |
| P5 design parameters | [`data/p5_parameters.json`](data/p5_parameters.json) | Source-of-truth P5 constants and contracts (schema 1.0), cross-checked against `mkr_config.h` |
| P5 traceability | [`data/p5_traceability.csv`](data/p5_traceability.csv) | 16 artefact-to-requirement links |
| P5 CDR checklist | [`cdr_input/p5_cdr_checklist.md`](cdr_input/p5_cdr_checklist.md) | Exit-criteria, deliverable, safety-boundary and open-action checks |
| P5 evidence summary | [`../../12-results-and-evidence/p5/p5_verification_summary.md`](../../12-results-and-evidence/p5/p5_verification_summary.md) | Commands, numeric results, 30-test inventory, limitations |

## 4. Key results

| Check | Result | Evidence |
| :--- | :--- | :--- |
| Strict C11 host build | PASS with `-Wall -Wextra -Werror -Wpedantic -Wconversion -Wshadow -Wstrict-prototypes -Wmissing-prototypes -Wdouble-promotion -Wundef -Wformat=2 -Wcast-qual -Wswitch-enum`; 12 production + 10 test sources | `host_verification.json` |
| Host tests | **30/30 passed**, **4,449 checks**, **0 failures** | `host_verification.json` |
| GCC static analyzer | `-fanalyzer` on 12 production sources: **0 warnings** | `host_verification.json` |
| UBSan | `-fsanitize=undefined -fno-sanitize-recover=all`: **PASS**, 4,449 checks, 0 failures; ASan unavailable in this container and not claimed | `host_verification.json` |
| Structural coverage | **94.74 % lines** (1,982/2,092), **80.99 % branch-taken** (1,214/1,499); gates 90 % / 70 %; host only, not MC/DC | `host_verification.json` |
| Source rule scan | 40 files scanned; 0 forbidden identifiers; 0 unauthorized protected-HAL calls; definitions only `src/hal_sim.c` + `target/hal_target_stm32h7.c`; caller only `src/payload_gate.c` (plus HAL bodies) | `host_verification.json` |
| Task budget | 8 tasks; base tick 200 Hz (5 ms); hyperperiod 100 ms; worst-case budget **41,900 µs = 41.9 %**, headroom **58.1 %** | `p5_task_timing.csv` |
| Watchdog | 20 ms timeout vs 5 ms base tick; **15 ms margin (75 %)**, four base ticks per timeout; service gated on all deadlines healthy | `p5_analysis_results.json` |
| IPC | header 16 B + CRC 4 B; max payload 42 B / frame 64 B; advisory 36 B @ 50 Hz, telemetry 44 B @ 50 Hz; **32.0 kbit/s**, **0.4 %** of 8 Mbit/s SPI; 100 ms frame timeout (80 ms margin), 300 ms heartbeat (2 edges, 100 ms margin) | `p5_ipc_contract.csv` |
| Memory | host ABI app state 4,624 B + 32,768 B stack reservation + 0 heap = 37,392 B = **3.57 %** of 1 MiB SRAM; flash not measured; **target NOT_EXECUTED** | `p5_memory_map.csv` |
| Placement gate | 8 states / 13 linear / 3 global transitions / 11 interlocks; 8 cells; one-hot max 1; ≤ 1.0 s, ≤ 0.5 A, 5.0 V → **≤ 2.5 J**; confirmation 2.0 s; approval 30 s; `RELEASE_READY` entry does not energise a cell driver | `p5_analysis_results.json` |
| BMS interface | 10 states / 24 transitions; 300 ms timeout = 3 missed 10 Hz frames; precharge 2.0 s / 18.0 V; discharge −20/50/55/60 °C; charge 0–45 °C; reserve 20 %, safe-stop 5 %; no payload authority | `p5_analysis_results.json` |
| Target build | **BLOCKED_NOT_EXECUTED** — no `arm-none-eabi-gcc`, no STM32CubeH7 vendor package; HAL mapping passes host syntax check only | `host_verification.json` |

## 5. Open actions carried forward

| ID | Action | Owner | Due | Risk |
| :--- | :--- | :--- | :--- | :--- |
| OA-01 | Approve or reject ECR-0001 (60 °C cell discharge cutoff, warning 55 °C, derate 50 °C, high mode prohibited >50 °C ambient); thermal chamber test at −20/+55 °C; touch guards | Systems + Safety + Power | CDR / P9 | RISK-025, RISK-031 |
| OA-02 | Confirm supplier cell/BMS mass, actuator mass/power, avionics power/capacity; no supplier data selected | Power + Systems | CDR | RISK-003, RISK-007, RISK-026 |
| OA-04 | Execute external bench, UN 38.3/IEC 62133, thermal chamber, EMC, HIL, endurance and field verification; none executed | V&V + Systems | P9–P12 | RISK-007, RISK-008, RISK-019 |
| OA-05 | Select actuator ≥ 2.0 N·m continuous / ≥ 3.0 N·m peak within 25 g or restrict gait duty | Mechanical + Power | CDR | RISK-026 |
| OA-07 | Production sealing, gasket, breather, IP67 plan and material coupons remain open | Manufacturing + Materials | CDR / P9 | RISK-015, RISK-030 |
| OA-08 | Detailed FEA/CFD, full 3D CAD/CAM and first-article inspection remain open | Mechanical + V&V | CDR / P9 | RISK-019 |
| OA-09 | BMS protection coordination and fault-injection test; no BMS hardware or HIL test executed | Power + Safety + V&V | P5 / P9 | RISK-007, RISK-032 |
| OA-10 | Cold-weather CONOPS and heater control verification; −20 °C capacity/sag, heater thermostat, charge inhibit | Power + Systems + V&V | P9 | RISK-006, RISK-033 |
| OA-11 | Schematic capture, PCB layout, DRC/LVS, SI/PI, component selection, ESD/transient and EMC pre-compliance for HW-MCU/HW-POWER/HW-PAYLOAD/HW-SOC carrier; no EDA output or board exists | Electronics + V&V | P9 | RISK-008, RISK-018 |
| OA-12 | Obtain ARM toolchain + STM32CubeH7 package; build target image, bring up peripherals and measure target WCET, stack high-water, interrupt latency and watchdog margins; second static analyzer (cppcheck/clang-tidy) absent | Firmware + V&V | P9 | RISK-018 |
| OA-13 | Implement and verify AES-256-GCM link framing, secure boot/update, key lifecycle/zeroization and tamper backup domain; not in the P5 host baseline | Firmware + Security | P6–P9 | RISK-010, RISK-028 |
| OA-14 | SoC-side perception/planning service, SPI slave driver, ownership line and reserved `SITE_STATUS`/`ACK` frames; HIL integration with MCU | Autonomy + Firmware | P6–P9 | RISK-008, RISK-022 |

## 6. Honesty rule

All P5 firmware results are host-reference results using a deterministic simulated HAL and GCC on the host. No target image was compiled or run; no board, schematic, PCB, bench, HIL, environmental, EMC, endurance or field test was executed. In short: no bench, no target and no field evidence exists. No target WCET, target stack high-water, SPI timing, EMC compliance, certification or production-release claim is made. The target HAL mapping is design intent only. ECR-0001 remains **proposed**, not approved; the SRS baseline is unchanged. `SITE_STATUS`/`ACK` frames, cryptographic link protection, secure boot and the tamper backup domain are not implemented in the P5 firmware baseline and remain open actions.
