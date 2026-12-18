# Results and Evidence

Generated evidence for Project 02 is stored here by phase (`p0/`, `p1/`, …). Evidence files carry the source commit, configuration hash, tool version, seed (for simulation), and an explicit evidence level (`analysis`, `inspection`, `simulation`, `test`, `demonstration`).

## P0/P1 evidence

| Artefact | Path | Level | Status |
| :--- | :--- | :--- | :--- |
| Toolchain verification report (Markdown) | `../11-configuration-and-toolchain/toolchain-verification/toolchain_report.md` | Inspection | Generated |
| Toolchain verification report (JSON) | `../11-configuration-and-toolchain/toolchain-verification/toolchain_report.json` | Inspection | Generated |
| Traceability validation output | validator stdout (CI log) | Inspection | PASS |
| Baseline/boundary validation output | validator stdout (CI log) | Inspection | PASS |
| P0/P1 test results | `pytest` output (CI log) | Test (host) | PASS |

## P2 evidence

| Artefact | Path | Level | Status |
| :--- | :--- | :--- | :--- |
| P2 verification summary | `p2/p2_verification_summary.md` | Inspection/analysis (host) | Written from executed validator/test output |
| Architecture validator output | validator stdout (CI log) | Inspection (host) | PASS |
| Traceability validator output | validator stdout (CI log) | Inspection (host) | PASS |
| Baseline/boundary validator output | validator stdout (CI log) | Inspection (host) | PASS |
| P0–P2 test results | `pytest` output (CI log) | Test (host) | PASS (26 tests) |

No CAD/STL/FEA, gait simulation, firmware build, target/HIL, bench, environmental chamber, EMC chamber, drop, payload-release, endurance, or field evidence exists at P2.

## Rules

- Simulation results are never labelled as bench, environmental, EMC, or field evidence.
- Unavailable tools and unexecuted tests are recorded as limitations, not replaced by substitute claims.
- Physical, environmental, EMC, drop, endurance, and field evidence remains `NOT_EXECUTED` until executed with a laboratory or partner.
- No certification, MIL-STD compliance, or production-readiness claim is made by this baseline.
