# P9 HIL, Iron Bird, and Flight-Test Procedures

These cards are **NOT EXECUTED** baselines. No HIL bench, Iron Bird article, flight
hardware, regulatory approval, or flight test exists in this environment. They define
entry/exit conditions, safe conduct, pass criteria, and abort criteria for later
authorised execution. They add no weapon/effector/targeting interface and no second
cargo-release path; the single ADR-0002 civil cargo-release gate remains in P3.

## HIL procedures

### HIL-01 — HIL power-on, BIT, scheduler heartbeat, and configuration gate

- **Level:** HIL
- **Status:** NOT_EXECUTED
- **Requirements:** SYS-OPS-001, SWR-ARC-002, SYS-OPS-002, SAF-011, SAF-013
- **Purpose:** Validate flight-computer HIL startup, BIT, schedule timing, and invalid-config inhibit.
- **Evidence:** none (not executed)
- **Notes:** HIL bench, target RTOS/IMA, and flight-computer hardware are not available in this environment.

**Preconditions**

- Authorised flight computer HIL bench and harness profile
- ARINC 653 project-profile schedule loaded and verified against XML
- Simulated/bench power supply current-limited; propellers removed

**Steps**

1. Power the HIL bench and capture boot/BIT telemetry with UTC timestamps
2. Load valid configuration and verify 100 ms major frame and heartbeat lock
3. Inject invalid configuration version and confirm arming is blocked
4. Record scheduler deadline misses, watchdog state, and output gate status

**Pass criteria**

- BIT completes without critical faults and heartbeat lock is observed
- Invalid configuration blocks arming with a latched fault and no valid actuator output
- Nominal schedule has zero deadline misses over the configured endurance window

**Abort criteria**

- Smoke, over-current, unexpected actuator motion, or loss of test-safety chain
- Invalid configuration is accepted or gate opens without valid heartbeat

### HIL-02 — HIL sensor/actuator loopback and envelope-clamped output frame

- **Level:** HIL
- **Status:** NOT_EXECUTED
- **Requirements:** SYS-OPS-001, SWR-EMB-001, SAF-003, SAF-012
- **Purpose:** Verify sensor inputs, loopback channels, envelope clamp, and deterministic actuator safing.
- **Evidence:** none (not executed)
- **Notes:** Requires actuator load bench, safety interlocks, and authorised test personnel; not executed.

**Preconditions**

- HIL I/O breakout and safe actuator load simulator connected
- Bench wiring checked against the ICD; test-conductor present
- Manual-takeover and termination chain armed before actuator power is applied

**Steps**

1. Inject nominal sensor streams and verify timestamp/validity handling
2. Inject out-of-envelope commands and compare commanded versus clamped actuator outputs
3. Trigger manual takeover and termination; measure time to safe actuator state
4. Verify actuator frame contains no cargo-release or weapon/effector channel

**Pass criteria**

- Outputs follow commanded channels within tolerance and clamp at configured limits
- Termination reaches the defined safe state within the specified time bound
- No unintended actuator motion and no excluded output channel is present

**Abort criteria**

- Uncommanded actuator motion, missed safing time bound, or loss of emergency stop
- Any excluded channel appears in the actuator frame

### HIL-03 — HIL watchdog timeout, heartbeat loss, and latched gate recovery

- **Level:** HIL
- **Status:** NOT_EXECUTED
- **Requirements:** SWR-ARC-002, SAF-011, SAF-014, SAF-018
- **Purpose:** Confirm hardware-timed fault detection, gate latch, UTC logging, and ground-only reset.
- **Evidence:** none (not executed)
- **Notes:** Requires target watchdog/HAL timing and bench log capture; P8 host gcov evidence is not a substitute.

**Preconditions**

- HIL bench with injectable heartbeat and watchdog signals
- Event log capture synchronised to UTC reference
- Reset authority controlled by test conductor

**Steps**

1. Freeze heartbeat and measure gate latch latency against the watchdog budget
2. Inject scheduler overrun and verify deadline/budget faults are logged
3. Attempt reset while airborne/unauthorised and confirm rejection
4. Authorise on-ground reset and verify gate reopens only after a healthy step

**Pass criteria**

- Gate latches within the configured watchdog timeout and output becomes invalid
- Fault and reset attempts are logged with UTC and configuration hash
- Reset succeeds only under authorised on-ground conditions

**Abort criteria**

- Gate remains valid after timeout, reset succeeds when prohibited, or log loses critical events

### HIL-04 — HIL authenticated command, replay rejection, and manual termination chain

- **Level:** HIL
- **Status:** NOT_EXECUTED
- **Requirements:** SWR-SEC-001, SWR-MAN-001, SAF-012, SAF-018
- **Purpose:** Validate command authentication, freshness, role checks, and manual termination on the bench.
- **Evidence:** none (not executed)
- **Notes:** Requires HIL security service, operator interface, and safe actuator load; not executed.

**Preconditions**

- HIL security service keys provisioned in test configuration only
- Operator/test-conductor roles and nonce source configured
- Termination chain tested in dry run with actuator power inhibited

**Steps**

1. Send valid signed command and verify acceptance and telemetry echo
2. Replay a used nonce, alter payload, stale timestamp, and wrong role; verify rejection
3. Execute manual termination through the approved operator interface
4. Confirm actuator safing, confirmation feedback, and latched reset requirement

**Pass criteria**

- Only fresh, correctly signed, authorised-role commands are accepted
- Termination produces deterministic safing and confirmation within the defined bound
- Every rejection and termination event is logged as a security/safety event

**Abort criteria**

- Replay/tamper/role bypass succeeds or termination fails to safe the actuators

## IRON_BIRD procedures

### IB-01 — Iron Bird power budget, harness continuity, and EMC baseline

- **Level:** IRON_BIRD
- **Status:** NOT_EXECUTED
- **Requirements:** SYS-OPS-005, SAF-015
- **Purpose:** Establish power, grounding, harness, and EMC baseline on the Iron Bird article.
- **Evidence:** none (not executed)
- **Notes:** Iron Bird article, EMC chamber/facility, and approved test plan execution are not available here.

**Preconditions**

- Iron Bird airframe/harness article inspected and bonded per drawing
- Current-limited bench supply, oscilloscope, EMC pre-compliance setup available
- Propulsion energy isolated or restrained and test area secured

**Steps**

1. Measure quiescent, avionics, actuator-peak, and charging currents against the power budget
2. Verify harness continuity, pin mapping, shielding, and bonding resistance
3. Inject conducted/radiated susceptibility probes and monitor avionics resets or bus errors
4. Record voltage droop, transients, thermal rise, and any anomalous behaviour

**Pass criteria**

- Measured currents and transients remain within the documented power budget
- Harness continuity/bonding meet the ICD limit and no uncommanded reset occurs
- EMC pre-compliance scan remains within the project limit with all anomalies logged

**Abort criteria**

- Over-current, smoke, thermal runaway, loss of bonding, or uncommanded actuator motion

### IB-02 — Iron Bird actuator load, saturation, and deterministic safing

- **Level:** IRON_BIRD
- **Status:** NOT_EXECUTED
- **Requirements:** SYS-OPS-005, SYS-GNC-001, SAF-003, SAF-012, SAF-015
- **Purpose:** Verify actuator authority, rate/position limits, saturation handling, and safing under load.
- **Evidence:** none (not executed)
- **Notes:** Requires structural/actuator rig and approved iron-bird procedures; not executed.

**Preconditions**

- Iron Bird actuator load rig with emergency stop and mechanical limits verified
- Flight-control envelope configuration locked and hash recorded
- Test conductor and safety observer present

**Steps**

1. Sweep control surfaces/VTOL actuators through limit and rate profiles under load
2. Inject saturated commands and confirm envelope clamp and anti-windup behaviour
3. Trigger manual takeover and termination and measure actuator safing
4. Verify no excluded cargo-release or effector channel is routed through the Iron Bird harness

**Pass criteria**

- Actuator response meets rate/position limits and saturates without instability
- Safing reaches the defined state deterministically within the time bound
- Harness contains only flight-control/propulsion/VTOL channels

**Abort criteria**

- Mechanical limit exceeded, uncommanded motion, oscillation, or safing failure

### IB-03 — Iron Bird failsafe chain, lost-link, and flight-termination integration

- **Level:** IRON_BIRD
- **Status:** NOT_EXECUTED
- **Requirements:** SYS-OPS-001, SYS-OPS-005, SAF-006, SAF-011, SAF-012, SAF-015
- **Purpose:** Integrate lost-link, watchdog, energy/geofence, and termination responses on the Iron Bird.
- **Evidence:** none (not executed)
- **Notes:** Requires Iron Bird integration bench, datalink simulator, and approved safety case; not executed.

**Preconditions**

- HIL/flight computer connected to Iron Bird power and actuator harness
- RF/datalink attenuator or link simulator configured for safe conducted test
- Test-safety chain and independent termination path verified

**Steps**

1. Establish nominal link and mission heartbeat; record health and energy telemetry
2. Attenuate/break link and verify deterministic hold/RTB/landing based on phase and energy
3. Inject geofence/energy faults and verify priority arbitration and logging
4. Execute termination chain and verify independent actuator safing and latched reset

**Pass criteria**

- Lost-link backup plan is selected within the bound and logged with UTC timestamps
- Fault priorities match the safety policy and containment/envelope limits hold
- Termination safes actuators independently of mission software

**Abort criteria**

- Link loss leaves state undefined, priority mismatch, or termination fails to safe

### IB-04 — Iron Bird civil cargo-release gate boundary and physical safe/arm interlock

- **Level:** IRON_BIRD
- **Status:** NOT_EXECUTED
- **Requirements:** SYS-PLT-006, SYS-PLT-008, SYS-PLT-009, SAF-019, SAF-021, SAF-022
- **Purpose:** Verify the single existing ADR-0002 gate and physical interlock; no P9 release path is added.
- **Evidence:** none (not executed)
- **Notes:** No release hardware or Iron Bird article is present; P9 deliberately adds no cargo-release interface.

**Preconditions**

- Release actuator isolated and mechanically restrained in test-isolation mode
- Only the P3 ADR-0002 gate design is under test; no P9 release implementation exists
- Test conductor, safety observer, and physical disconnect available

**Steps**

1. Verify safe/arm interlock prevents release output in safe and ground-test states
2. Inject invalid drop-zone, approval, envelope, occupancy, lock, or health conditions individually
3. Confirm each invalid/unknown condition inhibits output and latches a fault
4. Verify an authorised test sequence through the existing gate only, then confirm latch/reset

**Pass criteria**

- All invalid/unknown conditions fail closed at the physical and software gate
- Release output is impossible without deliberate arm and authenticated approval
- Second release remains latched until explicit reset/new approval

**Abort criteria**

- Any unintended release output, interlock bypass, or second release path is discovered

### IB-05 — Iron Bird EMC immunity and lost-link degradation

- **Level:** IRON_BIRD
- **Status:** NOT_EXECUTED
- **Requirements:** SYS-OPS-005, SAF-006, SAF-015
- **Purpose:** Characterise EMC susceptibility and ensure degradation stays within the lost-link safety policy.
- **Evidence:** none (not executed)
- **Notes:** Requires EMC facility and Iron Bird article; not executed.

**Preconditions**

- Iron Bird powered under restrained/no-propeller configuration
- EMC susceptibility probes calibrated and test limits approved
- Datalink monitor and event log capturing UTC telemetry

**Steps**

1. Establish nominal link and baseline telemetry error rate
2. Apply stepped EMC immunity probes while monitoring flight computer and datalink health
3. Verify alerts, degraded modes, and lost-link policy remain deterministic under disturbance
4. Record any reset, silent log loss, or unexpected actuator output

**Pass criteria**

- No critical reset, silent log loss, or uncommanded actuator output occurs
- Datalink degradation follows the declared health/lost-link thresholds and policy
- All test limits and anomalies are recorded

**Abort criteria**

- Critical reset, uncommanded actuator output, or corruption not captured by health/logging

## FLIGHT procedures

### FT-01 — Flight-test card: manual takeover and flight-termination chain

- **Level:** FLIGHT
- **Status:** NOT_EXECUTED
- **Requirements:** SYS-OPS-001, SYS-OPS-003, SYS-GNC-006, SWR-MAN-001, SAF-012
- **Purpose:** Verify the approved manual-takeover and termination chain before any mission flight test.
- **Evidence:** none (not executed)
- **Notes:** Real flight testing requires approvals, safety case, and industry partner; not executed.

**Preconditions**

- Authorised airspace/regulatory approval, flight permit, and safety case in force
- Aircraft, range, weather, and crew go/no-go checklist signed
- Independent termination system and safe test area verified; no payload release armed

**Steps**

1. Conduct pre-flight brief, frequency/range check, and ground termination dry run
2. Perform hover and transition checks under remote-pilot supervision
3. Command manual takeover and verify pilot authority and telemetry feedback
4. Execute flight termination in a controlled safe area and verify actuator safing

**Pass criteria**

- Takeover and termination chain works within the defined latency and crew procedure
- Actuator safing is deterministic and telemetry is logged with UTC timestamps
- No payload release is armed or commanded during this card

**Abort criteria**

- Loss of command authority, unexpected aircraft state, airspace/weather violation, or injury risk

### FT-02 — Flight-test card: nominal route, geofence, DAA, and go-around

- **Level:** FLIGHT
- **Status:** NOT_EXECUTED
- **Requirements:** SYS-OPS-003, SYS-GNC-002, SYS-GNC-003, SYS-GNC-004, SAF-004, SAF-005, SAF-009
- **Purpose:** Verify route, transition, geofence, DAA advisory/avoid, landing, and go-around behaviour.
- **Evidence:** none (not executed)
- **Notes:** Requires approvals, safety case, and flight hardware; not executed.

**Preconditions**

- All HIL and Iron Bird entry criteria closed with approved evidence
- Airspace, traffic deconfliction, weather, and flight-crew go/no-go complete
- No cargo release configured or armed for this card

**Steps**

1. Fly nominal hover-transition-route landing profile with telemetry recording
2. Simulate geofence boundary warning/containment via pre-briefed test waypoint or corridor
3. Insert a cooperative traffic target or scripted DAA advisory within approved test rules
4. Execute a go-around from the committed approach and recover to the approved site

**Pass criteria**

- Route, transition, landing, and telemetry remain within approved tolerances
- Geofence containment and go-around decisions follow the safety policy
- DAA outputs are advisory/manoeuvre recommendations only and no excluded interface appears

**Abort criteria**

- Envelope/geofence violation, loss of separation, unsafe landing state, or loss of link

### FT-03 — Flight-test card: civil cargo-release gate end-to-end (existing ADR-0002 gate only)

- **Level:** FLIGHT
- **Status:** NOT_EXECUTED
- **Requirements:** SYS-OPS-003, SYS-PLT-004, SYS-PLT-006, SYS-PLT-008, SYS-PLT-009, SAF-019, SAF-020, SAF-021, SAF-022
- **Purpose:** Verify friendly drop-zone recognition and non-weapon civil relief cargo release via the P3 gate.
- **Evidence:** none (not executed)
- **Notes:** No release hardware or flight approval exists here; card documents the required boundary and is not executed.

**Preconditions**

- All HIL and Iron Bird release-gate cards passed and independently reviewed
- Authorised overflight/drop-zone permission, NOTAM, and range safety approval in force
- Physical safe/arm interlock, test isolation, and two-step HITL approval configured
- P9 contains no release implementation; the single ADR-0002 P3 gate is the only path

**Steps**

1. Conduct ground/dry-run checks of lock, mass/CG, drop-zone classification, and approvals
2. Fly to the pre-briefed friendly drop zone and verify positive friendly-zone recognition
3. Inject negative cases (unknown/mismatched/low-confidence zone, invalid approval/occupancy/health)
4. Execute the approved civil relief release sequence once and verify latch, telemetry, and mass/CG update

**Pass criteria**

- Release is inhibited for every invalid/unknown condition and fails closed
- Single authorised release occurs only over a verified friendly drop zone with valid envelope
- Telemetry records release, mass/CG update, latch state, and prohibition of a second release

**Abort criteria**

- Any unintended release, interlock bypass, invalid-zone release, or second release path

### FT-04 — Flight-test card: lost-link and energy-reserve recovery

- **Level:** FLIGHT
- **Status:** NOT_EXECUTED
- **Requirements:** SYS-OPS-003, SYS-AUT-003, SAF-006, SAF-007
- **Purpose:** Verify lost-link backup plan and low-energy RTB/landing recovery under approved test rules.
- **Evidence:** none (not executed)
- **Notes:** Requires regulatory/airspace approval, safety case, and flight hardware; not executed.

**Preconditions**

- All HIL and Iron Bird entry criteria closed; independent termination available
- Link attenuation/loss test procedure approved and aircraft over approved recovery area
- Battery reserve and weather margins verified before take-off

**Steps**

1. Fly nominal profile and record baseline energy and link health
2. Command loss/attenuation of datalink within approved area and observe selected backup plan
3. Simulate low-energy trigger at a safe point and verify RTB/divert/emergency landing selection
4. Recover, disarm, and verify latch/log state and post-test inspection

**Pass criteria**

- Lost-link plan and low-energy action match the policy and complete safely
- Reserve floor is not breached and all events are logged
- No payload release is armed or commanded during this card

**Abort criteria**

- Loss of safe recovery, reserve breach, airspace incursion, or loss of termination assurance
