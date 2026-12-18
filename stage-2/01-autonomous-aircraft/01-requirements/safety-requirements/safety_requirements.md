# Safety Requirements

- **Baseline:** P1 (2026-12-16)
- **Scope:** Safety controls for the unarmed civil/industrial hybrid VTOL aircraft baseline.
- **Note:** These requirements define engineering safety controls and verification expectations. They are not a certification claim or a substitute for a formal safety case and regulatory approval.

| ID | Safety requirement | Parent SYS | Verification |
| :--- | :--- | :--- | :--- |
| SAF-001 | The product baseline shall contain no weapon, effector, SMS target-data, LAR/fire-envelope, targeting, or firing/activation interface; architecture and ICD reviews shall confirm the boundary at each phase gate. | SYS-PLT-004 | I |
| SAF-002 | Invalid, stale, missing, or out-of-range sensor data shall not be used as valid; the affected function shall be isolated or degraded and the operator shall be notified. | SYS-NAV-001, SYS-NAV-002, SYS-NAV-003, SYS-PLT-005 | S, T |
| SAF-003 | Flight-envelope protection shall limit or reject unsafe commands independently of mission objectives, and protection activation shall be visible to autonomy and the operator. | SYS-FMS-003, SYS-FMS-005, SYS-GNC-001 | S, T |
| SAF-004 | Predicted geofence or altitude-corridor breach shall produce a warning and containment/RTB action; containment shall take priority over mission completion. | SYS-FMS-007, SYS-AUT-004 | S, T |
| SAF-005 | Detect-and-avoid alerts shall produce a separation/manoeuvre recommendation or command according to configured VLOS/BVLOS authority, with operator intervention countdown shown. | SYS-AUT-006, SYS-FMS-006, SYS-NAV-004, SYS-NAV-005 | S, T |
| SAF-006 | Datalink loss shall invoke a deterministic backup plan (hold, RTB, or pre-approved landing) within a bounded time, based on phase, energy, health, and geofence; loss of link shall not leave the aircraft in an undefined state. | SYS-AUT-003, SYS-AUT-007 | S, T |
| SAF-007 | The energy manager shall enforce a reserve floor and trigger early RTB before the floor is reached using worst-case wind/density assumptions for the return leg. | SYS-FMS-004, SYS-AUT-004 | A, S |
| SAF-008 | Hover-to-wing and wing-to-hover transitions shall only be commanded inside the validated transition corridor; failure of transition criteria shall trigger abort to hover or safe wing-borne recovery. | SYS-GNC-002, SYS-PLT-001, SYS-PLT-002 | S, T |
| SAF-009 | Landing shall be aborted/go-around or diverted when pad alignment, occupancy/obstacle scan, precision lock, wind/gust limits, or landing confidence criteria are not satisfied. | SYS-GNC-003, SYS-GNC-004, SYS-GNC-005 | S, T |
| SAF-010 | Authority transfer/reclaim shall be explicit and unambiguous; operator override and manual takeover shall take precedence when the link/interface is valid, and expiry of an approval countdown shall execute the pre-declared default action. | SYS-AUT-001, SYS-AUT-002, SYS-AUT-006, SYS-GNC-006, SYS-HMI-002 | S, T |
| SAF-011 | An independent watchdog/supervisor shall detect missed execution deadlines, frozen components, or invalid health state and place affected outputs in a defined safe state. | SYS-OPS-001, SYS-GNC-001 | T, A |
| SAF-012 | Manual takeover and flight termination shall be integrated into the test-safety chain for HIL/Iron Bird/field tests, with deterministic actuator safing and feedback; field-test cards shall verify the chain before flight. | SYS-OPS-001, SYS-GNC-006 | T, I |
| SAF-013 | Configuration, calibration, and mass/CG parameters shall be validated before arming; an invalid or incompatible configuration shall prevent take-off. | SYS-PLT-003, SYS-OPS-002 | T, I |
| SAF-014 | Telemetry/event evidence shall be time-synchronised with UTC and protected against silent loss or overwrite during a test; configuration hash and run metadata shall be recorded. | SYS-HMI-003, SYS-OPS-002 | T, I |
| SAF-015 | Power, harness, actuator, EMC, and failsafe behaviour shall be specified and verified in an Iron Bird test programme before any field test; results shall be recorded as bench evidence only. | SYS-OPS-005 | T, I |
| SAF-016 | Unrecoverable faults shall select the lowest-risk available action (go-around, divert, controlled landing, or termination) within geofence/airspace constraints and log the decision and rationale. | SYS-AUT-004, SYS-AUT-005, SYS-GNC-004, SYS-NAV-002, SYS-PLT-005 | S, T |
| SAF-017 | Operator-facing alerts shall be prioritised and distinguishable by severity; safety-critical alerts shall not be suppressed by normal mission messages. | SYS-HMI-001, SYS-AUT-005 | S, D |
| SAF-018 | Command, configuration, and update interfaces shall reject unauthenticated or stale inputs, and security events shall be visible to the supervisor/logging subsystem. | SYS-OPS-004 | A, T |
| SAF-019 | Civil cargo release shall occur only over a verified friendly drop zone, with authenticated HITL two-step approval, a valid release envelope, known/clear drop-zone occupancy, valid cargo lock/mass/CG, and no critical health fault; otherwise release shall be inhibited. | SYS-PLT-004, SYS-PLT-007, SYS-PLT-008 | S, T |
| SAF-020 | Missing, stale, ambiguous, mismatched, or low-confidence friendly-zone evidence, invalid authority/datalink, or unknown cargo/occupancy state shall be fail-closed and shall not be interpreted as permission to release. | SYS-AUT-005, SYS-PLT-004, SYS-PLT-007, SYS-PLT-008 | S, T |
| SAF-021 | The cargo-release actuator shall have a physical safe/arm interlock and a dedicated test isolation mode; no release shall be possible on the ground or in test configuration without deliberate arm and authenticated approval. | SYS-OPS-001, SYS-PLT-006, SYS-PLT-008 | I, T |
| SAF-022 | After release, mass/CG/energy and flight-envelope limits shall be updated before further manoeuvring, and a second release shall be latched out until reset and new approval; release telemetry and configuration state shall be logged. | SYS-PLT-009 | S, T |
