# Real-Time Firmware Architecture (P5)

- **Baseline:** P5 (2026-12-18), revision P5-RevA
- **Status:** Complete at host-reference level; strict C11 host build, host tests, GCC static analyzer, UBSan, structural coverage and source rule scan pass. Target build and target timing are **BLOCKED_NOT_EXECUTED** (ARM toolchain and STM32CubeH7 package absent).
- **Related:** [P5 README](../README.md), [Dual-processor partition and IPC](dual_processor_partition_and_ipc.md), [PCB design intent](../electronics/pcb_design_intent.md), [P2 software architecture](../../02-architecture/software-architecture/software_architecture.md), [P5 verification summary](../../12-results-and-evidence/p5/p5_verification_summary.md)

## 1. Design goals and boundary

The real-time MCU firmware is a deterministic, statically allocated C11 cyclic executive that owns every actuator and payload output. The application SoC has no electrical path to motor drivers, the latch rail or any cell driver. The firmware baseline preserves the [ADR-0001](../../00-program-management/decisions/ADR-0001-product-scope-and-safety-boundary.md) scope and the [ADR-0002](../../00-program-management/decisions/ADR-0002-visible-recoverable-marker-payload.md) single fail-closed placement gate. It contains no second release path, no test bypass, no dynamic memory allocation and no hidden or hazardous payload function.

All results in this document are host-reference results. No target binary, bench, HIL, environmental, EMC or field evidence is claimed. The target build is not executed and no bench test has been run.

## 2. Module map

| Module | Source | Responsibility | Primary requirements |
| :--- | :--- | :--- | :--- |
| Scheduler | `firmware/src/scheduler.c` | Fixed-rate dispatch, per-task period/budget monitoring, deadline and overrun counters | SYS-AVN-001, SYS-OPS-001, SWR-ARC-002, SAF-007, SAF-009 |
| Watchdog | `firmware/src/watchdog.c` | Accepts watchdog service only when the caller reports a healthy safety cycle; counts rejected services | SYS-AVN-001, SYS-OPS-001, SWR-PWR-003, SAF-007, SAF-009 |
| Gait/IK | `firmware/src/gait.c` | Conservative tripod gait, 3-DOF inverse/forward kinematics, reachability, static-margin monitor | SYS-MEC-001..003, SYS-AUT-002, SWR-CTL-001, SWR-CTL-003, SAF-021 |
| Motor | `firmware/src/motor.c` | 18-joint target tracking, PWM slew limit, position/velocity/current/temperature limits, derating, faults and service reset | SYS-AVN-001, SYS-MEC-002/003, SYS-OPS-001, SYS-AUT-002, SWR-CTL-002/004, SAF-010, SAF-021 |
| BMS interface | `firmware/src/bms.c` | CRC-8 telemetry ingest, 10-state/24-transition handshake, precharge, discharge/charge FET requests, 300 ms telemetry timeout, health gating | SYS-PWR-001..004, SWR-PWR-001..003, SAF-012 |
| Placement gate | `firmware/src/payload_gate.c` | SM-PG-001: 8 states, 13 transitions, 3 global transitions, 11 release interlocks, one-hot bounded pulse; sole caller of protected HAL functions | SYS-PAY-001..004, SWR-PAY-001..004, SAF-001..004, SAF-008, SAF-013, SAF-015, SAF-016 |
| Configuration | `firmware/src/config_store.c` | Magic/schema/version/hardware-revision/CRC-32/nonzero-hash/range validation with pending-to-active atomic commit | SYS-AVN-003, SYS-OPS-003, SWR-ARC-003, SAF-013 |
| IPC | `firmware/src/ipc.c` | Versioned CRC-32 framing, advisory range/freshness/sequence checks, heartbeat-edge supervision and 300 ms SoC liveness | SYS-AVN-001, SYS-OPS-003, SWR-ARC-001, SAF-008 |
| Log | `firmware/src/log.c` | 64-record critical-preserving ring with per-record CRC-32 and corruption count | SYS-COM-003, SYS-OPS-004, SWR-ARC-004, SAF-017 |
| CRC | `firmware/src/crc.c` | CRC-32 (IEEE 802.3 reflected, `0xEDB88320`) and CRC-16/CCITT-FALSE primitives | SWR-ARC-001, SWR-ARC-004 |
| HAL | `firmware/src/hal_sim.c`, `firmware/target/hal_target_stm32h7.c` | Deterministic host HAL; documented STM32H743/H747 target mapping in `target/` | SYS-AVN-002/003, SWR-AVN-001, SAF-022 |
| Application | `firmware/src/app.c` | Wires eight tasks, modes, faults, BMS/IPC/config/gate health and safe-stop integration | SYS-AVN-001, SYS-OPS-001/002, SWR-ARC-002, SAF-006, SAF-007, SAF-009 |

Header-only contracts are in `firmware/include/` (14 headers); 10 host test sources and 2 test headers are in `firmware/tests/`. The firmware tree contains 40 files and 7,755 source/header/test/target lines at this baseline.

## 3. Execution model and timing budget

The scheduler is a deterministic fixed-rate cyclic executive with a 200 Hz base tick (5 ms). Each task declares an integer rate dividing 200 Hz and a worst-case execution budget. `sched_run_cycle()` runs every task whose `next_run_us` is due, records `max_exec_us`, and increments deadline-miss and budget-overrun counters. Any invocation after the due time is a deadline miss. A budget overrun increments both budget-overrun and deadline-miss counters. The watchdog task services the independent watchdog only when all deadlines are met, no motor fault is present, the gate is not `FAULT_LOCKED`, and the application mode is neither `FAULT` nor `SAFE_STOP`.

| Task | Component | Rate (Hz) | Period (µs) | Budget (µs) | CPU budget share | Runs per 100 ms |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| safety | CMP-SAFE | 200 | 5,000 | 500 | 10.0 % | 20 |
| gait | CMP-GAIT | 200 | 5,000 | 500 | 10.0 % | 20 |
| motor | CMP-MOTOR | 200 | 5,000 | 700 | 14.0 % | 20 |
| placement_gate | CMP-PAY | 50 | 20,000 | 500 | 2.5 % | 5 |
| supervisor | CMP-MODE | 50 | 20,000 | 400 | 2.0 % | 5 |
| env_bms | CMP-ENV | 10 | 100,000 | 600 | 0.6 % | 1 |
| link | CMP-LINK | 20 | 50,000 | 400 | 0.8 % | 2 |
| watchdog | CMP-SAFE | 200 | 5,000 | 100 | 2.0 % | 20 |

The hyperperiod is 100 ms (least common multiple of all periods). Worst-case budget demand is **41,900 µs of 100,000 µs = 41.9 %**, leaving **58.1 %** analytical headroom. This matches the P2 40 %-utilization target envelope. Per-task response margin ranges from 4,300 µs (motor) to 99,400 µs (env_bms). These are **budget allocations, not measured WCET**; target timing measurement is blocked/planned for P9.

Watchdog timeout is 20 ms against the 5 ms base period: 15 ms (75 %) margin and four base ticks per timeout. A missed deadline or rejected service latches `APP_FAULT_SCHEDULER` when deadlines are not met, otherwise `APP_FAULT_WATCHDOG` when the watchdog service fails outside `SAFE_STOP`.

## 4. Application integration and safe state

`app_init()` initialises the HAL and synchronises simulated time, loads and atomically commits a sealed default configuration image, initialises the BMS, gait, IPC, motor, placement gate and watchdog, configures the eight tasks, starts the scheduler and enters `IDLE_SAFE`. Any configuration/init failure enters `FAULT` with latches closed.

The application modes are `BOOT`, `IDLE_SAFE`, `ACTIVE`, `SAFE_STOP` and `FAULT`; latched faults are `SCHEDULER`, `ESTOP`, `WATCHDOG`, `MOTOR`, `GAIT`, `SOC`, `BMS`, `GATE`, `TAMPER`, `ENV` and `CONFIG`. Entering a fault forces:

- motor emergency stop, motor driver disabled and dynamic brake asserted;
- gate inputs `estop=true`, `no_critical_fault=false`, arm request cleared and cancel asserted;
- tamper flags held when the cause is tamper;
- a critical log record (first fault only) and a latched fault (`FAULT` or gate `FAULT_LOCKED`).

`ACTIVE` entry requires valid active configuration, no motor fault, BMS arming permission, live SoC heartbeat, valid fresh advisory, healthy E-stop/tamper/bay inputs and gate `SAFE_LOCKED`; it requests BMS discharge and enables motors. Non-monotonic time latches `APP_FAULT_SCHEDULER`. Failure of SoC heartbeat, advisory freshness, BMS health, BMS seal/temperature window or reserve/stop SoC thresholds latches the corresponding fault in `ACTIVE`.

## 5. Placement gate: single release path

`payload_gate.c` implements SM-PG-001 with 8 states, 13 linear transitions (`PG-T01`..`PG-T13`), 3 global transitions (`PG-G01`..`PG-G03`) and 11 release interlocks. Only this module calls `hal_latch_enable_set()` or `hal_set_cell_driver()`; the source rule scan verifies that no other caller exists.

Key implementation invariants:

1. `RELEASE_READY` entry enables the latch rail and selects a target cell, but **no cell driver is energised** in that step. On the next `pg_step()` the gate rechecks all release guards and the presence snapshot, and only then energises the single one-hot cell driver and starts the bounded pulse.
2. `PG_IL_CELL_PRESENT_LOCKED` requires fresh inputs, locked-and-present status, a valid target cell index and `presence[target_cell] == true`.
3. Denied entry clears all energy (`rail_enabled=false`, all cell drivers off, active mask 0) and sets `target_cell=0xFF`.
4. Approval timeout is fail-closed at `approval_age_ms >= approval_timeout_ms`; default timeout is 30,000 ms and configurable in 5,000–60,000 ms.
5. A change in cell presence during the release window, wrong cell, driver mismatch, predrive fault, pulse timeout or lost interlock enters `FAULT_LOCKED` and removes rail and driver energy.
6. Tamper in any armed/release state enters `FAULT_LOCKED`; tamper handling zeroizes keys and blocks any later arm attempt with `PG_DENY_SERVICE`.
7. `FAULT_LOCKED` requires an authorised physical service reset, safe arm switch, re-verified cell map and hardware latch check; a fresh `ARM_REQUESTED` is then mandatory.

The electrical pulse envelope is ≤ 5.0 V latch rail, ≤ 0.5 A and ≤ 1.0 s on exactly one of 8 cells, i.e. at most **2.5 J** per pulse; the gate's confirmation timeout is 2.0 s. These are limits enforced by gate sequencing plus the hardware AND gate, pulse timer and current limit described in the electronics design intent.

## 6. Gait, motor and BMS interface

- **Gait defaults (P3 allocation carried into firmware):** 65 mm coxa radius, 105 mm coxa height, 110 mm femur, 145 mm tibia, 200 mm stance radius, 100 mm stride, 0.6 s period, 30 mm lift, 20 mm CoM offset, 30 mm minimum margin. Leg azimuths are ±30°, ±90°, ±150°. Joint limits are yaw ±45°, femur −20..100°, tibia −160..−30°. The gait task checks frame stability and reachability and faults on violation.
- **Motor control:** 18 joints with default Kp 0.035, Kd 0.004, 2.0 A current limit, 65 °C derate, 75 °C maximum temperature, 300 °/s velocity limit and 5.0 PWM-slew/s limit. Over-current, over-temperature, over-velocity, E-stop and limit faults disable and brake the motor. `motor_init()` and fault clear force the HAL motor disabled and braked.
- **BMS interface:** 10 states and 24 transitions mirror the P4 BMS state machine. Telemetry is CRC-8 sealed and validated for range/sequence; loss for 300 ms (three missed 10 Hz frames) invalidates telemetry, latches a fault in active states and removes outputs. Precharge timeout is 2.0 s with ≥ 18.0 V bus required; discharge is bounded at −20 °C minimum, 50 °C derate, 55 °C warning and 60 °C cutoff; charge is allowed only in 0–45 °C. Reserve is 20 % and safe-stop is 5 % SoC. The BMS module has no payload authority and no call to latch or cell-driver HAL functions.
- **Configuration:** image magic `0x4D4B5243`, schema 1, hardware revision 1, nonzero payload/site/geofence/calibration CRC-32 hashes, finite ranges `approval_timeout_ms` 5,000–60,000, `max_velocity_m_s` 0.05–0.6, `site_tolerance_m` 0.05–0.15 and `slope_limit_deg` > 0–15°. Loading validates into pending; only an explicit commit makes it active, and an invalid image blocks arming.
- **Logging:** 64-record ring buffer with record ID, 64-bit timestamp, code, severity, two detail words and CRC-32; critical records displace info records first; corruption is detectable.

## 7. Host verification and target status

`firmware/scripts/run_host_checks.py` recreates `firmware/build/`, compiles all 12 production and 10 test sources with strict C11 flags (`-std=c11 -Wall -Wextra -Werror -Wpedantic -Wconversion -Wshadow -Wstrict-prototypes -Wmissing-prototypes -Wdouble-promotion -Wundef -Wformat=2 -Wcast-qual -Wswitch-enum`), runs 30 host tests, runs GCC `-fanalyzer` on every production source, runs a UBSan build, measures gcov structural coverage and runs the boundary/single-release-path source scan. At this baseline:

- Strict host build **PASS**; **30/30 tests**, **4,449 checks**, **0 failures**.
- GCC `-fanalyzer`: **0 warnings** across 12 production sources.
- UBSan (`-fsanitize=undefined -fno-sanitize-recover=all`): **PASS**, 4,449 checks, 0 failures. AddressSanitizer is unusable in this container (`kSpaceBeg` runtime check failure) and is not claimed.
- gcov: **94.74 % line coverage** (1,982/2,092) and **80.99 % branch-taken** (1,214/1,499), above the 90 % / 70 % gates. This is host structural coverage, not target coverage or MC/DC.
- Host `-fstack-usage` reference: 139 functions, largest single frame **448 bytes** (`app_task_gait`); x86-64 reference only, not Cortex-M7 stack measurement.
- Rule scan: 0 forbidden identifiers, 0 unauthorized protected-HAL calls; protected functions are defined only in `src/hal_sim.c` and `target/hal_target_stm32h7.c` and called only from `src/payload_gate.c` (plus the HAL definitions themselves).

**Target build:** `BLOCKED_NOT_EXECUTED`. `target/target_pinmap.h` and `target/hal_target_stm32h7.c` document the planned STM32H7 pin/peripheral mapping and pass a host strict-C11 syntax check, but the ARM cross-compiler and STM32CubeH7 vendor package are absent. No target binary, target timing, stack depth or hardware peripheral behaviour has been measured.

## 8. Limitations

- Host tests exercise a deterministic simulated HAL, not electrical hardware; no HIL, bench, environmental, EMC or field test exists.
- Scheduler budgets and stack/RAM figures are allocations and host ABI reference values; target WCET, interrupt latency, cache/bus contention and stack high-water require target measurement.
- The host test suite does not cover every defensive branch; uncovered lines are reported transparently in `host_verification.json`.
- Cryptographic link framing (AES-256-GCM), secure boot verification and the tamper backup domain are P2/P5 design requirements but are not implemented in this P5 firmware baseline; the host baseline covers the deterministic safety/control core, BMS handshake, single placement gate and IPC contract.
- `SITE_STATUS` and `ACK` IPC frame types are reserved enums; only `ADVISORY` and `TELEMETRY` are encoded by the P5 baseline.
- ECR-0001 remains proposed; firmware uses the proposed 60 °C discharge cutoff / 55 °C warning / 50 °C derate / 50 °C ambient high-mode prohibition as configuration constants pending approval.
