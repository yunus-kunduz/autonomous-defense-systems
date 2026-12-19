# Embedded Autonomy and Passive Sensor Integrity

Research and engineering prototypes for autonomous perception, terminal guidance,
counter-UAS (C-UAS), ground patrol, passive RF perimeter awareness, passive navigation integrity monitoring,
passive timing-integrity/holdover monitoring, passive acoustic-bearing/microphone-channel integrity monitoring,
passive magnetic-heading/magnetometer-channel integrity monitoring, passive
altitude/barometric-channel integrity monitoring, and passive attitude/inertial-channel
integrity monitoring. The repository is organized in two stages: ten independent subsystem
projects under [`stage-1/`](stage-1/README.md) and two integrated vehicle programs under
[`stage-2/`](stage-2/README.md), each with separate hardware, software, and test procedures.

**Project page:** [yunus-kunduz.github.io/embedded-autonomy-systems](https://yunus-kunduz.github.io/embedded-autonomy-systems/)

> **Safety and scope**
>
> These projects are research/education prototypes, not certified or operational weapon
> systems. The UAV project uses an **inert training payload**; do not substitute live
> pyrotechnics or explosives. The helmet launcher uses a compressed CO₂ cartridge and can
> cause serious injury if discharged accidentally. The ground patrol UGV is a
> software/simulation baseline with an unvalidated serial adapter; raise the drive wheels
> and use an independent emergency stop for any powered test. The passive RF perimeter
> project is receive-only with no jamming or effector interface; it is simulation and
> fake-socket only and must not be connected to transmit-capable hardware without
> legal/spectrum review. The navigation integrity monitor is read-only, simulation-only,
> and has no receiver, RF, actuator, or vehicle-control interface; it is not a certified
> navigation or integrity system and must not be used as the sole navigation source. The
> timing-integrity monitor is read-only, simulation-only, and has no PPS/NTP, RF,
> system-clock write, actuator, or control output; it is not a certified timing or
> clock-discipline system. The acoustic-bearing monitor is read-only, simulation-only, and
> has no audio-capture, raw-audio persistence, microphone/array, network, RF, actuator, or
> control interface; it is not a certified acoustic localization, surveillance, or
> targeting system and must never be connected to an effector or control loop. The
> magnetic-heading monitor is read-only, simulation-only, and has no magnetometer driver,
> I2C/SPI bus, field generator/coil, anomaly-targeting, network, RF, actuator, or control
> interface; it is not a certified compass, navigation, anomaly-detection, surveillance, or
> targeting system and must never be connected to field-generation equipment, an effector,
> or a control loop. The altitude-integrity monitor is read-only, simulation-only, and has
> no barometer or pressure-sensor driver, I2C/SPI bus, radar/lidar or GNSS interface,
> terrain database, raw pressure/temperature acquisition, flight-controller, network, RF,
> actuator, or control interface; it is not a certified altimeter, vertical-navigation,
> terrain-awareness, or flight-control system and must never be used as the sole altitude
> source or connected to an autopilot, flight controller, or control loop. The
> attitude-integrity monitor is read-only, simulation-only, and has no IMU, gyroscope,
> accelerometer, or magnetometer driver, I2C/SPI bus, raw inertial-sample acquisition,
> calibration/AHRS fusion, magnetometer/GNSS aiding, flight-controller, network, RF,
> actuator, or control interface; it is not a certified AHRS, attitude-integrity,
> navigation, or flight-control system and must never be used as the sole attitude source
> or connected to inertial hardware, an autopilot, a network, or a control loop. Follow all
> local laws and airspace/radio/privacy rules, use the documented Safe/Arm procedures, and
> never test near people, animals, or property. Hardware results must be validated on a
> bench with propellers/payloads removed and wheels raised before any field test.

---

## Stage 1 projects

| Project | Purpose | Main hardware / stack |
| :--- | :--- | :--- |
| [01 — Autonomous IBVS UAV](stage-1/01-autonomous-ibvs-uav/) | YOLOv8 target detection, MAVLink telemetry, image-based visual servoing (IBVS), terminal dive guidance, and a two-stage inert payload simulator. | Cube Orange+ / ArduPilot, Jetson Orin Nano, Python, OpenCV, pymavlink, Gazebo Harmonic SITL |
| [02 — Helmet C-UAS Net Launcher](stage-1/02-helmet-cuas-net-launcher/) | Helmet-mounted detection of fast incoming drones using a global-shutter camera, looming-effect analysis, and VL53L1X range/time-to-collision gates; triggers a CO₂ net launcher. | Raspberry Pi Zero 2 W, Arducam global-shutter camera, VL53L1X, MG90S servo, Python, OpenCV |
| [03 — Autonomous Ground Patrol UGV](stage-1/03-autonomous-ground-patrol-ugv/) | Differential-drive waypoint patrol with obstacle stop, geofence, battery/tilt/telemetry safety gates, deterministic kinematic simulation, and a serial adapter seam. | Pure Python, pyserial (optional), microcontroller serial link with fused local pose and range; hardware not yet validated |
| [04 — Passive RF Perimeter Fusion Network](stage-1/04-passive-rf-perimeter/) | Receive-only bearing-only sensor fusion, robust multi-sensor triangulation, multi-target tracking, and uncertainty-aware perimeter alerts with no RF transmitter or effector. | Pure Python standard library, deterministic bearing simulation, receive-only UDP gateway seam; RF hardware/field not validated |
| [05 — Navigation Integrity and GNSS Fault-Exclusion Monitor](stage-1/05-navigation-integrity-monitor/) | Read-only planar GNSS/odometry fusion with a bounded Kalman filter, innovation gating, fault exclusion, quarantine/recovery, protection-level monitoring, and latched fail-closed `UNTRUSTED` state. | Pure Python standard library, deterministic GNSS/odometry simulation; no receiver, RF hardware, actuator, or control interface |
| [06 — Passive Timing-Integrity and Holdover Monitor](stage-1/06-passive-timing-integrity-monitor/) | Read-only local timing-offset monitoring with a bounded two-state clock filter, innovation gating, source exclusion, quarantine/recovery, bounded `HOLDOVER` reporting, and latched fail-closed `UNTRUSTED` state. | Pure Python standard library, deterministic PPS/TOD offset simulation; no PPS/NTP, RF hardware, system-clock write, actuator, or control output |
| [07 — Passive Acoustic-Bearing and Microphone-Channel Integrity Monitor](stage-1/07-passive-acoustic-bearing-monitor/) | Read-only planar-wavefront TDOA bearing solving with a robust pair-seeded far-field solver, measurement gating, channel fault declaration/quarantine/recovery, channel health, and latched fail-closed `UNTRUSTED` state. | Pure Python standard library, deterministic TDOA scalar simulation; no audio-capture, raw-audio storage, microphone/array hardware, network, RF, actuator, or control output |
| [08 — Passive Magnetic-Heading and Magnetometer-Channel Integrity Monitor](stage-1/08-passive-magnetic-heading-monitor/) | Read-only planar horizontal-field heading solving with a robust pair-seeded multi-channel solver, measurement gating, channel fault declaration/quarantine/recovery, channel health, and latched fail-closed `UNTRUSTED` state. | Pure Python standard library, deterministic horizontal magnetic-field vector simulation; no magnetometer driver, I2C/SPI, field generation/cancellation, anomaly targeting, network, RF, actuator, or control output |
| [09 — Passive Altitude and Barometric-Channel Integrity Monitor](stage-1/09-passive-altitude-integrity-monitor/) | Read-only local scalar-altitude solving with a robust pair-seeded multi-channel solver, measurement gating, channel fault declaration/quarantine/recovery, channel health, altitude uncertainty/jump limits, and latched fail-closed `UNTRUSTED` state. | Pure Python standard library, deterministic scalar-altitude simulation; no barometer/pressure-sensor driver, I2C/SPI, radar/lidar, GNSS, terrain database, flight-controller, network, RF, actuator, or control output |
| [10 — Passive Attitude and Inertial-Channel Integrity Monitor](stage-1/10-passive-attitude-integrity-monitor/) | Read-only local quaternion-attitude solving with intrinsic Z-Y-X yaw-pitch-roll observations, geodesic residuals, a robust pair-seeded multi-channel solver, measurement gating, channel fault declaration/quarantine/recovery, channel health, attitude uncertainty/jump limits, and latched fail-closed `UNTRUSTED` state. | Pure Python standard library, deterministic quaternion-attitude simulation; no IMU/gyroscope/accelerometer/magnetometer driver, I2C/SPI, raw inertial acquisition, calibration/AHRS fusion, magnetometer/GNSS aiding, flight-controller, network, RF, actuator, or control output |

---

## Stage 2 — Industrial product baselines

Stage 2 starts a new numbered product line under [`stage-2/`](stage-2/README.md) while keeping the Stage 1 projects above unchanged.

| Project | Status | Scope |
| :--- | :--- | :--- |
| [01 — Autonomous Hybrid VTOL Aircraft](stage-2/01-autonomous-aircraft/) | P0–P12 reference baseline complete with external gaps | Unarmed civil/industrial hybrid fixed-wing/VTOL autonomous aircraft; CONOPS, requirements, architecture, flight dynamics, sensors, estimation, GNC/FMS, autonomy/failsafe/HMI, host embedded C11 baseline, MIL/SIL/reduced-order Monte Carlo verification, reference FMEA/FTA/safety case, STRIDE threat model, regulatory-readiness checklist, release manifest, assurance hardening (traceability audit, reference SBOM, host update verifier, host component SIL bridge feasibility), and external-validation readiness (HIL/Iron Bird/flight campaign dossier, target toolchain/coverage/SIL plan, security remediation roadmap, regulatory/partner action tracker, readiness gates — planning only, 0 executed; HIL/Iron Bird/flight cards NOT_EXECUTED; certification, hardware, target secure boot/update, penetration testing, and regulatory approvals remain external actions) |
| [02 — Autonomous Biomimetic Marker Robot](stage-2/02-biomimetic-marker-robot/) | P0–P1 baseline complete; P2–P12 planned | Unarmed civil/industrial hexapod marker robot (20–30 cm, 1–2 kg) that places visible, recoverable, non-hazardous marker stakes or sensor nodes at surveyed, geofenced, operator-approved sites; CONOPS, 36 SYS / 33 SWR / 23 SAF requirements with full traceability, 24-risk register, ADR-0001 scope/safety boundary, ADR-0002 single fail-closed non-pyrotechnic placement gate, V-model gates (SRR/PDR/CDR/TRR/PRR), industrial manufacturing and 3D-printing strategy, toolchain probe, validators and tests. No mine, explosive, pyrotechnic, hidden/injury-causing debris, weapon, effector, targeting, covert placement, or second release path. No CAD/STL, firmware, simulation, HIL, environmental, EMC, or field evidence yet; those are planned for P2–P12 |

Stage 2 / Project 01 is an unarmed civil/industrial baseline. It excludes weapon/effector integration, SMS target data, LAR/fire envelopes, autonomous targeting, combat MUM-T, and firing/activation outputs. P10 release disposition is `REFERENCE_BASELINE_COMPLETE_WITH_EXTERNAL_GAPS`; P11 assurance-hardening disposition is `ASSURANCE_HARDENING_REFERENCE_COMPLETE_WITH_EXTERNAL_GAPS`; P12 external-validation readiness disposition is `EXTERNAL_VALIDATION_READINESS_PACKAGE_COMPLETE_EXECUTION_BLOCKED`. No certification, airworthiness, operational release, hardware completion, target secure update/HSM, full P3–P7-to-C SIL, HIL/Iron Bird/flight execution, penetration test, or regulatory approval is claimed.

Stage 2 / Project 02 is an unarmed civil/industrial marker robot baseline. It excludes mines, explosives, incendiaries, pyrotechnic actuators, hidden or injury-causing metal pieces, camouflage/stealth/covert placement, weapons, effectors, targeting/engagement functions, autonomous placement without human approval, destructive anti-tamper, and any second release path. The payload is restricted to visible, recoverable, non-hazardous marker stakes and sensor nodes released only through the single fail-closed gate in ADR-0002. P0/P1 status is `REQUIREMENTS_BASELINE_COMPLETE`; P2–P12 are planned. No CAD/STL, firmware, simulation, HIL, environmental, EMC, drop, payload-release, endurance, or field evidence exists yet, and no certification, qualification, MIL-STD compliance, or production readiness is claimed.

---

## Repository layout

```text
embedded-autonomy-systems/
├── stage-1/                     # ten independent subsystem projects
│   ├── 01-autonomous-ibvs-uav/
│   │   ├── assets/                  # SITL, Jetson HUD, and Mission Planner screenshots
│   │   ├── config/                  # ArduCopter parameters and fixed SITL settings
│   │   ├── docs/                    # Architecture/math and preflight safety checklist
│   │   ├── hardware/                # Inert payload enclosure (SCAD) and assembly manual
│   │   ├── scripts/                 # Headless Gazebo, ArduPilot SITL, and run/metrics helpers
│   │   ├── scenarios/               # Synthetic replay fixtures (not field data)
│   │   ├── src/
│   │   │   ├── ibvs_uav/core/       # Pure geometry, guidance, payload, mission state
│   │   │   ├── ibvs_uav/runtime/    # Clock, config, events, supervisor, runtime session
│   │   │   ├── ibvs_uav/adapters.py # Telemetry/payload protocols and fakes
│   │   │   ├── ibvs_uav/hardware_io.py # MAVLink and OpenCV adapters
│   │   │   ├── ibvs_uav/metrics.py  # Strict JSONL event-log summary helper
│   │   │   ├── ibvs_uav/scenario.py # Deterministic mission scenario harness
│   │   │   ├── sim_ibvs_strike.py
│   │   │   └── hardware_ibvs_strike.py
│   │   ├── tests/                   # Core, replay, runtime, scenario, property, architecture tests
│   │   ├── pyproject.toml
│   │   └── README.md
│   ├── 02-helmet-cuas-net-launcher/
│   │   ├── assets/                  # Detector HUD and trigger-terminal screenshots
│   │   ├── hardware/                # Launcher enclosure (SCAD) and assembly manual
│   │   ├── scenarios/               # Synthetic replay fixtures (not field data)
│   │   ├── src/
│   │   │   ├── helmet_cuas/core/    # Pure looming, distance, trigger, launcher state
│   │   │   ├── helmet_cuas/runtime/ # Clock, config, events, supervisor, runtime session
│   │   │   ├── helmet_cuas/adapters.py  # Frame/range/launcher protocols and fakes
│   │   │   ├── helmet_cuas/hardware_io.py # OpenCV, VL53L1X, and GPIO servo adapters
│   │   │   ├── helmet_cuas/scenario.py  # Deterministic intercept harness
│   │   │   └── helmet_cuas_detector.py
│   │   ├── tests/                   # Core, replay, runtime, scenario, property, architecture tests
│   │   ├── pyproject.toml
│   │   └── README.md
│   ├── 03-autonomous-ground-patrol-ugv/
│   │   ├── docs/                    # Bench bring-up and safety checklist
│   │   ├── src/
│   │   │   ├── patrol_ugv/core/     # Pure kinematics, guidance, route, geofence, obstacle, safety, mission
│   │   │   ├── patrol_ugv/runtime/  # Clock, config, events, supervisor, runtime session
│   │   │   ├── patrol_ugv/adapters.py    # RoverPlant protocol, scripted and kinematic plants
│   │   │   ├── patrol_ugv/hardware_io.py # Optional pyserial rover adapter
│   │   │   ├── patrol_ugv/scenario.py    # Closed-loop patrol scenario and event logging
│   │   │   ├── sim_patrol.py             # Dependency-free kinematic simulation
│   │   │   └── hardware_patrol.py        # Serial entry point (fake-tested only)
│   │   ├── tests/                   # Core, runtime, scenario, simulation, hardware, property tests
│   │   ├── pyproject.toml
│   │   └── README.md
│   ├── 04-passive-rf-perimeter/
│   │   ├── docs/                    # Receive-only bring-up and safety checklist
│   │   ├── src/
│   │   │   ├── rf_perimeter/core/   # Geometry, measurement gate, triangulation, tracker, perimeter
│   │   │   ├── rf_perimeter/runtime/ # Clock, config, events, supervisor, runtime session
│   │   │   ├── rf_perimeter/adapters.py    # SensorFeed protocol and deterministic RF environment
│   │   │   ├── rf_perimeter/network_io.py  # Receive-only stdlib UDP gateway adapter
│   │   │   ├── rf_perimeter/scenario.py    # Passive perimeter watch loop and event logging
│   │   │   ├── sim_perimeter.py            # Dependency-free bearing simulation
│   │   │   └── gateway_perimeter.py        # Receive-only UDP entry point (fake-tested only)
│   │   ├── tests/                   # Core, tracker, perimeter, runtime, UDP, simulation, property tests
│   │   ├── pyproject.toml
│   │   └── README.md
│   ├── 05-navigation-integrity-monitor/
│   │   ├── docs/                    # Passive bring-up and evidence-boundary checklist
│   │   ├── src/
│   │   │   ├── nav_integrity/core/       # Geometry, measurement gate, Kalman filter, integrity monitor
│   │   │   ├── nav_integrity/runtime/    # Clock, config, events, supervisor, runtime session
│   │   │   ├── nav_integrity/adapters.py # Read-only sensor protocol and GNSS/odometry simulation
│   │   │   ├── nav_integrity/scenario.py # Finite monitor loop and event logging
│   │   │   └── sim_nav_integrity.py      # Dependency-free navigation simulation entry point
│   │   ├── tests/                   # Core, scenario, simulation, runtime, property tests
│   │   ├── pyproject.toml
│   │   └── README.md
│   ├── 06-passive-timing-integrity-monitor/
│   │   ├── docs/                    # Passive timing bring-up and evidence-boundary checklist
│   │   ├── src/
│   │   │   ├── timing_integrity/core/       # Clock math, measurement gate, clock filter, integrity monitor
│   │   │   ├── timing_integrity/runtime/    # Clock, config, events, supervisor, runtime session
│   │   │   ├── timing_integrity/adapters.py # Read-only timing protocol and PPS/TOD offset simulation
│   │   │   ├── timing_integrity/scenario.py # Finite holdover/trust loop and event logging
│   │   │   └── sim_timing_integrity.py      # Dependency-free timing simulation entry point
│   │   ├── tests/                   # Core, scenario, simulation, runtime, property tests
│   │   ├── pyproject.toml
│   │   └── README.md
│   ├── 07-passive-acoustic-bearing-monitor/
│   │   ├── docs/                    # Passive acoustic bring-up and evidence-boundary checklist
│   │   ├── src/
│   │   │   ├── acoustic_bearing/core/       # Clock math, planar array geometry/solver, measurement gate, integrity monitor
│   │   │   ├── acoustic_bearing/runtime/    # Clock, config, events, supervisor, runtime session
│   │   │   ├── acoustic_bearing/adapters.py # Read-only TDOA protocol and deterministic planar-wavefront simulation
│   │   │   ├── acoustic_bearing/scenario.py # Finite acoustic-bearing watch loop and event logging
│   │   │   └── sim_acoustic_bearing.py      # Dependency-free acoustic simulation entry point
│   │   ├── tests/                   # Core, scenario, simulation, runtime, property tests
│   │   ├── pyproject.toml
│   │   └── README.md
│   ├── 08-passive-magnetic-heading-monitor/
│   │   ├── docs/                    # Passive magnetic bring-up and evidence-boundary checklist
│   │   ├── src/
│   │   │   ├── magnetic_heading/core/       # Clock math, horizontal-field geometry/solver, measurement gate, integrity monitor
│   │   │   ├── magnetic_heading/runtime/    # Clock, config, events, supervisor, runtime session
│   │   │   ├── magnetic_heading/adapters.py # Read-only field-vector protocol and deterministic horizontal-field simulation
│   │   │   ├── magnetic_heading/scenario.py # Finite magnetic-heading watch loop and event logging
│   │   │   └── sim_magnetic_heading.py      # Dependency-free magnetic-heading simulation entry point
│   │   ├── tests/                   # Core, scenario, simulation, runtime, property tests
│   │   ├── pyproject.toml
│   │   └── README.md
│   ├── 09-passive-altitude-integrity-monitor/
│   │   ├── docs/                    # Passive altitude bring-up and evidence-boundary checklist
│   │   ├── src/
│   │   │   ├── altitude_integrity/core/       # Clock math, vertical helpers/solver, measurement gate, integrity monitor
│   │   │   ├── altitude_integrity/runtime/    # Clock, config, events, supervisor, runtime session
│   │   │   ├── altitude_integrity/adapters.py # Read-only altitude protocol and deterministic scalar-altitude simulation
│   │   │   ├── altitude_integrity/scenario.py # Finite altitude-integrity watch loop and event logging
│   │   │   └── sim_altitude_integrity.py      # Dependency-free altitude simulation entry point
│   │   ├── tests/                   # Core, scenario, simulation, runtime, property tests
│   │   ├── pyproject.toml
│   │   └── README.md
│   ├── 10-passive-attitude-integrity-monitor/
│   │   ├── docs/                    # Passive attitude bring-up and evidence-boundary checklist
│   │   ├── src/
│   │   │   ├── attitude_integrity/core/       # Clock math, quaternion attitude solver, measurement gate, integrity monitor
│   │   │   ├── attitude_integrity/runtime/    # Clock, config, events, supervisor, runtime session
│   │   │   ├── attitude_integrity/adapters.py # Read-only attitude protocol and deterministic Euler-attitude simulation
│   │   │   ├── attitude_integrity/scenario.py # Finite attitude-integrity watch loop and event logging
│   │   │   └── sim_attitude_integrity.py      # Dependency-free attitude simulation entry point
│   │   ├── tests/                   # Core, scenario, simulation, runtime, property tests
│   │   ├── pyproject.toml
│   │   └── README.md
├── stage-2/                     # integrated vehicle programs (see stage-2/README.md)
├── docs/                        # Requirements, architecture, validation, risks, ADR, Pages
├── .github/workflows/ci.yml     # Lint, type check, coverage tests, package builds
├── CITATION.cff                 # Citation metadata (also shown in GitHub "Cite this repository")
├── LICENSE                      # MIT License
├── ROADMAP.md
├── CHANGELOG.md
└── README.md                    # This file
```

---

## Quick start

### 1. Autonomous IBVS UAV (SITL)

Prerequisites: Ubuntu 22.04 (native or WSL2), ArduPilot SITL, Gazebo Harmonic, and Python 3.10+.

```bash
cd stage-1/01-autonomous-ibvs-uav
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[sim]"
```

Then follow the three-terminal procedure in
[stage-1/01-autonomous-ibvs-uav/README.md](stage-1/01-autonomous-ibvs-uav/README.md):

1. Start the headless Gazebo physics server with `scripts/start_headless_sim.sh`.
2. Start ArduCopter SITL with `scripts/start_ardupilot_sitl.sh`.
3. Run `scripts/run_ibvs_sitl.sh`, which records a manifest, JSONL events, and a metrics
   summary under `logs/sitl/<run-id>/`.

Use `--dry-run` on each helper to inspect the command and manifest paths without starting
processes. The helpers are dry-run tested; no live SITL result is claimed for the
runtime-wired revision.

Hardware deployment uses `src/hardware_ibvs_strike.py`; read the
[preflight and safety checklist](stage-1/01-autonomous-ibvs-uav/docs/preflight_and_safety_checklist.md)
before connecting a flight battery or camera.

### 2. Helmet C-UAS Net Launcher

Desktop test (no Raspberry Pi hardware required):

```bash
cd stage-1/02-helmet-cuas-net-launcher
python3 -m pip install -e ".[hardware]"
python3 src/helmet_cuas_detector.py
```

Raspberry Pi deployment:

```bash
cd stage-1/02-helmet-cuas-net-launcher
python3 -m pip install -e ".[hardware]"
python3 src/helmet_cuas_detector.py
```

Before any powered test, remove the CO₂ cartridge and set the side-rail Safe/Arm switch
to **OFF**. See [stage-1/02-helmet-cuas-net-launcher/README.md](stage-1/02-helmet-cuas-net-launcher/README.md)
for the trigger logic, weight distribution, and hardware notes.

### 3. Autonomous Ground Patrol UGV (simulation)

The UGV package and simulation have no third-party runtime dependencies:

```bash
cd stage-1/03-autonomous-ground-patrol-ugv
python3 -m pip install -e ".[dev]"
python3 src/sim_patrol.py --steps 800
```

Use `--output summary.json` and `PATROL_EVENT_LOG=events.jsonl` to record a simulation
summary and JSONL events. Fault-injection flags such as `--battery-v 10.0`,
`--tilt-rad 0.9`, `--range-m 0.3`, and `--no-range` stop before any motor command and exit
non-zero. This is pure kinematic simulation evidence (`sim`), not hardware, bench, or field
validation. The optional serial entry point is documented in
[stage-1/03-autonomous-ground-patrol-ugv/README.md](stage-1/03-autonomous-ground-patrol-ugv/README.md); read
the [bring-up checklist](stage-1/03-autonomous-ground-patrol-ugv/docs/bringup_and_safety_checklist.md)
before connecting a motor driver or battery.

### 4. Passive RF Perimeter Fusion Network (simulation)

The passive RF package, simulation, and UDP gateway use only the Python standard library:

```bash
cd stage-1/04-passive-rf-perimeter
python3 -m pip install -e ".[dev]"
python3 src/sim_perimeter.py --steps 80
```

Use `--output summary.json` and `RFPERIM_EVENT_LOG=events.jsonl` to record a simulation
summary and JSONL events. `--stale-measurements`, `--future-measurements`, and sensor
outages demonstrate fail-closed rejection with no tracks or alerts. This is passive
bearing-only simulation evidence (`sim`), not RF hardware, bench, or field validation. The
receive-only UDP gateway has no transmitter or effector interface and is tested only with
fake sockets; read the
[bring-up checklist](stage-1/04-passive-rf-perimeter/docs/bringup_and_safety_checklist.md) before
connecting real receivers or network interfaces.

### 5. Navigation Integrity and GNSS Fault-Exclusion Monitor (simulation)

The navigation monitor package and simulation use only the Python standard library:

```bash
cd stage-1/05-navigation-integrity-monitor
python3 -m pip install -e ".[dev]"
python3 src/sim_nav_integrity.py --steps 80
```

The default deterministic run injects a GNSS step fault at step 25, reports exclusion and
quarantine, recovers after consistent measurements, and finishes `NOMINAL`. Use
`--output summary.json` and `NAVINT_EVENT_LOG=events.jsonl` to record a summary and JSONL
events. Stale/future/outage flags and long sensor outages must fail closed with a non-zero
exit, and a covariance violation latches `UNTRUSTED`. This is passive planar
GNSS/odometry simulation evidence (`sim`) only: no receiver, antenna, RF, odometry
hardware, bench, field, or flight validation exists. The monitor is read-only with no
actuator, network, or control-command interface; read the
[bring-up and evidence-boundary checklist](stage-1/05-navigation-integrity-monitor/docs/bringup_and_evidence_boundary.md)
before considering any real source integration.

### 6. Passive Timing-Integrity and Holdover Monitor (simulation)

The timing monitor package and simulation use only the Python standard library:

```bash
cd stage-1/06-passive-timing-integrity-monitor
python3 -m pip install -e ".[dev]"
python3 src/sim_timing_integrity.py --steps 80
```

The default deterministic run injects a primary-reference offset step fault at step 25,
reports exclusion and quarantine, enters `HOLDOVER`, recovers after consistent
observations, and finishes `LOCKED`. Use `--output summary.json` and
`TIMINGINT_EVENT_LOG=events.jsonl` to record a summary and JSONL events. Stale/future flags
and long reference or combined outages fail closed with a non-zero exit; covariance or
holdover-horizon violations latch `UNTRUSTED`. This is simulated timing-offset evidence
(`sim`) only: no PPS/GNSS timing receiver, NTP/PTP network capture, oscillator, RF,
system-clock write, bench, or field validation exists. The monitor is read-only with no
system-clock, network, or actuator/control interface; read the
[bring-up and evidence-boundary checklist](stage-1/06-passive-timing-integrity-monitor/docs/bringup_and_evidence_boundary.md)
before considering any real timing-source integration.

### 7. Passive Acoustic-Bearing and Microphone-Channel Integrity Monitor (simulation)

The acoustic-bearing package and simulation use only the Python standard library:

```bash
cd stage-1/07-passive-acoustic-bearing-monitor
python3 -m pip install -e ".[dev]"
python3 src/sim_acoustic_bearing.py --steps 100
```

The default deterministic planar-wavefront simulation injects a `MIC2` TDOA step bias at
step 25, reports channel fault declaration and quarantine, recovers after consistent
observations, and finishes `COMPLETE`/`MONITORING`. Use `--output summary.json` and
`ACOUSTIC_EVENT_LOG=events.jsonl` to record a summary and JSONL events. Stale/future flags,
persistent channel faults, tight bearing-jump limits, and tight uncertainty limits fail
closed with a non-zero exit; uncertainty/jump/solver violations latch `UNTRUSTED`. This is
simulated TDOA scalar evidence (`sim`) only: no audio capture, waveform processing,
microphone/acoustic-array hardware, RF, bench, field, or localization validation exists. The
monitor is read-only with no raw-audio, network, or actuator/control interface; read the
[bring-up and evidence-boundary checklist](stage-1/07-passive-acoustic-bearing-monitor/docs/bringup_and_evidence_boundary.md)
before considering any real acoustic-array or TDOA-source integration.

### 8. Passive Magnetic-Heading and Magnetometer-Channel Integrity Monitor (simulation)

The magnetic-heading package and simulation use only the Python standard library:

```bash
cd stage-1/08-passive-magnetic-heading-monitor
python3 -m pip install -e ".[dev]"
python3 src/sim_magnetic_heading.py --steps 100
```

The default deterministic horizontal-field simulation injects a `MAG2` vector step bias at
step 25, reports channel fault declaration and quarantine, recovers after consistent
observations, and finishes `COMPLETE`/`MONITORING`. Use `--output summary.json` and
`MAGNETIC_EVENT_LOG=events.jsonl` to record a summary and JSONL events. Stale/future flags,
persistent channel faults, tight heading-jump limits, and tight heading-uncertainty limits
fail closed with a non-zero exit; uncertainty/jump/solver violations latch `UNTRUSTED`. This
is simulated horizontal-field vector evidence (`sim`) only: no magnetometer hardware,
sensor calibration, hard/soft-iron or tilt modeling, magnetic-field generation/cancellation,
anomaly detection, RF, bench, field, or navigation validation exists. The monitor is
read-only with no magnetometer-driver, field-generation, network, or actuator/control
interface; read the
[bring-up and evidence-boundary checklist](stage-1/08-passive-magnetic-heading-monitor/docs/bringup_and_evidence_boundary.md)
before considering any real magnetometer-channel or field-vector source integration.

### 9. Passive Altitude and Barometric-Channel Integrity Monitor (simulation)

The altitude-integrity package and simulation use only the Python standard library:

```bash
cd stage-1/09-passive-altitude-integrity-monitor
python3 -m pip install -e ".[dev]"
python3 src/sim_altitude_integrity.py --steps 100
```

The default deterministic scalar-altitude simulation injects a `BAR2` +18 m step bias at
step 25, reports channel fault declaration and quarantine, recovers after consistent
observations, and finishes `COMPLETE`/`MONITORING`. Use `--output summary.json` and
`ALTITUDE_EVENT_LOG=events.jsonl` to record a summary and JSONL events. Stale/future flags,
persistent channel faults, tight altitude-jump limits, and tight altitude-uncertainty
limits fail closed with a non-zero exit; uncertainty/jump/solver violations latch
`UNTRUSTED`. This is simulated scalar-altitude evidence (`sim`) only: no barometer or
pressure-sensor hardware, pressure-to-altitude conversion, temperature compensation,
sensor calibration, radar/lidar, GNSS, terrain, RF, bench, field, or certified
vertical-navigation validation exists. The monitor is read-only with no barometer-driver,
flight-controller, network, or actuator/control interface; read the
[bring-up and evidence-boundary checklist](stage-1/09-passive-altitude-integrity-monitor/docs/bringup_and_evidence_boundary.md)
before considering any real altitude-channel or barometric source integration.

### 10. Passive Attitude and Inertial-Channel Integrity Monitor (simulation)

The attitude-integrity package and simulation use only the Python standard library:

```bash
cd stage-1/10-passive-attitude-integrity-monitor
python3 -m pip install -e ".[dev]"
python3 src/sim_attitude_integrity.py --steps 100
```

The default deterministic attitude simulation injects an `IMU2` +0.45 rad yaw step bias at
step 25, reports channel fault declaration and quarantine, recovers after consistent
observations, and finishes `COMPLETE`/`MONITORING` (387 accepted, 13 rejected out of 400,
with final orientation error about 0.0036 rad against simulated truth). Use
`--output summary.json` and `ATTITUDE_EVENT_LOG=events.jsonl` to record a summary and JSONL
events. Stale/future flags, persistent channel faults, tight attitude-jump limits, and tight
attitude-uncertainty limits fail closed with a non-zero exit; uncertainty/jump/solver
violations latch `UNTRUSTED`. This is simulated quaternion-attitude evidence (`sim`) only:
no IMU, gyroscope, accelerometer, or magnetometer hardware, raw inertial acquisition, gyro
integration, calibration/AHRS fusion, magnetometer/GNSS aiding, inertial bench, field, or
certified attitude/navigation validation exists. The monitor is read-only with no
IMU-driver, flight-controller, network, or actuator/control interface; read the
[bring-up and evidence-boundary checklist](stage-1/10-passive-attitude-integrity-monitor/docs/bringup_and_evidence_boundary.md)
before considering any real attitude-channel or inertial source integration.

---

## Documentation

- [System requirements and acceptance criteria](docs/requirements.md)
- [Architecture and safety invariants](docs/architecture.md)
- [Validation and evidence plan](docs/validation_plan.md)
- [Risk register](docs/risk_register.md)
- [FMEA](docs/fmea.md)
- [Architecture decision record](docs/adr/0001-modular-architecture.md),
  [UGV decision record](docs/adr/0002-ugv-safety-architecture.md),
  [passive RF decision record](docs/adr/0003-passive-rf-safety-architecture.md), and
  [navigation integrity decision record](docs/adr/0004-navigation-integrity-safety-architecture.md),
  [timing integrity decision record](docs/adr/0005-timing-integrity-safety-architecture.md),
  [acoustic-bearing decision record](docs/adr/0006-acoustic-bearing-safety-architecture.md),
  [magnetic-heading decision record](docs/adr/0007-magnetic-heading-safety-architecture.md),
  [altitude-integrity decision record](docs/adr/0008-altitude-integrity-safety-architecture.md), and
  [attitude-integrity decision record](docs/adr/0009-attitude-integrity-safety-architecture.md)
- [Hardware calibration and BOM practice](docs/hardware/calibration_and_bom.md)
- [Model/replay evaluation protocol](docs/ml/evaluation_protocol.md)
- [Roadmap](ROADMAP.md) and [changelog](CHANGELOG.md)
- [IBVS architecture and control math](stage-1/01-autonomous-ibvs-uav/docs/architecture_and_math.md)
- [UAV preflight and safety checklist](stage-1/01-autonomous-ibvs-uav/docs/preflight_and_safety_checklist.md)
- [UAV assembly and wiring manual](stage-1/01-autonomous-ibvs-uav/hardware/Otonom_IHA_Baglanti_Semasi_ve_Montaj_Kilavuzu.docx)
- [Helmet launcher assembly and wiring manual](stage-1/02-helmet-cuas-net-launcher/hardware/Kask_Ustu_Anti_Drone_Baglanti_Semasi_ve_Montaj_Kilavuzu.docx)
- [Ground patrol UGV README](stage-1/03-autonomous-ground-patrol-ugv/README.md) and
  [bring-up and safety checklist](stage-1/03-autonomous-ground-patrol-ugv/docs/bringup_and_safety_checklist.md)
- [Passive RF perimeter README](stage-1/04-passive-rf-perimeter/README.md) and
  [receive-only bring-up and safety checklist](stage-1/04-passive-rf-perimeter/docs/bringup_and_safety_checklist.md)
- [Navigation integrity monitor README](stage-1/05-navigation-integrity-monitor/README.md) and
  [passive bring-up and evidence-boundary checklist](stage-1/05-navigation-integrity-monitor/docs/bringup_and_evidence_boundary.md)
- [Timing integrity monitor README](stage-1/06-passive-timing-integrity-monitor/README.md) and
  [passive timing bring-up and evidence-boundary checklist](stage-1/06-passive-timing-integrity-monitor/docs/bringup_and_evidence_boundary.md)
- [Acoustic-bearing monitor README](stage-1/07-passive-acoustic-bearing-monitor/README.md) and
  [passive acoustic bring-up and evidence-boundary checklist](stage-1/07-passive-acoustic-bearing-monitor/docs/bringup_and_evidence_boundary.md)
- [Magnetic-heading monitor README](stage-1/08-passive-magnetic-heading-monitor/README.md) and
  [passive magnetic bring-up and evidence-boundary checklist](stage-1/08-passive-magnetic-heading-monitor/docs/bringup_and_evidence_boundary.md)
- [Altitude-integrity monitor README](stage-1/09-passive-altitude-integrity-monitor/README.md) and
  [passive altitude bring-up and evidence-boundary checklist](stage-1/09-passive-altitude-integrity-monitor/docs/bringup_and_evidence_boundary.md)
- [Attitude-integrity monitor README](stage-1/10-passive-attitude-integrity-monitor/README.md) and
  [passive attitude bring-up and evidence-boundary checklist](stage-1/10-passive-attitude-integrity-monitor/docs/bringup_and_evidence_boundary.md)
- [ArduCopter parameter set](stage-1/01-autonomous-ibvs-uav/config/cube_orange_plus_kamikaze.param)

---

## Development and quality gates

The safety-relevant logic is split into pure Python `core` packages so it can be tested
without a camera, flight controller, Raspberry Pi, or motor controller.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e "stage-1/01-autonomous-ibvs-uav[dev]" \
                      -e "stage-1/02-helmet-cuas-net-launcher[dev]" \
                      -e "stage-1/03-autonomous-ground-patrol-ugv[dev]" \
                      -e "stage-1/04-passive-rf-perimeter[dev]" \
                      -e "stage-1/05-navigation-integrity-monitor[dev]" \
                      -e "stage-1/06-passive-timing-integrity-monitor[dev]" \
                      -e "stage-1/07-passive-acoustic-bearing-monitor[dev]" \
                      -e "stage-1/08-passive-magnetic-heading-monitor[dev]" \
                      -e "stage-1/09-passive-altitude-integrity-monitor[dev]" \
                      -e "stage-1/10-passive-attitude-integrity-monitor[dev]"
make check          # Ruff + strict mypy + coverage-gated tests
make mutation       # optional manual mutation run (install [dev,mutation] extras)
```

CI runs the same checks on Python 3.10, 3.11, and 3.12, builds all ten distributions,
smoke-installs each wheel, and checks package metadata with `twine check`. Application
dependencies are optional extras (`.[sim]`, `.[hardware]`) and are not needed for the core
unit tests. Property-based tests use Hypothesis; coverage is enforced at 90% for each
package. The current suite has 2091 tests (Project 01: 98, Project 02: 90, Project 03: 92,
Project 04: 110, Project 05: 188, Project 06: 265, Project 07: 302, Project 08: 328,
Project 09: 298, Project 10: 320), with 100.00% statement coverage for Project 01, 99.90%
for Project 02, 99.76% for Project 03, 97.92% for Project 04, 99.11% for Project 05, 99.87%
for Project 06, 98.84% for Project 07, 99.15% for Project 08, 99.33% for Project 09, and
99.95% for Project 10.
Mutation testing is configured for the
safety-critical modules but is a manual review aid, not a CI gate; see the
[validation plan](docs/validation_plan.md#21-mutation-testing).

Runtime support lives in `src/<package>/runtime/`:

- `clock.py` — production and deterministic fake clocks.
- `config.py` — validated run metadata and stable config fingerprints.
- `events.py` — versioned JSONL events for evidence and replay logs.
- `supervisor.py` — heartbeat/stale-data supervisor with sticky faults.
- `session.py` — code-revision/evidence gate and optional JSONL sink bootstrap.

The adapter modules (`src/<package>/adapters.py`) define small telemetry/frame/range/
actuator/sensor-feed protocols plus deterministic fakes. `hardware_io.py` provides concrete
MAVLink, OpenCV, VL53L1X, GPIO-servo, and pyserial rover adapters with fake-friendly seams;
Project 04 uses `network_io.py` for a receive-only stdlib UDP gateway seam. Project 05's
adapters define a read-only navigation sensor source plus a deterministic simulated
GNSS/odometry environment; it has no hardware, network, or actuator adapter. Project 06's
adapters define a read-only timing-offset source plus a deterministic simulated PPS/TOD
environment; it has no PPS/NTP, system-clock write, hardware, network, or actuator adapter.
Project 07's adapters define a read-only TDOA observation source plus a deterministic
simulated planar-wavefront environment; it has no audio-capture, raw-audio persistence,
microphone/array, hardware, network, or actuator adapter. Project 08's adapters define a
read-only horizontal-field vector source plus a deterministic simulated magnetic environment;
it has no magnetometer-driver, I2C/SPI, field-generation/cancellation, anomaly-targeting,
hardware, network, or actuator adapter. Project 09's adapters define a read-only altitude
observation source plus a deterministic simulated scalar-altitude environment; it has no
barometer/pressure-sensor driver, I2C/SPI, radar/lidar, GNSS, terrain, flight-controller,
hardware, network, or actuator adapter. Project 10's adapters define a read-only attitude
observation source plus a deterministic simulated Euler-attitude environment; it has no
IMU/gyroscope/accelerometer/magnetometer driver, I2C/SPI, raw inertial acquisition,
calibration/AHRS fusion, magnetometer/GNSS aiding, flight-controller, hardware, network, or
actuator adapter. The scenario modules
(`scenario.py`) drive the existing core through the supervisor and JSONL event log for
finite test sequences.

The SITL, hardware, detector, UGV, passive RF, navigation-sim, timing-sim, acoustic-sim,
magnetic-sim, altitude-sim, and attitude-sim entry points create a `RuntimeSession`, verify
the code revision before opening hardware, a socket, a microphone/magnetometer/barometer/IMU,
or starting the monitor, heartbeat/check the supervisor around processing, emit
derived-metric events, and retain their `try/finally` shutdown paths. Set
`IBVS_CODE_REVISION`, `HELMET_CODE_REVISION`, `PATROL_CODE_REVISION`,
`RFPERIM_CODE_REVISION`, `NAVINT_CODE_REVISION`, `TIMINGINT_CODE_REVISION`,
`ACOUSTIC_CODE_REVISION`, `MAGNETIC_CODE_REVISION`, `ALTITUDE_CODE_REVISION`, or
`ATTITUDE_CODE_REVISION` when running outside a git checkout. Set `IBVS_EVENT_LOG`,
`HELMET_EVENT_LOG`, `PATROL_EVENT_LOG`, `RFPERIM_EVENT_LOG`, `NAVINT_EVENT_LOG`,
`TIMINGINT_EVENT_LOG`, `ACOUSTIC_EVENT_LOG`, `MAGNETIC_EVENT_LOG`,
`ALTITUDE_EVENT_LOG`, or `ATTITUDE_EVENT_LOG` to append one JSON object per line to a file;
otherwise events remain in-memory. This wiring is software integration only and has not been
revalidated on SITL, bench, microphone/acoustic hardware, magnetometer/magnetic-bench,
barometer/barometric-bench, IMU/inertial-sensor hardware, or hardware.

The synthetic CSV files under the Project 01/02 `scenarios/` directories are regression fixtures,
not recorded flight, camera, ToF, or field data. Offline replay commands are available after
installing the development extras:

```bash
ibvs-replay telemetry.csv --target-north 70 --target-east 25
helmet-cuas-replay replay.csv
```

The replay and scenario harnesses use the same pure core as the live entry points; they do
not replace SITL, bench, or hardware validation. Project 03 additionally ships a
dependency-free kinematic simulation (`patrol-ugv-sim` / `src/sim_patrol.py`) with
deterministic events and fault-injection flags. Project 04 ships a deterministic
bearing-only RF perimeter simulation (`rf-perimeter-sim` / `src/sim_perimeter.py`) and a
receive-only UDP gateway (`rf-perimeter-gateway` / `src/gateway_perimeter.py`, fake-tested
only). Project 05 ships a deterministic planar GNSS/odometry integrity simulation
(`nav-integrity-sim` / `src/sim_nav_integrity.py`) with calibrated chi-square gating, fault
declaration, quarantine/recovery, and fail-closed latched `UNTRUSTED` behavior. Project 06
ships a deterministic timing-offset/holdover simulation (`timing-integrity-sim` /
`src/sim_timing_integrity.py`) with scalar chi-square gating, fault declaration,
quarantine/recovery, bounded holdover reporting, and latched `UNTRUSTED` behavior. Project
07 ships a deterministic planar-wavefront TDOA acoustic-bearing simulation
(`acoustic-bearing-sim` / `src/sim_acoustic_bearing.py`) with robust pair-seeded far-field
solving, TDOA measurement gating, channel fault declaration/quarantine/recovery, and
latched `UNTRUSTED` behavior, without audio capture. Project 08 ships a deterministic
horizontal-field magnetic-heading simulation (`magnetic-heading-sim` /
`src/sim_magnetic_heading.py`) with robust pair-seeded heading solving, field-vector
measurement gating, channel fault declaration/quarantine/recovery, and latched `UNTRUSTED`
behavior, without magnetometer hardware access or field generation. Project 09 ships a
deterministic scalar-altitude integrity simulation (`altitude-integrity-sim` /
`src/sim_altitude_integrity.py`) with robust pair-seeded altitude solving, altitude
measurement gating, channel fault declaration/quarantine/recovery, altitude
uncertainty/jump latches, and fail-closed `UNTRUSTED` behavior, without barometer hardware
access, pressure conversion, flight-controller integration, or raw pressure persistence.
Project 10 ships a deterministic quaternion-attitude integrity simulation
(`attitude-integrity-sim` / `src/sim_attitude_integrity.py`) with intrinsic Z-Y-X
yaw-pitch-roll observations, geodesic quaternion residuals, robust pair-seeded attitude
solving, attitude measurement gating, channel fault declaration/quarantine/recovery,
attitude uncertainty/jump latches, and fail-closed `UNTRUSTED` behavior, without IMU,
gyroscope, accelerometer, or magnetometer hardware access, raw inertial acquisition, gyro
integration, calibration/AHRS fusion, flight-controller integration, or raw inertial
persistence. No fixture or simulation output in this repository is presented as recorded
sensor, GNSS, timing, acoustic/audio, magnetometer/magnetic-field, barometric-altitude,
IMU/inertial/attitude, RF, flight, bench, or field evidence.

### Safety evidence levels

- **Automated:** geometry, command clamps, payload policy, state transitions, looming,
  freshness, trigger gates, drive limits, route/dwell, obstacle hysteresis, geofence, UGV
  safety-gate ordering, bearing geometry, measurement gating, robust triangulation,
  outlier rejection, track lifecycle, ghost-support scoring, uncertainty-aware perimeter
  alerting, planar filtering, innovation/Mahalanobis gating, fault quarantine/recovery,
  protection-level limits, latched `UNTRUSTED` behavior, clock-offset filtering, holdover
  reporting, timing-source exclusion, planar TDOA array geometry, robust pair-seeded
  bearing solving, channel fault quarantine/recovery, bearing uncertainty/jump limits,
  acoustic channel health, horizontal-field geometry, robust multi-channel heading solving,
  magnetic measurement gating, magnetic channel fault quarantine/recovery, heading
  uncertainty/jump limits, altitude scalar kinematics, robust multi-channel altitude
  solving, altitude measurement gating, altitude channel fault quarantine/recovery,
  altitude uncertainty/jump limits, quaternion/Euler attitude conversions, geodesic
  quaternion residuals, robust pair-seeded multi-channel attitude solving, attitude
  measurement gating, attitude channel fault quarantine/recovery, and attitude
  uncertainty/jump limits.
- **Simulation / SITL / desktop replay:** integration behavior only; not flight, driving,
  RF, GNSS/PPS/NTP timing receiver, microphone/acoustic-array/audio,
  magnetometer/magnetic-bench, barometer/barometric-bench, IMU/gyroscope/accelerometer/
  inertial-sensor, or field validation.
- **Bench required:** camera/ToF calibration, servo endpoints, Safe/Arm switch, payload
  output, power, motor direction, wheel speed, range sensor, battery/tilt scaling,
  independent stop/watchdog behavior, RF antenna/bearing calibration, receiver timing,
  sensor-network security, GNSS/odometry coordinate and timing calibration, passive
  navigation-source timing, timing-source sign/epoch and uncertainty calibration, oscillator
  holdover behavior, acoustic-array coordinate/sign/TDOA calibration, microphone-channel
  timing/uncertainty characterization, privacy/legal review for any acoustic setup,
  magnetometer channel alignment/axis/sign/unit/declination calibration, hard/soft-iron and
  tilt characterization, safety/privacy/legal/hardware review for any magnetic setup,
  barometer/pressure-sensor integration and pressure-to-altitude calibration, reference
  height/unit/temperature/lag characterization, safety/privacy/legal/hardware review for
  any barometric setup, attitude frame/Euler/quaternion convention and axis/sign/unit
  alignment, inertial-channel calibration/noise/bias/latency characterization, recovery
  cadence versus per-scan motion verification, and safety/privacy/legal/hardware review for
  any inertial setup.
- **Not claimed:** flight-qualified, injury-safe, or operational performance.

See [the validation plan](docs/validation_plan.md) for the full matrix.

---

## Verification status and limitations

- Core safety logic has unit, property-based, and fault-injection tests plus CI coverage
  gates in all ten projects; this is not a substitute for hardware validation. Mutation
  testing is configured for the safety-critical modules; local baselines are recorded for
  the newer projects (Project 03: 645/854 killed, 75.5%; Project 04: 1632/2200 killed,
  74.2%; Project 05: 1777/2061 killed, 86.2%; Project 06: 1732/1872 killed, 92.5%, with
  139 survivors and 1 tool-classified suspicious mutant; Project 07: 2022/2442 killed,
  82.8%, with 413 survivors, 6 timeouts, and 1 tool-classified suspicious mutant;
  Project 08: 2027/2491 killed, 81.4%, with 422 survivors, 41 timeouts, and 1
  tool-classified suspicious mutant; Project 09: 1824/2178 killed, 83.7%, with 353
  survivors, 0 timeouts, and 1 tool-classified suspicious mutant; Project 10: 2368/2798
  killed, 84.6%, with 425 survivors, 5 timeouts, and 0 tool-classified suspicious or skipped
  mutants).
  Project 06 survivor triage added boundary, configuration-honoring, event-snapshot,
  sample-preservation, normalization, ordering, and reset/recovery tests; the remaining
  survivors are predominantly validation/diagnostic text, `require_finite` field labels,
  unreachable partial-filter guards, and equivalent falsy/internal-state variants. A
  first-pass Project 05 survivor review found mostly validation/error-detail and
  internal-state variants not distinguished by current tests. Project 07's first-pass
  survivor triage categorized mostly validation/diagnostic text, `require_finite` labels,
  equivalent optional/default arguments, and dataclass-validation messages, with smaller
  reset/process/solver internal-state variants not distinguished by current tests; its 6
  timeouts are in `predict_tdoa_s`. Project 08's first-pass survivor triage similarly found
  validation/diagnostic text and `require_finite` labels, error-detail/`None` arguments,
  equivalent optional/default or `strict=None` variants, and dataclass-validation messages,
  with smaller reset/process/solver internal-state variants not distinguished by current
  tests; its 41 timeouts are in dataclass validation-label mutants, and its suspicious
  mutant removes the `bx_ut` error detail in `solve_heading`. Project 09's first-pass
  mutation baseline leaves 353 survivors concentrated in `altitude.py`, `integrity.py`, and
  `measurement.py`, with 8 in clock math/session/supervisor; these remain to be triaged in
  detail as missing tests versus equivalent mutants, and its suspicious mutant changes the
  `AltitudeSnapshot.__post_init__` `residual_rms_m` field assignment to `RESIDUAL_RMS_M`.
  Project 10's first-pass mutation baseline leaves 425 survivors concentrated in
  `attitude.py` (185), `integrity.py` (161), and `measurement.py` (67), with 6 in clock math
  and 6 in session/supervisor; these remain to be triaged in detail as missing tests versus
  equivalent mutants, and its 5 timeouts are in `AttitudeSolution.__post_init__`
  validation-label mutants. Remaining Project 01–10 survivors are not yet all fully triaged
  as missing tests versus equivalent mutants.
- Real adapters are tested with fake MAVLink/camera/GPIO/serial objects only. They have not
  been validated with a flight controller, camera, ToF sensor, servo, launcher, motor
  controller, or physical UGV.
- The UAV pipeline was demonstrated in SITL with a synthetic perspective camera and MAVLink
  telemetry before the runtime-wired revision. Deterministic launch and metrics helpers are
  now checked in, but the runtime-wired entry point still requires a fresh SITL rerun and is
  not a substitute for flight-controller tuning or real sensor calibration.
- The helmet detector has a desktop simulation path and a runtime-wired Raspberry Pi path,
  but the ToF range gate, servo PWM endpoints, camera exposure, and Safe/Arm switch must be
  calibrated on the actual assembly.
- Project 03's kinematic simulation and safety gates pass automated tests, but no
  microcontroller firmware, motor controller, motor driver, range sensor, battery/tilt
  monitor, or independent watchdog has been integrated or bench-tested. The serial adapter
  speaks a JSON/millimetre-per-second protocol that the vehicle firmware must implement.
- Project 04's passive bearing-only simulation and tracker pass automated tests, but no RF
  front end, antenna calibration, sensor-node clock synchronization, physical sensor
  deployment, or network-security review has been performed. The UDP gateway is tested with
  fake sockets only and is receive-only; no transmit, jamming, or effector capability is
  present. Two sensors observing multiple persistent emitters remain geometrically
  ambiguous (ghost intersections); the demo uses three sensors and documents this limit.
- Project 05's planar GNSS/odometry monitor and deterministic fault simulation pass
  automated tests, but no GNSS receiver, antenna, odometry hardware, serial integration,
  coordinate calibration, real-time timing, or recorded real navigation data has been
  validated. It uses local tangent north/east metres rather than a global geodesic model;
  it is not a certified RAIM/integrity implementation and must not be the sole navigation
  source. It has no RF, network, actuator, or control-command interface, and GNSS
  interference testing requires separate legal/RF review.
- Project 06's simulated timing-offset/holdover monitor passes automated tests, but no PPS
  or GNSS timing receiver, NTP/PTP network capture, oscillator hardware, antenna, serial
  integration, system-clock write, or real timing calibration has been validated. It uses
  local simulated offset seconds and model coefficients, not a certified time scale or
  clock-discipline implementation, and must not be used to steer an oscillator or system
  clock. It has no network, RF, actuator, or control output; real timing-source integration
  requires separate safety and hardware review.
- Project 07's simulated planar-wavefront TDOA acoustic-bearing monitor passes automated
  tests, but no audio-capture pipeline, raw-audio persistence, microphone/array hardware,
  microphone timing/uncertainty calibration, acoustic environment, or real bearing data has
  been validated. It uses local scalar TDOA observations and a linear far-field model, not
  a waveform/near-field localization or certified acoustic-integrity implementation, and
  must not be connected to a capture pipeline, network, surveillance/targeting system, or
  effector/control loop. Any real acoustic-array integration requires separate privacy,
  legal, safety, and hardware review.
- Project 08's simulated horizontal-field magnetic-heading monitor passes automated tests,
  but no magnetometer driver, I2C/SPI bus, sensor calibration, hard/soft-iron or tri-axial
  tilt compensation, magnetic environment characterization, magnetic bench, field
  generation/cancellation, or real heading data has been validated. It uses local
  body-frame horizontal-field vectors and east-positive declination, not a calibrated
  tri-axial compass, anomaly detector, or certified navigation-integrity implementation, and
  must not be connected to magnetometer/field-generation hardware, a network,
  surveillance/targeting system, or an effector/control loop. Any real magnetometer-channel
  integration requires separate safety, privacy, legal, and hardware review.
- Project 09's simulated scalar-altitude and barometric-channel integrity monitor passes
  automated tests, but no barometer or pressure-sensor driver, I2C/SPI bus, pressure-to-
  altitude conversion, temperature compensation, sensor calibration, pneumatic
  installation, radar/lidar/GNSS input, terrain awareness, flight-controller integration,
  or real vertical-navigation data has been validated. It uses local scalar altitude in
  metres and a positive uncertainty, not a calibrated barometric altimeter or certified
  vertical-navigation-integrity implementation, and must not be used as the sole altitude
  source or connected to barometer hardware, a network, an autopilot, or an
  effector/control loop. Any real barometric-channel integration requires separate safety,
  privacy, legal, and hardware review.
- Project 10's simulated quaternion-attitude and inertial-channel integrity monitor passes
  automated tests, but no IMU, gyroscope, accelerometer, or magnetometer driver, I2C/SPI
  bus, raw inertial-sample acquisition, gyro integration, bias/scale/misalignment
  calibration, AHRS sensor fusion, magnetometer/GNSS aiding, frame alignment,
  vibration/temperature model, inertial bench, or real attitude data has been validated.
  It uses local intrinsic yaw-pitch-roll observations in radians and a synthetic linear
  Euler-attitude truth model, not a calibrated AHRS or certified attitude/navigation
  implementation. Quarantine recovery compares observations with the previous consensus
  without motion compensation, so recovery cadence must be checked against expected
  per-scan attitude change. It must not be used as the sole attitude source or connected to
  inertial hardware, a network, an autopilot, or an effector/control loop. Any real
  inertial-channel integration requires separate safety, privacy, legal, and hardware
  review.
- Hardware assembly drawings and CAD are prototypes. Verify fastener fit, center of
  gravity, cable strain relief, and fail-safe behavior before use.
- No field-qualified or independently safety-certified configuration is included in this
  repository.

## Citation

If you use this repository in academic or engineering work, citation metadata is provided
in [CITATION.cff](CITATION.cff).

## License

This project is licensed under the **MIT License**. See [LICENSE](LICENSE) for the
full text.

Copyright (c) 2026 Yunus Kunduz.
