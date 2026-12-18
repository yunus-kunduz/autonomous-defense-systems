# P2 verification summary

- **Phase:** P2 — System, mechanical, electrical and software architecture (PDR)
- **Date:** 2026-12-18
- **Evidence level:** Inspection and analysis (host). All results are documentary, analytical, or host-side validation only.
- **Gate result:** PDR self-assessed PASS (see [PDR checklist](../../02-architecture/pdr/pdr_checklist.md)); open actions OA-01…OA-04 carried to P3/P4.
- **No physical evidence:** No CAD/STL/FEA, 3D gait/knee/actuator simulation, firmware build, target/HIL, bench, environmental chamber, EMC chamber, drop, payload-release, endurance, or field test was executed in P2. No certification, MIL-STD compliance, spectrum approval, or production-readiness claim is made.

## 1. Executed commands and results

Run from `stage-2/02-biomimetic-marker-robot/` on system Python 3.12.3 (stdlib validators/tests) unless noted.

| Check | Command | Result |
| :--- | :--- | :--- |
| Traceability validator | `python3 11-configuration-and-toolchain/scripts/validate_traceability.py` | PASS — 36 SYS / 33 SWR / 23 SAF; 79 SYS→SWR links; 55 SYS→SAF links |
| Baseline/boundary validator | `python3 11-configuration-and-toolchain/scripts/validate_baseline.py` | PASS — required docs/dirs, boundary phrases, 36 SYS / 33 SWR / 23 SAF counts, 28 risk rows, P0–P2 completion rows, forbidden backticked identifiers absent |
| Architecture validator | `python3 11-configuration-and-toolchain/scripts/validate_architecture.py` | PASS — `Architecture validation passed.` |
| Test suite | `python3 -m pytest 11-configuration-and-toolchain/tests -q` | PASS — 26 passed (14 P0/P1 + 12 P2) |
| Lint | `ruff check 11-configuration-and-toolchain` via Project 01 venv | PASS — `All checks passed!` |
| Format check | `ruff format --check 11-configuration-and-toolchain` via Project 01 venv | PASS — `9 files already formatted` |
| Type check | `mypy --strict 11-configuration-and-toolchain/scripts 11-configuration-and-toolchain/tests` via Project 01 venv | PASS — `Success: no issues found in 8 source files` |
| Full local check | `make PYTHON=../01-autonomous-aircraft/.venv/bin/python RUFF=../01-autonomous-aircraft/.venv/bin/ruff MYPY=../01-autonomous-aircraft/.venv/bin/mypy check` | PASS (exit 0); the run regenerated the toolchain probe report under the venv interpreter (`required=PASS`, `optional_missing=24`), while the committed P0 probe report remains the system-interpreter report (`/usr/bin/python3`, `optional_missing=27`); both are honest for their interpreter |

The CI workflow [`.github/workflows/stage-2-02-ci.yml`](../../../.github/workflows/stage-2-02-ci.yml) runs `make lint`, `make typecheck`, `make validate` (all three validators), `make check-toolchain`, and `make test` on Python 3.10, 3.11, and 3.12, plus a Python 3.12 boundary-audit job that runs the three validators and checks the excluded-scope statements.

## 2. What the architecture validator checks

`11-configuration-and-toolchain/scripts/validate_architecture.py` is a dependency-free Python 3.10–3.12 stdlib tool. It validates:

1. **Document and directory completeness:** 20 required P2 documents/data files exist and are non-empty; 12 architecture subdirectories exist; required section headings exist in system/mechanical/electrical/software architecture, ICD, EMC, DFM/DFA, budgets, and PDR checklist.
2. **Placement gate (`SM-PG-001`):** exactly the 8 defined states; initial state `SAFE_LOCKED`; max pulse 1.0 s and confirmation timeout 2.0 s; all 11 required release interlocks present; every release-path target (`ARM_REQUESTED`, `ARMED`, `APPROVAL_PENDING`, `RELEASE_READY`, `RELEASED`) has exactly one incoming transition from the specified predecessor with the specified trigger; no global transition targets any forward release state; `APPROVAL_PENDING -> RELEASE_READY` carries all 11 interlocks; `RELEASE_READY -> RELEASED` carries single-cell, arm-switch, and confirmation guards; no shortcut/alternate `RELEASE_READY`/`RELEASED` exit; arm-switch-safe global removes rail power from armed states; tamper global covers all non-fault states to `FAULT_LOCKED`; all states reachable; fail-closed/single-path invariants present.
3. **Mission/authority (`SM-MA-001`):** exactly the 15 defined states; initial `BOOT`; unique incoming transition to `PLACING` only from `SITE_STOPPED` with guards `static_stance_stable`, `physical_arm_switch_armed`, `no_critical_fault`, `placement_gate_armed`; no global into `PLACING`; global E-stop/watchdog/SoC-loss targets `SAFE_STOP`; tamper global targets `FAULT` across operational states; modes `HITL`/`HOTL`; two-step HITL approval; bounded countdown; default-deny on expiry; HOTL allowlist requires all release interlocks; authority references the placement gate; no latch-rail energising state/transition; no-releasable-authority invariants present; all states reachable.
4. **Gait (`SM-GAIT-001`):** 6 legs × 3 DOF; 12 states; active states have stance + swing = 6 with ≥ 3 stance legs and ≤ 3 swing legs; tripod groups A = {FL, RL, MR}, B = {FR, RR, ML} partition the six legs; ≥ 100 Hz cycle rate; 0.6 s period; ≥ 30 mm static margin; recovery timeout ≤ 2 s; safe-lower timeout ≤ 1 s; unique IDs; E-stop/watchdog/fault and tamper globals to `GAIT_FAULT`; all states reachable.
5. **Component traceability:** 36 unique components; all SYS/SWR/SAF references exist in P1 requirement documents; every SYS, SWR, and SAF is allocated to at least one component (all 36/33/23 covered); SWR and SAF allocations agree with P1 parent links (no contradictions/orphans).
6. **ICD:** 33 signals `ICD-001..ICD-033`; endpoints are defined component IDs; required signals present; `LATCH_PULSE` is unique, safety-relevant, fails to locked fault, and states no other component/test mode/interface can assert it; data signals have positive rate/timeout; safety-relevant signals have fail-safe defaults and positive timeouts except continuous hardware power/interlock rows (timeout 0).
7. **EMC matrix:** exact 13 required methods; statuses limited to `PLANNED_NOT_EXECUTED` and `NOT_APPLICABLE_TAILORED_OUT`; RS105 explicitly tailored out; rationale/design-controls/planned-verification non-empty; markdown states no compliance claim.
8. **Budgets:** mass items sum to target ≤ 2.0 kg; payload fraction within 20–30%; kinematics L2/L3/reach ordering, far-stroke utilisation ≤ configured maximum, static margin ≥ 30 mm, nominal gait speed within requirement and configured maximum; energy from 6S × nominal cell voltage × capacity × usable DoD with 20% reserve, recomputed mode powers and endurances match reported values, all modes ≥ 45 min, nominal within 45–90 min, peak current < BMS peak, high-mode current < BMS continuous; 72 h standby energy matches power × hours, ≤ 20% reserve, allocations sum to average power; sensor-node usable energy and 30-day energy match and stay within usable energy; thermal surface resistance, per-mode dissipation, surface rise and +55 °C temperatures match computed values and hot-ambient exceedance is flagged for derating with OA-01 in notes.
9. **DFM/DFA and PDR content:** DFM plan contains 7075-T6, PA-CF, STL, print-profile, first-article, DFM, DFA, traceability; PDR checklist contains PASS, OA-01, OA-04, ≥ 8 checked boundary items, and no unchecked `- [ ]` item.
10. **Boundary:** forbidden identifier regex applied to backticked tokens in all required P2 markdown documents and to component/state/guard/signal/EMC identifiers; narrative exclusion statements remain permitted and present.

## 3. Executed analytical checks recorded in P2

| Check | Result | Basis |
| :--- | :--- | :--- |
| Mass budget | 2.00 kg total (≤ 2.0 kg limit); 1.55 kg dry; 0.45 kg payload = 22.5% (within 20–30%); 56.25 g/cell at nominal 8 cells | Allocation; aggressive chassis 0.18 kg and 25 g/actuator flagged RISK-026/OA-02 |
| Energy/endurance | 66.6 Wh pack; 53.28 Wh usable; 10.656 Wh reserve; 42.624 Wh mission; eco 94.7 min, nominal 61.0 min, high 45.8 min; all modes ≥ 45 min with ≥ 20% reserve at 45 min | Hand calculation from allocated loads |
| Standby | 72 h × 0.12 W = 8.64 Wh = 16.2% of usable, below 10.656 Wh reserve; after 72 h standby 33.98 Wh mission energy remains (eco 75.5 / nominal 48.7 / high 36.5 min) | Allocation; combined standby+mission constraint recorded |
| Peak current | 216 W motors + 20 W avionics = 236 W → 10.63 A at 22.2 V < 15 A BMS continuous and < 30 A peak; high mode 55.9 W → 2.52 A | Hand calculation |
| Sensor-node standby | ER14505-class 3.6 V × 2.4 Ah = 8.64 Wh; usable 70% = 6.048 Wh; 30 days at 0.5 mW = 0.36 Wh (6.0%) | Allocation |
| Kinematics | L2 = 110 mm, L3 = 145 mm (Lmax 255 mm), H = 105 mm, R = 155 mm, stroke 100 mm; neutral d = 187.2 mm (73.4% Lmax), far r = 205 mm d = 230.3 mm (90.3% — flagged RISK-027), near r = 105 mm d = 148.5 mm (58.2%), toe lift r = 120 mm z = 100 mm d = 120.1 mm (47.1%); speed 0.333 m/s at T = 0.6 s | Planar analytical check only; no 3D gait simulation |
| Static stability | Support triangle inradius 77.5 mm − 20 mm max CoM offset = 57.5 mm ≥ 30 mm required margin (planar estimate) | Hand calculation; 3D/terrain cases pending P3 |
| Thermal | Effective area 0.22 m², h = 14.5 W/m²K, R = 0.313 K/W; surface rise 8.5/13.1/17.5 K (eco/nominal/high); surface at 25 °C ambient 33.5/38.1/42.5 °C; at +55 °C ambient 63.5/68.1/72.5 °C → conflicts with +55 °C discharge limit; OA-01/RISK-025 | Preliminary lumped model; detailed P4 model and ECR required |

## 4. P2 test inventory (12 new tests)

`11-configuration-and-toolchain/tests/test_architecture.py`:

1. `test_architecture_validation_passes` — clean repository passes.
2. `test_machine_readable_state_machine_counts_and_release_chain` — machine counts (8/13/3, 15/34/2, 12/19/2), 11 interlocks, linear release chain, no global into forward release states.
3. `test_second_release_path_and_shortcut_are_rejected` — injected `ARMED -> RELEASED` transition rejected.
4. `test_missing_release_interlock_is_rejected` — removing `geofence_valid` from PG-T06 rejected.
5. `test_release_limits_and_arm_switch_global_are_enforced` — pulse 2.5 s and removed arm-safe global rejected.
6. `test_mission_machine_handoff_requires_armed_gate` — removing `placement_gate_armed` from MT-15 rejected.
7. `test_gait_requires_three_stance_legs_and_tripod_partition` — 2 stance/4 swing legs and non-partitioning tripod rejected.
8. `test_icd_latch_signal_cannot_have_alternate_actuator` — adding alternate latch assertion rejected.
9. `test_emc_compliance_claim_and_missing_method_are_rejected` — missing RS103 and `COMPLIANT` status rejected.
10. `test_budget_payload_energy_and_standby_limits_are_enforced` — payload below 20%, high-mode endurance below 45 min, standby above reserve rejected.
11. `test_component_traceability_requires_full_requirement_coverage` — unallocating SAF-017 rejected.
12. `test_forbidden_identifier_in_p2_document_is_rejected` — forbidden backticked identifier in P2 markdown rejected.

Existing baseline tests were updated intentionally: risk rows 24 → 28 (RISK-001..028), and P0–P2 are now asserted Complete while P3/P4/P12 remain Planned.

## 5. Limitations and open items

- All P2 numerical values are allocations/hand calculations, not measurements or simulation; no datasheet or supplier data has been incorporated.
- The thermal model is a lumped surface-resistance check; internal gradients, battery-bay temperature, transient heat capacity, solar load, and contact resistance are unmodelled. OA-01 (hot-ambient thermal vs discharge limit) must be resolved in P4 with an ECR.
- Mass allocations are at the 2.0 kg ceiling with no positive margin; OA-02/P3 CAD/FEA/BOM confirmation is required.
- No 3D gait/kinematics, FEA, tolerance stack, CAD-as-code, STL, print profile, or metal drawing exists yet; OA-03/P3 deliverables are required before CDR.
- No external verification of any kind has been executed; OA-04 covers P3–P12 simulation, HIL, bench, environmental, EMC, drop, payload-release, endurance, and field campaigns.
- The PDR is a self-assessed documentary/analytical gate, not an independent audit or certification.
