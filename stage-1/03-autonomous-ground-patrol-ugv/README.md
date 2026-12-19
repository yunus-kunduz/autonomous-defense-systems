# 03 — Autonomous Ground Patrol UGV

Research/education prototype for a small differential-drive ground robot that follows a
finite waypoint patrol, stops for obstacles or stale data, stays inside a local geofence,
and returns home. It is a software-first baseline: no weapon, no live payload, and no
claim of hardware, bench, or field validation.

> **Safety and scope**
>
> This is not a certified safety system and must not operate near people, animals, or
> property without supervision. The serial adapter assumes a motor controller and firmware
> that can stop independently; that firmware is **not** included or validated here. For any
> powered test, raise the drive wheels, use a fused supply and an accessible emergency stop,
> and keep a second person ready to cut power.

---

## What is implemented

- `patrol_ugv.core` — pure Python safety logic with no hardware imports:
  - `kinematics.py`: differential-drive wheel mixing, clamps, RPM conversion, midpoint-yaw
    pose integration.
  - `guidance.py`: heading-aligned waypoint guidance, distance slowdown, in-place turning
    when the target is behind, bounded linear/angular commands.
  - `route.py`: monotonic finite waypoint route with per-waypoint tolerance and dwell time.
  - `geofence.py`: circular keep-in region with clamping and boundary distance.
  - `obstacle.py`: range-based obstacle guard that starts blocked, stops inside the stop
    threshold, clears only past a hysteresis threshold, and fails safe on missing, stale,
    future-dated, or invalid range samples.
  - `safety.py`: deterministic safety gate for telemetry freshness, battery, tilt, geofence,
    and obstacle state.
  - `mission.py`: explicit `INIT → IDLE → PATROL → RETURN → IDLE` state machine plus
    `SAFE`/`FAULT` latches and guarded reset.
- `patrol_ugv.runtime` — stdlib-only clock, validated config/fingerprint, versioned JSONL
  events, heartbeat supervisor, and `RuntimeSession` bootstrap.
- `patrol_ugv.adapters` — `RoverPlant` protocol, deterministic `ScriptedPlant`, and a
  closed-loop `SimulatedPlant` for kinematic runs.
- `patrol_ugv.scenario` — deterministic patrol loop that checks the supervisor, updates
  obstacle and safety gates, emits events, and stops the plant on any fault or step limit.
- `patrol_ugv.hardware_io` — optional pyserial adapter (`SerialRover`) with lazy import,
  JSON telemetry frames, millimetre/second wheel commands, and fail-closed error handling.
- `src/sim_patrol.py` — dependency-free kinematic simulation entry point.
- `src/hardware_patrol.py` — serial hardware entry point, compile/fake-tested only.

## Quick start (simulation only)

The simulation and test suite need no third-party runtime dependencies.

```bash
cd 03-autonomous-ground-patrol-ugv
python3 -m pip install -e ".[dev]"

# Run the default square patrol and print a JSON summary
python3 src/sim_patrol.py --steps 800

# Record summary and JSONL events (outside a git checkout set PATROL_CODE_REVISION)
mkdir -p logs/sim
PATROL_EVENT_LOG=logs/sim/events.jsonl \
  python3 src/sim_patrol.py --steps 800 --output logs/sim/summary.json

# Fault-injection runs exit non-zero and stop before any motor command
python3 src/sim_patrol.py --battery-v 10.0
python3 src/sim_patrol.py --tilt-rad 0.9
python3 src/sim_patrol.py --range-m 0.3
python3 src/sim_patrol.py --no-range

# Tests, lint, and strict type checks
python3 -m pytest --cov=patrol_ugv --cov-report=term-missing
python3 -m ruff check src tests
python3 -m ruff format --check src tests
python3 -m mypy src/patrol_ugv
```

A successful default run reports `final_state: "IDLE"`, `route_complete: true`,
`returned_home: true`, and `safe_reason: null`. The summary note records that this is
pure kinematic simulation only, not hardware, bench, or field evidence.

Set `PATROL_CODE_REVISION` when running outside a git checkout. Set `PATROL_EVENT_LOG` to
append one JSON object per line to a durable JSONL sink; otherwise events remain in memory.
Every event carries `run_id`, `scenario_id`, `evidence_level`, `code_revision`,
`config_hash`, `component`, `event`, and validated finite `data`.

## Core behaviour and stop reasons

The safety gate is evaluated before any wheel command, in this deterministic order:

1. `clock-invalid` / `telemetry-missing`
2. `telemetry-timestamp-in-future` / `telemetry-stale`
3. `battery-low` (default below 11.1 V for a 3S pack)
4. `tilt-limit` (default above 0.5 rad)
5. `geofence-breach` (default 10 m radius around the simulated route)
6. obstacle reasons: `obstacle-stop`, `range-missing`, `range-stale`,
   `range-timestamp-in-future`, `clock-invalid`

Additional fail-safe exits are `supervisor-stale`/`supervisor-fault` and `max-steps`. On
every safe exit the scenario calls `plant.stop()`, transitions to `SAFE` (or leaves `IDLE`
after a normal return home), emits a `patrol.safe` or `patrol.complete` event, and emits a
final `patrol.end` summary event.

The obstacle guard starts **blocked** and needs a fresh sample at or above the clear
distance to allow motion. Between stop and clear thresholds it keeps its previous decision
(hysteresis), preventing chatter at the boundary.

## Serial hardware protocol (not hardware-validated)

`hardware_patrol.py` opens a serial device with `pyserial` (optional extra `.[hardware]`),
creates a runtime session at `bench` or `field` evidence level, and runs the same safety
core. The connected microcontroller is expected to provide a fused local-frame pose and a
forward range measurement.

Host → microcontroller:

```text
M,<left_mm_s>,<right_mm_s>\n     # wheel surface speed command
S\n                              # explicit stop
```

Microcontroller → host (one JSON object per line):

```json
{"north_m": 1.2, "east_m": -0.4, "yaw_rad": 0.1, "battery_v": 12.3, "tilt_rad": 0.05, "range_m": 2.8}
```

`timestamp_s` is optional; when omitted the host's monotonic read time is used. A missing
or malformed frame clears the cached range sample and causes `telemetry-missing` or
`range-missing` on the next safety check. Serial read/write failures raise
`HardwareIOError`; the entry point's `finally` path sends `S` and closes the port.

**Firmware requirements that are not implemented here:** the microcontroller must clamp
wheel commands, enforce a communication watchdog that stops motors on host loss, provide a
hardware emergency stop, and keep motor power isolated during bench setup. The Python
serial adapter has only been tested against fake transports.

Example (bench/field only, not validated):

```bash
python3 -m pip install -e ".[hardware]"
PATROL_CODE_REVISION=<revision> python3 src/hardware_patrol.py --port /dev/ttyUSB0 --evidence-level bench
```

## Validation status

| Check | Status |
| :--- | :--- |
| Core unit/property tests | Automated, passing |
| Closed-loop kinematic simulation | Automated, deterministic, no hardware |
| Serial adapter | Fake-transport tests only |
| Microcontroller firmware / watchdog | Not included or validated |
| Motor direction, encoder, battery, tilt, range sensor | Bench required |
| Outdoor/field patrol | Not validated; requires separate safety review |

See [the bring-up and safety checklist](docs/bringup_and_safety_checklist.md) before
connecting motors or a battery. This project does not claim bench, field, or operational
safety validation.
