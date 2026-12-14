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
│   │   │   └── ...
│   │   ├── sim_ibvs_strike.py     # SITL entry point
│   │   └── hardware_ibvs_strike.py
│   └── tests/
├── 02-helmet-cuas-net-launcher/
│   ├── src/
│   │   ├── helmet_cuas/           # installable package
│   │   │   └── core/              # looming, distance, trigger, state
│   │   ├── helmet_cuas_detector.py
│   │   └── ...
│   └── tests/
└── docs/                          # shared requirements, validation, risks, ADRs
```

### Dependency rule

```text
entry points / adapters  --->  core (pure Python)
        |                         ^
        |                         |
   OpenCV, MAVLink, GPIO     no hardware imports
```

Core modules must not import OpenCV, NumPy, pymavlink, Ultralytics, Adafruit, or
RPi.GPIO. This keeps safety logic testable on any machine and prevents a hardware import
failure from changing the decision logic under test.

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

## 5. Configuration and secrets

- Safety limits live in module-level constants or frozen dataclasses with documented units.
- Runtime credentials are environment/local-config values, never committed defaults.
- Real secrets are excluded by `.gitignore`; committed examples use `CHANGEME` placeholders.
- A secret that was ever pushed is considered compromised and must be rotated.

## 6. Extensibility

The pure core supports replay and SITL without hardware. Future adapters should implement
small interfaces around MAVLink, camera, ToF, and servo I/O rather than adding conditionals
inside core logic.

See [ADR 0001](adr/0001-modular-architecture.md) for the decision record.
