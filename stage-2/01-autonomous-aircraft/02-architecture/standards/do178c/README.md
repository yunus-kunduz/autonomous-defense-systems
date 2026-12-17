# DO-178C-aligned lifecycle and evidence map

**Purpose:** Use DO-178C airworthiness-software lifecycle concepts as the project's verification/evidence discipline for the unarmed civil hybrid VTOL baseline. This is a **DO-178C-aligned engineering mapping**, not a certification, conformity, or approval claim. Target DAL/IDAL and certification authority engagement are deferred to the P10 safety case and industry partner.

## Mapping used by the project

| DO-178C lifecycle area | Project 01 implementation | Evidence location |
| :--- | :--- | :--- |
| Planning | Phase roadmap, acceptance gates, configuration/seed provenance, standards baseline | `00-program-management/roadmap/roadmap.md`, `01-requirements/acceptance-criteria/acceptance_criteria.md` |
| Requirements | SYS/SWR/SAF requirements with verification method and traceability CSV | `01-requirements/`, `00-program-management/traceability/traceability_matrix.csv` |
| Design | FACE-aligned UoP ports, ARINC 653 partition schedule, ICD and state machines | `02-architecture/face-ima-design/`, `02-architecture/standards/`, `02-architecture/interfaces/ICD.md` |
| Coding/verification | Python/MATLAB-compatible reference models, unit tests, fault injection, Monte Carlo seeded runs, closed-loop GNC/FMS simulation, deterministic mission/authority/failsafe/HMI scenarios, P8 host/reference C11 modules, C tests/scenarios, static rule scan, and host gcov coverage | `03-...`/`04-...`/`05-...`/`06-...`/`07-...`/`08-...` packages and `12-results-and-evidence/` |
| Configuration | Deterministic seeds, config/parameter capture in summary JSON, P8 20-key schema config hash and source SHA-256, run provenance | `12-results-and-evidence/*/*_summary.json` |
| Verification coverage | P8 host/reference gcov statement/branch execution (**not DO-178C qualified, not MC/DC, not target coverage**); statement/branch/MC/DC and qualified structural coverage on embedded C/C++ target | `12-results-and-evidence/p8/p8_coverage.md`; **target/qualified coverage not executed — planned P9/P10 (`DO178C-COV-02`)** |
| Safety/security assessment | FMEA/FTA, threat model, target crypto/secure-boot/update, HIL/Iron Bird test cards; P8 host command-authentication/static-boundary checks recorded only | **Assessment not executed — planned P9/P10**; host security baseline in `12-results-and-evidence/p8/p8_results.md` |

## Current phase objective status

The machine-readable objective/evidence matrix is [verification_evidence_matrix.csv](verification_evidence_matrix.csv). Every row names the requirement IDs, evidence path, verification method, status, and explicit limitation. P6 adds EXECUTED reference rows for GNC/FMS closed-loop simulation, pytest, Octave cross-check, and source/seed provenance; P7 adds EXECUTED reference rows for mission/authority/failsafe/HMI deterministic simulation, pytest, Octave cross-check, and source/seed provenance; P8 adds EXECUTED **host/reference** rows for embedded C11 tests/scenarios/static analysis, configuration/source provenance, host gcov line/branch structural coverage (`DO178C-COV-01`), and command-authentication/static-boundary evidence (`DO178C-SEC-01`), while `DO178C-COV-02` keeps target/qualified statement/branch/MC/DC coverage planned for P9/P10. Rows with `Planned` or `Not executed` must not be reported as completed verification.

## Rules for later phases

1. Every SYS/SWR/SAF requirement shall retain requirement ID, verification method, evidence path, and pass/fail status.
2. Simulation evidence shall record tool/version, configuration, seed, scenario count, and pass/fail metrics; it shall never be labelled as bench, HIL, Iron Bird, or flight test unless actually executed.
3. Tool qualification and structural coverage statements require actual tool/hardware execution records; missing tools are recorded as gaps (for example native MATLAB/Simulink in RISK-009).
4. External telemetry bridges (MAVLink/ROS 2) carry status/health/navigation data only and shall not carry a civil cargo-release actuator command; release remains a fail-closed FCC-local path under ADR-0002.
5. No weapon/effector/SMS/LAR/targeting/firing interface or evidence path is permitted.
