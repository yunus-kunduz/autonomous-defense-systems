# Toolchain Verification Report

- **Generated (UTC):** 2026-12-18T08:25:47+00:00
- **Host:** Linux-6.12.30-android16-5-g6e872b4863d6-ab13847919-4k-aarch64-with-glibc2.39
- **Python:** `/usr/bin/python3` (3.12.3)
- **Required tool probe:** PASS

## Command-line tools

| Tool | Category | Status | Required | Path | Version | Purpose / notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `python3` | runtime | AVAILABLE | yes | `/usr/bin/python3` | Python 3.12.3 | Reference models, tooling, tests, and evidence scripts |
| `git` | vcs | AVAILABLE | yes | `/usr/bin/git` | git version 2.43.0 | Configuration management and traceable commits |
| `gcc` | embedded | AVAILABLE | yes | `/usr/bin/gcc` | gcc (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0 | C compiler for host/reference firmware and tests (P5) |
| `g++` | embedded | AVAILABLE | yes | `/usr/bin/g++` | g++ (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0 | C++ compiler for host/reference models and tests |
| `make` | build | AVAILABLE | yes | `/usr/bin/make` | GNU Make 4.3 | Build and verification orchestration |
| `gcov` | coverage | AVAILABLE | no | `/usr/bin/gcov` | gcov (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0 | Host/reference structural coverage for P5 C11 tests — Host gcov reference only; not qualified coverage or MC/DC. |
| `cmake` | build | MISSING | no | — | — | Cross-platform C/C++ builds and robotics middleware builds — Optional; host baseline uses GNU Make when CMake/Ninja are absent. |
| `ninja` | build | MISSING | no | — | — | Fast C/C++ build backend — Optional build backend. |
| `clang` | analysis | MISSING | no | — | — | Alternative C/C++ compiler and sanitizer/static-analysis front end — Optional; not assumed available for the P0/P1 host baseline. |
| `clang-tidy` | analysis | MISSING | no | — | — | C/C++ static analysis and MISRA-oriented checks — Optional; host baseline uses GCC diagnostics and rule scans when absent. |
| `cppcheck` | analysis | MISSING | no | — | — | C/C++ defect and undefined-behaviour static analysis — Optional; not assumed available for the P0/P1 host baseline. |
| `valgrind` | analysis | MISSING | no | — | — | Runtime memory/thread error detection for host tests — Optional; not assumed available for the P0/P1 host baseline. |
| `arm-none-eabi-gcc` | embedded | MISSING | no | — | — | Cross-compiler for the STM32H7-class real-time MCU target — Planned target toolchain for P5/P9/P12; host GCC is the fallback for reference code. |
| `openocd` | embedded | MISSING | no | — | — | On-target flashing/debug for the MCU and HIL preparation — Planned target toolchain for P5/P9/P12; physical target hardware is absent. |
| `qemu-system-arm` | embedded | MISSING | no | — | — | Emulated ARM target execution for early firmware checks — Optional emulation aid; not a substitute for target/HIL evidence. |
| `openscad` | mechanical-cad | MISSING | no | — | — | Parametric CAD-as-code and STL export for 3D-printed parts (P3) — Planned 3D-printing output pipeline; absent tools are recorded and CAD-as-code can still be generated/tested without GUI. |
| `freecadcmd` | mechanical-cad | MISSING | no | — | — | Parametric mechanical CAD, assemblies, and step/STL export (P3) — Planned mechanical design tool; not assumed available. |
| `blender` | mechanical-cad | MISSING | no | — | — | Mesh repair/visualisation and render support for CAD artefacts — Optional; not assumed available. |
| `prusa-slicer` | additive | MISSING | no | — | — | FDM print preparation/slicing for PLA/PETG/PA-CF/TPU parts — Planned additive-manufacturing preparation tool; G-code profiles are versioned in P3 when tool availability permits. |
| `orca-slicer` | additive | MISSING | no | — | — | FDM print preparation/slicing and filament calibration — Planned additive-manufacturing preparation tool; SLS/MJF production is handled by a supplier. |
| `CuraEngine` | additive | MISSING | no | — | — | Headless slicing engine for reproducible print profiles — Optional; not assumed available. |
| `kicad-cli` | electronics | MISSING | no | — | — | PCB schematic/gerber/BOM export and design-rule checks (P4/P5) — Planned electronics design tool; not assumed available. |
| `ros2` | middleware | MISSING | no | — | — | ROS 2 runtime/CLI for perception/SLAM integration (P6) — Optional; ROS 2 interfaces may be schema-tested without a runtime. |
| `gazebo` | simulation | MISSING | no | — | — | Physics/robotics simulation for MIL/SIL gait and sensor scenarios (P6/P9) — Planned robotics simulator; Python reference models are used when absent. |
| `webots` | simulation | MISSING | no | — | — | Robotics simulation alternative for hexapod and sensor scenarios — Optional simulation alternative; not assumed available. |
| `matlab` | model-based | MISSING | no | — | — | MATLAB MIL/reference modelling and code-generation workflow — Commercial licence and installation required; not assumed available. |
| `simulink` | model-based | MISSING | no | — | — | Simulink plant/controller models and MIL/SIL workflow — MATLAB product; probe requires an installed and licensed Simulink product. |
| `octave` | model-based | AVAILABLE | no | `/usr/bin/octave` | GNU Octave, version 8.4.0 | Open-source numerical fallback for MATLAB-compatible scripts — Not a Simulink equivalent and not a substitute for native MATLAB/Simulink evidence. |
| `pytest` | verification | AVAILABLE | no | `/usr/local/bin/pytest` | pytest 9.2.0 | Automated tests for reference software and tooling — Available as a Python package in most environments. |
| `mypy` | verification | AVAILABLE | no | `/usr/local/bin/mypy` | mypy 2.4.1 (compiled: yes) | Static type checking for Python reference software |
| `ruff` | verification | AVAILABLE | no | `/usr/local/bin/ruff` | ruff 0.17.7 | Python linting and formatting checks |

## Python packages

| Package | Status | Version | Planned use / notes |
| :--- | :--- | :--- | :--- |
| `numpy` | MISSING | — | Numerical arrays and linear algebra for reference models — Python package is not installed in this interpreter. |
| `scipy` | MISSING | — | Optimisation, signal processing, and scientific utilities — Python package is not installed in this interpreter. |
| `matplotlib` | MISSING | — | Plots and evidence figures — Python package is not installed in this interpreter. |
| `trimesh` | MISSING | — | STL/mesh validation and geometric checks for 3D-printed parts — Python package is not installed in this interpreter. |
| `cadquery` | MISSING | — | Parametric CAD scripting alternative for mechanical parts — Python package is not installed in this interpreter. |
| `build123d` | MISSING | — | Parametric CAD scripting alternative for mechanical parts — Python package is not installed in this interpreter. |
| `pytest` | AVAILABLE | 9.2.0 | Automated Python tests |
| `hypothesis` | AVAILABLE | 6.173.4 | Property-based tests |
| `mypy` | AVAILABLE | 2.4.1 | Static type checking |
| `ruff` | AVAILABLE | 0.17.7 | Python linting and formatting |

## Missing optional capabilities

The following planned/optional capabilities were not available in this probe run:

- `cmake`
- `ninja`
- `clang`
- `clang-tidy`
- `cppcheck`
- `valgrind`
- `arm-none-eabi-gcc`
- `openocd`
- `qemu-system-arm`
- `openscad`
- `freecadcmd`
- `blender`
- `prusa-slicer`
- `orca-slicer`
- `CuraEngine`
- `kicad-cli`
- `ros2`
- `gazebo`
- `webots`
- `matlab`
- `simulink`
- `numpy`
- `scipy`
- `matplotlib`
- `trimesh`
- `cadquery`
- `build123d`

These gaps are recorded as environment limitations. They do not block the P0/P1 requirements/toolchain baseline, but they must be resolved or explicitly waived before the corresponding mechanical CAD/STL, additive-manufacturing, electronics, robotics-simulation, target-firmware, EMC, environmental, or model-based verification evidence is claimed.

## Interpretation

- `AVAILABLE` means the executable or package was found and its version probe succeeded.
- `MISSING` means the capability was not present in this environment; it is not an error unless the capability is marked as required.
- `PROBE_FAILED` means the executable exists but the version/product probe failed (for example a licence or installation problem).
- Simulink is probed through MATLAB as a product check; a missing MATLAB installation means Simulink is unavailable in this environment.
