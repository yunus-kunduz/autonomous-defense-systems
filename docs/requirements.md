# System Requirements and Acceptance Criteria

This document converts the three prototypes into explicit, testable requirements. It is
the baseline for the architecture, test plan, and release checklist. Requirements marked
`SIM` are verifiable in simulation; requirements marked `BENCH`/`FIELD` require hardware.

## 1. Scope

| Project | Intended use | Explicitly out of scope |
| :--- | :--- | :--- |
| 01 — Autonomous IBVS UAV | Research prototype for vision-based terminal guidance with an inert payload simulator | Live explosives, operational targeting, autonomous employment against people, certified flight clearance |
| 02 — Helmet C-UAS Net Launcher | Research prototype for short-range detection and a manually supervised CO₂ net launch | Injury-capable use near people, unattended operation, defeating aircraft in protected airspace, certified PPE |
| 03 — Autonomous Ground Patrol UGV | Research prototype for supervised differential-drive waypoint patrol with obstacle, geofence, and telemetry safety gates | Unsupervised operation near people, weaponized payloads, operation without an independent motor cut-off/watchdog, certified autonomous navigation |

All three projects are **research/education artifacts**. A successful unit test or
simulation/SITL run is not a flight, driving, or safety certification.

## 2. Functional requirements

### 2.1 Common

| ID | Requirement | Verification |
| :--- | :--- | :--- |
| C-01 | The software shall start in a safe state: payload disarmed and launcher not triggered. | Unit + bench |
| C-02 | Missing, invalid, or stale telemetry shall not arm a payload or trigger a launcher. | Unit + bench |
| C-03 | All actuator-affecting state changes shall be explicit and logged. | Code review + test |
| C-04 | Safety limits shall be defined in one obvious place and documented. | Code review |
| C-05 | The repository shall pass lint and unit tests in CI on supported Python versions. | CI |
| C-06 | The software shall not require committed credentials to run its test suite. | CI |
| C-07 | The repository shall provide a hardware-free replay harness for the safety logic. | CLI test + replay tests |
| C-08 | The runtime layer shall provide versioned JSONL events with run, scenario, code revision, config, and evidence metadata, and live entry points shall emit derived-metric events through it. | Unit + code review + SITL/bench |
| C-09 | The runtime layer shall provide a supervisor that starts stale, becomes OK only after a heartbeat, and latches faults until reset; live entry points shall check it before actuator commands. | Unit + fault injection + bench |
| C-10 | Core decision logic shall be covered by property-based tests for bounds and fail-safe invariants. | Hypothesis tests |
| C-11 | Pure adapter protocols and deterministic fakes shall allow scenario tests without camera, flight-controller, ToF, GPIO, or launcher hardware. | Unit + architecture tests |
| C-12 | The scenario harness shall log derived metrics through the runtime event log and fail safe on stale supervisors, invalid telemetry, exhausted sources, and step-limit exhaustion. | Unit + scenario tests |
| C-13 | Concrete hardware adapters shall fail closed when their optional dependency or command is unavailable, and their command framing shall be testable with fake underlying objects. | Unit + bench |
| C-14 | Durable event logs shall contain one complete JSON object per line so consecutive events can be parsed deterministically. | Unit |

### 2.2 Project 01 — Autonomous IBVS UAV

| ID | Requirement | Verification |
| :--- | :--- | :--- |
| UAV-01 | The UAV shall take off in `GUIDED` mode and climb to the configured survey altitude before terminal guidance. | SIM |
| UAV-02 | The guidance law shall command forward motion, vertical correction, and yaw rate from image-plane target offsets. | Unit + SIM |
| UAV-03 | Commands shall be clamped to configured vertical-speed and yaw-rate bounds. | Unit |
| UAV-04 | The payload shall remain `SAFE` when the target is absent, altitude is invalid, or the target is outside the center tolerance. | Unit + bench |
| UAV-05 | The payload may be armed only below the configured altitude and inside the configured image-center tolerance. | Unit + bench |
| UAV-06 | Terminal guidance shall stop when the configured altitude or range threshold is reached, followed by RTL or an explicit safe end state. | SIM |
| UAV-07 | Target loss shall return the controller to search and force the payload `SAFE`. | Unit + SIM |
| UAV-08 | The mission state machine shall reject invalid transitions. | Unit |

### 2.3 Project 02 — Helmet C-UAS Net Launcher

| ID | Requirement | Verification |
| :--- | :--- | :--- |
| CUAS-01 | A launch decision shall require a target-shaped contour inside the center ROI. | Replay + code review |
| CUAS-02 | Looming shall require a sustained area-growth ratio over a fixed window, not a single-frame spike. | Unit |
| CUAS-03 | A missing target shall clear area history so an old track cannot cause a false trigger. | Unit |
| CUAS-04 | The range gate shall reject readings outside the configured minimum and maximum. | Unit |
| CUAS-05 | A reading older than the configured freshness limit shall block triggering. | Unit |
| CUAS-06 | Triggering shall require a minimum closing speed and a bounded time-to-collision estimate. | Unit |
| CUAS-07 | The launcher shall fire at most once per process until an explicit reset. | Unit |
| CUAS-08 | Servo output shall start at the safe duty cycle and return to safe after firing. | Bench |

### 2.4 Project 03 — Autonomous Ground Patrol UGV

| ID | Requirement | Verification |
| :--- | :--- | :--- |
| UGV-01 | Differential-drive mixing shall clamp left/right wheel surface speeds to the configured limit and reject non-finite inputs. | Unit |
| UGV-02 | Waypoint guidance shall bound linear/angular commands, slow down near the target, and command zero linear speed when heading error is at least 90 degrees. | Unit |
| UGV-03 | A route waypoint shall advance only when inside its tolerance and after its dwell time; route progress shall not move backwards except through an explicit reset. | Unit |
| UGV-04 | The obstacle guard shall start blocked, stop at or inside the stop threshold, clear only at or beyond the clear threshold, and fail safe on missing, stale, future-dated, or invalid range samples. | Unit + SIM |
| UGV-05 | The safety gate shall stop on missing, stale, or future-dated telemetry, low battery, excessive tilt, geofence breach, and obstacle state in a deterministic documented order. | Unit + SIM |
| UGV-06 | Mission transitions shall follow an explicit graph; `SAFE`/`FAULT` shall latch and require a guarded reset; invalid transitions shall raise. | Unit |
| UGV-07 | On route completion the UGV shall enter `RETURN`, drive to the home point, and stop in `IDLE`; the scenario shall stop and enter `SAFE` on any safety fault or step-limit exhaustion. | Unit + SIM |
| UGV-08 | The scenario shall not send a wheel command while the supervisor is stale/faulted or before a heartbeat, and shall stop the plant on every exit path after motion. | Unit + SIM |
| UGV-09 | The serial rover adapter shall fail closed on a missing `pyserial`, closed port, serial read/write error, or malformed/incomplete telemetry frame; it shall send an explicit stop command for stop and context exit. | Unit + fake transport; bench required |
| UGV-10 | The kinematic simulation shall write a summary and optional JSONL events labelled `sim` evidence, and shall never claim hardware, bench, or field validation. | Unit + CLI run |

## 3. Non-functional requirements

| ID | Requirement |
| :--- | :--- |
| N-01 | Core decision logic shall be importable without camera, GPIO, MAVLink, serial, motor-driver, or ML dependencies. |
| N-02 | Public functions and dataclasses shall have type hints and deterministic behavior where practical. |
| N-03 | Pure logic shall be covered by unit tests that run on a laptop without special hardware. |
| N-04 | Runtime code shall fail safe on exceptions and lost links. |
| N-05 | Documentation shall distinguish simulation, bench, and field evidence. |
| N-06 | The repository shall remain buildable as three independent Python packages. |

## 4. Constraints and assumptions

- Python 3.10+ for the test/tooling layer.
- The UAV flight controller is ArduPilot/Cube Orange+; the simulator is ArduPilot SITL with
  Gazebo Harmonic.
- The helmet device is a Raspberry Pi Zero 2 W with ArduCam global-shutter camera,
  VL53L1X ToF sensor, and MG90S servo.
- The ground patrol UGV assumes a differential-drive chassis with a microcontroller that
  provides fused local-frame pose and forward range over a serial link and enforces an
  independent motor watchdog. That firmware is not included or validated in this repository.
- Field use is subject to local law, airspace rules, and the operator's safety review.
- No trained model weights are guaranteed to be present in the repository.

## 5. Release acceptance gate

A software release may be tagged only when:

1. CI is green for all three packages on Python 3.10, 3.11, and 3.12.
2. Core unit tests pass, cover the safety gates listed above, and meet the 90% coverage
   floor; strict `mypy` passes for all packages.
3. README and safety docs match the code's actual limits.
4. No known secrets are present in the working tree or current history.
5. Hardware-dependent claims are marked as `BENCH REQUIRED` or `FIELD REQUIRED`.
6. A changelog entry and a known-limitations section exist.

## 6. Traceability

Requirement IDs are referenced by tests in `tests/` and by the validation matrix in
[`validation_plan.md`](validation_plan.md). New safety-relevant behavior must add or update
a requirement, a test, and the risk register.
