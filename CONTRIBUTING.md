# Contributing

This repository contains safety-relevant research prototypes. Contributions are welcome,
but changes that affect guidance, payload arming, launcher triggering, or hardware limits
require explicit test evidence and a safety review.

## Development setup

Python 3.10+ is required. The core test suite uses `pytest`, `pytest-cov`, `hypothesis`,
and `mypy` in addition to the standard library; optional application dependencies are not
needed for the core tests.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e "01-autonomous-ibvs-uav[dev]" \
                      -e "02-helmet-cuas-net-launcher[dev]"
make check
```

Install the full runtime dependency set separately when working on a specific project:

```bash
cd 01-autonomous-ibvs-uav
python -m pip install -r requirements.txt

cd ../02-helmet-cuas-net-launcher
python -m pip install -r requirements.txt
```

## Before opening a pull request

1. Keep changes scoped to one project unless a root-level change is required.
2. Add or update unit and property tests for pure logic (geometry, guidance, state
   machines, trigger gating, freshness checks).
3. Run `make check`; this includes Ruff, strict `mypy`, and the 90% coverage gate. Run
   `make format` before committing formatting changes.
4. Update the relevant README, safety checklist, or risk register when behavior or limits
   change.
5. Describe hardware validation separately from software tests. Do not claim a flight or
   launcher test that was not performed.

## Safety rules for hardware changes

- Remove propellers, payloads, and the CO₂ cartridge before powered bench tests.
- Never bypass the Safe/Arm path or replace a placeholder credential with a real one.
- Document servo endpoints, sensor calibration values, and failsafe behavior.
- Treat stale telemetry, missing detections, and lost links as unsafe conditions.
- Do not include live credentials, private keys, or personal data in commits.

## Commit style

Use short, imperative commit subjects, for example:

```text
Add IBVS guidance unit tests
Fix ToF freshness gate
Document launcher calibration checklist
```

By contributing, you agree that your contribution is licensed under the repository's MIT
License.
