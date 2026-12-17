# P8 Embedded Software / HAL / Static-Analysis Baseline Results

- **Generated (UTC):** 2026-12-17T12:49:03+00:00
- **Status:** host/reference C11 baseline executed; `all_passed=true`.
- **Scope:** deterministic 100 ms ARINC-profile scheduler, health/watchdog/output gate,
  configuration validation, authenticated command verification, bounded event log,
  simulated HAL with envelope clamping, and integrated FCC step orchestration.
- **Safety boundary:** P8 adds **no cargo-release path, no second release mechanism, and no
  weapon/effector/targeting/engagement interface**. The actuator output frame in
  `fcc_types.h` has no cargo-release field; civil cargo release remains the single
  FCC-local fail-closed ADR-0002 gate defined in P3.

## Toolchain and provenance

| Item | Value |
| :--- | :--- |
| GCC | `gcc (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0` |
| GNU Make | `GNU Make 4.3` |
| gcov | `gcov (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0` |
| Python | `3.12.3` |
| Config hash | `4289100197` (`config/fcc_config.ini`, 20 keys) |
| Source digest SHA-256 | `d28c0e1f7201aec1e6c523b8e6fd7e5def5acfcac928538aeba717ecc2ba0331` |
| Compiler flags | `-std=c11 -Wall -Wextra -Werror -Wpedantic -Wconversion -Wshadow -Wstrict-prototypes -Wmissing-prototypes -Wcast-qual -Wcast-align -Wundef -Wformat=2 -Werror=implicit-function-declaration -O2 -g -fanalyzer` |
| C unit tests | **909 checks, 0 failures** |
| Static rule scan | **PASS** (18 files, 55 functions) |
| Schedule/XML cross-check | **PASS** (30 windows, 6 partitions, 100 ms MFT) |
| Coverage thresholds | line >= 90.0% and branch taken >= 80.0% -> **PASS** |

## Scenario results

| Scenario | Pass | Status | Key metric | Key value | Notes |
| :--- | :---: | :--- | :--- | :--- | :--- |
| `config` | true | valid | config_hash | 4289100197 | schema=1 version=1 major_frame_ms=100.0 watchdog_timeout_ms=150 |
| `nominal_frame` | true | OK | dispatches / deadline_misses / budget_violations | 300 / 0 / 0 | frames=10 output_valid=True hal_writes=10 gate_ok=True |
| `scheduler_overrun` | true | TIMING | deadline_misses / budget_violations / max_overrun_ms | 50 / 10 / 1.0 | P_NAV 5000 us override; system_step_status=TIMING fault_flags=1 output_valid=False |
| `heartbeat_miss` | true | HEARTBEAT_LATCHED | consecutive_missed_frames / max_missed_frames / fault_flags | 3 / 2 / 4 | step_statuses=[0, 0, -8] last_missed_mask=8 output_valid=False |
| `watchdog_timeout` | true | STATE | frame_elapsed_ms / timeout_ms / fault_flags | 151 / 150 / 2 | gate_ok=False output_valid=False |
| `health_supervisor` | true | CRITICAL+OK_DEGRADED | critical_fault_flags / degraded_fault_flags | 8 / 0 | critical: status=STATE health=CRITICAL output_valid=False; degraded: status=OK health=DEGRADED output_valid=True |
| `invalid_config` | true | VERSION | arm_status / step_status / fault_flags | STATE / STATE / 24 | valid=False gate_ok=False output_valid=False |
| `command_auth` | true | MIXED_AUTH_CASES | valid / replay / wrong_role / stale / tampered | OK / REPLAY / AUTH / STALE / AUTH | future=STALE last_nonce=1 |
| `termination_reset` | true | LATCHED_RESET_REARMED | apply / reset_ok / rearm / post_reset_step | OK / OK / OK / OK | latched=True output_valid_while_latched=False reset_air=STATE reset_unauth=AUTH output_valid_after_reset=True |
| `log_priority` | true | OVERFLOW_HANDLED | mixed_overflow / mixed_first_seq / all_critical_dropped | 2 / 130 / 1 | mixed_first_severity=3 all_critical_first_seq=129 capacity=128 |
| `envelope_clamp` | true | OK | clamp_flags / tilt_rad / nan_status | 63 / 1.570796 / RANGE | aileron=0.500 elevator=-0.450 rudder=0.500 prop=1.0 vtol=0.0 nan_output_valid=False |
| `schedule` | true | MATCHES_XML | windows / partitions / major_frame_ms | 30 / 6 / 100.0 | Cross-checked against 02-architecture/standards/arinc653/partition_schedule.xml |

## Worked calculations and checks

### Scheduler and timing budget

- Nominal 10 frames: 300 dispatches, 0 deadline misses, 0 budget violations, elapsed 1000.0 ms, gate open, output valid, 10 HAL writes.
- P_NAV execution override `5000 us` vs `4000 us` window duration and `20000 us` per-frame budget (5 NAV windows per 100 ms): each NAV window overruns by 1000 us, and NAV uses `5 x 5000 = 25000 us > 20000 us`.
  Result over 10 frames: **50 deadline misses**, **10 budget violations**, `deadline_miss = execution_us > duration_us`, `budget_violation = sum(execution_us per partition per frame) > budget_us`, max overrun **1.0 ms**, P_NAV total overrun **50.0 ms**.
- Integrated system reaction: step status `TIMING`, watchdog `fault_flags=1` (bit 0 scheduler), gate closed, output valid `false`.

### Watchdog, health, and output gate

- Heartbeat mask `0x37` misses `P_GNC` (bit mask `8`); tolerance `watchdog_max_missed_frames=2`. After 3 consecutive misses (`consecutive_missed_frames=3`, `total_missed_frames=3`) heartbeat fault bit `fault_flags=4` latches, gate closes, output invalid.
- Frame elapsed `151 ms` exceeds timeout `150 ms` by `1 ms`; timeout fault `fault_flags=2`, step status `STATE`, output invalid.
- Health critical (`actuator_valid=false`): state `CRITICAL`, step status `STATE`, fault `8` (bit 3 health), gate closed, output invalid. Health degraded (`sensor_valid=false`): state `DEGRADED`, step status `OK`, gate remains open and output valid.
- Invalid config (`config_version` changed to 2): parse status `VERSION`, `valid=False`, arming `STATE`, step `STATE`, fault mask `24` (config bit 4 = 16 plus health invalid bit 3 = 8), output invalid.

### Authenticated command security

- SHA-256 and HMAC-SHA256 are verified in C unit tests against SHA-256 `abc` / empty / NIST two-block vectors and RFC 4231 test cases 1, 2, and 6 (including a 131-byte key that must be pre-hashed).
- Canonical tag input is action, role, timestamp, and nonce in big-endian encoding; HMAC-SHA256 is compared in constant time; nonce replay, stale timestamp, future timestamp, role, unknown action, and tag-tamper checks fail closed.
- Scenario statuses: null `ARGUMENT`, valid `OK`, replay `REPLAY`, wrong role `AUTH`, stale `STALE`, future `STALE`, tampered `AUTH`, last nonce `1`.

### Termination latch, ground reset, and re-arm

- Termination apply `OK`; latch set `True`; step while latched `STATE` with output valid `False`.
- Reset attempts: not on ground `STATE`, unauthorised `AUTH`, wrong role `AUTH`, authorised on-ground operator `OK`. Re-arm `OK`; post-reset nominal step `OK`; output valid after reset `True`; HAL writes `4` (one nominal step, one termination safing write, one safe write during latched step, one nominal post-rearm step).

### Event log priority preservation

- Fixed capacity `128` records, no dynamic allocation. When full, non-critical records are dropped with `FCC_ERR_OVERFLOW`; a new critical event replaces the oldest non-critical record. If all records are critical, the oldest critical record is replaced and `critical_dropped` increments.
- Mixed log: overflow count `2`, critical dropped `0`, count `128`, first record severity `3` (critical), first seq `130`. All-critical log: overflow count `1`, critical dropped `1`, first seq `129`.

### Envelope clamping and non-finite rejection

- Out-of-range request clamped with flags `63` (all six channels): aileron `0.500 rad`, elevator `-0.450 rad`, rudder `0.500 rad`, prop `1.0`, VTOL `0.0`, tilt `1.570796 rad`.
- Non-finite aileron (`NaN`) is rejected with status `RANGE`, safe output and `output_valid=False`.

## Structural coverage

- Host gcov: **lines 97.60% (893/915)**, **branches taken 91.16% (567/622)**, calls **100.00%**.
- Not DO-178C-qualified coverage, not MC/DC, not target coverage; see
  [p8_coverage.md](p8_coverage.md) and [p8_coverage.png](p8_coverage.png).

## Requirements / standards mapping (project profiles, not certification claims)

| P8 module | Primary requirements / standards mapping | Evidence |
| :--- | :--- | :--- |
| `fcc_config` | SWR-ARC-003, SWR-OPS-001; `UoP-CONFIG`; DO178C-CFG-04 | 20-key schema/range/version/hash tests + invalid-config scenario |
| `fcc_scheduler` | SWR-ARC-002, SWR-EST-002; `UoP-IMA-SCHED`; ARINC 653 profile XML cross-check | 30-window nominal and P_NAV overrun tests + schedule scenario |
| `fcc_health`, `fcc_watchdog` | SAF-011, SWR-EMB-001; `UoP-HSS` | health critical/degraded, heartbeat/timeout/scheduler/config/HAL latch tests |
| `fcc_security` | SWR-SEC-001, SAF-018; `UoP-SECURITY`; DO178C-SEC-01 | SHA-256/HMAC RFC/NIST vectors, command auth/replay/stale/role/tamper scenarios |
| `fcc_hal` | SWR-MAN-001, SAF-011, SAF-014; `UoP-IO-ACT` | clamp flags, non-finite rejection, HAL failure latch tests |
| `fcc_log` | SYS-OPS-002, SWR-OPS-001; bounded fixed-capacity event log | overflow/critical-replacement tests and scenario |
| `fcc_system` | SWR-AUT-001, SWR-MAN-001, SAF-005/006; integrated step | nominal, termination latch, reset/re-arm, replayed/auth command tests |

- FACE/ARINC 653/DO-178C artefacts remain **engineering mappings/project profiles**;
  no FACE conformity, ARINC 653 RTOS compatibility, or DO-178C certification is claimed.

## Plots

- [p8_schedule_watchdog.png](p8_schedule_watchdog.png): 100 ms schedule windows and watchdog/output gate response.
- [p8_coverage.png](p8_coverage.png): per-module host gcov line/branch coverage.
- [p8_scenario_summary.png](p8_scenario_summary.png): P_NAV overrun counters and watchdog fault masks.

## Limitations and non-claims

- Verified locally with GCC/G++ 13.3.0, GNU Make 4.3, gcov 13.3.0, and Python 3.12.3 only.
- CMake/Ninja, clang/clang-tidy, cppcheck, valgrind, certified ARINC 653 RTOS/IMA and DO-178C qualification/coverage tools are not installed locally and were not executed.
- gcov coverage is host/reference structural coverage only; it is not MC/DC and is not target/qualified DO-178C coverage.
- HAL is simulated; no hardware, HIL, Iron Bird, or flight-test execution is claimed.
- FACE UoP register, ARINC 653 profile, MAVLink/ROS 2 bridge boundary, and DO-178C matrix are project profiles/engineering mappings, not certification or conformity claims.
- P8 adds no cargo-release command path and no weapon/effector/targeting/engagement interface; cargo release remains the single FCC-local ADR-0002 gate in P3.
- Native MATLAB/Simulink and ROS 2 runtime were not executed for P8.

## Reproduction

```bash
cd stage-2/01-autonomous-aircraft
make PYTHON=.venv/bin/python RUFF=.venv/bin/ruff MYPY=.venv/bin/mypy p8-check
make PYTHON=.venv/bin/python p8-evidence
```
