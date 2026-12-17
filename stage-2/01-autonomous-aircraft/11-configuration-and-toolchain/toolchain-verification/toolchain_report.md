# Toolchain Verification Report

- **Generated (UTC):** 2026-12-17T06:09:17+00:00
- **Host:** Linux-6.12.30-android16-5-g6e872b4863d6-ab13847919-4k-aarch64-with-glibc2.39
- **Python:** `/tmp/opencode/ghrepos/autonomous-defense-systems/stage-2/01-autonomous-aircraft/.venv/bin/python3` (3.12.3)
- **Required tool probe:** PASS

## Command-line tools

| Tool | Category | Status | Required | Path | Version | Purpose / notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `python3` | runtime | AVAILABLE | yes | `/tmp/opencode/ghrepos/autonomous-defense-systems/stage-2/01-autonomous-aircraft/.venv/bin/python3` | Python 3.12.3 | Reference models, tooling, tests, and evidence scripts |
| `git` | vcs | AVAILABLE | yes | `/usr/bin/git` | git version 2.43.0 | Configuration management and traceable commits |
| `gcc` | embedded | AVAILABLE | yes | `/usr/bin/gcc` | gcc (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0 | C compiler for embedded/reference builds |
| `g++` | embedded | AVAILABLE | yes | `/usr/bin/g++` | g++ (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0 | C++ compiler for embedded/reference builds |
| `make` | build | AVAILABLE | yes | `/usr/bin/make` | GNU Make 4.3 | Build and verification orchestration |
| `cmake` | build | MISSING | no | — | — | Cross-platform C/C++ builds — Optional at P0; planned for the embedded build baseline. |
| `ninja` | build | MISSING | no | — | — | Fast C/C++ build backend — Optional build backend. |
| `pytest` | verification | AVAILABLE | no | `/tmp/opencode/ghrepos/autonomous-defense-systems/stage-2/01-autonomous-aircraft/.venv/bin/pytest` | pytest 9.2.0 | Automated tests for reference software and tooling — Available as a Python package in most environments. |
| `mypy` | verification | AVAILABLE | no | `/tmp/opencode/ghrepos/autonomous-defense-systems/stage-2/01-autonomous-aircraft/.venv/bin/mypy` | mypy 2.5.0 (compiled: yes) | Static type checking for Python reference software |
| `ruff` | verification | AVAILABLE | no | `/tmp/opencode/ghrepos/autonomous-defense-systems/stage-2/01-autonomous-aircraft/.venv/bin/ruff` | ruff 0.17.7 | Python linting and formatting checks |
| `matlab` | model-based | MISSING | no | — | — | MATLAB MIL/reference modelling and code-generation workflow — Commercial licence and installation required; not assumed available. |
| `simulink` | model-based | MISSING | no | — | — | Simulink plant/controller models and MIL/SIL workflow — MATLAB product; probe requires an installed and licensed Simulink product. |
| `octave` | model-based | AVAILABLE | no | `/usr/bin/octave` | GNU Octave, version 8.4.0 | Optional open-source numerical fallback for prototyping — Not a Simulink equivalent and not a substitute for MATLAB/Simulink evidence. |

## Python packages

| Package | Status | Version | Planned use / notes |
| :--- | :--- | :--- | :--- |
| `numpy` | AVAILABLE | 2.5.5 | Numerical arrays and linear algebra for reference models |
| `scipy` | AVAILABLE | 1.18.1 | Optimisation, signal processing, and scientific utilities |
| `matplotlib` | AVAILABLE | 3.11.2 | Plots and evidence figures |
| `control` | MISSING | — | Control-system analysis and design helpers — Python package is not installed in this interpreter. |
| `pytest` | AVAILABLE | 9.2.0 | Automated Python tests |
| `hypothesis` | AVAILABLE | 6.177.0 | Property-based tests |
| `mypy` | AVAILABLE | 2.5.0 | Static type checking |

## Missing optional capabilities

The following planned/optional capabilities were not available in this probe run:

- `cmake`
- `ninja`
- `matlab`
- `simulink`
- `control`

These gaps are recorded as environment limitations. They do not block the current P0–P3 reference baseline, but they must be resolved or explicitly waived before the relevant MIL, scientific-Python, or model-based verification evidence is claimed.

## Interpretation

- `AVAILABLE` means the executable or package was found and its version probe succeeded.
- `MISSING` means the capability was not present in this environment; it is not an error unless the capability is marked as required.
- `PROBE_FAILED` means the executable exists but the version/product probe failed (for example a licence or installation problem).
- Simulink is probed through MATLAB as a product check; a missing MATLAB installation means Simulink is unavailable in this environment.
