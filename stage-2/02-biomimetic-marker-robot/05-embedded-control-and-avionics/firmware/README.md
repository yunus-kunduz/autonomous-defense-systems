# Project 02 Real-Time Firmware Baseline (P5)

- **Status:** Host-reference C11 baseline; target build `BLOCKED_NOT_EXECUTED`. All results are host evidence only; target build is not executed and no bench, HIL, environmental, EMC or field evidence exists.
- **Related:** [P5 README](../README.md), [Firmware architecture](../architecture/firmware_architecture.md), [Dual-processor partition and IPC](../architecture/dual_processor_partition_and_ipc.md), [Host verification report](reports/host_verification.md)

## Layout

| Path | Content |
| :--- | :--- |
| `include/` | Public module headers and compile-time configuration (`mkr_config.h`, 14 headers) |
| `src/` | 12 production C11 sources: scheduler, watchdog, gait/IK, motor, BMS interface, placement gate, configuration, IPC, log, CRC, HAL simulation, application integration |
| `tests/` | 35 host tests across 10 test sources and 2 test headers |
| `target/` | STM32H743/H747 pin map and target HAL mapping (design intent; not target-built) |
| `scripts/run_host_checks.py` | Stdlib-only strict build, test, analyzer, UBSan, coverage, stack-usage and rule-scan runner |
| `reports/` | Generated `host_verification.json` and `host_verification.md` |

## Run host checks

From `stage-2/02-biomimetic-marker-robot/`:

```bash
python3 05-embedded-control-and-avionics/firmware/scripts/run_host_checks.py
```

The script recreates `firmware/build/` (ignored, not committed) and requires only host GCC with gcov and Python 3.10–3.12 standard library. It returns 0 only if the strict C11 build, host tests, GCC `-fanalyzer`, UBSan, coverage thresholds (≥ 90 % lines, ≥ 70 % branch-taken), stack-usage capture and source rule scan all pass. Target build status is reported separately as `BLOCKED_NOT_EXECUTED` when the ARM toolchain/vendor HAL are absent.

## Safety boundary

Only `src/payload_gate.c` may call `hal_latch_enable_set()` or `hal_set_cell_driver()`. Definitions exist in `src/hal_sim.c` and `target/hal_target_stm32h7.c`. The runner scans all firmware and target sources for forbidden identifiers and unauthorized callers. No dynamic allocation, debug bypass, second release path or test-mode release path is present.

## Target status

`target/hal_target_stm32h7.c` and `target/target_pinmap.h` document the planned STM32H7 GPIO/timer/IWDG/DWT mapping and pass a host strict-C11 syntax check only. The ARM cross-compiler, STM32CubeH7 vendor package and target board are absent; target compile, peripheral bring-up, target timing and stack high-water are planned for P9/external.
