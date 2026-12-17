# P8 structural coverage (host/reference baseline)

- Tool: `gcov` 13.3.0 from GCC 13.3.0; build with `--coverage -O0 -g`.
- Scope: host C11 reference build of `fcc_embedded`; **not** DO-178C-qualified,
  not MC/DC, and not target/embedded hardware coverage.

| Source file | Lines executed | Line total | Line [%] | Branches taken | Branch total | Branch taken [%] | Calls [%] |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `src/fcc_config.c` | 259 | 271 | 95.57 | 212 | 240 | 88.33 | 100.00 |
| `src/fcc_hal.c` | 77 | 77 | 100.00 | 34 | 34 | 100.00 | 100.00 |
| `src/fcc_health.c` | 11 | 11 | 100.00 | 14 | 14 | 100.00 | 100.00 |
| `src/fcc_log.c` | 66 | 67 | 98.51 | 36 | 38 | 94.74 | 100.00 |
| `src/fcc_scheduler.c` | 65 | 65 | 100.00 | 40 | 40 | 100.00 | 100.00 |
| `src/fcc_security.c` | 177 | 184 | 96.20 | 93 | 104 | 89.42 | 100.00 |
| `src/fcc_system.c` | 129 | 131 | 98.47 | 74 | 87 | 85.06 | 100.00 |
| `src/fcc_types.c` | 44 | 44 | 100.00 | 25 | 25 | 100.00 | 100.00 |
| `src/fcc_watchdog.c` | 65 | 65 | 100.00 | 39 | 40 | 97.50 | 100.00 |
| **Total** | **893** | **915** | **97.60** | **567** | **622** | **91.16** | **100.00** |

Thresholds applied for the host baseline: line >= 90.0%, branch taken >= 80.0%.

Limitation: gcov branch coverage is not modified condition/decision coverage and
does not qualify the software for certification. Target/qualified coverage remains
open for P9/P10 and a certifiable toolchain/partner.
