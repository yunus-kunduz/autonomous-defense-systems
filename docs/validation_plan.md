# Validation Plan

## 1. Evidence levels

| Level | What it proves | Where it runs |
| :--- | :--- | :--- |
| Unit | Pure decision logic and limits | Laptop / CI |
| Replay | Detector behavior on recorded or synthetic frames | Laptop |
| Sim | Closed-loop kinematic patrol and safety-gate integration | Laptop / pure Python |
| SITL | MAVLink + guidance + synthetic camera integration | ArduPilot SITL / Gazebo |
| Bench | Sensor, servo, PWM, power, motor, watchdog, and safe-state behavior | Hardware with actuators removed/isolated and wheels raised |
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
| Event metrics | Empty/mixed-run logs, schema and metadata checks, non-finite measurements, backwards timestamps, CLI output | C-08 |
| SITL launch helpers | Shell syntax, fixed port/sysid/speedup, parameter file, seed validation, manifest contents | C-08, N-05 |
| Differential drive | Wheel mixing, speed clamp, RPM conversion, pose integration | UGV-01 |
| Patrol guidance | Heading alignment, slowdown, in-place turn, command bounds | UGV-02 |
| Patrol route | Tolerance, dwell, monotonic progress, explicit reset | UGV-03 |
| Obstacle guard | Initial block, stop/clear hysteresis, missing/stale/future/invalid range | UGV-04 |
| UGV safety gate | Telemetry freshness, battery, tilt, geofence, obstacle, deterministic order | UGV-05 |
| UGV mission | Valid transitions, safe/fault latch, guarded reset | UGV-06 |
| UGV scenario | Route completion, return home, supervisor stale, safety exits, max steps | UGV-07, UGV-08 |
| Serial rover adapter | Lazy pyserial import, JSON frames, malformed/timeout fail-safe, `M`/`S` framing | UGV-09 |
| UGV simulation | Summary and JSONL event output, fault-injection flags, `sim` evidence label | UGV-10 |
| JSONL durability | One complete JSON object per line across multiple session events | C-14 |
| Architecture | Core, runtime, adapters, and scenarios have no hardware/ML imports | N-01 |

Run locally:

```bash
make lint
make typecheck
make test
make check
make mutation   # manual, optional; requires the mutation extras
```

`make test` enforces a 90% coverage floor for each package. The current suites cover the
core, replay, runtime, session, hardware-adapter seams, scenario, property, architecture,
metrics, SITL dry-run checks, UGV kinematic simulation, and serial rover framing; hardware
entry points are validated by bench procedures instead of unit coverage. Concrete
MAVLink/camera/ToF/servo/serial adapters are tested with fake underlying objects only.
Scenario tests and UGV simulation use only in-memory adapters, synthetic inputs, and a
kinematic plant; they are not SITL, bench, driving, or field evidence.

## 2.1 Mutation testing

Mutation testing is a manual, non-gating review aid for safety-critical decision code. The
targets are configured in each `pyproject.toml`; install the optional extras and run the
root target:

```bash
python3 -m pip install -e "01-autonomous-ibvs-uav[dev,mutation]" \
                      -e "02-helmet-cuas-net-launcher[dev,mutation]" \
                      -e "03-autonomous-ground-patrol-ugv[dev,mutation]"
make mutation
```

The configured targets cover geometry/guidance, payload/trigger gates, UGV drive/route/
obstacle/safety/mission gates, and runtime session/supervisor code. The architecture test is
excluded from the mutant run because mutmut injects its own import trampoline; architecture
is still checked by the normal suite.

Local baseline at the v0.7.0 revision (mutmut 3.10.0, Python 3.12):

| Project | Killed | Total | Killed share |
| :--- | ---: | ---: | ---: |
| 01 | 207 | 273 | 75.8% |
| 02 | 341 | 443 | 77.0% |
| 03 | 645 | 854 | 75.5% |

Project 03 was added in v0.8.0 with mutation targets covering its kinematics, guidance,
route, geofence, obstacle guard, safety gate, mission state machine, session, and
supervisor. Its baseline was recorded locally with the same mutmut/Python versions.
Mutation testing is a baseline/review aid, not a release gate. Surviving mutants are not yet
fully triaged as missing tests versus equivalent mutants, and a mutation score is not
evidence of hardware, flight, launcher, driving, or field safety.

## 2.2 Fault-injection matrix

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
| Missing/stale/future range sample | Obstacle guard blocks; UGV stops and enters `SAFE` |
| Low battery or excessive tilt | UGV safety gate stops and enters `SAFE` |
| Geofence breach | UGV safety gate stops and enters `SAFE` |
| Malformed or timed-out serial frame | Rover adapter returns no telemetry/range; UGV stops; `finally` sends `S` |
| Serial read/write failure | `HardwareIOError` propagates; entry point `finally` attempts `S` and closes the port |

## 3. UGV kinematic simulation (Project 03)

This is pure software simulation, not SITL, bench, or field evidence.

1. From `03-autonomous-ground-patrol-ugv/`, install the dev extra and run:
   ```bash
   python3 src/sim_patrol.py --steps 800 --output logs/sim/summary.json
   ```
2. Set `PATROL_EVENT_LOG=logs/sim/events.jsonl` to record the event stream; set
   `PATROL_CODE_REVISION` when running outside a git checkout.
3. Repeat with `--battery-v 10.0`, `--tilt-rad 0.9`, `--range-m 0.3`, and `--no-range`.
   Each fault-injection run exits non-zero and reports `final_state: "SAFE"`,
   `returned_home: false`, and `command_count: 0` with the corresponding reason.
4. Record the summary, event-log path, step count, and reason strings.

Acceptance: default run reaches `IDLE` with `route_complete: true` and `returned_home: true`;
fault runs stop before any wheel command; event JSONL contains one object per line and the
`evidence_level` is `sim`. Do not label these outputs as bench or field validation.

## 4. SITL validation (Project 01)

The checked-in helpers pin the connection endpoint, parameter file, sysid, and speedup so a
run can be reproduced. They do not themselves prove a run happened.

1. From `01-autonomous-ibvs-uav/`, check the launch commands without starting processes:
   ```bash
   ./scripts/start_headless_sim.sh --dry-run
   ./scripts/start_ardupilot_sitl.sh --dry-run
   ./scripts/run_ibvs_sitl.sh --dry-run
   ```
2. Start the headless Gazebo server with `./scripts/start_headless_sim.sh`.
3. Start ArduCopter SITL with `./scripts/start_ardupilot_sitl.sh` and confirm heartbeat and
   parameter load.
4. Set `IBVS_CODE_REVISION` if running outside a git checkout; optionally override
   `IBVS_SITL_SEED`, `IBVS_RUN_ID`, or `IBVS_LOG_DIR`.
5. Run `./scripts/run_ibvs_sitl.sh`. The helper writes `manifest.json`, `events.jsonl`, and
   `summary.json` under `logs/sitl/<run-id>/` by default. The manifest records the seed,
   code revision, fixed connection, and evidence level; the summary is produced by
   `python3 -m ibvs_uav.metrics <events.jsonl>`.
6. Record: takeoff altitude, time to first lock, terminal altitude/range, mode changes,
   payload state transitions, supervisor transitions, event-log path, summary path, and any
   MAVLink errors.
7. Repeat with target offset, target loss, and `q` abort to verify search/RTL behavior.

Acceptance: no payload arm event before the altitude/centering gate; commands remain within
configured bounds; terminal event occurs once; RTL is requested on exit; the manifest and
summary refer to the same run ID and code revision.

> **Status:** the scripts are syntax-checked and dry-run tested. No live Gazebo/ArduPilot
> run has been recorded for this revision, so no SITL result is claimed here.

## 5. Replay validation (Project 02)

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

## 6. Bench validation (hardware)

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

### Project 03

- [ ] Raise the drive wheels and use a fused supply with an independent emergency stop.
- [ ] Verify microcontroller firmware clamps wheel commands and has a serial watchdog that
      stops motors on host loss (not included in this repository).
- [ ] Verify motor direction, left/right sign convention, and `S` stop command.
- [ ] Verify wheel speed scaling against the millimetre/second protocol.
- [ ] Verify pose yaw convention and battery/tilt scaling against the safety thresholds.
- [ ] Verify range sensor units, stop/clear thresholds, and missing/stale/future sample
      handling.
- [ ] Verify geofence boundary, route tolerance/dwell, return-home behavior, and safe exit
      on step limit.
- [ ] Run at low speed with a spotter and record summary plus JSONL events; do not disable a
      safety gate to make a run pass.

## 7. Release checklist

- [ ] CI green on Python 3.10/3.11/3.12 for all three packages.
- [ ] Strict `mypy` and 90% coverage gate pass for all three packages.
- [ ] Unit tests cover every safety gate across all three projects.
- [ ] No known credentials in tree/history.
- [ ] README limits match code constants.
- [ ] Hardware claims labeled with evidence level.
- [ ] Changelog updated.
