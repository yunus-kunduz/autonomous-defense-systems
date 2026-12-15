# ADR 0002 — Ground Patrol UGV Safety Architecture

- **Status:** Accepted
- **Date:** 2026-12-15
- **Decision owners:** Repository maintainer

## Context

Project 03 adds a differential-drive ground patrol prototype to the repository. It shares
the safety-first conventions of Projects 01 and 02, but its motion, obstacle, and telemetry
failure modes are different: wheel commands are continuous, a stale range reading can cause
a collision, and a lost serial link can leave a motor controller holding its last command.
The project must be testable without a physical rover and must not present a kinematic
simulation as hardware evidence.

## Decision

Create an independent `patrol-ugv` Python package with the same dependency rule as the
other projects:

- `patrol_ugv.core` contains pure differential-drive kinematics, bounded waypoint guidance,
  monotonic route progress, circular geofence, fail-safe obstacle guard, ordered safety
  gate, and explicit mission state machine.
- `patrol_ugv.runtime` provides the stdlib-only clock, validated config, versioned JSONL
  events, heartbeat supervisor, and `RuntimeSession` bootstrap.
- `patrol_ugv.adapters` defines a `RoverPlant` protocol plus a deterministic
  `ScriptedPlant` and a closed-loop kinematic `SimulatedPlant`.
- `patrol_ugv.scenario` drives the core through the supervisor, obstacle guard, and safety
  gate, stopping the plant on every safety fault or step limit.
- `patrol_ugv.hardware_io.SerialRover` is an optional, lazily imported pyserial adapter
  speaking line-oriented JSON telemetry and millimetre/second motor commands.
- `sim_patrol.py` is the dependency-free simulation entry point; `hardware_patrol.py` is the
  serial entry point. Both use `PATROL_CODE_REVISION` and optional `PATROL_EVENT_LOG`.

The simulation uses `EvidenceLevel.SIM`; hardware entry points use `BENCH` or `FIELD` and
still require a real run before any hardware claim. The serial adapter assumes the
microcontroller enforces its own command clamps, communication watchdog, and emergency
stop; that firmware is explicitly outside this repository until implemented and reviewed.

## Consequences

### Positive

- Patrol safety logic is testable on any laptop without serial hardware.
- Obstacle, geofence, telemetry, battery, and tilt failures have deterministic, logged stop
  reasons and a single stop path.
- The closed-loop simulation exercises the same core and scenario code used by the serial
  entry point.
- The event log uses one JSON object per line across all three projects, so multi-event
  runs can be reduced deterministically.

### Negative / trade-offs

- The serial protocol and microcontroller firmware contract are unvalidated; fake-transport
  tests do not prove motor timing, watchdog behavior, or wiring.
- A pure kinematic plant ignores wheel slip, motor dynamics, braking distance, and sensor
  latency. A physical vehicle will need lower speed limits and bench tuning.
- The hardware entry point must block on real time; simulation passes `FakeClock.advance`
  as the wait function while hardware uses `time.sleep`.

## Follow-up

- Implement and review microcontroller firmware with command clamping, a serial watchdog,
  and an independent emergency stop.
- Bench-test wheel direction, speed scaling, range sensor behavior, battery/tilt scaling,
  geofence boundary, and stop paths with wheels raised.
- Add a recorded bench capture and real-time fault-injection results before claiming bench
  evidence; do not treat `sim_patrol.py` output as hardware evidence.
- Keep the Project 03 mutation targets in the manual review workflow.
