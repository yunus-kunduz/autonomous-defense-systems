# Traceability

`traceability_matrix.csv` is the P1 baseline amended in P3 (civil relief cargo release) linking each system requirement (`SYS-*`) to software requirements (`SWR-*`), safety requirements (`SAF-*`), planned verification methods, and status. Current baseline: **43 SYS / 31 SWR / 22 SAF** (see also ADR-0002).

## Columns

| Column | Meaning |
| :--- | :--- |
| `sys_id` | System requirement ID defined in `01-requirements/system-requirements/system_requirements.md` |
| `domain` | Requirement domain |
| `requirement_summary` | Short summary; the normative statement is in the requirement document |
| `software_requirements` | Linked `SWR-*` IDs, separated by `;` |
| `safety_requirements` | Linked `SAF-*` IDs, separated by `;`; `—` if none is directly applicable |
| `planned_verification` | Planned verification method codes: A/I/S/T/D |
| `status` | Baseline status (`APPROVED_BASELINE` at P1) |

## Validation

Run:

```bash
python3 11-configuration-and-toolchain/scripts/validate_traceability.py
python3 -m pytest 11-configuration-and-toolchain/tests -q
```

The validator checks that every `SYS-*` definition is present in both the requirements document and the CSV, that `SWR-*`/`SAF-*` links resolve to defined requirements, and that parent `SYS` references in lower-level documents exist.
