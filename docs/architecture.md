# Architecture

## 1. Repository shape

The repository stays a three-project monorepo because the projects share safety
philosophy, documentation conventions, and CI, but have different hardware and deployment
targets.

```text
autonomous-defense-systems/
├── 01-autonomous-ibvs-uav/
│   ├── src/
│   │   ├── ibvs_uav/              # installable package
│   │   │   ├── core/              # pure geometry, guidance, state, payload policy
│   │   │   ├── runtime/           # clock, config, events, supervisor, session
│   │   │   ├── adapters.py        # protocol seams and deterministic fakes
│   │   │   ├── hardware_io.py     # MAVLink/OpenCV adapters
│   │   │   └── scenario.py        # deterministic mission harness
│   │   ├── sim_ibvs_strike.py     # SITL entry point
│   │   └── hardware_ibvs_strike.py
│   ├── scenarios/                 # synthetic replay fixtures
│   └── tests/
├── 02-helmet-cuas-net-launcher/
│   ├── src/
│   │   ├── helmet_cuas/           # installable package
│   │   │   ├── core/              # looming, distance, trigger, state
│   │   │   ├── runtime/           # clock, config, events, supervisor, session
│   │   │   ├── adapters.py        # protocol seams and deterministic fakes
│   │   │   ├── hardware_io.py     # OpenCV/VL53L1X/GPIO adapters
│   │   │   └── scenario.py        # deterministic intercept harness
│   │   ├── helmet_cuas_detector.py
│   │   └── ...
│   ├── scenarios/                 # synthetic replay fixtures
│   └── tests/
├── 03-autonomous-ground-patrol-ugv/
│   ├── docs/                      # bench bring-up and safety checklist
│   ├── src/
│   │   ├── patrol_ugv/            # installable package
│   │   │   ├── core/              # kinematics, guidance, route, geofence, obstacle, safety, mission
│   │   │   ├── runtime/           # clock, config, events, supervisor, session
│   │   │   ├── adapters.py        # RoverPlant protocol, scripted/kinematic plants
│   │   │   ├── hardware_io.py     # optional pyserial rover adapter
│   │   │   └── scenario.py        # closed-loop patrol loop and event logging
│   │   ├── sim_patrol.py          # dependency-free kinematic simulation
│   │   └── hardware_patrol.py     # serial entry point (fake-tested only)
│   └── tests/
└── docs/                          # shared requirements, validation, risks, ADRs
```

### Dependency rule

```text
entry points / adapters  --->  core (pure Python)
        |
        +----------------->  runtime (stdlib-only)
                             clock, config, events, supervisor

   OpenCV, MAVLink, GPIO, serial/motor drivers   neither layer imports hardware
```

Core modules must not import OpenCV, NumPy, pymavlink, Ultralytics, Adafruit, RPi.GPIO,
pyserial, or motor-driver libraries. Runtime modules must import only the standard library
and relative modules.
This keeps safety logic testable on any machine and prevents a hardware import failure
from changing the decision logic under test.

The runtime layer is stdlib-only and hardware-free. It provides:

- a monotonic clock and a deterministic fake clock;
- validated run/scenario metadata and a stable config fingerprint;
- versioned JSONL events (`schema_version`, `run_id`, `scenario_id`, `config_hash`,
  `code_revision`, `evidence_level`);
- a heartbeat supervisor that starts `STALE`, becomes `OK` only after a heartbeat, and
  latches `FAULT` until an explicit reset;
- a `RuntimeSession` bootstrap that resolves the code revision, constructs the supervisor
  and event log, and optionally opens a JSONL sink before hardware initialization.

The adapter modules define the intended I/O boundary:

```text
TelemetrySource / PayloadActuator                 (Project 01)
FrameSource / RangeSource / LauncherActuator      (Project 02)
RoverPlant                                        (Project 03)
```

Deterministic fakes implement these protocols for scenario tests. `hardware_io.py`
implements concrete MAVLink/OpenCV, OpenCV/VL53L1X, GPIO-servo, and pyserial rover adapters
with small fake-friendly seams. The live SITL, hardware, detector, and UGV entry points
create a `RuntimeSession`, check the supervisor around actuator commands, emit events, and
retain their `try/finally` safe paths. A missing code revision aborts before hardware
opens; set `IBVS_CODE_REVISION`/`HELMET_CODE_REVISION`/`PATROL_CODE_REVISION` outside a
git checkout and `IBVS_EVENT_LOG`/`HELMET_EVENT_LOG`/`PATROL_EVENT_LOG` for a durable JSONL
sink. The sink writes one JSON object per line. This wiring is software integration only;
it has not been revalidated on SITL, bench, or field hardware.

## 2. Project 01 data flow

```mermaid
flowchart LR
    Telemetry[MAVLink telemetry] --> Geometry[Body-frame geometry]
    Camera[Camera / YOLOv8] --> Geometry
    Geometry --> Guidance[IBVS guidance]
    Guidance --> Clamp[Velocity / yaw limits]
    Clamp --> MAVLink[MAVLink velocity command]
    Geometry --> Payload[Payload Safe/Arm policy]
    Telemetry --> Payload
    Payload --> Servo[AUX servo PWM]
    Mission[Mission state machine] -.-> Guidance
    Mission -.-> Payload
```

Key invariants:

- Payload starts `SAFE` and returns `SAFE` on target loss, invalid altitude, or shutdown.
- The mission state machine is the only place allowed to declare terminal state.
- Guidance outputs are bounded before transmission.
- The synthetic camera is only a visualization of the same geometry used for control; it
  is not a second source of truth.

## 3. Project 02 data flow

```mermaid
flowchart LR
    Frame[Camera frame] --> Contour[Center-ROI contour gate]
    Contour --> Looming[Looming tracker]
    ToF[VL53L1X] --> Distance[Distance / closing-speed tracker]
    Looming --> Trigger[Trigger evaluator]
    Distance --> Trigger
    Trigger --> State[Launcher state machine]
    State --> Servo[Servo fire pulse]
```

Key invariants:

- A trigger requires all gates: target shape/ROI, sustained looming, fresh range,
  in-range distance, minimum closing speed, and bounded TTC.
- Missing target clears the looming history.
- A stale ToF reading forces closing speed to zero and blocks firing.
- The launcher fires at most once until reset; software state is not a substitute for the
  physical Safe/Arm switch.

## 4. Project 03 data flow

```mermaid
flowchart LR
    Serial[Serial telemetry / simulated plant] --> Gate[Safety gate]
    Range[Range sample] --> Obstacle[Fail-safe obstacle guard]
    Obstacle --> Gate
    Supervisor[Heartbeat supervisor] --> Gate
    Gate --> Mission[Mission state machine]
    Mission --> Guidance[Waypoint / return guidance]
    Guidance --> Mix[Differential-drive mix and clamp]
    Mix --> Motors[Serial motor command / kinematic plant]
    Motors --> Serial
```

Key invariants:

- The obstacle guard starts blocked and fails safe on missing, stale, or future-dated
  range; motion requires a fresh sample at or beyond the clear threshold.
- The safety gate runs before every wheel command in a fixed order: telemetry freshness,
  battery, tilt, geofence, obstacle state.
- A stale/faulted supervisor or any safety failure calls `plant.stop()` and enters `SAFE`;
  the hardware entry point also sends `S` in its `finally` path.
- Waypoint progress is monotonic with per-waypoint tolerance/dwell; route completion
  transitions to `RETURN`, and reaching home stops in `IDLE`.
- The simulation uses a deterministic `FakeClock`; hardware uses `time.sleep` and the
  system monotonic clock so supervisor freshness reflects wall time.
- Firmware-side clamping, watchdog, and emergency stop are required for a physical vehicle
  but are not included or validated here.

## 5. Failure handling

| Failure | 01 response | 02 response | 03 response |
| :--- | :--- | :--- | :--- |
| Camera loss | Stop guidance; do not arm; RTL/failsafe path | Stop detection; clear history; no trigger | N/A |
| Telemetry loss/stale altitude | Payload `SAFE`; no arm | N/A | Safety gate stops; `SAFE` |
| Target loss | Search state; payload `SAFE` | Clear looming history | N/A |
| ToF/range loss/stale | N/A | Freshness gate blocks trigger | Obstacle guard blocks; `SAFE` |
| Low battery / excessive tilt | N/A | N/A | Safety gate stops; `SAFE` |
| Geofence breach | N/A | N/A | Safety gate stops; `SAFE` |
| Supervisor stale/fault | Stop guidance; payload `SAFE`; RTL path | Clear history; no trigger | Stop motors; `SAFE` |
| Invalid state transition | Raise explicit error; entry point returns to safe path | Same | Raise; entry point safe path |
| Process exception | `finally` forces payload/servo safe | `finally` forces servo safe and cleanup | `finally` sends `S`, closes serial, closes event sink |
| Event sink failure | Logging error propagates; `finally` safe path runs | Same | Same |

## 6. Configuration, events, and secrets

- Safety limits live in module-level constants or frozen dataclasses with documented units.
- Runtime credentials are environment/local-config values, never committed defaults.
- Real secrets are excluded by `.gitignore`; committed examples use `CHANGEME` placeholders.
- A secret that was ever pushed is considered compromised and must be rotated.
- Runtime events are JSONL records with a schema version, sequence, monotonic timestamp,
  run ID, scenario ID, code revision, config fingerprint, component, event name, level,
  and data.
- Event data must never contain credentials, personal data, or raw video. Record derived
  metrics and reason strings instead.

The event schema is the evidence trail for replay, SITL, and bench runs. A run is
reproducible only when its `config_hash`, scenario ID, and code revision are recorded.

## 7. Extensibility

The pure core supports replay and SITL without hardware. The adapter protocols are the
intended boundary for MAVLink, camera, ToF, and servo I/O; hardware-specific implementations
must not add conditionals inside core logic.

```text
TelemetrySource / PayloadActuator                 (Project 01)
FrameSource / RangeSource / LauncherActuator      (Project 02)
RoverPlant                                        (Project 03)
```

The concrete adapters and live runtime wiring are now in place. Project 01 also ships
deterministic SITL launch helpers plus a strict JSONL-to-metrics reducer; Project 03 ships
a deterministic kinematic simulation plus a serial adapter seam. All three projects have
configured mutation targets for safety-critical modules. A licensed replay capture, a fresh
SITL run, and hardware/bench validation for the UGV remain pending. The expected parity
check is the sequence of decision events and reason strings, not pixel-identical frames. No
SITL, bench, flight, launcher, driving, or field evidence is claimed by the software wiring
or simulation alone.

See [ADR 0001](adr/0001-modular-architecture.md) and
[ADR 0002](adr/0002-ugv-safety-architecture.md) for the decision records.
