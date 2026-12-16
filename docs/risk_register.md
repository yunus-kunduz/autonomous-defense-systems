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
| R-17 | Runtime wiring lacks post-integration SITL/bench evidence | M | H | Live entry points now create a `RuntimeSession`, check supervisor freshness around commands, emit events, and retain `try/finally` safe shutdown | Code review; adapter/session tests; SITL/bench/UGV rerun required |
| R-18 | Concrete MAVLink/camera/ToF/servo/serial adapters are only tested with fake underlying objects | M | H | Add bench checks for command framing, ToF interrupt clearing, servo pulse sequence, serial watchdog behavior, and event-sink failure before any hardware claim | Fake-object tests; bench required |
| R-19 | UGV motion continues toward an obstacle or stops too late | M | H | Obstacle guard starts blocked, stops at 0.8 m, clears only at 1.2 m, fails safe on missing/stale/future range; speed limits slow near waypoints | Unit + simulation; bench required |
| R-20 | UGV leaves the allowed patrol area or fails to return home | M | H | Circular geofence gate before every command; route return state; supervisor/max-step safe exits | Unit + simulation; bench required |
| R-21 | UGV low battery or excessive tilt causes loss of control | M | M | Battery/tilt thresholds in ordered safety gate; stop and `SAFE` on violation | Unit + simulation; bench required |
| R-22 | Serial link loss or malformed frame leaves motors holding last command | M | H | Host stops on missing/stale frame and sends `S` in `finally`; firmware must implement an independent communication watchdog | Fake-transport tests; firmware and bench required |
| R-23 | Wheel sign/scale error drives the UGV the wrong way | M | H | Pure differential-drive mixing/clamp; millimetre/second protocol; raised-wheel bench procedure | Unit; bench required |
| R-24 | UGV operated near people or without independent stop | L | H | Research-only scope; checklist requires raised wheels for bench, fused supply, emergency stop, spotter, no operation near people | Process control; documentation |
| R-25 | Kinematic simulation is mistaken for hardware validation | M | M | `sim` evidence label and explicit summary note; simulation uses ideal plant with no slip/latency; bench checklist separates evidence levels | Tests + review; bench required |
| R-26 | Noisy, biased, or outlier RF bearings shift triangulation and create a false track/alert | M | H | Measurement sigma/quality/staleness gates; pair-hypothesis robust loss and Huber Gauss-Newton; residual inlier rejection; uncertainty margin; confirmation hits; hysteresis | Unit/property/simulation; RF bench required |
| R-27 | Stale, future, missing, or over-uncertain sensor reports leave stale tracks or alerts | M | H | Gate rejects with deterministic reasons; sensor health online/stale/unknown; tracks coast then lost; zone assessment returns UNKNOWN for unconfirmed/coasting/over-uncertain tracks; supervisor degradation stops new alerts | Unit + simulation; RF bench required |
| R-28 | Cross-target ghost intersection is confirmed from mixed bearings | M | M | New candidates prefer intersections supported by additional unused sensors; three-sensor default simulation confirms two targets; two-sensor persistent-emitter ambiguity documented | Unit + simulation; limitation documented for RF bench review |
| R-29 | Malformed, spoofed, replayed, or hostile UDP datagrams disrupt fusion or inject sensor geometry | M | M | Bounded receive buffer and datagram budget; strict UTF-8 JSON schema/unknown-key rejection; sensor IDs/positions fixed in local registry; decode errors logged and dropped | Fake-socket tests; datagram authentication/replay threat model and network bench review required |
| R-30 | Receive-only gateway accidentally transmits, jams, interferes, or violates spectrum law | L | H | No transmit/effector API; architecture test rejects `.send`/`.sendto`/`.sendall`; socket import lazy and receive-only; legal/spectrum review required; no RF hardware included | Architecture test + code review; legal review required |
| R-31 | Passive RF simulation or fake-socket gateway is mistaken for RF bench/field validation | M | M | Evidence labels (`sim`/`bench`/`field`) and summary note; README/checklist distinguish simulator/fake sockets from RF hardware; no RF/antenna/clock/network validation claimed | Tests + documentation review; RF bench required |
| R-32 | Sensor-node clock skew, spoofed timestamps, or latency corrupts freshness/association | M | M | Host receive time is authoritative when sender timestamp omitted; future/stale gate rejects bad timestamps; track prediction uses scan time | Unit + simulation; clock-sync/network bench required |
| R-33 | Tight navigation gates falsely exclude a healthy GNSS/odometry source or delayed fault declaration lets biased measurements through | M | M | Configurable chi-square gate, consecutive-reject declaration, quarantine, and recovery streak; accepted measurements reported separately; deterministic fault-injection simulation | Unit + simulation; real noise calibration required |
| R-34 | GNSS multipath, spoofing, or a persistent step bias is not reliably detected by innovation gating | M | H | Innovation/Mahalanobis rejection, per-source fault exclusion, fail-closed stale/PL/covariance states; simulation injects a documented GNSS step bias; no certified RAIM/spoofing claim | Unit + simulation only; authorized receiver/bench validation required |
| R-35 | Invalid, stale, future, unknown, or wrong-kind navigation samples corrupt the fused state | M | M | Deterministic measurement gate rejects with stable reasons before fusion; local sensor registry and accepted-sample health tracking | Unit + simulation |
| R-36 | Singular, non-finite, or excessive filter covariance yields an overconfident navigation solution | L | H | Bounded prediction, Joseph-form updates, finite/singularity checks, and explicit covariance limits; violation latches `UNTRUSTED` until reset | Unit + property tests; real timing/sigma tuning required |
| R-37 | Long GNSS outage with frequent odometry updates hides slow position drift and dead-reckoned state is mistaken for trusted navigation | M | H | Absolute-staleness and protection-level degradation; dead-reckoning flag; covariance/protection limits and latched `UNTRUSTED`; simulation demonstrates fail-closed bundle outage; monitor never drives a vehicle | Unit + simulation; bench/flight review required |
| R-38 | Planar navigation simulation is mistaken for receiver, odometry hardware, RF, bench, or field validation | M | M | `sim` evidence label, explicit summary non-hardware note, README/checklist evidence boundary, and non-zero fail-closed exit tests; no hardware adapter included | Tests + documentation review; bench required |
| R-39 | Read-only navigation monitor is connected to an actuator/control loop or real GNSS interference is generated | L | H | No actuator/guidance/network/RF/control API; architecture tests forbid hardware/socket/actuator imports and send/GPIO calls; checklist prohibits real GNSS interference and control integration | Architecture test + code review; process control |
| R-40 | Coordinate-frame, sign, time-base, or odometry-scale mismatch corrupts navigation fusion | M | H | Local north/east metre and m/s convention documented; finite validation, timestamp gating, and checklist require calibration/conversion review before hardware integration | Unit + simulation; bench calibration required |
| R-41 | Tight timing gates falsely exclude a healthy timing source or delayed declaration lets a step bias through | M | M | Configurable Mahalanobis gate, consecutive-reject declaration, quarantine, and recovery streak; accepted measurements reported separately; deterministic fault-injection simulation | Unit + simulation; real timing noise calibration required |
| R-42 | Offset step bias, drift, or oscillator anomaly is not reliably detected by innovation gating | M | H | Innovation/Mahalanobis rejection, per-source fault exclusion, fail-closed stale/PL/covariance states; simulation injects a documented offset step; no certified timing-integrity or clock-discipline claim | Unit + simulation only; authorized receiver/oscillator bench validation required |
| R-43 | Invalid, stale, future, unknown, or wrong-kind timing-offset sample corrupts the fused timing state | M | M | Deterministic measurement gate rejects with stable reasons before fusion; local source registry and accepted-sample health tracking | Unit + simulation |
| R-44 | Singular, non-finite, or excessive clock-filter covariance yields an overconfident timing solution | L | H | Bounded prediction, Joseph-form update, finite/singularity checks, covariance and untrusted limits; violation latches `UNTRUSTED` until reset | Unit + property tests; real timing/sigma tuning required |
| R-45 | Long primary-reference outage with backup updates masks drift and holdover is mistaken for locked timing | M | H | Primary staleness/holdover reporting, protection-level degradation, covariance/limit checks, fail-closed `UNTRUSTED` latch and scenario stop; simulation demonstrates primary and combined outages; monitor never writes a clock | Unit + simulation; bench review required |
| R-46 | Timing simulation is mistaken for PPS/NTP/receiver/oscillator/bench/field validation | M | M | `sim` evidence label, explicit summary non-hardware note, README/checklist boundary, and non-zero fail-closed exit tests; no timing hardware adapter included | Tests + documentation review; bench required |
| R-47 | Read-only timing monitor is connected to a system clock, oscillator control loop, actuator, or live timing service | L | H | No clock-write/control/network/RF API; architecture tests forbid hardware/socket/os/subprocess/clock-setting imports and send/GPIO calls; checklist prohibits live-service manipulation and control integration | Architecture test + code review; process control |
| R-48 | Sign, epoch, timestamp, or uncertainty-scale mismatch corrupts timing-offset fusion | M | H | Source-minus-local offset seconds and seconds-per-second convention documented; finite validation, timestamp/quality/uncertainty gates, and checklist require sign/epoch calibration review before hardware integration | Unit + simulation; bench calibration required |

## Review triggers

- Any change to arming, triggering, failsafe, or actuator endpoints.
- A new sensor, camera, flight controller, servo, motor controller, RF receiver, or
  watchdog.
- Any change to bearing fusion, track association, perimeter radii/hysteresis, UDP parsing,
  or the passive receive-only/evidence boundary.
- Any change to navigation filter covariance, measurement gates, fault declaration/recovery
  hysteresis, protection-level/dead-reckoning limits, `UNTRUSTED` latch, or read-only source
  boundary.
- Any change to the clock-offset filter covariance, timing measurement gates,
  fault declaration/recovery thresholds, protection-level/holdover limits, `UNTRUSTED`
  latch, or read-only timing-source boundary.
- A new project or simulation/evidence level.
- A field test or new operating environment.
- A reported false positive/false negative.
- A dependency or model upgrade.
