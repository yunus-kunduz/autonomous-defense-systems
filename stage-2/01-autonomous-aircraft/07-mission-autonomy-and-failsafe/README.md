# Mission Autonomy and Failsafe (P7)

- **Status:** Complete reference baseline (2026-12-17); native MATLAB/Simulink, ROS 2 runtime, and certified ARINC 653/DO-178C toolchains were not executed locally and are recorded as limitations.
- **Distribution:** `hybrid-vtol-p7 0.1.0`, import package `mission_autonomy`.
- **Inputs:** P6 `FmsCommand`/landing/transition/failsafe status through the fail-closed read-only `p6_status_view` adapter; P6 is never commanded or modified by P7.
- **Safety boundary:** P7 has **no cargo-release command output, no second release path, no weapon/effector path, and no autonomous targeting/engagement interface**. Civil cargo release remains the single FCC-local fail-closed ADR-0002 gate in P3. Payload/cargo display data is explicitly `monitor_only=True`; the HMI frame carries `PAYLOAD_MONITOR_ONLY`.

## Implemented package

| Module | Content |
| :--- | :--- |
| `models.py` | Mission, authority, failsafe, manual-safety, HMI, payload-monitor, command, and event models; priority/source maps; P6 read-only status view; serialization helpers. |
| `adapters.py` | `p6_status_view`: fail-closed conversion from P6-like FMS/landing/transition/energy/geofence/DAA status; missing/malformed/non-finite status becomes `valid=False` and never produces a command. |
| `mission.py` | Mission phase management, civil task priority list, sensor/resource allocation, approved task rotation/re-ranking, and civil unarmed fleet-sharing status (`NOMINAL`/`DEGRADED`/`UNAVAILABLE`). Non-civil task kinds are excluded from selection and rotation. |
| `authority.py` | HITL/HOTL state machine: initialisation, approval list/countdown/default action, approve/deny, takeover, reclaim, mode switch, invalid-safe latch, explicit ground reset, and termination latch. |
| `failsafe.py` | GCS link-health score, all-active-trigger logging, deterministic priority/source arbitration, phase-dependent datalink-loss backup plan, energy/health/navigation/weather/geofence/DAA/landing triggers, and safe target fallback. |
| `manual.py` | Command authentication/freshness/role/nonce/action-count/elapsed-time validation, test-safe manual takeover, deterministic termination actuator safing, latch, and authorised on-ground reset. |
| `hmi.py` | Critical-preserving alert prioritisation, noncritical suppression cap, display-latency model, operator acknowledgement, DAA authority reporting, rule warnings, and confirmation feedback. |
| `system.py` | `MissionAutonomySystem` one-cycle orchestration of mission, authority, manual safety, failsafe, HMI, and command validation. |
| `simulation.py` | Deterministic discrete-time scenario runner and `ScenarioResult`. |
| `scenarios.py` | 14 deterministic scenarios covering mission, HITL/HOTL authority, approval countdown, takeover/reclaim, invalid authority, datalink loss, energy, weather/geofence, DAA, landing go-around, manual termination, civil fleet sharing, and HMI benchmark. |

## Key equations and policies

- **Link health:** `age_score = clamp(1 - max(age_s - grace_s, 0)/(age_limit_s - grace_s), 0, 1)`; `score = 0.6*age_score + 0.25*packet_ok_rate + 0.15*auth_ok_rate`; link is valid only when the datalink is valid, `age_s <= age_limit_s`, and `score >= score_limit`. Defaults: `grace_s = 0.5`, `age_limit_s = 3.0`, `score_limit = 0.35`.
- **Failsafe priority:** `TERMINATE=1`, `EMERGENCY_LAND=2`, `DAA_AVOID=3`, `CONTAINMENT=4`, `GO_AROUND/DIVERT/LAND_PREAPPROVED=5`, `RTB=6`, `HOLD=7`, `NONE=9`. All active triggers are retained in the log; selection is deterministic by `(priority, source order, action, reason)`. Unknown triggers conservatively select `EMERGENCY_LAND`.
- **Target fallback:** an invalid divert/RTB/landing/emergency target falls back to a validated recovery site, then a validated emergency site, then `HOLD`; an unvalidated site is never executed.
- **Approval countdown:** `deadline = request_time + countdown_s`; `remaining = max(deadline - t, 0)`; expiry executes the declared default action. A site-dependent default falls back to `HOLD` if the site is unavailable/unauthorised/blank.
- **Command policy:** at most 2 actions, elapsed time <= 3 s, command age <= 2 s, nonce required, authenticated operator/test-conductor role, and no future timestamp. Termination latches motor cutoff, neutral surfaces, zero VTOL thrust, and feedback; only an authenticated, on-ground, fresh reset by an authorised role clears the latch.
- **HMI latency:** `min(max_latency_ms, base_latency_ms + per_alert_ms * visible_alerts)`; defaults `120 ms + 8 ms/alert`, capped at `200 ms`; all critical alerts are retained, while noncritical visible alerts are capped at 8.
- **Mission priority/allocation:** enabled civil tasks for the active phase sorted by `(priority, task_id)`; the active task's required sensor kinds are allocated first. An approved task change rotates the active-phase civil task order and re-ranks priorities `1..n`.
- **Energy policy:** critical at remaining fraction <= 0.10 or margin <= 0 m -> `EMERGENCY_LAND`; early return at P6 `RTB` action/`RTB_REQUIRED` or margin <= 500 m -> `RTB`.
- **DAA authority:** VLOS conflict -> `OPERATOR_APPROVAL_REQUIRED_VLOS`; BVLOS conflict -> `AUTONOMOUS_AVOID_BVLOS` (or `..._LINK_LOST`); separation recommendation/manoeuvre only, with no targeting or engagement path.

## Scenario results

Evidence report: [12-results-and-evidence/p7/p7_results.md](../12-results-and-evidence/p7/p7_results.md). All 14 deterministic scenarios pass their configured checks (`all_scenarios_pass=True`, no randomness, 176 total steps, 216 events).

| Scenario | Kind | Steps | Key result |
| :--- | :--- | ---: | :--- |
| `mission_nominal` | mission | 13 | Phase progression `PREFLIGHT -> TAKEOFF -> CRUISE -> MISSION`; priority `RELAY-1, SURVEY-HIGH, IMAGERY-1`; allocation valid; civil fleet `NOMINAL`. |
| `hitl_approval_approved` | authority | 11 | RTB request enters `APPROVAL_PENDING` (`APR-0001`); authenticated approval executes RTB once; final failsafe RTB from operator directive. |
| `hitl_countdown_expired` | authority | 15 | Unanswered 4 s countdown expires at the deadline and executes the declared RTB default action. |
| `authority_transfer_reclaim` | authority | 11 | Takeover cancels approval and blocks RTB; explicit HOTL reclaim succeeds; approved task change rotates `TASK-A -> TASK-B`. |
| `authority_invalid_failsafe` | authority | 13 | Invalid/ambiguous authority enters `INVALID_SAFE`, blocks commands, triggers HOLD, and requires explicit takeover to recover. |
| `datalink_loss_rtb` | failsafe | 13 | Link health falls below thresholds at 3.5 s; deterministic backup plan selects RTB to `HOME-PAD`. |
| `datalink_loss_energy_low` | failsafe | 11 | Energy early-return and datalink-loss RTB coexist; all triggers logged; deterministic source ordering selects ENERGY, action RTB. |
| `energy_emergency_land` | failsafe | 9 | Critical reserve selects `EMERGENCY_LAND` priority 2 at `EMERG-SAFE-1`, outranking early-return RTB. |
| `weather_geofence_priority` | failsafe | 9 | Geofence `CONTAINMENT` priority 4 outranks weather RTB priority 6; both triggers logged; mission suspended. |
| `daa_avoid_bvlos` | failsafe | 7 | BVLOS conflict selects `DAA_AVOID` priority 3; HMI reports separation recommendation only. |
| `landing_go_around` | failsafe | 9 | Landing go-around selects `GO_AROUND` priority 5 with `HOME-PAD` backup and matching HMI landing status. |
| `manual_takeover_termination` | manual | 13 | Physical takeover persists after switch release; termination latches actuator safing; bad reset rejected; authorised on-ground reset clears. |
| `fleet_sharing_civil_standalone` | fleet | 13 | Civil sharing `NOMINAL -> DEGRADED` (non-civil peer rejected) `-> UNAVAILABLE` standalone; mission/safety unaffected. |
| `hmi_benchmark_alerts` | hmi | 29 | Critical alerts preserved; noncritical visible <= 8; latency <= 200 ms; command sequence <= 2 actions and <= 3 s with confirmation. |

Figures under `12-results-and-evidence/p7/`:

- `p7_authority_timeline.png` — authority states, approval countdown, takeover/reclaim, invalid-safe, and termination latch.
- `p7_failsafe_arbitration.png` — priority map, link-health decay, geofence/weather and energy arbitration, dual-trigger timeline.
- `p7_mission_fleet.png` — mission phases, task priority/allocation, civil fleet sharing, and task rotation.
- `p7_hmi_benchmark.png` — alert prioritisation/suppression, latency cap, burst severity/acknowledgement, and command timing limits.

## MATLAB-compatible cross-check and tests

- MATLAB-compatible script: [matlab/run_p7_octave.m](matlab/run_p7_octave.m), executed with GNU Octave 8.4.0; outputs [p7_octave_results.md](../12-results-and-evidence/p7/p7_octave_results.md) and `p7_octave_results.json`. Checks cover link health, priority arbitration, countdown/default fallback, HMI latency, mission priority/allocation, and energy thresholds; `tests/test_p7_matlab_crosscheck.py` compares Octave JSON to Python values.
- Tests: [tests/](tests) — mission/authority/adapters/boundary, failsafe/manual safety, HMI/command validation, deterministic scenarios, and Octave cross-check. Local verification: **28 pytest tests passed**, Ruff check clean, strict mypy clean (17 source files).
- Evidence script: [scripts/run_p7_analysis.py](scripts/run_p7_analysis.py) writes `p7_summary.json`, `p7_scenario_matrix.csv`, `p7_events.jsonl`, `p7_results.md`, and four plots.

From `stage-2/01-autonomous-aircraft/`:

```bash
.venv/bin/python -m pytest 07-mission-autonomy-and-failsafe/tests -q
.venv/bin/ruff check 07-mission-autonomy-and-failsafe
.venv/bin/mypy --strict 07-mission-autonomy-and-failsafe/src 07-mission-autonomy-and-failsafe/tests 07-mission-autonomy-and-failsafe/scripts
octave --no-gui --quiet 07-mission-autonomy-and-failsafe/matlab/run_p7_octave.m > 12-results-and-evidence/p7/p7_octave_results.md
.venv/bin/python 07-mission-autonomy-and-failsafe/scripts/run_p7_analysis.py
```

## Limitations and non-claims

- P7 is a deterministic supervision/state-machine reference simulation, not a flight test, HIL, Iron Bird, or certification result.
- The HMI benchmark is a scripted alert/command benchmark; it is not a human-factors trial or measured avionics latency.
- External MAVLink/ROS 2 bridges are not integrated into the P7 evidence run; only the autonomy supervisor, authority, failsafe, manual-safety, and HMI models are exercised.
- P6 status is consumed through a fail-closed read-only adapter; no full P6-in-the-loop mission simulation is claimed.
- Native MATLAB/Simulink, ROS 2 runtime, and certified ARINC 653/DO-178C toolchains are not executed; `.m` files are Octave-tested and standards artefacts are project profiles.
- No hardware, HIL, flight-test, regulatory approval, release-authorization, weapon/effector, or targeting claim is made. P7 adds no cargo-release command or second release path.
