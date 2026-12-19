# Helmet-Mounted Autonomous C-UAS Net Launcher System

A self-contained, helmet-mounted active protection (Counter-UAS) prototype designed to detect high-speed incoming FPV/loitering drone threats in the terminal phase and deploy a **1.5m × 1.5m Kevlar capture net** via a **$CO_2$ pneumatic launcher** before impact.

---

## System Architecture & Weight Distribution

To preserve neck ergonomics and center-of-gravity (CG) balance, the hardware is distributed across three helmet zones:

| Helmet Zone | Target Mass | Integrated Subsystems |
| :--- | :---: | :--- |
| **Front NVG Shroud Mount** | ~260 g | Arducam 120fps Global Shutter Camera, Pololu VL53L1X ToF Sensor, MG90S Metal-Gear Micro Servo, 16g Threaded $CO_2$ Cartridge + Push-Type Valve, and 4× 12mm Aluminum Barrels (`15°` outward spread). |
| **Side ARC Rail** | ~45 g | Picatinny Rail Adapter with physical `KN3(B)-2A` Safe/Arm Toggle Switch (hardware power cut-off). |
| **Rear Counterweight Box** | ~280 g | `3S 11.1V 1000mAh` LiPo Battery, `5V 3A` UBEC Regulator, and **Raspberry Pi Zero 2 W** Edge-AI Controller. |

---

## Repository Structure

```text
helmet-cuas-net-launcher/
├── assets/                                                          # HUD and trigger-terminal validation screenshots
├── hardware/
│   ├── Kask_Ustu_Anti_Drone_Baglanti_Semasi_ve_Montaj_Kilavuzu.docx # Pinout, pneumatic schematic & BOM manual
│   └── kask_anti_drone_launcher.scad                               # Parametric 3D STL CAD for NVG mount & counterweight box
├── scenarios/                                                      # Synthetic replay fixtures (not sensor data)
├── src/
│   ├── helmet_cuas/
│   │   ├── core/                                                   # Pure looming, distance, trigger, launcher state
│   │   ├── runtime/                                                # Clock, config, events, supervisor, session
│   │   ├── adapters.py                                             # Frame/range/launcher protocols and deterministic fakes
│   │   ├── hardware_io.py                                          # OpenCV, VL53L1X, and GPIO servo adapters
│   │   └── scenario.py                                             # Deterministic intercept scenario over core + runtime
│   └── helmet_cuas_detector.py                                     # 120 FPS detector + ToF/trigger entry point
├── tests/                                                          # Core, replay, runtime, property, and architecture tests
├── pyproject.toml                                                  # Package metadata, optional hardware deps, pytest config
├── README.md
└── requirements.txt
```

## Core Package and Tests

The trigger logic is separated from OpenCV/GPIO so it can be replayed and tested on a
laptop:

- `core/looming.py` — four-frame sustained area-growth gate with reset on target loss.
- `core/distance.py` — ToF history, 300 ms freshness gate, closing speed, and TTC.
- `core/trigger.py` — ordered range/speed/TTC gates with a stable reason string.
- `core/state.py` — fire-once launcher state machine.

Runtime support lives in `src/helmet_cuas/runtime/`:

- `clock.py` — deterministic fake clock for tests.
- `config.py` — validated run/scenario metadata and config fingerprint.
- `events.py` — versioned JSONL event log.
- `supervisor.py` — heartbeat and stale-data supervisor with sticky faults.
- `session.py` — evidence/code-revision gate and optional JSONL sink.

`adapters.py` defines `FrameSource`, `RangeSource`, and `LauncherActuator` protocols plus
in-memory scripted sources and a recording launcher. `hardware_io.py` wraps OpenCV,
VL53L1X, and GPIO PWM behind `OpenCVCamera`, `VL53L1XRangeSource`, and `RPiServoLauncher`
seams. `scenario.py` runs a finite sequence through looming, distance, trigger, launcher
state, the supervisor, and the event log.

`helmet_cuas_detector.py` creates a runtime session before touching GPIO, heartbeat/checks
the supervisor around detection and firing, emits derived-metric events, and retains
`try/finally` cleanup. Set `HELMET_CODE_REVISION` outside a git checkout and
`HELMET_EVENT_LOG` for durable JSONL evidence. The wiring is not hardware validation. The
synthetic CSV fixtures in `scenarios/` are regression inputs only, not recorded camera or
ToF data.

```bash
python3 -m pip install -e ".[dev]"
pytest --cov --cov-fail-under=90
mypy src/helmet_cuas
ruff check .
ruff format --check .
```

The optional mutation target covers looming, distance, trigger, launcher-state, and runtime
session/supervisor modules. Install `.[dev,mutation]` and run `make mutation` from the
repository root. The current mutation baseline is documented in the validation plan; it is not a CI gate.

Application dependencies are optional extras. For the Raspberry Pi path:

```bash
python3 -m pip install -e ".[hardware]"
```

Replay a timestamped area/distance CSV through the same trigger gates:

```bash
helmet-cuas-replay replay.csv
pytest tests/test_scenario.py
```

---

## Trigger Logic (Multi-Stage Verification)

To prevent false discharges against birds or static obstacles, the `MG90S` pneumatic trigger fires only when all of the following conditions are met:
1. **Center Collision Cone ROI:** A fast-moving silhouette enters the central `65%` forward field of view.
2. **Exponential Looming Effect ($\frac{dA}{dt}$):** The target's pixel area expands rapidly across consecutive 120 FPS frames (`>= 32%` growth over 4 frames), confirming a direct collision trajectory.
3. **ToF Range Gate:** The `VL53L1X` laser rangefinder confirms the target distance is within the **`0.40 m – 3.80 m`** engagement window.
4. **Closing Speed Gate:** The estimated approach speed is at least **`6.0 m/s`**, filtering out pedestrians and slow objects.
5. **Time-to-Collision Gate:** The estimated time to impact (`distance / closing speed`) is at most **`0.35 s`**, matching the terminal engagement requirement.

---

## Quick Start & Bench Testing

### 1. Desktop Simulation Mode (Windows / Linux)
```bash
python3 -m pip install -e ".[hardware]"
python3 src/helmet_cuas_detector.py
```

### 2. Raspberry Pi Zero 2 W Deployment
```bash
python3 -m pip install -e ".[hardware]"
python3 src/helmet_cuas_detector.py
```

### 3. Unit tests and linting (no camera required)
```bash
python3 -m pip install -e ".[dev]"
pytest
ruff check .
ruff format --check .
```

> **Safety Warning:** Always remove the 16g $CO_2$ cartridge and switch the side-rail Safe/Arm toggle to `OFF` during bench calibration and software testing.

---

## Validation Status

| Evidence | Status |
| :--- | :--- |
| Unit tests for looming, freshness, speed/TTC gates, and fire-once state | Automated in CI |
| Desktop synthetic-distance run | Demonstrated before runtime wiring; rerun required |
| Adapter/scenario harness with synthetic fixtures | Automated in CI; not camera, launcher, or field evidence |
| Real camera/ToF/servo adapters and live runtime wiring | Fake-object tests only; bench rerun required |
| Branch and mutation coverage of safety modules | Branch suite in CI; mutation baseline only, not a release gate |
| ToF timing, servo pulse endpoints, and Safe/Arm switch | **Bench required** |
| Field/operational performance | **Not claimed** |

The physical Safe/Arm switch and removed CO₂ cartridge are the primary safety barriers
during bench work. See the repository-level
[requirements](../docs/requirements.md), [validation plan](../docs/validation_plan.md),
and [risk register](../docs/risk_register.md).
