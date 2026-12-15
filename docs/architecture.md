# Architecture

## 1. Repository shape

The repository stays a two-project monorepo because the projects share safety philosophy,
documentation conventions, and CI, but have different hardware and deployment targets.

```text
autonomous-defense-systems/
├── 01-autonomous-ibvs-uav/
│   ├── src/
│   │   ├── ibvs_uav/              # installable package
│   │   │   ├── core/              # pure geometry, guidance, state, payload policy
│   │   │   ├── runtime/           # clock, config, events, supervisor
│   │   │   ├── adapters.py        # protocol seams and deterministic fakes
│   │   │   └── scenario.py        # deterministic mission harness
│   │   ├── sim_ibvs_strike.py     # SITL entry point
│   │   └── hardware_ibvs_strike.py
│   ├── scenarios/                 # synthetic replay fixtures
│   └── tests/
├── 02-helmet-cuas-net-launcher/
│   ├── src/
│   │   ├── helmet_cuas/           # installable package
│   │   │   ├── core/              # looming, distance, trigger, state
│   │   │   ├── runtime/           # clock, config, events, supervisor
│   │   │   ├── adapters.py        # protocol seams and deterministic fakes
│   │   │   └── scenario.py        # deterministic intercept harness
│   │   ├── helmet_cuas_detector.py
│   │   └── ...
│   ├── scenarios/                 # synthetic replay fixtures
│   └── tests/
└── docs/                          # shared requirements, validation, risks, ADRs
```

### Dependency rule

```text
entry points / adapters  --->  core (pure Python)
        |
        +----------------->  runtime (stdlib-only)
                             clock, config, events, supervisor

   OpenCV, MAVLink, GPIO     neither layer imports hardware
```

Core modules must not import OpenCV, NumPy, pymavlink, Ultralytics, Adafruit, or
RPi.GPIO. Runtime modules must import only the standard library and relative modules.
This keeps safety logic testable on any machine and prevents a hardware import failure
from changing the decision logic under test.

The runtime layer is stdlib-only and hardware-free. It provides:

- a monotonic clock and a deterministic fake clock;
- validated run/scenario metadata and a stable config fingerprint;
- versioned JSONL events (`schema_version`, `run_id`, `scenario_id`, `config_hash`,
  `code_revision`, `evidence_level`);
- a heartbeat supervisor that starts `STALE`, becomes `OK` only after a heartbeat, and
  latches `FAULT` until an explicit reset.

The adapter modules define the intended I/O boundary:

```text
TelemetrySource / PayloadActuator                 (Project 01)
FrameSource / RangeSource / LauncherActuator      (Project 02)
```

Deterministic fakes implement these protocols for scenario tests. `scenario.py` drives the
same core, supervisor, and event log as a future SITL/live loop. The supervisor and event
log are **not yet wired into the live entry points**; the existing `try/finally` safe paths
remain authoritative until that integration lands.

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

## 4. Failure handling

| Failure | 01 response | 02 response |
| :--- | :--- | :--- |
| Camera loss | Stop guidance; do not arm; RTL/failsafe path | Stop detection; clear history; no trigger |
| Telemetry loss/stale altitude | Payload `SAFE`; no arm | N/A |
| Target loss | Search state; payload `SAFE` | Clear looming history |
| ToF loss/stale | N/A | Freshness gate blocks trigger |
| Invalid state transition | Raise explicit error; entry point returns to safe path | Same |
| Process exception | `finally` forces payload/servo safe | `finally` forces servo safe and cleanup |

## 5. Configuration, events, and secrets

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

## 6. Extensibility

The pure core supports replay and SITL without hardware. The adapter protocols are the
intended boundary for MAVLink, camera, ToF, and servo I/O; hardware-specific implementations
must not add conditionals inside core logic.

```text
TelemetrySource / PayloadActuator                 (Project 01)
FrameSource / RangeSource / LauncherActuator      (Project 02)
```

The fake adapters already drive deterministic scenarios through the same core. The next
integration step is to implement the real adapters and wire the supervisor/event log into
the live entry points. The expected parity check is the sequence of decision events and
reason strings, not pixel-identical frames.

See [ADR 0001](adr/0001-modular-architecture.md) for the decision record.
