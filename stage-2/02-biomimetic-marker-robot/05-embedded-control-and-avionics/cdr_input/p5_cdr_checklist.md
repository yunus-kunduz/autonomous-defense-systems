# P5 CDR Input Checklist — Embedded Control, Real-Time Firmware and Electronics

- **Baseline:** P5 (2026-12-18), revision P5-RevA
- **Status:** Self-assessed PASS for CDR input at host-reference level; target build `BLOCKED_NOT_EXECUTED`, no bench, HIL, environmental, EMC or field evidence
- **Related:** [P5 README](../README.md), [P5 verification summary](../../../12-results-and-evidence/p5/p5_verification_summary.md), [Firmware architecture](../architecture/firmware_architecture.md), [Dual-processor partition and IPC](../architecture/dual_processor_partition_and_ipc.md), [PCB design intent](../electronics/pcb_design_intent.md)

## 1. Exit criteria

P5 exit criterion from the phase plan: *Strict C11 firmware baseline builds clean; host unit tests, static analysis, rule scan and coverage pass; scheduler/watchdog/motor/BMS/payload-gate logic verified on host; dual-processor partition and IPC design complete; PCB/electronics design intent documented; CDR gate passed.*

| Exit item | Result | Evidence |
| :--- | :--- | :--- |
| Strict C11 firmware baseline builds clean on host | PASS — 12 production + 10 test sources with strict `-Werror` C11 flags; 0 warnings/errors | `firmware/reports/host_verification.json` |
| Host unit tests pass | PASS — 30/30 tests, 4,449 checks, 0 failures | `host_verification.json` |
| Static analysis passes | PASS — GCC `-fanalyzer` 0 warnings on 12 production sources; UBSan 0 failures; ASan not available in this container | `host_verification.json` |
| Rule scan passes | PASS — 40 files scanned, 0 forbidden identifiers, 0 unauthorized protected-HAL calls; protected functions only defined in `src/hal_sim.c` and `target/hal_target_stm32h7.c`, called by `src/payload_gate.c` | `host_verification.json` |
| Coverage passes | PASS — 94.74 % lines (1,982/2,092), 80.99 % branch-taken (1,214/1,499) against 90 % / 70 % thresholds; host structural coverage only, not MC/DC | `host_verification.json` |
| Scheduler/watchdog logic verified on host | PASS — 8 tasks, 100 ms hyperperiod, 41.9 % budget utilization / 58.1 % headroom; 20 ms watchdog with 15 ms margin; deadline/budget faults tested | `test_scheduler.c`, `test_watchdog.c`, `test_app.c`, `p5_task_timing.csv` |
| Motor/BMS/payload-gate logic verified on host | PASS — motor limits/faults/service reset; BMS CRC/state flow/telemetry loss/fault service; gate interlocks, arm/site/approval guards, release-ready no-actuation-on-loss, confirmation faults, tamper reset and fresh-arm requirement | `test_motor.c`, `test_bms.c`, `test_payload_gate.c` |
| Dual-processor partition and IPC design complete | PASS (design) — authority matrix, frame layout, ranges, CRC/sequence/timestamp rules, 100 ms frame timeout, 300 ms heartbeat, 300 ms BMS timeout, bandwidth 32.0 kbit/s (0.4 % of 8 Mbit/s SPI); only advisory/telemetry frames implemented, `SITE_STATUS`/`ACK` reserved | `dual_processor_partition_and_ipc.md`, `p5_ipc_contract.csv` |
| PCB/electronics design intent documented | PASS (design intent) — board partition, STM32H7 pin/peripheral map, latch/E-stop/watchdog chains, stackup/layout/EMC rules; no schematic, layout, BOM release or board test | `pcb_design_intent.md`, `target/target_pinmap.h` |
| Target build and measurement | **BLOCKED_NOT_EXECUTED** — `arm-none-eabi-gcc` and STM32CubeH7 vendor package absent; target HAL passes host strict-C11 syntax check only | `host_verification.json` |

## 2. P5 deliverables

| Deliverable | Present | Checked |
| :--- | :--- | :--- |
| P5 README and scope boundary | Yes | Summary, deliverables, key results, open actions |
| Firmware architecture | Yes | Module map, task budget, safe state, gate invariants, BMS/gait/motor/config/log, limitations |
| Dual-processor partition and IPC design | Yes | Authority matrix, frame format, ranges, timeouts, failure handling, security gaps stated |
| PCB/electronics design intent | Yes | Pin map, safety chain, grounding/EMC rules, verification checklist |
| C11 firmware baseline | Yes | 12 sources, 14 headers, 30 host tests; deterministic simulated HAL |
| Target HAL mapping | Yes | STM32H743/H747 pin map and register-level mapping; not target-built |
| Host verification runner and reports | Yes | Strict build, tests, analyzer, UBSan, gcov, stack usage, rule scan; reports regenerated |
| P5 analysis generator, JSON and CSVs | Yes | Task timing, memory map, IPC contract, traceability, input/tree hashes, deterministic |
| P5 parameters | Yes | `p5_parameters.json` cross-checked against `mkr_config.h` |
| P5 traceability | Yes | 16 artefact-to-requirement links, requirement IDs verified against P1 baseline |
| P5 verification summary | Yes | Commands, results, 30-test inventory, limitations |
| P5 CDR checklist | Yes | This document |

## 3. Safety boundary checks

| Check | Result |
| :--- | :--- |
| Single placement gate preserved; no second release path | PASS — only `src/payload_gate.c` calls protected latch-enable/cell-driver HAL functions; scan passes |
| SoC has no actuator or payload authority | PASS (design) — no shared chip-select/latch/motor path; IPC advisory validated and clamps against active configuration; heartbeat and advisory loss fault to safe stop |
| BMS has no payload release authority | PASS — firmware BMS module contains no protected-HAL call and can only remove health permission |
| Latch rail requires physical arm switch AND MCU `LATCH_ENABLE` | PASS (design intent) — hardware AND gate, rail continuity interlock, reset-low output; not built or tested |
| One-hot bounded pulse | PASS (host + design) — 8 cells, one-hot max 1, ≤ 1.0 s / ≤ 0.5 A / ≤ 2.5 J; `RELEASE_READY` entry does not energise a cell driver; losses before/at confirmation fault and clear outputs |
| Watchdog / safe-state latching | PASS (host) — service only when all deadlines and safety conditions pass; missed deadlines, late cycles, E-stop, tamper, BMS/SoC loss and motor/gait faults latch `FAULT` or `FAULT_LOCKED` and disable/brake motors |
| Tamper response non-destructive and fail-closed | PASS (host) — zeroize keys, cancel arm, `FAULT_LOCKED`; re-arm denied with `PG_DENY_SERVICE`; no destructive response |
| No mine, explosive, incendiary, pyrotechnic, hidden debris, weapon, effector, targeting, covert or test-bypass function | PASS — source rule scan 0 forbidden identifiers; narrative scope boundary preserved |
| No certification, compliance, target, bench, HIL, EMC or field evidence claimed | PASS — target build and all physical tests explicitly not executed |

## 4. Open actions

| ID | Action | Due |
| :--- | :--- | :--- |
| OA-01 | Approve/reject ECR-0001; thermal chamber test; hot-surface guard verification | CDR / P9 |
| OA-02 | Supplier cell/BMS/actuator/avionics data; replace allocations | CDR |
| OA-04 | External bench, UN 38.3/IEC 62133, chamber, EMC, HIL, endurance, field verification | P9–P12 |
| OA-05 | Actuator torque/mass selection or gait duty restriction | CDR |
| OA-07 | Production sealing/gasket/breather/IP67 plan | CDR / P9 |
| OA-08 | Detailed FEA/CFD, full 3D CAD/CAM, first-article inspection | CDR / P9 |
| OA-09 | BMS protection coordination and fault-injection test | P9 |
| OA-10 | Cold-weather CONOPS/heater/charge-inhibit bench and chamber verification | P9 |
| OA-11 | Schematic capture, PCB layout, DRC/LVS, SI/PI, component selection, ESD/transient and EMC pre-compliance; no EDA output exists | P9 |
| OA-12 | ARM toolchain + STM32CubeH7 package; target build, peripheral bring-up, target WCET/stack/interrupt timing; second static analyzer | P9 |
| OA-13 | AES-256-GCM link framing, secure boot/update, key lifecycle/zeroization, tamper backup domain | P6–P9 |
| OA-14 | SoC perception/planning service, SPI slave driver, ownership line, reserved `SITE_STATUS`/`ACK` frames, HIL integration | P6–P9 |

## 5. Gate recommendation

**Self-assessed PASS for CDR input at host-reference level**, conditional on target toolchain/build (OA-12) and schematic/PCB realization (OA-11), with ECR-0001 (OA-01) and supplier data (OA-02) still open from P4. No certification, compliance, target, bench, environmental, EMC, HIL or field claim is made. The P5 host baseline closes the CDR-level firmware architecture and negative-case control logic on a deterministic host HAL; it does not close target timing, electrical safety-chain validation or integrated HIL/field readiness, which remain P9–P12 actions. A self-assessed pass is not external approval and no certification is claimed.
