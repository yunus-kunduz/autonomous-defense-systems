# Failure Mode and Effects Analysis (FMEA)

This is a lightweight design-review FMEA for the two research prototypes. It complements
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

## 3. Review checklist

- [ ] Every `S ≥ 4` failure mode has at least one independent barrier.
- [ ] Stale/missing data paths are tested.
- [ ] Fire/arm commands are single-shot unless a documented reset occurs.
- [ ] Physical safety barriers (switch, cartridge, propeller removal) are verified.
- [ ] Residual risk is recorded in the risk register.
- [ ] Any new sensor or actuator adds a failure mode and a test.

## 4. Limitations

This FMEA is not a certified safety analysis. It does not replace a qualified
reliability, aviation, or medical-device review. Hardware tests must be performed with
actuators isolated and the CO₂ cartridge removed.
