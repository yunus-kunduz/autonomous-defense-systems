# DO-178C-aligned lifecycle and evidence map

**Purpose:** Use DO-178C airworthiness-software lifecycle concepts as the project's verification/evidence discipline for the unarmed civil hybrid VTOL baseline. This is a **DO-178C-aligned engineering mapping**, not a certification, conformity, or approval claim. Target DAL/IDAL and certification authority engagement are deferred to the P10 safety case and industry partner.

## Mapping used by the project

| DO-178C lifecycle area | Project 01 implementation | Evidence location |
| :--- | :--- | :--- |
| Planning | Phase roadmap, acceptance gates, configuration/seed provenance, standards baseline | `00-program-management/roadmap/roadmap.md`, `01-requirements/acceptance-criteria/acceptance_criteria.md` |
| Requirements | SYS/SWR/SAF requirements with verification method and traceability CSV | `01-requirements/`, `00-program-management/traceability/traceability_matrix.csv` |
| Design | FACE-aligned UoP ports, ARINC 653 partition schedule, ICD and state machines | `02-architecture/face-ima-design/`, `02-architecture/standards/`, `02-architecture/interfaces/ICD.md` |
| Coding/verification | Python/MATLAB-compatible reference models, unit tests, fault injection, Monte Carlo seeded runs, closed-loop GNC/FMS simulation, deterministic mission/authority/failsafe/HMI scenarios | `03-...`/`04-...`/`05-...`/`06-...`/`07-...` packages and `12-results-and-evidence/` |
| Configuration | Deterministic seeds, config/parameter capture in summary JSON, run provenance | `12-results-and-evidence/*/*_summary.json` |
| Verification coverage | Statement/branch/MC/DC and structural coverage on embedded C/C++ hardware target | **Not executed — planned P8/P9** |
| Safety/security assessment | FMEA/FTA, threat model, HIL/Iron Bird test cards | **Not executed — planned P8–P10** |

## Current phase objective status

The machine-readable objective/evidence matrix is [verification_evidence_matrix.csv](verification_evidence_matrix.csv). Every row names the requirement IDs, evidence path, verification method, status, and explicit limitation. P6 adds EXECUTED reference rows for GNC/FMS closed-loop simulation, pytest, Octave cross-check, and source/seed provenance; P7 adds EXECUTED reference rows for mission/authority/failsafe/HMI deterministic simulation, pytest, Octave cross-check, and source/seed provenance; rows with `Planned` or `Not executed` must not be reported as completed verification.

## Rules for later phases

1. Every SYS/SWR/SAF requirement shall retain requirement ID, verification method, evidence path, and pass/fail status.
2. Simulation evidence shall record tool/version, configuration, seed, scenario count, and pass/fail metrics; it shall never be labelled as bench, HIL, Iron Bird, or flight test unless actually executed.
3. Tool qualification and structural coverage statements require actual tool/hardware execution records; missing tools are recorded as gaps (for example native MATLAB/Simulink in RISK-009).
4. External telemetry bridges (MAVLink/ROS 2) carry status/health/navigation data only and shall not carry a civil cargo-release actuator command; release remains a fail-closed FCC-local path under ADR-0002.
5. No weapon/effector/SMS/LAR/targeting/firing interface or evidence path is permitted.
