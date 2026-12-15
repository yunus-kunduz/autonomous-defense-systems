# Validation Plan

## 1. Evidence levels

| Level | What it proves | Where it runs |
| :--- | :--- | :--- |
| Unit | Pure decision logic and limits | Laptop / CI |
| Replay | Detector behavior on recorded or synthetic frames | Laptop |
| SITL | MAVLink + guidance + synthetic camera integration | ArduPilot SITL / Gazebo |
| Bench | Sensor, servo, PWM, power, and safe-state behavior | Hardware with actuators removed/isolated |
| Field | End-to-end behavior in a lawful, controlled environment | Requires separate safety review |

A lower level never substitutes for a higher level when hardware behavior is claimed.

## 2. Automated test matrix

| Area | Tests | Requirement |
| :--- | :--- | :--- |
| Body-frame geometry | Rotation and projection known values | UAV-02 |
| Guidance limits | Vertical-speed and yaw-rate clamps | UAV-03 |
| Terminal condition | Altitude and range thresholds | UAV-06 |
| Payload policy | No target, invalid altitude, off-center, valid arm | UAV-04, UAV-05, UAV-07 |
| Mission transitions | Valid path and rejected invalid transitions | UAV-08 |
| Looming | Window, ratio, reset, area bounds | CUAS-02, CUAS-03 |
| Distance tracker | Freshness, closing speed, TTC | CUAS-04, CUAS-05, CUAS-06 |
| Trigger evaluator | Each gate independently blocks; all gates allow | CUAS-01…CUAS-06 |
| Launcher state | Fire-once and safe transitions | CUAS-07 |
| Runtime events | Schema, sequence, config fingerprint, JSONL sink | C-08 |
| Runtime session | Code-revision gate, optional sink, missing-revision abort, close/idempotence | C-08, C-09 |
| Supervisor | Starts stale, heartbeat, stale timeout, sticky fault, clock rollback | C-09 |
| Hardware adapters | MAVLink command framing/telemetry parsing, ToF polling, servo pulse sequence, OpenCV seams with fake objects | C-11, C-12, C-13 |
| Property invariants | Clamp bounds, rotation distance, fail-safe gates, finite speed | C-10 |
| Adapter/scenario harness | Scripted telemetry/frames/ranges, terminal/fire-once behavior, stale and invalid-input safe exits | C-11, C-12, UAV-04…UAV-08, CUAS-01…CUAS-07 |
| Architecture | Core, runtime, adapters, and scenarios have no hardware/ML imports | N-01 |

Run locally:

```bash
make lint
make typecheck
make test
make check
```

`make test` enforces a 90% coverage floor for each package. The current suites cover the
core, replay, runtime, session, hardware-adapter seams, scenario, property, and architecture
checks; hardware entry points are validated by bench procedures instead of unit coverage.
Concrete MAVLink/camera/ToF/servo adapters are tested with fake underlying objects only.
Scenario tests use only in-memory adapters and synthetic fixtures; they are not SITL,
bench, or field evidence.

## 2.1 Fault-injection matrix

| Injected fault | Expected safe behavior |
| :--- | :--- |
| Heartbeat stops | Supervisor becomes `STALE`; entry point takes safe path |
| Clock moves backwards | Supervisor latches `FAULT` |
| Invalid/NaN clock | Supervisor latches `FAULT` |
| Missing target | Payload `SAFE`; looming history cleared |
| Stale ToF | Closing speed zeroed; trigger blocked |
| NaN/out-of-range range | Trigger blocked with a stable reason |
| Invalid config mapping | `RuntimeConfig` rejects wrong types, unknown keys, and missing code revisions before a run can claim evidence |
| Missing code revision | `RuntimeSession` aborts before the entry point opens hardware |
| Event sink failure | Logging error propagates; the event is not recorded as successfully persisted and the entry point takes its safe path |
| Optional hardware dependency missing | Concrete adapter raises a fail-closed error before a command is sent |

## 3. SITL validation (Project 01)

1. Start the headless Gazebo server.
2. Start ArduCopter SITL and confirm heartbeat and parameter load.
3. Set `IBVS_CODE_REVISION` if running outside a git checkout; optionally set
   `IBVS_EVENT_LOG` to append JSONL evidence.
4. Run the simulator controller.
5. Record: takeoff altitude, time to first lock, terminal altitude/range, mode changes,
   payload state transitions, supervisor transitions, event-log path, and any MAVLink
   errors.
6. Repeat with target offset, target loss, and `q` abort to verify search/RTL behavior.

Acceptance: no payload arm event before the altitude/centering gate; commands remain within
configured bounds; terminal event occurs once; RTL is requested on exit.

## 4. Replay validation (Project 02)

Record short clips with a target approaching, a person walking, a stationary drone, and a
camera shake. Replay each clip through the pure harness:

```bash
helmet-cuas-replay replay.csv
```

The repository currently ships **synthetic** positive/negative fixtures under
`02-helmet-cuas-net-launcher/scenarios/` and `01-autonomous-ibvs-uav/scenarios/`; these are
software regression inputs, not recorded sensor or flight data. Replace or supplement them
with licensed recordings when camera/SITL data collection is available.

The CSV format is `timestamp_s,area_px,distance_m`; empty cells represent a missing target
or range sample. Log for each step:

- contour area sequence and looming ratio;
- ToF distance and timestamp;
- closing speed and TTC;
- trigger decision and reason string.

Acceptance: approaching fast target may trigger only after all gates; people/stationary
targets/stale ToF never trigger.

## 5. Bench validation (hardware)

### Project 01

- [ ] Payload servo disconnected from flight battery; observe PWM at boot and on target loss.
- [ ] Verify `SAFE`/`ARMED` endpoints with a servo tester before linkage connection.
- [ ] Confirm altitude source and `GLOBAL_POSITION_INT` timestamp behavior.
- [ ] Verify MAVLink mode, arm, takeoff, velocity, and servo command framing with a
      flight-controller bench setup.
- [ ] Verify failsafe/RTL mode with propellers removed.
- [ ] Confirm payload remains safe on telemetry loss, supervisor stale/fault, and event-sink
      failure.

### Project 02

- [ ] Remove CO₂ cartridge and disconnect the valve linkage.
- [ ] Verify servo starts at safe duty and returns to safe after a commanded pulse.
- [ ] Measure pulse width at the servo with an oscilloscope/logic analyzer.
- [ ] Verify ToF timing budget, I²C address, and stale-reading behavior.
- [ ] Verify the real ToF adapter clears interrupts and returns safe on read failure.
- [ ] Verify physical Safe/Arm switch independently blocks actuation.
- [ ] Check center of gravity and rail rigidity with the cartridge absent, then inert dummy.

## 6. Release checklist

- [ ] CI green on Python 3.10/3.11/3.12 for both packages.
- [ ] Strict `mypy` and 90% coverage gate pass for both packages.
- [ ] Unit tests cover every safety gate.
- [ ] No known credentials in tree/history.
- [ ] README limits match code constants.
- [ ] Hardware claims labeled with evidence level.
- [ ] Changelog updated.
