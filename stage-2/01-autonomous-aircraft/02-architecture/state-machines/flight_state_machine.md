# Flight, Authority, and Failsafe State Machines

- **Baseline:** P2 (2026-12-16)
- **Related ICD signals:** `mission.phase`, `aut.*`, `failsafe.*`, `gnc.mode`, `veh.*`
- **Scope:** Unarmed civil/industrial hybrid VTOL aircraft; no weapon/effector states exist.

## 1. Flight/mission phase state machine

```mermaid
stateDiagram-v2
    [*] --> GROUND
    GROUND --> PREFLIGHT: power-on + config check
    PREFLIGHT --> TAKEOFF_VTOL: arm + takeoff approval + interlocks valid
    PREFLIGHT --> GROUND: abort/disarm
    TAKEOFF_VTOL --> TRANSITION_TO_WING: transition criteria met
    TAKEOFF_VTOL --> HOVER: vertical climb complete / hold
    TAKEOFF_VTOL --> EMERGENCY_LAND: fault/abort
    HOVER --> TRANSITION_TO_WING: transition criteria met
    HOVER --> APPROACH: landing clearance
    HOVER --> EMERGENCY_LAND: fault/energy/geofence
    TRANSITION_TO_WING --> CRUISE: wing-borne stable
    TRANSITION_TO_WING --> HOVER: abort to hover
    TRANSITION_TO_WING --> EMERGENCY_LAND: unrecoverable fault
    CRUISE --> MISSION: mission area/task start
    CRUISE --> LOITER: hold instruction
    CRUISE --> TRANSITION_TO_HOVER: recovery area reached
    CRUISE --> RTB: RTB trigger
    CRUISE --> DIVERT: divert decision
    MISSION --> CRUISE: task complete
    MISSION --> LOITER: hold instruction
    MISSION --> RTB: RTB trigger
    MISSION --> DIVERT: divert decision
    MISSION --> TRANSITION_TO_HOVER: recovery area reached
    LOITER --> CRUISE: resume route
    LOITER --> MISSION: resume task
    LOITER --> RTB: RTB trigger
    LOITER --> TRANSITION_TO_HOVER: recovery area reached
    RTB --> TRANSITION_TO_HOVER: home/recovery area reached
    RTB --> APPROACH: landing clearance in hover
    DIVERT --> TRANSITION_TO_HOVER: alternate recovery area reached
    DIVERT --> APPROACH: alternate landing clearance
    TRANSITION_TO_HOVER --> HOVER: hover stable
    TRANSITION_TO_HOVER --> EMERGENCY_LAND: abort/fault
    APPROACH --> LANDING: alignment/lock/pad/wind/score valid
    APPROACH --> GO_AROUND: go-around criterion
    APPROACH --> DIVERT: divert decision
    APPROACH --> EMERGENCY_LAND: critical fault
    LANDING --> GROUND: touchdown confirmed + disarm
    LANDING --> GO_AROUND: abort before touchdown
    GO_AROUND --> APPROACH: retry clearance
    GO_AROUND --> DIVERT: alternate selected
    GO_AROUND --> CRUISE: climb to wing-borne recovery
    EMERGENCY_LAND --> GROUND: touchdown/safe
    EMERGENCY_LAND --> TERMINATED: termination executed
    GROUND --> TERMINATED: post-flight/test termination latch (reset on ground)
    TERMINATED --> GROUND: authorised ground reset only
```

### Transition rules and guards

| From -> To | Trigger / guard | Actions / authority | Related requirements |
| :--- | :--- | :--- | :--- |
| GROUND -> PREFLIGHT | Power-on, config parse, no latched termination fault | `SWC-CONFIG` loads/validates; log boot event | SWR-ARC-003, SAF-013 |
| PREFLIGHT -> TAKEOFF_VTOL | Operator approval (HITL if configured), arm interlock, mass/CG valid, sensors/health nominal, geofence/corridor valid, landing-site/datalink status acceptable | `SWC-VEH-MGR` checks; FCC accepts only valid authority state; start mission log | SYS-PLT-003, SYS-OPS-001, SAF-013 |
| TAKEOFF_VTOL -> HOVER | Vertical climb/target hover criteria reached | Transition to hover hold; mission/PAUSE indication | SYS-PLT-002, SYS-AUT-001 |
| HOVER / TAKEOFF_VTOL -> TRANSITION_TO_WING | Transition preconditions: airspeed/height/attitude, actuator/health, energy, state uncertainty within corridor | `SWC-GNC` executes transition; monitor abort criteria | SYS-GNC-002, SAF-008 |
| TRANSITION_TO_WING -> CRUISE | Wing-borne stable criteria met | Complete transition; enable wing-borne guidance | SYS-GNC-002, SAF-008 |
| TRANSITION_TO_WING -> HOVER | Abort criteria or operator abort | Abort to hover; log reason; no mission advancement | SAF-008 |
| CRUISE/MISSION/LOITER -> TRANSITION_TO_HOVER | Recovery area reached or RTB/DIVERT/GO_AROUND/emergency path | Transition to hover per envelope; monitor criteria | SYS-GNC-002, SAF-008 |
| HOVER -> APPROACH | Landing clearance, site selected, `land.*` valid | Start approach; `SWC-LAND` checks pad/occupancy/obstacle/wind/precision lock | SYS-GNC-003..005, SAF-009 |
| APPROACH -> LANDING | Precision lock present, pad clear/obstacle clear, wind/gust within limit, alignment/glide-slope within limits, landing score above threshold | Descend; gear/flap/brake per config; record touchdown telemetry | SYS-GNC-003..005, SAF-009 |
| APPROACH/LANDING -> GO_AROUND | Any landing criterion fails, operator go-around, DAA/obstacle conflict | Abort descent, climb/hold per GNC policy, show reason | SYS-GNC-004, SAF-009 |
| any active flight phase -> RTB | Operator RTB, energy reserve/early-RTB, weather limit, datalink loss policy, geofence/health decision | `SWC-FAILSAFE` arbitrates; route to pre-approved recovery site | SYS-AUT-003/004, SAF-004/006/007 |
| any active flight phase -> DIVERT | Selected alternate landing site valid and needed for weather/energy/pad/health | Update landing site and route; log rationale | SYS-GNC-004, SAF-016 |
| any active flight phase -> EMERGENCY_LAND | Critical health, energy, unable to continue, guidance constraints | Descend/land at lowest-risk site if available; if not, terminate per policy | SAF-016 |
| any state -> TERMINATED | Manual flight-termination/test-conductor command or unrecoverable safe-state command | Latch termination, safe actuators, show feedback; reset only on ground | SYS-GNC-006, SYS-OPS-001, SAF-012 |
| LANDING -> GROUND | Touchdown confirmed, low energy/safe state, disarm | Record touchdown telemetry; stop mission; safe actuators | SYS-GNC-003, SAF-014 |

Guard numeric thresholds (for example height loss, airspeed, attitude, uncertainty, wind/gust, landing score) are configuration parameters finalized in P3/P6 and verified in P9. If a guard value is invalid or unknown, the transition is not allowed and the safe/abort path applies.

## 2. Authority and autonomy state machine

```mermaid
stateDiagram-v2
    [*] --> INIT
    INIT --> HOTL_ACTIVE: config = HOTL and valid authority
    INIT --> HITL_READY: config = HITL and valid authority
    HITL_READY --> HOTL_ACTIVE: operator/config switch (valid)
    HOTL_ACTIVE --> HITL_READY: operator/config switch (valid)
    HITL_READY --> APPROVAL_PENDING: action requires HITL approval
    APPROVAL_PENDING --> HITL_READY: operator approves/denies + action executed/declined
    APPROVAL_PENDING --> HITL_READY: countdown expires + default action executed
    APPROVAL_PENDING --> MANUAL_TAKEOVER: operator takeover/override
    HITL_READY --> MANUAL_TAKEOVER: operator takeover or physical takeover switch
    HOTL_ACTIVE --> MANUAL_TAKEOVER: operator takeover or physical takeover switch
    MANUAL_TAKEOVER --> HITL_READY: explicit reclaim procedure + valid link/authority
    MANUAL_TAKEOVER --> HOTL_ACTIVE: explicit reclaim procedure + valid link/authority
    INIT --> INVALID_SAFE: invalid/ambiguous authority state
    HITL_READY --> INVALID_SAFE: authority state invalid
    HOTL_ACTIVE --> INVALID_SAFE: authority state invalid
    INVALID_SAFE --> MANUAL_TAKEOVER: safe state established + explicit takeover
    HITL_READY --> TERMINATED_LATCHED: flight termination
    HOTL_ACTIVE --> TERMINATED_LATCHED: flight termination
    MANUAL_TAKEOVER --> TERMINATED_LATCHED: flight termination
    TERMINATED_LATCHED --> INIT: authorised ground reset only
```

### Authority rules

| State / event | Behaviour | Related requirements |
| :--- | :--- | :--- |
| `HOTL_ACTIVE` | System executes within autonomy envelope; operator monitors and may override, take over, RTB, or terminate | SYS-AUT-002/006, SAF-010 |
| `HITL_READY` | Actions on the configured approval list enter `APPROVAL_PENDING`; non-listed actions may proceed per autonomy level | SYS-AUT-002 |
| `APPROVAL_PENDING` | Display action, reason, and countdown; execute on approval; on denial/expiry execute `aut.default_action` or decline per action policy | SYS-AUT-002, SAF-010 |
| `MANUAL_TAKEOVER` | Operator/manual-takeover path has priority; autonomous/mission commands are not accepted until reclaim | SYS-GNC-006, SAF-010/012 |
| `INVALID_SAFE` | Any invalid, missing, conflicting, or unauthenticated authority state blocks autonomous commands and enters safe/failsafe state | SYS-AUT-005, SAF-010/018 |
| `TERMINATED_LATCHED` | Actuators safed; latched until authorised ground reset/maintenance | SYS-OPS-001, SAF-012 |
| Authority transfer/reclaim | Must be explicit, acknowledged, and logged with previous/new holder and time; failure/timeout retains the prior safe authority and logs event | SYS-AUT-002, SAF-010/014 |

## 3. Failsafe trigger arbitration (baseline priority)

When multiple triggers are active, the highest priority (lowest number) action is executed and all active triggers are logged.

| Priority | Action | Example triggers | Baseline owner |
| :--- | :--- | :--- | :--- |
| 1 | `TERMINATE` | Manual/test termination; unrecoverable safe-state command | FCC/HSS + MT path |
| 2 | `EMERGENCY_LAND` | Critical health/energy/control loss; no viable continued flight | FCC failsafe manager |
| 3 | `DAA_AVOID` / separation manoeuvre | Valid traffic/obstacle conflict within configured threshold | GNC + SIT-AWARE, per VLOS/BVLOS authority |
| 4 | Geofence/altitude-corridor containment | Predicted or actual geofence/corridor breach | FCC safety gate + `SWC-AVOID` |
| 5 | `GO_AROUND` / `DIVERT` | Pad occupied/unknown, obstacle, precision-lock loss, wind/gust limit, landing score fail | `SWC-LAND` |
| 6 | `RTB` | Energy reserve/early-RTB, weather limit, sustained datalink loss policy, operator command | `SWC-FAILSAFE` |
| 7 | `HOLD` | Datalink loss in a hold-capable phase, temporary condition without higher-priority trigger | `SWC-FAILSAFE` |
| 8 | Nominal mission | No active trigger; normal guidance per `mission.phase` | Mission/GNC |

The final priority ordering and thresholds are safety-case decisions finalized in P6/P7/P10 and verified by scenario tests. Unknown trigger sources are treated as critical until resolved. Every failsafe activation logs trigger source(s), selected action, backup site, and timestamps.
