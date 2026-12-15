# Risk Register

Likelihood and impact are qualitative (`L` low, `M` medium, `H` high). This is a living
document; update it whenever a safety gate, hardware limit, or deployment assumption
changes.

| ID | Risk | L | I | Mitigation | Evidence / status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| R-01 | Payload arms before terminal conditions or on stale telemetry | M | H | Payload policy requires target, valid altitude, low altitude, and center tolerance; start SAFE; force SAFE on target loss/shutdown | Unit tests; bench required |
| R-02 | Guidance command exceeds safe vertical speed or yaw rate | M | H | Clamp in pure guidance core; document units and limits | Unit tests; SITL |
| R-03 | Target loss leaves stale aim point and causes unsafe dive | M | H | Mission state returns to search; payload forced SAFE; no terminal transition without target | Unit + SITL |
| R-04 | Vision false positive on a person/vehicle | M | H | COCO class allow-list, center ROI, aspect ratio, area bounds, SITL review | Unit + replay; field review |
| R-05 | MAVLink link loss or mode change during terminal phase | M | H | Explicit failsafe/RTL; no arming without fresh altitude; preflight checklist | SITL; bench required |
| R-06 | Launcher triggers on camera noise or single-frame area spike | M | H | Four-frame loom window, ratio threshold, contour/ROI gates | Unit tests; replay |
| R-07 | Stale ToF reading causes false close-range trigger | M | H | 300 ms freshness gate; stale reading zeroes closing speed and blocks trigger | Unit tests; bench |
| R-08 | Servo endpoint/linkage drives valve unexpectedly | M | H | Start safe duty; remove cartridge for bench; verify pulse with scope; physical Safe/Arm switch | Bench required |
| R-09 | CO₂ cartridge/valve mechanical failure or unintended discharge | L | H | Inert/dummy testing, pressure-rated parts, mechanical guard, no live test near people | Engineering review; bench required |
| R-10 | Committed credentials expose device/cloud control | M | H | Placeholders only; `.gitignore`; rotate any exposed secret; history rewrite performed | Secret scan; rotate exposed keys |
| R-11 | Incorrect camera/ToF calibration invalidates distance/TTC | M | M | Calibration log, known-distance checks, replay with recorded timestamps | Bench required |
| R-12 | Model weights or dataset unavailable/untrained | M | M | Pin model name/version; document dataset and evaluation; do not claim accuracy without evidence | Pending data/ML work |
| R-13 | Unlawful use or operation in restricted airspace | L | H | README warning; operator responsibility; local law/airspace review | Documentation |
| R-14 | Python/OpenCV/ML version drift breaks deployment | M | M | CI matrix, pinned requirements, package build job | CI |
| R-15 | Hardware test performed with propellers/cartridge installed | L | H | Mandatory checklist sign-off; remove actuators before powered tests | Process control |
| R-16 | Missing or inconsistent run evidence makes a result irreproducible | M | M | Versioned JSONL events with run ID, scenario ID, code revision, config hash, and evidence level; non-finite values are rejected | Unit + review |
| R-17 | Runtime wiring lacks post-integration SITL/bench evidence | M | H | Live entry points now create a `RuntimeSession`, check supervisor freshness around commands, emit events, and retain `try/finally` safe shutdown | Code review; adapter/session tests; SITL/bench rerun required |
| R-18 | Concrete MAVLink/camera/ToF/servo adapters are only tested with fake underlying objects | M | H | Add bench checks for command framing, ToF interrupt clearing, servo pulse sequence, and event-sink failure before any hardware claim | Fake-object tests; bench required |

## Review triggers

- Any change to arming, triggering, failsafe, or actuator endpoints.
- A new sensor, camera, flight controller, or servo.
- A field test or new operating environment.
- A reported false positive/false negative.
- A dependency or model upgrade.
