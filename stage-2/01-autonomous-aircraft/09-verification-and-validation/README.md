# Verification and Validation (P9)

P9 is the integration and verification baseline for Stage 2 / Project 01. It consumes the P3-P8 reference baselines **read-only** and adds no cargo-release command, no second release path, and no weapon/effector/targeting/engagement interface. The single FCC-local ADR-0002 civil relief cargo-release gate remains in P3.

## Implemented baseline

- Python package `hybrid-vtol-p9` (`verification_validation`) with:
  - **Requirement-traceable test-card catalogue** (`catalog.py`): **45** cards covering 50 P9-tracked requirements at **100%** coverage. Cards are MIL (28: 13 P6 scenarios, 14 P7 scenarios, 1 Monte Carlo campaign), SIL (4: P8 unit, P8 scenario, P8 auth/reset, P9 boundary), HIL (4), Iron Bird (5), and flight-test (4). Every planned HIL/Iron Bird/flight card is explicitly NOT_EXECUTED and carries preconditions, steps, pass criteria, and abort criteria.
  - **MIL scenario wrappers** (`mil.py`): consume the P6 (`gnc_fms`) and P7 (`mission_autonomy`) catalogues by exact scenario name and record pass/fail, step/event counts, metrics, and evidence references. **27/27** deterministic MIL scenarios pass (**13 P6 + 14 P7**).
  - **SIL host component harness** (`sil.py`): builds and runs the P8 C11 library/tests/scenarios with the simulated HAL and validates 12 scenario payload keys, 909 C checks/0 failures, nominal scheduler dispatch counters, overrun counters, watchdog/health/config/auth/reset/log/clamp/schedule checks. **PASS**.
  - **Reduced-order Monte Carlo screening** (`monte_carlo.py`): deterministic seed `20261217`, **2000 trials** stratified across `nominal`, `wind`, `low_energy`, `gnss_outage`, `geofence_intrusion`, and `traffic_conflict`. Trials use a kinematic point-mass plant with P6 `RouteGuidance`, `EnvelopeProtector`, `EnergyManager`, `GeofenceMonitor`, and `DAAManager`. **2000/2000** meet the P9 screening pass criteria (zero geofence breaches, zero reserve breaches, all GNSS faults detected, all traffic trials DAA-triggered with minimum separation >= 20 m, low-energy RTB/divert or safe completion, geofence containment triggered).
  - **Boundary audit** (`boundary.py`): AST scan of executable identifiers in P9 source for forbidden weapon/effector/targeting/engagement/release-command identifiers; **PASS** with zero findings. Prose/comments may describe the safety boundary.
  - **Tests** (`tests/test_verification_validation.py`): catalogue/traceability, model validation, boundary detection, Monte Carlo determinism/rules/config validation, selected P6/P7 MIL scenarios, P8 SIL integration, and evidence/provenance checks.

## Evidence

Generated evidence is under [12-results-and-evidence/p9](../12-results-and-evidence/p9/):

- [p9_results.md](../12-results-and-evidence/p9/p9_results.md) - report with commands, numerical results, worked calculations, and explicit limitations
- [p9_summary.json](../12-results-and-evidence/p9/p9_summary.json) - machine-readable checks and counts
- [p9_test_cards.csv](../12-results-and-evidence/p9/p9_test_cards.csv) - all 45 cards with status/evidence
- [p9_mil_results.csv](../12-results-and-evidence/p9/p9_mil_results.csv) / [p9_mil_results.json](../12-results-and-evidence/p9/p9_mil_results.json) - P6/P7 MIL results
- [p9_monte_carlo_summary.csv](../12-results-and-evidence/p9/p9_monte_carlo_summary.csv), [p9_monte_carlo_trials.csv](../12-results-and-evidence/p9/p9_monte_carlo_trials.csv), and three plots (`p9_monte_carlo_rates.png`, `p9_energy_margin.png`, `p9_cross_track.png`)
- [p9_requirement_coverage.csv](../12-results-and-evidence/p9/p9_requirement_coverage.csv) - 50/50 P9-tracked requirements
- [p9_boundary_scan.json](../12-results-and-evidence/p9/p9_boundary_scan.json), [p9_provenance.json](../12-results-and-evidence/p9/p9_provenance.json)
- [p9_hil_iron_bird_procedures.md](../12-results-and-evidence/p9/p9_hil_iron_bird_procedures.md) - planned HIL/Iron Bird/flight procedures (NOT_EXECUTED)

## Reproduction

```bash
# From stage-2/01-autonomous-aircraft/
.venv/bin/pip install --no-deps -e ./09-verification-and-validation
make PYTHON=.venv/bin/python p9-check
.venv/bin/python -m pytest 09-verification-and-validation/tests -q
make PYTHON=.venv/bin/python p9-evidence
```

## Explicit boundary and limitations

- P9 executes **host/reference MIL and host SIL component** tests only. It does **not** claim a full P3-P7-to-C closed-loop SIL, target RTOS/IMA execution, hardware/HIL, Iron Bird, flight test, certification, or release authorization.
- The 2000-trial Monte Carlo is a **reduced-order kinematic screening harness**, not a P3 6-DOF Monte Carlo campaign. Bounded wind/gust/outage/traffic/energy ranges and 100% screening pass rate do not establish operational reliability or airworthiness.
- HIL (4), Iron Bird (5), and flight-test (4) cards are procedures only and are marked `NOT_EXECUTED`; executing them requires bench/hardware, regulatory/airspace approval, safety case, and an industry partner.
- P9 adds no cargo-release implementation or command; it references the existing single ADR-0002 gate only in planned verification cards and boundary audit. No weapon/effector/targeting/engagement interface is permitted.
- Native MATLAB/Simulink, ROS 2/colcon, CMake/Ninja, clang-tidy, cppcheck, valgrind, certified ARINC 653 RTOS/IMA, target hardware, and qualified DO-178C coverage tools remain unavailable and unexecuted (`RISK-021`, `RISK-024`, `RISK-025`).
