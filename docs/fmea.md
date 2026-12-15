# Failure Mode and Effects Analysis (FMEA)

This is a lightweight design-review FMEA for the four research prototypes. It complements
the [risk register](risk_register.md) and must be revisited after any hardware, sensor,
firmware, or guidance change. Severity (`S`), occurrence (`O`), and detection (`D`) use a
1–5 scale; `RPN = S × O × D`.

## 1. Project 01 — IBVS UAV / inert payload

| ID | Failure mode | Effects | S | O | D | RPN | Detection / mitigation | Verification |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| U-01 | Stale or missing altitude telemetry | Payload could arm at wrong height | 5 | 3 | 2 | 30 | `PayloadPolicy` requires `altitude_valid`; no arm on missing data; force SAFE on exit | Unit + bench |
| U-02 | Target lost during terminal dive | Dive continues toward stale aim point | 5 | 3 | 2 | 30 | Mission returns to SEARCH; payload SAFE; no terminal transition without target | Unit + SITL |
| U-03 | Guidance command exceeds safe vertical/yaw limit | Airframe upset / loss of control | 5 | 3 | 1 | 15 | Pure guidance clamps plus flight-controller limits | Unit + SITL |
| U-04 | False positive on person/vehicle | Unintended terminal behavior | 5 | 3 | 3 | 45 | COCO allow-list, confidence threshold, target-loss safe state, operator supervision | Replay + field review |
| U-05 | MAVLink link loss | Uncommanded behavior or no RTL | 5 | 2 | 2 | 20 | ArduPilot failsafe, RTL on exit, payload SAFE on shutdown | SITL + bench |
| U-06 | Servo endpoint or linkage error | Payload arms when mechanically unsafe | 5 | 2 | 2 | 20 | 1100/1900 µs limits, initial SAFE command, disconnected payload for bench | Bench required |
| U-07 | Mission state transition error | Guidance/payload enter inconsistent state | 4 | 2 | 2 | 16 | Explicit transition graph; invalid transitions raise; entry point commands RTL | Unit |

## 2. Project 02 — Helmet C-UAS net launcher

| ID | Failure mode | Effects | S | O | D | RPN | Detection / mitigation | Verification |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| H-01 | Single-frame area spike | False trigger on noise | 5 | 3 | 2 | 30 | Four-frame looming window and ratio threshold; reset on target loss | Unit + replay |
| H-02 | Stale ToF reading | False close-range trigger | 5 | 3 | 2 | 30 | 300 ms freshness gate; closing speed zeroed; trigger blocked | Unit + replay |
| H-03 | Slow pedestrian passes ROI | Unintended launch near people | 5 | 2 | 2 | 20 | Minimum closing speed and TTC gates; physical Safe/Arm switch | Replay + bench |
| H-04 | Servo endpoint/linkage failure | Valve stuck open or no fire | 5 | 2 | 3 | 30 | Safe duty at boot, pulse measurement, cartridge removed for bench | Bench required |
| H-05 | ToF I²C loss | No range data; trigger should block | 4 | 3 | 1 | 12 | Missing distance never passes trigger; operator sees no-range status | Unit + bench |
| H-06 | Fire command repeated | Double discharge / mechanism damage | 5 | 2 | 1 | 10 | Launcher state machine fire-once; `fired` gate in evaluator | Unit |
| H-07 | CO₂ cartridge/valve mechanical failure | Injury or uncontrolled discharge | 5 | 2 | 3 | 30 | Mechanical guard, pressure-rated parts, cartridge removed for bench, no live testing near people | Engineering/bench review |
| H-08 | Camera vibration/rolling shutter | Looming distortion or missed target | 4 | 3 | 3 | 36 | Global-shutter camera, replay clips, mounting stiffness review | Replay + bench |

## 3. Project 03 — Autonomous Ground Patrol UGV

| ID | Failure mode | Effects | S | O | D | RPN | Detection / mitigation | Verification |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| G-01 | Missing, stale, or invalid forward-range sample | UGV drives into an obstacle | 5 | 3 | 2 | 30 | Obstacle guard starts blocked; missing/stale/future/invalid samples block; clear requires fresh sample past 1.2 m | Unit + simulation; bench required |
| G-02 | Range sensor noise near stop threshold | Stop/start chatter | 3 | 3 | 2 | 18 | Stop 0.8 m / clear 1.2 m hysteresis | Unit |
| G-03 | Telemetry loss, stale pose, or future timestamp | Guidance uses invalid state | 5 | 2 | 2 | 20 | Ordered safety gate checks missing/future/stale before command; stops and enters `SAFE` | Unit + simulation; bench required |
| G-04 | Low battery or excessive tilt | Loss of control or motor brownout | 4 | 2 | 2 | 16 | Battery/tilt thresholds in safety gate; stop and `SAFE`; bench scaling check | Unit + simulation; bench required |
| G-05 | Geofence breach or runaway patrol | Vehicle leaves the test area | 5 | 2 | 2 | 20 | Circular geofence gate; route return state; step-limit and supervisor safe exits | Unit + simulation; bench required |
| G-06 | Serial link loss or malformed frame | Motors hold last command | 5 | 2 | 3 | 30 | Host clears frame and stops; `finally` sends `S`; firmware watchdog is required but not included | Fake-transport tests; firmware + bench required |
| G-07 | Wheel sign/scale error | Vehicle drives in the wrong direction | 4 | 3 | 2 | 24 | Differential mix/clamp; mm/s protocol; raised-wheel direction check | Unit; bench required |
| G-08 | Kinematic simulation treated as physical validation | Unsafe confidence / field incident | 5 | 2 | 2 | 20 | `sim` evidence label, explicit summary note, checklist, docs distinguish ideal plant from hardware | Tests + review; bench required |

## 4. Project 04 — Passive RF Perimeter Fusion Network

| ID | Failure mode | Effects | S | O | D | RPN | Detection / mitigation | Verification |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| P4-01 | Stale, future, missing, or invalid bearing measurement | Stale track or false alert | 4 | 3 | 2 | 24 | Gate rejects invalid clock/unknown sensor/future/stale/sigma/quality with reasons; health monitor marks nodes stale/unknown; tracks coast/lost; no new alert | Unit + simulation |
| P4-02 | Outlier or biased bearing pulls triangulated position | Track/alert displaced from true emitter | 4 | 3 | 2 | 24 | Pair-hypothesis Huber loss selection, Huber-weighted Gauss-Newton, residual inlier gate, covariance/uncertainty limit | Unit/property; RF bench required |
| P4-03 | Coincident/short baseline or parallel ray geometry produces bad fix | Large or ambiguous position error | 4 | 2 | 1 | 8 | Distinct-sensor/baseline checks; matrix condition/eigenvalue geometry gate; `FusionError` fails closed; no update/creation | Unit |
| P4-04 | Cross-target bearing pairing creates ghost track | False target/alert | 4 | 3 | 2 | 24 | New candidates scored by multi-sensor support; three-sensor default simulation resolves two emitters; two-sensor persistent-emitter ambiguity documented | Unit + simulation; RF bench review required |
| P4-05 | Alert raised on tentative, coasting, or high-uncertainty track | False alarm/response | 3 | 3 | 2 | 18 | `evaluate_perimeter` returns UNKNOWN unless confirmed/fresh/bounded uncertainty; uncertainty margin; confirmation hits; clear hysteresis | Unit + simulation |
| P4-06 | Malformed, spoofed, or replayed UDP datagram | Corrupted fusion or injection | 4 | 3 | 2 | 24 | Bounded strict JSON parser, unknown-key rejection, local sensor registry, datagram budget, decode-error events; authentication/replay protection absent and documented | Fake-socket tests; network threat-model review required |
| P4-07 | UDP bind/receive/close failure or stalled supervisor | Stale processing or unhandled exception | 4 | 2 | 2 | 16 | `HardwareIOError` raised; entry point returns nonzero and closes socket/sink in `finally`; supervisor fault ends `DEGRADED` and suppresses new alerts | Fake-socket + unit tests; bench required |
| P4-08 | Receive-only software accidentally gains transmit or effector path | Legal/spectrum interference or unsafe action | 5 | 1 | 1 | 5 | Passive-only scope; no send/effector API; architecture test rejects send calls and socket imports outside lazy gateway; legal/spectrum review before hardware | Architecture test + code review |
| P4-09 | Simulation/fake-socket output treated as RF hardware/field evidence | Unsafe confidence in unvalidated capability | 4 | 2 | 2 | 16 | `sim`/`bench`/`field` evidence labels, summary note, README and receive-only checklist; no RF front end/antenna/clock/field validation claimed | Tests + documentation review; RF bench required |

## 5. Review checklist

- [ ] Every `S ≥ 4` failure mode has at least one independent barrier.
- [ ] Stale/missing data paths are tested.
- [ ] Fire/arm commands are single-shot unless a documented reset occurs.
- [ ] Physical safety barriers (switch, cartridge, propeller removal) are verified.
- [ ] Residual risk is recorded in the risk register.
- [ ] Any new sensor, RF receiver, or actuator adds a failure mode and a test.
- [ ] Passive RF changes preserve receive-only scope and do not claim unperformed bench or
      field validation.

## 6. Limitations

This FMEA is not a certified safety analysis. It does not replace a qualified
reliability, aviation, motor-vehicle, medical-device, or RF/spectrum review. Hardware tests
must be performed with actuators isolated, the CO₂ cartridge removed, propellers/payloads
removed, and UGV drive wheels raised. The UGV microcontroller firmware and independent
watchdog are outside this repository and must be reviewed before any powered test. The
passive RF project has no RF front end, antenna calibration, clock synchronization, or
datagram authentication included; any real receiver/network deployment requires separate
legal/spectrum and security review and must remain receive-only with no effector interface.
