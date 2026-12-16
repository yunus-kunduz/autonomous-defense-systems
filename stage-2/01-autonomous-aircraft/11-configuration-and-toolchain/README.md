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
