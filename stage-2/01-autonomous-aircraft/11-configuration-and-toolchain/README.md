# Configuration and Toolchain (P0, ongoing)

Contents:

- `scripts/check_toolchain.py`: dependency-free environment capability probe.
- `toolchain-verification/toolchain_report.md` and `.json`: recorded availability of Python, C/C++, build tools, MATLAB/Simulink, and Python scientific packages.
- `tests/test_toolchain.py`: smoke tests for the toolchain probe.
- Configuration management and coding-standard notes are added as phases progress.

Run from the project root:

```bash
python3 11-configuration-and-toolchain/scripts/check_toolchain.py \
  --output 11-configuration-and-toolchain/toolchain-verification/toolchain_report.md \
  --json-output 11-configuration-and-toolchain/toolchain-verification/toolchain_report.json
python3 -m pytest 11-configuration-and-toolchain/tests -q
```

The probe records missing tools as `MISSING`; absence of MATLAB/Simulink or scientific libraries is a known limitation, not a failure hidden from the evidence record.

Verification baseline notes (P8/P9): P8 uses host GCC/G++ 13.3.0, GNU Make 4.3, and gcov 13.3.0 with strict warnings, `-fanalyzer`, C tests/scenarios, a custom static-rule scan, and host gcov coverage. P9 reuses GCC/Make for the P8 host SIL component harness and runs Python MIL/reduced-order Monte Carlo screening. Still missing/unexecuted: CMake/Ninja, clang/clang-tidy, cppcheck, valgrind, ROS 2/rclpy/colcon, native MATLAB/Simulink, certified ARINC 653 RTOS/IMA target, target hardware, and qualified DO-178C coverage/qualification tools. No target RTOS/hardware, HIL, Iron Bird, flight-test, certification, or qualified-coverage claim is made (`RISK-021`, `RISK-024`, `RISK-025`).
