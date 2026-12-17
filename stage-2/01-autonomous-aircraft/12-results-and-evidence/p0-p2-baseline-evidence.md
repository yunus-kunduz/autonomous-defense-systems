# P0–P2 Baseline Evidence

> **Historical snapshot (2026-12-16).** P3 later amended the requirement counts to 43 SYS / 31 SWR / 22 SAF with ADR-0002 civil relief cargo release, installed the scientific Python stack in `.venv` and GNU Octave 8.4.0, and executed P3 evidence; see [P3 results](p3/p3_results.md) and [P3 MATLAB/Simulink status](p3/p3_matlab_simulink_status.md). The values below remain the P0–P2 point-in-time record.

- **Date (UTC):** 2026-12-16
- **Project:** Stage 2 / 01 — Autonomous Hybrid VTOL Aircraft
- **Baseline type:** Document/tooling baseline (no simulation, hardware, HIL, Iron Bird, or flight-test result is claimed)

## Toolchain probe

Command executed from the project root:

```bash
python3 11-configuration-and-toolchain/scripts/check_toolchain.py \
  --output 11-configuration-and-toolchain/toolchain-verification/toolchain_report.md \
  --json-output 11-configuration-and-toolchain/toolchain-verification/toolchain_report.json
```

Result: **required probe PASS**.

| Capability | Result | Version / note |
| :--- | :--- | :--- |
| Python | AVAILABLE | 3.12.3 (`/usr/bin/python3`) |
| Git | AVAILABLE | 2.43.0 |
| GCC / G++ | AVAILABLE | 13.3.0 |
| GNU Make | AVAILABLE | 4.3 |
| pytest | AVAILABLE | 9.2.0 |
| Hypothesis | AVAILABLE | 6.173.4 |
| mypy | AVAILABLE | 2.4.1 |
| Ruff | AVAILABLE | 0.17.7 |
| MATLAB / Simulink | MISSING | not installed/licensed in this environment |
| Octave | MISSING | optional fallback only |
| CMake / Ninja | MISSING | optional build tools |
| NumPy / SciPy / Matplotlib / control | MISSING | planned scientific stack for P3/P5 |

The full generated report is at [toolchain_report.md](../11-configuration-and-toolchain/toolchain-verification/toolchain_report.md).

## Automated checks executed

| Check | Command (project root) | Result |
| :--- | :--- | :--- |
| Traceability | `python3 11-configuration-and-toolchain/scripts/validate_traceability.py` | PASS — 39 SYS, 27 SWR, 18 SAF linked |
| Architecture boundary | `python3 11-configuration-and-toolchain/scripts/validate_architecture.py` | PASS — required docs/interface groups present, no forbidden backticked identifier |
| Python tests | `python3 -m pytest 11-configuration-and-toolchain/tests -q` | PASS — 3 tests |
| Lint/format | `ruff check 11-configuration-and-toolchain` and `ruff format --check 11-configuration-and-toolchain` | PASS |
| Strict typing | `mypy --strict 11-configuration-and-toolchain/scripts 11-configuration-and-toolchain/tests` | PASS |

## Limitations and next actions

- No P3–P10 numerical result exists yet; no flight dynamics, sensor fusion, GNC, HIL, Iron Bird, or flight evidence is claimed.
- MATLAB/Simulink and the scientific Python stack are missing. Before P3/P5 evidence, install the scientific stack (and MATLAB/Simulink if available) or record an approved waiver/fallback plan; see RISK-009.
- Real flight testing requires an authorised operator, regulatory/airspace/spectrum approvals, a safety case, and an industry partner.
