# Architecture

## 1. Repository shape

The repository is a staged monorepo: Stage 1 holds ten independent subsystem projects
and Stage 2 holds integrated vehicle programs. The projects share safety philosophy,
documentation conventions, and CI, but have different hardware and deployment targets.

```text
embedded-autonomy-systems/
├── stage-1/                       # ten independent subsystem projects
│   ├── 01-autonomous-ibvs-uav/
│   │   ├── src/
│   │   │   ├── ibvs_uav/              # installable package
│   │   │   │   ├── core/              # pure geometry, guidance, state, payload policy
│   │   │   │   ├── runtime/           # clock, config, events, supervisor, session
│   │   │   │   ├── adapters.py        # protocol seams and deterministic fakes
│   │   │   │   ├── hardware_io.py     # MAVLink/OpenCV adapters
│   │   │   │   └── scenario.py        # deterministic mission harness
│   │   │   ├── sim_ibvs_strike.py     # SITL entry point
│   │   │   └── hardware_ibvs_strike.py
│   │   ├── scenarios/                 # synthetic replay fixtures
│   │   └── tests/
│   ├── 02-helmet-cuas-net-launcher/
│   │   ├── src/
│   │   │   ├── helmet_cuas/           # installable package
│   │   │   │   ├── core/              # looming, distance, trigger, state
│   │   │   │   ├── runtime/           # clock, config, events, supervisor, session
│   │   │   │   ├── adapters.py        # protocol seams and deterministic fakes
│   │   │   │   ├── hardware_io.py     # OpenCV/VL53L1X/GPIO adapters
│   │   │   │   └── scenario.py        # deterministic intercept harness
│   │   │   ├── helmet_cuas_detector.py
│   │   │   └── ...
│   │   ├── scenarios/                 # synthetic replay fixtures
│   │   └── tests/
│   ├── 03-autonomous-ground-patrol-ugv/
│   │   ├── docs/                      # bench bring-up and safety checklist
│   │   ├── src/
│   │   │   ├── patrol_ugv/            # installable package
│   │   │   │   ├── core/              # kinematics, guidance, route, geofence, obstacle, safety, mission
│   │   │   │   ├── runtime/           # clock, config, events, supervisor, session
│   │   │   │   ├── adapters.py        # RoverPlant protocol, scripted/kinematic plants
│   │   │   │   ├── hardware_io.py     # optional pyserial rover adapter
│   │   │   │   └── scenario.py        # closed-loop patrol loop and event logging
│   │   │   ├── sim_patrol.py          # dependency-free kinematic simulation
│   │   │   └── hardware_patrol.py     # serial entry point (fake-tested only)
│   │   └── tests/
│   ├── 04-passive-rf-perimeter/
│   │   ├── docs/                      # receive-only bring-up and safety checklist
│   │   ├── src/
│   │   │   ├── rf_perimeter/          # installable package
│   │   │   │   ├── core/              # geometry, measurement gate, triangulation, tracker, perimeter
│   │   │   │   ├── runtime/           # clock, config, events, supervisor, session
│   │   │   │   ├── adapters.py        # SensorFeed protocol and deterministic RF environment
│   │   │   │   ├── network_io.py      # receive-only stdlib UDP gateway seam (lazy socket import)
│   │   │   │   └── scenario.py        # passive perimeter watch loop and event logging
│   │   │   ├── sim_perimeter.py       # dependency-free bearing simulation
│   │   │   └── gateway_perimeter.py   # receive-only UDP entry point (fake-tested only)
│   │   └── tests/
│   ├── 05-navigation-integrity-monitor/
│   │   ├── docs/                      # passive bring-up and evidence-boundary checklist
│   │   ├── src/
│   │   │   ├── nav_integrity/         # installable package
│   │   │   │   ├── core/              # geometry, measurement gate, Kalman filter, integrity monitor
│   │   │   │   ├── runtime/           # clock, config, events, supervisor, session
│   │   │   │   ├── adapters.py        # read-only sensor source and deterministic GNSS/odometry sim
│   │   │   │   └── scenario.py        # finite monitor loop and event logging
│   │   │   └── sim_nav_integrity.py   # dependency-free navigation simulation entry point
│   │   └── tests/
│   ├── 06-passive-timing-integrity-monitor/
│   │   ├── docs/                      # passive timing bring-up and evidence-boundary checklist
│   │   ├── src/
│   │   │   ├── timing_integrity/      # installable package
│   │   │   │   ├── core/              # clock math, measurement gate, clock filter, integrity monitor
│   │   │   │   ├── runtime/           # clock, config, events, supervisor, session
│   │   │   │   ├── adapters.py        # read-only timing source and deterministic PPS/TOD offset sim
│   │   │   │   └── scenario.py        # finite holdover/trust loop and event logging
│   │   │   └── sim_timing_integrity.py # dependency-free timing simulation entry point
│   │   └── tests/
│   ├── 07-passive-acoustic-bearing-monitor/
│   │   ├── docs/                      # passive acoustic bring-up and evidence-boundary checklist
│   │   ├── src/
│   │   │   ├── acoustic_bearing/      # installable package
│   │   │   │   ├── core/              # clock math, array geometry/solver, measurement gate, integrity monitor
│   │   │   │   ├── runtime/           # clock, config, events, supervisor, session
│   │   │   │   ├── adapters.py        # read-only TDOA source and deterministic planar-wavefront sim
│   │   │   │   └── scenario.py        # finite acoustic-bearing watch loop and event logging
│   │   │   └── sim_acoustic_bearing.py # dependency-free acoustic simulation entry point
│   │   └── tests/
│   ├── 08-passive-magnetic-heading-monitor/
│   │   ├── docs/                      # passive magnetic bring-up and evidence-boundary checklist
│   │   ├── src/
│   │   │   ├── magnetic_heading/      # installable package
│   │   │   │   ├── core/              # clock math, field/heading geometry/solver, measurement gate, integrity monitor
│   │   │   │   ├── runtime/           # clock, config, events, supervisor, session
│   │   │   │   ├── adapters.py        # read-only field-vector source and deterministic horizontal-field sim
│   │   │   │   └── scenario.py        # finite magnetic-heading watch loop and event logging
│   │   │   └── sim_magnetic_heading.py # dependency-free magnetic-heading simulation entry point
│   │   └── tests/
│   ├── 09-passive-altitude-integrity-monitor/
│   │   ├── docs/                      # passive altitude bring-up and evidence-boundary checklist
│   │   ├── src/
│   │   │   ├── altitude_integrity/    # installable package
│   │   │   │   ├── core/              # clock math, vertical helpers/solver, measurement gate, integrity monitor
│   │   │   │   ├── runtime/           # clock, config, events, supervisor, session
│   │   │   │   ├── adapters.py        # read-only altitude source and deterministic scalar-altitude sim
│   │   │   │   └── scenario.py        # finite altitude-integrity watch loop and event logging
│   │   │   └── sim_altitude_integrity.py # dependency-free altitude simulation entry point
│   │   └── tests/
│   ├── 10-passive-attitude-integrity-monitor/
│   │   ├── docs/                      # passive attitude/inertial bring-up and evidence-boundary checklist
│   │   ├── src/
│   │   │   ├── attitude_integrity/    # installable package
│   │   │   │   ├── core/              # clock math, attitude quaternion/solver, measurement gate, integrity monitor
│   │   │   │   ├── runtime/           # clock, config, events, supervisor, session
│   │   │   │   ├── adapters.py        # read-only attitude source and deterministic Euler-attitude sim
│   │   │   │   └── scenario.py        # finite attitude-integrity watch loop and event logging
│   │   │   └── sim_attitude_integrity.py # dependency-free attitude simulation entry point
│   │   └── tests/
├── stage-2/                       # integrated vehicle programs (see stage-2/README.md)
└── docs/                          # shared requirements, validation, risks, ADRs
```

### Dependency rule

```text
entry points / adapters  --->  core (pure Python)
        |
        +----------------->  runtime (stdlib-only)
                             clock, config, events, supervisor

   OpenCV, MAVLink, GPIO, serial/motor drivers, socket   neither core nor runtime imports them
```

Core modules must not import OpenCV, NumPy, pymavlink, Ultralytics, Adafruit, RPi.GPIO,
pyserial, motor-driver, RF, receiver, timing-receiver, audio-capture/microphone,
magnetometer/field-generation/IMU/gyroscope/accelerometer/inertial-sensor hardware,
barometer/pressure-sensor/radar/lidar/GNSS/terrain hardware, network, os, subprocess, or
socket libraries in timing/navigation/acoustic/magnetic/altitude/attitude cores. Runtime modules
must import only the standard library and relative modules. Project 04 adapters and
scenario are also hardware/socket-free; `network_io.py` imports `socket` lazily inside
`open()` and only ever receives. Project 05 core, adapters, scenario, and simulation entry
point are read-only and hardware-free, with no GNSS receiver, RF, network, serial, or
control output seam. Project 06 core, adapters, scenario, and simulation entry point are
read-only and hardware-free, with no PPS/NTP client, RF, system-clock write, oscillator,
serial, network, or control output seam. Project 07 core, adapters, scenario, and
simulation entry point are read-only and hardware-free, with no audio-capture/microphone,
raw-audio persistence, wave synthesis, RF, serial, network, or control output seam. Project
08 core, adapters, scenario, and simulation entry point are read-only and hardware-free,
with no magnetometer driver, I2C/SPI bus, field generator/coil, anomaly-targeting, RF,
serial, network, or control output seam. Project 09 core, adapters, scenario, and simulation
entry point are read-only and hardware-free, with no barometer/pressure-sensor driver,
I2C/SPI bus, radar/lidar, GNSS, terrain database, flight-controller, pressure-to-altitude
conversion, raw pressure/temperature persistence, serial, network, or control output seam.
Project 10 core, adapters, scenario, and simulation entry point are read-only and
hardware-free, with no IMU/gyroscope/accelerometer/magnetometer driver, I2C/SPI bus, raw
inertial acquisition, gyro integration, bias/calibration or AHRS fusion, magnetometer/GNSS
aiding, flight-controller, serial, network, or control output seam.
This keeps safety logic testable on any machine and prevents a hardware/network import failure
from changing the decision logic under test.

The runtime layer is stdlib-only and hardware-free. It provides:

- a monotonic clock and a deterministic fake clock;
- validated run/scenario metadata and a stable config fingerprint;
- versioned JSONL events (`schema_version`, `run_id`, `scenario_id`, `config_hash`,
  `code_revision`, `evidence_level`);
- a heartbeat supervisor that starts `STALE`, becomes `OK` only after a heartbeat, and
  latches `FAULT` until an explicit reset;
- a `RuntimeSession` bootstrap that resolves the code revision, constructs the supervisor
  and event log, and optionally opens a JSONL sink before hardware initialization.

The adapter modules define the intended I/O boundary:

```text
TelemetrySource / PayloadActuator                 (Project 01)
FrameSource / RangeSource / LauncherActuator      (Project 02)
RoverPlant                                        (Project 03)
SensorFeed                                        (Project 04; receive-only)
NavigationSensorSource                            (Project 05; read-only)
TimingSensorSource                                (Project 06; read-only)
AcousticObservationSource                         (Project 07; read-only)
MagneticObservationSource                         (Project 08; read-only)
AltitudeObservationSource                         (Project 09; read-only)
AttitudeObservationSource                         (Project 10; read-only)
```

Deterministic fakes implement these protocols for scenario tests. `hardware_io.py`
implements concrete MAVLink/OpenCV, OpenCV/VL53L1X, GPIO-servo, and pyserial rover adapters
with small fake-friendly seams. Project 04 uses `network_io.py`, a receive-only stdlib UDP
gateway with fake-socket tests and no send API, plus a deterministic bearing simulator.
Project 05 uses read-only adapters with a deterministic planar GNSS/odometry simulator and
no hardware/network seam. Project 06 uses read-only adapters with a deterministic PPS/TOD
clock-offset simulator and no hardware/network/system-clock seam. Project 07 uses read-only
adapters with a deterministic planar-wavefront TDOA simulator and no audio-capture,
microphone, network, or hardware seam. Project 08 uses read-only adapters with a
deterministic horizontal magnetic-field vector simulator and no magnetometer-driver,
I2C/SPI, field-generation, network, or hardware seam. Project 09 uses read-only adapters
with a deterministic scalar-altitude simulator and no barometer/pressure-sensor driver,
I2C/SPI, radar/lidar, GNSS, terrain, flight-controller, pressure-conversion, network, or
hardware seam. Project 10 uses read-only adapters with a deterministic Euler-attitude
simulator and no IMU/gyroscope/accelerometer/magnetometer driver, I2C/SPI, raw-sample
acquisition, calibration/fusion, flight-controller, network, or hardware seam. The SITL,
hardware, detector, UGV, passive RF, navigation, timing, acoustic, magnetic, altitude, and
attitude entry points create a `RuntimeSession`, check the supervisor around
processing/actuator commands, emit events, and retain their `try/finally` safe paths. A
missing code revision aborts before hardware opens, a socket binds, a clock is touched, a
microphone, IMU, or magnetometer/barometer opens, or monitoring starts; set
`IBVS_CODE_REVISION`/`HELMET_CODE_REVISION`/`PATROL_CODE_REVISION`/`RFPERIM_CODE_REVISION`/
`NAVINT_CODE_REVISION`/`TIMINGINT_CODE_REVISION`/`ACOUSTIC_CODE_REVISION`/
`MAGNETIC_CODE_REVISION`/`ALTITUDE_CODE_REVISION`/`ATTITUDE_CODE_REVISION` outside a git
checkout and `IBVS_EVENT_LOG`/`HELMET_EVENT_LOG`/`PATROL_EVENT_LOG`/`RFPERIM_EVENT_LOG`/
`NAVINT_EVENT_LOG`/`TIMINGINT_EVENT_LOG`/`ACOUSTIC_EVENT_LOG`/`MAGNETIC_EVENT_LOG`/
`ALTITUDE_EVENT_LOG`/`ATTITUDE_EVENT_LOG` for a durable JSONL sink. The sink writes one
JSON object per line. This wiring is software integration only; it has not been revalidated
on SITL, bench, field hardware, RF hardware, timing hardware, navigation hardware,
microphone/acoustic hardware, magnetometer/magnetic-bench hardware, barometer/barometric-bench
hardware, or IMU/inertial-sensor hardware.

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

## 4. Project 03 data flow

```mermaid
flowchart LR
    Serial[Serial telemetry / simulated plant] --> Gate[Safety gate]
    Range[Range sample] --> Obstacle[Fail-safe obstacle guard]
    Obstacle --> Gate
    Supervisor[Heartbeat supervisor] --> Gate
    Gate --> Mission[Mission state machine]
    Mission --> Guidance[Waypoint / return guidance]
    Guidance --> Mix[Differential-drive mix and clamp]
    Mix --> Motors[Serial motor command / kinematic plant]
    Motors --> Serial
```

Key invariants:

- The obstacle guard starts blocked and fails safe on missing, stale, or future-dated
  range; motion requires a fresh sample at or beyond the clear threshold.
- The safety gate runs before every wheel command in a fixed order: telemetry freshness,
  battery, tilt, geofence, obstacle state.
- A stale/faulted supervisor or any safety failure calls `plant.stop()` and enters `SAFE`;
  the hardware entry point also sends `S` in its `finally` path.
- Waypoint progress is monotonic with per-waypoint tolerance/dwell; route completion
  transitions to `RETURN`, and reaching home stops in `IDLE`.
- The simulation uses a deterministic `FakeClock`; hardware uses `time.sleep` and the
  system monotonic clock so supervisor freshness reflects wall time.
- Firmware-side clamping, watchdog, and emergency stop are required for a physical vehicle
  but are not included or validated here.

## 5. Project 04 data flow

```mermaid
flowchart LR
    Nodes[Configured passive sensor nodes / simulator] --> Gate[Measurement freshness, sigma, quality gate]
    Gate --> Health[Sensor health monitor]
    Gate --> Tracker[Robust bearing fusion and multi-target tracker]
    Prefix[Configured sensor positions] --> Tracker
    Tracker --> Zones[Uncertainty-aware perimeter assessment]
    Zones --> Events[Alert/clear events only]
    Supervisor[Heartbeat supervisor] --> Scenario[Passive watch scenario]
    Scenario --> Events
    Events --> Sink[JSONL event log / summary]
```

Key invariants:

- The package is receive-only: no transmit/jamming/interception call or effector interface
  exists, and the architecture test rejects send calls and non-lazy socket imports.
- Sensor positions come only from the local registry, never from incoming datagrams.
- Invalid/stale/future/over-uncertain bearings are rejected before tracking; unknown sensors
  cannot inject geometry.
- Fusion fails closed on duplicate/unknown sensors, poor/coincident/too-short baselines,
  excessive uncertainty, or inconsistent residuals; outliers are removed against the
  angular residual gate.
- Only confirmed, fresh, bounded-uncertainty tracks can alert; uncertainty expands the
  estimated position, and hysteresis only holds on the clear side, never delaying
  escalation.
- New tracks favor intersections supported by additional unused sensors, suppressing
  cross-target ghosts with three or more sensors; with only two sensors and multiple
  persistent emitters the geometric ambiguity remains.
- A stale/faulted supervisor ends processing as `DEGRADED` and emits no new alerts.
- The UDP gateway has bounded strict JSON parsing, rejects unknown keys, records decode
  errors, uses only `recvfrom`, and closes in `finally`; it has no authentication/replay
  protection and is fake-tested only.

## 6. Project 05 data flow

```mermaid
flowchart LR
    Source[Configured GNSS / odometry source or simulator] --> Gate[Measurement clock/source/staleness/sigma/quality gate]
    Gate --> Filter[Bounded 4-state Kalman filter]
    Filter --> Innovation[2D innovation and Mahalanobis gate]
    Innovation --> Fault[Fault declaration, quarantine, recovery]
    Innovation --> Integrity[Trust mode and protection level]
    Fault --> Integrity
    Supervisor[Heartbeat supervisor] --> Scenario[Finite monitor scenario]
    Integrity --> Scenario
    Scenario --> Events[Trust/fault/recovery events and summary only]
```

Key invariants:

- The project is read-only and passive: there is no receiver, RF, network, serial,
  actuator, guidance, or control-command interface. Accepted sources are configured GNSS
  positions and odometry velocities only.
- All geometry uses finite local north/east metres and metres per second. Invalid clocks,
  unknown sources, kind mismatches, future timestamps, stale samples, excessive sigma, and
  low quality are rejected before fusion with stable reason codes; health is online, stale,
  or unknown per configured source.
- Prediction rejects backwards or excessive time steps. Position/velocity updates use
  Joseph-form covariance; 2D innovation covariance and Mahalanobis distance are bounded and
  singular/non-finite covariance fails closed.
- Out-of-gate measurements are rejected; consecutive rejects declare a per-source fault;
  quarantined samples do not fuse until the consecutive recovery streak completes; only
  actually applied samples are reported as accepted.
- `NOMINAL` requires an initialized filter, fresh absolute position, no active fault, and
  protection level within the alert limit. Source exclusion/quarantine, stale absolute
  position, rejected measurements, or protection-level exceedance give `DEGRADED`.
  Covariance or filter/time limit violations latch `UNTRUSTED` until explicit reset; the
  scenario then stops rather than claiming a reliable dead-reckoned solution.
- A supervisor fault produces a `DEGRADED` final state even if the filter has not
  initialized; an `UNTRUSTED` snapshot takes final-state precedence and stops the loop.
- The simulator is seeded and deterministic with finite fault/outage windows. Evidence is
  labelled `sim` and carries a non-hardware note; exit `0` requires final `NOMINAL` mode.
  No real GNSS/RF interference, receiver, antenna, odometry bench, or field test exists.

## 7. Project 06 data flow

```mermaid
flowchart LR
    Source[Configured PPS/TOD offset source or simulator] --> Gate[Measurement clock/source/kind/staleness/uncertainty/quality gate]
    Gate --> Filter[Bounded 2-state clock-offset filter]
    Filter --> Innovation[Scalar innovation and Mahalanobis gate]
    Innovation --> Fault[Fault declaration, quarantine, recovery]
    Innovation --> Integrity[Holdover, protection level, and trust mode]
    Fault --> Integrity
    Supervisor[Heartbeat supervisor] --> Scenario[Finite timing monitor scenario]
    Integrity --> Scenario
    Scenario --> Events[Trust/fault/recovery/holdover events and summary only]
```

Key invariants:

- The project is read-only and passive: there is no PPS/NTP client, system-clock write,
  RF, network, serial, oscillator, actuator, or control-command interface. Accepted sources
  are configured primary `REFERENCE` and optional `BACKUP` timing-offset observations only.
- All values use finite local source-minus-clock offset seconds and seconds per second.
  Invalid clocks, unknown sources, kind mismatches, future timestamps, stale samples,
  excessive uncertainty, and low quality are rejected before fusion with stable reason
  codes; health is online, stale, or unknown per configured source.
- Prediction rejects backwards or excessive time steps. Offset updates use Joseph-form
  covariance; scalar innovation variance and Mahalanobis distance are bounded and
  singular/non-finite covariance fails closed.
- Out-of-gate offset observations are rejected; consecutive rejects declare a per-source
  fault; quarantined samples do not fuse until the consecutive recovery streak completes;
  only actually applied observations are reported as accepted.
- `LOCKED` requires an initialized filter, fresh primary reference, no active fault, no
  rejected measurement in the scan, and protection level within the alert limit. Source
  exclusion/quarantine, primary-reference staleness, rejected measurements, or
  protection-level exceedance give bounded `HOLDOVER` reporting. Covariance, holdover-horizon,
  clock, or filter/time limit violations latch `UNTRUSTED` until explicit reset; the
  scenario then stops rather than claiming a locked timing solution.
- A supervisor fault produces a `DEGRADED` final state even if the filter has not
  initialized; an `UNTRUSTED` snapshot takes final-state precedence and stops the loop.
- The simulator is seeded and deterministic with finite fault/outage windows. Evidence is
  labelled `sim` and carries a non-hardware note; exit `0` requires final `LOCKED` mode.
  No PPS/NTP/receiver/oscillator/RF bench or field test exists.

## 8. Project 07 data flow

```mermaid
flowchart LR
    Source[Configured local TDOA source or simulator] --> Gate[Measurement clock/reference/node/duplicate/staleness/uncertainty/quality gate]
    Gate --> Solver[Robust far-field bearing solver with pair seeding and Huber IRLS]
    Solver --> Fault[Channel residual gate, quarantine, recovery]
    Fault --> Integrity[Bearing uncertainty/jump limits and trust mode]
    Integrity --> Scenario[Finite acoustic-bearing watch scenario]
    Supervisor[Heartbeat supervisor] --> Scenario
    Scenario --> Events[Bearing/fault/recovery/health events and summary only]
```

Key invariants:

- The project is read-only and passive: there is no audio-capture, raw-audio persistence,
  waveform synthesis, microphone hardware, RF, network, socket, serial, actuator, or
  control-command interface. Accepted inputs are configured local node-minus-reference TDOA
  scalar observations only.
- All geometry uses finite local east/north metres with a configured reference and
  non-collinear planar aperture; `tdoa_i = -(delta_p_i · u)/c` and compass bearing
  clockwise from north are documented. Invalid clocks, reference mismatch, unknown nodes,
  duplicate nodes, future timestamps, stale samples, excessive uncertainty, and low quality
  are rejected before solving with stable reason codes; health is online, stale, or unknown
  per configured non-reference channel.
- Solver seeding evaluates every observation pair, maximizes residual inliers then
  minimizes capped squared normalized residual, hard-excludes observations beyond the
  solver residual gate, and refines with Huber IRLS. Degenerate geometry/eigenvalue,
  inconsistent direction norm, non-finite normal equations/covariance, and insufficient
  inliers fail closed with stable `BearingError` reasons.
- Steady-state channel residuals above the fault threshold are rejected; consecutive
  rejects declare and quarantine a channel; quarantined observations count as recovery
  evidence only within the recovery residual threshold and require the configured
  consecutive streak to clear. Only observations actually accepted into the solved bearing
  are reported as accepted.
- `MONITORING` requires an initialized solution, no faulted channel, bearing std within the
  alert limit, and no rejected measurement in the scan. Channel exclusion/quarantine, high
  bearing std above the alert limit, or rejections give `DEGRADED`. Initial or steady-state
  bearing std above the max, a bearing jump beyond the gate, solver/inlier failure, or
  invalid clock latches `UNTRUSTED` until explicit reset; its snapshot omits bearing metrics
  and the scenario stops.
- A supervisor fault produces `DEGRADED` final state even if the monitor has not
  initialized; an `UNTRUSTED` snapshot takes final-state precedence and stops the loop.
- The simulator is seeded and deterministic with finite channel step-bias and outage
  windows. Evidence is labelled `sim` and carries a non-audio/non-hardware note; exit `0`
  requires final state `COMPLETE` plus final mode `MONITORING`. No real audio capture,
  waveform/microphone/array bench, RF, or field test exists.

## 9. Project 08 data flow

```mermaid
flowchart LR
    Source[Configured local field-vector source or simulator] --> Gate[Measurement clock/channel/duplicate/freshness/uncertainty/quality/magnitude gate]
    Gate --> Solver[Robust multi-channel heading solver with pair seeding and Huber IRLS]
    Solver --> Fault[Channel residual gate, quarantine, recovery]
    Fault --> Integrity[Heading uncertainty/jump limits and trust mode]
    Integrity --> Scenario[Finite magnetic-heading watch scenario]
    Supervisor[Heartbeat supervisor] --> Scenario
    Scenario --> Events[Heading/fault/recovery/health events and summary only]
```

Key invariants:

- The project is read-only and passive: there is no magnetometer driver, I2C/SPI bus,
  field generator/coil, raw-sensor acquisition, anomaly detection, RF, network, socket,
  serial, actuator, or control-command interface. Accepted inputs are configured local
  body-frame horizontal-field vectors `(bx_ut, by_ut)` in microtesla with positive
  isotropic component uncertainty and quality in `(0, 1]`.
- All geometry uses finite body-forward/body-right horizontal components with at least
  three locally configured unique channels; `bx = H cos(psi - delta)`,
  `by = -H sin(psi - delta)`, magnetic heading `atan2(-by, bx)`, and east-positive
  declination addition are documented. Invalid clocks, unknown or duplicate channels,
  future timestamps, stale samples, excessive uncertainty, low quality, and implausible
  field magnitude are rejected before solving with stable reason codes; health is online,
  stale, or unknown per configured channel.
- Solver seeding evaluates every observation pair, maximizes residual inliers then
  minimizes capped squared normalized residual, hard-excludes observations beyond the
  solver residual gate, and refines with Huber IRLS. Invalid observations or field
  magnitude, non-finite accumulators/weights/covariance, and insufficient inliers fail
  closed with stable `HeadingError` reasons.
- Initialization rejects channel observations beyond the residual gate; steady-state
  channel residuals above the fault threshold are rejected, consecutive rejects declare and
  quarantine a channel, and quarantined observations count as recovery evidence only within
  the recovery residual threshold and require the configured consecutive streak to clear.
  Only observations actually accepted into the solved heading are reported as accepted.
- `MONITORING` requires an initialized solution, no faulted channel, heading std within the
  alert limit, and no rejected measurement in the scan. Channel exclusion/quarantine, high
  heading std above the alert limit, or rejections give `DEGRADED`. Initial or steady-state
  heading std above the max, a heading jump beyond the gate, initialization residual-gate
  failure, solver/inlier failure, or invalid clock latches `UNTRUSTED` until explicit reset;
  its snapshot omits heading metrics and the scenario stops.
- A supervisor fault produces `DEGRADED` final state even if the monitor has not
  initialized; an `UNTRUSTED` snapshot takes final-state precedence and stops the loop.
- The simulator is seeded and deterministic with finite channel vector step-bias and
  outage windows. Evidence is labelled `sim` and carries a non-magnetometer/non-field-
  generation summary note; exit `0` requires final state `COMPLETE` plus final mode
  `MONITORING`. No magnetometer driver, magnetic bench/field, field generation, or
  anomaly-detection test exists.

## 10. Project 09 data flow

```mermaid
flowchart LR
    Source[Configured local scalar-altitude source or simulator] --> Gate[Measurement clock/channel/duplicate/freshness/uncertainty/quality/altitude-range gate]
    Gate --> Solver[Robust multi-channel altitude solver with pair seeding and Huber IRLS]
    Solver --> Fault[Channel residual gate, quarantine, recovery]
    Fault --> Integrity[Altitude uncertainty/jump limits and trust mode]
    Integrity --> Scenario[Finite altitude-integrity watch scenario]
    Supervisor[Heartbeat supervisor] --> Scenario
    Scenario --> Events[Altitude/fault/recovery/health events and summary only]
```

Key invariants:

- The project is read-only and passive: there is no barometer or pressure-sensor driver,
  I2C/SPI bus, radar/lidar or GNSS interface, terrain database, pressure-to-altitude
  conversion, raw pressure/temperature persistence, flight-controller link, RF, network,
  socket, serial, actuator, or control-command interface. Accepted inputs are configured
  local scalar altitude observations in metres above the configured vertical reference with
  positive one-sigma uncertainty and quality in `(0, 1]`.
- All values use finite local scalar altitude in metres with at least three locally
  configured unique channels. Invalid clocks, unknown or duplicate channels, future
  timestamps, stale samples, excessive uncertainty, low quality, and out-of-range altitudes
  are rejected before solving with stable reason codes; health is online, stale, or unknown
  per configured channel.
- Solver seeding evaluates every observation pair, maximizes residual inliers then
  minimizes capped squared normalized residual, hard-excludes observations beyond the
  solver residual gate, and refines with Huber IRLS. Invalid observations, non-finite
  accumulators/weights/covariance, out-of-range consensus altitudes, and insufficient
  inliers fail closed with stable `AltitudeError` reasons.
- Initialization rejects channel observations beyond the residual gate; steady-state
  channel residuals above the fault threshold are rejected, consecutive rejects declare and
  quarantine a channel, and quarantined observations count as recovery evidence only within
  the recovery residual threshold and require the configured consecutive streak to clear.
  Only observations actually accepted into the solved altitude are reported as accepted.
- `MONITORING` requires an initialized solution, no faulted channel, altitude std within the
  alert limit, and no rejected measurement in the scan. Channel exclusion/quarantine, high
  altitude std above the alert limit, or rejections give `DEGRADED`. Initial or steady-state
  altitude std above the max, an altitude jump beyond the gate, initialization residual-gate
  failure, solver/inlier failure, or invalid clock latches `UNTRUSTED` until explicit reset;
  its snapshot omits altitude metrics and the scenario stops.
- A supervisor fault produces `DEGRADED` final state even if the monitor has not
  initialized; an `UNTRUSTED` snapshot takes final-state precedence and stops the loop.
- The simulator is seeded and deterministic with finite channel scalar step-bias and outage
  windows. Evidence is labelled `sim` and carries a non-barometer/non-pressure-sensor
  summary note; exit `0` requires final state `COMPLETE` plus final mode `MONITORING`. No
  barometer driver, pressure conversion, radar/lidar/GNSS, barometric bench/field,
  flight-controller, or airspace-interference test exists.

## 11. Project 10 data flow

```mermaid
flowchart LR
    Source[Configured local attitude source or simulator] --> Gate[Measurement clock/channel/duplicate/freshness/uncertainty/quality/attitude-range gate]
    Gate --> Solver[Robust quaternion attitude solver with pair seeding, geodesic residuals, and Huber IRLS]
    Solver --> Fault[Channel geodesic residual gate, quarantine, recovery]
    Fault --> Integrity[Attitude uncertainty/jump limits and trust mode]
    Integrity --> Scenario[Finite attitude-integrity watch scenario]
    Supervisor[Heartbeat supervisor] --> Scenario
    Scenario --> Events[Attitude/fault/recovery/health events and summary only]
```

Key invariants:

- The project is read-only and passive: there is no IMU, gyroscope, accelerometer, or
  magnetometer driver, I2C/SPI bus, raw inertial-sample acquisition, gyro integration,
  bias/calibration or AHRS fusion, magnetometer/GNSS aiding, flight-controller link, RF,
  network, socket, serial, actuator, or control-command interface. Accepted inputs are
  configured local intrinsic yaw-pitch-roll attitude observations in radians with positive
  one-sigma uncertainty and quality in `(0, 1]`.
- Rotations use active `R = Rz(yaw) @ Ry(pitch) @ Rx(roll)` with unit quaternions in
  scalar-last `(x, y, z, w)` order. Canonical roll/pitch bounds and yaw wrap are enforced;
  residuals use the geodesic rotation angle in `[0, pi]` with `q`/`-q` sign folding. Exact
  gimbal-lock Euler extraction uses a documented roll-zero convention while consensus and
  residuals remain quaternion-based.
- At least three locally configured unique channels are required. Invalid clocks, unknown or
  duplicate channels, future timestamps, stale samples, excessive uncertainty, low quality,
  and out-of-range roll/pitch are rejected before solving with stable reason codes; health
  is online, stale, or unknown per configured channel.
- Solver seeding evaluates every observation pair as a sign-aligned weighted quaternion mean,
  maximizes geodesic residual inliers then minimizes capped squared normalized residual,
  hard-excludes observations beyond the solver residual gate, and refines with Huber IRLS
  weighted quaternion means. Invalid observations, non-finite accumulators/weights/covariance,
  implausible consensus pitch, and insufficient inliers fail closed with stable
  `AttitudeError` reasons.
- Initialization rejects channel observations beyond the geodesic residual gate;
  steady-state channel residuals above the fault threshold are rejected, consecutive rejects
  declare and quarantine a channel, and quarantined observations count as recovery evidence
  only within the recovery residual threshold against the previous consensus and require the
  configured consecutive streak to clear. Recovery has no motion compensation, so
  `recovery_residual_rad` must exceed expected per-scan attitude change. Only observations
  actually accepted into the solved attitude are reported as accepted.
- `MONITORING` requires an initialized solution, no faulted channel, attitude std within the
  alert limit, and no rejected measurement in the scan. Channel exclusion/quarantine, high
  attitude std above the alert limit, or rejections give `DEGRADED`. Initial or steady-state
  attitude std above the max, an attitude jump beyond the gate, initialization residual-gate
  failure, solver/inlier failure, or invalid clock latches `UNTRUSTED` until explicit reset;
  its snapshot omits attitude metrics and the scenario stops.
- A supervisor fault produces `DEGRADED` final state even if the monitor has not
  initialized; an `UNTRUSTED` snapshot takes final-state precedence and stops the loop.
- The simulator is seeded and deterministic with finite per-axis attitude noise, linear
  synthetic Euler motion, timestamp offsets, channel outage windows, and a channel yaw
  step-bias window. Evidence is labelled `sim` and carries a non-IMU/non-inertial-sensor
  summary note; exit `0` requires final state `COMPLETE` plus final mode `MONITORING`. No
  IMU/gyroscope/accelerometer/magnetometer driver, raw inertial acquisition, calibration/AHRS
  fusion, inertial bench/field, flight-controller, or airspace-interference test exists.

## 12. Failure handling

| Failure | 01 response | 02 response | 03 response | 04 response | 05 response | 06 response | 07 response | 08 response | 09 response | 10 response |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Camera loss | Stop guidance; do not arm; RTL/failsafe path | Stop detection; clear history; no trigger | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A |
| Telemetry loss/stale altitude | Payload `SAFE`; no arm | N/A | Safety gate stops; `SAFE` | N/A | N/A | N/A | N/A | N/A | N/A | N/A |
| Target loss | Search state; payload `SAFE` | Clear looming history | N/A | Missing bearings coast then drop the track; no new alert | N/A | N/A | N/A | N/A | N/A | N/A |
| ToF/range loss/stale | N/A | Freshness gate blocks trigger | Obstacle guard blocks; `SAFE` | N/A | N/A | N/A | N/A | N/A | N/A | N/A |
| Low battery / excessive tilt | N/A | N/A | Safety gate stops; `SAFE` | N/A | N/A | N/A | N/A | N/A | N/A | N/A |
| Geofence breach | N/A | N/A | Safety gate stops; `SAFE` | N/A | N/A | N/A | N/A | N/A | N/A | N/A |
| Stale/future/over-uncertain bearing | N/A | N/A | N/A | Gate rejects with reason; no fusion/alert | N/A | N/A | N/A | N/A | N/A | N/A |
| Poor geometry / outlier bearing | N/A | N/A | N/A | Fusion raises `FusionError`; track coasts or outlier is removed | N/A | N/A | N/A | N/A | N/A | N/A |
| Malformed/spoofed UDP datagram | N/A | N/A | N/A | Dropped and recorded as `gateway.decode_error`; local sensor registry is authoritative | N/A | N/A | N/A | N/A | N/A | N/A |
| Invalid/stale/future GNSS or odometry sample | N/A | N/A | N/A | N/A | Gate rejects with reason; no filter update; staleness/rejections degrade | N/A | N/A | N/A | N/A | N/A |
| Innovation outside gate | N/A | N/A | N/A | N/A | Reject; consecutive rejects declare fault and quarantine source; recover after streak | N/A | N/A | N/A | N/A | N/A |
| GNSS/odometry outage or covariance limit | N/A | N/A | N/A | N/A | Stale position degrades; dead reckoning is not trusted `NOMINAL`; excessive covariance latches `UNTRUSTED` and stops | N/A | N/A | N/A | N/A | N/A |
| Invalid/stale/future/unknown timing-offset sample | N/A | N/A | N/A | N/A | N/A | Gate rejects with stable reason; no filter update; rejections report `HOLDOVER` | N/A | N/A | N/A | N/A |
| Timing innovation outside gate | N/A | N/A | N/A | N/A | N/A | Reject; consecutive rejects declare source fault and quarantine; recover after streak | N/A | N/A | N/A | N/A |
| Primary timing-source outage or covariance limit | N/A | N/A | N/A | N/A | N/A | Bounded `HOLDOVER` reported; covariance limit or holdover horizon latches `UNTRUSTED` and stops | N/A | N/A | N/A | N/A |
| Combined primary and backup timing outage | N/A | N/A | N/A | N/A | N/A | Holdover horizon or covariance latches `UNTRUSTED` and stops; no locked timing solution | N/A | N/A | N/A | N/A |
| Invalid/stale/future/unknown/reference-mismatched/duplicate acoustic TDOA sample | N/A | N/A | N/A | N/A | N/A | N/A | Gate rejects with stable reason; no solver update; rejections report `DEGRADED` or `INITIALIZING` | N/A | N/A | N/A |
| Acoustic channel residual bias/outlier | N/A | N/A | N/A | N/A | N/A | N/A | Pair-seeded robust solver/limit excludes outlier; repeated residual rejects declare and quarantine channel; recover only after consecutive recovery hits | N/A | N/A | N/A |
| Acoustic degenerate geometry, singular solver, bearing uncertainty, or bearing jump | N/A | N/A | N/A | N/A | N/A | N/A | Solver/geometry errors or uncertainty/jump exceedance latch `UNTRUSTED` with bearing metrics omitted; scenario stops and exits nonzero | N/A | N/A | N/A |
| Invalid/stale/future/unknown/duplicate/over-uncertain/low-quality/implausible-magnitude magnetic field sample | N/A | N/A | N/A | N/A | N/A | N/A | N/A | Gate rejects with stable reason; no solver update; rejections report `DEGRADED` or `INITIALIZING` | N/A | N/A |
| Magnetic channel vector residual bias/outlier | N/A | N/A | N/A | N/A | N/A | N/A | N/A | Pair-seeded robust solver/limit excludes outlier including initialization; repeated residual rejects declare and quarantine channel; recover only after consecutive recovery hits | N/A | N/A |
| Magnetic invalid observation, non-finite solver state, heading uncertainty, or heading jump | N/A | N/A | N/A | N/A | N/A | N/A | N/A | Solver/initialization errors or uncertainty/jump exceedance latch `UNTRUSTED` with heading metrics omitted; scenario stops and exits nonzero | N/A | N/A |
| Invalid/stale/future/unknown/duplicate/over-uncertain/low-quality/out-of-range altitude sample | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | Gate rejects with stable reason; no solver update; rejections report `DEGRADED` or `INITIALIZING` | N/A |
| Altitude channel residual bias/outlier | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | Pair-seeded robust solver/limit excludes outlier including initialization; repeated residual rejects declare and quarantine channel; recover only after consecutive recovery hits | N/A |
| Altitude invalid observation, non-finite solver state, altitude uncertainty, or altitude jump | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | Solver/initialization errors or uncertainty/jump exceedance latch `UNTRUSTED` with altitude metrics omitted; scenario stops and exits nonzero | N/A |
| Invalid/stale/future/unknown/duplicate/over-uncertain/low-quality/out-of-range roll/pitch attitude sample | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | Gate rejects with stable reason; no solver update; rejections report `DEGRADED` or `INITIALIZING` |
| Attitude channel geodesic residual bias/outlier | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | Pair-seeded robust quaternion solver/geodesic residual limit excludes outlier including initialization; repeated residual rejects declare and quarantine channel; recover only after consecutive recovery hits |
| Attitude invalid observation, non-finite solver state, attitude uncertainty, or attitude jump | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | Solver/initialization errors or uncertainty/jump exceedance latch `UNTRUSTED` with attitude metrics omitted; scenario stops and exits nonzero |
| Bind/receive/close I/O failure | N/A | N/A | N/A | `HardwareIOError`; entry point closes socket and returns nonzero | N/A (no I/O seam) | N/A (no I/O seam) | N/A | N/A (no I/O seam) | N/A (no I/O seam) | N/A (no I/O seam) |
| Supervisor stale/fault | Stop guidance; payload `SAFE`; RTL path | Clear history; no trigger | Stop motors; `SAFE` | Stop processing, `DEGRADED`, no new alerts | Stop monitoring, final `DEGRADED`, no scan after fault | Stop monitoring, final `DEGRADED`, no scan after fault | Stop monitoring, final `DEGRADED`, no scan after fault | Stop monitoring, final `DEGRADED`, no scan after fault | Stop monitoring, final `DEGRADED`, no scan after fault | Stop monitoring, final `DEGRADED`, no scan after fault |
| Invalid state transition | Raise explicit error; entry point returns to safe path | Same | Raise; entry point safe path | Raise; entry point fails closed and exits nonzero | Invalid configuration/arguments rejected; invalid snapshot/filter state raises and fails closed | Invalid CLI/config rejected; invalid snapshot/filter state raises and fails closed | Invalid CLI/config rejected; invalid snapshot/monitor state raises and fails closed | Invalid CLI/config rejected; invalid snapshot/monitor state raises and fails closed | Invalid CLI/config rejected; invalid snapshot/monitor state raises and fails closed | Invalid CLI/config rejected; invalid snapshot/monitor state raises and fails closed |
| Process exception | `finally` forces payload/servo safe | `finally` forces servo safe and cleanup | `finally` sends `S`, closes serial, closes event sink | `finally` closes receive socket and event sink | `finally` closes event sink; no effector exists to safe | `finally` closes event sink; no system-clock write or actuator path exists | `finally` closes event sink; no audio-capture or actuator path exists | `finally` closes event sink; no magnetometer-driver or actuator path exists | `finally` closes event sink; no barometer-driver or actuator path exists | `finally` closes event sink; no IMU-driver or actuator path exists |
| Event sink failure | Logging error propagates; `finally` safe path runs | Same | Same | Same | Logging error propagates; entry point exits nonzero; no hardware/output path exists | Logging error propagates; entry point exits nonzero; no clock-write/output path exists | Logging error propagates; entry point exits nonzero; no audio-capture/actuator path exists | Logging error propagates; entry point exits nonzero; no magnetometer-driver/field-generation/actuator path exists | Logging error propagates; entry point exits nonzero; no barometer-driver/actuator path exists | Logging error propagates; entry point exits nonzero; no IMU-driver/output path exists |

## 13. Configuration, events, and secrets

- Safety limits live in module-level constants or frozen dataclasses with documented units.
- Runtime credentials are environment/local-config values, never committed defaults.
- Real secrets are excluded by `.gitignore`; committed examples use `CHANGEME` placeholders.
- A secret that was ever pushed is considered compromised and must be rotated.
- Runtime events are JSONL records with a schema version, sequence, monotonic timestamp,
  run ID, scenario ID, code revision, config fingerprint, component, event name, level,
  and data.
- Project 04 secrets/config: `RFPERIM_CODE_REVISION` and `RFPERIM_EVENT_LOG` are the only
  environment hooks; sensor definitions and bind address are CLI/local configuration. UDP
  datagrams carry bearing measurements only, never sensor positions or credentials.
- Project 05 secrets/config: `NAVINT_CODE_REVISION` and `NAVINT_EVENT_LOG` are the only
  environment hooks; sensor specs, filter/integrity limits, and simulation geometry are CLI
  or local configuration. Measurements are local simulation objects with no network or
  credential fields.
- Project 06 secrets/config: `TIMINGINT_CODE_REVISION` and `TIMINGINT_EVENT_LOG` are the only
  environment hooks; timing-source specs, filter/integrity limits, and simulation geometry
  are CLI or local configuration. Measurements are local simulation objects with no
  network, system-clock, or credential fields.
- Project 07 secrets/config: `ACOUSTIC_CODE_REVISION` and `ACOUSTIC_EVENT_LOG` are the only
  environment hooks; microphone array geometry, reference microphone, solver/integrity
  limits, and simulation parameters are CLI or local configuration. Observations are local
  TDOA scalars with no raw audio, network, or credential fields.
- Project 08 secrets/config: `MAGNETIC_CODE_REVISION` and `MAGNETIC_EVENT_LOG` are the only
  environment hooks; channel IDs, declination, solver/integrity limits, and simulation
  parameters are CLI or local configuration. Observations are local horizontal-field vector
  scalars with no raw magnetometer dumps, location/anomaly labels, network, or credential
  fields.
- Project 09 secrets/config: `ALTITUDE_CODE_REVISION` and `ALTITUDE_EVENT_LOG` are the
  only environment hooks; channel IDs, vertical reference/altitude limits, solver/integrity
  limits, and simulation parameters are CLI or local configuration. Observations are local
  scalar altitudes in metres with uncertainty/quality and no raw pressure/temperature
  samples, location/trajectory labels, network, or credential fields.
- Project 10 secrets/config: `ATTITUDE_CODE_REVISION` and `ATTITUDE_EVENT_LOG` are the only
  environment hooks; channel IDs, attitude/rotation limits, solver/integrity limits, and
  simulation parameters are CLI or local configuration. Observations are local roll/pitch/yaw
  attitudes in radians with uncertainty/quality and no raw gyroscope/accelerometer/
  magnetometer samples, calibration traces, location/trajectory labels, network, or
  credential fields.
- Event data must never contain credentials, personal data, or raw video/RF/navigation/
  timing/audio/magnetometer/pressure/altitude/inertial/trajectory captures. Record derived
  metrics and reason strings instead.

The event schema is the evidence trail for replay, SITL, RF simulation, and bench runs. A
run is reproducible only when its `config_hash`, scenario ID, and code revision are
recorded. Evidence labels (`sim`, `replay`, `bench`, `field`) must match the actual harness;
fake-socket gateway tests are not RF bench evidence.

## 14. Extensibility

The pure core supports replay and SITL without hardware. The adapter protocols are the
intended boundary for MAVLink, camera, ToF, and servo I/O; hardware-specific implementations
must not add conditionals inside core logic.

```text
TelemetrySource / PayloadActuator                 (Project 01)
FrameSource / RangeSource / LauncherActuator      (Project 02)
RoverPlant                                        (Project 03)
SensorFeed                                        (Project 04; receive-only)
NavigationSensorSource                            (Project 05; read-only)
TimingSensorSource                                (Project 06; read-only)
AcousticObservationSource                         (Project 07; read-only)
MagneticObservationSource                         (Project 08; read-only)
AltitudeObservationSource                         (Project 09; read-only)
AttitudeObservationSource                         (Project 10; read-only)
```

The concrete adapters and live runtime wiring are now in place. Project 01 also ships
deterministic SITL launch helpers plus a strict JSONL-to-metrics reducer; Project 03 ships
a deterministic kinematic simulation plus a serial adapter seam; Project 04 ships a
deterministic bearing simulation plus a receive-only UDP gateway seam (fake-tested only);
Project 05 ships a deterministic planar GNSS/odometry integrity simulation with no hardware
or network seam. Project 06 ships a deterministic passive timing-offset/holdover integrity
simulation with no hardware, network, system-clock-write, or actuator seam. Project 07
ships a deterministic passive planar-wavefront TDOA bearing-integrity simulation with no
audio-capture, microphone, raw-audio, network, RF, or actuator seam. Project 08 ships a
deterministic passive horizontal-field magnetic-heading integrity simulation with no
magnetometer driver, I2C/SPI bus, field generation/cancellation, anomaly targeting, raw
sensor dump, network, RF, or actuator seam. Project 09 ships a deterministic passive
scalar-altitude/barometric-channel integrity simulation with no barometer driver, I2C/SPI
bus, pressure conversion, radar/lidar/GNSS input, terrain database, flight-controller link,
raw pressure/temperature persistence, network, RF, or actuator seam. Project 10 ships a
deterministic passive quaternion-attitude/inertial-channel integrity simulation with no IMU,
gyroscope, accelerometer, or magnetometer driver, I2C/SPI bus, raw inertial acquisition,
gyro integration, bias/calibration or AHRS fusion, magnetometer/GNSS aiding, flight-controller
link, raw inertial/trajectory persistence, network, RF, or actuator seam. All ten projects
have configured mutation targets for safety-critical modules. A licensed replay capture, a
fresh SITL run, hardware/bench validation for the UGV, passive RF antenna/sensor/network bench
validation, GNSS receiver/odometry/bench validation, PPS/NTP/receiver/oscillator timing
bench validation, microphone/acoustic-array bench validation, magnetometer/magnetic-bench
validation, barometer/barometric-bench validation, and IMU/inertial-sensor bench validation
remain pending. The expected parity check is the sequence of decision events and reason
strings, not pixel-identical frames. No SITL, bench, flight, launcher, driving, RF, GNSS
receiver, timing receiver, acoustic microphone/array, magnetometer/magnetic-bench,
barometer/pressure-sensor, IMU/inertial-sensor, navigation, or field evidence is claimed by
the software wiring or simulation alone.

See [ADR 0001](adr/0001-modular-architecture.md),
[ADR 0002](adr/0002-ugv-safety-architecture.md),
[ADR 0003](adr/0003-passive-rf-safety-architecture.md),
[ADR 0004](adr/0004-navigation-integrity-safety-architecture.md),
[ADR 0005](adr/0005-timing-integrity-safety-architecture.md),
[ADR 0006](adr/0006-acoustic-bearing-safety-architecture.md),
[ADR 0007](adr/0007-magnetic-heading-safety-architecture.md),
[ADR 0008](adr/0008-altitude-integrity-safety-architecture.md), and
[ADR 0009](adr/0009-attitude-integrity-safety-architecture.md) for the decision records.
