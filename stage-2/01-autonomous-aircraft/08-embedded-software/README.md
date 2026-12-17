# Embedded Software, HAL, and Static Analysis (P8)

- **Status:** Complete host/reference C11 baseline (2026-12-17); native MATLAB/Simulink, CMake/Ninja, clang/clang-tidy, cppcheck, valgrind, ROS 2 runtime, certified ARINC 653/IMA RTOS, target embedded compiler/hardware, HIL/Iron Bird, and DO-178C qualification tools were not executed locally and are recorded as limitations.
- **Distribution:** static C11 library `fcc_embedded` (`build/libfcc_embedded.a`), config schema `config/fcc_config.ini`, C unit tests `fcc_tests`, deterministic scenario runner `fcc_p8_scenarios`, and Python verification/evidence scripts.
- **Inputs consumed read-only:** P3 civil cargo-release gate boundary (single FCC-local ADR-0002 path), P4 health/fault semantics, P5 ARINC 653 project-profile schedule and FACE/DO-178C profiles, P6/P7 read-only status/command/failsafe patterns. P8 never commands or modifies P3–P7 models and does not implement a cargo-release actuator or second release path.
- **Safety boundary:** P8 adds **no cargo-release command, no second release path, and no weapon/effector/targeting/engagement interface**. The actuator output frame in `include/fcc/fcc_types.h` has no cargo-release field; it contains only aileron, elevator, rudder, prop thrust, VTOL thrust, tilt, validity/clamp metadata. Civil cargo release remains the single FCC-local fail-closed ADR-0002 gate in the P3 reference model/P2 architecture.

## Layout

```text
08-embedded-software/
├── Makefile                      # GCC 13.3.0 / GNU Make 4.3 build, tests, static scan, gcov
├── config/fcc_config.ini         # 20-key schema-validated FCC configuration baseline
├── include/fcc/                  # public typed C11 headers (9 files)
├── src/                          # flight/reference C11 sources (9 files, no dynamic allocation/stdio)
├── tests/test_fcc_embedded.c     # 909 C unit checks
├── tests/fcc_p8_scenarios.c      # 12 deterministic JSON scenarios + schedule export
├── tests/test_p8_embedded.py     # pytest wrapper/assertions/XML cross-check/evidence checks
└── scripts/
    ├── check_c_rules.py          # MISRA-oriented host static rule scan
    └── run_p8_analysis.py        # evidence/plot generator
```

## Implemented modules

| Module | Responsibility |
| :--- | :--- |
| `fcc_types` | Shared typed interfaces, status/health enums, clamp flags, and actuator output frame with no cargo-release field. |
| `fcc_config` | Strict 20-key `key=value` parser; schema/version compatibility, key duplicate/unknown/missing rejection, finite/range checks for mass/CG/airspeed/altitude/bank/pitch/surface/tilt/nav/watchdog; FNV-1a config hash. Invalid config sets `valid=false` and blocks arming. |
| `fcc_scheduler` | Deterministic microsecond scheduler mirroring `02-architecture/standards/arinc653/partition_schedule.xml`: 100 ms major frame, 6 partitions, 30 windows, 75% default execution per window, per-window deadline misses, per-frame partition budget violations, overrun totals, timing-fault status. |
| `fcc_health` | Input validity/health evaluation: nominal, degraded (sensor fault), critical (nav/actuator/power/geofence fault), invalid (config invalid). |
| `fcc_watchdog` | Latched watchdog/output gate for scheduler timing, frame timeout, heartbeat misses (bit mask per partition), health faults, config faults, and HAL faults; reset requires on-ground + authorised operator; gate reopens only after a subsequent healthy step. |
| `fcc_security` | SHA-256 and HMAC-SHA256 implementation; canonical command tag over action/role/timestamp/nonce; authenticated command verification with action/role/timestamp/future/age/nonce replay checks and constant-time tag comparison. |
| `fcc_log` | Fixed 128-record event log (no dynamic allocation) with UTC/monotonic timestamps, config hash/run ID/seq, source/severity/event ID/code; critical events replace non-critical entries when full and increment `critical_dropped` if all entries are critical. |
| `fcc_hal` | HAL interface and simulated HAL; actuator envelope clamp with per-channel flags, non-finite rejection to safe invalid output, gate-closed safe state, and simulated write-failure injection. |
| `fcc_system` | Integrated FCC init/arm/step/apply-command/reset orchestration: scheduler → health → watchdog → termination gate → command clamp → HAL → event log; termination latch and authorised on-ground reset; latches override/RTB commands only. |

## Configuration baseline (`config/fcc_config.ini`)

20 required keys (no unknown/duplicate/missing keys):

- Identity: `schema_version=1`, `config_version=1`.
- Timing/watchdog: `major_frame_us=100000`, `watchdog_timeout_ms=150`, `watchdog_max_missed_frames=2`.
- Mass/envelope: `aircraft_mass_kg=25.0`, `cg_offset_m=0.0`, `min_airspeed_mps=0.0`, `max_airspeed_mps=30.0`, `min_altitude_m=-10.0`, `max_altitude_m=120.0`, `max_bank_rad=0.785398`, `max_pitch_rad=0.523599`.
- Control limits: `aileron_limit_rad=0.5`, `elevator_limit_rad=0.45`, `rudder_limit_rad=0.5`, `tilt_min_rad=0.0`, `tilt_max_rad=1.570796`.
- Navigation criteria: `min_nav_confidence=0.6`, `max_nav_uncertainty_m=3.0`.

Observed baseline config hash: `4289100197` (32-bit FNV-1a over canonical parsed configuration fields; see `12-results-and-evidence/p8/p8_summary.json`).

## Build, static analysis, and verification

Toolchain actually executed locally: GCC/G++ 13.3.0, GNU Make 4.3, gcov 13.3.0, Python 3.12.3, Matplotlib 3.11.2.

Strict flight C flags (library, tests, and scenario runner all compile with `-Werror`):

```text
-std=c11 -Wall -Wextra -Werror -Wpedantic -Wconversion -Wshadow
-Wstrict-prototypes -Wmissing-prototypes -Wcast-qual -Wcast-align -Wundef
-Wformat=2 -Werror=implicit-function-declaration -O2 -g -fanalyzer
```

Static rule scan (`scripts/check_c_rules.py`, host MISRA-oriented complement, **not a certified MISRA checker**): 18 files / 55 functions scanned; no dynamic allocation, no unbounded string/stdIO calls in flight code, no `goto`/setjmp/longjmp, no direct recursion, no excluded cargo-release or weapon/effector/targeting/engagement interface tokens.

Host structural coverage (`make p8-coverage`, gcov 13.3.0, `-O0 -g --coverage`): **lines 97.60% (893/915), branches taken 91.16% (567/622)**. Host/reference coverage only; not DO-178C-qualified coverage, not MC/DC, and not target coverage.

C unit tests (`build/fcc_tests`): **909 checks, 0 failures**, covering config parser/validation/version/range branches, SHA-256 `abc`/empty/NIST two-block vectors, RFC 4231 HMAC-SHA256 cases 1/2/6 including 131-byte key pre-hash, scheduler nominal/overrun, watchdog heartbeat/timeout/health/config/HAL latches and reset, log overflow/critical replacement, HAL clamp/non-finite/failure, and system nominal/termination/reset/rearm/auth/override/RTB paths.

Deterministic scenario runner (`build/fcc_p8_scenarios`): **12 scenarios / all checks pass**:

| Scenario | Key observed result |
| :--- | :--- |
| `config` | 20-key config valid; hash `4289100197`; 100 ms major frame; watchdog 150 ms / max 2 missed frames. |
| `nominal_frame` | 10 frames, 300 dispatches, 0 deadline misses, 0 budget violations, elapsed 1000 ms, gate open, output valid, 10 HAL writes. |
| `scheduler_overrun` | `P_NAV=5000 us` override: 50 deadline misses, 10 budget violations, max overrun 1.0 ms, 50.0 ms total NAV overrun; step `TIMING`, scheduler fault bit 1, gate closed, output invalid. |
| `heartbeat_miss` | Mask `0x37` misses `P_GNC` (mask 8); 3 consecutive misses > max 2 -> statuses `[OK, OK, STATE]`, heartbeat fault bit 4, gate closed, output invalid. |
| `watchdog_timeout` | Elapsed 151 ms > timeout 150 ms -> `STATE`, timeout fault bit 2, gate closed, output invalid. |
| `health_supervisor` | Actuator-invalid -> health CRITICAL, status `STATE`, fault bit 8, gate closed; sensor-invalid -> health DEGRADED, status `OK`, gate open, output valid. |
| `invalid_config` | `config_version=2` -> parse `VERSION`, `valid=false`, arm/step `STATE`, fault mask 24 (config bit 16 + health invalid bit 8), output invalid. |
| `command_auth` | Null `ARGUMENT`; valid `OK`; replay `REPLAY`; wrong role/tampered `AUTH`; stale/future `STALE`; last nonce 1. |
| `termination_reset` | Apply `OK`, latched; step while latched `STATE`/invalid output; reset not-on-ground `STATE`; unauthorised/wrong-role `AUTH`; authorised on-ground reset `OK`; re-arm and post-reset step `OK`; HAL output valid; 4 HAL writes. |
| `log_priority` | 128 capacity; mixed overflow count 2, first record severity critical (3), replacement seq 130; all-critical overflow increments `critical_dropped=1`, replacement seq 129. |
| `envelope_clamp` | All six clamp flags `63`; limits aileron 0.5, elevator -0.45, rudder 0.5, prop 1.0, VTOL 0.0, tilt 1.570796 rad; NaN command `RANGE` with invalid safe output. |
| `schedule` | Exported 30 windows / 6 partitions / 100 ms MFT match `partition_schedule.xml` exactly. |

Python pytest wrapper (`tests/test_p8_embedded.py`): **9 tests pass**, covering C unit tests, static scan, scenario assertions, schedule/XML cross-check, and committed evidence presence.

## Requirements and standards mapping (project profiles, not certification claims)

- **SWR-ARC-001 / SWR-ARC-002 / SWR-ARC-003 / SWR-EMB-001 / SWR-SEC-001 / SWR-MAN-001 / SWR-OPS-001 / SWR-OPS-002 / SAF-011 / SAF-013 / SAF-014 / SAF-018** mapped through typed interfaces, strict config validation, deterministic scheduler, health/watchdog/output gate, authenticated command verification, bounded event log, and host static/test/coverage evidence.
- **FACE register** extended with five P8 UoPs: `UoP-CONFIG`, `UoP-IMA-SCHED`, `UoP-HSS`, `UoP-IO-ACT`, `UoP-SECURITY` (total 16 UoPs). These are project-profile mappings, not FACE conformity claims.
- **ARINC 653** profile schedule XML is consumed as a project-profile; the C scheduler mirrors its 30 windows and 6 partitions on the host and is cross-checked by scenario `schedule`. No vendor RTOS/IMA compatibility or certification is claimed.
- **DO-178C-aligned evidence matrix** extended with `DO178C-VER-12`, `DO178C-VER-13`, `DO178C-CFG-04`; `DO178C-COV-01` records host gcov reference coverage while `DO178C-COV-02` keeps target/qualified MC/DC coverage open; `DO178C-SEC-01` records host command-auth/static boundary evidence only.

## Limitations and non-claims

- Host/reference C11 build only with GCC 13.3.0, GNU Make 4.3, and gcov 13.3.0; no cross-compiled/target embedded build, RTOS/IMA partition execution, hardware watchdog, or target timing measurement.
- CMake/Ninja, clang/clang-tidy, cppcheck, valgrind, ROS 2 (`ros2`/`colcon`/`rclpy`), certified ARINC 653 RTOS/IMA, and DO-178C qualification/coverage tools are absent locally and were not executed.
- HAL is simulated; no bench/HIL/Iron Bird/flight-test, hardware crypto/TEE, secure boot/update, or penetration-test evidence is claimed.
- P8 does not integrate P3–P7 reference models in a full flight loop; it consumes their safety/interface patterns read-only. External MAVLink/ROS 2 bridges remain status/telemetry only and carry no cargo-release command.
- Named limitations are tracked as `RISK-024` (plus updates to `RISK-010`, `RISK-014`, `RISK-018`, `RISK-021`). **No certification, FACE conformity, ARINC 653 RTOS compatibility, HIL/Iron Bird, flight-test, or release-authorization claim is made.**

## Reproduction

From `stage-2/01-autonomous-aircraft/`:

```bash
make -C 08-embedded-software all
make -C 08-embedded-software test
make -C 08-embedded-software static
make -C 08-embedded-software coverage
make p8-check
make PYTHON=.venv/bin/python p8-evidence
```

Evidence: [p8_results.md](../12-results-and-evidence/p8/p8_results.md), [p8_summary.json](../12-results-and-evidence/p8/p8_summary.json), [p8_scenario_matrix.csv](../12-results-and-evidence/p8/p8_scenario_matrix.csv), [p8_coverage.md](../12-results-and-evidence/p8/p8_coverage.md), and plots under `12-results-and-evidence/p8/`.
